/**
 * کلاینتِ API ِ «استودیوی طراحی» (بک‌اند apps/design_studio).
 * نمادهای اصلی: type Kind، type Check، type FontRow، type Look، type UiStyle، type ProductRow، type
 * DocSummary، type AiInfo، ….
 * وابسته به: api/client.ts.
 * استفاده می‌شود در: features/design/C21Panel.tsx، features/design/DesignPages.tsx،
 * features/design/DocEditor.tsx، features/design/ExportDialog.tsx و 5 فایل دیگر.
 */

import { api } from "../../api/client";

/** «استودیوی طراحی» — همان شکلِ backend/apps/design_studio (views.py، services.py). */

export type Kind = "catalog" | "deck" | "ui";

/**
 * نوع داده «Check».
 * فیلدها (4): key، level، title، detail.
 */
export type Check = { key: string; level: "ok" | "warn" | "info"; title: string; detail: string };

/**
 * نوع داده «FontRow».
 * فیلدها (10): key، title، family، role، license، copyright، source، note، weights، css.
 */
export type FontRow = { key: string; title: string; family: string; role: string; license: string; copyright: string; source: string; note: string; weights: number[]; css: string };

/**
 * نوع داده «Look».
 * فیلدها (4): key، name_fa، palette، mood.
 */
export type Look = { key: string; name_fa: string; palette: string[]; mood: string };

/**
 * نوع داده «UiStyle».
 * فیلدها (7): key، label، en، mood، desc، colors، radius?.
 */
export type UiStyle = { key: string; label: string; en: string; mood: string; desc: string; colors: Record<string, string>; radius?: number };

/**
 * نوع داده «ProductRow».
 * فیلدها (10): id، name، price، price_note، currency، available، category، image_ref، image_url، has_description.
 * محصولِ «استعلام قیمت» `price=null` و `price_note="استعلام قیمت"` دارد (انتخابگر «ثبت‌شده: ۰» نمی‌نویسد).
 */
export type ProductRow = { id: number; name: string; price: number | null; price_note?: string | null; currency: string; available: boolean; category: string; image_ref: string; image_url: string; has_description: boolean };

/**
 * نوع داده «DocSummary».
 * فیلدها (11): id، kind، kind_fa، title، rev، source، count، updated_at، created_at، site?، ai?.
 */
export type DocSummary = { id: number; kind: Kind; kind_fa: string; title: string; rev: number; source: string; count: number; updated_at: string; created_at: string; site?: SiteInfo | null; ai?: AiInfo | null };

/**
 * نوع داده «AiInfo».
 * فیلدها (4): used، via، message، model?.
 */
export type AiInfo = { used: boolean; via: string; message: string; model?: string };

/**
 * نوع داده «QueuedTicket».
 * فیلدها (5): uid، feature?، label?، message?، state?.
 */
export type QueuedTicket = { uid: string; feature?: string; label?: string; message?: string; state?: string };

/**
 * نوع داده «SiteInfo».
 * فیلدها (8): project_id، slug، pages، url، builder_url?، exists?، style، published.
 */
export type SiteInfo = { project_id: number; slug: string; pages: { frame: string; title: string; slug: string; blocks: number; page_id?: number }[]; url: string; builder_url?: string; exists?: boolean; style: string; published: boolean };

/**
 * نوع داده «Recipient».
 * فیلدها (6): key، title، doc_kinds، pack، what، note.
 */
export type Recipient = { key: string; title: string; doc_kinds: Kind[]; pack: string; what: string; note: string };
export type ExportKindInfo = { label: string; ext: string; kinds: Kind[] };

/**
 * نوع داده «Overview».
 * فیلدها (13): store، sample، docs، products، fonts، looks، ui، catalog، deck، exports، recipients، ai،
 * node. `sample` توضیحِ «نمونهٔ آمادهٔ ویژه» است که سرور فقط برای فروشگاهِ دارای «بستهٔ برند» می‌دهد (وگرنه null)؛ رابط نامِ هیچ فروشگاهی را نمی‌داند.
 */
