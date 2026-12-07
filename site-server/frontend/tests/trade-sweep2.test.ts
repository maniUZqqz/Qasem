/**
 * آزمونِ «sweep2» برای بخشِ تجارت: ورودیِ عددی با ارقامِ فارسی/عربی و جداکننده، پاک‌سازیِ کدِ HS و شناسه‌ها، برچسبِ فارسیِ همهٔ وضعیت‌ها،
 * بهترین نمرهٔ آزمون (شیء یا عدد) و نامِ فارسیِ زبانِ سند و نوعِ یادداشت.
 *
 *   cd frontend && node_modules/.bin/esbuild tests/trade-sweep2.test.ts --bundle --platform=node --format=esm --outfile=/tmp/trade-sweep2.test.mjs
 *   node /tmp/trade-sweep2.test.mjs
 */
import assert from "node:assert/strict";

import { cleanCodeInput, cleanNumberInput, latinIdText } from "../src/components/numberInput";
import { STATUS_FA, enumLabelAny, langLabelFa, noteKindLabelFa, quizBestPct, statusLabelFa } from "../src/features/trade/labels";

const results: { name: string; ok: boolean; err?: string }[] = [];
function check(name: string, fn: () => void) {
  try {
    fn();
    results.push({ name, ok: true });
  } catch (e) {
    results.push({ name, ok: false, err: e instanceof Error ? e.message : String(e) });
  }
}

/** همهٔ کلیدهای وضعیتِ بک‌اند (apps/trade models: DEAL/STAGE/DOC/Party/Shipment/Payment/LC/LcDocument/Compliance/Fair/Rfq/Customs) */
const SERVER_STATUS_KEYS = [
  "open", "on_hold", "done", "cancelled", "pending", "active", "blocked", "skipped",
  "missing", "requested", "received", "verified", "rejected", "not_needed",
  "prospect", "contacted", "negotiating", "inactive", "unscreened", "clear", "review",
  "planned", "booked", "loaded", "in_transit", "arrived", "customs", "cleared", "delivered", "paid",
  "draft", "issued", "amended", "presented", "accepted", "discrepant", "expired", "closed", "prepared",
  "todo", "approved", "not_applicable", "considering", "registered", "attending", "attended",
  "sent", "comparing", "decided", "lodged", "assessed", "released", "exited",
  "overdue", "partial", "settled", "late", "danger", "warn", "info",
];

check("مبلغِ کرایه/بیمه/تخفیف: رقمِ فارسی، هزارگان و اعشارِ فارسی لاتین می‌شود (پیش‌تر پاک می‌شد)", () => {
  assert.equal(cleanNumberInput("۱٬۲۰۰", { decimals: true }).value, "1200");
  assert.equal(cleanNumberInput("۱,۲۰۰٫۵", { decimals: true }).value, "1200.5");
  assert.equal(cleanNumberInput("١٢٣٤", { decimals: true }).value, "1234");
  assert.equal(cleanNumberInput("1 200", { decimals: true }).value, "1200");
  const bad = cleanNumberInput("12abc", { decimals: true });
  assert.equal(bad.value, "12");
  assert.equal(bad.rejected, true); // آنچه عدد نیست حذف می‌شود و گفته می‌شود، نه بی‌صدا
});

check("کدِ HS: رقم فارسی لاتین، «٫» نقطه، حرف و فاصله حذف", () => {
  assert.equal(cleanCodeInput("۸۴۲۴٫۸۲"), "8424.82");
  assert.equal(cleanCodeInput("8424 . 82"), "8424.82");
  assert.equal(cleanCodeInput("۳۹۰۱۲۰abc"), "390120");
  assert.equal(cleanCodeInput("84..24"), "84.24");
  assert.equal(cleanCodeInput("", {}), "");
  assert.equal(cleanCodeInput("1234567890123456789", { maxLength: 6 }), "123456");
});

check("شناسه‌های چپ‌به‌راست: فقط رقم لاتین می‌شود، حرف و نشانه دست‌نخورده", () => {
  assert.equal(latinIdText("TRE-۱۴۰۵-۰۰۰۱"), "TRE-1405-0001");
  assert.equal(latinIdText("۰۹۱۲ ۳۴۵ ۶۷۸۹"), "0912 345 6789");
  assert.equal(latinIdText("abc"), "abc");
});

check("هر کلیدِ وضعیتِ سرور نامِ فارسی دارد و هرگز انگلیسیِ خام نمی‌ماند", () => {
  for (const k of SERVER_STATUS_KEYS) {
    const label = statusLabelFa(k);
    assert.ok(/[؀-ۿ]/.test(label), `${k} ⇒ ${label}`);
    assert.notEqual(label, k);
  }
  assert.equal(statusLabelFa("planned"), "برنامه‌ریزی‌شده");
  assert.equal(statusLabelFa("in_transit"), "در راه");
  assert.ok(Object.keys(STATUS_FA).length >= SERVER_STATUS_KEYS.length - 3);
});

check("کلیدِ ناشناخته: فهرستِ enums سرور، وگرنه خودِ کلید (بی‌خطا)", () => {
  const enums = { shipment_statuses: [{ value: "mystery", label: "وضعیتِ تازه" }], deal_kinds: [{ value: "zzz", label: "چیزِ دیگر" }] };
  assert.equal(statusLabelFa("mystery", enums), "وضعیتِ تازه");
  assert.equal(enumLabelAny(enums, "zzz"), null); // فهرستِ غیرِ وضعیت دیده نمی‌شود
  assert.equal(statusLabelFa("zzz", enums), "zzz");
  assert.equal(statusLabelFa("anything", null), "anything");
});

check("بهترین نمرهٔ آزمون: شیءِ سرور، عدد، خالی و خراب", () => {
  assert.equal(quizBestPct({ correct: 4, total: 5, pct: 80, passed: true }), 80);
  assert.equal(quizBestPct({ correct: 3, total: 5, passed: false }), 60); // بدونِ pct از correct/total
  assert.equal(quizBestPct(75), 75);
  assert.equal(quizBestPct(null), null);
  assert.equal(quizBestPct(undefined), null);
  assert.equal(quizBestPct({ correct: 1, total: 0 }), null);
  assert.equal(quizBestPct("x"), null);
});

check("نامِ فارسیِ زبانِ سند و نوعِ یادداشتِ طرف", () => {
  assert.equal(langLabelFa("bi"), "دوزبانه");
  assert.equal(langLabelFa("fa"), "فارسی");
  assert.equal(langLabelFa("en"), "انگلیسی");
  assert.equal(langLabelFa(undefined), "");
  assert.equal(noteKindLabelFa("call"), "تماس");
  assert.equal(noteKindLabelFa("quote"), "قیمت‌دهی");
  assert.equal(noteKindLabelFa("odd"), "odd");
});

const failed = results.filter((r) => !r.ok);
for (const r of results) console.log(`${r.ok ? "PASS" : "FAIL"}  ${r.name}${r.err ? `\n      ${r.err}` : ""}`);
console.log(`\n${results.length - failed.length}/${results.length} passed`);
if (failed.length) process.exit(1);
