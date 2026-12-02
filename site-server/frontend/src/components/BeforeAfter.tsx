/**
 * مقایسهٔ «قبل/بعد» روی تصویر با لغزنده و اندازه‌گیریِ تغییرات.
 * نمادهای اصلی: type Effect، type Measurements، faText()، default BeforeAfter().
 * وابسته به: features/content/video/autoedit/logic.ts، components/ui.tsx.
 * استفاده می‌شود در: components/SegmentApproval.tsx، components/SegmentQualityChip.tsx،
 * features/content/regen/VersionCard.tsx، features/content/video/VideoModes.tsx و 2 فایل دیگر.
 */

import { useEffect, useRef, useState } from "react";

import { mutedFor } from "../features/content/video/autoedit/logic";
import { Badge, Button, fa } from "./ui";

/**
 * The original and the edited cut, side by side, with the numbers that changed.
 *
 * An editor that only shows the result asks the shop to remember what the
 * footage looked like before — and asks us to trust our own filters. Both
 * videos play together from one button, and under them sits every measurement
 * the "second look" took before and after, so a brightness lift is a number
 * (94 → 167) and not an impression. `effects` are the agent's own verdicts per
 * tool: what each edit was meant to change, and whether it did.
 *
 * Used for a shop's uploaded video (original vs edited) and for a generated
 * segment (the raw render vs the code-repaired one).
 *
 * SOUND: only ONE of the two players is ever audible. Both used to play aloud at once — the
 * original and the edit of the same speech, a fraction of a second apart after any cut — and the
 * owner reported «صداها روی هم می‌افتد و چیزی نمی‌شود فهمید» about the *output*. The picture of both
 * keeps playing in step (that is the comparison); the ear follows the side picked with the
 * «صدا» switch, "after the edit" by default.
 */

export type Effect = {
  tool: string;
  title: string;
  verdict: "better" | "worse" | "neutral" | "applied" | string;
  detail: string;
};

/**
 * نوع «Measurements» = Record<string, number | boolean | string | null | undefined>.
 */
export type Measurements = Record<string, number | boolean | string | null | undefined>;

/**
 * ورودی‌های (props) کامپوننت «ROWS».
 * فیلدها (11): beforeUrl، afterUrl، beforeLabel?، afterLabel?، before?، after?، effects?، note?،
 * improved?، summary?، compact?.
 */
type Props = {
  beforeUrl: string;
  afterUrl: string;
  beforeLabel?: string;
  afterLabel?: string;
  before?: Measurements | null;
  after?: Measurements | null;
  effects?: Effect[];
  note?: string;
  improved?: boolean | null;
  summary?: string;
  compact?: boolean;
};

type Row = {
  key: string;
  label: string;
  /** How to print the value. */
  format: (value: number) => string;
  /** Which direction is an improvement, when there is one. */
  better: "lower" | "higher" | "band" | "none";
};

const ROWS: Row[] = [
  { key: "duration", label: "مدت (ثانیه)", format: (v) => fa(Math.round(v * 10) / 10), better: "none" },
  { key: "p95", label: "روشن‌ترین بخش‌ها (۰–۲۵۵)", format: (v) => fa(Math.round(v)), better: "band" },
  { key: "p50", label: "روشنایی میانه", format: (v) => fa(Math.round(v)), better: "band" },
  { key: "p5", label: "تیره‌ترین بخش‌ها", format: (v) => fa(Math.round(v)), better: "none" },
  { key: "clip_hi", label: "پیکسل‌های سوخته (٪)", format: (v) => fa(Math.round(v * 100)), better: "lower" },
  { key: "cast_rb", label: "رنگ‌زدگی روی خنثی‌ها", format: (v) => fa(Math.round(v)), better: "lower" },
  { key: "flicker", label: "پرش نور بین فریم‌ها", format: (v) => fa(Math.round(v)), better: "lower" },
  { key: "shake", label: "لرزش دست (٪ عرض)", format: (v) => fa(Math.round(v * 1000) / 10), better: "lower" },
  { key: "snr_db", label: "فاصله‌ی صدا از نویز (دسی‌بل)", format: (v) => fa(Math.round(v)), better: "higher" },
  { key: "noise_floor_db", label: "بلندی نویز زمینه (دسی‌بل)", format: (v) => fa(Math.round(v)), better: "lower" },
  { key: "silence_count", label: "تعداد سکوت‌ها", format: (v) => fa(Math.round(v)), better: "lower" },
  { key: "silence_seconds", label: "سکوت (ثانیه)", format: (v) => fa(Math.round(v)), better: "lower" },
  { key: "faces", label: "چهره‌ها", format: (v) => fa(Math.round(v)), better: "none" },
];

