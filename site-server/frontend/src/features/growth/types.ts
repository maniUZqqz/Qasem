/**
 * Types of the Growth Engine API (`/api/v1/growth/`). They mirror the serializers in
 * `backend/apps/growth_engine/*`; the vocabulary (statuses, kinds, countries) is fetched from
 * `GET /growth/meta/` so it has one source of truth.
 */

export type Choice = { value: string; label: string };

/**
 * نوع داده «Meta».
 * فیلدها (8): statuses، origins، contact_kinds، business_types، activity_kinds، countries، csv،
 * limits.
 */
export type Meta = {
  statuses: Choice[];
  origins: Choice[];
  contact_kinds: Choice[];
  business_types: Choice[];
  activity_kinds: Choice[];
  countries: { code: string; name: string }[];
  csv: {
    max_bytes: number;
    max_rows: number;
    targets: { key: string; label: string; multi: boolean }[];
    default_country: string;
  };
  limits: { bulk_max_ids: number; export_max_rows: number };
};

/**
 * نوع داده «Paged».
 * فیلدها (4): count، next، previous، results.
 */
export type Paged<T> = { count: number; next: string | null; previous: string | null; results: T[] };

export type FieldError = { field: string; code: string; message: string };

export type Tag = { id: number; name: string; color: string };

/**
 * نوع داده «LeadRow».
 * فیلدها (21): id، display_name، business_name، website، instagram_url، category، city، country،
 * country_name، status، status_label، origin و 9 مورد دیگر.
 */
export type LeadRow = {
  id: number;
  display_name: string;
  business_name: string;
  website: string;
  instagram_url: string;
  category: string;
  city: string;
  country: string;
  country_name: string;
  status: string;
  status_label: string;
  origin: string;
  origin_label: string;
  is_archived: boolean;
  tags: Tag[];
  phone: string;
  email: string;
  created_at: string;
  updated_at: string;
  /** set once the compliance module is installed */
  do_not_contact?: boolean;
  /** rule-based reachability score (0-100) with its reasons; no AI */
  reach?: { value: number; level: "high" | "medium" | "low"; label: string; reasons: { text: string; points: number }[] };
};

/** where a value came from: `manual`, a CSV row, or a website extraction run */
export type SourceInfo = {
  kind: "manual" | "csv" | "extract" | "osm" | "search" | "other";
  file?: string;
  row?: number | null;
  run?: number | null;
  ref?: string;
  object?: string;
  url?: string;
  provider?: string;
  host?: string;
};

/**
 * نوع «Provenance» = Record<string, { source: string; at: string; by: number | null }>.
 */
export type Provenance = Record<string, { source: string; at: string; by: number | null }>;

/**
 * نوع داده «Contact».
 * فیلدها (12): id، kind، kind_label، value، label، is_primary، source_ref، source، source_url،
 * evidence، confidence، created_at.
 */
export type Contact = {
  id: number;
  kind: string;
  kind_label: string;
  value: string;
  label: string;
  is_primary: boolean;
  source_ref: string;
  source: SourceInfo;
  source_url: string;
  evidence: string;
  confidence: number | null;
  created_at: string;
};

/**
 * نوع داده «Profile».
 * فیلدها (7): language، business_type، business_type_label، product_categories، product_names،
 * address، provenance.
 */
export type Profile = {
  language: string;
  business_type: string;
  business_type_label: string;
  product_categories: string[];
  product_names: string[];
  address: string;
  provenance: Provenance;
};

/**
 * نوع داده «LeadSourceRow».
 * فیلدها (9): id، provider، provider_label، source_ref، source، source_url، discovered_at، job_id،
 * created_by.
 */
export type LeadSourceRow = {
  id: number;
  provider: string;
  provider_label: string;
  source_ref: string;
  source: SourceInfo;
  source_url: string;
  discovered_at: string;
  job_id: number | null;
  created_by: string;
};

/**
 * نوع «LeadDetail» = LeadRow & { description: string; provenance: Provenance; profile: Profile;
 * contacts: Cont….
 */
export type LeadDetail = LeadRow & {
  description: string;
  provenance: Provenance;
  profile: Profile;
  contacts: Contact[];
  sources: LeadSourceRow[];
  created_by_name: string;
  notes_count: number;
};

/**
 * نوع داده «Note».
 * فیلدها (6): id، body، author، author_name، created_at، updated_at.
 */
