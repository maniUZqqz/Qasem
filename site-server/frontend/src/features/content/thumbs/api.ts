/**
 * کلاینتِ API ِ تامنیل‌ساز (بک‌اند apps/thumbs).
 * نمادهای اصلی: type FormatInfo، type StyleInfo، type Content، type Spec، type Layer، type
 * LibraryAsset، type ProductRow، type AiAvailability، ….
 * وابسته به: api/client.ts.
 * استفاده می‌شود در: features/content/thumbs/IdeasPanel.tsx،
 * features/content/thumbs/ImagePicker.tsx، features/content/thumbs/ReferenceBoard.tsx،
 * features/content/thumbs/ThumbnailMakerPage.tsx و 3 فایل دیگر.
 */

import { api } from "../../../api/client";

/** «تامنیل‌ساز» — همان شکلِ backend/apps/thumbs (views.py، render.py). */

export type FormatInfo = {
  key: string;
  title: string;
  platform: string;
  width: number;
  height: number;
  aspect: string;
  orient: "wide" | "square" | "portrait" | "tall";
  note: string;
  max_kb: number;
  margin: [number, number, number, number];
  avoid: { rect: [number, number, number, number]; note: string }[];
};

/**
 * نوع داده «StyleInfo».
 * فیلدها (13): key، title، short، pattern، mood، mood_fa، font، family، subject، fields، formats،
 * needs_second و 1 مورد دیگر.
 */
export type StyleInfo = {
  key: string;
  title: string;
  short: string;
  pattern: string;
  mood: string;
  mood_fa: string;
  font: string;
  family: string;
  subject: "none" | "optional" | "recommended";
  fields: { key: string; label: string }[];
  formats: string[];
  needs_second: boolean;
  tips: string[];
};

/**
 * نوع داده «Content».
 * فیلدها (10): title، subtitle، kicker، number، badge، tagline، credits، cta، label_a، label_b.
 */
export type Content = {
  title: string;
  subtitle: string;
  kicker: string;
  number: string;
  badge: string;
  tagline: string;
  credits: string;
  cta: string;
  label_a: string;
  label_b: string;
};

/**
 * نوع داده «Spec».
 * فیلدها (13): format، style، content، colors، font، background، subject، subject2، extra_assets،
 * logo، accents، seed و 1 مورد دیگر.
 */
export type Spec = {
  format: string;
  style: string;
  content: Content;
  colors: { mood: string; primary: string; secondary: string; accent: string; use_brand: boolean; variation: number };
  font: string;
  background: { kind: "auto" | "gradient" | "texture" | "photo" | "ai"; asset: number | null; texture: string; darken: number; blur: number; job: string; look?: string };
  subject: { asset: number | null; mode: "auto" | "cutout" | "photo"; side: "auto" | "left" | "right" | "center"; scale: number; outline: boolean };
  subject2: { asset: number | null };
  extra_assets: number[];
  logo: { show: boolean; position: string };
  accents: { arrow: boolean };
  seed: number;
  guides: boolean;
};

/**
 * نوع داده «Layer».
 * فیلدها (5): name، kind، bbox، blend، opacity.
 */
export type Layer = { name: string; kind: string; bbox: number[]; blend: string; opacity: number };

/**
 * نوع داده «LibraryAsset».
 * فیلدها (9): id، title، thumb، url، width، height، has_alpha، source_kind، product.
 */
export type LibraryAsset = {
  id: number;
  title: string;
  thumb: string | null;
  url: string | null;
  width: number;
  height: number;
  has_alpha: boolean;
  source_kind: string;
  product: number | null;
};

/**
 * نوع داده «ProductRow».
 * فیلدها (5): id، name، image_ref، has_price، price_text.
 */
export type ProductRow = { id: number; name: string; image_ref: string; has_price: boolean; price_text: string };

/**
 * نوع داده «AiAvailability».
 * فیلدها (5): possible، online، model، message، selftest?.
 */
