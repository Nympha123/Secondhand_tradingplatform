# 校园易物 · 基于 AI 辅助的校园二手交易平台

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

软件技术课程设计项目。C/S 架构桌面应用：**Python 3.12 + PyQt6 + Socket + SQLite + 大模型 API**。

服务器负责数据与业务，客户端只做界面与交互，两者通过自定义 JSON 帧协议通信。

> 组内写中期/结课报告的同学，先看 [docs/中期报告备注.md](docs/中期报告备注.md)：里面有章节与素材的对照表、模块层次、数据字典、流程图文字稿和踩坑记录，可以直接引用。

> **V1.4.4（详情页对齐）**：桌面详情页左栏商品图改为 **300×200**，与「卖家」「交易提示」卡片同宽对齐；描述/留言区去掉了右侧 6px 缩进；留言气泡按实际字体宽度自适应（上限 400px），示例留言不再在第二行只剩「空。」。详见 [docs/V1.4.4-更新说明.md](docs/V1.4.4-更新说明.md)。
>
> **V1.4.3（登录页文字精简）**：按反馈去掉登录 / 注册页插画下方的三行说明文字（桌面端）与网页/APK 登录页的介绍列表；插画、标题、品牌标记与表单全部保留。详见 [docs/V1.4.3-更新说明.md](docs/V1.4.3-更新说明.md)。
>
> **V1.4.2（登录页插画保留）**：按反馈修正 V1.4.1 —— **登录/注册页的环线主画面插画恢复**（桌面端 `station.jpg` + 网页/APK `.brand-hero` 背景）；**其他页面（空状态等）继续纯色背景**。其余全部保留。详见 [docs/V1.4.2-更新说明.md](docs/V1.4.2-更新说明.md)。
>
> **V1.4.1（按反馈收敛）**：登录页与空状态去掉城市/列车插画（`station.jpg` 已移除），改为纯色背景（桌面端 `#F3F4F1`，网页/APK 登录页 `#181B1D`）；「环线」的配色、信号黄、图标体系、启动动画、收藏点线动效、键盘可达性等全部保留。详见 [docs/V1.4.1-更新说明.md](docs/V1.4.1-更新说明.md)。12 件演示商品已补齐写实风格配图（`seed_images/`，AI 生成示意图，非真实拍摄），本地库与云端同步；说明见 [docs/演示商品配图说明.md](docs/演示商品配图说明.md)。
>
> **V1.4（环线 · 校园易物 设计落地）**：合并队友交付的「环线」UI/平面设计——底色 `#F3F4F1`、信号黄 `#FFE329` 主按钮、`station.jpg` 城市列车登录主画面、启动动画、新图标体系、收藏点线动效、切页信号线、键盘焦点与减少动态效果。网页端/APK 同步环线配色与登录主视觉。服务端与功能完全保留（游客模式、价格走势、下载中心、自动更新检测仍在）。设计说明见 [docs/design/环线-UI设计与运行说明.md](docs/design/环线-UI设计与运行说明.md)，合并记录见 [docs/V1.4-更新说明.md](docs/V1.4-更新说明.md)。
>
> **V1.3（游客模式 + 三端功能对齐 + 更新检测 / 下载中心）**：桌面端与网页/APK 都可「游客先逛逛」（浏览、筛选、搜索、详情；收藏/发布/留言前再登录）；网页补齐 AI 客服、我的发布、排序、设置/修改密码；网页提供最新 APK 与 Windows 单文件安装包下载；EXE / APK / 网页都能检测新版本并提示更新。本地回退：双击根目录 `start_local.bat`（不依赖云端）。详见 [docs/V1.3-更新说明.md](docs/V1.3-更新说明.md)。
>
> **V1.2（移动端 + 云托管）**：新增响应式移动 H5（`mobile/`）与 Android APK（`dist/CampusTradeMobile.apk`，源码在 `android/`）；新增 HTTP API（`server/http_api.py`，与桌面客户端共用同一套 Service / SQLite）；已部署到 CloudBase 云托管：**https://campus-trade-374059-10-1497056853.sh.run.tcloudbase.com**（手机浏览器直接打开即可，APK 下载：<https://campus-trade-374059-10-1497056853.sh.run.tcloudbase.com/CampusTradeMobile.apk>）；发布页新增「价格走势」（新品市场价 + 本商品估价近 6 个月示意曲线）。详见 [docs/V1.2-更新说明.md](docs/V1.2-更新说明.md)。

