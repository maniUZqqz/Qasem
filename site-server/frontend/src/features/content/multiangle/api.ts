/**
 * کلاینتِ API ِ چندزاویه (بک‌اند apps/multiangle).
 * نمادهای اصلی: type RunMode، type RunState، type AnglePreset، type MovePreset، type Choice، type
 * Presets، type VideoSource، type ImageSource، ….
 * وابسته به: api/client.ts.
 * استفاده می‌شود در: features/content/multiangle/MultiAnglePage.tsx.
 */

import { api } from "../../../api/client";

/** «چندزاویه» — همان شکلِ backend/apps/multiangle/views.py و services.py (run_dict، status، presets) */

export type RunMode = "virtual" | "move25d" | "selftest";

/**
 * نوع «RunState»: یکی از "QUEUED"، "RUNNING"، "INGEST"، "READY"، "FAILED"، "CANCELLED".
 */
export type RunState = "QUEUED" | "RUNNING" | "INGEST" | "READY" | "FAILED" | "CANCELLED";

/**
 * نوع داده «AnglePreset».
 * فیلدها (5): key، label، hint، needs_two، default.
 */
export type AnglePreset = { key: string; label: string; hint: string; needs_two: boolean; default: boolean };
export type MovePreset = { key: string; label: string; hint: string };
export type Choice = { key: string; label: string };

/**
 * نوع داده «Presets».
 * فیلدها (7): angles، formats، paces، rhythms، moves، limits، defaults.
 */
export type Presets = {
  angles: AnglePreset[];
  formats: Choice[];
  paces: Choice[];
  rhythms: Choice[];
  moves: MovePreset[];
  limits: { max_seconds: number; max_move_seconds: number };
  defaults: { format: string; pace: string; handheld: number; rhythm: string; amount: number; duration: number };
};

/**
 * نوع داده «VideoSource».
 * فیلدها (8): ref، title، duration، width، height، has_audio، url، source.
 */
export type VideoSource = { ref: string; title: string; duration: number; width: number; height: number; has_audio: boolean; url: string | null; source: string };

/**
 * نوع داده «ImageSource».
 * فیلدها (6): ref، title، width، height، url، source.
 */
export type ImageSource = { ref: string; title: string; width: number; height: number; url: string | null; source: string };
export type Sources = { videos: VideoSource[]; images: ImageSource[] };

/**
 * نوع داده «ModelRow».
 * فیلدها (7): key، label، state، state_label، size_mb، progress، error.
 */
export type ModelRow = {
  key: string;
  label: string;
  state: "installed" | "downloading" | "queued" | "missing" | "failed";
  state_label: string;
  size_mb: number | null;
  progress: number | null;
  error: string;
};

/**
 * نوع «SelfTestSummary» = { id: number; state: RunState; ok: boolean; at: string; checks: { name:
 * string; label: st….
 */
export type SelfTestSummary = {
  id: number;
  state: RunState;
  ok: boolean;
  at: string;
  checks: { name: string; label: string; ok: boolean; detail: string }[];
  error: string;
} | null;

/**
 * نوع داده «NodeRow».
 * فیلدها (10): name، online، gpu، ready، runtime، models، installing، message، version، selftest.
 */
export type NodeRow = {
  name: string;
  online: boolean;
  gpu: string;
  ready: { virtual: boolean; move: boolean; selftest: boolean };
  runtime: { ok: boolean | null; gpu: boolean; providers: string[]; message: string };
  models: ModelRow[];
  installing: boolean;
  message: string;
  version: string;
  selftest: SelfTestSummary;
};

/**
 * نوع داده «NodeStatus».
 * فیلدها (8): nodes، ready، online، message، needs_update، update_text، can_queue، node_online.
 */
export type NodeStatus = {
  nodes: NodeRow[];
  ready: { virtual: boolean; move: boolean };
  online: boolean;
  message: string;
  needs_update: string[];
  update_text: string;
  /** یک کار همین حالا ثبت می‌شود و در صف می‌ماند (سروری هست که چندزاویه را می‌داند یا خودش به‌روز می‌شود) */
  can_queue: boolean;
  node_online: boolean;
};

/**
 * نوع داده «Angle».
 * فیلدها (7): key، label، url، preview، upload، upscale، ref.
 */
export type Angle = { key: string; label: string; url: string | null; preview: string | null; upload: number | null; upscale: number | null; ref: string | null };

/**
 * نوع داده «Cut».
 * فیلدها (6): t، end، angle، label، reason، reason_label.
 */
export type Cut = { t: number; end: number; angle: string; label: string; reason: string; reason_label: string };

/**
 * نوع داده «Run».
 * فیلدها (27): id، mode، mode_label، state، state_label، active، title، progress، message، error،
 * created_at، source و 15 مورد دیگر.
 */
