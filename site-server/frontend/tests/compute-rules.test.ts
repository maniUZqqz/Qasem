/**
 * آزمونِ منطقِ خالصِ «برنامهٔ زمانیِ پردازش» (بدونِ مرورگر): فرمِ قاعده، اعتبارسنجی، بدنهٔ درخواست، وقتِ تهران،
 * برچسب‌های فارسی، و اینکه منوی پنل دیگر صفحهٔ یک‌شبهٔ «امشب» ندارد و زبانهٔ «برنامهٔ زمانی» در بخشِ پردازش هست.
 *
 *   cd frontend && node_modules/.bin/esbuild tests/compute-rules.test.ts --bundle --platform=node --format=esm --outfile=/tmp/compute-rules.test.mjs
 *   node /tmp/compute-rules.test.mjs
 */
import assert from "node:assert/strict";

import { PAGES } from "../src/features/panel/registry";
import { COMPUTE_TABS } from "../src/features/tools/compute/ComputeTabs";
import {
  canReset,
  countsText,
  formError,
  formFromCategory,
  fromTehranInput,
  modeLabel,
  needsAfter,
  needsNight,
  nextLabel,
  nodesText,
  ruleBody,
  sameForm,
  sourceText,
  stateText,
  stateTone,
  toTehranInput,
  type CategoryReport,
  type RuleForm,
  type ScheduleReport,
} from "../src/features/tools/compute/rules/model";
import { TEHRAN_OFFSET_MS } from "../src/features/tools/compute/schedule";

const results: { name: string; ok: boolean; err?: string }[] = [];
function check(name: string, fn: () => void) {
  try {
    fn();
    results.push({ name, ok: true });
  } catch (e) {
    results.push({ name, ok: false, err: e instanceof Error ? e.message : String(e) });
  }
}

const DAY = 86400000;
/** لحظه‌ای که ساعتِ دیواریِ تهران روزِ ۲۰۲۶-۱۱-۰۷ hh:mm را نشان می‌دهد */
const tehran = (h: number, m = 0, day = 0) => Date.UTC(2026, 10, 7, h, m) + day * DAY - TEHRAN_OFFSET_MS;
const NOW = tehran(12);

const cat = (over: Partial<CategoryReport> = {}, rule: Partial<CategoryReport["rule"]> = {}): CategoryReport => ({
  key: "download",
  label: "دانلودِ مدل‌ها و بسته‌ها",
  hint: "مدل‌های هوش مصنوعی",
  kinds: ["ollama.pull"],
  modes: ["now", "tonight", "tomorrow_night", "at", "nightly", "idle", "manual"],
  default_night: ["02:00", "07:00"],
  rule: { mode: "manual", night_start: "02:00", night_end: "07:00", run_at: null, starts_at: null, ends_at: null, after: "nightly", source: "builtin", store_id: null, updated_by: "", updated_at: null, ...rule },
  decision: { state: "manual", open: true, mode: "manual", text: "فقط دستی", opens_at: null, closes_at: null, window: "", needs_idle: false, manual: true, expired: false },
  queued: 0,
  held: 0,
  running: 0,
  ...over,
});
const form = (over: Partial<RuleForm> = {}): RuleForm => ({ mode: "nightly", night_start: "23:00", night_end: "07:00", run_at: "", after: "nightly", ...over });

check("وقتِ تهران: رفت‌وبرگشتِ datetime-local", () => {
  const iso = new Date(tehran(2, 30, 1)).toISOString();
  assert.equal(toTehranInput(iso), "2026-11-08T02:30");
  assert.equal(fromTehranInput("2026-11-08T02:30"), tehran(2, 30, 1));
  assert.equal(toTehranInput(null), "");
  assert.equal(toTehranInput("junk"), "");
  assert.equal(fromTehranInput(""), null);
  assert.equal(fromTehranInput("2026-11-08"), null);
  assert.equal(fromTehranInput(toTehranInput(iso)), Date.parse(iso));
});

check("فرم از قاعده: شروع/پایانِ شب و لحظهٔ تاریخ", () => {
  const f = formFromCategory(cat({}, { mode: "at", run_at: new Date(tehran(15, 0, 2)).toISOString(), night_start: "", night_end: "" }));
  assert.equal(f.mode, "at");
  assert.equal(f.run_at, "2026-11-09T15:00");
  assert.equal(f.night_start, "02:00", "خالی ⇒ شبِ پیش‌فرضِ دسته");
  assert.equal(f.night_end, "07:00");
});

check("حالت‌های دارای شب و «بعد از آن»", () => {
  assert.deepEqual(["nightly", "tonight", "tomorrow_night", "now", "at", "idle", "manual"].map(needsNight), [true, true, true, false, false, false, false]);
  assert.deepEqual(["tonight", "tomorrow_night", "nightly", "now"].map(needsAfter), [true, true, false, false]);
});

