/**
 * صفحهٔ «هویتِ کانال» (`/stores/{id}/channel-identity`): هدف، حوزه، مخاطب، ستون‌های محتوا، سبک، لحن، ریتم و «هرگز نکن»ِ ثابتِ
 * کانال، نسخه‌دار و با تاریخچه؛ به‌علاوهٔ ویزاردِ پر کردن، امتیازِ هم‌خوانی، پنلِ الگوریتمِ منبع‌دار.
 * نمادهای اصلی: default ChannelIdentityPage().
 * وابسته به: features/identity/*، features/stores/StoreLayout.tsx، features/audio/api.ts، components/ui.tsx.
 * استفاده می‌شود در: App.tsx.
 */

import { useCallback, useEffect, useMemo, useState } from "react";

import { errorMessage } from "../../api/client";
import { Alert, Badge, Button, Card, Field, Input, Spinner, fa } from "../../components/ui";
import type { ToneOptions } from "../../types";
import { loadToneOptions } from "../audio/api";
import { useStore } from "../stores/StoreLayout";
import { type Identity, type IdentityResponse, loadIdentity, saveIdentity } from "./api";
import IdentityEditor from "./IdentityEditor";
import { AlgorithmPanel, ConsistencyPanel, HistoryPanel, WizardPanel } from "./IdentityPanels";
import "./identity.css";

/** زبانه‌های صفحهٔ «هویتِ کانال»: فرمِ هویت، ویزارد، امتیازِ هم‌خوانی، الگوریتم و تاریخچهٔ نسخه‌ها. */
type Tab = "identity" | "wizard" | "consistency" | "algorithm" | "history";
const TABS: { key: Tab; label: string }[] = [
  { key: "identity", label: "هویت" },
  { key: "wizard", label: "ویزارد (پیشنهاد از داده‌های شما)" },
  { key: "consistency", label: "امتیازِ هم‌خوانی" },
  { key: "algorithm", label: "الگوریتم" },
  { key: "history", label: "تاریخچه" },
];

/**
 * کامپوننت React «ChannelIdentityPage».
 * وضعیت: پاسخِ سرور (`server`)، پیش‌نویسِ فرم (`draft`)، زبانهٔ فعال، یادداشتِ نسخه.
 * اثرِ جانبی: GET/PUT /stores/{id}/channel-identity/؛ پیام‌ها با setError/setNotice از قابِ فروشگاه.
 */
