/**
 * منطقِ خالصِ «برنامهٔ زمانیِ پردازش» (بدونِ React و DOM؛ آزمون‌پذیر): نوع‌های پاسخِ API، ساختنِ فرم از قاعده، اعتبارسنجیِ فرم،
 * بدنهٔ درخواست و برچسب‌های فارسیِ وضعیت.
 * نمادهای اصلی: CategoryKey، CategoryReport، ScheduleReport، RuleForm، formFromCategory، formError، ruleBody،
 * sameForm، stateTone، stateText، sourceText، canReset، nextLabel، needsNight، toTehranInput.
 * وابسته به: features/tools/compute/schedule.ts (ساعت و وقتِ تهران)، features/tools/compute/queue/model.ts (toFa).
 * استفاده می‌شود در: features/tools/compute/rules/index.tsx، RuleCard.tsx.
 * آزمون: frontend/tests/compute-rules.test.ts
 *
 * همهٔ ساعت‌ها به وقتِ تهران‌اند (UTC+3:30 ثابت)؛ مرورگر هر منطقه‌ای داشته باشد فرقی نمی‌کند. «تاریخ و ساعتِ مشخص» به‌شکلِ
 * «۲۰۲۶-۱۲-۰۶T۰۲:۳۰» (بدونِ منطقه) فرستاده می‌شود و سرور آن را ساعتِ دیواریِ تهران می‌خواند.
 */
import { TEHRAN_OFFSET_MS, clockLabel, normalizeClock } from "../schedule";
import { toFa } from "../queue/model";

/** کلیدِ دستهٔ کار (همان rules.CATEGORIES در سرور) */
export type CategoryKey = "download" | "render" | "ai_text" | "voice" | "video";
/** حالتِ قاعده (همان rules.MODES در سرور) */
export type ModeKey = "now" | "tonight" | "tomorrow_night" | "at" | "nightly" | "idle" | "manual";
/** وضعیتِ الانِ یک قاعده: باز | منتظرِ زمان | فقط وقتی بیکار | فقط دستی */
export type DecisionState = "open" | "waiting" | "idle" | "manual";

/** تصمیمِ الانِ یک قاعده («چه می‌شود و کِی») */
export type Decision = {
  state: DecisionState;
  open: boolean;
  mode: string;
  text: string;
  opens_at: string | null;
  closes_at: string | null;
  window: string;
  needs_idle: boolean;
  manual: boolean;
  expired: boolean;
};

/** خودِ قاعده، همان‌طور که سرور برمی‌گرداند */
export type RuleJson = {
  mode: ModeKey;
  night_start: string;
  night_end: string;
  run_at: string | null;
  starts_at: string | null;
  ends_at: string | null;
  after: string;
  /** store = بازنویسیِ همین فروشگاه، default = پیش‌فرضِ همه، legacy = تنظیمِ قدیمیِ دانلود، builtin = پیش‌فرضِ داخلی */
  source: "store" | "default" | "legacy" | "builtin";
  store_id: number | null;
  updated_by: string;
  updated_at: string | null;
};

/** یک دستهٔ کار با قاعده، تصمیمِ الان و شمارِ کارها */
export type CategoryReport = {
  key: CategoryKey;
  label: string;
  hint: string;
  kinds: string[];
  modes: ModeKey[];
  default_night: [string, string];
  rule: RuleJson;
  decision: Decision;
  queued: number;
  held: number;
  running: number;
};

/** پاسخِ GET /compute/schedule/ */
export type ScheduleReport = {
  scope: { store_id: number | null; store_name?: string | null };
  now: string;
  now_text: string;
  categories: CategoryReport[];
  upcoming: { category: CategoryKey; label: string; opens_at: string; text: string }[];
  modes: { key: ModeKey; label: string; help: string }[];
  after_labels: Record<string, string>;
  nodes: { id: number; name: string; online: boolean; agent: string | null; last_seen: string | null }[];
  stores?: { id: number; name: string; overrides: number }[];
};

/** فرمِ ویرایشِ یک قاعده (همه رشته؛ `run_at` به‌شکلِ ورودیِ datetime-local به وقتِ تهران) */
export type RuleForm = { mode: ModeKey; night_start: string; night_end: string; run_at: string; after: string };

