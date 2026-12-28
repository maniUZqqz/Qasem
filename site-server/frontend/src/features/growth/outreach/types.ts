/**
 * نوع‌های API ِ انطباق + پیام‌رسانی طبقِ docs/growth-engine/DESIGN-EXT.md.
 * نمادهای اصلی: type Readiness، type GrowthSettings، type SettingsPatch، type AuditEntry، type
 * SuppressionReason، type SuppressionEntry، type Template، type TemplateInput، ….
 * وابسته به: features/growth/types.ts.
 * استفاده می‌شود در: features/growth/components/outreach/AiWriterPanel.tsx،
 * features/growth/components/outreach/ChannelBits.tsx،
 * features/growth/components/outreach/DryRun.tsx، features/growth/components/outreach/ItemsPanel.tsx
 * و 14 فایل دیگر.
 */

import type { JobStatus, LeadRow, Paged } from "../types";

/**
 * Types of the compliance + outreach API, exactly as fixed in docs/growth-engine/DESIGN-EXT.md (sections 2 and 3).
 * Where the contract leaves a field open it is typed optional and the screens fall back gracefully.
 */

// ------------------------------------------------------------------ compliance

export type Readiness = { ok: boolean; problems: string[] };

/**
 * نوع داده «GrowthSettings».
 * فیلدها (16): sending_enabled، emergency_stop، sender_name، sender_company، sender_phone،
 * sender_email، sender_website، opt_out_line، daily_cap، spacing_min_seconds، spacing_max_seconds،
 * ready و 4 مورد دیگر.
 */
export type GrowthSettings = {
  sending_enabled: boolean;
  emergency_stop: boolean;
  sender_name: string;
  sender_company: string;
  sender_phone: string;
  sender_email: string;
  sender_website: string;
  opt_out_line: string;
  daily_cap: number;
  spacing_min_seconds: number;
  spacing_max_seconds: number;
  ready: Readiness;
  sent_today: number;
  cap_remaining: number;
  updated_at?: string | null;
  updated_by?: string | null;
};

/**
 * نوع «SettingsPatch» = Partial< Pick< GrowthSettings, | "sending_enabled" | "sender_name" |
 * "sender_company" | "….
 */
export type SettingsPatch = Partial<
  Pick<
    GrowthSettings,
    | "sending_enabled"
    | "sender_name"
    | "sender_company"
    | "sender_phone"
    | "sender_email"
    | "sender_website"
    | "opt_out_line"
    | "daily_cap"
    | "spacing_min_seconds"
    | "spacing_max_seconds"
  >
>;

/**
 * نوع داده «AuditEntry».
 * فیلدها (8): id، kind، kind_label?، actor?، actor_name?، summary، data?، created_at.
 */
export type AuditEntry = {
  id: number;
  kind: string;
  kind_label?: string;
  actor?: number | null;
  actor_name?: string;
  summary: string;
  data?: Record<string, unknown>;
  created_at: string;
};

/**
 * نوع «SuppressionReason»: یکی از "opt_out"، "asked_not_to_contact"، "complaint"، "invalid_contact"،
 * "other".
 */
export type SuppressionReason = "opt_out" | "asked_not_to_contact" | "complaint" | "invalid_contact" | "other";

/**
 * نوع داده «SuppressionEntry».
 * فیلدها (10): id، kind، kind_label?، value، normalized?، reason، reason_label?، note،
 * created_by_name?، created_at.
 */
export type SuppressionEntry = {
  id: number;
  kind: string;
  kind_label?: string;
  value: string;
  normalized?: string;
  reason: SuppressionReason | string;
  reason_label?: string;
  note: string;
  created_by_name?: string;
  created_at: string;
};

// ------------------------------------------------------------------ templates

/**
 * نوع داده «Template».
 * فیلدها (13): id، name، subject، body، language، generator?، channel?، channel_label?، is_active،
 * created_by_name?، created_at?، updated_at? و 1 مورد دیگر.
 */
export type Template = {
  id: number;
  name: string;
  subject: string;
  body: string;
  language: "fa" | "en" | string;
  generator?: string;
  channel?: ChannelKey | "any";
  channel_label?: string;
  is_active: boolean;
  created_by_name?: string;
  created_at?: string;
  updated_at?: string;
  campaigns_count?: number;
};

/**
 * نوع داده «TemplateInput».
 * فیلدها (6): name، subject، body، language، is_active، channel.
 */
