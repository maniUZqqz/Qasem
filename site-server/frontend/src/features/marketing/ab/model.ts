/**
 * منطقِ خالصِ صفحهٔ «آزمایش A/B» (بدونِ React و بدونِ شبکه): نوع‌ها، پیش‌نویسِ فرم، تبدیلِ فرم به بدنهٔ API، اعتبارسنجیِ سمتِ کاربر،
 * و متن‌های فارسیِ نتیجه (درصد، بهبود، رنگِ جملهٔ «هنوز کافی نیست / برنده»).
 * نمادهای اصلی: type Experiment، type Report، type Draft، emptyDraft()، draftFromExperiment()، draftToPayload()، draftError()، pct()،
 * upliftText()، verdictTone()، STATUS_LABEL، STATUS_TONE.
 * وابسته به: —. استفاده می‌شود در: features/marketing/ab/AbTestsPage.tsx، features/marketing/ab/api.ts، frontend/tests/ab-model.test.ts.
 */

/** تغییری که ردیاب روی المانِ آزمایش اعمال می‌کند (همان کلیدهای مجازِ `nm_insight.experiments.CHANGE_KEYS`؛ HTML خام وجود ندارد). */
export type Changes = {
  text?: string;
  css?: string;
  add_class?: string;
  remove_class?: string;
  hide?: boolean;
  attrs?: Record<string, string>;
  redirect?: string;
};

/** یک نسخه (A، B …) آنگونه که سرور برمی‌گرداند. */
export type Variant = { key: string; name: string; weight: number; is_control: boolean; changes: Changes };

/** وضعیتِ آزمایش: پیش‌نویس، در حال اجرا، متوقف. */
export type Status = "draft" | "running" | "stopped";

/** یک آزمایش آنگونه که سرور برمی‌گرداند (`nm_insight.experiments.describe`). */
export type Experiment = {
  id: number;
  key: string;
  name: string;
  description: string;
  status: Status;
  goal_event_type: string;
  goal_event_name: string;
  goal_path: string;
  page_path: string;
  element: string;
  started_at: string | null;
  stopped_at: string | null;
  created_at: string | null;
  variants: Variant[];
};

/** یک ردیفِ نتیجه (یک نسخه). `uplift` نسبتِ بهبود به نسخهٔ پایه است (۰٫۲ = ۲۰٪ بهتر)، برای نسخهٔ پایه یا نرخِ پایهٔ صفر null. */
export type Row = {
  key: string;
  name: string;
  visitors: number;
  conversions: number;
  rate: number;
  uplift: number | null;
  p_value: number;
  significant: boolean;
  is_control: boolean;
  verdict: string;
};

/** وضعیتِ جملهٔ نتیجه: empty، not_enough، winner، control_better، no_difference. */
export type VerdictState = "empty" | "not_enough" | "winner" | "control_better" | "no_difference";

/** جملهٔ فارسیِ نتیجه («هنوز کافی نیست …» / «برنده: …») همراهِ وضعیتش. */
export type Verdict = { state: VerdictState; winner: string | null; text: string };

/** پاسخِ `GET …/report/`. */
export type Report = { experiment: Experiment; rows: Row[]; verdict: Verdict; visitors: number; conversions: number };

/** گزینه‌های فرم از `GET …/meta/`. */
export type Meta = {
  goal_events: { key: string; label: string }[];
  sites: { key: string; name: string; page_path: string }[];
  min_per_arm: number;
  change_keys: string[];
  max_variants: number;
};

/** پیش‌نویسِ یک نسخه در فرم (همهٔ مقدارها رشته‌اند تا ورودی‌ها کنترل‌شده بمانند). */
export type DraftVariant = { key: string; name: string; weight: string; is_control: boolean; text: string; css: string; href: string; hide: boolean };

/** پیش‌نویسِ کلِ فرمِ ساخت/ویرایش. */
export type Draft = {
  name: string;
  description: string;
  page_path: string;
  element: string;
  goal_event_type: string;
  goal_event_name: string;
  goal_path: string;
  variants: DraftVariant[];
};