---

## 一、功能对照（任务书要求）

| 类别 | 要求 | 实现情况 |
|---|---|---|
| 基本 | 图形界面 | PyQt6 桌面客户端，登录页 + 主窗口 + 5 个功能页 |
| 基本 | 注册 / 登录 / 修改密码 | `auth.register` / `auth.login` / `auth.change_password`，PBKDF2-SHA256 加盐存储 |
| 基本 | 商品发布 | 名称、描述、价格、分类、成色、标签入库 |
| 基本 | 商品浏览 + 详情 | 卡片网格、分页、浏览量统计、卖家信息 |
| 基本 | 关键词搜索 | LIKE 检索标题 / 描述 / 标签，支持分类与排序 |
| 基本 | 数据持久化 | SQLite（WAL），5 张表，外键 + 索引 |
| 选做 | 商品收藏 | 卡片 ♥ 一键收藏，个人中心「我的收藏」 |
| 选做 | 站内留言 | 买家咨询、卖家回复，按商品成串展示 |
| 选做 | AI 生成商品描述 | 填名称/分类/成色/价格 → 一键生成 80~120 字文案 |
| 选做 | 语义搜索 | 关键词召回 + 大模型相关度重排 |
| 选做 | 智能客服 | 内置交易规则知识库；配置 Key 后走大模型 |
| 选做 | 评价情感分析 | 每条留言自动标注 正面 / 中性 / 负面 |
| 扩展 | 运行期配置 | 「设置」页内选择服务商、填接口地址/模型/Key，保存即热加载，无需重启 |
| 扩展 | 商品图片 | 发布时选图（客户端自动压缩为 JPEG 并生成缩略图），卡片缩略图 / 详情大图 |
| 扩展 | 消息中心 | 侧边栏「我的消息」按商品聚合会话，未读角标 + 15 秒轮询，打开即已读 |
| 扩展 | 商品状态 | 卖家一键流转 在售 → 已预订 → 已售出 → 重新上架；已售出不进列表 |
| 扩展 | 筛选与排序 | 成色、价格区间筛选，「浏览最多」排序，我的发布按状态筛选 |
| 扩展 | AI 智能估价 | 发布页「AI 估价」给建议价格区间（参考同分类在售中位价，无 Key 本地兜底） |
| 扩展 | 自然语言搜索 | 解析“300 以内九成新的耳机”为关键词 / 成色 / 价格上限后检索 |
| 扩展 | 情感看板 | 个人中心统计买家留言的正面 / 中性 / 负面占比 |
| 工程 | FTS5 索引 | ≥3 字关键词走 FTS5 trigram 全文索引，短词回退 LIKE |
| 工程 | 会话过期 | 登录 token 7 天过期，过期自动清理 |

---

## 二、目录结构

```
trade/
├── config.py                 # 全局配置（服务器地址、AI 参数）
├── common/protocol.py        # 帧格式、请求/应答、错误类型
├── server/
│   ├── main.py               # 服务器入口
│   ├── net.py                # TCP 服务，一连接一线程
│   ├── service.py            # 业务逻辑与 action 路由
│   ├── db.py                 # SQLite 访问层 + 建表 + 密码哈希
│   ├── ai.py                 # 大模型调用 + 本地兜底
│   ├── settings.py           # 运行期设置（存库、打码、预设服务商）
│   └── seed.py               # 演示账号与商品
├── client/
│   ├── app.py                # 客户端入口
│   ├── net.py                # 长连接、同步请求、断线异常
│   └── ui/
│       ├── theme.py          # 配色与全局 QSS
│       ├── widgets.py        # 商品卡片、网格、气泡、空状态
│       ├── login.py          # 登录 / 注册
│       ├── main_window.py    # 主窗口
│       ├── pages.py          # 首页 / 收藏 / 我的发布 / 个人中心 / 设置
│       ├── dialogs.py        # 发布、详情、AI 客服
│       └── tasks.py          # QThread 异步调用封装
├── docs/
│   └── 中期报告备注.md       # 组内写报告用：章节对照、模块清单、数据字典、流程图文字稿
├── tools/
│   ├── bootstrap_deps.py     # 无 pip 权限时手动装 PyQt6
│   ├── smoke_test.py         # 服务端接口测试（39 项）
│   ├── ui_flow_test.py       # 界面全流程测试（25 项）
│   ├── ai_route_check.py     # 用本地假模型验证 AI 链路
│   └── ui_shot.py            # 离屏截图
├── run_server.bat / run_client.bat   # ASCII 文件名，避免批处理编码问题
├── 启动服务器.bat / 启动客户端.bat    # 中文名，内部 call 上面两个
└── LICENSE                  # MIT
```

