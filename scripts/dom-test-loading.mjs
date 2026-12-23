// Behaviour tests for the loading-screen food trivia.
// The trivia logic lives in its own <script> block that touches no DOM,
// so Node can rip it out and evaluate it directly.
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const html = fs.readFileSync(path.join(here, "..", "web", "index.html"), "utf8");
const i18nSrc = fs.readFileSync(path.join(here, "..", "web", "i18n.js"), "utf8");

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

const block = [...html.matchAll(/<script>([\s\S]*?)<\/script>/g)]
  .map((m) => m[1])
  .find((src) => src.includes("var FOOD_TRIVIA"));
assert(block, "no <script> block defining var FOOD_TRIVIA");

const sandbox = { window: {} };
new Function("window", block)(sandbox.window);
const T = sandbox.window.TMB_TRIVIA;
assert(T, "window.TMB_TRIVIA is not defined");

const scenarios = [];
function scenario(name, fn) {
  scenarios.push({ name, fn });
}

scenario("目的地归一化：常见写法都落到泰国池", () => {
  for (const country of ["Thailand", "TH", "泰国", " 曼谷 ", "bangkok", "Chiang Mai", "phuket", "ประเทศไทย", "กรุงเทพฯ"]) {
    eq(T.pool(country), "TH", `pool(${JSON.stringify(country)})`);
  }
});

scenario("目的地归一化：印尼写法都落到印尼池", () => {
  for (const country of ["Indonesia", "ID", "印度尼西亚", "印尼", "巴厘", "巴厘岛", "Bali", "jakarta", "yogyakarta", "爪哇"]) {
    eq(T.pool(country), "ID", `pool(${JSON.stringify(country)})`);
  }
});

scenario("目的地归一化：越南写法都落到越南池", () => {
  for (const country of ["Vietnam", "VN", "越南", "河内", "hanoi", "胡志明市", "西贡", "saigon", "会安", "hoi an", "việt nam"]) {
    eq(T.pool(country), "VN", `pool(${JSON.stringify(country)})`);
  }
});

scenario("越南：前 3 条来自越南池且不重复", () => {
  const rotation = T.createRotation("Vietnam");
  const head = [rotation.next(), rotation.next(), rotation.next()];
  for (const text of head) assert(T.data.VN && T.data.VN.includes(text), `不在越南池: ${text}`);
  eq(new Set(head).size, 3, "前 3 条应互不相同");
});

scenario("目的地归一化：日本写法都落到日本池", () => {
  for (const country of ["Japan", "JP", "日本", "东京", "tokyo", "大阪", "osaka", "京都", "kyoto", "北海道", "hokkaido"]) {
    eq(T.pool(country), "JP", `pool(${JSON.stringify(country)})`);
  }
});

scenario("日本：前 3 条来自日本池且不重复", () => {
  const rotation = T.createRotation("Japan");
  const head = [rotation.next(), rotation.next(), rotation.next()];
  for (const text of head) assert(T.data.JP && T.data.JP.includes(text), `不在日本池: ${text}`);
  eq(new Set(head).size, 3, "前 3 条应互不相同");
});

scenario("目的地归一化：韩国写法都落到韩国池", () => {
  for (const country of ["South Korea", "Korea", "KR", "韩国", "首尔", "seoul", "釜山", "busan", "济州", "jeju"]) {
    eq(T.pool(country), "KR", `pool(${JSON.stringify(country)})`);
  }
});

scenario("韩国：前 3 条来自韩国池且不重复", () => {
  const rotation = T.createRotation("South Korea");
  const head = [rotation.next(), rotation.next(), rotation.next()];
  for (const text of head) assert(T.data.KR && T.data.KR.includes(text), `不在韩国池: ${text}`);
  eq(new Set(head).size, 3, "前 3 条应互不相同");
});

scenario("目的地归一化：马来西亚写法都落到马来西亚池", () => {
  for (const country of ["Malaysia", "MY", "马来西亚", "吉隆坡", "kuala lumpur", "槟城", "penang", "兰卡威", "langkawi"]) {
    eq(T.pool(country), "MY", `pool(${JSON.stringify(country)})`);
  }
});

