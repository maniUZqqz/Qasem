/**
 * کلاینتِ API ِ «تصویر به کد» (بک‌اند apps/img2code).
 * نمادهای اصلی: type State، type Mode، type Lang، type Score، type ReviewLine، type Quality، type
 * Draft، type Item، ….
 * وابسته به: api/client.ts.
 * استفاده می‌شود در: features/tools/img2code/ImageToCodePage.tsx،
 * features/tools/img2code/NewForm.tsx، features/tools/img2code/ResultView.tsx.
 */

import { api } from "../../../api/client";

/** «تصویر به کد» — همان شکلِ backend/apps/img2code/services.py (item_dict، options، engine_status) */

export type State = "QUEUED" | "RUNNING" | "READY" | "FAILED" | "CANCELLED";

/**
 * نوع «Mode»: یکی از "exact"، "responsive".
 */
export type Mode = "exact" | "responsive";

/**
 * نوع «Lang»: یکی از "auto"، "fa"، "en".
 */
export type Lang = "auto" | "fa" | "en";

/**
 * نوع داده «Score».
 * فیلدها (7): key، label، value، display، verdict، verdict_fa، hint.
 */
export type Score = {
  key: string;
  label: string;
  value: number | string;
  display: string;
  verdict: "good" | "ok" | "weak";
  verdict_fa: string;
  hint: string;
};

/** خطی از متن که OCR دربارهٔ آن مطمئن نبود («این خط را بررسی کن»)؛ ``box`` به پیکسلِ همان تصویرِ پردازش‌شده است. */
export type ReviewLine = { box: [number, number, number, number]; text: string; conf: number; why: string[] };

/** هشدارِ پررنگ وقتی نتیجه عملاً یک تصویرِ چسبانده است (نه صفحهٔ قابل‌ویرایش)؛ ``bad`` = قرمز، ``warn`` = زرد */
export type Quality = { level: "bad" | "warn"; title: string; text: string };

/**
 * نوع داده «Draft».
 * فیلدها (4): project_slug، page_id، url، at.
 */
export type Draft = { project_slug: string; page_id: number; url: string; at: string | null };

/**
 * نوع داده «Item».
 * فیلدها (30): id، title، source_kind، source_label، source_url، mode، mode_label، lang، lang_label،
 * width، state، state_label و 18 مورد دیگر.
 */
export type Item = {
  id: number;
  title: string;
  source_kind: "upload" | "url";
  source_label: string;
  source_url: string;
  mode: Mode;
  mode_label: string;
  lang: Lang;
  lang_label: string;
  width: number;
  state: State;
  state_label: string;
  active: boolean;
  step: string;
  progress: number;
  message: string;
  error: string;
  size: [number, number];
  created_at: string;
  finished_at: string | null;
  scores: Score[];
  warnings: string[];
  draft: Draft | null;
  files: { original: boolean; rendered: boolean; html: boolean; tree: boolean };
  seconds: number | null;
  ocr: string | null;
  /** فقط وقتی متن با OCR خوانده شده (نه از خودِ صفحه): خط‌هایی که باید بازبینی شوند */
  review?: { count: number; lines: ReviewLine[] } | null;
  alert?: Quality | null;
  queue_position?: number;
  /** «باز کردن در طراحیِ UI»؛ ``path`` وقتی هست که سندِ UI قبلاً ساخته شده (null ⇒ دکمه اول می‌سازد) */
  ui_design?: { path: string | null; label: string } | null;
};

/**
 * نوع داده «Options».
 * فیلدها (4): modes، langs، widths، limits.
 */
export type Options = {
  modes: { key: Mode; label: string; hint: string }[];
  langs: { key: Lang; label: string }[];
  widths: { key: number; label: string }[];
  limits: { max_upload_mb: number; max_megapixels: number; history: number };
};

/**
 * نوع داده «Engine».
 * فیلدها (6): ready، ocr، url_ok، compare_ok، version، messages.
 */
export type Engine = { ready: boolean; ocr: boolean; url_ok: boolean; compare_ok: boolean; version: string; messages: string[] };

