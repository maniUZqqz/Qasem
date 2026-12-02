/**
 * کلاینتِ API ِ ادیتورِ عکس (بک‌اند apps/photoedit).
 * نمادهای اصلی: type Where، type ParamSpec، type Tool، type Params، type Operation، type
 * EditorModeKey، type Recipe، type KitParam، ….
 * وابسته به: api/client.ts.
 * استفاده می‌شود در: features/content/photo/ModePanels.tsx،
 * features/content/photo/OperationForm.tsx، features/content/photo/PhotoEditorPage.tsx،
 * features/content/photo/ResultCard.tsx و 30 فایل دیگر.
 */

import { api } from "../../../api/client";

/** «ادیتور عکس» — همان شکلِ backend/apps/photoedit/views.py */

export type Where = "server" | "node";

/**
 * نوع داده «ParamSpec».
 * فیلدها (10): key، title، type، default، help?، min?، max?، step?، unit?، options?.
 */
export type ParamSpec = {
  key: string;
  title: string;
  type: "number" | "select" | "bool" | "text" | "color" | "adjust" | "spots" | "curve" | "layers" | "quad";
  default: unknown;
  help?: string;
  min?: number;
  max?: number;
  step?: number;
  unit?: string;
  options?: { value: string; label: string; help?: string }[];
};

/**
 * نوع داده «Tool».
 * فیلدها (8): key، title، where، help، icon?، single?، hidden?، params.
 */
export type Tool = {
  key: string;
  title: string;
  where: Where;
  help: string;
  icon?: string;
  single?: boolean;
  /** ابزارِ داخلی (develop / compose / perspective) که در فهرستِ «افزودنِ ابزار» نمی‌آید */
  hidden?: boolean;
  params: ParamSpec[];
};

/**
 * نوع «Params» = Record<string, unknown>.
 */
export type Params = Record<string, unknown>;

/**
 * نوع داده «Operation».
 * فیلدها (8): tool، params، on?، optional?، reason?، title?، where?، group?.
 */
export type Operation = {
  tool: string;
  params: Params;
  on?: boolean;
  optional?: boolean;
  reason?: string;
  title?: string;
  where?: Where;
  /** گروهِ لغزنده‌های کیت (نور، رنگ، …) وقتی این کار از «انتخابِ کیت/هوش مصنوعی» آمده */
  group?: string;
};

/**
 * نوع «EditorModeKey»: یکی از "auto"، "prompt"، "manual".
 */
export type EditorModeKey = "auto" | "prompt" | "manual";

/**
 * نوع داده «Recipe».
 * فیلدها (6): key، title، help، operations، needs_node، mode.
 */
export type Recipe = {
  key: string;
  title: string;
  help: string;
  operations: Operation[];
  needs_node: boolean;
  /** هر دستور در کدام حالتِ ادیتور زندگی می‌کند */
  mode: EditorModeKey;
};

/**
 * نوع داده «KitParam».
 * فیلدها (9): key، group، title، help، min، max، default، step، unit.
 */
export type KitParam = {
  key: string;
  group: string;
  title: string;
  help: string;
  min: number;
  max: number;
  default: number;
  step: number;
  unit: string;
};

export type Kit = {
  groups: { key: string; title: string; help: string }[];
  params: KitParam[];
  presets: { key: string; title: string; help: string; kind: string; recipe?: KitRecipe }[];
};

/**
 * نوع داده «KitRecipe».
 * فیلدها (4): adjust?، curve?، background?، output?.
 */
export type KitRecipe = {
  adjust?: Record<string, number>;
  curve?: Record<string, [number, number][]>;
  background?: { remove?: boolean; color?: string; shadow?: number; method?: string };
  output?: { square?: boolean; padding?: number; longEdge?: number; format?: string; quality?: number };
};

export type NodeStatus = { online: boolean; nodes: string[] };

export type Finding = { what: string; note: string; value: number };

/**
 * نوع «Facts» = Record<string, number | boolean>.
 */
export type Facts = Record<string, number | boolean>;

/** «ویرایش با دستور»: چه کسی (و روی کدام سرور) جواب داد — backend/apps/photoedit/smart.py ⇒ PhotoEdit.stats["smart"] */
export type SmartInfo = {
  /** node = سرورِ پردازش (کیت)، site = هوشِ مصنوعی از سرورِ سایت (لوکال ⇄ متیس) */
  path: "node" | "site";
  /** کدام مسیر جواب داد؛ خالی = هوشِ مصنوعی جواب نداد (جایگزینِ سبک) */
  via: "local" | "metis" | "";
  model: string;
  /** «متیس (gpt-4o-mini)» · «لوکال (qwen3-vl:30b)» · «لوکال (سرورِ پردازش)» · «بدون هوش مصنوعی — …» */
  label: string;
  /** مسیرِ اول جواب نداد و پشتیبان جواب داد */
  fell_back: boolean;
  /** دلیلِ پشتیبان‌گیری یا شکست، به فارسی */
  reason: string;
  adjust: Record<string, number>;
  notes: string;
  /** هوشِ مصنوعی در کار نبود؛ فقط نور و رنگِ خودکارِ سبک */
  fallback: boolean;
  goal?: string;
  preset?: string;
  tools?: string[];
  seconds?: number;
  /** مسیرِ سرورِ پردازش هنوز جوابش نیامده */
  pending?: boolean;
};