export type AiAvailability = {
  possible: boolean; online: boolean; model: string; message: string;
  selftest?: { state: "none" | "waiting" | "running" | "ok" | "failed"; message: string };
};

/**
 * نوع داده «ThumbItem».
 * فیلدها (26): id، title، format، format_title، style، style_title، batch، variant، variant_note،
 * state، state_fa، message و 14 مورد دیگر.
 */
export type ThumbItem = {
  id: number;
  title: string;
  format: string;
  format_title: string;
  style: string;
  style_title: string;
  batch: string;
  variant: string;
  variant_note: string;
  state: "READY" | "WAITING_BG" | "FAILED";
  state_fa: string;
  message: string;
  width: number;
  height: number;
  size_kb: number;
  created_at: string;
  asset: number | null;
  urls: { png?: string; jpg?: string; thumb?: string };
  warnings: string[];
  bg_job: string;
  waiting_bg: boolean;
  spec?: Spec;
  layers?: Layer[];
  texts?: { name: string; bbox: number[]; px: number; lines: number; text: string }[];
  palette?: Record<string, string | boolean>;
  ai?: { prompt?: string; engine?: string; note?: string; error?: string };
};

/**
 * نوع داده «Overview».
 * فیلدها (12): formats، default_format، styles، fonts، moods، themes، brand، ai_background،
 * bg_presets، products، limits، items.
 */
export type Overview = {
  formats: FormatInfo[];
  default_format: string;
  styles: StyleInfo[];
  fonts: { key: string; title: string }[];
  moods: { key: string; title: string }[];
  /** ۲۴ تمِ رنگیِ «سبک تصویر»؛ ``key`` همان مقدارِ ``colors.mood`` است («theme:…») */
  themes: { key: string; title: string; palette: string[]; mood: string }[];
  brand: { colors: string[]; heading_font: string; has_logo: boolean; store_name: string };
  ai_background: AiAvailability;
  bg_presets: { key: string; title: string }[];
  products: ProductRow[];
  limits: { max_variants: number; text: Record<string, number> };
  items: ThumbItem[];
};

/**
 * نوع داده «Idea».
 * فیلدها (23): id، title، subtitle، kicker، number، badge، tagline، credits، cta، label_a، label_b،
 * style و 11 مورد دیگر.
 */
export type Idea = {
  id: string;
  title: string;
  subtitle: string;
  kicker: string;
  number: string;
  badge: string;
  tagline: string;
  credits: string;
  cta: string;
  label_a: string;
  label_b: string;
  style: string;
  style_title: string;
  format: string;
  formula: string;
  formula_label: string;
  source: "ai" | "rules";
  concept: string;
  bg_prompt_en: string;
  mood: string;
  needs_second: boolean;
  spec_patch: {
    format: string; style: string; content: Partial<Content>;
    colors: { mood: string; primary?: string; secondary?: string; accent?: string; use_brand?: boolean };
    subject?: { side?: "auto" | "left" | "right" | "center"; asset?: number };
  };
  /** فقط وقتی ایده از روی یک مرجع ساخته شده */
  reference?: { id: string; title: string; source: string; source_label: string; mood_fa: string; image: string };
};

/**
 * نوع داده «IdeasResult».
 * فیلدها (9): queued?، id?، topic، format، via، ai، message، ideas، reference?.
 */
export type IdeasResult = {
  /** عکسِ کالا (ردیفِ کتابخانه) وقتی ایده برای یک کالاست */
  subject?: LibraryAsset;
  queued?: { uid: string; feature?: string; label?: string; message?: string; state?: string };
  id?: number;
  topic: string;
  format: string;
  via: "ai" | "rules" | "mixed";
  ai: { tried: boolean; ok: boolean; label: string; reason: string };
  message: string;
  ideas: Idea[];
  reference?: { id: string; title: string; mood_fa: string; palette_mode: "brand" | "reference" };
};

/**
 * نوع داده «Archetype».
 * فیلدها (13): key، origin، origin_label، title، style، pattern، why، dos، donts، text_rule،
 * palette، formats و 1 مورد دیگر.
 */
