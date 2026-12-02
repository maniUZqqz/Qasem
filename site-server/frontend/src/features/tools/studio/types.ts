/**
 * شکلِ داده‌هایی که APIِ استودیو (`/api/v1/studio/…`) برمی‌گرداند.
 * سریال‌سازی در backend/apps/projects/helpers.py است؛ این فایل آینه‌ی همان است.
 */

export type Pair = [string, string];

/**
 * نوع «ProjectStatus»: یکی از "draft"، "generated"، "error".
 */
export type ProjectStatus = "draft" | "generated" | "error";

/**
 * نوع داده «Project».
 * فیلدها (16): id، name، slug، description، status، status_display، last_error، source، is_imported،
 * brand_color، site_title، generated_at و 4 مورد دیگر.
 */
export type Project = {
  id: number;
  name: string;
  slug: string;
  description: string;
  status: ProjectStatus;
  status_display: string;
  last_error: string;
  source: "studio" | "imported";
  is_imported: boolean;
  brand_color: string;
  site_title: string;
  generated_at: string | null;
  created_at: string | null;
  updated_at: string | null;
  exists_on_disk: boolean;
  settings_module_name: string;
};

/**
 * نوع «ProjectDetail» = Project & { language_code: string; time_zone: string; allowed_hosts: string;
 * extra_apps: ….
 */
export type ProjectDetail = Project & {
  language_code: string;
  time_zone: string;
  allowed_hosts: string;
  extra_apps: string;
  extra_requirements: string;
  custom_settings: string;
  settings_module: string;
  urls_module: string;
  apps_dir: string;
  path: string;
};

/**
 * نوع «ProjectListItem» = Project & { preview_running: boolean; app_count: number; page_count:
 * number; }.
 */
export type ProjectListItem = Project & {
  preview_running: boolean;
  app_count: number;
  page_count: number;
};

/**
 * نوع داده «FieldT».
 * فیلدها (28): id، model، name، verbose_name_fa، field_type، field_type_display، max_length،
 * max_digits، decimal_places، null، blank، unique و 16 مورد دیگر.
 */
export type FieldT = {
  id: number;
  model: number;
  name: string;
  verbose_name_fa: string;
  field_type: string;
  field_type_display: string;
  max_length: number | null;
  max_digits: number | null;
  decimal_places: number | null;
  null: boolean;
  blank: boolean;
  unique: boolean;
  db_index: boolean;
  auto_now: boolean;
  auto_now_add: boolean;
  default: string;
  choices: string;
  help_text_fa: string;
  related_model: number | null;
  related_model_label: string;
  related_ref: string;
  on_delete: string;
  related_name: string;
  raw_code: string;
  order: number;
  is_relational: boolean;
  is_textual: boolean;
  target_label: string;
};

/**
 * نوع داده «RouteRef».
 * فیلدها (4): id، pattern، full_pattern، name.
 */
export type RouteRef = { id: number; pattern: string; full_pattern: string; name: string };

/**
 * نوع داده «ViewT».
 * فیلدها (26): id، app، app_name، name، label، kind، kind_display، model، model_name، description،
 * template_body، css و 14 مورد دیگر.
 */
export type ViewT = {
  id: number;
  app: number;
  app_name: string;
  name: string;
  label: string;
  kind: string;
  kind_display: string;
  model: number | null;
  model_name: string;
  description: string;
  template_body: string;
  css: string;
  paginate_by: number | null;
  ordering: string;
  form_fields: string;
  field_list: string[];
  login_required: boolean;
  success_url_name: string;
  context_object_name: string;
  custom_code: string;
  managed: boolean;
  order: number;
  class_name: string;
  template_name: string;
  needs_template: boolean;
  routes?: RouteRef[];
};

/**
 * نوع داده «ModelT».
 * فیلدها (24): id، app، app_name، name، label، verbose_name_fa، verbose_plural_fa، has_str،
 * str_field، ordering، in_admin، admin_list_display و 12 مورد دیگر.
 */
export type ModelT = {
  id: number;
  app: number;
  app_name: string;
  name: string;
  label: string;
  verbose_name_fa: string;
  verbose_plural_fa: string;
  has_str: boolean;
  str_field: string;
  ordering: string;
  in_admin: boolean;
  admin_list_display: string;
  admin_search_fields: string;
  admin_list_filter: string;
  list_display: string[];
  search_fields: string[];
  list_filter: string[];
  managed: boolean;
  raw_code: string;
  order: number;
  snake: string;
  field_count: number;
  fields?: FieldT[];
  views?: ViewT[];
};

/**
 * نوع داده «RouteT».
 * فیلدها (13): id، app، app_name، pattern، full_pattern، name، view، view_label، view_text، managed،
 * order، target و 1 مورد دیگر.
 */
