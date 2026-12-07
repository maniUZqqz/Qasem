/**
 * صفحهٔ «بازار: آمار و قیمت»: بازارشناسی (امتیازِ شش معیار و تصمیمِ هدف/زیرِ نظر/رد)، آمارِ تجارتِ کشورها (دستی با
 * منبع)، قیمت‌های دیده‌شدهٔ رقبا و «تحلیلِ بازار» (رشدِ سالِ آخر و کمینه/بیشینهٔ قیمت).
 * نمادهای اصلی: default MarketPage()، StudiesTab()، FlowsTab()، PricesTab()، IntelTab().
 * وابسته به: features/trade/{api,context,forms,ui,format,HsBrowser,CalcSmall}.
 * استفاده می‌شود در: features/trade/routes.tsx.
 * API: market/، flows/، prices/، reports/market-intel/، calc/market-score/.
 */

import { useState } from "react";
import { useSearchParams } from "react-router-dom";

import { cleanCodeInput } from "../../components/numberInput";
import { Badge, Button, Card, EmptyState, Input, Select } from "../../components/ui";
import { del, get, patch, post, tradePath, useLoad, type Rec } from "./api";
import { MarketScoreCalc } from "./CalcSmall";
import { countryOptions, currencyOptions, incotermOptions, useLookup, useRefs, useTrade } from "./context";
import { RecordModal, type FieldSpec } from "./forms";
import { money } from "./format";
import { HsField } from "./HsBrowser";
import { ConfirmButton, ErrorNote, HelpBtn, JDate, Money, Muted, PageHelp, Section, StatusBadge, Tabs } from "./ui";

/** منوی امتیازِ ۱ تا ۵ برای هر معیارِ بازارشناسی (کنترلِ دلخواهِ فرم). */
function ScorePicker({ value, set }: { value: Rec | undefined; set: (v: unknown) => void }) {
  const refs = useRefs();
  const crit = (refs?.enums.market_criteria ?? []) as unknown as Rec[];
  const v = value ?? {};
  return (
    <div className="space-y-1.5">
      {crit.map((c) => (
        <div key={c.key} className="flex flex-wrap items-center gap-2">
          <span className="text-sm" style={{ color: "var(--text-2)", minWidth: 220 }}>{c.label}</span>
          {[1, 2, 3, 4, 5].map((n) => (
            <button key={n} type="button" className={`u-btn u-btn-sm ${String(v[c.key]) === String(n) ? "u-btn-primary" : "u-btn-secondary"}`} onClick={() => set({ ...v, [c.key]: n })} aria-pressed={String(v[c.key]) === String(n)} data-score={`${c.key}-${n}`}>{money(n, 0)}</button>
          ))}
        </div>
      ))}
    </div>
  );
}

