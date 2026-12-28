/**
 * انتخابگرِ «لحن و احساسِ صدا»: لحن‌ها به‌صورتِ کارت، شدتِ کم/متوسط/زیاد، ریزتنظیمِ سرعت و زیروبمی، دکمهٔ «بشنو» و راهنمای
 * صادقانهٔ اینکه هر موتورِ گویندگی کدام بخش را خودش انجام می‌دهد.
 * نمادهای اصلی: default ToneSelector()، type ToneValue، toneLabel()، toneBody().
 * وابسته به: components/ui.tsx، components/Icon.tsx، types.ts.
 * استفاده می‌شود در: features/stores/StoreVoicePage.tsx، features/audio/Studios.tsx، features/marketing/ItemTone.tsx.
 */

import { useState } from "react";

import { api, errorMessage } from "../../api/client";
import Icon from "../../components/Icon";
import { Badge, Field, fa } from "../../components/ui";
import type { ToneOptions } from "../../types";

/** مقدارِ انتخابِ لحن: '' = انتخاب‌نشده (خودکار/پیش‌فرض)، 'neutral' = بدونِ لحن. */
export type ToneValue = {
  tone: string;
  tone_intensity: "low" | "medium" | "high";
  tone_rate: number;
  tone_pitch: number;
};

/** مقدارِ پیش‌فرض: لحنی انتخاب نشده. */
export const NO_TONE: ToneValue = { tone: "", tone_intensity: "medium", tone_rate: 0, tone_pitch: 0 };

/**
 * تابع «toneLabel»: برچسبِ فارسیِ خوانا برای یک انتخاب («گرم و صمیمی · زیاد»).
 * ورودی: options، value؛ خروجی: رشته (خالی اگر لحنی نیست).
 */
export function toneLabel(options: ToneOptions | undefined, value: Pick<ToneValue, "tone" | "tone_intensity">): string {
  const info = options?.tones.find((t) => t.key === value.tone);
  if (!info) return "";
  if (info.key === "neutral") return info.label;
  const inten = options?.intensities.find((i) => i.key === value.tone_intensity)?.label ?? "";
  return inten ? `${info.label} · ${inten}` : info.label;
}

/**
 * تابع «toneBody»: فیلدهای لحن را برای بدنهٔ درخواستِ API می‌سازد (فقط وقتی لحنی انتخاب شده).
 * ورودی: value؛ خروجی: شیء.
 */
export function toneBody(value: ToneValue): Record<string, unknown> {
  if (!value.tone) return {};
  return { tone: value.tone, tone_intensity: value.tone_intensity, tone_rate: value.tone_rate, tone_pitch: value.tone_pitch };
}

/** سطحِ پشتیبانیِ موتور به فارسی. */
const LEVEL_FA: Record<string, string> = { native: "کنترلِ بومی", hybrid: "ترکیبی", post: "پردازشِ بعد از ساخت" };

/**
 * کامپوننت React «ToneSelector»: انتخابگرِ لحن.
 * ورودی‌ها (props): options (فهرستِ لحن‌ها از API)، value، onChange، onHear (اختیاری: دکمهٔ «بشنو»)، hearing، allowAuto
 * (نمایشِ گزینهٔ «خودکار»)، autoLabel، compact (بدونِ راهنمای موتورها).
 * زیرکامپوننت‌ها: Badge، Field، Icon.
 * خروجی: JSX.
 */
