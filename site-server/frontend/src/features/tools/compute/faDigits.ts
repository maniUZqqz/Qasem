/**
 * رقم‌های فارسی در «متنِ دیده‌شده» (۱۴۰۵/۰۹/۱۶) — همتای `backend/apps/compute/digits.py`.
 *
 * متنِ جزئیاتِ پیشرفت و آزمونِ خودکار از چند جا می‌آید (سایت، عاملِ گره، آزمون‌ها) و بعضی با رقمِ لاتین نوشته شده‌اند
 * («از 30 ساعت پیش خاموش است»، «(1225 ثانیه)»). `faDigits` فقط «تکه‌های کاملاً عددی» (عدد، اعشار، ساعت، بازهٔ ساعت) را فارسی می‌کند؛
 * نسخه (v2.39)، نشانی (IP و http://…)، نامِ مدل (qwen3:30b) و نامِ نوعِ کار (comfy.graph) همان‌طور می‌مانند. خطای خام و لاگ را به این تابع ندهید.
 * نمادهای اصلی: faDigits().
 * استفاده می‌شود در: features/tools/compute/rules/Progress.tsx، features/tools/compute/selftest/index.tsx.
 * آزمون: frontend/tests/compute-fadigits.test.ts
 */

const TOKEN = /[A-Za-z0-9_./:\@#=+%-]+/g;
const PURE_NUMBER = /^\d+(?:[.,]\d+)*%?$/;
const CLOCK = /^\d{1,2}:\d{2}(?::\d{2})?(?:-\d{1,2}:\d{2}(?::\d{2})?)?$/;
const FA = "۰۱۲۳۴۵۶۷۸۹";

/** رقم‌های لاتینِ یک رشته را فارسی می‌کند (هر نویسه). */
function toFaAll(s: string): string {
  return s.replace(/[0-9]/g, (d) => FA[Number(d)]);
}

/**
 * یک تکهٔ فنی را اگر کاملاً عددی یا ساعت است فارسی می‌کند؛ نقطه/ویرگول/خط‌تیرهٔ آغاز و پایانِ تکه («5.» در پایانِ جمله) کنار گذاشته و برگردانده می‌شود.
 * ورودی: token؛ خروجی: string.
 */
function convert(token: string): string {
  const m = /^([-+]*)([\s\S]*?)([.,:\-/]*)$/.exec(token);
  if (!m) return token;
  const [, lead, core, tail] = m;
  if (CLOCK.test(core)) return lead + toFaAll(core) + tail;
  if (PURE_NUMBER.test(core)) {
    if ((core.match(/\./g) ?? []).length > 1) return token; // شبیهِ نسخه یا IP
    return lead + toFaAll(core).replace(/\./g, "٫").replace(/,/g, "٬") + tail;
  }
  return token;
}

/**
 * رقم‌های لاتینِ «عددهای سادهٔ» یک متنِ فارسی را فارسی می‌کند.
 * ورودی: text (هر چیزی؛ فقط string تغییر می‌کند)؛ خروجی: همان نوع.
 * مثال: «از 30 ساعت پیش (1225 ثانیه) v2.39» ⇒ «از ۳۰ ساعت پیش (۱۲۲۵ ثانیه) v2.39».
 */
export function faDigits<T>(text: T): T {
  if (typeof text !== "string" || !/[0-9]/.test(text)) return text;
  return text.replace(TOKEN, (t) => convert(t)) as unknown as T;
}

export default faDigits;
