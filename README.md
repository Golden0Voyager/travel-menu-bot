# travel-menu-bot · 看菜单（旅行菜单翻译与过敏原研判助手）

> AI menu photo translation and allergen safety assistant — works on WhatsApp and H5 web, with multi-provider vision failover and local-language waiter phrases.

[![CI](https://github.com/Golden0Voyager/travel-menu-bot/actions/workflows/ci.yml/badge.svg)](https://github.com/Golden0Voyager/travel-menu-bot/actions/workflows/ci.yml)
[![License: Apache-2.0](https://img.shields.io/badge/License-Apache%202.0-blue.svg)](LICENSE)
![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB.svg)

拍下外文菜单照片，几秒内返回：**原文/译文对照、隐藏食材推断、过敏原分级标注（安全 / 注意 / 慎点）、本地语言点单话术与独立过敏规避卡**。

主打海外与东南亚旅行场景（泰语、印尼语、越南语等多语种菜单），既能当 **WhatsApp 机器人** 用，也有开箱即用的 **H5 手机网页端（`/app`）**。

## 界面预览

<p align="center">
  <img src="docs/assets/h5-home-mobile.png" alt="H5 首页 · 拍照识别" width="280" />
  <img src="docs/assets/h5-result-mobile.png" alt="H5 菜单识别结果与过敏原提示" width="280" />
</p>

## 核心功能

- **全菜单高分辨率识别**：不截断菜品数量（扫描全部分栏/页面），默认 2400px 图像预处理，自动识别菜品编号、价格并换算汇率。
- **隐性食材与过敏原预警**：结合菜系常识推断鱼露（`nam pla`）、虾酱（`kapi` / `terasi`）、花生碎、椰浆、坚果油、乳制品等隐性过敏原，按用户过敏原档案标注 `safe` / `caution` / `unsafe`。
- **多视觉后端自动降级（Failover）**：
  - 推荐主链：`ModelScope DeepSeek-V4.1-Flash-1017` → `SenseNova sensenova-6.9-flash` → `ModelScope Qwen4-35B-A3B` → `Gemini`（在 H5 手动选主模型时，手动选择始终排第一，其余候选去重跟进）。
  - 429 日配额耗尽不原地空等、直接切下一后端；降级链带总时间预算，避免前端超时后后端还在空跑。
  - 解析失败的任务标记为 `failed` 并**原子退还会话预扣的每日配额**。
- **思考模式四档可调（H5 调试设置）**：跟随服务器默认 / 快速·关闭思考 / 轻思考·精简推理 / 标准思考·完整推理（默认开启完整思考；仅对 ModelScope 生效，浏览器本地记忆）。
- **纯点单话术与过敏原话术分离**：
  - 点单话术：当地语言 + 注音 + 英文 + 界面语言多行对照直接展示，复制/念给店员都方便；
  - 过敏原规避话术：独立折叠卡默认收起（无过敏原时不显示），明确列出需避开的食材；话术结果前端缓存，二次展开秒出。
- **菜品背景故事（5 段式）**：食材与常见做法、历史起源、地域差异、文化背景、旅客小贴士，支持主备后端切换。
- **30 种界面语言**：H5 与后端消息多语言 i18n；PWA 图标、Apple touch icon、`favicon` 全套内置。
- **安全与配额**：Twilio 签名校验、JWT 双密钥隔离（Admin 密钥强制独立）、SQL 动态列名白名单、SQLite `BEGIN IMMEDIATE` 原子限额与失败退还。

## 支持的视觉后端

| `VISION_PROVIDER` | 说明 | 所需密钥 | 备注 |
|---|---|---|---|
| `modelscope`（推荐） | ModelScope 魔搭 OpenAI 兼容接口，默认 `deepseek-ai/DeepSeek-V4.1-Flash-1017` | `MODELSCOPE_API_KEY` | 支持思考模式开关；不配 Gemini Key 也能独立运行 |
| `sensenova` | 商汤 SenseNova，默认 `sensenova-6.9-flash` | `SENSENOVA_API_KEY` | 过敏原召回表现出色 |
| `gemini`（默认） | Google Gemini，默认 `gemini-3-flash-preview` | `GEMINI_API_KEY` | 免费层有每日配额限制，适合作为兜底 |

> 只要配置了对应后端的 Key，自动降级链会在当前后端失败（限流、超时、解析失败）时尝试其余已配置的后端。

## 架构概览

```
H5 浏览器 /app                WhatsApp 用户
     │                            │
     ▼                            ▼
/api/v1/menu/analyze         /webhook (Twilio 签名校验)
  JWT / 游客鉴权               文本: 直接处理 (onboarding / 设置)
     │                         图片: 限额预扣 → BackgroundTasks → TwiML ACK
     ▼                            ▼
FastAPI BackgroundTasks  ────────┴──── 后台异步调用 ai_engine
                                     ├─ ModelScope (默认思考/可切档) ─┐
                                     ├─ SenseNova                   ├─ 失败按序降级 + 预算控制
                                     ├─ ModelScope Qwen4            │
                                     └─ Gemini                      ▼
                                                          解析 VisualReport / MenuReport
                                                                  │
                                          ┌───────────────────────┼───────────────────────┐
                                          ▼                       ▼                       ▼
                                   SQLite (WAL) 存档        H5 轮询 JSON 报告       Twilio 消息回发
                                   (成功扣次/失败退还)      (原生卡片渲染)         (长消息自动切分)
```

- 默认 API 进程内使用 FastAPI `BackgroundTasks` 处理异步图片任务，**运行 H5 和 WhatsApp 都不强制依赖 Redis**。
- `worker.py`（arq + Redis）为早期队列模式保留，仅在手动部署独立 arq worker 时需要 Redis。

### 目录结构

| 路径 | 职责 |
|---|---|
| `main.py` | FastAPI 入口、lifespan、CORS、H5 静态资源与图标路由 |
| `ai_engine.py` | 多后端视觉/菜单推理、Schema 精简、思考档位、降级链与友好错误分类 |
| `routers/` | `webhook.py`（WhatsApp）、`mobile.py`（H5/移动端 API）、`admin.py`（管理后台 API）、`public.py` |
| `services/` | 话术生成（纯点单/过敏卡分离）、菜品背景、用户合并绑定、推送、共享持久化 |
| `database.py` | SQLite WAL、用户档案、原子配额预扣与退还、动态 SQL 列白名单 |
| `web/` | 无构建依赖的 H5 单页应用（`index.html` + 30 语言 `i18n.js` + PWA 图标） |
| `verify_bot.py` | 全量测试集（行覆盖与分支覆盖 100% 门禁） |

## 快速开始

### 前置要求
- Python **3.12+**
- 包管理器 [**uv**](https://docs.astral.sh/uv/)（推荐；不使用 pip 管理本项目）

### 方式 A：本地运行（体验 H5 网页端，最快）

1. 安装依赖：
   ```bash
   uv sync --dev
   ```
2. 准备配置：
   ```bash
   cp .env.example .env
   ```
   编辑 `.env`：
   - 想用 ModelScope：设 `VISION_PROVIDER=modelscope`，填 `MODELSCOPE_API_KEY`（`GEMINI_API_KEY` 可留空）。
   - Twilio 三项为启动必填占位（仅本地测 H5 可填 `.env.example` 默认值；接 WhatsApp 时换成真实 Twilio Sandbox 凭据）。
   - 设置两个**不同**的随机密钥：`JWT_SECRET` 和 `ADMIN_JWT_SECRET`（生成命令：`openssl rand -hex 32`）。
3. 启动服务并打开网页：
   ```bash
   uv run uvicorn main:app --host 0.0.0.0 --port 8000
   ```
   - H5 界面：<http://localhost:8000/app>
   - 交互式 API 文档（Swagger）：<http://localhost:8000/docs>

### 方式 B：Docker Compose 一键启动

1. 按上面方式准备好 `.env`（注意 `.env` 中 `DB_PATH` 会被 compose 的 `DB_PATH=/app/runtime/profiles.db` 覆盖，数据库持久化在宿主机 `./runtime/` 目录）。
2. 构建并启动：
   ```bash
   docker compose up --build
   ```
3. 访问 <http://localhost:8000/app>。

### 接入 WhatsApp（Twilio）

1. 在 Twilio Console 获取 `Account SID`、`Auth Token`，并加入 WhatsApp Sandbox（或自有 WhatsApp Sender）。
2. 将服务通过 ngrok 或公网域名暴露出来，在 Twilio WhatsApp Sandbox 设置里把 **When a message comes in** 配为 `https://<你的域名>/webhook`（HTTP POST）。
3. 使用 ngrok 时把公网地址填入 `.env` 的 `PUBLIC_BASE_URL`（保证 Twilio 签名校验 URL 计算准确），保持 `VALIDATE_TWILIO_SIGNATURE=True`。
4. 详细步骤与图文说明见 [docs/03-setup/twilio-whatsapp-guide.md](docs/03-setup/twilio-whatsapp-guide.md)。

### 网络代理（中国大陆访问海外 API）

- Gemini SDK 通过 `ai_engine._build_http_options()` 读取标准环境变量 `HTTPS_PROXY` / `ALL_PROXY`（httpx 注入代理）。
- ModelScope（`api-inference.modelscope.cn`）与商汤国内可直接访问，一般无需代理。
- 如果使用 Clash Verge 等本地代理，可设置 `HTTPS_PROXY=http://127.0.0.1:7897`（端口以你的代理软件为准）；Docker 容器内请使用 `http://host.docker.internal:7897` 并开启代理软件的「允许局域网连接」。

## 主要环境变量

| 变量 | 默认 / 示例 | 说明 |
|---|---|---|
| `VISION_PROVIDER` | `gemini`（推荐设 `modelscope`） | 首选视觉后端：`modelscope` / `sensenova` / `gemini` |
| `MODELSCOPE_API_KEY` | 空 | 使用 ModelScope 后端时必填 |
| `MODELSCOPE_MODEL` | `deepseek-ai/DeepSeek-V4.1-Flash-1017` | ModelScope 默认模型 ID |
| `MODELSCOPE_ENABLE_THINKING` | `true` | ModelScope 默认是否开启完整思考（H5 用户可在本机覆盖） |
| `SENSENOVA_API_KEY` / `SENSENOVA_MODEL` | 空 / `sensenova-6.9-flash` | 商汤后端密钥与默认模型 |
| `GEMINI_API_KEY` / `GEMINI_MODEL` | 空 / `gemini-3-flash-preview` | Gemini 密钥与模型（`gemini_api_key` 未配置时自动跳过 Gemini） |
| `TWILIO_ACCOUNT_SID` / `TWILIO_AUTH_TOKEN` / `TWILIO_NUMBER` | — | **启动必填**（Twilio 凭据与 WhatsApp 号码） |
| `JWT_SECRET` / `ADMIN_JWT_SECRET` | — | H5/移动端 JWT 与后台 JWT 密钥，**两者必须不同**（生成：`openssl rand -hex 32`） |
| `DAILY_LIMIT` | `20` | 每用户每日免费分析次数 |
| `DB_PATH` | `profiles.db` | SQLite 数据库路径（WAL 模式） |
| `VALIDATE_TWILIO_SIGNATURE` | `True` | 生产必须 `True` |
| `PUBLIC_BASE_URL` | 空 | 公网访问基地址（ngrok 场景推荐配置） |
| `CORS_ORIGINS` | 空（仅允许 localhost） | 浏览器跨域白名单，逗号分隔多个生产域名 |
| `ADMIN_DEFAULT_EMAIL` / `ADMIN_DEFAULT_PASSWORD` | 空 | 仅在管理员表为空时用于初始化种子超管；留空不创建 |

完整列表见 [`.env.example`](.env.example)。

## 测试与质量

```bash
# 全量测试 + 覆盖率（强制 100% 行覆盖与分支覆盖门槛）
uv run pytest verify_bot.py --cov --cov-report=term-missing

# 代码风格与类型检查
uv run ruff check .
uv run mypy .

# H5 前端 DOM/i18n/折叠交互测试（需 Node.js）
node scripts/dom-test-i18n.mjs
node scripts/dom-test-allergen.mjs
node scripts/dom-test-loading.mjs
```

测试设计说明：测试全部离线运行（mock 外部 HTTP 与 AI 调用、独立临时 SQLite），`pyproject.toml` 中通过 `[tool.coverage.run]` 的 `omit` 只统计产品代码，不统计测试脚本与离线脚本。

## 贡献与安全

- 欢迎通过 Issue 和 Pull Request 反馈问题；CI 会自动执行 `ruff`、`mypy`、安全扫描、依赖审计与覆盖率门禁。
- 安全漏洞请按 [SECURITY.md](SECURITY.md) 私下报告，不要在公开 Issue 粘贴任何真实密钥。

## License

本项目基于 [Apache License 2.0](LICENSE) 开源。

---

- **Author**: Haining Yu (`Golden0Voyager`)