export type RouteT = {
  id: number;
  app: number | null;
  app_name: string;
  pattern: string;
  full_pattern: string;
  name: string;
  view: number | null;
  view_label: string;
  view_text: string;
  managed: boolean;
  order: number;
  target: string;
  code: string;
};

/**
 * نوع داده «AppT».
 * فیلدها (17): id، name، verbose_name_fa، description، is_core، managed، path، url_prefix،
 * effective_prefix، dir، order، model_count? و 5 مورد دیگر.
 */
export type AppT = {
  id: number;
  name: string;
  verbose_name_fa: string;
  description: string;
  is_core: boolean;
  managed: boolean;
  path: string;
  url_prefix: string;
  effective_prefix: string;
  dir: string;
  order: number;
  model_count?: number;
  view_count?: number;
  route_count?: number;
  models?: ModelT[];
  views?: ViewT[];
  routes?: RouteT[];
};

/**
 * نوع داده «PageT».
 * فیلدها (18): id، title، slug، kind، kind_display، in_menu، file_path، order، is_imported،
 * template_path، css_name، view_name و 6 مورد دیگر.
 */
export type PageT = {
  id: number;
  title: string;
  slug: string;
  kind: string;
  kind_display: string;
  in_menu: boolean;
  file_path: string;
  order: number;
  is_imported: boolean;
  template_path: string;
  css_name: string;
  view_name: string;
  url_pattern: string;
  body_length: number;
  has_css: boolean;
  body_html?: string;
  has_design?: boolean;
  css?: string;
};

/**
 * نوع «SharedKind»: یکی از "header"، "footer"، "base_css".
 */
export type SharedKind = "header" | "footer" | "base_css";
export type SharedPart = { kind: SharedKind; kind_display: string; content: string };
/** هدر/فوتر/CSSِ مؤثرِ پروژه — برای پیش‌نمایشِ سمتِ مرورگر */
export type Shared = { base_css: string; header: string; footer: string };

/**
 * نوع داده «BuildT».
 * فیلدها (6): id، ok، summary، detail، files_written، created_at.
 */
export type BuildT = {
  id: number;
  ok: boolean;
  summary: string;
  detail: string;
  files_written: number;
  created_at: string | null;
};

/**
 * نوع داده «CommitT».
 * فیلدها (5): short، sha، date، subject، stat.
 */
export type CommitT = { short: string; sha: string; date: string; subject: string; stat: string };

/**
 * نوع داده «CommitDetail».
 * فیلدها (6): short، date، subject، files، diff، truncated.
 */
export type CommitDetail = {
  short: string;
  date: string;
  subject: string;
  files: { add: string; del: string; path: string }[];
  diff: string;
  truncated: boolean;
};

/**
 * نوع «ProposalStatus»: یکی از "running"، "pending"، "applied"، "rejected"، "reverted"، "failed".
 */
export type ProposalStatus = "running" | "pending" | "applied" | "rejected" | "reverted" | "failed";

/**
 * نوع داده «ProposalT».
 * فیلدها (22): id، task، task_display، title، prompt_text، summary، status، status_display، error،
 * provider_model، answered_by?، answered_via? و 10 مورد دیگر.
 */
export type ProposalT = {
  id: number;
  task: string;
  task_display: string;
  title: string;
  prompt_text: string;
  summary: string;
  status: ProposalStatus;
  status_display: string;
  error: string;
  provider_model: string;
  answered_by?: string;
  answered_via?: string;
  answered_label?: string;
  fallback_note?: string;
  calls: number;
  created_at: string | null;
  applied_at: string | null;
  is_running: boolean;
  can_apply: boolean;
  can_revert: boolean;
  change_count: number;
  /** AI در دسترس نبود و درخواست در صفِ انتظار است (خودکار اجرا می‌شود) */
  parked?: boolean;
};

/**
 * نوع داده «ChangeT».
 * فیلدها (15): id، target، target_display، label، page، view، old، new، diff، valid، issues، order و
 * 3 مورد دیگر.
 */
export type ChangeT = {
  id: number;
  target: string;
  target_display: string;
  label: string;
  page: number | null;
  view: number | null;
  old: string;
  new: string;
  diff: string;
  valid: boolean;
  issues: string[];
  order: number;
  is_css: boolean;
  is_html: boolean;
  unchanged: boolean;
};

/**
 * نوع داده «ModelOption».
 * فیلدها (6): id، app_id، app_name، name، verbose_name_fa، label.
 */
export type ModelOption = {
  id: number;
  app_id: number;
  app_name: string;
  name: string;
  verbose_name_fa: string;
  label: string;
};

