# Brief: travel_menu_bot 本地优化（泰餐数据 / 识图模型 / 前端）

- 状态：待协调者确认后派单（NOT YET DISPATCHED）
- 日期：2026-12-07
- 背景：Hoody 服务器部署已停在第一阶段（代码、Redis 已就位，API/Worker 未启动），先做本地优化，完成后再重新评估部署。服务器快照是 2026-12-06 打包的本地代码，本 brief 的所有工作只在本地仓库，**不碰服务器**。

## 1. Goal & Exact Targets

- **Repository & Base**: `/Users/hainingyu/Code/travel_menu_bot`。派单前置条件（协调者先做）：当前工作区有未提交改动——`Dockerfile`、`main.py`、`models/schemas.py`、`routers/mobile.py`、`services/mobile_service.py`、`verify_bot.py` 已修改，`web/`、`docs/01-plan/`、`docs/02-design/features/travel-menu-bot.design.md`、`.smoke/` 未跟踪。执行者开工前必须用 `git status --short` 核对并把输出贴进报告首屏；与本 brief 快照不一致就停下来报告，不自行丢弃这些改动。远端 `origin/main` 为 `a9de4bd`。
- **Task A — 泰国菜数据收集**
  - 现状：`data/dishes.json` 共 55 条，泰国相关仅 9 条（`Thailand` 5、`Northern Thailand`/`Thailand/Laos`/`Southern` 各 1 等）。数据经 `knowledge_base.py` 的 `DishInfo`（字段：`id, name_local, name_en, name_zh, aliases, region, ingredients, allergens, allergens_conditional, is_halal, spice_level, tourist_friendly, notes`）、`load_knowledge_base()` 写入 SQLite，再由 `find_matching_dishes()` / `build_grounding_context()` 注入 `worker.py`/`main.py` 的提示词；`load_knowledge_base()` 对 `id`、`name_local` 是硬性读取，其他字段缺省。
  - 目标：新增泰国菜使泰国相关条目达到 **≥70 条**（新增约 61 条以上），现有 55 条不删不改（除非纠错并在报告说明）。覆盖矩阵须在报告中按维度汇总：地域（曼谷/中部、北部 Lanna、东北 Isan、南部、东部/西部）、类型（咖喱、汤、沙拉/凉拌、炒菜、面食、饭食、烤制、街头小吃、甜品饮料）、隐藏过敏原陷阱（虾酱、鱼露、碎花生、干虾、蚝油、蛋、椰浆相关误判等须在 `allergens`/`allergens_conditional` 正确标注）。
  - 格式：严格沿用现有 schema。`name_local` 用泰文原文，`aliases` 放入 RTGS 罗马音、常见英文菜单写法，`name_zh` 给常用中文名；过敏原标签只用已有标准化集合（`peanut, shellfish, dairy, gluten, soy, egg, fish, sesame, tree_nut`），条件性写 `allergens_conditional` 自由文本；`spice_level`、`tourist_friendly` 沿用现有取值范围。
  - 来源：每条菜的事实须可核查。JSON 本身没有来源字段，不要改 schema 硬塞；在 `docs/thai-dishes-sources.md` 建 `dish id → 来源 URL` 对照表（优先官方旅游局、米其林指南、权威食谱/食材资料，禁止博客软文当唯一来源），`notes` 只写自己 paraphrase 的短句，禁止整段复制任何指南原文。
  - 匹配质量：检查 `knowledge_base._tokenize()` / `find_matching_dishes()` 对泰文（无词间空格）、RTGS、英文别名的匹配效果；有缺口时做最小修正并加测试，不得为迁就数据改动数据库表结构。
