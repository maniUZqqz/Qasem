/**
 * کلاینتِ API ِ «استودیوی موشن» (بک‌اند apps/motion).
 * نمادهای اصلی: type StyleDef، type Tok، type StyleDoc، type ParamSpec، type KindDef، type
 * StyleSchema، type ContrastCheck، type ContrastReport، ….
 * وابسته به: api/client.ts، components/QueuedAi.tsx.
 * استفاده می‌شود در: features/content/motion/FieldsForm.tsx،
 * features/content/motion/MotionStudioPage.tsx، features/content/motion/PlanList.tsx،
 * features/content/motion/PlanTools.tsx و 8 فایل دیگر.
 */

import { api } from "../../../api/client";
import type { Queued } from "../../../components/QueuedAi";

/** «استودیوی موشن» — همان شکلِ backend/apps/motion/views.py */

export type StyleDef = {
  id: string;
  name_fa: string;
  name_en: string;
  inspired?: string | null;
  group: string;
  group_label: string;
  about: string;
  /** برای چه فروشگاهی مناسب است (فقط سبک‌هایی که دارند) */
  fits?: string;
  tags: string[];
  palette: Record<string, string>;
  font: { latin: string; fa: string };
  /** «سبکِ تازه»: سبکی که کاربر ساخته (فروشگاهی یا همگانی) */
  custom?: boolean;
  pk?: number;
  scope?: "store" | "global";
  thumb_url?: string;
  store_id?: number | null;
  base_style?: string;
  qa?: { state?: string; summary?: string; geometry?: boolean; at?: string };
};

/** یک توکنِ پارامتردار: `{kind: "grid", size: 44, ...}` */
export type Tok = { kind?: string; fx?: string; [k: string]: unknown };

/** سبک به شکلی که ویرایشگر می‌خواند و می‌نویسد (backend/apps/motion/custom.py: sanitize) */
export type StyleDoc = {
  name_fa: string;
  name_en: string;
  about: string;
  tags: string[];
  group: string;
  palette: Record<string, string>;
  font: { latin: string; fa: string; weight: number; body_latin: string | null; body_fa: string | null; case: "none" | "upper"; track: number; lh: number };
  bg: Tok;
  bg2: Tok | null;
  tex: Tok[];
  decor: Tok[];
  text: Tok;
  shape: Record<string, unknown>;
  motion: { enter: string; spring: [number, number, number]; ease: string; stagger: number; stepFps: number | null; wobble: number; cam: { zoom?: number; pan?: [number, number]; rot?: number; sway?: number } | null };
  trans: { kind: string; frames: number };
  fx: Record<string, unknown>;
};

/**
 * نوع داده «ParamSpec».
 * فیلدها (7): t، label، min?، max?، int?، default?، choices?.
 */
export type ParamSpec = {
  t: "num" | "bool" | "color" | "colors" | "enum" | "enumlist" | "pos" | "rgb" | "palmap" | "fill";
  label: string;
  min?: number;
  max?: number;
  int?: boolean;
  default?: number;
  choices?: string[];
};
export type KindDef = { id: string; label: string; params: Record<string, ParamSpec> };

/**
 * نوع داده «StyleSchema».
 * فیلدها (19): version، roles، role_labels، fonts، bg، decor، tex، text، enters، transitions، eases،
 * springs و 7 مورد دیگر.
 */
export type StyleSchema = {
  version: number;
  roles: string[];
  role_labels: Record<string, string>;
  fonts: { key: string; family: string; license: string; fa: boolean; weights: number[] }[];
  bg: KindDef[];
  decor: KindDef[];
  tex: KindDef[];
  text: KindDef[];
  enters: { id: string; label: string }[];
  transitions: { id: string; label: string }[];
  eases: { id: string; label: string }[];
  springs: { id: string; label: string; value: [number, number, number] }[];
  personalities: { id: string; name: string; motion: StyleDoc["motion"]; trans: [string, number] }[];
  shape: Record<string, ParamSpec>;
  fx: Record<string, [number, number]>;
  guard: { fg: string; bg: string; need: number; severity: string; what: string }[];
  groups: Record<string, string>;
  limits: { per_store: number; global: number; tex: number; decor: number };
  blank: StyleDoc;
};

/**
 * نوع داده «ContrastCheck».
 * فیلدها (7): fg، bg، ratio، need، severity، ok، message.
 */
export type ContrastCheck = { fg: string; bg: string; ratio: number; need: number; severity: "ok" | "warn" | "error"; ok: boolean; message: string };

/**
 * نوع داده «ContrastReport».
 * فیلدها (4): ok، checks، errors، warnings.
 */
export type ContrastReport = { ok: boolean; checks: ContrastCheck[]; errors: string[]; warnings: string[] };

/**
 * نوع داده «StyleFinding».
 * فیلدها (5): code، label، scene?، message، aspect?.
 */
export type StyleFinding = { code: string; label: string; scene?: number | null; message: string; aspect?: string };