check("اعتبارسنجیِ فرم", () => {
  assert.equal(formError(form(), NOW), "");
  assert.ok(formError(form({ night_start: "" }), NOW).includes("کامل"));
  assert.ok(formError(form({ night_start: "07:00", night_end: "7:00" }), NOW).includes("یکی"));
  assert.equal(formError(form({ mode: "now", night_start: "", night_end: "" }), NOW), "", "«همین الان» ساعتِ شب نمی‌خواهد");
  assert.ok(formError(form({ mode: "at", run_at: "" }), NOW).includes("انتخاب"));
  assert.ok(formError(form({ mode: "at", run_at: "2026-11-07T10:00" }), NOW).includes("گذشته"));
  assert.equal(formError(form({ mode: "at", run_at: "2026-11-08T03:00" }), NOW), "");
});

check("بدنهٔ درخواست", () => {
  assert.deepEqual(ruleBody("render", form({ mode: "now" }), null, NOW), { category: "render", store: "default", mode: "now" });
  assert.deepEqual(ruleBody("video", form({ mode: "nightly", night_start: "1:00", night_end: "6:30" }), 7, NOW), {
    category: "video", store: 7, mode: "nightly", night_start: "01:00", night_end: "06:30",
  });
  assert.deepEqual(ruleBody("download", form({ mode: "tonight", after: "manual" }), null, NOW), {
    category: "download", store: "default", mode: "tonight", night_start: "23:00", night_end: "07:00", after: "manual",
  });
  assert.deepEqual(ruleBody("voice", form({ mode: "at", run_at: "2026-11-08T03:00" }), null, NOW), { category: "voice", store: "default", mode: "at", run_at: "2026-11-08T03:00" });
  assert.equal(ruleBody("voice", form({ mode: "at", run_at: "" }), null, NOW), null);
  assert.equal(ruleBody("voice", form({ night_start: "05:00", night_end: "05:00" }), null, NOW), null);
});

check("تغییرِ بی‌اثر دکمهٔ ذخیره را روشن نمی‌کند", () => {
  assert.equal(sameForm(form({ mode: "now" }), form({ mode: "now", night_start: "01:00", run_at: "x", after: "now" })), true);
  assert.equal(sameForm(form({ mode: "nightly" }), form({ mode: "nightly", night_end: "08:00" })), false);
  assert.equal(sameForm(form({ mode: "nightly" }), form({ mode: "nightly", after: "manual" })), true, "«بعد از آن» فقط برای امشب/فردا شب مهم است");
  assert.equal(sameForm(form({ mode: "tonight" }), form({ mode: "tonight", after: "now" })), false);
  assert.equal(sameForm(form({ mode: "at", run_at: "a" }), form({ mode: "at", run_at: "b" })), false);
  assert.equal(sameForm(form({ mode: "now" }), form({ mode: "idle" })), false);
});

check("برچسب‌ها: وضعیت، منبع، برگرداندن، شمار، سرورها", () => {
  assert.deepEqual((["open", "waiting", "idle", "manual"] as const).map(stateTone), ["ok", "warn", "info", "neutral"]);
  assert.deepEqual((["open", "waiting", "idle", "manual"] as const).map(stateText), ["باز است", "منتظرِ زمان", "فقط وقتی بیکار", "فقط دستی"]);
  assert.equal(sourceText(cat({}, { source: "store" }).rule, 5), "تنظیمِ مخصوصِ همین فروشگاه");
  assert.ok(sourceText(cat({}, { source: "default" }).rule, 5).includes("برای این فروشگاه جدا تنظیم نشده"));
  assert.equal(sourceText(cat({}, { source: "default" }).rule, null), "تنظیمِ مشترکِ همهٔ فروشگاه‌ها");
  assert.ok(sourceText(cat({}, { source: "legacy" }).rule, null).includes("پیش‌تر برای دانلودها"));
  assert.equal(sourceText(cat().rule, null), "تنظیمِ آماده (هنوز چیزی ذخیره نکرده‌اید)");
  // برچسب‌ها اصطلاحِ فنی (قدیمی/داخلی/پیش‌فرضِ داخلی/legacy/builtin) ندارند
  for (const src of ["store", "default", "legacy", "builtin"] as const) {
    const t = sourceText(cat({}, { source: src }).rule, 5) + sourceText(cat({}, { source: src }).rule, null);
    assert.ok(!/legacy|builtin|داخلی|قدیمیِ/.test(t), `منبعِ ${src}: «${t}» اصطلاحِ فنی دارد`);
  }
  assert.equal(canReset(cat({}, { source: "store" }).rule, 5), true);
  assert.equal(canReset(cat({}, { source: "default" }).rule, 5), false);
  assert.equal(canReset(cat({}, { source: "default" }).rule, null), true);
  assert.equal(canReset(cat().rule, null), false);
  assert.equal(countsText({ queued: 0, held: 0, running: 0 }), "الان کاری در صف نیست.");
  assert.equal(countsText({ queued: 3, held: 2, running: 1 }), "۳ کار در صف (۲ تای آن منتظرِ برنامهٔ زمانی)، ۱ در حال اجرا");
  assert.equal(nextLabel(new Date(tehran(2, 0, 1)).toISOString(), NOW), "فردا ۰۲:۰۰");
  assert.equal(nextLabel(null, NOW), "");
  const rep = { modes: [{ key: "idle", label: "فقط وقتی سرورِ پردازش بیکار است", help: "" }] } as Pick<ScheduleReport, "modes">;
  assert.equal(modeLabel(rep, "idle"), "فقط وقتی سرورِ پردازش بیکار است");
  assert.equal(modeLabel(rep, "zzz"), "zzz");
  assert.ok(nodesText([]).includes("هنوز سرورِ پردازشی ثبت نشده"));
  assert.ok(nodesText([{ id: 1, name: "a", online: false, agent: null, last_seen: null }]).includes("هیچ سرورِ پردازشی روشن نیست"));
  assert.equal(nodesText([{ id: 1, name: "a", online: true, agent: null, last_seen: null }, { id: 2, name: "b", online: false, agent: null, last_seen: null }]), "۱ از ۲ سرورِ پردازش روشن است.");
});

