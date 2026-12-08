# 过敏原选择器渐进展开 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 把 H5 设置页的 14 项过敏原网格改成「6 个常见项 + 更多展开 + 自定义词条」，已选项始终可见可删。

**Architecture:** 单文件前端 `web/index.html` 内改造：数据拆成 `ALLERGEN_COMMON` / `ALLERGEN_MORE` 两个 canonical 数组，新增已选行、内联展开区、自定义输入；后端契约不变，`allergen_list` 仍为逗号分隔字符串。

**Tech Stack:** 原生 HTML/CSS/JS、FastAPI 静态页、pytest（`verify_bot.py`）。

**Spec:** `docs/superpowers/specs/2026-12-08-allergen-picker-design.md`

## Global Constraints

- 只用 `uv` 执行 Python 命令；测试命令为 `.venv/bin/pytest verify_bot.py -q`。
- 不改 `MenuReport` / `UserProfileUpdateRequest` / 接口字段；`allergen_list` 上限仍是 200。
- 一文件一 commit；提交信息英文在前、中文在后。
- 不读取 `.env`，不打印任何 Key。
- 默认 6 项固定为：`Peanut`、`Shellfish`、`Fish`、`Egg`、`Milk`、`Tree Nut`。
- 其余 8 项固定为：`Soy`、`Wheat`、`Mollusk`、`Sesame`、`Sulfite`、`Mustard`、`Celery`、`Lupin`。
- 客户端上限：20 个标签、总长 180 字符。

## Review Focus

- 输入用中文逗号/顿号/空格混排（`芒果，味精、乳糖`）时，应拆成三个标签而不是一个。
- 已知项的不同写法（`peanut`、`Peanut`、`花生`）不应产生重复标签。
- 老数据里存在 14 项之外的词（如 `芒果`）时，页面必须原样展示且可删除，不能丢。
- 已选的「更多」项在面板收起后，仍须出现在已选行，不能变成隐藏生效。
- 输入超过 20 个标签或 180 字符时，必须提示且不改变已选状态。

---

### Task 1: 页面结构与默认 6 项

**Files:**
- Modify: `web/index.html`（`view-me` 区块、`ALLERGENS` 常量、`paintAllergens` 及其事件绑定）
- Test: `verify_bot.py`（H5 相关测试区，`test_h5_provider_debug_option_is_served` 附近）

**Interfaces:**
- Consumes: 现有 `/app` 静态页测试方式 `mobile_client.get("/app")`
- Produces: 页面元素 `#allergen-selected`、`#allergen-common`、`#allergen-more`、`#allergen-more-grid`、`#allergen-custom`、`#allergen-custom-add`、`#allergen-custom-error`、`#allergen-dirty`；JS 常量 `ALLERGEN_COMMON`、`ALLERGEN_MORE`、`MAX_ALLERGEN_TAGS = 20`、`MAX_ALLERGEN_CHARS = 180`

- [ ] **Step 1: 写失败测试**

在 `verify_bot.py` 中 `test_h5_provider_debug_option_is_served` 之后追加：

```python
def test_h5_allergen_picker_progressive_disclosure(mobile_client):
    """设置页应只默认展示 6 个常见项，其余收起，并支持自定义输入。"""
    html = mobile_client.get("/app").text
    for element_id in (
        "allergen-selected",
        "allergen-common",
        "allergen-more",
        "allergen-more-grid",
        "allergen-custom",
        "allergen-custom-add",
        "allergen-custom-error",
        "allergen-dirty",
    ):
        assert f'id="{element_id}"' in html
    assert 'var ALLERGEN_COMMON = ["Peanut", "Shellfish", "Fish", "Egg", "Milk", "Tree Nut"]' in html
    assert (
        'var ALLERGEN_MORE = ["Soy", "Wheat", "Mollusk", "Sesame", "Sulfite", "Mustard", "Celery", "Lupin"]'
        in html
    )
    assert "var MAX_ALLERGEN_TAGS = 20" in html
    assert "var MAX_ALLERGEN_CHARS = 180" in html
```

- [ ] **Step 2: 跑测试确认失败**

Run: `.venv/bin/pytest verify_bot.py::test_h5_allergen_picker_progressive_disclosure -q`
Expected: FAIL，断言 `id="allergen-selected"` 不存在。

- [ ] **Step 3: 改 `web/index.html` 的结构与常量**

