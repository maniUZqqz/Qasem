/**
 * دسترسی به بک‌اندِ «ویدیوی سه‌بعدی» (همه زیرِ `/api/v1/up3d/`).
 * نمادهای اصلی: BASE، P، ASSET_FILE، type NewProjectBody، up3d، when()، ago()، label()، ….
 * وابسته به: api/client.ts، components/ui.tsx، features/tools/up3d/types.ts،
 * features/tools/up3d/format.ts.
 * استفاده می‌شود در: features/tools/up3d/AssetsPage.tsx، features/tools/up3d/DashboardPage.tsx،
 * features/tools/up3d/DocsPage.tsx، features/tools/up3d/JobPage.tsx و 27 فایل دیگر.
 */

import { resFa } from "./format";
import axios from "axios";

import { api, errorMessage } from "../../../api/client";
import { fa } from "../../../components/ui";
import type {
  Asset,
  AssetPack,
  PackReport,
  WorkersResponse,
  Catalog,
  Dashboard,
  EditResponse,
  Estimate,
  Issue,
  Job,
  JobKind,
  Project,
  ProjectLite,
  QualityOverride,
  SceneDoc,
  SceneResponse,
  Status,
  Template,
  TokenInfo,
  UploadResult,
  Worker,
} from "./types";

/**
 * دسترسی به بک‌اندِ «ویدیوی سه‌بعدی».
 *
 * همهٔ JSON زیرِ `/api/v1/up3d/` است و با همان `api` (JWT ِ پنل) می‌رود.
 * فایل‌هایی که مرورگر خودش بار می‌کند — ویدئو، پوستر، GLB، تصویرِ دارایی — زیرِ `/3d/` ِ جنگو/nginx
 * می‌مانند و سرآیند نمی‌خواهند؛ نشانی‌شان در خودِ JSON می‌آید (`files`, `poster`).
 */

/** جایی که index.tsx سوار می‌شود (App.tsx: `/tools/3d/*`). لینک‌های داخلی همه از همین ساخته می‌شوند. */
export const BASE = "/tools/3d";

/**
 * ثابت «P»: p.
 * کلیدها: dashboard، newProject، project، sceneEditor، jobs، job، viewer، assets، workers، docs و 1
 * مورد دیگر.
 */
export const P = {
  /**
   * متدِ شیء «P.dashboard»: داشبورد.
   * خروجی: مقدارِ BASE.
   */
  dashboard: () => BASE,
  /**
   * متدِ شیء «P.newProject»: پروژهٔ جدید.
   * خروجی: string.
   */
  newProject: () => `${BASE}/new`,
  /**
   * متدِ شیء «P.project»: پروژه.
   * ورودی: id: number | string.
   * خروجی: string.
   */
  project: (id: number | string) => `${BASE}/p/${id}`,
  /** «ویرایشگرِ آزاد» (صحنهٔ سه‌بعدی، کلید، دوربینِ آزاد) — حالتِ دیگرِ همان پروژه */
  sceneEditor: (id: number | string) => `${BASE}/p/${id}/editor`,
  /**
   * متدِ شیء «P.jobs»: کار.
   * خروجی: string.
   */
  jobs: () => `${BASE}/jobs`,
  /**
   * متدِ شیء «P.job»: کار.
   * ورودی: id: number | string.
   * خروجی: string.
   */
  job: (id: number | string) => `${BASE}/jobs/${id}`,
  /**
   * متدِ شیء «P.viewer»: viewer.
   * ورودی: id: number | string.
   * خروجی: string.
   */
  viewer: (id: number | string) => `${BASE}/jobs/${id}/viewer`,
  /**
   * متدِ شیء «P.assets»: دارایی.
   * خروجی: string.
   */
  assets: () => `${BASE}/assets`,
  /**
   * متدِ شیء «P.workers»: workers.
   * خروجی: string.
   */
  workers: () => `${BASE}/workers`,
  /**
   * متدِ شیء «P.docs»: سند.
   * خروجی: string.
   */
  docs: () => `${BASE}/docs`,
  /**
   * متدِ شیء «P.token»: توکن.
   * خروجی: string.
   */
  token: () => `${BASE}/token`,
};

/** تصویر/پیش‌نمایشِ دارایی‌ها — عمومی، زیرِ /3d/ (urls.py). */
export const ASSET_FILE = "/3d/asset-file";

/**
 * نوع داده «NewProjectBody».
 * فیلدها (4): brief، mode، template، title?.
 */
export type NewProjectBody = {
  brief: Record<string, unknown>;
  mode: "ai" | "template";
  template: string;
  title?: string;
};

