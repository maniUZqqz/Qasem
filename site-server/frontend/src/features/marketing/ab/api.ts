/**
 * کلاینتِ API ِ «آزمایش A/B» پنل: ساخت، ویرایش، حذف، شروع/توقف و گزارشِ نتیجه (`/api/v1/insight/ab/…`، فقط کارکنان).
 * نمادهای اصلی: abMeta()، listExperiments()، createExperiment()، updateExperiment()، deleteExperiment()، startExperiment()،
 * stopExperiment()، experimentReport().
 * وابسته به: api/client.ts، features/marketing/ab/model.ts. استفاده می‌شود در: features/marketing/ab/AbTestsPage.tsx.
 */
import { api } from "../../../api/client";
import type { Experiment, Meta, Report, draftToPayload } from "./model";

/** پیشوندِ مسیرِ API ِ A/B (زیرِ `/api/v1`ِ کلاینت). */
const BASE = "/insight/ab";

/** بدنهٔ ساخت/ویرایش (خروجیِ `draftToPayload`). */
export type Payload = ReturnType<typeof draftToPayload>;

/** گزینه‌های فرم (رویدادهای هدف، سایت‌های منتشرشده). */
export const abMeta = () => api.get<Meta>(`${BASE}/meta/`).then((r) => r.data);
/** فهرستِ آزمایش‌ها، تازه‌ترین اول. */
export const listExperiments = () => api.get<Experiment[]>(`${BASE}/experiments/`).then((r) => r.data);
/** ساختِ آزمایشِ پیش‌نویس. */
export const createExperiment = (body: Payload) => api.post<Experiment>(`${BASE}/experiments/`, body).then((r) => r.data);
/** ویرایش (نسخه‌ها فقط وقتی آزمایش در حال اجرا نیست). */
export const updateExperiment = (id: number, body: Partial<Payload>) => api.patch<Experiment>(`${BASE}/experiments/${id}/`, body).then((r) => r.data);
/** حذفِ آزمایش (در حال اجرا ممنوع). */
export const deleteExperiment = (id: number) => api.delete(`${BASE}/experiments/${id}/`).then(() => undefined);
/** شروعِ آزمایش. */
export const startExperiment = (id: number) => api.post<Experiment>(`${BASE}/experiments/${id}/start/`).then((r) => r.data);
/** توقفِ آزمایش. */
export const stopExperiment = (id: number) => api.post<Experiment>(`${BASE}/experiments/${id}/stop/`).then((r) => r.data);
/** نتیجهٔ آزمایش: ردیفِ هر نسخه و جملهٔ فارسیِ برنده. */
export const experimentReport = (id: number) => api.get<Report>(`${BASE}/experiments/${id}/report/`).then((r) => r.data);
