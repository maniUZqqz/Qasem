/**
 * شکلِ داده‌های «ویدیوی سه‌بعدی» — همان JSON ای که backend/apps/up3d/{api,panel}.py می‌فرستد.
 *
 * سندِ صحنه (`SceneDoc`) قراردادِ مشترکِ AI، SDK و ویرایشگر است (up3d.scene/1)؛
 * شش شیارِ خطِ زمان همه یک شکلِ «قطعه» (`Item`) دارند و فقط فیلدهای معنادارشان فرق می‌کند.
 */

export type Level = "error" | "warning" | "info";

/**
 * نوع داده «Issue».
 * فیلدها (4): level، code، path، message.
 */
export type Issue = { level: Level; code: string; path: string; message: string };

/**
 * نوع داده «Report».
 * فیلدها (6): ok، errors، warnings، issues، timeline?، changes?.
 */
export type Report = {
  ok: boolean;
  errors: number;
  warnings: number;
  issues: Issue[];
  timeline?: unknown[];
  changes?: string[];
};

/** مشخصاتِ یک پارامتر در manifest ِ دارایی (params). */
export type ParamSpec = {
  type?: "number" | "int" | "bool" | "enum" | "color" | "text" | "file" | "product_ref" | "surface_ref" | string;
  default?: unknown;
  values?: (string | number)[];
  min?: number;
  max?: number;
  label?: string;
  required?: boolean;
};

/**
 * نوع داده «Asset».
 * فیلدها (14): id، kind، label، name?، description?، has_thumbnail، has_preview، default?، order?،
 * license?، ai?، min_engine? و 2 مورد دیگر.
 */
export type Asset = {
  id: string;
  kind: string;
  label: string;
  name?: { fa?: string; en?: string };
  description?: { fa?: string; en?: string };
  has_thumbnail: boolean;
  has_preview: boolean;
  default?: boolean;
  order?: number;
  license?: string;
  /** false = شکلِ ویژه (متنِ سه‌بعدی، لوگو، گوشی …) که قالب‌های تبلیغاتی می‌چینند، نه کارگردانِ AI و نه فهرستِ «شکلِ محصول» */
  ai?: boolean;
  /** کمینه نسخهٔ موتور (مثلاً 1.3.0)؛ کارِ دارای این دارایی فقط به کارگرِ تازه می‌رسد */
  min_engine?: string;
  params?: Record<string, ParamSpec>;
  /** شناسهٔ بستهٔ دارایی (data/asset-packs/<pack>) — دارایی‌های خودِ موتور null */
  pack?: string | null;
};

/**
 * نوع «Motion» = Asset & { category: string; /** procedural | clip (BVH/FBX ِ بستهٔ دارایی) *\/
 * source?: {….
 */
export type Motion = Asset & {
  category: string;
  /** procedural | clip (BVH/FBX ِ بستهٔ دارایی) */
  source?: { type?: string; file?: string; fn?: string };
  duration: { min: number; default: number; max: number };
  layer?: boolean;
  product?: { requires?: string; effect?: string; param?: string };
  hands?: { uses?: string; param?: string; requires_free?: boolean };
};

/**
 * نوع «Environment» = Asset & { marks: Record<string, unknown>; surfaces: Record<string, unknown>;
 * default_ligh….
 */
export type Environment = Asset & {
  marks: Record<string, unknown>;
  surfaces: Record<string, unknown>;
  default_lighting?: string;
  builder?: string;
  /** جای میز/پیشخوان (برای جانشینِ سادهٔ محیط در ویرایشگرِ آزاد) */
  furniture?: Record<string, { center?: number[]; radius?: number; size?: number[]; height?: number }>;
};

/**
 * نوع «Shot» = Asset & { framing: { height: number; lens: number; fstop: number }; moves: string[];
 * subj….
 */
export type Shot = Asset & {
  framing: { height: number; lens: number; fstop: number };
  moves: string[];
  subject: string;
};

