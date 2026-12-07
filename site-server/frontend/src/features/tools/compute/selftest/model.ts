/**
 * نوع‌ها و واژه‌های فارسیِ صفحهٔ آزمونِ خودکار.
 * نمادهای اصلی: type Tone، type TestState، type GpuSample، type TestResult، type RunSummary، type
 * RequeueInfo، type Run، type BootItem، ….
 * وابسته به: features/tools/compute/queue/model.ts.
 * استفاده می‌شود در: features/tools/compute/queue/DeviceInfo.tsx،
 * features/tools/compute/selftest/index.tsx.
 */

/**
 * «آزمونِ خودکارِ سرورِ پردازش» — نوع‌ها و واژه‌های فارسیِ صفحه (۱۴۰۵/۰۸/۲۱).
 * داده از GET /compute/selftests/ می‌آید (backend/apps/compute/views_platform.py).
 */
import type { QueueOutput } from "../queue/model";

/**
 * نوع «Tone»: یکی از "neutral"، "brand"، "ok"، "warn"، "bad"، "info".
 */
export type Tone = "neutral" | "brand" | "ok" | "warn" | "bad" | "info";

/**
 * نوع «TestState»: یکی از "PENDING"، "WAITING"، "QUEUED"، "RUNNING"، "PASSED"، "FAILED"، "SKIPPED".
 */
export type TestState = "PENDING" | "WAITING" | "QUEUED" | "RUNNING" | "PASSED" | "FAILED" | "SKIPPED";

/**
 * نوع داده «GpuSample».
 * فیلدها (5): util_avg?، util_max?، vram_max_mb?، vram_total_mb?، temp_max_c?.
 */
export type GpuSample = {
  util_avg?: number;
  util_max?: number;
  vram_max_mb?: number;
  vram_total_mb?: number;
  temp_max_c?: number;
};

/**
 * نوع داده «TestResult».
 * فیلدها (17): key، label، group، state، state_label، optional، detail، device، warning، seconds،
 * artifacts، extra و 5 مورد دیگر.
 */
export type TestResult = {
  key: string;
  label: string;
  group: string;
  state: TestState;
  state_label: string;
  optional: boolean;
  detail: string;
  device: string;
  warning: string;
  seconds: number | null;
  artifacts: QueueOutput[];
  extra: { gpu?: GpuSample; tokens_per_s?: number; before?: string; after?: string; action?: string; audio_seconds?: number };
  job: string;
  describe: string;
  deep: boolean;
  started: string | null;
  finished: string | null;
};

/**
 * نوع داده «RunSummary».
 * فیلدها (8): total، passed، failed، skipped، pending، required_failed، ok، warnings.
 */
export type RunSummary = {
  total: number;
  passed: number;
  failed: number;
  skipped: number;
  pending: number;
  required_failed: number;
  ok: boolean;
  warnings: number;
};

/**
 * نوع داده «RequeueInfo».
 * فیلدها (4): retried?، skipped?، errors?، kinds?.
 */
export type RequeueInfo = { retried?: number; skipped?: number; errors?: string[]; kinds?: string[] };

/**
 * نوع داده «Run».
 * فیلدها (17): id، node، node_id، trigger، state، state_label، by، agent_version، code_id، created،
 * finished، note و 5 مورد دیگر.
 */
export type Run = {
  id: number;
  node: string;
  node_id: number;
  trigger: string;
  state: "RUNNING" | "FINISHED" | "ABORTED";
  state_label: string;
  by: string;
  agent_version: string;
  code_id: string;
  created: string;
  finished: string | null;
  note: string;
  requeued: Record<string, RequeueInfo>;
  summary: RunSummary;
  node_online: boolean;
  node_agent: string | null;
  results?: TestResult[];
};

/**
 * نوع داده «BootItem».
 * فیلدها (9): id، type، title، state، progress، detail، error، tail، tries.
 */
export type BootItem = {
  id: string;
  type: string;
  title: string;
  state: string;
  progress: number | null;
  detail: string;
  error: string;
  tail: string[];
  tries: number;
};

/**
 * نوع داده «BootFeature».
 * فیلدها (6): title، state، kinds، items، applicable، why.
 */
export type BootFeature = {
  title: string;
  state: "ready" | "installing" | "waiting" | "failed" | "skipped";
  kinds: string[];
  items: BootItem[];
  applicable: boolean;
  why: string;
};

/**
 * نوع داده «Bootstrap».
 * فیلدها (4): features?، summary?، blocked_kinds?، errors?.
 */
export type Bootstrap = {
  features?: Record<string, BootFeature>;
  summary?: Record<string, number>;
  blocked_kinds?: Record<string, string>;
  errors?: { file: string; error: string }[];
};

