/**
 * کلاینتِ API ِ «مدل سه‌بعدی از عکس محصول» (بک‌اند apps/product3d).
 * نمادهای اصلی: type Model، type ModelDetail، type Presets، type NodeStatus، product3dApi، sizeText، stateTone، parseDim.
 * وابسته به: api/client.ts.
 * استفاده می‌شود در: features/content/product3d/Product3DPage.tsx، features/content/product3d/ModelViewer.tsx.
 */

import { api } from "../../../api/client";

/** وضعیتِ ساخت (همان رشته‌های Product3D.State در بک‌اند). */
export type ModelState = "QUEUED" | "RUNNING" | "INGEST" | "READY" | "FAILED" | "CANCELLED";

/** یک مشکل یا هشدارِ کنترلِ کیفیت (متنِ فارسی از بک‌اند). */
export type QcIssue = { code: string; level: "info" | "warn" | "bad"; text: string };

/** پیشنهادِ بعدی پس از کنترلِ کیفیت: retry_alt | add_photos | new_photo | give_dims | retry_same. */
export type QcAction = { action: string; text: string };

/** نتیجهٔ کنترلِ کیفیت. */
export type Qc = {
  score: number;
  verdict: "excellent" | "good" | "fair" | "poor" | "failed";
  verdict_fa: string;
  issues: QcIssue[];
  actions: QcAction[];
  metrics: Record<string, unknown> & { silhouette_iou?: number; watertight?: boolean; size_cm?: number[] | null; tris?: Record<string, number> };
};

/** یک فایلِ مدل: where = site (روی سایت)، node (روی سرورِ پردازش)، pulled (موقتاً روی سایت). */
export type ModelFile = { name: string; label: string; bytes: number; role: string; where: "site" | "node" | "pulled"; url: string | null; why: string };

/** درخواستِ دریافتِ فایل از سرورِ پردازش. */
export type Pull = { id: number; state: string; state_label: string; progress: number; message: string; error: string; names: string[]; expires_at: string | null };

/** یک مدل در فهرست (سبک). */
export type Model = {
  id: number;
  title: string;
  state: ModelState;
  state_label: string;
  active: boolean;
  engine: string;
  engine_label: string;
  quality: string;
  progress: number;
  message: string;
  error: string;
  product_id: number | null;
  created_at: string;
  is_public: boolean;
  token: string;
  attempt: number;
  parent: number | null;
  score: number | null;
  verdict: string | null;
  verdict_fa: string | null;
  poster: string | null;
};

/** یک مدل با جزئیات. */
export type ModelDetail = Model & {
  params: { dims_cm?: { width?: number; height?: number; depth?: number }; material?: string };
  photos: { url: string | null; name: string; w: number; h: number; source: string; note?: string }[];
  qc: Qc | Record<string, never>;
  files: ModelFile[];
  glb_url: string | null;
  usdz_url: string | null;
  turntable_url: string | null;
  angles: { key: string; label: string; url: string | null }[];
  timings: Record<string, number> | null;
  pulls: Pull[];
  embed: { view_url: string; iframe: string; model_viewer: string } | null;
  library: { photos: number[]; video: number | null } | null;
  up3d: { asset_id: string; pack: string } | null;
  /** «دوباره با مدلِ جایگزین» مجاز است (مدل آماده/ناموفق و موتورِ جایگزین روی گره‌ای آماده) */
  can_retry_alt: boolean;
  alt_engine: string;
  /** موتورِ جایگزین روی دست‌کم یک سرورِ پردازش نصب و آزموده شده؟ */
  alt_ready?: boolean;
  /** متنِ فارسیِ انتظار وقتی موتورِ جایگزین هنوز آماده نیست ('' اگر آماده است) */
  alt_wait?: string;
  /** مدل «آماده» است؛ دکمه‌های «استفاده در NM» فقط آن وقت فعال‌اند */
  actions_ready?: boolean;
  /** کاربر می‌تواند مدل را در ویدیوی سه‌بعدی (up3d، فعلاً فقط مدیرِ سامانه) بگذارد */
  can_up3d?: boolean;
};

export type Choice = { key: string; label: string };
export type EngineChoice = { key: string; label: string; default: boolean; territory: boolean; license: string; note: string };

/** گزینه‌های ساخت (از بک‌اند). */
export type Presets = {
  engines: EngineChoice[];
  qualities: { key: string; label: string; hint: string }[];
  materials: Choice[];
  formats: Choice[];
  limits: { max_photos: number; max_upload_mb: number };
  defaults: { engine: string; quality: string; material: string };
};

export type NodeRow = { name: string; online: boolean; gpu: string; ready: boolean; engines: Record<string, boolean>; blender: boolean; detail: string; version: string };
/** وضعیتِ سرورهای پردازش؛ engines_ready: کدام موتور روی دست‌کم یک گره آماده است (TripoSR همیشه true). */
export type NodeStatus = { nodes: NodeRow[]; ready: boolean; message: string; engines_ready?: Record<string, boolean> };
export type Overview = { models: Model[]; presets: Presets; status: NodeStatus };

/** بدنهٔ ساختن (فیلدهای multipart؛ عکس‌ها جداگانه در `photos`). */
export type CreateBody = {
  title?: string;
  product_id?: number | null;
  engine: string;
  quality: string;
  material: string;
  accept_territory?: boolean;
  dims_cm?: { width?: number; height?: number; depth?: number };
  photos?: File[];
};