/**
 * نوع «ProductAsset» = Asset & { dimensions: number[]; grasp: { height: number }; builder?: string
 * }.
 */
export type ProductAsset = Asset & { dimensions: number[]; grasp: { height: number }; builder?: string };

/**
 * نوع «Character» = Asset & { gender: string; provider: string; height_m?: number }.
 */
export type Character = Asset & { gender: string; provider: string; height_m?: number };

/**
 * نوع «RenderProfile» = Asset & { engine: string; resolution: { long: number }; samples?: number;
 * recommended: "c….
 */
export type RenderProfile = Asset & {
  engine: string;
  resolution: { long: number };
  samples?: number;
  recommended: "cpu" | "gpu";
  frame_step?: number;
  denoise?: boolean;
  motion_blur?: boolean;
  adaptive_threshold?: number;
  bounces?: Record<string, number>;
  est_sec_per_frame_cpu?: number;
  quality?: Record<string, unknown>;
};

/** تنظیمِ دستیِ کیفیت روی یک پروفایل (بخشِ «کیفیت و رندر» ⇐ تنظیماتِ پیشرفته) — همان کلیدهای compiler.clean_quality */
export type QualityOverride = {
  resolution?: number;
  samples?: number;
  frame_step?: number;
  denoise?: boolean;
  motion_blur?: boolean;
};

/** چرا کار هنوز کارگر ندارد (api.job_json ⇐ services.waiting_info) */
export type Waiting = {
  needs_gpu: boolean;
  allow_cpu: boolean;
  online: string[];
  eligible: string[];
  /** کارگرهای GPU ِ آنلاین (اولویت با آن‌هاست) */
  gpu_online?: string[];
  /** سرورهای پردازشِ دارای GPU و آمادگیِ رندرِ سه‌بعدی‌شان */
  gpu_nodes?: GpuNode[];
  /** نام‌های سرورِ پردازشی که کارِ سه‌بعدی را از راهِ صفِ پردازش می‌گیرد (عامل ۲٫۱۲ به بالا) */
  node_queue?: string[];
  /** کار به موتورِ ۱٫۳ نیاز دارد (نگاهِ AgX، استیج، گوشی، متنِ سه‌بعدی …) */
  v13?: boolean;
  /** nmpolish: یک جملهٔ فارسیِ یکسان برای «چرا منتظر است» (services.waiting_status؛ مسیرِ سرورِ پردازش از compute.install_wait.status_fa) */
  status?: string;
  /** برچسبِ کوتاهِ همان وضعیت برای سرصفحه */
  badge?: string;
  /** رنگِ هشدار: info = خودکار اجرا می‌شود؛ warn = کاری از شما لازم است */
  tone?: "info" | "warn";
};

/** سرورِ پردازشِ دارای GPU (apps.compute) از نگاهِ بخشِ سه‌بعدی — services.gpu_nodes() */
export type GpuNode = {
  id: number;
  name: string;
  online: boolean;
  gpu: string | string[] | null;
  agent?: string | null;
  /** Blender روی آن گره پیدا شده؟ (اگر نه، worker-3d.bat یک بار دانلودش می‌کند) */
  blender: boolean;
  worker3d_running: boolean;
  managed?: "agent" | "external" | "off" | null;
  startable: boolean;
  /** خواستهٔ پنل برای «رندرِ سه‌بعدی»: true/false یا undefined = پیش‌فرض (خودکار وقتی کارِ سه‌بعدی منتظر است) */
  desired?: boolean | null;
  auto_switch: boolean;
  worker_online: boolean;
  worker_gpu: boolean;
  worker_blender?: string | null;
  /** نسخهٔ up3d ِ کارگرِ آن گره؛ کمتر از 1.1 ⇐ پوشهٔ processing قدیمی است و کار نمی‌گیرد */
  worker_version?: string | null;
  worker_capable?: boolean;
  /** دادهٔ کاراکترهای MPFB روی آن گره هست؟ */
  worker_mpfb?: boolean | null;
  /** رندرِ سه‌بعدی روی آن گره کارِ صفِ پردازش (up3d.render) است، نه سرویسِ جدا */
  via_queue?: boolean;
  /** نصبِ خودکارِ Blender روی گره (از گزارشِ bootstrap): state = ready | installing | failed | waiting | null */
  install?: { state: string | null; text: string };
};