export type Archetype = {
  key: string;
  origin: string;
  origin_label: string;
  title: string;
  style: string;
  pattern: string;
  why: string;
  dos: string[];
  donts: string[];
  text_rule: string;
  palette: string;
  formats: string[];
  sample: string;
};

/**
 * نوع داده «Preview».
 * فیلدها (7): image، width، height، layers، warnings، palette، spec.
 */
export type Preview = {
  image: string;
  width: number;
  height: number;
  layers: Layer[];
  warnings: string[];
  palette: Record<string, string | boolean>;
  spec: Spec;
};

/**
 * نوع داده «BgJob».
 * فیلدها (8): job، state، message، progress?، error?، asset?، engine?، online?.
 */
export type BgJob = {
  job: string;
  state: "QUEUED" | "RUNNING" | "READY" | "FAILED" | "CANCELLED" | "COMPLETED";
  message: string;
  progress?: number;
  error?: string;
  asset?: LibraryAsset;
  engine?: string;
  online?: boolean;
};

/**
 * نوع داده «CutoutNodeModel».
 * فیلدها (6): id، title، hint، state، state_fa، installed_on.
 */
export type CutoutNodeModel = { id: string; title: string; hint: string; state: string; state_fa: string; installed_on: string[] };

/**
 * نوع داده «RefPaletteColor».
 * فیلدها (4): hex، share، name، name_en.
 */
export type RefPaletteColor = { hex: string; share: number; name: string; name_en: string };

/**
 * نوع داده «RefAnalysis».
 * فیلدها (13): size، aspect، format_hint، palette، roles، mood، mood_fa، brightness، saturation،
 * contrast، layout، styles و 1 مورد دیگر.
 */
export type RefAnalysis = {
  size: [number, number];
  aspect: number;
  format_hint: string;
  palette: RefPaletteColor[];
  roles: { primary: string; secondary: string; accent: string };
  mood: string;
  mood_fa: string;
  brightness: number;
  saturation: number;
  contrast: number;
  layout: { subject_side: "left" | "right" | "center"; text_zone: string; focus: [number, number]; concentration: number; busy: number; calm: number };
  styles: { key: string; title: string; score: number; why: string }[];
  summary: string;
};

/**
 * نوع داده «RefRow».
 * فیلدها (10): id، source، source_label، title، image، page_url?، author?، license?، license_url?،
 * analysis.
 */
export type RefRow = {
  id: string;
  source: "upload" | "url" | "pinterest" | "commons";
  source_label: string;
  title: string;
  image: string;
  page_url?: string;
  author?: string;
  license?: string;
  license_url?: string;
  analysis: RefAnalysis;
};

/**
 * نوع داده «CommonsPoster».
 * فیلدها (9): id، title، thumb_url، page_url، author، license، license_url، width، height.
 */
export type CommonsPoster = { id: number; title: string; thumb_url: string; page_url: string; author: string; license: string; license_url: string; width: number; height: number };

/**
 * تابع «P»: p.
 * ورودی: id: string.
 * خروجی: string.
 */
const P = (id: string) => `/stores/${id}/thumbnails`;

/**
 * ثابت «thumbsApi»: API thumbs.
 * کلیدها: overview، moodboard، ideas، references، refSearch، refAddUrl، refAddCommons، refUpload،
 * refRemove، preview و 19 مورد دیگر.
 */
