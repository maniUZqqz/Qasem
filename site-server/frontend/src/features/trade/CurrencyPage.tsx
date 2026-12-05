/**
 * صفحهٔ «نرخِ ارز و تعهد»: جدیدترین نرخِ هر ارز و هر نوع (با نشانِ کهنگی)، ثبتِ نرخِ تازه، دریافتِ اختیاری از نشانیِ
 * خودِ مالک، تعهدهای ارزیِ صادرات و تسویه‌شان، و جدولِ «عددهای مقرراتی» با منبع، تاریخِ بررسی و میزانِ اطمینان.
 * نمادهای اصلی: default CurrencyPage()، RatesTab()، ParamsTab().
 * وابسته به: features/trade/{api,context,forms,ui,format,dates,PayParts}.
 * استفاده می‌شود در: features/trade/routes.tsx. API: rates/ (+ latest، fetch/)، commitments/، سراسری ref/params/.
 */

import { useState } from "react";
import { useSearchParams } from "react-router-dom";

import { Badge, Button, Card } from "../../components/ui";
import { del, get, post, problemOf, tradePath, useLoad, type Problem, type Rec } from "./api";
import { currencyOptions, useRefs, useTrade } from "./context";
import { daysFromToday, isoToday } from "./dates";
import { RecordModal, type FieldSpec } from "./forms";
import { money, safeUrl } from "./format";
import { CommitmentsPanel } from "./PayParts";
import { ConfidenceBadge, ConfirmButton, ErrorNote, JDate, Money, Muted, PageHelp, Section, Tabs } from "./ui";