/** زبانهٔ بازارشناسی‌ها. */
function StudiesTab() {
  const { storeId, canWrite, version, bump } = useTrade();
  const refs = useRefs();
  const api = tradePath(storeId);
  const products = useLookup("products");
  const q = useLoad(() => get<{ results: Rec[] }>(`${api}/market/`, { limit: 200 }), [storeId, version]);
  const [edit, setEdit] = useState<Rec | "new" | null>(null);
  const rows = q.data?.results ?? [];
  const fields: FieldSpec[] = [
    { key: "title", label: "عنوان", required: true, span: 2, placeholder: "آبپاش در بازارِ عراق" },
    { key: "country", label: "کشورِ هدف", type: "select", options: countryOptions(refs) },
    { key: "product", label: "کالا", type: "select", options: products.options },
    { key: "hs_code", label: "کدِ HS", render: ({ value, set }) => <HsField value={value} onChange={set} /> },
    { key: "decision", label: "تصمیم", type: "select", options: refs?.enums.market_decisions ?? [] },
    { key: "scores", label: "امتیازها (۱ بد تا ۵ عالی)", span: 2, help: "market_study", render: ({ value, set }) => <ScorePicker value={value} set={set} /> },
    { key: "competitors", label: "رقبا و قیمتِ بازار", type: "textarea", span: 2 },
    { key: "entry_barriers", label: "تعرفه، استاندارد و موانع", type: "textarea", span: 2 },
    { key: "sources", label: "منبع‌ها (نشانی و تاریخ)", type: "textarea", span: 2, hint: "نمره‌ای که منبع ندارد حدس است." },
    { key: "notes", label: "یادداشت", type: "textarea", span: 2 },
  ];
  return (
    <div className="space-y-4">
      <Section title="بازارشناسی‌ها" help="market_study" actions={canWrite && <Button size="sm" type="button" onClick={() => setEdit("new")} data-testid="new-market">+ بازارشناسیِ تازه</Button>}>
        <ErrorNote problem={q.error} />
        {rows.length === 0 && !q.loading && <EmptyState icon="target" title="بازارشناسی‌ای نیست" description="برای هر کشورِ هدف شش معیار را نمره بدهید تا بازارها را عددی مقایسه کنید." />}
        {rows.length > 0 && (
          <div className="overflow-x-auto">
            <table className="u-table" data-testid="market-table">
              <thead><tr><th>عنوان</th><th>کشور</th><th>نمره (۰–۱۰۰)</th><th>تصمیم</th><th /></tr></thead>
              <tbody>
                {rows.map((m) => (
                  <tr key={m.id}>
                    <td><b>{m.title}</b>{m.hs_code && <Muted> — HS {m.hs_code}</Muted>}</td>
                    <td>{refs?.countries.find((c) => c.id === m.country)?.name_fa ?? "—"}</td>
                    <td><b className="u-num">{money(m.total_score, 1)}</b></td>
                    <td><StatusBadge value={m.decision === "target" ? "done" : m.decision === "drop" ? "blocked" : m.decision === "watch" ? "warn" : "pending"} label={refs?.enums.market_decisions?.find((o) => o.value === m.decision)?.label} /></td>
                    <td>{canWrite && <span className="flex justify-end gap-1.5"><Button size="sm" variant="ghost" type="button" onClick={() => setEdit(m)}>ویرایش</Button><ConfirmButton onConfirm={async () => { await del(`${api}/market/${m.id}/`); q.reload(); bump(); }}>حذف</ConfirmButton></span>}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Section>
      <MarketScoreCalc />
      {edit && (
        <RecordModal
          title={edit === "new" ? "بازارشناسیِ تازه" : "ویرایشِ بازارشناسی"}
          wide
          fields={fields}
          row={edit === "new" ? null : edit}
          seed={edit === "new" ? { decision: "undecided", scores: {} } : undefined}
          save={(b) => (edit === "new" ? post<Rec>(`${api}/market/`, b) : patch<Rec>(`${api}/market/${(edit as Rec).id}/`, b))}
          onClose={() => setEdit(null)}
          onSaved={() => { setEdit(null); q.reload(); bump(); }}
        />
      )}
    </div>
  );
}

/** زبانهٔ آمارِ تجارت (ورودِ دستی با منبع). */
function FlowsTab() {
  const { storeId, canWrite, version, bump } = useTrade();
  const refs = useRefs();
  const api = tradePath(storeId);
  const [f, setF] = useState<Rec>({ hs: "", country: "", flow: "" });
  const q = useLoad(() => get<{ results: Rec[] }>(`${api}/flows/`, { ...f, limit: 300 }), [storeId, JSON.stringify(f), version]);
  const [edit, setEdit] = useState<Rec | "new" | null>(null);
  const rows = q.data?.results ?? [];
  // نامِ فارسیِ کشور (یا «جهان»)
  const cname = (id: number | null) => refs?.countries.find((c) => c.id === id)?.name_fa ?? "جهان";
  const fields: FieldSpec[] = [
    { key: "country", label: "کشورِ گزارش‌دهنده", type: "select", options: countryOptions(refs), required: true },
    { key: "partner", label: "کشورِ شریک (خالی = جهان)", type: "select", options: countryOptions(refs), empty: "جهان" },
    { key: "hs_code", label: "کدِ HS (۲ تا ۶ رقم)", ltr: true, code: true, required: true },
    { key: "flow", label: "جریان", type: "select", options: refs?.enums.trade_flows ?? [], help: "trade_flow" },
    { key: "year", label: "سال (میلادی)", type: "number", decimals: false, required: true },
    { key: "value_usd", label: "ارزش (دلارِ آمریکا)", type: "number", required: true },
    { key: "quantity", label: "مقدار", type: "number" },
    { key: "unit", label: "یکای مقدار" },
    { key: "source", label: "منبع (Trade Map، UN Comtrade …)", span: 2 },
    { key: "source_url", label: "نشانیِ منبع", type: "url", span: 2, ltr: true },
    { key: "note", label: "یادداشت", span: 2 },
  ];
  return (
    <Section title="آمارِ تجارتِ کشورها" help="trade_flow" actions={canWrite && <Button size="sm" type="button" onClick={() => setEdit("new")} data-testid="new-flow">+ آمار</Button>}>
      <p className="mb-2 text-xs leading-6" style={{ color: "var(--text-3)" }}>برنامه خودش از اینترنت آمار نمی‌گیرد؛ عددها را از سایتِ آماری (مثلاً Trade Map یا UN Comtrade) می‌خوانید و با منبع اینجا ثبت می‌کنید تا رشدِ بازار را ببینید.</p>
      <div className="tr-filters mb-3">
        <Input dir="ltr" style={{ textAlign: "right" }} placeholder="کدِ HS (پیشوند)" value={f.hs} onChange={(e) => setF({ ...f, hs: cleanCodeInput(e.target.value) })} inputMode="decimal" />
        <Select value={f.country} onChange={(e) => setF({ ...f, country: e.target.value })} aria-label="کشور"><option value="">همهٔ کشورها</option>{(refs?.countries ?? []).map((c) => (<option key={c.id} value={c.iso2}>{c.name_fa}</option>))}</Select>
        <Select value={f.flow} onChange={(e) => setF({ ...f, flow: e.target.value })} aria-label="جریان"><option value="">واردات و صادرات</option>{(refs?.enums.trade_flows ?? []).map((o) => (<option key={String(o.value)} value={String(o.value)}>{o.label}</option>))}</Select>
      </div>
      <ErrorNote problem={q.error} />
      {rows.length === 0 && !q.loading && <Muted>آماری ثبت نشده.</Muted>}
      {rows.length > 0 && (
        <div className="overflow-x-auto">
          <table className="u-table" data-testid="flows-table">
            <thead><tr><th>کشور</th><th>شریک</th><th>HS</th><th>جریان</th><th>سال</th><th>ارزش (دلار)</th><th>منبع</th><th /></tr></thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.id}>
                  <td>{cname(r.country)}</td><td>{cname(r.partner)}</td><td dir="ltr" style={{ textAlign: "start" }}>{r.hs_code}</td>
                  <td><Badge tone={r.flow === "export" ? "ok" : "brand"}>{r.flow === "export" ? "صادرات" : "واردات"}</Badge></td>
                  <td className="u-num">{String(r.year)}</td><td><Money v={r.value_usd} max={0} /></td><td><Muted>{r.source}</Muted></td>
                  <td>{canWrite && <span className="flex justify-end gap-1.5"><Button size="sm" variant="ghost" type="button" onClick={() => setEdit(r)}>ویرایش</Button><ConfirmButton onConfirm={async () => { await del(`${api}/flows/${r.id}/`); q.reload(); bump(); }}>حذف</ConfirmButton></span>}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {edit && <RecordModal title={edit === "new" ? "آمارِ تازه" : "ویرایشِ آمار"} wide fields={fields} row={edit === "new" ? null : edit} seed={edit === "new" ? { flow: "import", year: String(new Date().getFullYear() - 1) } : undefined} save={(b) => (edit === "new" ? post<Rec>(`${api}/flows/`, b) : patch<Rec>(`${api}/flows/${(edit as Rec).id}/`, b))} onClose={() => setEdit(null)} onSaved={() => { setEdit(null); q.reload(); bump(); }} />}
    </Section>
  );
}

/** زبانهٔ قیمت‌های دیده‌شده. */
function PricesTab() {
  const { storeId, canWrite, version, bump } = useTrade();
  const refs = useRefs();
  const api = tradePath(storeId);
  const products = useLookup("products");
  const q = useLoad(() => get<{ results: Rec[] }>(`${api}/prices/`, { limit: 300 }), [storeId, version]);
  const [edit, setEdit] = useState<Rec | "new" | null>(null);
  const rows = q.data?.results ?? [];
  const fields: FieldSpec[] = [
    { key: "title", label: "کالا / مشخصات", required: true, span: 2 },
    { key: "competitor", label: "رقیب / فروشنده" },
    { key: "country", label: "بازار (کشور)", type: "select", options: countryOptions(refs) },
    { key: "price", label: "قیمتِ هر یکا", type: "number", required: true },
    { key: "currency", label: "ارز", type: "select", options: currencyOptions(refs) },
    { key: "unit", label: "یکا", placeholder: "pcs, kg" },
    { key: "incoterm", label: "شرطِ تحویل", type: "select", options: incotermOptions(refs), hint: "قیمتِ بدونِ شرطِ تحویل قابلِ مقایسه نیست." },
    { key: "hs_code", label: "کدِ HS", render: ({ value, set }) => <HsField value={value} onChange={set} /> },
    { key: "product", label: "کالای من", type: "select", options: products.options },
    { key: "observed_on", label: "تاریخِ مشاهده", type: "date" },
    { key: "source_kind", label: "از کجا دیدید؟", type: "select", options: refs?.enums.price_sources ?? [] },
    { key: "source", label: "منبع (نشانی یا شرح)", span: 2 },
    { key: "note", label: "یادداشت", span: 2 },
  ];
  return (
    <Section title="قیمت‌های دیده‌شده" help="price_observation" actions={canWrite && <Button size="sm" type="button" onClick={() => setEdit("new")} data-testid="new-price">+ قیمت</Button>}>
      <p className="mb-2 text-xs leading-6" style={{ color: "var(--text-3)" }}>هر قیمتی که از رقیب، نمایشگاه، کاتالوگ یا خریدار دیدید را با تاریخ، شرطِ تحویل و منبع ثبت کنید؛ بعداً کمینه، بیشینه و میانگین را در «تحلیلِ بازار» می‌بینید.</p>
      <ErrorNote problem={q.error} />
      {rows.length === 0 && !q.loading && <Muted>قیمتی ثبت نشده.</Muted>}
      {rows.length > 0 && (
        <div className="overflow-x-auto">
          <table className="u-table" data-testid="prices-table">
            <thead><tr><th>کالا</th><th>رقیب</th><th>کشور</th><th>قیمت</th><th>شرط</th><th>تاریخ</th><th>منبع</th><th /></tr></thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.id}>
                  <td><b>{r.title}</b>{r.hs_code && <Muted> — {r.hs_code}</Muted>}</td><td>{r.competitor || "—"}</td>
                  <td>{refs?.countries.find((c) => c.id === r.country)?.name_fa ?? "—"}</td>
                  <td><Money v={r.price} cur={refs?.currencies.find((c) => c.id === r.currency)?.code ?? ""} strong /> {r.unit && <Muted>/ {r.unit}</Muted>}</td>
                  <td>{refs?.incoterms.find((i) => i.id === r.incoterm)?.code ?? "—"}</td>
                  <td><JDate v={r.observed_on} /></td><td><Muted>{refs?.enums.price_sources?.find((o) => o.value === r.source_kind)?.label}</Muted></td>
                  <td>{canWrite && <span className="flex justify-end gap-1.5"><Button size="sm" variant="ghost" type="button" onClick={() => setEdit(r)}>ویرایش</Button><ConfirmButton onConfirm={async () => { await del(`${api}/prices/${r.id}/`); q.reload(); bump(); }}>حذف</ConfirmButton></span>}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {edit && <RecordModal title={edit === "new" ? "قیمتِ تازه" : "ویرایشِ قیمت"} wide fields={fields} row={edit === "new" ? null : edit} seed={edit === "new" ? { source_kind: "web" } : undefined} save={(b) => (edit === "new" ? post<Rec>(`${api}/prices/`, b) : patch<Rec>(`${api}/prices/${(edit as Rec).id}/`, b))} onClose={() => setEdit(null)} onSaved={() => { setEdit(null); q.reload(); bump(); }} />}
    </Section>
  );
}

/** زبانهٔ تحلیلِ بازار (رشد و قیمت) برای یک کدِ HS و کشور. */
function IntelTab() {
  const { storeId, version } = useTrade();
  const refs = useRefs();
  const [hs, setHs] = useState("");
  const [country, setCountry] = useState("");
  const q = useLoad(() => get<Rec>(`${tradePath(storeId)}/reports/market-intel/`, { hs, country }), [storeId, hs, country, version]);
  const d = q.data;
  return (
    <Section title="تحلیلِ بازار" help="market_study">
      <div className="tr-filters mb-3">
        <Input dir="ltr" style={{ textAlign: "right" }} placeholder="کدِ HS (پیشوند)" value={hs} onChange={(e) => setHs(cleanCodeInput(e.target.value))} inputMode="decimal" data-testid="intel-hs" />
        <Select value={country} onChange={(e) => setCountry(e.target.value)} aria-label="کشور"><option value="">همهٔ کشورها</option>{(refs?.countries ?? []).map((c) => (<option key={c.id} value={c.iso2}>{c.name_fa}</option>))}</Select>
      </div>
      <ErrorNote problem={q.error} />
      {d && d.flows.length === 0 && d.prices.length === 0 && <Muted>داده‌ای برای این جست‌وجو ثبت نشده؛ از زبانه‌های «آمارِ تجارت» و «قیمت‌های دیده‌شده» شروع کنید.</Muted>}
      {d?.flows.map((fl: Rec, i: number) => (
        <div className="tr-row" key={i}>
          <div className="grow">
            <div className="title"><b>{fl.country_name}</b> ← {fl.partner || "جهان"} — HS {fl.hs_code} — {fl.flow === "export" ? "صادرات" : "واردات"}</div>
            <Muted>{(fl.years ?? []).map((y: Rec) => `${y.year}: ${money(y.value_usd, 0)}`).join(" | ")}</Muted>
          </div>
          <div style={{ textAlign: "end" }}>
            <div>سالِ {fl.last_year}: <Money v={fl.last_value_usd} cur="USD" max={0} /></div>
            {fl.growth_pct != null && <Badge tone={Number(fl.growth_pct) >= 0 ? "ok" : "bad"}>{`${Number(fl.growth_pct) >= 0 ? "+" : ""}${money(fl.growth_pct, 1)}٪ نسبت به سالِ قبل`}</Badge>}
          </div>
        </div>
      ))}
      {d?.prices.map((p: Rec, i: number) => (
        <div className="tr-row" key={`p${i}`}>
          <div className="grow">
            <div className="title">قیمت — HS {p.hs_code} {p.country ? `— ${p.country}` : ""} ({p.currency}) — {money(p.count, 0)} مشاهده</div>
            <Muted>کمینه <Money v={p.min} /> — بیشینه <Money v={p.max} /> — میانگین <Money v={p.avg} /> — آخرین <Money v={p.latest} /> (<JDate v={p.latest_on} />)</Muted>
          </div>
        </div>
      ))}
    </Section>
  );
}

/** صفحهٔ بازار. */
export default function MarketPage() {
  const [sp, setSp] = useSearchParams();
  const tab = sp.get("tab") || "studies";
  return (
    <div className="space-y-4">
      <PageHelp
        id="market"
        what="پیش از صادرات به یک بازار، باید بدانید آن بازار چقدر می‌خرد، چقدر رشد می‌کند و رقبا چه قیمتی دارند. اینجا بازارها را نمره می‌دهید و آمار و قیمت را با منبع نگه می‌دارید."
        steps={["برای هر کشورِ هدف یک بازارشناسی بسازید و شش معیار را نمره دهید.", "آمارِ واردات/صادراتِ کدِ HS کالایتان را از منبعِ آماری بخوانید و ثبت کنید.", "قیمتِ رقبا را با شرطِ تحویل ثبت کنید و در «تحلیلِ بازار» ببینید."]}
        tip="نمره بدونِ منبع حدس است؛ ستونِ «منبع‌ها» را پر کنید."
        lesson="l36-market-research"
      />
      <Tabs value={tab} onChange={(k) => setSp({ tab: k }, { replace: true })} tabs={[{ key: "studies", label: "بازارشناسی" }, { key: "flows", label: "آمارِ تجارت" }, { key: "prices", label: "قیمت‌های دیده‌شده" }, { key: "intel", label: "تحلیلِ بازار" }]} />
      {tab === "studies" && <StudiesTab />}
      {tab === "flows" && <FlowsTab />}
      {tab === "prices" && <PricesTab />}
      {tab === "intel" && <IntelTab />}
      <Card><HelpBtn k="trade_flow" /> <Muted>ورودی‌های این صفحه دستی‌اند و هیچ‌جا ارسال یا دریافتِ خودکار انجام نمی‌شود.</Muted></Card>
    </div>
  );
}
