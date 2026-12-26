/**
 * چیپِ کیفیتِ هر قطعهٔ ساخته‌شده: وضعیتِ تولید (در انتظار/در حال تولید/آماده/ناموفق) و حکمِ کیفیت.
 * نمادهای اصلی: default SegmentQualityChip().
 * وابسته به: types.ts، components/BeforeAfter.tsx، components/ui.tsx.
 * استفاده می‌شود در: features/content/VideoStudioPanel.tsx.
 */

import { useState } from "react";

import { SegmentQuality, VideoSegmentInfo } from "../types";
import BeforeAfter from "./BeforeAfter";
import { fa } from "./ui";

const SEGMENT_STATE: Record<string, string> = {
  PENDING: "در انتظار",
  GENERATING: "در حال تولید",
  DONE: "آماده",
  FAILED: "ناموفق",
};

const VERDICT: Record<SegmentQuality["verdict"], { label: string; tone: string }> = {
  EXCELLENT: { label: "عالی", tone: "ok" },
  GOOD: { label: "خوب", tone: "ok" },
  REVIEW: { label: "قابل بررسی", tone: "warn" },
  REGENERATE: { label: "ضعیف", tone: "bad" },
};

const TONE_STYLE: Record<string, { bg: string; fg: string }> = {
  ok: { bg: "var(--ok-soft, #dcfce7)", fg: "var(--ok, #166534)" },
  warn: { bg: "var(--warn-soft, #fef3c7)", fg: "var(--warn, #92400e)" },
  bad: { bg: "var(--bad-soft, #fee2e2)", fg: "var(--bad, #991b1b)" },
  neutral: { bg: "var(--surface-2, #f1f5f9)", fg: "var(--text-3, #64748b)" },
};

/**
 * One segment, with what quality control found in it.
 *
 * The score alone would be decoration. What makes it useful is the reason
 * underneath — "the clip freezes for about a second" tells a shop owner what to
 * do; "Motion Quality: 61" tells them nothing — and the note about what was
 * already repaired with code, so they can see that a dark clip was corrected
 * rather than wonder why it looks different from the preview. When the raw
 * render was kept, «قبل و بعد» puts the two side by side.
 */
/** خطایی که فقط می‌گوید «سرورِ پردازش آن لحظه آنلاین نبود» (نه خرابیِ خودِ قطعه). */
const NODE_OFFLINE = /START\.bat|آنلاین نیست|سرورِ پردازشِ/;

/**
 * کامپوننت React «SegmentQualityChip»: چیپِ کیفیتِ قطعه.
 * ورودی‌ها (props): segment، nodeWaiting=.
 * هوک‌ها: useState×1.
 * زیرکامپوننت‌ها: BeforeAfter.
 * خروجی: JSX.
 */
export default function SegmentQualityChip({
  segment,
  nodeWaiting = false,
}: {
  segment: VideoSegmentInfo;
  /** کارِ این ویدیو همین حالا در صفِ «منتظرِ روشن‌شدنِ سرورِ پردازش» است */
  nodeWaiting?: boolean;
}) {
  const quality = segment.quality;
  const [compare, setCompare] = useState(false);
  // «ناموفق» با دستورِ «START.bat را اجرا کنید» دروغ و دستی است: کار در صف است و
  // خودش شروع می‌شود. فقط اگر کاری در صف نیست، به‌جای دستورِ نصب، دکمهٔ ساختن را می‌گوییم.
  const nodeOffline = !quality && segment.status === "FAILED" && NODE_OFFLINE.test(segment.error ?? "");
  const statusTone =
    nodeOffline
      ? "neutral"
      : segment.status === "DONE"
      ? "ok"
      : segment.status === "FAILED"
        ? "bad"
        : segment.status === "GENERATING"
          ? "warn"
          : "neutral";

  // مدلِ بینایی این قطعه را ندیده: «خوب/عالی» ادعای نادرست است؛ فقط سنجه‌های فنی (نور، لرزش) قبول شده‌اند
  const unseen = Boolean(quality && !quality.vision_checked && VERDICT[quality.verdict].tone === "ok");
  const tone = unseen ? "warn" : quality ? VERDICT[quality.verdict].tone : statusTone;
  const style = TONE_STYLE[tone] ?? TONE_STYLE.neutral;
  const repaired = Boolean(quality?.repaired && quality.repaired.length > 0);
  const canCompare = repaired && Boolean(quality?.original_video) && Boolean(segment.video);

  return (
    <div
      className="flex flex-col gap-1 rounded-xl px-3 py-2 text-xs"
      style={{
        background: style.bg,
        color: style.fg,
        minWidth: "11rem",
        flexBasis: compare ? "100%" : undefined,
      }}
    >
      <div className="flex items-center justify-between gap-2">
        <span className="font-bold">قطعه {fa(segment.index)}</span>
        <span>
          {quality
            ? unseen
              ? "خودتان ببینید"
              : `${VERDICT[quality.verdict].label} · ${fa(Math.round(quality.overall))}`
            : nodeOffline
              ? nodeWaiting
                ? "در صف"
                : "سرور خاموش بود"
              : SEGMENT_STATE[segment.status]}
        </span>
      </div>

      {repaired && (
        <div style={{ opacity: 0.85 }}>
          🔧 با کد اصلاح شد — بدون مصرف GPU
          {quality?.overall_before_repair != null
            ? ` (${fa(Math.round(quality.overall_before_repair))} ← ${fa(Math.round(quality.overall))})`
            : ""}
        </div>
      )}

      {quality?.attempts && quality.attempts > 1 && (
        <div style={{ opacity: 0.85 }}>🔁 {fa(quality.attempts)} بار ساخته شد؛ بهترین نسخه مانده</div>
      )}

      {quality?.problems.map((axis) => (
        <div key={axis.name} style={{ opacity: 0.9 }}>
          {axis.note || `${axis.name}: ${fa(Math.round(axis.score))}`}
        </div>
      ))}

      {quality && !quality.vision_checked && (
        <div style={{ opacity: 0.7 }}>
          فقط نور، لرزش و رنگ سنجیده شد؛ خودِ تصویر را هوش مصنوعی ندیده است
          {quality.vision_reason ? ` (${quality.vision_reason})` : ""}
        </div>
      )}

      {canCompare && (
        <button
          type="button"
          className="self-start underline"
          style={{ color: "inherit" }}
          onClick={() => setCompare((c) => !c)}
        >
          {compare ? "بستن مقایسه" : "قبل و بعد را ببین"}
        </button>
      )}

      {compare && canCompare && quality?.original_video && segment.video && (
        <div className="mt-1" style={{ color: "var(--text)" }}>
          <BeforeAfter
            beforeUrl={quality.original_video}
            afterUrl={segment.video}
            beforeLabel="رندر خام"
            afterLabel="بعد از اصلاح با کد"
            compact
          />
        </div>
      )}

      {nodeOffline ? (
        <div style={{ opacity: 0.9 }}>
          {nodeWaiting
            ? "منتظرِ روشن‌شدنِ سرورِ پردازش (کامپیوترِ گرافیکی) — همان لحظه خودکار ساخته می‌شود؛ کاری لازم نیست."
            : "سرورِ پردازش (کامپیوترِ گرافیکی) در آن لحظه خاموش بود. وقتی روشن شد «ساختِ ویدیو» را دوباره بزنید."}
        </div>
      ) : (
        !quality && segment.error && <div style={{ opacity: 0.9 }}>{segment.error}</div>
      )}
    </div>
  );
}