/**
 * نوع داده «ViewOption».
 * فیلدها (6): id، app_id، app_name، name، kind_display، label.
 */
export type ViewOption = {
  id: number;
  app_id: number;
  app_name: string;
  name: string;
  kind_display: string;
  label: string;
};

/**
 * نوع داده «ErField».
 * فیلدها (5): name، type، fa، to، ref.
 */
export type ErField = { name: string; type: string; fa: string; to: number | null; ref: string };

/**
 * نوع داده «ErModel».
 * فیلدها (6): id، app، name، fa، managed، fields.
 */
export type ErModel = { id: number; app: string; name: string; fa: string; managed: boolean; fields: ErField[] };

/**
 * نوع داده «RouteRow».
 * فیلدها (10): pattern، name، view، source، editable، live، page_id، route_id، route_view_id،
 * route_managed.
 */
export type RouteRow = {
  pattern: string;
  name: string;
  view: string;
  source: string;
  editable: boolean;
  live: string;
  page_id: number | null;
  route_id: number | null;
  route_view_id: number | null;
  route_managed: boolean | null;
};

/* ---------------------------------------------------------------- پاسخ‌ها */

/**
 * نوع داده «ProjectDetailResp».
 * فیلدها (12): project، apps، pages، builds، model_count، field_count، view_count، route_count،
 * file_count، preview_url، history، proposals.
 */
export type ProjectDetailResp = {
  project: ProjectDetail;
  apps: AppT[];
  pages: PageT[];
  builds: BuildT[];
  model_count: number;
  field_count: number;
  view_count: number;
  route_count: number;
  file_count: number;
  preview_url: string;
  history: CommitT[];
  proposals: ProposalT[];
};

/**
 * نوع داده «SettingsResp».
 * فیلدها (5): project، code، code_path، languages، timezones.
 */
export type SettingsResp = {
  project: ProjectDetail;
  code: string;
  code_path: string;
  languages: Pair[];
  timezones: string[];
};

export type BackendResp = { project: Project; apps: AppT[]; er: ErModel[] };

/**
 * نوع داده «AppDetailResp».
 * فیلدها (9): project، app، models، views، routes، code، code_keys، kinds، all_models.
 */
export type AppDetailResp = {
  project: Project;
  app: AppT;
  models: ModelT[];
  views: ViewT[];
  routes: RouteT[];
  code: Record<string, string>;
  code_keys: string[];
  kinds: Pair[];
  all_models: ModelOption[];
};

/**
 * نوع داده «ModelResp».
 * فیلدها (11): project، model، fields، app، editable، field_types، on_delete، all_models، incoming،
 * code، views.
 */
export type ModelResp = {
  project: Project;
  model: ModelT;
  fields: FieldT[];
  app: AppT;
  editable: boolean;
  field_types: Pair[];
  on_delete: Pair[];
  all_models: ModelOption[];
  incoming: { id: number; model_id: number; label: string }[];
  code: string;
  views: ViewT[];
};

/**
 * نوع داده «FieldResp».
 * فیلدها (8): project، field، model، editable، field_types، on_delete، all_models، code.
 */
export type FieldResp = {
  project: Project;
  field: FieldT;
  model: ModelT;
  editable: boolean;
  field_types: Pair[];
  on_delete: Pair[];
  all_models: ModelOption[];
  code: string;
};

/**
 * نوع داده «ViewResp».
 * فیلدها (12): project، view، app، editable، kinds، needs_model، all_models، model_fields،
 * chosen_fields، url_names، code، shared.
 */
export type ViewResp = {
  project: Project;
  view: ViewT;
  app: AppT;
  editable: boolean;
  kinds: Pair[];
  needs_model: string[];
  all_models: ModelOption[];
  model_fields: FieldT[];
  chosen_fields: string[];
  url_names: string[];
  code: string;
  shared: Shared;
};

/**
 * نوع داده «RoutesResp».
 * فیلدها (4): project، rows، apps، views.
 */
export type RoutesResp = { project: Project; rows: RouteRow[]; apps: AppT[]; views: ViewOption[] };

/**
 * نوع داده «RouteResp».
 * فیلدها (4): project، route، apps، views.
 */
export type RouteResp = { project: Project; route: RouteT; apps: AppT[]; views: ViewOption[] };

/**
 * نوع داده «FrontendResp».
 * فیلدها (5): project، pages، parts، kinds، view_templates.
 */
export type FrontendResp = {
  project: Project;
  pages: PageT[];
  parts: Partial<Record<SharedKind, boolean>>;
  kinds: Pair[];
  view_templates: ViewT[];
};

/**
 * نوع داده «PageResp».
 * فیلدها (5): project، page، drift، shared، recent.
 */
