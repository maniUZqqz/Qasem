/**
 * کارتِ یک نسخهٔ بازسازی‌شده و خلاصهٔ عملِ صدا.
 * نمادهای اصلی: audioText()، default VersionCard().
 * وابسته به: components/BeforeAfter.tsx، components/Icon.tsx، components/ui.tsx،
 * features/content/regen/api.ts.
 * استفاده می‌شود در: features/content/regen/PieceRegenPage.tsx.
 */

import BeforeAfter from "../../../components/BeforeAfter";
import Icon from "../../../components/Icon";
import { Alert, Badge, Button, Card, fa } from "../../../components/ui";
import { clock, minutes, SeamInfo, Version } from "./api";

const TONE: Record<string, "ok" | "warn" | "bad" | "info" | "neutral"> = {
  QUEUED: "info",
  PREPARING: "info",
  GENERATING: "info",
  STITCHING: "info",
  READY: "ok",
  FAILED: "bad",
  CANCELLED: "neutral",
};

const VERDICT_TONE = { invisible: "ok", slight: "warn", visible: "bad" } as const;

const CHECK_LABEL: Record<string, string> = {
  frames: "تعدادِ فریم", duration: "طولِ ویدیو", audio_start: "شروعِ صدا", audio_length: "طولِ صدا = طولِ تصویر",
  picture_untouched: "تصویر دست‌نخورده", decode: "پخشِ بی‌خطا", timestamps: "زمانِ فریم‌ها", alignment: "جای فریم‌ها",
  audio_untouched: "صدای اصلی دست‌نخورده",
};

/** خلاصهٔ فارسیِ عملِ صدا */
export function audioText(a: Version["audio"]): string {
  const x = a as { op?: string; gain_db?: number; mix?: string; source?: string; offset?: number };
  if (!x.op || x.op === "keep") return "صدای اصلی ماند";
  if (x.op === "mute") return "صدای بازه برداشته شد (بی‌صدا)";
  if (x.op === "volume") return `صدای بازه ${fa(Math.abs(x.gain_db ?? 0))} دسی‌بل آرام‌تر شد`;
  const src = (x.source || "").startsWith("asset:") ? "از کتابخانهٔ صداها" : "از فایلِ آپلودی";
  return `صدای تازه ${src}${x.offset ? ` (از ثانیهٔ ${fa(x.offset)})` : ""} — ${x.mix === "mix" ? "روی صدای اصلیِ آرام‌شده" : "به‌جای صدای اصلی"}`;
}

/**
 * کامپوننت React «SeamRow»: seam ردیف.
 * ورودی‌ها (props): name، s.
 * زیرکامپوننت‌ها: Badge.
 * خروجی: JSX.
 */
function SeamRow({ name, s }: { name: string; s: SeamInfo }) {
  return (
    <tr style={{ borderTop: "1px solid var(--line)" }}>
      <td className="py-1.5">{name}</td>
      <td className="py-1.5">
        <Badge tone={VERDICT_TONE[s.verdict]}>{s.label}</Badge>
      </td>
      <td className="py-1.5" dir="ltr">
        {fa(s.ratio.toFixed(2))}×
      </td>
      <td className="py-1.5" dir="ltr">
        {fa(s.ssim.toFixed(3))} / {fa(s.typical_ssim.toFixed(3))}
      </td>
      <td className="py-1.5" dir="ltr">
        {fa(Math.round(s.motion_jump * 100))}٪
      </td>
    </tr>
  );
}

