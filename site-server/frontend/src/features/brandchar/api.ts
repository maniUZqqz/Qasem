/**
 * کلاینتِ API ِ شخصیتِ برند (بک‌اند apps/brandchar): مسیرها، لایه‌ها، نمایه، صحنه‌ها.
 * نمادهای اصلی: type PathPt، type UnitPath، type Anchor، type LayerShape، type Layer، type CharDoc،
 * type PaletteRow، type CheckResult، ….
 * وابسته به: api/client.ts، components/QueuedAi.tsx.
 * استفاده می‌شود در: features/brandchar/AgentVoice.tsx، features/brandchar/BrandCharLayout.tsx،
 * features/brandchar/BrandHeroFill.tsx، features/brandchar/BrandPickButton.tsx و 11 فایل دیگر.
 */

import { api } from "../../api/client";
import type { Queued } from "../../components/QueuedAi";

/** «شخصیتِ برند» — همان شکلِ backend/apps/brandchar (views.py، services.py، persona.py). */

// ───────────────────────────── سندِ شخصیت

/**
 * نوع داده «PathPt».
 * فیلدها (4): x، y، hi، ho.
 */
export type PathPt = { x: number; y: number; hi: [number, number] | null; ho: [number, number] | null };
export type UnitPath = { closed: boolean; pts: PathPt[] };

/**
 * نوع «Anchor»: یکی از "world"، "head"، "body"، "hand".
 */
export type Anchor = "world" | "head" | "body" | "hand";

/**
 * نوع «LayerShape»: یکی از "rect"، "ellipse"، "line"، "path".
 */
export type LayerShape = "rect" | "ellipse" | "line" | "path";

/**
 * نوع داده «Layer».
 * فیلدها (17): id، name، shape، anchor، box، fill، stroke، sw، opacity، above، hidden، locked و 5
 * مورد دیگر.
 */
export type Layer = {
  id: string;
  name: string;
  shape: LayerShape;
  anchor: Anchor;
  box: { cx: number; cy: number; w: number; h: number; rot: number };
  fill: string | null;
  stroke: string | null;
  sw: number;
  opacity: number;
  above: boolean;
  hidden: boolean;
  locked: boolean;
  radius: number;
  flip_x: boolean;
  link: string;
  shape_id: string;
  path?: UnitPath;
};

/**
 * نوع داده «CharDoc».
 * فیلدها (34): name، style، body، head_style، eye_style، brows، nose، hair، hat، neck، extra، outfit
 * و 22 مورد دیگر.
 */
export type CharDoc = {
  name: string;
  style: string;
  body: string;
  head_style: string;
  eye_style: string;
  brows: string;
  nose: string;
  hair: string;
  hat: string;
  neck: string;
  extra: string;
  outfit: string;
  bottoms: string;
  shoes_type: string;
  prop: string;
  logo: string;
  blush: boolean;
  freckles: boolean;
  beard: boolean;
  skin: string;
  hair_colour: string;
  top: string;
  top2: string;
  bottom: string;
  shoes: string;
  hat_colour: string;
  neck_colour: string;
  extra_colour: string;
  prop_colour: string;
  outline: string;
  limb_colour: string;
  head_fill: string;
  line_width: number;
  layers: Layer[];
};

/**
 * نوع داده «PaletteRow».
 * فیلدها (4): role، hex، name، name_fa?.
 */
export type PaletteRow = { role: string; hex: string; name: string; name_fa?: string };

/**
 * نوع داده «CheckResult».
 * فیلدها (8): at?، ok?، passed?، total?، seconds?، version?، style?، failed?.
 */
export type CheckResult = { at?: string; ok?: boolean; passed?: number; total?: number; seconds?: number; version?: number; style?: string; failed?: { pose: string; size: string; notes: string[] }[] };

/**
 * نوع داده «Character».
 * فیلدها (22): id، name، role، role_fa، doc، palette، version، locked، locked_at، is_primary،
 * brand_colours، check و 10 مورد دیگر.
 */
