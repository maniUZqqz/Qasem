/**
 * صفحه‌های زیرِ «صدا»: گفتار، افکت، موسیقی و کتابخانه (روی `Studios.tsx`).
 * نمادهای اصلی: AudioSpeechPage()، AudioSfxPage()، AudioMusicPage()، AudioLibraryPage().
 * وابسته به: api/client.ts، components/Icon.tsx، components/ui.tsx، features/audio/AssetCard.tsx،
 * features/audio/AudioLayout.tsx و 2 فایل دیگر.
 * استفاده می‌شود در: App.tsx.
 */

import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";

import { errorMessage } from "../../api/client";
import Icon from "../../components/Icon";
import { Alert, Card, EmptyState, SectionTitle, Spinner, fa } from "../../components/ui";
import AssetCard from "./AssetCard";
import { useAudio } from "./AudioLayout";
import { AssetKind, AudioAsset, listAssets } from "./api";
import { MusicStudio, SfxStudio, SpeechStudio } from "./Studios";

/**
 * کامپوننت React «Waiting»: انتظار تا خلاصهٔ صداها بیاید؛ اگر نیامد و خطایش بالای صفحه نوشته شد، چرخنده تا ابد نمی‌چرخد.
 * زیرکامپوننت‌ها: Spinner.
 * خروجی: JSX یا هیچ.
 */
export function Waiting() {
  const { failed } = useAudio();
  if (failed) return null;
  return (
    <div className="py-10 text-center">
      <Spinner />
    </div>
  );
}

/**
 * کامپوننت React «AudioSpeechPage»: صفحهٔ گفتارِ صدا.
 * بدونِ props.
 * هوک‌های دیگر: useAudio.
 * زیرکامپوننت‌ها: Waiting، Card، SectionTitle، SpeechStudio.
 * خروجی: JSX.
 */
export function AudioSpeechPage() {
  const { storeId, overview, setError } = useAudio();
  if (!overview) return <Waiting />;
  return (
    <Card>
      <SectionTitle>گفتار: متن به صدا</SectionTitle>
      <p className="mb-4 text-sm" style={{ color: "var(--text-2)" }}>
        متن را بنویسید، یک صدا انتخاب کنید و فایلِ صدا را بگیرید. بالای هر گروه از صداها نوشته شده که برای کارِ تجاری آزاد است
        یا نه. صدای خودتان را هم می‌توانید در «کلونِ صدا» بسازید تا این‌جا بیاید.
      </p>
      <SpeechStudio storeId={storeId} overview={overview} setError={setError} />
    </Card>
  );
}

/**
 * کامپوننت React «AudioSfxPage»: صفحهٔ افکت صوتیِ صدا.
 * بدونِ props.
 * هوک‌های دیگر: useAudio.
 * زیرکامپوننت‌ها: Waiting، Card، SectionTitle، SfxStudio.
 * خروجی: JSX.
 */
export function AudioSfxPage() {
  const { storeId, overview, setError } = useAudio();
  if (!overview) return <Waiting />;
  return (
    <Card>
      <SectionTitle>صدای محیط و افکت</SectionTitle>
      <p className="mb-4 text-sm" style={{ color: "var(--text-2)" }}>
        بنویسید چه صدایی می‌خواهید: باران، خیابان، کافه، قدم، باز شدنِ جعبه… تا ۳۰ ثانیه، آزاد برای کارِ تجاری.
        صدای محیطی که این‌جا می‌سازید در استودیوی ویدیو زیرِ گوینده می‌نشیند.
      </p>
      <SfxStudio storeId={storeId} overview={overview} setError={setError} />
    </Card>
  );
}

/**
 * کامپوننت React «AudioMusicPage»: صفحهٔ موسیقیِ صدا.
 * بدونِ props.
 * هوک‌های دیگر: useAudio.
 * زیرکامپوننت‌ها: Waiting، Card، SectionTitle، MusicStudio.
 * خروجی: JSX.
 */
