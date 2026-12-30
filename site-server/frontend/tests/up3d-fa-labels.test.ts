/**
 * آزمونِ برچسب‌های فارسیِ صفحه‌های سه‌بعدی (insightup، ۱۴۰۵/۰۹/۲۹، بدونِ مرورگر): نامِ کیفیت به‌جای «standard/high»
 * و گزارشِ کار با برچسب‌های فارسی و رقمِ فارسی (format.ts: profileFa، logLineFa، logFa).
 * insightup-fix (۱۴۰۵/۱۰/۰۱): resFa (بی «p/K» ِ لاتین)، versionFa (نسخهٔ عامل) و canRunOnCpu (راهنما فقط با دکمه).
 *
 *   cd frontend && node_modules/.bin/esbuild tests/up3d-fa-labels.test.ts --bundle --platform=node --format=esm --outfile=/tmp/up3d-fa-labels.test.mjs
 *   node /tmp/up3d-fa-labels.test.mjs
 */
import assert from "node:assert/strict";

import { canRunOnCpu, httpErrorFa, logFa, logLineFa, profileFa, qcFa, resFa, versionFa } from "../src/features/tools/up3d/format";

const results: { name: string; ok: boolean; err?: string }[] = [];
/** تابعِ «test»: یک آزمونِ نام‌دار را اجرا و نتیجه را (بی توقف) ثبت می‌کند. ورودی: name، fn. */
function test(name: string, fn: () => void) {
  try {
    fn();
    results.push({ name, ok: true });
  } catch (e) {
    results.push({ name, ok: false, err: e instanceof Error ? e.message : String(e) });
  }
}

const LATIN_DIGIT = /[0-9]/;

test("نامِ کیفیت: برچسبِ سرور اول، بعد جدولِ محلی، رقم فارسی", () => {
  assert.equal(profileFa("standard"), "استاندارد (۷۲۰ پیکسل)");
  assert.equal(profileFa("high"), "بالا (۱۰۸۰ پیکسل)");
  assert.equal(profileFa("ultra"), "فوق‌العاده (۲۱۶۰ پیکسل)");
  assert.equal(profileFa("animatic"), "انیمیک");
  assert.equal(profileFa("standard", "استاندارد (720p)"), "استاندارد (۷۲۰ پیکسل)");
  assert.equal(profileFa("standard", "استاندارد (۷۲۰p)"), "استاندارد (۷۲۰ پیکسل)");
  assert.equal(profileFa("custom9"), "custom۹");
  assert.equal(profileFa(null), "—");
});

test("گزارشِ قدیمی: پروفایل، تخمین و ابعاد فارسی", () => {
  const t = logLineFa("10:22:05  درخواست: ویدئو با پروفایلِ standard (تخمین ~1033 دقیقه، فعلاً کارگرِ مناسب آنلاین نیست)");
  assert.ok(t.includes("کیفیتِ «استاندارد (۷۲۰ پیکسل)»"), t);
  assert.ok(t.includes("۱۰۳۳"), t);
  assert.ok(!/standard/.test(t), t);
  assert.ok(!LATIN_DIGIT.test(t), t);
  const f = logLineFa("10:22:06  [SCENE_BUILDING] منتظرِ کارگرِ رندر (413 فریم، 720x1280)");
  assert.equal(f, "۱۰:۲۲:۰۶  [ساختِ صحنه] منتظرِ کارگرِ رندر (۴۱۳ فریم، ۷۲۰×۱۲۸۰)");
});

test("گام‌ها، کنترلِ کیفیت و دستگاه فارسی", () => {
  assert.equal(logLineFa("مرحله: bake"), "مرحله: پختنِ حرکت");
  assert.equal(logLineFa("کنترلِ کیفیت: warn"), "کنترلِ کیفیت: هشدار");
  assert.equal(logLineFa('دستگاه: {"type": "CPU"}'), "دستگاه: پردازنده (CPU)");
  assert.equal(logLineFa("کیفیتِ «high» کارگرِ GPU می‌خواهد"), "کیفیتِ «بالا (۱۰۸۰ پیکسل)» کارگرِ GPU می‌خواهد");
  assert.equal(logLineFa("مرحله: something_new"), "مرحله: something_new", "گامِ ناشناخته همان می‌ماند");
});

test("نامِ دارایی، قالب، کارگر و صدا هم فارسی است؛ نامِ ناشناخته همان می‌ماند", () => {
  assert.equal(logLineFa("پیش‌نمایشِ سه‌بعدیِ «studio_warm» (environment) برای ویرایشگرِ صحنه"), "پیش‌نمایشِ سه‌بعدیِ «استودیوی گرم» (محیط) برای ویرایشگرِ صحنه");
  assert.equal(logLineFa("پروژه ساخته شد؛ برنامه‌ریزی با قالبِ logo_reveal"), "پروژه ساخته شد؛ برنامه‌ریزی با قالبِ «آشکارسازیِ لوگو»");
  assert.equal(logLineFa("کارگرِ server-cpu کار را گرفت"), "کارگرِ سرورِ سایت کار را گرفت");
  assert.equal(logLineFa("صدا: «سلام…» 2.1ث (openai، کش) در 0.0ث"), "صدا: «سلام…» ۲.۱ث (صدای آنلاین، از حافظه) در ۰.۰ث");
  assert.equal(logLineFa("دستگاهِ رندر: کارتِ گرافیک NVIDIA GeForce RTX 3060 (OptiX)"), "دستگاهِ رندر: کارتِ گرافیک NVIDIA GeForce RTX ۳۰۶۰");
  assert.equal(logLineFa("پیش‌نمایشِ سه‌بعدیِ «my_shelf» (product)"), "پیش‌نمایشِ سه‌بعدیِ «my_shelf» (کالا)");
});