/** برچسبِ فارسیِ وضعیت. */
export const STATUS_LABEL: Record<Status, string> = { draft: "پیش‌نویس", running: "در حال اجرا", stopped: "متوقف" };
/** رنگِ نشانِ وضعیت (Badge). */
export const STATUS_TONE: Record<Status, "neutral" | "ok" | "warn"> = { draft: "neutral", running: "ok", stopped: "warn" };

/** رقم‌های فارسیِ ۰ تا ۹ به ترتیب (برای `faNum`). */
const FA_DIGITS = "۰۱۲۳۴۵۶۷۸۹";

/** رقم‌های لاتین را فارسی می‌کند («۱۲» ← "12"). */
export function faNum(v: number | string): string {
  return String(v).replace(/[0-9]/g, (d) => FA_DIGITS[Number(d)]);
}

/** درصدِ فارسی با یک رقمِ اعشار («۱۲٫۵٪»)؛ مقدارِ نامعلوم «—». ورودی نسبت است (۰٫۱۲۵ ⇐ ۱۲٫۵٪). */
export function pct(ratio: number | null | undefined, digits = 1): string {
  if (ratio === null || ratio === undefined || !Number.isFinite(ratio)) return "—";
  const v = (ratio * 100).toFixed(digits).replace(/\.0+$/, "");
  return faNum(v).replace(".", "٫") + "٪";
}

/** متنِ «بهبود نسبت به نسخهٔ پایه»: «+۲۰٪»، «−۱۵٪»، برای نسخهٔ پایه «نسخهٔ پایه»، برای نامعلوم «—». */
export function upliftText(uplift: number | null | undefined, isControl: boolean): string {
  if (isControl) return "نسخهٔ پایه";
  if (uplift === null || uplift === undefined || !Number.isFinite(uplift)) return "—";
  const v = Math.round(Math.abs(uplift) * 100);
  return (uplift >= 0 ? "+" : "−") + faNum(v) + "٪";
}

/** رنگِ جملهٔ نتیجه: برنده ⇐ سبز، هنوز کافی نیست/بدونِ تفاوت ⇐ آبی، نسخهٔ پایه بهتر است ⇐ زرد. */
export function verdictTone(state: VerdictState): "ok" | "info" | "warn" {
  if (state === "winner") return "ok";
  if (state === "control_better") return "warn";
  return "info";
}

/**
 * برچسبِ فارسیِ رویدادِ هدف («خرید» به‌جای «purchase»): از گزینه‌های `meta.goal_events` که فرم هم با همان‌ها ساخته می‌شود.
 * ورودی: فهرستِ گزینه‌ها (می‌تواند هنوز نرسیده باشد) و کلیدِ هدف. خروجی: برچسب؛ اگر کلید در فهرست نبود خودِ کلید.
 */
export function goalLabel(goals: { key: string; label: string }[] | null | undefined, key: string): string {
  return goals?.find((g) => g.key === key)?.label ?? key;
}

/** حرفِ لاتینِ نسخهٔ n‌ام: ۰ ⇐ A، ۱ ⇐ B … */
export function letter(n: number): string {
  return String.fromCharCode(65 + Math.max(0, Math.min(25, n)));
}

/** یک نسخهٔ خالیِ فرم با کلیدِ حرفِ n‌ام. */
export function emptyVariant(n: number, control = false): DraftVariant {
  return { key: letter(n), name: control ? "نسخهٔ اصلی" : "", weight: "50", is_control: control, text: "", css: "", href: "", hide: false };
}

/** پیش‌نویسِ پیش‌فرضِ آزمایشِ تازه: دو نسخه (A پایه، B)، هدفِ «خرید». */
export function emptyDraft(): Draft {
  return {
    name: "", description: "", page_path: "", element: "", goal_event_type: "purchase", goal_event_name: "", goal_path: "",
    variants: [emptyVariant(0, true), emptyVariant(1)],
  };
}