把 `view-me` 里的 `<div class="alg-grid" id="alg-grid"></div>` 替换为：

```html
      <p class="hint" id="allergen-dirty" role="status" hidden>有未保存的修改</p>
      <div class="allergen-selected" id="allergen-selected" aria-label="已选过敏原"></div>
      <div class="alg-grid" id="allergen-common"></div>
      <button class="ghost-btn" type="button" id="allergen-more" aria-expanded="false" aria-controls="allergen-more-grid">更多过敏原（8）</button>
      <div class="alg-grid" id="allergen-more-grid" hidden></div>
      <label class="section-title" for="allergen-custom" style="margin-top:14px">自定义过敏原</label>
      <div class="custom-row">
        <input id="allergen-custom" type="text" maxlength="180" placeholder="例如：芒果、味精、乳糖" />
        <button class="primary" type="button" id="allergen-custom-add">添加</button>
      </div>
      <p class="hint" id="allergen-custom-error" role="alert" style="text-align:left" hidden></p>
```

在 `ALLERGENS` 常量之后加入：

```js
  var ALLERGEN_COMMON = ["Peanut", "Shellfish", "Fish", "Egg", "Milk", "Tree Nut"];
  var ALLERGEN_MORE = ["Soy", "Wheat", "Mollusk", "Sesame", "Sulfite", "Mustard", "Celery", "Lupin"];
  var MAX_ALLERGEN_TAGS = 20;
  var MAX_ALLERGEN_CHARS = 180;
```

把 `paintAllergens(list)` 改成只渲染常见项到 `#allergen-common`，并在函数末尾调用 `renderAllergenPicker()`；删除脚本底部对 `#alg-grid` 的点击委托（改成 Task 2 的事件）。给 `.allergen-selected`、`.custom-row` 补最小样式（flex、gap、换行即可）。

- [ ] **Step 4: 跑测试确认通过**

Run: `.venv/bin/pytest verify_bot.py::test_h5_allergen_picker_progressive_disclosure -q`
Expected: PASS。

- [ ] **Step 5: 提交**

```bash
git add web/index.html
git commit -m "feat: split allergen picker into common and expanded sections" -m "设置页默认只渲染 6 个高频过敏原，其余放入更多区域，并加入自定义输入与已选行的页面骨架。"
git add verify_bot.py
git commit -m "test: pin progressive allergen picker structure" -m "新增默认 6 项、更多 8 项与客户端上限的页面结构测试。"
```

---

### Task 2: 交互逻辑（展开 / 已选 / 自定义 / 去重 / 删除）

**Files:**
- Modify: `web/index.html`

**Interfaces:**
- Consumes: Task 1 的元素 ID 与 `selected` 数组（仍是唯一真源）
- Produces: `renderAllergenPicker()`、`toggleAllergen(key)`、`addCustomAllergens(raw)`、`removeAllergen(key)`、`markAllergenDirty()`；`allergenLabel(key)` 保持现有签名

- [ ] **Step 1: 实现 `canonicalAllergen(raw)` 与 `addCustomAllergens(raw)`**

规则：按 `/[,，、]/` 拆分；逐项 trim；用 `ALLERGENS` 的英文名和中文名做忽略大小写映射，命中则用 canonical 英文，否则用原文；跳过空项和已存在项；累计超过 `MAX_ALLERGEN_TAGS` 或 `selected.join(", ").length > MAX_ALLERGEN_CHARS` 时在 `#allergen-custom-error` 显示「最多 20 个过敏原，或内容过长」并返回 false。成功后清空输入、重新渲染、标记未保存。

- [ ] **Step 2: 实现渲染与事件**

`renderAllergenPicker()` 负责：

- `#allergen-selected`：按 `selected` 顺序渲染标签，每个带 `aria-label="移除 <名称>"` 的 × 按钮；空时显示「尚未选择」。
- `#allergen-common` / `#allergen-more-grid`：按两个数组渲染胶囊，选中态用 `aria-pressed="true"` 和现有 `.on` 样式；「更多」项即使收起也保留在 DOM 中。
- `#allergen-more` 点击切换 `#allergen-more-grid.hidden`，同步 `aria-expanded`。
- 胶囊点击调用 `toggleAllergen(key)`。
- `#allergen-custom-add` 点击和输入框 Enter 调用 `addCustomAllergens($("#allergen-custom").value)`。
- 任何变更调用 `markAllergenDirty()`：显示 `#allergen-dirty`。