---

## 三、快速开始

### 1. 环境

- Windows 10/11，Python 3.10+（已在 3.12 验证）
- PyQt6（唯一第三方依赖）

```bash
pip install PyQt6
```

若学校机器上 `pip install` 报权限错误（本项目遇到过 pip 临时目录被策略拦截的情况），
可用自带脚本从 PyPI 直接下载 wheel 解压到 `.libs/`，客户端会自动把这个目录加入 `sys.path`：

```bash
python tools/bootstrap_deps.py
```

### 2. 启动服务器

```bash
python -m server.main
```

首次运行会在 `data/trade.db` 建库，并写入 3 个演示账号和 12 件商品：

| 账号 | 密码 | 昵称 |
|---|---|---|
| alice | 123456 | 林小满 |
| bob | 123456 | 王浩 |
| carol | 123456 | 苏晴 |

监听地址默认 `127.0.0.1:8888`，可用 `--host 0.0.0.0 --port 9000` 覆盖。

### 3. 启动客户端

```bash
python -m client.app
```

或直接双击 `启动服务器.bat` / `启动客户端.bat`。

登录页底部可改服务器 IP 与端口；连接成功后地址会写回 `config.json`，下次自动带上。

---

## 四、AI 配置（可选，可在程序里改）

没有 Key 时，AI 相关功能自动降级为**本地实现**（模板文案、规则客服、词典情感分析），
界面标注「本地兜底 / 本地知识库」，不影响任何业务流程。

接入真实大模型推荐直接在客户端里操作：

1. 用**管理员账号**登录（第一个注册的账号，演示数据里是 `alice`）；
2. 左侧「设置」→ 选服务商（DeepSeek / 通义千问 / Kimi / OpenAI / 本地 Ollama / 自定义）；
3. 填接口地址、模型名、API Key，可先点「测试连接」看延迟和模型回显；
4. 点「保存设置」——服务端**立即热加载**，下一个请求就走真实模型，不用重启。

配置落在服务器端数据库 `settings` 表，Key 只回显 `sk-ab****cd12` 这种打码形式，
不会推送给其他客户端；普通账号只能看状态不能改。

也可以沿用 `config.json`（只作为首次启动的引导值，界面保存过之后以数据库为准）：

```json
{
  "server": { "host": "127.0.0.1", "port": 8888 },
  "ai": {
    "enabled": true,
    "base_url": "https://api.deepseek.com/v1",
    "api_key": "sk-你的Key",
    "model": "deepseek-chat",
    "timeout": 40
  }
}
```

任何 OpenAI 兼容接口都可以（DeepSeek、通义千问、Kimi、本地 Ollama 的 `/v1` 等）。

> 权限设计：用户表没有角色字段，用「第一个注册的账号即管理员」这条规则兜底，
> 课设规模够用；要更严谨可以给 users 加 `role` 列。
## 五、设计要点（答辩可讲）

### 1. 通信协议

TCP 是字节流，不保留消息边界，因此自定义了定长头部：

```
+--------+---------------------------+
| 4 字节 |  UTF-8 JSON 正文          |
| 长度   |  {"id":1,"action":...}    |
+--------+---------------------------+
```

- `id` 用于请求/应答配对，客户端校验不一致即重置连接；
- 单帧上限 16 MB，防止恶意长度撑爆内存；
- 应答统一为 `ok=true/false`，错误带 `code` + 中文 `message`，客户端直接展示。

