/**
 * کلاینتِ API ِ لایهٔ تلفظ (بک‌اند apps/pronunciation): تنظیمات، موتورها و اجرای آزمون.
 * نمادهای اصلی: type EngineKey، type Depth، type PronSettings، type EngineInfo، type RunSummary،
 * type EvalRunRow، type EvalRun، type Overview، ….
 * وابسته به: api/client.ts.
 * استفاده می‌شود در: features/audio/pronunciation/PronunciationPage.tsx.
 */

import { api } from "../../../api/client";

/** «تلفظ» — همان شکلِ backend/apps/pronunciation (views.py، services.py). */

export type EngineKey = "piper" | "edge" | "moss";

/**
 * نوع «Depth»: یکی از "normalize"، "lexicon"، "full".
 */
export type Depth = "normalize" | "lexicon" | "full";

export type PronSettings = { enabled: boolean; ezafe: boolean; depth: Partial<Record<EngineKey, Depth>> };

/**
 * نوع داده «EngineInfo».
 * فیلدها (7): key، label، local، native، blocked، depth، default_depth.
 */
export type EngineInfo = {
  key: EngineKey;
  label: string;
  local: boolean;
  native: string;
  blocked: boolean;
  depth: Depth;
  default_depth: Depth;
};

/**
 * نوع داده «RunSummary».
 * فیلدها (4): overall، by_tag، worse، median_sentence_wer_after.
 */
export type RunSummary = {
  overall: { n: number; before: number | null; after: number | null; delta?: number };
  by_tag: Record<string, { n: number; before: number | null; after: number | null; delta?: number }>;
  worse: { tag: string; ref: string; before: number; after: number }[];
  median_sentence_wer_after: number | null;
};

/**
 * نوع داده «EvalRunRow».
 * فیلدها (6): id، tag، ref، before، after، after_input?.
 */
export type EvalRunRow = { id: number; tag: string; ref: string; before: string | null; after: string | null; after_input?: string };

/**
 * نوع داده «EvalRun».
 * فیلدها (16): id، engine، voice، sample، depth، state، state_label، message، asr، where، baseline،
 * n و 4 مورد دیگر.
 */
export type EvalRun = {
  id: number;
  engine: EngineKey;
  voice: string;
  sample: "quick" | "full";
  depth: string;
  state: "waiting" | "running" | "done" | "failed";
  state_label: string;
  message: string;
  asr: string;
  where: string;
  baseline: boolean;
  n: number;
  summary: Partial<RunSummary>;
  created_at: string;
  finished_at: string | null;
  rows?: EvalRunRow[];
};

/**
 * نوع داده «Overview».
 * فیلدها (13): settings، engines، depths، depth_help?، local_only، node، counts، tags، latest، runs،
 * site_voices، layer_version و 1 مورد دیگر.
 */
export type Overview = {
  settings: PronSettings;
  engines: EngineInfo[];
  depths: Record<Depth, string>;
  /** توضیحِ بلندِ هر عمق (برچسب‌ها کوتاه‌اند تا در انتخابگر بریده نشوند) */
  depth_help?: Record<Depth, string>;
  local_only: boolean;
  node: { known: number; online: number; names: string[] };
  counts: { store: number; global: number; shared: number; problems: number; sentences: number; quick: number };
  tags: Record<string, string>;
  latest: Partial<Record<EngineKey, EvalRun>>;
  runs: EvalRun[];
  /** صداهای Piper که همین الان روی همین سایت نصب‌اند (عددهای سنجش برای یک صدا و یک عمق‌اند) */
  site_voices: string[];
  layer_version: string;
  is_staff: boolean;
};

/**
 * نوع داده «WordRow».
 * فیلدها (6): text، pn، source، ezafe، applied، heard_as.
 */
export type WordRow = { text: string; pn: string; source: string; ezafe: boolean; applied: boolean; heard_as: string };

/**
 * نوع داده «Preview».
 * فیلدها (6): text، normalized، words، unknown، latin_guesses، engines.
 */