export type Run = {
  id: number;
  mode: RunMode;
  mode_label: string;
  state: RunState;
  state_label: string;
  active: boolean;
  title: string;
  progress: number;
  message: string;
  error: string;
  created_at: string;
  source: string;
  params: Record<string, unknown>;
  project_id: number | null;
  warnings: string[];
  node: { models?: Record<string, string>; model_fallback?: string[]; encoder?: string };
  thumb?: string | null;
  // فقط در جزئیات
  angles?: Angle[];
  multicam_url?: string | null;
  cuts?: Cut[];
  subject?: string;
  output?: { width: number; height: number; fps: number; duration: number } | null;
  skipped?: { key: string; label: string; why: string }[];
  move?: { url: string | null; preview: string | null; depth: string | null; label: string; safe_zoom: number | null; upload: number | null; ref: string | null } | null;
  checks?: { name: string; label: string; ok: boolean; detail: string }[];
  audio?: { pauses: number; sentences: number; beats: number; bpm: number; beat_confidence: number; cut_points: string[] } | null;
  cut_quality?: { segments: number; cuts_on_points: number; forced: number; share_on_points: number; angles_used: string[] } | null;
};

/**
 * نوع داده «Overview».
 * فیلدها (4): runs، sources، presets، status.
 */
export type Overview = { runs: Run[]; sources: Sources; presets: Presets; status: NodeStatus };

/**
 * نوع داده «VirtualBody».
 * فیلدها (8): mode، source، angles، format، pace، handheld، rhythm، multicam.
 */
export type VirtualBody = {
  mode: "virtual";
  source: string;
  angles: string[];
  format: string;
  pace: string;
  handheld: number;
  rhythm: string;
  multicam: boolean;
};

/**
 * نوع داده «MoveBody».
 * فیلدها (9): mode، source، move، amount، duration، format، ease، relief، inpaint.
 */
export type MoveBody = {
  mode: "move25d";
  source: string;
  move: string;
  amount: number;
  duration: number;
  format: string;
  ease: string;
  relief: number;
  inpaint: boolean;
};

/**
 * تابع «base»: پایه.
 * ورودی: store: string.
 * خروجی: string.
 */
const base = (store: string) => `/stores/${store}/multiangle`;

/**
 * ثابت «multiangleApi»: multiangle API.
 * کلیدها: overview، status، prepare، selftest، create، run، remove، cancel، toEditor، real.
 */
export const multiangleApi = {
  /**
   * متدِ شیء «multiangleApi.overview»: نمای کلی.
   * ورودی: store: string.
   * خروجی: نتیجهٔ api.get<Overview>(`${base(sto…().
   * اثر جانبی: فراخوانی GET {…}/.
   */
  overview: (store: string) => api.get<Overview>(`${base(store)}/`).then((r) => r.data),
  /**
   * متدِ شیء «multiangleApi.status»: وضعیت.
   * ورودی: store: string.
   * خروجی: نتیجهٔ api.get<NodeStatus>(`${base(s…().
   * اثر جانبی: فراخوانی GET {…}/status/.
   */
  status: (store: string) => api.get<NodeStatus>(`${base(store)}/status/`).then((r) => r.data),
  /**
   * متدِ شیء «multiangleApi.prepare»: آماده‌سازی.
   * ورودی: store: string.
   * خروجی: نتیجهٔ api.post<{ nodes: Record<stri…().
   * اثر جانبی: فراخوانی POST {…}/prepare/.
   */
  prepare: (store: string) => api.post<{ nodes: Record<string, string>; status: NodeStatus }>(`${base(store)}/prepare/`).then((r) => r.data),
  /**
   * متدِ شیء «multiangleApi.selftest»: selftest.
   * ورودی: store: string.
   * خروجی: نتیجهٔ api.post<{ runs: number[]; st…().
   * اثر جانبی: فراخوانی POST {…}/selftest/.
   */
  selftest: (store: string) => api.post<{ runs: number[]; status: NodeStatus }>(`${base(store)}/selftest/`).then((r) => r.data),
  /**
   * متدِ شیء «multiangleApi.create»: ساختن.
   * ورودی: store: string، body: VirtualBody | MoveBody.
   * خروجی: نتیجهٔ api.post<{ run: Run }>(`${bas…().
   * اثر جانبی: فراخوانی POST {…}/runs/.
   */
  create: (store: string, body: VirtualBody | MoveBody) => api.post<{ run: Run }>(`${base(store)}/runs/`, body).then((r) => r.data.run),
  /**
   * متدِ شیء «multiangleApi.run»: اجرای.
   * ورودی: store: string، id: number.
   * خروجی: نتیجهٔ api.get<{ run: Run }>(`${base…().
   * اثر جانبی: فراخوانی GET {…}/runs/{…}/.
   */
  run: (store: string, id: number) => api.get<{ run: Run }>(`${base(store)}/runs/${id}/`).then((r) => r.data.run),
  /**
   * متدِ شیء «multiangleApi.remove»: حذف.
   * ورودی: store: string، id: number.
   * خروجی: نتیجهٔ api.delete().
   * اثر جانبی: فراخوانی DELETE {…}/runs/{…}/.
   */
  remove: (store: string, id: number) => api.delete(`${base(store)}/runs/${id}/`),
  /**
   * متدِ شیء «multiangleApi.cancel»: لغو.
   * ورودی: store: string، id: number.
   * خروجی: نتیجهٔ api.post<{ run: Run }>(`${bas…().
   * اثر جانبی: فراخوانی POST {…}/runs/{…}/cancel/.
   */
  cancel: (store: string, id: number) => api.post<{ run: Run }>(`${base(store)}/runs/${id}/cancel/`).then((r) => r.data.run),
  /**
   * متدِ شیء «multiangleApi.toEditor»: ویرایشگرِ to.
   * ورودی: store: string، id: number.
   * خروجی: نتیجهٔ api.post<{ project_id: number…().
   * اثر جانبی: فراخوانی POST {…}/runs/{…}/editor/.
   */
  toEditor: (store: string, id: number) => api.post<{ project_id: number; run: Run }>(`${base(store)}/runs/${id}/editor/`).then((r) => r.data),
  /**
   * متدِ شیء «multiangleApi.real»: real.
   * ورودی: store: string، sources: string[]، pace: string.
   * خروجی: نتیجهٔ api.post<{ project_id: number…().
   * اثر جانبی: فراخوانی POST {…}/real/.
   */
  real: (store: string, sources: string[], pace: string) =>
    api.post<{ project_id: number; offsets: number[]; cuts: number; length: number }>(`${base(store)}/real/`, { sources, pace }).then((r) => r.data),
};

