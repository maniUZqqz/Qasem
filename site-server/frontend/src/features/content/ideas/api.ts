/**
 * نوع‌ها و فراخوانی‌های «بانکِ ایده» (همه زیرِ یک مسیرِ پایه).
 * نمادهای اصلی: type Filled، type Idea، type Facet، type Overview، type GenerateResult، type
 * StudioStart، type ThumbStart، type PlanStart، ….
 * وابسته به: api/client.ts، components/QueuedAi.tsx، features/content/ideas/logic.ts.
 * استفاده می‌شود در: features/content/ideas/IdeasPage.tsx، features/content/ideas/logic.ts،
 * frontend/tests/ideas-bank.test.ts.
 */

import { api } from "../../../api/client";
import type { Queued } from "../../../components/QueuedAi";

/** بانکِ ایده — نوع‌ها و فراخوانی‌ها (همهٔ مسیرها زیرِ stores/<id>/ideas/). */

export type Filled = { title: string; logline: string; hook: string; shoot: string; cta: string };

/**
 * نوع داده «Idea».
 * فیلدها (22): key، builtin، origin، based_on، category، format، channel، tags، title، logline،
 * hook، shoot و 10 مورد دیگر.
 */
export type Idea = {
  key: string;
  builtin: boolean;
  origin: string;
  based_on: string;
  category: string;
  format: string;
  channel: string;
  tags: string[];
  /** قالبِ خام (با جای‌گیرهای {محصول} …)؛ برای ویرایش و کپی. */
  title: string;
  logline: string;
  hook: string;
  shoot: string;
  cta: string;
  occasion: { month: number; day: number; name: string } | null;
  /** خبرِ واقعیِ پشتِ ایدهٔ خبری؛ نشانی‌اش روی کارت باز می‌شود. */
  news?: { title: string; url: string; publisher: string; published: string } | null;
  /** همان متن‌ها با جای‌گیرهای پرشده از پروفایلِ فروشگاه — این را نشان بده. */
  filled: Filled;
  /** جاهای خالیِ «[...]» که فروشگاه باید با دادهٔ واقعی پر کند. */
  slots: string[];
  needs_data: boolean;
  placeholders: string[];
  favorite: boolean;
  hidden: boolean;
  uses: number;
  occasion_next: { date: string; label: string; days: number; name: string } | null;
};

export type Facet = { key: string; fa: string; count: number };

/**
 * نوع داده «Overview».
 * فیلدها (12): ideas، shown، total، needs_data، categories، formats، channels، tags، store،
 * products، campaigns، ai.
 */
export type Overview = {
  ideas: Idea[];
  shown: number;
  total: number;
  needs_data: number;
  categories: Facet[];
  formats: Facet[];
  channels: Facet[];
  tags: { tag: string; count: number }[];
  store: {
    id: number;
    name: string;
    business_type: string;
    audience: string;
    tone: string;
    known: Record<string, boolean>;
    values: Record<string, string>;
  };
  products: { id: number; name: string }[];
  campaigns: { id: number; name: string }[];
  ai: { ok: boolean; why: string };
};

/**
 * نوع داده «GenerateResult».
 * فیلدها (7): queued?، via، ai، message، ideas، saved?، skipped?.
 */
export type GenerateResult = {
  queued?: Queued;
  via: "ai" | "mixed" | "formula";
  ai: { tried: boolean; ok: boolean; label: string; reason: string };
  message: string;
  ideas: Idea[];
  saved?: number;
  skipped?: number;
};

/**
 * نوع داده «StudioStart».
 * فیلدها (8): target، tab، tabs، product_id، brief، detail، needs_data، uses.
 */
export type StudioStart = {
  target: "studio";
  tab: string;
  tabs: { key: string; label: string }[];
  product_id: number | null;
  brief: string;
  detail: string;
  needs_data: string[];
  uses: number;
};

/**
 * نوع داده «ThumbStart».
 * فیلدها (7): target، format، title، subtitle، kicker، needs_data، uses.
 */
export type ThumbStart = { target: "thumbnail"; format: string; title: string; subtitle: string; kicker: string; needs_data: string[]; uses: number };

/**
 * نوع داده «PlanStart».
 * فیلدها (7): target، task_id، campaign_id، campaign، due_at، needs_data، uses.
 */
export type PlanStart = {
  target: "calendar";
  task_id: number;
  campaign_id: number;
  campaign: string;
  due_at: string;
  needs_data: string[];
  uses: number;
};

/**
 * نوع «IdeaDraft» = Partial<Pick<Idea, "category" | "format" | "channel" | "title" | "logline" |
 * "hook" | "sh….
 */
export type IdeaDraft = Partial<Pick<Idea, "category" | "format" | "channel" | "title" | "logline" | "hook" | "shoot" | "cta">> & { tags?: string };

/**
 * تابع «base»: پایه.
 * ورودی: id: string | number.
 * خروجی: string.
 */
const base = (id: string | number) => `/stores/${id}/ideas`;

/**
 * ثابت «ideasApi»: API ایده.
 * کلیدها: overview، create، update، remove، duplicate، mark، generate، startStudio، startThumbnail،
 * startCalendar و 2 مورد دیگر.
 */
