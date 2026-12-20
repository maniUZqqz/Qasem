/**
 * لحنِ صدا و هشدارِ هویتِ کانال برای یک کارِ برنامهٔ بازاریابی: لحنِ پیشنهادیِ برنامه‌ریز (با دلیل) که کاربر عوضش می‌کند و نمونه‌اش را
 * می‌شنود، و هشدارهای نگهبانِ هم‌خوانی با «اصلاحِ یک‌کلیکی» و «این انحراف عمدی است».
 * نمادهای اصلی: ItemTone()، IdentityWarnings().
 * وابسته به: features/audio/ToneSelector.tsx، features/identity/api.ts، features/marketing/api.ts.
 * استفاده می‌شود در: features/marketing/MarketingPlanPage.tsx.
 */

import { useEffect, useState } from "react";

import { api, errorMessage } from "../../api/client";
import { Alert, Badge, Button, ErrorBox } from "../../components/ui";
import type { ToneOptions } from "../../types";
import { loadToneOptions } from "../audio/api";
import ToneSelector, { NO_TONE, toneBody, toneLabel, type ToneValue } from "../audio/ToneSelector";
import { type GuardFix, fixItem, ignoreItem } from "../identity/api";
import { type PlanItem, patchItem } from "./api";

/** قالب‌هایی که صدا دارند و برایشان لحن معنا دارد (همان فهرستِ بک‌اند `hooks.TONE_KINDS`). */
export const TONE_KINDS = ["voiceover", "reel", "line_reel", "story", "motion", "video_edit", "up3d"];

/** منبعِ لحنِ فعلی به فارسی. */
const SOURCE_FA: Record<string, string> = { planner: "پیشنهادِ برنامه‌ریز", user: "انتخابِ شما", identity_fix: "اصلاحِ هویتِ کانال" };

/** مقدارِ انتخابگر را از `item.tone` (شکلِ بک‌اند {tone, intensity, rate, pitch}) می‌سازد. */
function valueOf(item: PlanItem): ToneValue {
  const t = item.tone;
  if (!t) return NO_TONE;
  const x = t as { tone?: string; intensity?: string; rate?: number; pitch?: number };
  return { tone: x.tone ?? "", tone_intensity: (x.intensity as ToneValue["tone_intensity"]) ?? "medium", tone_rate: Number(x.rate ?? 0), tone_pitch: Number(x.pitch ?? 0) };
}

/**
 * کامپوننت «ItemTone»: انتخابِ لحنِ همین کار + نمونهٔ شنیداری.
 * ورودی‌ها: item، storeId، onChanged (کارِ به‌روز را به صفحه می‌دهد).
 */
export function ItemTone({ item, storeId, onChanged }: { item: PlanItem; storeId: string; onChanged: (i: PlanItem) => void }) {
  const [options, setOptions] = useState<ToneOptions | null>(null);
  const [value, setValue] = useState<ToneValue>(valueOf(item));
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [hearing, setHearing] = useState(false);
  const [sample, setSample] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  useEffect(() => setValue(valueOf(item)), [item.tone]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    if (open && !options) loadToneOptions().then(setOptions).catch((e) => setErr(errorMessage(e)));
  }, [open, options]);

  const label = options ? toneLabel(options, value) : "";
  const save = async (v: ToneValue) => {
    setBusy(true);
    setErr(null);
    try {
      onChanged(await patchItem(storeId, item.id, (v.tone ? toneBody(v) : { tone: "" }) as Parameters<typeof patchItem>[2]));
    } catch (e) {
      setErr(errorMessage(e));
    } finally {
      setBusy(false);
    }
  };
  const hear = async () => {
    setHearing(true);
    setErr(null);
    try {
      const text = (item.draft || item.title).slice(0, 240);
      const r = await api.post<{ url: string }>(`/stores/${storeId}/voice/preview/`, { text, ...toneBody(value) });
      setSample(r.data.url);
    } catch (e) {
      setErr(errorMessage(e));
    } finally {
      setHearing(false);
    }
  };

  return (
    <div className="it-box" data-testid="item-tone">
      <div className="it-row">
        <strong>لحنِ صدا</strong>
        {item.tone ? <Badge tone="brand">{label || (item.tone as { tone?: string }).tone}</Badge> : <Badge tone="neutral">بدونِ لحن</Badge>}
        {item.tone_source && <span className="mp-muted">{SOURCE_FA[item.tone_source] ?? item.tone_source}</span>}
        {item.tone_reason && item.tone_source === "planner" && <span className="mp-muted">— {item.tone_reason}</span>}
        <Button size="sm" variant="ghost" onClick={() => setOpen(!open)} aria-expanded={open} data-testid="item-tone-toggle">
          {open ? "بستن" : "تغییرِ لحن"}
        </Button>
      </div>
      {open && options && (
        <>
          <ToneSelector options={options} value={value} onChange={setValue} compact onHear={() => void hear()} hearing={hearing} allowAuto autoLabel="پیشنهادِ برنامه‌ریز" />
          {sample && <audio key={sample} controls autoPlay src={sample} className="w-full" />}
          <div className="it-row">
            <Button size="sm" disabled={busy} onClick={() => void save(value)} data-testid="item-tone-save">
              {value.tone ? "ذخیرهٔ لحنِ این کار" : "برگشت به پیشنهادِ برنامه‌ریز"}
            </Button>
          </div>
        </>
      )}
      {err && <ErrorBox message={err} />}
    </div>
  );
}

