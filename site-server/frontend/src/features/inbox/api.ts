/**
 * کلاینتِ API ِ صندوق پیام (همه زیرِ `/stores/:id/inbox/`): `ib`، get/post/patch/put و انواع.
 * نمادهای اصلی: ib()، get()، post()، patch()، put()، del()، type ConvState، type SlaState، ….
 * وابسته به: api/client.ts.
 * استفاده می‌شود در: features/inbox/BotPage.tsx، features/inbox/BroadcastsPage.tsx،
 * features/inbox/ChannelsPage.tsx، features/inbox/Composer.tsx و 9 فایل دیگر.
 */

import { api } from "../../api/client";

/** همهٔ نشانی‌های صندوق زیر /stores/:id/inbox/ هستند. */
export const ib = (storeId: string, path = "") => `/stores/${storeId}/inbox/${path}`;

/**
 * تابع «get»: دریافت.
 * ورودی: storeId: string، path: string، params?: Record<string, unknown>.
 * خروجی: Promise ⇐ Promise<T>.
 * اثر جانبی: فراخوانی GET (نشانی پویا).
 */
export async function get<T>(storeId: string, path: string, params?: Record<string, unknown>): Promise<T> {
  const { data } = await api.get<T>(ib(storeId, path), { params });
  return data;
}

/**
 * تابع «post»: پست.
 * ورودی: storeId: string، path: string، body?: unknown.
 * خروجی: Promise ⇐ Promise<T>.
 * اثر جانبی: فراخوانی POST (نشانی پویا).
 */
export async function post<T>(storeId: string, path: string, body?: unknown): Promise<T> {
  const { data } = await api.post<T>(ib(storeId, path), body ?? {});
  return data;
}

/**
 * تابع «patch»: اصلاح.
 * ورودی: storeId: string، path: string، body?: unknown.
 * خروجی: Promise ⇐ Promise<T>.
 * اثر جانبی: فراخوانی PATCH (نشانی پویا).
 */
export async function patch<T>(storeId: string, path: string, body?: unknown): Promise<T> {
  const { data } = await api.patch<T>(ib(storeId, path), body ?? {});
  return data;
}

/**
 * تابع «put»: put.
 * ورودی: storeId: string، path: string، body?: unknown.
 * خروجی: Promise ⇐ Promise<T>.
 * اثر جانبی: فراخوانی PUT (نشانی پویا).
 */
export async function put<T>(storeId: string, path: string, body?: unknown): Promise<T> {
  const { data } = await api.put<T>(ib(storeId, path), body ?? {});
  return data;
}

/**
 * تابع «del»: del.
 * ورودی: storeId: string، path: string.
 * خروجی: Promise ⇐ Promise<T>.
 * اثر جانبی: فراخوانی DELETE (نشانی پویا).
 */
export async function del<T = unknown>(storeId: string, path: string): Promise<T> {
  const { data } = await api.delete<T>(ib(storeId, path));
  return data;
}

// --------------------------------------------------------------- types

/**
 * نوع «ConvState»: یکی از "AI"، "HUMAN"، "ESCALATED"، "RESOLVED".
 */
export type ConvState = "AI" | "HUMAN" | "ESCALATED" | "RESOLVED";

/**
 * نوع «SlaState»: یکی از "none"، "ok"، "warning"، "breached".
 */
export type SlaState = "none" | "ok" | "warning" | "breached";

/**
 * نوع «PresenceStatus»: یکی از "ONLINE"، "BUSY"، "OFFLINE".
 */
export type PresenceStatus = "ONLINE" | "BUSY" | "OFFLINE";

export type UserRef = { username: string; name: string };

/**
 * نوع داده «ConvRow».
 * فیلدها (21): id، channel، channel_title، state، customer، contact_id، assigned_to، mine، tags،
 * unread، waiting_minutes، sla و 9 مورد دیگر.
 */
export type ConvRow = {
  id: number;
  channel: string;
  channel_title: string;
  state: ConvState;
  customer: { id: number; name: string; phone: string };
  contact_id: number | null;
  assigned_to: UserRef | null;
  mine: boolean;
  tags: string[];
  unread: number;
  waiting_minutes: number | null;
  sla: SlaState;
  sla_due_at: string | null;
  is_test: boolean;
  ai_failed: boolean;
  priority: number;
  handoff_reason: string;
  bot_confidence: number | null;
  last_message: { role: string; text: string; at: string } | null;
  last_customer_at: string | null;
  updated_at: string;
};

