/**
 * API ِ تدوینِ خودکار: مکث‌ها و اندازه‌ها (`fetchSilences`، `saveSilenceAnswers`).
 * نمادهای اصلی: type SilenceReviewData، fetchSilences()، saveSilenceAnswers()، openQuestions()، type
 * SizeInfo، fetchSizes()، type SizeJob، makeSizes()، ….
 * وابسته به: api/client.ts، features/content/video/autoedit/CaptionMode.tsx،
 * features/content/video/autoedit/SpeechLanguage.tsx،
 * features/content/video/autoedit/CaptionLook.tsx، features/content/video/autoedit/logic.ts.
 * استفاده می‌شود در: features/content/video/VideoModes.tsx،
 * features/content/video/autoedit/LookCompare.tsx،
 * features/content/video/autoedit/SilenceReview.tsx، features/content/video/autoedit/SizesPanel.tsx.
 */

import { api } from "../../../../api/client";
import type { CaptionMode } from "./CaptionMode";
import type { SpeechLang } from "./SpeechLanguage";
import type { CaptionLook } from "./CaptionLook";
import type { SilenceAction, SilenceRow } from "./logic";

/** API ِ «تدوینِ خودکار» (backend/apps/content/views_autoedit.py) */

export type SilenceReviewData = {
  ref: string;
  title: string;
  duration: number;
  url: string | null;
  silences: SilenceRow[];
  questions: SilenceRow[];
  counts: Partial<Record<SilenceAction, number>>;
  removed_seconds: number;
  answered: number;
  pending: number;
  /** ready = کلمه‌ها شناخته شده · waiting = سرورِ پردازش خاموش است و کار در صف می‌ماند · off = تشخیصِ گفتار نیست · later = هنوز اجرا نشده */
  words: "ready" | "waiting" | "off" | "later";
  note: string;
  has_picture: boolean;
};

/**
 * تابع «fetchSilences»: واکشیِ silences.
 * ورودی: storeId: string، ref: string.
 * خروجی: Promise ⇐ Promise<SilenceReviewData>.
 * اثر جانبی: فراخوانی GET /stores/{…}/autoedit/silences/.
 */
export async function fetchSilences(storeId: string, ref: string): Promise<SilenceReviewData> {
  const { data } = await api.get<SilenceReviewData>(`/stores/${storeId}/autoedit/silences/`, { params: { ref } });
  return data;
}

/**
 * تابع «saveSilenceAnswers»: ذخیرهٔ answers سکوت.
 * ورودی: storeId: string، ref: string، answers: { start: number; end: number; act…، fallback?:
 * SilenceAction | "suggest".
 * خروجی: Promise ⇐ Promise<SilenceReviewData>.
 * اثر جانبی: فراخوانی POST /stores/{…}/autoedit/silences/.
 */
export async function saveSilenceAnswers(
  storeId: string,
  ref: string,
  answers: { start: number; end: number; action: SilenceAction }[],
  fallback?: SilenceAction | "suggest",
): Promise<SilenceReviewData> {
  const { data } = await api.post<SilenceReviewData>(`/stores/${storeId}/autoedit/silences/`, { ref, answers, ...(fallback ? { default: fallback } : {}) });
  return data;
}

/** چند پرسشِ بی‌پاسخ هست؟ (هرگز خطا نمی‌دهد: اگر نشد، ۰ — تدوین بدونِ پرسش ادامه پیدا می‌کند) */
export async function openQuestions(storeId: string, ref: string): Promise<number> {
  try {
    const d = await fetchSilences(storeId, ref);
    return d.questions.length;
  } catch {
    return 0;
  }
}

/**
 * نوع داده «SizeInfo».
 * فیلدها (9): key، title، network، aspect، width، height، max_seconds، zone، export.
 */
export type SizeInfo = { key: string; title: string; network: string; aspect: string; width: number; height: number; max_seconds: number | null; zone: string; export: string };

/**
 * تابع «fetchSizes»: واکشیِ اندازه.
 * ورودی: storeId: string.
 * خروجی: Promise ⇐ Promise<{ sizes: SizeInfo[]; default: string[] }>.
 * اثر جانبی: فراخوانی GET /stores/{…}/autoedit/sizes/.
 */
export async function fetchSizes(storeId: string): Promise<{ sizes: SizeInfo[]; default: string[] }> {
  const { data } = await api.get<{ sizes: SizeInfo[]; default: string[] }>(`/stores/${storeId}/autoedit/sizes/`);
  return data;
}

/**
 * نوع داده «SizeJob».
 * فیلدها (5): size، title، project_id، job_id، notes.
 */
export type SizeJob = { size: string; title: string; project_id: number; job_id: number; notes: string[] };

/**
 * تابع «makeSizes»: ساختنِ اندازه.
 * ورودی: storeId: string، projectId: number، sizes: string[]، captions?: CaptionMode.
 * خروجی: Promise ⇐ Promise<{ jobs: SizeJob[]; skipped: { size: strin….
 * اثر جانبی: فراخوانی POST /stores/{…}/editor/projects/{…}/sizes/.
 */
export async function makeSizes(storeId: string, projectId: number, sizes: string[], captions?: CaptionMode): Promise<{ jobs: SizeJob[]; skipped: { size: string; title: string; reason: string }[] }> {
  const { data } = await api.post(`/stores/${storeId}/editor/projects/${projectId}/sizes/`, { sizes, ...(captions ? { captions } : {}) });
  return data;
}

/**
 * تابع «startPolish»: شروعِ polish.
 * ورودی: storeId: string، uploadId: number، opts?: { platform?: string; wait_for_wor….
 * خروجی: Promise ⇐ Promise<{ job_id: number }>.
 * اثر جانبی: فراخوانی POST /stores/{…}/videos/{…}/autoedit/.
 */
export async function startPolish(storeId: string, uploadId: number, opts: { platform?: string; wait_for_words?: boolean; deliver?: boolean; sizes?: string[]; captions?: CaptionMode; language?: SpeechLang; caption_style?: CaptionLook } = {}): Promise<{ job_id: number }> {
  const { data } = await api.post<{ job_id: number }>(`/stores/${storeId}/videos/${uploadId}/autoedit/`, opts);
  return data;
}

/**
 * نوع داده «LookPreview».
 * فیلدها (9): ref، t، duration?، auto_t?، changed، before، after، note، report.
 */
export type LookPreview = { ref: string; t: number; duration?: number; auto_t?: boolean; changed: boolean; before: string; after: string; note: string; report: { what?: string; from?: number; to?: number; note?: string }[] };

/** قبل/بعدِ نور و رنگِ خودکارِ یک لحظه از ویدیو (چیزی ذخیره نمی‌شود) */
export async function fetchLookPreview(storeId: string, ref: string, t?: number): Promise<LookPreview> {
  const { data } = await api.get<LookPreview>(`/stores/${storeId}/autoedit/look-preview/`, { params: { ref, ...(t === undefined ? {} : { t }) } });
  return data;
}
