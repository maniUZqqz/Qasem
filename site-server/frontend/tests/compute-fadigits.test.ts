/**
 * آزمونِ `faDigits` (رقم‌های فارسی در متنِ دیده‌شده): عددهای ساده فارسی می‌شوند؛ نسخه، نشانی، نامِ مدل و کد نه. همتای tests_digits.py در بک‌اند.
 *
 *   cd frontend && node_modules/.bin/esbuild tests/compute-fadigits.test.ts --bundle --platform=node --format=cjs --outfile=/tmp/compute-fadigits.test.cjs
 *   node /tmp/compute-fadigits.test.cjs
 */
import assert from "node:assert/strict";

import { faDigits } from "../src/features/tools/compute/faDigits";

let checks = 0;
const eq = (a: unknown, b: unknown, msg: string) => {
  assert.equal(a, b, msg);
  checks += 1;
};

eq(faDigits("از 30 ساعت پیش خاموش است (1225 ثانیه)."), "از ۳۰ ساعت پیش خاموش است (۱۲۲۵ ثانیه).", "عدد و نقطهٔ پایانِ جمله");
eq(faDigits("رفت‌وبرگشتِ کار 9.9 ثانیه"), "رفت‌وبرگشتِ کار ۹٫۹ ثانیه", "اعشار با ممیزِ فارسی");
eq(faDigits("بازه 02:00-07:00 و ساعت 23:30"), "بازه ۰۲:۰۰-۰۷:۰۰ و ساعت ۲۳:۳۰", "ساعت و بازهٔ ساعت");
const keep = "عامل v2.39 روی 192.168.8.159 و http://87.107.160.17:8040 با qwen3:30b کارِ comfy.graph را x86 اجرا کرد";
eq(faDigits(keep), keep, "نسخه، IP، نشانی، مدل و نوعِ کار دست‌نخورده");
eq(faDigits("نسخه 2.10.1"), "نسخه 2.10.1", "نسخهٔ سه‌بخشی");
eq(faDigits(null), null, "null");
eq(faDigits(12), 12, "غیرِ رشته");
eq(faDigits("بدونِ رقم"), "بدونِ رقم", "بی‌رقم");
console.log(`compute-fadigits: همهٔ ${checks} بررسی درست`);