export type Member = { username: string; name: string; status: PresenceStatus };

/**
 * نوع داده «InboxList».
 * فیلدها (10): conversations، counts، by_channel، total?، limit?، offset?، has_more?، now، me،
 * members.
 */
export type InboxList = {
  conversations: ConvRow[];
  counts: { waiting: number; unread: number; unassigned: number; mine: number; breached: number; tests: number };
  by_channel: Record<string, number>;
  /** چند گفتگو با این فیلترها هست، و آیا بیشتر از آنچه آمده وجود دارد (دکمهٔ «نمایش بیشتر»). */
  total?: number;
  limit?: number;
  offset?: number;
  has_more?: boolean;
  now: string;
  me: { username: string; can_write: boolean; can_settings: boolean; is_staff: boolean };
  members: Member[];
};

/**
 * نوع داده «ThreadItem».
 * فیلدها (12): id، type، role، text، at، kind?، author، delivered?، delivery_error?، image?،
 * withheld?، mentions?.
 */
export type ThreadItem = {
  id: number;
  type: "message" | "note";
  role: "CUSTOMER" | "AI" | "HUMAN" | "NOTE";
  text: string;
  at: string;
  kind?: string;
  author: string;
  delivered?: boolean | null;
  delivery_error?: string;
  image?: boolean;
  withheld?: boolean;
  mentions?: string[];
};

/**
 * نوع داده «FollowUp».
 * فیلدها (15): id، kind، kind_title، target، text، due_at، status، status_title، conversation_id،
 * order_id، assigned_to، error و 3 مورد دیگر.
 */
export type FollowUp = {
  id: number;
  kind: string;
  kind_title: string;
  target: "CUSTOMER" | "AGENT";
  text: string;
  due_at: string;
  status: string;
  status_title: string;
  conversation_id: number | null;
  order_id: number | null;
  assigned_to: string;
  error: string;
  is_test: boolean;
  sent_at: string | null;
  customer: string;
};

/**
 * نوع داده «Thread».
 * فیلدها (4): conversation، thread، followups، meta.
 */
export type Thread = {
  conversation: ConvRow;
  thread: ThreadItem[];
  followups: FollowUp[];
  meta: { first_response_seconds: number | null; reopened_count: number; survey_sent_at: string | null };
};

/**
 * نوع داده «ContactPanel».
 * فیلدها (21): id، name، phone، email، notes، usernames، tags، orders_count، total_spent،
 * last_purchase_at، last_activity_at، first_seen_at و 9 مورد دیگر.
 */
export type ContactPanel = {
  id: number;
  name: string;
  phone: string;
  email: string;
  notes: string;
  usernames: string[];
  tags: string[];
  orders_count: number;
  total_spent: number;
  last_purchase_at: string | null;
  last_activity_at: string | null;
  first_seen_at: string;
  opt_out: Record<string, boolean>;
  source: string;
  is_test: boolean;
  segments: string[];
  customers: { id: number; channel: string; name: string; matched_by: string }[];
  conversations: { id: number; channel: string; state: string; updated_at: string; is_test: boolean }[];
  orders: { id: number; status: string; status_title: string; total: number; at: string; items: number }[];
  history: { id: number; role: string; text: string; at: string; channel: string; conversation_id: number }[];
  channels?: string[];
};

/**
 * نوع داده «Canned».
 * فیلدها (6): id، title، shortcut، text، channels، use_count.
 */
export type Canned = { id: number; title: string; shortcut: string; text: string; channels: string[]; use_count: number };

/**
 * نوع داده «Settings».
 * فیلدها (30): assignment_mode، assign_when، assign_only_online، sla_first_response_min،
 * sla_warn_percent، sla_pause_off_hours، working_hours، bot_enabled، bot_min_confidence،
 * bot_handoff_keywords، bot_handoff_keywords_effective، bot_offhours و 18 مورد دیگر.
 */