export type Overview = {
  store: { id: number; name: string; has_logo: boolean };
  sample: { pack: string; label: string; note: string } | null;
  docs: DocSummary[];
  products: ProductRow[];
  fonts: FontRow[];
  looks: Look[];
  ui: { styles: UiStyle[]; devices: { key: string; label: string; w: number }[] };
  catalog: { page_types: { key: string; label: string }[]; page_sizes: { key: string; w: number; h: number }[]; defaults: Record<string, unknown>; layouts: Record<string, string> };
  deck: { slide_types: { key: string; label: string }[]; templates: { key: string; label: string }[]; defaults: Record<string, unknown> };
  exports: Record<string, ExportKindInfo>;
  recipients: Recipient[];
  ai: { ok: boolean; message: string };
  node: { state: string; message: string };
};

/**
 * نوع «Doc» = DocSummary & { data: any; meta: Record<string, any> }.
 */
export type Doc = DocSummary & { data: any; meta: Record<string, any> };

/**
 * نوع داده «El».
 * فیلدها (23): id، type، x، y، w، h، rot?، role?، name?، node?، text?، font? و 11 مورد دیگر.
 */
export type El = {
  id: string; type: "rect" | "ellipse" | "line" | "text" | "image"; x: number; y: number; w: number; h: number; rot?: number; role?: string; name?: string; node?: string;
  text?: string; font?: string; weight?: number; size?: number; color?: string; align?: string; fill?: any; radius?: any; opacity?: number; src?: string; ph?: boolean; link?: { page?: string; url?: string };
  lay?: { size: number; n: number; h: number; overflow: boolean; truncated: boolean; shrunk: boolean };
};

/**
 * نوع داده «ScenePage».
 * فیلدها (13): id، name، type?، w، h، bleed، bg، elements، notes، unit، device?، mode? و 1 مورد
 * دیگر.
 */
export type ScenePage = {
  id: string; name: string; type?: string; w: number; h: number; bleed: number; bg: any; elements: El[]; notes: string; unit: string; device?: string; mode?: string;
  meta?: { nodes: { id: string; x: number; y: number; w: number; h: number; top: boolean }[]; hotspots: { el: string; x: number; y: number; w: number; h: number; to: string }[] };
};

/**
 * نوع داده «Tokens».
 * فیلدها (7): style، style_label، light، dark، radius، space، type.
 */
export type Tokens = { style: string; style_label: string; light: Record<string, string>; dark: Record<string, string>; radius: number; space: number[]; type: Record<string, number> };

/**
 * نوع داده «Scene».
 * فیلدها (12): kind، unit، rev، pages، checks، settings، palette?، fonts?، toc?، tokens?، links?،
 * styleguide?.
 */
export type Scene = {
  kind: Kind; unit: "mm" | "px"; rev: number; pages: ScenePage[]; checks: Check[]; settings: Record<string, any>; palette?: Record<string, string>; fonts?: Record<string, string>;
  toc?: { id: string; title: string; index: number }[]; tokens?: Tokens; links?: { from: string; node: string; to: string }[]; styleguide?: { w: number; h: number } | null;
};

/**
 * نوع داده «ExportRow».
 * فیلدها (14): id، kind، label، state، progress، message، error، filename، size_bytes، info،
 * doc_rev، created_at و 2 مورد دیگر.
 */
export type ExportRow = {
  id: number; kind: string; label: string; state: "QUEUED" | "RUNNING" | "READY" | "FAILED"; progress: number; message: string; error: string; filename: string; size_bytes: number;
  info: Record<string, any>; doc_rev: number; created_at: string; params: Record<string, any>; download: string;
};

/**
 * نوع داده «Comment».
 * فیلدها (10): id، frame، node، x، y، text، resolved، author، parent، created_at.
 */
export type Comment = { id: number; frame: string; node: string; x: number; y: number; text: string; resolved: boolean; author: string; parent: number | null; created_at: string };

/**
 * نوع داده «BlockDef».
 * فیلدها (8): type، label، group، hint، fields، defaults، category?، scope?.
 */
