/**
 * اجزای مشترکِ پول: جدولِ پرداخت‌ها (ساخت، ویرایش، «انجام شد»، عقب‌افتاده)، ویرایشگرِ اعتبارِ اسنادی (L/C) با
 * بررسیِ مهلت‌ها و چک‌لیستِ اسناد، و پنلِ تعهدِ ارزیِ صادرات با تسویه.
 * نمادهای اصلی: PaymentFields()، PaymentsPanel()، LcEditor()، CommitmentsPanel()، commitmentFields().
 * وابسته به: features/trade/{api,context,forms,ui,format,dates}.
 * استفاده می‌شود در: PaymentsPage.tsx، CurrencyPage.tsx، DealTabs.tsx (تبِ «پرداخت و L/C»).
 * API: payments/، payments/<id>/mark-paid/، deals/<id>/lc/ (+documents/)، commitments/ (+settle/).
 */

import { useState } from "react";

import { Badge, Button, Select } from "../../components/ui";
import { del, get, patch, post, problemOf, tradePath, useLoad, type Problem, type Rec } from "./api";
import { currencyOptions, useLookup, useRefs, useTrade, type Option, type Refs } from "./context";
import { RecordModal, type FieldSpec } from "./forms";
import { isoToday } from "./dates";
import { money } from "./format";
import { ConfirmButton, ErrorNote, HelpBtn, JDate, Money, Muted, Section, StatusBadge } from "./ui";


/** مشخصاتِ فرمِ پرداخت/دریافت. `deals` ⇒ منوی انتخابِ پرونده. */
export function PaymentFields(refs: Refs | null, deals?: Option[], parties?: Option[]): FieldSpec[] {
  return [
    ...(deals ? ([{ key: "deal", label: "پرونده", type: "select", options: deals, span: 2, hint: "اگر به پرونده‌ای وصل نیست خالی بگذارید." }] as FieldSpec[]) : []),
    { key: "direction", label: "جهت", type: "select", options: [{ value: "out", label: "پرداخت (از ما)" }, { value: "in", label: "دریافت (به ما)" }] },
    { key: "kind", label: "نوع", type: "select", options: refs?.enums.payment_kinds ?? [] },
    { key: "method", label: "روش", type: "select", options: refs?.enums.payment_methods_pay ?? [] },
    { key: "amount", label: "مبلغ", type: "number", required: true },
    { key: "currency", label: "ارز", type: "select", options: currencyOptions(refs), required: true },
    { key: "due_on", label: "سررسید", type: "date" },
    { key: "rate_irr", label: "نرخِ ریالی (اختیاری)", type: "number", unit: "ریال" },
    ...(parties ? ([{ key: "party", label: "طرف", type: "select", options: parties }] as FieldSpec[]) : []),
    { key: "reference", label: "شمارهٔ پیگیری / سوئیفت", ltr: true },
    { key: "note", label: "یادداشت", span: 2 },
  ];
}

/** پنجرهٔ «انجام شد» برای یک پرداخت (تاریخ، نرخ، شمارهٔ پیگیری). */
function PaidModal({ p, onClose, onDone }: { p: Rec; onClose: () => void; onDone: () => void }) {
  const { storeId } = useTrade();
  return (
    <RecordModal
      title={`ثبتِ انجامِ ${money(p.amount)} ${p.currency_code ?? ""}`}
      fields={[
        { key: "paid_on", label: "تاریخِ انجام", type: "date", required: true },
        { key: "rate_irr", label: "نرخِ ریالیِ آن روز", type: "number", unit: "ریال", hint: "برای محاسبهٔ ریالیِ هزینهٔ واقعی؛ خالی = آخرین نرخِ ثبت‌شده." },
        { key: "reference", label: "شمارهٔ پیگیری / سوئیفت", ltr: true },
      ]}
      seed={{ paid_on: isoToday(), reference: p.reference ?? "" }}
      save={(body) => post<Rec>(`${tradePath(storeId)}/payments/${p.id}/mark-paid/`, body)}
      onClose={onClose}
      onSaved={onDone}
    />
  );
}

/**
 * پنلِ پرداخت‌ها: فهرست (با فیلترِ پرونده/وضعیت/عقب‌افتاده)، ساخت و ویرایش، «انجام شد» و حذف. `dealId` فقط
 * پرداخت‌های همان پرونده را نشان می‌دهد و انتخابِ پرونده را از فرم برمی‌دارد.
 */
