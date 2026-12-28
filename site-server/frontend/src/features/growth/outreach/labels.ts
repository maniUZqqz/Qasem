/**
 * واژگان و رنگِ فارسیِ هر وضعیت/دلیلِ API ِ پیام‌رسانی.
 * نمادهای اصلی: ITEM_STATUS، itemStatus()، COUNTER_ORDER، FINISHED، MANUAL_QUEUE_STATUSES()،
 * CAMPAIGN_STATE، campaignState()، MODE_LABEL، ….
 * وابسته به: features/growth/format.ts، features/growth/outreach/types.ts.
 * استفاده می‌شود در: features/growth/components/outreach/ChannelBits.tsx،
 * features/growth/components/outreach/DryRun.tsx،
 * features/growth/components/outreach/ItemsPanel.tsx،
 * features/growth/components/outreach/ManualQueue.tsx و 9 فایل دیگر.
 */

import type { Tone } from "../format";
import type { CampaignMode, CampaignState, ChannelKey, ItemStatus, OutreachItem, Template } from "./types";

/** Persian wording and colours for every status / reason the outreach API can return. */

export const ITEM_STATUS: Record<ItemStatus, { label: string; tone: Tone; hint: string }> = {
  pending: { label: "در انتظار آماده‌سازی", tone: "neutral", hint: "هنوز صفحهٔ فرمش بررسی نشده" },
  ready: { label: "آمادهٔ تأیید", tone: "info", hint: "فرمِ مناسب پیدا شد؛ منتظر تأییدِ شماست" },
  needs_manual: { label: "نیاز به ارسالِ دستی", tone: "warn", hint: "خودکار نمی‌شود فرستاد؛ باید خودتان بفرستید" },
  approved: { label: "تأییدشده", tone: "brand", hint: "آمادهٔ ارسال خودکار" },
  sending: { label: "در حال ارسال", tone: "brand", hint: "" },
  sent: { label: "ارسال شد", tone: "ok", hint: "" },
  failed: { label: "ناموفق", tone: "bad", hint: "دوباره تلاش نمی‌شود" },
  skipped: { label: "ردشده", tone: "neutral", hint: "" },
  cancelled: { label: "لغوشده", tone: "neutral", hint: "" },
  manual_sent: { label: "دستی ارسال شد", tone: "ok", hint: "" },
  no_form: { label: "فرم نداشت", tone: "warn", hint: "" },
  needs_login: { label: "نیاز به ورود داشت", tone: "warn", hint: "" },
  handed_off: { label: "به صفِ گوشی داده شد", tone: "info", hint: "گوشی می‌فرستد؛ وقتی بفرستد «ارسال شد» می‌شود" },
  unreachable: { label: "در دسترس نبود", tone: "warn", hint: "" },
};

/**
 * تابع «itemStatus»: وضعیتِ آیتم.
 * ورودی: status: string.
 * خروجی: مقدارِ ITEM_STATUS[status as ItemSta… یا شیء {label, tone, hint}.
 */
export const itemStatus = (status: string) =>
  ITEM_STATUS[status as ItemStatus] ?? { label: status, tone: "neutral" as Tone, hint: "" };

/** Order of the counters on the campaign page. */
export const COUNTER_ORDER: ItemStatus[] = [
  "pending",
  "ready",
  "needs_manual",
  "approved",
  "sending",
  "sent",
  "failed",
  "manual_sent",
  "no_form",
  "needs_login",
  "unreachable",
  "handed_off",
  "skipped",
  "cancelled",
];

/** Statuses of an item that is finished (nothing more will happen to it). */
export const FINISHED: ItemStatus[] = ["sent", "failed", "skipped", "cancelled", "manual_sent", "no_form", "needs_login", "unreachable"];

/** Statuses the hand-work queue is made of. */
export const MANUAL_QUEUE_STATUSES = (mode: CampaignMode): ItemStatus[] =>
  mode === "manual" ? ["needs_manual", "pending", "ready"] : ["needs_manual"];

/**
 * ثابت «CAMPAIGN_STATE»: وضعیتِ کمپین.
 * کلیدها: draft، active، paused، completed، cancelled.
 */