/** حالت‌هایی که «شب» (ساعتِ شروع و پایان) دارند */
export function needsNight(mode: string): boolean {
  return mode === "nightly" || mode === "tonight" || mode === "tomorrow_night";
}

/** حالت‌هایی که بعد از تمام‌شدنِ شبِ مشخص‌شده «بعد از آن چه شود» دارند */
export function needsAfter(mode: string): boolean {
  return mode === "tonight" || mode === "tomorrow_night";
}

const pad = (n: number) => String(n).padStart(2, "0");

/** لحظهٔ ISO (UTC) ⇒ «YYYY-MM-DDTHH:MM» به ساعتِ دیواریِ تهران (برای ورودیِ datetime-local)؛ نامعتبر/خالی ⇒ «» */
export function toTehranInput(iso: string | null | undefined): string {
  const ms = iso ? Date.parse(iso) : NaN;
  if (!Number.isFinite(ms)) return "";
  const d = new Date(ms + TEHRAN_OFFSET_MS);
  return `${d.getUTCFullYear()}-${pad(d.getUTCMonth() + 1)}-${pad(d.getUTCDate())}T${pad(d.getUTCHours())}:${pad(d.getUTCMinutes())}`;
}

/** «YYYY-MM-DDTHH:MM» (ساعتِ دیواریِ تهران) ⇒ میلی‌ثانیهٔ UTC؛ نامعتبر ⇒ null */
export function fromTehranInput(text: string | null | undefined): number | null {
  const m = /^(\d{4})-(\d{2})-(\d{2})[T ](\d{2}):(\d{2})/.exec(String(text ?? "").trim());
  if (!m) return null;
  const ms = Date.UTC(Number(m[1]), Number(m[2]) - 1, Number(m[3]), Number(m[4]), Number(m[5]));
  return Number.isFinite(ms) ? ms - TEHRAN_OFFSET_MS : null;
}

/** فرمِ ویرایش از قاعدهٔ یک دسته (شروع/پایانِ شب، لحظهٔ «تاریخِ مشخص» به وقتِ تهران) */
export function formFromCategory(c: CategoryReport): RuleForm {
  return {
    mode: c.rule.mode,
    night_start: c.rule.night_start || c.default_night[0],
    night_end: c.rule.night_end || c.default_night[1],
    run_at: toTehranInput(c.rule.run_at),
    after: c.rule.after || "nightly",
  };
}

/** دو فرم یکی‌اند؟ (فقط فیلدهایی که برای حالتِ فعلی مهم‌اند؛ تغییرِ بی‌اثر دکمهٔ ذخیره را روشن نمی‌کند) */
export function sameForm(a: RuleForm, b: RuleForm): boolean {
  if (a.mode !== b.mode) return false;
  if (needsNight(a.mode) && (normalizeClock(a.night_start) !== normalizeClock(b.night_start) || normalizeClock(a.night_end) !== normalizeClock(b.night_end))) return false;
  if (needsAfter(a.mode) && a.after !== b.after) return false;
  if (a.mode === "at" && a.run_at !== b.run_at) return false;
  return true;
}

/** خطای فارسیِ فرم (پیش از ارسال)؛ «» یعنی درست است */
export function formError(form: RuleForm, nowMs: number = Date.now()): string {
  if (needsNight(form.mode)) {
    const s = normalizeClock(form.night_start);
    const e = normalizeClock(form.night_end);
    if (!s || !e) return "ساعتِ شروع و پایانِ شب را کامل بنویسید.";
    if (s === e) return "ساعتِ شروع و پایانِ شب نباید یکی باشند.";
  }
  if (form.mode === "at") {
    const ms = fromTehranInput(form.run_at);
    if (ms === null) return "تاریخ و ساعت را انتخاب کنید.";
    if (ms < nowMs - 60_000) return "این زمان گذشته است؛ تاریخ و ساعتی در آینده انتخاب کنید.";
  }
  return "";
}