/** تصمیمِ مسیرِ «ویرایش با دستور» پیش از ساخت (از POST plan/) */
export type SmartDecision = { path: "node" | "site"; first: "local" | "metis"; node_online: boolean; reason: string };

/**
 * نوع داده «Edit».
 * فیلدها (27): id، asset، number، batch، recipe، recipe_title، operations، chosen، needs_node،
 * smart?، state، state_label و 15 مورد دیگر.
 */
export type Edit = {
  id: number;
  asset: number;
  number: number;
  batch: string;
  recipe: string;
  recipe_title: string;
  operations: { tool: string; params: Params; title: string; where: Where; reason?: string }[];
  /** آنچه کیت/هوشِ مصنوعی واقعاً انتخاب کرد، به‌صورتِ کارهای جدا و قابل‌ویرایش */
  chosen: Operation[];
  needs_node: boolean;
  /** فقط برای «ویرایش با دستور»: کی جواب داد (null = ویرایشِ دیگر) */
  smart?: SmartInfo | null;
  state: "QUEUED" | "NODE" | "SERVER" | "READY" | "FAILED" | "CANCELLED";
  state_label: string;
  active: boolean;
  progress: number;
  message: string;
  error: string;
  urls: { result: string | null; preview: string | null; thumb: string | null; node: string | null };
  size: [number, number] | null;
  after: Facts | null;
  kit: { recipe?: Params; notes?: string | string[]; usedAi?: boolean; error?: string; auto?: boolean };
  server_notes: string[];
  node: string | null;
  node_seconds: number | null;
  bytes: number | null;
  format: string | null;
  saved: {
    product_images?: { id: number; product: number }[];
    generated_images?: { id: number; product: number }[];
    assets?: number[];
  };
  created_at: string;
};

/**
 * نوع داده «KitAnalysis».
 * فیلدها (5): state?، message?، text?، notes?، error?.
 */
export type KitAnalysis = {
  state?: string;
  message?: string;
  text?: string;
  notes?: string[];
  error?: string;
};

/**
 * نوع داده «Asset».
 * فیلدها (21): id، title، source_kind، source_label، source_ref، product، product_name، url، thumb،
 * preview، width، height و 9 مورد دیگر.
 */
export type Asset = {
  id: number;
  title: string;
  source_kind: "upload" | "product" | "generated" | "edit";
  source_label: string;
  source_ref: string;
  product: number | null;
  product_name: string | null;
  url: string;
  thumb: string;
  preview: string;
  width: number;
  height: number;
  size_bytes: number;
  has_alpha: boolean;
  facts: Facts;
  findings: Finding[];
  kit_analysis: KitAnalysis;
  created_at: string;
  last_edit?: Edit | null;
  edits_count?: number;
  edits?: Edit[];
};

/**
 * نوع داده «Overview».
 * فیلدها (9): assets، active، tools، recipes، kit، node، store_logo، limits، examples?.
 */
export type Overview = {
  assets: Asset[];
  active: Edit[];
  tools: Tool[];
  recipes: Recipe[];
  kit: Kit;
  node: NodeStatus;
  store_logo: string | null;
  limits: { max_upload_mb: number; max_batch: number };
  /** مثال‌های دستورِ «طراحِ خودکار» از خودِ فروشگاه، بی قیمت (نبودنش ⇐ مثال‌های عمومی) */
  examples?: { design: string[] };
};

export type Sources = {
  products: { id: number; name: string; images: { ref: string; id: number; url: string; imported: boolean }[] }[];
  generated: {
    ref: string;
    id: number;
    url: string;
    product_id: number;
    product_name: string;
    kind_label: string;
    imported: boolean;
  }[];
};

/**
 * نوع داده «Plan».
 * فیلدها (5): recipe، operations، node، findings، smart?.
 */
export type Plan = {
  recipe: string;
  operations: Operation[];
  node: NodeStatus;
  findings: Finding[];
  /** فقط وقتی دستور «ویرایش با دستور» دارد */
  smart?: SmartDecision;
};

/**
 * تابع «base»: پایه.
 * ورودی: store: string.
 * خروجی: string.
 */
const base = (store: string) => `/stores/${store}/photo-editor`;

/** «ویرایش با دستور» وقتی سرورِ پردازش خاموش است: انتخابِ کاربر (و «به‌خاطر بسپار») */
export type OfflineChoice = { smart_offline?: "site" | "queue"; remember?: boolean };
/** run() به‌جای جملهٔ خطا این را برمی‌گرداند وقتی سرور می‌گوید باید از کاربر پرسید */
export const NEEDS_CHOICE = "__needs_choice__";

/**
 * تابع «isNeedsChoice»: بررسیِ اینکه گزینهٔ نیاز برقرار است یا نه (boolean).
 * ورودی: err: unknown.
 * خروجی: boolean.
 */
export const isNeedsChoice = (err: unknown): boolean =>
  (err as { response?: { status?: number; data?: { error?: { code?: string } } } })?.response?.data?.error?.code === "needs_choice";

/**
 * ثابت «photoApi»: API عکس.
 * کلیدها: overview، sources، upload، importRefs، asset، removeAsset، analyze، plan، apply،
 * applyRecipe و 5 مورد دیگر.
 */
