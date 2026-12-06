/**
 * آزمونِ منطقِ خالصِ صفحهٔ «آزمایش A/B» (features/marketing/ab/model.ts): فرم ⇄ بدنهٔ API، اعتبارسنجیِ فارسی، درصد و بهبود، رنگِ جملهٔ نتیجه.
 *
 *   cd frontend && node_modules/.bin/esbuild tests/ab-model.test.ts --bundle --platform=node --format=esm --outfile=/tmp/ab-model.test.mjs
 *   node /tmp/ab-model.test.mjs
 */
import assert from "node:assert/strict";

import {
  draftError,
  draftFromExperiment,
  draftToPayload,
  emptyDraft,
  emptyVariant,
  faNum,
  goalLabel,
  letter,
  pct,
  shareText,
  upliftText,
  verdictTone,
  type Experiment,
} from "../src/features/marketing/ab/model";

/** نتیجهٔ هر بررسی (نام، موفق‌بودن، پیامِ خطا). */
const results: { name: string; ok: boolean; err?: string }[] = [];
/** یک بررسی را اجرا می‌کند؛ خطا را می‌گیرد و در `results` ثبت می‌کند (یک شکست بقیه را نمی‌شکند). */
function check(name: string, fn: () => void) {
  try {
    fn();
    results.push({ name, ok: true });
  } catch (e) {
    results.push({ name, ok: false, err: e instanceof Error ? e.message : String(e) });
  }
}

/** یک پیش‌نویسِ معتبر (نام، المان، متنِ نسخهٔ B) که بقیهٔ بررسی‌ها از آن شروع می‌کنند. */
const valid = () => {
  const d = emptyDraft();
  d.name = "دکمهٔ سبز";
  d.element = "#buy";
  d.variants[1].text = "همین حالا بخرید";
  return d;
};

check("پیش‌نویسِ تازه: دو نسخه، A پایه، هدفِ خرید", () => {
  const d = emptyDraft();
  assert.deepEqual(d.variants.map((v) => v.key), ["A", "B"]);
  assert.equal(d.variants[0].is_control, true);
  assert.equal(d.goal_event_type, "purchase");
  assert.equal(letter(2), "C");
});

check("اعتبارسنجی: پیام‌های فارسی برای هر خطا", () => {
  assert.equal(draftError(valid()), null);
  const noName = valid(); noName.name = "  ";
  assert.match(draftError(noName) ?? "", /نام/);
  const badPath = valid(); badPath.page_path = "pricing";
  assert.match(draftError(badPath) ?? "", /«\/»/);
  const dup = valid(); dup.variants[1].key = "A";
  assert.match(draftError(dup) ?? "", /تکراری/);
  const w = valid(); w.variants[0].weight = "x";
  assert.match(draftError(w) ?? "", /وزن/);
  const zero = valid(); zero.variants[0].weight = "0"; zero.variants[1].weight = "0";
  assert.match(draftError(zero) ?? "", /صفر/);
  const noControl = valid(); noControl.variants[0].is_control = false;
  assert.match(draftError(noControl) ?? "", /پایه/);
  const noChange = valid(); noChange.variants[1].text = "";
  assert.match(draftError(noChange) ?? "", /تغییری/);
  const one = valid(); one.variants = [one.variants[0]];
  assert.match(draftError(one) ?? "", /دو نسخه/);
});

check("فرم ← بدنهٔ API: فقط فیلدهای پُر در changes، وزن عدد", () => {
  const d = valid();
  d.variants[1].css = "background:#0a0";
  d.variants[1].href = "/checkout?plan=b";
  d.variants[1].weight = "30";
  const p = draftToPayload(d);
  assert.deepEqual(p.variants[0].changes, {});
  assert.deepEqual(p.variants[1].changes, { text: "همین حالا بخرید", css: "background:#0a0", attrs: { href: "/checkout?plan=b" } });
  assert.equal(p.variants[1].weight, 30);
  assert.equal(p.name, "دکمهٔ سبز");
});

check("رفت‌وبرگشت: آزمایشِ سرور ← فرم ← بدنه", () => {
  const exp: Experiment = {
    id: 1, key: "k", name: "n", description: "", status: "stopped", goal_event_type: "custom", goal_event_name: "clicked_phone", goal_path: "/x",
    page_path: "/sites/s1/", element: ".hero h1", started_at: null, stopped_at: null, created_at: null,
    variants: [
      { key: "A", name: "اصلی", weight: 50, is_control: true, changes: {} },
      { key: "B", name: "تازه", weight: 50, is_control: false, changes: { text: "سلام", hide: true, attrs: { href: "/b" } } },
    ],
  };
  const d = draftFromExperiment(exp);
  assert.equal(d.variants[1].href, "/b");
  assert.equal(d.variants[1].hide, true);
  const p = draftToPayload(d);
  assert.deepEqual(p.variants[1].changes, { text: "سلام", attrs: { href: "/b" }, hide: true });
  assert.equal(p.goal_event_name, "clicked_phone");
});

check("درصد و بهبود با رقمِ فارسی", () => {
  assert.equal(pct(0.125), "۱۲٫۵٪");
  assert.equal(pct(0.1), "۱۰٪");
  assert.equal(pct(null), "—");
  assert.equal(pct(Number.NaN), "—");
  assert.equal(upliftText(2, false), "+۲۰۰٪");
  assert.equal(upliftText(-0.15, false), "−۱۵٪");
  assert.equal(upliftText(null, false), "—");
  assert.equal(upliftText(0.5, true), "نسخهٔ پایه");
  assert.equal(faNum(30), "۳۰");
  assert.equal(shareText(30, [{ weight: 30 }, { weight: 70 }]), "۳۰٪");
});

check("رنگِ جملهٔ نتیجه", () => {
  assert.equal(verdictTone("winner"), "ok");
  assert.equal(verdictTone("not_enough"), "info");
  assert.equal(verdictTone("no_difference"), "info");
  assert.equal(verdictTone("control_better"), "warn");
});

check("نسخهٔ تازه کلیدِ حرفِ بعدی می‌گیرد", () => {
  assert.equal(emptyVariant(2).key, "C");
  assert.equal(emptyVariant(0, true).is_control, true);
});

check("برچسبِ فارسیِ هدف: از فهرستِ گزینه‌ها، وگرنه خودِ کلید", () => {
  const goals = [{ key: "purchase", label: "خرید" }, { key: "signup", label: "ثبت‌نام" }];
  assert.equal(goalLabel(goals, "purchase"), "خرید");
  assert.equal(goalLabel(goals, "signup"), "ثبت‌نام");
  assert.equal(goalLabel(goals, "unknown_goal"), "unknown_goal");
  assert.equal(goalLabel(null, "purchase"), "purchase");
  assert.equal(goalLabel(undefined, "purchase"), "purchase");
});

const bad = results.filter((r) => !r.ok);
for (const r of results) console.log(`${r.ok ? "OK  " : "FAIL"} ${r.name}${r.err ? " — " + r.err : ""}`);
console.log(`\n${results.length - bad.length}/${results.length} passed`);
process.exit(bad.length ? 1 : 0);
