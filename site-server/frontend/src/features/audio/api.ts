/**
 * کلاینتِ API ِ صدا: موتورها، صداها، افکت‌ها، سبک‌های موسیقی و دارایی‌ها (بک‌اند services/audio).
 * نمادهای اصلی: type EngineKey، type EngineState، type VoiceOption، type SfxPreset، type MusicStyle،
 * type AudioOverview، type AssetKind، type AudioAsset، ….
 * وابسته به: api/client.ts.
 * استفاده می‌شود در: features/audio/AssetCard.tsx، features/audio/AudioLayout.tsx،
 * features/audio/AudioPages.tsx، features/audio/Studios.tsx و 6 فایل دیگر.
 */

import { api } from "../../api/client";
import type { ToneOptions } from "../../types";

/** One GPU audio engine on the processing nodes (backend: services/audio/node_audio.py). */
export type EngineKey = "moss" | "sfx" | "music";

/**
 * نوع داده «EngineState».
 * فیلدها (10): label، what، license، commercial، package، gb، ready، installed_on، online_on،
 * message.
 */
export type EngineState = {
  label: string;
  what: string;
  license: string;
  commercial: boolean;
  package: string;
  gb: number;
  ready: boolean;
  installed_on: string[];
  online_on: string[];
  /** Empty when ready; otherwise exactly what the owner has to do (Persian). */
  message: string;
};

/**
 * نوع داده «VoiceOption».
 * فیلدها (12): id، engine، name، gender، note، license، commercial، where، available، why، group،
 * cloned?.
 */
export type VoiceOption = {
  id: string;
  engine: string;
  name: string;
  gender: string;
  note: string;
  license: string;
  commercial: boolean;
  where: "node" | "site";
  available: boolean;
  why: string;
  group: string;
  cloned?: boolean;
};

/**
 * نوع داده «SfxPreset».
 * فیلدها (4): key، label، kind، prompt.
 */
export type SfxPreset = { key: string; label: string; kind: string; prompt: string };

/**
 * نوع داده «MusicStyle».
 * فیلدها (4): id، label، prompt، bpm.
 */
export type MusicStyle = { id: string; label: string; prompt: string; bpm: number };

/**
 * نوع داده «AudioOverview».
 * فیلدها (5): status، voices، sfx_presets، music_styles، limits.
 */
export type AudioOverview = {
  status: { engines: Record<EngineKey, EngineState> };
  voices: VoiceOption[];
  sfx_presets: SfxPreset[];
  music_styles: MusicStyle[];
  limits: {
    speech_chars: number;
    sfx: [number, number];
    music: [number, number];
    speed: [number, number];
    daily_seconds: number;
    used_today: number;
  };
};

/**
 * نوع «AssetKind»: یکی از "SPEECH"، "SFX"، "MUSIC".
 */
export type AssetKind = "SPEECH" | "SFX" | "MUSIC";

/**
 * نوع داده «AudioAsset».
 * فیلدها (22): id، kind، kind_label، status، status_label، title، text، prompt، params، engine،
 * voice_label، cloned_voice و 10 مورد دیگر.
 */
export type AudioAsset = {
  id: number;
  kind: AssetKind;
  kind_label: string;
  status: "PENDING" | "RUNNING" | "READY" | "FAILED";
  status_label: string;
  title: string;
  text: string;
  prompt: string;
  params: Record<string, unknown>;
  engine: string;
  voice_label: string;
  cloned_voice: number | null;
  license: string;
  commercial: boolean;
  duration: number;
  size: number;
  error: string;
  saved: boolean;
  used_in: { script: number; as: string; at: string }[];
  created_at: string;
  has_file: boolean;
  job: { state: string; label: string; progress: number; message: string; node: string | null } | null;
};

/**
 * تابع «audioBase»: پایهٔ صدا.
 * ورودی: storeId: string | number.
 * خروجی: string.
 */
export const audioBase = (storeId: string | number) => `/stores/${storeId}/audio/`;

/**
 * تابع «loadOverview»: بارگذاریِ نمای کلی.
 * ورودی: storeId: string | number.
 * خروجی: Promise ⇐ Promise<AudioOverview>.
 * اثر جانبی: فراخوانی GET (نشانی پویا).
 */
export async function loadOverview(storeId: string | number): Promise<AudioOverview> {
  const { data } = await api.get<AudioOverview>(audioBase(storeId));
  return data;
}

/**
 * تابع «listAssets»: فهرستِ دارایی.
 * ورودی: storeId: string | number، query?: { kind?: AssetKind; saved?: boole….
 * خروجی: Promise ⇐ Promise<AudioAsset[]>.
 * اثر جانبی: فراخوانی GET {…}assets/?{…}.
 */
export async function listAssets(
  storeId: string | number,
  query: { kind?: AssetKind; saved?: boolean } = {},
): Promise<AudioAsset[]> {
  const params = new URLSearchParams();
  if (query.kind) params.set("kind", query.kind);
  if (query.saved) params.set("saved", "1");
  const { data } = await api.get<{ assets: AudioAsset[] }>(`${audioBase(storeId)}assets/?${params.toString()}`);
  return data.assets;
}

/**
 * تابع «createAsset»: ساختنِ دارایی.
 * ورودی: storeId: string | number، body: Record<string, unknown>.
 * خروجی: Promise ⇐ Promise<AudioAsset>.
 * اثر جانبی: فراخوانی POST {…}assets/.
 */
export async function createAsset(storeId: string | number, body: Record<string, unknown>): Promise<AudioAsset> {
  const { data } = await api.post<AudioAsset>(`${audioBase(storeId)}assets/`, body);
  return data;
}

