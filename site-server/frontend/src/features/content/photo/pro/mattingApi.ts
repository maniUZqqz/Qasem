/**
 * حذفِ پس‌زمینه با چند مدل: وضعیت و اجرا (`mattingApi`).
 * نمادهای اصلی: type MattingRow، type MattingStatus، type MattingJob، mattingApi.
 * وابسته به: api/client.ts، features/content/photo/api.ts.
 * استفاده می‌شود در: features/content/photo/pro/menu/MattingDialog.tsx.
 */

import { api } from "../../../../api/client";
import type { Asset } from "../api";

/** حذفِ پس‌زمینه با چند مدل — backend/apps/photoedit/views_matting.py (دورِ ۸) */

export type MattingRow = {
  id: "rvm" | "u2netp" | "isnet" | "birefnet-lite";
  where: "site" | "node";
  title: string;
  hint: string;
  size_mb: number;
  state: "installed" | "downloading" | "queued" | "missing" | "failed";
  state_fa: string;
  installed_on: string[];
  progress: number | null;
  error: string;
};

/**
 * نوع داده «MattingStatus».
 * فیلدها (8): models، node_known، node_online، runtime، default، needs_update?، update_text?،
 * message?.
 */
export type MattingStatus = {
  models: MattingRow[]; node_known: boolean; node_online: boolean; runtime: { ok?: boolean; message?: string } | null; default: string;
  /** سرورِ پردازشی که نرم‌افزارش قدیمی است (باید ۲٫۷ شود) و متنِ راهنمای به‌روزرسانی */
  needs_update?: string[]; update_text?: string; message?: string;
};

/**
 * نوع داده «MattingJob».
 * فیلدها (9): uid، model، state، message، progress?، seconds?، device?، node?، url?.
 */
export type MattingJob = {
  uid: string;
  model: string;
  state: "queued" | "running" | "ready" | "failed" | "cancelled";
  message: string;
  progress?: number;
  seconds?: number | null;
  device?: string;
  node?: string;
  url?: string;
};

/**
 * تابع «base»: پایه.
 * ورودی: store: string.
 * خروجی: string.
 */
const base = (store: string) => `/stores/${store}/photo-editor/matting`;

/**
 * ثابت «mattingApi»: API جداسازی پس‌زمینه.
 * کلیدها: status، run، jobs، apply، blobUrl.
 */
export const mattingApi = {
  /**
   * متدِ شیء «mattingApi.status»: وضعیت.
   * ورودی: store: string.
   * خروجی: نتیجهٔ api.get<MattingStatus>(`${bas…().
   * اثر جانبی: فراخوانی GET {…}/.
   */
  status: (store: string) => api.get<MattingStatus>(`${base(store)}/`).then((r) => r.data),
  /**
   * متدِ شیء «mattingApi.run»: اجرای.
   * ورودی: store: string، asset: number، models: string[].
   * خروجی: نتیجهٔ api.post<{ jobs: MattingJob[]…().
   * اثر جانبی: فراخوانی POST {…}/run/.
   */
  run: (store: string, asset: number, models: string[]) =>
    api.post<{ jobs: MattingJob[]; skipped: { model: string; message: string }[] }>(`${base(store)}/run/`, { asset, models }).then((r) => r.data),
  /**
   * متدِ شیء «mattingApi.jobs»: کار.
   * ورودی: store: string، uids: string[].
   * خروجی: نتیجهٔ api.get<{ jobs: MattingJob[];…().
   * اثر جانبی: فراخوانی GET {…}/jobs/.
   */
  jobs: (store: string, uids: string[]) =>
    api.get<{ jobs: MattingJob[]; node_online: boolean }>(`${base(store)}/jobs/`, { params: { uids: uids.join(",") } }).then((r) => r.data),
  /**
   * متدِ شیء «mattingApi.apply»: اعمال.
   * ورودی: store: string، asset: number، model: string، uid?: string.
   * خروجی: نتیجهٔ api.post<{ asset: Asset }>(`$…().
   * اثر جانبی: فراخوانی POST {…}/apply/.
   */
  apply: (store: string, asset: number, model: string, uid?: string) =>
    api.post<{ asset: Asset }>(`${base(store)}/apply/`, { asset, model, uid: uid ?? "" }).then((r) => r.data.asset),
  /** تصویرِ نتیجه (نیازمندِ ورود است؛ <img> هدرِ ورود نمی‌فرستد ⇒ blob می‌گیریم). url نسبت به baseURL ِ api است. */
  blobUrl: (url: string) => api.get<Blob>(url, { responseType: "blob" }).then((r) => URL.createObjectURL(r.data)),
};
