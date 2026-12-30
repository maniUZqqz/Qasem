/** Types of the «مشتری‌یاب» API (`/api/v1/growth/finder/…`). The server is the source of truth: these only describe its answers. */

export type Paged<T> = { count: number; next: string | null; previous: string | null; results: T[] };

/**
 * نوع داده «BusinessTypeInfo».
 * فیلدها (7): key، label، group، group_label، has_map، terms، osm.
 */
export type BusinessTypeInfo = { key: string; label: string; group: string; group_label: string; has_map: boolean; terms: string[]; osm: string[] };

/**
 * نوع داده «PresetInfo».
 * فیلدها (10): key، name، description، product، store_id، spec، has_pitch، types، cities،
 * needs_node.
 */
export type PresetInfo = { key: string; name: string; description: string; product: string; store_id: number | null; spec: MissionSpec; has_pitch: boolean; types: string[]; cities: string[]; needs_node: boolean };

/**
 * نوع داده «SourceInfo».
 * فیلدها (7): key، label، needs_node، needs_key، default، help، key_set?.
 */
export type SourceInfo = { key: string; label: string; needs_node: boolean; needs_key: boolean; default: boolean; help: string; key_set?: boolean };

/**
 * نوع داده «StageInfo».
 * فیلدها (5): key، label، tone، statuses، primary.
 */
export type StageInfo = { key: string; label: string; tone: "neutral" | "brand" | "ok" | "warn" | "bad" | "info"; statuses: string[]; primary: string };
export type ChannelInfo = { key: string; label: string; manual: boolean };

/**
 * نوع داده «NodeState».
 * فیلدها (4): known، online، ready، message.
 */
export type NodeState = { known: boolean; online: boolean; ready: boolean; message: string };

/**
 * نوع «EngineProbe» = Record<string, { label: string; ok: boolean; results: number; message: string;
 * resting?: ….
 */
export type EngineProbe = Record<string, { label: string; ok: boolean; results: number; message: string; resting?: boolean }>;

/**
 * نوع داده «FinderMeta».
 * فیلدها (15): types، groups، presets، sources، stages، channels، budget_limits، budget_defaults،
 * stores، products، node، engines و 3 مورد دیگر.
 */
export type FinderMeta = {
  types: BusinessTypeInfo[];
  groups: Record<string, string>;
  presets: PresetInfo[];
  sources: SourceInfo[];
  stages: StageInfo[];
  channels: ChannelInfo[];
  budget_limits: Record<string, { min: number; max: number }>;
  budget_defaults: Record<string, number>;
  stores: { id: number; name: string }[];
  products: { key: string; label: string; short: string }[];
  node: { crawl: NodeState; instagram: NodeState };
  engines: { at?: string; engines?: EngineProbe; cooldown?: Record<string, { until: string; reason: string }>; brave_api?: boolean };
  outreach: { sending_enabled: boolean; emergency_stop: boolean; daily_cap: number; cap_remaining: number; identity_problems: string[]; sms_room: number };
  individuals: { tag: string; note: string };
  attribution: string;
};

/**
 * نوع داده «Pitch».
 * فیلدها (6): brand?، what?، benefit?، cta?، voice?، sms?.
 */
export type Pitch = { brand?: string; what?: string; benefit?: string; cta?: string; voice?: string; sms?: string; link?: string };

/**
 * نوع داده «MissionSpec».
 * فیلدها (18): business_types، keywords، cities، language، sources، budget، directory_urls?،
 * execution?، size?، require_contact?، max_results?، min_score? و 6 مورد دیگر.
 */
export type MissionSpec = {
  business_types: string[];
  keywords: string[];
  cities: string[];
  language: string;
  sources: Record<string, boolean>;
  budget: Record<string, number>;
  directory_urls?: string[];
  execution?: string;
  size?: string;
  require_contact?: boolean;
  max_results?: number;
  min_score?: number;
  exclude_words?: string[];
  tag?: string;
  pitch?: Pitch;
  ig_hashtags?: string[];
  ig_locations?: string[];
  include_individuals?: boolean;
};

export type CityReport = { cities: Record<string, { leads: number }>; empty: string[]; notes: Record<string, string> };

/**
 * نوع داده «RunSummary».
 * فیلدها (32): city_report?، id، mission_id، mission_name، trigger، status، state_label، paused،
 * pause_requested، cancel_requested، stage، stage_label و 20 مورد دیگر.
 */
export type RunSummary = {
  city_report?: CityReport;
  id: number;
  mission_id: number;
  mission_name: string;
  trigger: string;
  status: "queued" | "running" | "completed" | "failed" | "cancelled";
  state_label: string;
  paused: boolean;
  pause_requested: boolean;
  cancel_requested: boolean;
  stage: string;
  stage_label: string;
  progress: number;
  message: string;
  error: string;
  tasks: { total: number; done: number; failed: number; waiting_node: number };
  found: number;
  unique: number;
  created: number;
  merged: number;
  skipped: number;
  pages: number;
  bytes: number;
  cache_hits: number;
  out_of_area?: number;
  usage: { requests?: number; bytes?: number; seconds?: number; failures?: number; per_host?: Record<string, number> };
  parked_until: string | null;
  queued_at: string;
  started_at: string | null;
  finished_at: string | null;
  stalled: boolean;
  attempts: number;
};