/**
 * نوع داده «StyleCheck».
 * فیلدها (13): id، state، hash، summary، progress، errors، warnings، geometry، frames، contrast?،
 * shots، thumb_url و 1 مورد دیگر.
 */
export type StyleCheck = {
  id: number;
  state: "running" | "pass" | "fail" | "error";
  hash: string;
  summary: string;
  progress: number;
  errors: StyleFinding[];
  warnings: StyleFinding[];
  geometry: boolean;
  frames: number;
  contrast?: ContrastReport | null;
  shots: { aspect: string; scene: number; kind: string; image_url?: string }[];
  thumb_url: string;
  at: string;
};

/**
 * نوع «SceneType» = string.
 */
export type SceneType = string;

export type Scene = { type: SceneType; duration: number; [k: string]: unknown };

/**
 * نوع داده «Brand».
 * فیلدها (5): name?، colors?، logo?، use_brand_colors?، show_logo?.
 */
export type Brand = { name?: string; colors?: string[]; logo?: string; use_brand_colors?: boolean; show_logo?: boolean };

/**
 * نوع داده «AudioCfg».
 * فیلدها (4): voice?، music?، sfx?، beat_sync?.
 */
export type AudioCfg = {
  voice?: { on: boolean; voice_id: string; speed?: number };
  music?: { on: boolean; ref: string; level_db?: number };
  sfx?: boolean;
  beat_sync?: boolean;
};

/**
 * نوع داده «Spec».
 * فیلدها (16): version?، platform?، captions?، audio?، bare?، style، aspect، fps?، lang?، digits?،
 * brand?، scenes و 4 مورد دیگر.
 */
export type Spec = {
  version?: number;
  platform?: string;
  captions?: { on: boolean; position?: string };
  audio?: AudioCfg;
  bare?: boolean;
  style: string;
  aspect: string;
  fps?: number;
  lang?: "fa" | "en";
  digits?: "fa" | "en" | "auto";
  brand?: Brand;
  scenes: Scene[];
  intensity?: number;
  transition?: string;
  total_s?: number;
  assets?: Record<string, string>;
};

/**
 * نوع داده «Catalog».
 * فیلدها (6): styles، groups، templates، scene_types، aspects، transitions.
 */
export type Catalog = {
  styles: StyleDef[];
  groups: Record<string, string>;
  templates: { id: string; name: string; scenes: SceneType[] }[];
  scene_types: { id: SceneType; name: string }[];
  aspects: { id: string; name: string; width: number; height: number }[];
  transitions: string[];
};

/**
 * نوع داده «FieldSpec».
 * فیلدها (7): kind، max?، min?، choices?، max_items?، item_max?، fields?.
 */
export type FieldSpec = {
  kind: "str" | "num" | "int" | "bool" | "enum" | "ref" | "strs" | "objs";
  max?: number;
  min?: number;
  choices?: string[];
  max_items?: number;
  item_max?: number;
  fields?: Record<string, FieldSpec>;
};

/**
 * نوع داده «Comp».
 * فیلدها (10): id، label، group، group_label، overlay، fields، sample، need، duration، about.
 */
export type Comp = {
  id: string;
  label: string;
  group: "scene" | "data" | "text";
  group_label: string;
  overlay: boolean;
  fields: Record<string, FieldSpec>;
  sample: Scene;
  need: string[];
  duration: { min: number; typical: number; max: number };
  about: string;
};

export type NamedItem = { id: string; name: string };

/**
 * نوع داده «Library».
 * فیلدها (19): components، groups، eases، springs، camera_moves، exits، enters، transitions،
 * transition_pack، platforms، icons، icon_labels و 7 مورد دیگر.
 */
export type Library = {
  components: Comp[];
  groups: Record<string, string>;
  eases: NamedItem[];
  springs: NamedItem[];
  camera_moves: NamedItem[];
  exits: NamedItem[];
  enters: string[];
  transitions: string[];
  transition_pack: string[];
  platforms: { id: string; name: string; aspect: string; safe: { top: number; right: number; bottom: number; left: number } }[];
  icons: string[];
  icon_labels: Record<string, string>;
  emoji?: string[];
  emoji_labels?: Record<string, string>;
  anchors: string[];
  sfx_kinds: string[];
  templates: { id: string; name: string; scenes: string[] }[];
  schema_version: number;
  rules: { read_s_per_word: number; min_font_frac: number; min_contrast: number; lufs: number; max_words_per_scene: number };
};

/**
 * نوع داده «Finding».
 * فیلدها (10): code، label، severity، scene، message، auto، ops، why?، stuck?، shot?.
 */
export type Finding = {
  code: string;
  label: string;
  severity: "error" | "warn" | "info";
  scene: number | null;
  message: string;
  auto: boolean;
  ops: unknown[];
  why?: string;
  stuck?: string;
  shot?: { kind: string; frame: number };
};

/**
 * نوع داده «QaShot».
 * فیلدها (7): scene، kind، frame، image_rel?، image_url?، W?، H?.
 */