export type BlockDef = { type: string; label: string; group: string; hint: string; fields: FieldSpec[]; defaults: Record<string, any>; category?: string; scope?: string[] };

/**
 * نوع داده «FieldSpec».
 * فیلدها (11): key، label، kind، options?، fields?، min?، max?، unit?، add_label?، item_label?،
 * help?.
 */
export type FieldSpec = { key: string; label: string; kind: string; options?: { value: string | number; label: string }[]; fields?: FieldSpec[]; min?: number; max?: number; unit?: string; add_label?: string; item_label?: string; help?: string };
export type BlockCatalog = { groups: { value: string; label: string }[]; blocks: BlockDef[] };

/**
 * نوع «Op» = Record<string, unknown> & { op: string }.
 */
export type Op = Record<string, unknown> & { op: string };

/**
 * تابع «P»: p.
 * ورودی: id: string | number.
 * خروجی: string.
 */
const P = (id: string | number) => `/stores/${id}/design`;

/**
 * ثابت «designApi»: API طراحی.
 * کلیدها: overview، docs، create، doc، rename، remove، ops، scene، previewUrl، exports و 14 مورد
 * دیگر.
 */
export const designApi = {
  /**
   * متدِ شیء «designApi.overview»: نمای کلی.
   * ورودی: id: string.
   * خروجی: Promise ⇐ مقدارِ (await api.get<Overview>(`${P….
   * اثر جانبی: فراخوانی GET {…}/.
   */
  overview: async (id: string) => (await api.get<Overview>(`${P(id)}/`)).data,
  /**
   * متدِ شیء «designApi.docs»: سند.
   * ورودی: id: string، kind?: Kind.
   * خروجی: Promise ⇐ مقدارِ (await api.get<{ docs: DocSum….
   * اثر جانبی: فراخوانی GET {…}/docs/.
   */
  docs: async (id: string, kind?: Kind) => (await api.get<{ docs: DocSummary[] }>(`${P(id)}/docs/`, { params: kind ? { kind } : {} })).data.docs,
  /**
   * متدِ شیء «designApi.create»: ساختن.
   * ورودی: id: string، kind: Kind، title: string، options: Record<string, unknown>.
   * خروجی: Promise ⇐ مقدارِ (await api.post<{ doc: Doc }>….
   * اثر جانبی: فراخوانی POST {…}/docs/.
   */
  create: async (id: string, kind: Kind, title: string, options: Record<string, unknown>) => (await api.post<{ doc: Doc }>(`${P(id)}/docs/`, { kind, title, options })).data.doc,
  /**
   * متدِ شیء «designApi.doc»: سند.
   * ورودی: id: string، docId: number | string.
   * خروجی: Promise ⇐ مقدارِ (await api.get<{ doc: Doc }>(….
   * اثر جانبی: فراخوانی GET {…}/docs/{…}/.
   */
  doc: async (id: string, docId: number | string) => (await api.get<{ doc: Doc }>(`${P(id)}/docs/${docId}/`)).data.doc,
  /**
   * متدِ شیء «designApi.rename»: rename.
   * ورودی: id: string، docId: number، title: string.
   * خروجی: Promise ⇐ مقدارِ (await api.patch<{ doc: Doc }….
   * اثر جانبی: فراخوانی PATCH {…}/docs/{…}/.
   */
  rename: async (id: string, docId: number, title: string) => (await api.patch<{ doc: Doc }>(`${P(id)}/docs/${docId}/`, { title })).data.doc,
  /**
   * متدِ شیء «designApi.remove»: حذف.
   * ورودی: id: string، docId: number.
   * خروجی: Promise ⇐ نتیجهٔ api.delete().
   * اثر جانبی: فراخوانی DELETE {…}/docs/{…}/.
   */
  remove: async (id: string, docId: number) => api.delete(`${P(id)}/docs/${docId}/`),
  /**
   * متدِ شیء «designApi.ops»: عملیات.
   * ورودی: id: string، docId: number، ops: Op[]، rev: number.
   * خروجی: Promise ⇐ مقدارِ (await api.post<{ doc: Doc }>….
   * اثر جانبی: فراخوانی POST {…}/docs/{…}/ops/.
   */
  ops: async (id: string, docId: number, ops: Op[], rev: number) => (await api.post<{ doc: Doc }>(`${P(id)}/docs/${docId}/ops/`, { ops, rev })).data.doc,
  /**
   * متدِ شیء «designApi.scene»: صحنه.
   * ورودی: id: string، docId: number، mode?: string.
   * خروجی: Promise ⇐ مقدارِ (await api.get<Scene>(`${P(id….
   * اثر جانبی: فراخوانی GET {…}/docs/{…}/scene/.
   */
  scene: async (id: string, docId: number, mode?: string) => (await api.get<Scene>(`${P(id)}/docs/${docId}/scene/`, { params: mode ? { mode } : {} })).data,
  /**
   * متدِ شیء «designApi.previewUrl»: پیش‌نمایشِ نشانی.
   * ورودی: id: string، docId: number، page: string، w: number، rev: number، mode?: string.
   * خروجی: string.
   */
  previewUrl: (id: string, docId: number, page: string, w: number, rev: number, mode?: string) => `${P(id)}/docs/${docId}/preview/${encodeURIComponent(page)}.png?w=${w}&rev=${rev}${mode ? `&mode=${mode}` : ""}`,
  /**
   * متدِ شیء «designApi.exports»: exports.
   * ورودی: id: string، docId: number.
   * خروجی: Promise ⇐ مقدارِ (await api.get<{ exports: Exp….
   * اثر جانبی: فراخوانی GET {…}/docs/{…}/exports/.
   */
  exports: async (id: string, docId: number) => (await api.get<{ exports: ExportRow[] }>(`${P(id)}/docs/${docId}/exports/`)).data.exports,
  /**
   * متدِ شیء «designApi.startExport»: شروعِ خروجی.
   * ورودی: id: string، docId: number، kind: string، params?: Record<string, unknown>.
   * خروجی: Promise ⇐ مقدارِ (await api.post<{ export: Exp….
   * اثر جانبی: فراخوانی POST {…}/docs/{…}/exports/.
   */
  startExport: async (id: string, docId: number, kind: string, params: Record<string, unknown> = {}) => (await api.post<{ export: ExportRow }>(`${P(id)}/docs/${docId}/exports/`, { kind, params })).data.export,
  /**
   * متدِ شیء «designApi.deleteExport»: حذفِ خروجی.
   * ورودی: id: string، eid: number.
   * خروجی: Promise ⇐ نتیجهٔ api.delete().
   * اثر جانبی: فراخوانی DELETE {…}/exports/{…}/.
   */
  deleteExport: async (id: string, eid: number) => api.delete(`${P(id)}/exports/${eid}/`),
  /**
   * متدِ شیء «designApi.exportRow»: خروجی‌گرفتن ازِ ردیف.
   * ورودی: id: string، eid: number.
   * خروجی: Promise ⇐ مقدارِ (await api.get<{ export: Expo….
   * اثر جانبی: فراخوانی GET {…}/exports/{…}/.
   */
  exportRow: async (id: string, eid: number) => (await api.get<{ export: ExportRow }>(`${P(id)}/exports/${eid}/`)).data.export,
  /**
   * متدِ شیء «designApi.designer»: طراح.
   * ورودی: id: string، docId: number، page: string.
   * خروجی: Promise ⇐ مقدارِ (await api.post<{ project: nu….
   * اثر جانبی: فراخوانی POST {…}/docs/{…}/designer/.
   */
  designer: async (id: string, docId: number, page: string) => (await api.post<{ project: number; asset: number; layers: number; url: string; reused?: boolean }>(`${P(id)}/docs/${docId}/designer/`, { page })).data,
  /**
   * متدِ شیء «designApi.video»: ویدیو.
   * ورودی: id: string، docId: number، body: { seconds: number; transition: st….
   * خروجی: Promise ⇐ مقدارِ (await api.post<{ export: Exp….
   * اثر جانبی: فراخوانی POST {…}/docs/{…}/video/.
   */
  video: async (id: string, docId: number, body: { seconds: number; transition: string }) => (await api.post<{ export: ExportRow; node: { state: string; message: string } }>(`${P(id)}/docs/${docId}/video/`, body)).data,
  /**
   * متدِ شیء «designApi.site»: سایت.
   * ورودی: id: string، docId: number، body: { name?: string }.
   * خروجی: Promise ⇐ مقدارِ (await api.post<{ site: SiteI….
   * اثر جانبی: فراخوانی POST {…}/docs/{…}/site/.
   */
  site: async (id: string, docId: number, body: { name?: string }) => (await api.post<{ site: SiteInfo }>(`${P(id)}/docs/${docId}/site/`, body)).data.site,
  /**
   * متدِ شیء «designApi.ai»: هوش مصنوعی.
   * ورودی: id: string، docId: number، body: { brief: string; use_ai: boolean }.
   * خروجی: Promise ⇐ مقدارِ (await api.post<{ doc: Doc; a….
   * اثر جانبی: فراخوانی POST {…}/docs/{…}/ai/.
   */
  ai: async (id: string, docId: number, body: { brief: string; use_ai: boolean }) => (await api.post<{ doc: Doc; ai: AiInfo; queued?: QueuedTicket }>(`${P(id)}/docs/${docId}/ai/`, body)).data,
  /**
   * متدِ شیء «designApi.sample»: نمونه‌برداری.
   * ورودی: id: string، site: boolean.
   * خروجی: Promise ⇐ مقدارِ (await api.post<Record<string….
   * اثر جانبی: فراخوانی POST {…}/sample/.
   */
  sample: async (id: string, site: boolean) => (await api.post<Record<string, any>>(`${P(id)}/sample/`, { site })).data,
  /**
   * متدِ شیء «designApi.comments»: comments.
   * ورودی: id: string، docId: number.
   * خروجی: Promise ⇐ مقدارِ (await api.get<{ comments: Co….
   * اثر جانبی: فراخوانی GET {…}/docs/{…}/comments/.
   */
  comments: async (id: string, docId: number) => (await api.get<{ comments: Comment[] }>(`${P(id)}/docs/${docId}/comments/`)).data.comments,
  /**
   * متدِ شیء «designApi.addComment»: افزودنِ comment.
   * ورودی: id: string، docId: number، body: Record<string, unknown>.
   * خروجی: Promise ⇐ مقدارِ (await api.post<{ comment: Co….
   * اثر جانبی: فراخوانی POST {…}/docs/{…}/comments/.
   */
  addComment: async (id: string, docId: number, body: Record<string, unknown>) => (await api.post<{ comment: Comment }>(`${P(id)}/docs/${docId}/comments/`, body)).data.comment,
  /**
   * متدِ شیء «designApi.patchComment»: comment اصلاح.
   * ورودی: id: string، cid: number، body: Record<string, unknown>.
   * خروجی: Promise ⇐ مقدارِ (await api.patch<{ comment: C….
   * اثر جانبی: فراخوانی PATCH {…}/comments/{…}/.
   */
  patchComment: async (id: string, cid: number, body: Record<string, unknown>) => (await api.patch<{ comment: Comment }>(`${P(id)}/comments/${cid}/`, body)).data.comment,
  /**
   * متدِ شیء «designApi.deleteComment»: حذفِ comment.
   * ورودی: id: string، cid: number.
   * خروجی: Promise ⇐ نتیجهٔ api.delete().
   * اثر جانبی: فراخوانی DELETE {…}/comments/{…}/.
   */
  deleteComment: async (id: string, cid: number) => api.delete(`${P(id)}/comments/${cid}/`),
  /**
   * متدِ شیء «designApi.uiCatalog»: کاتالوگِ رابط کاربری.
   * ورودی: id: string.
   * خروجی: Promise ⇐ مقدارِ (await api.get<BlockCatalog>(….
   * اثر جانبی: فراخوانی GET {…}/ui/catalog/.
   */
  uiCatalog: async (id: string) => (await api.get<BlockCatalog>(`${P(id)}/ui/catalog/`)).data,
  /**
   * متدِ شیء «designApi.photoAssets»: داراییِ عکس.
   * ورودی: id: string.
   * خروجی: Promise ⇐ مقدارِ (await api.get<{ assets: { id….
   * اثر جانبی: فراخوانی GET /stores/{…}/photo-editor/assets/.
   */
  photoAssets: async (id: string) => (await api.get<{ assets: { id: number; title: string; thumb: string | null; url: string | null }[] }>(`/stores/${id}/photo-editor/assets/`)).data.assets,
};

