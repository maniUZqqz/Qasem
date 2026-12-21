/**
 * قالب‌بندیِ بی‌وابستگی (ارقامِ فارسی و مدتِ زمان): بدونِ هیچ importی از UI/axios تا آزمون‌های node (tests/up3d-queue.test.ts)
 * بتوانند بی‌مرورگر بارش کنند. api.ts همین‌ها را دوباره صادر می‌کند.
 * insightup: profileFa (نامِ فارسیِ کیفیت) و logFa/logLineFa (گزارشِ کارِ فارسی با رقمِ فارسی، فقط برای نمایش).
 */

/** ۱۲۳ ⇒ «۱۲۳» (همان fa ِ components/ui) */
export function faDigits(value: number | string): string {
  return String(value).replace(/[0-9]/g, (d) => "۰۱۲۳۴۵۶۷۸۹"[Number(d)]);
}

/** ثانیه ⇐ «۳ دقیقه و ۱۰ ثانیه» */
export function dur(sec: number | null | undefined): string {
  if (sec == null || Number.isNaN(sec)) return "—";
  const s0 = Math.max(0, Math.round(sec));
  const h = Math.floor(s0 / 3600);
  const m = Math.floor((s0 % 3600) / 60);
  const s = s0 % 60;
  if (h) return `${faDigits(h)} ساعت و ${faDigits(m)} دقیقه`;
  if (m) return `${faDigits(m)} دقیقه${s && m < 10 ? ` و ${faDigits(s)} ثانیه` : ""}`;
  return `${faDigits(s)} ثانیه`;
}

/**
 * insightup (۱۴۰۵/۰۹/۲۹): نامِ فارسیِ کیفیت‌های رندر (همان نام‌های رجیستری/services.profile_title)؛ پشتوانهٔ وقتی سرور
 * profile_label نفرستاده (نسخهٔ قدیمیِ API یا پاسخِ کش‌شده).
 */
export const PROFILE_FA: Record<string, string> = {
  animatic: "انیمیک",
  preview: "پیش‌نمایش",
  standard: "استاندارد (۷۲۰p)",
  high: "بالا (۱۰۸۰p)",
  ultra: "فوق‌العاده (۴K)",
};

/**
 * نامِ فارسیِ یک کیفیت برای پنل: اول برچسبِ سرور (profile_label)، بعد PROFILE_FA، وگرنه همان شناسه؛ رقم‌ها همیشه فارسی.
 * ورودی: id (شناسهٔ پروفایل مثل «standard»)، label (اختیاری، از API)؛ خروجی: string. بی اثرِ جانبی.
 */
export function profileFa(id: string | null | undefined, label?: string | null): string {
  if (label) return faDigits(label);
  if (!id) return "—";
  return PROFILE_FA[id] ?? faDigits(id);
}

/** نامِ فارسیِ وضعیت‌های کار (همان STATES ِ backend/apps/up3d/models.py) برای برچسبِ «[SCENE_BUILDING]» در گزارش. */
const STATE_TAG_FA: Record<string, string> = {
  PENDING: "در صف",
  PLANNING: "برنامه‌ریزی",
  PLANNED: "برنامه آماده",
  SCENE_BUILDING: "ساختِ صحنه",
  RENDERING: "رندر",
  QUALITY_CHECK: "کنترلِ کیفیت",
  ASSEMBLING: "مونتاژ",
  COMPLETED: "تمام شد",
  FAILED: "ناموفق",
  CANCELLED: "لغو شد",
};

/** نامِ فارسیِ گام‌های موتور که کارگر با «مرحله: build» گزارش می‌دهد (up3d-engine/up3d/worker.py). */
const STEP_FA: Record<string, string> = {
  build: "ساختِ صحنه",
  animate: "انیمیشن",
  bake: "پختنِ حرکت",
  render: "رندر",
  export: "خروجی",
  encode: "ساختِ ویدئو",
  qc: "کنترلِ کیفیت",
};