export const CAMPAIGN_STATE: Record<CampaignState, { label: string; tone: Tone }> = {
  draft: { label: "پیش‌نویس", tone: "neutral" },
  active: { label: "فعال", tone: "ok" },
  paused: { label: "متوقف", tone: "warn" },
  completed: { label: "تمام شد", tone: "info" },
  cancelled: { label: "لغوشده", tone: "bad" },
};

/**
 * تابع «campaignState»: وضعیتِ کمپین.
 * ورودی: state: string.
 * خروجی: مقدارِ CAMPAIGN_STATE[state as Campa… یا شیء {label, tone}.
 */
export const campaignState = (state: string) => CAMPAIGN_STATE[state as CampaignState] ?? { label: state, tone: "neutral" as Tone };

/**
 * ثابت «MODE_LABEL»: برچسبِ حالت.
 * کلیدها: auto، manual.
 */
export const MODE_LABEL: Record<CampaignMode, string> = { auto: "ارسال خودکار", manual: "صفِ دستی" };

/** The channels: label, whether the system sends it (auto) or a person does (manual). */
export const CHANNELS: { key: ChannelKey; label: string; kind: "auto" | "manual"; short: string }[] = [
  { key: "contact_form", label: "فرمِ تماسِ سایت", kind: "auto", short: "فرم" },
  { key: "email", label: "ایمیل", kind: "auto", short: "ایمیل" },
  { key: "sms", label: "پیامک (از گوشیِ شما)", kind: "auto", short: "پیامک" },
  { key: "whatsapp", label: "واتساپ", kind: "manual", short: "واتساپ" },
  { key: "instagram", label: "دایرکتِ اینستاگرام", kind: "manual", short: "دایرکت" },
  { key: "telegram", label: "تلگرام", kind: "manual", short: "تلگرام" },
  { key: "eitaa", label: "ایتا", kind: "manual", short: "ایتا" },
  { key: "bale", label: "بله", kind: "manual", short: "بله" },
  { key: "rubika", label: "روبیکا", kind: "manual", short: "روبیکا" },
  { key: "phone_call", label: "تماس تلفنی", kind: "manual", short: "تماس" },
];

/**
 * تابع «channelLabel»: برچسبِ کانال.
 * ورودی: key: string | undefined | null.
 * خروجی: string.
 */
export const channelLabel = (key: string | undefined | null): string =>
  key === "auto" ? "خودکار (بر اساسِ اولویت)" : key === "any" ? "همهٔ کانال‌ها" : CHANNELS.find((c) => c.key === key)?.label ?? (key || "فرمِ تماسِ سایت");

/**
 * تابع «isManualChannel»: بررسیِ اینکه کانالِ دستی برقرار است یا نه (boolean).
 * ورودی: key: string | undefined | null.
 * خروجی: boolean.
 */
export const isManualChannel = (key: string | undefined | null): boolean => CHANNELS.find((c) => c.key === key)?.kind === "manual";

/**
 * ثابت «JOB_KIND_LABEL»: برچسبِ نوعِ کار.
 * کلیدها: prepare، send.
 */
export const JOB_KIND_LABEL: Record<string, string> = { prepare: "آماده‌سازی فرم‌ها", send: "ارسال" };