check("منو: صفحهٔ «امشب» برداشته شد و «برنامهٔ زمانی» زبانهٔ بخشِ پردازش است", () => {
  const keys = PAGES.map((p) => p.key);
  assert.ok(!keys.includes("compute_tonight"), "صفحهٔ یک‌شبه نباید در منو بماند");
  assert.equal(new Set(keys).size, keys.length, "کلیدِ تکراری");
  const sched = PAGES.find((p) => p.key === "compute_schedule");
  assert.ok(sched, "compute_schedule در فهرست نیست");
  assert.equal(sched!.to, "/tools/compute/schedule");
  assert.equal(sched!.section, "tools");
  assert.equal(sched!.menu, false, "زبانه است نه گزینهٔ جدایِ منو");
  assert.equal(sched!.staffOnly, true);
  assert.ok(!PAGES.some((p) => typeof p.to === "string" && p.to.includes("tonight")), "هیچ پیوندی به tonight");
  assert.ok(!PAGES.some((p) => /امشب/.test(p.label)), "برچسبِ «امشب» در منو");
  assert.equal(PAGES.find((p) => p.key === "test_guide")!.staffOnly, true, "راهنمای آزمون ابزارِ کارکنان است");
});

check("نوارِ زبانه‌ها: هر زبانه یک صفحهٔ واقعیِ منوست (جز برنامهٔ زمانی که فقط زبانه است)", () => {
  const targets = new Set(PAGES.filter((p) => typeof p.to === "string").map((p) => p.to as string));
  for (const t of COMPUTE_TABS) assert.ok(targets.has(t.to), `زبانهٔ بی‌صفحه: ${t.to}`);
  assert.ok(COMPUTE_TABS.some((t) => t.to === "/tools/compute/schedule" && t.label === "برنامهٔ زمانی"));
  assert.equal(COMPUTE_TABS[0].to, "/tools/compute");
});

check("متن‌ها: بدونِ واژهٔ انگلیسی و رقمِ لاتین، بدونِ نامِ ماشین", () => {
  const texts = [
    formError(form({ night_start: "" }), NOW), formError(form({ night_start: "07:00", night_end: "7:00" }), NOW), formError(form({ mode: "at" }), NOW),
    formError(form({ mode: "at", run_at: "2026-11-07T10:00" }), NOW), ...(["open", "waiting", "idle", "manual"] as const).map(stateText),
    sourceText(cat({}, { source: "store" }).rule, 5), sourceText(cat({}, { source: "default" }).rule, 5), sourceText(cat({}, { source: "legacy" }).rule, null),
    countsText({ queued: 3, held: 2, running: 1 }), nodesText([]), nodesText([{ id: 1, name: "x", online: false, agent: null, last_seen: null }]),
    ...COMPUTE_TABS.map((t) => t.label),
  ];
  for (const t of texts) {
    assert.ok(!/[A-Za-z]/.test(t), `لاتین در «${t}»`);
    assert.ok(!/[0-9]/.test(t), `رقمِ لاتین در «${t}»`);
    assert.ok(!/DESKTOP|EAFBTGQ|D1292JE/i.test(t));
  }
});

const bad = results.filter((r) => !r.ok);
for (const r of results) console.log(`${r.ok ? "OK  " : "FAIL"} ${r.name}${r.err ? " — " + r.err : ""}`);
console.log(`\n${results.length - bad.length}/${results.length} passed`);
process.exit(bad.length ? 1 : 0);