scenario("马来西亚：前 3 条来自马来西亚池且不重复", () => {
  const rotation = T.createRotation("Malaysia");
  const head = [rotation.next(), rotation.next(), rotation.next()];
  for (const text of head) assert(T.data.MY && T.data.MY.includes(text), `不在马来西亚池: ${text}`);
  eq(new Set(head).size, 3, "前 3 条应互不相同");
});

scenario("目的地归一化：新加坡写法都落到新加坡池", () => {
  for (const country of ["Singapore", "SG", "新加坡", "狮城", "singapura"]) {
    eq(T.pool(country), "SG", `pool(${JSON.stringify(country)})`);
  }
});

scenario("新加坡：前 3 条来自新加坡池且不重复", () => {
  const rotation = T.createRotation("Singapore");
  const head = [rotation.next(), rotation.next(), rotation.next()];
  for (const text of head) assert(T.data.SG && T.data.SG.includes(text), `不在新加坡池: ${text}`);
  eq(new Set(head).size, 3, "前 3 条应互不相同");
});

scenario("目的地归一化：菲律宾写法都落到菲律宾池", () => {
  for (const country of ["Philippines", "PH", "菲律宾", "马尼拉", "manila", "宿务", "cebu", "长滩", "boracay"]) {
    eq(T.pool(country), "PH", `pool(${JSON.stringify(country)})`);
  }
});

scenario("菲律宾：前 3 条来自菲律宾池且不重复", () => {
  const rotation = T.createRotation("Philippines");
  const head = [rotation.next(), rotation.next(), rotation.next()];
  for (const text of head) assert(T.data.PH && T.data.PH.includes(text), `不在菲律宾池: ${text}`);
  eq(new Set(head).size, 3, "前 3 条应互不相同");
});

scenario("目的地归一化：中国写法都落到中国池", () => {
  for (const country of ["China", "CN", "中国", "北京", "beijing", "上海", "shanghai", "成都", "chengdu", "西安", "xian", "广州", "guangzhou", "重庆", "chongqing"]) {
    eq(T.pool(country), "CN", `pool(${JSON.stringify(country)})`);
  }
});

scenario("中国：前 3 条来自中国池且不重复", () => {
  const rotation = T.createRotation("China");
  const head = [rotation.next(), rotation.next(), rotation.next()];
  for (const text of head) assert(T.data.CN && T.data.CN.includes(text), `不在中国池: ${text}`);
  eq(new Set(head).size, 3, "前 3 条应互不相同");
});

scenario("目的地归一化：台湾写法都落到台湾池", () => {
  for (const country of ["Taiwan", "TW", "台湾", "臺灣", "台北", "taipei", "台南", "tainan", "高雄", "kaohsiung"]) {
    eq(T.pool(country), "TW", `pool(${JSON.stringify(country)})`);
  }
});

scenario("台湾：前 3 条来自台湾池且不重复", () => {
  const rotation = T.createRotation("Taiwan");
  const head = [rotation.next(), rotation.next(), rotation.next()];
  for (const text of head) assert(T.data.TW && T.data.TW.includes(text), `不在台湾池: ${text}`);
  eq(new Set(head).size, 3, "前 3 条应互不相同");
});

scenario("目的地归一化：香港写法都落到香港池", () => {
  for (const country of ["Hong Kong", "HK", "香港", "hongkong"]) {
    eq(T.pool(country), "HK", `pool(${JSON.stringify(country)})`);
  }
});

scenario("香港：前 3 条来自香港池且不重复", () => {
  const rotation = T.createRotation("Hong Kong");
  const head = [rotation.next(), rotation.next(), rotation.next()];
  for (const text of head) assert(T.data.HK && T.data.HK.includes(text), `不在香港池: ${text}`);
  eq(new Set(head).size, 3, "前 3 条应互不相同");
});

scenario("目的地归一化：印度写法都落到印度池", () => {
  for (const country of ["India", "IN", "印度", "新德里", "delhi", "new delhi", "孟买", "mumbai", "果阿", "goa", "加尔各答", "kolkata"]) {
    eq(T.pool(country), "IN", `pool(${JSON.stringify(country)})`);
  }
});