export const photoApi = {
  /**
   * متدِ شیء «photoApi.overview»: نمای کلی.
   * ورودی: store: string.
   * خروجی: نتیجهٔ api.get<Overview>(`${base(sto…().
   * اثر جانبی: فراخوانی GET {…}/.
   */
  overview: (store: string) => api.get<Overview>(`${base(store)}/`).then((r) => r.data),
  /**
   * متدِ شیء «photoApi.sources»: منبع.
   * ورودی: store: string.
   * خروجی: نتیجهٔ api.get<Sources>(`${base(stor…().
   * اثر جانبی: فراخوانی GET {…}/sources/.
   */
  sources: (store: string) => api.get<Sources>(`${base(store)}/sources/`).then((r) => r.data),
  /**
   * متدِ شیء «photoApi.upload»: آپلود.
   * ورودی: store: string، files: File[].
   * خروجی: نتیجهٔ api .post<{ assets: Asset[]; …().
   * اثر جانبی: فراخوانی POST {…}/assets/.
   */
  upload: (store: string, files: File[]) => {
    const body = new FormData();
    files.forEach((f) => body.append("files", f));
    return api
      .post<{ assets: Asset[]; errors: string[] }>(`${base(store)}/assets/`, body)
      .then((r) => r.data);
  },
  /**
   * متدِ شیء «photoApi.importRefs»: درون‌ریزیِ refs.
   * ورودی: store: string، refs: string[].
   * خروجی: نتیجهٔ api.post<{ assets: Asset[]; e…().
   * اثر جانبی: فراخوانی POST {…}/assets/.
   */
  importRefs: (store: string, refs: string[]) =>
    api.post<{ assets: Asset[]; errors: string[] }>(`${base(store)}/assets/`, { refs }).then((r) => r.data),
  /**
   * متدِ شیء «photoApi.asset»: دارایی.
   * ورودی: store: string، id: number.
   * خروجی: نتیجهٔ api.get<{ asset: Asset }>(`${…().
   * اثر جانبی: فراخوانی GET {…}/assets/{…}/.
   */
  asset: (store: string, id: number) =>
    api.get<{ asset: Asset }>(`${base(store)}/assets/${id}/`).then((r) => r.data.asset),
  /**
   * متدِ شیء «photoApi.removeAsset»: حذفِ دارایی.
   * ورودی: store: string، id: number.
   * خروجی: نتیجهٔ api.delete().
   * اثر جانبی: فراخوانی DELETE {…}/assets/{…}/.
   */
  removeAsset: (store: string, id: number) => api.delete(`${base(store)}/assets/${id}/`),
  /**
   * متدِ شیء «photoApi.analyze»: تحلیل.
   * ورودی: store: string، id: number.
   * خروجی: نتیجهٔ api.post<{ asset: Asset }>(`$…().
   * اثر جانبی: فراخوانی POST {…}/assets/{…}/analyze/.
   */
  analyze: (store: string, id: number) =>
    api.post<{ asset: Asset }>(`${base(store)}/assets/${id}/analyze/`).then((r) => r.data.asset),
  /**
   * متدِ شیء «photoApi.plan»: برنامه.
   * ورودی: store: string، asset: number، recipe: string.
   * خروجی: نتیجهٔ api.post<Plan>(`${base(store)…().
   * اثر جانبی: فراخوانی POST {…}/plan/.
   */
  plan: (store: string, asset: number, recipe: string) =>
    api.post<Plan>(`${base(store)}/plan/`, { asset, recipe }).then((r) => r.data),
  /**
   * متدِ شیء «photoApi.apply»: اعمال.
   * ورودی: store: string، assets: number[]، recipe: string، operations: Operation[]، extra?:
   * OfflineChoice.
   * خروجی: نتیجهٔ api .post<{ batch: string; ed…().
   * اثر جانبی: فراخوانی POST {…}/edits/.
   */
  apply: (store: string, assets: number[], recipe: string, operations: Operation[], extra?: OfflineChoice) =>
    api
      .post<{ batch: string; edits: Edit[]; node: NodeStatus }>(`${base(store)}/edits/`, {
        assets,
        recipe,
        operations: operations.map((o) => ({ tool: o.tool, params: o.params, on: o.on !== false })),
        ...(extra ?? {}),
      })
      .then((r) => r.data),
  /** «پیشنهادی» برای چند عکس: کارها را سرور برای هر عکس از روی اندازه‌گیریِ خودش می‌چیند */
  applyRecipe: (store: string, assets: number[], recipe: string) =>
    api
      .post<{ batch: string; edits: Edit[]; node: NodeStatus }>(`${base(store)}/edits/`, { assets, recipe })
      .then((r) => r.data),
  /**
   * متدِ شیء «photoApi.edits»: edits.
   * ورودی: store: string، ids: number[].
   * خروجی: نتیجهٔ api .get<{ edits: Edit[]; nod…().
   * اثر جانبی: فراخوانی GET {…}/edits/.
   */
  edits: (store: string, ids: number[]) =>
    api
      .get<{ edits: Edit[]; node: NodeStatus }>(`${base(store)}/edits/`, { params: { ids: ids.join(",") } })
      .then((r) => r.data),
  /**
   * متدِ شیء «photoApi.action»: اقدام.
   * ورودی: store: string، id: number، action: string، body?: Record<string, unknown>.
   * خروجی: نتیجهٔ api.post<{ edit: Edit; new?: …().
   * اثر جانبی: فراخوانی POST {…}/edits/{…}/{…}/.
   */
  action: (store: string, id: number, action: string, body: Record<string, unknown> = {}) =>
    api.post<{ edit: Edit; new?: Edit }>(`${base(store)}/edits/${id}/${action}/`, body).then((r) => r.data),
  /**
   * متدِ شیء «photoApi.removeEdit»: حذفِ ویرایش.
   * ورودی: store: string، id: number.
   * خروجی: نتیجهٔ api.delete().
   * اثر جانبی: فراخوانی DELETE {…}/edits/{…}/.
   */
  removeEdit: (store: string, id: number) => api.delete(`${base(store)}/edits/${id}/`),
  /** پیش‌نمایشِ دقیقِ کارهای سرورِ سایت (متن، لوگو، برش، چرخش…) — کارهای کیت در info.skipped می‌آیند */
  preview: async (store: string, asset: number, operations: Operation[]) => {
    let r;
    try {
      r = await api.post<Blob>(
        `${base(store)}/preview/`,
        { asset, operations: operations.map((o) => ({ tool: o.tool, params: o.params, on: o.on !== false })) },
        { responseType: "blob" },
      );
    } catch (err) {
      // خطای ۴۰۰ هم به‌صورتِ blob می‌آید؛ جملهٔ فارسیِ سرور را بیرون بکشیم
      const data = (err as { response?: { data?: unknown } }).response?.data;
      if (data instanceof Blob) {
        try {
          const j = JSON.parse(await data.text());
          if (j?.error?.message) throw new Error(String(j.error.message));
        } catch (inner) {
          if (inner instanceof Error && inner.message && !(inner instanceof SyntaxError)) throw inner;
        }
      }
      throw err;
    }
    let info: PreviewInfo = { size: [0, 0], notes: [], skipped: [] };
    try {
      info = JSON.parse(decodeURIComponent(String(r.headers["x-preview-info"] ?? "{}")));
    } catch {
      /* هدر نبود */
    }
    return { blob: r.data, info };
  },
  /**
   * متدِ شیء «photoApi.zip»: zip.
   * ورودی: store: string، batch: string.
   * خروجی: نتیجهٔ api.get<Blob>(`${base(store)}…().
   * اثر جانبی: فراخوانی GET {…}/batches/{…}/zip/.
   */
  zip: (store: string, batch: string) =>
    api.get<Blob>(`${base(store)}/batches/${batch}/zip/`, { responseType: "blob" }).then((r) => r.data),
};