/**
 * نوع داده «LogRow».
 * فیلدها (4): id، level، message، created_at.
 */
export type LogRow = { id: number; level: "info" | "warn" | "error"; message: string; created_at: string };

/**
 * نوع «RunDetail» = RunSummary & { by_source: Record<string, Record<string, number>>; sample: {
 * name: string;….
 */
export type RunDetail = RunSummary & {
  by_source: Record<string, Record<string, number>>;
  sample: { name: string; city: string; state: string }[];
  logs: LogRow[];
  spec: MissionSpec;
  mission: { id: number; name: string };
};

/**
 * نوع داده «Mission».
 * فیلدها (21): id، name، preset_key، store_id، store_name، product، spec، types_label، cities،
 * schedule_days، enabled، next_run_at و 9 مورد دیگر.
 */
export type Mission = {
  id: number;
  name: string;
  preset_key: string;
  store_id: number | null;
  store_name: string;
  product: string;
  spec: MissionSpec;
  types_label: string[];
  cities: string[];
  schedule_days: number;
  enabled: boolean;
  next_run_at: string | null;
  last_run_at: string | null;
  notes: string;
  is_archived: boolean;
  created_at: string;
  findings: number;
  drafts: number;
  last_run: RunSummary | null;
  active_run: number | null;
  outreach: Record<string, number>;
};

export type Reason = { text: string; points: number };

/**
 * نوع داده «PhoneRow».
 * فیلدها (4): value، display، mobile، primary.
 */
export type PhoneRow = { value: string; display: string; mobile: boolean; primary: boolean };

/**
 * نوع داده «Result».
 * فیلدها (31): id، lead_id، mission_id، name، city، category، status، status_label، stage، score،
 * level، reasons و 19 مورد دیگر.
 */
export type Result = {
  id: number;
  lead_id: number;
  mission_id: number;
  name: string;
  city: string;
  category: string;
  status: string;
  status_label: string;
  stage: string;
  score: number;
  level: "high" | "medium" | "low";
  reasons: Reason[];
  matched: { types?: string[]; words?: string[]; fit_words?: string[]; sources?: string[] };
  phones: PhoneRow[];
  emails: string[];
  website: string;
  instagram: string;
  telegram: string;
  whatsapp: string;
  address: string;
  lat: number | null;
  lon: number | null;
  hours: string;
  rating: number | null;
  tags: string[];
  sources: string[];
  seen_count: number;
  first_seen: string;
  updated_at: string;
  missions: number;
  individual: boolean;
};

/**
 * نوع داده «MapPoint».
 * فیلدها (8): id، lead_id، name، score، stage، lat، lon، city.
 */
export type MapPoint = { id: number; lead_id: number; name: string; score: number; stage: string; lat: number; lon: number; city: string };

/**
 * نوع داده «BoardCard».
 * فیلدها (13): id، name، city، category، status، status_label، score، phone، website، instagram،
 * tags، next_due و 1 مورد دیگر.
 */
export type BoardCard = {
  id: number;
  name: string;
  city: string;
  category: string;
  status: string;
  status_label: string;
  score: number | null;
  phone: string;
  website: string;
  instagram: string;
  tags: string[];
  next_due: string | null;
  overdue: boolean;
};
export type Board = { stages: (StageInfo & { count: number; cards: BoardCard[] })[]; total: number };

/**
 * نوع داده «Reminder».
 * فیلدها (10): id، lead_id، lead_name، city، status، status_label، due_at، note، done_at، overdue.
 */
/** id خالی = خودِ برنامه پیدایش کرده (پیام گرفته و بی‌جواب مانده)، نه یادآورِ ثبت‌شده */
export type Reminder = { id: number | null; lead_id: number; lead_name: string; city: string; status: string; status_label: string; due_at: string; note: string; done_at: string | null; overdue: boolean };
export type Reminders = { counts: { overdue: number; today: number; week: number; open: number; silent: number }; silent_days?: number; items: Reminder[] };

/**
 * نوع داده «Draft».
 * فیلدها (20): id، mission_id، lead_id، lead_name، city، channel، channel_label، manual، recipient،
 * subject، body، warnings و 8 مورد دیگر.
 */
export type Draft = {
  id: number;
  mission_id: number;
  lead_id: number;
  lead_name: string;
  city: string;
  channel: string;
  channel_label: string;
  manual: boolean;
  recipient: string;
  subject: string;
  body: string;
  warnings: string[];
  status: "draft" | "approved" | "queued" | "sent_manual" | "rejected" | "blocked";
  status_label: string;
  block_reason: string;
  item_id: number | null;
  campaign_id: number | null;
  approved_at: string | null;
  updated_at: string;
  sms: { parts: number; length: number; encoding: string } | null;
};

/**
 * نوع داده «TaskRow».
 * فیلدها (12): id، stage، source، kind، label، status، attempts، error، result، not_before،
 * finished_at، waiting_job.
 */
export type TaskRow = { id: number; stage: string; source: string; kind: string; label: string; status: string; attempts: number; error: string; result: Record<string, unknown>; not_before: string | null; finished_at: string | null; waiting_job: boolean };