export type QaShot = { scene: number; kind: string; frame: number; image_rel?: string; image_url?: string; W?: number; H?: number };

/**
 * نوع داده «QaRound».
 * فیلدها (5): n، findings، applied، unresolved?، shots.
 */
export type QaRound = { n: number; findings: Finding[]; applied: { code: string; scene: number | null; message: string; ops: unknown[] }[]; unresolved?: Finding[]; shots: QaShot[] };

/**
 * نوع داده «QaProgress».
 * فیلدها (4): n?، rounds?، phase?، message?.
 */
export type QaProgress = { n?: number; rounds?: number; phase?: "start" | "lock" | "measure" | "frames" | "fix" | "final"; message?: string };

/**
 * نوع داده «QaReport».
 * فیلدها (17): state?، summary?، progress?، started_at?، beat?، reverted?، timed_out?، kept?،
 * rounds?، fixed?، remaining?، info? و 5 مورد دیگر.
 */
export type QaReport = {
  state?: "running" | "done" | "failed";
  summary?: string;
  progress?: QaProgress;
  started_at?: string;
  beat?: string;
  reverted?: boolean;
  timed_out?: boolean;
  kept?: { state: number; of: number };
  rounds?: QaRound[];
  fixed?: number;
  remaining?: Finding[];
  info?: Finding[];
  geometry?: boolean;
  geometry_error?: string;
  geometry_skipped?: string;
  applied?: boolean;
  at?: string;
};

/**
 * نوع داده «CritiqueShot».
 * فیلدها (4): scene، frame، image_rel?، image_url?.
 */
export type CritiqueShot = { scene: number; frame: number; image_rel?: string; image_url?: string };

/**
 * نوع داده «CritiqueRound».
 * فیلدها (8): n، verdict، issues، ops، applied، rejected، before، after.
 */
export type CritiqueRound = {
  n: number;
  verdict: "ok" | "fix";
  issues: { scene: number; problem: string; severity: "low" | "medium" | "high" }[];
  ops: unknown[];
  applied: unknown[];
  rejected: { op: unknown; why: string }[];
  before: CritiqueShot[];
  after: CritiqueShot[];
};

/**
 * نوع داده «Critique».
 * فیلدها (4): state?، message?، rounds?، attempts?.
 */
export type Critique = { state?: "waiting" | "running" | "done" | "failed" | "unavailable"; message?: string; rounds?: CritiqueRound[]; attempts?: number };

/**
 * نوع داده «HistoryRow».
 * فیلدها (5): n، label، source، current، created_at.
 */
export type HistoryRow = { n: number; label: string; source: string; current: boolean; created_at: string };

/**
 * نوع داده «PlanDTO».
 * فیلدها (11): id، title، spec، rev، can_undo، can_redo، qa، critique، history?، warnings?،
 * updated_at.
 */
export type PlanDTO = {
  id: number;
  title: string;
  spec: Spec;
  rev: number;
  can_undo: boolean;
  can_redo: boolean;
  qa: QaReport;
  critique: Critique;
  history?: HistoryRow[];
  warnings?: string[];
  updated_at: string;
};

/**
 * نوع داده «PlanRow».
 * فیلدها (8): id، title، updated_at، rev، style?، aspect?، scenes، renders.
 */
export type PlanRow = { id: number; title: string; updated_at: string; rev: number; style?: string; aspect?: string; scenes: number; renders: number };

/**
 * نوع داده «SoundInfo».
 * فیلدها (4): voices، music، note، hint.
 */
export type SoundInfo = {
  voices: { id: string; name: string; where: string; available: boolean; gender?: string }[];
  music: { ref: string; title: string; duration: number; bpm?: number; license: string }[];
  note: string;
  hint: string;
};

/**
 * نوع داده «RenderRow».
 * فیلدها (32): id، mode، mode_label، title، style، style_name، aspect، state، state_label، active،
 * progress، message و 20 مورد دیگر.
 */
export type RenderRow = {
  id: number;
  mode: "template" | "ai" | "code";
  mode_label: string;
  title: string;
  style: string;
  style_name: string;
  aspect: string;
  state: "QUEUED" | "PREPARING" | "WAITING_NODE" | "RENDERING" | "READY" | "FAILED" | "CANCELLED";
  state_label: string;
  active: boolean;
  progress: number;
  message: string;
  error: string;
  target: "node" | "site";
  target_label: string;
  quality: string | null;
  duration_s: number;
  width: number;
  height: number;
  bytes: number;
  render_s: number;
  video_id: number | null;
  video_ref: string | null;
  video_url: string | null;
  poster_url: string | null;
  created_at: string;
  finished_at: string | null;
  job_uid: string;
  plan_id?: number | null;
  qa?: QaReport;
  audio?: { has_audio?: boolean; error?: string; mux?: string; voice?: { engine?: string; cue_source?: string; note?: string }; music?: { title?: string; bpm?: number }; mix?: { lufs?: number } };
  has_audio?: boolean;
};