export type PageResp = { project: Project; page: PageT; drift: boolean; shared: Shared; recent: ProposalT[] };

/**
 * نوع داده «SharedResp».
 * فیلدها (6): project، part، default_content، target_file، placeholder، shared.
 */
export type SharedResp = {
  project: Project;
  part: SharedPart;
  default_content: string;
  target_file: string;
  placeholder: string;
  shared: Shared;
};

/**
 * نوع داده «FilesResp».
 * فیلدها (4): project، tree، groups، mark.
 */
export type FilesResp = {
  project: Project;
  tree: string[];
  groups: [string, { path: string; name: string }[]][];
  mark: string;
};

/**
 * نوع داده «FileContentResp».
 * فیلدها (4): rel، content، custom_zone، mark.
 */
export type FileContentResp = { rel: string; content: string; custom_zone: boolean; mark: string };

export type HistoryResp = { project: Project; commits: CommitT[]; git: boolean };

/**
 * نوع داده «PreviewResp».
 * فیلدها (12): project، running، port، pid، url، log، admin_user، admin_password، own_env،
 * exists_on_disk، ok?، message?.
 */
export type PreviewResp = {
  project: Project;
  running: boolean;
  port: number | null;
  pid: number | null;
  url: string;
  log: string;
  admin_user: string;
  admin_password: string;
  own_env: boolean;
  exists_on_disk: boolean;
  ok?: boolean;
  message?: string;
};

/**
 * نوع داده «BuildResp».
 * فیلدها (5): ok، summary?، detail، message، project.
 */
export type BuildResp = { ok: boolean; summary?: string; detail: string; message: string; project: ProjectDetail };

/**
 * نوع داده «AiSettingsT».
 * فیلدها (11): provider، provider_display، base_url، model، temperature، max_tokens، timeout_s،
 * has_key، masked_key، is_ready، updated_at.
 */
export type AiSettingsT = {
  provider: string;
  provider_display: string;
  base_url: string;
  model: string;
  temperature: number;
  max_tokens: number;
  timeout_s: number;
  has_key: boolean;
  masked_key: string;
  is_ready: boolean;
  updated_at: string | null;
};

/**
 * نوع «AiSettingsResp» = AiSettingsT & { providers: Pair[]; presets: [string, string, string,
 * string][]; admin_url….
 */
export type AiSettingsResp = AiSettingsT & {
  providers: Pair[];
  presets: [string, string, string, string][];
  admin_url: string;
};

/**
 * نوع داده «AiHomeResp».
 * فیلدها (4): project، cfg، pages، proposals.
 */
export type AiHomeResp = {
  project: Project;
  cfg: { provider: string; provider_display: string; model: string; is_ready: boolean };
  pages: PageT[];
  proposals: ProposalT[];
};

/**
 * نوع داده «SpecField».
 * فیلدها (4): name، verbose، type، related_model?.
 */
export type SpecField = { name: string; verbose: string; type: string; related_model?: string };
export type SpecModel = { name: string; verbose: string; fields: SpecField[] };
export type SpecApp = { name: string; verbose: string; models: SpecModel[] };

/**
 * نوع داده «SampleProduct».
 * فیلدها (5): name، description، category، price، stock.
 */
export type SampleProduct = {
  name: string;
  description: string;
  category: string;
  price: number | string;
  stock: number | string;
};

/**
 * نوع داده «ProposalResp».
 * فیلدها (8): project، proposal، changes، spec، samples، shared، ok?، message?.
 */
export type ProposalResp = {
  project: Project;
  proposal: ProposalT;
  changes: ChangeT[];
  spec: SpecApp[] | null;
  samples: { products?: SampleProduct[] };
  shared: Shared;
  ok?: boolean;
  message?: string;
};

/**
 * نوع داده «ImportReportT».
 * فیلدها (5): level، level_display، warnings، unsupported، created_at.
 */
export type ImportReportT = {
  level: number;
  level_display: string;
  warnings: string[];
  unsupported: string[];
  created_at: string | null;
};

/**
 * نوع داده «ImportReportResp».
 * فیلدها (11): project، report، data، apps، pages، model_count، route_count، deps_status، deps_log،
 * own_env، preview_running.
 */
export type ImportReportResp = {
  project: ProjectDetail;
  report: ImportReportT;
  data: { settings?: { db_engine?: string; installed_apps?: string[] } };
  apps: AppT[];
  pages: PageT[];
  model_count: number;
  route_count: number;
  deps_status: "" | "running" | "ok" | "failed";
  deps_log: string;
  own_env: boolean;
  preview_running: boolean;
};

export type Message = { ok?: boolean; message: string };
