/**
 * «استعلام قیمت» در پنل (sweep3): `isInquiry` به پرچمِ `price_inquiry` ِ APIِ محصول اعتماد می‌کند و فقط وقتی نیست به قاعدهٔ قدیمی
 * (قیمتِ صفر + واژهٔ «استعلام» در یادداشت) برمی‌گردد؛ برچسبِ قیمت و موجودی هرگز «۰ تومان» / «ناموجود» نمی‌شود.
 *
 *   cd frontend && node_modules/.bin/esbuild tests/pricing-inquiry.test.ts --bundle --platform=node --format=esm --outfile=/tmp/pricing-inquiry.test.mjs
 *   node /tmp/pricing-inquiry.test.mjs
 */
import assert from "node:assert/strict";

import { INQUIRY_LABEL, isInquiry, priceLabel, stockBadge } from "../src/features/products/pricing";

const results: { name: string; ok: boolean; err?: string }[] = [];
/** یک بررسی را اجرا می‌کند و نتیجه را (بدونِ توقف) ثبت می‌کند. */
function check(name: string, fn: () => void) {
  try {
    fn();
    results.push({ name, ok: true });
  } catch (e) {
    results.push({ name, ok: false, err: e instanceof Error ? e.message : String(e) });
  }
}

check("پرچمِ سرور تصمیمِ نهایی است (حتی بدونِ یادداشت)", () => {
  assert.equal(isInquiry({ price: "0.00", price_inquiry: true }), true);
  assert.equal(isInquiry({ price: "0.00", marketing_notes: "قیمت: استعلام", price_inquiry: false }), false);
});

check("بدونِ پرچم قاعدهٔ قدیمی: قیمتِ صفر + واژهٔ «استعلام»", () => {
  assert.equal(isInquiry({ price: "0.00", marketing_notes: "قیمت منتشر نشده؛ استعلام بگیرید" }), true);
  assert.equal(isInquiry({ price: "0.00", marketing_notes: "" }), false);
  assert.equal(isInquiry({ price: "250000.00", marketing_notes: "استعلام" }), false);
});

check("برچسبِ قیمت: «استعلام قیمت» برای استعلامی، «… تومان» برای بقیه؛ هرگز «۰ تومان» برای استعلامی", () => {
  assert.equal(priceLabel({ price: "0.00", price_inquiry: true }), INQUIRY_LABEL);
  assert.notEqual(priceLabel({ price: "0.00", price_inquiry: true }), "۰ تومان");
  assert.match(priceLabel({ price: "250000.00", price_inquiry: false }), /تومان$/);
});

check("برچسبِ موجودی: محصولِ استعلامی «موجودی: استعلام» است، نه «ناموجود»", () => {
  const base = { price: "0.00", price_inquiry: true, available_quantity: 0, stock_status: "OUT_OF_STOCK" };
  assert.deepEqual(stockBadge(base), { tone: "info", text: "موجودی: استعلام" });
  assert.equal(stockBadge({ ...base, price_inquiry: false }).text, "ناموجود");
});

const failed = results.filter((r) => !r.ok);
for (const r of results) console.log(`${r.ok ? "ok  " : "FAIL"} ${r.name}${r.err ? ` — ${r.err}` : ""}`);
console.log(`${results.length - failed.length}/${results.length} passed`);
if (failed.length) process.exit(1);