scenario("印度：前 3 条来自印度池且不重复", () => {
  const rotation = T.createRotation("India");
  const head = [rotation.next(), rotation.next(), rotation.next()];
  for (const text of head) assert(T.data.IN && T.data.IN.includes(text), `不在印度池: ${text}`);
  eq(new Set(head).size, 3, "前 3 条应互不相同");
});

scenario("开屏精选：每池 8 条精选且都在池内", () => {
  assert(typeof T.featured === "function", "TMB_TRIVIA.featured 不是函数");
  for (const key of Object.keys(T.data)) {
    eq(T.featured(key).length, 8, key + " 精选数量");
    eq(new Set(T.featured(key)).size, 8, key + " 精选不重复");
    for (const text of T.featured(key)) assert(T.data[key].includes(text), key + " 精选不在池内: " + text);
  }
});

scenario("开屏精选：连续 15 轮前三条都只来自精选", () => {
  const featuredTH = new Set(T.featured("TH"));
  for (let r = 0; r < 15; r++) {
    const rotation = T.createRotation("Thailand");
    for (let i = 0; i < 3; i++) {
      const text = rotation.next();
      assert(featuredTH.has(text), "第 " + (r + 1) + " 轮前三条出现非精选: " + text);
    }
  }
});

scenario("开屏精选：未知目的地前三条来自世界精选", () => {
  const featuredWorld = new Set(T.featured("WORLD"));
  for (let r = 0; r < 12; r++) {
    const rotation = T.createRotation("Brazil");
    for (let i = 0; i < 3; i++) {
      const text = rotation.next();
      assert(featuredWorld.has(text), "第 " + (r + 1) + " 轮世界开屏出现非精选: " + text);
    }
  }
});

scenario("目的地为空或识别不了时返回 null", () => {
  for (const country of ["", "   ", null, undefined, "Brazil", "巴西"]) {
    eq(T.pool(country), null, `pool(${JSON.stringify(country)})`);
  }
});

scenario("三个池的数量与节奏符合 spec", () => {
  eq(T.data.TH.length, 30, "泰国池数量");
  eq(T.data.ID.length, 30, "印尼池数量");
  eq((T.data.VN || []).length, 30, "越南池数量");
  eq((T.data.JP || []).length, 30, "日本池数量");
  eq((T.data.KR || []).length, 30, "韩国池数量");
  eq((T.data.MY || []).length, 30, "马来西亚池数量");
  eq((T.data.SG || []).length, 30, "新加坡池数量");
  eq((T.data.PH || []).length, 30, "菲律宾池数量");
  eq((T.data.CN || []).length, 30, "中国池数量");
  eq((T.data.TW || []).length, 30, "台湾池数量");
  eq((T.data.HK || []).length, 30, "香港池数量");
  eq((T.data.IN || []).length, 30, "印度池数量");
  eq(T.data.WORLD.length, 26, "世界池数量");
  eq(T.interval, 3000, "轮播间隔");
});

scenario("泰国：前 3 条来自泰国池且不重复，第 4 条进世界池", () => {
  const rotation = T.createRotation("Thailand");
  const head = [rotation.next(), rotation.next(), rotation.next()];
  for (const text of head) assert(T.data.TH.includes(text), `第 ${head.indexOf(text) + 1} 条不在泰国池: ${text}`);
  eq(new Set(head).size, 3, "前 3 条应互不相同");
  const fourth = rotation.next();
  assert(T.data.WORLD.includes(fourth), `第 4 条不在世界池: ${fourth}`);
});

scenario("印尼：前 3 条来自印尼池且不重复", () => {
  const rotation = T.createRotation("Indonesia");
  const head = [rotation.next(), rotation.next(), rotation.next()];
  for (const text of head) assert(T.data.ID.includes(text), `不在印尼池: ${text}`);
  eq(new Set(head).size, 3, "前 3 条应互不相同");
});

scenario("目的地识别不了时第一条就是世界池内容", () => {
  const rotation = T.createRotation("Brazil");
  const first = rotation.next();
  assert(T.data.WORLD.includes(first), `第一条不在世界池: ${first}`);
});