/** اندازهٔ واقعیِ پیشنهادی از مشخصاتِ محصول (مثلاً «طول (cm)»): محور و مقدارها به سانتی‌متر. */
export type SizeHint = { key: string; axis: "width" | "height" | "depth" | "diameter" | "box"; axis_label: string; values_cm: number[] };
/** پاسخِ size-hints: پیشنهادها + اندازه‌های بی‌ابهام که خودکار پر می‌شوند. */
export type SizeHints = { hints: SizeHint[]; auto: { width?: number; height?: number; depth?: number } };

const base = (store: string) => `/stores/${store}/product3d`;

/** تبدیلِ بدنه به FormData (فیلدهای ساده + JSON برای dims_cm + فایل‌ها). */
function form(body: CreateBody & { extra_refs?: string[] }): FormData {
  const f = new FormData();
  (Object.keys(body) as (keyof typeof body)[]).forEach((k) => {
    const v = body[k];
    if (k === "photos") (v as File[] | undefined)?.forEach((file) => f.append("photos", file));
    else if (k === "dims_cm" || k === "extra_refs") f.append(k, JSON.stringify(v ?? (k === "dims_cm" ? {} : [])));
    else if (v !== undefined && v !== null) f.append(k, String(v));
  });
  return f;
}

/**
 * ثابتِ «product3dApi»: overview، status، create، get، remove، cancel، retry، pull، library، up3d، sizeHints، publish.
 */
export const product3dApi = {
  overview: (store: string, product?: number | null) => api.get<Overview>(`${base(store)}/${product ? `?product=${product}` : ""}`).then((r) => r.data),
  status: (store: string) => api.get<NodeStatus>(`${base(store)}/status/`).then((r) => r.data),
  create: (store: string, body: CreateBody) => api.post<ModelDetail>(`${base(store)}/models/`, form(body)).then((r) => r.data),
  get: (store: string, id: number) => api.get<ModelDetail>(`${base(store)}/models/${id}/`).then((r) => r.data),
  remove: (store: string, id: number) => api.delete(`${base(store)}/models/${id}/`),
  cancel: (store: string, id: number) => api.post<ModelDetail>(`${base(store)}/models/${id}/cancel/`).then((r) => r.data),
  retry: (store: string, id: number, body: { engine?: string; accept_territory?: boolean; quality?: string; photos?: File[] }) =>
    api.post<ModelDetail>(`${base(store)}/models/${id}/retry/`, form({ engine: body.engine ?? "", quality: body.quality ?? "", material: "", ...body } as CreateBody)).then((r) => r.data),
  pull: (store: string, id: number, names: string[]) => api.post<Pull>(`${base(store)}/models/${id}/pull/`, { names }).then((r) => r.data),
  library: (store: string, id: number) => api.post<{ photos: number[]; video: number | null }>(`${base(store)}/models/${id}/library/`).then((r) => r.data),
  up3d: (store: string, id: number) => api.post<{ asset_id: string; pack: string }>(`${base(store)}/models/${id}/up3d/`).then((r) => r.data),
  sizeHints: (store: string, product: number) => api.get<SizeHints>(`${base(store)}/size-hints/?product=${product}`).then((r) => r.data),
  publish: (store: string, id: number, on: boolean) => api.post<ModelDetail>(`${base(store)}/models/${id}/${on ? "public" : "unpublish"}/`).then((r) => r.data),
};

/** اندازهٔ فایل به متنِ فارسی («۳٫۲ مگابایت»). */
export function sizeText(bytes: number): string {
  const fa = (s: string) => s.replace(/[0-9]/g, (d) => "۰۱۲۳۴۵۶۷۸۹"[Number(d)]).replace(".", "٫");
  if (bytes >= 1024 * 1024) return fa((bytes / 1048576).toFixed(1)) + " مگابایت";
  return fa(String(Math.max(1, Math.round(bytes / 1024)))) + " کیلوبایت";
}

/** رنگِ نشانِ هر وضعیت. */
export function stateTone(s: ModelState): "ok" | "bad" | "info" | "neutral" | "warn" {
  return s === "READY" ? "ok" : s === "FAILED" ? "bad" : s === "CANCELLED" ? "neutral" : s === "QUEUED" ? "warn" : "info";
}

/** رنگِ نشانِ حکمِ کیفیت. */
export function verdictTone(v?: string | null): "ok" | "info" | "warn" | "bad" | "neutral" {
  return v === "excellent" ? "ok" : v === "good" ? "info" : v === "fair" ? "warn" : v === "poor" || v === "failed" ? "bad" : "neutral";
}

/**
 * یک اندازهٔ واردشده در فرم را می‌خواند: رقم‌های فارسی/عربی، «٫» و «،» و «,» (ممیز) پذیرفته می‌شوند.
 * ورودی: متنِ خامِ فیلد. خروجی: undefined اگر خالی است؛ NaN اگر عدد نیست (فرم خطا نشان می‌دهد)؛ وگرنه عدد (صفر و منفی هم برمی‌گردد تا فرم تصمیم بگیرد).
 * پیش از این `Number("۹")` = NaN بود و اندازهٔ تایپ‌شده با کیبوردِ فارسی بی‌صدا دور ریخته می‌شد.
 */
export function parseDim(raw: string): number | undefined {
  const s = raw
    .replace(/[۰-۹]/g, (d) => String("۰۱۲۳۴۵۶۷۸۹".indexOf(d)))
    .replace(/[٠-٩]/g, (d) => String("٠١٢٣٤٥٦٧٨٩".indexOf(d)))
    .replace(/[٫،,]/g, ".")
    .replace(/[\s\u200c]/g, "");
  if (!s) return undefined;
  if (!/^[-+]?(\d+(\.\d*)?|\.\d+)$/.test(s)) return NaN;
  return Number(s);
}
