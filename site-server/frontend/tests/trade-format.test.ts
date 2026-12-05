/**
 * آزمونِ توابعِ خالصِ بخشِ تجارت: قالب‌بندیِ مبلغِ رشته‌ای (بدونِ float)، تبدیلِ ریال به تومان، تقویمِ شمسی (رفت‌وبرگشت
 * در ۷۰ سال)، خواندنِ تاریخِ تایپ‌شده، تجزیهٔ متنِ درس و نگاشتِ ابزارِ درس‌ها به صفحه‌ها.
 *
 *   cd frontend && node_modules/.bin/esbuild tests/trade-format.test.ts --bundle --platform=node --format=esm --outfile=/tmp/trade-format.test.mjs
 *   node /tmp/trade-format.test.mjs
 */
import assert from "node:assert/strict";

import { addDays, daysFromToday, isoToday, jalaliLong, jalaliText, parseDateInput, toGregorian, toJalali } from "../src/features/trade/dates";
import { compactIrr, money, moneyUnit, parseLesson, pct, rialToToman, safeUrl } from "../src/features/trade/format";
import { toolLink } from "../src/features/trade/learnTools";

const results: { name: string; ok: boolean; err?: string }[] = [];
function check(name: string, fn: () => void) {
  try {
    fn();
    results.push({ name, ok: true });
  } catch (e) {
    results.push({ name, ok: false, err: e instanceof Error ? e.message : String(e) });
  }
}

check("مبلغِ رشته‌ای با جداکنندهٔ هزارگان و ارقامِ فارسی", () => {
  assert.equal(money("2500000000.0000"), "۲٬۵۰۰٬۰۰۰٬۰۰۰");
  assert.equal(money("360.0000"), "۳۶۰");
  assert.equal(money("1234.5678"), "۱٬۲۳۴٫۵۷");
  assert.equal(money("0.125"), "۰٫۱۳");
  assert.equal(money("-1500"), "-۱٬۵۰۰");
  assert.equal(money("۱٬۲۳۴"), "۱٬۲۳۴");
});

check("ریالِ ۱۸رقمی گرد نمی‌شود (BigInt)", () => {
  assert.equal(money("123456789012345678"), "۱۲۳٬۴۵۶٬۷۸۹٬۰۱۲٬۳۴۵٬۶۷۸");
  assert.equal(money("999999999999999999.99", 0), "۱٬۰۰۰٬۰۰۰٬۰۰۰٬۰۰۰٬۰۰۰٬۰۰۰");
});

check("خالی و نامعتبر «—» است و منفیِ صفر علامت نمی‌گیرد", () => {
  assert.equal(money(null), "—");
  assert.equal(money(""), "—");
  assert.equal(money("abc"), "—");
  assert.equal(money("-0.001"), "۰");
  assert.equal(moneyUnit("100", "دلار"), "۱۰۰ دلار");
  assert.equal(moneyUnit(null, "دلار"), "—");
  assert.equal(pct("12.5"), "۱۲٫۵٪");
});

check("ریال به تومان و نمایشِ خلاصه", () => {
  assert.equal(rialToToman("8520000000"), "852000000");
  assert.equal(rialToToman("15"), "2");
  assert.equal(rialToToman("x"), null);
  assert.equal(compactIrr("2500000000"), "۲٫۵ میلیارد ریال");
  assert.equal(compactIrr("750000"), "۷۵۰٬۰۰۰ ریال");
});

check("تبدیلِ میلادی به شمسی با تقویمِ رسمی", () => {
  assert.deepEqual(toJalali(2026, 12, 5), [1405, 9, 14]);
  assert.deepEqual(toJalali(2026, 3, 21), [1405, 1, 1]);
  assert.equal(jalaliText("2026-12-05"), "۱۴۰۵/۰۹/۱۴");
  assert.equal(jalaliText("2026-12-05", "latin"), "1405/09/14");
  assert.equal(jalaliLong("2026-12-05"), "۱۴ آذر ۱۴۰۵");
  assert.equal(jalaliText(""), "");
  assert.equal(jalaliText(null), "");
});

check("رفت‌وبرگشتِ میلادی ⇄ شمسی برای هر روزِ ۷۰ سال", () => {
  let n = 0;
  for (let t = Date.UTC(1990, 0, 1, 12); t <= Date.UTC(2060, 0, 1, 12); t += 86400000 * 3) {
    const d = new Date(t);
    const g: [number, number, number] = [d.getUTCFullYear(), d.getUTCMonth() + 1, d.getUTCDate()];
    const j = toJalali(...g);
    assert.deepEqual(toGregorian(...j), g, `${g} ← ${j}`);
    n++;
  }
  assert.ok(n > 8000);
});

