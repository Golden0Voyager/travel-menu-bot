## ⚠️ 环境约束（强制）

- **包管理器**：`uv`（禁止 `pip` / `python -m pip`；本地同步开发依赖用 `uv sync --dev`）
- **运行脚本**：`uv run python <script>.py`（禁止直接 `python` 全局解释器）

# CLAUDE.md

本文件为在本仓库工作的 AI 编程助手提供项目指南。

## 项目简介

旅行菜单拍照翻译 + 过敏原研判助手（WhatsApp 机器人 + H5 网页端 `/app`）。用户发送外文菜单照片，视觉模型完成 OCR → 翻译 → 隐性食材推断 → 过敏原标注，并生成「纯点单话术 + 独立折叠过敏规避卡」。主打东南亚（泰国/印尼/越南等）多语种菜单场景。

## 常用命令

```bash
# 同步依赖（推荐）
uv sync --dev

# 运行全量测试（强制 100% 行覆盖 + 100% 分支覆盖）
uv run pytest verify_bot.py --cov

# 运行单个测试
uv run pytest verify_bot.py::test_onboarding_allergy_setup -v

# 代码检查
uv run ruff check .
uv run mypy .

# 依赖审计（CI 硬门禁）
uv audit --preview-features audit-command --ignore-until-fixed GHSA-rr9w-vmjp-9cg9

# H5 前端 DOM 测试（Node.js）
node scripts/dom-test-i18n.mjs
node scripts/dom-test-allergen.mjs
node scripts/dom-test-loading.mjs

# 本地启动 API（同时服务 H5 与 WhatsApp Webhook）
uv run uvicorn main:app --host 0.0.0.0 --port 8000

# Docker 一键启动
docker compose up --build

# 手动测试 AI 引擎
uv run python ai_engine.py <image_path> [allergens]
```

## 架构

单 FastAPI 进程通过 `BackgroundTasks` 异步处理图片任务（Twilio 15s Webhook 超时通过先回 TwiML ACK 再后台回发规避），**默认链路无需 Redis/arq**：

```
WhatsApp → Twilio → FastAPI /webhook (routers/webhook.py)
                      ├─ 文本: onboarding / 设置过敏原与偏好 → TwiML 同步响应
                      └─ 图片: 限额预扣 → BackgroundTasks → TwiML ACK → 完成后 Twilio 回发

H5 /app → /api/v1/menu/analyze (routers/mobile.py, JWT 鉴权)
            └─ BackgroundTasks → 前端按 800ms 间隔轮询 /menu/analyze/{task_id}
```

### 核心模块职责

| 文件 | 职责 |
|---|---|
| `main.py` | FastAPI 入口、lifespan、CORS、H5 静态页面/i18n/图标路由 |
| `routers/` | `webhook.py`（Twilio 签名校验与消息路由）、`mobile.py`（H5 任务与话术/背景接口）、`admin.py`（管理后台）、`public.py` |
| `ai_engine.py` | 多后端视觉分析（ModelScope / SenseNova / Gemini）、PIL 图片压缩（默认最长边 2400px）、思考模式档位、Schema 精简、降级链与错误友好提示 |
| `services/phrase_generator.py` | 三语/四语对照点单话术（`local_text` 纯点单）与独立 `allergy_card`（过敏规避）生成与降级 |
| `dish_lore.py` | 菜品背景 5 段式文化故事生成，ModelScope / Gemini 自动切换 |
| `database.py` | SQLite WAL 模式、原子限额预扣与失败退还、`user_profiles` 等动态 SQL 列白名单 |
| `config.py` | Pydantic BaseSettings 集中配置（读取环境变量与 `.env`） |

### 关键设计决策

- **默认视觉降级链**：`ModelScope DeepSeek-V4.1-Flash-1017 → SenseNova sensenova-6.9-flash → ModelScope Qwen4-35B-A3B → Gemini gemini-3-flash-preview`。用户在 H5 手动指定主选模型/后端时主选排第一（去重）。
- **思考模式三档内部表示**：`off`（`chat_template_kwargs.enable_thinking=False`）、`light`（思考开启 + 精简推理篇幅提示词，因平台静默忽略 `reasoning_effort`/`thinking_budget`）、`on`（完整思考）；服务器默认由 `MODELSCOPE_ENABLE_THINKING`（默认 `True`）决定，仅对 ModelScope 生效。
- **ModelScope `max_tokens` 按模型映射**：不同模型输出上限不同（如 262144 / 131072 / 32768），统一走 `_modelscope_max_tokens()`，不要硬编码一刀切。
- **JWT 双密钥隔离**：`ADMIN_JWT_SECRET` 必填且必须与 `JWT_SECRET` 不同；`JWT_SECRET` 未配置时 JWT 函数直接报错。
- **配额原子性**：SQLite `BEGIN IMMEDIATE` 内跨天重置 + 预扣；AI 分析失败标 `failed` 并调用 `refund_usage_by_id` 原子退还。
- **Twilio SDK 非阻塞**：同步 `twilio.messages.create` 通过 `asyncio.to_thread()` 调用；长消息按 `_TWILIO_MSG_LIMIT` 自动切分。

## 测试与 CI 门禁

- 测试集中在 `verify_bot.py`（pytest 配置 `python_files = ["verify_bot.py", "test_*.py"]`）。
- **覆盖率门禁为 100%（行 + 分支）**：`pyproject.toml` 配置 `branch = true`、`fail_under = 100`，`[tool.coverage.run].omit` 排除测试脚本和 `scripts/`。修改产品代码新增分支时必须补真实离线测试。
- CI 顺序：`ruff check .` → `mypy .` → `bandit`（可见性提示）→ `uv audit`（硬门禁，禁止 `|| true`）→ `pytest verify_bot.py --cov`。
- 本地跑测试建议清除 shell 中的真实 Key 或用干净环境变量（如 `env -u MODELSCOPE_API_KEY -u SENSENOVA_API_KEY uv run pytest verify_bot.py --cov`），避免 `.env`/shell 的真实 Key 让未 mock 干净的路径意外发起真实网络调用。

## 主要环境变量

必填（启动校验）：`TWILIO_ACCOUNT_SID`、`TWILIO_AUTH_TOKEN`、`TWILIO_NUMBER`（仅用 H5 本地调试也可填占位）。
按后端需要：`MODELSCOPE_API_KEY`（ModelScope）、`SENSENOVA_API_KEY`（商汤）、`GEMINI_API_KEY`（Gemini，可选）。
安全建议配置：`JWT_SECRET`、`ADMIN_JWT_SECRET`（不同随机值）；其余见 `.env.example`。