export const thumbsApi = {
  /**
   * متدِ شیء «thumbsApi.overview»: نمای کلی.
   * ورودی: id: string.
   * خروجی: Promise ⇐ مقدارِ (await api.get<Overview>(`${P….
   * اثر جانبی: فراخوانی GET {…}/.
   */
  overview: async (id: string) => (await api.get<Overview>(`${P(id)}/`)).data,
  /**
   * متدِ شیء «thumbsApi.moodboard»: moodboard.
   * ورودی: id: string.
   * خروجی: Promise ⇐ مقدارِ (await api.get<{ archetypes: ….
   * اثر جانبی: فراخوانی GET {…}/moodboard/.
   */
  moodboard: async (id: string) => (await api.get<{ archetypes: Archetype[]; note: string }>(`${P(id)}/moodboard/`)).data,
  /**
   * متدِ شیء «thumbsApi.ideas»: ایده.
   * ورودی: id: string، body: Record<string, unknown>.
   * خروجی: Promise ⇐ مقدارِ (await api.post<IdeasResult>(….
   * اثر جانبی: فراخوانی POST {…}/ideas/.
   */
  ideas: async (id: string, body: Record<string, unknown>) => (await api.post<IdeasResult>(`${P(id)}/ideas/`, body)).data,
  /**
   * متدِ شیء «thumbsApi.references»: references.
   * ورودی: id: string.
   * خروجی: Promise ⇐ مقدارِ (await api.get<{ references: ….
   * اثر جانبی: فراخوانی GET {…}/references/.
   */
  references: async (id: string) => (await api.get<{ references: RefRow[]; max: number; pinterest_note: string }>(`${P(id)}/references/`)).data,
  /**
   * متدِ شیء «thumbsApi.refSearch»: جست‌وجوی ارجاع.
   * ورودی: id: string، q: string.
   * خروجی: Promise ⇐ مقدارِ (await api.post<{ results: Co….
   * اثر جانبی: فراخوانی POST {…}/references/search/.
   */
  refSearch: async (id: string, q: string) => (await api.post<{ results: CommonsPoster[]; note: string }>(`${P(id)}/references/search/`, { q })).data,
  /**
   * متدِ شیء «thumbsApi.refAddUrl»: نشانیِ افزودنِ ارجاع.
   * ورودی: id: string، url: string.
   * خروجی: Promise ⇐ مقدارِ (await api.post<RefRow>(`${P(….
   * اثر جانبی: فراخوانی POST {…}/references/.
   */
  refAddUrl: async (id: string, url: string) => (await api.post<RefRow>(`${P(id)}/references/`, { url })).data,
  /**
   * متدِ شیء «thumbsApi.refAddCommons»: commons افزودنِ ارجاع.
   * ورودی: id: string، poster: CommonsPoster.
   * خروجی: Promise ⇐ مقدارِ (await api.post<RefRow>(`${P(….
   * اثر جانبی: فراخوانی POST {…}/references/.
   */
  refAddCommons: async (id: string, poster: CommonsPoster) => (await api.post<RefRow>(`${P(id)}/references/`, { commons: poster })).data,
  /**
   * متدِ شیء «thumbsApi.refUpload»: آپلودِ ارجاع.
   * ورودی: id: string، file: File، title?: string.
   * خروجی: Promise ⇐ مقدارِ (await api.post<RefRow>(`${P(….
   * اثر جانبی: فراخوانی POST {…}/references/.
   */
  refUpload: async (id: string, file: File, title?: string) => {
    const fd = new FormData();
    fd.append("file", file);
    if (title) fd.append("title", title);
    return (await api.post<RefRow>(`${P(id)}/references/`, fd)).data;
  },
  /**
   * متدِ شیء «thumbsApi.refRemove»: حذفِ ارجاع.
   * ورودی: id: string، rid: string.
   * خروجی: Promise ⇐ نتیجهٔ api.delete().
   * اثر جانبی: فراخوانی DELETE {…}/references/{…}/.
   */
  refRemove: async (id: string, rid: string) => api.delete(`${P(id)}/references/${rid}/`),
  /**
   * متدِ شیء «thumbsApi.preview»: پیش‌نمایش.
   * ورودی: id: string، spec: Spec، signal?: AbortSignal.
   * خروجی: Promise ⇐ مقدارِ (await api.post<Preview>(`${P….
   * اثر جانبی: فراخوانی POST {…}/preview/.
   */
  preview: async (id: string, spec: Spec, signal?: AbortSignal) => (await api.post<Preview>(`${P(id)}/preview/`, { spec }, { signal })).data,
  /**
   * متدِ شیء «thumbsApi.render»: رندر.
   * ورودی: id: string، body: { spec: Spec; variants: number; t….
   * خروجی: Promise ⇐ مقدارِ (await api.post<{ items: Thum….
   * اثر جانبی: فراخوانی POST {…}/render/.
   */
  render: async (id: string, body: { spec: Spec; variants: number; title?: string; ai?: { preset?: string; text?: string; prompt_en?: string } }) =>
    (await api.post<{ items: ThumbItem[]; batch: string }>(`${P(id)}/render/`, body)).data,
  /**
   * متدِ شیء «thumbsApi.items»: آیتم.
   * ورودی: id: string، before?: number.
   * خروجی: Promise ⇐ مقدارِ (await api.get<{ items: Thumb….
   * اثر جانبی: فراخوانی GET {…}/items/.
   */
  items: async (id: string, before?: number) =>
    (await api.get<{ items: ThumbItem[]; has_more: boolean }>(`${P(id)}/items/`, { params: before ? { before } : {} })).data,
  /**
   * متدِ شیء «thumbsApi.item»: آیتم.
   * ورودی: id: string، item: number.
   * خروجی: Promise ⇐ مقدارِ (await api.get<ThumbItem>(`${….
   * اثر جانبی: فراخوانی GET {…}/items/{…}/.
   */
  item: async (id: string, item: number) => (await api.get<ThumbItem>(`${P(id)}/items/${item}/`)).data,
  /**
   * متدِ شیء «thumbsApi.patch»: اصلاح.
   * ورودی: id: string، item: number، body: { title?: string; spec?: Partial<….
   * خروجی: Promise ⇐ مقدارِ (await api.patch<ThumbItem>(`….
   * اثر جانبی: فراخوانی PATCH {…}/items/{…}/.
   */
  patch: async (id: string, item: number, body: { title?: string; spec?: Partial<Spec> }) => (await api.patch<ThumbItem>(`${P(id)}/items/${item}/`, body)).data,
  /**
   * متدِ شیء «thumbsApi.series»: سریِ هم‌شکل از یک کاور.
   * ورودی: id: string، item: number، body: { titles؛ start؛ label }.
   * خروجی: Promise ⇐ { items، batch }.
   * اثر جانبی: فراخوانی POST {…}/items/{…}/series/.
   */
  series: async (id: string, item: number, body: { titles: string[]; start: number; label: string }) =>
    (await api.post<{ items: ThumbItem[]; batch: string }>(`${P(id)}/items/${item}/series/`, body)).data,
  /**
   * متدِ شیء «thumbsApi.remove»: حذف.
   * ورودی: id: string، item: number.
   * خروجی: Promise ⇐ نتیجهٔ api.delete().
   * اثر جانبی: فراخوانی DELETE {…}/items/{…}/.
   */
  remove: async (id: string, item: number) => api.delete(`${P(id)}/items/${item}/`),
  /**
   * متدِ شیء «thumbsApi.openInEditor»: بازکردنِ ویرایشگرِ in.
   * ورودی: id: string، item: number.
   * خروجی: Promise ⇐ مقدارِ (await api.post<{ asset: { id….
   * اثر جانبی: فراخوانی POST {…}/items/{…}/editor/.
   */
  openInEditor: async (id: string, item: number) =>
    (await api.post<{ asset: { id: number }; url: string }>(`${P(id)}/items/${item}/editor/`)).data,
  /**
   * متدِ شیء «thumbsApi.downloadUrl»: دانلودِ نشانی.
   * ورودی: id: string، item: number، fmt: "png" | "jpg".
   * خروجی: string.
   */
  downloadUrl: (id: string, item: number, fmt: "png" | "jpg") => `${P(id)}/items/${item}/download/?fmt=${fmt}`,
  /**
   * متدِ شیء «thumbsApi.layersUrl»: نشانیِ لایه.
   * ورودی: id: string، item: number.
   * خروجی: string.
   */
  layersUrl: (id: string, item: number) => `${P(id)}/items/${item}/layers/`,
  /**
   * متدِ شیء «thumbsApi.zipUrl»: zip نشانی.
   * ورودی: id: string، batch: string.
   * خروجی: string.
   */
  zipUrl: (id: string, batch: string) => `${P(id)}/batches/${batch}/zip/`,
  /**
   * متدِ شیء «thumbsApi.bgCreate»: create پس‌زمینه.
   * ورودی: id: string، body: Record<string, unknown>.
   * خروجی: Promise ⇐ مقدارِ (await api.post<{ jobs: BgJob….
   * اثر جانبی: فراخوانی POST {…}/backgrounds/.
   */
  bgCreate: async (id: string, body: Record<string, unknown>) =>
    (await api.post<{ jobs: BgJob[]; prompt: string; note: string }>(`${P(id)}/backgrounds/`, body)).data,
  /**
   * متدِ شیء «thumbsApi.bgStatus»: وضعیتِ پس‌زمینه.
   * ورودی: id: string، uid: string.
   * خروجی: Promise ⇐ مقدارِ (await api.get<BgJob>(`${P(id….
   * اثر جانبی: فراخوانی GET {…}/backgrounds/{…}/.
   */
  bgStatus: async (id: string, uid: string) => (await api.get<BgJob>(`${P(id)}/backgrounds/${uid}/`)).data,
  /**
   * متدِ شیء «thumbsApi.bgCancel»: لغوی پس‌زمینه.
   * ورودی: id: string، uid: string.
   * خروجی: Promise ⇐ نتیجهٔ api.delete().
   * اثر جانبی: فراخوانی DELETE {…}/backgrounds/{…}/.
   */
  bgCancel: async (id: string, uid: string) => api.delete(`${P(id)}/backgrounds/${uid}/`),
  /**
   * متدِ شیء «thumbsApi.library»: کتابخانه.
   * ورودی: id: string، include?: number.
   * خروجی: Promise ⇐ مقدارِ (await api.get<{ assets: Libr….
   * اثر جانبی: فراخوانی GET {…}/library/.
   */
  library: async (id: string, include?: number) =>
    (await api.get<{ assets: LibraryAsset[] }>(`${P(id)}/library/`, { params: include ? { include } : {} })).data.assets,
  /**
   * متدِ شیء «thumbsApi.upload»: آپلود.
   * ورودی: id: string، files: File[].
   * خروجی: Promise ⇐ مقدارِ (await api.post<{ assets: Lib….
   * اثر جانبی: فراخوانی POST {…}/library/upload/.
   */
  upload: async (id: string, files: File[]) => {
    const fd = new FormData();
    files.forEach((f) => fd.append("files", f));
    return (await api.post<{ assets: LibraryAsset[]; errors: string[] }>(`${P(id)}/library/upload/`, fd)).data;
  },
  /**
   * متدِ شیء «thumbsApi.importRef»: درون‌ریزیِ ارجاع.
   * ورودی: id: string، ref: string.
   * خروجی: Promise ⇐ مقدارِ (await api.post<{ asset: Libr….
   * اثر جانبی: فراخوانی POST {…}/library/import/.
   */
  importRef: async (id: string, ref: string) => (await api.post<{ asset: LibraryAsset }>(`${P(id)}/library/import/`, { ref })).data.asset,
  /**
   * متدِ شیء «thumbsApi.cutout»: cutout.
   * ورودی: id: string، asset: number، model: string.
   * خروجی: Promise ⇐ مقدارِ (await api.post<{ state: stri….
   * اثر جانبی: فراخوانی POST {…}/cutout/.
   */
  cutout: async (id: string, asset: number, model: string) =>
    (await api.post<{ state: string; asset?: LibraryAsset; message?: string; uid?: string; node_possible?: boolean }>(`${P(id)}/cutout/`, { asset, model })).data,
  /**
   * متدِ شیء «thumbsApi.cutoutStatus»: cutout وضعیت.
   * ورودی: id: string، uid: string.
   * خروجی: Promise ⇐ مقدارِ (await api.get<{ state: strin….
   * اثر جانبی: فراخوانی GET {…}/cutout/{…}/.
   */
  cutoutStatus: async (id: string, uid: string) =>
    (await api.get<{ state: string; message: string; asset?: LibraryAsset }>(`${P(id)}/cutout/${uid}/`)).data,
  /**
   * متدِ شیء «thumbsApi.cutoutModels»: cutout مدل.
   * ورودی: id: string.
   * خروجی: Promise ⇐ مقدارِ (await api.get<{ models: Cuto….
   * اثر جانبی: فراخوانی GET {…}/cutout/.
   */
  cutoutModels: async (id: string) =>
    (await api.get<{ models: CutoutNodeModel[]; node_online: boolean; node_known: boolean }>(`${P(id)}/cutout/`)).data,
  /**
   * متدِ شیء «thumbsApi.sampleUrl»: نمونه‌برداریِ نشانی.
   * ورودی: id: string، style: string، format: string.
   * خروجی: string.
   */
  sampleUrl: (id: string, style: string, format: string) => `/api/v1${P(id)}/styles/${style}/sample.jpg?fmt=${format}`,
};

