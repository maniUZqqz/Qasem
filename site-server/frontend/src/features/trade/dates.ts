/**
 * تاریخ شمسی برای بخشِ تجارت: تبدیلِ میلادی ⇄ شمسی، نمایشِ «۱۴۰۵/۰۹/۱۴»، خواندنِ تاریخِ تایپ‌شده
 * (شمسی یا میلادی) و ابزارهای کوچکِ «چند روز مانده».
 * نمادهای اصلی: toJalali()، toGregorian()، jalaliText()، parseDateInput()، isoToday()، daysFromToday()،
 * addDays()، JALALI_MONTHS.
 * وابسته به: components/numberInput.ts (ارقام).
 * استفاده می‌شود در: features/trade/ui.tsx (DateField، JDate)، صفحه‌های همین پوشه و آزمونِ tests/trade-format.test.ts.
 *
 * روش: تبدیلِ میلادی ⇒ شمسی با `Intl` (تقویمِ persian؛ هر مرورگرِ امروزی و Node با ICU کامل) است تا با تقویمِ
 * رسمی یکی باشد؛ شمسی ⇒ میلادی را با برآوردِ حسابی و تصحیحِ ±۳ روز بر پایهٔ همان `Intl` می‌سازیم تا
 * هر دو سو هم‌خوان بمانند و به جدولِ سالِ کبیسه وابسته نباشیم.
 */

import { toFaDigits, toLatinDigits } from "../../components/numberInput";

/** نامِ ماه‌های شمسی (شمارهٔ ۱ تا ۱۲). */
export const JALALI_MONTHS = [
  "فروردین", "اردیبهشت", "خرداد", "تیر", "مرداد", "شهریور",
  "مهر", "آبان", "آذر", "دی", "بهمن", "اسفند",
];

const PARTS = new Intl.DateTimeFormat("en-u-ca-persian-nu-latn", {
  year: "numeric",
  month: "numeric",
  day: "numeric",
  timeZone: "UTC",
});

/** سال/ماه/روزِ شمسیِ یک نقطهٔ زمانی (بر پایهٔ UTC تا منطقهٔ زمانیِ مرورگر اثر نگذارد). */
function jalParts(d: Date): [number, number, number] {
  const out = { year: 0, month: 0, day: 0 };
  for (const p of PARTS.formatToParts(d)) {
    if (p.type === "year" || p.type === "month" || p.type === "day") out[p.type] = parseInt(p.value, 10);
  }
  return [out.year, out.month, out.day];
}

/**
 * تاریخِ میلادی ⇒ شمسی. ورودی: سال، ماه (۱ تا ۱۲)، روز. خروجی: [سالِ شمسی، ماه، روز].
 */
export function toJalali(gy: number, gm: number, gd: number): [number, number, number] {
  return jalParts(new Date(Date.UTC(gy, gm - 1, gd, 12)));
}

/**
 * تاریخِ شمسی ⇒ میلادی. خروجی: [سال، ماه، روز] میلادی، یا null اگر روزِ شمسی وجود نداشته باشد
 * (مثلاً ۳۱ مهر یا ۳۰ اسفندِ سالِ غیرکبیسه).
 */
export function toGregorian(jy: number, jm: number, jd: number): [number, number, number] | null {
  if (!(jy >= 1200 && jy <= 1700) || jm < 1 || jm > 12 || jd < 1 || jd > 31) return null;
  // برآورد: ۱ فروردینِ jy تقریباً ۲۱ مارسِ سالِ (jy + ۶۲۱) است؛ سپس روز‌به‌روز تصحیح می‌کنیم.
  const dayOfYear = jm <= 6 ? (jm - 1) * 31 + jd : 186 + (jm - 7) * 30 + jd;
  const base = Date.UTC(jy + 621, 2, 21, 12) + (dayOfYear - 1) * 86400000;
  for (let delta = -3; delta <= 3; delta++) {
    const d = new Date(base + delta * 86400000);
    const [y, m, day] = jalParts(d);
    if (y === jy && m === jm && day === jd) return [d.getUTCFullYear(), d.getUTCMonth() + 1, d.getUTCDate()];
  }
  return null;
}

