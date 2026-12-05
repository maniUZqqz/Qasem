/**
 * صفحهٔ یک پرونده: سرصفحهٔ خلاصه (شماره، جهت، طرف، شرایط، ارزش، پیشرفت)، کنش‌های پرونده (ویرایش، هم‌خوان‌سازیِ
 * برنامه، توقف/لغو/بازگشایی، حذف) و زبانه‌ها: مسیر، کالاها، اسناد، انطباق، محموله‌ها، پرداخت و L/C، اظهارنامه،
 * هزینه‌ها، محاسبه و تاریخچه — همه از یک خواندنِ `deals/<id>/full/`.
 * نمادهای اصلی: default DealPage().
 * وابسته به: features/trade/{DealJourney,DealTabs,DealWizard,CalcLanded,CalcExport,CalcSmall,CalcPage,api,context,ui}.
 * استفاده می‌شود در: features/trade/routes.tsx. API: deals/<id>/full/، PATCH/DELETE deals/<id>/، status/، refresh-plan/.
 */

import { useMemo, useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";

import { Alert, Badge, Button, Card, Input, Spinner } from "../../components/ui";
import { del, get, patch, post, problemOf, tradePath, useLoad, type Problem, type Rec } from "./api";
import CalcExport from "./CalcExport";
import CalcLanded from "./CalcLanded";
import { EstimatesList } from "./CalcPage";
import { ContainerCalc, IncotermCalc } from "./CalcSmall";
import { useLookup, useRefs, useTrade } from "./context";
import DealJourney from "./DealJourney";
import { ComplianceTab, CostsTab, CustomsTab, DocsTab, EventsTab, LinesTab, PayTab, ShipTab } from "./DealTabs";
import { dealEditFields } from "./DealWizard";
import { RecordModal } from "./forms";
import { money } from "./format";
import { ConfirmButton, ErrorNote, JDate, KV, Money, Muted, PageHelp, Progress, StatusBadge, Tabs } from "./ui";

/** تب «محاسبه» در پرونده: ماشین‌حسابِ همین پرونده با مقدارهای پیش‌پر شده از سطرها. */
function CalcTab({ full }: { full: Rec }) {
  const refs = useRefs();
  const deal: Rec = full.deal;
  const [sub, setSub] = useState("main");
  const code = refs?.currencies.find((c) => c.id === deal.currency)?.code;
  const inc = refs?.incoterms.find((i) => i.id === deal.incoterm)?.code;
  const lines = useMemo(
    () => (full.lines as Rec[]).map((l) => ({ name: l.description_en || l.description_fa, qty: String(l.qty ?? ""), unit: l.unit ?? "", unit_price: String(l.unit_price ?? ""), weight_kg: Number(l.net_weight_kg) > 0 ? String(l.net_weight_kg) : String(l.gross_weight_kg ?? ""), hs_code: l.hs_code ?? "", customs_duty_pct: "", commercial_profit_pct: "" })),
    [full.lines],
  );
  const qty = (full.lines as Rec[]).reduce((n, l) => n + Number(l.qty || 0), 0);
  return (
    <div className="space-y-4">
      <Tabs
        value={sub}
        onChange={setSub}
        tabs={[
          { key: "main", label: deal.direction === "import" ? "بهای تمام‌شدهٔ این پرونده" : "قیمتِ صادراتیِ این پرونده" },
          { key: "incoterm", label: "تبدیلِ اینکوترمز" },
          { key: "container", label: "کانتینر" },
          { key: "saved", label: "برآوردهای ذخیره‌شده" },
        ]}
      />
      {sub === "main" && deal.direction === "import" && <CalcLanded dealId={deal.id} initial={{ currency: code, incoterm: inc, fx_rate_pay: deal.exchange_rate ? String(deal.exchange_rate) : "", lines: lines.length ? lines : undefined }} />}
      {sub === "main" && deal.direction === "export" && <CalcExport dealId={deal.id} initial={{ currency: code, incoterm: inc, qty: qty ? String(qty) : "1", fx_rate: deal.exchange_rate ? String(deal.exchange_rate) : "" }} />}
      {sub === "incoterm" && <IncotermCalc />}
      {sub === "container" && <ContainerCalc />}
      {sub === "saved" && <EstimatesList dealId={deal.id} />}
    </div>
  );
}

/** صفحهٔ پرونده. */
export default function DealPage() {
  const { dealId = "" } = useParams<{ dealId: string }>();
  const { storeId, canWrite, version, bump } = useTrade();
  const refs = useRefs();
  const nav = useNavigate();
  const [sp, setSp] = useSearchParams();
  const api = tradePath(storeId);
  const q = useLoad(() => get<Rec>(`${api}/deals/${dealId}/full/`), [storeId, dealId, version]);
  const parties = useLookup("parties");
  const banks = useLookup("parties", { kind: "bank" });
  const [edit, setEdit] = useState(false);
  const [ask, setAsk] = useState<"on_hold" | "cancelled" | null>(null);
  const [reason, setReason] = useState("");
  const [problem, setProblem] = useState<Problem | null>(null);
  const tab = sp.get("tab") || "journey";

  const full = q.data;
  if (q.loading && !full) return <div className="flex justify-center py-12"><Spinner size={28} /></div>;
  if (q.error && !full) {
    return (
      <div className="space-y-3">
        <ErrorNote problem={q.error.status === 404 ? { message: "این پرونده پیدا نشد (شاید حذف شده)." } : q.error} />
        <Link to={`/stores/${storeId}/trade/deals`} className="u-btn u-btn-secondary u-btn-sm">بازگشت به پرونده‌ها</Link>
      </div>
    );
  }
  if (!full) return null;

  const deal: Rec = full.deal;
  // خواندنِ دوبارهٔ دادهٔ این بخش و اطلاع به والد
  // فقط همین پرونده دوباره خوانده می‌شود؛ bump (بازخوانیِ فهرست‌های کمکیِ طرف/کالا) فقط برای ساخت/حذفِ ردیف‌های فهرست‌ساز است
  const refresh = () => q.reload();
  const cur = refs?.currencies.find((c) => c.id === deal.currency)?.code ?? "";
  const doneN = deal.progress?.done ?? 0;
  const totalN = deal.progress?.total ?? 0;
  const tabs = [
    { key: "journey", label: "مسیر" },
    { key: "lines", label: "کالاها", count: full.lines.length },
    { key: "docs", label: "اسناد", count: full.documents.length },
    { key: "compliance", label: "انطباق", count: full.compliance.length },
    { key: "ship", label: "محموله‌ها", count: full.shipments.length },
    { key: "pay", label: "پرداخت و L/C", count: full.payments.length },
    { key: "customs", label: "اظهارنامه" },
    { key: "costs", label: "هزینه‌ها" },
    { key: "calc", label: "محاسبه" },
    { key: "events", label: "تاریخچه" },
  ];

  // تغییرِ وضعیتِ پرونده (متوقف/لغو/باز) با دلیل
  const setStatus = async (status: string) => {
    setProblem(null);
    try {
      await post(`${api}/deals/${deal.id}/status/`, { status, reason: reason.trim() });
      setAsk(null);
      setReason("");
      refresh();
    } catch (e) {
      setProblem(problemOf(e));
    }
  };

  return (
    <div className="space-y-4" data-testid="deal-page" data-deal={deal.id}>
      <Card>
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="min-w-0">
            <Link to={`/stores/${storeId}/trade/deals`} className="u-back"><span>بازگشت به پرونده‌ها</span></Link>
            <h2 className="mt-1 flex flex-wrap items-center gap-2 text-xl font-extrabold" style={{ color: "var(--text)" }}>
              <span dir="ltr">{deal.number}</span> — {deal.title}
              <Badge tone={deal.direction === "export" ? "ok" : "brand"}>{deal.direction === "export" ? "صادرات" : "واردات"}</Badge>
              <StatusBadge value={deal.status} label={refs?.enums.deal_statuses?.find((o) => o.value === deal.status)?.label} />
              {deal.title.includes("نمونهٔ آموزشی") && <Badge tone="info">نمونهٔ آموزشی</Badge>}
            </h2>
          </div>
          {canWrite && (
            <div className="flex flex-wrap items-center gap-2">
              <Button size="sm" variant="secondary" type="button" onClick={() => setEdit(true)} data-testid="edit-deal">ویرایشِ مشخصات</Button>
              <Button size="sm" variant="ghost" type="button" title="کارها و سندهای لازم را با شرایطِ فعلیِ پرونده (روشِ پرداخت، اینکوترمز، حمل) هم‌خوان می‌کند؛ کارِ انجام‌شده و سندِ دارای فایل هرگز پاک نمی‌شود." onClick={async () => { try { await post(`${api}/deals/${deal.id}/refresh-plan/`); refresh(); } catch (e) { setProblem(problemOf(e)); } }}>هم‌خوان‌سازیِ برنامه</Button>
              {deal.status === "open" ? (
                <>
                  <Button size="sm" variant="ghost" type="button" onClick={() => setAsk(ask === "on_hold" ? null : "on_hold")}>متوقف کردن</Button>
                  <Button size="sm" variant="ghost" type="button" onClick={() => setAsk(ask === "cancelled" ? null : "cancelled")}>لغو</Button>
                </>
              ) : deal.status !== "done" ? (
                <Button size="sm" variant="secondary" type="button" onClick={() => setStatus("open")}>بازکردنِ دوباره</Button>
              ) : null}
              <ConfirmButton question="پرونده با همهٔ اطلاعاتش حذف شود؟" onConfirm={async () => { try { await del(`${api}/deals/${deal.id}/`); bump(); nav(`/stores/${storeId}/trade/deals`); } catch (e) { setProblem(problemOf(e)); } }}>حذف</ConfirmButton>
            </div>
          )}
        </div>
        {ask && (
          <div className="mt-3 flex flex-wrap items-center gap-2">
            <Input placeholder={ask === "on_hold" ? "چرا متوقف می‌شود؟ (الزامی)" : "علتِ لغو (الزامی)"} value={reason} onChange={(e) => setReason(e.target.value)} style={{ maxWidth: 360 }} />
            <Button size="sm" type="button" disabled={!reason.trim()} onClick={() => setStatus(ask)}>ثبت</Button>
          </div>
        )}
        <div className="mt-3"><ErrorNote problem={problem} /></div>
        <div className="mt-4">
          <KV
            rows={[
              ["طرفِ معامله", deal.party_name],
              ["شرطِ تحویل", deal.incoterm_code ? `${deal.incoterm_code} ${deal.named_place ?? ""}` : ""],
              ["روشِ پرداخت", refs?.enums.payment_methods?.find((o) => o.value === deal.payment_method)?.label],
              ["نوعِ حمل", refs?.enums.modes?.find((o) => o.value === deal.transport_mode)?.label],
              ["ارزشِ کالا", deal.goods_total && <Money key="g" v={deal.goods_total} cur={cur} strong />],
              ["تاریخِ گشایش", <JDate key="o" v={deal.opened_on} />],
              ["پایانِ مورد انتظار", deal.expected_close_on && <JDate key="e" v={deal.expected_close_on} rel />],
              ["پیشرفت", <span key="p" className="flex items-center gap-2"><span style={{ width: 90 }}><Progress pct={deal.progress?.pct ?? 0} /></span><span className="u-num text-xs">{money(doneN, 0)} از {money(totalN, 0)}</span></span>],
            ]}
          />
        </div>
        {(deal.warnings ?? []).map((w: string, i: number) => (<div className="tr-note mt-3" data-tone="warn" key={i}>⚠ {w}</div>))}
      </Card>

      <PageHelp
        id="deal"
        what="همهٔ اطلاعاتِ یک معامله در یک جا. زبانهٔ «مسیر» می‌گوید الان کجایید، چه کارهایی مانده و چرا مهم‌اند؛ بقیهٔ زبانه‌ها کالا، سند، انطباق، محموله، پول، گمرک و هزینه‌ها را نگه می‌دارند."
        steps={["در «مسیر» کارهای مرحله را تیک بزنید و سندها را «دریافت شد» کنید.", "وقتی همهٔ الزامی‌ها انجام شد «تکمیلِ مرحله» را بزنید تا مرحلهٔ بعد باز شود.", "پیش‌فاکتور و فاکتور را از زبانهٔ «اسناد» به‌صورتِ PDF بسازید."]}
        tip="اگر چیزی را بیرون از برنامه انجام داده‌اید، می‌توانید با «تکمیل با عبور از موانع» ادامه دهید؛ در تاریخچه می‌ماند."
        lesson={deal.direction === "export" ? "l03-export-overview" : "l02-import-overview"}
      />
      <Tabs tabs={tabs} value={tab} onChange={(k) => setSp({ tab: k }, { replace: true })} />
      {tab === "journey" && <DealJourney full={full} reload={refresh} />}
      {tab === "lines" && <LinesTab full={full} reload={refresh} />}
      {tab === "docs" && <DocsTab full={full} reload={refresh} />}
      {tab === "compliance" && <ComplianceTab full={full} reload={refresh} />}
      {tab === "ship" && <ShipTab full={full} reload={refresh} />}
      {tab === "pay" && <PayTab full={full} reload={refresh} />}
      {tab === "customs" && <CustomsTab full={full} />}
      {tab === "costs" && <CostsTab full={full} />}
      {tab === "calc" && <CalcTab full={full} />}
      {tab === "events" && <EventsTab full={full} />}
      {full.deal.notes && tab === "journey" && <Alert tone="neutral" title="یادداشتِ پرونده">{full.deal.notes}</Alert>}

      {edit && (
        <RecordModal
          title="ویرایشِ مشخصاتِ پرونده"
          wide
          fields={dealEditFields(refs, parties.options, banks.options)}
          row={deal}
          save={(b) => patch<Rec>(`${api}/deals/${deal.id}/`, b)}
          onClose={() => setEdit(false)}
          onSaved={() => { setEdit(false); refresh(); }}
          extra={<Muted>با عوض‌شدنِ روشِ پرداخت، اینکوترمز یا حمل، کارها و سندهای لازمِ پرونده خودکار هم‌خوان می‌شود.</Muted>}
        />
      )}
    </div>
  );
}