- **Task B — 识图模型优化/更换评估**
  - 现状：`config.py` 的 `Settings.gemini_model` 默认 `gemini-3-flash-preview`；`ai_engine.py` 的 `_MAX_IMAGE_DIM=1024`、`_compress_image()`、`_build_system_prompt()`、`analyze_menu_with_allergens()`（约 294 行，`generate_content(model=settings.gemini_model)`）、`_build_visual_prompt()`、`analyze_visual()`（约 471 行）、`_main_cli()`；结构化输出契约是 `MenuReport`/`Dish`（含 `Allergen` 枚举）与 `DishReport`/`VisualReport`。
  - 工作：(1) 建离线评测 harness（新文件放 `scripts/eval_menu_vision.py` 或仓库既有约定位置）：固定样本集（泰国菜单图片或图片文件 + 期望菜名/翻译/过敏原标注），评分维度含菜名识别、翻译、过敏原召回（漏报隐藏过敏原记为严重失败）、结构化解析成功率、时延、token/成本估算；默认必须有 mock/dry-run 模式，全部既有 `verify_bot.py` 测试保持离线。(2) 预处理与提示词对比：最长边 1024 vs 1536/2048、JPEG 质量、提示词中泰国菜知识注入方式。(3) 候选模型：执行时到 Google 官方 AI 文档/定价页核实当时可用的 Gemini 模型（不要在代码里写死未经核实的型号名），最多评 3 个候选。
  - 决策规则：只有当候选在**过敏原召回不劣于基线**且综合评分胜出、时延/成本可接受时，才改 `config.py` 默认模型或 `ai_engine` 常量；否则只落地预处理/提示词改进并写明不换模型的证据。禁止改动 `MenuReport`/`Dish` 对外契约来迁就模型；如确需改契约schema 必须同步 `models/schemas.py`、前端渲染并全量测试，单独在报告里举证（默认不做）。
  - 真实 API 调用：仅当协调者通过执行进程的环境变量提供 Key 时才可跑 live 评测（样本上限 30 张、候选上限 3 个、超预算先报告估算）；禁止读取 `.env` 文件获取 Key（见第 2 节）。无 Key 时交付物是 harness + mock 测试 + 基于官方文档的选型建议，默认模型不动。
- **Task C — 前端界面设计**
  - 现状：`web/index.html` 是单文件移动网页（标题「看菜单 · 旅行翻译」，含拍照入口、菜品卡片、过敏原徽章、配额显示），调用 `routers/mobile.py` 的接口。Flutter 客户端在同级仓库 `travel_menu_app`，不在本任务范围。
  - 工作：只改 `web/index.html` 的界面与交互：手机优先的拍摄→解析→结果流程、加载/错误/空态、过敏原徽章不能只靠颜色（须配文字）、泰文长菜名换行与字体回退、深浅场景对比度、可点区域与无障碍标签。禁止新增重型前端依赖（单文件交付是既有约定，如需加库须举证）；禁止改接口路径和请求/响应字段（`models/schemas.py` 为契约权威），发现契约问题只报告不顺手改。
  - 验收材料：桌面与手机 viewport 各至少一张结果页截图（可用 Playwright 或本地浏览器），存 `docs/assets/` 或随报告附图，报告里逐项对应改动点。
- **Cross-Repo Dependencies**: 无跨仓代码依赖。`travel_menu_app`（Flutter）只读参考，不改。Hoody 服务器部署不在本任务内，服务器代码是 2026-12-06 的打包快照，本地优化完成后需整包重新部署（协调者另行派单）。
- **Non-Goals**: 不部署服务器、不改 Twilio 后台配置、不发真实 WhatsApp 消息、不改订阅/计费逻辑、不批量生成图片素材。

### 协调者派单前确认（未确认不派单）

1. 泰国菜目标数 70 条是否接受（或改数量）。
2. live 评测是否提供临时 Key 与预算上限；不提供则按离线交付。
3. 前端只做 `web/index.html` 一页，是否接受此范围。

## 2. Resource Ownership & Guardrails (Critical)

- **Writable Targets**:
  - `data/dishes.json`（仅新增泰国条目；版本字段按需从 `0.1.0` 升到 `0.2.0` 并在报告说明）
  - `docs/thai-dishes-sources.md`（新建，Thai 来源对照）
  - `knowledge_base.py`（仅当匹配/分词确需修正；连同 `verify_bot.py` 对应测试）
  - `ai_engine.py`、`config.py`（仅 `gemini_model` 默认与确有证据时）、评测 harness 新文件（`scripts/eval_menu_vision.py`，如仓库约定不合再调整并说明）、评测样本目录（只放可公开/自生成的样本，禁止放真实用户菜单照片）
  - `web/index.html`、`verify_bot.py`（新增测试）
- **Strictly Read-Only**:
  - `.env`（本地真实凭据文件：**严禁读取、打印、复制、比较内容**；只可读 `.env.example` 的变量名）
  - `profiles.db` 及其 WAL/SHM（严禁打开、查询、备份复制）
  - `main.py`、`worker.py`、`routers/`、`models/schemas.py`、`database.py`、`Dockerfile`、`docker-compose.yml`、`render.yaml`：原则上只读；确需改动（如 Task B 必须进线）须最小改动 + 全量测试通过 + 在报告单列理由
  - Hoody 服务器（`api.hoody.com` 及其上任何文件/进程）：只读现状确认都不需要，本任务完全不碰；同级 `travel_menu_app` 仓只读
