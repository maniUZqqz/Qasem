/**
 * صفحهٔ «گزارش‌های تجارت»: پرونده‌ها به‌تفکیکِ مرحله، تعهدهای ارزیِ باز، پرداخت‌ها، محموله‌های نزدیک، بهای
 * تمام‌شدهٔ هر کالا از برآوردهای ذخیره‌شده، قیفِ طرف‌ها، «برآورد در برابر واقعی» و خروجیِ اکسل (۱۳ برگه).
 * نمادهای اصلی: default ReportsPage()، EXCEL_PARTS.
 * وابسته به: features/trade/{api,context,ui,format,DealTabs}.
 * استفاده می‌شود در: features/trade/routes.tsx.
 * API: reports/<deals-by-stage|commitments|landed-by-product|payments|shipments|party-funnel|cost-variance>/، reports/export.xlsx.
 */

import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";

import { Badge, Button, Select } from "../../components/ui";
import { downloadFile, get, problemOf, tradePath, useLoad, type Problem, type Rec } from "./api";
import { useLookup, useTrade } from "./context";
import { VariancePanel } from "./DealTabs";
import { money } from "./format";
import { ErrorNote, JDate, Money, Muted, PageHelp, Section, StatusBadge, Tabs } from "./ui";

/** برگه‌های خروجیِ اکسل (کلیدِ API ⇒ برچسب). */
export const EXCEL_PARTS: [string, string][] = [
  ["all", "همهٔ برگه‌ها (یک فایل)"], ["deals", "پرونده‌ها"], ["payments", "پرداخت‌ها"], ["shipments", "محموله‌ها"], ["commitments", "تعهدهای ارزی"],
  ["parties", "طرف‌ها"], ["products", "کالاها"], ["landed", "بهای تمام‌شده"], ["costs", "هزینه‌ها"], ["market", "بازارشناسی"], ["fairs", "نمایشگاه‌ها"],
  ["rfqs", "استعلام‌ها"], ["customs", "اظهارنامه‌ها"],
];