export default function ToneSelector({
  options,
  value,
  onChange,
  onHear,
  hearing = false,
  allowAuto = false,
  autoLabel = "خودکار",
  compact = false,
  disabled = false,
  suggest,
}: {
  options: ToneOptions;
  value: ToneValue;
  onChange: (v: ToneValue) => void;
  onHear?: () => void;
  hearing?: boolean;
  allowAuto?: boolean;
  autoLabel?: string;
  compact?: boolean;
  disabled?: boolean;
  /** با این، دکمهٔ «لحنِ پیشنهادی» می‌آید: برنامه از روی متن و هویتِ کانال یک لحن برمی‌دارد و دلیلش را می‌گوید. */
  suggest?: { storeId: string | number; kind?: string; text?: string };
}) {
  const [showEngines, setShowEngines] = useState(false);
  const [asking, setAsking] = useState(false);
  const [why, setWhy] = useState("");
  const chosen = options.tones.find((t) => t.key === value.tone);
  const active = !!value.tone && value.tone !== "neutral";

  /** انتخابِ یک لحن؛ شدت و ریزتنظیم همان می‌ماند. */
  const pick = (key: string) => {
    setWhy("");
    onChange({ ...value, tone: key });
  };

  /** لحنِ پیشنهادیِ برنامه را می‌پرسد و همان را انتخاب می‌کند. اثر: POST /stores/{id}/voice/tone-suggest/. */
  const askSuggestion = async () => {
    if (!suggest) return;
    setAsking(true);
    try {
      const { data } = await api.post<{ tone: string; label: string; reason: string }>(`/stores/${suggest.storeId}/voice/tone-suggest/`, {
        kind: suggest.kind ?? "",
        text: suggest.text ?? "",
      });
      onChange({ ...value, tone: data.tone });
      setWhy(`${data.label}: ${data.reason}`);
    } catch (err) {
      setWhy(errorMessage(err));
    } finally {
      setAsking(false);
    }
  };

  return (
    <div className="space-y-3" data-testid="tone-selector">
      <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3" role="radiogroup" aria-label="لحنِ صدا">
        {allowAuto && (
          <button
            type="button"
            role="radio"
            aria-checked={value.tone === ""}
            disabled={disabled}
            onClick={() => pick("")}
            className="rounded-xl p-3 text-right"
            style={{
              border: `2px solid ${value.tone === "" ? "var(--brand)" : "var(--line)"}`,
              background: value.tone === "" ? "var(--brand-soft)" : "transparent",
            }}
          >
            <div className="font-bold" style={{ color: "var(--text)" }}>
              {autoLabel}
            </div>
            <div className="mt-1 text-xs" style={{ color: "var(--text-3)" }}>
              لحن را برنامه‌ریز یا تنظیماتِ فروشگاه تعیین می‌کند.
            </div>
          </button>
        )}
        {options.tones.map((t) => {
          const on = value.tone === t.key;
          return (
            <button
              key={t.key}
              type="button"
              role="radio"
              aria-checked={on}
              disabled={disabled}
              data-testid={`tone-${t.key}`}
              onClick={() => pick(t.key)}
              className="rounded-xl p-3 text-right"
              style={{ border: `2px solid ${on ? "var(--brand)" : "var(--line)"}`, background: on ? "var(--brand-soft)" : "transparent" }}
            >
              <div className="font-bold" style={{ color: "var(--text)" }}>
                {t.label}
              </div>
              <div className="mt-1 text-xs" style={{ color: "var(--text-3)" }}>
                {t.short}
              </div>
            </button>
          );
        })}
      </div>

      {active && (
        <div className="grid gap-4 sm:grid-cols-3">
          <Field label="شدتِ لحن" hint="کم: ظریف و طبیعی؛ زیاد: واضح‌تر (سقفِ طبیعی‌بودن همیشه حفظ می‌شود).">
            <div className="flex gap-1" role="radiogroup" aria-label="شدتِ لحن">
              {options.intensities.map((i) => (
                <button
                  key={i.key}
                  type="button"
                  role="radio"
                  aria-checked={value.tone_intensity === i.key}
                  disabled={disabled}
                  data-testid={`intensity-${i.key}`}
                  className={`u-btn u-btn-sm ${value.tone_intensity === i.key ? "u-btn-primary" : "u-btn-secondary"}`}
                  onClick={() => onChange({ ...value, tone_intensity: i.key })}
                >
                  {i.label}
                </button>
              ))}
            </div>
          </Field>
          <Field label={`${options.fine.rate.label}: ${fa(value.tone_rate)}${options.fine.rate.unit}`} hint="کندتر / تندتر از خودِ لحن.">
            <input
              type="range"
              min={options.fine.rate.min}
              max={options.fine.rate.max}
              step={1}
              disabled={disabled}
              value={value.tone_rate}
              onChange={(e) => onChange({ ...value, tone_rate: Number(e.target.value) })}
              className="w-full"
              aria-label={options.fine.rate.label}
            />
          </Field>
          <Field label={`${options.fine.pitch.label}: ${fa(value.tone_pitch)} ${options.fine.pitch.unit}`} hint="بم‌تر / زیرتر؛ برای صدای کلون‌شده اثر ندارد.">
            <input
              type="range"
              min={options.fine.pitch.min}
              max={options.fine.pitch.max}
              step={options.fine.pitch.step}
              disabled={disabled}
              value={value.tone_pitch}
              onChange={(e) => onChange({ ...value, tone_pitch: Number(e.target.value) })}
              className="w-full"
              aria-label={options.fine.pitch.label}
            />
          </Field>
        </div>
      )}

      <div className="flex flex-wrap items-center gap-2">
        {suggest && (
          <button type="button" className="u-btn u-btn-secondary u-btn-sm" disabled={disabled || asking} onClick={() => void askSuggestion()} data-testid="tone-suggest">
            {asking ? "کمی صبر کنید…" : "✨ لحنِ پیشنهادی"}
          </button>
        )}
        {why && (
          <span className="text-xs" style={{ color: "var(--text-3)" }} role="status">
            {why}
          </span>
        )}
        {onHear && (
          <button type="button" className="u-btn u-btn-secondary u-btn-sm" disabled={disabled || hearing} onClick={onHear} data-testid="tone-hear">
            <Icon name="play" size={14} />
            {hearing ? "در حال ساختِ نمونه…" : "بشنو با این لحن"}
          </button>
        )}
        {chosen && chosen.key !== "neutral" && <Badge tone="brand">{toneLabel(options, value)}</Badge>}
        {!compact && (
          <button type="button" className="u-btn u-btn-ghost u-btn-sm" onClick={() => setShowEngines((v) => !v)} aria-expanded={showEngines}>
            {showEngines ? "بستنِ راهنمای موتورها" : "هر موتور چه می‌کند؟"}
          </button>
        )}
      </div>

      {!compact && showEngines && (
        <div className="rounded-xl p-3 text-xs leading-6" style={{ border: "1px solid var(--line)", color: "var(--text-2)" }} data-testid="tone-engines">
          <p className="mb-2">{options.note}</p>
          <ul className="space-y-1">
            {Object.entries(options.engines).map(([key, e]) => (
              <li key={key}>
                <strong style={{ color: "var(--text)" }}>{e.label}</strong> <Badge tone={e.level === "native" ? "ok" : e.level === "hybrid" ? "info" : "neutral"}>{LEVEL_FA[e.level] ?? e.level}</Badge>
                {e.native.length > 0 && <> — خودِ موتور: {e.native.join("، ")}</>}
                {e.post.length > 0 && <> — پردازش: {e.post.join("، ")}</>}
                {e.note && <> ({e.note})</>}
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