/**
 * ثابت «up3d»: سه‌بعدی.
 * کلیدها: dashboard، status، templates، catalog، projects، createProject، project، deleteProject،
 * plan، scene و 23 مورد دیگر.
 */
export const up3d = {
  /**
   * متدِ شیء «up3d.dashboard»: داشبورد.
   * خروجی: نتیجهٔ api.get<Dashboard>("/up3d/das…().
   * اثر جانبی: فراخوانی GET /up3d/dashboard/.
   */
  dashboard: () => api.get<Dashboard>("/up3d/dashboard/").then((r) => r.data),
  /**
   * متدِ شیء «up3d.status»: وضعیت.
   * خروجی: نتیجهٔ api.get<Status>("/up3d/status…().
   * اثر جانبی: فراخوانی GET /up3d/status/.
   */
  status: () => api.get<Status>("/up3d/status/").then((r) => r.data),
  /**
   * متدِ شیء «up3d.templates»: قالب.
   * خروجی: نتیجهٔ api.get<Template[]>("/up3d/te…().
   * اثر جانبی: فراخوانی GET /up3d/templates/.
   */
  templates: () => api.get<Template[]>("/up3d/templates/").then((r) => r.data),
  /**
   * متدِ شیء «up3d.catalog»: کاتالوگ.
   * خروجی: نتیجهٔ api.get<Catalog>("/up3d/catal…().
   * اثر جانبی: فراخوانی GET /up3d/catalog/.
   */
  catalog: () => api.get<Catalog>("/up3d/catalog/").then((r) => r.data),

  /**
   * متدِ شیء «up3d.projects»: projects.
   * خروجی: نتیجهٔ api.get<ProjectLite[]>("/up3d…().
   * اثر جانبی: فراخوانی GET /up3d/video-projects/.
   */
  projects: () => api.get<ProjectLite[]>("/up3d/video-projects/").then((r) => r.data),
  /**
   * متدِ شیء «up3d.createProject»: ساختنِ پروژه.
   * ورودی: body: NewProjectBody.
   * خروجی: نتیجهٔ api.post<{ project: ProjectLi…().
   * اثر جانبی: فراخوانی POST /up3d/video-projects/.
   */
  createProject: (body: NewProjectBody) =>
    api.post<{ project: ProjectLite; job: Job }>("/up3d/video-projects/", body).then((r) => r.data),
  /**
   * متدِ شیء «up3d.project»: پروژه.
   * ورودی: id: number | string.
   * خروجی: نتیجهٔ api.get<Project>(`/up3d/video…().
   * اثر جانبی: فراخوانی GET /up3d/video-projects/{…}/.
   */
  project: (id: number | string) => api.get<Project>(`/up3d/video-projects/${id}/`).then((r) => r.data),
  /**
   * متدِ شیء «up3d.deleteProject»: حذفِ پروژه.
   * ورودی: id: number | string.
   * خروجی: نتیجهٔ api.delete().
   * اثر جانبی: فراخوانی DELETE /up3d/video-projects/{…}/.
   */
  deleteProject: (id: number | string) => api.delete(`/up3d/video-projects/${id}/`),
  /**
   * متدِ شیء «up3d.plan»: برنامه.
   * ورودی: id: number | string، body: { mode: "ai" | "template"; templa….
   * خروجی: نتیجهٔ api.post<Job>(`/up3d/video-pr…().
   * اثر جانبی: فراخوانی POST /up3d/video-projects/{…}/plan/.
   */
  plan: (id: number | string, body: { mode: "ai" | "template"; template?: string; brief?: Record<string, unknown> }) =>
    api.post<Job>(`/up3d/video-projects/${id}/plan/`, body).then((r) => r.data),
  /**
   * متدِ شیء «up3d.scene»: صحنه.
   * ورودی: id: number | string، version?: number.
   * خروجی: نتیجهٔ api .get<{ version: number | …().
   * اثر جانبی: فراخوانی GET /up3d/video-projects/{…}/scene/.
   */
  scene: (id: number | string, version?: number) =>
    api
      .get<{ version: number | null; document: SceneDoc | null; report: unknown }>(
        `/up3d/video-projects/${id}/scene/`,
        { params: version ? { version } : undefined },
      )
      .then((r) => r.data),
  /**
   * متدِ شیء «up3d.saveScene»: ذخیرهٔ صحنه.
   * ورودی: id: number | string، body: { document: SceneDoc; repair: boo….
   * خروجی: نتیجهٔ api.put<SceneResponse>(`/up3d…().
   * اثر جانبی: فراخوانی PUT /up3d/video-projects/{…}/scene/.
   */
  saveScene: (id: number | string, body: { document: SceneDoc; repair: boolean; source: string; note: string }) =>
    api.put<SceneResponse>(`/up3d/video-projects/${id}/scene/`, body).then((r) => r.data),
  /**
   * متدِ شیء «up3d.aiEdit»: ویرایشِ هوش مصنوعی.
   * ورودی: id: number | string، instruction: string.
   * خروجی: نتیجهٔ api.post<EditResponse>(`/up3d…().
   * اثر جانبی: فراخوانی POST /up3d/video-projects/{…}/edit/.
   */
  aiEdit: (id: number | string, instruction: string) =>
    api.post<EditResponse>(`/up3d/video-projects/${id}/edit/`, { instruction }).then((r) => r.data),
  /** preview | render | export | contact — همان نام‌های api.py */
  startJob: (id: number | string, action: "preview" | "render" | "export" | "contact", body: Record<string, unknown>) =>
    api.post<Job>(`/up3d/video-projects/${id}/${action}/`, body).then((r) => r.data),
  /**
   * متدِ شیء «up3d.validate»: اعتبارسنجی.
   * ورودی: document: SceneDoc.
   * خروجی: نتیجهٔ api.post<{ ok: boolean; error…().
   * اثر جانبی: فراخوانی POST /up3d/validate/.
   */
  validate: (document: SceneDoc) =>
    api.post<{ ok: boolean; errors: number; warnings: number; issues: Issue[] }>("/up3d/validate/", { document }).then((r) => r.data),
  /** تخمین با همان ضریبِ تنظیمِ دستی (resolution/samples/frame_step) که request_job به کار می‌برد */
  estimate: (profile: string, project: number | string, quality?: QualityOverride | null) =>
    api
      .get<Estimate>("/up3d/estimate/", {
        params: {
          profile,
          project,
          ...(quality?.resolution ? { resolution: quality.resolution } : {}),
          ...(quality?.samples ? { samples: quality.samples } : {}),
          ...(quality?.frame_step ? { frame_step: quality.frame_step } : {}),
        },
      })
      .then((r) => r.data),

  /**
   * متدِ شیء «up3d.jobs»: کار.
   * ورودی: active = false.
   * خروجی: نتیجهٔ api.get<Job[]>("/up3d/jobs/",…().
   * اثر جانبی: فراخوانی GET /up3d/jobs/.
   */
  jobs: (active = false) =>
    api.get<Job[]>("/up3d/jobs/", { params: active ? { active: 1 } : undefined }).then((r) => r.data),
  /**
   * متدِ شیء «up3d.job»: کار.
   * ورودی: id: number | string.
   * خروجی: نتیجهٔ api.get<Job>(`/up3d/jobs/${id…().
   * اثر جانبی: فراخوانی GET /up3d/jobs/{…}/.
   */
  job: (id: number | string) => api.get<Job>(`/up3d/jobs/${id}/`).then((r) => r.data),
  /**
   * متدِ شیء «up3d.cancelJob»: لغوی کار.
   * ورودی: id: number | string.
   * خروجی: نتیجهٔ api.post<Job>(`/up3d/jobs/${i…().
   * اثر جانبی: فراخوانی POST /up3d/jobs/{…}/cancel/.
   */
  cancelJob: (id: number | string) => api.post<Job>(`/up3d/jobs/${id}/cancel/`).then((r) => r.data),
  /** کارِ منتظرِ کارگرِ GPU ⇐ اجازهٔ اجرا روی کارگرِ CPU */
  allowCpu: (id: number | string) => api.post<Job>(`/up3d/jobs/${id}/allow-cpu/`).then((r) => r.data),

  /**
   * متدِ شیء «up3d.thumbnails»: thumbnails.
   * ورودی: kind: string، ids?: string[].
   * خروجی: نتیجهٔ api.post<{ queued: number; me…().
   * اثر جانبی: فراخوانی POST /up3d/assets/thumbnails/.
   */
  thumbnails: (kind: string, ids?: string[]) =>
    api.post<{ queued: number; message: string }>("/up3d/assets/thumbnails/", { kind, ids }).then((r) => r.data),

  /**
   * متدِ شیء «up3d.workers»: workers.
   * خروجی: نتیجهٔ api.get<WorkersResponse>("/up…().
   * اثر جانبی: فراخوانی GET /up3d/workers/.
   */
  workers: () => api.get<WorkersResponse>("/up3d/workers/").then((r) => r.data),
  /** «رندرِ سه‌بعدی» روی سرورِ پردازش (کشوی سرویس‌های /tools/compute): true روشن، false خاموش، null پیش‌فرض */
  setNode3d: (nodeId: number, on: boolean | null) =>
    api.post(`/compute/nodes/${nodeId}/desired/`, { services: { worker3d: on } }).then((r) => r.data),

  /**
   * متدِ شیء «up3d.packs»: packs.
   * خروجی: نتیجهٔ api .get<{ packs: AssetPack[]…().
   * اثر جانبی: فراخوانی GET /up3d/asset-packs/.
   */
  packs: () =>
    api
      .get<{ packs: AssetPack[]; problems: { file: string; error: string }[]; kinds: string[] }>("/up3d/asset-packs/")
      .then((r) => r.data),
  /** بارگذاریِ zip: وارسیِ manifest ها ⇐ نصب (dryRun: فقط وارسی) */
  uploadPack: (file: File, opts: { replace?: boolean; dryRun?: boolean; id?: string } = {}) => {
    const body = new FormData();
    body.append("file", file);
    if (opts.replace) body.append("replace", "1");
    if (opts.dryRun) body.append("dry_run", "1");
    if (opts.id) body.append("id", opts.id);
    return api.post<PackReport>("/up3d/asset-packs/", body).then((r) => r.data);
  },
  /**
   * متدِ شیء «up3d.togglePack»: تغییر وضعیتِ بسته.
   * ورودی: id: string، enabled: boolean.
   * خروجی: نتیجهٔ api.post<{ pack: AssetPack; m…().
   * اثر جانبی: فراخوانی POST /up3d/asset-packs/{…}/toggle/.
   */
  togglePack: (id: string, enabled: boolean) =>
    api.post<{ pack: AssetPack; message: string }>(`/up3d/asset-packs/${id}/toggle/`, { enabled }).then((r) => r.data),
  /**
   * متدِ شیء «up3d.deletePack»: حذفِ بسته.
   * ورودی: id: string.
   * خروجی: نتیجهٔ api.delete<{ message: string …().
   * اثر جانبی: فراخوانی DELETE /up3d/asset-packs/{…}/.
   */
  deletePack: (id: string) => api.delete<{ message: string }>(`/up3d/asset-packs/${id}/`).then((r) => r.data),
  /**
   * متدِ شیء «up3d.downloadExamplePack»: دانلودِ بستهٔ example.
   * خروجی: Promise.
   * اثر جانبی: فراخوانی GET /up3d/asset-packs/example.zip.
   */
  downloadExamplePack: async () => {
    const { data } = await api.get<Blob>("/up3d/asset-packs/example.zip", { responseType: "blob" });
    saveBlob(data, "up3d-example-pack.zip");
  },
  /**
   * متدِ شیء «up3d.addWorker»: افزودنِ worker.
   * ورودی: name: string، profiles: string[].
   * خروجی: نتیجهٔ api.post<{ worker: Worker; cr…().
   * اثر جانبی: فراخوانی POST /up3d/workers/.
   */
  addWorker: (name: string, profiles: string[]) =>
    api.post<{ worker: Worker; created: boolean; message: string }>("/up3d/workers/", { name, profiles }).then((r) => r.data),
  /**
   * متدِ شیء «up3d.toggleWorker»: تغییر وضعیتِ worker.
   * ورودی: id: number.
   * خروجی: نتیجهٔ api.post<Worker>(`/up3d/worke…().
   * اثر جانبی: فراخوانی POST /up3d/workers/{…}/toggle/.
   */
  toggleWorker: (id: number) => api.post<Worker>(`/up3d/workers/${id}/toggle/`).then((r) => r.data),
  /** فایلِ .bat و بستهٔ zip سرآیندِ JWT می‌خواهند؛ پس blob می‌گیریم و خودمان ذخیره می‌کنیم. */
  downloadBat: async (w: Worker) => {
    const { data } = await api.get<Blob>(`/up3d/workers/${w.id}/start-worker.bat`, { responseType: "blob" });
    saveBlob(data, `start-worker-${w.name}.bat`);
  },
  /**
   * متدِ شیء «up3d.downloadBundle»: دانلودِ bundle.
   * خروجی: Promise.
   * اثر جانبی: فراخوانی GET /up3d/workers/bundle.zip.
   */
  downloadBundle: async () => {
    const { data } = await api.get<Blob>("/up3d/workers/bundle.zip", { responseType: "blob" });
    saveBlob(data, "up3d-worker-bundle.zip");
  },

  /**
   * متدِ شیء «up3d.upload»: آپلود.
   * ورودی: file: File.
   * خروجی: نتیجهٔ api.post<UploadResult>("/up3d…().
   * اثر جانبی: فراخوانی POST /up3d/upload/.
   */
  upload: (file: File) => {
    const body = new FormData();
    body.append("file", file);
    return api.post<UploadResult>("/up3d/upload/", body).then((r) => r.data);
  },
  /**
   * متدِ شیء «up3d.token»: توکن.
   * خروجی: نتیجهٔ api.get<TokenInfo>("/up3d/tok…().
   * اثر جانبی: فراخوانی GET /up3d/token/.
   */
  token: () => api.get<TokenInfo>("/up3d/token/").then((r) => r.data),
};