/**
 * نوع داده «Overview».
 * فیلدها (5): items، options، engine، can_draft، steps.
 */
export type Overview = {
  items: Item[];
  options: Options;
  engine: Engine;
  can_draft: boolean;
  steps: { key: string; label: string }[];
};

/**
 * نوع داده «Code».
 * فیلدها (4): html، css، tree، truncated.
 */
export type Code = { html: string; css: string; tree: string; truncated: boolean };

/**
 * نوع داده «Target».
 * فیلدها (5): slug، name، pages، has_header، has_footer.
 */
export type Target = { slug: string; name: string; pages: number; has_header: boolean; has_footer: boolean };

/**
 * نوع داده «DraftResult».
 * فیلدها (8): project_slug، page_id، url، created_project، warnings، stats، skipped?، item.
 */
export type DraftResult = {
  project_slug: string;
  page_id: number;
  url: string;
  created_project: boolean;
  warnings: string[];
  stats: Record<string, number>;
  skipped?: { header: number; footer: number };
  item: Item;
};

/**
 * نوع داده «UiDesignResult».
 * فیلدها (6): doc_id، url، created، warnings، stats، item.
 */
export type UiDesignResult = { doc_id: number; url: string; created: boolean; warnings: string[]; stats: Record<string, number>; item: Item };

export type StoreRow = { id: number; name: string };

/**
 * تابع «P»: p.
 * ورودی: store: string | number.
 * خروجی: string.
 */
const P = (store: string | number) => `/stores/${store}/image-to-code/`;

/**
 * ثابت «i2cApi»: API i2c.
 * کلیدها: stores، overview، get، createUpload، createUrl، remove، cancel، again، code، blob و 3 مورد
 * دیگر.
 */