export type Settings = {
  assignment_mode: "MANUAL" | "ROUND_ROBIN" | "BY_CHANNEL" | "BY_SKILL";
  assign_when: "HANDOFF" | "ALWAYS";
  assign_only_online: boolean;
  sla_first_response_min: number;
  sla_warn_percent: number;
  sla_pause_off_hours: boolean;
  working_hours: { days?: number[]; start?: string; end?: string };
  bot_enabled: boolean;
  bot_min_confidence: number;
  bot_handoff_keywords: string[];
  bot_handoff_keywords_effective: string[];
  bot_offhours: "BOT" | "MESSAGE" | "QUEUE";
  bot_offhours_default_message: string;
  offhours_message: string;
  greeting_message: string;
  handoff_message: string;
  handoff_default_message: string;
  survey_enabled: boolean;
  survey_text: string;
  survey_delay_min: number;
  payment_reminder_enabled: boolean;
  payment_reminder_hours: number;
  payment_reminder_max: number;
  payment_reminder_text: string;
  rate_limits: Record<string, number>;
  merge_by_username: boolean;
  widget: Record<string, string | boolean>;
  public_base_url: string;
  default_working_hours: { days: number[]; start: string; end: string };
  open_now: boolean;
};

/**
 * نوع داده «TeamRow».
 * فیلدها (17): username، name، role، role_title?، status، status_note، open، max_open، replies،
 * avg_response_seconds، avg_first_response_seconds، conversations_answered و 5 مورد دیگر.
 */
export type TeamRow = {
  username: string;
  name: string;
  role: string | null;
  role_title?: string;
  status: PresenceStatus;
  status_note: string;
  open: number;
  max_open: number;
  replies: number;
  avg_response_seconds: number | null;
  avg_first_response_seconds: number | null;
  conversations_answered: number;
  sla_breaches: number;
  accepts_chats: boolean;
  channels: string[];
  skills: string[];
  last_seen_at: string | null;
};

/**
 * نوع داده «Stats».
 * فیلدها (10): days، open، waiting_for_person، unassigned، resolved، sla_breaches،
 * avg_first_response_seconds، bot_handoffs، per_channel، survey.
 */
export type Stats = {
  days: number;
  open: number;
  waiting_for_person: number;
  unassigned: number;
  resolved: number;
  sla_breaches: number;
  avg_first_response_seconds: number | null;
  bot_handoffs: number;
  per_channel: Record<string, { open: number; closed: number }>;
  survey: {
    answered: number;
    average: number | null;
    distribution: Record<string, number>;
    by_agent: Record<string, { average: number; count: number }>;
    sent: number;
  };
};

/**
 * نوع داده «ChannelField».
 * فیلدها (6): key، label، secret?، kind?، placeholder?، help?.
 */
export type ChannelField = {
  key: string;
  label: string;
  secret?: boolean;
  kind?: "list" | "bool";
  placeholder?: string;
  help?: string;
};

/**
 * نوع داده «ChannelInfo».
 * فیلدها (33): kind، title، summary، fields، steps، limits، docs، needs_owner_account، mode_hint،
 * enabled، ready، mode و 21 مورد دیگر.
 */
export type ChannelInfo = {
  kind: string;
  title: string;
  summary: string;
  fields: ChannelField[];
  steps: string[];
  limits: string;
  docs: string;
  needs_owner_account: boolean;
  mode_hint: string;
  enabled: boolean;
  ready: boolean;
  mode: "AUTO" | "WEBHOOK" | "POLLING";
  masked_token: string;
  has_token?: boolean;
  config: Record<string, unknown>;
  has_app_secret: boolean;
  has_verify_token?: boolean;
  /** فقط برای کسی که اجازهٔ تنظیمات دارد پر است (نشانی وب‌هوک یک رمز است). */
  hook_url: string;
  can_see_keys?: boolean;
  /** «این سرور به پلتفرم دسترسی ندارد» (فقط تلگرام): دسترس‌پذیریِ واقعی از همین سرور. */
  network?: { reachable: boolean; checked_at: string; message: string; via?: "direct" | "proxy"; proxy?: string; service?: string; settings_path?: string };
  /** مسیرِ تماس‌های این پلتفرم از سرور: مستقیم یا از راهِ پراکسیِ تنظیم‌شده (تنظیمات › پراکسی و VPN) + آخرین آزمایشِ سلامت. */
  egress?: { service: string; title: string; via: "direct" | "proxy"; proxy_name: string; state: "ok" | "partial" | "down" | "unknown"; stale: boolean; detail: string; checked_at: string | null; settings_path: string; note: string };
  health: { ok: boolean | null; detail: string; checked_at: string | null; account: string };
  last_inbound_at: string | null;
  last_outbound_at: string | null;
  last_poll_at: string | null;
  last_error: string;
  last_error_at: string | null;
  inbound_count: number;
  outbound_count: number;
  snippet?: string;
  widget_key?: string;
  sms?: { paused: boolean; forwarding: boolean; online: number; phones: { name: string; online: boolean; sms_ready: boolean | null; battery: number | null }[] };
  can_toggle_forwarding?: boolean;
};

