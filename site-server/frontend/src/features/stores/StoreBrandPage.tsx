/**
 * پروفایلِ برند: لحن، قوانین و اطلاعاتِ پرداخت (`PATCH /stores/{id}/profile/`).
 * نمادهای اصلی: default StoreBrandPage().
 * وابسته به: api/client.ts، components/Icon.tsx، components/ui.tsx، features/stores/StoreLayout.tsx، features/stores/BrandToneCard.tsx (لحنِ پیش‌فرضِ صدا).
 * استفاده می‌شود در: App.tsx.
 */

import { FormEvent, useState } from "react";
import { Link } from "react-router-dom";

import { api, errorMessage } from "../../api/client";
import Icon from "../../components/Icon";
import { Alert, Button, Card, Field, Input, SectionTitle, TextArea } from "../../components/ui";
import BrandToneCard from "./BrandToneCard";
import { useStore } from "./StoreLayout";

/** پروفایل برند — لحن، قوانین، و اطلاعات پرداخت. */
export default function StoreBrandPage() {
  const { store, profile, setProfile, storeId, setError, setNotice, reload } = useStore();
  const [busy, setBusy] = useState(false);
  const [brandFa, setBrandFa] = useState(store.brand_name_fa ?? "");

  /**
   * تابع «save»: ذخیره.
   * ورودی: e: FormEvent.
   * خروجی: Promise.
   * اثر جانبی: فراخوانی PATCH /stores/{…}/profile/؛ تغییر state: setBusy، setError، setNotice.
   */
  const save = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      if ((store.brand_name_fa ?? "") !== brandFa.trim()) {
        await api.patch(`/stores/${storeId}/`, { brand_name_fa: brandFa.trim() });
        await reload();
      }
      await api.patch(`/stores/${storeId}/profile/`, {
        brand_voice: profile.brand_voice,
        tone: profile.tone,
        shipping_policy: profile.shipping_policy,
        return_policy: profile.return_policy,
        payment_info: profile.payment_info,
      });
      setNotice("پروفایل برند ذخیره شد.");
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-5">
      <Alert tone="brand" title="این صفحه ورودی هر متنی است که AI می‌نویسد">
        لحن و صدای برند در پرامپت کپشن، سناریو و جواب ایجنت فروش می‌رود. خالی گذاشتنش
        یعنی خروجی شبیه بقیه‌ی فروشگاه‌ها می‌شود.
      </Alert>

      <Card>
        <SectionTitle>هویت برند</SectionTitle>
        <form onSubmit={save} className="grid gap-4 sm:grid-cols-2">
          <Field
            label="نامِ فارسیِ برند"
            hint="همین نام در کپشن، هشتگ، امضای ایمیل/پیامک، کاتالوگ، ارائه و پوستر می‌آید. نامِ لاتین فقط برای نشانیِ سایت و لوگو می‌ماند."
          >
            <Input
              value={brandFa}
              onChange={(e) => setBrandFa(e.target.value)}
              placeholder={`نامِ فارسیِ برند برای ${store.name}`}
              data-testid="brand-name-fa"
            />
          </Field>
          <Field label="لحن برند">
            <Input
              value={profile.tone}
              onChange={(e) => setProfile({ ...profile, tone: e.target.value })}
              placeholder="مثلاً صمیمی، رسمی، لوکس…"
            />
          </Field>
          <Field label="صدای برند">
            <Input
              value={profile.brand_voice}
              onChange={(e) => setProfile({ ...profile, brand_voice: e.target.value })}
            />
          </Field>
          <div className="sm:col-span-2" data-testid="brand-tone-links">
            <Alert tone="info" title="لحنِ ثابت برای کانال و صدا">
              لحنِ <Link to={`/stores/${storeId}/voice`}>گوینده (گرم، شاد، آرام، جدی…)</Link> و هدف، حوزه و سبکِ ثابتِ کانال در{" "}
              <Link to={`/stores/${storeId}/channel-identity`}>هویتِ کانال</Link> نگه داشته می‌شود؛ مولدها از همان‌ها پیروی می‌کنند.
            </Alert>
          </div>
          <Field label="قوانین ارسال">
            <TextArea
              rows={2}
              value={profile.shipping_policy}
              onChange={(e) => setProfile({ ...profile, shipping_policy: e.target.value })}
            />
          </Field>
          <Field label="قوانین مرجوعی">
            <TextArea
              rows={2}
              value={profile.return_policy}
              onChange={(e) => setProfile({ ...profile, return_policy: e.target.value })}
            />
          </Field>
          <div className="sm:col-span-2">
            <Field
              label="اطلاعات پرداخت"
              hint="ایجنت فروش عیناً همین متن را به مشتری می‌دهد — پس همان‌طور بنویسید که می‌خواهید مشتری بخواند."
            >
              <TextArea
                rows={2}
                value={profile.payment_info}
                onChange={(e) => setProfile({ ...profile, payment_info: e.target.value })}
                placeholder="مثلاً: کارت 6037-99XX-XXXX-1234 بانک ملی به نام … — بعد از واریز، رسید را در چت بفرستید."
              />
            </Field>
          </div>
          <div>
            <Button type="submit" disabled={busy}>
              <Icon name="check" size={15} />
              {busy ? "در حال ذخیره…" : "ذخیره پروفایل"}
            </Button>
          </div>
        </form>
      </Card>

      <BrandToneCard storeId={storeId} setError={setError} setNotice={setNotice} />
    </div>
  );
}