export type Preview = {
  text: string;
  normalized: string;
  words: WordRow[];
  unknown: string[];
  latin_guesses: string[];
  engines: Partial<Record<EngineKey, { depth: Depth; text: string; ipa?: string; engine_words?: number; letter_words?: number }>>;
};

/**
 * نوع داده «Convert».
 * فیلدها (5): pn، respelling، ipa، ipa_ssml?، syllables.
 */
export type Convert = { pn: string; respelling: string; ipa: string; ipa_ssml?: string; syllables: number };

/**
 * نوع داده «Entry».
 * فیلدها (10): id، word، respelling، pn، note، enabled، scope، heard_as، ipa، updated_at.
 */
export type Entry = {
  id: number;
  word: string;
  respelling: string;
  pn: string;
  note: string;
  enabled: boolean;
  scope: "store" | "global";
  heard_as: string;
  ipa: string;
  updated_at: string;
};

/**
 * نوع داده «SharedRow».
 * فیلدها (7): word، pn، respelling، ipa، ipa_ssml?، category، tag.
 */
export type SharedRow = { word: string; pn: string; respelling: string; ipa: string; ipa_ssml?: string; category: string; tag: string };
export type Shared = { total: number; rows: SharedRow[]; categories: { name: string; count: number }[] };

/**
 * نوع داده «Problem».
 * فیلدها (10): id، word، source، source_label، status، context، engine، detail، count، updated_at.
 */
export type Problem = {
  id: number;
  word: string;
  source: string;
  source_label: string;
  status: "open" | "fixed" | "ignored";
  context: string;
  engine: string;
  detail: string;
  count: number;
  updated_at: string;
};

/**
 * نوع «Listen» = | { state: "ready"; url: string; engine: EngineKey; variant: string } | { state:
 * "queued"….
 */
export type Listen =
  | { state: "ready"; url: string; engine: EngineKey; variant: string }
  | { state: "queued" | "running"; token: string; engine: EngineKey; variant: string; message?: string }
  | { state: "failed"; message: string };

/** نمونه‌های پیش/پس که روی سرور ساخته شده؛ فایل‌ها فقط با ورود شنیده می‌شوند */
export type SampleLine = { group: string; text: string; spoken: string; files: Record<string, Record<string, string>> };

/**
 * نوع داده «SampleSet».
 * فیلدها (8): id، title، note، created، layer_version، variants، voices، lines.
 */
export type SampleSet = {
  id: string; title: string; note: string; created: string; layer_version: string;
  variants: { key: string; label: string }[]; voices: { key: string; label: string }[]; lines: SampleLine[];
};

/**
 * تابع «P»: p.
 * ورودی: id: string.
 * خروجی: string.
 */
const P = (id: string) => `/stores/${id}/pronunciation`;

/**
 * تابع «loadOverview»: بارگذاریِ نمای کلی.
 * ورودی: id: string.
 * خروجی: Promise ⇐ مقدارِ (await api.get<Overview>(`${P….
 * اثر جانبی: فراخوانی GET {…}/.
 */
export const loadOverview = async (id: string) => (await api.get<Overview>(`${P(id)}/`)).data;

/**
 * تابع «saveSettings»: ذخیرهٔ تنظیمات.
 * ورودی: id: string، body: Partial<PronSettings>.
 * خروجی: Promise ⇐ مقدارِ (await api.patch<PronSettings….
 * اثر جانبی: فراخوانی PATCH {…}/settings/.
 */
export const saveSettings = async (id: string, body: Partial<PronSettings>) =>
  (await api.patch<PronSettings>(`${P(id)}/settings/`, body)).data;

/**
 * تابع «preview»: پیش‌نمایش.
 * ورودی: id: string، text: string، depth?: Depth | "".
 * خروجی: Promise ⇐ مقدارِ (await api.post<Preview>(`${P….
 * اثر جانبی: فراخوانی POST {…}/preview/.
 */
export const preview = async (id: string, text: string, depth?: Depth | "") =>
  (await api.post<Preview>(`${P(id)}/preview/`, { text, ...(depth ? { depth } : {}) })).data;