export type TemplateInput = { name: string; subject: string; body: string; language: string; is_active: boolean; channel: string };

export type Placeholder = { key: string; label: string; example_source?: string };

/**
 * نوع داده «SmsSize».
 * فیلدها (7): parts، length، encoding، single_limit، part_limit، max_parts، fits.
 */
export type SmsSize = { parts: number; length: number; encoding: "gsm7" | "ucs2"; single_limit: number; part_limit: number; max_parts: number; fits: boolean };

/**
 * نوع داده «PreviewResult».
 * فیلدها (5): text، subject، warnings، unknown_placeholders، sms?.
 */
export type PreviewResult = { text: string; subject: string; warnings: string[]; unknown_placeholders: string[]; sms?: SmsSize };

// ------------------------------------------------------------------ campaigns

/**
 * نوع «ChannelKey»: یکی از "contact_form"، "email"، "sms"، "whatsapp"، "telegram"، "eitaa"، "bale"،
 * "rubika" و 1 مورد دیگر.
 */
export type ChannelKey = "contact_form" | "email" | "sms" | "whatsapp" | "instagram" | "telegram" | "eitaa" | "bale" | "rubika" | "phone_call";

/**
 * نوع «CampaignChannel» = ChannelKey | "auto".
 */
export type CampaignChannel = ChannelKey | "auto";

/**
 * نوع داده «ChannelConfigField».
 * فیلدها (8): name، label، type، help?، min?، max?، default?، choices?.
 */
export type ChannelConfigField = {
  name: string;
  label: string;
  type: "text" | "int" | "choice" | "email";
  help?: string;
  min?: number;
  max?: number;
  default?: number;
  choices?: [string, string][];
};

/**
 * نوع داده «ChannelInfo».
 * فیلدها (19): key، label، kind، description، hint، enabled، priority، daily_cap،
 * spacing_min_seconds، spacing_max_seconds، default_template، ready و 7 مورد دیگر.
 */
export type ChannelInfo = {
  key: ChannelKey;
  label: string;
  kind: "auto" | "manual";
  description: string;
  hint: string;
  enabled: boolean;
  priority: number;
  daily_cap: number | null;
  spacing_min_seconds: number | null;
  spacing_max_seconds: number | null;
  default_template: { id: number; name: string } | null;
  ready: boolean;
  not_ready_reason: string;
  config_schema: ChannelConfigField[];
  config: { set: Record<string, unknown>; in_force?: Record<string, unknown>; from_server?: string[]; password_from_server?: boolean };
  /** which secrets are SET; their values never come to the browser */
  secrets: Record<string, { label: string; is_set: boolean; server_default?: boolean }>;
  sent_today: number | null;
  cap_remaining: number | null;
  needs_app: boolean;
};

/**
 * نوع «CampaignMode»: یکی از "auto"، "manual".
 */
export type CampaignMode = "auto" | "manual";

/**
 * نوع «CampaignState»: یکی از "draft"، "active"، "paused"، "completed"، "cancelled".
 */
export type CampaignState = "draft" | "active" | "paused" | "completed" | "cancelled";

/**
 * نوع داده «Campaign».
 * فیلدها (18): id، name، template?، template_id?، template_name?، mode، channel?، channel_label?،
 * status، status_label?، product?، product_label? و 6 مورد دیگر.
 */
export type Campaign = {
  id: number;
  name: string;
  template?: number | { id: number; name: string } | null;
  template_id?: number;
  template_name?: string;
  mode: CampaignMode;
  channel?: CampaignChannel;
  channel_label?: string;
  status: CampaignState;
  status_label?: string;
  product?: ProductKey;
  product_label?: string;
  created_by_name?: string;
  created_at?: string;
  started_at?: string | null;
  finished_at?: string | null;
  /** status -> number of items, when the list endpoint provides it */
  counts?: Record<string, number>;
  items_total?: number;
};

/**
 * نوع داده «OutreachJobInfo».
 * فیلدها (13): id، kind، status، status_label?، progress، total_items، processed_items، error،
 * stalled?، can_resume?، queued_at?، started_at? و 1 مورد دیگر.
 */
export type OutreachJobInfo = {
  id: number;
  kind: "prepare" | "send";
  status: JobStatus;
  status_label?: string;
  progress: number;
  total_items: number;
  processed_items: number;
  error: string;
  stalled?: boolean;
  can_resume?: boolean;
  queued_at?: string;
  started_at?: string | null;
  finished_at?: string | null;
};

