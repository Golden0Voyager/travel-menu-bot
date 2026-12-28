// Behaviour tests for H5 multilingual support (language resolution, selectors,
// persistence, RTL, guest login payload, target-language auto alignment).
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const html = fs.readFileSync(path.join(here, "..", "web", "index.html"), "utf8");
const i18nSrc = fs.readFileSync(path.join(here, "..", "web", "i18n.js"), "utf8");
const mainSrc = [...html.matchAll(/<script>([\s\S]*?)<\/script>/g)]
  .map((m) => m[1])
  .find((s) => s.includes("var ALLERGENS"));
assert(mainSrc, "no main <script> block containing var ALLERGENS");

function assert(cond, message) {
  if (!cond) throw new Error(message);
}
function eq(actual, expected, what) {
  const a = JSON.stringify(actual);
  const b = JSON.stringify(expected);
  assert(a === b, `${what}: expected ${b}, got ${a}`);
}

const i18nSandbox = { window: {} };
new Function("window", i18nSrc)(i18nSandbox.window);
const I18N = i18nSandbox.window.TMB_I18N;
assert(I18N, "web/i18n.js did not define TMB_I18N");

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
    this._html = "";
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
    return this._html;
  }
  set innerHTML(v) {
    this._html = String(v);
    if (v === "") this.children = [];
  }
  get textContent() {
    if (this._text) return this._text;
    return this.children.map((c) => c.textContent).join("");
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
    if (sel.startsWith("[")) {
      const m = sel.match(/^\[([\w-]+)(?:="([^"]*)")?\]$/);
      if (!m) return false;
      const [, name, value] = m;
      const actual = this.attrs[name];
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

function makePage(options = {}) {
  const opts = {
    storedLang: options.storedLang,
    navigatorLanguage: options.navigatorLanguage,
    navigatorLanguages: options.navigatorLanguages,
    profile: Object.assign(
      { allergen_list: "", target_language: "zh", daily_usage_count: 0 },
      options.profile || {},
    ),
    token: options.token === undefined ? true : options.token,
    loadI18n: options.loadI18n !== false,
    sessions: options.sessions,
    sessionDetail: options.sessionDetail,
    confirmResult: options.confirmResult,
    pendingAnalyze: options.pendingAnalyze === true,
    analyzeTask: options.analyzeTask,
    fakeTimers: options.fakeTimers === true,
    initialStore: options.initialStore,
    networkDown: options.networkDown === true,
    phraseResponse: options.phraseResponse,
    loreResponse: options.loreResponse,
    loreResponses: options.loreResponses,
    uploadPlan: options.uploadPlan ? options.uploadPlan.slice() : null,
    pollPlan: options.pollPlan ? options.pollPlan.slice() : null,
    batchPhraseResponses: options.batchPhraseResponses ? options.batchPhraseResponses.slice() : null,
    batchPhrase: options.batchPhrase,
  };
  const registry = new Map();
  const get = (sel) => {
    if (!registry.has(sel)) {
      const el = new El("div", sel.startsWith("#") ? sel.slice(1) : "");
      if (sel.startsWith(".")) el.className = sel.slice(1);
      registry.set(sel, el);
    }
    return registry.get(sel);
  };
  const i18nNodes = [];
  const placeholderNodes = [];
  const ariaNodes = [];
  const toggleBtnRegistry = [];
  const tabs = [...html.matchAll(/<button([^>]*\sdata-tab="([^"]+)"[^>]*)>/g)].map((m) => {
    const el = new El("button");
    el.dataset.tab = m[2];
    const cls = m[1].match(/\sclass="([^"]*)"/);
    if (cls) el.className = cls[1];
    return el;
  });
  const views = () => [
    get("#view-home"), get("#view-history"), get("#view-detail"), get("#view-me"),
  ];

  const documentElement = { lang: "zh-CN", dir: "" };
  const document = {
    title: "",
    documentElement,
    querySelector: (sel) => get(sel),
    getElementById: (id) => get("#" + id),
    querySelectorAll: (sel) => {
      if (sel === ".tab") return tabs;
      if (sel === ".view") return views();
      if (sel === "[data-i18n]") return i18nNodes;
      if (sel === "[data-i18n-placeholder]") return placeholderNodes;
      if (sel === "[data-i18n-aria-label]") return ariaNodes;
      if (sel === "[data-shortlist-toggle]") return toggleBtnRegistry;
      return [];
    },
    createElement: (tag) => {
      const el = new El(tag);
      if (tag === "canvas") {
        el.width = 0;
        el.height = 0;
        el.getContext = () => ({ drawImage() {} });
        el.toBlob = (cb) => cb(new Blob(["x"], { type: "image/jpeg" }));
      }
      return el;
    },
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
  const provBlock = html.match(/<select[^>]*id="provider-select"[^>]*>([\s\S]*?)<\/select>/);
  get("#provider-select").options = provBlock
    ? [...provBlock[1].matchAll(/<option[^>]*value="([^"]*)"[^>]*>/g)].map((m) => ({ value: m[1] }))
    : [];
  const thinkBlock = html.match(/<select[^>]*id="thinking-select"[^>]*>([\s\S]*?)<\/select>/);
  get("#thinking-select").options = thinkBlock
    ? [...thinkBlock[1].matchAll(/<option[^>]*value="([^"]*)"[^>]*>/g)].map((m) => ({ value: m[1] }))
    : [];
  // Seed data-i18n / placeholder / aria nodes from the real HTML so applyStaticI18n is truly exercised.
  for (const m of html.matchAll(/<([a-zA-Z0-9]+)([^>]*)>/g)) {
    const tagName = m[1];
    const attrsRaw = m[2];
    if (!/data-i18n/.test(attrsRaw)) continue;
    const attrMap = {};
    for (const a of attrsRaw.matchAll(/([\w-]+)="([^"]*)"/g)) attrMap[a[1]] = a[2];
    let el;
    if (attrMap.id) {
      el = get("#" + attrMap.id);
    } else {
      el = new El(tagName);
      for (const [k, v] of Object.entries(attrMap)) {
        if (k === "class") el.className = v;
        else el.setAttribute(k, v);
      }
    }
    if (attrMap["data-i18n"]) i18nNodes.push(el);
    if (attrMap["data-i18n-placeholder"]) placeholderNodes.push(el);
    if (attrMap["data-i18n-aria-label"]) ariaNodes.push(el);
  }
  for (const m of html.matchAll(/<([a-zA-Z0-9]+)([^>]*data-i18n="[^"]+"[^>]*)>([^<]*)<\/\1>/g)) {
    const attrMap = {};
    for (const a of m[2].matchAll(/([\w-]+)="([^"]*)"/g)) attrMap[a[1]] = a[2];
    const el = attrMap.id ? get("#" + attrMap.id) : i18nNodes.find((n) => n.getAttribute("data-i18n") === attrMap["data-i18n"]);
    if (el) el.textContent = m[3];
  }

  const store = new Map();
  if (opts.initialStore instanceof Map) {
    for (const [k, v] of opts.initialStore) store.set(k, v);
  } else if (opts.initialStore && typeof opts.initialStore === "object") {
    for (const [k, v] of Object.entries(opts.initialStore)) store.set(k, v);
  }
  if (opts.storedLang) store.set("tmb.lang", opts.storedLang);
  if (opts.token) {
    store.set("tmb.access", "token-1");
    store.set("tmb.refresh", "refresh-1");
  }
  const localStorage = {
    getItem: (k) => (store.has(k) ? store.get(k) : null),
    setItem: (k, v) => store.set(k, String(v)),
    removeItem: (k) => store.delete(k),
  };

  const requests = [];
  const profile = opts.profile;
  const response = (status, data) => ({
    status,
    ok: status >= 200 && status < 300,
    text: () => Promise.resolve(data === undefined ? "" : JSON.stringify(data)),
  });
  let failMode = null;
  const fetchStub = (url, init = {}) => {
    const u = String(url);
    const method = (init.method || "GET").toUpperCase();
    const body = init.body && typeof init.body === "string" ? JSON.parse(init.body) : undefined;
    let formInfo = null;
    if (init.body && typeof init.body.getAll === "function") {
      formInfo = {
        imageCount: init.body.getAll("image").length,
        imagesCount: init.body.getAll("images").length,
        hasThinking: typeof init.body.get === "function" && init.body.get("thinking") !== null,
      };
    }
    requests.push({ url: u, method, body, formInfo });
    if (opts.networkDown) return Promise.reject(new TypeError("Failed to fetch"));
    if (failMode) {
      const mode = failMode;
      failMode = null;
      if (mode === "network") return Promise.reject(new TypeError("Failed to fetch"));
      return Promise.reject(new Error(""));
    }
    if (u.includes("/api/v1/auth/guest")) {
      return Promise.resolve(response(200, { access_token: "token-1", refresh_token: "refresh-1" }));
    }
    if (u.includes("/api/v1/user/profile")) {
      if (method === "PUT") {
        Object.assign(profile, body || {});
        return Promise.resolve(response(200, Object.assign({ id: 1 }, profile)));
      }
      return Promise.resolve(response(200, Object.assign({ id: 1 }, profile)));
    }
    if (u.includes("/api/v1/menu/history")) {
      const sessions = opts.sessions || [];
      return Promise.resolve(response(200, { sessions, total: sessions.length }));
    }
    const detailMatch = u.match(/\/api\/v1\/menu\/(\d+)(?:$|\?)/);
    if (detailMatch) {
      const detail = opts.sessionDetail || { id: Number(detailMatch[1]), report: null, result_text: "x" };
      return Promise.resolve(response(200, detail));
    }
    if (/\/api\/v1\/dishes\/\d+\/\d+\/lore/.test(u)) {
      let spec = { status: 200, data: opts.loreResponse || { lore_text: "lore" } };
      if (Array.isArray(opts.loreResponses) && opts.loreResponses.length) {
        spec = opts.loreResponses.length > 1 ? opts.loreResponses.shift() : opts.loreResponses[0];
      }
      return Promise.resolve(response(spec.status || 200, spec.data));
    }
    if (u.includes("/order-batch")) {
      let spec = opts.batchPhrase || {
        phrase_text: "整桌话术",
        local_language_code: "th",
        local_language_name: "Thai",
        user_language_code: "zh",
        user_language_name: "中文",
        items: [
          { original_name: "Pad See Ew", local_text: "ขอผัดซีอิ๊ว", transliteration: "", english_text: "Pad See Ew", user_text: "酱油炒粉" },
          { original_name: "Pad Thai", local_text: "ขอผัดไทย", transliteration: "", english_text: "Pad Thai", user_text: "泰式炒粉" },
        ],
        allergy_card: { local_text: "ไม่ใส่ถั่ว", transliteration: "", english_text: "no peanuts", user_text: "不要花生" },
      };
      if (Array.isArray(opts.batchPhraseResponses) && opts.batchPhraseResponses.length) {
        spec = opts.batchPhraseResponses.shift();
      }
      if (spec && spec.status !== undefined && spec.data !== undefined) {
        return Promise.resolve(response(spec.status, spec.data));
      }
      return Promise.resolve(response(200, spec));
    }
    if (u.includes("/api/v1/dishes/")) {
      return Promise.resolve(response(200, opts.phraseResponse || { phrase_text: "phrase" }));
    }
    if (u === "/api/v1/menu/analyze" && Array.isArray(opts.uploadPlan)) {
      const spec = opts.uploadPlan.length ? opts.uploadPlan.shift() : { kind: "ok" };
      if (spec.kind === "network") return Promise.reject(new TypeError("Failed to fetch"));
      if (spec.kind === "http") {
        return Promise.resolve(response(spec.status, spec.detail ? { detail: spec.detail } : {}));
      }
      if (spec.kind === "timeout") {
        return new Promise((resolve, reject) => {
          const sig = init.signal;
          if (sig) {
            if (sig.aborted) reject(Object.assign(new Error("aborted"), { name: "AbortError" }));
            else sig.addEventListener("abort", () => reject(Object.assign(new Error("aborted"), { name: "AbortError" })), { once: true });
          }
        });
      }
      return Promise.resolve(response(200, { task_id: "t-1", status: "queued" }));
    }
    if (u === "/api/v1/menu/analyze/t-1" && Array.isArray(opts.pollPlan)) {
      const spec = opts.pollPlan.length ? opts.pollPlan.shift() : { kind: "json", data: { status: "completed", result: "ok" } };
      if (spec.kind === "network") return Promise.reject(new TypeError("Failed to fetch"));
      if (spec.kind === "http") {
        return Promise.resolve(response(spec.status, spec.detail ? { detail: spec.detail } : {}));
      }
      return Promise.resolve(response(200, spec.data));
    }
    if (u === "/api/v1/menu/analyze" && opts.analyzeTask) {
      return Promise.resolve(response(200, { task_id: "t-1", status: "queued" }));
    }
    if (u === "/api/v1/menu/analyze/t-1" && opts.analyzeTask) {
      return Promise.resolve(response(200, opts.analyzeTask));
    }
    if (u.includes("/api/v1/menu/analyze") && opts.pendingAnalyze) {
      return new Promise(() => {});
    }
    return Promise.resolve(response(200, {}));
  };

  const nav = {};
  if (opts.navigatorLanguage) nav.language = opts.navigatorLanguage;
  if (opts.navigatorLanguages) nav.languages = opts.navigatorLanguages;
  const confirmCalls = [];
  const window = {
    scrollTo() {},
    confirm: (msg) => {
      confirmCalls.push(msg);
      return opts.confirmResult !== false;
    },
    matchMedia: (q) => ({ matches: false, media: q }),
    createImageBitmap: () => Promise.resolve({ width: 10, height: 10 }),
  };
  if (opts.navigatorLanguage || opts.navigatorLanguages) window.navigator = nav;

  if (opts.loadI18n) new Function("window", i18nSrc)(window);
  // Provide the Chinese trivia block (the first <script> in index.html) for loading tests.
  const triviaBlock = [...html.matchAll(/<script>([\s\S]*?)<\/script>/g)]
    .map((m) => m[1])
    .find((s) => s.includes("var FOOD_TRIVIA"));
  if (triviaBlock) new Function("window", triviaBlock)(window);

  let appSetTimeout = setTimeout;
  let appClearTimeout = clearTimeout;
  let appSetInterval = setInterval;
  let appClearInterval = clearInterval;
  const timers = new Map();
  let nextTimerId = 1;
  const runTimeouts = () => {
    for (const [id, t] of [...timers]) {
      if (t.type === "timeout") {
        timers.delete(id);
        t.fn();
      }
    }
  };
  if (opts.fakeTimers) {
    appSetTimeout = (fn, ms) => {
      const id = nextTimerId++;
      timers.set(id, { fn, ms, type: "timeout" });
      return id;
    };
    appClearTimeout = (id) => timers.delete(id);
    appSetInterval = (fn, ms) => {
      const id = nextTimerId++;
      timers.set(id, { fn, ms, type: "interval" });
      return id;
    };
    appClearInterval = (id) => timers.delete(id);
  }

  new Function(
    "document", "window", "localStorage", "fetch", "createImageBitmap",
    "setTimeout", "clearTimeout", "setInterval", "clearInterval",
    mainSrc,
  )(
    document, window, localStorage, fetchStub,
    () => Promise.resolve({ width: 10, height: 10 }),
    appSetTimeout, appClearTimeout, appSetInterval, appClearInterval,
  );

  return {
    get,
    document,
    profile,
    store,
    requests,
    tabs,
    confirmCalls,
    addToggleButton: (el) => toggleBtnRegistry.push(el),
    flush: async () => {
      for (let i = 0; i < 10; i++) await new Promise((r) => setTimeout(r, 0));
    },
    failNext: (kind = "empty") => {
      failMode = kind;
    },
    fireChange: (el, value) => {
      if (value !== undefined) el.value = value;
      const ev = { target: el, preventDefault() {} };
      for (const fn of el.listeners.change || []) fn(ev);
    },
    fireClick: (el) => {
      const ev = { target: el, preventDefault() {} };
      for (const fn of el.listeners.click || []) fn(ev);
    },
    clickTab: (name) => {
      const tab = tabs.find((el) => el.dataset.tab === name);
      assert(tab, `tab ${name} not found`);
      const ev = { target: tab, preventDefault() {} };
      for (const fn of tab.listeners.click || []) fn(ev);
    },
    openSession: (id) => {
      const ev = {
        target: {
          closest: (sel) => (sel === "[data-session]" ? { dataset: { session: String(id) } } : null),
        },
      };
      for (const fn of get("#history-list").listeners.click || []) fn(ev);
    },
    fireFile: () => {
      const input = get("#file-album");
      const ev = { target: { files: [{}], value: "x" }, preventDefault() {} };
      for (const fn of input.listeners.change || []) fn(ev);
    },
    fireAlbumFiles: (n) => {
      const input = get("#file-album");
      const files = Array.from({ length: n }, (_, i) => ({ name: `p${i}.jpg` }));
      const ev = { target: { files, value: "x" }, preventDefault() {} };
      for (const fn of input.listeners.change || []) fn(ev);
    },
    fireTimeout: (ms) => {
      const hit = [...timers.entries()].find(([, t]) => t.type === "timeout" && t.ms === ms);
      if (hit) {
        timers.delete(hit[0]);
        hit[1].fn();
      }
    },
    fireTrivia: (times = 1) => {
      for (let i = 0; i < times; i++) {
        const hit = [...timers.values()].find((t) => t.type === "interval" && t.ms === 3000);
        assert(hit, "冷知识 3000ms 定时器不存在: " + [...timers.values()].map((t) => `${t.type}:${t.ms}`).join(","));
        hit.fn();
        runTimeouts();
      }
    },
    debugTimers: () => [...timers.values()].map((t) => `${t.type}:${t.ms}`),
    trivia: () => window.TMB_TRIVIA,
    i18nNodes,
    placeholderNodes,
    ariaNodes,
    putRequests: () => requests.filter((r) => r.url.includes("/api/v1/user/profile") && r.method === "PUT"),
  };
}

const zh = I18N.dict.zh;
const en = I18N.dict.en;
const ja = I18N.dict.ja;
const fr = I18N.dict.fr;
const scenarios = [];
function scenario(name, fn) {
  scenarios.push({ name, fn });
}

scenario("无存储/无浏览器语言/profile 时默认简体中文", async () => {
  const p = makePage();
  await p.flush();
  eq(p.document.documentElement.lang, "zh", "html lang");
  eq(p.document.documentElement.dir, "ltr", "html dir");
  eq(p.get("#quota").textContent, zh.quota_left.replace("{count}", "20"), "quota 中文");
  eq(p.get("#allergy-hint").textContent, zh.allergy_hint_unset, "过敏原提示中文");
  eq(p.get("#ui-lang-select").value, "zh", "界面语言下拉值");
  eq(p.get("#lang-select").value, "zh", "目标语言下拉值");
  eq(p.store.get("tmb.lang"), undefined, "未显式选择前不写 tmb.lang");
});

scenario("浏览器外语且 profile 目标语言为旧默认 zh 时自动对齐并保存", async () => {
  const p = makePage({ navigatorLanguage: "en-US", navigatorLanguages: ["en-US", "en"] });
  await p.flush();
  eq(p.document.documentElement.lang, "en", "html lang");
  eq(p.get("#quota").textContent, en.quota_left.replace("{count}", "20"), "quota 英文");
  eq(p.get("#lang-select").value, "en", "目标语言自动对齐");
  const puts = p.putRequests();
  const align = puts.find((r) => r.body && r.body.target_language === "en");
  assert(align, "缺少目标语言自动对齐 PUT");
  eq(Object.keys(align.body), ["target_language"], "自动对齐 PUT 只含 target_language");
  eq(p.store.get("tmb.lang"), undefined, "自动对齐不应伪造用户显式语言选择");
});

scenario("localStorage tmb.lang 优先于浏览器语言", async () => {
  const p = makePage({ storedLang: "ja", navigatorLanguage: "en-US" });
  await p.flush();
  eq(p.document.documentElement.lang, "ja", "html lang");
  eq(p.get("#quota").textContent, ja.quota_left.replace("{count}", "20"), "quota 日文");
  eq(p.get("#ui-lang-select").value, "ja", "界面语言下拉值");
  eq(p.get("#lang-select").value, "zh", "不因已选界面语言自动改目标语言");
  assert(p.putRequests().length === 0, "已有显式语言时不应自动 PUT");
});

scenario("切换界面语言到 ar 启用 RTL 并只同步 ui_language；切回 en 恢复 LTR", async () => {
  const p = makePage({ storedLang: "en" });
  await p.flush();
  const select = p.get("#ui-lang-select");
  p.fireChange(select, "ar");
  await p.flush();
  eq(p.document.documentElement.lang, "ar", "html lang ar");
  eq(p.document.documentElement.dir, "rtl", "RTL 方向");
  eq(p.store.get("tmb.lang"), "ar", "localStorage 持久化");
  eq(p.get("#lang-select").value, "zh", "切换界面语言不改目标语言");
  let puts = p.putRequests();
  assert(puts.length >= 1, "切换界面语言应同步 profile");
  const last = puts[puts.length - 1].body;
  eq(Object.keys(last), ["ui_language"], "界面语言 PUT 只含 ui_language");
  eq(last.ui_language, "ar", "ui_language 值");
  p.fireChange(select, "en");
  await p.flush();
  eq(p.document.documentElement.dir, "ltr", "切回 LTR");
  eq(p.document.documentElement.lang, "en", "html lang en");
  eq(p.store.get("tmb.lang"), "en", "localStorage 更新");
});

scenario("无 token 时游客登录携带当前界面语言", async () => {
  const p = makePage({ token: false, navigatorLanguage: "th-TH", navigatorLanguages: ["th-TH"] });
  await p.flush();
  const guest = p.requests.find((r) => r.url.includes("/api/v1/auth/guest"));
  assert(guest, "应调用 guest 登录");
  eq(guest.body.ui_language, "th", "guest ui_language");
  eq(p.document.documentElement.lang, "th", "html lang th");
});

scenario("目标语言下拉包含 30 种语言，保存设置提交四个字段", async () => {
  const p = makePage({ storedLang: "en", profile: { allergen_list: "Peanut", target_language: "zh" } });
  await p.flush();
  const select = p.get("#lang-select");
  eq(select.children.length, 30, "目标语言选项数量");
  eq(select.children.map((c) => c.value), I18N.languages.map((l) => l.code), "选项顺序");
  eq(select.children.map((c) => c.textContent), I18N.languages.map((l) => l.name), "原生名称");
  p.fireChange(select, "fr");
  p.fireClick(p.get("#btn-save"));
  await p.flush();
  const puts = p.putRequests();
  assert(puts.length >= 1, "保存应 PUT profile");
  const body = puts[puts.length - 1].body;
  eq(body.target_language, "fr", "target_language");
  eq(body.allergen_list, "Peanut", "allergen_list");
  eq(body.ui_language, "en", "ui_language");
  eq(body.destination_country, "", "destination_country");
});

scenario("旅游目的地读取、保存并随界面语言保留未保存输入", async () => {
  const p = makePage({
    storedLang: "en",
    profile: { allergen_list: "", target_language: "zh", destination_country: "Thailand" },
  });
  await p.flush();
  eq(p.get("#destination-input").value, "Thailand", "读取 profile 目的地");
  eq(p.get("#destination-input").getAttribute("placeholder"), en.destination_placeholder, "目的地 placeholder 英文");
  p.get("#destination-input").value = "  Thailand  ";
  p.fireClick(p.get("#btn-save"));
  await p.flush();
  eq(p.putRequests().pop().body.destination_country, "Thailand", "保存目的地 trim");

  const p2 = makePage({ storedLang: "en", profile: { destination_country: "Japan" } });
  await p2.flush();
  p2.get("#destination-input").value = "Thailand";
  p2.fireChange(p2.get("#ui-lang-select"), "ja");
  await p2.flush();
  eq(p2.get("#destination-input").value, "Thailand", "切换界面语言保留未保存目的地");
  eq(p2.get("#destination-input").getAttribute("placeholder"), ja.destination_placeholder, "placeholder 随语言切换");
  eq(p2.get("#destination-input").getAttribute("aria-label") || "", "", "无多余 aria");
});

scenario("首次自动对齐后不会再次覆盖用户显式选择的 zh", async () => {
  const p1 = makePage({ navigatorLanguage: "en-US", navigatorLanguages: ["en-US"], profile: { target_language: "zh" } });
  await p1.flush();
  eq(p1.get("#lang-select").value, "en", "首次对齐");
  p1.fireChange(p1.get("#lang-select"), "zh");
  p1.fireClick(p1.get("#btn-save"));
  await p1.flush();
  const savedProfile = JSON.parse(JSON.stringify(p1.profile));
  const p2 = makePage({
    navigatorLanguage: "en-US",
    navigatorLanguages: ["en-US"],
    initialStore: p1.store,
    profile: savedProfile,
  });
  await p2.flush();
  eq(p2.get("#lang-select").value, "zh", "用户显式选择的目标语言不应被再次覆盖");
  const alignPuts = p2.putRequests().filter(
    (r) => r.body && Object.keys(r.body).length === 1 && "target_language" in r.body,
  );
  eq(alignPuts.length, 0, "不应再次发送自动对齐 PUT");
});

scenario("离线状态切换界面语言后仍显示当前语言的离线提示", async () => {
  const p = makePage({ storedLang: "en", token: true, networkDown: true });
  await p.flush();
  eq(p.get("#quota").textContent, en.offline, "离线 quota 英文");
  eq(
    p.get("#allergy-hint").textContent,
    en.offline_detail.replace("{msg}", "Failed to fetch"),
    "离线提示英文",
  );
  p.fireChange(p.get("#ui-lang-select"), "ja");
  await p.flush();
  eq(p.get("#quota").textContent, ja.offline, "离线 quota 日文");
  eq(
    p.get("#allergy-hint").textContent,
    ja.offline_detail.replace("{msg}", "Failed to fetch"),
    "离线提示日文",
  );
});

scenario("静态标记随界面语言更新（title/brand/placeholder/aria-label）", async () => {
  const p = makePage({ storedLang: "ja" });
  await p.flush();
  eq(p.document.title, ja.doc_title, "document.title");
  const brand = p.i18nNodes.find((n) => n.getAttribute("data-i18n") === "brand");
  assert(brand, "未找到 data-i18n=brand 节点");
  eq(brand.textContent, ja.brand, "brand 文本日文");
  eq(p.get("#allergen-custom").getAttribute("placeholder"), ja.custom_placeholder, "自定义 placeholder 日文");
  eq(p.get("#ui-lang-select").getAttribute("aria-label"), ja.ui_language, "界面语言 aria-label 日文");
  eq(p.get("#file-camera").getAttribute("aria-label"), ja.camera_input_aria, "相机 aria-label 日文");
});

scenario("无存储/无浏览器语言时回退 profile.ui_language", async () => {
  const p = makePage({ profile: { ui_language: "de", target_language: "zh" } });
  await p.flush();
  eq(p.document.documentElement.lang, "de", "html lang de");
  eq(p.get("#ui-lang-select").value, "de", "界面语言下拉 de");
});

scenario("未加载 i18n.js 时初始化不抛异常，静态中文保留且动态文案不泄露 key", async () => {
  let p;
  try {
    p = makePage({ loadI18n: false });
    await p.flush();
  } catch (e) {
    throw new Error("缺少 i18n.js 时初始化抛异常: " + e.message);
  }
  const brand = p.i18nNodes.find((n) => n.getAttribute("data-i18n") === "brand");
  assert(brand, "未找到 data-i18n=brand 节点");
  eq(brand.textContent, "看菜单", "静态中文兜底保留");
  eq(p.get("#allergen-custom").getAttribute("placeholder"), "例如：芒果、味精、乳糖", "placeholder 中文保留");
  eq(p.get("#ui-lang-select").value, "zh", "fallback 界面语言值");
  eq(p.get("#quota").textContent, "今日剩余 20 次", "quota 中文兜底，不显示 key");
  eq(p.get("#allergy-hint").textContent, "还没设置过敏原 —— 去“我的”勾选，预警才准", "过敏原提示中文兜底");
});

scenario("切到 ja 后过敏原显示本地化，canonical key 与保存值不变", async () => {
  const p = makePage({ storedLang: "ja", profile: { allergen_list: "Peanut", target_language: "zh" } });
  await p.flush();
  const chips = p.get("#allergen-common").children;
  const peanut = chips.find((c) => c.dataset.key === "Peanut");
  assert(peanut, "Peanut 胶囊缺失");
  eq(peanut.textContent, ja.allergen_peanut, "胶囊文本日文");
  const tag = p.get("#allergen-selected").children.find((c) => c.classList.contains("tag"));
  eq(tag.dataset.key, "Peanut", "标签 canonical key");
  eq(tag.children[0].textContent, ja.allergen_peanut, "标签文本日文");
  const x = tag.children.find((c) => c.tagName === "BUTTON");
  eq(x.getAttribute("aria-label"), ja.remove_allergen.replace("{name}", ja.allergen_peanut), "移除 aria-label");
  // 输入中文别名仍命中 canonical
  p.get("#allergen-custom").value = "花生";
  p.fireClick(p.get("#allergen-custom-add"));
  await p.flush();
  eq(p.get("#allergen-selected").children.filter((c) => c.classList.contains("tag")).length, 1, "中文别名不重复添加");
  assert(p.get("#allergen-custom-error").textContent.includes(ja.allergen_duplicate) ||
    p.get("#allergen-custom-error").textContent.includes(ja.allergen_duplicate_skipped), "重复提示为日文");
  p.fireClick(p.get("#btn-save"));
  await p.flush();
  const put = p.putRequests().pop();
  eq(put.body.allergen_list, "Peanut", "保存仍是 canonical");
});

scenario("菜单报告固定文案随语言变化（安全标签、属性、过敏原、话术按钮）", async () => {
  const report = {
    image_type: "menu",
    menu_report: {
      risk_summary: "",
      cultural_note: "note",
      dishes: [
        {
          seq: 1, original_number: "1", original_name: "Tom Yum", translated_name: "Soupe",
          safety: "caution", attributes: ["Vegan", "GF"], allergens: ["Peanut"], spice_level: 2,
          price_original: "100 THB", price_converted: "€3", safety_reason: "contains shrimp",
        },
      ],
    },
  };
  const p = makePage({
    storedLang: "fr",
    sessionDetail: { id: 5, report, result_text: "" },
  });
  await p.flush();
  p.openSession(5);
  await p.flush();
  const body = p.get("#detail-body").innerHTML
    .replace(/&#39;/g, "'").replace(/&quot;/g, '"').replace(/&amp;/g, "&");
  assert(body.includes(fr.overall_risk.replace("{word}", fr.safety_caution)), "整体风险标签");
  assert(body.includes(fr.no_obvious_risk), "空风险摘要回退");
  assert(body.includes(fr.safety_caution), "警示 pill");
  assert(body.includes(fr.contains_allergens), "含过敏原标题");
  assert(body.includes(fr.allergen_peanut), "过敏原名称");
  assert(body.includes(fr.attr_vegan) && body.includes(fr.attr_gf), "属性 chips");
  assert(body.includes(fr.spice_medium), "辣度");
  assert(body.includes("100 THB ≈ €3"), "价格转换保留");
  assert(body.includes(fr.show_staff), "话术按钮");
  assert(body.includes(fr.summary_counts.split(" · ")[0].replace("{count}", "1")), "计数行");
  assert(body.includes(fr.result_disclaimer), "详情免责声明");
});

scenario("账单报告固定项本地化", async () => {
  const report = {
    image_type: "bill",
    bill_report: {
      items: [{ name: "", price: "10" }],
      subtotal: "10", service_charge: "1", tax: "0.5", total: "11.5",
      anomaly_warnings: [],
    },
  };
  const p = makePage({
    storedLang: "ja",
    sessionDetail: { id: 6, report, result_text: "" },
  });
  await p.flush();
  p.openSession(6);
  await p.flush();
  const body = p.get("#detail-body").innerHTML;
  for (const key of ["unknown_item", "subtotal", "service_charge", "tax", "total"]) {
    assert(body.includes(ja[key]), `账单缺少 ${key}`);
  }
});

scenario("历史空态与加载失败随语言变化", async () => {
  const p = makePage({ storedLang: "en", sessions: [] });
  await p.flush();
  p.clickTab("history");
  await p.flush();
  assert(p.get("#history-list").innerHTML.includes(en.no_history), "英文空态");
  p.failNext("empty");
  p.clickTab("history");
  await p.flush();
  assert(p.get("#history-list").innerHTML.includes(en.load_failed), "英文加载失败");
});

scenario("保存成功/失败、重置 confirm、provider toast 本地化", async () => {
  const p = makePage({ storedLang: "en" });
  await p.flush();
  p.fireClick(p.get("#btn-save"));
  await p.flush();
  eq(p.get("#toast").textContent, en.saved, "保存成功 toast");
  p.failNext("network");
  p.fireClick(p.get("#btn-save"));
  await p.flush();
  eq(p.get("#toast").textContent, en.network_failed_retry, "保存网络失败 toast");
  p.fireClick(p.get("#btn-reset"));
  await p.flush();
  eq(p.confirmCalls[0], en.reset_confirm, "重置 confirm 文案");
  eq(p.get("#toast").textContent, en.identity_switched, "重置 toast");
  const prov = p.get("#provider-select");
  prov.selectedOptions = [{ textContent: "Gemini" }];
  p.fireChange(prov, "gemini");
  eq(p.get("#toast").textContent, en.provider_switched.replace("{name}", "Gemini"), "provider toast");
});

scenario("语言切换保留未保存过敏原勾选与 dirty 标记，不重置输入框", async () => {
  const p = makePage({ storedLang: "en", profile: { allergen_list: "", target_language: "zh" } });
  await p.flush();
  // 点击 Egg 胶囊
  const viewMe = p.get("#view-me");
  const eggChip = p.get("#allergen-common").children.find((c) => c.dataset.key === "Egg");
  const clickEv = { target: eggChip, preventDefault() {} };
  eggChip.closest = (sel) => (sel === ".alg" ? eggChip : null);
  for (const fn of viewMe.listeners.click || []) fn(clickEv);
  await p.flush();
  const dirtyBefore = p.get("#allergen-dirty").hidden === false;
  assert(dirtyBefore, "改动后 dirty 应为 true");
  p.get("#allergen-custom").value = "Type me";
  p.fireChange(p.get("#ui-lang-select"), "ja");
  await p.flush();
  const selectedKeys = p.get("#allergen-selected").children
    .filter((c) => c.classList.contains("tag")).map((c) => c.dataset.key);
  eq(selectedKeys, ["Egg"], "切换语言保留已勾选");
  eq(p.get("#allergen-dirty").hidden, false, "dirty 保留");
  eq(p.get("#allergen-custom").value, "Type me", "自定义输入保留");
  assert(p.get("#allergen-common").children.find((c) => c.dataset.key === "Egg").textContent === ja.allergen_egg,
    "胶囊文本切换为日文");
});

scenario("今天时间模板随界面语言", async () => {
  const p = makePage({ storedLang: "en" });
  await p.flush();
  // 通过创建历史记录触发 fmtTime：直接用当前时间构造 session created_at
  const now = new Date();
  const pad = (n) => String(n).padStart(2, "0");
  const raw = `${now.getUTCFullYear()}-${pad(now.getUTCMonth() + 1)}-${pad(now.getUTCDate())} ${pad(now.getUTCHours())}:${pad(now.getUTCMinutes())}:00`;
  const p2 = makePage({
    storedLang: "en",
    sessions: [{ id: 9, result_text: "Menu", image_type: "menu", created_at: raw }],
  });
  await p2.flush();
  p2.clickTab("history");
  await p2.flush();
  const htmlList = p2.get("#history-list").innerHTML;
  const expectedPrefix = en.time_today.replace("{time}", "").trim();
  assert(htmlList.includes(expectedPrefix) && /\d{2}:\d{2}/.test(htmlList), "历史时间英文模板");
});

scenario("英文界面加载页步骤与短贴士本地化，中文界面仍用原冷知识池", async () => {
  const p = makePage({ storedLang: "en", pendingAnalyze: true, fakeTimers: true });
  await p.flush();
  p.fireFile();
  await p.flush();
  eq(p.get("#loading-title").textContent, en.loading_title, "加载标题英文");
  eq(p.get("#loading-steps").textContent, en.step_ocr, "初始步骤英文");
  assert(I18N.tips.en.includes(p.get("#loading-trivia").textContent), "英文短贴士来自 tips.en");
  assert(p.debugTimers().includes("interval:3000"), "缺少 3000 定时器: " + p.debugTimers().join(","));
  p.fireTrivia(1);
  assert(I18N.tips.en.includes(p.get("#loading-trivia").textContent), "第二条仍来自 tips.en");

  const zhPage = makePage({ storedLang: "zh", pendingAnalyze: true, fakeTimers: true });
  await zhPage.flush();
  zhPage.fireFile();
  await zhPage.flush();
  const trivia = zhPage.get("#loading-trivia").textContent;
  const allZh = Object.values(zhPage.trivia().data).flat();
  assert(allZh.includes(trivia), "中文界面仍用原冷知识池");
});

scenario("非中文短贴士轮播 8 条后重洗且不连续重复", async () => {
  const p = makePage({ storedLang: "ja", pendingAnalyze: true, fakeTimers: true });
  await p.flush();
  p.fireFile();
  await p.flush();
  const seq = [p.get("#loading-trivia").textContent];
  for (let i = 0; i < 17; i++) {
    p.fireTrivia(1);
    seq.push(p.get("#loading-trivia").textContent);
  }
  for (let i = 0; i < seq.length; i++) {
    assert(I18N.tips.ja.includes(seq[i]), `第 ${i + 1} 条不在 tips.ja: ${seq[i]}`);
    if (i > 0) assert(seq[i] !== seq[i - 1], `第 ${i + 1} 条与上一条连续重复`);
  }
});

scenario("加载层打开时切换界面语言会同步刷新标题、步骤与贴士", async () => {
  const p = makePage({ storedLang: "en", pendingAnalyze: true, fakeTimers: true });
  await p.flush();
  p.fireFile();
  await p.flush();
  p.fireChange(p.get("#ui-lang-select"), "fr");
  await p.flush();
  eq(p.get("#loading-title").textContent, fr.loading_title, "标题切换为法文");
  eq(p.get("#loading-steps").textContent, fr.step_ocr, "步骤切换为法文");
  assert(I18N.tips.fr.includes(p.get("#loading-trivia").textContent), "贴士切换为法文");
});

scenario("点餐话术三语对照与过敏卡渲染，旧 phrase_text 仍兜底", async () => {
  const report = {
    image_type: "menu",
    menu_report: {
      risk_summary: "",
      cultural_note: "",
      dishes: [
        {
          seq: 1, original_number: "1", original_name: "ต้มยำกุ้ง", translated_name: "Tom Yum",
          safety: "caution", attributes: [], allergens: [],
        },
      ],
    },
  };
  const structured = {
    phrase_text: "combined fallback",
    local_language_code: "th",
    local_language_name: "Thai",
    user_language_code: "zh",
    user_language_name: "Simplified Chinese",
    items: [
      {
        original_name: "ต้มยำกุ้ง",
        local_text: "ขอต้มยำกุ้งหนึ่งชามค่ะ",
        transliteration: "kho tom yam kung nueng cham kha",
        english_text: "One tom yum kung, please.",
        user_text: "请给我一份冬阴功汤。",
      },
    ],
    allergy_card: {
      local_text: "ฉันแพ้ถั่วลิสง",
      transliteration: "chan phae thua lisong",
      english_text: "I am allergic to peanuts.",
      user_text: "我对花生过敏。",
    },
  };
  const p = makePage({
    storedLang: "en",
    sessionDetail: { id: 7, report, result_text: "" },
    phraseResponse: structured,
  });
  await p.flush();
  p.openSession(7);
  await p.flush();
  const slot = new El("div");
  const dishEl = { querySelector: (sel) => (sel === ".phrase-slot" ? slot : null) };
  const btn = { dataset: { phrase: "1" }, closest: (sel) => (sel === ".dish" ? dishEl : null) };
  const ev = { target: { closest: (sel) => (sel === "[data-phrase]" ? btn : null) }, preventDefault() {} };
  for (const fn of p.get("#detail-body").listeners.click || []) fn(ev);
  await p.flush();
  const out = slot.innerHTML;
  for (const needle of [
    "ไทย", "ขอต้มยำกุ้งหนึ่งชามค่ะ", "kho tom yam kung nueng cham kha",
    "English", "One tom yum kung, please.",
    "简体中文", "请给我一份冬阴功汤。",
  ]) {
    assert(out.includes(needle), "结构化纯点单话术缺少: " + needle + "\n" + out);
  }
  assert(out.includes('data-phrase-allergy="1"'), "缺少过敏原折叠按钮: " + out);
  assert(out.includes(en.phrase_allergy_toggle), "折叠按钮缺少多语言文案: " + out);
  assert(out.includes('class="phrase-allergy-slot" hidden'), "过敏内容容器默认应为 hidden: " + out);
  assert(!out.includes(en.contains_allergens + "</div>"), "不应再默认平铺过敏原标题");

  const abody = new El("div");
  abody.hidden = true;
  const awrap = new El("div");
  awrap.querySelector = (sel) => (sel === ".phrase-allergy-slot" ? abody : null);
  const abtn = new El("button");
  abtn.attrs["aria-expanded"] = "false";
  abtn.closest = (sel) => (sel === ".phrase-allergy-block" ? awrap : null);
  clickDetail(p, { "[data-phrase-allergy]": abtn });
  assert(abody.hidden === false, "点击折叠按钮后应展开过敏话术");
  assert(abtn.getAttribute("aria-expanded") === "true", "展开后 aria-expanded 应为 true");
  clickDetail(p, { "[data-phrase-allergy]": abtn });
  assert(abody.hidden === true, "再次点击应收起过敏话术");
  assert(abtn.getAttribute("aria-expanded") === "false", "收起后 aria-expanded 应为 false");
  const orderReq = p.requests.find((r) => r.url === "/api/v1/dishes/7/1/order" && r.method === "POST");
  assert(orderReq, "未发起点餐话术请求");

  const legacy = makePage({
    storedLang: "en",
    sessionDetail: { id: 8, report, result_text: "" },
    phraseResponse: { phrase_text: "legacy line 1\nlegacy line 2" },
  });
  await legacy.flush();
  legacy.openSession(8);
  await legacy.flush();
  const legacySlot = new El("div");
  const legacyBtn = { dataset: { phrase: "1" }, closest: (sel) => (sel === ".dish" ? { querySelector: () => legacySlot } : null) };
  const legacyEv = { target: { closest: (sel) => (sel === "[data-phrase]" ? legacyBtn : null) }, preventDefault() {} };
  for (const fn of legacy.get("#detail-body").listeners.click || []) fn(legacyEv);
  await legacy.flush();
  assert(legacySlot.innerHTML.includes("legacy line 1") && legacySlot.innerHTML.includes("legacy line 2"), "旧 phrase_text 未兜底");
});

scenario("界面语言为日语时话术第三行使用日语而非固定中文", async () => {
  const report = {
    image_type: "menu",
    menu_report: {
      risk_summary: "",
      cultural_note: "",
      dishes: [
        {
          seq: 1, original_number: "1", original_name: "ต้มยำกุ้ง", translated_name: "トムヤムクン",
          safety: "caution", attributes: [], allergens: [],
        },
      ],
    },
  };
  const p = makePage({
    storedLang: "ja",
    sessionDetail: { id: 9, report, result_text: "" },
    phraseResponse: {
      phrase_text: "fallback",
      local_language_code: "th",
      local_language_name: "Thai",
      user_language_code: "ja",
      user_language_name: "Japanese",
      items: [
        {
          original_name: "ต้มยำกุ้ง",
          local_text: "ขอสั่งต้มยำกุ้ง",
          transliteration: "kho sang tom yam kung",
          english_text: "I'd like tom yum kung.",
          user_text: "トムヤムクンをください。",
        },
      ],
      allergy_card: null,
    },
  });
  await p.flush();
  p.openSession(9);
  await p.flush();
  const slot = new El("div");
  const dishEl = { querySelector: (sel) => (sel === ".phrase-slot" ? slot : null) };
  const btn = { dataset: { phrase: "1" }, closest: (sel) => (sel === ".dish" ? dishEl : null) };
  const ev = { target: { closest: (sel) => (sel === "[data-phrase]" ? btn : null) }, preventDefault() {} };
  for (const fn of p.get("#detail-body").listeners.click || []) fn(ev);
  await p.flush();
  const out = slot.innerHTML;
  assert(out.includes("日本語") && out.includes("トムヤムクンをください。"), "缺少日语对照行: " + out);
  assert(out.includes("ไทย") && out.includes("English") && out.includes("I&#39;d like tom yum kung."), "缺少当地语/英文行");
  assert(!out.includes("data-phrase-allergy"), "无 allergy_card 时不应渲染过敏原折叠按钮");
  assert(!out.includes("简体中文"), "不应固定显示中文标签");
});

scenario("识图后端下拉保留 默认、1017、Qwen4、SenseNova、Gemini，不含过载的 1214 与无供应商的 397B", async () => {
  const defIdx = html.indexOf('value="" data-i18n="provider_default"');
  const oldIdx = html.indexOf('value="modelscope:deepseek-ai/DeepSeek-V4.1-Flash-1017"');
  const q4Idx = html.indexOf('value="modelscope:Qwen/Qwen4-35B-A3B"');
  const snIdx = html.indexOf('value="sensenova:sensenova-6.9-flash"');
  const gemIdx = html.indexOf('value="gemini"');
  assert(defIdx > 0 && oldIdx > 0 && q4Idx > 0 && snIdx > 0 && gemIdx > 0, "缺少默认/1017/Qwen4/SenseNova/Gemini 下拉候选");
  assert(defIdx < oldIdx && oldIdx < q4Idx && q4Idx < snIdx && snIdx < gemIdx, "候选顺序应为：默认 -> 1017 -> Qwen4 -> SenseNova -> Gemini");
  assert(!html.includes('value="modelscope:deepseek-ai/DeepSeek-V4.1-Flash-1214"'), "不应再提供持续 429 的 1214");
  assert(!html.includes('value="modelscope:Qwen/Qwen3.5-397B-A17B"'), "不应再提供无供应商的 397B");
  const p = makePage({ storedLang: "en" });
  await p.flush();
  eq(p.get("#provider-select").value, "", "默认应跟随服务器默认");
});

scenario("已下线识图后端的 localStorage 缓存自动清理，合法缓存保留", async () => {
  const stale = makePage({
    storedLang: "en",
    initialStore: { "tmb.provider": "modelscope:deepseek-ai/DeepSeek-V4.1-Flash-1214" },
  });
  await stale.flush();
  assert(!stale.store.has("tmb.provider"), "失效的 1214 localStorage 应被清除");
  eq(stale.get("#provider-select").value, "", "失效缓存清除后应回到服务器默认");

  const staleQwen = makePage({
    storedLang: "en",
    initialStore: { "tmb.provider": "modelscope:Qwen/Qwen3.5-397B-A17B" },
  });
  await staleQwen.flush();
  assert(!staleQwen.store.has("tmb.provider"), "失效的 397B localStorage 应被清除");

  const valid = makePage({ storedLang: "en", initialStore: { "tmb.provider": "gemini" } });
  await valid.flush();
  eq(valid.store.get("tmb.provider"), "gemini", "合法的 gemini 本地选择应保留");

  const validQ4 = makePage({
    storedLang: "en",
    initialStore: { "tmb.provider": "modelscope:Qwen/Qwen4-35B-A3B" },
  });
  await validQ4.flush();
  eq(validQ4.store.get("tmb.provider"), "modelscope:Qwen/Qwen4-35B-A3B", "合法的 Qwen4 本地选择应保留");
  eq(validQ4.get("#provider-select").value, "modelscope:Qwen/Qwen4-35B-A3B", "下拉框应选中 Qwen4");

  const validSn = makePage({
    storedLang: "en",
    initialStore: { "tmb.provider": "sensenova:sensenova-6.9-flash" },
  });
  await validSn.flush();
  eq(validSn.store.get("tmb.provider"), "sensenova:sensenova-6.9-flash", "合法的商汤本地选择应保留");
  eq(validSn.get("#provider-select").value, "sensenova:sensenova-6.9-flash", "下拉框应选中商汤模型");
});

scenario("后端返回 failed 任务时前端展示错误且不渲染详情、不增加用量", async () => {
  const prof = { allergen_list: "", target_language: "zh", daily_usage_count: 5 };
  const p = makePage({
    storedLang: "en",
    profile: prof,
    analyzeTask: { status: "failed", result: "⚠️ daily quota exhausted" },
    fakeTimers: true,
  });
  await p.flush();
  p.fireFile();
  for (let i = 0; i < 8; i++) {
    await p.flush();
    p.fireTimeout(800);
  }
  await p.flush();
  assert(p.get("#error-box").hidden === false, "失败时应显示错误框");
  assert(p.get("#error-box").textContent.includes("daily quota exhausted"), "错误框应包含后端错误信息");
  assert(!p.get("#detail-body").innerHTML.includes("daily quota exhausted"), "失败提示不应作为详情渲染");
  eq(prof.daily_usage_count, 5, "失败任务不应增加前端用量计数");
});

function makeMenuReport() {
  return {
    image_type: "menu",
    menu_report: {
      risk_summary: "",
      cultural_note: "",
      dishes: [
        {
          seq: 1, original_number: "1", original_name: "Nasi Goreng", translated_name: "Fried Rice",
          safety: "safe", attributes: [], allergens: [],
        },
      ],
    },
  };
}

function makeLoreFixtures(lang) {
  const slot = new El("div");
  slot.hidden = true;
  const dishEl = new El("article");
  dishEl.querySelector = (sel) => (sel === ".lore-slot" ? slot : null);
  const btn = new El("button");
  btn.attrs["aria-expanded"] = "false";
  btn.dataset.lore = "1";
  btn.textContent = "📖 " + I18N.dict[lang].dish_lore_show;
  btn.closest = (sel) => (sel === ".dish" ? dishEl : null);
  return { slot, dishEl, btn };
}

function clickDetail(p, matchers) {
  const ev = {
    target: { closest: (sel) => matchers[sel] || null },
    preventDefault() {},
  };
  for (const fn of p.get("#detail-body").listeners.click || []) fn(ev);
}

scenario("菜品背景：点击展开加载、渲染粗斜体与转义、收起、缓存复用", async () => {
  const report = makeMenuReport();
  const loreText = "🍳 *食材与做法*：含 _terasi_ 虾酱\n<script>alert(1)</script>";
  const p = makePage({
    storedLang: "en",
    sessionDetail: { id: 11, report, result_text: "" },
    loreResponse: { lore_text: loreText },
  });
  await p.flush();
  p.openSession(11);
  await p.flush();
  const bodyHtml = p.get("#detail-body").innerHTML;
  assert(bodyHtml.includes("data-lore=\"1\""), "缺少菜品背景按钮");
  assert(bodyHtml.includes(en.dish_lore_show), "按钮缺少多语言文案");
  assert(bodyHtml.includes("aria-expanded=\"false\""), "按钮缺少 aria-expanded");
  assert(bodyHtml.includes("id=\"lore-11-1\" hidden"), "背景槽位应默认隐藏");

  const { slot, dishEl, btn } = makeLoreFixtures("en");
  clickDetail(p, { "[data-lore]": btn });
  assert(slot.hidden === false, "点击后应展开槽位");
  assert(btn.getAttribute("aria-expanded") === "true", "展开后 aria-expanded 应为 true");
  assert(btn.textContent.includes(en.dish_lore_hide), "展开后按钮应变为收起文案");
  assert(slot.innerHTML.includes(en.dish_lore_loading), "请求期间应显示加载文案");
  await p.flush();
  const out = slot.innerHTML;
  assert(out.includes("<strong>食材与做法</strong>"), "应渲染粗体标题: " + out);
  assert(out.includes("<em>terasi</em>"), "应渲染斜体: " + out);
  assert(!out.includes("<script>"), "模型输出不应作为 HTML 注入: " + out);
  assert(out.includes("&lt;script&gt;alert(1)&lt;/script&gt;"), "应转义脚本标签: " + out);
  const firstReq = p.requests.find((r) => r.url.includes("/api/v1/dishes/11/1/lore"));
  assert(firstReq, "未发起菜品背景请求");
  assert(firstReq.url.endsWith("/lore?lang=en"), "应按界面语言传 lang: " + firstReq.url);

  clickDetail(p, { "[data-lore]": btn });
  assert(slot.hidden === true, "再次点击应收起");
  assert(btn.getAttribute("aria-expanded") === "false", "收起后 aria-expanded 应为 false");
  assert(btn.textContent.includes(en.dish_lore_show), "收起后恢复按钮文案");

  clickDetail(p, { "[data-lore]": btn });
  assert(slot.hidden === false, "再次展开应显示");
  assert(slot.innerHTML.includes("<strong>食材与做法</strong>"), "缓存应直接渲染结果");
  eq(p.requests.filter((r) => r.url.includes("/lore")).length, 1, "缓存存在时不应重复请求");
});

scenario("菜品背景：失败显示重试按钮，重试成功后渲染并按界面语言请求", async () => {
  const report = makeMenuReport();
  const p = makePage({
    storedLang: "ja",
    sessionDetail: { id: 12, report, result_text: "" },
    loreResponses: [
      { status: 503, data: { detail: "⚠️ 暂时无法获取菜品背景，请稍后重试。" } },
      { status: 200, data: { lore_text: "📜 *History*: old recipe" } },
    ],
  });
  await p.flush();
  p.openSession(12);
  await p.flush();
  const { slot, dishEl, btn } = makeLoreFixtures("ja");
  clickDetail(p, { "[data-lore]": btn });
  await p.flush();
  assert(slot.innerHTML.includes(ja.dish_lore_failed), "失败应显示错误文案: " + slot.innerHTML);
  assert(slot.innerHTML.includes(ja.dish_lore_retry), "失败应显示重试按钮");
  assert(slot.innerHTML.includes("data-lore-retry=\"1\""), "重试按钮缺少菜品序号");

  const retryBtn = new El("button");
  retryBtn.dataset.loreRetry = "1";
  retryBtn.closest = (sel) => (sel === ".dish" ? dishEl : null);
  clickDetail(p, { "[data-lore-retry]": retryBtn });
  assert(slot.innerHTML.includes(ja.dish_lore_loading), "重试应回到加载态");
  await p.flush();
  assert(slot.innerHTML.includes("<strong>History</strong>"), "重试成功应渲染结果: " + slot.innerHTML);
  const loreReqs = p.requests.filter((r) => r.url.includes("/lore"));
  eq(loreReqs.length, 2, "重试应再次请求");
  assert(loreReqs[0].url.endsWith("/lore?lang=ja"), "首次请求应带 ja: " + loreReqs[0].url);
  assert(loreReqs[1].url.endsWith("/lore?lang=ja"), "重试请求应带 ja: " + loreReqs[1].url);
});

scenario("菜品背景：菜品已删除返回 404 时展示不可用提示且不显示重试", async () => {
  const p = makePage({
    storedLang: "zh",
    sessionDetail: { id: 13, report: makeMenuReport(), result_text: "" },
    loreResponses: [{ status: 404, data: { detail: "菜品不存在" } }],
  });
  await p.flush();
  p.openSession(13);
  await p.flush();
  const { slot, btn } = makeLoreFixtures("zh");
  clickDetail(p, { "[data-lore]": btn });
  await p.flush();
  assert(slot.innerHTML.includes(zh.dish_lore_unsupported), "404 应展示不可用提示: " + slot.innerHTML);
  assert(!slot.innerHTML.includes("data-lore-retry"), "404 不应出现重试按钮");
});

scenario("思考模式开关：三态选项、本地持久化与失效缓存清理", async () => {
  const p = makePage({ storedLang: "en" });
  await p.flush();
  const sel = p.get("#thinking-select");
  assert(sel.options.length === 4, "思考开关应为 4 个选项");
  assert(sel.options.map((o) => o.value).join(",") === ",off,light,on", "选项值应为 '', off, light, on");
  const offOpt = p.i18nNodes.find((n) => n.getAttribute("data-i18n") === "thinking_off");
  assert(offOpt && offOpt.textContent === en.thinking_off, "思考关闭文案应随语言渲染");

  p.fireChange(sel, "off");
  eq(p.store.get("tmb.thinking"), "off", "选 off 应写入 localStorage");
  p.fireChange(sel, "light");
  eq(p.store.get("tmb.thinking"), "light", "选 light 应写入 localStorage");
  p.fireChange(sel, "on");
  eq(p.store.get("tmb.thinking"), "on", "选 on 应写入 localStorage");
  p.fireChange(sel, "");
  assert(!p.store.has("tmb.thinking"), "选默认应移除 localStorage 项");

  const persisted = makePage({ storedLang: "en", initialStore: { "tmb.thinking": "off" } });
  await persisted.flush();
  eq(persisted.get("#thinking-select").value, "off", "重开页面应恢复 off 选择");

  const bad = makePage({ storedLang: "en", initialStore: { "tmb.thinking": "weird" } });
  await bad.flush();
  assert(!bad.store.has("tmb.thinking"), "非法本地思考选项应清除");
  eq(bad.get("#thinking-select").value, "", "非法值清除后回到默认");
});

scenario("点餐话术前端缓存：二次展开秒出不重发请求，切语言换 key 后重新生成", async () => {
  const report = makeMenuReport();
  const p = makePage({
    storedLang: "zh",
    profile: { allergen_list: "Peanut", target_language: "zh" },
    sessionDetail: { id: 21, report, result_text: "" },
    phraseResponse: {
      phrase_text: "fb",
      local_language_code: "th",
      local_language_name: "Thai",
      user_language_code: "zh",
      items: [{ original_name: "ต้มยำกุ้ง", local_text: "ขอต้มยำ", transliteration: "", english_text: "Tom yum please", user_text: "请给我冬阴功" }],
      allergy_card: null,
    },
  });
  await p.flush();
  p.openSession(21);
  await p.flush();
  const slot = new El("div");
  const phraseBtn = { dataset: { phrase: "1" }, closest: (sel) => (sel === ".dish" ? { querySelector: () => slot } : null) };
  const orderCount = () => p.requests.filter((r) => r.url === "/api/v1/dishes/21/1/order" && r.method === "POST").length;

  clickDetail(p, { "[data-phrase]": phraseBtn });
  await p.flush();
  eq(orderCount(), 1, "首次展开应请求一次接口");
  assert(slot.innerHTML.includes("请给我冬阴功"), "首次结果应渲染");

  slot.innerHTML = "cleared";
  clickDetail(p, { "[data-phrase]": phraseBtn });
  assert(slot.innerHTML.includes("请给我冬阴功"), "第二次展开应从缓存同步渲染");
  eq(orderCount(), 1, "第二次展开不应重复请求接口");

  p.fireChange(p.get("#ui-lang-select"), "en");
  await p.flush();
  clickDetail(p, { "[data-phrase]": phraseBtn });
  await p.flush();
  eq(orderCount(), 2, "界面语言变更导致缓存 key 变化后应重新生成");
});

const results = [];
// Helper: drive file upload retries (2000ms backoff) and polling ticks (800ms).
async function driveUpload(p, { retries = 0, pollTicks = 0 } = {}) {
  await p.flush();
  for (let r = 0; r < retries; r++) {
    p.fireTimeout(2000);
    await p.flush();
  }
  for (let k = 0; k < pollTicks; k++) {
    await p.flush();
    p.fireTimeout(800);
    await p.flush();
  }
  await p.flush();
}
function countUploadPosts(p) {
  return p.requests.filter((r) => r.url === "/api/v1/menu/analyze" && r.method === "POST").length;
}
function countPollGets(p) {
  return p.requests.filter((r) => r.url === "/api/v1/menu/analyze/t-1").length;
}

scenario("上传遇网络断开与 503 自动静默重试，第 3 次成功后正常出报告", async () => {
  const prof = { allergen_list: "", target_language: "zh", daily_usage_count: 5 };
  const p = makePage({
    storedLang: "zh",
    profile: prof,
    uploadPlan: [{ kind: "network" }, { kind: "http", status: 503, detail: "Service Unavailable" }, { kind: "ok" }],
    analyzeTask: { status: "completed", report: makeMenuReport(), result: "ok", session_id: 5 },
    fakeTimers: true,
  });
  await p.flush();
  p.fireFile();
  await p.flush();
  eq(countUploadPosts(p), 1, "第一次失败后不应立即重发");
  await driveUpload(p, { retries: 2, pollTicks: 2 });
  eq(countUploadPosts(p), 3, "应自动重试到第 3 次成功");
  assert(p.get("#detail-body").innerHTML.includes("Nasi Goreng"), "重试成功后应渲染菜单报告");
  eq(p.get("#me-quota").textContent, "14 / 20", "成功任务前端用量只增加 1 次（剩余次数从 15 变 14）");
  eq(p.get("#error-box").hidden, true, "重试成功不应留下错误提示");
});

scenario("上传连续 3 次网络/网关失败耗尽重试后提示检查网络，不误导换照片", async () => {
  const enDict = I18N.dict.en;
  const p = makePage({
    storedLang: "en",
    uploadPlan: [{ kind: "network" }, { kind: "http", status: 502, detail: "Bad Gateway" }, { kind: "network" }],
    fakeTimers: true,
  });
  await p.flush();
  p.fireFile();
  await driveUpload(p, { retries: 2 });
  eq(countUploadPosts(p), 3, "最多尝试 3 次（首次 + 2 次重试）后停止");
  eq(p.get("#error-box").hidden, false, "重试耗尽后应显示错误框");
  eq(p.get("#error-box").textContent, enDict.network_failed_retry, "网络错误应使用 network_failed_retry 文案");
  assert(!p.get("#error-box").textContent.includes("clearer"), "网络错误文案不应提示换更清晰照片");
});

scenario("429 配额或业务错误不做自动重试，保留后端 detail", async () => {
  const p = makePage({
    storedLang: "zh",
    uploadPlan: [{ kind: "http", status: 429, detail: "今日免费额度已用完" }],
    fakeTimers: true,
  });
  await p.flush();
  p.fireFile();
  await driveUpload(p, { retries: 2 });
  eq(countUploadPosts(p), 1, "429 配额错误不应自动重试");
  assert(p.get("#error-box").textContent.includes("今日免费额度已用完"), "应保留后端 429 detail 文案");
});

scenario("上传超时（60s abort）视为网络瞬态错误并自动重试成功", async () => {
  const p = makePage({
    storedLang: "zh",
    uploadPlan: [{ kind: "timeout" }, { kind: "ok" }],
    analyzeTask: { status: "completed", report: makeMenuReport(), result: "ok", session_id: 6 },
    fakeTimers: true,
  });
  await p.flush();
  p.fireFile();
  await p.flush();
  eq(countUploadPosts(p), 1, "超时前只有 1 次上传请求");
  p.fireTimeout(60000);
  await driveUpload(p, { retries: 1, pollTicks: 2 });
  eq(countUploadPosts(p), 2, "超时后应自动重试一次并成功");
  assert(p.get("#detail-body").innerHTML.includes("Nasi Goreng"), "超时重试成功后应渲染报告");
});

scenario("401 未授权先重新登录再重试，401 重登与网络重试互不影响", async () => {
  const p = makePage({
    storedLang: "zh",
    uploadPlan: [{ kind: "http", status: 401 }, { kind: "network" }, { kind: "ok" }],
    analyzeTask: { status: "completed", report: makeMenuReport(), result: "ok", session_id: 7 },
    fakeTimers: true,
  });
  await p.flush();
  p.fireFile();
  await driveUpload(p, { retries: 1, pollTicks: 2 });
  eq(countUploadPosts(p), 3, "401 后重登 1 次 + 网络重试 1 次共 3 次上传请求");
  assert(p.requests.some((r) => r.url.includes("/api/v1/auth/guest")), "401 后应触发 guest 重新登录");
  assert(p.get("#detail-body").innerHTML.includes("Nasi Goreng"), "401 与网络重试组合后应成功出报告");
});

scenario("轮询途中偶发网络断开或 503 继续轮询直到 completed，不中断报错", async () => {
  const p = makePage({
    storedLang: "zh",
    uploadPlan: [{ kind: "ok" }],
    pollPlan: [
      { kind: "network" },
      { kind: "http", status: 503, detail: "gateway" },
      { kind: "json", data: { status: "completed", report: makeMenuReport(), result: "ok", session_id: 8 } },
    ],
    fakeTimers: true,
  });
  await p.flush();
  p.fireFile();
  await driveUpload(p, { pollTicks: 4 });
  eq(countPollGets(p), 3, "轮询应忽略前 2 次网络错误并在第 3 次拿到 completed 后停止");
  assert(p.get("#detail-body").innerHTML.includes("Nasi Goreng"), "轮询抖动恢复后应正常渲染报告");
});

scenario("轮询遇到确定性 404 错误立即报错，不做无效轮询重试", async () => {
  const p = makePage({
    storedLang: "zh",
    uploadPlan: [{ kind: "ok" }],
    pollPlan: [{ kind: "http", status: 404, detail: "任务不存在或已过期" }],
    fakeTimers: true,
  });
  await p.flush();
  p.fireFile();
  await driveUpload(p, { pollTicks: 5 });
  eq(countPollGets(p), 1, "404 确定性错误不应继续轮询重试");
  assert(p.get("#error-box").textContent.includes("任务不存在或已过期"), "应展示后端 404 detail");
});

scenario("相册支持 multiple 多选属性", () => {
  const m = html.match(/<input[^>]*id="file-album"[^>]*>/);
  assert(m && /\smultiple(\s|=|>|$)/.test(m[0]), "#file-album 应包含 multiple 属性: " + (m && m[0]));
});

scenario("相册一次选 3 张照片以多个 images 字段一次上传合并识别", async () => {
  const p = makePage({
    storedLang: "zh",
    uploadPlan: [{ kind: "ok" }],
    analyzeTask: { status: "completed", report: makeMenuReport(), result: "ok", session_id: 11 },
    fakeTimers: true,
  });
  await p.flush();
  p.fireAlbumFiles(3);
  await driveUpload(p, { pollTicks: 2 });
  const posts = p.requests.filter((r) => r.url === "/api/v1/menu/analyze" && r.method === "POST");
  eq(posts.length, 1, "3 张照片应合并为一次上传请求");
  assert(posts[0].formInfo, "上传应带 FormData");
  eq(posts[0].formInfo.imagesCount, 3, "FormData 应含 3 个 images 文件字段");
  eq(posts[0].formInfo.imageCount, 0, "多图模式不应再传单个 image 字段");
  assert(p.get("#detail-body").innerHTML.includes("Nasi Goreng"), "多图合并报告应正常渲染");
});

scenario("相册只选 1 张仍走兼容的单 image 字段上传", async () => {
  const p = makePage({
    storedLang: "zh",
    uploadPlan: [{ kind: "ok" }],
    analyzeTask: { status: "completed", report: makeMenuReport(), result: "ok", session_id: 12 },
    fakeTimers: true,
  });
  await p.flush();
  p.fireAlbumFiles(1);
  await driveUpload(p, { pollTicks: 2 });
  const posts = p.requests.filter((r) => r.url === "/api/v1/menu/analyze" && r.method === "POST");
  eq(posts.length, 1, "单张仍只发一次上传请求");
  eq(posts[0].formInfo.imageCount, 1, "单图模式应继续传 image 字段");
  eq(posts[0].formInfo.imagesCount, 0, "单图模式不应传 images 多图字段");
});

scenario("相册一次选超过上限的张数自动截断并 toast 提示", async () => {
  const zhDict = I18N.dict.zh;
  const p = makePage({
    storedLang: "zh",
    uploadPlan: [{ kind: "ok" }],
    analyzeTask: { status: "completed", report: makeMenuReport(), result: "ok", session_id: 13 },
    fakeTimers: true,
  });
  await p.flush();
  p.fireAlbumFiles(9);
  await driveUpload(p, { pollTicks: 2 });
  const posts = p.requests.filter((r) => r.url === "/api/v1/menu/analyze" && r.method === "POST");
  eq(posts.length, 1, "超限截断后仍合并为一次上传");
  eq(posts[0].formInfo.imagesCount, 6, "最多上传 6 张照片");
  assert(zhDict.max_images_truncated && p.get("#toast").textContent === zhDict.max_images_truncated.replace(/\{max\}/g, "6"), "超限时 toast 应显示截断提示文案");
});

function makeMultiDishSessionReport() {
  return {
    image_type: "menu",
    menu_report: {
      risk_summary: "风险总览",
      cultural_note: "",
      dishes: [
        { seq: 1, original_number: "1", original_name: "Nasi Goreng", translated_name: "炒饭", safety: "safe", attributes: [], allergens: [] },
        { seq: 2, original_number: "2", original_name: "Pad Thai", translated_name: "炒粉", safety: "safe", attributes: [], allergens: [] },
        { seq: 3, original_number: "3", original_name: "Tom Yum", translated_name: "冬阴功", safety: "caution", attributes: [], allergens: [] },
      ],
    },
  };
}

async function openShortlistPage(extra = {}) {
  const p = makePage(Object.assign({
    storedLang: "zh",
    sessionDetail: { id: 77, report: makeMultiDishSessionReport(), result_text: "r" },
    fakeTimers: true,
  }, extra));
  await p.flush();
  p.openSession(77);
  await p.flush();
  return p;
}
function shortlistToggleBtn(seq) {
  const b = new El("button");
  b.setAttribute("data-shortlist-toggle", String(seq));
  return b;
}
function storedShortlist(p, sid) {
  const raw = p.store.get("tmb.shortlist");
  const map = raw ? JSON.parse(raw) : {};
  return map[String(sid)] || [];
}
function shortlistAttrBtn(attr) {
  const b = new El("button");
  b.setAttribute(attr, "1");
  return b;
}

scenario("候选清单：菜品卡渲染加入清单按钮，勾选持久化并更新清单栏与按钮状态", async () => {
  const zhDict = I18N.dict.zh;
  const p = await openShortlistPage();
  const html = p.get("#detail-body").innerHTML;
  assert(html.includes('data-shortlist-toggle="1"') && html.includes('data-shortlist-toggle="2"'), "每道菜卡应有加入清单按钮");
  assert(html.includes(zhDict.shortlist_add), "初始按钮显示加入清单文案");

  const b1 = shortlistToggleBtn(1);
  clickDetail(p, { "[data-shortlist-toggle]": b1 });
  const b2 = shortlistToggleBtn(2);
  clickDetail(p, { "[data-shortlist-toggle]": b2 });

  assert(JSON.stringify(storedShortlist(p, 77)) === JSON.stringify([1, 2]), "localStorage 持久化已选 seqs: " + JSON.stringify(storedShortlist(p, 77)));
  assert(p.get("#shortlist-bar").innerHTML.includes("2"), "清单栏显示已选 2 道");
  eq(b1.textContent, zhDict.shortlist_added, "选中按钮文案更新为已加入");
  assert(b1.classList.contains("shortlist-on"), "选中按钮添加 shortlist-on 高亮样式");
});

scenario("候选清单：取消勾选与清空按钮移除本地记录并重置按钮状态", async () => {
  const p = await openShortlistPage();
  clickDetail(p, { "[data-shortlist-toggle]": shortlistToggleBtn(1) });
  clickDetail(p, { "[data-shortlist-toggle]": shortlistToggleBtn(2) });
  // 取消 2
  const b2 = shortlistToggleBtn(2);
  clickDetail(p, { "[data-shortlist-toggle]": b2 });
  assert(JSON.stringify(storedShortlist(p, 77)) === JSON.stringify([1]), "取消勾选移除对应 seq");
  // 清空全部
  clickDetail(p, { "[data-shortlist-clear]": shortlistAttrBtn("data-shortlist-clear") });
  assert(JSON.stringify(storedShortlist(p, 77)) === JSON.stringify([]), "清空后当前会话清单为空");
  eq(p.get("#shortlist-bar").innerHTML, "", "清单为空时隐藏清单操作栏");
});

scenario("候选清单：打开同一会话历史详情自动恢复已选清单", async () => {
  const p = await openShortlistPage({ initialStore: { "tmb.shortlist": JSON.stringify({ 77: [3] }) } });
  assert(p.get("#detail-body").innerHTML.includes(zhDictShortlistAdded()), "初始渲染应从 localStorage 恢复已选按钮状态");
  assert(p.get("#shortlist-bar").innerHTML.includes("1"), "清单栏恢复显示已选数量");
});
function zhDictShortlistAdded() { return I18N.dict.zh.shortlist_added; }

scenario("候选清单：一键生成整桌话术调用批量接口并渲染多道菜与合并过敏卡，支持缓存与失败重试", async () => {
  const p = await openShortlistPage({
    batchPhraseResponses: [
      { status: 502, data: { detail: "服务繁忙" } },
      { status: 200, data: {
        phrase_text: "ok",
        local_language_code: "th",
        local_language_name: "Thai",
        user_language_code: "zh",
        user_language_name: "中文",
        items: [
          { original_name: "Pad Thai", local_text: "ขอผัดไทย", english_text: "Pad Thai", user_text: "泰式炒粉" },
          { original_name: "Tom Yum", local_text: "ขอต้มยำ", english_text: "Tom Yum", user_text: "冬阴功" },
        ],
        allergy_card: { local_text: "ไม่ใส่ถั่ว", english_text: "no nuts", user_text: "不要坚果" },
      } },
    ],
  });
  clickDetail(p, { "[data-shortlist-toggle]": shortlistToggleBtn(3) });
  clickDetail(p, { "[data-shortlist-toggle]": shortlistToggleBtn(2) });
  // 第一次生成失败（502）-> 显示重试入口
  clickDetail(p, { "[data-shortlist-generate]": shortlistAttrBtn("data-shortlist-generate") });
  await p.flush();
  assert(p.get("#shortlist-result").innerHTML.includes("data-shortlist-retry"), "失败时显示重试按钮: " + p.get("#shortlist-result").innerHTML);
  const batchReqs1 = p.requests.filter((r) => r.url.includes("/order-batch"));
  eq(batchReqs1.length, 1, "首次生成发出 1 次批量请求");
  assert(JSON.stringify(batchReqs1[0].body.seqs) === JSON.stringify([2, 3]), "批量请求按 seq 升序传 seqs");

  // 点重试 -> 成功渲染多道菜与过敏卡
  clickDetail(p, { "[data-shortlist-retry]": shortlistAttrBtn("data-shortlist-retry") });
  await p.flush();
  const resHtml = p.get("#shortlist-result").innerHTML;
  assert(resHtml.includes("ขอผัดไทย") && resHtml.includes("ขอต้มยำ"), "批量话术渲染全部选中菜");
  assert(resHtml.includes("phrase-allergy-toggle"), "批量话术带可折叠过敏卡");
  eq(p.requests.filter((r) => r.url.includes("/order-batch")).length, 2, "重试成功共 2 次请求");

  // 同组合再点生成 -> 命中缓存不发新请求
  clickDetail(p, { "[data-shortlist-generate]": shortlistAttrBtn("data-shortlist-generate") });
  await p.flush();
  eq(p.requests.filter((r) => r.url.includes("/order-batch")).length, 2, "相同组合缓存命中不重发请求");
});

scenario("候选清单：改选后清空旧结果并在下次生成新组合", async () => {
  const p = await openShortlistPage();
  clickDetail(p, { "[data-shortlist-toggle]": shortlistToggleBtn(1) });
  clickDetail(p, { "[data-shortlist-generate]": shortlistAttrBtn("data-shortlist-generate") });
  await p.flush();
  assert(p.get("#shortlist-result").innerHTML.includes("phrase"), "首次生成有结果");
  clickDetail(p, { "[data-shortlist-toggle]": shortlistToggleBtn(2) });
  eq(p.get("#shortlist-result").innerHTML, "", "改选后清空旧话术结果避免误导");
  clickDetail(p, { "[data-shortlist-generate]": shortlistAttrBtn("data-shortlist-generate") });
  await p.flush();
  eq(p.requests.filter((r) => r.url.includes("/order-batch")).length, 2, "新组合重新请求生成");
});

scenario("候选清单：损坏的 localStorage 数据自动容错为空白清单", async () => {
  const p = await openShortlistPage({ initialStore: { "tmb.shortlist": "{broken-json" } });
  assert(p.get("#shortlist-bar").innerHTML === "", "损坏 JSON 不应渲染已选栏或抛错");
  clickDetail(p, { "[data-shortlist-toggle]": shortlistToggleBtn(2) });
  assert(JSON.stringify(storedShortlist(p, 77)) === JSON.stringify([2]), "容错后可重新正常写入清单");
});

scenario("候选清单：pending 请求未返回前重复点击不并发重发，生成空清单不请求", async () => {
  const p = await openShortlistPage();
  // 空清单直接点生成不请求
  clickDetail(p, { "[data-shortlist-generate]": shortlistAttrBtn("data-shortlist-generate") });
  await p.flush();
  eq(p.requests.filter((r) => r.url.includes("/order-batch")).length, 0, "空清单不应发起批量请求");

  clickDetail(p, { "[data-shortlist-toggle]": shortlistToggleBtn(1) });
  // pendingAnalyze 不支持批量，用可控延迟 promise：通过重复点击两次在未 flush 前检查
  clickDetail(p, { "[data-shortlist-generate]": shortlistAttrBtn("data-shortlist-generate") });
  clickDetail(p, { "[data-shortlist-generate]": shortlistAttrBtn("data-shortlist-generate") });
  await p.flush();
  eq(p.requests.filter((r) => r.url.includes("/order-batch")).length, 1, "同一组合 pending 期间重复点击只发一次请求");
});

scenario("候选清单：清空时通过 syncShortlistButtons 批量复位已渲染按钮文案与样式", async () => {
  const zhDict = I18N.dict.zh;
  const p = await openShortlistPage();
  const btn = shortlistToggleBtn(1);
  btn.textContent = zhDict.shortlist_added;
  btn.classList.add("shortlist-on");
  p.addToggleButton(btn);
  clickDetail(p, { "[data-shortlist-toggle]": btn });
  // 取消一次再点回加入（或直接初始加入）
  const b2 = shortlistToggleBtn(1);
  clickDetail(p, { "[data-shortlist-toggle]": b2 });
  // 确保 btn 有 text 后点清空
  btn.textContent = zhDict.shortlist_added;
  clickDetail(p, { "[data-shortlist-clear]": shortlistAttrBtn("data-shortlist-clear") });
  eq(btn.textContent, zhDict.shortlist_add, "清空后批量同步按钮文字为加入清单");
  assert(!btn.classList.contains("shortlist-on"), "清空后批量复位按钮高亮 class");
});

let failures = 0;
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