/** نشانی‌ای که کدِ ویجت و نشانیِ وب‌هوک‌ها روی آن ساخته می‌شود. */
export type PublicAddress = {
  url: string;
  source: "setting" | "site" | "request";
  secure: boolean;
  warning: string;
  configured: string;
};

export type SegmentRule = { field: string; op: string; value?: string | number | boolean | null };
export type SegmentRules = { match?: "all" | "any"; rules: SegmentRule[] };

/**
 * نوع داده «Segment».
 * فیلدها (7): id، name، description، rules، builtin، builtin_key، count.
 */
export type Segment = {
  id: number;
  name: string;
  description: string;
  rules: SegmentRules;
  builtin: boolean;
  builtin_key: string;
  count: number | null;
};
export type SegmentField = { key: string; kind: string; label: string };

/**
 * نوع داده «ContactRow».
 * فیلدها (12): id، name، phone، usernames، tags، orders_count، total_spent، last_purchase_at،
 * last_activity_at، opt_out، is_test، channels?.
 */
export type ContactRow = {
  id: number;
  name: string;
  phone: string;
  usernames: string[];
  tags: string[];
  orders_count: number;
  total_spent: number;
  last_purchase_at: string | null;
  last_activity_at: string | null;
  opt_out: Record<string, boolean>;
  is_test: boolean;
  channels?: string[];
};

/**
 * نوع داده «BroadcastRow».
 * فیلدها (22): id، name، text، channels، segment_id، segment_name، status، status_title، dedupe،
 * is_test، created_by، approved_by و 10 مورد دیگر.
 */
export type BroadcastRow = {
  id: number;
  name: string;
  text: string;
  channels: string[];
  segment_id: number | null;
  segment_name: string;
  status: string;
  status_title: string;
  dedupe: boolean;
  is_test: boolean;
  created_by: string;
  approved_by: string;
  approved_at: string | null;
  review_note: string;
  scheduled_at: string | null;
  started_at: string | null;
  finished_at: string | null;
  stats: Record<string, number | Record<string, number>>;
  created_at: string;
  can_approve?: boolean;
  cannot_approve_reason?: string;
  recipients_sample?: { channel: string; status: string; status_title?: string; skip_reason: string; skip_reason_title?: string; error: string; contact__name: string; contact__phone: string }[];
};

/**
 * نوع داده «BroadcastPreview».
 * فیلدها (8): people، recipients، per_channel، skipped، channels_off، samples، estimated_minutes،
 * warnings.
 */
export type BroadcastPreview = {
  people: number;
  recipients: number;
  per_channel: Record<string, number>;
  skipped: { opted_out: number; no_address: number; channel_off: number };
  channels_off: string[];
  samples: { to: string; channel: string; text: string }[];
  estimated_minutes: number;
  warnings: string[];
};

/**
 * نوع داده «WebhookRow».
 * فیلدها (9): id، url، events، active، failure_count، last_status، last_delivery_at، secret?،
 * deliveries?.
 */
export type WebhookRow = {
  id: number;
  url: string;
  events: string[];
  active: boolean;
  failure_count: number;
  last_status: string;
  last_delivery_at: string | null;
  secret?: string;
  deliveries?: { id: number; event: string; status: string; attempts: number; response_code: number | null; error: string; created_at: string }[];
};

// ------------------------------------------------------------ constants

/**
 * ثابت «CHANNEL_COLOR»: رنگِ کانال.
 * کلیدها: TELEGRAM، BALE، EITAA، RUBIKA، WEBCHAT، SMS، INSTAGRAM، WHATSAPP، WEB، API.
 */