/**
 * تابع «convert»: تبدیل.
 * ورودی: id: string، respelling: string.
 * خروجی: Promise ⇐ مقدارِ (await api.post<Convert>(`${P….
 * اثر جانبی: فراخوانی POST {…}/convert/.
 */
export const convert = async (id: string, respelling: string) =>
  (await api.post<Convert>(`${P(id)}/convert/`, { respelling })).data;

/**
 * تابع «listen»: گوش‌دادن.
 * ورودی: id: string، text: string، engine: EngineKey، variant: "before" | "after"، depth?: Depth |
 * "".
 * خروجی: Promise ⇐ مقدارِ (await api.post<Listen>(`${P(….
 * اثر جانبی: فراخوانی POST {…}/listen/.
 */
export const listen = async (id: string, text: string, engine: EngineKey, variant: "before" | "after", depth?: Depth | "") =>
  (await api.post<Listen>(`${P(id)}/listen/`, { text, engine, variant, ...(depth ? { depth } : {}) })).data;

/**
 * تابع «listenResult»: نتیجهٔ گوش‌دادن.
 * ورودی: id: string، token: string.
 * خروجی: Promise ⇐ مقدارِ (await api.get<Listen>(`${P(i….
 * اثر جانبی: فراخوانی GET {…}/listen/{…}/.
 */
export const listenResult = async (id: string, token: string) => (await api.get<Listen>(`${P(id)}/listen/${token}/`)).data;

/**
 * تابع «loadShared»: بارگذاریِ مشترک.
 * ورودی: id: string، q: string، category: string.
 * خروجی: Promise ⇐ مقدارِ (await api.get<Shared>(`${P(i….
 * اثر جانبی: فراخوانی GET {…}/shared/.
 */
export const loadShared = async (id: string, q: string, category: string) =>
  (await api.get<Shared>(`${P(id)}/shared/`, { params: { q, category, limit: 300 } })).data;

/**
 * تابع «loadLexicon»: بارگذاریِ lexicon.
 * ورودی: id: string، scope: "store" | "global"، q = "".
 * خروجی: Promise ⇐ مقدارِ (await api.get<{ scope: strin….
 * اثر جانبی: فراخوانی GET {…}/lexicon/.
 */
export const loadLexicon = async (id: string, scope: "store" | "global", q = "") =>
  (await api.get<{ scope: string; rows: Entry[] }>(`${P(id)}/lexicon/`, { params: { scope, q } })).data.rows;

/**
 * تابع «saveEntry»: ذخیرهٔ ورودی.
 * ورودی: id: string، body: { word: string; respelling: strin…، pk?: number.
 * خروجی: Promise ⇐ مقدارِ (pk ? await api.patch<Entry>(….
 * اثر جانبی: فراخوانی PATCH {…}/lexicon/{…}/، POST {…}/lexicon/.
 */
export const saveEntry = async (id: string, body: { word: string; respelling: string; note?: string; scope?: string }, pk?: number) =>
  (pk
    ? await api.patch<Entry>(`${P(id)}/lexicon/${pk}/`, body)
    : await api.post<Entry>(`${P(id)}/lexicon/`, body)
  ).data;

/**
 * تابع «deleteEntry»: حذفِ ورودی.
 * ورودی: id: string، pk: number.
 * خروجی: Promise ⇐ نتیجهٔ api.delete().
 * اثر جانبی: فراخوانی DELETE {…}/lexicon/{…}/.
 */
export const deleteEntry = async (id: string, pk: number) => api.delete(`${P(id)}/lexicon/${pk}/`);

/**
 * تابع «loadProblems»: بارگذاریِ problems.
 * ورودی: id: string، status = "open".
 * خروجی: Promise ⇐ مقدارِ (await api.get<{ rows: Proble….
 * اثر جانبی: فراخوانی GET {…}/problems/.
 */
export const loadProblems = async (id: string, status = "open") =>
  (await api.get<{ rows: Problem[] }>(`${P(id)}/problems/`, { params: { status } })).data.rows;

