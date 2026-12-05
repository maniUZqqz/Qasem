/**
 * صفحه‌های «استعلام‌ها»: فهرستِ استعلام‌ها (کالا، کرایه، بیمه، ترخیص، بازرسی) و صفحهٔ هر استعلام با پیشنهادها،
 * «جدولِ مقایسهٔ هم‌پایه» (ریالِ برابر با هزینه‌های جاافتاده، رتبه، درصدِ گران‌تر از ارزان‌ترین، هشدار) و دکمهٔ «برگزین».
 * نمادهای اصلی: default RfqsPage()، RfqPage().
 * وابسته به: features/trade/{api,context,forms,ui,format}.
 * استفاده می‌شود در: features/trade/routes.tsx.
 * API: rfqs/، rfqs/<id>/، rfqs/<id>/offers/ (+ select/)، rfqs/<id>/compare/.
 */

import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";

import { Badge, Button, Card, EmptyState, Input, Select, Spinner } from "../../components/ui";
import { del, get, patch, post, problemOf, tradePath, useLoad, type Problem, type Rec } from "./api";
import { currencyOptions, incotermOptions, useLookup, useRefs, useTrade } from "./context";
import { RecordModal, type FieldSpec } from "./forms";
import { money, pct } from "./format";
import { ConfirmButton, ErrorNote, HelpBtn, JDate, Money, Muted, PageHelp, Section, StatusBadge } from "./ui";

/** نامِ فارسیِ نوعِ استعلام. */
function kindLabel(refs: ReturnType<typeof useRefs>, v: string): string {
  return refs?.enums.rfq_kinds?.find((o) => o.value === v)?.label ?? v;
}

