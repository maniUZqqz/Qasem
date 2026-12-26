/**
 * کلاینتِ API ِ «کتابخانهٔ حرکت و مدل» (بک‌اند apps/motionlib، همه زیرِ `/api/v1/motionlib/` و `/api/v1/stores/<id>/motionlib/`).
 * نمادهای اصلی: type Clip، type Model، type Job، type Overview، type Timeline، mlApi(storeId)، CATEGORY_FA، fmtDur.
 * وابسته به: api/client.ts.
 * استفاده می‌شود در: همهٔ صفحه‌های features/tools/motionlib.
 */

import { api } from "../../../api/client";

/** یک کلیپِ حرکت (ردیفِ API؛ مجوز و ذکرِ منبع همیشه همراه است). */
export type Clip = {
  id: number;
  slug: string;
  name_fa: string;
  name_en: string;
  category: string;
  category_fa: string;
  tags: string[];
  kind: string;
  source: string;
  source_name: string;
  source_ref: string;
  licence: string;
  licence_label: string;
  attribution: string;
  duration: number;
  fps: number;
  frames: number;
  loopable: boolean;
  root_motion: { distance?: number; speed?: number; in_place?: boolean; dy?: number };
  foot_contact: { left?: number; right?: number };
  visibility: "global" | "store" | "private";
  store: number | null;
  status: string;
  thumb: string;
  preview: string;
  data: string;
  size_bytes: number;
  mine: boolean;
  stats?: Record<string, number | string>;
  error?: string;
};

/** یک مدلِ انسان‌نما. */
export type Model = {
  id: number;
  slug: string;
  name_fa: string;
  name_en: string;
  kind: "library" | "brand" | "uploaded" | "built";
  /** «شخصیتِ برندِ فروشگاه» (یکی در هر فروشگاه؛ پیش‌فرضِ نمایشگر/حرکت‌ساز/خروجی) */
  is_brand?: boolean;
  format: string;
  licence: string;
  licence_label: string;
  attribution: string;
  source: string;
  source_url: string;
  triangles: number;
  bones: number;
  materials: number;
  textures: number;
  morph_targets: number;
  height_m: number;
  /** not_humanoid: شکلِ مدل انسان‌نما نبود و اسکلت‌گذاریِ خودکار انجام نشد */
  rig_status: "humanoid_ok" | "needs_rig" | "no_rig" | "not_humanoid" | "processing" | "failed";
  status: string;
  visibility: "global" | "store" | "private";
  store: number | null;
  thumb: string;
  glb: string;
  size_bytes: number;
  mine: boolean;
  humanoid?: { mapped: number; missing: string[] } | null;
  warnings: string[];
  bone_map?: Record<string, string>;
  build_params?: BuildParams;
  report?: Record<string, unknown>;
  error?: string;
};

export type BuildParams = { base?: string; preset?: string; height_scale?: number; colors?: Record<string, string> };

/** کارِ سنگین روی سرورِ پردازش. */
export type Job = {
  id: number;
  kind: string;
  status: "queued" | "running" | "done" | "failed";
  message: string;
  error: string;
  result: { files?: string[]; report?: Record<string, unknown>; clips?: string[]; models?: unknown[]; download_base?: string; outdated?: { removed: string[]; files: string[]; texts: string[] } };
  model: string | null;
  clip: string | null;
  created_at: string;
  finished_at: string | null;
};

export type NodeStatus = { online: number; ready: number; text: string };

export type Overview = {
  clips: number;
  library_clips: number;
  models: number;
  categories: { key: string; fa: string; count: number }[];
  limits: Record<string, number>;
  node: NodeStatus;
  formats: Record<string, string>;
  upload_notice: string;
  skeleton: { name: string; bones: string[] };
};

export type TimelineItem =
  | { type?: "clip"; clip: string; trim?: [number, number] | null; speed?: number; mirror?: boolean; blend?: number; repeat?: number }
  | { type: "keys"; duration: number; keys: [number, Record<string, number>][]; blend?: number };

