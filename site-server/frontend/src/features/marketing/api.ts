/**
 * کلاینتِ API ِ برنامهٔ بازاریابی و رویدادِ بازکردنِ پنجرهٔ گزارشِ ایراد.
 * نمادهای اصلی: type PlanStatus، type Decision، type PlanRef، type PlanItem، type NodeState، type
 * AiState، type PlanCounts، type Facts، ….
 * وابسته به: api/client.ts.
 * استفاده می‌شود در: features/marketing/BugReportButton.tsx،
 * features/marketing/MarketingPlanPage.tsx، features/marketing/TestGuidePage.tsx.
 */

import { api } from "../../api/client";

/**
 * نوع «PlanStatus»: یکی از "PLANNED"، "DRAFTED"، "WAITING_NODE"، "RUNNING"، "READY"، "NEEDS_YOU"،
 * "FAILED".
 */
export type PlanStatus = "PLANNED" | "DRAFTED" | "WAITING_NODE" | "RUNNING" | "READY" | "NEEDS_YOU" | "FAILED";

/**
 * نوع «Decision»: یکی از ""، "approved"، "done"، "skipped".
 */
export type Decision = "" | "approved" | "done" | "skipped";

/**
 * نوع داده «PlanRef».
 * فیلدها (6): type، id، label، url، state، note.
 */
export type PlanRef = {
  type: string;
  id: number | string;
  label: string;
  url: string;
  state: string;
  note: string;
};

/**
 * نوع داده «PlanItem».
 * فیلدها (30): id، key، day، week، date، date_fa، weekday، when_fa، kind، kind_label، group، section
 * و 18 مورد دیگر.
 */
export type PlanItem = {
  id: number;
  key: string;
  day: number;
  week: number;
  date: string;
  date_fa: string;
  weekday: string;
  when_fa: string;
  kind: string;
  kind_label: string;
  group: string;
  section: string;
  url: string;
  title: string;
  brief: string;
  draft: string;
  /** همان پیش‌نویس بدونِ اعرابِ کسره («شیرآلاتِ آبیاری» ⇒ «شیرآلات آبیاری») برای چسباندن در اینستاگرام. */
  draft_plain: string;
  status: PlanStatus;
  status_label: string;
  decision: Decision;
  decision_label: string;
  needs_node: boolean;
  ai_wait: boolean;
  needs_you: string;
  message: string;
  error: string;
  checks: string[];
  adopted: boolean;
  polished: boolean;
  companion: string;
  refs: PlanRef[];
  /** «[…]»ِ پرنشده‌ای که فقط خودِ مالک می‌داند؛ تا پر نشود تأیید/انتشار بسته است. */
  open_slots: string[];
  /** پیوندِ ردیابی‌شدهٔ /go/<شناسه> (UTM) این کار به صفحهٔ مقصد؛ خالی اگر هنوز ساخته نشده. */
  link: { slug?: string; url?: string; target?: string; clicks?: number };
  /** وضعِ پولیشِ هوش مصنوعی: چند بار ناکام/همان‌قالب، موعدِ تلاشِ بعد، «در صفِ سرورِ پردازش»، یا رهاشده. */
  polish: { fails?: number; noop?: number; next?: string; why?: string; pending?: boolean; gave_up?: boolean };
  /** لحنِ صدای این کار ({tone, intensity, rate, pitch}) یا null؛ منبعش: planner | user | identity_fix؛ و دلیلِ پیشنهادِ برنامه‌ریز. */
  tone: { tone?: string; intensity?: string; rate?: number; pitch?: number } | null;
  tone_source: string;
  tone_reason: string;
  /** نتیجهٔ نگهبانِ هم‌خوانی با هویتِ کانال (فقط وقتی فروشگاه هویتِ ثبت‌شده دارد). */
  identity: {
    score: number;
    verdict: "ok" | "warn" | "drift";
    fp: string;
    version: number;
    warnings: { code: string; axis: string; severity: string; text: string; fix: { action: string; label: string; params: Record<string, unknown> } | null }[];
  } | null;
  identity_ignored: boolean;
  /** در صفِ «بازنویسی در حوزهٔ کانال» با هوش مصنوعی است (اصلاحِ یک‌کلیکیِ انحرافِ موضوع؛ ۱۲/۲۰). */
  identity_refocus?: boolean;
};

/**
 * نوع داده «NodeState».
 * فیلدها (5): online، known، name، last_seen، agent.
 */