/**
 * نوع داده «NodeInfo».
 * فیلدها (9): registered، capable، online، capable_online، state، message، detail، names،
 * style_def?.
 */
export type NodeInfo = {
  registered: number;
  capable: number;
  online: number;
  capable_online: number;
  state: "none" | "ready" | "installing" | "failed" | "checking" | "offline" | "outdated";
  message: string;
  detail: { state?: string; progress?: number; message?: string; error?: string; gl?: string; gpu?: boolean };
  names: string[];
  /** بستهٔ موشنِ گره سبک‌های شخصی را می‌کشد؟ (بدونِ گره = رندرِ سایت = همیشه) */
  style_def?: boolean;
};

/**
 * نوع داده «Overview».
 * فیلدها (7): renders، node، site، brand، limits، code، sample_spec.
 */
export type Overview = {
  renders: RenderRow[];
  node: NodeInfo;
  site: { ready: boolean; reasons: string[] };
  brand: { name: string; colors: string[]; logo: string | null; logo_url: string | null };
  limits: {
    max_scenes: number;
    max_total_node: number;
    max_total_site: number;
    site_max_short_side: number;
    qualities: string[];
    default_quality: string;
    fps: number[];
    max_code_kb: number;
  };
  code: { samples: { id: string; title: string; code: string }[]; allowed_imports: string[] };
  sample_spec: Spec;
};

/**
 * نوع داده «Source».
 * فیلدها (4): ref، title، url، group.
 */
export type Source = { ref: string; title: string; url: string; group: string };

/**
 * تابع «base»: پایه.
 * ورودی: id: string | number.
 * خروجی: string.
 */
const base = (id: string | number) => `/stores/${id}/motion`;

/**
 * ثابت «motionApi»: API حرکت.
 * کلیدها: catalog، overview، sources، upload، preview، ai، library، sound، createPlan، plans و 17
 * مورد دیگر.
 */