/** Why a form/lead cannot be sent automatically (codes of DESIGN-EXT section 3), used when the server sends no text. */
export const REASON_TEXT: Record<string, string> = {
  captcha: "فرم کپچا (تأییدِ «من ربات نیستم») دارد",
  honeypot: "فرم فیلدِ مخفیِ ضدربات دارد",
  login_required: "برای ارسال باید وارد حساب شد",
  otp_required: "فرم کدِ تأییدِ پیامکی می‌خواهد",
  js_only: "فرم فقط با جاوااسکریپت کار می‌کند",
  challenge_page: "صفحه پشتِ سدِ ضدربات (مثل Cloudflare) است",
  file_upload_required: "آپلودِ فایل اجباری است",
  required_field_unfillable: "فیلدِ اجباری‌ای دارد که نمی‌شود راست‌وحسابی پُرش کرد",
  required_checkbox: "تیکِ اجباری دارد (مثلاً قبولِ قوانین)",
  no_message_field: "جایی برای نوشتنِ پیام ندارد",
  no_form_found: "در صفحه فرمی پیدا نشد",
  no_target_url: "آدرسِ صفحهٔ تماس ندارد",
  robots_blocked: "robots.txt سایت اجازه نمی‌دهد",
  robots_unavailable: "robots.txt خوانده نشد؛ برای احتیاط رد شد",
  fetch_failed: "صفحه باز نشد",
  suppressed: "در فهرستِ «تماس نگیر» است",
  already_in_campaign: "قبلاً در این کمپین است",
  already_contacted: "قبلاً با همین قالب پیام گرفته",
  duplicate_domain: "از همین سایت قبلاً یک لید در کمپین هست",
  archived: "بایگانی‌شده است",
  limit: "به سقفِ تعدادِ کمپین رسیده",
  identity_incomplete: "مشخصاتِ فرستنده در تنظیمات کامل نیست",
  manual_channel: "این کانال را خودتان می‌فرستید (لینک و متن آماده است)",
  channel_not_ready: "کانال آماده نیست",
  no_recipient: "گیرنده معلوم نیست",
  no_email: "ایمیلِ معتبر ندارد",
  no_mobile: "شمارهٔ موبایل ندارد",
  no_channel: "هیچ راهِ تماسِ فعالی ندارد",
  channel_opted_out: "این گیرنده «لغو» داده است",
  phone_failed: "گوشی نتوانست بفرستد",
};

/**
 * تابع «reasonText»: متنِ دلیل.
 * ورودی: item: Pick<OutreachItem, "skip_reason" ….
 * خروجی: string.
 */
export const reasonText = (item: Pick<OutreachItem, "skip_reason" | "skip_reason_text">): string =>
  item.skip_reason_text || (item.skip_reason ? REASON_TEXT[item.skip_reason] ?? item.skip_reason : "");

/**
 * ثابت «SOURCE_LABEL»: برچسبِ منبع.
 * کلیدها: sender_name، sender_company، sender_email، sender_phone، sender_website، subject، message،
 * hidden، default، checkbox_default.
 */
export const SOURCE_LABEL: Record<string, string> = {
  sender_name: "نامِ فرستنده (تنظیمات)",
  sender_company: "شرکتِ فرستنده (تنظیمات)",
  sender_email: "ایمیلِ فرستنده (تنظیمات)",
  sender_phone: "تلفنِ فرستنده (تنظیمات)",
  sender_website: "وب‌سایتِ فرستنده (تنظیمات)",
  subject: "موضوعِ قالب",
  message: "متنِ پیام",
  hidden: "مقدارِ مخفیِ صفحه",
  default: "پیش‌فرضِ خودِ فرم",
  checkbox_default: "پیش‌فرضِ خودِ فرم",
};

/**
 * ثابت «GUESS_LABEL»: حدسِ برچسب.
 * کلیدها: likely_success، unclear، likely_failure.
 */
export const GUESS_LABEL: Record<string, { label: string; tone: Tone }> = {
  likely_success: { label: "به نظر موفق", tone: "ok" },
  unclear: { label: "نامشخص", tone: "warn" },
  likely_failure: { label: "به نظر ناموفق", tone: "bad" },
};

/**
 * ثابت «SUPPRESSION_KIND»: نوعِ سرکوب.
 * کلیدها: phone، email، website، instagram.
 */
export const SUPPRESSION_KIND: Record<string, string> = { phone: "تلفن", email: "ایمیل", website: "وب‌سایت", instagram: "اینستاگرام" };

/**
 * ثابت «SUPPRESSION_REASONS»: reasons سرکوب — آرایه با 5 عنصر.
 */
export const SUPPRESSION_REASONS: { value: string; label: string }[] = [
  { value: "opt_out", label: "خودش درخواستِ لغو داد" },
  { value: "asked_not_to_contact", label: "گفت تماس نگیرید" },
  { value: "complaint", label: "شکایت کرد" },
  { value: "invalid_contact", label: "راهِ تماس نامعتبر است" },
  { value: "other", label: "دلیلِ دیگر" },
];

