/**
 * کلاینتِ API ِ «طراحِ خودکار» (بک‌اند apps/photoedit/views_designer).
 * نمادهای اصلی: type DStep، type DPlan، type DQa، type DRound، type DReport، type DVariant، type
 * DAnalysis، type DAiInfo، ….
 * وابسته به: api/client.ts، features/content/photo/api.ts.
 * استفاده می‌شود در: features/content/photo/designer/BatchPanel.tsx،
 * features/content/photo/designer/DesignerPanel.tsx،
 * features/content/photo/designer/EditorSettings.tsx،
 * features/content/photo/designer/StepEditor.tsx.
 */

import { api } from "../../../../api/client";
import type { Edit, FontInfo, Params } from "../api";

/** «طراحِ خودکار» — همان شکلِ backend/apps/photoedit/views_designer.py و designer/engine.py */

export type DStep = { id: string; tool: string; on: boolean; title: string; why: string; ai?: boolean; params: Params };

/**
 * نوع داده «DPlan».
 * فیلدها (7): version، recipe، format، mood، variation، title، steps.
 */
export type DPlan = { version: number; recipe: string; format: string; mood: string; variation: number; title: string; steps: DStep[] };

/**
 * نوع داده «DQa».
 * فیلدها (4): score، issues، fixes، metrics.
 */
export type DQa = {
  score: number;
  issues: string[];
  fixes: string[];
  metrics: { min_contrast: number | null; texts: number; min_font: number | null; balance: number };
};

/**
 * نوع داده «DRound».
 * فیلدها (6): scores، mean، summary، issues، applied، accepted.
 */
export type DRound = { scores: Record<string, number>; mean: number; summary: string; issues: string[]; applied: string[]; accepted: boolean };

/**
 * نوع «DReport» = Record<string, { ok: boolean; note: string; resolved?: Record<string, unknown>;
 * deferred?….
 */
export type DReport = Record<string, { ok: boolean; note: string; resolved?: Record<string, unknown>; deferred?: boolean }>;

/**
 * نوع داده «DVariant».
 * فیلدها (18): id، index، title، recipe، canvas، palette، qa، notes، needs، rounds، score، ai_mean و
 * 6 مورد دیگر.
 */
export type DVariant = {
  id: string;
  index: number;
  title: string;
  recipe: string;
  canvas: [number, number];
  palette: Record<string, string | boolean>;
  qa: DQa;
  notes: string[];
  needs: { ai: string[]; node: string[]; manual: string[] };
  rounds: DRound[];
  score: number;
  ai_mean: number | null;
  best?: boolean;
  edited?: boolean;
  cutout?: { ok: boolean; reason?: string; method?: string } | null;
  preview: string | null;
  plan?: DPlan;
  report?: DReport;
};

/**
 * نوع داده «DAnalysis».
 * فیلدها (8): description?، palette، dominant، accent، background، subject، orientation،
 * suggested_recipe?.
 */
export type DAnalysis = {
  description?: string;
  palette: { hex: string; share: number; name: string }[];
  dominant: string;
  accent: string;
  background: { plain: boolean; color: string };
  subject: { box: number[]; method: string };
  orientation: string;
  suggested_recipe?: string;
};
export type DAiInfo = {
  enabled: boolean;
  planner: { used: boolean; label?: string; model?: string; reason?: string; notes?: string; fell_back?: boolean };
  critic: { used: boolean; rounds: number; label?: string; reason?: string };
};

/**
 * نوع داده «Design».
 * فیلدها (22): id، asset، state، state_label، active، progress، message، error، prompt، recipe،
 * format، mood و 10 مورد دیگر.
 */
export type Design = {
  id: number;
  asset: number;
  state: "QUEUED" | "RUNNING" | "READY" | "FAILED";
  state_label: string;
  active: boolean;
  progress: number;
  message: string;
  error: string;
  prompt: string;
  recipe: string;
  format: string;
  mood: string;
  quality: string;
  copy: Record<string, string>;
  analysis: Partial<DAnalysis>;
  ai: Partial<DAiInfo>;
  log: { t: string; text: string }[];
  chosen: number | null;
  project: number | null;
  edit: number | null;
  variants: DVariant[];
  created_at: string;
};

/**
 * نوع داده «DParamSpec».
 * فیلدها (8): key، type، title، default، min?، max?، options?، max_len?.
 */
export type DParamSpec = { key: string; type: string; title: string; default: unknown; min?: number | null; max?: number | null; options?: string[] | null; max_len?: number | null };

/**
 * نوع داده «DTool».
 * فیلدها (5): key، title، doc، deferred، params.
 */
export type DTool = { key: string; title: string; doc: string; deferred: boolean; params: DParamSpec[] };

/**
 * نوع داده «DesignerInfo».
 * فیلدها (11): recipes، formats، moods، quality، tools، slots، fonts، ai، has_logo، limits،
 * settings.
 */