export type Character = {
  id: number;
  name: string;
  role: string;
  role_fa: string;
  doc: CharDoc;
  palette: PaletteRow[];
  version: number;
  locked: boolean;
  locked_at: string | null;
  is_primary: boolean;
  brand_colours: string[];
  check: CheckResult;
  concept: Record<string, unknown>;
  has_logo: boolean;
  style: string;
  style_fa: string;
  shots: number;
  stickers: number;
  mascot: number | null;
  cover?: string | null;
  /** «bust» = کارتِ پایدار (نیم‌تنهٔ شفافِ نسخهٔ فعلی)؛ «other» = فعلاً چیزِ دیگری؛ «» = هنوز خروجی‌ای نیست */
  cover_kind?: "bust" | "other" | "";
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
 * نوع داده «StyleInfo».
 * فیلدها (4): key، fa، hint، vector.
 */
export type StyleInfo = { key: string; fa: string; hint: string; vector: boolean };

/**
 * نوع داده «Options».
 * فیلدها (16): poses، pose_tags، expressions، backgrounds، sizes، choices، bools، skin_presets،
 * colour_keys، styles، anchors، layer_shapes و 4 مورد دیگر.
 */
export type Options = {
  poses: PoseInfo[];
  pose_tags: { key: string; fa: string; poses: string[] }[];
  expressions: Option[];
  backgrounds: BackgroundInfo[];
  sizes: SizeInfo[];
  choices: Record<string, Option[]>;
  bools: Option[];
  skin_presets: { hex: string; fa: string }[];
  colour_keys: Option[];
  styles: StyleInfo[];
  anchors: Option[];
  layer_shapes: Option[];
  bubble_kinds: Option[];
  positions: Option[];
  crops: Option[];
  limits: { max_layers: number; max_points: number };
};

// ───────────────────────────── شخصیتِ گفتار

/**
 * نوع داده «PersonaData».
 * فیلدها (17): name، archetype، secondary، tagline، summary، audience، tone، values، do_words،
 * dont_words، catchphrases، emoji و 5 مورد دیگر.
 */
export type PersonaData = {
  name: string;
  archetype: string;
  secondary: string;
  tagline: string;
  summary: string;
  audience: string;
  tone: Record<string, number>;
  values: string[];
  do_words: string[];
  dont_words: string[];
  catchphrases: string[];
  emoji: string;
  address: string;
  greeting: string;
  signoff: string;
  sample_lines: { situation: string; text: string }[];
  voice: { voice_id: string; speed: number; gender: string };
};

/**
 * نوع داده «PersonaPublic».
 * فیلدها (12): exists، data، version، locked، locked_at، active، source، score، archetype_fa،
 * archetype_about، tone_words، updated_at.
 */
export type PersonaPublic = {
  exists: boolean;
  data: PersonaData;
  version: number;
  locked: boolean;
  locked_at: string | null;
  active: boolean;
  source: string;
  score: { done: number; total: number; missing: string[] };
  archetype_fa: string;
  archetype_about: string;
  tone_words: string[];
  updated_at: string | null;
};

/**
 * نوع «PersonaInfo» = PersonaPublic & { archetypes: { key: string; fa: string; en: string; about:
 * string; tone:….
 */
export type PersonaInfo = PersonaPublic & {
  archetypes: { key: string; fa: string; en: string; about: string; tone: Record<string, number>; values: string[] }[];
  sliders: { key: string; label: string; low: string; high: string }[];
  emoji_policies: Option[];
  address: Option[];
  situations: Option[];
  limits: Record<string, number>;
  voices: { id?: string; name?: string; gender?: string; group?: string; available?: boolean; why?: string }[];
};

/**
 * نوع داده «PersonaDraft».
 * فیلدها (8): persona، sources، notes، origin، ai، brief?، score، queued?.
 */
export type PersonaDraft = { persona: PersonaData; sources: { fact: string; source: string }[]; notes: string[]; origin: string; ai: { used: boolean; reason: string; label: string }; brief?: { given: boolean; applied: string[]; used_by_ai: boolean } | null; score: PersonaPublic["score"]; queued?: Queued };

// ───────────────────────────── نمای کلی

/**
 * نوع داده «UsageSurface».
 * فیلدها (5): key، fa، about، page، count.
 */
export type UsageSurface = { key: string; fa: string; about: string; page: string; count: number };

/**
 * نوع داده «Usage».
 * فیلدها (4): surfaces، total، persona_active، injection.
 */
export type Usage = { surfaces: UsageSurface[]; total: number; persona_active: boolean; injection: { key: string; fa: string; kind: string; active: boolean }[] };

/**
 * نوع داده «Overview».
 * فیلدها (10): store، roles، options، lines، characters، persona، limits، usage، has_facts، notes.
 */
export type Overview = {
  store: { id: number; name: string; colors: string[]; has_logo: boolean };
  roles: Role[];
  options: Options;
  lines: { text: string; source: string }[];
  characters: Character[];
  persona: PersonaPublic;
  limits: { max_characters: number; max_text: number; max_renders: number };
  usage: Usage;
  has_facts: boolean;
  notes: string[];
};

// ───────────────────────────── خروجی‌ها و کار

/**
 * نوع داده «Qa».
 * فیلدها (5): ok، score، colours، notes، scope.
 */
export type Qa = { ok: boolean; score: number | null; colours: { role: string; hex: string; name: string; name_fa?: string; found: boolean; share: number }[]; notes: string[]; scope: string };
export type Claim = { code: string; label_fa: string; term: string };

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
 * ثابت «DEFAULT_SCENE»: صحنهٔ پیش‌فرض.
 * کلیدها: size، pose، expression، background، position، flip، prop، bubble، caption.
 */
export const DEFAULT_SCENE: Scene = { size: "ig_portrait", pose: "stand", expression: "happy", background: "brand", position: "center", flip: false, prop: "auto", bubble: null, caption: null };

/**
 * نوع داده «AssetRow».
 * فیلدها (7): id، title، thumb، url، width، height، has_alpha.
 */
export type AssetRow = { id: number; title: string; thumb: string | null; url: string | null; width: number; height: number; has_alpha: boolean };

/**
 * نوع داده «RenderItem».
 * فیلدها (15): id، character، kind، kind_fa، version، locked، params، qa، width، height، asset،
 * created_at و 3 مورد دیگر.
 */
export type RenderItem = {
  id: number;
  character: number;
  kind: "shot" | "sticker" | "sheet" | "svg" | "pdf" | "ai" | "template";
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

/**
 * نوع داده «Preview».
 * فیلدها (7): image، width، height، qa، claims، claims_message، prop.
 */
export type Preview = { image: string; width: number; height: number; qa: Qa; claims: Claim[]; claims_message: string; prop: string };

/**
 * نوع داده «SvgOut».
 * فیلدها (5): svg، embedded، view، anchors?، head?.
 */
export type SvgOut = { svg: string; embedded: boolean; view: number[]; anchors?: Record<Anchor, number[]>; head?: number[] };

/**
 * نوع داده «ConceptOption».
 * فیلدها (8): index، title، why، source، doc، preview?، prop?، prop_fa?.
 */
export type ConceptOption = { index: number; title: string; why: string; source: string; doc: CharDoc; preview?: string; prop?: string; prop_fa?: string };

/**
 * نوع داده «Concept».
 * فیلدها (9): id، description، options، source، note، chosen، character، created_at، queued?.
 */
export type Concept = { id: number; description: string; options: ConceptOption[]; source: string; note: string; chosen: number | null; character: number | null; created_at: string; queued?: Queued };

/**
 * نوع داده «NodeStatus».
 * فیلدها (8): known، online، ready، kind_known، profiles، identity_tools، agent، note.
 */
export type NodeStatus = { known: boolean; online: boolean; ready: boolean; kind_known: boolean; profiles: string[]; identity_tools: string[]; agent: string; note: string };

/**
 * نوع داده «AiJob».
 * فیلدها (16): id، character، mode، mode_fa، look، look_fa، pose، state، state_fa، message، error،
 * check و 4 مورد دیگر.
 */
export type AiJob = {
  id: number;
  character: number;
  mode: string;
  mode_fa: string;
  look: string;
  look_fa: string;
  pose: string;
  state: "queued" | "running" | "done" | "failed";
  state_fa: string;
  message: string;
  error: string;
  check: { ok?: boolean; palette_score?: number | null; silhouette?: number | null; notes?: string[] };
  progress: number;
  asset: AssetRow | null;
  sticker: AssetRow | null;
  created_at: string;
};

/**
 * نوع داده «TemplateRow».
 * فیلدها (12): id، fa، size، size_fa، aspect، w، h، pose، expression، bubble، caption، kind.
 */
export type TemplateRow = { id: string; fa: string; size: string; size_fa: string; aspect: string; w: number; h: number; pose: string; expression: string; bubble: string; caption: string; kind: string };

/**
 * نوع «MotionScene» = Record<string, unknown>.
 */
export type MotionScene = Record<string, unknown>;

/**
 * تابع «P»: p.
 * ورودی: id: string.
 * خروجی: string.
 */
const P = (id: string) => `/stores/${id}/brand-character`;

/**
 * ثابت «bcApi»: bc API.
 * کلیدها: overview، node، persona، savePersona، personaDraft، personaLock، personaUnlock،
 * personaActive، personaVersions، personaRestore و 36 مورد دیگر.
 */
export const bcApi = {
  /**
   * متدِ شیء «bcApi.overview»: نمای کلی.
   * ورودی: id: string.
   * خروجی: Promise ⇐ مقدارِ (await api.get<Overview>(`${P….
   * اثر جانبی: فراخوانی GET {…}/.
   */
  overview: async (id: string) => (await api.get<Overview>(`${P(id)}/`)).data,
  /**
   * متدِ شیء «bcApi.node»: نود.
   * ورودی: id: string.
   * خروجی: Promise ⇐ مقدارِ (await api.get<NodeStatus>(`$….
   * اثر جانبی: فراخوانی GET {…}/node/.
   */
  node: async (id: string) => (await api.get<NodeStatus>(`${P(id)}/node/`)).data,
  // شخصیتِ گفتار
  persona: async (id: string) => (await api.get<PersonaInfo>(`${P(id)}/persona/`)).data,
  /**
   * متدِ شیء «bcApi.savePersona»: ذخیرهٔ پرسونا.
   * ورودی: id: string، data: PersonaData، source = "manual".
   * خروجی: Promise ⇐ مقدارِ (await api.put<PersonaPublic>….
   * اثر جانبی: فراخوانی PUT {…}/persona/.
   */
  savePersona: async (id: string, data: PersonaData, source = "manual") => (await api.put<PersonaPublic>(`${P(id)}/persona/`, { data, source })).data,
  /**
   * متدِ شیء «bcApi.personaDraft»: پیش‌نویسِ پرسونا.
   * ورودی: id: string، brief: string، useAi: boolean.
   * خروجی: Promise ⇐ مقدارِ (await api.post<PersonaDraft>….
   * اثر جانبی: فراخوانی POST {…}/persona/draft/.
   */
  personaDraft: async (id: string, brief: string, useAi: boolean) => (await api.post<PersonaDraft>(`${P(id)}/persona/draft/`, { brief, use_ai: useAi })).data,
  /**
   * متدِ شیء «bcApi.personaLock»: lock پرسونا.
   * ورودی: id: string.
   * خروجی: Promise ⇐ مقدارِ (await api.post<PersonaPublic….
   * اثر جانبی: فراخوانی POST {…}/persona/lock/.
   */
  personaLock: async (id: string) => (await api.post<PersonaPublic>(`${P(id)}/persona/lock/`, {})).data,
  /**
   * متدِ شیء «bcApi.personaUnlock»: unlock پرسونا.
   * ورودی: id: string.
   * خروجی: Promise ⇐ مقدارِ (await api.post<PersonaPublic….
   * اثر جانبی: فراخوانی POST {…}/persona/unlock/.
   */
  personaUnlock: async (id: string) => (await api.post<PersonaPublic>(`${P(id)}/persona/unlock/`, {})).data,
  /**
   * متدِ شیء «bcApi.personaActive»: فعالِ پرسونا.
   * ورودی: id: string، active: boolean.
   * خروجی: Promise ⇐ مقدارِ (await api.post<PersonaPublic….
   * اثر جانبی: فراخوانی POST {…}/persona/active/.
   */
  personaActive: async (id: string, active: boolean) => (await api.post<PersonaPublic>(`${P(id)}/persona/active/`, { active })).data,
  /**
   * متدِ شیء «bcApi.personaVersions»: نسخهٔ پرسونا.
   * ورودی: id: string.
   * خروجی: Promise ⇐ مقدارِ (await api.get<{ items: { ver….
   * اثر جانبی: فراخوانی GET {…}/persona/versions/.
   */
  personaVersions: async (id: string) => (await api.get<{ items: { version: number; source: string; note: string; created_at: string; name: string }[] }>(`${P(id)}/persona/versions/`)).data.items,
  /**
   * متدِ شیء «bcApi.personaRestore»: restore پرسونا.
   * ورودی: id: string، version: number.
   * خروجی: Promise ⇐ مقدارِ (await api.post<PersonaPublic….
   * اثر جانبی: فراخوانی POST {…}/persona/restore/.
   */
  personaRestore: async (id: string, version: number) => (await api.post<PersonaPublic>(`${P(id)}/persona/restore/`, { version })).data,
  /**
   * متدِ شیء «bcApi.personaPrompt»: پرامپتِ پرسونا.
   * ورودی: id: string، kind: string.
   * خروجی: Promise ⇐ مقدارِ (await api.get<{ text: string….
   * اثر جانبی: فراخوانی GET {…}/persona/prompt/.
   */
  personaPrompt: async (id: string, kind: string) => (await api.get<{ text: string; chars: number; limit: number; active: boolean }>(`${P(id)}/persona/prompt/`, { params: { kind } })).data,
  // شخصیتِ دیداری
  create: async (id: string, body: Record<string, unknown>) => (await api.post<Character>(`${P(id)}/characters/`, body)).data,
  /**
   * متدِ شیء «bcApi.patch»: اصلاح.
   * ورودی: id: string، cid: number، body: Record<string, unknown>.
   * خروجی: Promise ⇐ مقدارِ (await api.patch<Character>(`….
   * اثر جانبی: فراخوانی PATCH {…}/characters/{…}/.
   */
  patch: async (id: string, cid: number, body: Record<string, unknown>) => (await api.patch<Character>(`${P(id)}/characters/${cid}/`, body)).data,
  /**
   * متدِ شیء «bcApi.remove»: حذف.
   * ورودی: id: string، cid: number.
   * خروجی: Promise ⇐ نتیجهٔ api.delete().
   * اثر جانبی: فراخوانی DELETE {…}/characters/{…}/.
   */
  remove: async (id: string, cid: number) => api.delete(`${P(id)}/characters/${cid}/`),
  /**
   * متدِ شیء «bcApi.lock»: قفل.
   * ورودی: id: string، cid: number.
   * خروجی: Promise ⇐ مقدارِ (await api.post<Character>(`$….
   * اثر جانبی: فراخوانی POST {…}/characters/{…}/lock/.
   */
  lock: async (id: string, cid: number) => (await api.post<Character>(`${P(id)}/characters/${cid}/lock/`, {})).data,
  /**
   * متدِ شیء «bcApi.unlock»: بازکردن قفل.
   * ورودی: id: string، cid: number.
   * خروجی: Promise ⇐ مقدارِ (await api.post<Character>(`$….
   * اثر جانبی: فراخوانی POST {…}/characters/{…}/unlock/.
   */
  unlock: async (id: string, cid: number) => (await api.post<Character>(`${P(id)}/characters/${cid}/unlock/`, {})).data,
  /**
   * متدِ شیء «bcApi.primary»: primary.
   * ورودی: id: string، cid: number.
   * خروجی: Promise ⇐ مقدارِ (await api.post<Character>(`$….
   * اثر جانبی: فراخوانی POST {…}/characters/{…}/primary/.
   */
  primary: async (id: string, cid: number) => (await api.post<Character>(`${P(id)}/characters/${cid}/primary/`, {})).data,
  /**
   * متدِ شیء «bcApi.publishMascot»: انتشارِ ماسکوت.
   * ورودی: id: string، cid: number.
   * خروجی: Promise ⇐ مقدارِ (await api.post<{ mascot: num….
   * اثر جانبی: فراخوانی POST {…}/characters/{…}/publish-mascot/.
   */
  publishMascot: async (id: string, cid: number) => (await api.post<{ mascot: number }>(`${P(id)}/characters/${cid}/publish-mascot/`, {})).data,
  /**
   * متدِ شیء «bcApi.check»: بررسی.
   * ورودی: id: string، cid: number.
   * خروجی: Promise ⇐ مقدارِ (await api.post<CheckResult>(….
   * اثر جانبی: فراخوانی POST {…}/characters/{…}/check/.
   */
  check: async (id: string, cid: number) => (await api.post<CheckResult>(`${P(id)}/characters/${cid}/check/`, {})).data,
  /**
   * متدِ شیء «bcApi.cover»: cover.
   * ورودی: id: string، cid: number.
   * خروجی: Promise ⇐ مقدارِ (await api.post<Character>(`$….
   * اثر جانبی: فراخوانی POST {…}/characters/{…}/cover/.
   */
  cover: async (id: string, cid: number) => (await api.post<Character>(`${P(id)}/characters/${cid}/cover/`, {})).data,
  /**
   * متدِ شیء «bcApi.versions»: نسخه.
   * ورودی: id: string، cid: number.
   * خروجی: Promise ⇐ مقدارِ (await api.get<{ items: { ver….
   * اثر جانبی: فراخوانی GET {…}/characters/{…}/versions/.
   */
  versions: async (id: string, cid: number) => (await api.get<{ items: { version: number; note: string; created_at: string; style: string }[] }>(`${P(id)}/characters/${cid}/versions/`)).data.items,
  /**
   * متدِ شیء «bcApi.restore»: بازیابی.
   * ورودی: id: string، cid: number، version: number.
   * خروجی: Promise ⇐ مقدارِ (await api.post<Character>(`$….
   * اثر جانبی: فراخوانی POST {…}/characters/{…}/restore/.
   */
  restore: async (id: string, cid: number, version: number) => (await api.post<Character>(`${P(id)}/characters/${cid}/restore/`, { version })).data,
  /**
   * متدِ شیء «bcApi.preview»: پیش‌نمایش.
   * ورودی: id: string، cid: number، body: Record<string, unknown>، signal?: AbortSignal.
   * خروجی: Promise ⇐ مقدارِ (await api.post<Preview>(`${P….
   * اثر جانبی: فراخوانی POST {…}/characters/{…}/preview/.
   */
  preview: async (id: string, cid: number, body: Record<string, unknown>, signal?: AbortSignal) => (await api.post<Preview>(`${P(id)}/characters/${cid}/preview/`, body, { signal })).data,
  /**
   * متدِ شیء «bcApi.svg»: SVG.
   * ورودی: id: string، cid: number، body: Record<string, unknown>، signal?: AbortSignal.
   * خروجی: Promise ⇐ مقدارِ (await api.post<SvgOut>(`${P(….
   * اثر جانبی: فراخوانی POST {…}/characters/{…}/svg/.
   */
  svg: async (id: string, cid: number, body: Record<string, unknown>, signal?: AbortSignal) => (await api.post<SvgOut>(`${P(id)}/characters/${cid}/svg/`, body, { signal })).data,
  /**
   * متدِ شیء «bcApi.render»: رندر.
   * ورودی: id: string، cid: number، body: Record<string, unknown>.
   * خروجی: Promise ⇐ مقدارِ (await api.post<RenderItem>(`….
   * اثر جانبی: فراخوانی POST {…}/characters/{…}/render/.
   */
  render: async (id: string, cid: number, body: Record<string, unknown>) => (await api.post<RenderItem>(`${P(id)}/characters/${cid}/render/`, body)).data,
  /**
   * متدِ شیء «bcApi.sticker»: sticker.
   * ورودی: id: string، cid: number، body: Record<string, unknown>.
   * خروجی: Promise ⇐ مقدارِ (await api.post<RenderItem>(`….
   * اثر جانبی: فراخوانی POST {…}/characters/{…}/sticker/.
   */
  sticker: async (id: string, cid: number, body: Record<string, unknown>) => (await api.post<RenderItem>(`${P(id)}/characters/${cid}/sticker/`, body)).data,
  /**
   * متدِ شیء «bcApi.sheet»: sheet.
   * ورودی: id: string، cid: number.
   * خروجی: Promise ⇐ مقدارِ (await api.post<RenderItem>(`….
   * اثر جانبی: فراخوانی POST {…}/characters/{…}/sheet/.
   */
  sheet: async (id: string, cid: number) => (await api.post<RenderItem>(`${P(id)}/characters/${cid}/sheet/`, {})).data,
  /**
   * متدِ شیء «bcApi.sheetPdf»: sheet pdf.
   * ورودی: id: string، cid: number.
   * خروجی: Promise ⇐ مقدارِ (await api.post<RenderItem>(`….
   * اثر جانبی: فراخوانی POST {…}/characters/{…}/sheet-pdf/.
   */
  sheetPdf: async (id: string, cid: number) => (await api.post<RenderItem>(`${P(id)}/characters/${cid}/sheet-pdf/`, {})).data,
  /**
   * متدِ شیء «bcApi.svgFile»: فایلِ SVG.
   * ورودی: id: string، cid: number، body: Record<string, unknown>.
   * خروجی: Promise ⇐ مقدارِ (await api.post<RenderItem>(`….
   * اثر جانبی: فراخوانی POST {…}/characters/{…}/svg-file/.
   */
  svgFile: async (id: string, cid: number, body: Record<string, unknown>) => (await api.post<RenderItem>(`${P(id)}/characters/${cid}/svg-file/`, body)).data,
  /**
   * متدِ شیء «bcApi.renders»: renders.
   * ورودی: id: string، cid: number، kind?: string، limit = 60.
   * خروجی: Promise ⇐ مقدارِ (await api.get<{ items: Rende….
   * اثر جانبی: فراخوانی GET {…}/characters/{…}/renders/.
   */
  renders: async (id: string, cid: number, kind?: string, limit = 60) => (await api.get<{ items: RenderItem[] }>(`${P(id)}/characters/${cid}/renders/`, { params: { ...(kind ? { kind } : {}), limit } })).data.items,
  /**
   * متدِ شیء «bcApi.removeRender»: حذفِ رندر.
   * ورودی: id: string، cid: number، rid: number.
   * خروجی: Promise ⇐ نتیجهٔ api.delete().
   * اثر جانبی: فراخوانی DELETE {…}/characters/{…}/renders/{…}/.
   */
  removeRender: async (id: string, cid: number, rid: number) => api.delete(`${P(id)}/characters/${cid}/renders/${rid}/`),
  /**
   * متدِ شیء «bcApi.downloadPath»: دانلودِ مسیر.
   * ورودی: id: string، cid: number، rid: number.
   * خروجی: string.
   */
  downloadPath: (id: string, cid: number, rid: number) => `${P(id)}/characters/${cid}/renders/${rid}/download/`,
  /**
   * متدِ شیء «bcApi.exportPath»: خروجی‌گرفتن ازِ مسیر.
   * ورودی: id: string، cid: number.
   * خروجی: string.
   */
  exportPath: (id: string, cid: number) => `${P(id)}/characters/${cid}/export/`,
  // ایده و هوش مصنوعی
  concepts: async (id: string, description: string, useAi = true) => (await api.post<Concept>(`${P(id)}/concepts/`, { description, use_ai: useAi })).data,
  /**
   * متدِ شیء «bcApi.conceptList»: concept فهرست.
   * ورودی: id: string.
   * خروجی: Promise ⇐ مقدارِ (await api.get<{ items: Conce….
   * اثر جانبی: فراخوانی GET {…}/concepts/.
   */
  conceptList: async (id: string) => (await api.get<{ items: Concept[] }>(`${P(id)}/concepts/`)).data.items,
  /**
   * متدِ شیء «bcApi.choose»: انتخاب.
   * ورودی: id: string، cid: number، index: number، name?: string.
   * خروجی: Promise ⇐ مقدارِ (await api.post<{ character: ….
   * اثر جانبی: فراخوانی POST {…}/concepts/{…}/choose/.
   */
  choose: async (id: string, cid: number, index: number, name?: string) => (await api.post<{ character: Character; sheet?: RenderItem }>(`${P(id)}/concepts/${cid}/choose/`, { index, name })).data,
  /**
   * متدِ شیء «bcApi.aiRender»: رندرِ هوش مصنوعی.
   * ورودی: id: string، cid: number، body: Record<string, unknown>.
   * خروجی: Promise ⇐ مقدارِ (await api.post<AiJob>(`${P(i….
   * اثر جانبی: فراخوانی POST {…}/characters/{…}/ai-render/.
   */
  aiRender: async (id: string, cid: number, body: Record<string, unknown>) => (await api.post<AiJob>(`${P(id)}/characters/${cid}/ai-render/`, body)).data,
  /**
   * متدِ شیء «bcApi.aiJobs»: کارِ هوش مصنوعی.
   * ورودی: id: string، cid: number.
   * خروجی: Promise ⇐ مقدارِ (await api.get<{ items: AiJob….
   * اثر جانبی: فراخوانی GET {…}/characters/{…}/ai-jobs/.
   */
  aiJobs: async (id: string, cid: number) => (await api.get<{ items: AiJob[]; node: NodeStatus }>(`${P(id)}/characters/${cid}/ai-jobs/`)).data,
  // قالب‌ها و کاربردها
  templates: async (id: string) => (await api.get<{ items: TemplateRow[]; character: number | null }>(`${P(id)}/templates/`)).data,
  /**
   * متدِ شیء «bcApi.renderTemplate»: رندرِ قالب.
   * ورودی: id: string، tid: string، body: Record<string, unknown>.
   * خروجی: Promise ⇐ مقدارِ (await api.post<RenderItem>(`….
   * اثر جانبی: فراخوانی POST {…}/templates/{…}/render/.
   */
  renderTemplate: async (id: string, tid: string, body: Record<string, unknown>) => (await api.post<RenderItem>(`${P(id)}/templates/${tid}/render/`, body)).data,
  /**
   * متدِ شیء «bcApi.usage»: مصرف.
   * ورودی: id: string.
   * خروجی: Promise ⇐ مقدارِ (await api.get<Usage & { rece….
   * اثر جانبی: فراخوانی GET {…}/usage/.
   */
  usage: async (id: string) => (await api.get<Usage & { recent: { id: number; surface: string; surface_fa: string; ref: string; created_at: string }[] }>(`${P(id)}/usage/`)).data,
  /**
   * هوک React «useMotion»: حرکت.
   * ورودی: id: string، body: Record<string, unknown>.
   * خروجی: مقدارِ (await api.post<MotionScene>(….
   * اثر جانبی: فراخوانی POST {…}/use/motion/.
   */
  useMotion: async (id: string, body: Record<string, unknown>) => (await api.post<MotionScene>(`${P(id)}/use/motion/`, body)).data,
  /**
   * هوک React «useThumbnail»: thumbnail.
   * ورودی: id: string، body: Record<string, unknown>.
   * خروجی: مقدارِ (await api.post<{ asset: numb….
   * اثر جانبی: فراخوانی POST {…}/use/thumbnail/.
   */
  useThumbnail: async (id: string, body: Record<string, unknown>) => (await api.post<{ asset: number; url: string; thumb: string; title: string; open: string }>(`${P(id)}/use/thumbnail/`, body)).data,
  /**
   * هوک React «useSiteHero»: hero سایت.
   * ورودی: id: string، body: Record<string, unknown>.
   * خروجی: مقدارِ (await api.post<{ image: stri….
   * اثر جانبی: فراخوانی POST {…}/use/site-hero/.
   */
  useSiteHero: async (id: string, body: Record<string, unknown>) => (await api.post<{ image: string; image_alt: string; title: string; subtitle: string; bubble: string; name: string; bound: boolean }>(`${P(id)}/use/site-hero/`, body)).data,
  /**
   * هوک React «useDirector»: کارگردان.
   * ورودی: id: string، body: Record<string, unknown>.
   * خروجی: مقدارِ (await api.post<{ items: { ke….
   * اثر جانبی: فراخوانی POST {…}/use/director/.
   */
  useDirector: async (id: string, body: Record<string, unknown>) => (await api.post<{ items: { key: string; fa: string; pose: string; asset: number; url: string; thumb: string }[]; name: string; greeting: string; signoff: string; catchphrase: string }>(`${P(id)}/use/director/`, body)).data,
  /**
   * متدِ شیء «bcApi.inbox»: صندوق ورودی.
   * ورودی: id: string.
   * خروجی: Promise ⇐ مقدارِ (await api.get<{ enabled: boo….
   * اثر جانبی: فراخوانی GET {…}/use/inbox/.
   */
  inbox: async (id: string) => (await api.get<{ enabled: boolean; name?: string; greeting?: string; signoff?: string; avatar?: string | null; avatar_full?: string | null }>(`${P(id)}/use/inbox/`)).data,
};

/** نشانیِ API را برای کلاینتِ ما (که خودش پیشوندِ /api/v1 دارد) می‌سازد: سرور نشانیِ کامل (/api/v1/...) می‌دهد و بدونِ این برش پیشوند دو بار می‌آمد و دانلود ۴۰۴ می‌شد. */
export function apiPath(path: string): string {
  return path.replace(/^(?:https?:\/\/[^/]+)?\/api\/v1(?=\/)/, "");
}

/** دانلود با توکنِ ورود (لینکِ ساده سرآیندِ Authorization ندارد). */
export async function downloadBlob(path: string, filename: string, method: "get" | "post" = "get") {
  const url0 = apiPath(path);
  const res = method === "post" ? await api.post(url0, {}, { responseType: "blob" }) : await api.get(url0, { responseType: "blob" });
  const url = URL.createObjectURL(res.data as Blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 4000);
}

/** خطای «ادعا» (۴۲۲) از بک‌اند: فهرستِ ادعاهای پیدا‌شده در متن. */
export function claimsOf(e: unknown): { message: string; found: Claim[] } | null {
  const d = (e as { response?: { data?: { error?: { code?: string; message?: string; found?: Claim[] } } } })?.response?.data?.error;
  return d && d.code === "claims" ? { message: d.message ?? "", found: d.found ?? [] } : null;
}

/**
 * تابع «isCancel»: بررسیِ اینکه لغو برقرار است یا نه (boolean).
 * ورودی: e: unknown.
 * خروجی: boolean.
 */
export function isCancel(e: unknown): boolean {
  return typeof e === "object" && e !== null && (e as { code?: string }).code === "ERR_CANCELED";
}