/**
 * تابع «getAsset»: دریافتِ دارایی.
 * ورودی: storeId: string | number، id: number.
 * خروجی: Promise ⇐ Promise<AudioAsset>.
 * اثر جانبی: فراخوانی GET {…}assets/{…}/.
 */
export async function getAsset(storeId: string | number, id: number): Promise<AudioAsset> {
  const { data } = await api.get<AudioAsset>(`${audioBase(storeId)}assets/${id}/`);
  return data;
}

/**
 * تابع «patchAsset»: داراییِ اصلاح.
 * ورودی: storeId: string | number، id: number، body: Partial<AudioAsset>.
 * خروجی: Promise ⇐ Promise<AudioAsset>.
 * اثر جانبی: فراخوانی PATCH {…}assets/{…}/.
 */
export async function patchAsset(storeId: string | number, id: number, body: Partial<AudioAsset>): Promise<AudioAsset> {
  const { data } = await api.patch<AudioAsset>(`${audioBase(storeId)}assets/${id}/`, body);
  return data;
}

/** «دوباره بساز» برای صدای ناموفق: همان ردیف، همان متن و صدا، کارِ تازه در صف. */
export async function retryAsset(storeId: string | number, id: number): Promise<AudioAsset> {
  const { data } = await api.post(`${audioBase(storeId)}assets/${id}/retry/`);
  return data;
}

/** یک جملهٔ شنیده‌شده در ضبط، با زمانش (ثانیه). */
export type SaidLine = { start: number; end: number; text: string };

/** نتیجهٔ «به متن تبدیل کن» روی یک ضبط (`params.said`). */
export type Said = { state: "running" | "ready" | "failed"; lines?: SaidLine[]; more?: number; error?: string };

/** متنِ شنیده‌شدهٔ یک ضبط، یا undefined اگر هنوز خواسته نشده. */
export const saidOf = (a: AudioAsset | null | undefined): Said | undefined => a?.params?.said as Said | undefined;

/** «به متن تبدیل کن»: ضبط روی سرورِ پردازش شنیده می‌شود؛ جواب بعداً در `params.said` می‌آید. */
export async function hearAsset(storeId: string | number, id: number): Promise<AudioAsset> {
  const { data } = await api.post<AudioAsset>(`${audioBase(storeId)}assets/${id}/hear/`);
  return data;
}

/** «همین حرف با صدای دیگر»: {voice, lines: [{i, text}], keep_timing, tone…} ⇒ صدای تازه که در صف ساخته می‌شود. */
export async function revoiceAsset(storeId: string | number, id: number, body: Record<string, unknown>): Promise<AudioAsset> {
  const { data } = await api.post<AudioAsset>(`${audioBase(storeId)}assets/${id}/revoice/`, body);
  return data;
}

/** یک ضبط (یا فیلم؛ فقط صدایش) به کتابخانهٔ صدا می‌رود. */
export async function uploadRecording(storeId: string | number, file: File): Promise<AudioAsset> {
  const body = new FormData();
  body.append("file", file);
  body.append("kind", "speech");
  body.append("title", file.name.replace(/\.[^.]+$/, "").slice(0, 100));
  const { data } = await api.post<AudioAsset>(`${audioBase(storeId)}assets/upload/`, body, { timeout: 180_000 });
  return data;
}

/**
 * تابع «deleteAsset»: حذفِ دارایی.
 * ورودی: storeId: string | number، id: number.
 * خروجی: Promise ⇐ Promise<void>.
 * اثر جانبی: فراخوانی DELETE {…}assets/{…}/.
 */
export async function deleteAsset(storeId: string | number, id: number): Promise<void> {
  await api.delete(`${audioBase(storeId)}assets/${id}/`);
}

/**
 * تابع «assetFile»: فایلِ دارایی.
 * ورودی: storeId: string | number، id: number، download = false.
 * خروجی: string.
 */
export const assetFile = (storeId: string | number, id: number, download = false) =>
  `${audioBase(storeId)}assets/${id}/file/${download ? "?download=1" : ""}`;

/**
 * تابع «isFinal»: بررسیِ اینکه نهایی برقرار است یا نه (boolean).
 * ورودی: a: AudioAsset.
 * خروجی: boolean.
 */
export const isFinal = (a: AudioAsset) => a.status === "READY" || a.status === "FAILED";

/**
 * تابع «seconds»: ثانیه.
 * ورودی: value: number.
 * خروجی: string.
 */
export function seconds(value: number): string {
  if (!value) return "—";
  const m = Math.floor(value / 60);
  const s = Math.round(value % 60);
  // ارقامِ فارسی، مثل بقیهٔ پنل: «۱:۱۵» و «۹ ث»
  const digits = (n: string | number) => String(n).replace(/[0-9]/g, (d) => "۰۱۲۳۴۵۶۷۸۹"[Number(d)]);
  return m ? digits(`${m}:${String(s).padStart(2, "0")}`) : `${digits(s)} ث`;
}

/** فهرستِ لحن‌ها (یک بار برای هر صفحه خوانده و نگه داشته می‌شود). */
let toneOptionsCache: Promise<ToneOptions> | null = null;

/**
 * تابع «loadToneOptions»: فهرستِ لحن‌ها، شدت‌ها و پشتیبانیِ موتورها را از GET /audio/tones/ می‌گیرد.
 * خروجی: Promise<ToneOptions>؛ خطا ⇒ کش پاک می‌شود تا بار بعد دوباره امتحان شود.
 */
export function loadToneOptions(): Promise<ToneOptions> {
  if (!toneOptionsCache) {
    toneOptionsCache = api.get<ToneOptions>("/audio/tones/").then((r) => r.data).catch((err) => {
      toneOptionsCache = null;
      throw err;
    });
  }
  return toneOptionsCache;
}