export const ideasApi = {
  /**
   * متدِ شیء «ideasApi.overview»: نمای کلی.
   * ورودی: id: string | number، product?: number | null.
   * خروجی: Promise ⇐ مقدارِ (await api.get<Overview>(`${b….
   * اثر جانبی: فراخوانی GET {…}/.
   */
  overview: async (id: string | number, product?: number | null) =>
    (await api.get<Overview>(`${base(id)}/`, { params: { hidden: 1, ...(product ? { product } : {}) } })).data,
  /**
   * متدِ شیء «ideasApi.create»: ساختن.
   * ورودی: id: string | number، draft: IdeaDraft.
   * خروجی: Promise ⇐ مقدارِ (await api.post<Idea>(`${base….
   * اثر جانبی: فراخوانی POST {…}/.
   */
  create: async (id: string | number, draft: IdeaDraft) => (await api.post<Idea>(`${base(id)}/`, draft)).data,
  /**
   * متدِ شیء «ideasApi.update»: به‌روزرسانی.
   * ورودی: id: string | number، key: string، draft: IdeaDraft.
   * خروجی: Promise ⇐ مقدارِ (await api.patch<Idea>(`${bas….
   * اثر جانبی: فراخوانی PATCH {…}/{…}/.
   */
  update: async (id: string | number, key: string, draft: IdeaDraft) => (await api.patch<Idea>(`${base(id)}/${key}/`, draft)).data,
  /**
   * متدِ شیء «ideasApi.remove»: حذف.
   * ورودی: id: string | number، key: string.
   * خروجی: Promise ⇐ نتیجهٔ api.delete().
   * اثر جانبی: فراخوانی DELETE {…}/{…}/.
   */
  remove: async (id: string | number, key: string) => api.delete(`${base(id)}/${key}/`),
  /**
   * متدِ شیء «ideasApi.duplicate»: تکثیر.
   * ورودی: id: string | number، key: string.
   * خروجی: Promise ⇐ مقدارِ (await api.post<Idea>(`${base….
   * اثر جانبی: فراخوانی POST {…}/{…}/duplicate/.
   */
  duplicate: async (id: string | number, key: string) => (await api.post<Idea>(`${base(id)}/${key}/duplicate/`, {})).data,
  /**
   * متدِ شیء «ideasApi.mark»: علامت‌گذاری.
   * ورودی: id: string | number، key: string، patch: { favorite?: boolean; hidden?: bo….
   * خروجی: Promise ⇐ مقدارِ (await api.post<Idea>(`${base….
   * اثر جانبی: فراخوانی POST {…}/{…}/mark/.
   */
  mark: async (id: string | number, key: string, patch: { favorite?: boolean; hidden?: boolean }) =>
    (await api.post<Idea>(`${base(id)}/${key}/mark/`, patch)).data,
  /**
   * متدِ شیء «ideasApi.generate»: تولید.
   * ورودی: id: string | number، body: { category?: string; count?: numb….
   * خروجی: Promise ⇐ مقدارِ (await api.post<GenerateResul….
   * اثر جانبی: فراخوانی POST {…}/generate/.
   */
  generate: async (
    id: string | number,
    body: { category?: string; count?: number; topic?: string; instruction?: string; facts?: string[]; product?: number | null; ai?: boolean; variation?: number },
  ) => (await api.post<GenerateResult>(`${base(id)}/generate/`, body)).data,
  /**
   * متدِ شیء «ideasApi.startStudio»: شروعِ استودیو.
   * ورودی: id: string | number، key: string، product?: number | null.
   * خروجی: Promise ⇐ مقدارِ (await api.post<StudioStart>(….
   * اثر جانبی: فراخوانی POST {…}/{…}/start/.
   */
  startStudio: async (id: string | number, key: string, product?: number | null) =>
    (await api.post<StudioStart>(`${base(id)}/${key}/start/`, { target: "studio", product: product || undefined })).data,
  /**
   * متدِ شیء «ideasApi.startThumbnail»: شروعِ thumbnail.
   * ورودی: id: string | number، key: string.
   * خروجی: Promise ⇐ مقدارِ (await api.post<ThumbStart>(`….
   * اثر جانبی: فراخوانی POST {…}/{…}/start/.
   */
  startThumbnail: async (id: string | number, key: string) => (await api.post<ThumbStart>(`${base(id)}/${key}/start/`, { target: "thumbnail" })).data,
  /**
   * متدِ شیء «ideasApi.startCalendar»: شروعِ تقویم.
   * ورودی: id: string | number، key: string، body: { campaign?: number; product?: nu….
   * خروجی: Promise ⇐ مقدارِ (await api.post<PlanStart>(`$….
   * اثر جانبی: فراخوانی POST {…}/{…}/start/.
   */
  startCalendar: async (id: string | number, key: string, body: { campaign?: number; product?: number; due?: string }) =>
    (await api.post<PlanStart>(`${base(id)}/${key}/start/`, { target: "calendar", ...body })).data,
  /**
   * متدِ شیء «ideasApi.fromTrendIdea»: ایدهٔ trend from.
   * ورودی: id: string | number، trendIdea: number.
   * خروجی: Promise ⇐ مقدارِ (await api.post<{ idea: Idea;….
   * اثر جانبی: فراخوانی POST {…}/from-trend/.
   */
  fromTrendIdea: async (id: string | number, trendIdea: number) =>
    (await api.post<{ idea: Idea; created: boolean; message: string }>(`${base(id)}/from-trend/`, { trend_idea: trendIdea })).data,
  /**
   * متدِ شیء «ideasApi.fromCluster»: cluster from.
   * ورودی: id: string | number، cluster: number.
   * خروجی: Promise ⇐ مقدارِ (await api.post<{ idea: Idea;….
   * اثر جانبی: فراخوانی POST {…}/from-trend/.
   */
  fromCluster: async (id: string | number, cluster: number) =>
    (await api.post<{ idea: Idea; created: boolean; message: string }>(`${base(id)}/from-trend/`, { cluster })).data,
};

// جست‌وجو و ارقام: منطقِ خالص (بدونِ axios) در logic.ts تا بی‌مرورگر آزموده شود
export { faDigits, fold, jalaliText, matches } from "./logic";
