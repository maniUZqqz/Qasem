/**
 * قالب‌بندیِ مبلغ و متنِ درس برای بخشِ تجارت.
 * نمادهای اصلی: money()، moneyUnit()، compactIrr()، rialToToman()، numOrNull()، parseLesson()، pct()،
 * joinNonEmpty()، safeUrl().
 * وابسته به: components/numberInput.ts (ارقامِ فارسی).
 * استفاده می‌شود در: features/trade/ui.tsx و صفحه‌های همین پوشه؛ آزمون: tests/trade-format.test.ts.
 *
 * قاعدهٔ مهم: API مبلغ را **رشته** می‌دهد (Decimal). اینجا هرگز به `Number` تبدیل نمی‌کنیم، مگر برای
 * مقایسه یا نمودار؛ نمایش با رشته و `BigInt` است تا ریالِ ۱۸‌رقمی گرد نشود.
 */

import { toFaDigits, toLatinDigits } from "../../components/numberInput";

/** رشتهٔ عددیِ مجاز (علامت اختیاری، اعشار اختیاری). */
const NUM = /^-?\d+(\.\d+)?$/;

/** «۱٬۲۳۴٫۵» ← «1234.5»؛ هر چیزِ عدد‌نما را به رشتهٔ لاتینِ ساده برمی‌گرداند یا null. */
function plain(value: unknown): string | null {
  if (value === null || value === undefined || value === "") return null;
  const s = toLatinDigits(String(value)).replace(/[٬,\s]/g, "").replace(/٫/g, ".");
  return NUM.test(s) ? s : null;
}

/**
 * مبلغِ رشته‌ای با جداکنندهٔ هزارگان و ارقامِ فارسی: «2500000000.0000» ← «۲٬۵۰۰٬۰۰۰٬۰۰۰».
 * `max` = بیشینهٔ رقمِ اعشار (پیش‌فرض ۲)؛ اعشارِ بیشتر گردِ نیم‌به‌بالا می‌شود و صفرهای انتها حذف.
 * مقدارِ خالی/نامعتبر ⇒ «—».
 */
export function money(value: unknown, max = 2): string {
  const s = plain(value);
  if (s === null) return "—";
  const neg = s.startsWith("-");
  const body = neg ? s.slice(1) : s;
  const [int, frac = ""] = body.split(".");
  let whole = BigInt(int);
  let fracStr = frac;
  if (frac.length > max) {
    const scaled = BigInt(int + frac.slice(0, max)) + (frac.charCodeAt(max) >= 53 ? 1n : 0n); // ۵۳ = «۵»
    const text = scaled.toString().padStart(max + 1, "0");
    whole = BigInt(max ? text.slice(0, text.length - max) : text);
    fracStr = max ? text.slice(text.length - max) : "";
  }
  fracStr = fracStr.replace(/0+$/, "");
  const grouped = whole.toString().replace(/\B(?=(\d{3})+(?!\d))/g, "٬");
  const text = (neg && (whole > 0n || fracStr) ? "-" : "") + grouped + (fracStr ? `٫${fracStr}` : "");
  return toFaDigits(text);
}

/** مبلغ + واحد: «۱۰٬۰۰۰ دلار» (واحد را خودتان بدهید؛ برای ریال «ریال»). */
export function moneyUnit(value: unknown, unit: string, max = 2): string {
  const m = money(value, max);
  return m === "—" ? m : `${m} ${unit}`;
}

/** ریال ⇒ تومان با تقسیمِ دقیقِ رشته‌ای بر ۱۰ (گردِ نیم‌به‌بالا)؛ ورودیِ نامعتبر ⇒ null. */
export function rialToToman(value: unknown): string | null {
  const s = plain(value);
  if (s === null) return null;
  const [int, frac = ""] = s.replace("-", "").split(".");
  let n = BigInt(int);
  if (frac && frac.charCodeAt(0) >= 53) n += 1n;
  const q = n / 10n + (n % 10n >= 5n ? 1n : 0n);
  return (s.startsWith("-") && q > 0n ? "-" : "") + q.toString();
}

