/**
 * جادوگرِ «پروندهٔ تازه» (واردات یا صادرات) برای تازه‌کار: پنج گام با توضیحِ «چرا می‌پرسیم؟» و راهنمای هر فیلد،
 * نمایشِ معنیِ اینکوترمزِ انتخابی (ریسک و هزینه با چه کسی است)، هشدارِ ناسازگاریِ اینکوترمز با نوعِ حمل،
 * و در پایان خلاصهٔ آنچه ساخته می‌شود (چند مرحله، کار و سند).
 * نمادهای اصلی: default DealWizard()، dealEditFields().
 * وابسته به: features/trade/{api,context,forms,ui,format}.
 * استفاده می‌شود در: DealsPage.tsx (پروندهٔ تازه) و DealPage.tsx (ویرایشِ مشخصاتِ پرونده با `dealEditFields`).
 * API: POST deals/ و (برای ساختِ سریعِ طرف) POST parties/.
 */

import { useMemo, useState } from "react";

import { Alert, Button, Input, Select } from "../../components/ui";
import { post, problemOf, tradePath, type Problem, type Rec } from "./api";
import { countryOptions, currencyOptions, incotermOptions, useLookup, useRefs, useTrade, type Option, type Refs } from "./context";
import { bodyFrom, FormGrid, Fld, initialValues, type FieldSpec } from "./forms";
import { ErrorNote, Modal, Muted, Progress } from "./ui";
import { money } from "./format";

/** مشخصاتِ ویرایشِ یک پرونده (فرمِ کاملِ «ویرایش»). */
export function dealEditFields(refs: Refs | null, parties: Option[], banks: Option[]): FieldSpec[] {
  // گزینه‌های یک enum با نامِ آن
  const e = (name: string): Option[] => refs?.enums[name] ?? [];
  return [
    { key: "title", label: "عنوانِ پرونده", required: true, span: 2 },
    { key: "party", label: "طرفِ اصلیِ معامله", type: "select", options: parties, help: "party_pipeline" },
    { key: "bank", label: "بانکِ عامل", type: "select", options: banks, hint: "از «طرف‌ها» با نوعِ بانک/صرافی." },
    { key: "currency", label: "ارزِ پرونده", type: "select", options: currencyOptions(refs) },
    { key: "incoterm", label: "شرطِ تحویل (اینکوترمز)", type: "select", options: incotermOptions(refs), help: "field_incoterm" },
    { key: "named_place", label: "محلِ نام‌برده‌شده", placeholder: "مثلاً Bandar Abbas Port", ltr: true, hint: "اینکوترمز همیشه با یک مکان کامل می‌شود: «FOB Bandar Abbas»." },
    { key: "transport_mode", label: "نوعِ حمل", type: "select", options: e("modes"), empty: "— مشخص نیست —" },
    { key: "origin_country", label: "کشورِ مبدأ", type: "select", options: countryOptions(refs) },
    { key: "destination_country", label: "کشورِ مقصد", type: "select", options: countryOptions(refs) },
    { key: "port_loading", label: "بندر/مرزِ بارگیری", ltr: true },
    { key: "port_discharge", label: "بندر/مرزِ تخلیه", ltr: true },
    { key: "payment_method", label: "روشِ پرداخت", type: "select", options: e("payment_methods"), help: "payment_methods" },
    { key: "advance_pct", label: "پیش‌پرداخت ٪", type: "number", show: (v) => ["advance", "mixed"].includes(v.payment_method) },
    { key: "exchange_rate", label: "نرخِ ارزِ مرجع (ریال)", type: "number", unit: "ریال" },
    { key: "fx_supply", label: "محلِ تأمینِ ارز", type: "select", options: e("fx_supplies"), help: "fx_supply", empty: "— مشخص نیست —" },
    { key: "payment_terms_en", label: "شرایطِ پرداخت (انگلیسی، روی اسناد)", ltr: true, span: 2, placeholder: "30% advance, 70% against copy of B/L" },
    { key: "delivery_terms_en", label: "شرایطِ تحویل (انگلیسی، روی اسناد)", ltr: true, span: 2, placeholder: "Within 30 days after receipt of advance" },
    { key: "validity_days", label: "اعتبارِ پیش‌فاکتور (روز)", type: "number", decimals: false },
    { key: "registration_no", label: "شمارهٔ ثبت سفارش (واردات)", ltr: true, help: "doc_order_registration" },
    { key: "registration_expires_on", label: "انقضای ثبت سفارش", type: "date" },
    { key: "expected_close_on", label: "تاریخِ مورد انتظارِ پایان", type: "date" },
    { key: "notes", label: "یادداشت", type: "textarea", span: 2 },
  ];
}