export function PaymentsPanel({ dealId }: { dealId?: number }) {
  const { storeId, canWrite, version, bump } = useTrade();
  const refs = useRefs();
  const api = tradePath(storeId);
  const deals = useLookup("deals");
  const parties = useLookup("parties");
  const [status, setStatus] = useState("");
  const [direction, setDirection] = useState("");
  const [late, setLate] = useState(false);
  const [dealF, setDealF] = useState("");
  const q = useLoad(() => get<{ results: Rec[] }>(`${api}/payments/`, { deal: dealId ?? dealF, status, direction, late: late ? 1 : "", limit: 300 }), [storeId, dealId, dealF, status, direction, late, version]);
  const [edit, setEdit] = useState<Rec | "new" | null>(null);
  const [paid, setPaid] = useState<Rec | null>(null);
  const [err, setErr] = useState<Problem | null>(null);
  const rows = q.data?.results ?? [];
  // پس از هر تغییر: دادهٔ صفحه را دوباره می‌خواند و فهرست‌های کمکی را تازه می‌کند
  const done = () => { setEdit(null); setPaid(null); q.reload(); bump(); };
  return (
    <Section
      title="پرداخت‌ها و دریافت‌ها"
      help="payment_methods"
      actions={canWrite && <Button size="sm" type="button" onClick={() => setEdit("new")} data-testid="new-payment">+ پرداخت/دریافت</Button>}
    >
      <div className="tr-filters mb-3">
        {!dealId && (
          <Select value={dealF} onChange={(e) => setDealF(e.target.value)} aria-label="پرونده">
            <option value="">همهٔ پرونده‌ها</option>
            {deals.options.map((o) => (<option key={String(o.value)} value={String(o.value)}>{o.label}</option>))}
          </Select>
        )}
        <Select value={direction} onChange={(e) => setDirection(e.target.value)} aria-label="جهت">
          <option value="">پرداخت و دریافت</option><option value="out">فقط پرداخت</option><option value="in">فقط دریافت</option>
        </Select>
        <Select value={status} onChange={(e) => setStatus(e.target.value)} aria-label="وضعیت">
          <option value="">همهٔ وضعیت‌ها</option><option value="planned">برنامه‌ریزی‌شده</option><option value="paid">انجام‌شده</option><option value="cancelled">لغو</option>
        </Select>
        <label className="tr-fixed flex items-center gap-2 text-sm" style={{ color: "var(--text-2)" }}>
          <input type="checkbox" checked={late} onChange={(e) => setLate(e.target.checked)} /> فقط عقب‌افتاده
        </label>
      </div>
      <ErrorNote problem={q.error ?? err} />
      {rows.length === 0 && !q.loading && <Muted>پرداختی ثبت نشده است.</Muted>}
      {rows.length > 0 && (
        <div className="overflow-x-auto">
          <table className="u-table" data-testid="payments-table">
            <thead>
              <tr><th>سررسید</th><th>پرونده</th><th>نوع</th><th>جهت</th><th>مبلغ</th><th>وضعیت</th><th /></tr>
            </thead>
            <tbody>
              {rows.map((p) => (
                <tr key={p.id}>
                  <td><JDate v={p.due_on} rel={p.status !== "paid"} /></td>
                  <td>{p.deal ? deals.rows.find((d) => d.id === p.deal)?.number ?? `#${p.deal}` : "—"}</td>
                  <td>{refs?.enums.payment_kinds?.find((o) => o.value === p.kind)?.label ?? p.kind}</td>
                  <td><Badge tone={p.direction === "in" ? "ok" : "neutral"}>{p.direction === "in" ? "دریافت" : "پرداخت"}</Badge></td>
                  <td><Money v={p.amount} cur={refs?.currencies.find((c) => c.id === p.currency)?.code ?? ""} strong /></td>
                  <td>
                    <StatusBadge value={p.late ? "overdue" : p.status} label={p.late ? "عقب‌افتاده" : p.status === "paid" ? "انجام شد" : p.status === "cancelled" ? "لغو" : "برنامه‌ریزی‌شده"} />
                    {p.paid_on && <Muted> <JDate v={p.paid_on} /></Muted>}
                  </td>
                  <td>
                    {canWrite && (
                      <span className="flex flex-wrap justify-end gap-1.5">
                        {p.status === "planned" && <Button size="sm" variant="secondary" type="button" onClick={() => setPaid(p)} data-testid="mark-paid">انجام شد</Button>}
                        <Button size="sm" variant="ghost" type="button" onClick={() => setEdit(p)}>ویرایش</Button>
                        <ConfirmButton onConfirm={async () => { try { await del(`${api}/payments/${p.id}/`); done(); } catch (e) { setErr(problemOf(e)); } }}>حذف</ConfirmButton>
                      </span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {edit && (
        <RecordModal
          title={edit === "new" ? "پرداخت/دریافتِ تازه" : "ویرایشِ پرداخت"}
          fields={PaymentFields(refs, dealId ? undefined : deals.options, parties.options)}
          row={edit === "new" ? null : edit}
          seed={edit === "new" ? { direction: "out", kind: "advance", method: "transfer", ...(dealId ? { deal: dealId } : {}) } : undefined}
          save={(body) => {
            const b = { ...body, ...(dealId && edit === "new" ? { deal: dealId } : {}) };
            return edit === "new" ? post<Rec>(`${api}/payments/`, b) : patch<Rec>(`${api}/payments/${(edit as Rec).id}/`, b);
          }}
          onClose={() => setEdit(null)}
          onSaved={done}
        />
      )}
      {paid && <PaidModal p={{ ...paid, currency_code: refs?.currencies.find((c) => c.id === paid.currency)?.code }} onClose={() => setPaid(null)} onDone={done} />}
    </Section>
  );
}

/** فیلدهای فرمِ اعتبارِ اسنادی. */
function lcFields(refs: Refs | null, banks: Option[]): FieldSpec[] {
  return [
    { key: "lc_number", label: "شمارهٔ اعتبار", ltr: true },
    { key: "lc_type", label: "نوع", type: "select", options: refs?.enums.lc_types ?? [] },
    { key: "status", label: "وضعیت", type: "select", options: refs?.enums.lc_statuses ?? [] },
    { key: "amount", label: "مبلغ", type: "number" },
    { key: "currency", label: "ارز", type: "select", options: currencyOptions(refs) },
    { key: "tolerance_pct", label: "رواداریِ مبلغ/تعداد ٪", type: "number", hint: "مثلاً ۵٪ یعنی تا ۵٪ بیش‌وکم پذیرفته می‌شود." },
    { key: "issuing_bank", label: "بانکِ گشایشگر", type: "select", options: banks },
    { key: "advising_bank", label: "بانکِ ابلاغ‌کننده", type: "select", options: banks },
    { key: "confirming_bank", label: "بانکِ تأییدکننده", type: "select", options: banks },
    { key: "issue_date", label: "تاریخِ گشایش", type: "date" },
    { key: "expiry_date", label: "تاریخِ انقضا", type: "date", help: "lc_presentation" },
    { key: "expiry_place", label: "محلِ انقضا", ltr: true, hint: "معمولاً شهرِ بانکِ ابلاغ‌کننده؛ اگر محلِ انقضا خارج از کشورِ شماست اسناد باید زودتر برسد." },
    { key: "latest_shipment_date", label: "آخرین مهلتِ بارگیری", type: "date" },
    { key: "presentation_days", label: "مهلتِ ارائهٔ اسناد پس از بارگیری (روز)", type: "number", decimals: false, hint: "پیش‌فرضِ UCP 600: ۲۱ روز." },
    { key: "usance_days", label: "روزهای مدت‌دار (usance)", type: "number", decimals: false },
    { key: "port_loading", label: "بندر/مرزِ بارگیری", ltr: true },
    { key: "port_discharge", label: "بندر/مرزِ تخلیه", ltr: true },
    { key: "partial_shipments", label: "بارگیریِ جزئی", type: "check", placeholder: "مجاز است" },
    { key: "transhipment", label: "انتقال بینِ کشتی‌ها", type: "check", placeholder: "مجاز است" },
    { key: "goods_description", label: "شرحِ کالا در اعتبار (دقیقاً مثلِ فاکتور)", type: "textarea", span: 2, ltr: true },
    { key: "additional_conditions", label: "شرط‌های اضافی (۴۶A/۴۷A)", type: "textarea", span: 2, ltr: true },
  ];
}

/**
 * ویرایشگرِ اعتبارِ اسنادیِ یک پرونده. اگر اعتبار نبود دکمهٔ «ساختِ اعتبار» (مبلغ/ارز از پرونده پر می‌شود و ۶ سندِ
 * پیش‌فرض ساخته می‌شود)؛ اگر بود: مشخصات، بررسیِ مهلت‌ها (`check`) و چک‌لیستِ اسناد.
 */
export function LcEditor({ dealId, onChanged }: { dealId: number; onChanged?: () => void }) {
  const { storeId, canWrite, bump } = useTrade();
  const refs = useRefs();
  const banks = useLookup("parties", { kind: "bank" });
  const api = `${tradePath(storeId)}/deals/${dealId}/lc/`;
  const q = useLoad(async () => {
    try {
      return await get<Rec>(api);
    } catch (e) {
      const p = problemOf(e);
      if (p.code === "no_lc" || p.status === 404) return null;
      throw e;
    }
  }, [api]);
  const [edit, setEdit] = useState(false);
  const [err, setErr] = useState<Problem | null>(null);
  const [newDoc, setNewDoc] = useState("");
  const lc = q.data?.lc as Rec | undefined;
  const check = q.data?.check as Rec | undefined;
  // خواندنِ دوبارهٔ دادهٔ این بخش و اطلاع به والد
  const refresh = () => { q.reload(); onChanged?.(); bump(); };
  const docStatus = [{ value: "pending", label: "در انتظار" }, { value: "prepared", label: "آماده شد" }, { value: "presented", label: "ارائه شد" }, { value: "accepted", label: "پذیرفته شد" }, { value: "discrepant", label: "مغایرت دارد" }];

  if (q.loading && q.data === null && !q.error) return <Muted>در حالِ خواندن…</Muted>;
  if (q.error) return <ErrorNote problem={q.error} />;
  if (!lc) {
    return (
      <div className="space-y-2">
        <Muted>برای این پرونده اعتبارِ اسنادی ثبت نشده است. اگر روشِ پرداخت L/C است، آن را بسازید تا چک‌لیستِ اسناد و مهلت‌ها پیگیری شود.</Muted>
        {canWrite && (
          <Button type="button" size="sm" data-testid="create-lc" onClick={async () => { try { await post(api, {}); refresh(); } catch (e) { setErr(problemOf(e)); } }}>
            ساختِ اعتبارِ اسنادی
          </Button>
        )}
        <ErrorNote problem={err} />
      </div>
    );
  }
  return (
    <div className="space-y-4" data-testid="lc-editor">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="text-sm" style={{ color: "var(--text-2)" }}>
          اعتبار {lc.lc_number || "(شماره ندارد)"} — <Money v={lc.amount} cur={lc.currency_code} /> — <StatusBadge value={lc.status} label={refs?.enums.lc_statuses?.find((o) => o.value === lc.status)?.label} /> <HelpBtn k="lc_presentation" />
        </div>
        {canWrite && (
          <span className="flex gap-2">
            <Button size="sm" variant="secondary" type="button" onClick={() => setEdit(true)}>ویرایشِ اعتبار</Button>
            <ConfirmButton question="اعتبار حذف شود؟" onConfirm={async () => { await del(api); refresh(); }}>حذف</ConfirmButton>
          </span>
        )}
      </div>
      {check && (
        <div className="tr-note" data-tone={check.ok ? "ok" : "warn"} data-testid="lc-check">
          <b>{check.ok ? "بررسیِ مهلت‌ها: مشکلی دیده نشد" : "بررسیِ مهلت‌ها: مشکل دارد"}</b>
          {(check.issues ?? []).map((x: string, i: number) => (<div key={i}>• {x}</div>))}
          {check.dates && (
            <div className="mt-1 text-xs">
              آخرین روزِ ارائهٔ اسناد: <JDate v={check.dates.latest_presentation} rel /> — تاریخِ الزام‌آور: <JDate v={check.dates.binding} rel />
              {(check.dates.warnings ?? []).map((w: string, i: number) => (<div key={i}>⚠ {w}</div>))}
            </div>
          )}
        </div>
      )}
      <div>
        <h4 className="mb-1 text-sm font-extrabold" style={{ color: "var(--text)" }}>اسنادِ خواسته‌شده در اعتبار</h4>
        {(lc.documents ?? []).map((d: Rec) => (
          <div className="tr-row" key={d.id}>
            <div className="grow">
              <div className="title">{refs?.docTypes.find((t) => t.code === d.kind)?.fa ?? d.kind} <Muted>— {money(d.originals, 0)} اصل و {money(d.copies, 0)} کپی</Muted></div>
              {d.wording && <Muted dir="ltr">{d.wording}</Muted>}
              {d.discrepancy && <div className="text-xs" style={{ color: "var(--bad)" }}>مغایرت: {d.discrepancy}</div>}
            </div>
            {canWrite ? (
              <Select value={d.status} style={{ width: 150 }} aria-label="وضعیتِ سندِ اعتبار" onChange={async (e) => { try { await patch(`${api}documents/${d.id}/`, { status: e.target.value }); refresh(); } catch (x) { setErr(problemOf(x)); } }}>
                {docStatus.map((o) => (<option key={o.value} value={o.value}>{o.label}</option>))}
              </Select>
            ) : (<StatusBadge value={d.status} label={docStatus.find((o) => o.value === d.status)?.label} />)}
            {canWrite && <ConfirmButton onConfirm={async () => { await del(`${api}documents/${d.id}/`); refresh(); }}>حذف</ConfirmButton>}
          </div>
        ))}
        {canWrite && (
          <div className="mt-2 flex gap-2">
            <Select value={newDoc} onChange={(e) => setNewDoc(e.target.value)} style={{ maxWidth: 280 }} aria-label="نوعِ سندِ تازه">
              <option value="">سندِ دیگری به فهرست اضافه کنید…</option>
              {(refs?.docTypes ?? []).map((t) => (<option key={t.code} value={t.code}>{t.fa}</option>))}
            </Select>
            <Button size="sm" type="button" variant="secondary" disabled={!newDoc} onClick={async () => { try { await post(`${api}documents/`, { kind: newDoc, originals: 1, copies: 0 }); setNewDoc(""); refresh(); } catch (e) { setErr(problemOf(e)); } }}>افزودن</Button>
          </div>
        )}
      </div>
      <ErrorNote problem={err} />
      {edit && (
        <RecordModal
          title="ویرایشِ اعتبارِ اسنادی"
          wide
          fields={lcFields(refs, banks.options)}
          row={lc}
          save={(body) => patch<Rec>(api, body).then((r) => r.lc ?? r)}
          onClose={() => setEdit(false)}
          onSaved={() => { setEdit(false); refresh(); }}
        />
      )}
    </div>
  );
}

/** فیلدهای فرمِ تعهدِ ارزی. */
export function commitmentFields(refs: Refs | null, deals?: Option[]): FieldSpec[] {
  return [
    ...(deals ? ([{ key: "deal", label: "پروندهٔ صادرات", type: "select", options: deals, required: true, span: 2 }] as FieldSpec[]) : []),
    { key: "declaration_no", label: "شمارهٔ کوتاژ / اظهارنامهٔ صادراتی", ltr: true },
    { key: "declared_on", label: "تاریخِ اظهار", type: "date" },
    { key: "amount", label: "مبلغِ تعهد", type: "number", required: true },
    { key: "currency", label: "ارز", type: "select", options: currencyOptions(refs), required: true },
    { key: "due_on", label: "مهلتِ رفعِ تعهد", type: "date", hint: "خالی = از مهلتِ پیش‌فرضِ پارامترِ مقرراتی (حدسی؛ حتماً با بخشنامهٔ جاری تطبیق دهید)." },
    { key: "note", label: "یادداشت", span: 2 },
  ];
}

/** پنلِ تعهدهای ارزی: فهرست با مانده و وضعیت، ساخت، و ثبتِ تسویه. `dealId` فقط همان پرونده. */
export function CommitmentsPanel({ dealId }: { dealId?: number }) {
  const { storeId, canWrite, version, bump } = useTrade();
  const refs = useRefs();
  const api = tradePath(storeId);
  const deals = useLookup("deals", { direction: "export" });
  const q = useLoad(() => get<{ results: Rec[] }>(`${api}/commitments/`, { deal: dealId, limit: 300 }), [storeId, dealId, version]);
  const [edit, setEdit] = useState(false);
  const [settle, setSettle] = useState<Rec | null>(null);
  const rows = q.data?.results ?? [];
  const methods = refs?.enums.settlement_methods ?? [];
  // پس از هر تغییر: دادهٔ صفحه را دوباره می‌خواند و فهرست‌های کمکی را تازه می‌کند
  const done = () => { setEdit(false); setSettle(null); q.reload(); bump(); };
  return (
    <Section title="تعهدِ ارزی (رفعِ تعهد)" help="fx_commitment" actions={canWrite && <Button size="sm" type="button" onClick={() => setEdit(true)} data-testid="new-commitment">+ تعهدِ تازه</Button>}>
      <ErrorNote problem={q.error} />
      {rows.length === 0 && !q.loading && <Muted>تعهدی ثبت نشده. با هر اظهارِ صادراتی، مبلغِ ارزِ برگشتی را اینجا ثبت کنید تا مهلتش را پیگیری کنید.</Muted>}
      {rows.map((c) => (
        <div className="tr-row" key={c.id} data-commitment={c.id}>
          <div className="grow">
            <div className="title">
              {c.deal_number} {c.declaration_no && <Muted>— کوتاژ {c.declaration_no}</Muted>}
            </div>
            <div className="mt-1 flex flex-wrap items-center gap-x-4 gap-y-1 text-sm" style={{ color: "var(--text-2)" }}>
              <span>تعهد: <Money v={c.amount} cur={c.currency_code} /></span>
              <span>تسویه‌شده: <Money v={c.settled_amount} cur={c.currency_code} /></span>
              <span>باقی‌مانده: <Money v={c.remaining} cur={c.currency_code} strong /></span>
              <span>مهلت: <JDate v={c.due_on} rel /></span>
            </div>
            {(c.settlements ?? []).map((s: Rec) => (
              <Muted key={s.id}>
                • <JDate v={s.settled_on} /> — <Money v={s.amount} cur={c.currency_code} /> ({methods.find((m) => m.value === s.method)?.label ?? s.method}) {s.reference}
                <br />
              </Muted>
            ))}
          </div>
          <StatusBadge value={c.state} label={{ open: "باز", partial: "تسویهٔ بخشی", overdue: "عقب‌افتاده", settled: "تسویه شد" }[c.state as string] ?? c.state} />
          {canWrite && c.state !== "settled" && <Button size="sm" variant="secondary" type="button" onClick={() => setSettle(c)} data-testid="settle">ثبتِ تسویه</Button>}
          {canWrite && <ConfirmButton onConfirm={async () => { await del(`${api}/commitments/${c.id}/`); done(); }}>حذف</ConfirmButton>}
        </div>
      ))}
      {edit && (
        <RecordModal
          title="تعهدِ ارزیِ تازه"
          fields={commitmentFields(refs, dealId ? undefined : deals.options)}
          seed={{ declared_on: isoToday(), ...(dealId ? { deal: dealId } : {}) }}
          save={(body) => post<Rec>(`${api}/commitments/`, { ...body, ...(dealId ? { deal: dealId } : {}) })}
          onClose={() => setEdit(false)}
          onSaved={done}
        />
      )}
      {settle && (
        <RecordModal
          title={`ثبتِ تسویه — باقی‌مانده ${money(settle.remaining)} ${settle.currency_code ?? ""}`}
          fields={[
            { key: "method", label: "روشِ رفعِ تعهد", type: "select", options: methods, required: true, help: "fx_commitment", span: 2 },
            { key: "amount", label: "مبلغ", type: "number", required: true, hint: `حداکثر ${money(settle.remaining)}` },
            { key: "settled_on", label: "تاریخ", type: "date" },
            { key: "reference", label: "شمارهٔ مرجع/تأییدیه", ltr: true },
            { key: "note", label: "یادداشت", span: 2 },
          ]}
          seed={{ settled_on: isoToday(), amount: String(settle.remaining ?? "").replace(/\.?0+$/, "") }}
          save={(body) => post<Rec>(`${api}/commitments/${settle.id}/settle/`, body)}
          onClose={() => setSettle(null)}
          onSaved={done}
        />
      )}
    </Section>
  );
}