/**
 * نوع داده «CampaignStatusInfo».
 * فیلدها (9): campaign، counts، job، sent_today، daily_cap، cap_remaining، readiness،
 * emergency_stop، channels?.
 */
export type CampaignStatusInfo = {
  campaign: Campaign;
  counts: Record<string, number>;
  job: OutreachJobInfo | null;
  sent_today: number;
  daily_cap: number;
  cap_remaining: number;
  readiness: Readiness;
  emergency_stop: boolean;
  channels?: Record<string, { label: string; enabled: boolean; sent_today: number | null; cap_remaining: number | null; ready: boolean; not_ready_reason: string }>;
};

/**
 * نوع «ItemStatus»: یکی از "pending"، "ready"، "needs_manual"، "approved"، "sending"، "sent"،
 * "failed"، "skipped" و 6 مورد دیگر.
 */
export type ItemStatus =
  | "pending"
  | "ready"
  | "needs_manual"
  | "approved"
  | "sending"
  | "sent"
  | "failed"
  | "skipped"
  | "cancelled"
  | "manual_sent"
  | "no_form"
  | "needs_login"
  | "handed_off"
  | "unreachable";

/**
 * نوع داده «PlanField».
 * فیلدها (6): name، type، label، source، value، hidden?.
 */
export type PlanField = {
  name: string;
  type: string;
  label: string;
  source: string;
  value: string;
  hidden?: boolean;
};

/**
 * نوع داده «ItemPlan».
 * فیلدها (18): channel?، ok?، manual?، problems?، recipient?، from?، reply_to?، note?، sms?، link?،
 * page_url?، action_url? و 6 مورد دیگر.
 */
export type ItemPlan = {
  /** e-mail / SMS dry run */
  channel?: string;
  ok?: boolean;
  manual?: boolean;
  problems?: string[];
  recipient?: string;
  from?: string;
  reply_to?: string;
  note?: string;
  sms?: { parts: number; length: number; encoding: string };
  link?: string;
  page_url?: string;
  action_url?: string;
  method?: string;
  enctype?: string;
  verdict?: "eligible" | "skip" | string;
  reasons?: { code: string; text: string }[];
  fields?: PlanField[];
  detected?: Record<string, unknown>;
};

export type ApprovalInfo = { valid: boolean; by?: string | null; at?: string | null };

/**
 * نوع داده «Attempt».
 * فیلدها (10): attempted_at، url، method، payload، status_code، response_snippet، success_guess،
 * outcome، error، elapsed_ms.
 */
export type Attempt = {
  attempted_at: string;
  url: string;
  method: string;
  payload: Record<string, string> | { name: string; value: string }[];
  status_code: number;
  response_snippet: string;
  success_guess: "likely_success" | "unclear" | "likely_failure" | string;
  outcome: string;
  error: string;
  elapsed_ms: number;
};

/**
 * نوع «ItemLead» = Partial<Pick<LeadRow, "display_name" | "business_name" | "website" | "city" |
 * "phone" | "….
 */
export type ItemLead = Partial<Pick<LeadRow, "display_name" | "business_name" | "website" | "city" | "phone" | "do_not_contact">> & { id: number };

/**
 * نوع داده «OutreachItem».
 * فیلدها (25): id، lead?، lead_id?، lead_name?، domain?، channel?، channel_label?، recipient?،
 * template?، manual?، sms?، target_url و 13 مورد دیگر.
 */
export type OutreachItem = {
  id: number;
  lead?: ItemLead;
  lead_id?: number;
  lead_name?: string;
  domain?: string;
  channel?: ChannelKey;
  channel_label?: string;
  recipient?: string;
  template?: { id: number; name: string } | null;
  manual?: { link: string; link_kind: string; label: string; steps: string; copy_text: boolean; recipient: string; note: string } | null;
  sms?: SmsSize | null;
  target_url: string;
  subject: string;
  rendered_text: string;
  status: ItemStatus;
  status_label?: string;
  skip_reason: string;
  skip_reason_text: string;
  manual_note?: string;
  forced?: boolean;
  plan?: ItemPlan | null;
  plan_checked_at?: string | null;
  approval?: ApprovalInfo | null;
  attempt?: Attempt | null;
  updated_at?: string;
};