export const motionApi = {
  /**
   * متدِ شیء «motionApi.catalog»: کاتالوگ.
   * خروجی: نتیجهٔ api.get<Catalog>("/motion/sty…().
   * اثر جانبی: فراخوانی GET /motion/styles/.
   */
  catalog: () => api.get<Catalog>("/motion/styles/").then((r) => r.data),
  /**
   * متدِ شیء «motionApi.overview»: نمای کلی.
   * ورودی: id: string | number.
   * خروجی: نتیجهٔ api.get<Overview>(`${base(id)…().
   * اثر جانبی: فراخوانی GET {…}/.
   */
  overview: (id: string | number) => api.get<Overview>(`${base(id)}/`).then((r) => r.data),
  /**
   * متدِ شیء «motionApi.sources»: منبع.
   * ورودی: id: string | number، refs?: string[].
   * خروجی: نتیجهٔ api.get<{ sources: Source[] }…().
   * اثر جانبی: فراخوانی GET {…}/sources/.
   */
  sources: (id: string | number, refs?: string[]) => api.get<{ sources: Source[] }>(`${base(id)}/sources/`, refs && refs.length ? { params: { refs: refs.join(",") } } : undefined).then((r) => r.data.sources),
  /**
   * متدِ شیء «motionApi.upload»: آپلود.
   * ورودی: id: string | number، file: File.
   * خروجی: نتیجهٔ api.post<{ assets: { id: numb…().
   * اثر جانبی: فراخوانی POST {…}/assets/.
   */
  upload: (id: string | number, file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    return api.post<{ assets: { id: number; ref: string; title: string; url: string }[]; errors: string[] }>(`${base(id)}/assets/`, fd).then((r) => r.data);
  },
  /**
   * متدِ شیء «motionApi.preview»: پیش‌نمایش.
   * ورودی: id: string | number، spec: Spec.
   * خروجی: نتیجهٔ api.post<{ spec: Spec; total_…().
   * اثر جانبی: فراخوانی POST {…}/preview/.
   */
  preview: (id: string | number, spec: Spec) => api.post<{ spec: Spec; total_s: number }>(`${base(id)}/preview/`, { spec }).then((r) => r.data),
  /**
   * متدِ شیء «motionApi.ai»: هوش مصنوعی.
   * ورودی: id: string | number، body: { idea: string; style: string; as….
   * خروجی: نتیجهٔ api.post<{ spec: Spec; source…().
   * اثر جانبی: فراخوانی POST {…}/ai/.
   */
  ai: (id: string | number, body: { idea: string; style: string; aspect: string; lang: string; seconds?: number; brand?: Brand; platform?: string }) =>
    api.post<{ spec: Spec; source: "ai" | "rules"; message: string; title: string; components?: string[]; queued?: Queued }>(`${base(id)}/ai/`, body).then((r) => r.data),
  /**
   * متدِ شیء «motionApi.library»: کتابخانه.
   * خروجی: نتیجهٔ api.get<Library>("/motion/lib…().
   * اثر جانبی: فراخوانی GET /motion/library/.
   */
  library: () => api.get<Library>("/motion/library/").then((r) => r.data),
  /**
   * متدِ شیء «motionApi.sound»: صدا.
   * ورودی: id: string | number.
   * خروجی: نتیجهٔ api.get<SoundInfo>(`${base(id…().
   * اثر جانبی: فراخوانی GET {…}/sound/.
   */
  sound: (id: string | number) => api.get<SoundInfo>(`${base(id)}/sound/`).then((r) => r.data),
  /**
   * متدِ شیء «motionApi.createPlan»: ساختنِ برنامه.
   * ورودی: id: string | number، spec: Spec، title = "".
   * خروجی: نتیجهٔ api.post<{ plan: PlanDTO }>(`…().
   * اثر جانبی: فراخوانی POST {…}/plans/.
   */
  createPlan: (id: string | number, spec: Spec, title = "") => api.post<{ plan: PlanDTO }>(`${base(id)}/plans/`, { spec, title }).then((r) => r.data.plan),
  /**
   * متدِ شیء «motionApi.plans»: plans.
   * ورودی: id: string | number.
   * خروجی: نتیجهٔ api.get<{ plans: PlanRow[] }>…().
   * اثر جانبی: فراخوانی GET {…}/plans/.
   */
  plans: (id: string | number) => api.get<{ plans: PlanRow[] }>(`${base(id)}/plans/`).then((r) => r.data.plans),
  /**
   * متدِ شیء «motionApi.deletePlan»: حذفِ برنامه.
   * ورودی: id: string | number، pid: number.
   * خروجی: نتیجهٔ api.delete(`${base(id)}/plans…().
   * اثر جانبی: فراخوانی DELETE {…}/plans/{…}/.
   */
  deletePlan: (id: string | number, pid: number) => api.delete(`${base(id)}/plans/${pid}/`).then(() => undefined),
  /**
   * متدِ شیء «motionApi.plan»: برنامه.
   * ورودی: id: string | number، pid: number.
   * خروجی: نتیجهٔ api.get<{ plan: PlanDTO }>(`$…().
   * اثر جانبی: فراخوانی GET {…}/plans/{…}/.
   */
  plan: (id: string | number, pid: number) => api.get<{ plan: PlanDTO }>(`${base(id)}/plans/${pid}/`).then((r) => r.data.plan),
  /**
   * متدِ شیء «motionApi.savePlan»: ذخیرهٔ برنامه.
   * ورودی: id: string | number، pid: number، spec: Spec، title = "".
   * خروجی: نتیجهٔ api.put<{ plan: PlanDTO; note…().
   * اثر جانبی: فراخوانی PUT {…}/plans/{…}/.
   */
  savePlan: (id: string | number, pid: number, spec: Spec, title = "") =>
    api.put<{ plan: PlanDTO; notes: string[] }>(`${base(id)}/plans/${pid}/`, { spec, title }).then((r) => r.data),
  /**
   * متدِ شیء «motionApi.patchPlan»: برنامهٔ اصلاح.
   * ورودی: id: string | number، pid: number، ops: unknown[]، label = "".
   * خروجی: نتیجهٔ api.post<{ plan: PlanDTO; cha…().
   * اثر جانبی: فراخوانی POST {…}/plans/{…}/patch/.
   */
  patchPlan: (id: string | number, pid: number, ops: unknown[], label = "") =>
    api.post<{ plan: PlanDTO; changes: string[] }>(`${base(id)}/plans/${pid}/patch/`, { ops, label }).then((r) => r.data),
  /**
   * متدِ شیء «motionApi.chat»: گفتگو.
   * ورودی: id: string | number، pid: number، text: string.
   * خروجی: نتیجهٔ api.post<{ plan: PlanDTO; say…().
   * اثر جانبی: فراخوانی POST {…}/plans/{…}/chat/.
   */
  chat: (id: string | number, pid: number, text: string) =>
    api.post<{ plan: PlanDTO; say: string; source: "ai" | "rules"; message: string; applied: boolean; changes?: string[] }>(`${base(id)}/plans/${pid}/chat/`, { text }).then((r) => r.data),
  /**
   * متدِ شیء «motionApi.planStep»: گامِ برنامه.
   * ورودی: id: string | number، pid: number، action: "undo" | "redo".
   * خروجی: نتیجهٔ api.post<{ plan: PlanDTO }>(`…().
   * اثر جانبی: فراخوانی POST {…}/plans/{…}/{…}/.
   */
  planStep: (id: string | number, pid: number, action: "undo" | "redo") => api.post<{ plan: PlanDTO }>(`${base(id)}/plans/${pid}/${action}/`, {}).then((r) => r.data.plan),
  /**
   * متدِ شیء «motionApi.restore»: بازیابی.
   * ورودی: id: string | number، pid: number، n: number.
   * خروجی: نتیجهٔ api.post<{ plan: PlanDTO }>(`…().
   * اثر جانبی: فراخوانی POST {…}/plans/{…}/restore/.
   */
  restore: (id: string | number, pid: number, n: number) => api.post<{ plan: PlanDTO }>(`${base(id)}/plans/${pid}/restore/`, { n }).then((r) => r.data.plan),
  /**
   * متدِ شیء «motionApi.runQa»: اجرایِ پرسش و پاسخ.
   * ورودی: id: string | number، pid: number، apply = true، geometry = true.
   * خروجی: نتیجهٔ api.post<{ plan: PlanDTO }>(`…().
   * اثر جانبی: فراخوانی POST {…}/plans/{…}/qa/.
   */
  runQa: (id: string | number, pid: number, apply = true, geometry = true) =>
    api.post<{ plan: PlanDTO }>(`${base(id)}/plans/${pid}/qa/`, { apply, geometry }).then((r) => r.data.plan),
  /**
   * متدِ شیء «motionApi.runCritique»: اجرایِ نقد.
   * ورودی: id: string | number، pid: number.
   * خروجی: نتیجهٔ api.post<{ plan: PlanDTO }>(`…().
   * اثر جانبی: فراخوانی POST {…}/plans/{…}/critique/.
   */
  runCritique: (id: string | number, pid: number) => api.post<{ plan: PlanDTO }>(`${base(id)}/plans/${pid}/critique/`, {}).then((r) => r.data.plan),
  /**
   * متدِ شیء «motionApi.renderPlan»: رندرِ برنامه.
   * ورودی: id: string | number، pid: number، body: Record<string, unknown>.
   * خروجی: نتیجهٔ api.post<{ render: RenderRow;…().
   * اثر جانبی: فراخوانی POST {…}/plans/{…}/render/.
   */
  renderPlan: (id: string | number, pid: number, body: Record<string, unknown>) =>
    api.post<{ render: RenderRow; node: NodeInfo }>(`${base(id)}/plans/${pid}/render/`, body).then((r) => r.data),
  /**
   * متدِ شیء «motionApi.aiCode»: کدِ هوش مصنوعی.
   * ورودی: id: string | number، body: { idea: string; style?: string; a….
   * خروجی: نتیجهٔ api.post<{ code?: string; war…().
   * اثر جانبی: فراخوانی POST {…}/ai-code/.
   */
  aiCode: (id: string | number, body: { idea: string; style?: string; aspect?: string }) =>
    api.post<{ code?: string; warning?: string; queued?: Queued; message?: string }>(`${base(id)}/ai-code/`, body).then((r) => r.data),
  /**
   * متدِ شیء «motionApi.checkCode»: بررسیِ کد.
   * ورودی: id: string | number، code: string.
   * خروجی: نتیجهٔ api.post<{ ok: boolean; error…().
   * اثر جانبی: فراخوانی POST {…}/code/check/.
   */
  checkCode: (id: string | number, code: string) =>
    api.post<{ ok: boolean; error?: string; line?: number | null; kind?: string }>(`${base(id)}/code/check/`, { code }).then((r) => r.data),
  /**
   * متدِ شیء «motionApi.render»: رندر.
   * ورودی: id: string | number، body: Record<string, unknown>.
   * خروجی: نتیجهٔ api.post<{ render: RenderRow;…().
   * اثر جانبی: فراخوانی POST {…}/renders/.
   */
  render: (id: string | number, body: Record<string, unknown>) =>
    api.post<{ render: RenderRow; node: NodeInfo }>(`${base(id)}/renders/`, body).then((r) => r.data),
  /**
   * متدِ شیء «motionApi.renders»: renders.
   * ورودی: id: string | number.
   * خروجی: نتیجهٔ api.get<{ renders: RenderRow[…().
   * اثر جانبی: فراخوانی GET {…}/renders/.
   */
  renders: (id: string | number) => api.get<{ renders: RenderRow[] }>(`${base(id)}/renders/`).then((r) => r.data.renders),
  /**
   * متدِ شیء «motionApi.one»: one.
   * ورودی: id: string | number، rid: number، full = false.
   * خروجی: نتیجهٔ api.get<{ render: RenderRow &…().
   * اثر جانبی: فراخوانی GET {…}/renders/{…}/{…}.
   */
  one: (id: string | number, rid: number, full = false) =>
    api.get<{ render: RenderRow & { spec?: Spec; code?: string } }>(`${base(id)}/renders/${rid}/${full ? "?full=1" : ""}`).then((r) => r.data.render),
  /**
   * متدِ شیء «motionApi.act»: act.
   * ورودی: id: string | number، rid: number، action: "cancel" | "site" | "retry".
   * خروجی: نتیجهٔ api.post<{ render: RenderRow …().
   * اثر جانبی: فراخوانی POST {…}/renders/{…}/{…}/.
   */
  act: (id: string | number, rid: number, action: "cancel" | "site" | "retry") =>
    api.post<{ render: RenderRow }>(`${base(id)}/renders/${rid}/${action}/`, {}).then((r) => r.data.render),
  /**
   * متدِ شیء «motionApi.remove»: حذف.
   * ورودی: id: string | number، rid: number.
   * خروجی: نتیجهٔ api.delete().
   * اثر جانبی: فراخوانی DELETE {…}/renders/{…}/.
   */
  remove: (id: string | number, rid: number) => api.delete(`${base(id)}/renders/${rid}/`),
};