/**
 * تابع «downloadBlob»: دانلودِ Blob.
 * ورودی: path: string، filename: string.
 * خروجی: Promise.
 * اثر جانبی: فراخوانی GET (نشانی پویا)؛ ساخت blob URL؛ دسترسی به DOM؛ زمان‌بندی (setTimeout).
 */
export async function downloadBlob(path: string, filename: string) {
  const res = await api.get(path, { responseType: "blob" });
  const url = URL.createObjectURL(res.data as Blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 4000);
}

// ───────────────────────────── پیش‌نمایش با توکنِ ورود (تگِ img سرآیندِ Authorization ندارد)
const blobCache = new Map<string, Promise<string>>();

/**
 * تابع «previewBlob»: پیش‌نمایشِ Blob.
 * ورودی: path: string.
 * خروجی: Promise<string>.
 * اثر جانبی: فراخوانی GET (نشانی پویا)؛ ساخت blob URL.
 */
export function previewBlob(path: string): Promise<string> {
  let hit = blobCache.get(path);
  if (!hit) {
    hit = api.get(path, { responseType: "blob" }).then((r) => URL.createObjectURL(r.data as Blob));
    blobCache.set(path, hit);
    hit.catch(() => blobCache.delete(path));
    if (blobCache.size > 90) {
      const first = blobCache.keys().next().value as string | undefined;
      if (first) {
        const old = blobCache.get(first);
        blobCache.delete(first);
        old?.then((u) => URL.revokeObjectURL(u)).catch(() => undefined);
      }
    }
  }
  return hit;
}