/** نمایشِ خلاصهٔ ریال: «۲٫۵ میلیارد ریال»؛ زیرِ یک میلیون ⇒ همان عدد. */
export function compactIrr(value: unknown): string {
  const s = plain(value);
  if (s === null) return "—";
  const n = Number(s);
  const abs = Math.abs(n);
  // عددِ کوتاه‌شده با دو رقمِ اعشار و ارقامِ فارسی
  const f = (x: number) => toFaDigits(String(Math.round(x * 100) / 100).replace(".", "٫"));
  if (abs >= 1e12) return `${f(n / 1e12)} هزار میلیارد ریال`;
  if (abs >= 1e9) return `${f(n / 1e9)} میلیارد ریال`;
  if (abs >= 1e6) return `${f(n / 1e6)} میلیون ریال`;
  return `${money(s, 0)} ریال`;
}

/** رشته ⇒ عددِ جاوااسکریپت برای مقایسه/نمودار؛ نامعتبر ⇒ null. هرگز برای نمایشِ مبلغ به‌کار نرود. */
export function numOrNull(value: unknown): number | null {
  const s = plain(value);
  return s === null ? null : Number(s);
}

/** درصد: «۱۲٫۵٪» (مقدارِ رشته‌ای)؛ خالی ⇒ «—». */
export function pct(value: unknown, max = 2): string {
  const m = money(value, max);
  return m === "—" ? m : `${m}٪`;
}

/**
 * نشانیِ امن برای `href`: فقط http و https پذیرفته می‌شود (نه `javascript:` و `data:`)، وگرنه رشتهٔ خالی.
 * برای هر پیوندی که کاربر یا منبعِ بیرونی نوشته است (نشانیِ ردیابی، منبعِ آمار/درس).
 */
export function safeUrl(url: unknown): string {
  const s = String(url ?? "").trim();
  return /^https?:\/\/[^\s]+$/i.test(s) ? s : "";
}

/** رشته‌های غیرخالی را با جداکننده بچسباند (برای «شماره — عنوان — طرف»). */
export function joinNonEmpty(parts: Array<string | null | undefined | false>, sep = " — "): string {
  return parts.filter((p): p is string => !!p).join(sep);
}

/** یک بلوکِ متنِ درس. */
export type LessonBlock =
  | { type: "h"; text: string }
  | { type: "p"; text: string }
  | { type: "ul"; items: string[] }
  | { type: "ol"; items: string[] };

/**
 * متنِ ساده‌ی درس را به بلوک تبدیل می‌کند: «## تیتر»، فهرستِ «- مورد»، فهرستِ شماره‌دارِ «۱. مورد» یا «1. مورد»
 * و پاراگراف (خطِ خالی = پایانِ بلوک). هیچ HTML نمی‌سازد؛ فقط ساختار برمی‌گرداند تا رندر امن بماند.
 */
export function parseLesson(body: string): LessonBlock[] {
  const out: LessonBlock[] = [];
  let para: string[] = [];
  let list: { kind: "ul" | "ol"; items: string[] } | null = null;
  // پاراگرافِ در حالِ ساخت را به خروجی می‌افزاید
  const flushPara = () => {
    if (para.length) out.push({ type: "p", text: para.join(" ") });
    para = [];
  };
  // فهرستِ در حالِ ساخت را به خروجی می‌افزاید
  const flushList = () => {
    if (list) out.push({ type: list.kind, items: list.items });
    list = null;
  };
  for (const raw of String(body ?? "").split(/\r?\n/)) {
    const line = raw.trim();
    if (!line) {
      flushPara();
      flushList();
      continue;
    }
    const h = /^#{1,4}\s+(.*)$/.exec(line);
    if (h) {
      flushPara();
      flushList();
      out.push({ type: "h", text: h[1] });
      continue;
    }
    const ul = /^[-•*]\s+(.*)$/.exec(line);
    const ol = /^([0-9۰-۹٠-٩]+)[.)]\s+(.*)$/.exec(line);
    if (ul || ol) {
      flushPara();
      const kind = ul ? "ul" : "ol";
      if (!list || list.kind !== kind) {
        flushList();
        list = { kind, items: [] };
      }
      list.items.push((ul ? ul[1] : ol![2]).trim());
      continue;
    }
    flushList();
    para.push(line);
  }
  flushPara();
  flushList();
  return out;
}
