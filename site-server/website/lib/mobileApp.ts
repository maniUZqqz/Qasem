/**
 * «برنامهٔ گوشی» (NM Mobile): تازه‌ترین نسخه از همین سرور، برای صفحهٔ /app، فوتر و نقشهٔ سایت.
 * نمادهای اصلی: type MobileApp، getMobileApp()، megabytes()، androidName().
 * وابسته به: lib/api.ts. بک‌اند: GET /api/v1/mobile/app/latest/ (apps/mobile/app_release.py).
 */
import { ask } from "./api";
import type { Locale } from "./i18n";

/** نشانیِ همیشگیِ دانلود (خودش به فایلِ تازه‌ترین نسخه می‌فرستد). */
export const APP_DOWNLOAD = "/api/v1/mobile/app/download/";
/** نشانیِ QRِ صفحهٔ برنامه. */
export const APP_QR = "/api/v1/mobile/app/qr.svg";

/** نوع «MobileApp»: آنچه صفحه از یک نسخه نشان می‌دهد. */
export type MobileApp = {
  available: true;
  version: string;
  build: number;
  min_sdk: number;
  size: number;
  sha256: string;
  notes: string;
  published_at: string;
};

/**
 * تابع «getMobileApp»: تازه‌ترین نسخه؛ اگر هنوز نسخه‌ای نیست یا بک‌اند جواب نداد null.
 * خروجی: Promise<MobileApp | null>.
 */
export async function getMobileApp(): Promise<MobileApp | null> {
  const r = await ask<MobileApp | { available: false }>("/mobile/app/latest/", 120, "mobile-app");
  return r?.available ? r : null;
}

/** تابع «megabytes»: اندازهٔ فایل برای خواندن («۲۴ مگابایت»). */
export function megabytes(size: number, locale: Locale): string {
  const n = Math.max(1, Math.round(size / (1024 * 1024)));
  return locale === "fa" ? `${n.toLocaleString("fa-IR")} مگابایت` : `${n} MB`;
}

const ANDROID: Record<number, string> = { 21: "5", 22: "5.1", 23: "6", 24: "7", 25: "7.1", 26: "8", 27: "8.1", 28: "9", 29: "10", 30: "11", 31: "12", 32: "12", 33: "13" };

/** تابع «androidName»: شمارهٔ API اندروید به نامی که مردم می‌شناسند («۷»)؛ ناشناخته ⇒ رشتهٔ خالی. */
export function androidName(sdk: number, locale: Locale): string {
  const v = ANDROID[sdk] || "";
  return locale === "fa" ? v.replace(/\d/g, (d) => "۰۱۲۳۴۵۶۷۸۹"[Number(d)]).replace(".", "٫") : v;
}
