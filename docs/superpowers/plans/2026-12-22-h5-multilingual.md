# H5 多国语言支持 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 让 H5 前端支持与后端 `supported_languages` 对齐的 30 种界面语言与翻译目标语言，非中文界面加载页使用本地化短贴士。

**Architecture:** 翻译资料集中在独立静态资源 `web/i18n.js`（`window.TMB_I18N = {languages, dict, tips}`，对象本体为合法 JSON），由 FastAPI `GET /app/i18n.js` 提供；`web/index.html` 通过 `t(key, vars)` 取文案，按「localStorage > 浏览器语言 > profile.ui_language > zh」解析界面语言，并同步 `html lang/dir`、语言下拉和 profile。中文加载页冷知识池不变，非中文界面用 `tips[lang]`。

**Tech Stack:** 原生 JS（无构建步骤）、FastAPI、pytest、Node DOM stub harness、ruff。

**Spec:** `docs/superpowers/specs/2026-12-22-h5-multilingual-design.md`

## Global Constraints

- 回复与文档使用简体中文；代码/路径/命令除外。
- Python 只用 `uv`；运行测试用 `.venv/bin/pytest`，lint 用 `.venv/bin/ruff check .`。
- 禁止读取或修改 `.env`、`profiles.db` 等凭据/数据文件。
- 不新增 npm 依赖或前端构建步骤；不修改后端 API 契约与数据库 schema。
- 语言代码与顺序必须与 `config.Settings.supported_languages` 完全一致：`en, zh, zh-tw, ja, ko, es, de, fr, ru, it, pt, nl, pl, sv, da, no, fi, cs, hu, el, tr, uk, ar, he, hi, vi, th, id, ms, tl`。
- 仅 `ar`、`he` 为 RTL；其余 LTR。
- 安全等级译文不得弱化：`safe`=安全、`caution`=注意/谨慎、`unsafe`=避免/慎点；保留 `✓`/`!`/`✕` 符号。
- 所有翻译必须完整非空，占位符（`{count}`、`{name}`、`{msg}`、`{status}`、`{word}`、`{max}`、`{names}`、`{safe}`、`{caution}`、`{unsafe}`、`{note}`、`{time}`、`{date}`）与英文版一致。
- 提交按一文件一 commit，英文块在前、中文说明在后；本计划实现阶段的 commit 在用户确认前不主动执行，除非执行方式明确要求逐任务提交。
- 每个任务完成后运行相关测试，最后全量跑 `.venv/bin/pytest verify_bot.py -v --tb=short` 与 `.venv/bin/ruff check .`。

## Review Focus

- 首次升级且浏览器为外语、profile 仍是旧默认 `zh`：目标语言应自动对齐并持久化；已有 `tmb.lang` 时不得再自动覆盖。
- 切换界面语言时未保存的过敏原勾选/自定义输入不能被重置；语言切换只同步 `ui_language`，不误改 `target_language`。
- 过敏原 canonical key 与展示文案分离：切换到任意语言后 `data-key`、保存给后端的 `allergen_list` 仍为英文字典值，旧的中文输入仍能规范化。
- RTL 语言（ar/he）设置 `dir="rtl"` 并在切回 LTR 时恢复；`html lang` 与当前界面语言一致。
- `/app/i18n.js` 缺失或未加载时页面不应抛异常（`window.TMB_I18N` 为空时 `t()` 回退原 key/中文兜底）。

---

## File Structure

- Create `web/i18n.js`: 30 语言元数据、界面字典、非中文贴士池（JSON-compatible JS 对象）。
- Modify `web/index.html`: 静态标记 `data-i18n`/`data-i18n-placeholder`/`data-i18n-aria-label`，新增界面语言下拉，扩充目标语言下拉，`t()/setUiLanguage()/applyStaticI18n()`，动态渲染与加载页本地化。
- Modify `main.py`: 新增 `/app/i18n.js` 路由。
- Create `scripts/dom-test-i18n.mjs`: 多语言 DOM 行为测试。
- Modify `scripts/dom-test-loading.mjs`、`scripts/dom-test-allergen.mjs`: 在求值主脚本前加载 `web/i18n.js`。
- Modify `verify_bot.py`: 新增 i18n 资源校验、路由测试、i18n DOM 测试入口。
- Modify `HANDOFF.md`、`TASKS.md`: 收尾状态记录。

## Task 1: i18n 静态资源与路由

**Files:**
- Create: `web/i18n.js`
- Modify: `main.py`
- Test: `verify_bot.py`