/** رنگِ هر زاویه روی نوارِ برش‌ها (از توکن‌های پنل؛ فقط ترتیب مهم است) */
export const ANGLE_COLORS: Record<string, string> = {
  wide: "#4f8cff",
  medium: "#22b07d",
  close: "#e8833a",
  two_shot: "#9b6bff",
  over_shoulder: "#e0508b",
};

/**
 * تابع «mmss»: mmss.
 * ورودی: s: number.
 * خروجی: string.
 */
export const mmss = (s: number): string => {
  const t = Math.max(0, Math.round(s));
  return `${Math.floor(t / 60)}:${String(t % 60).padStart(2, "0")}`;
};

/** نوارِ برش‌ها: هر تکه با پهنای متناسب با طولش؛ جمعِ درصدها ۱۰۰ است */
export function cutBar(cuts: Cut[]): { angle: string; label: string; left: number; width: number; t: number; end: number; reason: string }[] {
  const total = Math.max(0.001, ...cuts.map((c) => c.end));
  return cuts.map((c) => ({
    angle: c.angle,
    label: c.label,
    left: (c.t / total) * 100,
    width: Math.max(0.5, ((c.end - c.t) / total) * 100),
    t: c.t,
    end: c.end,
    reason: c.reason_label,
  }));
}

/** سنجشِ سادهٔ حالتِ دکمه‌ها برای هر حالت از «سرورِ پردازش» */
export function readiness(
  st: NodeStatus | null | undefined,
  mode: "virtual" | "move25d",
): { ok: boolean; tone: "ok" | "warn" | "info" | "bad"; text: string; queue: boolean } {
  if (!st) return { ok: false, tone: "info", text: "در حالِ بررسیِ سرورِ پردازش…", queue: false };
  const ready = mode === "virtual" ? st.ready.virtual : st.ready.move;
  if (ready && st.online) return { ok: true, tone: "ok", text: "سرورِ پردازش آماده است.", queue: true };
  // سرورِ قدیمی یا خاموش: کار ثبت می‌شود و می‌ماند؛ سرور خودش به‌روز می‌شود، پس چیزی برای مالک نیست (آبی، نه هشدار)
  const text = st.needs_update.length && st.update_text ? st.update_text : st.message;
  return { ok: false, tone: st.can_queue ? "info" : "warn", text, queue: !!st.can_queue };
}

/** عنوانِ کارتِ وضعیت */
export function nodeTitle(st: NodeStatus): string {
  if (st.ready.virtual && st.ready.move && st.online) return "سرورِ پردازش آماده است";
  if (!st.node_online && st.can_queue) return "سرورِ پردازش خاموش است";
  return "سرورِ پردازش";
}
