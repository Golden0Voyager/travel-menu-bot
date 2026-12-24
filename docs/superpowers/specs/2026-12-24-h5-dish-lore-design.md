# H5 菜品背景知识设计（2026-12-24）

## 背景与意图

H5 详情页能看翻译、过敏原和点餐话术，但游客想知道「这道菜到底是什么」时缺少入口。
后端已有 `GET /api/v1/dishes/{session_id}/{seq}/lore`，但它调用的是 `services/dish_lore.py`
的同步占位模板（只返回一句「是一道当地经典菜品」），也没有在主备模型间切换，Gemini 免费层限流时
会失效。WhatsApp 的 `tell N` 用的是顶层 `dish_lore.py` 完整 5 段式生成，本次让 H5 复用同一条链路。

## 目标

- H5 每张菜品卡片提供「了解这道菜」按钮，点击后按需请求接口，在卡片下方内联展开 5 段式介绍：
  🍳 食材与做法（含隐藏食材与常见配方/做法）、📜 历史起源、🗺️ 地域风格、🛕 文化背景、💡 旅客小贴士。
- `/lore` 复用顶层 `dish_lore.generate_dish_lore`，支持 Gemini / ModelScope 主备切换，
  沿用 `settings.vision_provider` 的主后端优先级，429/超时/空响应自动切另一后端。
- 输出语言优先取 H5 界面语言（请求参数 `lang`，校验在 `supported_languages` 内），否则取
  profile 的 `ui_language`，再回退 `target_language`，最后 `zh`。
- 补齐 30 种语言 i18n 文案与 DOM 回归测试。

## 非目标

- 不改 WhatsApp `tell N` 交互与提示词结构。
- 不改数据库 schema，不新增必需配置项。
- 不做离线翻译、不把背景知识持久化写库。
- 不引入 npm 依赖或前端构建步骤。

## 方案与取舍

- **复用顶层模块（采用）**：删除 `services/dish_lore.py` 占位 stub，`routers/mobile.py` 直接导入
  `dish_lore.generate_dish_lore`。一套 prompt、一套后端容错，WhatsApp 和 H5 行为一致。
- **后端主备切换（采用）**：`dish_lore._lore_backends()` 与 `services/phrase_generator.py` 对齐：
  `vision_provider=modelscope` 且配置了 key 时优先 ModelScope，再 Gemini；否则 Gemini 优先，
  配置了 key 才追加 ModelScope。全部失败返回 `⚠️ ...` 友好提示。
- **HTTP 状态约定**：生成成功返回 200 `{lore_text}`；菜品不存在返回 404；所有后端失败返回 503，
  `detail` 为友好提示，H5 展示行内失败态与“重试”按钮。
- **H5 按需内联展开（采用）**：不在打开详情时批量请求，避免一次菜单 20 道菜触发大量模型调用。
  每张卡片一个按钮 + 隐藏的 `.lore-slot`，点击后显示加载态，成功后渲染，再次点击收起；
  页面内按 `sessionId:seq:uiLang` 缓存结果，重开不重复请求；失败显示重试按钮。
- **渲染安全**：先 `esc()` 再轻量把 `*粗体*`/`**粗体**` 转 `<strong>`、`_斜体_` 转 `<em>`，
  保留换行（`white-space:pre-wrap`），不信任模型输出中的 HTML。
- **移动端布局**：卡片操作区固定两列等宽网格（`repeat(2, minmax(0, 1fr))`），按钮最小高度 44px、
  长文案可换行；展开面板在卡片内，首次展开与请求成功后都用 `scrollIntoView({block:"nearest"})`
  滚动到可见区，`.lore-slot` 预留底部 `scroll-margin-bottom` 避开固定 tabbar，并尊重
  `prefers-reduced-motion`。
- **请求超时与失效菜品**：H5 端 45 秒超时自动中止并进入失败重试态；后端返回 404（菜品已删除）时
  直接展示“该记录不支持查看菜品背景”，不提供无意义的重试按钮。
- **统一失败文案**：`dish_lore` 的所有失败路径统一返回 `LORE_UNAVAILABLE_TEXT`（`⚠️ ...`），
  WhatsApp 与 H5 展示一致，路由用常量精确判断而不是解析文案前缀。

## 交互细节

1. 按钮文案：默认 `📖 了解这道菜`，展开后变为 `📖 收起背景`，并维护 `aria-expanded`
   与 `aria-controls`。
2. 点击展开：若命中缓存立即渲染并滚动到可见；否则显示 `正在了解这道菜…`，请求
   `/api/v1/dishes/{sessionId}/{seq}/lore?lang={uiLang}`。
3. 请求失败：显示 `菜品背景加载失败，请重试` 与「重试」按钮；重试重新发请求。
4. 无 `sessionId`（或记录不支持）：按钮不渲染；若代码路径走到则显示不支持提示。
5. 30 种语言新增 6 个 key：`dish_lore_show`、`dish_lore_hide`、`dish_lore_loading`、
   `dish_lore_failed`、`dish_lore_retry`、`dish_lore_unsupported`，全部完整非空且无新增占位符。

## 测试计划

- 后端：`/lore` 调用异步 `generate_dish_lore`，参数包含原文/译文/过敏原；`lang` 合法时覆盖，
  非法时回退 `ui_language` 再 `target_language`；失败返回 503；404 保持。
- `dish_lore` 模块：主后端失败自动切另一后端并成功；两个后端都失败返回友好提示；
  `_lore_backends` 随 `vision_provider` 变化。
- i18n：30 语言 key 集合一致、新 key 非空；`dom-test-i18n.mjs` 新增按钮点击、加载、渲染、
  缓存、收起、失败重试、XSS 转义与请求 `lang` 参数场景。
- 全量：`.venv/bin/pytest verify_bot.py`、`.venv/bin/ruff check .`、三个 Node DOM harness。