`removeAllergen(key)` 从 `selected` 删除并重渲染。

- [ ] **Step 3: 接入保存流程**

`saveProfile()` 成功后隐藏 `#allergen-dirty`；失败保留。`paintProfile()` 解析 `allergen_list` 后照旧调用 `paintAllergens(list)`。

- [ ] **Step 4: 跑全量测试**

Run: `.venv/bin/pytest verify_bot.py -q`
Expected: PASS（1242+ 全绿）。

- [ ] **Step 5: 手工验证**

启动 `VISION_PROVIDER=modelscope ... uvicorn main:app --port 8000`，浏览器打开 `http://127.0.0.1:8000/app`，切到「我的」：

1. 首屏只有 6 个常见项 + 更多 + 自定义。
2. 点更多出现 8 项；选中「芝麻」后收起，芝麻仍在已选行。
3. 输入 `芒果，味精、乳糖` 生成 3 个标签；再输入 `花生` 不新增（已存在）。
4. 删除一个自定义标签；保存后刷新，标签仍在。
5. 输入 21 个词或超长文本，出现错误提示且不增加标签。

Expected: 五条全部符合；不符合则修到符合。

- [ ] **Step 6: 提交**

```bash
git add web/index.html
git commit -m "feat: wire allergen picker expansion, custom tags, and removal" -m "实现更多过敏原展开、已选行、自定义词条去重与删除、未保存提示，保存成功后清除提示。"
```

---

### Task 3: 自定义词条的接口往返回归

**Files:**
- Test: `verify_bot.py`（`test_update_profile_partial` 附近）

**Interfaces:**
- Consumes: `PUT /api/v1/user/profile`、`_mobile_auth_header(uid)`、`db.upsert_user_by_provider`
- Produces: 无

- [ ] **Step 1: 写接口测试**

```python
def test_update_profile_accepts_custom_allergen_terms(mobile_client, jwt_secret):
    """自定义过敏原应原样保存并读回，不被后端过滤。"""
    import database as db

    uid = db.upsert_user_by_provider("apple", "custom_alg_test", target_language="zh", ui_language="en")
    resp = mobile_client.put(
        "/api/v1/user/profile",
        json={"allergen_list": "Peanut, 芒果, 味精, 乳糖"},
        headers=_mobile_auth_header(uid),
    )
    assert resp.status_code == 200
    assert resp.json()["allergen_list"] == "Peanut, 芒果, 味精, 乳糖"
```

- [ ] **Step 2: 运行**

Run: `.venv/bin/pytest verify_bot.py::test_update_profile_accepts_custom_allergen_terms -q`
Expected: PASS（后端已支持任意文本；若失败，先报告再改后端）。

- [ ] **Step 3: 提交**

```bash
git add verify_bot.py
git commit -m "test: cover custom allergen terms round-trip" -m "锁定自定义过敏原经 profile 接口原样保存与读取的行为。"
```

---

### Task 4: 截图、文档与接力

**Files:**
- Create: `docs/assets/2026-12-08-allergen-picker-collapsed.png`、`docs/assets/2026-12-08-allergen-picker-expanded.png`
- Modify: `HANDOFF.md`、`TASKS.md`

**Interfaces:**
- Consumes: Task 2 的手工验证环境
- Produces: 无

- [ ] **Step 1: 截两张图**

手机宽度（390px）下分别截「默认收起」和「展开+自定义标签」两种状态，存到上面两个路径。

- [ ] **Step 2: 更新 `HANDOFF.md` 与 `TASKS.md`**

HANDOFF 的 Current State 增加：过敏原选择器已改为 6+更多+自定义；TASKS 增加已完成项并清理旧等待项。

- [ ] **Step 3: 提交**

```bash
git add docs/assets/2026-12-08-allergen-picker-collapsed.png
git commit -m "docs: add collapsed allergen picker screenshot" -m "记录默认 6 项状态的手机截图。"
git add docs/assets/2026-12-08-allergen-picker-expanded.png
git commit -m "docs: add expanded allergen picker screenshot" -m "记录更多过敏原展开与自定义标签状态的手机截图。"
git add HANDOFF.md
git commit -m "docs: hand off allergen picker redesign" -m "接力棒记录选择器改造完成与下一步。"
git add TASKS.md
git commit -m "docs: update task board for allergen picker" -m "任务板标记过敏原选择器完成。"
```