export type DesignerInfo = {
  recipes: { key: string; title: string; help: string; format: string; fields: string[] }[];
  formats: { key: string; title: string }[];
  moods: { key: string; title: string }[];
  quality: { key: string; title: string; help: string }[];
  tools: DTool[];
  slots: { key: string; title: string }[];
  fonts: FontInfo[];
  ai: { path: "node" | "site"; first: "local" | "metis"; node_online: boolean; reason: string };
  has_logo: boolean;
  limits: { variants: number; prompt: number; batch: number; batch_ai: number };
  settings: import("./brandApi").StoreSettings;
};

/**
 * نوع داده «DesignInput».
 * فیلدها (11): asset، prompt، recipe، format، mood، quality، copy، variants، use_ai، use_brand?،
 * brand?.
 */
export type DesignInput = {
  asset: number;
  prompt: string;
  recipe: string;
  format: string;
  mood: string;
  quality: string;
  copy: Record<string, string>;
  variants: number;
  use_ai: boolean;
  use_brand?: boolean;
  brand?: Partial<import("./brandApi").Brand>;
};

/**
 * تابع «base»: پایه.
 * ورودی: store: string.
 * خروجی: string.
 */
const base = (store: string) => `/stores/${store}/photo-editor/designer`;

/**
 * ثابت «designerApi»: API طراح.
 * کلیدها: info، analyze، create، get، list، remove، rerender، apply.
 */
export const designerApi = {
  /**
   * متدِ شیء «designerApi.info»: اطلاعات.
   * ورودی: store: string.
   * خروجی: نتیجهٔ api.get<DesignerInfo>(`${base…().
   * اثر جانبی: فراخوانی GET {…}/.
   */
  info: (store: string) => api.get<DesignerInfo>(`${base(store)}/`).then((r) => r.data),
  /**
   * متدِ شیء «designerApi.analyze»: تحلیل.
   * ورودی: store: string، asset: number، prompt = "".
   * خروجی: نتیجهٔ api.post<{ analysis: DAnalysi…().
   * اثر جانبی: فراخوانی POST {…}/analyze/.
   */
  analyze: (store: string, asset: number, prompt = "") =>
    api.post<{ analysis: DAnalysis }>(`${base(store)}/analyze/`, { asset, prompt }).then((r) => r.data.analysis),
  /**
   * متدِ شیء «designerApi.create»: ساختن.
   * ورودی: store: string، body: DesignInput.
   * خروجی: نتیجهٔ api.post<{ design: Design }>(…().
   * اثر جانبی: فراخوانی POST {…}/designs/.
   */
  create: (store: string, body: DesignInput) => api.post<{ design: Design }>(`${base(store)}/designs/`, body).then((r) => r.data.design),
  /**
   * متدِ شیء «designerApi.get»: دریافت.
   * ورودی: store: string، id: number.
   * خروجی: نتیجهٔ api.get<{ design: Design }>(`…().
   * اثر جانبی: فراخوانی GET {…}/designs/{…}/.
   */
  get: (store: string, id: number) => api.get<{ design: Design }>(`${base(store)}/designs/${id}/`).then((r) => r.data.design),
  /**
   * متدِ شیء «designerApi.list»: فهرست.
   * ورودی: store: string، asset: number.
   * خروجی: نتیجهٔ api.get<{ designs: Design[] }…().
   * اثر جانبی: فراخوانی GET {…}/designs/.
   */
  list: (store: string, asset: number) =>
    api.get<{ designs: Design[] }>(`${base(store)}/designs/`, { params: { asset } }).then((r) => r.data.designs),
  /**
   * متدِ شیء «designerApi.remove»: حذف.
   * ورودی: store: string، id: number.
   * خروجی: نتیجهٔ api.delete().
   * اثر جانبی: فراخوانی DELETE {…}/designs/{…}/.
   */
  remove: (store: string, id: number) => api.delete(`${base(store)}/designs/${id}/`),
  /**
   * متدِ شیء «designerApi.rerender»: rerender.
   * ورودی: store: string، id: number، variant: number، plan: DPlan.
   * خروجی: نتیجهٔ api.post<{ variant: DVariant …().
   * اثر جانبی: فراخوانی POST {…}/designs/{…}/rerender/.
   */
  rerender: (store: string, id: number, variant: number, plan: DPlan) =>
    api.post<{ variant: DVariant }>(`${base(store)}/designs/${id}/rerender/`, { variant, plan }).then((r) => r.data.variant),
  /**
   * متدِ شیء «designerApi.apply»: اعمال.
   * ورودی: store: string، id: number، variant: number.
   * خروجی: نتیجهٔ api.post<{ project: number; e…().
   * اثر جانبی: فراخوانی POST {…}/designs/{…}/apply/.
   */
  apply: (store: string, id: number, variant: number) =>
    api.post<{ project: number; edit: Edit; design: Design }>(`${base(store)}/designs/${id}/apply/`, { variant }).then((r) => r.data),
};
