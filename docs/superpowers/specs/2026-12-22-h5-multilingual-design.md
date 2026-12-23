# H5 前端多国语言支持设计（2026-12-22）

## 背景与目标

H5 前端 `web/index.html` 目前所有界面文案硬编码为简体中文，「翻译成」下拉也只有中文 / English。
后端已有 30 种语言的 `supported_languages`（`config.py`）与 `ui_language` / `target_language` 字段，
`ai_engine` 会按 `target_language` 语言代码生成译文。

本次让 H5 与后端 30 种语言对齐：

- 界面语言可在 30 种语言间切换，所有界面文案（按钮、状态、错误提示、加载文案、过敏原名称、
  标签、免责声明、历史/详情固定文案等）随界面语言变化。
- 「翻译成」目标语言同步扩充为全部 30 种，并随 profile 保存。
- 非中文界面加载页改用各语言的本地化短贴士（每种语言 8–10 条）；中文界面保留现有 386 条
  国家/世界冷知识池。
- 阿拉伯语、希伯来语启用 RTL（`<html dir="rtl">`）。

## 非目标

- 不改后端接口契约、数据库 schema、WhatsApp 消息模板。
- 不改造 AI 报告本身的语言逻辑（仍由 `target_language` 驱动）；后端错误 `detail` 文案本次不翻译，
  仅本地化前端自己产生的错误与提示。
- 不翻译现有 386 条中文冷知识到 30 种语言（非中文界面使用短贴士池）。
- 不改 Flutter 客户端 `travel_menu_app`。
- 不新增构建步骤 / npm 依赖（保持单页静态资源）。

## 方案与取舍

### 1. 翻译资源独立为 `web/i18n.js`

- 新增 `web/i18n.js`，暴露 `window.TMB_I18N = { languages, dict, tips }`：
  - `languages`: 与 `config.Settings.supported_languages` 完全一致的 30 个语言代码、原生名称、
    是否 RTL。
  - `dict`: 按语言代码组织的界面文案表（含插值占位符，如 `{count}`、`{name}`）。
  - `tips`: 非中文语言各 8–10 条加载页短贴士。
- 不把 30 语言文案内联进 `index.html`：避免 HTML 体积膨胀到难以维护，且可独立缓存/校验。
- FastAPI 增加 `GET /app/i18n.js`（`FileResponse`，`application/javascript; charset=utf-8`），
  `index.html` 在主脚本前用 `<script src="/app/i18n.js"></script>` 引入。
- `index.html` 静态 HTML 保留中文作为无 JS 兜底；启动后由 `applyI18n()` 遍历 `data-i18n` 等标记
  统一替换，并在语言切换时重渲染动态区域。

### 2. 语言解析与持久化

- 语言列表顺序与 `config.py` 的 `supported_languages` 一致：
  `en, zh, zh-tw, ja, ko, es, de, fr, ru, it, pt, nl, pl, sv, da, no, fi, cs, hu, el, tr, uk, ar, he, hi, vi, th, id, ms, tl`。
- 界面语言（UI language）初始解析优先级：
  1. `localStorage["tmb.lang"]`（用户在本设备的显式选择）
  2. 浏览器 `navigator.languages` / `navigator.language` 映射（如 `zh-CN` → `zh`、
     `zh-TW/zh-HK` → `zh-tw`、`pt-BR` → `pt` 等；未匹配则继续向下）
  3. profile 的 `ui_language`（若合法）
  4. `zh`
- 切换界面语言时立即生效（不要求点保存），写入 `localStorage["tmb.lang"]`，并 `PUT /api/v1/user/profile`
  更新 `ui_language`（失败不阻塞界面切换，本地已持久化）。切换不会重置未保存的过敏原勾选。
- 游客登录 `POST /api/v1/auth/guest` 发送当前界面语言作为 `ui_language`。
- 「翻译成」下拉扩展为 30 种语言，默认取 profile `target_language`。首次启用新前端（无 `tmb.lang`）
  且浏览器为外语、profile 仍是旧默认 `zh` 时，将目标语言自动对齐为界面语言并保存，避免外语用户
  默认仍翻译成中文。
- 界面语言与翻译目标语言是两个独立下拉，均可保存；`target_language` 仍随「保存设置」提交。

### 3. 界面本地化范围

- 静态与动态文案统一走 `t(key, vars)`，缺失 key 回退英文，再回退中文/原 key。
- 过敏原：14 个 canonical 英文 key 不变（兼容后端存储），展示名按语言翻译；
  `ALLERGEN_INDEX` 继续识别英文与中文输入，避免旧数据/中文自定义失效。
- 属性（Vegan/Vegetarian/Halal/Kosher/GF/DF/NF）、图片类型、辣度、加载步骤、风险标签、
  时间格式（今天/月日）、配额、错误提示、toast、confirm 文案全部本地化。
- 报告内容（菜名译文、风险摘要、话术等）由后端按 `target_language` 返回，前端原样展示；
  菜名 `lang` 属性逻辑保留。
- 日期时间文案用 Intl（可用时）或语言字典中的「今天」等模板。

### 4. 加载页短贴士

- 中文（`zh`）与繁体中文（`zh-tw`）继续使用现有国家/世界冷知识池。
- 其他 28 种语言使用 `tips[lang]`：每种 8–10 条与菜单/饮食/旅行点餐相关的本地化短贴士，
  按固定顺序洗牌轮播（每 3 秒，保持现有交互/淡入淡出与 reduced-motion 行为）。
- 不要求与目的地国家绑定；短贴士避免医疗断言与国家级刻板表述。

### 5. RTL 与无障碍

- `ar`、`he` 时设置 `html[dir="rtl"]` 和 `html[lang]`；切换回 LTR 语言时恢复 `ltr`。
- 现有 flex/grid 布局按文档方向自适应；返回按钮、标签关闭等方向性图标做镜像/对齐检查。
- 语言下拉带可见 label；`aria-label` 也随语言更新。

## 风险与验证

- 翻译质量：30 种语言 × 约 120–150 个 key 由模型批量生成，需人工抽查重点语言
  （en/zh-tw/ja/ko/th/vi/id/ms/ar/he）的安全/过敏原文案；禁用模糊或弱化风险等级的译法。
- 自动化测试：
  - Python 校验 `web/i18n.js` 结构：语言集合与 `settings.supported_languages` 一致；所有语言 key 完整、
    非空、占位符一致；非中文每种 ≥8 条贴士；RTL 标记仅 ar/he。
  - Node DOM harness（更新 `scripts/dom-test-loading.mjs`、`scripts/dom-test-allergen.mjs` 加载
    `i18n.js`，新增 `scripts/dom-test-i18n.mjs`）：语言切换即时更新页面文案、`html lang/dir`、
    localStorage 持久化、guest 登录携带 ui_language、目标语言下拉 30 项、非中文贴士显示、
    过敏原 canonical key 不变而显示名变化。
  - 现有 pytest / ruff 全部通过。
- 回滚：`web/i18n.js` 与前端改动集中在 H5 静态资源，无数据库迁移；出问题可单独回退 H5 代码。

## 交付顺序

1. `web/i18n.js` 数据结构与 30 语言翻译资源（界面字典 + 非中文贴士）。
2. `web/index.html` 接入 `t()`、语言切换 UI、RTL、30 语言目标下拉、短贴士轮播。
3. `main.py` 增加 `/app/i18n.js` 路由。
4. 测试与 DOM harness 更新。
5. 本地验证后由用户确认是否重新部署 Hoody 服务器。