check("روزِ ناموجودِ شمسی null می‌دهد (سالِ کبیسه و غیرکبیسه)", () => {
  assert.deepEqual(toGregorian(1403, 12, 30), [2025, 3, 20]); // ۱۴۰۳ کبیسه است
  assert.equal(toGregorian(1404, 12, 30), null); // ۱۴۰۴ کبیسه نیست
  assert.equal(toGregorian(1405, 7, 31), null);
  assert.equal(toGregorian(1405, 13, 1), null);
});

check("خواندنِ تاریخِ تایپ‌شده: شمسی یا میلادی، ارقامِ فارسی", () => {
  assert.equal(parseDateInput("۱۴۰۵/۰۹/۱۴"), "2026-12-05");
  assert.equal(parseDateInput("1405-9-14"), "2026-12-05");
  assert.equal(parseDateInput("2026-12-05"), "2026-12-05");
  assert.equal(parseDateInput("2026/12/05"), "2026-12-05");
  assert.equal(parseDateInput("۲۰۲۶/۱۲/۰۵"), "2026-12-05");
  assert.equal(parseDateInput("1405/07/31"), null);
  assert.equal(parseDateInput("2026-02-30"), null);
  assert.equal(parseDateInput("abc"), null);
  assert.equal(parseDateInput(""), null);
});

check("افزودنِ روز و فاصله تا امروز", () => {
  assert.equal(addDays("2026-12-05", 30), "2027-01-04");
  assert.equal(addDays("2026-03-01", -1), "2026-02-28");
  assert.equal(daysFromToday(isoToday()), 0);
  assert.equal(daysFromToday(addDays(isoToday(), 7)), 7);
  assert.equal(daysFromToday(null), null);
});

check("متنِ درس به بلوک تبدیل می‌شود", () => {
  const blocks = parseLesson("## تیتر\nمتنِ اول\nادامه\n\n- یک\n- دو\n\n۱. گام اول\n۲. گام دوم\n\nپایان");
  assert.deepEqual(blocks, [
    { type: "h", text: "تیتر" },
    { type: "p", text: "متنِ اول ادامه" },
    { type: "ul", items: ["یک", "دو"] },
    { type: "ol", items: ["گام اول", "گام دوم"] },
    { type: "p", text: "پایان" },
  ]);
  assert.deepEqual(parseLesson(""), []);
  assert.deepEqual(parseLesson("<script>x</script>"), [{ type: "p", text: "<script>x</script>" }]); // HTML خام فقط متن است
});

check("نگاشتِ tool_hint به صفحه و زبانه", () => {
  assert.deepEqual(toolLink("landed-cost"), { to: "calculators?tab=landed", label: "ماشین‌حسابِ بهای تمام‌شده" });
  assert.equal(toolLink("deals")?.to, "deals");
  assert.equal(toolLink("settings")?.to, "#settings");
  assert.equal(toolLink("market-intel")?.to, "market?tab=intel");
  assert.equal(toolLink("nope"), null);
  assert.equal(toolLink(null), null);
  for (const k of ["fairs", "rfqs", "customs", "costs", "market-intel", "deals", "parties", "payments", "lc", "rates", "incoterm-convert", "landed-cost", "export-price", "container", "hs-browser", "market", "products", "shipments", "commitments", "reports", "settings"]) {
    assert.ok(toolLink(k), `tool_hint ${k} باید نگاشت داشته باشد`);
  }
});

check("نشانیِ امنِ پیوند: فقط http/https", () => {
  assert.equal(safeUrl("https://example.com/a?b=1"), "https://example.com/a?b=1");
  assert.equal(safeUrl("http://x.ir"), "http://x.ir");
  assert.equal(safeUrl("javascript:alert(1)"), "");
  assert.equal(safeUrl("data:text/html,<b>x</b>"), "");
  assert.equal(safeUrl("//evil.com"), "");
  assert.equal(safeUrl("https://a b.com"), "");
  assert.equal(safeUrl(null), "");
});

const failed = results.filter((r) => !r.ok);
for (const r of results) console.log(`${r.ok ? "ok  " : "FAIL"} ${r.name}${r.err ? "\n     " + r.err : ""}`);
console.log(`\n${results.length - failed.length}/${results.length} passed`);
if (failed.length) process.exit(1);