/** نگاه و لنزِ صحنه (موتورِ ۱٫۳) — همان کلیدهای scene.norm_render */
export type RenderLook = {
  look?: string;
  ease?: string;
  exposure?: number;
  fstop?: number;
  dof?: boolean;
  dof_strength?: number;
  motion_blur?: boolean;
  shutter?: number;
  handheld?: number;
  bloom?: number;
  vignette?: number;
  fade_in?: number;
  fade_out?: number;
};

// ───────────────────────── بسته‌های دارایی

/**
 * نوع داده «PackAssetRow».
 * فیلدها (4): kind، id، name?، active?.
 */
export type PackAssetRow = { kind: string; id: string; name?: { fa?: string; en?: string } | null; active?: boolean };

/**
 * نوع داده «AssetPack».
 * فیلدها (9): id، name، description?، enabled، installed?، source?، size?، assets، problems?.
 */
export type AssetPack = {
  id: string;
  name: string;
  description?: string;
  enabled: boolean;
  installed?: string;
  source?: string;
  size?: number;
  assets: PackAssetRow[];
  problems?: { file: string; error: string }[];
};

/**
 * نوع داده «PackReportAsset».
 * فیلدها (6): kind، id، label?، folder، errors، warnings.
 */
export type PackReportAsset = { kind: string; id: string | null; label?: string; folder: string; errors: string[]; warnings: string[] };

/**
 * نوع داده «PackReport».
 * فیلدها (9): ok، pack، name، assets، errors، warnings، dry_run، size?، message?.
 */
export type PackReport = {
  ok: boolean;
  pack: string | null;
  name: string | null;
  assets: PackReportAsset[];
  errors: string[];
  warnings: string[];
  dry_run: boolean;
  size?: number;
  message?: string;
};

/**
 * نوع «Voice» = Asset & { gender: string; provider: string; voice?: string }.
 */
export type Voice = Asset & { gender: string; provider: string; voice?: string };

/**
 * نوع داده «Catalog».
 * فیلدها (11): character، motion، environment، product، lighting، shot، render_profile، voice،
 * overlay_style، music، template.
 */
export type Catalog = {
  character: Character[];
  motion: Motion[];
  environment: Environment[];
  product: ProductAsset[];
  lighting: Asset[];
  shot: Shot[];
  render_profile: RenderProfile[];
  voice: Voice[];
  overlay_style: Asset[];
  music: Asset[];
  template: Asset[];
};

/**
 * نوع «CatalogKind» = keyof Catalog.
 */
export type CatalogKind = keyof Catalog;

// ───────────────────────── سندِ صحنه

/**
 * نوع «Track»: یکی از "actions"، "speech"، "expressions"، "gaze"، "shots"، "overlays".
 */
export type Track = "actions" | "speech" | "expressions" | "gaze" | "shots" | "overlays";

/**
 * نوع داده «Item».
 * فیلدها (18): id?، start، duration?، actor?، motion?، text?، voice?، style?، shot?، subject?،
 * move?، expression? و 6 مورد دیگر.
 */
export type Item = {
  id?: string;
  start: number;
  duration?: number;
  /** actions/speech/expressions/gaze */
  actor?: string | null;
  motion?: string;
  text?: string;
  voice?: string;
  style?: string;
  shot?: string;
  subject?: string;
  move?: string;
  expression?: string;
  intensity?: number;
  target?: string;
  type?: string;
  position?: string;
  params?: Record<string, unknown>;
  /** shots: شاتِ دوربینِ آزاد (کلیدهای cameras[i]) به‌جای نمای آماده */
  camera?: string;
};

