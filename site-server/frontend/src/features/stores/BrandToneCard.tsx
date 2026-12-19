/**
 * کارتِ «لحنِ پیش‌فرضِ صدا» در پروفایلِ برند: همان لحنِ پیش‌فرضِ فروشگاه که صفحهٔ «صدا و گوینده» نگه می‌دارد
 * (`StoreProfile.voice_profile.tone*`)، این‌جا هم کنارِ «لحن برند» دیده و عوض می‌شود تا تنظیماتِ برند یک‌جا باشد.
 * خواندن: `GET /stores/{id}/voice/`؛ ذخیره: `PATCH /stores/{id}/voice/` با کلِ پروفایلِ صدای ذخیره‌شده + فیلدهای لحن (بقیهٔ
 * تنظیماتِ گوینده دست نمی‌خورد)؛ «بشنو»: `POST /stores/{id}/voice/preview/` (نمونهٔ کوتاه، چیزی ذخیره نمی‌شود).
 * نمادهای اصلی: default BrandToneCard().
 * وابسته به: api/client.ts، components/ui.tsx، features/audio/ToneSelector.tsx، types.ts.
 * استفاده می‌شود در: features/stores/StoreBrandPage.tsx.
 */

import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";

import { api, errorMessage } from "../../api/client";
import Icon from "../../components/Icon";
import { Alert, Badge, Button, Card, SectionTitle, Spinner } from "../../components/ui";
import type { StoreVoice, VoiceProfileValues } from "../../types";
import ToneSelector, { NO_TONE, toneLabel, type ToneValue } from "../audio/ToneSelector";

/** پاسخِ پیش‌نمایش (فقط بخش‌هایی که این کارت نشان می‌دهد). */
type Preview = { url: string; speaker: { tone?: string } };

/**
 * تابع «toneOf»: فیلدهای لحنِ یک پروفایلِ صدا را به مقدارِ انتخابگر تبدیل می‌کند.
 * ورودی: p (پروفایلِ صدا)؛ خروجی: ToneValue (بدونِ لحن ⇒ NO_TONE).
 */
function toneOf(p: VoiceProfileValues | null): ToneValue {
  if (!p) return NO_TONE;
  return { tone: p.tone ?? "", tone_intensity: p.tone_intensity ?? "medium", tone_rate: p.tone_rate ?? 0, tone_pitch: p.tone_pitch ?? 0 };
}

/**
 * کامپوننت React «BrandToneCard»: انتخاب، شنیدن و ذخیرهٔ لحنِ پیش‌فرضِ صدای فروشگاه از صفحهٔ برند.
 * ورودی‌ها (props): storeId، setError، setNotice (پیام‌های بالای صفحهٔ فروشگاه).
 * اثر جانبی: GET/PATCH /stores/{id}/voice/ و POST …/voice/preview/.
 * خروجی: JSX.
 */
