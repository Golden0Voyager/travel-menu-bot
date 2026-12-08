# 等待页美食冷知识 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 等待页按「3 条目的地冷知识 → 世界池随机」每 3 秒轮播，内容只讲食物、文化、习俗与风土。

**Architecture:** 冷知识的纯逻辑（数据、地区归一化、播放列表）放进 `web/index.html` 里独立的
`window.TMB_TRIVIA` 脚本块，不碰 DOM，因此 Node 可以直接求值测试；主脚本只负责定时器、文字替换与
淡入淡出。后端零改动。

**Tech Stack:** 原生 HTML/CSS/JS、FastAPI 静态页、pytest（`verify_bot.py`）、Node（无 npm 依赖）。

**Spec:** `docs/superpowers/specs/2026-12-08-loading-trivia-design.md`

## Global Constraints

- 只用 `uv` 执行 Python；测试命令为 `.venv/bin/pytest verify_bot.py -q`。
- 冷知识池固定为 `TH` 12 条、`ID` 10 条、`WORLD` 26 条，内容逐字取自 spec 的「内容」一节。
- 播放参数固定：每 3 秒一条；目的地池先随机 3 条不重复；之后世界池洗牌，播完一轮再洗。
- 全部为中文文案；不出现任何过敏原/风险提醒措辞。
- 不改后端、`models/schemas.py`、`MenuReport` 契约。
- 一文件一 commit；提交信息英文在前、中文在后。
- 不读取 `.env`，不打印任何 Key。

## Review Focus

- 目的地写成 `Thailand` / `TH` / `泰国` / `曼谷` / 带前后空格时，前 3 条仍来自泰国池。
- 目的地为空、未加载完或 `Japan` 时，第一条起就来自世界池，且不出现 `undefined`。
- 世界池播完一轮后重新洗牌，不出现同一条连续两次。
- 解析在 9 秒内结束时，只展示 1–3 条，关闭覆盖层后不再有定时器在跑。
- `prefers-reduced-motion: reduce` 时不出现淡入过渡类，文字仍然切换。

---

### Task 1: 冷知识纯逻辑模块

**Files:**
- Modify: `web/index.html`（在现有主 `<script>` 之前新增一个 `<script>` 块）
- Test: `verify_bot.py`（`test_h5_allergen_picker_progressive_disclosure` 之后）
- Test: `scripts/dom-test-loading.mjs`（新建）

**Interfaces:**
- Produces: `window.TMB_TRIVIA = { interval: number, data: {TH: string[], ID: string[], WORLD: string[]}, regions: {TH: string[], ID: string[]}, pool(country: string) -> "TH"|"ID"|null, createRotation(country: string) -> { next(): string } }`

- [ ] **Step 1: 写失败测试**

`verify_bot.py`：

```python
def test_h5_loading_trivia_structure(mobile_client):
    """等待页冷知识：纯逻辑脚本块、三个池与 3 秒节奏都要存在。"""
    html = mobile_client.get("/app").text
    assert 'id="loading-trivia"' in html
    assert "var FOOD_TRIVIA" in html
    assert "var TRIVIA_INTERVAL = 3000" in html
    for key in ("TH:", "ID:", "WORLD:"):
        assert key in html
    assert "window.TMB_TRIVIA" in html


def test_h5_loading_trivia_behaviour():
    """Node 直接求值 TMB_TRIVIA 脚本块，验证选池与轮播顺序。"""
    import shutil
    import subprocess
    from pathlib import Path

    node = shutil.which("node")
    if not node:
        pytest.skip("node not installed")
    script = Path(__file__).resolve().parent / "scripts" / "dom-test-loading.mjs"
    proc = subprocess.run([node, str(script)], capture_output=True, text=True, timeout=120, check=False)
    assert proc.returncode == 0, proc.stdout + proc.stderr
```

`scripts/dom-test-loading.mjs` 先只写断言骨架（取脚本块、求值、检查 `TMB_TRIVIA` 存在）。

- [ ] **Step 2: 跑测试确认失败**

Run: `.venv/bin/pytest verify_bot.py::test_h5_loading_trivia_structure verify_bot.py::test_h5_loading_trivia_behaviour -q`
Expected: FAIL，`assert 'id="loading-trivia"' in html` 不成立。

