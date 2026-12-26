/** برچسب‌های فارسیِ گزینه‌ها و پارامترهای طراحِ خودکار (کلیدها لاتین‌اند؛ کاربر فقط فارسی می‌بیند) */

export const OPT_FA: Record<string, Record<string, string>> = {
  role: { caption: "ریز", sub: "متنِ دوم", body: "متنِ معمولی", cta: "دکمه", badge: "برچسب", title: "تیتر", price: "قیمت", hero: "تیترِ درشت", display: "تیترِ خیلی درشت" },
  align: { right: "راست", center: "وسط", left: "چپ" },
  v: { start: "بالای جا", center: "وسطِ جا", end: "پایینِ جا" },
  plate: { none: "بدونِ کادر", auto: "خودکار", solid: "کادرِ تیره", pill: "قرصی", accent: "قرصِ رنگی" },
  style: { solid: "تک‌رنگ", gradient: "شیب", studio: "استودیویی" },
  edge: { top: "از بالا", bottom: "از پایین", left: "از چپ", right: "از راست", full: "روی همه" },
  kind: { contact: "سایهٔ زیرِ محصول", drop: "سایهٔ پشتِ محصول", both: "هر دو", spotlight: "نورِ نقطه‌ای", vignette: "تیرگیِ گوشه‌ها", circle: "گرد", pill: "قرصی" },
  fit: { cover: "پر کردن", contain: "جا دادن", keep: "همان‌جا", center: "وسط", hero: "درشت و وسطِ قاب", free: "درشت، در جای خالیِ میانِ نوشته‌ها" },
  shape: { rect: "مستطیل", ellipse: "بیضی", line: "خط" },
  position: { tl: "بالا-چپ", tr: "بالا-راست", bl: "پایین-چپ", br: "پایین-راست", bottom_center: "پایین، وسط", top_center: "بالا، وسط" },
  focus: { smart: "خودکار", center: "وسط", top: "بالا", bottom: "پایین", left: "چپ", right: "راست" },
  fill: { blur: "محوِ خودِ عکس", white: "سفید", black: "سیاه", color: "رنگِ دلخواه", transparent: "شفاف" },
  scope: { auto: "خودکار", photo: "فقط عکس", all: "همهٔ لایه‌ها" },
  turn: { "0": "بی‌چرخش", "90": "۹۰° پادساعتگرد", "180": "۱۸۰°", "270": "۹۰° ساعتگرد" },
  format: { jpeg: "JPEG", png: "PNG", webp: "WebP", square: "مربع ۱:۱", portrait: "عمودی ۴:۵", story: "استوری ۹:۱۶", landscape: "افقی ۱٫۹۱:۱", wide: "افقی ۱۶:۹", store: "مربعِ فروشگاه", orig: "اندازهٔ خودِ عکس" },
};

/**
 * ثابت «COLOR_FA»: فارسیِ رنگ.
 * کلیدها: auto، text، text_dim، accent، accent_text، plate، bg_a، bg_b، white، black.
 */
export const COLOR_FA: Record<string, string> = {
  auto: "خودکار", text: "رنگِ متنِ پالت", text_dim: "متنِ کم‌رنگ", accent: "رنگِ تأکید", accent_text: "متنِ روی رنگِ تأکید", plate: "رنگِ کادر",
  bg_a: "زمینه ۱", bg_b: "زمینه ۲", white: "سفید", black: "مشکی",
};

/** پارامترهایی که همیشه دیده می‌شوند؛ بقیه پشتِ «گزینه‌های بیشتر» اند */
export const PRIMARY: Record<string, string[]> = {
  text: ["text", "role", "slot", "align", "color", "font"],
  badge: ["text", "sub", "slot", "color"],
  shape: ["slot", "color", "opacity"],
  scrim: ["edge", "strength"],
  cutout: ["scale", "anchor_y"],
  backdrop: ["style", "c0", "c1"],
  shadow: ["strength"],
  local_adjust: ["kind", "strength"],
  frame: ["format", "fit"],
  logo: ["position", "size"],
  image: ["slot", "size"],
  compare: ["before", "after"],
  grade: ["scope"],
  rotate: ["turn", "straighten"],
  crop: ["x", "y", "w", "h"],
  export: ["format", "quality"],
  ai_fill: ["prompt"],
};

/**
 * ثابت «CRITERIA_FA»: criteria فارسی.
 * کلیدها: hierarchy، legibility، contrast، margins، balance، color، typography، prompt_fit.
 */