/** نتیجهٔ کنترلِ کیفیت (pass/warn/fail) ⇐ فارسی. */
const QC_FA: Record<string, string> = { pass: "قبول", warn: "هشدار", fail: "رد" };

/**
 * کدِ خطای HTTP ِ سرویس‌های بیرونی ⇐ جملهٔ کوتاهِ فارسی (برای خطِ «Error code: 402 - {…}» ِ کتابخانهٔ openai).
 * ورودی: code (عدد)؛ خروجی: string.
 */
export function httpErrorFa(code: number): string {
  if (code === 401 || code === 403) return "کلیدِ دسترسیِ سرویس پذیرفته نشد";
  if (code === 402) return "اعتبارِ حسابِ سرویس تمام شده (پرداخت لازم است)";
  if (code === 404) return "نشانیِ سرویس پیدا نشد";
  if (code === 408 || code === 504) return "سرویس دیر جواب داد";
  if (code === 429) return "سقفِ درخواست‌های سرویس پر شده؛ کمی بعد دوباره";
  if (code >= 500) return "سرویس موقتاً در دسترس نیست";
  return "سرویس درخواست را نپذیرفت";
}

/**
 * یک خطِ گزارشِ کار (یا پیامِ کار) ⇐ متنِ فارسی برای نمایش: برچسب‌های وضعیت، نامِ گام‌ها، نامِ کیفیت، نتیجهٔ کنترلِ کیفیت،
 * دستگاهِ JSON و خطای انگلیسیِ سرویس فارسی می‌شوند و همهٔ رقم‌ها فارسی؛ متنِ ذخیره‌شده دست نمی‌خورد (فقط نمایش).
 * ورودی: line (string)؛ خروجی: string. بی اثرِ جانبی.
 */
export function logLineFa(line: string): string {
  let s = line;
  // خطای کتابخانهٔ openai: «Error code: 402 - {'timestamp': …, 'error': 'Payment Required', …}» ⇐ «خطای ۴۰۲: …»
  s = s.replace(/Error code:\s*(\d{3})\s*-\s*\{.*?\}(?=\)|$)|Error code:\s*(\d{3})\s*-\s*\{.*$/g, (_m, a, b) => {
    const code = Number(a || b);
    return `خطای ${code}: ${httpErrorFa(code)}`;
  });
  s = s.replace(/\[([A-Z_]{4,})\]/g, (m, t) => (STATE_TAG_FA[t] ? `[${STATE_TAG_FA[t]}]` : m));
  s = s.replace(/مرحله:\s*([a-z_]+)/g, (m, t) => (STEP_FA[t] ? `مرحله: ${STEP_FA[t]}` : m));
  s = s.replace(/کنترلِ کیفیت:\s*(pass|warn|fail)\b/g, (_m, t) => `کنترلِ کیفیت: ${QC_FA[t]}`);
  s = s.replace(/پروفایلِ\s+([a-z_]+)/g, (m, t) => (PROFILE_FA[t] ? `کیفیتِ «${PROFILE_FA[t]}»` : m));
  s = s.replace(/«(animatic|preview|standard|high|ultra)»/g, (_m, t) => `«${PROFILE_FA[t]}»`);
  s = s.replace(/دستگاه:\s*\{\s*"type"\s*:\s*"(CPU|GPU)"[^}]*\}/g, (_m, t) => `دستگاه: ${t === "CPU" ? "پردازنده (CPU)" : "کارتِ گرافیک (GPU)"}`);
  s = s.replace(/(\d+)x(\d+)/g, "$1×$2");
  s = s.replace(/(\d)\s?KB\b/g, "$1 کیلوبایت");
  return faDigits(s);
}

/** کلِ گزارشِ چندخطیِ کار ⇐ هر خط با logLineFa. ورودی: text؛ خروجی: string. */
export function logFa(text: string | null | undefined): string {
  if (!text) return "";
  return text.split("\n").map(logLineFa).join("\n");
}