export default function ChannelIdentityPage() {
  const { storeId, setError, setNotice } = useStore();
  const sid = String(storeId);
  const [server, setServer] = useState<IdentityResponse | null>(null);
  const [draft, setDraft] = useState<Identity | null>(null);
  const [tab, setTab] = useState<Tab>("identity");
  const [note, setNote] = useState("");
  const [saving, setSaving] = useState(false);
  const [source, setSource] = useState<"manual" | "wizard">("manual");
  const [toneOptions, setToneOptions] = useState<ToneOptions | null>(null);

  const load = useCallback(async () => {
    try {
      const r = await loadIdentity(sid);
      setServer(r);
      setDraft(r.data);
      setSource("manual");
    } catch (e) {
      setError(errorMessage(e));
    }
  }, [sid, setError]);

  useEffect(() => {
    void load();
    loadToneOptions().then(setToneOptions).catch(() => undefined);
  }, [load]);

  const dirty = useMemo(() => !!server && !!draft && JSON.stringify(server.data) !== JSON.stringify(draft), [server, draft]);

  const save = async () => {
    if (!draft) return;
    setSaving(true);
    setError(null);
    try {
      const r = await saveIdentity(sid, draft, note, source);
      setServer(r);
      setDraft(r.data);
      setNote("");
      setSource("manual");
      setNotice(r.version_created ? `نسخهٔ ${fa(r.version)} هویتِ کانال ثبت شد؛ مولدها از همین به بعد از آن پیروی می‌کنند.` : "تغییری نبود؛ نسخهٔ تازه‌ای ساخته نشد.");
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setSaving(false);
    }
  };

  if (!server || !draft) {
    return (
      <div className="py-10 text-center">
        <Spinner />
      </div>
    );
  }

  return (
    <div className="ci-page space-y-4" data-testid="channel-identity-page">
      <Alert tone="brand" title="هویتِ ثابتِ کانال">
        اینجا «کانالِ شما چیست» را یک بار می‌نویسید: هدف، حوزه، مخاطب، ستون‌های محتوا، سبکِ دیداری و کپشن، لحنِ صدا و آنچه هرگز نباید بشود. ایده‌ها،
        کپشن‌ها، اسکریپت‌ها، پوسترها و صدا همه از همین می‌خوانند و هر محتوای تازه پیش از «آماده» با آن سنجیده می‌شود. تغییرِ هویت عمدی است و
        تاریخچه دارد.
      </Alert>

      <div className="ci-head">
        <div className="ci-complete" data-testid="ci-complete">
          <span>کاملیِ پروفایل: {fa(server.completeness.percent)}٪</span>
          <span className="ci-bar-track"><span className="ci-bar-fill ci-ok" style={{ width: `${server.completeness.percent}%` }} /></span>
          {server.completeness.missing.length > 0 && <span className="ci-muted">خالی: {server.completeness.missing.join("، ")}</span>}
        </div>
        {server.exists ? <Badge tone="ok">نسخهٔ {fa(server.version)} فعال</Badge> : <Badge tone="warn">هنوز ثبت نشده</Badge>}
      </div>

      <nav className="u-tabs" aria-label="هویتِ کانال">
        {TABS.map((t) => (
          <button key={t.key} type="button" className={`u-tab ${tab === t.key ? "active" : ""}`} onClick={() => setTab(t.key)} data-testid={`ci-tab-${t.key}`}>
            {t.label}
          </button>
        ))}
      </nav>

      {tab === "identity" && (
        <>
          {server.errors.length > 0 && <Alert tone="bad">{server.errors.join(" ")}</Alert>}
          {server.notes.length > 0 && !dirty && (
            <Alert tone="info" title="پیشنهاد">
              <ul className="ci-notes">{server.notes.map((n) => <li key={n}>{n}</li>)}</ul>
            </Alert>
          )}
          <IdentityEditor value={draft} onChange={setDraft} options={server.options} toneOptions={toneOptions} />
          <Card>
            <div className="ci-savebar">
              <div className="min-w-[16rem] flex-1">
                <Field label="چرا عوض شد؟ (یادداشتِ نسخه، اختیاری)">
                  <Input value={note} maxLength={300} onChange={(e) => setNote(e.target.value)} data-testid="ci-note" placeholder="مثلاً: تمرکز روی فروشِ اشتراک" />
                </Field>
              </div>
              <Button onClick={() => void save()} disabled={saving || (!dirty && server.exists)} data-testid="ci-save">
                {saving ? "در حال ثبت…" : server.exists ? "ثبتِ نسخهٔ تازه" : "ثبتِ هویتِ کانال"}
              </Button>
              {dirty && <Button variant="ghost" onClick={() => setDraft(server.data)}>برگرداندنِ تغییرها</Button>}
              {dirty && <Badge tone="warn">ذخیره نشده</Badge>}
              {source === "wizard" && dirty && <Badge tone="info">از ویزارد</Badge>}
            </div>
          </Card>
        </>
      )}

      {tab === "wizard" && (
        <WizardPanel
          storeId={sid}
          onApply={(data) => {
            setDraft(data);
            setSource("wizard");
            setTab("identity");
            setNotice("پیشنهادِ ویزارد در فرم گذاشته شد؛ مرور و اصلاح کنید و بعد «ثبت» را بزنید.");
          }}
        />
      )}
      {tab === "consistency" && <ConsistencyPanel storeId={sid} hasIdentity={server.exists} />}
      {tab === "algorithm" && <AlgorithmPanel storeId={sid} />}
      {tab === "history" && <HistoryPanel storeId={sid} version={server.version} onRolledBack={() => void load()} />}
    </div>
  );
}