export default function BrandToneCard({
  storeId,
  setError,
  setNotice,
}: {
  storeId: string | number;
  setError: (m: string | null) => void;
  setNotice: (m: string | null) => void;
}) {
  const [data, setData] = useState<StoreVoice | null>(null);
  const [value, setValue] = useState<ToneValue>(NO_TONE);
  const [saving, setSaving] = useState(false);
  const [hearing, setHearing] = useState(false);
  const [preview, setPreview] = useState<Preview | null>(null);

  /**
   * تابعِ پایدار «load»: پروفایلِ صدای فروشگاه و فهرستِ لحن‌ها را می‌خواند.
   * اثر جانبی: GET /stores/{…}/voice/؛ تغییر state: setData، setValue.
   */
  const load = useCallback(async () => {
    try {
      const { data: payload } = await api.get<StoreVoice>(`/stores/${storeId}/voice/`);
      setData(payload);
      setValue(toneOf(payload.profile));
    } catch (err) {
      setError(errorMessage(err));
    }
  }, [storeId, setError]);

  useEffect(() => {
    void load();
  }, [load]);

  if (!data) {
    return (
      <Card>
        <SectionTitle>لحنِ پیش‌فرضِ صدا</SectionTitle>
        <div className="py-4 text-center">
          <Spinner />
        </div>
      </Card>
    );
  }
  const options = data.options.tone;
  if (!options) return null;
  const saved = toneOf(data.profile);
  const dirty = JSON.stringify(saved) !== JSON.stringify(value);

  /**
   * تابع «save»: کلِ پروفایلِ صدای ذخیره‌شده + لحنِ تازه را ذخیره می‌کند (گوینده، سرعت و بقیه دست نمی‌خورد).
   * اثر جانبی: PATCH /stores/{…}/voice/؛ تغییر state: setSaving، setData، setNotice/setError.
   */
  const save = async () => {
    setSaving(true);
    setError(null);
    setNotice(null);
    try {
      const { data: payload } = await api.patch<StoreVoice>(`/stores/${storeId}/voice/`, {
        profile: { ...data.profile, ...value },
      });
      setData(payload);
      setValue(toneOf(payload.profile));
      setNotice("لحنِ پیش‌فرضِ صدای فروشگاه ذخیره شد — گفتارهای بعدی با همین لحن ساخته می‌شوند.");
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  /**
   * تابع «hear»: یک نمونهٔ کوتاه با گویندهٔ فعلی و لحنِ انتخاب‌شده (ذخیره‌نشده) می‌سازد.
   * اثر جانبی: POST /stores/{…}/voice/preview/؛ تغییر state: setHearing، setPreview.
   */
  const hear = async () => {
    setHearing(true);
    setError(null);
    try {
      const { data: result } = await api.post<Preview>(`/stores/${storeId}/voice/preview/`, {
        language: "fa",
        ...data.profile,
        ...value,
      });
      setPreview(result);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setHearing(false);
    }
  };

  return (
    <div data-testid="brand-tone-card">
    <Card>
      <SectionTitle action={saved.tone && saved.tone !== "neutral" ? <Badge tone="brand">{toneLabel(options, saved)}</Badge> : undefined}>
        لحنِ پیش‌فرضِ صدا
      </SectionTitle>
      <p className="mb-3 text-xs leading-6" style={{ color: "var(--text-3)" }}>
        لحن و احساسِ همهٔ گفتارهای این فروشگاه (ریلز، استوری، گوینده، استودیوی صدا). برنامه‌ریز برای هر کار لحنِ مناسبِ همان قالب را پیشنهاد
        می‌دهد و در کارتِ هر کار عوض‌شدنی است. گوینده و سرعت و تلفظ در <Link to={`/stores/${storeId}/voice`}>صدا و گوینده</Link> است.
      </p>
      <ToneSelector
        options={options}
        compact
        allowAuto
        autoLabel="بدونِ لحنِ پیش‌فرض"
        value={value}
        onChange={setValue}
        hearing={hearing}
        onHear={() => void hear()}
      />
      {preview && (
        <div className="mt-3 flex flex-wrap items-center gap-2" data-testid="brand-tone-preview">
          <audio controls src={preview.url} className="max-w-full" />
          {preview.speaker.tone && <Badge tone="brand">لحن: {preview.speaker.tone}</Badge>}
        </div>
      )}
      {dirty && (
        <Alert tone="info" title="ذخیره نشده">
          لحنِ تازه هنوز ذخیره نشده؛ اول «بشنو» را امتحان کنید.
        </Alert>
      )}
      <div className="mt-3">
        <Button onClick={() => void save()} disabled={saving || !dirty} data-testid="brand-tone-save">
          <Icon name="check" size={15} />
          {saving ? "در حال ذخیره…" : "ذخیرهٔ لحنِ صدا"}
        </Button>
      </div>
    </Card>
    </div>
  );
}