**Interfaces:**
- Consumes: `config.settings.supported_languages`
- Produces:
  - `GET /app/i18n.js` → `application/javascript; charset=utf-8`，内容 `window.TMB_I18N = {...};`（花括号内为合法 JSON）。
  - `window.TMB_I18N = { languages: [{code, name, rtl}], dict: {lang: {key: string}}, tips: {lang: string[]} }`
  - `dict` 包含所有 30 语言且每个语言拥有完全相同的 key 集合（见 Appendix A）；`tips` 包含除 `zh`、`zh-tw` 外 28 种语言各 ≥8 条非空短贴士。

- [ ] **Step 1: 写失败测试（资源结构 + 路由）**

在 `verify_bot.py` 的 H5 测试区加入：

```python
def _load_h5_i18n_bundle():
    import json
    from pathlib import Path

    raw = (Path(__file__).resolve().parent / "web" / "i18n.js").read_text(encoding="utf-8")
    assert raw.startswith("window.TMB_I18N = ")
    assert raw.rstrip().endswith(";")
    return json.loads(raw[len("window.TMB_I18N = ") :].rstrip().rstrip(";"))


def test_h5_i18n_bundle_covers_all_supported_languages():
    from config import settings

    bundle = _load_h5_i18n_bundle()
    codes = [item["code"] for item in bundle["languages"]]
    assert codes == list(settings.supported_languages)
    rtl = {item["code"] for item in bundle["languages"] if item.get("rtl")}
    assert rtl == {"ar", "he"}
    key_sets = {code: set(bundle["dict"][code]) for code in codes}
    assert len({frozenset(keys) for keys in key_sets.values()}) == 1
    assert "doc_title" in key_sets["en"]
    for code in codes:
        for key, value in bundle["dict"][code].items():
            assert isinstance(value, str) and value.strip(), f"{code}.{key} empty"
    for code in codes:
        if code not in {"zh", "zh-tw"}:
            tips = bundle["tips"].get(code, [])
            assert len(tips) >= 8 and all(t.strip() for t in tips), f"{code} tips incomplete"


def test_h5_i18n_bundle_placeholders_match_english():
    import re

    bundle = _load_h5_i18n_bundle()
    pattern = re.compile(r"\{[a-z_]+\}")
    for key, en_text in bundle["dict"]["en"].items():
        expected = sorted(pattern.findall(en_text))
        for code, values in bundle["dict"].items():
            assert sorted(pattern.findall(values[key])) == expected, f"{code}.{key} placeholders"


def test_h5_i18n_script_served(mobile_client):
    resp = mobile_client.get("/app/i18n.js")
    assert resp.status_code == 200
    assert "javascript" in resp.headers["content-type"]
    assert "window.TMB_I18N = " in resp.text
```

- [ ] **Step 2: 运行测试确认失败**

Run: `.venv/bin/pytest verify_bot.py -k "h5_i18n" -v --tb=short`
Expected: FAIL（`web/i18n.js` 不存在 / `/app/i18n.js` 404）。

- [ ] **Step 3: 生成 `web/i18n.js` 全量资源**

要求：
- 文件严格写成 `window.TMB_I18N = ` + 合法 JSON 对象 + `;\n`（用 `json.dumps(..., ensure_ascii=False, indent=2)` 生成，保证 Python 可 `json.loads`）。
- `languages` 按 Global Constraints 顺序，原生名称：
  `en=English, zh=简体中文, zh-tw=繁體中文, ja=日本語, ko=한국어, es=Español, de=Deutsch, fr=Français, ru=Русский, it=Italiano, pt=Português, nl=Nederlands, pl=Polski, sv=Svenska, da=Dansk, no=Norsk, fi=Suomi, cs=Čeština, hu=Magyar, el=Ελληνικά, tr=Türkçe, uk=Українська, ar=العربية, he=עברית, hi=हिन्दी, vi=Tiếng Việt, th=ไทย, id=Bahasa Indonesia, ms=Melayu, tl=Filipino`。
- `dict` 以 Appendix A 的英文文案为源，逐语言自然本地化；`zh` 使用现有中文界面文案。
- `tips` 为每种非中文语言 8 条与菜单/点餐/旅行饮食相关的本地化短贴士，避免医疗断言。
- `zh`、`zh-tw` 可不放 `tips`。

- [ ] **Step 4: 增加 `/app/i18n.js` 路由**

