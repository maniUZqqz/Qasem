/**
 * نوع‌های ویرایشِ ویدیو (`Video`، `Mode`، `EditOutcome`).
 * نمادهای اصلی: type EditOutcome، type Video، type Mode.
 * وابسته به: components/BeforeAfter.tsx، features/content/video/api.ts.
 * استفاده می‌شود در: features/content/VideoEditorPage.tsx، features/content/video/VideoModes.tsx.
 */

import type { Effect, Measurements } from "../../../components/BeforeAfter";
import type { Finding, PlanOp } from "./api";

/**
 * نوع داده «EditOutcome».
 * فیلدها (14): mode?، instruction?، kept?، improved?، note?، rounds?، summary?، operations?،
 * refusals?، before?، after?، effects? و 2 مورد دیگر.
 */
export type EditOutcome = {
  mode?: string;
  instruction?: string;
  kept?: boolean;
  improved?: boolean;
  note?: string;
  rounds?: number;
  summary?: string;
  operations?: PlanOp[];
  refusals?: string[];
  before?: Measurements;
  after?: Measurements;
  effects?: Effect[];
  /** Which pauses were cut / tightened / kept, and the ones still waiting for the owner's answer. */
  silence?: {
    counts?: Partial<Record<"keep" | "shorten" | "cut", number>>;
    removed_seconds?: number;
    answered?: number;
    pending?: number;
    has_words?: boolean;
    note?: string;
    questions?: { id: string; start: number; end: number; len: number; reason: string }[];
  } | null;
  /** Which noise remover ran, and what it measured. */
  denoise?: {
    engine: string;
    before: { snr_db?: number; noise_floor_db?: number };
    after: { snr_db?: number; noise_floor_db?: number };
    improvement_db: number | null;
    notes: string[];
  } | null;
};

/**
 * نوع داده «Video».
 * فیلدها (11): id، title، state، duration، has_audio، facts، findings، video_url، edited_url،
 * edit_outcome?، error.
 */
export type Video = {
  id: number;
  title: string;
  state: string;
  duration: number;
  has_audio: boolean;
  facts: Record<string, number | boolean | string>;
  findings: Finding[];
  video_url: string | null;
  edited_url: string | null;
  /** The last edit: plan, before/after measurements, per-tool verdicts. */
  edit_outcome?: EditOutcome | null;
  error: string;
};

export type Mode = { key: string; title: string };