export type Note = { id: number; body: string; author: number | null; author_name: string; created_at: string; updated_at: string };

/**
 * نوع داده «Activity».
 * فیلدها (10): id، kind، kind_label، actor، actor_name، summary، data، source_ref، source،
 * created_at.
 */
export type Activity = {
  id: number;
  kind: string;
  kind_label: string;
  actor: number | null;
  actor_name: string;
  summary: string;
  data: Record<string, unknown>;
  source_ref: string;
  source: SourceInfo | null;
  created_at: string;
};

/**
 * نوع «TagWithCount» = Tag & { lead_count: number }.
 */
export type TagWithCount = Tag & { lead_count: number };

// ------------------------------------------------------------------ duplicates / merge

/**
 * نوع داده «MergePreview».
 * فیلدها (5): fields، contacts_new، contacts_known، contacts_elsewhere، tags_new.
 */
export type MergePreview = {
  fields: { field: string; label: string; existing: string; incoming: string; state: "fill" | "same" | "conflict" }[];
  contacts_new: { kind: string; value: string }[];
  contacts_known: { kind: string; value: string }[];
  contacts_elsewhere: { kind: string; value: string; lead_id: number }[];
  tags_new: string[];
};

export type DuplicateItem = {
  lead: LeadRow;
  matched_on: { kind: string; value: string; normalized: string }[];
  merge_preview?: MergePreview;
};

// ------------------------------------------------------------------ discovery

/**
 * نوع «ManualMode»: یکی از "website_url"، "instagram_url"، "business_name"، "manual".
 */
export type ManualMode = "website_url" | "instagram_url" | "business_name" | "manual";

/**
 * نوع داده «ManualInput».
 * فیلدها (16): mode، business_name?، website?، instagram?، phone?، email?، whatsapp?، telegram?،
 * category?، description?، country?، city? و 4 مورد دیگر.
 */
export type ManualInput = {
  mode: ManualMode;
  business_name?: string;
  website?: string;
  instagram?: string;
  phone?: string;
  email?: string;
  whatsapp?: string;
  telegram?: string;
  category?: string;
  description?: string;
  country?: string;
  city?: string;
  note?: string;
  tags?: string[];
  address?: string;
  resolution?: { action: "merge" | "skip"; target_lead?: number; overwrite_fields?: string[] };
};

/**
 * نوع داده «ManualCheck».
 * فیلدها (4): valid، errors، duplicates، similar.
 */
export type ManualCheck = { valid: boolean; errors: FieldError[]; duplicates: DuplicateItem[]; similar: LeadRow[] };

/**
 * نوع داده «CsvUpload».
 * فیلدها (10): upload_id، file_name، size، encoding، delimiter، total_rows، headers، sample_rows،
 * suggested_mapping، targets.
 */
export type CsvUpload = {
  upload_id: string;
  file_name: string;
  size: number;
  encoding: string;
  delimiter: string;
  total_rows: number;
  headers: string[];
  sample_rows: { row: number; cells: string[] }[];
  suggested_mapping: Record<string, string>;
  targets: { key: string; label: string; multi: boolean }[];
};

/**
 * نوع داده «CsvCheck».
 * فیلدها (6): total_rows، valid_rows، error_rows، errors، sample، mapping.
 */
export type CsvCheck = {
  total_rows: number;
  valid_rows: number;
  error_rows: number;
  errors: { row: number; errors: FieldError[] }[];
  sample: {
    row: number;
    ok: boolean;
    errors: FieldError[];
    summary: {
      business_name: string;
      website: string;
      instagram: string;
      phones: string[];
      emails: string[];
      city: string;
      country: string;
      category: string;
      tags: string[];
    };
  }[];
  mapping: Record<string, string>;
};

/**
 * نوع «JobStatus»: یکی از "queued"، "running"، "completed"، "failed"، "cancelled".
 */
export type JobStatus = "queued" | "running" | "completed" | "failed" | "cancelled";

/**
 * نوع داده «DiscoveryJob».
 * فیلدها (26): id، kind، kind_label، status، status_label، file_name، encoding، total_items،
 * processed_items، progress، created_count، merged_count و 14 مورد دیگر.
 */