在 `main.py` 的 `_WEB_INDEX` 附近新增 `_WEB_I18N = pathlib.Path(__file__).parent / "web" / "i18n.js"`，并添加：

```python
@app.get("/app/i18n.js", include_in_schema=False)
async def h5_i18n() -> FileResponse:
    if not _WEB_I18N.exists():
        raise HTTPException(status_code=404, detail="H5 i18n not found")
    return FileResponse(_WEB_I18N, media_type="application/javascript; charset=utf-8")
```

- [ ] **Step 5: 运行测试确认通过**

Run: `.venv/bin/pytest verify_bot.py -k "h5_i18n" -v --tb=short`
Expected: PASS。

## Task 2: index.html 多语言运行时与语言选择器

**Files:**
- Modify: `web/index.html`
- Modify: `scripts/dom-test-loading.mjs`、`scripts/dom-test-allergen.mjs`
- Create: `scripts/dom-test-i18n.mjs`
- Test: `verify_bot.py`

**Interfaces:**
- Consumes: `window.TMB_I18N`（Task 1）
- Produces:
  - `t(key, vars)`：按当前 `uiLang` 取文案并替换 `{var}`；缺失时回退 `en` → 原 `key`。
  - `setUiLanguage(code, opts)`：校验/切换界面语言，设置 `document.documentElement.lang` 与 `dir`，写 `localStorage["tmb.lang"]`（`opts.persist !== false`），同步 `PUT /api/v1/user/profile` 的 `ui_language`（`opts.syncServer !== false` 且有 token）。
  - 页面新增 `#ui-lang-select`（界面语言）与 `#lang-select`（翻译成，30 项原生语言名），两者都由 `TMB_I18N.languages` 生成。
  - `<script src="/app/i18n.js"></script>` 位于主脚本之前；静态 HTML 保留中文兜底并加 `data-i18n`/`data-i18n-placeholder`/`data-i18n-aria-label`。

- [ ] **Step 1: 更新现有 Node harness，使其先加载 `web/i18n.js`**

两个脚本都在求值主脚本前读取 `web/i18n.js`，用 `new Function("window", i18nSrc)(window)` 注入 `window`（`dom-test-allergen.mjs` 可在创建 `window` 后调用；`dom-test-loading.mjs` 在 `new Function("window", mainSrc)` 前对同一 window 求值 i18n）。确保现有场景仍通过。

- [ ] **Step 2: 写失败测试 `scripts/dom-test-i18n.mjs`**

参照 `dom-test-allergen.mjs` 的 DOM stub（补充 `navigator`、`document.documentElement`、`document.title`、`querySelectorAll`、事件 `dispatch`、select 选项读取），覆盖：
1. 无存储/无浏览器语言/profile 时默认 `zh`，主文案为中文，`<html lang="zh" dir="ltr">`。
2. `navigator.language = "en-US"`、无 `tmb.lang`、profile `target_language="zh"` 时：界面为英文；自动 `PUT /api/v1/user/profile` 发送 `{"target_language":"en"}`；目标语言下拉值为 `en`。
3. `localStorage["tmb.lang"]="ja"` 时优先于浏览器语言；页面文案为日文。
4. 切换 `#ui-lang-select` 到 `ar`：`dir="rtl"`、`lang="ar"`、localStorage 更新、PUT 只含 `ui_language:"ar"`（不含 `target_language`）；再切回 `en` 后 `dir="ltr"`。
5. 无 token 时 guest 登录 body 的 `ui_language` 为当前界面语言（如浏览器 `th-TH` → `th`）。
6. `#lang-select` 含 30 个 option 及原生名称；保存设置时 PUT body 同时含 `target_language`、`allergen_list`、`ui_language`。
7. 不加载 `web/i18n.js`（`window.TMB_I18N` 为空）时脚本初始化不抛异常，`t()` 回退 key，页面保留静态中文兜底。

同时在 `verify_bot.py` 增加 `test_h5_i18n_behaviour`（与现有 Node harness 测试同模式，运行 `scripts/dom-test-i18n.mjs`），并增加断言 `/app` HTML 包含 `src="/app/i18n.js"` 与 `id="ui-lang-select"`。

- [ ] **Step 3: 运行测试确认失败**

Run: `node scripts/dom-test-i18n.mjs`
Expected: FAIL（`window.TMB_I18N` 未使用 / 缺少 `#ui-lang-select`）。

- [ ] **Step 4: 实现 `index.html` 运行时**

