/**
 * آدرسِ سنتیِ `/favicon.ico` که مرورگرها خودشان می‌پرسند و پیش‌تر ۴۰۴ می‌داد (هر بارگذاری یک خطای کنسول).
 * اکنون با ریدایرکتِ دائمی به آیکونِ ساخته‌شدهٔ سایت (`app/icon.tsx` ← `/icon`) جواب می‌دهد؛ تصویرِ تازه‌ای ساخته نمی‌شود.
 * نمادهای اصلی: GET().
 * وابسته به: app/icon.tsx. در matcherِ middleware.ts از قبل کنار گذاشته شده (`favicon.ico`)، پس به `/fa/...` بازنویسی نمی‌شود.
 * توسط فریم‌ورک Next.js بر پایهٔ نامِ فایل/مسیر بارگذاری می‌شود (import مستقیم ندارد).
 */

/**
 * تابع «GET»: جوابِ `GET /favicon.ico`.
 * خروجی: Response با کدِ ۳۰۸ و سرآیندِ Location=/icon (نشانیِ نسبی؛ پشتِ پراکسی هم میزبانِ درست می‌ماند).
 */
export function GET() {
  return new Response(null, { status: 308, headers: { Location: "/icon", "Cache-Control": "public, max-age=86400" } });
}