export const CRITERIA_FA: Record<string, string> = {
  hierarchy: "سلسله‌مراتب", legibility: "خوانایی", contrast: "کنتراست", margins: "حاشیه و حاشیهٔ امن", balance: "تعادل", color: "هماهنگیِ رنگ",
  typography: "تایپوگرافیِ فارسی", prompt_fit: "هم‌خوانی با دستور",
};

/**
 * ثابت «TOOL_ICON»: آیکونِ ابزار.
 * کلیدها: frame، cutout، backdrop، shadow، grade، local_adjust، scrim، shape، text، badge و 7 مورد
 * دیگر.
 */
export const TOOL_ICON: Record<string, string> = {
  frame: "▭", cutout: "✂", backdrop: "▦", shadow: "◐", grade: "☼", local_adjust: "◉", scrim: "▤", shape: "◼", text: "T", badge: "●", logo: "★", image: "▣",
  compare: "◧", rotate: "↻", crop: "⌗", export: "⇩", ai_fill: "✦",
};

/**
 * مثال‌های دستور وقتی سرور مثالِ خودِ فروشگاه نداده: عمومی و بی قیمت/تخفیف/عددِ ساختگی (بازبینیِ ۱۴ آبان: مثالِ «کفش ورزشی با تخفیف
 * ۳۰ درصد» برای فروشگاهِ خدماتِ دیجیتال غلط بود). مثال‌های اصلی از فروشگاه می‌آید: backend photoedit/examples.py.
 */
export const EXAMPLES = [
  "عکسِ کاتالوگ با پس‌زمینهٔ تمیز",
  "پستِ «محصولِ جدید»، شیک و خوانا",
  "استوریِ معرفی، رنگی و پرانرژی",
];

/** هر رشته‌ای که عدد، قیمت یا تخفیف دارد مثالِ قابلِ‌اعتماد نیست */
const PRICEY = /[0-9۰-۹٠-٩%٪]|تومان|ریال|قیمت|تخفیف|درصد/;

/** مثال‌های سرور (اگر آمد و تمیز بود) وگرنه مثال‌های عمومی؛ هیچ‌وقت قیمت یا عدد نشان نمی‌دهد */
export function designExamples(fromServer?: string[] | null): string[] {
  const clean = (fromServer ?? []).filter((x) => typeof x === "string" && x.trim() && !PRICEY.test(x)).slice(0, 5);
  return clean.length >= 1 ? clean : EXAMPLES;
}

/** مثال‌های «اصلاحِ سریعِ نور و رنگ»: برای هر فروشگاهی درست‌اند (بی کافه، بی کالای مشخص) */
export const QUICK_EXAMPLES = [
  "گرم و روشن، مناسبِ اینستاگرام",
  "حرفه‌ای و تمیز، رنگ‌ها طبیعی",
  "سینمایی، کمی تیره و خنک",
  "رنگ‌ها زنده‌تر و جزئیات واضح‌تر",
  "نرم و ملایم مثلِ عکسِ پرتره",
  "پس‌زمینهٔ سفیدِ تمیز و سوژه وسط",
];

/**
 * ثابت «COPY_FIELDS»: رونوشتِ فیلد — آرایه با 7 عنصر.
 */
export const COPY_FIELDS: { key: string; label: string; ph: string }[] = [
  { key: "headline", label: "تیتر", ph: "مثلاً: معرفیِ محصولِ جدید" },
  { key: "subline", label: "متنِ دوم", ph: "مثلاً: یک جملهٔ کوتاهِ توضیح" },
  { key: "price", label: "قیمت", ph: "همان قیمتی که باید روی طرح بیاید" },
  { key: "old_price", label: "قیمتِ قبلی", ph: "قیمتِ پیش از تخفیف (اختیاری)" },
  { key: "discount", label: "درصدِ تخفیف", ph: "فقط عدد (اختیاری)" },
  { key: "cta", label: "متنِ دکمه", ph: "مثلاً: همین حالا بخرید" },
  { key: "badge", label: "برچسب", ph: "مثلاً: جدید" },
];

/**
 * تابع «paramText»: متنِ پارامتر.
 * ورودی: v: unknown.
 * خروجی: string.
 */
export function paramText(v: unknown): string {
  if (v === true) return "بله";
  if (v === false) return "خیر";
  if (v === null || v === undefined || v === "") return "—";
  if (typeof v === "number") return String(Math.round(v * 1000) / 1000).replace(/[0-9]/g, (d) => "۰۱۲۳۴۵۶۷۸۹"[Number(d)]);
  return String(v);
}