/**
 * ثابت «customApi»: API سفارشی.
 * کلیدها: schema، list، get، save، update، remove، exportJson، importJson، validate، describe و 4
 * مورد دیگر.
 */
export const customApi = {
  /**
   * متدِ شیء «customApi.schema»: schema.
   * خروجی: نتیجهٔ api.get<StyleSchema>("/motion…().
   * اثر جانبی: فراخوانی GET /motion/style-schema/.
   */
  schema: () => api.get<StyleSchema>("/motion/style-schema/").then((r) => r.data),
  /**
   * متدِ شیء «customApi.list»: فهرست.
   * ورودی: id: string | number.
   * خروجی: نتیجهٔ api.get<{ styles: StyleDef[];…().
   * اثر جانبی: فراخوانی GET {…}/custom-styles/.
   */
  list: (id: string | number) => api.get<{ styles: StyleDef[]; can_global: boolean; limits: { per_store: number; global: number } }>(`${base(id)}/custom-styles/`).then((r) => r.data),
  /**
   * متدِ شیء «customApi.get»: دریافت.
   * ورودی: id: string | number، pk: number.
   * خروجی: نتیجهٔ api.get<{ style: StyleDef & S…().
   * اثر جانبی: فراخوانی GET {…}/custom-styles/{…}/.
   */
  get: (id: string | number, pk: number) => api.get<{ style: StyleDef & StyleDoc }>(`${base(id)}/custom-styles/${pk}/`).then((r) => r.data.style),
  /**
   * متدِ شیء «customApi.save»: ذخیره.
   * ورودی: id: string | number، body: { style: StyleDoc; scope: "store"….
   * خروجی: نتیجهٔ api.post<{ style: StyleDef }>…().
   * اثر جانبی: فراخوانی POST {…}/custom-styles/.
   */
  save: (id: string | number, body: { style: StyleDoc; scope: "store" | "global"; base_style?: string }) =>
    api.post<{ style: StyleDef }>(`${base(id)}/custom-styles/`, body).then((r) => r.data.style),
  /**
   * متدِ شیء «customApi.update»: به‌روزرسانی.
   * ورودی: id: string | number، pk: number، style: StyleDoc.
   * خروجی: نتیجهٔ api.put<{ style: StyleDef }>(…().
   * اثر جانبی: فراخوانی PUT {…}/custom-styles/{…}/.
   */
  update: (id: string | number, pk: number, style: StyleDoc) => api.put<{ style: StyleDef }>(`${base(id)}/custom-styles/${pk}/`, { style }).then((r) => r.data.style),
  /**
   * متدِ شیء «customApi.remove»: حذف.
   * ورودی: id: string | number، pk: number.
   * خروجی: نتیجهٔ api.delete(`${base(id)}/custo…().
   * اثر جانبی: فراخوانی DELETE {…}/custom-styles/{…}/.
   */
  remove: (id: string | number, pk: number) => api.delete(`${base(id)}/custom-styles/${pk}/`).then(() => undefined),
  /**
   * متدِ شیء «customApi.exportJson»: خروجی‌گرفتن ازِ JSON.
   * ورودی: id: string | number، pk: number.
   * خروجی: نتیجهٔ api.get<{ nm_motion_style: nu…().
   * اثر جانبی: فراخوانی GET {…}/custom-styles/{…}/export/.
   */
  exportJson: (id: string | number, pk: number) => api.get<{ nm_motion_style: number; style: StyleDoc }>(`${base(id)}/custom-styles/${pk}/export/`).then((r) => r.data),
  /**
   * متدِ شیء «customApi.importJson»: درون‌ریزیِ JSON.
   * ورودی: id: string | number، json: unknown.
   * خروجی: نتیجهٔ api.post<{ style: StyleDoc; n…().
   * اثر جانبی: فراخوانی POST {…}/custom-styles/import/.
   */
  importJson: (id: string | number, json: unknown) =>
    api.post<{ style: StyleDoc; notes: string[]; contrast: ContrastReport }>(`${base(id)}/custom-styles/import/`, { json }).then((r) => r.data),
  /**
   * متدِ شیء «customApi.validate»: اعتبارسنجی.
   * ورودی: id: string | number، style: StyleDoc.
   * خروجی: نتیجهٔ api.post<{ style: StyleDoc; n…().
   * اثر جانبی: فراخوانی POST {…}/custom-styles/validate/.
   */
  validate: (id: string | number, style: StyleDoc) =>
    api.post<{ style: StyleDoc; notes: string[]; contrast: ContrastReport; hash: string; fixed_palette?: Record<string, string> }>(`${base(id)}/custom-styles/validate/`, { style }).then((r) => r.data),
  /**
   * متدِ شیء «customApi.describe»: توصیف.
   * ورودی: id: string | number، text: string، baseStyle?: string.
   * خروجی: نتیجهٔ api.post<{ style: StyleDoc; s…().
   * اثر جانبی: فراخوانی POST {…}/custom-styles/describe/.
   */
  describe: (id: string | number, text: string, baseStyle?: string) =>
    api.post<{ style: StyleDoc; source: "ai" | "rules"; message: string; contrast: ContrastReport; queued?: Queued }>(`${base(id)}/custom-styles/describe/`, { text, base_style: baseStyle }).then((r) => r.data),
  /**
   * متدِ شیء «customApi.palette»: پالت.
   * ورودی: id: string | number، colors?: string[]، dark?: boolean.
   * خروجی: نتیجهٔ api.post<{ palette: Record<st…().
   * اثر جانبی: فراخوانی POST {…}/custom-styles/palette/.
   */
  palette: (id: string | number, colors?: string[], dark?: boolean) =>
    api.post<{ palette: Record<string, string>; from: string[] }>(`${base(id)}/custom-styles/palette/`, { colors, dark }).then((r) => r.data),
  /**
   * متدِ شیء «customApi.preview»: پیش‌نمایش.
   * ورودی: id: string | number، style: StyleDoc، aspect: string، scenes = 2.
   * خروجی: نتیجهٔ api.post<{ spec: Spec }>(`${b…().
   * اثر جانبی: فراخوانی POST {…}/custom-styles/preview/.
   */
  preview: (id: string | number, style: StyleDoc, aspect: string, scenes = 2) =>
    api.post<{ spec: Spec }>(`${base(id)}/custom-styles/preview/`, { style, aspect, scenes }).then((r) => r.data.spec),
  /**
   * متدِ شیء «customApi.check»: بررسی.
   * ورودی: id: string | number، style: StyleDoc.
   * خروجی: نتیجهٔ api.post<{ check: StyleCheck;…().
   * اثر جانبی: فراخوانی POST {…}/custom-styles/check/.
   */
  check: (id: string | number, style: StyleDoc) =>
    api.post<{ check: StyleCheck; fixed_palette: Record<string, string> | null }>(`${base(id)}/custom-styles/check/`, { style }).then((r) => r.data),
  /**
   * متدِ شیء «customApi.checkGet»: بررسیِ دریافت.
   * ورودی: id: string | number، cid: number.
   * خروجی: نتیجهٔ api.get<{ check: StyleCheck }…().
   * اثر جانبی: فراخوانی GET {…}/custom-styles/check/{…}/.
   */
  checkGet: (id: string | number, cid: number) => api.get<{ check: StyleCheck }>(`${base(id)}/custom-styles/check/${cid}/`).then((r) => r.data.check),
};

