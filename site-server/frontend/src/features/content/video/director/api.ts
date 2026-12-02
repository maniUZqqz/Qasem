/**
 * کلاینتِ API ِ «کارگردان» (بک‌اند apps/content).
 * نمادهای اصلی: type ParamSpec، type ToolSpec، type EditorSettings، type DraftRow، type
 * DirectorCatalogue، type PlanStep، type CritiqueItem، type Critique، ….
 * وابسته به: api/client.ts، types.ts.
 * استفاده می‌شود در: features/content/video/director/DraftsList.tsx،
 * features/content/video/director/EditorSettings.tsx،
 * features/content/video/director/VideoDirector.tsx،
 * features/content/video/manual/VideoWorkspace.tsx.
 */

import { api } from "../../../../api/client";
import type { Job } from "../../../../types";

/** API ِ «کارگردان» (backend/apps/content/views_director.py) */
const base = (store: string) => `/stores/${store}/editor/director`;

/**
 * نوع داده «ParamSpec».
 * فیلدها (9): name، title، kind، required?، default?، min?، max?، choices?، unit?.
 */
export type ParamSpec = {
  name: string;
  title: string;
  kind: "num" | "int" | "bool" | "choice" | "text" | "ref" | "clip" | "list";
  required?: boolean;
  default?: number | string | boolean;
  min?: number;
  max?: number;
  choices?: string[];
  unit?: string;
};

/**
 * نوع داده «ToolSpec».
 * فیلدها (5): tool، title، group، does، params.
 */
export type ToolSpec = { tool: string; title: string; group: string; does: string; params: ParamSpec[] };

/** تنظیماتِ ویرایشگر برای هر فروشگاه: تیکِ «کمکِ هوش مصنوعی» از چه حالتی شروع شود و پیش‌نویس‌های بازنشده چند روز بمانند */
export type EditorSettings = { ai_default: boolean; draft_days: number; min_days: number; max_days: number; max_drafts: number; min_drafts: number; max_drafts_limit: number; cost_note: string };

/** نتیجهٔ ذخیره‌شدهٔ یک «بساز» که هنوز کسی بازش نکرده (سبک؛ با باز کردن در تدوینِ دستی پروژهٔ واقعی می‌شود) */
export type DraftRow = { id: number; key: string; title: string; score: number; length: number; run: string; created_at: string; expires_at: string; days_left: number | null; project_id: number | null; prompt: string };

/**
 * نوع داده «DirectorCatalogue».
 * فیلدها (9): tools، recipes، variants، platforms، safe_zones، caption_styles، captions، ai،
 * settings.
 */
export type DirectorCatalogue = {
  tools: ToolSpec[];
  recipes: { key: string; title: string; hint: string }[];
  variants: { key: string; title: string }[];
  platforms: { key: string; title: string; preset: string; target: number; max: number }[];
  safe_zones: { key: string; title: string; hint: string; margins: { top: number; bottom: number; left: number; right: number } }[];
  caption_styles: { key: string; title: string }[];
  captions: { node: boolean; local: boolean; ok: boolean; message: string };
  ai: { node: boolean; node_message: string };
  settings: EditorSettings;
};

/**
 * نوع داده «PlanStep».
 * فیلدها (13): id، tool، title، text، group?، why?، params، on?، round?، ok?، skipped?، message? و 1
 * مورد دیگر.
 */
export type PlanStep = {
  id: string;
  tool: string;
  title: string;
  text: string;
  group?: string;
  why?: string;
  params: Record<string, unknown>;
  on?: boolean;
  round?: number;
  ok?: boolean;
  skipped?: boolean;
  message?: string;
  notes?: string[];
};

/**
 * نوع داده «CritiqueItem».
 * فیلدها (5): key، title، ok، severity، detail.
 */
export type CritiqueItem = { key: string; title: string; ok: boolean; severity: "info" | "warn" | "bad"; detail: string };

/**
 * نوع داده «Critique».
 * فیلدها (4): score، summary، items، vision?.
 */
export type Critique = {
  score: number;
  summary: string;
  items: CritiqueItem[];
  vision?: { scores?: Record<string, number>; issues?: { frame?: number; what?: string; fix?: string }[]; verdict?: string; via?: string } | null;
};

/**
 * نوع داده «DirectorVariant».
 * فیلدها (10): key، title، draft_id، project_id، score، rounds، ai_steps، plan، critique، problems?.
 */
export type DirectorVariant = {
  key: string;
  title: string;
  /** پیش‌نویسی که این نسخه در آن ذخیره شده؛ با باز کردن در تدوینِ دستی پروژه می‌شود */
  draft_id: number | null;
  project_id: number | null;
  score: number;
  rounds: number;
  ai_steps: number;
  plan: PlanStep[];
  critique: Critique;
  problems?: string[];
};

/**
 * نوع داده «DirectorAi».
 * فیلدها (9): asked، ok، enabled?، via، model، error، error_code، used_for_steps?، needed_for?.
 */
export type DirectorAi = { asked: boolean; ok: boolean; enabled?: boolean; via: string; model: string; error: string; error_code: string; used_for_steps?: boolean; needed_for?: string[] };