// ───────────────────────── ویرایشگرِ آزاد (همه اختیاری؛ سندِ بی‌آن‌ها همان رفتارِ قبلی)

/** متر، مختصاتِ Blender: X راست، Y عمق (بازیگر رو به -Y)، Z بالا */
export type Vec3 = [number, number, number];

/** جای آزاد: pos متر، rot درجه (XYZ اویلر)، scale ضریب */
export type Transform = { pos: Vec3; rot: Vec3; scale: Vec3 };

/**
 * نوع «Ease»: یکی از "smooth"، "linear"، "ease_in"، "ease_out"، "step"، "auto".
 */
export type Ease = "smooth" | "linear" | "ease_in" | "ease_out" | "step" | "auto";

/** کلیدِ ویرایشگر: هر کلید فقط کانال‌هایی را دارد که دارد؛ ease = گذار از همین کلید تا کلیدِ بعد */
export type KeyFrame = {
  t: number;
  pos?: Vec3;
  rot?: Vec3;
  scale?: Vec3;
  /** دوربینِ آزاد: نقطهٔ نگاه + لنز (میلی‌متر) */
  target?: Vec3;
  lens?: number;
  ease?: Ease;
};

/**
 * نوع داده «Actor».
 * فیلدها (7): id، character، mark، params?، name?، transform?، keys?.
 */
export type Actor = {
  id: string;
  character: string;
  mark: string;
  params?: Record<string, unknown>;
  name?: string;
  transform?: Transform;
  keys?: KeyFrame[];
};

/**
 * نوع داده «ProductRef».
 * فیلدها (7): id، asset، name?، surface?، params?، transform?، keys?.
 */
export type ProductRef = {
  id: string;
  asset: string;
  name?: string;
  surface?: string;
  params?: Record<string, unknown>;
  transform?: Transform;
  keys?: KeyFrame[];
};

/** شیءِ تزئینی: هر شکلِ محصول (یا مدلِ فایل) بی‌نقش در حرکت‌ها */
export type PropRef = {
  id: string;
  asset: string;
  name?: string;
  params?: Record<string, unknown>;
  transform: Transform;
  keys?: KeyFrame[];
};

/**
 * نوع «LightType»: یکی از "point"، "spot"، "area"، "sun".
 */
export type LightType = "point" | "spot" | "area" | "sun";

/**
 * نوع داده «LightRef».
 * فیلدها (10): id، name?، type، color، power، size?، cone?، blend?، transform، keys?.
 */
export type LightRef = {
  id: string;
  name?: string;
  type: LightType;
  color: string;
  /** وات (خورشید: قدرت) */
  power: number;
  size?: number;
  cone?: number;
  blend?: number;
  transform: Transform;
  keys?: KeyFrame[];
};

/**
 * نوع داده «FreeCamera».
 * فیلدها (5): id، name?، lens، fstop?، keys.
 */
export type FreeCamera = { id: string; name?: string; lens: number; fstop?: number; keys: KeyFrame[] };

/**
 * نوع داده «SceneDoc».
 * فیلدها (18): format، meta، output، environment، lighting، actors، products، actions، speech،
 * expressions، gaze، shots و 6 مورد دیگر.
 */
export type SceneDoc = {
  format: string;
  meta: { title?: string; language?: string; source?: string; brief?: Record<string, unknown>; [k: string]: unknown };
  output: { aspect: string; fps: number; duration: number };
  environment: { id: string; params: Record<string, unknown> };
  lighting: { id: string; params: Record<string, unknown> };
  actors: Actor[];
  products: ProductRef[];
  actions: Item[];
  speech: Item[];
  expressions: Item[];
  gaze: Item[];
  shots: Item[];
  overlays: Item[];
  audio: { music?: string | null; music_volume?: number; subtitles?: boolean; voice_volume?: number };
  /** موتورِ ۱٫۳: نگاهِ تصویر (AgX)، لنز، تاری حرکت، دستِ لرزان، محو */
  render?: RenderLook;
  /** ویرایشگرِ آزاد */
  props?: PropRef[];
  lights?: LightRef[];
  cameras?: FreeCamera[];
};