/**
 * نوع داده «GpuInfo».
 * فیلدها (10): visible?، driver?، name?، vram_total_mb?، vram_used_mb?، util?، temp_c?، driver_ok?،
 * error?، ffmpeg?.
 */
export type GpuInfo = {
  visible?: boolean;
  driver?: string;
  name?: string;
  vram_total_mb?: number | null;
  vram_used_mb?: number | null;
  util?: number | null;
  temp_c?: number | null;
  driver_ok?: boolean | null;
  error?: string;
  ffmpeg?: { path?: string; version?: string; nvenc_h264?: boolean; nvenc_hevc?: boolean; cuda_decode?: boolean; error?: string };
};

/**
 * نوع داده «AutoInfo».
 * فیلدها (8): auto_update، update_wanted، update_note، update_tries، update_last_at، latest_version،
 * node_version، withholding.
 */
export type AutoInfo = {
  auto_update: boolean;
  update_wanted: boolean;
  update_note: string;
  update_tries: number;
  update_last_at: string | null;
  latest_version: string | null;
  node_version: string | null;
  withholding: boolean;
};

/**
 * نوع داده «NodeBlock».
 * فیلدها (18): id، name، online، enabled، agent، gpu، gpu_info، last_seen، run، running، auto،
 * bootstrap و 6 مورد دیگر.
 */
export type NodeBlock = {
  id: number;
  name: string;
  online: boolean;
  enabled: boolean;
  agent: string | null;
  gpu: string;
  gpu_info: GpuInfo;
  last_seen: string | null;
  run: Run | null;
  running: boolean;
  auto: AutoInfo;
  bootstrap: Bootstrap;
  autostart: { supported?: boolean; registered?: boolean; state?: string; path?: string; disabled?: string };
  autostart_wanted: boolean;
  outbox: { pending?: number };
  net: { offline_s?: number; last_error?: string };
  lanes: { main?: number; light?: number };
  can_bootstrap: boolean;
};

/**
 * نوع داده «CatalogItem».
 * فیلدها (7): key، label، group، kind، deep، optional، describe.
 */
export type CatalogItem = { key: string; label: string; group: string; kind: string; deep: boolean; optional: boolean; describe: string };

/**
 * نوع داده «KindProgress».
 * فیلدها (6): queued، running، done، failed، cancelled، label?.
 */
export type KindProgress = { queued: number; running: number; done: number; failed: number; cancelled: number; label?: string };

/**
 * نوع داده «Progress».
 * فیلدها (4): kinds، totals، percent، hours.
 */
export type Progress = {
  kinds: Record<string, KindProgress>;
  totals: { queued: number; running: number; done: number; failed: number; cancelled: number };
  percent: number;
  hours: number;
};

/**
 * نوع داده «AutoSettings».
 * فیلدها (6): auto_update، auto_selftest، nightly_selftest، nightly_time، requeue_after_pass،
 * short_burst.
 */
export type AutoSettings = {
  auto_update: boolean;
  auto_selftest: boolean;
  nightly_selftest: boolean;
  nightly_time: string;
  requeue_after_pass: boolean;
  short_burst: number;
};

/**
 * نوع داده «Overview».
 * فیلدها (4): nodes، catalog، settings، progress.
 */
export type Overview = { nodes: NodeBlock[]; catalog: CatalogItem[]; settings: AutoSettings; progress: Progress };

/**
 * ثابت «TRIGGER_FA»: راه‌اندازیِ فارسی.
 * کلیدها: version، quick، online، nightly، manual، deep.
 */
export const TRIGGER_FA: Record<string, string> = {
  version: "پس از نسخهٔ تازهٔ برنامه",
  quick: "پس از به‌روزرسانی (آزمونِ سریع)",
  online: "با روشن‌شدنِ سرورِ پردازش",
  nightly: "آزمونِ شبانه",
  manual: "دکمهٔ «آزمونِ کامل»",
  deep: "آزمونِ عمیق",
};

/**
 * ثابت «GROUP_FA»: فارسیِ گروه.
 * کلیدها: gpu، system، text، image، audio، video.
 */
export const GROUP_FA: Record<string, string> = {
  gpu: "کارت گرافیک",
  system: "سامانه",
  text: "متن",
  image: "تصویر",
  audio: "صدا",
  video: "ویدیو",
};

/**
 * ثابت «DEVICE_FA»: فارسیِ دستگاه.
 * کلیدها: cuda، directml، nvenc، cpu، mixed، unknown، none.
 */
