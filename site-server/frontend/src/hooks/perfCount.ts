/**
 * شمارندهٔ رندرِ توسعه‌ای برای سنجشِ اینکه هر بخش چند بار دوباره ساخته می‌شود.
 * نمادهای اصلی: countRender().
 * استفاده می‌شود در: features/content/video/manual/Bin.tsx،
 * features/content/video/manual/ColorPanel.tsx، features/content/video/manual/CropOverlay.tsx،
 * features/content/video/manual/Inspector.tsx و 7 فایل دیگر.
 */

/**
 * شمارندهٔ رندرِ توسعه‌ای (برای سنجشِ «چند بار این بخش در ثانیه دوباره ساخته می‌شود»).
 *
 * خاموش است مگر این‌که صفحه با `window.__nmPerf = {}` (مثلاً از آزمونِ مرورگر یا کنسول: `window.__nmPerf = {}`) شروع کرده باشد؛
 * خاموش بودن یعنی فقط یک خواندنِ ویژگی، پس هزینه‌ای برای کاربر ندارد. شمارنده‌ها در `window.__nmPerf[نام]` جمع می‌شوند.
 */
type PerfBag = Record<string, number>;

/**
 * تابع «countRender»: شمارشِ رندر.
 * ورودی: name: string، by = 1.
 * خروجی: void.
 */
export function countRender(name: string, by = 1): void {
  if (typeof window === "undefined") return;
  const bag = (window as unknown as { __nmPerf?: PerfBag }).__nmPerf;
  if (bag) bag[name] = (bag[name] ?? 0) + by;
}
