"""验证 AI 链路是否真的走 HTTP 请求：用一个本地 mock 的 OpenAI 兼容接口当"上游模型"。

用法： python tools/ai_route_check.py
它会在 127.0.0.1:18080 起一个假模型，把 AIClient 指过去，打印
1) 客户端实际发出的请求体  2) mock 返回的内容  3) 业务层拿到的 source 标记。
"""
import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from server.ai import AIClient  # noqa: E402

PORT = 18080
SEEN = []


class MockModel(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        body = json.loads(self.rfile.read(length).decode("utf-8"))
        SEEN.append({"path": self.path, "auth": self.headers.get("Authorization"), "body": body})
        prompt = body["messages"][-1]["content"]
        if isinstance(prompt, list):
            # OpenAI 兼容的多模态 content 数组：取文本片段（图片片段省略，不打印 base64）
            prompt = " ".join(str(part.get("text", "")) for part in prompt
                              if isinstance(part, dict) and part.get("type") == "text")
        system = body["messages"][0]["content"] if body["messages"] else ""
        both = system + "\n" + prompt
        if "情感分类器" in both:
            content = '{"label":"正面","score":0.86}'
        elif "检索排序器" in both:
            content = "[1, 2]"
        elif "发布助手" in both:
            content = '{"price": 88, "tags": "闲置,校园,九成新", "description": "这是 mock 模型补全的商品介绍：成色较新，功能正常，配件齐全，适合校内当面交易，验货后付款。"}'
        elif "评估助手" in both or "识图" in both:
            content = '{"summary": "这是 mock 模型识图评估的总结：商品成色较好，配件齐全，适合当面验货后交易。"}'
        elif "客服" in both:
            content = "这是 mock 模型返回的客服答复：校内当面交易，验货后付款。"
        else:
            content = ("这是 mock 模型生成的商品描述：九成新的头戴降噪耳机，日常通勤和自习室都很合适，"
                       "配件齐全，可当面验货后交易。")
        payload = {"id": "chatcmpl-mock", "object": "chat.completion",
                   "choices": [{"index": 0, "message": {"role": "assistant", "content": content},
                                "finish_reason": "stop"}],
                   "usage": {"total_tokens": 128}}
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def main():
    server = ThreadingHTTPServer(("127.0.0.1", PORT), MockModel)
    threading.Thread(target=server.serve_forever, daemon=True).start()

    ai = AIClient({"ai": {"enabled": True, "base_url": f"http://127.0.0.1:{PORT}/v1",
                          "api_key": "sk-mock-key", "model": "mock-chat", "timeout": 5}})
    print("available =", ai.available)

    desc, src = ai.generate_description("索尼 WH-1000XM4", "数码电子", "九成新", 680)
    print(f"\n[描述] source={src}\n  {desc}")

    answer, src2 = ai.answer_question("可以退货吗？")
    print(f"\n[客服] source={src2}\n  {answer}")

    label, score, src3 = ai.sentiment("卖家很热情，东西也很好用")
    print(f"\n[情感] source={src3} label={label} score={score}")

    ids = ai.rerank("便宜的降噪耳机", [
        {"id": 1, "title": "降噪耳机", "category": "数码电子", "description": "九成新"},
        {"id": 2, "title": "头戴式耳机", "category": "数码电子", "description": "降噪"},
        {"id": 3, "title": "台灯", "category": "生活用品", "description": "护眼"},
    ])
    print(f"\n[重排] 返回 id 列表 = {ids}")

    print("\n=== 上游实际收到的请求 ===")
    for i, item in enumerate(SEEN, 1):
        print(f"{i}. POST {item['path']}  Authorization={item['auth']}")
        print(f"   model={item['body']['model']}  temperature={item['body']['temperature']}"
              f"  max_tokens={item['body']['max_tokens']}")
        print(f"   messages: {len(item['body']['messages'])} 条，最后一条="
              f"{item['body']['messages'][-1]['content'][:60]}...")

    server.shutdown()
    ok = src == "ai" and src2 == "ai" and src3 == "ai" and ids == [1, 2]
    print("\n结论：", "四个能力都真实发出了 HTTP 请求并采用模型返回" if ok else "链路有问题")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