export const CHANNEL_COLOR: Record<string, string> = {
  TELEGRAM: "#229ed9",
  BALE: "#39b54a",
  EITAA: "#f58220",
  RUBIKA: "#e0457b",
  WEBCHAT: "#8b7bff",
  SMS: "#8a94a8",
  INSTAGRAM: "#c13584",
  WHATSAPP: "#25d366",
  WEB: "#8b7bff",
  API: "#64748b",
};

/**
 * ثابت «CHANNEL_TITLE»: عنوانِ کانال.
 * کلیدها: TELEGRAM، BALE، EITAA، RUBIKA، WEBCHAT، SMS، INSTAGRAM، WHATSAPP، WEB، API.
 */
export const CHANNEL_TITLE: Record<string, string> = {
  TELEGRAM: "تلگرام",
  BALE: "بله",
  EITAA: "ایتا",
  RUBIKA: "روبیکا",
  WEBCHAT: "چت سایت",
  SMS: "پیامک",
  INSTAGRAM: "اینستاگرام",
  WHATSAPP: "واتساپ",
  WEB: "چت سایت و پنل",
  API: "API",
};

/**
 * ثابت «STATE_TITLE»: عنوانِ وضعیت.
 * کلیدها: AI، HUMAN، ESCALATED، RESOLVED.
 */
export const STATE_TITLE: Record<string, string> = {
  AI: "ربات جواب می‌دهد",
  HUMAN: "با تیم",
  ESCALATED: "منتظر تیم",
  RESOLVED: "بسته شد",
};

/**
 * ثابت «ASSIGN_TITLE»: تخصیصِ عنوان.
 * کلیدها: MANUAL، ROUND_ROBIN، BY_CHANNEL، BY_SKILL.
 */
export const ASSIGN_TITLE: Record<string, string> = {
  MANUAL: "دستی (هر کس خودش برمی‌دارد)",
  ROUND_ROBIN: "نوبتی بین آنلاین‌ها",
  BY_CHANNEL: "بر اساس کانال",
  BY_SKILL: "بر اساس مهارت",
};

/**
 * ثابت «PRESENCE_TITLE»: presence عنوان.
 * کلیدها: ONLINE، BUSY، OFFLINE.
 */
export const PRESENCE_TITLE: Record<PresenceStatus, string> = {
  ONLINE: "آنلاین",
  BUSY: "مشغول",
  OFFLINE: "آفلاین",
};

/**
 * ثابت «WEEKDAYS»: weekdays — آرایه با 7 عنصر.
 */
export const WEEKDAYS: { n: number; label: string }[] = [
  { n: 5, label: "شنبه" },
  { n: 6, label: "یکشنبه" },
  { n: 0, label: "دوشنبه" },
  { n: 1, label: "سه‌شنبه" },
  { n: 2, label: "چهارشنبه" },
  { n: 3, label: "پنجشنبه" },
  { n: 4, label: "جمعه" },
];

/** نقش‌ها و وضعیت‌های فنی به فارسی؛ پنل هرگز کدِ انگلیسی (OWNER، SENT، opted_out) را چاپ نمی‌کند. */
export const ROLE_TITLE: Record<string, string> = {
  OWNER: "مالک",
  ADMIN: "مدیر",
  MARKETING: "بازاریابی",
  CONTENT: "مدیر محتوا",
  SUPPORT: "پشتیبانی",
  VIEWER: "بازدیدکننده",
};

/**
 * ثابت «RECIPIENT_STATUS_TITLE»: عنوانِ وضعیتِ گیرنده.
 * کلیدها: QUEUED، SENT، FAILED، SKIPPED.
 */
export const RECIPIENT_STATUS_TITLE: Record<string, string> = {
  QUEUED: "در صف",
  SENT: "فرستاده شد",
  FAILED: "ناموفق",
  SKIPPED: "رد شد",
};

/**
 * ثابت «SKIP_REASON_TITLE»: skip عنوانِ دلیل.
 * کلیدها: opted_out، cancelled، no_address، channel_off.
 */
export const SKIP_REASON_TITLE: Record<string, string> = {
  opted_out: "پیام تبلیغاتی را لغو کرده است",
  cancelled: "ارسال لغو شد",
  no_address: "راه ارسال ندارد",
  channel_off: "کانال خاموش است",
};
