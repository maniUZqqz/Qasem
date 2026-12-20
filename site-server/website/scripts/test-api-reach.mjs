/**
 * آزمونِ واحدِ lib/api.ts (nmpolish، ۱۴۰۵/۰۹/۲۸): «جوابِ خالی» نباید «backend unreachable» لاگ شود.
 * اجرا: cd website && node scripts/test-api-reach.mjs   (خروجیِ ۰ = سبز؛ بی‌نیاز به بک‌اند و شبکه)
 * روش: lib/api.ts و lib/apiBase.ts را با typescript ِ node_modules به JS ترجمه می‌کند (در پوشهٔ موقتِ سیستم، و پس از آزمون پاک می‌شود)،
 * fetch را با پاسخ‌های ساختگی جایگزین می‌کند و لاگ‌های console را می‌شمارد.
 * اثر جانبی: فقط یک پوشهٔ موقت در os.tmpdir() که در پایان پاک می‌شود؛ هیچ درخواستِ شبکه‌ای نمی‌فرستد.
 */
import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import ts from "typescript";

const here = path.dirname(fileURLToPath(import.meta.url));
const lib = path.join(here, "..", "lib");
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "nm-api-reach-"));

/**
 * تابع «compile»: یک فایلِ lib/*.ts را به ماژولِ ESM در پوشهٔ موقت ترجمه می‌کند.
 * ورودی: name (بی‌پسوند). خروجی: ندارد. اثر جانبی: نوشتنِ <tmp>/<name>.mjs.
 */
function compile(name) {
  const src = fs.readFileSync(path.join(lib, `${name}.ts`), "utf8");
  const out = ts.transpileModule(src, {
    compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022 },
  }).outputText.replace(/from "\.\/apiBase"/g, 'from "./apiBase.mjs"');
  fs.writeFileSync(path.join(tmp, `${name}.mjs`), out);
}

/** لاگ‌های گرفته‌شده: [سطح، متن]. */
const logs = [];
const realLog = console.log;
const realWarn = console.warn;

/**
 * تابع «capture»: console.log/warn را موقتاً ضبط می‌کند.
 * ورودی: ندارد. خروجی: ندارد. اثر جانبی: جایگزینیِ console تا restore().
 */
function capture() {
  console.log = (...a) => logs.push(["log", a.join(" ")]);
  console.warn = (...a) => logs.push(["warn", a.join(" ")]);
}

/** تابع «restore»: console را به حالتِ اصلی برمی‌گرداند. */
function restore() {
  console.log = realLog;
  console.warn = realWarn;
}

/**
 * تابع «answer»: یک fetch ِ ساختگی می‌سازد.
 * ورودی: status (کدِ HTTP) و body (JSON)، یا "down" برای خطای اتصال. خروجی: تابعِ fetch.
 */
function answer(status, body) {
  return async () => {
    if (status === "down") throw new TypeError("fetch failed");
    return new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } });
  };
}

try {
  process.env.NEXT_PHASE = "phase-production-build"; // فقط یک تلاش، تا آزمون کوتاه بماند
  compile("apiBase");
  compile("api");
  const api = await import(pathToFileURL(path.join(tmp, "api.mjs")).href);

  // ۱) بک‌اند جواب داد ولی فهرست خالی بود ⇐ reached=true، reach=empty، بی «unreachable»
  globalThis.fetch = answer(200, []);
  let r = await api.askReach("/site/faq/", 300, "settings");
  assert.deepEqual(r, { data: [], reached: true });
  assert.equal(api.reachOf(r), "empty");

  // ۲) ردیف داشت ⇐ live
  globalThis.fetch = answer(200, [{ q: "x" }]);
  r = await api.askReach("/site/faq/");
  assert.equal(api.reachOf(r), "live");

  // ۳) ۴۰۴ ⇐ جواب آمد (reached) ولی داده نه ⇐ empty
  globalThis.fetch = answer(404, { detail: "no" });
  r = await api.askReach("/blog/articles/");
  assert.deepEqual(r, { data: null, reached: true });
  assert.equal(api.reachOf(r), "empty");
  assert.equal(await api.ask("/blog/articles/"), null);

  // ۴) قطع / ۵xx ⇐ unreachable
  globalThis.fetch = answer("down");
  r = await api.askReach("/site/showcase/");
  assert.deepEqual(r, { data: null, reached: false });
  assert.equal(api.reachOf(r), "unreachable");
  globalThis.fetch = answer(503, {});
  assert.equal(api.reachOf(await api.askReach("/site/showcase/")), "unreachable");

  // ۵) لاگ: empty هرگز «backend unreachable» نمی‌نویسد و warn نیست؛ unreachable می‌نویسد؛ تغییرِ حالت دوباره لاگ می‌شود؛ تکرار نه.
  capture();
  api.announce("faq", "empty", "10 questions");
  api.announce("faq", "empty", "10 questions");
  api.announce("showcase", "empty", "3 works");
  api.announce("blog", "unreachable", "4 Markdown files");
  api.announce("blog", "live", "4 articles");
  api.announce("site", true, "name");
  api.announce("site", false, "name");
  restore();
  const text = logs.map(([, t]) => t);
  assert.equal(logs.length, 6, JSON.stringify(logs));
  assert.equal(text.filter((t) => t.startsWith("[faq]")).length, 1);
  assert.ok(!text.some((t) => /^\[(faq|showcase)\].*unreachable/.test(t)), "empty must not say unreachable");
  assert.ok(logs.filter(([lvl]) => lvl === "warn").every(([, t]) => t.includes("backend unreachable")));
  assert.equal(logs.filter(([lvl]) => lvl === "warn").length, 2); // blog + site(false)
  assert.ok(text.some((t) => t.startsWith("[blog]") && t.includes("from the API")));
  realLog("test-api-reach: OK (5 groups)");
} catch (err) {
  restore();
  realWarn("test-api-reach: FAILED", err);
  process.exitCode = 1;
} finally {
  fs.rmSync(tmp, { recursive: true, force: true });
}
