# 2026-12-24 Gemini Free Tier 实测与 Hoody 部署记录

## 1. 本次合并与部署内容

- **PR #31 (`feat/h5-dish-lore`)**：`main` 合并提交后为 PR #32 一并发布。
  - H5 `/api/v1/dishes/{session_id}/{seq}/lore` 改为调用顶层异步 `dish_lore.generate_dish_lore`（完整 5 段式）。
  - 删除占位 `services/dish_lore.py`；`dish_lore.py` 按 `VISION_PROVIDER` 优先后端并在失败时自动切换。
  - 语言解析顺序 `lang` → `ui_language` → `target_language` → `zh`，均校验 `supported_languages`。
  - H5 菜品卡片内联展开，带 loading、错误重试、404 不可用态（不重试）、按菜品+语言缓存、45 秒超时、
    安全 `*bold*`/`_italic_` 渲染、滚动避开底部 tabbar、30 语言 i18n。
- **PR #32 (`feat/menu-full-recall`)**：合并到 `main` 的 merge commit 为 `be77c8f`。
  - 提示词移除“只分析 top 10 道菜”，要求扫描所有 section / 分栏 / 页面并完整列出可见菜品。
  - 后端 `_MAX_IMAGE_DIM` 1024 → 2400；H5 `compress` 预压缩上限 1600 → 2400。
  - ModelScope `_call_modelscope_chat` 的 `max_tokens` 统一走 `_modelscope_max_tokens()` = `262144`（原 8192）。

## 2. Hoody 部署与备份

- 部署前核对服务器 `ai_engine.py`、`dish_lore.py`、`routers/mobile.py`、`services/dish_lore.py`、
  `web/i18n.js`、`web/index.html` 的 sha256，与本地 `303bdfc`（PR #29 部署版本）完全一致，无手工漂移。
- 采用服务器端 staging 目录先 `scp` 并二次校验 sha256，再原子 `mv` 覆盖。
- 备份（服务器本地时区 UTC）：
  - 代码：`/home/user/backups/travel_menu_bot-code.20261224-093920.tar.gz`（排除 `.env`、`.venv`、DB、`__pycache__`）
  - 数据库：`/home/user/backups/profiles.db.20261224-093920.bak`（SQLite online backup，`PRAGMA integrity_check` = `ok`）
- 覆盖文件：`ai_engine.py`、`dish_lore.py`、`routers/mobile.py`、`web/i18n.js`、`web/index.html`；
  删除线上残留 `services/dish_lore.py`。
- 重启 `supervisorctl restart travel-menu-bot-api`，新 pid `1060555`，状态 `RUNNING`。

### 冒烟结果
- `GET /healthz` → 200；`GET /app` → 200，含 `data-lore`（4 处）、`lore-slot`（4 处）、`var max = 2400;`（1 处），无 `var max = 1600;`。
- `GET /app/i18n.js` → 200，含 `dish_lore_show`（30 处）。
- `/openapi.json` 存在 `GET /api/v1/dishes/{session_id}/{seq}/lore`。
- 服务器运行时检查：`_MAX_IMAGE_DIM == 2400`、`max_tokens == 262144`、提示词无 `top 10`、stub 文件已删除。
- 启动日志正常：`knowledge base seeded: 166 dishes`、`exchange rates loaded: 30 currencies`、`Application startup complete.`
- 服务器真实调用 `ai_engine._call_modelscope_chat`（`deepseek-ai/DeepSeek-V4.1-Flash-1017`，`max_tokens=262144`）
  返回 `'OK'`，确认 ModelScope 接受 262144 输出上限。

## 3. Gemini Free Tier 探测（2026-12-24，本地 key）

### `models.list` 中存在且调用成功
- `gemini-3-flash-preview`：仍可调用，未下线。官方 deprecations 页显示 Preview（2025-12-17 发布），
  `Shutdown date: No shutdown date announced`，推荐替代 `gemini-3.6-flash`。
- `gemini-3.5-flash-lite`：2026-07-21 发布，No shutdown date announced。
- `gemini-3.1-flash-lite`：2026-05-07 发布，Shutdown `May 7, 2027`，推荐替代 `gemini-3.5-flash-lite`。
- `gemini-3.1-flash-lite-preview`：可调用，`model_version` 返回 `gemini-3.1-flash-lite`。
- `gemini-2.5-flash`：已 deprecated，官方文档说明请求自动路由到 `gemini-3.5-flash-lite`（实测 `model_version` 确为该模型）。

### 探测时返回 429（免费层 20 RPD 配额）或其他错误
- 429（`generate_content_free_tier_requests, limit: 20`）：
  `gemini-3.6-flash`、`gemini-3.8-flash`、`gemini-flash-latest`、`gemini-flash-lite-latest`、
  `gemini-3.1-pro-preview`、`gemini-4-carbon`、`gemini-4-neon`、`gemini-omni-1.2-flash`。
- `gemini-4-hydrogen`：503 UNAVAILABLE（high demand）。

### 合成菜单图小样本对比（`analyze_menu_with_allergens`, provider=gemini, target_lang=zh）
样本：`scripts/eval_samples/bangkok-noodles.png` 与 `phuket-seafood.png`，过敏原输入
`peanut, shellfish, fish, gluten, dairy, egg, soy`。

| 模型 | Bangkok Noodles | Phuket Seafood | 备注 |
|---|---|---|---|
| `gemini-3-flash-preview` | 7.7s，2 道菜，过敏原含 Egg/Fish/Mollusk/Soy/Wheat | 10.2s，2 道菜，过敏原含 Egg/Fish/Peanut/Shellfish/Soy | 两张隐藏过敏原均检出 |
| `gemini-3.5-flash-lite` | 3.3s，2 道菜，**漏 Mollusk**（Egg/Fish/Soy/Wheat） | 2.3s，2 道菜，过敏原齐全 | 延迟低，但有小样本漏报 |
| `gemini-3.1-flash-lite` | 2.0s，2 道菜，过敏原含 Mollusk，齐全 | **超时 >90s** | 稳定性与维护周期均不理想 |

结论：暂不替换默认 `GEMINI_MODEL=gemini-3-flash-preview`；待免费层配额重置后复测官方推荐升级目标
`gemini-3.6-flash`（以及 `gemini-3.8-flash`）。已设置 2026-12-25 15:00（+07:00，Asia/Bangkok）一次性提醒。