/**
 * نوع داده «DirectorResult».
 * فیلدها (13): run، kind، brief، platform?، recipe_title?، ai، degraded، primary، analysis، drafts،
 * draft_days، preview و 1 مورد دیگر.
 */
export type DirectorResult = {
  run: string;
  kind: "run" | "rerun";
  brief: Record<string, unknown> & { recipe?: string; platform?: string; duration?: number; title?: string; cta?: string; pace?: string };
  platform?: string;
  recipe_title?: string;
  ai: DirectorAi;
  degraded: string[];
  primary: string;
  analysis: { has_speech?: boolean; has_words?: boolean; music?: string };
  drafts: { key: string; id: number; title: string; score: number; length: number }[];
  draft_days: number;
  preview: { url?: string; seconds?: number } | null;
  variants: DirectorVariant[];
};

export type RunBody = {
  prompt: string;
  refs: string[];
  options: { variants?: number; rounds?: number; use_ai?: boolean; preview?: boolean; music_ref?: string; override?: Record<string, unknown> };
};

/**
 * ثابت «directorApi»: API کارگردان.
 * کلیدها: catalogue، run، rerun، drafts، openDraft، deleteDraft، settings، saveSettings، job.
 */
export const directorApi = {
  /**
   * متدِ شیء «directorApi.catalogue»: کاتالوگ.
   * ورودی: store: string.
   * خروجی: نتیجهٔ api.get<DirectorCatalogue>(`$…().
   * اثر جانبی: فراخوانی GET {…}/catalogue/.
   */
  catalogue: (store: string) => api.get<DirectorCatalogue>(`${base(store)}/catalogue/`).then((r) => r.data),
  /**
   * متدِ شیء «directorApi.run»: اجرای.
   * ورودی: store: string، body: RunBody.
   * خروجی: نتیجهٔ api.post<{ job_id: number }>(…().
   * اثر جانبی: فراخوانی POST {…}/run/.
   */
  run: (store: string, body: RunBody) => api.post<{ job_id: number }>(`${base(store)}/run/`, body).then((r) => r.data),
  /**
   * متدِ شیء «directorApi.rerun»: rerun.
   * ورودی: store: string، body: { brief: unknown; steps: unknown[….
   * خروجی: نتیجهٔ api.post<{ job_id: number }>(…().
   * اثر جانبی: فراخوانی POST {…}/rerun/.
   */
  rerun: (store: string, body: { brief: unknown; steps: unknown[]; refs: string[]; variant: string; draft_id: number | null }) =>
    api.post<{ job_id: number }>(`${base(store)}/rerun/`, body).then((r) => r.data),
  /**
   * متدِ شیء «directorApi.drafts»: drafts.
   * ورودی: store: string.
   * خروجی: نتیجهٔ api.get<{ drafts: DraftRow[];…().
   * اثر جانبی: فراخوانی GET {…}/drafts/.
   */
  drafts: (store: string) => api.get<{ drafts: DraftRow[]; draft_days: number; max_drafts: number }>(`${base(store)}/drafts/`).then((r) => r.data),
  /**
   * متدِ شیء «directorApi.openDraft»: بازکردنِ پیش‌نویس.
   * ورودی: store: string، id: number.
   * خروجی: نتیجهٔ api.post<{ project_id: number…().
   * اثر جانبی: فراخوانی POST {…}/drafts/{…}/open/.
   */
  openDraft: (store: string, id: number) => api.post<{ project_id: number; title: string }>(`${base(store)}/drafts/${id}/open/`).then((r) => r.data),
  /**
   * متدِ شیء «directorApi.deleteDraft»: حذفِ پیش‌نویس.
   * ورودی: store: string، id: number.
   * خروجی: نتیجهٔ api.delete(`${base(store)}/dr…().
   * اثر جانبی: فراخوانی DELETE {…}/drafts/{…}/.
   */
  deleteDraft: (store: string, id: number) => api.delete(`${base(store)}/drafts/${id}/`).then(() => undefined),
  /**
   * متدِ شیء «directorApi.settings»: تنظیمات.
   * ورودی: store: string.
   * خروجی: نتیجهٔ api.get<EditorSettings>(`/sto…().
   * اثر جانبی: فراخوانی GET /stores/{…}/editor/settings/.
   */
  settings: (store: string) => api.get<EditorSettings>(`/stores/${store}/editor/settings/`).then((r) => r.data),
  /**
   * متدِ شیء «directorApi.saveSettings»: ذخیرهٔ تنظیمات.
   * ورودی: store: string، body: Partial<Pick<EditorSettings, "ai_….
   * خروجی: نتیجهٔ api.put<EditorSettings>(`/sto…().
   * اثر جانبی: فراخوانی PUT /stores/{…}/editor/settings/.
   */
  saveSettings: (store: string, body: Partial<Pick<EditorSettings, "ai_default" | "draft_days" | "max_drafts">>) => api.put<EditorSettings>(`/stores/${store}/editor/settings/`, body).then((r) => r.data),
  /**
   * متدِ شیء «directorApi.job»: کار.
   * ورودی: id: number.
   * خروجی: نتیجهٔ api.get<Job>(`/jobs/${id}/`).…().
   * اثر جانبی: فراخوانی GET /jobs/{…}/.
   */
  job: (id: number) => api.get<Job>(`/jobs/${id}/`).then((r) => r.data),
};