const VERDICT_TONE: Record<string, "ok" | "bad" | "neutral" | "info"> = {
  better: "ok",
  worse: "bad",
  neutral: "neutral",
  applied: "info",
};

const VERDICT_LABEL: Record<string, string> = {
  better: "بهتر شد",
  worse: "بدتر شد",
  neutral: "تغییری نکرد",
  applied: "اعمال شد",
};

/** متنِ سرور (خلاصه، یادداشت، جزئیاتِ هر ابزار) با رقمِ فارسی و ممیزِ فارسی: «12.5 s» → «۱۲٫۵ s» */
export function faText(text: string): string {
  return fa(String(text ?? "")).replace(/([۰-۹])\.(?=[۰-۹])/g, "$1٫");
}

/**
 * تابع «asNumber»: عددِ as.
 * ورودی: value: unknown.
 * خروجی: number | null.
 */
function asNumber(value: unknown): number | null {
  if (typeof value === "number" && Number.isFinite(value)) return value;
  return null;
}

/** Whether the change in one metric reads as an improvement, a regression, or
 *  nothing worth colouring. */
function direction(row: Row, before: number, after: number): "ok" | "bad" | "neutral" {
  if (row.better === "none") return "neutral";
  const size = Math.abs(after - before);
  const scale = row.key === "clip_hi" ? 0.02 : row.key === "shake" ? 0.001 : 2;
  if (size < scale) return "neutral";
  if (row.key === "noise_floor_db") return after < before ? "ok" : "bad";
  if (row.better === "lower") return Math.abs(after) < Math.abs(before) ? "ok" : "bad";
  if (row.better === "higher") return after > before ? "ok" : "bad";
  // band: closer to a healthy exposure band is better
  const distance = (v: number) => (v < 100 ? 100 - v : v > 200 ? v - 200 : 0);
  const d0 = distance(before);
  const d1 = distance(after);
  if (d0 === d1) return "neutral";
  return d1 < d0 ? "ok" : "bad";
}

/**
 * کامپوننت React «BeforeAfter»: after پیش از.
 * ورودی‌ها (props): beforeUrl، afterUrl، beforeLabel=، afterLabel=، before، after، effects=، note،
 * improved، summary و 1 مورد دیگر.
 * هوک‌ها: useRef×2، useState×3، useEffect×2.
 * زیرکامپوننت‌ها: Badge، Button.
 * اثر جانبی: ثبت شنونده (addEventListener)؛ حذف شنونده.
 * خروجی: JSX.
 */