/** زبانهٔ نرخ‌ها. */
function RatesTab() {
  const { storeId, canWrite, version, bump } = useTrade();
  const refs = useRefs();
  const api = tradePath(storeId);
  const latest = useLoad(() => get<{ results: Rec[] }>(`${api}/rates/`, { latest: 1 }), [storeId, version]);
  const all = useLoad(() => get<{ results: Rec[] }>(`${api}/rates/`, { limit: 60 }), [storeId, version]);
  const settings = useLoad(() => get<Rec>(`${api}/settings/`), [storeId, version]);
  const [add, setAdd] = useState(false);
  const [msg, setMsg] = useState<string>("");
  const [err, setErr] = useState<Problem | null>(null);
  const fields: FieldSpec[] = [
    { key: "currency", label: "ارز", type: "select", options: currencyOptions(refs).filter((o) => !String(o.label).startsWith("IRR")), required: true },
    { key: "kind", label: "نوعِ نرخ", type: "select", options: refs?.enums.rate_kinds ?? [], help: "payment_methods" },
    { key: "rate_irr", label: "ریال به ازای هر واحدِ ارز", type: "number", unit: "ریال", required: true },
    { key: "as_of", label: "مربوط به تاریخ", type: "date" },
    { key: "source", label: "منبع (از کجا خواندید؟)", span: 2, hint: "مثلاً «سامانهٔ ... ساعتِ ۱۰ صبح»؛ بدونِ منبع نرخ قابلِ اتکا نیست." },
    { key: "note", label: "یادداشت", span: 2 },
  ];
  const rows = latest.data?.results ?? [];
  return (
    <div className="space-y-4">
      <Section
        title="جدیدترین نرخِ هر ارز"
        help="lc_presentation"
        actions={
          canWrite && (
            <>
              {settings.data?.rates_enabled && settings.data?.rates_url && (
                <Button size="sm" variant="secondary" type="button" onClick={async () => { try { const r = await post<Rec>(`${api}/rates/fetch/`); setMsg(`نرخ‌ها دریافت شد (${money(r.saved ?? r.count ?? 0, 0)} مورد).`); bump(); } catch (e) { setErr(problemOf(e)); } }}>دریافت از نشانیِ شما</Button>
              )}
              <Button size="sm" type="button" onClick={() => setAdd(true)} data-testid="new-rate">+ نرخِ تازه</Button>
            </>
          )
        }
      >
        <p className="mb-2 text-xs leading-6" style={{ color: "var(--text-3)" }}>
          در ایران چند نرخ هم‌زمان هست (آزاد، مرکز مبادله، مبنای گمرک، بانکی). برنامه هیچ نرخی را حدس نمی‌زند؛ شما نرخِ هر نوع را با منبع و زمان ثبت می‌کنید و ماشین‌حساب‌ها از آخرین نرخ استفاده می‌کنند. نرخِ کهنه (بیش از ۳ روز) علامت می‌خورد.
        </p>
        {msg && <div className="tr-note mb-2" data-tone="ok">{msg}</div>}
        <ErrorNote problem={latest.error ?? err} />
        {rows.length === 0 && !latest.loading && <Muted>نرخی ثبت نشده است؛ بدونِ نرخ، تبدیلِ ریالی انجام نمی‌شود (و حدس زده نمی‌شود).</Muted>}
        {rows.length > 0 && (
          <div className="overflow-x-auto">
            <table className="u-table" data-testid="rates-table">
              <thead><tr><th>ارز</th><th>نوع</th><th>ریال به ازای هر واحد</th><th>تومان</th><th>زمان</th><th>منبع</th><th /></tr></thead>
              <tbody>
                {rows.map((r) => {
                  const age = daysFromToday(String(r.as_of).slice(0, 10));
                  return (
                    <tr key={r.id}>
                      <td><b>{r.currency_code ?? refs?.currencies.find((c) => c.id === r.currency)?.code}</b></td>
                      <td>{refs?.enums.rate_kinds?.find((o) => o.value === r.kind)?.label ?? r.kind}</td>
                      <td><Money v={r.rate_irr} max={0} strong /></td>
                      <td><Money v={Number(r.rate_irr) / 10} max={0} /></td>
                      <td><JDate v={String(r.as_of).slice(0, 10)} rel /> {age !== null && age < -3 && <Badge tone="warn">کهنه</Badge>}</td>
                      <td><Muted>{r.source || "—"}</Muted></td>
                      <td>{canWrite && <ConfirmButton onConfirm={async () => { await del(`${api}/rates/${r.id}/`); bump(); }}>حذف</ConfirmButton>}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </Section>
      <Section title="تاریخچهٔ نرخ‌ها">
        {(all.data?.results ?? []).slice(0, 30).map((r) => (
          <div className="tr-row" key={r.id}>
            <div className="grow"><b>{r.currency_code ?? refs?.currencies.find((c) => c.id === r.currency)?.code}</b> <Money v={r.rate_irr} max={0} /> <Muted>— {refs?.enums.rate_kinds?.find((o) => o.value === r.kind)?.label} — <JDate v={String(r.as_of).slice(0, 10)} /></Muted></div>
          </div>
        ))}
        {(all.data?.results ?? []).length === 0 && <Muted>تاریخچه‌ای نیست.</Muted>}
      </Section>
      {add && (
        <RecordModal
          title="ثبتِ نرخِ ارز"
          fields={fields}
          seed={{ kind: "manual", as_of: isoToday() }}
          save={(b) => post<Rec>(`${api}/rates/`, { ...b, as_of: b.as_of ? `${b.as_of}T12:00:00+03:30` : undefined })}
          onClose={() => setAdd(false)}
          onSaved={() => { setAdd(false); bump(); }}
        />
      )}
    </div>
  );
}

/** زبانهٔ عددهای مقرراتی. */
function ParamsTab() {
  const params = useLoad(() => get<Rec[]>("/trade/ref/params/"), []);
  const rows = params.data ?? [];
  return (
    <Section title="عددهای مقرراتیِ پیش‌فرض (با منبع و اطمینان)" help="export_incentives">
      <p className="mb-2 text-xs leading-6" style={{ color: "var(--text-3)" }}>
        این عددها فقط پیش‌فرض‌اند و در ماشین‌حساب‌ها اگر خودتان ننویسید به‌کار می‌روند. «حدس» یعنی منبعِ رسمیِ ماشین‌خوان پیدا نشده؛ پیش از تکیه با بانک یا ترخیص‌کار بسنجید. هر چه «متغیر» است مدام عوض می‌شود.
      </p>
      <ErrorNote problem={params.error} />
      {rows.map((p) => (
        <div className="tr-row" key={p.key}>
          <div className="grow">
            <div className="title">{p.title_fa} {p.volatile && <Badge tone="warn">متغیر</Badge>}</div>
            <div className="mt-0.5 text-sm" style={{ color: "var(--text-2)" }}>
              <b className="u-num">{p.value_text || money(p.value_num, 3)}</b> {p.unit}
            </div>
            {p.note_fa && <Muted>{p.note_fa}</Muted>}
            <div><Muted>{safeUrl(p.source_url) ? <a href={safeUrl(p.source_url)} target="_blank" rel="noopener noreferrer" style={{ color: "var(--brand-strong)" }}>{p.source_title}</a> : p.source_title} — آخرین بررسی: <JDate v={p.last_checked} /></Muted></div>
          </div>
          <ConfidenceBadge c={p.confidence} />
        </div>
      ))}
    </Section>
  );
}

/** صفحهٔ ارز و تعهد. */
export default function CurrencyPage() {
  const [sp, setSp] = useSearchParams();
  const tab = sp.get("tab") || "rates";
  return (
    <div className="space-y-4">
      <PageHelp
        id="currency"
        what="هر محاسبهٔ ریالی به نرخِ ارز نیاز دارد، و هر صادرکننده تعهدِ برگرداندنِ ارز به چرخهٔ رسمی دارد. اینجا نرخ‌ها را با منبع ثبت می‌کنید و تعهدهای ارزیِ صادرات را تا رفعِ کامل پیگیری می‌کنید."
        steps={["نرخِ هر نوع را با منبع و زمان ثبت کنید (برنامه هیچ نرخی را حدس نمی‌زند).", "با هر اظهارِ صادراتی، مبلغِ تعهد را ثبت کنید؛ مهلتش را می‌بینید.", "هر بار که ارز را به یکی از روش‌های مجاز رفع کردید، «ثبتِ تسویه» را بزنید."]}
        tip="مهلتِ رفعِ تعهد و روش‌های مجاز با بخشنامه‌ها عوض می‌شود؛ مهلتِ پیش‌فرضِ این برنامه «حدسی» علامت خورده و باید با بخشنامهٔ جاری تطبیق داده شود."
        lesson="l22-export-fx-commitment"
      />
      <Tabs value={tab} onChange={(k) => setSp({ tab: k }, { replace: true })} tabs={[{ key: "rates", label: "نرخِ ارز" }, { key: "commitments", label: "تعهدِ ارزی" }, { key: "params", label: "عددهای مقرراتی" }]} />
      {tab === "rates" && <RatesTab />}
      {tab === "commitments" && <CommitmentsPanel />}
      {tab === "params" && <ParamsTab />}
      <Card><Muted>نرخ‌ها و عددهای این صفحه برای محاسبه و پیگیری‌اند؛ تصمیمِ مالی را با بانکِ عامل و منبعِ رسمی تأیید کنید.</Muted></Card>
    </div>
  );
}
