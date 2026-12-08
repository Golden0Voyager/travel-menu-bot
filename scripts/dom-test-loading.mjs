// Behaviour tests for the loading-screen food trivia.
// The trivia logic lives in its own <script> block that touches no DOM,
// so Node can rip it out and evaluate it directly.
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const html = fs.readFileSync(path.join(here, "..", "web", "index.html"), "utf8");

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
  for (const country of ["Thailand", "TH", "泰国", " 曼谷 ", "bangkok", "Chiang Mai", "phuket"]) {
    eq(T.pool(country), "TH", `pool(${JSON.stringify(country)})`);
  }
});

scenario("目的地归一化：印尼写法都落到印尼池", () => {
  for (const country of ["Indonesia", "ID", "印度尼西亚", "印尼", "巴厘", "Bali", "jakarta"]) {
    eq(T.pool(country), "ID", `pool(${JSON.stringify(country)})`);
  }
});

scenario("目的地为空或识别不了时返回 null", () => {
  for (const country of ["", "   ", null, undefined, "Japan", "法国"]) {
    eq(T.pool(country), null, `pool(${JSON.stringify(country)})`);
  }
});

scenario("三个池的数量与节奏符合 spec", () => {
  eq(T.data.TH.length, 12, "泰国池数量");
  eq(T.data.ID.length, 10, "印尼池数量");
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
  const rotation = T.createRotation("Japan");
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

for (const { name, fn } of scenarios) {
  try {
    fn();
    results.push(`PASS ${name}`);
  } catch (e) {
    failures++;
    results.push(`FAIL ${name}: ${e.message}`);
  }
}

console.log(results.join("\n"));
console.log(failures === 0 ? "\nALL PASS" : `\n${failures} FAILED`);
process.exit(failures === 0 ? 0 : 1);
