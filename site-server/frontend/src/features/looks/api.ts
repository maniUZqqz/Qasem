/**
 * کلاینتِ API ِ «سبک تصویر» (بک‌اند apps/looks).
 * نمادهای اصلی: type LookKind، PRODUCT_KINDS، type LookEntry، type ThemeEntry، type LooksIndex، type
 * LookSuggestion، type LookCheck، type SamplesStatus، ….
 * وابسته به: api/client.ts.
 * استفاده می‌شود در: features/content/ImageStudioPanel.tsx، features/looks/LookPicker.tsx،
 * features/looks/lookSearch.ts.
 */

import { api } from "../../api/client";

/** «سبک تصویر» — همان شکلِ backend/apps/looks (views.py، library.py). */

export type LookKind = "POSTER" | "PRODUCT_SHOT" | "ENHANCED" | "NEW_IMAGE" | "THUMB_BG" | "SAMPLE";

/** روی این دو نوع «عکسِ واقعیِ محصول» ویرایش می‌شود و محصول نباید عوض شود؛ فقط سبک‌های نور و صحنه مجازند */
export const PRODUCT_KINDS: LookKind[] = ["PRODUCT_SHOT", "ENHANCED"];

/**
 * نوع داده «LookEntry».
 * فیلدها (27): key، name_fa، name_en، description_fa، realism، realism_fa، group، group_fa، family،
 * family_fa، animation، animation_fa و 15 مورد دیگر.
 */
export type LookEntry = {
  key: string;
  name_fa: string;
  name_en: string;
  description_fa: string;
  realism: string;
  realism_fa: string;
  group: string;
  group_fa: string;
  family: string;
  family_fa: string;
  animation: string;
  animation_fa: string;
  palette: string[];
  lighting: string;
  mood: string;
  tags: string[];
  suitability: string[];
  ad_fit: string[];
  ad_fit_fa: string[];
  product_safe: boolean;
  theme_key: string;
  preview_url: string;
  sample_url: string | null;
  search_terms: string[];
  known_as: string;
  gen: { model: string; steps: number; guidance: number; cfg: number; aspect: string; workflow_fa: string };
  /** فقط وقتی فهرست با ?kind= گرفته شده: برای آن نوعِ تبلیغ مجاز است؟ */
  usable?: boolean;
};

/**
 * نوع داده «ThemeEntry».
 * فیلدها (9): key، name_fa، name_en، description_fa، palette، lighting، mood، tags، mood_key.
 */
export type ThemeEntry = {
  key: string;
  name_fa: string;
  name_en: string;
  description_fa: string;
  palette: string[];
  lighting: string;
  mood: string;
  tags: string[];
  mood_key: string;
};

/**
 * نوع داده «LooksIndex».
 * فیلدها (9): count، total، styles، themes، groups، realism، ad_fits، kinds، samples.
 */
export type LooksIndex = {
  count: number;
  total: number;
  styles: LookEntry[];
  themes: ThemeEntry[];
  groups: { key: string; fa: string; count: number }[];
  realism: { key: string; fa: string; count: number }[];
  ad_fits: { key: string; fa: string; count: number }[];
  kinds: { key: LookKind; fa: string; product_preserving: boolean }[];
  samples: { total: number; done: number; pending: number };
};

/**
 * نوع داده «LookSuggestion».
 * فیلدها (5): business_fa، looks، themes، matched، basis_fa.
 */
export type LookSuggestion = {
  business_fa: string[];
  looks: { look: string; reason_fa: string; business: string; business_fa: string }[];
  themes: { theme: string; reason_fa: string }[];
  matched: boolean;
  basis_fa: string;
};

export type LookCheck = { ok: boolean; code?: string; message_fa?: string };

/**
 * نوع داده «SamplesStatus».
 * فیلدها (10): total، done، pending، active، chunk، online، possible، model، message، selftest?.
 */
export type SamplesStatus = {
  total: number; done: number; pending: number; active: number; chunk: number; online: boolean; possible: boolean; model: string; message: string;
  selftest?: { state: "none" | "waiting" | "running" | "ok" | "failed"; message: string };
};

let cache: { at: number; data: LooksIndex } | null = null;
const TTL_MS = 5 * 60 * 1000;

/**
 * ثابت «looksApi»: API لوک.
 * کلیدها: index، check، suggest، samples.
 */
export const looksApi = {
  /** همهٔ سبک‌ها و تم‌ها؛ پنج دقیقه در حافظه می‌ماند (۱۱۶ ردیف، یک بار برای هر دو منتخب‌گر). */
  index: async (force = false): Promise<LooksIndex> => {
    if (!force && cache && Date.now() - cache.at < TTL_MS) return cache.data;
    const data = (await api.get<LooksIndex>("/looks/")).data;
    cache = { at: Date.now(), data };
    return data;
  },
  /**
   * متدِ شیء «looksApi.check»: بررسی.
   * ورودی: look: string، kind: LookKind.
   * خروجی: Promise ⇐ مقدارِ (await api.get<LookCheck>("/l….
   * اثر جانبی: فراخوانی GET /looks/check/.
   */
  check: async (look: string, kind: LookKind) => (await api.get<LookCheck>("/looks/check/", { params: { look, kind } })).data,
  /**
   * متدِ شیء «looksApi.suggest»: پیشنهاد.
   * ورودی: store: string | number.
   * خروجی: Promise ⇐ مقدارِ (await api.get<LookSuggestion….
   * اثر جانبی: فراخوانی GET /looks/suggest/.
   */
  suggest: async (store: string | number) => (await api.get<LookSuggestion>("/looks/suggest/", { params: { store } })).data,
  /**
   * متدِ شیء «looksApi.samples»: نمونه.
   * خروجی: Promise ⇐ مقدارِ (await api.get<SamplesStatus>….
   * اثر جانبی: فراخوانی GET /looks/samples/.
   */
  samples: async () => (await api.get<SamplesStatus>("/looks/samples/")).data,
};

/** پیامِ فارسیِ «این سبک روی این نوعِ تبلیغ مجاز نیست» (همان متنِ سرور)؛ برای نمایش وقتی هنوز به سرور نرفته‌ایم */
export function refusalFa(look: LookEntry, kind: LookKind | undefined): string {
  if (!kind || !PRODUCT_KINDS.includes(kind) || look.product_safe) return "";
  return `سبکِ «${look.name_fa}» شکلِ خودِ محصول را عوض می‌کند، برای همین روی «عکسِ محصول» و «بهبودِ عکس» مجاز نیست؛ آن را برای «پوستر تبلیغاتی» به کار ببرید.`;
}