/**
 * تابع «thumbUrl»: نشانیِ بندانگشتی.
 * ورودی: styleId: string.
 * خروجی: string.
 */
export const thumbUrl = (styleId: string) => `/api/v1/motion/styles/${styleId}/thumb/`;

/**
 * ثابتِ رشته‌ای «PLAYER_URL»: نشانیِ پخش‌کننده.
 */
export const PLAYER_URL = "/api/v1/motion/player/";

/**
 * ثابت «SCENE_LABELS»: برچسبِ صحنه.
 * کلیدها: title، list، quote، stat، compare، product، logo، app، cta.
 */
export const SCENE_LABELS: Record<string, string> = {
  title: "کارتِ عنوان",
  list: "فهرست / مراحل",
  quote: "نقل‌قول",
  stat: "عددِ بزرگ",
  compare: "قبل و بعد",
  product: "معرفیِ محصول",
  logo: "لوگو (استینگ)",
  app: "نمایشِ اپ در قابِ گوشی",
  cta: "دعوت به اقدام",
};

/**
 * تابع «COMPONENT_THUMB»: component بندانگشتی.
 * ورودی: cid: string.
 * خروجی: string.
 */
export const COMPONENT_THUMB = (cid: string) => `/api/v1/motion/components/${cid}/thumb/`;

/**
 * ثابت «QUALITY_LABELS»: برچسبِ کیفیت.
 * کلیدها: "360"، "540"، "720"، "1080".
 */
export const QUALITY_LABELS: Record<string, string> = {
  "360": "۳۶۰ (پیش‌نمایشِ سریع)",
  "540": "۵۴۰",
  "720": "۷۲۰ (HD)",
  "1080": "۱۰۸۰ (Full HD)",
};

/**
 * تابع «errText»: err متن.
 * ورودی: e: unknown.
 * خروجی: string.
 */
export function errText(e: unknown): string {
  const any = e as { response?: { data?: { error?: { message?: string }; detail?: string } }; message?: string };
  return any?.response?.data?.error?.message || any?.response?.data?.detail || any?.message || "خطای نامشخص";
}