/**
 * تابع «suppressionReason»: دلیلِ سرکوب.
 * ورودی: value: string.
 * خروجی: مقدارِ SUPPRESSION_REASONS.find((r) … یا مقدارِ value.
 */
export const suppressionReason = (value: string) => SUPPRESSION_REASONS.find((r) => r.value === value)?.label ?? value;

/**
 * ثابت «AUDIT_KIND»: audit نوع.
 * کلیدها: settings_changed، emergency_stop، emergency_resume، suppress_added، suppress_removed،
 * campaign_status، approval، send_attempt.
 */
export const AUDIT_KIND: Record<string, string> = {
  settings_changed: "تنظیمات عوض شد",
  emergency_stop: "توقفِ اضطراری",
  emergency_resume: "رفعِ توقفِ اضطراری",
  suppress_added: "به «تماس نگیر» اضافه شد",
  suppress_removed: "از «تماس نگیر» برداشته شد",
  campaign_status: "وضعیتِ کمپین",
  approval: "تأییدِ ارسال",
  send_attempt: "تلاش برای ارسال",
};

/**
 * ثابت «DEFAULT_PLACEHOLDERS»: placeholders پیش‌فرض — آرایه با 9 عنصر.
 */
export const DEFAULT_PLACEHOLDERS = [
  { key: "company", label: "نامِ شرکتِ شما" },
  { key: "sender_name", label: "نامِ شما" },
  { key: "business_name", label: "نامِ کسب‌وکار" },
  { key: "city", label: "شهر" },
  { key: "country", label: "کشور" },
  { key: "category", label: "دسته" },
  { key: "website", label: "وب‌سایت" },
  { key: "domain", label: "دامنه" },
  { key: "instagram", label: "اینستاگرام" },
];

/**
 * ثابت «LANGUAGES»: languages — آرایه با 2 عنصر.
 */
export const LANGUAGES = [
  { value: "fa", label: "فارسی" },
  { value: "en", label: "English" },
];

/**
 * تابع «templateName»: نامِ قالب.
 * ورودی: campaign: { template?: number | { id: numbe…، templates?: Template[].
 * خروجی: string.
 */
export function templateName(campaign: { template?: number | { id: number; name: string } | null; template_name?: string }, templates?: Template[]): string {
  if (campaign.template_name) return campaign.template_name;
  if (campaign.template && typeof campaign.template === "object") return campaign.template.name;
  if (typeof campaign.template === "number") return templates?.find((t) => t.id === campaign.template)?.name ?? `قالب ${campaign.template}`;
  return "—";
}

/**
 * تابع «itemLeadName»: نامِ سرنخِ آیتم.
 * ورودی: item: Pick<OutreachItem, "lead" | "lead….
 * خروجی: string.
 */
export function itemLeadName(item: Pick<OutreachItem, "lead" | "lead_id" | "lead_name">): string {
  return item.lead_name || item.lead?.display_name || item.lead?.business_name || (item.lead_id ? `لید ${item.lead_id}` : item.lead?.id ? `لید ${item.lead.id}` : "—");
}

/**
 * تابع «itemLeadId»: شناسهٔ سرنخِ آیتم.
 * ورودی: item: Pick<OutreachItem, "lead" | "lead….
 * خروجی: number | null.
 */
export const itemLeadId = (item: Pick<OutreachItem, "lead" | "lead_id">): number | null => item.lead?.id ?? item.lead_id ?? null;

/** The closing lines every message gets: sender block + opt-out line (DESIGN-EXT section 3, «Message»). */
export function closingBlock(f: { sender_name: string; sender_company: string; sender_phone: string; sender_email: string; opt_out_line: string }, channel = "any"): string {
  if (channel === "phone_call") return "";
  if (channel === "sms") return [f.sender_company.trim() || f.sender_name.trim(), f.opt_out_line.trim()].filter(Boolean).join("\n");
  const who = [f.sender_name.trim(), f.sender_company.trim()].filter(Boolean).join(" | ");
  const how = [f.sender_phone.trim(), f.sender_email.trim()].filter(Boolean).join(" · ");
  return [who, how].filter(Boolean).join("\n") + (f.opt_out_line.trim() ? `\n\n${f.opt_out_line.trim()}` : "");
}
