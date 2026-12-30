/**
 * «تغییرِ صدا»: یک ضبط (یا صدای یک فیلم) به متن تبدیل می‌شود، کاربر اگر واژه‌ای غلط بود درستش می‌کند و همان حرف
 * با صدای دیگری، سرِ همان زمان‌ها، گفته می‌شود (بک‌اند: services/audio/revoice.py).
 * نمادهای اصلی: AudioRevoicePage().
 * وابسته به: api/client.ts، components/Icon.tsx، components/ui.tsx، features/audio/{api,AssetCard,AudioLayout,ToneSelector,parts}.
 * استفاده می‌شود در: App.tsx.
 */

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";

import { errorMessage } from "../../api/client";
import Icon from "../../components/Icon";
import { Alert, Button, Card, Field, SectionTitle, Spinner, TextArea, fa } from "../../components/ui";
import type { ToneOptions } from "../../types";
import AssetCard from "./AssetCard";
import { useAudio } from "./AudioLayout";
import { Waiting } from "./AudioPages";
import ToneSelector, { NO_TONE, toneBody, type ToneValue } from "./ToneSelector";
import { AudioAsset, assetFile, getAsset, hearAsset, listAssets, loadToneOptions, revoiceAsset, saidOf, seconds, uploadRecording } from "./api";
import { EngineStatus, VoicePicker } from "./parts";
import { useAuthAudio } from "./useAuthAudio";

/** نوعِ فایل‌هایی که پنجرهٔ انتخابِ فایل نشان می‌دهد (فیلم هم می‌شود داد؛ فقط صدایش برداشته می‌شود). */
const ACCEPT = "audio/*,video/mp4,video/webm,.m4a,.opus,.amr,.3gp,.caf";

/** زمانِ آغازِ یک جمله به شکلِ «۰:۰۷». */
function clock(at: number): string {
  const s = Math.floor(at);
  return `${fa(Math.floor(s / 60))}:${fa(s % 60).padStart(2, "۰")}`;
}

/**
 * کامپوننت React «AudioRevoicePage»: صفحهٔ «تغییرِ صدا» در سه گام (ضبط، متن، صدای تازه).
 * هوک‌های دیگر: useAudio، useSearchParams (‎?asset=شناسه از دکمهٔ کتابخانه)، useAuthAudio.
 * خروجی: JSX.
 */