export type NodeState = { online: boolean; known: number; name: string; last_seen: string | null; agent: string };
/** وضعِ هوش مصنوعیِ متن؛ ``backoff.stale`` (۱۲/۱۳) یعنی دلیلِ عقب‌نشینی «سرورِ پردازش خاموش» بوده و سرور حالا روشن است (متنِ دلیل از سرور همین را می‌گوید). */
export type AiState = { ok: boolean; why: string; backoff?: { fails?: number; until?: string; why?: string; stale?: boolean } };

/** دو برنامهٔ هم‌زمانِ یک فروشگاه که روی همان روزها کارِ تکراری می‌گذارند (خالی = بی‌هم‌پوشانی). */
export type PlanOverlap = { other?: string; other_name?: string; days?: number; items?: number; message?: string };

/**
 * نوع داده «PlanCounts».
 * فیلدها (9): total، by_status، decided، waiting_node، needs_you، failed، ready، running، planned.
 * (۱۲/۱۳) running («در حالِ ساخت») و planned («برنامه‌ریزی شد») هم می‌آیند تا جمعِ کارت‌ها همان total باشد؛ سرورِ قدیمی‌تر ندارد ⇒ اختیاری.
 */
export type PlanCounts = {
  total: number;
  by_status: Record<string, number>;
  decided: number;
  waiting_node: number;
  needs_you: number;
  failed: number;
  ready: number;
  running?: number;
  planned?: number;
};

/**
 * نوع داده «Facts».
 * فیلدها (10): name، business، about، audience، tone، tagline، products، site، dont_words، gaps.
 */
export type Facts = {
  name: string;
  business: string;
  about: string;
  audience: string;
  tone: string;
  tagline: string;
  products: string[];
  site: string;
  dont_words: string[];
  gaps: string[];
};

/**
 * نوع داده «Plan».
 * فیلدها (18): id، key، name، goal، start_date، start_fa، days، autorun، summary، last_run،
 * last_run_at، running و 6 مورد دیگر.
 */
export type Plan = {
  id: number;
  key: string;
  name: string;
  goal: string;
  start_date: string;
  start_fa: string;
  days: number;
  autorun: boolean;
  summary: { facts?: Facts; built_at?: string };
  last_run: { at?: string; by?: string; log?: string[]; ran?: number; ok?: number; failed?: number } | Record<string, never>;
  last_run_at: string | null;
  running: boolean;
  counts: PlanCounts;
  items: PlanItem[];
  node: NodeState;
  ai: AiState;
  groups: Record<string, string>;
  status_labels: Record<string, string>;
  /** روزِ آخرِ برنامه گذشته است (همهٔ «موعدِ پیشنهادیِ انتشار»ها کهنه‌اند). */
  ended: boolean;
  /** شروعِ پیشنهادیِ دورهٔ بعد (سال-ماه-روز، میلادی). */
  suggested_start: string;
  overlap: PlanOverlap | Record<string, never>;
  /** نشانیِ پایهٔ لینک‌های ردیابی‌شده و هشدارِ فارسیِ آن (آی‌پی/http/پورتِ غیراستاندارد)؛ ``warning`` خالی ⇒ مناسب. */
  link_base?: { url: string; warning: string };
};

/**
 * نوع «PlanResponse» = | { plan: Plan } | { plan: null; facts: Facts; node: NodeState;
 * default_start: string; de….
 */
export type PlanResponse =
  | { plan: Plan }
  | { plan: null; facts: Facts; node: NodeState; default_start: string; default_start_fa: string; groups: Record<string, string> };

/**
 * نوع «PlanKey»: کلیدِ برنامهٔ بازاریابیِ یک فروشگاه؛ «starter» = برنامهٔ دو‌هفتهٔ عمومی، «lines» = برنامهٔ خط‌های محصول (پوستر، ریلز، کپشن و کاتالوگِ هر خط).
 */
export type PlanKey = "starter" | "lines";

/**
 * تابع «loadPlan»: بارگذاریِ برنامه.
 * ورودی: storeId: string، plan: PlanKey (پیش‌فرض «starter»).
 * خروجی: Promise ⇐ Promise<PlanResponse>.
 * اثر جانبی: فراخوانی GET /stores/{…}/marketing-plan/?plan=….
 */