实现要点：
- 底部主脚本 `var I18N = window.TMB_I18N || { languages: [], dict: {}, tips: {} };`；`t()`/`isSupportedLang()`/`normalizeLang()`（`zh-TW`/`zh-HK`/`zh-Hant`→`zh-tw`，`nb`→`no`，`fil`→`tl`，`pt-BR`→`pt`，`in`→`id` 等）。
- 界面语言解析：启动时 `stored || browser`；profile 到达后若仍无则取合法 `profile.ui_language`，否则 `zh`。
- 首次自动对齐目标语言：无 `tmb.lang`、解析出的浏览器语言为合法外语（非 `zh`/`zh-tw`）、profile `target_language === "zh"` 时，设 `profile.target_language = uiLang` 并 `PUT {"target_language": uiLang}`。
- 静态标记替换：`applyStaticI18n()` 处理 `[data-i18n]`（textContent）、`[data-i18n-placeholder]`、`[data-i18n-aria-label]`、`document.title = t("doc_title")`。
- 用 `TMB_I18N.languages` 生成两个 select 的 `<option>`；`ui-lang-select` change 调 `setUiLanguage(value)`；`saveProfile()` 提交 `{allergen_list, target_language, ui_language: uiLang}`。
- `guestLogin()` 的 `ui_language` 用当前 `uiLang`。
- 在 `web/index.html` 加 `<script src="/app/i18n.js"></script>`。

- [ ] **Step 5: 运行测试确认通过**

Run: `node scripts/dom-test-i18n.mjs && node scripts/dom-test-allergen.mjs && node scripts/dom-test-loading.mjs && .venv/bin/pytest verify_bot.py -k "h5" -v --tb=short`
Expected: PASS。

## Task 3: 动态区域（过敏原、报告、历史、错误）本地化

**Files:**
- Modify: `web/index.html`
- Test: `scripts/dom-test-i18n.mjs`、`verify_bot.py`

**Interfaces:**
- Consumes: `t()`、`setUiLanguage()`、`window.TMB_I18N`
- Produces: 所有动态 JS 文案使用 Appendix A 的 key；`ALLERGENS` 保留英文 canonical key，标签展示用 `t("allergen_*")`；`ALLERGEN_INDEX` 额外收录各语言过敏原译名（小写）到 canonical key。

- [ ] **Step 1: 扩展 `dom-test-i18n.mjs` 失败场景**

新增断言：
- 切到 `ja` 后：`#allergen-common` 按钮文本为日文译名，但 `dataset.key` 仍为 `"Peanut"`；已选标签保存值仍为英文 canonical；输入中文过敏原名仍命中 canonical。
- 渲染含菜单报告（安全/注意/慎点、含过敏原、属性 chips、给服务员看这句话按钮）时固定文案随语言变化；辣度、价格转换保留。
- 账单报告固定项（小计/服务费/税/合计/未识别条目）与详情免责声明随语言变化。
- 历史空态、加载失败、保存成功/失败、重置 confirm、网络错误提示随语言变化；`fmtTime` 的「今天」使用当前语言模板。
- 切换界面语言时已有未保存过敏原勾选和 dirty 标记保留。

- [ ] **Step 2: 运行确认失败**

Run: `node scripts/dom-test-i18n.mjs`
Expected: FAIL（文案仍为中文硬编码）。

- [ ] **Step 3: 替换动态硬编码文案为 `t(...)`**

覆盖范围：
- 过敏原展示/选择器（`allergenLabel`、空态、移除 aria-label、上限错误、重复/空输入错误、dirty/保存 toast）。
- `paintProfile`（quota、离线、过敏原提示、列表分隔符 `list_sep`）、boot 错误。
- `api`/`upload`/`poll`/`onFile`/`compress` 错误文案。
- `menuHtml`/`dishCard`/`dishHtml`/`billHtml`/`renderDetail` 固定文案、安全标签、属性、辣度、价格/份量/卫生提示。
- `loadHistory`/`openSession`/`loadPhrase` 固定文案与历史类型/时间。
- 调试 provider 文案、重置 confirm/toast、`provider_switched`。
- 语言切换时重绘 `paintProfile()`/`renderAllergenPicker()`（若已有 profile/选择器），不触碰自定义输入值。

- [ ] **Step 4: 运行测试确认通过**

Run: `node scripts/dom-test-i18n.mjs && .venv/bin/pytest verify_bot.py -k "h5" -v --tb=short`
Expected: PASS。

## Task 4: 加载页步骤与短贴士本地化