- **Pre-Write Gates & Prohibitions**:
  - 开工先跑基线：`git status --short` 贴报告；跑一遍现有测试记录通过数（见第 5 节），基线红了先停下报告，不要把既有失败算成自己的或顺手修无关问题。
  - 禁止 `git stash`、`git checkout`/`restore` 丢弃未提交改动、删除他人文件；禁止 `git add .`；禁止用 `pip`（只用 `uv`）。
  - 禁止用真实 Key 调 Gemini/Twilio 或发真实消息；禁止把任何 Key、Token、手机号样本写进代码、测试、日志或报告。
  - 测试数据隔离：新测试必须沿用 `verify_bot.py` 既有 tmp SQLite + monkeypatch 模式，禁止指向 `profiles.db`。
  - 外部资料收集（Task A）：只用公开网页来源，逐条登记 URL；网络拿不到的菜不要编造，宁缺毋滥并在覆盖矩阵里标缺口。

## 3. 3C Concurrency & Handoff Mode

- **[SERIAL]**: 本任务单人单线执行，期间无其他 agent 改这个仓。执行者按 `relay-baton` 维护 `HANDOFF.md`（≤150 行，本仓现无此文件则新建，只写热状态）与 `TASKS.md`，随功能提交的最后一笔一并更新，不要另开只刷状态的文档提交。

## 4. Git & Worktree Workflow

- 派单前置（协调者）：把当前工作区未提交改动先处理好（建议由人逐文件提交快照），使基线干净；基线提交号写回本 brief 或派单消息。
- 基线干净后：执行者用 `git worktree add .worktrees/feat-thai-menu-optimization -b feat/thai-menu-optimization` 建隔离工作区（先 `git check-ignore -q .worktrees`，未忽略先单独处理并报告，不要自动加 `-v2`）。在 worktree 内先 `uv sync --extra dev`（或仓库现行等价命令）再跑门禁。
- 若协调者明确授权在脏工作区上串行施工（不建 worktree），执行者只能提交自己负责的文件逐个提交，未授权文件保持原状，并在报告里明确枚举动过的文件清单；禁止把他人 WIP 混入自己的提交。
- 提交：一文件一 commit，中英双语（英文块在前）；禁止在 `main` 直接开发；禁止 force-push `main`。

## 5. Verification Gates & Red-Proof Evidence

每项任务都要红→绿证据，不接受「应该可以」：

- **基线（开工时先跑并记录数字）**: `.venv/bin/pytest verify_bot.py -q` 全量通过数；
- **全量门禁（收尾时，工作区根目录）**:
  - `uv run ruff check .` 干净
  - `.venv/bin/pytest verify_bot.py -q` 全绿（数量相对基线只增不减；覆盖率以 `pyproject.toml` 的 `fail_under=90` 为准，跑 `--cov` 模式确认）
  - `uv run mypy .` 按仓库现行配置跑（若配置针对子目录则按其说明执行并贴命令原文）
- **Task A 红证明**: 新增测试先行——用现有 55 条数据时目标泰国菜名（抽 5 个代表菜含隐藏过敏原者）匹配不到/grounding 无隐藏过敏原标注（红）；扩数据（及必要的分词修正）后同测试通过（绿）。另加数据完整性测试：JSON 可被 `load_knowledge_base()` 读入 tmp DB、条数达标、`id` 唯一、`allergens` 值全部在标准化集合内、无必填缺失。
- **Task B 红证明**: 评测 harness 在基线模型/1024px 配置下至少复现一个失败样本（菜名或过敏原漏报）；改动后同一批样本 mock/离线测试通过，live 结果（若跑）附样本数、时延、成本估算。`_compress_image` 另有单元测试钉住尺寸上限行为（改常量时测试随之更新，先红后绿）。
- **Task C 证据**: 改前/改后截图对比（手机+桌面各一）、浏览器控制台零报错、接口契约未变的证据（`git diff --stat` 中无 `models/schemas.py`、`routers/mobile.py` 改动，或有改动则附全量测试通过记录）。

## 6. Standard Return Packet

执行者回包必须包含以下五项，缺一不算完成：

1. **Files & Commits**: 改动文件清单、每笔提交 hash 与一句话说明、分支/PR 号（或未提 PR 的原因）。
2. **Gate Output**: 基线与收尾各跑了哪些命令、原文输出关键行（测试通过数、覆盖率、ruff/mypy 结果）。
3. **Red-Proof Delta**: A/B/C 每项的「改前失败样本/现象 → 改后通过」对照（菜名样本、评测分数、截图）。
4. **Workspace State**: `git status --short` 原文、`git worktree list` 输出；并确认：未读 `.env`/`profiles.db`、未调用真实 Twilio/Gemini（或调用的预算与样本数）、未触碰 Hoody 服务器、未改只读清单中的文件（有例外逐项说明）。
5. **Baton Update**: `[SERIAL]` 已更新 `HANDOFF.md`/`TASKS.md` 的确认（贴关键行），或说明未更新的原因与待协调者处理项。
