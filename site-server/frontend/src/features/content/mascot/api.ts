/**
 * کلاینتِ API ِ ماسکوت (بک‌اند apps/mascot).
 * نمادهای اصلی: type Spec، type PaletteRow، type CheckResult، type Mascot، type Role، type PoseInfo،
 * type Option، type BackgroundInfo، ….
 * وابسته به: api/client.ts.
 * استفاده می‌شود در: features/content/mascot/MascotPage.tsx.
 */

import { api } from "../../../api/client";

/** «ماسکوتِ برند» — همان شکلِ backend/apps/mascot (views.py، services.py). */

export type Spec = {
  name: string;
  limb_colour: string;
  head_fill: string;
  outline: string;
  line_width: number;
  head_style: string;
  eye_style: string;
  hat: string;
  hat_colour: string;
  hair: string;
  hair_colour: string;
  neck: string;
  neck_colour: string;
  extra: string;
  extra_colour: string;
  prop: string;
  prop_colour: string;
  logo: string;
};

export type PaletteRow = { role: string; hex: string; name: string };

/**
 * نوع داده «CheckResult».
 * فیلدها (9): at?، ok?، passed?، total?، seconds?، version?، poses?، sizes?، failed?.
 */
export type CheckResult = { at?: string; ok?: boolean; passed?: number; total?: number; seconds?: number; version?: number; poses?: number; sizes?: number; failed?: { pose: string; size: string; notes: string[] }[] };

/**
 * نوع داده «Mascot».
 * فیلدها (17): id، name، role، role_fa، spec، palette، anchor، version، locked، locked_at،
 * brand_colours، check و 5 مورد دیگر.
 */
export type Mascot = {
  id: number;
  name: string;
  role: string;
  role_fa: string;
  spec: Spec;
  palette: PaletteRow[];
  anchor: string;
  version: number;
  locked: boolean;
  locked_at: string | null;
  brand_colours: string[];
  check: CheckResult;
  has_logo: boolean;
  shots: number;
  stickers: number;
  cover?: string | null;
  updated_at: string;
};

/**
 * نوع داده «Role».
 * فیلدها (7): key، fa، hint، background، expression، pose، tags.
 */
export type Role = { key: string; fa: string; hint: string; background: string; expression: string; pose: string; tags: string[] };

/**
 * نوع داده «PoseInfo».
 * فیلدها (5): key، fa، en، tags، original.
 */
export type PoseInfo = { key: string; fa: string; en: string; tags: string[]; original: boolean };
export type Option = { key: string; fa: string };

/**
 * نوع داده «BackgroundInfo».
 * فیلدها (4): key، fa، en، group.
 */
export type BackgroundInfo = { key: string; fa: string; en: string; group: "marketing" | "scene" };

/**
 * نوع داده «SizeInfo».
 * فیلدها (6): key، fa، w، h، aspect، safe.
 */
export type SizeInfo = { key: string; fa: string; w: number; h: number; aspect: string; safe: [number, number] };

/**
 * نوع داده «Options».
 * فیلدها (10): poses، pose_tags، expressions، backgrounds، sizes، choices، bubble_kinds، positions،
 * crops، colour_keys.
 */
export type Options = {
  poses: PoseInfo[];
  pose_tags: { key: string; fa: string; poses: string[] }[];
  expressions: Option[];
  backgrounds: BackgroundInfo[];
  sizes: SizeInfo[];
  choices: Record<string, Option[]>;
  bubble_kinds: Option[];
  positions: Option[];
  crops: Option[];
  colour_keys: string[];
};

/**
 * نوع داده «Overview».
 * فیلدها (7): store، roles، options، lines، mascots، limits، notes.
 */
export type Overview = {
  store: { id: number; name: string; colors: string[]; has_logo: boolean };
  roles: Role[];
  options: Options;
  lines: { text: string; source: string }[];
  mascots: Mascot[];
  limits: { max_mascots: number; max_text: number; max_renders: number };
  notes: string[];
};

/**
 * نوع داده «Qa».
 * فیلدها (5): ok، score، colours، notes، scope.
 */
export type Qa = {
  ok: boolean;
  score: number | null;
  colours: { role: string; hex: string; name: string; found: boolean; share: number }[];
  notes: string[];
  scope: string;
};

/**
 * نوع داده «Scene».
 * فیلدها (10): size، pose، expression، background، position، flip، prop، bubble?، caption?،
 * allow_claims?.
 */