export type PreviewInfo = { size: [number, number]; notes: string[]; skipped: string[] };

// ───────────────────────────── ادیتورِ حرفه‌ای: پروژه، ماسک، پیش‌نمایشِ دقیق، پریست

/**
 * نوع داده «ProjectSummary».
 * فیلدها (6): id، asset، title، rev، updated_at، thumb.
 */
export type ProjectSummary = { id: number; asset: number; title: string; rev: number; updated_at: string; thumb: string | null };

/**
 * نوع «Project» = ProjectSummary & { data: Record<string, unknown>; masks: Record<string, string>;
 * /** لایه….
 */
export type Project = ProjectSummary & {
  data: Record<string, unknown>;
  masks: Record<string, string>;
  /** لایه‌های نقاشی: شناسه ⇒ نشانیِ PNG (نوبت ۵) */
  paints?: Record<string, string>;
  /** نقشهٔ مایع‌سازیِ پروژه (liquify.bin)؛ نبود/null = ندارد */
  liquify?: { rev: number; gw: number; gh: number; url: string } | null;
};

/**
 * نوع داده «ExactStart».
 * فیلدها (6): online، state، job?، ignored?، nodes?، size?.
 */
export type ExactStart = {
  online: boolean;
  state: "OFFLINE" | "NOOP" | "QUEUED" | "RUNNING" | "COMPLETED";
  job?: string;
  ignored?: string[];
  nodes?: string[];
  size?: [number, number];
};

/**
 * نوع داده «ExactStatus».
 * فیلدها (9): job، state، message?، progress?، node?، url?، size?، online?، error?.
 */
export type ExactStatus = {
  job: string;
  state: "QUEUED" | "RUNNING" | "COMPLETED" | "FAILED" | "CANCELLED";
  message?: string;
  progress?: number;
  node?: string;
  url?: string | null;
  size?: [number, number];
  online?: boolean;
  error?: string;
};

/**
 * نوع داده «SubjectResult».
 * فیلدها (8): state، method?، job?، url?، w?، h?، message?، error?.
 */
export type SubjectResult = {
  state: "READY" | "QUEUED" | "RUNNING" | "FAILED";
  method?: string;
  job?: string;
  url?: string;
  w?: number;
  h?: number;
  message?: string;
  error?: string;
};

/**
 * نوع داده «Preset».
 * فیلدها (6): id، name، kind، data، created_at، updated_at.
 */
export type Preset = { id: number; name: string; kind: string; data: Record<string, unknown>; created_at: string; updated_at: string };

/**
 * نوع داده «FontInfo».
 * فیلدها (5): key، title، family، weights، rtl.
 */
