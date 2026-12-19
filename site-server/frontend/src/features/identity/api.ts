/**
 * کلاینتِ API «هویتِ کانال» (بک‌اند apps/channel_identity): خواندن/ذخیرهٔ نسخه‌دار، تاریخچه و بازگشت، ویزارد، سنجشِ متن،
 * اصلاحِ یک‌کلیکی، امتیازِ هم‌خوانی و پنلِ الگوریتم.
 * نمادهای اصلی: type Identity، type GuardReport، loadIdentity()، saveIdentity()، …
 * وابسته به: api/client.ts، types.ts.
 * استفاده می‌شود در: features/identity/ChannelIdentityPage.tsx، features/marketing/ItemTone.tsx.
 */

import { api } from "../../api/client";
import type { ToneInfo } from "../../types";

/** ستونِ محتوایی با سهمِ هدف. */
export type Pillar = { key: string; label: string; share: number; keywords: string[]; tone: string; kinds: string[]; note: string };

/** پروفایلِ هویتِ کانال (همان شکلِ schema.blank در بک‌اند). */
export type Identity = {
  goal: { primary: string; secondary: string[]; note: string };
  niche: { topic: string; summary: string; include: string[]; exclude: string[]; keywords: string[] };
  audience: { summary: string; age_min: number | null; age_max: number | null; gender: string; regions: string[]; interests: string[]; pain_points: string[] };
  pillars: Pillar[];
  visual: {
    colors: string[];
    fonts: string[];
    look: string;
    filter: string;
    framing: string;
    caption: { length: string; emoji: string; hashtag_min: number; hashtag_max: number; branded_hashtag: string; cta: string };
  };
  voice: { tone: string; intensity: "low" | "medium" | "high"; formality: string };
  rhythm: { posts_per_week: number; reels_per_week: number; stories_per_week: number; days: number[]; hours: number[] };
  never: { text: string; words: string[] }[];
};

/** گزینه‌های فرم. */
export type IdentityOptions = {
  goals: { key: string; label: string }[];
  caption_lengths: { key: string; label: string; min: number; max: number }[];
  emoji: { key: string; label: string; max: number }[];
  formality: { key: string; label: string }[];
  looks: { key: string; label: string }[];
  framing: { key: string; label: string }[];
  channels: { key: string; label: string }[];
  weekdays: string[];
  tones: ToneInfo[];
  intensities: { key: "low" | "medium" | "high"; label: string; factor: number }[];
};

/** پاسخِ GET/PUT هویت. */
export type IdentityResponse = {
  exists: boolean;
  channel: string;
  version: number;
  confirmed_at: string | null;
  data: Identity;
  errors: string[];
  notes: string[];
  completeness: { percent: number; missing: string[] };
  options: IdentityOptions;
  version_created?: boolean;
};

/** اصلاحِ یک‌کلیکی که یک هشدار پیشنهاد می‌دهد. */
export type GuardFix = { action: string; label: string; params: Record<string, unknown> };

/** یک هشدارِ نگهبانِ هم‌خوانی. */
export type GuardWarning = { code: string; axis: "topic" | "style" | "tone"; severity: "low" | "mid" | "high"; text: string; fix: GuardFix | null };

/** گزارشِ سنجشِ یک محتوا. */
export type GuardReport = {
  score: number;
  topic: number;
  style: number;
  tone: number;
  verdict: "ok" | "warn" | "drift";
  warnings: GuardWarning[];
  pillar: string;
  matched: string[];
  version: number;
  fp: string;
};

/** نسخهٔ تاریخچه. */
export type IdentityVersion = {
  version: number;
  created_at: string;
  by: string;
  note: string;
  source: string;
  active: boolean;
  changes: { path: string; label: string; before: unknown; after: unknown }[];
};

/** پیشنهادِ ویزارد. */
export type WizardProposal = {
  data: Identity;
  errors: string[];
  notes: string[];
  evidence: Record<string, string[]>;
  confidence: Record<string, "high" | "medium" | "low">;
  sources: { label: string; count: number }[];
  empty: boolean;
  current_version: number;
};

/** امتیازِ هم‌خوانی روی N محتوای اخیر. */
export type Consistency = {
  n: number;
  score: number | null;
  axes: Record<string, number>;
  trend: number | null;
  pillar_balance: { key: string; label: string; target: number; actual: number }[];
  top_warnings: { code: string; axis: string; text: string; count: number }[];
  rows: { key: string; title: string; score: number; verdict: string; pillar: string }[];
};