export type Scene = {
  size: string;
  pose: string;
  expression: string;
  background: string;
  position: string;
  flip: boolean;
  prop: string;
  bubble?: { text: string; kind: string } | null;
  caption?: { text: string; position: string } | null;
  allow_claims?: boolean;
};

/**
 * نوع داده «AssetRow».
 * فیلدها (9): id، title، thumb، url، width، height، has_alpha، source_kind، product.
 */
export type AssetRow = { id: number; title: string; thumb: string | null; url: string | null; width: number; height: number; has_alpha: boolean; source_kind: string; product: number | null };

/**
 * نوع داده «RenderItem».
 * فیلدها (15): id، mascot، kind، kind_fa، version، locked، params، qa، width، height، asset،
 * created_at و 3 مورد دیگر.
 */
export type RenderItem = {
  id: number;
  mascot: number;
  kind: "shot" | "sticker" | "sheet";
  kind_fa: string;
  version: number;
  locked: boolean;
  params: Record<string, unknown>;
  qa: Partial<Qa>;
  width: number;
  height: number;
  asset: AssetRow | null;
  created_at: string;
  urls: { png: string | null; thumb: string | null; download: string };
  size_kb: number;
  cached?: boolean;
};

export type Claim = { code: string; label_fa: string; term: string };

/**
 * نوع داده «Preview».
 * فیلدها (7): image، width، height، qa، claims، claims_message، prop.
 */
export type Preview = { image: string; width: number; height: number; qa: Qa; claims: Claim[]; claims_message: string; prop: string };

/**
 * تابع «P»: p.
 * ورودی: id: string.
 * خروجی: string.
 */
const P = (id: string) => `/stores/${id}/mascot`;

/**
 * ثابت «mascotApi»: API ماسکوت.
 * کلیدها: overview، create، patch، remove، lock، unlock، preview، render، sticker، sheet و 4 مورد
 * دیگر.
 */