export async function loadPlan(storeId: string, plan: PlanKey = "starter"): Promise<PlanResponse> {
  const { data } = await api.get<PlanResponse>(`/stores/${storeId}/marketing-plan/`, { params: { plan } });
  return data;
}

/**
 * تابع «planAction»: اقدامِ برنامه.
 * ورودی: storeId: string، action: "create" | "run" | "create_run" |….، plan: PlanKey (پیش‌فرض «starter»).
 * خروجی: Promise ⇐ Promise<{ plan: Plan; started: string }>.
 * اثر جانبی: فراخوانی POST /stores/{…}/marketing-plan/.
 */
export async function planAction(
  storeId: string,
  action: "create" | "run" | "create_run" | "restart" | "refresh" | "merge",
  plan: PlanKey = "starter",
): Promise<{ plan: Plan; started: string; info?: Record<string, unknown> }> {
  const { data } = await api.post<{ plan: Plan; started: string; info?: Record<string, unknown> }>(`/stores/${storeId}/marketing-plan/`, { action, plan });
  return data;
}

/**
 * تابع «shiftPlan»: جابه‌جاییِ تاریخِ برنامه — تقویم از تاریخِ دلخواه شروع می‌شود، بی‌آن‌که محتوای پذیرفته‌شده یا ساخته‌شده دور ریخته شود.
 * ورودی: storeId، start (سال-ماه-روز، میلادی؛ نه گذشته)، plan.
 * خروجی: Promise ⇐ { plan، info: { message، items، kept، tasks } }.
 * اثر جانبی: فراخوانی POST /stores/{…}/marketing-plan/ با action=shift.
 */
export async function shiftPlan(
  storeId: string,
  start: string,
  plan: PlanKey = "starter",
): Promise<{ plan: Plan; info: { message?: string; items?: number; kept?: number; tasks?: number } }> {
  const { data } = await api.post<{ plan: Plan; info: { message?: string; items?: number; kept?: number; tasks?: number } }>(
    `/stores/${storeId}/marketing-plan/`,
    { action: "shift", plan, start_date: start },
  );
  return data;
}

/**
 * تابع «startNextCycle»: «دورِ بعد» — برنامهٔ فعلی بایگانی و یک برنامهٔ دوهفته‌ایِ تازه ساخته می‌شود؛ کارهای پذیرفته‌شدهٔ دورِ قبل فقط مرجع‌اند (تاریخ‌زدنِ دوبارهٔ برنامهٔ قدیمی نیست).
 * ورودی: storeId، plan، start (اختیاری؛ سال-ماه-روز میلادی).
 * خروجی: Promise ⇐ { plan: برنامهٔ تازه، info: { cycle، previous_plan، adopted، start } }.
 * اثر جانبی: فراخوانی POST /stores/{…}/marketing-plan/ با action=next_cycle.
 */
export async function startNextCycle(
  storeId: string,
  plan: PlanKey = "starter",
  start?: string,
): Promise<{ plan: Plan; info: { cycle?: number; previous_plan?: number | null; adopted?: number; start?: string } }> {
  const { data } = await api.post<{ plan: Plan; info: { cycle?: number; previous_plan?: number | null; adopted?: number; start?: string } }>(
    `/stores/${storeId}/marketing-plan/`,
    { action: "next_cycle", plan, ...(start ? { start_date: start } : {}) },
  );
  return data;
}

/**
 * تابع «patchItem»: آیتمِ اصلاح.
 * ورودی: storeId: string، itemId: number، body: { decision?: Decision; draft?: st….
 * خروجی: Promise ⇐ Promise<PlanItem>.
 * اثر جانبی: فراخوانی PATCH /stores/{…}/marketing-plan/items/{…}/.
 */
export async function patchItem(
  storeId: string,
  itemId: number,
  body: { decision?: Decision; draft?: string; tone?: string; tone_intensity?: string; tone_rate?: number; tone_pitch?: number },
): Promise<PlanItem> {
  const { data } = await api.patch<{ item: PlanItem }>(`/stores/${storeId}/marketing-plan/items/${itemId}/`, body);
  return data.item;
}

/**
 * تابع «runItem»: اجرایِ آیتم.
 * ورودی: storeId: string، itemId: number.
 * خروجی: Promise ⇐ Promise<PlanItem>.
 * اثر جانبی: فراخوانی POST /stores/{…}/marketing-plan/items/{…}/.
 */