export const i2cApi = {
  // /stores/ صفحه‌بندی‌شده است ({results}) ولی گاهی آرایهٔ ساده؛ هر دو را بپذیر
  stores: () => api.get<StoreRow[] | { results: StoreRow[] }>("/stores/").then((r) => (Array.isArray(r.data) ? r.data : (r.data.results ?? []))),
  /**
   * متدِ شیء «i2cApi.overview»: نمای کلی.
   * ورودی: store: string | number.
   * خروجی: نتیجهٔ api.get<Overview>(P(store)).t…().
   * اثر جانبی: فراخوانی GET (نشانی پویا).
   */
  overview: (store: string | number) => api.get<Overview>(P(store)).then((r) => r.data),
  /**
   * متدِ شیء «i2cApi.get»: دریافت.
   * ورودی: store: string | number، id: number.
   * خروجی: نتیجهٔ api.get<{ item: Item }>(`${P(…().
   * اثر جانبی: فراخوانی GET {…}{…}/.
   */
  get: (store: string | number, id: number) => api.get<{ item: Item }>(`${P(store)}${id}/`).then((r) => r.data.item),
  /**
   * متدِ شیء «i2cApi.createUpload»: ساختنِ آپلود.
   * ورودی: store: string | number، file: File، body: { mode: Mode; lang: Lang; title: ….
   * خروجی: نتیجهٔ api.post<{ item: Item }>(P(st…().
   * اثر جانبی: فراخوانی POST (نشانی پویا).
   */
  createUpload: (store: string | number, file: File, body: { mode: Mode; lang: Lang; title: string }) => {
    const fd = new FormData();
    fd.append("image", file);
    fd.append("mode", body.mode);
    fd.append("lang", body.lang);
    if (body.title) fd.append("title", body.title);
    return api.post<{ item: Item }>(P(store), fd).then((r) => r.data.item);
  },
  /**
   * متدِ شیء «i2cApi.createUrl»: ساختنِ نشانی.
   * ورودی: store: string | number، body: { url: string; mode: Mode; lang: ….
   * خروجی: نتیجهٔ api.post<{ item: Item }>(P(st…().
   * اثر جانبی: فراخوانی POST (نشانی پویا).
   */
  createUrl: (store: string | number, body: { url: string; mode: Mode; lang: Lang; width: number; dom_text: boolean; title: string }) =>
    api.post<{ item: Item }>(P(store), body).then((r) => r.data.item),
  /**
   * متدِ شیء «i2cApi.remove»: حذف.
   * ورودی: store: string | number، id: number.
   * خروجی: نتیجهٔ api.delete().
   * اثر جانبی: فراخوانی DELETE {…}{…}/.
   */
  remove: (store: string | number, id: number) => api.delete(`${P(store)}${id}/`),
  /**
   * متدِ شیء «i2cApi.cancel»: لغو.
   * ورودی: store: string | number، id: number.
   * خروجی: نتیجهٔ api.post<{ item: Item }>(`${P…().
   * اثر جانبی: فراخوانی POST {…}{…}/cancel/.
   */
  cancel: (store: string | number, id: number) => api.post<{ item: Item }>(`${P(store)}${id}/cancel/`).then((r) => r.data.item),
  /**
   * متدِ شیء «i2cApi.again»: again.
   * ورودی: store: string | number، id: number، mode: Mode.
   * خروجی: نتیجهٔ api.post<{ item: Item }>(`${P…().
   * اثر جانبی: فراخوانی POST {…}{…}/again/.
   */
  again: (store: string | number, id: number, mode: Mode) => api.post<{ item: Item }>(`${P(store)}${id}/again/`, { mode }).then((r) => r.data.item),
  /**
   * متدِ شیء «i2cApi.code»: کد.
   * ورودی: store: string | number، id: number.
   * خروجی: نتیجهٔ api.get<Code>(`${P(store)}${i…().
   * اثر جانبی: فراخوانی GET {…}{…}/code/.
   */
  code: (store: string | number, id: number) => api.get<Code>(`${P(store)}${id}/code/`).then((r) => r.data),
  /**
   * متدِ شیء «i2cApi.blob»: Blob.
   * ورودی: store: string | number، id: number، name: string.
   * خروجی: نتیجهٔ api.get<Blob>(`${P(store)}${i…().
   * اثر جانبی: فراخوانی GET {…}{…}/files/{…}.
   */
  blob: (store: string | number, id: number, name: string) => api.get<Blob>(`${P(store)}${id}/files/${name}`, { responseType: "blob" }).then((r) => r.data),
  /**
   * متدِ شیء «i2cApi.targets»: targets.
   * ورودی: store: string | number، id: number.
   * خروجی: نتیجهٔ api.get<{ targets: Target[] }…().
   * اثر جانبی: فراخوانی GET {…}{…}/site-targets/.
   */
  targets: (store: string | number, id: number) => api.get<{ targets: Target[] }>(`${P(store)}${id}/site-targets/`).then((r) => r.data.targets),
  /**
   * متدِ شیء «i2cApi.siteDraft»: پیش‌نویسِ سایت.
   * ورودی: store: string | number، id: number، project: string.
   * خروجی: نتیجهٔ api.post<DraftResult>(`${P(st…().
   * اثر جانبی: فراخوانی POST {…}{…}/site-draft/.
   */
  siteDraft: (store: string | number, id: number, project: string) =>
    api.post<DraftResult>(`${P(store)}${id}/site-draft/`, { project }).then((r) => r.data),
  /**
   * متدِ شیء «i2cApi.uiDesign»: طراحیِ رابط کاربری.
   * ورودی: store: string | number، id: number.
   * خروجی: نتیجهٔ api.post<UiDesignResult>(`${P…().
   * اثر جانبی: فراخوانی POST {…}{…}/ui-design/.
   */
  uiDesign: (store: string | number, id: number) => api.post<UiDesignResult>(`${P(store)}${id}/ui-design/`, {}).then((r) => r.data),
};

/** دانلودِ یک فایل با ورودِ کاربر (لینکِ ساده توکن را نمی‌فرستد). */
export async function downloadFile(store: string | number, id: number, name: string, saveAs: string) {
  const blob = await i2cApi.blob(store, id, name);
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = saveAs;
  document.body.appendChild(a);
  a.click();
  a.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 4000);
}