/** فهرستِ استعلام‌ها با ساختِ تازه. */
export default function RfqsPage() {
  const { storeId, canWrite, version, bump } = useTrade();
  const refs = useRefs();
  const nav = useNavigate();
  const api = tradePath(storeId);
  const deals = useLookup("deals");
  const products = useLookup("products");
  const [f, setF] = useState<Rec>({ q: "", kind: "", status: "" });
  const [create, setCreate] = useState(false);
  const q = useLoad(() => get<{ results: Rec[] }>(`${api}/rfqs/`, { ...f, limit: 300 }), [storeId, JSON.stringify(f), version]);
  const rows = q.data?.results ?? [];
  const fields: FieldSpec[] = [
    { key: "kind", label: "نوعِ استعلام", type: "select", options: refs?.enums.rfq_kinds ?? [], required: true },
    { key: "status", label: "وضعیت", type: "select", options: (refs?.enums.rfq_statuses ?? []).filter((o) => o.value !== "decided") },
    { key: "title", label: "عنوان", required: true, span: 2, placeholder: "قیمتِ گرانولِ PE100 — ۲۰ تن" },
    { key: "description", label: "مشخصاتِ خواسته‌شده", type: "textarea", span: 2, hint: "هر چه تأمین‌کننده برای قیمت‌دادن لازم دارد: درجه، استاندارد، بسته‌بندی، مقصد." },
    { key: "deal", label: "پرونده (اختیاری)", type: "select", options: deals.options },
    { key: "product", label: "کالا (اختیاری)", type: "select", options: products.options },
    { key: "qty", label: "مقدار", type: "number" },
    { key: "unit", label: "واحد" },
    { key: "incoterm", label: "شرطِ تحویلِ خواسته‌شده", type: "select", options: incotermOptions(refs), help: "field_incoterm", hint: "از همه یک شرط بخواهید تا پیشنهادها هم‌پایه باشند." },
    { key: "destination", label: "مقصد", ltr: true },
    { key: "needed_by", label: "نیاز تا", type: "date" },
    { key: "sent_on", label: "تاریخِ ارسال", type: "date" },
    { key: "due_on", label: "مهلتِ پاسخ", type: "date" },
  ];
  return (
    <div className="space-y-4">
      <PageHelp
        id="rfqs"
        what="استعلام یعنی از چند نفر برای یک چیز قیمت بخواهید و منصفانه مقایسه کنید. قیمتِ ارزان‌تر همیشه ارزان‌تر نیست: شرطِ تحویل، هزینه‌های جاافتاده و زمانِ تحویل را هم باید برابر کرد."
        steps={["استعلام را با مشخصاتِ دقیق و یک شرطِ تحویلِ ثابت بسازید.", "هر پیشنهادی که رسید با «هزینه‌های جاافتاده» ثبت کنید.", "«مقایسه» ریالِ برابرِ همه را می‌دهد؛ یکی را «برگزین» کنید."]}
        tip="هشدارهای جدولِ مقایسه (مثلاً «اینکوترمزِ متفاوت» یا «پیشنهادِ منقضی») را جدی بگیرید."
        lesson="l43-rfq-compare"
      />
      <Card>
        <div className="tr-filters">
          <Input placeholder="جست‌وجو" value={f.q} onChange={(e) => setF({ ...f, q: e.target.value })} />
          <Select value={f.kind} onChange={(e) => setF({ ...f, kind: e.target.value })} aria-label="نوع"><option value="">همهٔ نوع‌ها</option>{(refs?.enums.rfq_kinds ?? []).map((o) => (<option key={String(o.value)} value={String(o.value)}>{o.label}</option>))}</Select>
          <Select value={f.status} onChange={(e) => setF({ ...f, status: e.target.value })} aria-label="وضعیت"><option value="">همهٔ وضعیت‌ها</option>{(refs?.enums.rfq_statuses ?? []).map((o) => (<option key={String(o.value)} value={String(o.value)}>{o.label}</option>))}</Select>
          {canWrite && <div className="tr-fixed"><Button type="button" onClick={() => setCreate(true)} data-testid="new-rfq">+ استعلامِ تازه</Button></div>}
        </div>
      </Card>
      <ErrorNote problem={q.error} />
      {rows.length === 0 && !q.loading && <Card><EmptyState icon="inbox" title="استعلامی نیست" description="برای کالا، کرایه یا بیمه استعلام بسازید و پیشنهادها را مقایسه کنید." /></Card>}
      {rows.length > 0 && (
        <Card padded={false}>
          <div className="overflow-x-auto">
            <table className="u-table" data-testid="rfqs-table">
              <thead><tr><th>شماره</th><th>عنوان</th><th>نوع</th><th>پیشنهادها</th><th>مهلتِ پاسخ</th><th>وضعیت</th></tr></thead>
              <tbody>
                {rows.map((r) => (
                  <tr key={r.id} style={{ cursor: "pointer" }} onClick={() => nav(`/stores/${storeId}/trade/rfqs/${r.id}`)}>
                    <td><Link to={`/stores/${storeId}/trade/rfqs/${r.id}`} onClick={(e) => e.stopPropagation()} style={{ color: "var(--brand-strong)" }}>{r.number}</Link></td>
                    <td>{r.title}</td>
                    <td>{kindLabel(refs, r.kind)}</td>
                    <td className="u-num">{money(r.offer_count, 0)}</td>
                    <td><JDate v={r.due_on} rel /></td>
                    <td><StatusBadge value={r.status} label={refs?.enums.rfq_statuses?.find((o) => o.value === r.status)?.label} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}
      {create && <RecordModal title="استعلامِ تازه" wide fields={fields} seed={{ kind: "goods", status: "draft" }} save={(b) => post<Rec>(`${api}/rfqs/`, b)} onClose={() => setCreate(false)} onSaved={(r) => { setCreate(false); bump(); nav(`/stores/${storeId}/trade/rfqs/${r.id}`); }} />}
    </div>
  );
}

/** صفحهٔ یک استعلام: پیشنهادها و مقایسه. */
export function RfqPage() {
  const { rid = "" } = useParams<{ rid: string }>();
  const { storeId, canWrite, version, bump } = useTrade();
  const refs = useRefs();
  const nav = useNavigate();
  const api = `${tradePath(storeId)}/rfqs/${rid}`;
  const parties = useLookup("parties");
  const q = useLoad(() => get<Rec>(`${api}/`), [api, version]);
  const cmp = useLoad(() => get<Rec>(`${api}/compare/`), [api, version]);
  const [offer, setOffer] = useState<Rec | "new" | null>(null);
  const [problem, setProblem] = useState<Problem | null>(null);
  const r = q.data;
  if (!r) return q.error ? <ErrorNote problem={q.error} /> : <div className="flex justify-center py-10"><Spinner /></div>;
  const rows: Rec[] = cmp.data?.rows ?? [];
  // پس از هر تغییر: دادهٔ صفحه را دوباره می‌خواند و فهرست‌های کمکی را تازه می‌کند
  const done = () => { q.reload(); cmp.reload(); bump(); };
  const fields: FieldSpec[] = [
    { key: "party", label: "تأمین‌کننده (از طرف‌ها)", type: "select", options: parties.options, hint: "یا نامِ آزاد را پایین بنویسید." },
    { key: "party_name", label: "یا نامِ آزاد" },
    { key: "total_price", label: "قیمتِ کلِ پیشنهاد", type: "number", required: true },
    { key: "currency", label: "ارز", type: "select", options: currencyOptions(refs), required: true },
    { key: "extra_cost", label: "هزینه‌های جاافتاده (همان ارز)", type: "number", help: "rfq_extra_cost", hint: "کرایه، بیمه یا هر چیزی که در قیمتِ این پیشنهاد نیست." },
    { key: "rate_irr", label: "نرخِ ریالی (اختیاری)", type: "number", unit: "ریال", hint: "خالی = آخرین نرخِ ثبت‌شده؛ اگر نبود ردیف بی‌نرخ می‌ماند." },
    { key: "incoterm", label: "شرطِ تحویلِ پیشنهاد", type: "select", options: incotermOptions(refs) },
    { key: "lead_time_days", label: "زمانِ تحویل (روز)", type: "number", decimals: false },
    { key: "moq", label: "حداقلِ سفارش", type: "number" },
    { key: "payment_terms", label: "شرایطِ پرداخت", span: 2, ltr: true },
    { key: "received_on", label: "تاریخِ دریافت", type: "date" },
    { key: "valid_until", label: "اعتبارِ پیشنهاد تا", type: "date" },
    { key: "notes", label: "یادداشت", span: 2 },
  ];
  return (
    <div className="space-y-4" data-testid="rfq-page">
      <Link to={`/stores/${storeId}/trade/rfqs`} className="u-back">بازگشت به استعلام‌ها</Link>
      <Card>
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <h2 className="flex flex-wrap items-center gap-2 text-xl font-extrabold" style={{ color: "var(--text)" }}>
              <span dir="ltr">{r.number}</span> — {r.title} <StatusBadge value={r.status} label={refs?.enums.rfq_statuses?.find((o) => o.value === r.status)?.label} /> <HelpBtn k="rfq" />
            </h2>
            <Muted>{kindLabel(refs, r.kind)} {r.qty && <>— {money(r.qty, 3)} {r.unit}</>} {r.incoterm_code && <>— {r.incoterm_code}</>} {r.deal_number && <>— پروندهٔ {r.deal_number}</>}</Muted>
            {r.description && <div className="mt-1 text-sm" style={{ color: "var(--text-2)" }}>{r.description}</div>}
          </div>
          {canWrite && (
            <div className="flex flex-wrap gap-2">
              {["draft", "sent"].includes(r.status) && <Button size="sm" variant="secondary" type="button" onClick={async () => { await patch(`${api}/`, { status: r.status === "draft" ? "sent" : "comparing" }); done(); }}>{r.status === "draft" ? "فرستاده شد" : "شروعِ مقایسه"}</Button>}
              <ConfirmButton onConfirm={async () => { try { await del(`${api}/`); bump(); nav(`/stores/${storeId}/trade/rfqs`); } catch (e) { setProblem(problemOf(e)); } }}>حذفِ استعلام</ConfirmButton>
            </div>
          )}
        </div>
        <ErrorNote problem={problem} />
      </Card>
      <PageHelp id="rfq" what="پیشنهادهای رسیده برای این استعلام را با هم مقایسه می‌کند: قیمت + هزینه‌های جاافتاده را به ریالِ برابر می‌برد، رتبه می‌دهد و می‌گوید هر پیشنهاد چند درصد گران‌تر از ارزان‌ترین است." steps={["هر پیشنهاد را با «هزینه‌های جاافتاده» ثبت کنید.", "هشدارهای زرد (شرطِ تحویلِ متفاوت، پیشنهادِ منقضی) را بخوانید.", "یکی را «برگزین» کنید؛ در تاریخچهٔ پرونده ثبت می‌شود."]} lesson="l43-rfq-compare" />
      <Section title="مقایسهٔ پیشنهادها" help="rfq_offer" actions={canWrite && r.status !== "cancelled" && <Button size="sm" type="button" onClick={() => setOffer("new")} data-testid="new-offer">+ پیشنهادِ تازه</Button>}>
        {rows.length === 0 && <Muted>هنوز پیشنهادی ثبت نشده.</Muted>}
        {(cmp.data?.warnings ?? []).map((w: string, i: number) => (<div className="tr-note mb-2" data-tone="warn" key={i}>⚠ {w}</div>))}
        {rows.length > 0 && (
          <div className="overflow-x-auto">
            <table className="u-table" data-testid="compare-table">
              <thead>
                <tr><th>رتبه</th><th>پیشنهاددهنده</th><th>قیمت + جاافتاده (ارز)</th><th>ریالِ برابر</th><th>٪ گران‌تر</th><th>تحویل</th><th>شرایط</th><th /></tr>
              </thead>
              <tbody>
                {rows.map((o) => (
                  <tr key={o.offer_id} style={o.is_selected ? { background: "var(--ok-soft)" } : undefined}>
                    <td><b className="u-num">{o.rank ? money(o.rank, 0) : "—"}</b></td>
                    <td>
                      <b>{o.name}</b>
                      {o.offer_id === cmp.data?.cheapest_offer_id && <> <Badge tone="ok">ارزان‌ترین</Badge></>}
                      {o.offer_id === cmp.data?.fastest_offer_id && <> <Badge tone="info">سریع‌ترین</Badge></>}
                      {o.is_selected && <> <Badge tone="brand">برگزیده</Badge></>}
                      {(o.warnings ?? []).map((w: string, i: number) => (<div key={i} className="text-xs" style={{ color: "var(--warn)" }}>⚠ {w}</div>))}
                    </td>
                    <td><Money v={o.total_comparable} cur={o.currency} /></td>
                    <td>{o.total_irr ? <Money v={o.total_irr} max={0} strong /> : <Badge tone="warn">بی‌نرخ</Badge>}</td>
                    <td className="u-num">{o.vs_cheapest_pct == null ? "—" : pct(o.vs_cheapest_pct)}</td>
                    <td className="u-num">{o.lead_time_days ? `${money(o.lead_time_days, 0)} روز` : "—"}</td>
                    <td><Muted>{[o.incoterm, o.payment_terms].filter(Boolean).join(" — ")}</Muted>{o.valid_until && <div><Muted>تا <JDate v={o.valid_until} rel /></Muted></div>}</td>
                    <td>
                      {canWrite && (
                        <span className="flex flex-wrap justify-end gap-1.5">
                          {!o.is_selected && <Button size="sm" type="button" onClick={async () => { try { await post(`${api}/offers/${o.offer_id}/select/`); done(); } catch (e) { setProblem(problemOf(e)); } }} data-testid="select-offer">برگزین</Button>}
                          <Button size="sm" variant="ghost" type="button" onClick={() => setOffer((r.offers ?? []).find((x: Rec) => x.id === o.offer_id) ?? null)}>ویرایش</Button>
                          <ConfirmButton onConfirm={async () => { await del(`${api}/offers/${o.offer_id}/`); done(); }}>حذف</ConfirmButton>
                        </span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        <Muted>ردیف‌های بی‌نرخ آخر می‌آیند؛ نرخِ ارز را در «ارز و تعهد» ثبت کنید یا در پیشنهاد بنویسید. رتبه بر پایهٔ ریالِ برابر است نه قیمتِ ظاهری.</Muted>
      </Section>
      {offer && (
        <RecordModal
          title={offer === "new" ? "پیشنهادِ تازه" : "ویرایشِ پیشنهاد"}
          wide
          fields={fields}
          row={offer === "new" ? null : offer}
          seed={offer === "new" ? { incoterm: r.incoterm ?? "" } : undefined}
          save={(b) => {
            if (!b.party && !b.party_name) return Promise.reject({ response: { status: 400, data: { detail: "تأمین‌کننده را انتخاب کنید یا نامش را بنویسید." } }, isAxiosError: true });
            return offer === "new" ? post<Rec>(`${api}/offers/`, b) : patch<Rec>(`${api}/offers/${(offer as Rec).id}/`, b);
          }}
          onClose={() => setOffer(null)}
          onSaved={() => { setOffer(null); done(); }}
        />
      )}
    </div>
  );
}