// ───────────────────────── کمک‌ها

export { fa };

export { canRunOnCpu, dur, logFa, profileFa, qcFa, resFa, versionFa } from "./format"; // insightup(-fix): برچسبِ فارسیِ کیفیت، گزارشِ فارسی، شرطِ «اجرا روی CPU»

/** تاریخ-ساعتِ کوتاهِ فارسی. */
export function when(value: string | null | undefined): string {
  if (!value) return "—";
  return new Date(value).toLocaleString("fa-IR", { dateStyle: "short", timeStyle: "short" });
}

/** «۵ دقیقه پیش» */
export function ago(value: string | null | undefined): string {
  if (!value) return "—";
  const diff = Math.max(0, (Date.now() - new Date(value).getTime()) / 1000);
  if (diff < 60) return "لحظاتی پیش";
  if (diff < 3600) return `${fa(Math.floor(diff / 60))} دقیقه پیش`;
  if (diff < 86400) return `${fa(Math.floor(diff / 3600))} ساعت پیش`;
  return `${fa(Math.floor(diff / 86400))} روز پیش`;
}

/** نامِ فارسیِ دارایی (label از سرور؛ وگرنه name.fa/en؛ وگرنه id)؛ insightup-fix: وضوح و رقم با resFa («(720p)» ⇒ «(۷۲۰ پیکسل)»)، فقط نمایش. */
export function label(a: Asset | null | undefined): string {
  if (!a) return "—";
  return resFa(a.label || a.name?.fa || a.name?.en || a.id);
}