**Files:**
- Modify: `web/index.html`
- Test: `scripts/dom-test-loading.mjs`、`scripts/dom-test-i18n.mjs`、`verify_bot.py`

**Interfaces:**
- Consumes: `window.TMB_I18N.tips`、`t()`
- Produces: `STEPS` 存 key 列表并由 `t()` 取值；`startTrivia(country)` 在 `uiLang` 为 `zh`/`zh-tw` 时用现有 `TMB_TRIVIA.createRotation(country)`，其他语言用 `tips[uiLang]` 洗牌轮播（耗尽重洗且避免连续重复首条）。

- [ ] **Step 1: 写失败测试**

在 `dom-test-i18n.mjs` 增加：英文界面触发上传后 `#loading-steps` 为英文步骤、`#loading-trivia` 文本属于 `TMB_I18N.tips.en`；切到 `zh` 时仍属于原国家/世界冷知识池；非中文轮播 8 条后不连续重复。更新 `dom-test-loading.mjs` 对中文默认场景保持原断言。

- [ ] **Step 2: 运行确认失败**

Run: `node scripts/dom-test-i18n.mjs`
Expected: FAIL（加载页仍显示中文步骤/冷知识）。

- [ ] **Step 3: 实现加载页本地化**

实现 `createTipRotation(list)`，修改 `startTrivia`、`showLoading`、`onFile` 排队文案、`loading-title`/`loading_steps` 全部走 `t()`；`setUiLanguage` 若加载层可见则同步刷新标题/步骤/贴士语言。

- [ ] **Step 4: 运行确认通过**

Run: `node scripts/dom-test-i18n.mjs && node scripts/dom-test-loading.mjs && .venv/bin/pytest verify_bot.py -k "h5" -v --tb=short`
Expected: PASS。

## Task 5: 文档收尾与全量验证

**Files:**
- Modify: `HANDOFF.md`、`TASKS.md`

- [ ] **Step 1: 更新 HANDOFF.md / TASKS.md**

记录分支 `feat/h5-i18n`、H5 30 语言实现、测试状态与待办（用户确认后再部署 Hoody）。`HANDOFF.md` 保持 ≤150 行。

- [ ] **Step 2: 全量验证**

Run: `.venv/bin/pytest verify_bot.py -v --tb=short`
Expected: 全部 passed（含 Node harness）。

Run: `.venv/bin/ruff check .`
Expected: All checks passed。

---

## Appendix A: 文案 key 与英文源文案