export type DiscoveryJob = {
  id: number;
  kind: string;
  kind_label: string;
  status: JobStatus;
  status_label: string;
  file_name: string;
  encoding: string;
  total_items: number;
  processed_items: number;
  progress: number;
  created_count: number;
  merged_count: number;
  skipped_count: number;
  duplicate_count: number;
  error_count: number;
  error: string;
  stalled: boolean;
  can_resume: boolean;
  cancel_requested: boolean;
  attempts: number;
  queued_at: string;
  started_at: string | null;
  finished_at: string | null;
  created_by_name: string;
  /** the licence / source line of a provider search (e.g. "© OpenStreetMap contributors (ODbL)") */
  attribution?: string;
  params: {
    mapping?: Record<string, string>;
    default_country?: string;
    default_city?: string;
    tags?: string[];
    extract_after?: boolean;
    provider?: string;
    category?: string;
    category_label?: string;
    city?: string;
    country?: string;
    max_results?: number;
    require_contact?: boolean;
    attribution?: string;
    attribution_url?: string;
    empty_note?: string;
  };
};

/**
 * نوع داده «JobRow».
 * فیلدها (10): id، row_number، status، status_label، raw، errors، matches، matched_lead_id،
 * resolved_at، merge_preview?.
 */
export type JobRow = {
  id: number;
  row_number: number;
  status: "error" | "duplicate" | "merged" | "skipped" | "created";
  status_label: string;
  raw: Record<string, string>;
  errors: FieldError[];
  matches: { lead_id: number; name: string; matched_on: { kind: string; value: string }[] }[];
  matched_lead_id: number | null;
  resolved_at: string | null;
  merge_preview?: MergePreview;
};

// ------------------------------------------------------------------ dashboard

/** نرخِ تبدیل: شمارش‌ها و درصدها (null = نمونه هنوز کم است). */
export type ConversionRow = { contacted: number; replied: number; interested: number; won: number; reply_rate: number | null; interest_rate: number | null; win_rate: number | null };

/**
 * نوع داده «Dashboard».
 * فیلدها (11): generated_at، totals، by_status، by_origin، top_cities، daily، pending_duplicates،
 * recent_jobs، recent_activity، conversion، extra، coming_soon.
 */
export type Dashboard = {
  conversion: { total: ConversionRow; by_channel: (ConversionRow & { key: string; label: string })[]; min_sample: number };
  generated_at: string;
  totals: {
    leads: number;
    new_7d: number;
    with_website: number;
    with_instagram: number;
    archived: number;
    with_phone: number;
    with_email: number;
    with_contact_form: number;
  };
  by_status: { status: string; label: string; count: number }[];
  by_origin: { origin: string; label: string; count: number }[];
  top_cities: { city: string; count: number }[];
  daily: { date: string; value: number }[];
  pending_duplicates: number;
  recent_jobs: {
    id: number;
    file_name: string;
    status: JobStatus;
    status_label: string;
    progress: number;
    created_count: number;
    duplicate_count: number;
    error_count: number;
    total_items: number;
    queued_at: string;
    created_by_name: string;
  }[];
  recent_activity: { id: number; lead_id: number; lead_name: string; kind: string; kind_label: string; summary: string; actor_name: string; created_at: string }[];
  /** blocks contributed by other modules (extraction, outreach ...): see their own types */
  extra: Record<string, Record<string, unknown>>;
  coming_soon: { key: string; title: string; milestone: string }[];
};

// ------------------------------------------------------------------ extraction (shape fixed in docs/growth-engine/DESIGN-EXT.md)

/**
 * نوع داده «ExtractionFinding».
 * فیلدها (7): field، value، source_url، evidence، confidence، applied، reason.
 */
export type ExtractionFinding = {
  field: string;
  value: string;
  source_url: string;
  evidence: string;
  confidence: number | null;
  applied: boolean;
  reason: string;
};

/**
 * نوع داده «ExtractionPage».
 * فیلدها (8): url، kind، status، outcome، outcome_label، elapsed_ms، bytes، note.
 */
export type ExtractionPage = {
  url: string;
  kind: string;
  status: number;
  outcome: string;
  outcome_label: string;
  elapsed_ms: number;
  bytes: number;
  note: string;
};

/**
 * نوع داده «ExtractionRunInfo».
 * فیلدها (13): id، job_id، status، status_label، reason، reason_label، started_at، finished_at،
 * pages_fetched، robots_state، contacts_added، findings و 1 مورد دیگر.
 */