/** «۱۴۰۵/۰۹/۱۴» از «2026-12-05» (فقط تاریخ، نه ساعت). برای مقدارِ خالی یا نامعتبر: «». */
export function jalaliText(iso: string | null | undefined, digits: "fa" | "latin" = "fa"): string {
  if (!iso) return "";
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(iso));
  if (!m) return "";
  const [jy, jm, jd] = toJalali(+m[1], +m[2], +m[3]);
  const text = `${jy}/${String(jm).padStart(2, "0")}/${String(jd).padStart(2, "0")}`;
  return digits === "fa" ? toFaDigits(text) : text;
}

/** تاریخِ شمسی با نامِ ماه: «۱۴ آذر ۱۴۰۵». */
export function jalaliLong(iso: string | null | undefined): string {
  if (!iso) return "";
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(iso));
  if (!m) return "";
  const [jy, jm, jd] = toJalali(+m[1], +m[2], +m[3]);
  return toFaDigits(`${jd} ${JALALI_MONTHS[jm - 1]} ${jy}`);
}

/** سه عددِ ISO ⇒ رشتهٔ «YYYY-MM-DD» (با اعتبارسنجیِ وجودِ روز در تقویمِ میلادی). */
function isoOf(y: number, m: number, d: number): string | null {
  const dt = new Date(Date.UTC(y, m - 1, d, 12));
  if (dt.getUTCFullYear() !== y || dt.getUTCMonth() + 1 !== m || dt.getUTCDate() !== d) return null;
  return `${String(y).padStart(4, "0")}-${String(m).padStart(2, "0")}-${String(d).padStart(2, "0")}`;
}

/**
 * خواندنِ تاریخِ تایپ‌شده. «۱۴۰۵/۰۹/۱۴» یا «1405-9-14» (سال کوچک‌تر از ۱۷۰۰ ⇒ شمسی) و «2026-12-05»
 * (میلادی) پذیرفته می‌شود؛ ارقامِ فارسی/عربی هم اشکال ندارد. خروجی: «YYYY-MM-DD» میلادی، یا null اگر نخواند.
 */
export function parseDateInput(text: string): string | null {
  const t = toLatinDigits(String(text ?? "")).trim().replace(/[.\-]/g, "/");
  const m = /^(\d{4})\/(\d{1,2})\/(\d{1,2})$/.exec(t);
  if (!m) return null;
  const y = +m[1];
  const mo = +m[2];
  const d = +m[3];
  if (y < 1700) {
    const g = toGregorian(y, mo, d);
    return g ? isoOf(g[0], g[1], g[2]) : null;
  }
  return isoOf(y, mo, d);
}

/** تاریخِ امروز به‌صورتِ «YYYY-MM-DD» (به وقتِ محلیِ مرورگر). */
export function isoToday(): string {
  const n = new Date();
  return isoOf(n.getFullYear(), n.getMonth() + 1, n.getDate()) ?? "";
}

/** `n` روز بعد (یا قبل، منفی) از یک تاریخِ ISO. */
export function addDays(iso: string, n: number): string {
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(iso);
  if (!m) return iso;
  const d = new Date(Date.UTC(+m[1], +m[2] - 1, +m[3], 12) + n * 86400000);
  return isoOf(d.getUTCFullYear(), d.getUTCMonth() + 1, d.getUTCDate()) ?? iso;
}

/** چند روز تا (مثبت) یا از (منفی) این تاریخِ ISO از امروز؛ null برای مقدارِ خالی. */
export function daysFromToday(iso: string | null | undefined): number | null {
  if (!iso) return null;
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(iso));
  const t = /^(\d{4})-(\d{2})-(\d{2})$/.exec(isoToday());
  if (!m || !t) return null;
  const a = Date.UTC(+m[1], +m[2] - 1, +m[3]);
  const b = Date.UTC(+t[1], +t[2] - 1, +t[3]);
  return Math.round((a - b) / 86400000);
}

/** «۳ روز مانده» / «۲ روز گذشته» / «امروز» برای نمایشِ کنارِ تاریخِ سررسید. */
export function relativeDays(iso: string | null | undefined): string {
  const n = daysFromToday(iso);
  if (n === null) return "";
  if (n === 0) return "امروز";
  return n > 0 ? `${toFaDigits(n)} روز مانده` : `${toFaDigits(-n)} روز گذشته`;
}