- [ ] **Step 3: 实现 `TMB_TRIVIA` 脚本块**

在 `web/index.html` 主 `<script>` 之前插入：

```html
<script>
(function () {
  var TRIVIA_INTERVAL = 3000;
  var HEAD_COUNT = 3;
  var REGIONS = {
    TH: ["thailand", "th", "泰国", "曼谷", "bangkok", "清迈", "chiang mai", "普吉", "phuket"],
    ID: ["indonesia", "id", "印度尼西亚", "印尼", "巴厘", "bali", "雅加达", "jakarta"]
  };
  var FOOD_TRIVIA = { TH: [...], ID: [...], WORLD: [...] };  // 逐字取自 spec
  function pool(country) { /* 归一化后查 REGIONS，命中返回键，否则 null */ }
  function shuffle(list) { /* Fisher-Yates，返回新数组 */ }
  function createRotation(country) {
    var key = pool(country);
    var head = shuffle(key ? FOOD_TRIVIA[key] : FOOD_TRIVIA.WORLD).slice(0, HEAD_COUNT);
    var tail = shuffle(FOOD_TRIVIA.WORLD.filter(function (t) { return head.indexOf(t) < 0; }));
    var queue = head.concat(tail);
    var index = 0;
    var last = "";
    return {
      next: function () {
        if (index >= queue.length) {
          queue = shuffle(FOOD_TRIVIA.WORLD);
          if (queue[0] === last) queue.push(queue.shift());
          index = 0;
        }
        last = queue[index++];
        return last;
      }
    };
  }
  window.TMB_TRIVIA = {
    interval: TRIVIA_INTERVAL,
    data: FOOD_TRIVIA,
    regions: REGIONS,
    pool: pool,
    createRotation: createRotation
  };
})();
</script>
```

- [ ] **Step 4: 补完 `scripts/dom-test-loading.mjs` 并跑**

断言（每条独立输出 PASS/FAIL，退出码 0 才算过）：

- `pool("Thailand") === "TH"`、`pool(" 泰国 ") === "TH"`、`pool("bangkok") === "TH"`
- `pool("Indonesia") === "ID"`、`pool("巴厘") === "ID"`
- `pool("") === null`、`pool("Japan") === null`
- `data.TH.length === 12`、`data.ID.length === 10`、`data.WORLD.length === 26`
- `interval === 3000`
- 泰国：连续 3 次 `next()` 都在 `data.TH` 且互不相同；第 4 次在 `data.WORLD`
- 印尼：连续 3 次 `next()` 都在 `data.ID` 且互不相同
- 空值：第 1 次 `next()` 就在 `data.WORLD`
- 连取 30 次：每次都是非空字符串，且相邻两次不相等

Run: `node scripts/dom-test-loading.mjs`
Expected: `ALL PASS`；然后
Run: `.venv/bin/pytest verify_bot.py::test_h5_loading_trivia_structure verify_bot.py::test_h5_loading_trivia_behaviour -q`
Expected: PASS。

- [ ] **Step 5: 提交**

```bash
git add web/index.html
git commit -m "feat: add food trivia pools and rotation logic" -m "新增按目的地分池的美食冷知识数据与轮播逻辑，纯逻辑独立成块便于测试。"
git add scripts/dom-test-loading.mjs
git commit -m "test: cover trivia pools and rotation order" -m "Node 直接求值 TMB_TRIVIA，验证选池、3 条目的地与相邻不重复。"
git add verify_bot.py
git commit -m "test: pin loading trivia structure" -m "锁定等待页冷知识的脚本块、三个池与 3 秒节奏。"
```

---

### Task 2: 等待页接入（覆盖层、淡入、减少动效）

**Files:**
- Modify: `web/index.html`（`#loading` 覆盖层结构、CSS、`showLoading`/`hideLoading`、`onFile`）
- Test: `scripts/dom-test-loading.mjs`（追加 DOM 场景）

**Interfaces:**
- Consumes: `window.TMB_TRIVIA.createRotation(country)`、`window.TMB_TRIVIA.interval`
- Produces: `#loading-trivia` 元素；`startTrivia(country)`、`stopTrivia()`（页面内部函数）

