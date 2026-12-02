/**
 * فراخوانیِ API ِ بازکادربندیِ هوشمند (`/stores/{id}/editor/reframe/`).
 * نمادهای اصلی: type ReframeAspect، type ReframeEngine، type ReframeRequest، type ReframeResult،
 * REFRAME_TARGETS، ENGINE_FA، reframeApi، detectScenes().
 * وابسته به: api/client.ts، features/content/video/manual/model.ts.
 * استفاده می‌شود در: features/content/video/manual/AutoReframe.tsx،
 * features/content/video/manual/VideoWorkspace.tsx.
 */

import { api } from "../../../../api/client";
import type { Reframe } from "./model";

/** نسبتِ مقصد: نام‌های آماده یا عددِ عرض/ارتفاع */
export type ReframeAspect = "9:16" | "1:1" | "4:5" | "16:9" | "3:4" | number;

/**
 * نوع «ReframeEngine»: یکی از "face"، "motion"، "center".
 */
export type ReframeEngine = "face" | "motion" | "center";

/**
 * نوع داده «ReframeRequest».
 * فیلدها (7): ref، start، end، aspect، follow?، zoom?، speed?.
 */
export type ReframeRequest = {
  ref: string;
  /** ثانیه‌های «منبع» (نه تایم‌لاین) */
  start: number;
  end: number;
  aspect: ReframeAspect;
  follow?: "auto" | "center";
  /** ≥ ۱؛ بیشتر = نزدیک‌تر به سوژه */
  zoom?: number;
  /** سرعتِ قطعه: زمانِ کلیدها به ثانیهٔ تایم‌لاین برمی‌گردد */
  speed?: number;
};

/**
 * نوع داده «ReframeResult».
 * فیلدها (4): reframe، engine، samples، notes.
 */
export type ReframeResult = { reframe: Reframe; engine: ReframeEngine; samples: number; notes: string[] };

/** نسبت‌هایی که رابط پیشنهاد می‌دهد (کلید = همان رشتهٔ API) */
export const REFRAME_TARGETS: { key: Exclude<ReframeAspect, number>; title: string }[] = [
  { key: "9:16", title: "۹:۱۶" },
  { key: "1:1", title: "۱:۱" },
  { key: "4:5", title: "۴:۵" },
  { key: "16:9", title: "۱۶:۹" },
];

/** سوژه‌ای که پنجره دنبالش رفته، به فارسی */
export const ENGINE_FA: Record<ReframeEngine, string> = { face: "چهره", motion: "حرکت", center: "وسطِ قاب" };

/**
 * ثابت «reframeApi»: API بازکادربندی.
 * کلیدها: run.
 */
export const reframeApi = {
  /** پیشنهادِ پنجرهٔ برش با دنبال‌کردنِ سوژه (هم‌گام، تا حدودِ ۲۰ ثانیه) */
  run: (store: string, body: ReframeRequest) =>
    api.post<ReframeResult>(`/stores/${store}/editor/reframe/`, body, { timeout: 90_000 }).then((r) => r.data),
};

/** برش‌های (تغییرِ نما) یک ویدیو، به ثانیهٔ خودِ فایل */
export async function detectScenes(storeId: string, ref: string, start: number, end: number, sensitivity: "low" | "normal" | "high" = "normal"): Promise<{ cuts: number[]; threshold: number; scanned: number }> {
  const { data } = await api.post(`/stores/${storeId}/editor/scenes/`, { ref, start, end, sensitivity });
  return data;
}