// ───────────────────────── کارها و پروژه‌ها

/**
 * نوع «JobState»: یکی از "PENDING"، "PLANNING"، "PLANNED"، "SCENE_BUILDING"، "RENDERING"،
 * "QUALITY_CHECK"، "ASSEMBLING"، "COMPLETED" و 2 مورد دیگر.
 */
export type JobState =
  | "PENDING"
  | "PLANNING"
  | "PLANNED"
  | "SCENE_BUILDING"
  | "RENDERING"
  | "QUALITY_CHECK"
  | "ASSEMBLING"
  | "COMPLETED"
  | "FAILED"
  | "CANCELLED";

/**
 * نوع «JobKind»: یکی از "plan"، "render"، "export"، "contact"، "thumbnail".
 */
export type JobKind = "plan" | "render" | "export" | "contact" | "thumbnail";

export type QCCheck = { level: "pass" | "warn" | "fail"; message: string };

export type QC = { result?: "pass" | "warn" | "fail"; checks?: QCCheck[] };

/**
 * نوع داده «Job».
 * فیلدها (31): id، uid، kind، kind_label، profile، state، state_label، progress، frames_done،
 * frames_total، sec_per_frame، message و 19 مورد دیگر.
 */
export type Job = {
  id: number;
  uid: string;
  kind: JobKind;
  kind_label: string;
  profile: string;
  /** nmpolish: نامِ فارسیِ کیفیت («استاندارد (۷۲۰p)»)؛ سرورِ قدیمی ندارد */
  profile_label?: string;
  state: JobState;
  state_label: string;
  progress: number;
  frames_done: number;
  frames_total: number;
  sec_per_frame: number | null;
  message: string;
  error: string;
  worker: string | null;
  estimate_seconds: number | null;
  created: string;
  started: string | null;
  finished: string | null;
  final: boolean;
  project: number | null;
  project_title: string | null;
  version: number | null;
  files: Record<string, string>;
  cancel_requested: boolean;
  eta_seconds?: number;
  /** فقط وقتی کار آمادهٔ کارگر است ولی هنوز کارگری نگرفته */
  waiting?: Waiting | null;
  quality?: QualityOverride | null;
  /** فقط در جزئیاتِ کار (light=false) */
  log?: string;
  qc?: QC;
  report?: { engine?: Record<string, unknown>; director?: Record<string, unknown> };
  params?: Record<string, unknown>;
};

/**
 * نوع داده «ProjectResult».
 * فیلدها (5): video، poster، job، profile، qc.
 */
export type ProjectResult = {
  video: string;
  poster: string;
  job: number;
  profile: string;
  /** insightup: نامِ فارسیِ کیفیت از سرور («استاندارد (۷۲۰p)»)؛ سرورِ قدیمی ⇐ نیست و profileFa جایش را می‌گیرد. */
  profile_label?: string;
  qc: string | null;
};

/**
 * نوع داده «ProjectLite».
 * فیلدها (10): id، uid، title، brief، created، updated، poster، version، valid، result.
 */
export type ProjectLite = {
  id: number;
  uid: string;
  title: string;
  brief: Record<string, unknown>;
  created: string;
  updated: string;
  poster: string;
  version: number | null;
  valid: boolean;
  result: ProjectResult | null;
};

/**
 * نوع داده «Version».
 * فیلدها (5): number، source، note، valid، created.
 */
export type Version = { number: number; source: string; note: string; valid: boolean; created: string };

/**
 * نوع «Project» = ProjectLite & { document: SceneDoc | null; report: Report | null; jobs: Job[];
 * versions: ….
 */
export type Project = ProjectLite & {
  document: SceneDoc | null;
  report: Report | null;
  jobs: Job[];
  versions: Version[];
};

/**
 * نوع داده «Worker».
 * فیلدها (12): id، name، enabled، online، has_gpu، profiles، capabilities، stats، last_seen،
 * jobs_done، created، token.
 */