export const mascotApi = {
  /**
   * متدِ شیء «mascotApi.overview»: نمای کلی.
   * ورودی: id: string.
   * خروجی: Promise ⇐ مقدارِ (await api.get<Overview>(`${P….
   * اثر جانبی: فراخوانی GET {…}/.
   */
  overview: async (id: string) => (await api.get<Overview>(`${P(id)}/`)).data,
  /**
   * متدِ شیء «mascotApi.create»: ساختن.
   * ورودی: id: string، body: { role: string; name?: string; us….
   * خروجی: Promise ⇐ مقدارِ (await api.post<Mascot>(`${P(….
   * اثر جانبی: فراخوانی POST {…}/.
   */
  create: async (id: string, body: { role: string; name?: string; use_logo?: boolean; brand_colours?: string[] }) => (await api.post<Mascot>(`${P(id)}/`, body)).data,
  /**
   * متدِ شیء «mascotApi.patch»: اصلاح.
   * ورودی: id: string، mid: number، body: Record<string, unknown>.
   * خروجی: Promise ⇐ مقدارِ (await api.patch<Mascot>(`${P….
   * اثر جانبی: فراخوانی PATCH {…}/{…}/.
   */
  patch: async (id: string, mid: number, body: Record<string, unknown>) => (await api.patch<Mascot>(`${P(id)}/${mid}/`, body)).data,
  /**
   * متدِ شیء «mascotApi.remove»: حذف.
   * ورودی: id: string، mid: number.
   * خروجی: Promise ⇐ نتیجهٔ api.delete().
   * اثر جانبی: فراخوانی DELETE {…}/{…}/.
   */
  remove: async (id: string, mid: number) => api.delete(`${P(id)}/${mid}/`),
  /**
   * متدِ شیء «mascotApi.lock»: قفل.
   * ورودی: id: string، mid: number.
   * خروجی: Promise ⇐ مقدارِ (await api.post<Mascot>(`${P(….
   * اثر جانبی: فراخوانی POST {…}/{…}/lock/.
   */
  lock: async (id: string, mid: number) => (await api.post<Mascot>(`${P(id)}/${mid}/lock/`)).data,
  /**
   * متدِ شیء «mascotApi.unlock»: بازکردن قفل.
   * ورودی: id: string، mid: number.
   * خروجی: Promise ⇐ مقدارِ (await api.post<Mascot>(`${P(….
   * اثر جانبی: فراخوانی POST {…}/{…}/unlock/.
   */
  unlock: async (id: string, mid: number) => (await api.post<Mascot>(`${P(id)}/${mid}/unlock/`)).data,
  /**
   * متدِ شیء «mascotApi.preview»: پیش‌نمایش.
   * ورودی: id: string، mid: number، body: Record<string, unknown>، signal?: AbortSignal.
   * خروجی: Promise ⇐ مقدارِ (await api.post<Preview>(`${P….
   * اثر جانبی: فراخوانی POST {…}/{…}/preview/.
   */
  preview: async (id: string, mid: number, body: Record<string, unknown>, signal?: AbortSignal) => (await api.post<Preview>(`${P(id)}/${mid}/preview/`, body, { signal })).data,
  /**
   * متدِ شیء «mascotApi.render»: رندر.
   * ورودی: id: string، mid: number، body: Record<string, unknown>.
   * خروجی: Promise ⇐ مقدارِ (await api.post<RenderItem>(`….
   * اثر جانبی: فراخوانی POST {…}/{…}/render/.
   */
  render: async (id: string, mid: number, body: Record<string, unknown>) => (await api.post<RenderItem>(`${P(id)}/${mid}/render/`, body)).data,
  /**
   * متدِ شیء «mascotApi.sticker»: sticker.
   * ورودی: id: string، mid: number، body: Record<string, unknown>.
   * خروجی: Promise ⇐ مقدارِ (await api.post<RenderItem>(`….
   * اثر جانبی: فراخوانی POST {…}/{…}/sticker/.
   */
  sticker: async (id: string, mid: number, body: Record<string, unknown>) => (await api.post<RenderItem>(`${P(id)}/${mid}/sticker/`, body)).data,
  /**
   * متدِ شیء «mascotApi.sheet»: sheet.
   * ورودی: id: string، mid: number.
   * خروجی: Promise ⇐ مقدارِ (await api.post<RenderItem>(`….
   * اثر جانبی: فراخوانی POST {…}/{…}/sheet/.
   */
  sheet: async (id: string, mid: number) => (await api.post<RenderItem>(`${P(id)}/${mid}/sheet/`)).data,
  /**
   * متدِ شیء «mascotApi.check»: بررسی.
   * ورودی: id: string، mid: number.
   * خروجی: Promise ⇐ مقدارِ (await api.post<CheckResult>(….
   * اثر جانبی: فراخوانی POST {…}/{…}/check/.
   */
  check: async (id: string, mid: number) => (await api.post<CheckResult>(`${P(id)}/${mid}/check/`)).data,
  /**
   * متدِ شیء «mascotApi.shots»: shots.
   * ورودی: id: string، mid: number، kind?: string.
   * خروجی: Promise ⇐ مقدارِ (await api.get<{ items: Rende….
   * اثر جانبی: فراخوانی GET {…}/{…}/shots/.
   */
  shots: async (id: string, mid: number, kind?: string) => (await api.get<{ items: RenderItem[] }>(`${P(id)}/${mid}/shots/`, { params: kind ? { kind } : {} })).data.items,
  /**
   * متدِ شیء «mascotApi.removeShot»: حذفِ نما.
   * ورودی: id: string، mid: number، rid: number.
   * خروجی: Promise ⇐ نتیجهٔ api.delete().
   * اثر جانبی: فراخوانی DELETE {…}/{…}/shots/{…}/.
   */
  removeShot: async (id: string, mid: number, rid: number) => api.delete(`${P(id)}/${mid}/shots/${rid}/`),
  /**
   * متدِ شیء «mascotApi.downloadPath»: دانلودِ مسیر.
   * ورودی: id: string، mid: number، rid: number.
   * خروجی: string.
   */
  downloadPath: (id: string, mid: number, rid: number) => `${P(id)}/${mid}/shots/${rid}/download/`,
};

/** خطای «ادعا» (۴۲۲) از بک‌اند: فهرستِ ادعاهای پیدا‌شده در متن. */
export function claimsOf(e: unknown): { message: string; found: Claim[] } | null {
  const d = (e as { response?: { data?: { error?: { code?: string; message?: string; found?: Claim[] } } } })?.response?.data?.error;
  return d && d.code === "claims" ? { message: d.message ?? "", found: d.found ?? [] } : null;
}

/**
 * ثابت «DEFAULT_SCENE»: صحنهٔ پیش‌فرض.
 * کلیدها: size، pose، expression، background، position، flip، prop، bubble، caption.
 */
export const DEFAULT_SCENE: Scene = {
  size: "ig_portrait", pose: "stand", expression: "happy", background: "brand", position: "center", flip: false, prop: "auto", bubble: null, caption: null,
};