scenario("连续 30 条非空且相邻不重复", () => {
  const rotation = T.createRotation("Thailand");
  let previous = "";
  for (let i = 0; i < 30; i++) {
    const text = rotation.next();
    assert(typeof text === "string" && text.length > 0, `第 ${i + 1} 条为空`);
    assert(text !== previous, `第 ${i + 1} 条与上一条重复: ${text}`);
    previous = text;
  }
});

scenario("每条冷知识最多两行能放下（不超过 60 个字符）", () => {
  for (const [key, list] of Object.entries(T.data)) {
    for (const text of list) {
      assert(text.length <= 60, `${key} 池条目过长(${text.length}): ${text}`);
    }
  }
});

// ---------------------------------------------------------------- DOM 场景
// 复用 allergen 测试的 DOM stub 思路，把主脚本和 TMB_TRIVIA 一起求值，
// 并注入假定时器来手动推进冷知识轮播。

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
        this.className = this.className.split(/\s+/).filter((x) => x && x !== c).join(" ");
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
  matches(sel) {
    if (sel.startsWith("#")) return this.id === sel.slice(1);
    if (sel.startsWith(".")) return this.classList.contains(sel.slice(1));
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

const mainSrc = [...html.matchAll(/<script>([\s\S]*?)<\/script>/g)]
  .map((m) => m[1])
  .find((src) => src.includes("var STEPS"));
assert(mainSrc, "no main <script> block containing var STEPS");

function makePage({ country = "Thailand", reduced = false, failUpload = false } = {}) {
  const timers = new Map();
  let nextId = 1;
  const fakeSetTimeout = (fn, ms) => {
    const id = nextId++;
    timers.set(id, { fn, ms, type: "timeout" });
    return id;
  };
  const fakeSetInterval = (fn, ms) => {
    const id = nextId++;
    timers.set(id, { fn, ms, type: "interval" });
    return id;
  };
  const fakeClear = (id) => {
    timers.delete(id);
  };
  const runTimeouts = () => {
    for (const [id, t] of [...timers]) {
      if (t.type === "timeout") {
        timers.delete(id);
        t.fn();
      }
    }
  };
  const triviaTimers = () =>
    [...timers.values()].filter((t) => t.type === "interval" && t.ms === T.interval);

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
    createElement: (tag) => {
      const el = new El(tag);
      if (tag === "canvas") {
        el.width = 0;
        el.height = 0;
        el.getContext = () => ({ drawImage() {} });
        el.toBlob = (cb) => cb({});
      }
      return el;
    },
  };

  const profile = {
    destination_country: country,
    allergen_list: "",
    target_language: "zh",
    daily_usage_count: 0,
  };
  const store = new Map([["tmb.access", "t"]]);
  const localStorage = {
    getItem: (k) => (store.has(k) ? store.get(k) : null),
    setItem: (k, v) => store.set(k, String(v)),
    removeItem: (k) => store.delete(k),
  };
  const jsonResp = (data) =>
    Promise.resolve({
      status: 200,
      ok: true,
      text: () => Promise.resolve(JSON.stringify(data)),
    });
  const fetchStub = (url) => {
    const u = String(url);
    if (u.includes("/api/v1/user/profile")) return jsonResp(profile);
    if (u.includes("/api/v1/auth/guest")) return jsonResp({ access_token: "t", refresh_token: "r" });
    if (u.includes("/api/v1/menu/analyze")) {
      if (failUpload) {
        return Promise.resolve({
          status: 500,
          ok: false,
          text: () => Promise.resolve(JSON.stringify({ detail: "boom" })),
        });
      }
      return new Promise(() => {}); // 上传一直挂起，覆盖层保持打开
    }
    return jsonResp({});
  };

  const window = {
    scrollTo() {},
    confirm: () => true,
    matchMedia: (q) => ({ matches: reduced, media: q }),
    createImageBitmap: () => Promise.resolve({ width: 10, height: 10 }),
  };

  for (const m of html.matchAll(/<[^>]*\sid="([^"]+)"[^>]*>/g)) {
    const tag = m[0];
    const el = get("#" + m[1]);
    if (/\shidden(\s|>)/.test(tag)) el.hidden = true;
    for (const a of tag.matchAll(/([\w-]+)="([^"]*)"/g)) {
      if (a[1] === "class") el.className = a[2];
      else if (a[1] !== "id") el.setAttribute(a[1], a[2]);
    }
  }

  new Function("window", block)(window);
  new Function("window", i18nSrc)(window);
  new Function(
    "document", "window", "localStorage", "fetch", "createImageBitmap",
    "setTimeout", "clearTimeout", "setInterval", "clearInterval",
    mainSrc,
  )(
    document, window, localStorage, fetchStub,
    () => Promise.resolve({ width: 10, height: 10 }),
    fakeSetTimeout, fakeClear, fakeSetInterval, fakeClear,
  );

  const page = {
    get,
    flush: async () => {
      for (let i = 0; i < 5; i++) await new Promise((r) => setTimeout(r, 0));
    },
    fireFile: () => {
      const input = get("#file-album");
      const ev = {
        target: { files: [{}], value: "x" },
        preventDefault() {},
      };
      for (const fn of input.listeners.change || []) fn(ev);
    },
    trivia: () => get("#loading-trivia").textContent,
    loadingHidden: () => get("#loading").classList.contains("hidden"),
    hasTriviaTimer: () => triviaTimers().length > 0,
    fireTrivia: (times = 1) => {
      for (let i = 0; i < times; i++) {
        const hits = triviaTimers();
        assert(hits.length >= 1, "冷知识 3000ms 定时器不存在");
        hits[0].fn();
        runTimeouts(); // 推进淡入淡出用的 150ms 定时器
      }
    },
  };
  return page;
}