export type ExtractionRunInfo = {
  id: number;
  job_id: number | null;
  status: "queued" | "running" | "done" | "failed" | "skipped";
  status_label: string;
  reason: string;
  reason_label: string;
  started_at: string | null;
  finished_at: string | null;
  pages_fetched: number;
  robots_state: string;
  contacts_added: number;
  findings: ExtractionFinding[];
  pages: ExtractionPage[];
};

/**
 * نوع داده «ExtractionJobInfo».
 * فیلدها (18): id، status، status_label، scope، progress، total_items، processed_items، runs_done،
 * runs_failed، runs_skipped، pages_fetched، contacts_added و 6 مورد دیگر.
 */
export type ExtractionJobInfo = {
  id: number;
  status: JobStatus;
  status_label: string;
  scope: "single" | "selected" | "csv_import";
  progress: number;
  total_items: number;
  processed_items: number;
  runs_done: number;
  runs_failed: number;
  runs_skipped: number;
  pages_fetched: number;
  contacts_added: number;
  error: string;
  stalled: boolean;
  can_resume: boolean;
  queued_at: string;
  finished_at: string | null;
  created_by_name: string;
};

// ------------------------------------------------------------------ extraction: the job with its runs, and the lead's runs

/**
 * نوع داده «ExtractionRunBrief».
 * فیلدها (9): id، lead_id، lead_name، status، status_label، reason، reason_label، pages_fetched،
 * contacts_added.
 */
export type ExtractionRunBrief = {
  id: number;
  lead_id: number;
  lead_name: string;
  status: string;
  status_label: string;
  reason: string;
  reason_label: string;
  pages_fetched: number;
  contacts_added: number;
};

/**
 * نوع «ExtractionJobDetail» = ExtractionJobInfo & { runs?: ExtractionRunBrief[] }.
 */
export type ExtractionJobDetail = ExtractionJobInfo & { runs?: ExtractionRunBrief[] };

export type ExtractionLeadRuns = { runs: ExtractionRunInfo[] };

/** compliance: why a lead goes on the do-not-contact list */
export type DncReason = "opt_out" | "asked_not_to_contact" | "complaint" | "invalid_contact" | "other";

/** result of POST /growth/discovery/manual/ */
export type ManualResult =
  | { result: "created"; lead: LeadRow }
  | {
      result: "merged";
      lead: LeadRow;
      filled: string[];
      overwritten: string[];
      conflicts: { field: string; label: string; existing: string; incoming: string }[];
      contacts_added: { kind: string; value: string }[];
      contacts_skipped: { kind: string; value: string; reason: string; lead_id?: number }[];
    }
  | { result: "skipped" };

/** result of POST /growth/discovery/jobs/<id>/resolve/ */
export type ResolveResult = { resolved: number; merged: number; skipped: number; created: number; remaining: number };

// ------------------------------------------------------------------ automatic discovery (M3)

/**
 * نوع داده «ProviderSetting».
 * فیلدها (5): name، label، type، default?، help?.
 */
export type ProviderSetting = { name: string; label: string; type: "lines" | "url" | "int" | "text"; default?: unknown; help?: string };

/**
 * نوع داده «DiscoveryProvider».
 * فیلدها (19): key، label، description، kind، needs_key، enabled، ready، not_ready_reason،
 * attribution، attribution_url، license_note، max_results_limit و 7 مورد دیگر.
 */
export type DiscoveryProvider = {
  key: string;
  label: string;
  description: string;
  kind: "map" | "search";
  needs_key: boolean;
  enabled: boolean;
  ready: boolean;
  not_ready_reason: string;
  attribution: string;
  attribution_url: string;
  license_note: string;
  max_results_limit: number;
  categories: { key: string; label: string; tags: string[] }[];
  settings_schema: ProviderSetting[];
  settings: Record<string, unknown>;
  /** which secrets are SET; their values never come to the browser */
  secrets: Record<string, { label: string; is_set: boolean }>;
  source_provider: string;
  usage_today?: number;
  daily_cap?: number;
};

/**
 * نوع داده «SearchCheck».
 * فیلدها (5): ok، summary، attribution، place، notes.
 */
export type SearchCheck = {
  ok: boolean;
  summary: string;
  attribution: string;
  place: { name: string; cached: boolean; osm_url: string } | null;
  notes: string[];
};
