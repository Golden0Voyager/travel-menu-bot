<div align="center">

<img src="web/icons/apple-touch-icon.png" alt="看菜单 App 图标" width="104" />

# 看菜单 · Travel Menu Bot

**看不懂的菜单，拍一下就好。**

外文菜单拍照翻译 · 隐性食材推断 · 过敏原安全预警 · 当地语言点单话术 · 菜品文化故事

[![CI](https://github.com/Golden0Voyager/travel-menu-bot/actions/workflows/ci.yml/badge.svg?style=flat-square)](https://github.com/Golden0Voyager/travel-menu-bot/actions/workflows/ci.yml)
[![License: Apache 2.0](https://img.shields.io/badge/License-Apache%202.0-3b82f6?style=flat-square)](LICENSE)
[![Python 3.12+](https://img.shields.io/badge/Python-3.12%2B-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=flat-square&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Coverage](https://img.shields.io/badge/Coverage-100%25%20lines%20%26%20branches-16a34a?style=flat-square)](#testing)
![Languages](https://img.shields.io/badge/UI-30%20languages-ea580c?style=flat-square)

[功能亮点](#features) · [界面预览](#screenshots) · [降级链](#failover) · [快速开始](#quickstart) · [环境变量](#config) · [English](#english)

</div>

---

## 为什么做它？

在泰国、印尼或越南旅行时，真正让人过敏的往往**不是写在菜名里的原料**：冬阴功里的鱼露（`nam pla`）、泰式沙拉里的虾酱（`kapi`）、沙爹酱里的花生碎、咖喱里的椰浆与坚果油。普通翻译软件只翻字面，翻得出「咖喱」，翻不出咖喱膏里拌了虾酱。

**看菜单（Travel Menu Bot）** 专为海外旅行场景设计：拍一张菜单照片，不仅给你逐道翻译，更结合菜系常识推断**隐性食材与过敏原风险**，并生成一句可以直接拿给服务员看的**当地语言点单话术**与**独立过敏规避卡**。

它同时是一个开箱即用的 **H5 手机网页应用（`/app`）** 和一个 **WhatsApp 机器人**，单进程即可运行，无需复杂队列基础设施。

<a id="features"></a>
## ✨ 功能亮点

<table>
  <tr>
    <td width="50%"><b>📷 多页合并识别</b><br/>相册一次多选最多 6 张（正反页/多页菜单一次上传），合并去重为一份完整报告，只计 1 次额度；支持 2400px 预处理与汇率换算。</td>
    <td width="50%"><b>🥜 隐性食材与过敏原预警</b><br/>主动推断鱼露、虾酱、虾米、坚果油、乳制品等隐藏配方，按你的过敏档案标注 ✅ 安全 / ⚠️ 注意 / ❌ 慎点。</td>
  </tr>
  <tr>
    <td><b>🔁 多后端自动降级</b><br/>ModelScope → SenseNova → Qwen4 → Gemini 自动切换；限流、超时、解析失败无感续跑，<b>失败自动退还每日配额</b>。</td>
    <td><b>🧠 思考模式四档可调</b><br/>快速关思考 / 轻思考精简推理 / 标准思考完整推理，在速度与推断深度之间自由选择（H5 本机记忆）。</td>
  </tr>
  <tr>
    <td><b>🧺 想点清单与话术分离</b><br/>勾选多道菜加入「想点清单」（本地保存），一键生成整桌多语对照话术；过敏规避话术独立折叠卡展示。</td>
    <td><b>📖 菜品文化故事</b><br/>食材做法、历史起源、地域差异、文化背景、旅客贴士五段式讲解，让点菜变成了解当地风土。</td>
  </tr>
  <tr>
    <td><b>🛡️ 弱网自愈上传</b><br/>上传遇断网、超时或 502/503/504 自动静默重试，轮询容忍瞬时网络抖动；报错文案不误导你「换张照片」。</td>
    <td><b>🌍 30 种语言 + 精致 UI</b><br/>全套 30 语言界面与动态文案、RTL 适配、奶油色 PWA 图标、加载冷知识贴士，手机体验顺滑。</td>
  </tr>
</table>

<a id="screenshots"></a>
## 📸 界面预览

<div align="center">
  <img src="docs/assets/h5-home-mobile.png" alt="拍照首页" width="280" />
  &nbsp;&nbsp;
  <img src="docs/assets/h5-result-mobile.png" alt="识别结果与过敏原提示" width="280" />
  <br/>
  <sub><b>拍照首页</b>（过敏原档案提示 · 每日额度显示） &nbsp;&nbsp;|&nbsp;&nbsp; <b>识别结果</b>（风险总览 · 过敏原标签 · 一键展开点单话术）</sub>
</div>

<details>
<summary><b>🖼️ 查看更多界面细节：过敏原自定义选择</b></summary>
<br/>
<div align="center">
  <img src="docs/assets/2026-12-08-allergen-picker-expanded.png" alt="过敏原自定义选择器" width="300" />
  <br/>
  <sub>14 种常见过敏原一键多选 + 支持自定义过敏原（如芒果、味精、乳糖）与目标翻译语言</sub>
</div>
</details>

<a id="failover"></a>
## 🔁 多视觉后端自动降级链

默认推荐链路（已配置对应 Key 的后端会自动加入；在 H5 手动指定模型时，你的选择始终排第一）：

```mermaid
flowchart LR
    U["用户拍照上传菜单"] --> M["1. ModelScope<br/>DeepSeek-V4.1-Flash-1017"]
    M -->|429 / 超时 / 失败| S["2. SenseNova<br/>sensenova-6.9-flash"]
    S -->|失败| Q["3. ModelScope<br/>Qwen4-35B-A3B"]
    Q -->|失败| G["4. Gemini<br/>gemini-3-flash-preview"]
    M -->|成功| R["完整菜单报告"]
    S -->|成功| R
    Q -->|成功| R
    G -->|成功| R
    G -->|全部失败| F["任务标记 failed<br/>原子退还每日配额"]
```

- **不傻等重试**：硬日配额耗尽的 429 不在原地等待，直接切换下一个候选；
- **总时间预算**：后端降级链设有 `100s` 总预算，确保在前端 `144s` 轮询上限前收敛出结果；
- **失败退配额**：解析或推理失败的任务标记为 `failed`，并在原子事务中退还当日预扣次数。

### 🧠 思考模式四档参考

仅对 ModelScope 后端生效；在 H5「设置 → 调试 · 识图后端 → 思考模式」中按设备切换并自动记忆：

| 档位 | 实现方式 | 参考耗时* | 适用场景 |
|---|---|---|---|
| 跟随服务器默认 | 读 `MODELSCOPE_ENABLE_THINKING`（默认开启） | ~8–10s | 日常使用默认档 |
| 快速 · 关闭思考（`off`） | 原生关闭思考链 + 强化过敏原提示 | **~5.1s** | 菜单字迹清晰、赶时间点菜 |
| 轻思考 · 精简推理（`light`） | 开启思考 + 篇幅约束提示 | ~6.9s | 兼顾速度与推理深度 |
| 标准思考 · 完整推理（`on`） | 完整思考链 | ~9.6s | 复杂酱汁/模糊菜单，推断更细致 |

<sub>* 合成菜单样本实测参考均值，实际耗时随平台负载波动。</sub>

<a id="architecture"></a>
## 🏗️ 架构概览

单 FastAPI 进程内通过 `BackgroundTasks` 处理异步图片任务（Twilio 先回 ACK 再后台回发，规避 15s Webhook 超时），**运行 H5 和 WhatsApp 默认路径都不需要 Redis**。

```mermaid
flowchart TD
    H5["H5 网页端 /app<br/>30 种语言 · 思考开关 · 本地缓存"] --> API1["/api/v1/*<br/>JWT 鉴权 · 游客限额"]
    WA["WhatsApp 用户"] --> API2["/webhook<br/>Twilio 签名校验"]
    API1 --> BG["FastAPI BackgroundTasks"]
    API2 -->|图片预扣配额异步处理| BG
    API2 -->|文本指令同步响应| TW["同步 TwiML 回复"]
    TW --> WA
    BG --> ENG["ai_engine<br/>多后端降级 · 图片压缩 · Schema 约束"]
    ENG --> DB[("SQLite WAL<br/>用户档案 · 菜单历史 · 原子配额")]
    BG -->|"成功 / 失败退配额"| DB
    BG -->|报告推送| WA
    DB -->|任务状态与 JSON 报告| API1
```

### 技术栈与目录

- **后端**：FastAPI · Pydantic v2 · `google-genai`（async）· `httpx` · Pillow · SQLite (WAL) · JWT · Twilio SDK
- **视觉后端**：ModelScope（OpenAI 兼容）· SenseNova · Google Gemini
- **前端**：零构建依赖单页 H5（`web/index.html` + `web/i18n.js`），PWA 图标与 Web Manifest

| 路径 | 职责 |
|---|---|
| `main.py` | FastAPI 入口、lifespan、CORS、H5 页面/i18n/图标路由 |
| `ai_engine.py` | 多后端视觉推理、思考档位、Schema 精简、降级链与错误分类 |
| `routers/` | `webhook.py`（WhatsApp）、`mobile.py`（H5/移动端）、`admin.py`（后台）、`public.py` |
| `services/` | 点单/过敏话术分离生成、菜品背景故事、用户合并绑定、共享持久化 |
| `database.py` | SQLite WAL、原子限额预扣与退还、动态 SQL 列白名单 |
| `web/` | H5 单页应用、30 语言 `i18n.js`、A1 图标与 PWA manifest |
| `verify_bot.py` | 全量测试集（强制 100% 行与分支覆盖门禁） |

> `worker.py`（arq + Redis）为早期队列模式保留；默认 API 进程使用 `BackgroundTasks`，无需单独部署 worker 或 Redis。

<a id="quickstart"></a>
## 🚀 快速开始

**前置要求**：Python **3.12+**、包管理器 [**uv**](https://docs.astral.sh/uv/)。

### 方式 A：本地启动（体验 H5 网页端，30 秒跑起来）

**1. 同步依赖**
```bash
uv sync --dev
```

**2. 配置 `.env`**
```bash
cp .env.example .env
```
打开 `.env`，按下面说明修改几项即可：
- 使用 ModelScope（推荐，免费额度友好）：设 `VISION_PROVIDER=modelscope`，填入 `MODELSCOPE_API_KEY`（**不需要填 `GEMINI_API_KEY`**）。
- Twilio 三项为启动必填：只测 H5 网页端保留 `.env.example` 默认占位即可；接 WhatsApp 时再换真实 Twilio Sandbox 凭据。
- `JWT_SECRET` 与 `ADMIN_JWT_SECRET` 填两个**互不相同**的随机值，可用以下命令生成（运行两次）：
  ```bash
  openssl rand -hex 32
  ```

**3. 启动并打开浏览器**
```bash
uv run uvicorn main:app --host 0.0.0.0 --port 8000
```
- 📱 H5 界面：**<http://localhost:8000/app>**
- 📚 Swagger API 文档：**<http://localhost:8000/docs>**

### 方式 B：Docker Compose 一键启动

准备好 `.env`（`DB_PATH` 由 compose 统一设为 `/app/runtime/profiles.db`，SQLite 持久化在宿主机 `./runtime/` 目录）：

```bash
docker compose up --build
```
启动后访问 **<http://localhost:8000/app>**。

### 接入 WhatsApp（Twilio）

1. 在 Twilio Console 获取 `Account SID`、`Auth Token`，加入 WhatsApp Sandbox（或绑定自有 Sender）。
2. 用 ngrok 或自有域名将服务暴露为 HTTPS，在 Twilio 后台将 **When a message comes in** 设为 `https://<你的域名>/webhook`（POST）。
3. `.env` 中设置 `PUBLIC_BASE_URL` 为该公网地址（保证 Twilio 签名校验 URL 正确），保持 `VALIDATE_TWILIO_SIGNATURE=True` 并重启。
4. 详细图文指南见 [Twilio WhatsApp 配置指南](docs/03-setup/twilio-whatsapp-guide.md)。

<details>
<summary><b>🌐 中国大陆网络与代理设置</b></summary>

- Gemini SDK 通过 `ai_engine._build_http_options()` 读取标准环境变量 `HTTPS_PROXY` / `ALL_PROXY`（httpx 代理）。
- ModelScope（`api-inference.modelscope.cn`）与商汤国内可直接访问，通常无需代理。
- 使用 Clash Verge 等本地代理时，可设 `HTTPS_PROXY=http://127.0.0.1:7897`（端口以你的软件为准）；Docker 容器内需使用 `http://host.docker.internal:7897` 并在代理软件中开启「允许局域网连接」。
</details>

<a id="config"></a>
## ⚙️ 常用环境变量

| 变量 | 默认值 | 说明 |
|---|---|---|
| `VISION_PROVIDER` | `gemini`（推荐设 `modelscope`） | 首选视觉后端：`modelscope` / `sensenova` / `gemini` |
| `MODELSCOPE_API_KEY` | 空 | 使用 ModelScope 后端时必填 |
| `MODELSCOPE_MODEL` | `deepseek-ai/DeepSeek-V4.1-Flash-1017` | ModelScope 默认模型 |
| `MODELSCOPE_ENABLE_THINKING` | `true` | ModelScope 服务器默认思考模式（用户 H5 选择可覆盖） |
| `SENSENOVA_API_KEY` / `SENSENOVA_MODEL` | 空 / `sensenova-6.9-flash` | 商汤后端密钥与模型 |
| `GEMINI_API_KEY` / `GEMINI_MODEL` | 空 / `gemini-3-flash-preview` | Gemini 密钥与模型（留空时自动跳过 Gemini 路径） |
| `TWILIO_ACCOUNT_SID` / `TWILIO_AUTH_TOKEN` / `TWILIO_NUMBER` | — | **启动必填**（仅本地测 H5 可用占位值） |
| `JWT_SECRET` / `ADMIN_JWT_SECRET` | — | H5 登录与后台登录密钥，**必须不同**（生成：`openssl rand -hex 32`） |
| `DAILY_LIMIT` | `20` | 每用户每日免费识别次数 |
| `DB_PATH` | `profiles.db` | SQLite 数据库路径（WAL 模式） |
| `VALIDATE_TWILIO_SIGNATURE` | `True` | Twilio 签名校验开关，生产必须为 `True` |
| `CORS_ORIGINS` | 空（仅允许 localhost） | 生产跨域白名单（逗号分隔多个域名） |
| `ADMIN_DEFAULT_EMAIL` / `ADMIN_DEFAULT_PASSWORD` | 空 | 种子超管初始化账号，留空则不创建 |

完整环境变量及说明见 [`.env.example`](.env.example)。

<a id="testing"></a>
## ✅ 测试与工程质量

项目坚持严格的自动化测试与质量门禁：

```bash
# 全量测试 + 覆盖率（强制 100% 行覆盖与 100% 分支覆盖）
uv run pytest verify_bot.py --cov --cov-report=term-missing

# 静态检查
uv run ruff check .
uv run mypy .

# 依赖安全审计（CI 硬门禁）
uv audit --preview-features audit-command --ignore-until-fixed GHSA-rr9w-vmjp-9cg9

# 前端 DOM / i18n / 交互行为测试（需 Node.js）
node scripts/dom-test-i18n.mjs
node scripts/dom-test-allergen.mjs
node scripts/dom-test-loading.mjs
```

- **100% 行 + 分支覆盖门禁**：`pyproject.toml` 设置 `branch = true`、`fail_under = 100`，测试脚本与离线脚本不计入分母；
- **全离线测试**：所有 AI 与外部 HTTP 调用均使用 mock，数据库使用独立临时 SQLite，不消耗真实模型配额；
- **CI 硬门禁**：每次 PR 必须通过 `ruff`、`mypy`、依赖漏洞审计 `uv audit` 与覆盖率检查才能合并（`main` 分支已启用分支保护）。

<a id="english"></a>
<details>
<summary><b>🇬🇧 English Overview & Quickstart</b></summary>
<br/>

### What is Travel Menu Bot?

**Travel Menu Bot (看菜单)** is an open-source AI menu translator and allergen safety assistant built for travelers in Southeast Asia (Thailand, Indonesia, Vietnam, etc.) and beyond. It runs both as a **WhatsApp bot** and as a ready-to-use **mobile web app (`/app`)**.

Instead of translating menu text literally, it reasons about **hidden ingredients** in regional cuisine — fish sauce (`nam pla`), shrimp paste (`kapi` / `terasi`), peanut oil, coconut milk, nuts and dairy — and classifies each dish as **Safe / Caution / Unsafe** against your personal allergen profile.

### Key Features

- **Full-menu OCR & translation** (2400px preprocessing, no top-N dish cap, currency conversion).
- **Hidden-ingredient & allergen risk alerts** with explicit allergen tags.
- **Multi-provider vision failover**: ModelScope (`DeepSeek-V4.1-Flash-1017`) → SenseNova (`sensenova-6.9-flash`) → ModelScope (`Qwen4-35B-A3B`) → Gemini, with automatic quota refunds on failure.
- **Four thinking levels** on ModelScope (auto / fast off / light reasoning / full reasoning).
- **Separated waiter phrases**: short local-language ordering phrases with transliteration + a collapsible allergen-avoidance card.
- **Dish lore & 30-language UI**: 5-section dish stories and localized UI strings.

### Quickstart (local web app)

Requires Python 3.12+ and [uv](https://docs.astral.sh/uv/).

```bash
# 1. Install dependencies
uv sync --dev

# 2. Create .env from template
cp .env.example .env
# Edit .env:
#   VISION_PROVIDER=modelscope
#   MODELSCOPE_API_KEY=<your ModelScope token>   (or configure GEMINI_API_KEY / SENSENOVA_API_KEY)
#   Keep default Twilio placeholders for local web-only testing.
#   Set JWT_SECRET and ADMIN_JWT_SECRET to two DIFFERENT random values:
#   openssl rand -hex 32

# 3. Run the server
uv run uvicorn main:app --host 0.0.0.0 --port 8000
```

Open **http://localhost:8000/app** (or **http://localhost:8000/docs** for API docs). Docker users can run `docker compose up --build` after preparing `.env`.

### Tests

```bash
uv run pytest verify_bot.py --cov   # Enforced 100% line & branch coverage on product code
uv run ruff check .
uv run mypy .
```

</details>

## 🗺️ 路线图（Roadmap）

- [ ] H5 口味偏好入口（不吃香菜 / 偏爱酸辣等 `dislike` / `like`）接入视觉分析提示词（后端已支持参数）；
- [ ] 扩充多语种真实菜单评测样本库，持续对比候选视觉模型的过敏原召回率与延迟；
- [ ] 跟踪 ModelScope 新一代视觉模型可用性，按实测召回与稳定性迭代默认模型。

## 🤝 贡献与支持

欢迎提交 Issue 反馈使用体验、菜单漏报案例或新功能建议，也欢迎提交 Pull Request：

1. Fork 本仓库并从最新 `main` 创建特性分支；
2. 保持改动聚焦，为新逻辑补充真实离线测试（注意 **100% 行与分支覆盖率门禁**）；
3. 本地通过 `pytest --cov`、`ruff` 与 `mypy` 后提交 PR，CI 通过后即可合并。

如果发现安全漏洞，请按 [SECURITY.md](SECURITY.md) 通过 GitHub 私密漏洞报告提交，不要在公开 Issue 中披露细节或真实密钥。

---

### ⚠️ 免责声明

本项目提供的食材推断与过敏原标注基于 AI 对菜单文本和菜系常识的分析，**仅供旅行点餐辅助参考，不构成医疗或营养建议**。隐性配方与交叉污染因餐厅做法而异，严重过敏者请务必在点餐时向餐厅工作人员当面确认，并随身携带必要的急救药物。

<div align="center">

基于 [Apache License 2.0](LICENSE) 开源 · 作者 [Haining Yu (`Golden0Voyager`)](https://github.com/Golden0Voyager)

如果这个项目对你的旅行有帮助，欢迎点一颗 ⭐ Star！

</div>