scenario("覆盖层打开时立即显示泰国冷知识，前 3 条不重复，第 4 条进世界池", async () => {
  const p = makePage({ country: "Thailand" });
  await p.flush();
  p.fireFile();
  eq(p.loadingHidden(), false, "覆盖层应可见");
  const seq = [p.trivia()];
  assert(T.data.TH.includes(seq[0]), `第一条不在泰国池: ${seq[0]}`);
  p.fireTrivia(1);
  seq.push(p.trivia());
  p.fireTrivia(1);
  seq.push(p.trivia());
  for (const text of seq) assert(T.data.TH.includes(text), `前 3 条应都在泰国池: ${text}`);
  eq(new Set(seq).size, 3, "前 3 条应互不相同");
  p.fireTrivia(1);
  const fourth = p.trivia();
  assert(T.data.WORLD.includes(fourth), `第 4 条应进世界池: ${fourth}`);
  assert(fourth !== seq[2], "第 4 条不应与第 3 条重复");
});

scenario("目的地识别不了时第一条就是世界池内容", async () => {
  const p = makePage({ country: "Brazil" });
  await p.flush();
  p.fireFile();
  assert(T.data.WORLD.includes(p.trivia()), `第一条应进世界池: ${p.trivia()}`);
});

scenario("prefers-reduced-motion 时不加淡入类，文字仍然切换", async () => {
  const p = makePage({ country: "Thailand", reduced: true });
  await p.flush();
  p.fireFile();
  const first = p.trivia();
  assert(T.data.TH.includes(first), `第一条应在泰国池: ${first}`);
  assert(!p.get("#loading-trivia").className.includes("fade"), "减少动效时不应出现 fade 类");
  p.fireTrivia(1);
  const second = p.trivia();
  assert(second !== first, "减少动效时文字仍应切换");
  assert(!p.get("#loading-trivia").className.includes("fade"), "切换后仍不应出现 fade 类");
});

scenario("解析失败关闭覆盖层后，冷知识定时器被清除", async () => {
  const p = makePage({ country: "Thailand", failUpload: true });
  await p.flush();
  p.fireFile();
  assert(p.hasTriviaTimer(), "覆盖层打开时应有冷知识定时器在跑");
  await p.flush();
  eq(p.loadingHidden(), true, "失败后覆盖层应隐藏");
  eq(p.hasTriviaTimer(), false, "失败后冷知识定时器应已清除");
});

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