/** یک نسخه: پیشرفت تا آماده شدن؛ بعد قبل/بعد کنارِ هم، تکهٔ تنها، نمرهٔ درز و دکمه‌ها. */
export default function VersionCard({
  v,
  fps,
  isCurrent,
  busy,
  onAction,
  onAgain,
  onEdit,
}: {
  v: Version;
  fps: number;
  isCurrent: boolean;
  busy: boolean;
  onAction: (v: Version, action: "accept" | "discard" | "cancel" | "editor") => void;
  onAgain: (v: Version) => void;
  onEdit: (v: Version) => void;
}) {
  const seams = v.seams || {};
  const ready = v.state === "READY";
  return (
    <Card className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2" data-testid={`regen-version-${v.number}`}>
        <div className="flex flex-wrap items-center gap-2">
          <b style={{ color: "var(--text)" }}>نسخهٔ {fa(v.number)}</b>
          <Badge tone={TONE[v.state] ?? "neutral"}>{v.state_label}</Badge>
          {v.mode !== "picture" && <Badge tone="info">{v.mode_label}</Badge>}
          {isCurrent && <Badge tone="brand">قبول‌شده — پایهٔ ویرایش‌های بعدی</Badge>}
          {v.discarded && <Badge tone="neutral">دور انداخته شد</Badge>}
          {ready && seams.label && (
            <Badge tone={VERDICT_TONE[seams.verdict ?? "invisible"]}>
              درز: {seams.label} · نمره {fa(seams.score ?? 0)}
            </Badge>
          )}
        </div>
        <span className="text-xs" style={{ color: "var(--text-3)" }}>
          فریمِ {fa(v.start)} تا {fa(v.end)} · {clock(v.start / fps)} ← {clock((v.end + 1) / fps)} ·{" "}
          {fa(v.seconds.toFixed(2))} ثانیه
        </span>
      </div>

      {v.prompt && (
        <p className="text-sm leading-7" style={{ color: "var(--text-2)" }}>
          «{v.prompt}»
        </p>
      )}
      {v.mode === "cut" ? (
        <p className="text-sm" style={{ color: "var(--text-2)" }} data-testid="regen-version-summary">
          برش: {fa(v.removed_frames || v.end - v.start + 1)} فریم ({fa(v.seconds.toFixed(2))} ثانیه) از تصویر و صدا حذف شد؛
          ویدیو همین‌قدر کوتاه‌تر است و صدا و تصویرِ بعد از جای چسب هنوز با هم‌اند.
        </p>
      ) : (v.audio as { op?: string }).op && (v.audio as { op?: string }).op !== "keep" ? (
        <p className="text-sm" style={{ color: "var(--text-2)" }} data-testid="regen-version-summary">
          صدا: {audioText(v.audio)}{v.mode === "audio" ? " · تصویر دست نخورد" : v.mode === "extend" ? " · بخشِ تازه بی‌صداست" : ""}
        </p>
      ) : null}

      {v.active && (
        <div className="space-y-1.5">
          <div className="u-meter">
            <span style={{ width: `${Math.round(v.progress * 100)}%`, background: "var(--brand)" }} />
          </div>
          <div className="flex flex-wrap items-center justify-between gap-2 text-xs" style={{ color: "var(--text-2)" }}>
            <span data-testid="regen-progress-message">
              {fa(Math.round(v.progress * 100))}٪ — {v.message}
            </span>
            <Button size="sm" variant="ghost" disabled={busy} onClick={() => onAction(v, "cancel")}>
              لغو
            </Button>
          </div>
        </div>
      )}

      {v.state === "FAILED" && (
        <Alert tone="bad" title="ساختِ این نسخه ناموفق بود">
          {v.error}
        </Alert>
      )}

      {ready && v.urls.before && v.urls.after && (
        <BeforeAfter
          compact
          beforeUrl={v.urls.before}
          afterUrl={v.urls.after}
          beforeLabel={v.mode === "cut" ? "قبل (با بازه)" : v.mode === "extend" ? "پایانِ فعلی" : "قبل (اصل)"}
          afterLabel={v.mode === "cut" ? `بعد (بازه حذف شد)` : `بعد (نسخهٔ ${fa(v.number)})`}
          note={v.mode === "cut"
            ? "هر دو با صدا: «قبل» دو ثانیه پیش و پس از بازه را دارد و «بعد» همان دو ثانیه را بی بازه، پشتِ هم."
            : "دو ثانیه قبل و بعد از تکه هم در هر دو پخش می‌شود (با صدا) تا درزها را در جای خودشان ببینید."}
        />
      )}

      {ready && v.mode !== "picture" && v.mode !== "extend" && v.assemble.checks && (
        <div className="flex flex-wrap gap-1.5 text-xs" data-testid="regen-audio-checks">
          {Object.entries(v.assemble.checks).map(([k, c]) => (
            <Badge key={k} tone={c.ok ? "ok" : "bad"}>
              {c.ok ? "✓" : "✗"} {CHECK_LABEL[k] ?? k}
            </Badge>
          ))}
          {v.mode === "audio" && v.urls.piece && (
            <audio src={v.urls.piece} controls className="w-full" style={{ maxWidth: 360 }} />
          )}
        </div>
      )}

      {ready && (v.mode === "picture" || v.mode === "extend") && (
        <div className="grid gap-3 md:grid-cols-2">
          {v.urls.piece && (
            <div className="space-y-1">
              <div className="text-xs font-bold" style={{ color: "var(--text-2)" }}>
                فقط تکهٔ تازه
              </div>
              <video src={v.urls.piece} controls playsInline preload="metadata" className="w-full rounded-lg" style={{ background: "#000", maxHeight: 240 }} />
            </div>
          )}
          {seams.seams && (
            <div className="space-y-1 text-xs" style={{ color: "var(--text-2)" }}>
              <div className="font-bold">وارسیِ خودکارِ درزها</div>
              <table className="w-full">
                <thead>
                  <tr style={{ color: "var(--text-3)" }}>
                    <th className="py-1 text-start font-normal">درز</th>
                    <th className="py-1 text-start font-normal">نتیجه</th>
                    <th className="py-1 text-start font-normal" title="تفاوتِ دو فریمِ دو طرفِ درز تقسیم بر تفاوتِ عادیِ فریم‌های همین ویدیو">
                      پرش
                    </th>
                    <th className="py-1 text-start font-normal" title="شباهتِ ساختاری در درز / در حالتِ عادی">
                      SSIM
                    </th>
                    <th className="py-1 text-start font-normal" title="تغییرِ ناگهانیِ سرعتِ حرکت در درز">
                      تکانِ حرکت
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {seams.seams.start && <SeamRow name="ابتدا" s={seams.seams.start} />}
                  {seams.seams.end && <SeamRow name="انتها" s={seams.seams.end} />}
                </tbody>
              </table>
              {seams.inner_max && (
                <p>
                  بزرگ‌ترین پرشِ داخلِ تکه: {fa(seams.inner_max.ratio.toFixed(2))}× (فریمِ {fa(seams.inner_max.frame)})
                </p>
              )}
              <p style={{ color: "var(--text-3)" }}>
                {v.assemble.method === "smart"
                  ? `فقط ${fa(v.assemble.reencoded_frames ?? 0)} فریمِ اطرافِ تکه دوباره رمزگذاری شد؛ بقیهٔ ویدیو بیت‌به‌بیت همان اصل است.`
                  : `کلِ ویدیو با تنظیماتِ نزدیک به اصل دوباره رمزگذاری شد${v.assemble.smart_skipped ? ` (${v.assemble.smart_skipped})` : ""}.`}{" "}
                صدای اصلی دست نخورده و طولِ ویدیو تا فریم یکی است.
                {v.gen_seconds ? ` ساخت روی ${v.node || "سرورِ پردازش"}: ${minutes(v.gen_seconds)}.` : ""}
              </p>
            </div>
          )}
        </div>
      )}

      {v.warnings.length > 0 && (
        <Alert tone="warn">
          {v.warnings.map((w) => (
            <div key={w}>{w}</div>
          ))}
        </Alert>
      )}

      {v.model_prompt && (
        <details className="text-xs" style={{ color: "var(--text-3)" }}>
          <summary className="cursor-pointer">پرامپتی که به مدل رفت · seed {fa(v.seed)} · {v.engine === "wan22_flf" ? "Wan 2.2 A14B" : "Fun-InP 1.3B"} {v.quality}</summary>
          <p className="mt-1 leading-6" dir="ltr">
            {v.model_prompt}
          </p>
        </details>
      )}

      {!v.active && (
        <div className="flex flex-wrap gap-2">
          {ready && !v.accepted && v.urls.result && (
            <Button size="sm" disabled={busy} onClick={() => onAction(v, "accept")} data-testid="regen-accept">
              <Icon name="check" size={14} /> قبول
            </Button>
          )}
          {ready && v.accepted && !v.editor_upload && (
            <Button size="sm" variant="secondary" disabled={busy} onClick={() => onAction(v, "editor")}>
              <Icon name="film" size={14} /> بفرست به ادیتور
            </Button>
          )}
          {v.urls.result && (
            <a className="u-btn u-btn-secondary u-btn-sm" href={v.urls.result} download>
              <Icon name="download" size={14} /> دانلودِ ویدیوی کامل
            </a>
          )}
          {v.mode === "picture" && (
            <Button size="sm" variant="secondary" disabled={busy} onClick={() => onAgain(v)} data-testid="regen-again">
              <Icon name="refresh" size={14} /> دوباره با seed ِ دیگر
            </Button>
          )}
          {v.mode !== "cut" && (
            <Button size="sm" variant="ghost" disabled={busy} onClick={() => onEdit(v)}>
              ویرایشِ خواسته و دوباره
            </Button>
          )}
          {!v.discarded && (ready || v.state === "FAILED") && (
            <Button size="sm" variant="ghost" disabled={busy} onClick={() => onAction(v, "discard")}>
              <Icon name="trash" size={14} /> دور بینداز
            </Button>
          )}
          {v.result_pruned && (
            <span className="text-xs" style={{ color: "var(--text-3)" }}>
              ویدیوی کاملِ این نسخه برای جای دیسک پاک شد (پیش‌نمایش‌ها هست).
            </span>
          )}
        </div>
      )}
    </Card>
  );
}
