/**
 * نامِ فارسیِ وضعیت‌ها و برچسب‌های کوچکِ بخشِ تجارت (بدونِ React؛ با esbuild آزمون می‌شود).
 * نمادهای اصلی: STATUS_FA، statusLabelFa()، enumLabelAny()، langLabelFa()، noteKindLabelFa().
 * وابسته به: هیچ (فقط نوعِ `Option`).
 * استفاده می‌شود در: features/trade/ui.tsx (StatusBadge) و صفحه‌هایی که کلیدِ سرور را به متنِ فارسی برمی‌گردانند؛ آزمون: tests/trade-sweep2.test.ts.
 *
 * چرا: `StatusBadge` اگر برچسب نمی‌گرفت خودِ کلیدِ سرور («planned»، «in_transit») را به کاربر نشان می‌داد؛ خانهٔ پنل و گزارشِ «محموله‌ها» همین را
 * نشان می‌دادند (بازبینیِ trade2). حالا هر وضعیتی که برچسب نداشته باشد از این جدول (یا فهرستِ enums سرور) نامِ فارسی می‌گیرد.
 */

/** یک گزینهٔ فهرستِ enums سرور. */
type Opt = { value: string | number; label: string };

/** نامِ فارسیِ همهٔ کلیدهای وضعیتِ بخشِ تجارت (پرونده، مرحله، سند، محموله، پرداخت، اعتبار، گمرک، استعلام، نمایشگاه، طرف و سطحِ هشدار). */
export const STATUS_FA: Record<string, string> = {
  open: "باز", on_hold: "متوقف", done: "انجام‌شد", cancelled: "لغو شد", pending: "در انتظار", active: "جاری", blocked: "مسدود", skipped: "ردشده",
  missing: "ندارم", requested: "درخواست شد", received: "دریافت شد", verified: "تأیید شد", rejected: "ردشد", not_needed: "لازم نیست",
  prospect: "سرنخ", contacted: "تماس گرفته شد", negotiating: "در مذاکره", inactive: "غیرفعال",
  unscreened: "غربالگری نشده", clear: "مشکلی دیده نشد", review: "نیازمندِ بررسی",
  planned: "برنامه‌ریزی‌شده", booked: "رزرو شد", loaded: "بارگیری شد", in_transit: "در راه", arrived: "رسید به مقصد", customs: "در گمرک", cleared: "ترخیص شد", delivered: "تحویل شد",
  paid: "پرداخت شد", overdue: "عقب‌افتاده", late: "عقب‌افتاده", partial: "تسویهٔ بخشی", settled: "تسویه شد",
  draft: "پیش‌نویس", issued: "گشایش شد", amended: "اصلاح شد", presented: "اسناد ارائه شد", accepted: "پذیرفته شد", discrepant: "مغایرت دارد", expired: "منقضی شد", closed: "بسته شد", prepared: "آماده شد",
  lodged: "ثبت‌شده در گمرک", assessed: "ارزیابی شد", released: "ترخیص شد", exited: "از مرز خارج شد",
  sent: "فرستاده شد", comparing: "در حالِ مقایسه", decided: "تصمیم گرفته شد",
  considering: "در نظر داریم", registered: "ثبت‌نام شد", attending: "شرکت می‌کنیم", attended: "شرکت کردیم",
  todo: "انجام نشده", approved: "تأیید شد", not_applicable: "مشمول نیست",
  danger: "فوری", warn: "مهم", info: "توجه",
};

/**
 * تابع «enumLabelAny»: نامِ فارسیِ یک مقدار را در همهٔ فهرست‌های وضعیتِ enums (کلیدهای «…statuses» و «screening») می‌جوید.
 * ورودی: enums (از `/trade/ref/enums/`)، value. خروجی: برچسب یا null.
 */
export function enumLabelAny(enums: Record<string, Opt[]> | null | undefined, value: string): string | null {
  if (!enums) return null;
  for (const [name, list] of Object.entries(enums)) {
    if (!(name.endsWith("statuses") || name === "screening") || !Array.isArray(list)) continue;
    const hit = list.find((o) => String(o.value) === value);
    if (hit && /[؀-ۿ]/.test(hit.label)) return hit.label;
  }
  return null;
}

/**
 * تابع «statusLabelFa»: نامِ فارسیِ یک وضعیت. اول جدولِ ثابت، بعد فهرست‌های سرور، و اگر هیچ‌کدام نبود خودِ مقدار.
 * ورودی: value (کلیدِ سرور)، enums اختیاری. خروجی: متنِ فارسی (یا همان value برای کلیدِ ناشناخته).
 */
export function statusLabelFa(value: string, enums?: Record<string, Opt[]> | null): string {
  return STATUS_FA[value] ?? enumLabelAny(enums, value) ?? value;
}

/** نامِ فارسیِ زبانِ سند: fa ⇒ «فارسی»، en ⇒ «انگلیسی»، bi ⇒ «دوزبانه». */
export function langLabelFa(lang: string | null | undefined): string {
  return ({ fa: "فارسی", en: "انگلیسی", bi: "دوزبانه" } as Record<string, string>)[lang ?? ""] ?? String(lang ?? "");
}

/** نامِ فارسیِ نوعِ یادداشتِ ارتباط با طرف (تماس، جلسه، ایمیل …)؛ کلیدِ ناشناخته همان‌طور برمی‌گردد. */
export function noteKindLabelFa(kind: string | null | undefined): string {
  const map: Record<string, string> = { call: "تماس", email: "ایمیل/پیام", meeting: "جلسه/نمایشگاه", sample: "نمونه/کاتالوگ", quote: "قیمت‌دهی", other: "سایر" };
  return map[kind ?? ""] ?? String(kind ?? "");
}

/**
 * تابع «quizBestPct»: درصدِ بهترین نمرهٔ آزمونِ یک فصل از پاسخِ `learn/course/`.
 * سرور شیء `{correct,total,pct,passed}` می‌دهد (نه عدد)؛ عددِ ساده (نسخه‌های قدیمی) هم پذیرفته می‌شود.
 * ورودی: مقدارِ `quiz_best`. خروجی: درصد (۰ تا ۱۰۰) یا null وقتی آزمونی داده نشده/خوانا نیست.
 */
export function quizBestPct(best: unknown): number | null {
  if (best === null || best === undefined) return null;
  if (typeof best === "number") return Number.isFinite(best) ? best : null;
  if (typeof best === "object") {
    const o = best as Record<string, unknown>;
    const pct = Number(o.pct);
    if (o.pct !== undefined && o.pct !== null && Number.isFinite(pct)) return pct;
    const correct = Number(o.correct);
    const total = Number(o.total);
    if (Number.isFinite(correct) && Number.isFinite(total) && total > 0) return Math.round((correct * 100) / total);
  }
  return null;
}