- [ ] **Step 1: 写失败的 DOM 场景**

在 `scripts/dom-test-loading.mjs` 追加（复用 allergen 测试里的 DOM stub 思路，并注入假定时器）：

- 触发 `#file-album` 的 `change`（`target.files=[{}]`）后：`#loading` 可见、`#loading-trivia` 文案属于 `data.TH`（profile 的 `destination_country` 设为 `"Thailand"`）。
- 手动执行记录下来的 3000ms 定时器回调 3 次：文案依次变化，前 3 条仍在 `data.TH`。
- `window.matchMedia("(prefers-reduced-motion: reduce)")` 返回 `{matches:true}` 时：`#loading-trivia` 的 `className` 不含 `fade`。
- 走完异步失败路径后：`#loading` 隐藏，且假定时器表里不再有 3000ms 的循环定时器。

Run: `node scripts/dom-test-loading.mjs`
Expected: FAIL（`#loading-trivia` 不存在 / 文案为空）。

- [ ] **Step 2: 改覆盖层结构与 CSS**

`#loading` 内、`#loading-steps` 之后加：

```html
<p class="loading-trivia" id="loading-trivia" aria-live="off"></p>
```

CSS（挨着 `.loading-steps`）：

```css
.loading-trivia{margin-top:20px;padding:0 28px;max-width:340px;font-size:13px;line-height:1.55;color:var(--muted);text-align:center;opacity:1;transition:opacity .3s;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.loading-trivia.fade{opacity:0}
@media (prefers-reduced-motion: reduce){.loading-trivia{transition:none}}
```

- [ ] **Step 3: 接入启动与停止**

主脚本里实现：

```js
var triviaTimer = null;
var triviaFadeTimer = null;

function setTriviaText(text, animate) { /* animate=false 直接换字；true 先加 .fade，150ms 后换字并移除 */ }
function startTrivia(country) {
  // 读 window.TMB_TRIVIA；首条立即显示；clearInterval 后每 interval 调 setTriviaText(rotation.next(), animate)
  // animate 由 window.matchMedia("(prefers-reduced-motion: reduce)").matches 取反决定
}
function stopTrivia() { /* clearInterval + clearTimeout */ }
```

`showLoading()` 末尾调用 `startTrivia(profile && profile.destination_country)`；`hideLoading()` 调用 `stopTrivia()`。

- [ ] **Step 4: 跑测试确认通过**

Run: `node scripts/dom-test-loading.mjs` → `ALL PASS`
Run: `.venv/bin/pytest verify_bot.py -q` → PASS（全绿）

- [ ] **Step 5: 提交**

```bash
git add web/index.html
git commit -m "feat: show rotating food trivia while the menu is analysed" -m "等待页接入冷知识轮播：首条立即显示、每 3 秒切换、关闭即停表，减少动效时不做淡入。"
git add scripts/dom-test-loading.mjs
git commit -m "test: cover trivia wiring on the loading overlay" -m "验证覆盖层打开即有目的地冷知识、切换顺序与关闭后停表。"
```

---

### Task 3: 截图与接力

**Files:**
- Create: `docs/assets/2026-12-08-loading-trivia.png`
- Modify: `HANDOFF.md`、`TASKS.md`

- [ ] **Step 1: 截图**

本地启动（临时库 + 假 Key），用 390×844 视口触发一次上传，等覆盖层出现后截图，存到上述路径。截图里要能看到转圈、标题、步骤文案与冷知识各一行。

- [ ] **Step 2: 更新 `HANDOFF.md` 与 `TASKS.md`**

Current State 记录等待页冷知识上线；TASKS 增加完成项并保留待办。

- [ ] **Step 3: 提交**

```bash
git add docs/assets/2026-12-08-loading-trivia.png
git commit -m "docs: add loading trivia screenshot" -m "记录等待页冷知识的手机截图。"
git add HANDOFF.md
git commit -m "docs: hand off loading trivia" -m "接力棒记录等待页冷知识与下一步。"
git add TASKS.md
git commit -m "docs: update task board for loading trivia" -m "任务板标记等待页冷知识完成。"
```