/**
 * کامپوننت «IdentityWarnings»: هشدارهای نگهبانِ هم‌خوانیِ این کار با دکمهٔ اصلاحِ یک‌کلیکی و «این انحراف عمدی است».
 * ورودی‌ها: item، storeId، onChanged.
 */
export function IdentityWarnings({ item, storeId, onChanged }: { item: PlanItem; storeId: string; onChanged: (i: PlanItem) => void }) {
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const rep = item.identity;
  if (!rep || (rep.verdict === "ok" && rep.warnings.length === 0)) return null;

  const run = async (fn: () => Promise<unknown>) => {
    setBusy(true);
    setErr(null);
    try {
      const out = (await fn()) as { item?: PlanItem };
      if (out?.item) onChanged(out.item);
    } catch (e) {
      setErr(errorMessage(e));
    } finally {
      setBusy(false);
    }
  };
  const tone = rep.verdict === "drift" ? "bad" : "warn";
  return (
    <div className="it-warn" data-testid="identity-warnings">
      <Alert tone={tone} title={`هم‌خوانی با هویتِ کانال: ${rep.score}٪ — ${rep.verdict === "drift" ? "منحرف" : "کمی منحرف"}`}>
        {item.identity_ignored ? "انحراف را عمدی اعلام کرده‌اید؛ کار می‌تواند «آماده» شود." : "تا اصلاح یا تأییدِ «عمدی» نشود، این کار «آماده» حساب نمی‌شود."}
      </Alert>
      {item.identity_refocus && (
        <Alert tone="info" title="در صفِ بازنویسی در حوزهٔ کانال">
          هوش مصنوعی متن را با هویتِ کانال بازنویسی می‌کند؛ متنِ تازه که آمد دوباره سنجیده می‌شود.
        </Alert>
      )}
      {rep.warnings.map((w) => (
        <div key={w.code} className="it-row">
          <span>{w.text}</span>
          {w.fix && (
            <Button size="sm" variant="secondary" disabled={busy || (w.fix.action === "refocus_niche" && !!item.identity_refocus)} onClick={() => run(() => fixItem(storeId, item.id, w.fix as GuardFix))} data-testid={`item-fix-${w.fix.action}`}>
              {w.fix.label}
            </Button>
          )}
        </div>
      ))}
      {!item.identity_ignored && rep.verdict === "drift" && (
        <div className="it-row">
          <Button size="sm" variant="ghost" disabled={busy} onClick={() => run(() => ignoreItem(storeId, item.id, "عمدی"))} data-testid="item-ignore">
            این انحراف عمدی است
          </Button>
        </div>
      )}
      {err && <ErrorBox message={err} />}
    </div>
  );
}