/** گام‌های جادوگر. */
const STEPS = ["نوعِ پرونده", "طرفِ معامله", "شرایطِ تجاری", "پرداخت", "بازبینی"];

/** جادوگرِ ساختِ پرونده؛ `onCreated(deal)` پس از ساخت صدا می‌شود. */
export default function DealWizard({ direction: dir0, onClose, onCreated }: { direction?: "import" | "export"; onClose: () => void; onCreated: (deal: Rec) => void }) {
  const { storeId, bump } = useTrade();
  const refs = useRefs();
  const parties = useLookup("parties", { is_active: "true" });
  const banks = useLookup("parties", { kind: "bank" });
  const [step, setStep] = useState(0);
  const [v, setV] = useState<Rec>({
    direction: dir0 ?? "", title: "", party: "", origin_country: "", destination_country: "", currency: "", incoterm: "", named_place: "", transport_mode: "",
    port_loading: "", port_discharge: "", payment_method: "advance", advance_pct: "", exchange_rate: "", fx_supply: "", payment_terms_en: "", delivery_terms_en: "", validity_days: "30",
    registration_no: "", notes: "",
  });
  const [quick, setQuick] = useState<Rec | null>(null);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<Problem | null>(null);
  // تغییرِ یک فیلدِ فرم در state (کلید، مقدار)
  const set = (k: string, x: unknown) => setV((s) => ({ ...s, [k]: x }));
  const isExport = v.direction === "export";
  // کشورِ همین گام (مقصد برای صادرات، مبدأ برای واردات): «ساختِ سریعِ طرف» اگر کشورِ جدایی نگیرد همین را به ارث می‌برد
  const stepCountry: string = String((isExport ? v.destination_country : v.origin_country) ?? "");
  const quickCountry: string = quick?.country ?? stepCountry;

  const incoterm = useMemo(() => refs?.incoterms.find((i) => String(i.id) === String(v.incoterm)), [refs, v.incoterm]);
  const warnSea = incoterm?.mode === "sea" && v.transport_mode && v.transport_mode !== "sea";
  const template: Rec[] = v.direction ? refs?.stages[v.direction as "import" | "export"] ?? [] : [];
  const tasksN = template.reduce((n, s) => n + (s.tasks?.length ?? 0), 0);
  const docsN = template.reduce((n, s) => n + (s.documents?.length ?? 0), 0);

  const partyKinds = isExport ? ["buyer", "agent"] : ["supplier", "agent"];
  const partyOptions = parties.rows
    .filter((p) => !p.kind || partyKinds.includes(p.kind) || String(p.id) === String(v.party))
    .map((p) => ({ value: p.id, label: p.display_name || p.name_fa || p.name_en }));

  // اعتبارسنجیِ یک گامِ جادوگر؛ پیامِ فارسی یا null
  const validate = (s: number): string | null => {
    if (s === 0 && !v.direction) return "اول بگویید این پرونده واردات است یا صادرات.";
    if (s === 0 && !v.title.trim()) return "برای پرونده یک عنوان بنویسید (مثلاً «صادرات آبپاش به عراق — بهار»).";
    if (s === 2 && (!v.currency || !v.incoterm)) return "ارز و شرطِ تحویل (اینکوترمز) را انتخاب کنید؛ بدونِ آن‌ها نمی‌شود قیمت و ریسک را تعیین کرد.";
    if (s === 3 && !v.payment_method) return "روشِ پرداخت را انتخاب کنید.";
    return null;
  };
  // رفتن به گامِ بعد (در گامِ طرف، طرفِ تازهٔ سریع را هم می‌سازد)
  const next = async () => {
    const msg = validate(step);
    if (msg) return setProblem({ message: msg });
    setProblem(null);
    if (step === 1 && quick?.name) {
      // ساختِ سریعِ طرف پیش از رفتن به گامِ بعد
      try {
        const p = await post<Rec>(`${tradePath(storeId)}/parties/`, {
          kind: isExport ? "buyer" : "supplier", name_fa: quick.name, name_en: quick.name_en ?? "", country: quickCountry ? Number(quickCountry) : null, status: "prospect",
        });
        set("party", p.id);
        setQuick(null);
        bump();
      } catch (e) {
        return setProblem(problemOf(e));
      }
    }
    setStep((s) => Math.min(STEPS.length - 1, s + 1));
  };

  // ساختِ پرونده با داده‌های جادوگر و رفتن به صفحهٔ آن
  const create = async () => {
    const msg = validate(0) || validate(2) || validate(3);
    if (msg) return setProblem({ message: msg });
    setBusy(true);
    setProblem(null);
    try {
      const fields = dealEditFields(refs, [], []).filter((f) => f.key in v);
      const body: Rec = { ...bodyFrom(fields, v), direction: v.direction };
      for (const k of Object.keys(body)) if (body[k] === null || body[k] === "") delete body[k];
      const deal = await post<Rec>(`${tradePath(storeId)}/deals/`, body);
      bump();
      onCreated(deal);
    } catch (e) {
      setProblem(problemOf(e));
    } finally {
      setBusy(false);
    }
  };

  const countryOpts = countryOptions(refs);
  // قالبِ مودالِ جادوگر با نوارِ پیشرفت و دکمه‌های قبلی/بعدی/ساخت
  const modal = (children: React.ReactNode) => (
    <Modal
      title="پروندهٔ تازه"
      wide
      onClose={onClose}
      footer={
        <>
          <Button variant="ghost" onClick={onClose} type="button">انصراف</Button>
          {step > 0 && <Button variant="secondary" type="button" onClick={() => { setProblem(null); setStep(step - 1); }}>قبلی</Button>}
          {step < STEPS.length - 1 ? (
            <Button type="button" onClick={next} data-testid="wizard-next">بعدی</Button>
          ) : (
            <Button type="button" onClick={create} disabled={busy} data-testid="wizard-create">{busy ? "در حالِ ساخت…" : "ساختِ پرونده"}</Button>
          )}
        </>
      }
    >
      <div className="mb-3">
        <div className="mb-1 flex items-center justify-between text-xs" style={{ color: "var(--text-3)" }}>
          <span>گامِ {money(step + 1, 0)} از {money(STEPS.length, 0)}: <b style={{ color: "var(--text)" }}>{STEPS[step]}</b></span>
        </div>
        <Progress pct={((step + 1) / STEPS.length) * 100} />
      </div>
      {children}
      <div className="mt-3"><ErrorNote problem={problem} /></div>
    </Modal>
  );

  if (!refs) return modal(<Muted>در حالِ خواندنِ فهرست‌ها…</Muted>);

  return modal(
    <div className="space-y-4" data-testid={`wizard-step-${step}`}>
      {step === 0 && (
        <>
          <div className="tr-note" data-tone="info">
            هر پرونده دقیقاً یک معامله است (یک سفارش با یک طرف). برنامه برای آن «نقشهٔ مسیر» می‌سازد: چه مرحله‌هایی، چه کارهایی و چه سندهایی لازم است؛ شما فقط یکی‌یکی انجامشان می‌دهید.
          </div>
          <div className="tr-cards">
            {(["export", "import"] as const).map((d) => (
              <button
                type="button"
                key={d}
                className="u-card"
                data-choice={d}
                aria-pressed={v.direction === d}
                onClick={() => set("direction", d)}
                style={{ textAlign: "start", cursor: "pointer", padding: 16, outline: v.direction === d ? "2px solid var(--brand)" : "none" }}
              >
                <div className="text-base font-extrabold" style={{ color: "var(--text)" }}>{d === "export" ? "صادرات" : "واردات"}</div>
                <div className="mt-1 text-sm leading-7" style={{ color: "var(--text-2)" }}>
                  {d === "export"
                    ? "می‌خواهم کالایی را به خریداری در کشورِ دیگر بفروشم (مثلاً آبپاش به عراق)."
                    : "می‌خواهم کالا یا مواد اولیه‌ای را از تأمین‌کننده‌ای در کشورِ دیگر بخرم و به ایران بیاورم."}
                </div>
                <div className="mt-1 text-xs" style={{ color: "var(--text-3)" }}>{d === "export" ? "۱۱ مرحله: از بازارشناسی تا رفعِ تعهدِ ارزی" : "۹ مرحله: از برنامه‌ریزی تا تسویه و بستن"}</div>
              </button>
            ))}
          </div>
          <Fld label="عنوانِ پرونده" required hint="عنوانی که بعداً در فهرست پیدایش کنید؛ نامِ کالا، مقصد/مبدأ و زمان.">
            <Input value={v.title} onChange={(e) => set("title", e.target.value)} placeholder={isExport ? "صادرات آبپاش به عراق — بهار ۱۴۰۶" : "واردات گرانول پلی‌اتیلن — سفارش ۱"} data-field="title" />
          </Fld>
        </>
      )}

      {step === 1 && (
        <>
          <div className="tr-note" data-tone="info">
            چرا می‌پرسیم؟ طرفِ معامله در «غربالگری» (تحریم و اعتبار) و در همهٔ اسناد (فاکتور، بارنامه) می‌آید. اگر هنوز او را ثبت نکرده‌اید، همین‌جا با نام و کشور بسازید؛ بعداً کاملش کنید.
          </div>
          <div className="tr-form-grid">
            <Fld label={isExport ? "خریدار" : "تأمین‌کننده / فروشنده"} help="party_pipeline">
              <Select value={v.party} onChange={(e) => set("party", e.target.value)} data-field="party">
                <option value="">— هنوز مشخص نیست —</option>
                {partyOptions.map((o) => (<option key={String(o.value)} value={String(o.value)}>{o.label}</option>))}
              </Select>
            </Fld>
            <Fld label={isExport ? "کشورِ مقصد" : "کشورِ مبدأ (ساخت)"} help={isExport ? "export_restrictions" : undefined}>
              <Select value={isExport ? v.destination_country : v.origin_country} onChange={(e) => set(isExport ? "destination_country" : "origin_country", e.target.value)} data-field="country">
                <option value="">— انتخاب کنید —</option>
                {countryOpts.map((o) => (<option key={String(o.value)} value={String(o.value)}>{o.label}</option>))}
              </Select>
            </Fld>
          </div>
          {!v.party && (
            <div className="rounded-xl p-3" style={{ border: "1px dashed var(--line-strong)" }}>
              <div className="mb-2 text-sm font-bold" style={{ color: "var(--text)" }}>ساختِ سریعِ طرفِ تازه</div>
              <div className="tr-form-grid">
                <Fld label="نامِ شرکت"><Input value={quick?.name ?? ""} onChange={(e) => setQuick({ ...quick, name: e.target.value })} data-field="quick-name" placeholder="مثلاً شرکتِ نمونهٔ بغداد" /></Fld>
                <Fld label="Name (English)"><Input dir="ltr" value={quick?.name_en ?? ""} onChange={(e) => setQuick({ ...quick, name_en: e.target.value })} /></Fld>
                <Fld label="کشور">
                  <Select value={quickCountry} onChange={(e) => setQuick({ ...quick, country: e.target.value })} data-field="quick-country">
                    <option value="">—</option>
                    {countryOpts.map((o) => (<option key={String(o.value)} value={String(o.value)}>{o.label}</option>))}
                  </Select>
                </Fld>
              </div>
              <Muted>با «بعدی» ساخته می‌شود و با وضعیتِ «سرنخ» ثبت می‌شود.</Muted>
            </div>
          )}
          {isExport && <Alert tone="warn" title="پیش از قول‌دادن">قبل از هر قیمت‌دهی، غربالگریِ تحریم و محدودیتِ صادرات به این کشور را در مرحلهٔ «مجوزها» انجام می‌دهید؛ اینجا فقط ثبت می‌کنیم.</Alert>}
        </>
      )}

      {step === 2 && (
        <>
          <div className="tr-note" data-tone="info">
            چرا می‌پرسیم؟ ارز و شرطِ تحویل (اینکوترمز) تعیین می‌کند چه کسی کرایه، بیمه و ترخیص را می‌دهد و ریسکِ کالا از کجا به خریدار می‌رسد؛ همین‌ها قیمت را می‌سازد.
          </div>
          <FormGrid
            fields={[
              { key: "currency", label: "ارزِ فاکتور", type: "select", options: currencyOptions(refs), required: true },
              { key: "incoterm", label: "شرطِ تحویل (اینکوترمز)", type: "select", options: incotermOptions(refs), required: true, help: "field_incoterm" },
              { key: "named_place", label: "محلِ نام‌برده‌شده", ltr: true, placeholder: "Bandar Abbas Port", hint: "FOB بدونِ مکان ناقص است." },
              { key: "transport_mode", label: "نوعِ حمل", type: "select", options: refs.enums.modes ?? [], empty: "— مشخص نیست —" },
              { key: "port_loading", label: "بندر/مرزِ بارگیری", ltr: true },
              { key: "port_discharge", label: "بندر/مرزِ تخلیه", ltr: true },
            ]}
            values={v}
            onChange={(k, x) => set(k, x)}
          />
          {incoterm && (
            <div className="tr-note" data-tone={warnSea ? "warn" : "ok"} data-testid="incoterm-card">
              <b>{incoterm.code} — {incoterm.name_fa}</b>
              <div>{incoterm.summary_fa}</div>
              <div className="mt-1"><b>ریسک:</b> {incoterm.risk_transfer_fa}</div>
              <div><b>هزینه:</b> {incoterm.cost_transfer_fa}</div>
              <div><b>بیمه:</b> {incoterm.insurance_fa}</div>
              {warnSea && <div className="mt-1" style={{ color: "var(--warn)" }}>⚠ {incoterm.code} فقط برای حملِ دریایی درست است؛ برای حمل جاده‌ای/هوایی/ریلی یا کانتینریِ ترکیبی FCA، CPT یا CIP مناسب‌تر است.</div>}
            </div>
          )}
        </>
      )}

      {step === 3 && (
        <>
          <div className="tr-note" data-tone="info">
            چرا می‌پرسیم؟ روشِ پرداخت ریسکِ دو طرف را تقسیم می‌کند و مدارکِ لازم را عوض می‌کند: مثلاً با اعتبار اسنادی (L/C) برنامه «چک‌لیستِ L/C» را هم اضافه می‌کند.
          </div>
          <FormGrid
            fields={[
              { key: "payment_method", label: "روشِ پرداخت", type: "select", options: refs.enums.payment_methods ?? [], required: true, help: "payment_methods", span: 2 },
              { key: "advance_pct", label: "پیش‌پرداخت ٪", type: "number", show: (x) => ["advance", "mixed"].includes(x.payment_method), hint: "برای «پیش‌پرداخت» ۱۰۰٪ یعنی کلِ مبلغ پیش از ارسال." },
              { key: "exchange_rate", label: "نرخِ ارزِ مرجع (ریال)", type: "number", unit: "ریال", hint: "اختیاری؛ برای برآوردِ ریالی. خالی = آخرین نرخِ ثبت‌شده." },
              { key: "fx_supply", label: "محلِ تأمینِ ارز", type: "select", options: refs.enums.fx_supplies ?? [], help: "fx_supply", empty: "— مشخص نیست —" },
              { key: "validity_days", label: "اعتبارِ پیش‌فاکتور (روز)", type: "number", decimals: false },
              { key: "payment_terms_en", label: "شرایطِ پرداخت روی سند (انگلیسی)", ltr: true, span: 2, placeholder: "30% advance, 70% before shipment" },
            ]}
            values={v}
            onChange={(k, x) => set(k, x)}
          />
        </>
      )}

      {step === 4 && (
        <>
          <div className="tr-note" data-tone="ok">
            آماده‌اید. با «ساختِ پرونده»، برنامه یک پروندهٔ {isExport ? "صادراتی" : "وارداتی"} با <b>{money(template.length, 0)} مرحله</b>، <b>{money(tasksN, 0)} کار</b> و <b>{money(docsN, 0)} سندِ لازم</b> (بر پایهٔ شرایطِ شما، بعضی بعداً کم/زیاد می‌شود) می‌سازد.
          </div>
          <dl className="tr-kv">
            <div><dt>عنوان</dt><dd>{v.title}</dd></div>
            <div><dt>جهت</dt><dd>{isExport ? "صادرات" : "واردات"}</dd></div>
            <div><dt>طرف</dt><dd>{partyOptions.find((o) => String(o.value) === String(v.party))?.label ?? (quick?.name || "—")}</dd></div>
            <div><dt>ارز</dt><dd>{refs.currencies.find((c) => String(c.id) === String(v.currency))?.code ?? "—"}</dd></div>
            <div><dt>اینکوترمز</dt><dd>{incoterm ? `${incoterm.code} ${v.named_place}` : "—"}</dd></div>
            <div><dt>روشِ پرداخت</dt><dd>{refs.enums.payment_methods?.find((o) => o.value === v.payment_method)?.label}</dd></div>
          </dl>
          {template.length > 0 && (
            <div>
              <div className="mb-1 text-sm font-bold" style={{ color: "var(--text)" }}>مرحله‌ها</div>
              <ol className="ms-5 list-decimal text-sm leading-7" style={{ color: "var(--text-2)" }}>
                {template.map((s) => (
                  <li key={s.key}>{s.title} <Muted>({s.who} — حدود {money(s.days, 0)} روز{s.optional ? " — اختیاری" : ""})</Muted></li>
                ))}
              </ol>
            </div>
          )}
        </>
      )}
    </div>,
  );
}

/** مقدارِ اولیهٔ فرمِ ویرایشِ پرونده از ردیفِ API (برای استفادهٔ DealPage). */
export function dealInitial(fields: FieldSpec[], row: Rec): Rec {
  return initialValues(fields, row);
}
