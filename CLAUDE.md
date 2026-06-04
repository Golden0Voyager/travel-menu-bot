## ⚠️ 环境约束（强制）

- **包管理器**：`uv pip install <pkg>`（禁止 `pip` / `python -m pip`）
- **运行脚本**：`uv run python <script>.py`（禁止直接 `python`）

---

# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## 项目简介

WhatsApp 菜单翻译 + 过敏原研判机器人。用户发送外文菜单照片，Gemini 3 Flash 完成 OCR → 翻译 → 隐性食材推断 → 过敏原标注，10-15 秒内通过 WhatsApp 返回结构化报告。主打印度尼西亚/东南亚旅行场景。

## 常用命令

```bash
uv pip install -e ".[dev]"

# 运行测试
.venv/bin/pytest verify_bot.py -v --tb=short
# 运行单个测试
.venv/bin/pytest verify_bot.py::test_onboarding_allergy_setup -v

# 本地启动（需要 Redis 运行中 + .env 配好）
uvicorn main:app --host 0.0.0.0 --port 8000       # API 进程
arq worker.WorkerSettings                           # Worker 进程

# Docker 一键启动（推荐）
docker compose up --build

# 手动测试 AI 引擎
python ai_engine.py <image_path> [allergens]
```

## 架构

三进程架构，通过 Redis (arq) 解耦 Twilio 15s Webhook 超时限制：

```
WhatsApp → Twilio → FastAPI /webhook (main.py)
                      ├─ 文本: 直接处理（onboarding / 设置过敏原）→ TwiML 响应
                      └─ 图片: 限额检查 → enqueue_job → TwiML ACK("正在解析...")
                                                ↓
                                          Redis (arq queue)
                                                ↓
                                          Worker (worker.py)
                                            1. aiohttp 下载 Twilio media (BasicAuth)
                                            2. ai_engine 调 Gemini async
                                            3. asyncio.to_thread 发 Twilio 消息
```

### 核心模块职责

| 文件 | 职责 |
|---|---|
| `main.py` | FastAPI 入口，Webhook 路由，Twilio 签名校验（`verify_twilio_signature` 依赖），lifespan 管理 Redis 连接池 |
| `worker.py` | arq WorkerSettings，`analyze_menu` 任务（下载→推理→回发），失败后 max_tries=3 重试，最终失败通知用户 |
| `ai_engine.py` | Gemini 客户端（`google-genai` 新 SDK async），PIL 图片压缩（最长边 1024px），system prompt 构建，错误分类返回用户友好提示 |
| `database.py` | SQLite WAL 模式，`check_and_reserve_usage` 原子限额（BEGIN IMMEDIATE 事务内跨天重置+判断+自增） |
| `config.py` | Pydantic BaseSettings 集中配置，启动即校验必填环境变量，读 `.env` |
| `logging_conf.py` | 统一日志格式，抑制 aiohttp/httpx 噪音 |

### 关键设计决策

- **Twilio 同步 SDK 不阻塞事件循环**：`asyncio.to_thread()` 包装 `twilio.messages.create`
- **中国大陆代理**：`ai_engine._build_http_options()` 读 `HTTPS_PROXY`/`ALL_PROXY` 注入 httpx 的 sync+async client；worker 的 aiohttp 用 `trust_env=True`
- **签名校验 URL 构造**：优先用 `PUBLIC_BASE_URL`（ngrok 场景），否则从 request 推断
- **限额原子性**：SQLite `BEGIN IMMEDIATE` 事务保证并发安全，`last_reset_date` 字段实现跨天自动重置

## 测试约定

- 测试文件：`verify_bot.py`（非标准 `test_` 前缀，但 pytest 能发现 `test_` 函数）
- 环境变量在测试文件顶部通过 `os.environ.setdefault` 设置占位值
- `client` fixture：独立 tmp SQLite + monkeypatch `main.create_pool` 返回 `MagicMock` 避免连真 Redis
- `signed_client` fixture：开启签名校验 + 固定 `public_base_url=http://testserver`
- 响应解析：`html.unescape(resp.text)` 因为 TwiML XML 会转义中文

## 环境变量

必填：`GEMINI_API_KEY`, `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_NUMBER`
可选（有默认值）：`REDIS_URL`, `DAILY_LIMIT`, `LOG_LEVEL`, `DB_PATH`, `GEMINI_MODEL`, `VALIDATE_TWILIO_SIGNATURE`, `PUBLIC_BASE_URL`

参考 `.env.example`。
