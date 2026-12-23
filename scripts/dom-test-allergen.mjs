// Behaviour tests for the H5 allergen picker.
// Runs the real inline script from web/index.html against a minimal DOM stub,
// so it needs no browser and no npm dependencies. Driven by verify_bot.py.
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const html = fs.readFileSync(path.join(here, "..", "web", "index.html"), "utf8");
const i18nSrc = fs.readFileSync(path.join(here, "..", "web", "i18n.js"), "utf8");
const src = [...html.matchAll(/<script>([\s\S]*?)<\/script>/g)]
  .map((m) => m[1])
  .find((s) => s.includes("var ALLERGENS"));
if (!src) throw new Error("no main <script> block containing var ALLERGENS");

let failures = 0;
const results = [];

function assert(cond, message) {
  if (!cond) throw new Error(message);
}
function eq(actual, expected, what) {
  const a = JSON.stringify(actual);
  const b = JSON.stringify(expected);
  assert(a === b, `${what}: expected ${b}, got ${a}`);
}

class El {
  constructor(tag = "div", id = "") {
    this.tagName = String(tag).toUpperCase();
    this.id = id;
    this.children = [];
    this.parentNode = null;
    this.className = "";
    this.dataset = {};
    this.attrs = {};
    this.hidden = false;
    this.value = "";
    this.listeners = {};
    this._text = "";
    this.classList = {
      add: (c) => {
        const parts = new Set(this.className.split(/\s+/).filter(Boolean));
        parts.add(c);
        this.className = [...parts].join(" ");
      },
      remove: (c) => {
        this.className = this.className
          .split(/\s+/)
          .filter((x) => x && x !== c)
          .join(" ");
      },
      contains: (c) => this.className.split(/\s+/).includes(c),
      toggle: (c, force) => {
        const on = force === undefined ? !this.classList.contains(c) : !!force;
        if (on) this.classList.add(c);
        else this.classList.remove(c);
        return on;
      },
    };
  }
  get innerHTML() {
    return this._html || "";
  }
  set innerHTML(v) {
    this._html = String(v);
    if (v === "") this.children = [];
  }
  get textContent() {
    return this._text + this.children.map((c) => c.textContent).join("");
  }
  set textContent(v) {
    this._text = String(v);
    this.children = [];
  }
  appendChild(child) {
    child.parentNode = this;
    this.children.push(child);
    return child;
  }
  setAttribute(k, v) {
    this.attrs[k] = String(v);
  }
  getAttribute(k) {
    return this.attrs[k];
  }
  removeAttribute(k) {
    delete this.attrs[k];
  }
  addEventListener(type, fn) {
    (this.listeners[type] ||= []).push(fn);
  }
  focus() {
    this.focused = true;
  }
  matches(sel) {
    if (sel.startsWith("#")) return this.id === sel.slice(1);
    if (sel.startsWith(".")) return this.classList.contains(sel.slice(1));
    if (sel.startsWith("[")) {
      const m = sel.match(/^\[([\w-]+)(?:="([^"]*)")?\]$/);
      if (!m) return false;
      const [, name, value] = m;
      const actual = this.dataset[name] ?? this.attrs[name];
      return value === undefined ? actual !== undefined : String(actual) === value;
    }
    return this.tagName === sel.toUpperCase();
  }
  closest(sel) {
    let node = this;
    while (node) {
      if (node.matches && node.matches(sel)) return node;
      node = node.parentNode;
    }
    return null;
  }
}

function makePage(seedAllergenList) {
  const registry = new Map();
  const get = (sel) => {
    if (!registry.has(sel)) {
      const el = new El("div", sel.startsWith("#") ? sel.slice(1) : "");
      if (sel.startsWith(".")) el.className = sel.slice(1);
      registry.set(sel, el);
    }
    return registry.get(sel);
  };

  const document = {
    querySelector: (sel) => get(sel),
    getElementById: (id) => get("#" + id),
    querySelectorAll: () => [],
    createElement: (tag) => new El(tag),
  };

  const profile = {
    allergen_list: seedAllergenList,
    target_language: "zh",
    daily_usage_count: 0,
    access_token: "t",
    refresh_token: "r",
  };
  const store = new Map();
  const localStorage = {
    getItem: (k) => (store.has(k) ? store.get(k) : null),
    setItem: (k, v) => store.set(k, String(v)),
    removeItem: (k) => store.delete(k),
  };
  let failFetch = false;
  const fetchStub = () => {
    if (failFetch) return Promise.reject(new TypeError("Failed to fetch"));
    return Promise.resolve({
      status: 200,
      ok: true,
      text: () => Promise.resolve(JSON.stringify(profile)),
    });
  };

  const window = { scrollTo() {}, confirm: () => true };

  // The stub does not parse HTML, so seed the initial attributes of each element.
  for (const m of html.matchAll(/<[^>]*\sid="([^"]+)"[^>]*>/g)) {
    const tag = m[0];
    const el = get("#" + m[1]);
    if (/\shidden(\s|>)/.test(tag)) el.hidden = true;
    for (const a of tag.matchAll(/([\w-]+)="([^"]*)"/g)) {
      if (a[1] !== "id") el.setAttribute(a[1], a[2]);
    }
  }

  new Function("window", i18nSrc)(window);
  new Function("document", "window", "localStorage", "fetch", "setTimeout", "clearTimeout", src)(
    document,
    window,
    localStorage,
    fetchStub,
    setTimeout,
    clearTimeout,
  );

  const page = {
    get,
    snapshot: {
      tags: () =>
        get("#allergen-selected").children
          .filter((c) => c.classList.contains("tag"))
          .map((c) => c.children[0].textContent),
      tagKeys: () =>
        get("#allergen-selected").children
          .filter((c) => c.classList.contains("tag"))
          .map((c) => c.dataset.key),
      chipKeys: (grid) => get(grid).children.map((c) => c.dataset.key),
      chip: (grid, key) => get(grid).children.find((c) => c.dataset.key === key),
      pressed: (grid) =>
        get(grid).children.filter((c) => c.getAttribute("aria-pressed") === "true").map((c) => c.dataset.key),
      error: () => (get("#allergen-custom-error").hidden ? "" : get("#allergen-custom-error").textContent),
      dirty: () => !get("#allergen-dirty").hidden,
      toast: () => get("#toast").textContent,
      emptyLabel: () =>
        get("#allergen-selected").children.some((c) => c.classList.contains("tag"))
          ? ""
          : get("#allergen-selected").textContent,
    },
    fire: (el, type = "click") => {
      const ev = { target: el, key: "", closest: (s) => el.closest(s), preventDefault() {} };
      for (const fn of el.listeners[type] || []) fn(ev);
      for (const fn of get("#view-me").listeners[type] || []) fn(ev);
    },
    addCustom: (raw) => {
      get("#allergen-custom").value = raw;
      const btn = get("#allergen-custom-add");
      page.fire(btn);
    },
    clickChip: (grid, key) => page.fire(page.snapshot.chip(grid, key)),
    clickTagRemove: (label) => {
      const tag = get("#allergen-selected").children.find(
        (c) => c.classList.contains("tag") && c.children[0].textContent === label,
      );
      assert(tag, `tag ${label} not found`);
      const x = tag.children.find((c) => c.tagName === "BUTTON");
      assert(x, "tag has no remove button");
      page.fire(x);
    },
    save: () => {
      page.fire(get("#btn-save"));
    },
    failNextFetch: () => {
      failFetch = true;
    },
    tick: () => new Promise((r) => setTimeout(r, 0)),
  };
  return page;
}