/** پیش‌نویسِ فرم را از یک آزمایشِ موجود می‌سازد (برای ویرایش). */
export function draftFromExperiment(e: Experiment): Draft {
  return {
    name: e.name, description: e.description, page_path: e.page_path, element: e.element, goal_event_type: e.goal_event_type,
    goal_event_name: e.goal_event_name, goal_path: e.goal_path,
    variants: e.variants.map((v) => ({
      key: v.key, name: v.name, weight: String(v.weight), is_control: v.is_control,
      text: v.changes.text ?? "", css: v.changes.css ?? "", href: v.changes.attrs?.href ?? "", hide: !!v.changes.hide,
    })),
  };
}

/** بدنهٔ API را از پیش‌نویس می‌سازد: فقط فیلدهای پُر در `changes` می‌روند؛ وزن عدد می‌شود. */
export function draftToPayload(d: Draft) {
  return {
    name: d.name.trim(), description: d.description.trim(), page_path: d.page_path.trim(), element: d.element.trim(),
    goal_event_type: d.goal_event_type, goal_event_name: d.goal_event_name.trim(), goal_path: d.goal_path.trim(),
    variants: d.variants.map((v) => {
      const changes: Changes = {};
      if (v.text.trim()) changes.text = v.text.trim();
      if (v.css.trim()) changes.css = v.css.trim();
      if (v.href.trim()) changes.attrs = { href: v.href.trim() };
      if (v.hide) changes.hide = true;
      return { key: v.key.trim(), name: v.name.trim(), weight: Number.parseInt(v.weight, 10), is_control: v.is_control, changes };
    }),
  };
}

/** اعتبارسنجیِ سمتِ کاربر پیش از فرستادن؛ پیامِ فارسی یا null (سرور دوباره می‌سنجد). */
export function draftError(d: Draft): string | null {
  if (!d.name.trim()) return "نامِ آزمایش را بنویسید.";
  if (d.page_path.trim() && !d.page_path.trim().startsWith("/")) return "مسیرِ صفحه باید با «/» شروع شود (مثلاً /pricing).";
  if (d.variants.length < 2) return "حداقل دو نسخه لازم است.";
  const keys = d.variants.map((v) => v.key.trim());
  if (keys.some((k) => !/^[A-Za-z0-9_-]{1,20}$/.test(k))) return "کلیدِ نسخه فقط حرف و عددِ لاتین باشد (مثلاً A و B).";
  if (new Set(keys).size !== keys.length) return "کلیدِ نسخه‌ها نباید تکراری باشد.";
  const weights = d.variants.map((v) => Number.parseInt(v.weight, 10));
  if (weights.some((w) => !Number.isFinite(w) || w < 0 || w > 1000)) return "وزنِ هر نسخه عددی بین ۰ و ۱۰۰۰ باشد.";
  if (weights.reduce((a, b) => a + b, 0) <= 0) return "مجموعِ وزنِ نسخه‌ها باید بیشتر از صفر باشد.";
  if (d.variants.filter((v) => v.is_control).length !== 1) return "دقیقاً یک نسخه باید «نسخهٔ پایه» باشد.";
  const hasChange = d.variants.some((v) => !v.is_control && (v.text.trim() || v.css.trim() || v.href.trim() || v.hide));
  if (d.element.trim() && !hasChange) return "برای المانِ انتخاب‌شده هیچ نسخه‌ای تغییری ندارد؛ متن، سبک یا پیوندِ نسخهٔ B را بنویسید.";
  return null;
}

/** سهمِ ترافیکِ هر نسخه به درصد («۵۰٪»)، از روی وزن‌ها. */
export function shareText(weight: number, all: { weight: number }[]): string {
  const total = all.reduce((a, b) => a + Math.max(0, b.weight), 0);
  return total > 0 ? pct(Math.max(0, weight) / total, 0) : "—";
}