/** بدنهٔ PUT /compute/schedule/rules/ و POST /compute/schedule/preview/؛ فرمِ نادرست ⇒ null. `storeId` خالی = پیش‌فرضِ همهٔ فروشگاه‌ها */
export function ruleBody(category: CategoryKey, form: RuleForm, storeId: number | null, nowMs: number = Date.now()): Record<string, unknown> | null {
  if (formError(form, nowMs)) return null;
  const body: Record<string, unknown> = { category, store: storeId ?? "default", mode: form.mode };
  if (needsNight(form.mode)) {
    body.night_start = normalizeClock(form.night_start);
    body.night_end = normalizeClock(form.night_end);
  }
  if (needsAfter(form.mode)) body.after = form.after;
  if (form.mode === "at") body.run_at = form.run_at;
  return body;
}

/** رنگِ نشانِ وضعیت */
export function stateTone(state: DecisionState): "ok" | "warn" | "info" | "neutral" {
  return { open: "ok", waiting: "warn", idle: "info", manual: "neutral" }[state] as "ok" | "warn" | "info" | "neutral";
}

/** متنِ کوتاهِ نشانِ وضعیت */
export function stateText(state: DecisionState): string {
  return { open: "باز است", waiting: "منتظرِ زمان", idle: "فقط وقتی بیکار", manual: "فقط دستی" }[state];
}

/** این قاعده از کجا آمده؟ (برای زیرنویسِ کارت) */
export function sourceText(rule: RuleJson, scopeStoreId: number | null): string {
  if (rule.source === "store") return "تنظیمِ مخصوصِ همین فروشگاه";
  if (rule.source === "default") return scopeStoreId ? "همان تنظیمِ مشترکِ همهٔ فروشگاه‌ها (برای این فروشگاه جدا تنظیم نشده)" : "تنظیمِ مشترکِ همهٔ فروشگاه‌ها";
  if (rule.source === "legacy") return "همان زمانی که پیش‌تر برای دانلودها گذاشته بودید";
  return "تنظیمِ آماده (هنوز چیزی ذخیره نکرده‌اید)";
}

/** دکمهٔ «برگرداندن به پیش‌فرض» معنی دارد؟ (فروشگاه: فقط وقتی بازنویسی دارد؛ سراسری: وقتی ردیفِ ذخیره‌شده دارد) */
export function canReset(rule: RuleJson, scopeStoreId: number | null): boolean {
  return scopeStoreId ? rule.source === "store" : rule.source === "default";
}

/** «امروز ۰۲:۰۰» / «فردا ۰۲:۰۰» برای لحظهٔ ISO؛ خالی ⇒ «» */
export function nextLabel(iso: string | null | undefined, nowMs: number = Date.now()): string {
  const ms = iso ? Date.parse(iso) : NaN;
  return Number.isFinite(ms) ? clockLabel(ms, nowMs) : "";
}

/** جملهٔ شمارِ کارها زیرِ کارتِ هر دسته: «۳ کار در صف (۲ تای آن‌ها منتظرِ برنامهٔ زمانی)، ۱ در حال اجرا» */
export function countsText(c: Pick<CategoryReport, "queued" | "held" | "running">): string {
  if (!c.queued && !c.running) return "الان کاری در صف نیست.";
  const parts: string[] = [];
  if (c.queued) parts.push(`${toFa(c.queued)} کار در صف${c.held ? ` (${toFa(c.held)} تای آن منتظرِ برنامهٔ زمانی)` : ""}`);
  if (c.running) parts.push(`${toFa(c.running)} در حال اجرا`);
  return parts.join("، ");
}

/** برچسبِ فارسیِ یک حالت از فهرستِ سرور (نبودن ⇒ خودِ کلید) */
export function modeLabel(report: Pick<ScheduleReport, "modes">, key: string): string {
  return report.modes.find((m) => m.key === key)?.label ?? key;
}

/** خلاصهٔ «چند سرورِ پردازش روشن است»: «۱ از ۲ سرورِ پردازش روشن است» / «هیچ سرورِ پردازشی روشن نیست» */
export function nodesText(nodes: ScheduleReport["nodes"]): string {
  if (!nodes.length) return "هنوز سرورِ پردازشی ثبت نشده؛ کارها در صف می‌مانند تا یکی وصل شود.";
  const on = nodes.filter((n) => n.online).length;
  if (!on) return "هیچ سرورِ پردازشی روشن نیست؛ کارها در صف می‌مانند و با روشن‌شدنِ اولین سرور طبقِ همین برنامه اجرا می‌شوند.";
  return `${toFa(on)} از ${toFa(nodes.length)} سرورِ پردازش روشن است.`;
}