export type ApproveResult = { approved: number; refused: { item_id: number; code: string; text: string }[] };

export type AddLeadsResult = {
  added: number;
  skipped: { lead_id: number; lead_name?: string; reason: string; reason_text: string }[];
};

/**
 * نوع «ManualOutcome»: یکی از "sent"، "no_form"، "needs_login"، "unreachable"، "skipped".
 */
export type ManualOutcome = "sent" | "no_form" | "needs_login" | "unreachable" | "skipped";

// ------------------------------------------------------------------ product knowledge + the AI writer (M5)

/**
 * نوع «KnowledgeSection»: یکی از "feature"، "benefit"، "limitation"، "audience"، "demo"، "offer"،
 * "price"، "note".
 */
export type KnowledgeSection = "feature" | "benefit" | "limitation" | "audience" | "demo" | "offer" | "price" | "note";

/**
 * نوع داده «KnowledgeItem».
 * فیلدها (15): id، section، section_label، title، body، url، sort_order، is_active، note،
 * is_default، seed_key، needs_value و 3 مورد دیگر.
 */
export type KnowledgeItem = {
  id: number;
  section: KnowledgeSection;
  section_label: string;
  title: string;
  body: string;
  url: string;
  sort_order: number;
  is_active: boolean;
  note: string;
  is_default: boolean;
  seed_key: string;
  needs_value: boolean;
  needs_value_hint: string;
  updated_at: string;
  product?: ProductKey;
};

/**
 * نوع «ProductKey»: کلیدِ یکی از محصول‌هایی که سرور می‌شناسد (`GET /growth/knowledge/products/`)؛ رابطِ کاربری هیچ محصولی را ثابت نمی‌داند.
 */
export type ProductKey = string;
/**
 * نوع «ProductInfo»: یک محصولِ قابلِ معرفی با متن‌های رابطش (همه از سرور می‌آید): برچسب، نامِ کوتاه، گزینهٔ فهرست، نکتهٔ نویسنده،
 * زیرعنوانِ صفحهٔ دانش و هشدار/یادداشتِ همان صفحه.
 */
export type ProductInfo = {
  key: ProductKey; label: string; short: string; option?: string; writer_hint?: string; knowledge_subtitle?: string;
  knowledge_alert?: { tone: "info" | "warn"; title: string; text: string };
};

/**
 * نوع داده «KnowledgeList».
 * فیلدها (5): product?، products?، sections، items، summary.
 */
export type KnowledgeList = {
  product?: ProductKey;
  products?: ProductInfo[];
  sections: { key: KnowledgeSection; label: string }[];
  items: KnowledgeItem[];
  summary: { total: number; active: number; prices_missing: number; defaults_missing: number };
};

export type VersionWarning = { code: string; text: string; blocking: boolean };

/**
 * نوع داده «MessageVersion».
 * فیلدها (22): id، item_id، version، status، status_label، instructions، subject، body، text،
 * personalization_reason، evidence، warnings و 10 مورد دیگر.
 */
export type MessageVersion = {
  id: number;
  item_id: number;
  version: number;
  status: "generating" | "proposed" | "approved" | "superseded" | "rejected" | "failed";
  status_label: string;
  instructions: string;
  tone: "" | "formal" | "friendly" | "short";
  language: "fa" | "en";
  subject: string;
  body: string;
  text: string;
  personalization_reason: string;
  evidence: { ref: string; label: string; text: string }[];
  warnings: VersionWarning[];
  blocking_warnings: number;
  route: { via?: string; model?: string };
  error: string;
  created_by_name: string;
  created_at: string;
  finished_at: string | null;
  decided_by_name: string;
  decided_at: string | null;
  same_as_current: boolean;
  sms: SmsSize | null;
};

/** شناختِ کسب‌وکارِ گیرنده پیش از پیام: برداشتِ مستند (backend: knowledge/services/research.py). */
export type LeadResearch = {
  what: string;
  customers: string;
  opener: string;
  unsure: string[];
  needs: { text: string; because: string[] }[];
  facts: { ref: string; label: string; text: string }[];
  updated_at: string;
};

export type VersionList = { versions: MessageVersion[]; current_text: string; current_subject: string; research?: LeadResearch | null };

export type DiffOp = { op: "equal" | "delete" | "insert"; a: string; b: string };
export type VersionCompare = { a: { label: string; text: string }; b: { label: string; text: string }; ops: DiffOp[] };

export type { Paged };