/** صفحهٔ گزارش‌ها. */
export default function ReportsPage() {
  const { storeId, version } = useTrade();
  const api = tradePath(storeId);
  const base = `/stores/${storeId}/trade`;
  const [sp, setSp] = useSearchParams();
  const tab = sp.get("tab") || "stages";
  const deals = useLookup("deals");
  const [dealId, setDealId] = useState("");
  const [busy, setBusy] = useState("");
  const [err, setErr] = useState<Problem | null>(null);
  const stages = useLoad(() => get<Rec>(`${api}/reports/deals-by-stage/`), [storeId, version]);
  const commit = useLoad(() => get<{ results: Rec[] }>(`${api}/reports/commitments/`), [storeId, version]);
  const pays = useLoad(() => get<Rec>(`${api}/reports/payments/`), [storeId, version]);
  const ships = useLoad(() => get<{ results: Rec[] }>(`${api}/reports/shipments/`, { days: 90 }), [storeId, version]);
  const landed = useLoad(() => get<{ results: Rec[] }>(`${api}/reports/landed-by-product/`), [storeId, version]);

  // دانلودِ یک برگهٔ اکسل با توکنِ کاربر
  const download = async (which: string, label: string) => {
    setBusy(which);
    setErr(null);
    try {
      await downloadFile(`${api}/reports/export.xlsx`, `trade-${which}.xlsx`, { which });
    } catch (e) {
      setErr(problemOf(e));
    } finally {
      setBusy("");
    }
    void label;
  };

  // میله‌های «پرونده‌ها در هر مرحله»
  const bars = (rows: Rec[] | undefined, dir: string) => {
    const max = Math.max(1, ...(rows ?? []).map((r) => r.count));
    return (rows ?? []).map((r) => (
      <div className="tr-bar-row" key={r.key}>
        <Link to={`${base}/deals?direction=${dir}&stage=${r.key}`} className="lbl">{r.title}</Link>
        <div className="tr-bar"><span style={{ width: `${(r.count / max) * 100}%`, opacity: r.count ? 1 : 0.15 }} /></div>
        <span className="u-num text-xs">{money(r.count, 0)}</span>
      </div>
    ));
  };

  return (
    <div className="space-y-4">
      <PageHelp
        id="reports"
        what="گزارش‌های آماده برای تصمیم‌گیری و پیگیری، و خروجیِ اکسل با سرستونِ فارسی برای حسابدار، ترخیص‌کار یا بانک."
        steps={["گزارش را از زبانه‌ها انتخاب کنید؛ عددها زنده از پرونده‌هایتان‌اند.", "«برآورد در برابر واقعی» را برای هر پرونده ببینید تا پروندهٔ بعدی را دقیق‌تر برآورد کنید.", "برای اشتراک‌گذاری، برگهٔ اکسل را دانلود کنید."]}
        tip="گزارش‌ها فقط می‌خوانند؛ چیزی ارسال یا منتشر نمی‌شود."
        lesson="l45-cost-variance"
      />
      <Tabs
        value={tab}
        onChange={(k) => setSp({ tab: k }, { replace: true })}
        tabs={[{ key: "stages", label: "پرونده‌ها در مراحل" }, { key: "money", label: "پول و تعهد" }, { key: "ships", label: "محموله‌ها" }, { key: "landed", label: "بهای تمام‌شدهٔ کالاها" }, { key: "variance", label: "برآورد در برابر واقعی" }, { key: "excel", label: "خروجیِ اکسل" }]}
      />
      <ErrorNote problem={err} />

      {tab === "stages" && (
        <div className="tr-two">
          <Section title="پرونده‌های بازِ صادرات">{bars(stages.data?.export, "export")}</Section>
          <Section title="پرونده‌های بازِ واردات">{bars(stages.data?.import, "import")}</Section>
        </div>
      )}

      {tab === "money" && (
        <div className="space-y-4">
          <Section title="تعهدهای ارزیِ باز" help="fx_commitment">
            {(commit.data?.results ?? []).length === 0 && <Muted>تعهدِ بازی نیست.</Muted>}
            {(commit.data?.results ?? []).map((c) => (
              <div className="tr-row" key={c.id}>
                <div className="grow"><div className="title">{c.deal_number} {c.declaration_no && <Muted>— کوتاژ {c.declaration_no}</Muted>}</div><Muted>باقی‌مانده <Money v={c.remaining} cur={c.currency} /> از <Money v={c.amount} cur={c.currency} /> — مهلت <JDate v={c.due_on} rel /></Muted></div>
                <StatusBadge value={c.state} label={c.state === "overdue" ? "عقب‌افتاده" : c.state === "partial" ? "تسویهٔ بخشی" : "باز"} />
              </div>
            ))}
          </Section>
          <Section title="خلاصهٔ پرداخت‌ها به‌تفکیکِ ارز" help="payment_methods">
            {Object.keys(pays.data ?? {}).length === 0 && <Muted>پرداختی ثبت نشده.</Muted>}
            {Object.entries(pays.data ?? {}).map(([k, v]) => {
              const [dir, cur] = k.split(":");
              const x = v as Rec;
              return (
                <div className="tr-row" key={k}>
                  <div className="grow"><b>{dir === "in" ? "دریافت" : "پرداخت"}</b> <Badge tone="neutral">{cur}</Badge></div>
                  <span>برنامه‌ریزی‌شده <Money v={x.planned ?? "0"} /> — عقب‌افتاده <Money v={x.late ?? "0"} /> — انجام‌شده <Money v={x.paid ?? "0"} /></span>
                </div>
              );
            })}
          </Section>
        </div>
      )}

      {tab === "ships" && (
        <Section title="محموله‌های ۹۰ روزِ آینده یا دیرکرده" help="shipment_eta">
          {(ships.data?.results ?? []).length === 0 && <Muted>محموله‌ای در این بازه نیست.</Muted>}
          {(ships.data?.results ?? []).map((s) => (
            <div className="tr-row" key={s.id}>
              <div className="grow"><div className="title">{s.number} <Muted>— پروندهٔ {s.deal_number} — {s.doc_no}</Muted></div><Muted>ETA: <JDate v={s.eta} rel /></Muted></div>
              <StatusBadge value={s.status} />
            </div>
          ))}
        </Section>
      )}

      {tab === "landed" && (
        <Section title="بهای تمام‌شدهٔ هر کالا (از برآوردهای ذخیره‌شده)" help="calc_landed_cost">
          {(landed.data?.results ?? []).length === 0 && <Muted>هنوز برآوردِ «بهای تمام‌شدهٔ واردات» ذخیره نکرده‌اید؛ در «ماشین‌حساب‌ها» محاسبه و ذخیره کنید.</Muted>}
          {(landed.data?.results ?? []).length > 0 && (
            <div className="overflow-x-auto">
              <table className="u-table">
                <thead><tr><th>کالا</th><th>HS</th><th>تعداد برآورد</th><th>آخرین (ریال)</th><th>کمترین</th><th>بیشترین</th></tr></thead>
                <tbody>
                  {landed.data!.results.map((r, i) => (
                    <tr key={i}><td>{r.name}</td><td dir="ltr" style={{ textAlign: "start" }}>{r.hs_code || "—"}</td><td className="u-num">{money(r.count, 0)}</td><td><Money v={r.latest} max={0} strong /></td><td><Money v={r.min} max={0} /></td><td><Money v={r.max} max={0} /></td></tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Section>
      )}

      {tab === "variance" && (
        <div className="space-y-4">
          <Section title="کدام پرونده؟">
            <Select value={dealId} onChange={(e) => setDealId(e.target.value)} style={{ maxWidth: 420 }} aria-label="پرونده" data-testid="variance-deal">
              <option value="">پرونده را انتخاب کنید…</option>
              {deals.options.map((o) => (<option key={String(o.value)} value={String(o.value)}>{o.label}</option>))}
            </Select>
          </Section>
          {dealId && <VariancePanel dealId={Number(dealId)} key={dealId} />}
        </div>
      )}

      {tab === "excel" && (
        <Section title="خروجیِ اکسل" help="deal_cost">
          <p className="mb-3 text-xs leading-6" style={{ color: "var(--text-3)" }}>هر دکمه یک فایلِ xlsx با سرستونِ فارسی و برگهٔ راست‌به‌چپ می‌سازد؛ مبلغ‌ها همان عددهای دقیقِ برنامه‌اند.</p>
          <div className="flex flex-wrap gap-2">
            {EXCEL_PARTS.map(([k, label]) => (
              <Button key={k} type="button" variant={k === "all" ? "primary" : "secondary"} size="sm" disabled={!!busy} onClick={() => download(k, label)} data-excel={k}>
                {busy === k ? "در حالِ ساخت…" : `↓ ${label}`}
              </Button>
            ))}
          </div>
        </Section>
      )}
    </div>
  );
}