/**
 * ثابت «EMPTY_CONTENT»: محتوای خالی.
 * کلیدها: title، subtitle، kicker، number، badge، tagline، credits، cta، label_a، label_b.
 */
export const EMPTY_CONTENT: Content = { title: "", subtitle: "", kicker: "", number: "", badge: "", tagline: "", credits: "", cta: "", label_a: "", label_b: "" };

/**
 * تابع «defaultSpec»: مشخصاتِ پیش‌فرض.
 * ورودی: format: string، style = "face_text".
 * خروجی: Spec.
 */
export function defaultSpec(format: string, style = "face_text"): Spec {
  return {
    format, style, content: { ...EMPTY_CONTENT },
    colors: { mood: "", primary: "", secondary: "", accent: "", use_brand: true, variation: 0 },
    font: "auto",
    background: { kind: "auto", asset: null, texture: "", darken: 0, blur: 0, job: "", look: "" },
    subject: { asset: null, mode: "auto", side: "auto", scale: 1, outline: true },
    subject2: { asset: null },
    extra_assets: [],
    logo: { show: true, position: "auto" },
    accents: { arrow: true },
    seed: 1,
    guides: false,
  };
}

/** ایده ⇒ spec (قالب، سبک، متن‌ها و حال‌وهوا عوض می‌شود؛ عکس‌ها می‌مانند. ایده‌ای که از «مرجع» آمده رنگ و سمتِ سوژه را هم می‌آورد). */
export function applyIdea(spec: Spec, idea: Idea, keepFormat = false): Spec {
  const pc = idea.spec_patch.colors;
  const fromRef = Boolean(idea.reference);
  const colors = { ...spec.colors, mood: pc.mood || "" };
  if (fromRef) {
    colors.use_brand = pc.use_brand !== false;
    colors.primary = pc.primary ?? "";
    colors.secondary = pc.secondary ?? "";
    colors.accent = pc.accent ?? "";
  }
  const side = idea.spec_patch.subject?.side;
  // عکسِ کالا که سرور همراهِ ایده فرستاده؛ عکسی که خودِ کاربر گذاشته می‌ماند
  const subject = !spec.subject.asset && idea.spec_patch.subject?.asset ? { ...spec.subject, asset: idea.spec_patch.subject.asset } : spec.subject;
  return {
    ...spec,
    format: keepFormat ? spec.format : idea.spec_patch.format,
    style: idea.spec_patch.style,
    content: { ...EMPTY_CONTENT, ...idea.spec_patch.content },
    colors,
    subject: fromRef && side ? { ...subject, side } : subject,
  };
}

/** آیا نسبتِ طول به عرض (۱۶:۹ ⇄ ۹:۱۶) برای نمایشِ پیش‌نمایش؟ */
export function aspectStyle(f: { width: number; height: number } | undefined): { aspectRatio: string } {
  return { aspectRatio: f ? `${f.width} / ${f.height}` : "16 / 9" };
}