/**
 * ثابت «KIND_FA»: فارسیِ نوع.
 * کلیدها: catalog، deck، ui.
 */
export const KIND_FA: Record<Kind, string> = { catalog: "کاتالوگ", deck: "ارائه", ui: "طراحی UI/UX" };

/**
 * ثابت «KIND_PATH»: مسیرِ نوع.
 * کلیدها: catalog، deck، ui.
 */
export const KIND_PATH: Record<Kind, string> = { catalog: "catalog", deck: "deck", ui: "ui" };

/**
 * تابع «fa»: فارسی.
 * ورودی: v: number | string.
 * خروجی: نتیجهٔ String(v).replace().
 */
export const fa = (v: number | string) => String(v).replace(/[0-9]/g, (d) => "۰۱۲۳۴۵۶۷۸۹"[Number(d)]);

/**
 * تابع «sizeText»: متنِ اندازه.
 * ورودی: b: number.
 * خروجی: string.
 */
export const sizeText = (b: number) => (b > 1048576 ? `${fa((b / 1048576).toFixed(1))} مگابایت` : `${fa(Math.max(1, Math.round(b / 1024)))} کیلوبایت`);

/**
 * تابع «apiError»: خطای API.
 * ورودی: e: unknown.
 * خروجی: string.
 */
export function apiError(e: unknown): string {
  const d = (e as { response?: { data?: { error?: { message?: string; code?: string } } } })?.response?.data?.error;
  if (d?.message) return d.message;
  const m = (e as { message?: string })?.message;
  return m ? `خطا: ${m}` : "خطای ناشناخته";
}

/**
 * تابع «isConflict»: بررسیِ اینکه conflict برقرار است یا نه (boolean).
 * ورودی: e: unknown.
 * خروجی: boolean.
 */
export function isConflict(e: unknown): boolean {
  return (e as { response?: { status?: number } })?.response?.status === 409;
}