export type TimelineDoc = {
  items: TimelineItem[];
  layers?: { breathing?: boolean; micro?: number; shift?: boolean };
  loop?: boolean;
  look_at?: [number, number, number] | null;
};

export type Timeline = { id: number; name: string; doc: TimelineDoc; visibility: string; baked_clip: string | null; updated_at: string };

export type SourcesInfo = {
  /** terms: متنِ اصلیِ شرطِ مجوز (انگلیسی؛ اختیاری) */
  sources: { id: string; name: string; url: string; licence: string; kind: string; attribution: string; note_fa: string; terms?: string }[];
  not_included: { name: string; reason_fa: string }[];
  licences: Record<string, { label: string; commercial: boolean | null; attribution_required: boolean; url: string }>;
  upload_notice: string;
};

export type BuilderInfo = {
  bases: Model[];
  presets: Record<string, { label: string; colors: Record<string, string> }>;
  skin_tones: string[];
  material_roles: Record<string, string>;
  limits: Record<string, [number, number]>;
  pose_params: { key: string; default: number }[];
  timeline_limits: { items: number; seconds: number; keys: number };
};

export type Howto = { howto: Record<string, { title: string; steps: string[] }>; roblox_limits: Record<string, number>; formats: Record<string, string> };

/** نامِ فارسیِ دسته‌ها. */
export const CATEGORY_FA: Record<string, string> = {
  idle: "ایستاده", walk: "راه رفتن", run: "دویدن", jump: "پریدن", gesture: "اشاره و تعارف", talk: "سخن‌گفتن", present: "معرفی محصول", emotion: "احساسات",
  dance: "رقص", sit: "نشستن", sports: "ورزش", daily: "کارهای روزمره", style: "سبک‌های راه رفتن", action: "اکشن", other: "سایر",
};

/** مدت (ثانیه) ⇒ «۳٫۲ ث». */
export function fmtDur(s: number): string {
  return (s >= 10 ? s.toFixed(0) : s.toFixed(1)).replace(/\d/g, (d) => "۰۱۲۳۴۵۶۷۸۹"[Number(d)]).replace(".", "٫") + " ث";
}

/** اندازهٔ فایل ⇒ متنِ کوتاه. */
export function fmtBytes(n: number): string {
  if (n > 1048576) return (n / 1048576).toFixed(1) + " MB";
  return Math.max(1, Math.round(n / 1024)) + " KB";
}

const B = "/motionlib";