export type FontInfo = { key: string; title: string; family: string; weights: number[]; rtl: boolean };

// «پرکردنِ هوشمند» (FLUX inpaint) — backend/apps/photoedit/views.py GenFillView / GenFillStatusView؛ کلاینت: pro/genfill.ts
export type GenFillState = "QUEUED" | "RUNNING" | "COMPLETED" | "READY" | "FAILED" | "CANCELLED";
/** جای لایهٔ تصویری روی بوم (کسری از بوم): مرکز و پهنا — همان قراردادِ لایهٔ image */
export type GenFillLayer = { cx: number; cy: number; w: number };
/**
 * ترجمهٔ توضیحِ فارسی به انگلیسی (FLUX فارسی را خوب نمی‌فهمد): none = ترجمه لازم نبود (انگلیسی/خالی)، ok = ترجمه شد
 * (یا انگلیسیِ نوشتهٔ کاربر)، waiting = هیچ مترجمی در دسترس نیست و کار منتظر مانده، failed = ترجمه درنیامد.
 */
export type GenFillTranslation = {
  state: "none" | "ok" | "waiting" | "failed";
  /** auto (مترجم) | cache | user (نوشتهٔ کاربر) */
  source: string;
  fa: string;
  en: string;
  /** «لوکال (gemma3:12b)» … */
  label: string;
  message: string;
  attempts: number;
};
/** جوابِ پیش‌نمایشِ ترجمه (POST genfill/translate/) */
export type GenFillPreview = {
  state: "none" | "ok" | "pending" | "unavailable" | "failed";
  needed: boolean;
  fa: string;
  en?: string;
  label?: string;
  source?: string;
  cached?: boolean;
  message?: string;
};

/**
 * نوع داده «GenFillStart».
 * فیلدها (7): job، state، online، message، engine?، notes?، translation?.
 */
export type GenFillStart = {
  job: string;
  state: GenFillState;
  online: boolean;
  message: string;
  engine?: string;
  notes?: string[];
  translation?: GenFillTranslation;
};

/**
 * نوع داده «GenFillStatus».
 * فیلدها (12): job، state، message، progress، node، online، error?، asset?، layer?، size?، seconds?،
 * translation?.
 */
export type GenFillStatus = {
  job: string;
  state: GenFillState;
  message: string;
  progress: number;
  node: string | null;
  online: boolean;
  error?: string;
  asset?: Asset;
  layer?: GenFillLayer;
  size?: [number, number];
  seconds?: number | null;
  translation?: GenFillTranslation;
};
/** وضعیتِ READY: عکسِ کتابخانه (RGBA، آلفا = ماسکِ نرم) + جایی که باید به‌صورتِ لایهٔ تصویری رویِ بوم بنشیند */
export type GenFillResult = GenFillStatus & { state: "READY"; asset: Asset; layer: GenFillLayer };

type PresetBody = { preset?: Preset } & Partial<Preset>;

/**
 * ثابت «proApi»: API حرفه‌ای.
 * کلیدها: projects، createProject، project، saveProject، removeProject، putMask، importPsd،
 * multiSheet، multiMerge، multiAction و 20 مورد دیگر.
 */