/**
 * تابع «addProblem»: افزودنِ مشکل.
 * ورودی: id: string، word: string، context = ""، engine = "".
 * خروجی: Promise ⇐ مقدارِ (await api.post<Problem>(`${P….
 * اثر جانبی: فراخوانی POST {…}/problems/.
 */
export const addProblem = async (id: string, word: string, context = "", engine = "") =>
  (await api.post<Problem>(`${P(id)}/problems/`, { word, context, engine })).data;

/**
 * تابع «patchProblem»: مشکلِ اصلاح.
 * ورودی: id: string، pk: number، body: { status?: string; respelling?: s….
 * خروجی: Promise ⇐ مقدارِ (await api.patch<{ problem: P….
 * اثر جانبی: فراخوانی PATCH {…}/problems/{…}/.
 */
export const patchProblem = async (id: string, pk: number, body: { status?: string; respelling?: string }) =>
  (await api.patch<{ problem: Problem; entry?: Entry }>(`${P(id)}/problems/${pk}/`, body)).data;

/**
 * تابع «deleteProblem»: حذفِ مشکل.
 * ورودی: id: string، pk: number.
 * خروجی: Promise ⇐ نتیجهٔ api.delete().
 * اثر جانبی: فراخوانی DELETE {…}/problems/{…}/.
 */
export const deleteProblem = async (id: string, pk: number) => api.delete(`${P(id)}/problems/${pk}/`);

/**
 * تابع «loadRuns»: بارگذاریِ runs.
 * ورودی: id: string.
 * خروجی: Promise ⇐ مقدارِ (await api.get<{ runs: EvalRu….
 * اثر جانبی: فراخوانی GET {…}/eval/.
 */
export const loadRuns = async (id: string) => (await api.get<{ runs: EvalRun[]; tags: Record<string, string> }>(`${P(id)}/eval/`)).data;

/**
 * تابع «loadRun»: بارگذاریِ اجرا.
 * ورودی: id: string، pk: number.
 * خروجی: Promise ⇐ مقدارِ (await api.get<EvalRun>(`${P(….
 * اثر جانبی: فراخوانی GET {…}/eval/{…}/.
 */
export const loadRun = async (id: string, pk: number) => (await api.get<EvalRun>(`${P(id)}/eval/${pk}/`)).data;

/**
 * تابع «startRun»: شروعِ اجرا.
 * ورودی: id: string، engine: EngineKey، sample: "quick" | "full".
 * خروجی: Promise ⇐ مقدارِ (await api.post<EvalRun>(`${P….
 * اثر جانبی: فراخوانی POST {…}/eval/.
 */
export const startRun = async (id: string, engine: EngineKey, sample: "quick" | "full") =>
  (await api.post<EvalRun>(`${P(id)}/eval/`, { engine, sample })).data;

/**
 * تابع «loadSamples»: بارگذاریِ نمونه.
 * ورودی: id: string.
 * خروجی: Promise ⇐ مقدارِ (await api.get<{ sets: Sample….
 * اثر جانبی: فراخوانی GET {…}/samples/.
 */
export const loadSamples = async (id: string) => (await api.get<{ sets: SampleSet[] }>(`${P(id)}/samples/`)).data.sets;

/**
 * نوع داده «EzafeRow».
 * فیلدها (11): set، set_label، which، sentences، gold، said، correct، wrong، missing، precision،
 * recall.
 */
export type EzafeRow = {
  set: "main" | "heldout" | "det" | "det_heldout";
  set_label: string;
  which: "before" | "previous" | "after";
  sentences: number;
  gold: number;
  said: number;
  correct: number;
  wrong: number;
  missing: number;
  precision: number;
  recall: number;
};

/**
 * تابع «loadEzafeCheck»: بارگذاریِ بررسیِ اضافه.
 * ورودی: id: string.
 * خروجی: Promise ⇐ مقدارِ (await api.get<{ version: str….
 * اثر جانبی: فراخوانی GET {…}/ezafe-check/.
 */
export const loadEzafeCheck = async (id: string) => (await api.get<{ version: string; rows: EzafeRow[] }>(`${P(id)}/ezafe-check/`)).data;