export type Worker = {
  id: number;
  name: string;
  enabled: boolean;
  online: boolean;
  has_gpu: boolean;
  profiles: string[];
  capabilities: {
    gpu?: string[] | string | null;
    cpu_count?: number;
    os?: string;
    blender_version?: string;
    [k: string]: unknown;
  };
  stats: Record<string, { sec_per_frame: number; n: number }>;
  last_seen: string | null;
  jobs_done: number;
  created: string;
  token: string;
};

/**
 * نوع داده «WorkersResponse».
 * فیلدها (4): workers، server، gpu_nodes?، blender_zip?.
 */
export type WorkersResponse = { workers: Worker[]; server: string; gpu_nodes?: GpuNode[]; blender_zip?: string };

/**
 * نوع داده «AiInfo».
 * فیلدها (6): ready، enabled، model، tts_model، tts_enabled، base_url.
 */
export type AiInfo = {
  ready: boolean;
  enabled: boolean;
  model: string;
  tts_model: string;
  tts_enabled: boolean;
  base_url: string;
};

/**
 * نوع داده «Dashboard».
 * فیلدها (9): projects، jobs، workers، ai، counts، files_url، active_jobs، workers_online، server.
 */
export type Dashboard = {
  projects: ProjectLite[];
  jobs: Job[];
  workers: Worker[];
  ai: AiInfo;
  counts: Record<string, number>;
  files_url: string;
  active_jobs: number;
  workers_online: number;
  server: string;
};

/**
 * نوع داده «Status».
 * فیلدها (6): active_jobs، workers_online، ai_ready، server، worker_server، files_url.
 */
export type Status = {
  active_jobs: number;
  workers_online: number;
  ai_ready: boolean;
  server: string;
  worker_server: string;
  files_url: string;
};

/**
 * نوع داده «Estimate».
 * فیلدها (9): frames، seconds، worker، sec_per_frame، available، needs_gpu?، cpu_seconds?،
 * cpu_worker?، gpu_nodes?.
 */
export type Estimate = {
  frames: number;
  seconds: number;
  worker: string | null;
  sec_per_frame: number;
  available: boolean;
  needs_gpu?: boolean;
  cpu_seconds?: number | null;
  cpu_worker?: string | null;
  /** سرورهای پردازشِ دارای GPU و آمادگی‌شان — فقط وقتی کارگری برای این پروفایل آماده نیست (api.estimate) */
  gpu_nodes?: EstimateNode[];
};

/** یک سرورِ پردازشِ GPU در تخمین: برای جملهٔ «در صف می‌ماند و خودکار اجرا می‌شود» */
export type EstimateNode = { name: string; online: boolean; via_queue: boolean; install?: string | null };

/** قالبِ آماده. group: presenter (با مجری) | ad (تبلیغاتیِ بی‌مجری، موتورِ ۱٫۳)؛ asset: شکلِ ثابتِ محصولِ قالب؛ inputs: ورودی‌های ویژهٔ قالب */
export type Template = {
  id: string;
  fa: string;
  en: string;
  group?: "presenter" | "ad";
  hint?: string;
  asset?: string;
  inputs?: ("screens" | "logo" | "brand_colors")[];
};

/**
 * نوع داده «UploadResult».
 * فیلدها (6): id، path، url، kind، name، size.
 */
export type UploadResult = { id: string; path: string; url: string; kind: string; name: string; size: number };

/**
 * نوع داده «SceneResponse».
 * فیلدها (4): version، valid، report، document.
 */
export type SceneResponse = { version: number; valid: boolean; report: Report; document: SceneDoc };

/**
 * نوع «EditResponse» = SceneResponse & { diff: string[]; repairs: string[] }.
 */
export type EditResponse = SceneResponse & { diff: string[]; repairs: string[] };

/**
 * نوع داده «TokenInfo».
 * فیلدها (4): token، server، worker_server، username.
 */
export type TokenInfo = { token: string; server: string; worker_server: string; username: string };