export default function BeforeAfter({
  beforeUrl,
  afterUrl,
  beforeLabel = "ویدیوی اصلی",
  afterLabel = "بعد از تدوین",
  before,
  after,
  effects = [],
  note,
  improved,
  summary,
  compact = false,
}: Props) {
  const left = useRef<HTMLVideoElement>(null);
  const right = useRef<HTMLVideoElement>(null);
  const [playing, setPlaying] = useState(false);
  const [position, setPosition] = useState(0);
  const [listen, setListen] = useState<"before" | "after">("after");

  // the ear follows one side only; a <video muted> attribute is unreliable in React, so it is set on the element itself
  useEffect(() => {
    if (left.current) left.current.muted = mutedFor(listen, "before");
    if (right.current) right.current.muted = mutedFor(listen, "after");
  }, [listen, beforeUrl, afterUrl]);

  // One clock for two players. The edited cut is often shorter (silences
  // removed), so the slider is a fraction of each video's own length rather
  // than a shared timestamp — both reach their end together.
  useEffect(() => {
    const video = left.current;
    if (!video) return;
    /**
     * رویدادگردان «onTime»: رویدادِ زمان.
     * خروجی: بدون مقدار.
     * اثر جانبی: تغییر state: setPosition.
     */
    const onTime = () => {
      if (video.duration) setPosition(video.currentTime / video.duration);
    };
    /**
     * رویدادگردان «onEnd»: رویدادِ پایان.
     * خروجی: نتیجهٔ setPlaying().
     * اثر جانبی: تغییر state: setPlaying.
     */
    const onEnd = () => setPlaying(false);
    video.addEventListener("timeupdate", onTime);
    video.addEventListener("ended", onEnd);
    return () => {
      video.removeEventListener("timeupdate", onTime);
      video.removeEventListener("ended", onEnd);
    };
  }, []);

  /**
   * تابع «both»: both.
   * ورودی: action: (v: HTMLVideoElement) => void.
   * خروجی: بدون مقدار.
   */
  function both(action: (v: HTMLVideoElement) => void) {
    [left.current, right.current].forEach((v) => v && action(v));
  }

  /**
   * تابع «toggle»: تغییر وضعیت.
   * خروجی: بدون مقدار.
   * اثر جانبی: تغییر state: setPlaying.
   */
  function toggle() {
    if (playing) {
      both((v) => v.pause());
      setPlaying(false);
    } else {
      both((v) => {
        void v.play().catch(() => undefined);
      });
      setPlaying(true);
    }
  }

  /**
   * تابع «seek»: جست‌وجو در زمانِ.
   * ورودی: fraction: number.
   * خروجی: بدون مقدار.
   * اثر جانبی: تغییر state: setPosition.
   */
  function seek(fraction: number) {
    both((v) => {
      if (v.duration) v.currentTime = fraction * v.duration;
    });
    setPosition(fraction);
  }

  /**
   * تابع «restart»: restart.
   * خروجی: بدون مقدار.
   */
  function restart() {
    seek(0);
    if (!playing) toggle();
  }

  const rows = ROWS.map((row) => {
    const b = asNumber(before?.[row.key]);
    const a = asNumber(after?.[row.key]);
    if (b === null && a === null) return null;
    const tone = b !== null && a !== null ? direction(row, b, a) : "neutral";
    return { row, b, a, tone };
  }).filter(Boolean) as { row: Row; b: number | null; a: number | null; tone: "ok" | "bad" | "neutral" }[];

  return (
    <div
      className="flex flex-col gap-3 rounded-xl p-3"
      style={{ border: "1px solid var(--line)", background: "var(--surface-2, transparent)" }}
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-sm font-bold" style={{ color: "var(--text)" }}>
            قبل و بعد
          </span>
          {improved === true && <Badge tone="ok">بهتر شد</Badge>}
          {improved === false && <Badge tone="warn">بعضی سنجه‌ها بدتر شد</Badge>}
          {summary && (
            <span className="text-xs" style={{ color: "var(--text-3)" }} data-testid="ba-summary">
              {faText(summary)}
            </span>
          )}
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-xs" style={{ color: "var(--text-3)" }}>صدا:</span>
          <div role="group" aria-label="صدای کدام ویدیو شنیده شود" className="flex overflow-hidden rounded-lg" style={{ border: "1px solid var(--line)" }}>
            {([["before", "🔈 اصلی"], ["after", "🔊 تدوین‌شده"]] as const).map(([key, label]) => (
              <button
                key={key}
                type="button"
                onClick={() => setListen(key)}
                aria-pressed={listen === key}
                data-testid={`ba-listen-${key}`}
                className="px-2 py-1 text-xs"
                style={{ background: listen === key ? "var(--brand-soft)" : "transparent", color: "var(--text)", fontWeight: listen === key ? 700 : 400 }}
              >
                {label}
              </button>
            ))}
          </div>
          <Button variant="secondary" onClick={toggle}>
            {playing ? "⏸ توقف" : "▶ پخش و مقایسه"}
          </Button>
          <Button variant="ghost" onClick={restart}>
            از اول
          </Button>
        </div>
      </div>

      <div className={`grid gap-3 ${compact ? "sm:grid-cols-2" : "md:grid-cols-2"}`}>
        {[
          { ref: left, url: beforeUrl, label: beforeLabel, tone: "neutral" as const },
          { ref: right, url: afterUrl, label: afterLabel, tone: "ok" as const },
        ].map((side) => (
          <div key={side.label} className="flex flex-col gap-1">
            <Badge tone={side.tone}>{side.label}</Badge>
            <video
              ref={side.ref}
              src={side.url}
              playsInline
              muted
              preload="metadata"
              controls={false}
              onClick={toggle}
              className="w-full rounded-lg"
              style={{ maxHeight: compact ? 240 : 360, background: "#000", cursor: "pointer" }}
            />
          </div>
        ))}
      </div>

      <input
        type="range"
        min={0}
        max={1000}
        value={Math.round(position * 1000)}
        onChange={(e) => seek(Number(e.target.value) / 1000)}
        className="w-full"
        aria-label="جای پخش"
      />

      {note && (
        <p className="text-sm leading-7" style={{ color: "var(--text-2)" }}>
          {faText(note)}
        </p>
      )}

      {effects.length > 0 && (
        <div className="flex flex-wrap gap-2">
          {effects.map((effect) => (
            <span
              key={`${effect.tool}-${effect.detail}`}
              className="rounded-lg px-2 py-1 text-xs"
              style={{
                background:
                  VERDICT_TONE[effect.verdict] === "ok"
                    ? "var(--ok-soft, #dcfce7)"
                    : VERDICT_TONE[effect.verdict] === "bad"
                      ? "var(--bad-soft, #fee2e2)"
                      : "var(--surface-2, #f1f5f9)",
                color: "var(--text)",
              }}
            >
              <b>{effect.title}</b> · {VERDICT_LABEL[effect.verdict] ?? effect.verdict}
              {effect.detail ? ` — ${faText(effect.detail)}` : ""}
            </span>
          ))}
        </div>
      )}

      {rows.length > 0 && (
        <table className="ba-table w-full text-xs" data-testid="ba-table" style={{ color: "var(--text-2)", tableLayout: "fixed", borderCollapse: "collapse" }}>
          <colgroup>
            <col />
            <col style={{ width: compact ? 64 : 84 }} />
            <col style={{ width: compact ? 72 : 96 }} />
          </colgroup>
          <thead>
            <tr style={{ color: "var(--text-3)" }}>
              <th className="py-1 text-start font-normal">سنجه</th>
              <th className="py-1 text-center font-normal">قبل</th>
              <th className="py-1 text-center font-normal">بعد</th>
            </tr>
          </thead>
          <tbody>
            {rows.map(({ row, b, a, tone }) => (
              <tr key={row.key} style={{ borderTop: "1px solid var(--line)" }}>
                <td className="py-1">{row.label}</td>
                <td className="py-1 text-center" data-testid={`ba-before-${row.key}`} style={{ fontVariantNumeric: "tabular-nums" }}>
                  {b === null ? "—" : faText(row.format(b))}
                </td>
                <td
                  className="py-1 text-center font-bold"
                  data-testid={`ba-after-${row.key}`}
                  style={{
                    fontVariantNumeric: "tabular-nums",
                    paddingInlineStart: 16,                      // به‌اندازهٔ جای ✓/✗ در سمتِ دیگر: خودِ عدد زیرِ سرستون وسط می‌ماند
                    color:
                      tone === "ok" ? "var(--ok)" : tone === "bad" ? "var(--bad)" : "var(--text)",
                  }}
                >
                  {a === null ? "—" : faText(row.format(a))}
                  <span aria-hidden className="inline-block text-center" style={{ width: 16 }}>{tone === "ok" ? "✓" : tone === "bad" ? "✗" : ""}</span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}