export const DEVICE_FA: Record<string, string> = {
  cuda: "کارت گرافیک (CUDA)",
  directml: "کارت گرافیک (DirectML)",
  nvenc: "کارت گرافیک (NVENC)",
  cpu: "پردازنده (CPU)",
  mixed: "کارت + پردازنده",
  unknown: "نامشخص",
  none: "",
};

/**
 * تابع «deviceTone»: لحنِ دستگاه.
 * ورودی: device: string.
 * خروجی: Tone.
 */
export function deviceTone(device: string): Tone {
  if (["cuda", "directml", "nvenc"].includes(device)) return "ok";
  if (device === "cpu" || device === "mixed") return "warn";
  return "neutral";
}

/**
 * تابع «stateTone»: لحنِ وضعیت.
 * ورودی: state: TestState.
 * خروجی: Tone.
 */
export function stateTone(state: TestState): Tone {
  switch (state) {
    case "PASSED":
      return "ok";
    case "FAILED":
      return "bad";
    case "RUNNING":
    case "QUEUED":
      return "info";
    case "WAITING":
      return "warn";
    default:
      return "neutral";
  }
}

/**
 * تابع «stateText»: متنِ وضعیت.
 * ورودی: state: TestState.
 * خروجی: string.
 */
export function stateText(state: TestState): string {
  return (
    {
      PENDING: "منتظرِ نوبت",
      WAITING: "منتظرِ نصب",
      QUEUED: "در صف",
      RUNNING: "در حال اجرا",
      PASSED: "قبول",
      FAILED: "رد",
      SKIPPED: "اجرا نشد",
    } as Record<TestState, string>
  )[state];
}

/**
 * تابع «featureTone»: لحنِ ویژگی.
 * ورودی: state: string.
 * خروجی: Tone.
 */
export function featureTone(state: string): Tone {
  return state === "ready" ? "ok" : state === "failed" ? "bad" : state === "installing" ? "info" : state === "waiting" ? "warn" : "neutral";
}

/**
 * تابع «featureText»: متنِ ویژگی.
 * ورودی: state: string.
 * خروجی: string.
 */
export function featureText(state: string): string {
  return (
    { ready: "آماده", installing: "در حال نصب", waiting: "منتظر", failed: "ناموفق", skipped: "لازم نیست" } as Record<string, string>
  )[state] ?? state;
}

/** رقم و ممیزِ فارسی برای یک عددِ نوشته‌شده با رقمِ لاتین (۱۴۰۵/۰۹/۱۶): «11.3» ⇒ «۱۱٫۳» */
function faNumber(v: string): string {
  return v.replace(/[0-9]/g, (d) => "۰۱۲۳۴۵۶۷۸۹"[Number(d)]).replace(".", "٫");
}

/** ۱۲٫۵ ثانیه / ۲ دقیقه (رقمِ فارسی) */
export function secondsText(s: number | null | undefined): string {
  if (s === null || s === undefined) return "";
  if (s < 90) return `${faNumber(String(Math.round(s * 10) / 10))} ثانیه`;
  return `${faNumber(String(Math.round(s / 60)))} دقیقه`;
}

/**
 * تابع «mbText»: متنِ مگابایت.
 * ورودی: mb: number | null | undefined.
 * خروجی: string.
 */
export function mbText(mb: number | null | undefined): string {
  if (mb === null || mb === undefined) return "";
  // رقمِ فارسی و ممیزِ فارسی (۱۴۰۵/۰۹/۱۶): «۱۱٫۳ گیگابایت» نه «11.3 گیگابایت»
  return mb >= 1024 ? `${faNumber((mb / 1024).toFixed(1))} گیگابایت` : `${faNumber(String(Math.round(mb)))} مگابایت`;
}

/**
 * تابع «whenText»: when متن.
 * ورودی: iso?: string | null.
 * خروجی: string.
 */
export function whenText(iso?: string | null): string {
  if (!iso) return "";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "";
  return d.toLocaleString("fa-IR", { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" });
}

/**
 * تابع «offlineText»: متنِ آفلاین.
 * ورودی: seconds?: number.
 * خروجی: string.
 */
export function offlineText(seconds?: number): string {
  if (!seconds) return "";
  if (seconds < 120) return `${faNumber(String(seconds))} ثانیه`;
  return `${faNumber(String(Math.round(seconds / 60)))} دقیقه`;
}

/** درصدِ «تمام‌شده» در ردیفِ یک نوعِ کار؛ ناموفق و لغو از مخرج کنار می‌روند (پیشرفتِ کار، نه نمرهٔ کیفیت). */
export function kindPercent(r: KindProgress): number {
  const all = r.queued + r.running + r.done;
  return all ? Math.round((100 * r.done) / all) : 100;
}