export const proApi = {
  /**
   * متدِ شیء «proApi.projects»: projects.
   * ورودی: store: string، asset: number.
   * خروجی: نتیجهٔ api.get<{ projects: ProjectSu…().
   * اثر جانبی: فراخوانی GET {…}/projects/.
   */
  projects: (store: string, asset: number) =>
    api.get<{ projects: ProjectSummary[] }>(`${base(store)}/projects/`, { params: { asset } }).then((r) => r.data.projects),
  /**
   * متدِ شیء «proApi.createProject»: ساختنِ پروژه.
   * ورودی: store: string، asset: number، data?: Record<string, unknown>، title?: string.
   * خروجی: نتیجهٔ api.post<{ project: Project }…().
   * اثر جانبی: فراخوانی POST {…}/projects/.
   */
  createProject: (store: string, asset: number, data?: Record<string, unknown>, title?: string) =>
    api.post<{ project: Project }>(`${base(store)}/projects/`, { asset, data, title }).then((r) => r.data.project),
  /**
   * متدِ شیء «proApi.project»: پروژه.
   * ورودی: store: string، id: number.
   * خروجی: نتیجهٔ api.get<{ project: Project }>…().
   * اثر جانبی: فراخوانی GET {…}/projects/{…}/.
   */
  project: (store: string, id: number) => api.get<{ project: Project }>(`${base(store)}/projects/${id}/`).then((r) => r.data.project),
  /**
   * متدِ شیء «proApi.saveProject»: ذخیرهٔ پروژه.
   * ورودی: store: string، id: number، data: Record<string, unknown>، rev?: number، title?: string.
   * خروجی: نتیجهٔ api.put<{ project: Project }>…().
   * اثر جانبی: فراخوانی PUT {…}/projects/{…}/.
   */
  saveProject: (store: string, id: number, data: Record<string, unknown>, rev?: number, title?: string) =>
    api.put<{ project: Project }>(`${base(store)}/projects/${id}/`, { data, rev, title }).then((r) => r.data.project),
  /**
   * متدِ شیء «proApi.removeProject»: حذفِ پروژه.
   * ورودی: store: string، id: number.
   * خروجی: نتیجهٔ api.delete().
   * اثر جانبی: فراخوانی DELETE {…}/projects/{…}/.
   */
  removeProject: (store: string, id: number) => api.delete(`${base(store)}/projects/${id}/`),
  /**
   * متدِ شیء «proApi.putMask»: put ماسک.
   * ورودی: store: string، pid: number، mid: string، blob: Blob.
   * خروجی: نتیجهٔ api .put<{ id: string; url: s…().
   * اثر جانبی: فراخوانی PUT {…}/projects/{…}/masks/{…}/.
   */
  putMask: (store: string, pid: number, mid: string, blob: Blob) =>
    api
      .put<{ id: string; url: string; w: number; h: number }>(`${base(store)}/projects/${pid}/masks/${mid}/`, blob, {
        headers: { "Content-Type": "image/png" },
      })
      .then((r) => r.data),
  /** «بازکردنِ PSD» (دورِ ۸): فایلِ لایه‌دار ⇒ عکسِ تازه + پروژه با لایه‌ها */
  importPsd: (store: string, file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    return api.post<{ asset: Asset; project: number | null; layers: number; notes: string[] }>(`${base(store)}/psd/import/`, fd, { headers: { "Content-Type": "multipart/form-data" } }).then((r) => r.data);
  },
  /** کارهای چندعکسی (دورِ ۸): شیتِ تماس، HDR، پانوراما، اکشن روی یک عکس ⇒ عکسِ تازه؛ پردازشگر ⇒ zip */
  multiSheet: (store: string, body: { assets: number[]; cols: number; cell: number; labels: boolean; bg: string }) =>
    api.post<{ asset: Asset }>(`${base(store)}/multi/contact-sheet/`, body).then((r) => r.data.asset),
  /**
   * متدِ شیء «proApi.multiMerge»: ادغامِ چندگانه.
   * ورودی: store: string، assets: number[]، kind: "hdr" | "panorama".
   * خروجی: نتیجهٔ api.post<{ asset: Asset }>(`$…().
   * اثر جانبی: فراخوانی POST {…}/multi/merge/.
   */
  multiMerge: (store: string, assets: number[], kind: "hdr" | "panorama") =>
    api.post<{ asset: Asset }>(`${base(store)}/multi/merge/`, { assets, kind }, { timeout: 120000 }).then((r) => r.data.asset),
  /**
   * متدِ شیء «proApi.multiAction»: اقدامِ چندگانه.
   * ورودی: store: string، preset: number، asset: number.
   * خروجی: نتیجهٔ api.post<{ asset: Asset }>(`$…().
   * اثر جانبی: فراخوانی POST {…}/multi/action/.
   */
  multiAction: (store: string, preset: number, asset: number) =>
    api.post<{ asset: Asset }>(`${base(store)}/multi/action/`, { preset, asset }, { timeout: 120000 }).then((r) => r.data.asset),
  /**
   * متدِ شیء «proApi.multiProcessor»: processor چندگانه.
   * ورودی: store: string، body: { assets: number[]; sizes: { w: n….
   * خروجی: Promise ⇐ Promise<{ blob: Blob; count: number }>.
   * اثر جانبی: فراخوانی POST {…}/multi/processor/؛ خطا پرتاب می‌کند (throw).
   */
  multiProcessor: async (store: string, body: { assets: number[]; sizes: { w: number; h: number }[]; fmt: string; quality: number; fit: string; no_upscale: boolean }): Promise<{ blob: Blob; count: number }> => {
    try {
      const r = await api.post<Blob>(`${base(store)}/multi/processor/`, body, { responseType: "blob", timeout: 120000 });
      return { blob: r.data, count: Number(r.headers["x-file-count"] ?? 0) };
    } catch (e) {
      const data = (e as { response?: { data?: Blob } }).response?.data;
      if (data instanceof Blob) {
        try {
          const j = JSON.parse(await data.text()) as { error?: { message?: string } };
          if (j.error?.message) throw new Error(j.error.message);
        } catch (e2) {
          if (e2 instanceof Error && !(e2 instanceof SyntaxError)) throw e2;
        }
      }
      throw e;
    }
  },
  /** انتخابِ آسمان / ناحیهٔ تمرکز ⇒ ماسکِ PNG (سفید = انتخاب‌شده) */
  selectAuto: async (store: string, asset: number, kind: "sky" | "focus"): Promise<Blob> => {
    try {
      const r = await api.post<Blob>(`${base(store)}/select/auto/`, { asset, kind }, { responseType: "blob" });
      return r.data;
    } catch (e) {
      const data = (e as { response?: { data?: Blob } }).response?.data;
      if (data instanceof Blob) {
        try {
          const j = JSON.parse(await data.text()) as { error?: { message?: string } };
          if (j.error?.message) throw new Error(j.error.message);
        } catch (e2) {
          if (e2 instanceof Error && !(e2 instanceof SyntaxError)) throw e2;
        }
      }
      throw e;
    }
  },
  /**
   * متدِ شیء «proApi.lutApply»: اعمالِ LUT.
   * ورودی: store: string، asset: number، file: File، strength: number.
   * خروجی: نتیجهٔ api.post<{ asset: Asset }>(`$…().
   * اثر جانبی: فراخوانی POST {…}/color/lut/.
   */
  lutApply: (store: string, asset: number, file: File, strength: number) => {
    const fd = new FormData();
    fd.append("asset", String(asset));
    fd.append("lut", file);
    fd.append("strength", String(strength));
    return api.post<{ asset: Asset }>(`${base(store)}/color/lut/`, fd, { headers: { "Content-Type": "multipart/form-data" }, timeout: 120000 }).then((r) => r.data.asset);
  },
  /**
   * متدِ شیء «proApi.matchColor»: تطبیقِ رنگ.
   * ورودی: store: string، asset: number، reference: number، strength: number، keepLuma: number.
   * خروجی: نتیجهٔ api.post<{ asset: Asset }>(`$…().
   * اثر جانبی: فراخوانی POST {…}/color/match/.
   */
  matchColor: (store: string, asset: number, reference: number, strength: number, keepLuma: number) =>
    api.post<{ asset: Asset }>(`${base(store)}/color/match/`, { asset, reference, strength, keep_luma: keepLuma }, { timeout: 120000 }).then((r) => r.data.asset),
  /** خروجی با قالبِ دیگر (psd|tiff|pdf|gif|bmp|png|jpeg|webp) از آخرین ذخیرهٔ پروژه؛ نوبت ۶ */
  exportProject: async (store: string, pid: number, fmt: string, quality = 92, mode = "rgb"): Promise<{ blob: Blob; name: string; notes: string }> => {
    try {
      const r = await api.get<Blob>(`${base(store)}/projects/${pid}/export/`, { params: { fmt, quality, ...(mode !== "rgb" ? { mode } : {}) }, responseType: "blob" });
      const cd = String(r.headers["content-disposition"] ?? "");
      const m = /filename\*=UTF-8''([^;]+)/.exec(cd);
      let notes = "";
      try {
        notes = decodeURIComponent(String(r.headers["x-export-notes"] ?? ""));
      } catch {
        notes = "";
      }
      return { blob: r.data, name: m ? decodeURIComponent(m[1]) : `photo.${fmt}`, notes };
    } catch (e) {
      const data = (e as { response?: { data?: Blob } }).response?.data;
      if (data instanceof Blob) {
        try {
          const j = JSON.parse(await data.text()) as { error?: { message?: string } };
          if (j.error?.message) throw new Error(j.error.message);
        } catch (e2) {
          if (e2 instanceof Error && !(e2 instanceof SyntaxError)) throw e2;
        }
      }
      throw e;
    }
  },
  /**
   * متدِ شیء «proApi.putPaint»: put نقاشی.
   * ورودی: store: string، pid: number، paintId: string، blob: Blob.
   * خروجی: نتیجهٔ api .put<{ id: string; url: s…().
   * اثر جانبی: فراخوانی PUT {…}/projects/{…}/paints/{…}/.
   */
  putPaint: (store: string, pid: number, paintId: string, blob: Blob) =>
    api
      .put<{ id: string; url: string; w: number; h: number }>(`${base(store)}/projects/${pid}/paints/${paintId}/`, blob, {
        headers: { "Content-Type": "image/png" },
      })
      .then((r) => r.data),
  /** نقشهٔ مایع‌سازی (LQF1، بدنهٔ خام octet-stream، ≤ ۲ مگابایت) */
  putLiquify: (store: string, pid: number, bytes: Uint8Array) =>
    api
      .put<{ rev: number; gw: number; gh: number }>(`${base(store)}/projects/${pid}/liquify/`, new Blob([bytes], { type: "application/octet-stream" }), {
        headers: { "Content-Type": "application/octet-stream" },
      })
      .then((r) => r.data),
  /**
   * متدِ شیء «proApi.getLiquify»: دریافتِ liquify.
   * ورودی: store: string، pid: number.
   * خروجی: نتیجهٔ api.get<ArrayBuffer>(`${base(…().
   * اثر جانبی: فراخوانی GET {…}/projects/{…}/liquify/.
   */
  getLiquify: (store: string, pid: number) =>
    api.get<ArrayBuffer>(`${base(store)}/projects/${pid}/liquify/`, { responseType: "arraybuffer" }).then((r) => r.data),
  /**
   * متدِ شیء «proApi.deleteLiquify»: حذفِ liquify.
   * ورودی: store: string، pid: number.
   * خروجی: نتیجهٔ api.delete(`${base(store)}/pr…().
   * اثر جانبی: فراخوانی DELETE {…}/projects/{…}/liquify/.
   */
  deleteLiquify: (store: string, pid: number) => api.delete(`${base(store)}/projects/${pid}/liquify/`).catch(() => undefined),
  /**
   * متدِ شیء «proApi.exact»: دقیق.
   * ورودی: store: string، asset: number، operations: { tool: string; params: Params }[]، side = 1280.
   * خروجی: نتیجهٔ api.post<ExactStart>(`${base(…().
   * اثر جانبی: فراخوانی POST {…}/exact/.
   */
  exact: (store: string, asset: number, operations: { tool: string; params: Params }[], side = 1280) =>
    api.post<ExactStart>(`${base(store)}/exact/`, { asset, operations, side }).then((r) => r.data),
  /**
   * متدِ شیء «proApi.exactStatus»: وضعیتِ دقیق.
   * ورودی: store: string، job: string.
   * خروجی: نتیجهٔ api.get<ExactStatus>(`${base(…().
   * اثر جانبی: فراخوانی GET {…}/exact/{…}/.
   */
  exactStatus: (store: string, job: string) => api.get<ExactStatus>(`${base(store)}/exact/${job}/`).then((r) => r.data),
  /**
   * متدِ شیء «proApi.exactCancel»: لغوی دقیق.
   * ورودی: store: string، job: string.
   * خروجی: نتیجهٔ api.delete(`${base(store)}/ex…().
   * اثر جانبی: فراخوانی DELETE {…}/exact/{…}/.
   */
  exactCancel: (store: string, job: string) => api.delete(`${base(store)}/exact/${job}/`).catch(() => undefined),
  /**
   * متدِ شیء «proApi.subject»: سوژه.
   * ورودی: store: string، asset: number، rect?: [number, number, number, number].
   * خروجی: نتیجهٔ api.post<SubjectResult>(`${ba…().
   * اثر جانبی: فراخوانی POST {…}/subject/.
   */
  subject: (store: string, asset: number, rect?: [number, number, number, number]) =>
    api.post<SubjectResult>(`${base(store)}/subject/`, { asset, rect }).then((r) => r.data),
  /**
   * متدِ شیء «proApi.subjectStatus»: وضعیتِ سوژه.
   * ورودی: store: string، job: string.
   * خروجی: نتیجهٔ api.get<SubjectResult>(`${bas…().
   * اثر جانبی: فراخوانی GET {…}/subject/{…}/.
   */
  subjectStatus: (store: string, job: string) => api.get<SubjectResult>(`${base(store)}/subject/${job}/`).then((r) => r.data),
  /**
   * متدِ شیء «proApi.fonts»: fonts.
   * ورودی: store: string.
   * خروجی: نتیجهٔ api.get<{ fonts: FontInfo[] }…().
   * اثر جانبی: فراخوانی GET {…}/fonts/.
   */
  fonts: (store: string) => api.get<{ fonts: FontInfo[] }>(`${base(store)}/fonts/`).then((r) => r.data.fonts),
  /**
   * متدِ شیء «proApi.presets»: پیش‌تنظیم.
   * ورودی: store: string.
   * خروجی: نتیجهٔ api.get<{ presets: Preset[] }…().
   * اثر جانبی: فراخوانی GET {…}/presets/.
   */
  presets: (store: string) => api.get<{ presets: Preset[] }>(`${base(store)}/presets/`).then((r) => r.data.presets),
  /**
   * متدِ شیء «proApi.createPreset»: ساختنِ پیش‌تنظیم.
   * ورودی: store: string، name: string، data: Record<string, unknown>، kind = "develop".
   * خروجی: نتیجهٔ api.post<PresetBody>(`${base(…().
   * اثر جانبی: فراخوانی POST {…}/presets/.
   */
  createPreset: (store: string, name: string, data: Record<string, unknown>, kind = "develop") =>
    api.post<PresetBody>(`${base(store)}/presets/`, { name, kind, data }).then((r) => (r.data.preset ?? r.data) as Preset),
  /**
   * متدِ شیء «proApi.patchPreset»: پیش‌تنظیمِ اصلاح.
   * ورودی: store: string، id: number، body: { name?: string; data?: Record<st….
   * خروجی: نتیجهٔ api.patch<PresetBody>(`${base…().
   * اثر جانبی: فراخوانی PATCH {…}/presets/{…}/.
   */
  patchPreset: (store: string, id: number, body: { name?: string; data?: Record<string, unknown> }) =>
    api.patch<PresetBody>(`${base(store)}/presets/${id}/`, body).then((r) => (r.data.preset ?? r.data) as Preset),
  /**
   * متدِ شیء «proApi.removePreset»: حذفِ پیش‌تنظیم.
   * ورودی: store: string، id: number.
   * خروجی: نتیجهٔ api.delete().
   * اثر جانبی: فراخوانی DELETE {…}/presets/{…}/.
   */
  removePreset: (store: string, id: number) => api.delete(`${base(store)}/presets/${id}/`),
  /**
   * متدِ شیء «proApi.applyPreset»: اعمالِ پیش‌تنظیم.
   * ورودی: store: string، id: number، assets: number[].
   * خروجی: نتیجهٔ api .post<{ batch: string; ed…().
   * اثر جانبی: فراخوانی POST {…}/presets/{…}/apply/.
   */
  applyPreset: (store: string, id: number, assets: number[]) =>
    api
      .post<{ batch: string; edits: Edit[]; node: NodeStatus }>(`${base(store)}/presets/${id}/apply/`, { assets })
      .then((r) => r.data),
};

/**
 * ثابت «ACTIVE_STATES»: وضعیتِ فعال — آرایه با 3 عنصر.
 */
export const ACTIVE_STATES = ["QUEUED", "NODE", "SERVER"];

/**
 * تابع «stateTone»: لحنِ وضعیت.
 * ورودی: state: Edit["state"].
 * خروجی: "ok" | "warn" | "bad" | "info" | "neutral".
 */
export function stateTone(state: Edit["state"]): "ok" | "warn" | "bad" | "info" | "neutral" {
  return (
    { READY: "ok", FAILED: "bad", CANCELLED: "neutral", NODE: "warn", SERVER: "info", QUEUED: "info" } as const
  )[state];
}