/** یک اصلِ پنلِ الگوریتم. */
export type Principle = {
  key: string;
  title: string;
  claim: string;
  note: string;
  confidence: "official" | "reported" | "inference";
  confidence_label: string;
  sources: { title: string; url: string; date: string; publisher: string }[];
  status: "pass" | "warn" | "info" | "na";
  summary: string;
  measured: Record<string, unknown>;
};

/** پاسخِ پنلِ الگوریتم. */
export type AlgorithmResponse = {
  disclaimer: string;
  principles: Principle[];
  summary: { pass: number; warn: number; na: number; percent: number | null };
  has_identity: boolean;
};

/** نشانیِ پایهٔ APIِ هویتِ کانالِ یک فروشگاه (زیرِ /api/v1). ورودی: شناسهٔ فروشگاه؛ خروجی: مسیرِ نسبی. */
const base = (storeId: string | number) => `/stores/${storeId}/channel-identity/`;

/** تابع «loadIdentity»: هویتِ فعال + گزینه‌ها. */
export async function loadIdentity(storeId: string | number): Promise<IdentityResponse> {
  return (await api.get<IdentityResponse>(base(storeId))).data;
}

/** تابع «saveIdentity»: ثبتِ نسخهٔ تازه (بدونِ تغییر ⇒ version_created=false). */
export async function saveIdentity(storeId: string | number, data: Identity, note: string, source = "manual"): Promise<IdentityResponse> {
  return (await api.put<IdentityResponse>(base(storeId), { data, note, source })).data;
}

/** تابع «loadHistory»: تاریخچهٔ نسخه‌ها. */
export async function loadHistory(storeId: string | number): Promise<IdentityVersion[]> {
  return (await api.get<{ versions: IdentityVersion[] }>(`${base(storeId)}history/`)).data.versions;
}

/** تابع «rollbackTo»: بازگشت به یک نسخه (نسخهٔ تازه می‌سازد). */
export async function rollbackTo(storeId: string | number, version: number): Promise<IdentityResponse> {
  return (await api.post<IdentityResponse>(`${base(storeId)}rollback/`, { version })).data;
}

/** تابع «loadWizard»: پیش‌نویسِ پیشنهادیِ هویت از داده‌های فروشگاه (چیزی ذخیره نمی‌شود). */
export async function loadWizard(storeId: string | number): Promise<WizardProposal> {
  return (await api.get<WizardProposal>(`${base(storeId)}wizard/`)).data;
}

/** تابع «checkText»: سنجشِ یک متن با هویتِ فعال. */
export async function checkText(storeId: string | number, body: { text: string; kind: string; tone?: string }): Promise<GuardReport> {
  return (await api.post<GuardReport>(`${base(storeId)}check/`, body)).data;
}

/** تابع «fixText»: اصلاحِ یک‌کلیکیِ متن (فقط متنِ تازه برمی‌گردد). */
export async function fixText(storeId: string | number, text: string, fix: GuardFix, kind: string): Promise<{ text: string; note: string; report: GuardReport | null }> {
  return (await api.post(`${base(storeId)}fix-text/`, { text, action: fix.action, params: fix.params, kind })).data;
}

/** تابع «fixItem»: اصلاحِ یک‌کلیکیِ یک کارِ برنامه (ذخیره می‌شود). */
export async function fixItem(storeId: string | number, itemId: number, fix: GuardFix): Promise<unknown> {
  return (await api.post(`${base(storeId)}items/${itemId}/fix/`, { action: fix.action, params: fix.params })).data;
}

/** تابع «ignoreItem»: «این انحراف عمدی است». */
export async function ignoreItem(storeId: string | number, itemId: number, reason: string): Promise<unknown> {
  return (await api.post(`${base(storeId)}items/${itemId}/ignore/`, { reason })).data;
}

/** تابع «loadConsistency»: امتیازِ هم‌خوانیِ N محتوای اخیر. */
export async function loadConsistency(storeId: string | number, n = 20): Promise<Consistency> {
  return (await api.get<Consistency>(`${base(storeId)}consistency/`, { params: { n } })).data;
}

/** تابع «loadAlgorithm»: پنلِ الگوریتم. */
export async function loadAlgorithm(storeId: string | number): Promise<AlgorithmResponse> {
  return (await api.get<AlgorithmResponse>(`${base(storeId)}algorithm/`)).data;
}