async function ready(page) {
  await page.tick();
  await page.tick();
  return page;
}

const scenarios = [];
function scenario(name, fn) {
  scenarios.push({ name, fn });
}

// ---------------------------------------------------------------- scenarios

scenario("默认只渲染 6 个常见项，更多区域 8 项且默认收起", async () => {
  const p = await ready(makePage(""));
  eq(p.snapshot.chipKeys("#allergen-common").length, 6, "常见项数量");
  eq(p.snapshot.chipKeys("#allergen-more-grid").length, 8, "更多项数量");
  eq(p.get("#allergen-more-grid").hidden, true, "更多区域初始隐藏");
  eq(p.get("#allergen-more").getAttribute("aria-expanded"), "false", "aria-expanded 初始值");
  eq(p.snapshot.emptyLabel(), "尚未选择", "空状态文案");
});

scenario("老数据里的别名/小写写法会正规化并去重，胶囊同步选中", async () => {
  const p = await ready(makePage("peanut, 花生, Mango, milk"));
  eq(p.snapshot.tags(), ["花生", "Mango", "奶制品"], "已选行去重并显示中文名");
  eq(p.snapshot.pressed("#allergen-common"), ["Peanut", "Milk"], "对应胶囊已选中");
});

scenario("自定义输入支持中文逗号/顿号/英文逗号混排并映射已知项", async () => {
  const p = await ready(makePage(""));
  p.addCustom("味精、乳糖，鱼");
  eq(p.snapshot.tags(), ["味精", "乳糖", "鱼"], "三个标签");
  eq(p.snapshot.pressed("#allergen-common"), ["Fish"], "鱼映射到常见项");
  eq(p.get("#allergen-custom").value, "", "输入框已清空");
});