test("خطای انگلیسیِ سرویس ⇐ جملهٔ فارسی، بی JSON ِ خام", () => {
  const raw =
    "[FAILED] سرویسِ صدا خطا داد: Error code: 402 - {'timestamp': 1765000000, 'path': '/openai/v1/audio/speech', 'status': 402, 'error': 'Payment Required', 'message': 'x'}";
  const t = logLineFa(raw);
  assert.equal(t, "[ناموفق] سرویسِ صدا خطا داد: خطای ۴۰۲: اعتبارِ حسابِ سرویس تمام شده (پرداخت لازم است)");
  const inner = logLineFa("صدای آنلاین در دسترس نیست (سرویسِ صدا خطا داد: Error code: 429 - {'status': 429})");
  assert.equal(inner, "صدای آنلاین در دسترس نیست (سرویسِ صدا خطا داد: خطای ۴۲۹: سقفِ درخواست‌های سرویس پر شده؛ کمی بعد دوباره)");
  assert.ok(httpErrorFa(503).includes("موقتاً"));
});

test("گزارشِ چندخطی: هر خط جدا، تهی ⇐ رشتهٔ تهی", () => {
  assert.equal(logFa(null), "");
  assert.equal(logFa("12:00:00  مرحله: render\n12:00:01  پیش‌نمایش آماده شد (55 KB)"), "۱۲:۰۰:۰۰  مرحله: رندر\n۱۲:۰۰:۰۱  پیش‌نمایش آماده شد (۵۵ کیلوبایت)");
});

const LATIN_RES = /[0-9۰-۹]\s?p\b|[0-9۰-۹]K\b/;

test("insightup-fix: ستونِ کیفیتِ فهرستِ کارها و آمارِ سرعتِ کارگر بی شناسهٔ انگلیسی", () => {
  // JobsPage: profileFa(j.profile, j.profile_label) — WorkersPage: profileFa(k) برای کلیدهای w.stats
  for (const k of ["animatic", "preview", "standard", "high", "ultra"]) {
    const t = profileFa(k);
    assert.ok(!/[A-Za-z]/.test(t), `${k} ⇒ ${t}`);
    assert.ok(!LATIN_RES.test(t), t);
  }
  assert.equal(profileFa("ultra", "فوق‌العاده (4K)"), "فوق‌العاده (۲۱۶۰ پیکسل)");
});

test("insightup-fix: resFa و versionFa", () => {
  assert.equal(resFa("۷۲۰p / ۱۰۸۰p / ۴K"), "۷۲۰ پیکسل / ۱۰۸۰ پیکسل / ۲۱۶۰ پیکسل");
  assert.equal(resFa("Cycles 64"), "Cycles ۶۴", "واژهٔ بی‌وضوح دست نمی‌خورد");
  assert.equal(versionFa("2.49"), "۲٫۴۹");
  assert.equal(versionFa("4.5.14 LTS"), "۴٫۵٫۱۴ LTS");
  assert.equal(versionFa(null), "؟");
  assert.equal(versionFa(""), "؟");
});

test("insightup-fix: «اجرا روی CPU» فقط وقتی کارِ منتظرِ GPU و کارگرِ آنلاین هست", () => {
  const base = { needs_gpu: true, allow_cpu: false, online: ["server-cpu"], eligible: [] as string[] };
  assert.equal(canRunOnCpu({ waiting: base }), true);
  assert.equal(canRunOnCpu({ waiting: null }), false, "بی کارِ منتظر ⇒ بی دکمه (و بی راهنما)");
  assert.equal(canRunOnCpu({}), false);
  assert.equal(canRunOnCpu({ waiting: { ...base, online: [] } }), false, "هیچ کارگری آنلاین نیست");
  assert.equal(canRunOnCpu({ waiting: { ...base, allow_cpu: true } }), false, "قبلاً اجازهٔ CPU گرفته");
  assert.equal(canRunOnCpu({ waiting: { ...base, needs_gpu: false } }), false, "کارِ سبک GPU نمی‌خواهد");
  assert.equal(canRunOnCpu({ waiting: { ...base, eligible: ["DESKTOP-GPU"] } }), false, "کارگرِ آماده دارد");
  // راهنمای داشبورد = waiting.some(canRunOnCpu): بی کارِ منتظر هیچ‌وقت نشان داده نمی‌شود
  assert.equal(([] as { waiting?: typeof base }[]).some(canRunOnCpu), false);
});

test("insightup-fix: ویرایشگرِ پروژه — نتیجهٔ کنترلِ کیفیت فارسی", () => {
  assert.deepEqual(["pass", "warn", "fail"].map(qcFa), ["قبول", "هشدار", "رد"]);
  assert.equal(qcFa("x"), "x", "ناشناخته دست نمی‌خورد");
  assert.equal(resFa("استاندارد (720p)"), "استاندارد (۷۲۰ پیکسل)", "نامِ کیفیت در فهرستِ انتخاب (label)");
});

const bad = results.filter((r) => !r.ok);
for (const r of results) console.log(`${r.ok ? "ok  " : "FAIL"} ${r.name}${r.err ? ` — ${r.err}` : ""}`);
console.log(`${results.length - bad.length}/${results.length} passed`);
if (bad.length) process.exit(1);