export async function runItem(storeId: string, itemId: number): Promise<PlanItem> {
  const { data } = await api.post<{ item: PlanItem }>(`/stores/${storeId}/marketing-plan/items/${itemId}/`, {});
  return data.item;
}

// ----------------------------------------------------------------------------- راهنمای آزمون

/**
 * نوع داده «GuideSection».
 * فیلدها (15): key، phase، phase_title، title، covers، pages، steps، expect، node، kinds، minutes،
 * staff و 3 مورد دیگر.
 */
export type GuideSection = {
  key: string;
  phase: number;
  phase_title: string;
  title: string;
  covers: string[];
  pages: { key: string; title: string }[];
  steps: string[];
  expect: string[];
  node: string;
  kinds: string[];
  minutes: number;
  staff: boolean;
  url: string;
  plan: { total: number; waiting_node: number; ready: number; needs_you: number };
  open_bugs: number;
};

/**
 * نوع داده «GuideResponse».
 * فیلدها (6): sections، phases، node، has_plan، is_staff، open_bugs.
 */
export type GuideResponse = {
  sections: GuideSection[];
  phases: Record<string, string>;
  node: NodeState;
  has_plan: boolean;
  is_staff: boolean;
  open_bugs: number;
};

/**
 * تابع «loadGuide»: بارگذاریِ راهنما.
 * ورودی: storeId: string.
 * خروجی: Promise ⇐ Promise<GuideResponse>.
 * اثر جانبی: فراخوانی GET /stores/{…}/test-guide/.
 */
export async function loadGuide(storeId: string): Promise<GuideResponse> {
  const { data } = await api.get<GuideResponse>(`/stores/${storeId}/test-guide/`);
  return data;
}

/**
 * نوع داده «BugReport».
 * فیلدها (13): id، store، user، section، section_title، page_url، note، screenshot، context، state،
 * state_label، response و 1 مورد دیگر.
 */
export type BugReport = {
  id: number;
  store: number | null;
  user: string;
  section: string;
  section_title: string;
  page_url: string;
  note: string;
  screenshot: string;
  context: Record<string, unknown>;
  state: "new" | "seen" | "fixed" | "wontfix";
  state_label: string;
  response: string;
  created_at: string;
};

/**
 * تابع «loadBugs»: بارگذاریِ bugs.
 * ورودی: storeId: string.
 * خروجی: Promise ⇐ Promise<BugReport[]>.
 * اثر جانبی: فراخوانی GET /stores/{…}/bug-reports/.
 */
export async function loadBugs(storeId: string): Promise<BugReport[]> {
  const { data } = await api.get<{ results: BugReport[] }>(`/stores/${storeId}/bug-reports/`);
  return data.results;
}

/**
 * تابع «setBugState»: تنظیمِ وضعیتِ ایراد.
 * ورودی: id: number، state: BugReport["state"].
 * خروجی: Promise ⇐ Promise<BugReport>.
 * اثر جانبی: فراخوانی PATCH /bug-reports/{…}/.
 */
export async function setBugState(id: number, state: BugReport["state"]): Promise<BugReport> {
  const { data } = await api.patch<{ report: BugReport }>(`/bug-reports/${id}/`, { state });
  return data.report;
}

/**
 * نوع داده «BugSection».
 * فیلدها (4): key، title، phase_title، covers.
 */
export type BugSection = { key: string; title: string; phase_title: string; covers: string[] };

/**
 * تابع «loadBugSections»: بارگذاریِ بخشِ ایراد.
 * خروجی: Promise ⇐ Promise<BugSection[]>.
 * اثر جانبی: فراخوانی GET /bug-reports/sections/.
 */
export async function loadBugSections(): Promise<BugSection[]> {
  const { data } = await api.get<{ sections: BugSection[] }>("/bug-reports/sections/");
  return data.sections;
}

/** رویدادی که هر جای پنل می‌تواند بفرستد تا پنجرهٔ «گزارشِ ایراد» با بخشِ پیش‌پر باز شود. */
export const BUG_EVENT = "nm-bug-open";

/**
 * تابع «openBugReport»: بازکردنِ گزارشِ ایراد.
 * ورودی: detail: { section?: string; note?: string….
 * خروجی: بدون مقدار.
 * اثر جانبی: ارسال رویداد DOM.
 */
export function openBugReport(detail: { section?: string; note?: string }) {
  window.dispatchEvent(new CustomEvent(BUG_EVENT, { detail }));
}