```json
{
  "doc_title": "View Menu · Travel Translation",
  "brand": "View Menu",
  "loading": "Loading…",
  "hero_title_1": "Can't read the menu?",
  "hero_title_2": "Just snap a photo",
  "hero_sub": "Seconds to translate · Hidden ingredients · Allergen alerts",
  "shoot_camera": "Take photo",
  "shoot_album": "Choose from gallery",
  "preparing": "Getting ready…",
  "tab_home": "Menu",
  "tab_history": "History",
  "tab_me": "My",
  "nav_history_aria": "History",
  "recent_title": "Recent scans",
  "nav_result_aria": "Analysis result",
  "back": "Back",
  "nav_me_aria": "My settings",
  "my_allergens": "My allergens",
  "unsaved_changes": "You have unsaved changes",
  "selected_allergens_aria": "Selected allergens",
  "more_allergens": "More allergens (8)",
  "custom_allergen": "Custom allergen",
  "custom_placeholder": "e.g. mango, MSG, lactose",
  "add": "Add",
  "ui_language": "Interface language",
  "translate_to": "Translate to",
  "save_settings": "Save settings",
  "debug_provider": "Debug · Vision backend",
  "provider_default": "Use server default",
  "provider_gemini": "Gemini (requires Google access)",
  "provider_qwen": "Qwen3.5-397B · Best quality (slower)",
  "provider_deepseek": "DeepSeek-V4.1-Flash · Faster",
  "provider_hint": "Applies to this device only, starting with the next photo. ModelScope options are slower (about 10–70 seconds).",
  "account": "Account",
  "today_remaining_label": "Remaining today",
  "device_identity": "Device ID",
  "reset_identity": "Switch to a new identity",
  "main_disclaimer": "This service only helps translate menus and infer ingredients; it is not medical advice. If you have a severe allergy, always confirm with the restaurant in person and carry emergency medication.",
  "main_nav_aria": "Main navigation",
  "loading_aria": "Analyzing menu",
  "loading_title": "Analyzing menu…",
  "loading_initial_step": "Uploading image",
  "camera_input_aria": "Take a photo of the menu",
  "album_input_aria": "Choose a menu photo from gallery",
  "allergen_peanut": "Peanut",
  "allergen_tree_nut": "Tree nuts",
  "allergen_milk": "Milk",
  "allergen_egg": "Egg",
  "allergen_soy": "Soy",
  "allergen_wheat": "Wheat",
  "allergen_fish": "Fish",
  "allergen_shellfish": "Shellfish",
  "allergen_mollusk": "Mollusks",
  "allergen_sesame": "Sesame",
  "allergen_sulfite": "Sulfites",
  "allergen_mustard": "Mustard",
  "allergen_celery": "Celery",
  "allergen_lupin": "Lupin",
  "attr_vegan": "Vegan",
  "attr_vegetarian": "Vegetarian",
  "attr_halal": "Halal",
  "attr_kosher": "Kosher",
  "attr_gf": "Gluten-free",
  "attr_df": "Dairy-free",
  "attr_nf": "Nut-free",
  "type_menu": "Menu",
  "type_dish": "Dish",
  "type_bill": "Bill",
  "type_unknown": "Other",
  "record": "Record",
  "spice_mild": "Mild",
  "spice_medium": "Medium",
  "spice_hot": "Hot",
  "step_ocr": "Recognizing text…",
  "step_translate": "Translating dish names…",
  "step_hidden": "Inferring hidden ingredients…",
  "step_allergen": "Checking allergens…",
  "step_report": "Putting the report together…",
  "step_queued": "Queued…",
  "quota_left": "Left today: {count}",
  "offline": "Offline",
  "offline_detail": "Can't reach server: {msg}",
  "network_error": "Network error",
  "allergy_hint_set": "Allergens set: {names} · Change them in My",
  "allergy_hint_unset": "No allergens set yet — tap My to choose them for accurate alerts",
  "list_sep": ", ",
  "no_allergen_selected": "None selected",
  "remove_allergen": "Remove {name}",
  "allergen_limit_count": "You can add up to {max} allergens",
  "allergen_limit_length": "Allergen text is too long; shorten it and try again",
  "allergen_duplicate": "That allergen is already selected",
  "allergen_duplicate_skipped": "Skipped duplicate allergen(s)",
  "allergen_enter_name": "Enter an allergen name",
  "image_read_error": "Failed to read image",
  "recognize_failed": "Recognition failed. Please try again.",
  "recognize_failed_detail": "Recognition failed: {msg}. Try a clearer menu photo with even lighting.",
  "upload_failed_status": "Upload failed ({status})",
  "bad_params": "Invalid request",
  "request_failed_status": "Request failed ({status})",
  "timeout_retry": "Timed out. Please try again.",
  "analysis_failed": "Analysis failed. Try a clearer photo.",
  "safety_safe": "✓ Safe",
  "safety_caution": "! Caution",
  "safety_unsafe": "✕ Avoid",
  "overall_risk": "Overall risk · {word}",
  "no_obvious_risk": "No obvious risks found",
  "summary_counts": "{count} dishes · Safe {safe} / Caution {caution} / Avoid {unsafe}",
  "contains_allergens": "Contains allergens",
  "show_staff": "Show this to the waiter",
  "authentic_diff": "Looks different from the standard preparation of this dish",
  "portion_note": "Portion: {note}",
  "hygiene_note": "Hygiene note: {note}",
  "unknown_item": "Unrecognized item",
  "subtotal": "Subtotal",
  "service_charge": "Service charge",
  "tax": "Tax",
  "total": "Total",
  "unrecognized": "This image could not be recognized as a menu",
  "result_disclaimer": "AI-generated result for reference only; not medical advice. For severe allergies, confirm with the restaurant in person and carry emergency medication.",
  "no_history": "No records yet — try taking a menu photo",
  "history_record": "Analysis",
  "load_failed": "Failed to load",
  "phrase_unsupported": "Ordering phrases aren't available for this record",
  "generating": "Generating…",
  "generate_failed": "Generation failed",
  "saved": "Saved",
  "save_failed": "Save failed",
  "network_failed_retry": "Network connection failed. Check your connection and try again.",
  "reset_confirm": "A new device identity will be created and past records will no longer be visible. Continue?",
  "identity_switched": "Identity switched",
  "provider_switched": "Vision backend switched: {name}",
  "time_today": "Today {time}"
}
```