export function AudioRevoicePage() {
  const { storeId, overview, setError } = useAudio();
  const [query, setQuery] = useSearchParams();
  const [library, setLibrary] = useState<AudioAsset[]>([]);
  const [source, setSource] = useState<AudioAsset | null>(null);
  const [texts, setTexts] = useState<Record<number, string>>({});
  const [voice, setVoice] = useState("");
  const [tone, setTone] = useState<ToneValue>(NO_TONE);
  const [toneOptions, setToneOptions] = useState<ToneOptions | null>(null);
  const [keep, setKeep] = useState(true);
  const [busy, setBusy] = useState("");
  const [results, setResults] = useState<AudioAsset[]>([]);
  const [playing, setPlaying] = useState<string | null>(null);
  const picker = useRef<HTMLInputElement>(null);
  const audio = useAuthAudio();

  const voices = useMemo(() => (overview?.voices ?? []).filter((v) => v.where === "node"), [overview]);
  const said = saidOf(source);
  const wanted = query.get("asset");

  /** یک کار را با نشانهٔ «در حالِ انجام» و پیغامِ خطای فارسی اجرا می‌کند. */
  const run = useCallback(
    async (name: string, work: () => Promise<void>) => {
      setBusy(name);
      setError(null);
      try {
        await work();
      } catch (err) {
        setError(errorMessage(err));
      } finally {
        setBusy("");
      }
    },
    [setError],
  );

  /** ضبطی انتخاب شد: همان لحظه به متن تبدیل می‌شود، بی دکمهٔ دیگر. */
  const choose = useCallback(
    (asset: AudioAsset) =>
      run("hear", async () => {
        setSource(asset);
        setTexts({});
        setPlaying(null);
        setSource(await hearAsset(storeId, asset.id));
      }),
    [run, storeId],
  );

  useEffect(() => {
    listAssets(storeId, { kind: "SPEECH", saved: true }).then((rows) => setLibrary(rows.filter((a) => a.status === "READY"))).catch(() => undefined);
    loadToneOptions().then(setToneOptions).catch(() => undefined);
  }, [storeId]);

  useEffect(() => {
    if (!voice && voices.length) setVoice(voices.find((v) => v.available)?.id ?? "");
  }, [voices, voice]);

  useEffect(() => {
    if (!wanted || String(source?.id ?? "") === wanted) return;
    getAsset(storeId, Number(wanted)).then(choose).catch((err) => setError(errorMessage(err)));
    // فقط با عوض شدنِ نشانی
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [wanted, storeId]);

  // تا متن آماده شود هر ۳ ثانیه پرسیده می‌شود
  const waiting = said?.state === "running";
  const sourceId = source?.id;
  useEffect(() => {
    if (!waiting || !sourceId) return;
    const id = window.setInterval(() => {
      getAsset(storeId, sourceId).then(setSource).catch(() => undefined);
    }, 3000);
    return () => window.clearInterval(id);
  }, [waiting, sourceId, storeId]);

  /** فایلِ گوشی یا رایانه به کتابخانه می‌رود و شنیده می‌شود. */
  const upload = (file: File | undefined) => {
    if (!file) return;
    void run("upload", async () => {
      const asset = await uploadRecording(storeId, file);
      setLibrary((rows) => [asset, ...rows]);
      setQuery({}, { replace: true });
      await choose(asset);
    });
  };

  const lines = said?.state === "ready" ? said.lines ?? [] : [];
  const chosen = voices.find((v) => v.id === voice);
  const empty = lines.length > 0 && lines.every((line, i) => !(texts[i] ?? line.text).trim());

  /** جمله‌ها با صدای انتخاب‌شده در صفِ ساخت می‌روند. */
  const make = () =>
    void run("make", async () => {
      if (!source) return;
      const made = await revoiceAsset(storeId, source.id, {
        voice,
        keep_timing: keep,
        lines: lines.map((line, i) => ({ i, text: texts[i] ?? line.text })),
        ...toneBody(tone),
      });
      setResults((rows) => [made, ...rows].slice(0, 6));
    });

  if (!overview) return <Waiting />;

  return (
    <Card>
      <SectionTitle>تغییرِ صدا: همین حرف، با صدای دیگر</SectionTitle>
      <p className="mb-4 text-sm" style={{ color: "var(--text-2)" }}>
        ضبطِ گوشی یا یک فیلم بدهید. حرف‌ها به متن تبدیل می‌شود؛ اگر واژه‌ای اشتباه بود درستش کنید، صدای تازه را انتخاب کنید و «بساز» را بزنید.
      </p>
      <div className="flex flex-col gap-5">
        <EngineStatus overview={overview} keys={["moss"]} />

        <section className="flex flex-col gap-2" aria-label="ضبط">
          <b className="text-sm" style={{ color: "var(--text)" }}>۱. ضبط</b>
          <div className="flex flex-wrap items-center gap-2">
            <input ref={picker} type="file" accept={ACCEPT} hidden data-testid="revoice-file"
              onChange={(e) => { upload(e.target.files?.[0]); e.target.value = ""; }} />
            <Button onClick={() => picker.current?.click()} disabled={!!busy}>
              <Icon name="mic" size={14} />
              {busy === "upload" ? "در حالِ فرستادن…" : "انتخابِ فایلِ صدا یا فیلم"}
            </Button>
            {library.length > 0 && (
              <select className="u-input max-w-xs" aria-label="از کتابخانه" value={source?.id ?? ""} disabled={!!busy}
                onChange={(e) => {
                  const row = library.find((a) => a.id === Number(e.target.value));
                  if (row) void choose(row);
                }}>
                <option value="">یا از کتابخانهٔ صداها…</option>
                {library.map((a) => (
                  <option key={a.id} value={a.id}>{a.title || a.kind_label} ({seconds(a.duration)})</option>
                ))}
              </select>
            )}
            {source && !playing && (
              <Button size="sm" variant="ghost"
                onClick={() => void audio.load(assetFile(storeId, source.id)).then(setPlaying).catch((err) => setError(errorMessage(err)))}>
                <Icon name="play" size={13} />
                شنیدنِ ضبط
              </Button>
            )}
          </div>
          {playing && <audio controls autoPlay src={playing} className="h-9 w-full max-w-lg" />}
        </section>

        {source && (
          <section className="flex flex-col gap-2" aria-label="متن">
            <b className="text-sm" style={{ color: "var(--text)" }}>۲. متن</b>
            {(waiting || busy === "hear") && (
              <div className="flex items-center gap-2 text-sm" style={{ color: "var(--text-3)" }}>
                <Spinner size={14} />
                سرورِ پردازش دارد «{source.title}» را گوش می‌دهد…
              </div>
            )}
            {said?.state === "failed" && !busy && (
              <Alert tone="warn">
                {said.error}{" "}
                <button type="button" className="underline" onClick={() => void choose(source)}>دوباره</button>
              </Alert>
            )}
            {lines.length > 0 && (
              <>
                <p className="text-xs" style={{ color: "var(--text-3)" }}>
                  واژه‌ای اشتباه شنیده شده؟ همین‌جا درستش کنید. هر جمله‌ای را که نمی‌خواهید گفته شود خالی کنید.
                </p>
                <div className="flex flex-col gap-2" data-testid="revoice-lines">
                  {lines.map((line, i) => (
                    <div key={`${source.id}-${i}`} className="flex items-start gap-2">
                      <span className="w-10 shrink-0 pt-2 text-xs tabular-nums" style={{ color: "var(--text-3)" }}>{clock(line.start)}</span>
                      <TextArea rows={line.text.length > 90 ? 2 : 1} maxLength={400} value={texts[i] ?? line.text} aria-label={`جملهٔ ${fa(i + 1)}`}
                        onChange={(e) => setTexts((t) => ({ ...t, [i]: e.target.value }))} />
                    </div>
                  ))}
                </div>
                {!!said?.more && <Alert tone="warn">ضبط خیلی بلند است؛ {fa(said.more)} جملهٔ آخر نیامد. بقیه را جدا بدهید.</Alert>}
              </>
            )}
          </section>
        )}

        {lines.length > 0 && (
          <section className="flex flex-col gap-3" aria-label="صدای تازه">
            <b className="text-sm" style={{ color: "var(--text)" }}>۳. صدای تازه</b>
            <VoicePicker voices={voices} value={voice} onChange={setVoice} />
            {toneOptions && (
              <details className="rounded-xl p-3" style={{ border: "1px solid var(--line)" }} open={!!tone.tone}>
                <summary className="cursor-pointer text-sm font-medium" style={{ color: "var(--text-2)" }}>
                  لحن و احساس {tone.tone ? "· انتخاب شد" : "· (پیش‌فرضِ فروشگاه)"}
                </summary>
                <div className="mt-3">
                  <ToneSelector options={toneOptions} value={tone} onChange={setTone} allowAuto autoLabel="لحنِ پیش‌فرضِ فروشگاه" />
                </div>
              </details>
            )}
            <Field label="زمان‌بندی" hint={keep ? "هر جمله همان لحظه‌ای شروع می‌شود که در ضبط شروع شده بود؛ برای گذاشتن روی همان فیلم." : "جمله‌ها پشتِ سرِ هم و با مکثِ کوتاه گفته می‌شوند."}>
              <label className="flex items-center gap-2 text-sm" style={{ color: "var(--text-2)" }}>
                <input type="checkbox" checked={keep} onChange={(e) => setKeep(e.target.checked)} />
                سرِ همان زمان‌های ضبط بماند
              </label>
            </Field>
            <div className="flex flex-wrap items-center gap-3">
              <Button onClick={make} disabled={!!busy || empty || !chosen?.available} data-testid="revoice-make">
                <Icon name="sparkle" size={14} />
                {busy === "make" ? "در حالِ فرستادن…" : "بساز"}
              </Button>
              {chosen && !chosen.commercial && (
                <span className="text-xs" style={{ color: "var(--warn)" }}>این صدا مجوزِ استفادهٔ تجاری ندارد ({chosen.license}).</span>
              )}
            </div>
          </section>
        )}

        {results.length > 0 && (
          <div className="flex flex-col gap-2">
            {results.map((a) => (
              <AssetCard key={a.id} storeId={storeId} asset={a} setError={setError}
                onDeleted={(id) => setResults((rows) => rows.filter((x) => x.id !== id))} />
            ))}
          </div>
        )}
      </div>
    </Card>
  );
}