export function AudioMusicPage() {
  const { storeId, overview, setError } = useAudio();
  if (!overview) return <Waiting />;
  return (
    <Card>
      <SectionTitle>موسیقیِ زمینه</SectionTitle>
      <p className="mb-4 text-sm" style={{ color: "var(--text-2)" }}>
        موسیقیِ بی‌کلامِ تازه برای کارِ خودتان؛ استفادهٔ تجاری آزاد است و نگرانِ کپی‌رایتِ آهنگِ کسِ دیگری نیستید.
      </p>
      <MusicStudio storeId={storeId} overview={overview} setError={setError} />
    </Card>
  );
}

const FILTERS: { key: "" | AssetKind; label: string }[] = [
  { key: "", label: "همه" },
  { key: "SPEECH", label: "گفتار" },
  { key: "SFX", label: "صدای محیط و افکت" },
  { key: "MUSIC", label: "موسیقی" },
];

/**
 * کامپوننت React «AudioLibraryPage»: صفحهٔ کتابخانهٔ صدا.
 * بدونِ props.
 * هوک‌ها: useState×2، useCallback×1، useEffect×1؛ هوک‌های دیگر: useAudio.
 * زیرکامپوننت‌ها: Card، SectionTitle، Alert، Link، Waiting، EmptyState، AssetCard، Icon.
 * خروجی: JSX.
 */
export function AudioLibraryPage() {
  const { storeId, setError } = useAudio();
  const [kind, setKind] = useState<"" | AssetKind>("");
  const [rows, setRows] = useState<AudioAsset[] | null>(null);

  /**
   * تابعِ پایدار (useCallback) «load»: بارگذاری.
   * خروجی: Promise.
   * اثر جانبی: تغییر state: setRows، setError.
   * وابسته به: [storeId, kind, setError].
   */
  const load = useCallback(async () => {
    try {
      setRows(await listAssets(storeId, { kind: kind || undefined, saved: true }));
    } catch (err) {
      setError(errorMessage(err));
    }
  }, [storeId, kind, setError]);

  useEffect(() => {
    void load();
  }, [load]);

  return (
    <Card>
      <SectionTitle>کتابخانهٔ صداها</SectionTitle>
      <div className="mb-3 flex flex-wrap gap-1">
        {FILTERS.map((f) => (
          <button key={f.key || "all"} type="button" onClick={() => setKind(f.key)}
            className={`u-badge ${kind === f.key ? "u-badge-brand" : "u-badge-neutral"}`}>
            {f.label}
          </button>
        ))}
      </div>
      <Alert tone="info">
        برای گذاشتنِ موسیقی یا صدای محیط زیرِ یک ویدیو: <Link to={`/stores/${storeId}/studio`}>تولید محتوا</Link> ›
        استودیوی ویدیو › «صدای پس‌زمینه». گفتار را می‌توانید دانلود کنید. چیزی که ذخیره نکنید، فردا پاک می‌شود.
      </Alert>
      <div className="mt-3 flex flex-col gap-2">
        {rows === null ? (
          <Waiting />
        ) : rows.length === 0 ? (
          <EmptyState icon="music" title="هنوز صدایی در کتابخانه نیست"
            action={<span className="text-sm" style={{ color: "var(--text-3)" }}>در گفتار، صدای محیط یا موسیقی چیزی بسازید و «ذخیره در کتابخانه» را بزنید.</span>} />
        ) : (
          <>
            <div className="text-xs" style={{ color: "var(--text-3)" }}>
              {fa(rows.length)} صدا
            </div>
            {rows.map((a) => (
              <AssetCard key={a.id} storeId={storeId} asset={a} setError={setError}
                onDeleted={(id) => setRows((r) => (r ?? []).filter((x) => x.id !== id))}
                onChange={(fresh) => {
                  if (!fresh.saved) setRows((r) => (r ?? []).filter((x) => x.id !== fresh.id));
                }}
                extra={
                  <>
                    {a.kind === "SPEECH" && (
                      <Link to={`/stores/${storeId}/audio/revoice?asset=${a.id}`} className="text-xs" style={{ color: "var(--brand)" }}>
                        با صدای دیگر ›
                      </Link>
                    )}
                    {a.used_in.length > 0 && (
                      <span className="text-xs" style={{ color: "var(--text-3)" }}>
                        <Icon name="film" size={12} /> در ویدیوهای {a.used_in.map((u) => fa(u.script)).join("، ")}
                      </span>
                    )}
                  </>
                } />
            ))}
          </>
        )}
      </div>
    </Card>
  );
}