### 2. 并发模型

- 服务器：`accept` 后每个连接开一个守护线程，`recv` 阻塞读，不设线程池上限（课设规模足够）；
- SQLite 用 `threading.local` 每线程一个连接 + WAL + `busy_timeout`，避免跨线程复用连接；
- 客户端：单连接 + `RLock` 串行化请求；所有网络调用放进 `QThread`，
  通过信号回主线程更新界面，保证 UI 不卡顿。

### 3. 数据库

```
users(id, username, password_salt, password_hash, nickname, created_at)
products(id, seller_id→users, title, description, price, category,
         condition, tags, status, views, created_at)
favorites(user_id, product_id)          -- 联合主键，天然去重
messages(id, product_id, from_id, to_id, content, sentiment, created_at)
sessions(token, user_id, created_at)    -- 登录态
settings(key, value, updated_at)       -- 运行期配置（AI 接口、模型、Key）
```

密码用 `hashlib.pbkdf2_hmac('sha256', ..., 120000)` + 随机盐，不存明文。

### 4. AI 能力的四种用法

| 场景 | 有 Key | 没 Key |
|---|---|---|
| 商品描述生成 | 提示词约束字数/语气/结构 | 按分类拼装模板，含成色、价格、交易方式 |
| 智能客服 | 系统提示注入平台规则 | 关键词规则库（退货/面交/议价/支付/安全…） |
| 语义搜索 | 召回候选 → 让模型输出相关 id 排序 | 关键词命中排序 |
| 情感分析 | 模型输出 JSON 标签 | 情感词典 + 否定词处理 |

所有 AI 调用都有超时与异常兜底，接口再慢也不会阻塞交易主流程。配置存 settings 表，保存时替换
Service 持有的 AIClient 实例实现热加载，不需要重启进程。

---

## 六、测试

```bash
python tools/smoke_test.py        # 接口层 59 项：账号/商品/收藏/留言/权限/AI 兜底/设置热加载/图片/状态/消息中心/筛选/估价/价格走势
python tools/ui_flow_test.py      # 界面全流程 25 项：登录→筛选→搜索→收藏→发布→留言→客服→设置
python tools/ui_features_test.py  # 新增界面功能 27 项：筛选、图片、估价、状态流转、消息中心、情感看板
python tools/http_api_test.py     # 移动端 HTTP API 11 项：静态页、CORS、登录鉴权、价格走势
python tools/guest_update_test.py # V1.3 桌面游客模式 + 更新检测 20 项
node tools/mobile_guest_test.js   # V1.3 H5 游客模式 10 项（需本地服务器 8765 + Edge）
node tools/mobile_v13_test.js     # V1.3 H5 下载中心/排序/我的发布/设置/AI客服 17 项
start_local.bat                   # 一键启动本地版：服务端 + 桌面端 + 浏览器网页端
python tools/concurrency_test.py  # 50 线程 × 10 次请求并发测试，结果写入 docs/并发测试结果.md
```

各测试脚本都会自己起一个临时服务器（端口 18888 / 18899 / 18902 / 18903）和临时数据库，不影响正式数据。

---

## 七、已知限制与后续可做

- 商品图片存在 SQLite 的 product_images 表（base64，客户端压缩到 ≤1100px / JPEG 82）；数据量大时可改为独立文件服务；
- 会话有效期 7 天，暂无心跳续期；
- ≥3 字关键词走 FTS5 trigram 索引，<3 字回退 LIKE；
- 可继续扩展：管理员后台、举报、订单状态机、深色主题；

---

## 七、界面预览

| 登录 | 首页 |
|---|---|
| ![登录](shots/01_login.png) | ![首页](shots/02_home.png) |

| 商品详情 | 发布商品 |
|---|---|
| ![详情](shots/07_detail.png) | ![发布](shots/06_publish.png) |

| AI 客服 | 设置（AI 配置） |
|---|---|
| ![客服](shots/08_assistant.png) | ![设置](shots/09_settings.png) |

---

## 八、许可证

本项目采用 [MIT License](LICENSE)，可自由使用、修改与分发，保留版权声明即可。

课程设计场景下引用或参考请在报告中注明来源。