/**
 * تابع «desc»: desc.
 * ورودی: a: Asset | null | undefined.
 * خروجی: string.
 */
export function desc(a: Asset | null | undefined): string {
  return a?.description?.fa || "";
}

/**
 * تابع «thumbUrl»: نشانیِ بندانگشتی.
 * ورودی: kind: string، a: Asset | null | undefined.
 * خروجی: string | null.
 */
export function thumbUrl(kind: string, a: Asset | null | undefined): string | null {
  return a && a.has_thumbnail ? `${ASSET_FILE}/${kind}/${a.id}/thumbnail.jpg` : null;
}

/**
 * تابع «previewUrl»: پیش‌نمایشِ نشانی.
 * ورودی: kind: string، a: Asset | null | undefined.
 * خروجی: string | null.
 */
export function previewUrl(kind: string, a: Asset | null | undefined): string | null {
  return a && a.has_preview ? `${ASSET_FILE}/${kind}/${a.id}/preview.mp4` : null;
}

/** پیامِ خطای خوانا: `error` یا `detail` ِ سرور، وگرنه پیامِ عمومیِ client.ts */
export function errMsg(err: unknown): string {
  if (axios.isAxiosError(err)) {
    const data = err.response?.data as Record<string, unknown> | undefined;
    if (data) {
      if (typeof data.error === "string") return data.error;
      if (typeof data.detail === "string") return data.detail;
      if (Array.isArray(data) && typeof data[0] === "string") return data[0];
      const first = Object.values(data)[0];
      if (typeof first === "string") return first;
      if (Array.isArray(first) && typeof first[0] === "string") return first[0];
    }
  }
  return errorMessage(err);
}

/**
 * تابع «saveBlob»: ذخیرهٔ Blob.
 * ورودی: blob: Blob، filename: string.
 * خروجی: بدون مقدار.
 * اثر جانبی: ساخت blob URL؛ دسترسی به DOM؛ زمان‌بندی (setTimeout).
 */
export function saveBlob(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 4000);
}

/**
 * تابع «clone»: کلون.
 * ورودی: x: T.
 * خروجی: T.
 */
export function clone<T>(x: T): T {
  return JSON.parse(JSON.stringify(x)) as T;
}

/** نوعِ کار ⇐ نامِ اکشن در API (انیمیک/پیش‌نمایش ⇐ preview، بقیه ⇐ render) */
export function actionFor(kind: JobKind, profile?: string): "preview" | "render" | "export" | "contact" {
  if (kind === "render") return profile === "animatic" || profile === "preview" ? "preview" : "render";
  if (kind === "export") return "export";
  return "contact";
}
