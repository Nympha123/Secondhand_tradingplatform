"""大语言模型调用封装：OpenAI 兼容接口 + 无网络时的本地兜底。

设计原则：AI 只做"增强"，任何一个接口失败都不能让业务中断，
因此所有方法都保证返回可用结果，并通过 source 字段标明来源（ai / local）。
"""
import json
import re
import time
import urllib.error
import urllib.request

POSITIVE = ("好", "满意", "喜欢", "便宜", "快", "新", "赞", "不错", "值得", "靠谱",
            "热情", "推荐", "实惠", "完好", "及时", "方便", "谢谢", "棒", "合适", "清晰")
NEGATIVE = ("差", "慢", "贵", "坏", "破损", "假", "骗", "失望", "垃圾", "吵", "脏",
            "退货", "投诉", "烂", "坑", "后悔", "敷衍", "缺", "划痕", "异味")
NEGATIONS = ("不", "没", "别", "无", "未")


class AIClient:
    def __init__(self, cfg: dict):
        ai_cfg = cfg.get("ai", {}) if cfg else {}
        self.enabled = bool(ai_cfg.get("enabled", False))
        self.base_url = str(ai_cfg.get("base_url", "")).rstrip("/")
        self.api_key = str(ai_cfg.get("api_key", "")).strip()
        self.model = str(ai_cfg.get("model", "deepseek-chat"))
        self.timeout = float(ai_cfg.get("timeout", 40))

    @property
    def available(self) -> bool:
        return bool(self.enabled and self.api_key and self.base_url)

    # ------------------------------------------------------------------ 底层
    def _chat(self, messages, temperature=0.7, max_tokens=500):
        if not self.available:
            return None
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": False,
        }
        req = urllib.request.Request(
            self.base_url + "/chat/completions",
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": "Bearer " + self.api_key,
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                body = json.loads(resp.read().decode("utf-8"))
            content = body["choices"][0]["message"]["content"]
            return content.strip() if isinstance(content, str) and content.strip() else None
        except (urllib.error.URLError, TimeoutError, KeyError, IndexError,
                json.JSONDecodeError, OSError, ValueError):
            return None

    @staticmethod
    def _clean(text: str) -> str:
        text = text.strip().strip('"').strip("“”")
        text = re.sub(r"^\s*(商品描述|描述)[:：]\s*", "", text)
        return text.strip()

    def ping(self):
        """用一次极小的对话验证地址、Key、模型是否可用，返回 (回复, 耗时毫秒)。"""
        started = time.perf_counter()
        reply = self._chat([{"role": "user", "content": "只回复两个字：OK"}],
                           temperature=0, max_tokens=8)
        cost = int((time.perf_counter() - started) * 1000)
        return reply, cost

    # ------------------------------------------------------- 智能生成商品描述
    def generate_description(self, title, category, condition, price):
        prompt = (
            "你是校园二手交易平台的文案助手。请为下面这件二手商品写一段 80~120 字的中文描述，"
            "要求：1) 开头一句话点明物品和成色；2) 中间说明适用场景或使用情况；3) 结尾说明交易方式"
            "（校内面交、可小刀等），语气真诚、不夸大，不要使用 emoji，不要分点编号。\n"
            f"商品名称：{title}\n分类：{category}\n成色：{condition}\n价格：{price} 元"
        )
        text = self._chat(
            [{"role": "system", "content": "你是严谨、真诚的二手商品文案写手。"},
             {"role": "user", "content": prompt}],
            temperature=0.8,
            max_tokens=400,
        )
        if text:
            return self._clean(text), "ai"
        return self._local_description(title, category, condition, price), "local"

    @staticmethod
    def _local_description(title, category, condition, price):
        price = float(price or 0)
        scene = {
            "教材书籍": "书页完整、笔记不多，完全不影响阅读，适合本学期要上这门课的同学",
            "数码电子": "功能一切正常，配件齐全，日常使用没有明显问题",
            "生活用品": "日常使用痕迹很少，清洁后即可直接使用",
            "运动器材": "使用频率不高，结构和手感都保持得不错",
            "服饰鞋包": "尺码合适的话上身效果很好，没有明显磨损",
            "乐器文娱": "平时很爱惜，音准和外观都维护得不错",
            "其他": "整体状态良好，细节可以私聊我再拍给你看",
        }.get(category, "整体状态良好，细节可以私聊我再拍给你看")
        return (
            f"出一件{title}，{condition}，{scene}。"
            f"现价 {price:g} 元，比原价划算不少，适合预算有限又想用好东西的同学。"
            "校内可当面交易，看货满意再付款，诚心要的价格可以小刀，非诚勿扰～"
        )

    # ------------------------------------------------------------- 智能客服
    def answer_question(self, question, context="", history=None):
        system = (
            "你是校园易物平台的客服助手「小易」，语气礼貌简洁，回答控制在 150 字以内。"
            "请结合前面的多轮对话理解用户的指代、省略和追问，不要重复询问用户已经说过的信息，"
            "也要顺着已确认的话题继续回答。"
            "平台规则：校内当面交易，验货后付款；不支持快递发货；发布商品免费；"
            "交易纠纷请先与卖家协商，协商不成可联系管理员；平台不收取任何中介费。"
        )
        messages = [{"role": "system", "content": system}]
        if context:
            messages.append({"role": "system", "content": f"当前商品信息：{context}"})
        for item in (history or []):
            if not isinstance(item, dict):
                continue
            role = str(item.get("role") or "")
            content = str(item.get("content") or "").strip()
            if role in ("user", "assistant") and content:
                messages.append({"role": role, "content": content[:1200]})
        messages.append({"role": "user", "content": question})
        text = self._chat(messages, temperature=0.3, max_tokens=500)
        if text:
            return self._clean(text), "ai"
        return self._local_answer(question, context=context, history=history), "local"

    @staticmethod
    def _local_answer(question, context="", history=None):
        q = question or ""
        rules = [
            (("退货", "退款", "退换"), "二手商品一经当面验货成交，原则上不支持无理由退货；"
                                     "如果实物与描述明显不符，请保留聊天记录并联系管理员协助处理。"),
            (("面交", "在哪", "地点", "交易", "见面"), "推荐在图书馆、食堂、宿舍楼下等人流较多的地方当面交易，"
                                                    "验货无误后再付款，尽量避免夜间单独见面。"),
            (("便宜", "优惠", "刀", "降价", "价格", "多少钱"), "价格由卖家自主设置，你可以直接在商品详情页留言或私信卖家商量，"
                                          "礼貌说明心理价位成功率更高。"),
            (("快递", "邮寄", "发货"), "平台目前只支持校内当面交易，不提供快递发货服务，这样能避免运输损坏和纠纷。"),
            (("支付", "付款", "转账"), "建议当面验货后使用微信或支付宝转账，不要提前付款，也不要脱离平台私下大额交易。"),
            (("发布", "上架", "怎么卖"), "点击首页右上角「发布商品」，填写名称、分类、成色和价格即可；"
                                       "描述不会写可以点「AI 生成描述」自动生成。"),
            (("安全", "被骗", "骗子"), "请坚持当面交易、验货付款；对方要求先付定金、发陌生链接或扫码的，基本可以判定为诈骗。"),
            (("收藏", "关注"), "在商品卡片或详情页点击 ♥ 即可收藏，之后在左侧「我的收藏」里统一查看。"),
        ]
        for keys, answer in rules:
            if any(k in q for k in keys):
                return answer
        # 离线兜底也尽量理解“那这个呢？”之类的省略追问：回看最近的对话找主题
        for item in reversed(history or []):
            if not isinstance(item, dict):
                continue
            previous = str(item.get("content") or "")
            for keys, answer in rules:
                if any(k in previous for k in keys):
                    return "顺着刚才的话题：" + answer
        if context:
            return (f"这件商品的信息是：{context}。关于成色、配件或交易方式的具体问题，"
                    "可以在商品详情页给卖家留言确认。")
        return ("这个问题我记下了。你可以先在商品详情页给卖家留言，也可以联系管理员；"
                "如果是交易流程问题，建议优先选择校内当面交易、验货后付款。")

    # ----------------------------------------------------------- 情感分析
    def sentiment(self, text):
        label, score = self._local_sentiment(text)
        if self.available and len(text or "") >= 4:
            raw = self._chat(
                [{"role": "system", "content": "你是中文情感分类器。只输出一个 JSON："
                                               '{"label":"正面|中性|负面","score":0到1的小数}'},
                 {"role": "user", "content": f"判断这句话的情感倾向：{text}"}],
                temperature=0,
                max_tokens=60,
            )
            parsed = self._parse_sentiment(raw)
            if parsed:
                return parsed[0], parsed[1], "ai"
        return label, score, "local"

    @staticmethod
    def _parse_sentiment(raw):
        if not raw:
            return None
        match = re.search(r"\{.*\}", raw, re.S)
        if not match:
            return None
        try:
            obj = json.loads(match.group(0))
        except json.JSONDecodeError:
            return None
        label = str(obj.get("label", "")).strip()
        if label not in ("正面", "中性", "负面"):
            return None
        try:
            score = max(0.0, min(1.0, float(obj.get("score", 0.6))))
        except (TypeError, ValueError):
            score = 0.6
        return label, round(score, 2)

    @staticmethod
    def _local_sentiment(text):
        text = text or ""
        pos = neg = 0
        for i, ch in enumerate(text):
            window = text[max(0, i - 2):i]
            negated = any(n in window for n in NEGATIONS)
            if ch in POSITIVE or any(w in text[i:i + 2] for w in POSITIVE):
                pos += -1 if negated else 1
            if ch in NEGATIVE or any(w in text[i:i + 2] for w in NEGATIVE):
                neg += -1 if negated else 1
        if pos == 0 and neg == 0:
            return "中性", 0.5
        total = pos + neg
        score = round(min(0.98, 0.5 + 0.4 * (pos - neg) / max(1, total)), 2)
        if pos > neg:
            return "正面", score
        if neg > pos:
            return "负面", round(1 - score, 2)
        return "中性", 0.5

    # --------------------------------------------------------- 语义检索重排
    def rerank(self, query, items):
        """让模型从候选里挑出真正相关的前 N 个；失败返回 None 由上层回退。"""
        if not (self.available and items):
            return None
        lines = []
        for it in items[:20]:
            # 商品卡片只带 summary；兼容旧调用方直接传 description 的形态。
            description = str(it.get("description") or it.get("summary") or "")
            lines.append(f"{it['id']}. {it.get('title', '')} / {it.get('category', '')} / "
                         f"{description[:60]}")
        prompt = ("用户想找的商品：" + query + "\n候选商品：\n" + "\n".join(lines) +
                  "\n请只输出与需求相关商品 id 的 JSON 数组，按相关度从高到低排列，"
                  "最多 10 个；如果都不相关输出 []。")
        raw = self._chat(
            [{"role": "system", "content": "你是二手商品检索排序器，只输出 JSON 数组。"},
             {"role": "user", "content": prompt}],
            temperature=0,
            max_tokens=200,
        )
        if not raw:
            return None
        match = re.search(r"\[[^\]]*\]", raw, re.S)
        if not match:
            return None
        try:
            ids = json.loads(match.group(0))
        except json.JSONDecodeError:
            return None
        valid = {it["id"] for it in items}
        return [int(i) for i in ids if isinstance(i, (int, float)) and int(i) in valid]

    # --------------------------------------------------- AI 填写发布表单
    def suggest_listing(self, title, category, condition):
        """根据名称/分类/成色补全价格、标签、介绍，返回 (dict, source)。"""
        prompt = (
            "你是校园二手交易平台的发布助手。请根据下面的商品信息，"
            "补全适合校园二手交易的参考售价、3~5 个标签和一段 80~130 字的中文介绍。\n"
            "要求：介绍真诚具体，不夸大，不提“AI”，不要 emoji、不要编号；标签用逗号分隔。"
            "只输出 JSON：{\"price\": 数字, \"tags\": \"标签1,标签2\", \"description\": \"介绍\"}\n"
            f"商品名称：{title}\n分类：{category}\n成色：{condition}"
        )
        raw = self._chat(
            [{"role": "system", "content": "你是严谨的二手商品发布助手，只输出 JSON。"},
             {"role": "user", "content": prompt}],
            temperature=0.5, max_tokens=500,
        )
        parsed = self._parse_listing(raw)
        if parsed:
            return parsed, "ai"
        return self._local_listing(title, category, condition), "local"

    @staticmethod
    def _parse_listing(raw):
        if not raw:
            return None
        match = re.search(r"\{.*\}", raw, re.S)
        if not match:
            return None
        try:
            obj = json.loads(match.group(0))
        except (json.JSONDecodeError, TypeError):
            return None
        if not isinstance(obj, dict):
            return None
        raw_price = obj.get("price")
        try:
            digits = re.sub(r"[^0-9.\-]", "", str(raw_price))
            price = int(round(float(digits)))
        except (TypeError, ValueError):
            return None
        if price <= 0:
            return None
        price = min(100000, price)
        raw_tags = obj.get("tags")
        if isinstance(raw_tags, list):
            raw_tags = ",".join(str(v) for v in raw_tags if isinstance(v, str))
        tags = re.sub(r"[#＃]", "", str(raw_tags or ""))
        tags = ",".join([t.strip() for t in re.split(r"[,，、\s]+", tags) if t.strip()][:6])
        tags = tags[:80]
        description = str(obj.get("description") or "").strip()
        if not description:
            return None
        return {"price": price, "tags": tags, "description": description[:1000]}

    def _local_listing(self, title, category, condition):
        base = self.CATEGORY_BASE.get(category, 100)
        rate = self.CONDITION_RATE.get(condition, 0.6)
        price = max(1, int(round(base * rate)))
        words = []
        for word in re.split(r"[《》\s,，/、()（）+－\-—_:：]+", title or ""):
            word = word.strip()
            if 2 <= len(word) <= 8 and word not in words:
                words.append(word)
        tags = []
        for word in words[:2] + [category, condition, "闲置"]:
            if word and word not in tags:
                tags.append(word)
        return {
            "price": price,
            "tags": ",".join(tags[:5])[:80],
            "description": self._local_description(title, category, condition, price),
        }

    # --------------------------------------------------- 商品详情 AI 识图评估
    def assess_product(self, title, category, condition, price, description,
                       image_b64="", image_mime="image/jpeg"):
        """根据商品图片与介绍生成总结，返回 (summary, source, saw_image, note)。"""
        base = (
            "请评估下面这件校园二手商品：先识别商品图片中的物品、外观成色、配件等可见信息，"
            "再结合卖家介绍，用不超过 120 字中文总结它是什么、当前状态和交易时值得注意的点。"
            "不要夸大，不要编造图片中看不清的细节，不要 emoji；只输出 JSON：{\"summary\": \"总结\"}\n"
            f"商品名称：{title}\n分类：{category}\n成色：{condition}\n价格：{price} 元\n"
            f"卖家介绍：{(description or '卖家未填写描述')[:600]}"
        )
        has_image = bool(str(image_b64 or "").strip())
        if has_image and self.available:
            image_url = f"data:{image_mime or 'image/jpeg'};base64,{image_b64}"
            content = [
                {"type": "text", "text": base},
                {"type": "image_url", "image_url": {"url": image_url}},
            ]
            raw = self._chat(
                [{"role": "system", "content": "你是校园二手商品的识图评估助手，只输出 JSON。"},
                 {"role": "user", "content": content}],
                temperature=0.2, max_tokens=320,
            )
            summary = self._parse_summary(raw)
            if summary:
                return summary, "ai", True, ""
        if self.available:
            raw = self._chat(
                [{"role": "system", "content": "你是校园二手商品的评估助手，只输出 JSON。"},
                 {"role": "user", "content": base}],
                temperature=0.2, max_tokens=320,
            )
            summary = self._parse_summary(raw)
            if summary:
                note = "当前模型未能识图，已根据商品文字信息总结。" if has_image else "商品没有图片，已根据文字信息总结。"
                return summary, "ai_text", False, note
        desc = str(description or "").strip()
        if desc:
            summary = (f"{condition}的{category}「{title}」，卖家介绍：{desc[:110]}"
                       "。交易前建议核对实物成色、配件并当面验货。")
        else:
            summary = (f"{condition}的{category}「{title}」，卖家未填写详细描述。"
                       "交易前建议查看实物图片，确认成色和配件后再当面验货。")
        note = "当前未启用 AI 识图，已根据商品文字信息生成参考总结。"
        return summary[:240], "local", False, note

    @staticmethod
    def _parse_summary(raw):
        if not raw:
            return None
        match = re.search(r"\{.*\}", raw, re.S)
        if match:
            try:
                obj = json.loads(match.group(0))
                summary = str(obj.get("summary") or "").strip()
                if summary:
                    return summary[:500]
            except (json.JSONDecodeError, TypeError, AttributeError):
                pass
        text = AIClient._clean(raw)
        return text[:500] if text else None

    # ------------------------------------------------------------- 智能估价
    CATEGORY_BASE = {"教材书籍": 60, "数码电子": 400, "生活用品": 120, "运动器材": 150,
                     "服饰鞋包": 200, "乐器文娱": 300, "其他": 100}
    CONDITION_RATE = {"全新": 1.0, "九成新": 0.75, "八成新": 0.6, "七成新": 0.45, "有使用痕迹": 0.3}

    def estimate_price(self, title, category, condition, description="", market=None):
        """返回 (low, high, reason, source)。有 Key 用模型，没有则按分类基准与成色折算。"""
        market = list(market or [])
        if self.available:
            prompt = (f"商品：{title}\n分类：{category}\n成色：{condition}\n"
                      f"补充描述：{(description or '无')[:200]}\n"
                      "请给出校园二手交易中这件商品的合理建议价格区间（人民币元）和一句简短理由。"
                      "只输出 JSON：{\"low\": 数字, \"high\": 数字, \"reason\": \"不超过60字的中文理由\"}")
            raw = self._chat(
                [{"role": "system", "content": "你是校园二手交易平台的估价助手，只输出 JSON。"},
                 {"role": "user", "content": prompt}],
                temperature=0.2, max_tokens=200)
            parsed = self._parse_estimate(raw)
            if parsed:
                return parsed + ("ai",)
        # 本地兜底：用同分类在售商品中位数做锚点，按成色折价
        base = None
        if market:
            ordered = sorted(float(p) for p in market)
            base = ordered[len(ordered) // 2]
        if not base:
            base = self.CATEGORY_BASE.get(category, 100)
        rate = self.CONDITION_RATE.get(condition, 0.6)
        anchor = base * min(1.0, rate / 0.75) if market else base * rate
        low = max(1, int(round(anchor * 0.85)))
        high = max(low + 1, int(round(anchor * 1.15)))
        source_note = f"同分类在售 {len(market)} 件的中位价 {base:g} 元" if market else f"{category}类参考基准"
        reason = f"参考{source_note}，结合“{condition}”成色折价估算。"
        return low, high, reason, "local"

    @staticmethod
    def _parse_estimate(raw):
        if not raw:
            return None
        m = re.search(r"\{.*\}", raw, re.S)
        if not m:
            return None
        try:
            obj = json.loads(m.group(0))
            low = int(round(float(obj["low"])))
            high = int(round(float(obj["high"])))
        except (json.JSONDecodeError, KeyError, TypeError, ValueError):
            return None
        if low <= 0 or high <= 0:
            return None
        if low > high:
            low, high = high, low
        reason = str(obj.get("reason", "")).strip()[:120] or "模型给出的参考区间"
        return low, high, reason

    # ------------------------------------------------------------- 价格走势
    NEW_PRICE_FACTOR = {"教材书籍": 1.5, "数码电子": 1.8, "生活用品": 1.7, "运动器材": 1.7,
                        "服饰鞋包": 1.9, "乐器文娱": 1.8, "其他": 1.6}

    def price_trend(self, title, category, condition, description="", market=None):
        """返回 (data, source)。data={new_price, points:[{month,new,used}], note}，6 个月示意曲线。"""
        if self.available:
            prompt = (f"商品：{title}，分类：{category}，成色：{condition}，描述：{(description or '无')[:120]}。\n"
                      "请估算它作为『全新品』的市场价，以及最近 6 个月它作为二手商品的估价变化，"
                      '只输出 JSON：{"new_price": 数字, "points":[{"month":"7月","new":数字,"used":数字}, …共6个月], '
                      '"note":"不超过50字的中文说明"}')
            raw = self._chat(
                [{"role": "system", "content": "你是二手行情分析助手，只输出 JSON。"},
                 {"role": "user", "content": prompt}],
                temperature=0.2, max_tokens=350)
            parsed = self._parse_trend(raw)
            if parsed:
                return parsed, "ai"
        # 本地兜底：用估价中位价 + 分类系数得出新品价；按月份做单调下行的示意曲线
        low, high, _reason, _src = self.estimate_price(title, category, condition, description, market)
        mid = (low + high) / 2
        factor = self.NEW_PRICE_FACTOR.get(category, 1.6)
        new_price = max(int(round(mid * factor)), 1)
        from datetime import datetime
        now = datetime.now()
        points = []
        for i in range(5, -1, -1):
            y, m = now.year, now.month - i
            while m <= 0:
                m += 12
                y -= 1
            new_v = int(round(new_price * (1 + 0.012 * i)))
            used_v = int(round(mid * (1 + 0.035 * i)))
            points.append({"month": f"{m}月", "new": new_v, "used": used_v})
        return {
            "new_price": new_price,
            "points": points,
            "note": "本地参考：按同分类在售价格与成色折旧推算的示意曲线，非真实行情数据。",
        }, "local"

    @staticmethod
    def _parse_trend(raw):
        if not raw:
            return None
        m = re.search(r"\{.*\}", raw, re.S)
        if not m:
            return None
        try:
            obj = json.loads(m.group(0))
            new_price = int(round(float(obj["new_price"])))
            points = []
            for pt in obj.get("points", [])[:6]:
                points.append({"month": str(pt.get("month", ""))[:6],
                               "new": int(round(float(pt["new"]))),
                               "used": int(round(float(pt["used"])))})
        except (json.JSONDecodeError, KeyError, TypeError, ValueError, AttributeError):
            return None
        if not points or new_price <= 0:
            return None
        return {"new_price": new_price, "points": points,
                "note": str(obj.get("note", "")).strip()[:120] or "模型给出的参考走势"}

    # ------------------------------------------------- 自然语言搜索意图解析
    def parse_query(self, query):
        """把自然语言搜索词解析成结构化过滤条件。"""
        if self.available:
            prompt = ("把下面这句找商品的话解析成 JSON："
                      '{"keywords":"核心商品词","category":"教材书籍|数码电子|生活用品|运动器材|服饰鞋包|乐器文娱|其他 之一或空串",'
                      '"condition":"全新|九成新|八成新|七成新|有使用痕迹 之一或空串",'
                      '"min_price":数字或null,"max_price":数字或null}。'
                      "只输出 JSON，不要解释。\n用户：" + query)
            raw = self._chat(
                [{"role": "system", "content": "你只输出 JSON。"}, {"role": "user", "content": prompt}],
                temperature=0, max_tokens=150)
            parsed = self._parse_query_json(raw)
            if parsed:
                return parsed
        return self._local_parse_query(query)

    CATEGORIES = ("教材书籍", "数码电子", "生活用品", "运动器材", "服饰鞋包", "乐器文娱", "其他")
    CONDITIONS = ("全新", "九成新", "八成新", "七成新", "有使用痕迹")

    def _parse_query_json(self, raw):
        if not raw:
            return None
        m = re.search(r"\{.*\}", raw, re.S)
        if not m:
            return None
        try:
            obj = json.loads(m.group(0))
        except json.JSONDecodeError:
            return None
        if not isinstance(obj, dict):
            return None

        def num(v):
            try:
                return float(v) if v not in (None, "") else None
            except (TypeError, ValueError):
                return None

        category = str(obj.get("category") or "").strip()
        condition = str(obj.get("condition") or "").strip()
        return {
            "keywords": str(obj.get("keywords") or "").strip(),
            "category": category if category in self.CATEGORIES else "",
            "condition": condition if condition in self.CONDITIONS else "",
            "min_price": num(obj.get("min_price")),
            "max_price": num(obj.get("max_price")),
            "source": "ai",
        }

    def _local_parse_query(self, query):
        text = query.strip()
        max_price = min_price = None

        def take(pattern, group=1):
            nonlocal text
            m = re.search(pattern, text)
            if m:
                return m
            return None

        m = re.search(r"(\d+(?:\.\d+)?)\s*(?:元|块)?\s*(?:以内|以下|之内|内|左右)", text)
        if m:
            max_price = float(m.group(1))
            text = text[:m.start()] + " " + text[m.end():]
        m = re.search(r"(?:预算|不超过|最多|低于|小于|≤|<=)\s*(\d+(?:\.\d+)?)", text)
        if m:
            max_price = float(m.group(1))
            text = text[:m.start()] + " " + text[m.end():]
        m = re.search(r"(?:高于|大于|至少|起)\s*(\d+(?:\.\d+)?)", text)
        if m:
            min_price = float(m.group(1))
            text = text[:m.start()] + " " + text[m.end():]
        m = re.search(r"(\d+(?:\.\d+)?)\s*[-~到至]\s*(\d+(?:\.\d+)?)\s*(?:元|块)?", text)
        if m:
            min_price = float(m.group(1))
            max_price = float(m.group(2))
            text = text[:m.start()] + " " + text[m.end():]
        if max_price is not None and min_price is not None and min_price > max_price:
            min_price, max_price = max_price, min_price

        condition = ""
        for c in self.CONDITIONS:
            if c in text:
                condition = c
                text = text.replace(c, " ")
        category = ""
        for c in self.CATEGORIES:
            if c in text:
                category = c
                text = text.replace(c, " ")
        stopwords = ("我想找", "想找", "求购", "有没有", "有没有人", "便宜点的", "便宜点", "便宜的", "实惠的",
                     "好用的", "二手的", "二手", "左右的", "左右", "的", "吗", "呀", "啊", "求")
        keywords = text
        for w in stopwords:
            keywords = keywords.replace(w, " ")
        keywords = " ".join(keywords.split()).strip(" ，。,.!！？?")
        if not keywords:
            keywords = query
        return {"keywords": keywords, "category": category, "condition": condition,
                "min_price": min_price, "max_price": max_price, "source": "rules"}