/** کلاینتِ API؛ storeId برای کارهای نوشتنی و فهرستِ فروشگاه. */
export function mlApi(storeId: string | number) {
  const S = `/stores/${storeId}/motionlib`;
  return {
    overview: () => api.get<Overview>(`${B}/`).then((r) => r.data),
    clips: (params: Record<string, string | number | undefined>) =>
      api.get<{ count: number; results: Clip[] }>(`${B}/clips/`, { params: { ...params, store: storeId } }).then((r) => r.data),
    clipData: (slug: string) => api.get(`${B}/clips/${slug}/data/`).then((r) => r.data),
    clipBvhUrl: (slug: string) => `/api/v1${B}/clips/${slug}/bvh/`,
    pose2dUrl: (slug: string, yaw = 0, fps = 12) => `/api/v1${B}/clips/${slug}/pose2d/?yaw=${yaw}&fps=${fps}`,
    models: (params: Record<string, string | undefined> = {}) =>
      api.get<{ count: number; results: Model[] }>(`${B}/models/`, { params: { ...params, store: storeId } }).then((r) => r.data),
    model: (slug: string) => api.get<Model>(`${B}/models/${slug}/`).then((r) => r.data),
    modelGlb: (slug: string) => api.get<ArrayBuffer>(`${B}/models/${slug}/glb/`, { responseType: "arraybuffer" }).then((r) => r.data),
    sources: () => api.get<SourcesInfo>(`${B}/sources/`).then((r) => r.data),
    howto: () => api.get<Howto>(`${B}/howto/`).then((r) => r.data),
    builderInfo: () => api.get<BuilderInfo>(`${B}/builder/`).then((r) => r.data),
    compose: (body: TimelineDoc) => api.post(`${B}/compose/`, body).then((r) => r.data),
    // نوشتن
    uploadClip: (file: File, p: { name?: string; category?: string; visibility?: string; rest?: string; loop?: boolean }) => {
      const f = new FormData();
      f.append("file", file);
      Object.entries(p).forEach(([k, v]) => v !== undefined && f.append(k, String(v)));
      return api.post<{ clips: Clip[]; job: Job | null; message: string }>(`${S}/clips/`, f).then((r) => r.data);
    },
    patchClip: (slug: string, body: Partial<Pick<Clip, "name_fa" | "category" | "tags" | "visibility">>) => api.patch<Clip>(`${S}/clips/${slug}/`, body).then((r) => r.data),
    deleteClip: (slug: string) => api.delete(`${S}/clips/${slug}/`),
    uploadModel: (file: File, p: { name?: string; visibility?: string; autorig?: boolean }) => {
      const f = new FormData();
      f.append("file", file);
      Object.entries(p).forEach(([k, v]) => v !== undefined && f.append(k, v === true ? "1" : v === false ? "0" : String(v)));
      return api.post<{ model: Model; job: Job | null; message: string }>(`${S}/models/`, f).then((r) => r.data);
    },
    importBlend: (file: File, p: { name?: string; visibility?: string }) => {
      const f = new FormData();
      f.append("file", file);
      Object.entries(p).forEach(([k, v]) => v !== undefined && f.append(k, v));
      return api.post<{ job: Job; message: string }>(`${S}/blend/`, f).then((r) => r.data);
    },
    patchModel: (slug: string, body: Record<string, unknown>) => api.patch<Model>(`${S}/models/${slug}/`, body).then((r) => r.data),
    deleteModel: (slug: string) => api.delete(`${S}/models/${slug}/`),
    buildModel: (body: { name: string; params: BuildParams; visibility?: string }) => api.post<Model>(`${S}/models/build/`, body).then((r) => r.data),
    timelines: () => api.get<{ results: Timeline[] }>(`${S}/timelines/`).then((r) => r.data.results),
    saveTimeline: (id: number | null, body: { name: string; doc: TimelineDoc; visibility?: string }) =>
      (id ? api.put<Timeline>(`${S}/timelines/${id}/`, body) : api.post<Timeline>(`${S}/timelines/`, body)).then((r) => r.data),
    deleteTimeline: (id: number) => api.delete(`${S}/timelines/${id}/`),
    bake: (body: { doc: TimelineDoc; name: string; category?: string; visibility?: string }) => api.post<Clip>(`${S}/bake/`, body).then((r) => r.data),
    exportJob: (body: { model: string; clips: string[]; formats: string[]; options: Record<string, unknown> }) => api.post<Job>(`${S}/exports/`, body).then((r) => r.data),
    preview: (clip: string, model = "man") => api.post<Job>(`${S}/preview/`, { clip, model }).then((r) => r.data),
    jobs: () => api.get<{ results: Job[]; node: NodeStatus }>(`${S}/jobs/`).then((r) => r.data),
    job: (id: number) => api.get<Job>(`${S}/jobs/${id}/`).then((r) => r.data),
    downloadUrl: (id: number, name: string) => `/api/v1${B}/jobs/${id}/download/${encodeURIComponent(name)}/`,
  };
}

/** دانلودِ یک فایلِ محافظت‌شده (با JWT) و ذخیره با نامِ فایل. */
export async function downloadFile(url: string, filename: string) {
  const r = await api.get<Blob>(url.replace(/^\/api\/v1/, ""), { responseType: "blob" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(r.data);
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 5000);
}