scenario("重复项忽略大小写与中文别名", async () => {
  const p = await ready(makePage(""));
  p.addCustom("花生，peanut, PEANUT");
  eq(p.snapshot.tags(), ["花生"], "只保留一个标签");
  assert(p.snapshot.error().indexOf("已存在") >= 0, "提示已存在");
});

scenario("展开后选中芝麻再收起，芝麻仍在已选行", async () => {
  const p = await ready(makePage(""));
  p.fire(p.get("#allergen-more"));
  eq(p.get("#allergen-more").getAttribute("aria-expanded"), "true", "展开后 aria-expanded");
  eq(p.get("#allergen-more-grid").hidden, false, "更多区域展开");
  p.clickChip("#allergen-more-grid", "Sesame");
  p.fire(p.get("#allergen-more"));
  eq(p.get("#allergen-more-grid").hidden, true, "更多区域已收起");
  eq(p.snapshot.tags(), ["芝麻"], "收起后已选行仍可见");
});

scenario("删除标签后胶囊取消选中，删除按钮有 aria-label", async () => {
  const p = await ready(makePage("Sesame"));
  const tag = p.get("#allergen-selected").children.find((c) => c.classList.contains("tag"));
  const x = tag.children.find((c) => c.tagName === "BUTTON");
  assert(/移除/.test(x.getAttribute("aria-label") || ""), "删除按钮缺少 aria-label");
  p.clickTagRemove("芝麻");
  eq(p.snapshot.tags(), [], "标签已删除");
  eq(p.snapshot.emptyLabel(), "尚未选择", "回到空状态");
  eq(p.snapshot.pressed("#allergen-more-grid"), [], "芝麻取消选中");
});

scenario("自定义输入超过 20 个标签时提示且不改变已选", async () => {
  const p = await ready(makePage(""));
  const words = Array.from({ length: 25 }, (_, i) => `词条${i}`);
  p.addCustom(words.join("，"));
  eq(p.snapshot.tags(), [], "一个也没加");
  assert(p.snapshot.error().indexOf("20") >= 0, "提示上限");
});

scenario("胶囊切换也受 20 个标签上限约束", async () => {
  const p = await ready(makePage(""));
  const words = Array.from({ length: 20 }, (_, i) => `词条${i}`);
  p.addCustom(words.join("，"));
  eq(p.snapshot.tags().length, 20, "先加满 20 个");
  p.clickChip("#allergen-common", "Egg");
  eq(p.snapshot.tags().length, 20, "胶囊不再增加标签");
  assert(p.snapshot.error().indexOf("20") >= 0, "给出上限提示");
});

scenario("胶囊切换不重建胶囊节点，键盘焦点不会丢", async () => {
  const p = await ready(makePage(""));
  const before = p.snapshot.chip("#allergen-common", "Egg");
  p.clickChip("#allergen-common", "Egg");
  const after = p.snapshot.chip("#allergen-common", "Egg");
  assert(before === after, "胶囊节点被重建，焦点会掉到 body");
  eq(after.getAttribute("aria-pressed"), "true", "选中态已更新");
  p.clickChip("#allergen-common", "Egg");
  eq(p.snapshot.chip("#allergen-common", "Egg").getAttribute("aria-pressed"), "false", "可再次取消");
});

scenario("保存网络失败时给出中文可诊断提示", async () => {
  const p = await ready(makePage("Peanut"));
  p.failNextFetch();
  p.save();
  await p.tick();
  await p.tick();
  eq(p.snapshot.toast(), "网络连接失败，请检查网络后重试", "网络错误文案");
});

scenario("有未保存修改时显示提示，保存成功后清除", async () => {
  const p = await ready(makePage(""));
  eq(p.snapshot.dirty(), false, "初始无提示");
  p.clickChip("#allergen-common", "Egg");
  eq(p.snapshot.dirty(), true, "改动后提示");
  p.save();
  await p.tick();
  await p.tick();
  eq(p.snapshot.dirty(), false, "保存成功后清除");
});

// ------------------------------------------------------------------- runner

for (const { name, fn } of scenarios) {
  try {
    await fn();
    results.push(`PASS ${name}`);
  } catch (e) {
    failures++;
    results.push(`FAIL ${name}: ${e.message}`);
  }
}

console.log(results.join("\n"));
console.log(failures === 0 ? "\nALL PASS" : `\n${failures} FAILED`);
process.exit(failures === 0 ? 0 : 1);
