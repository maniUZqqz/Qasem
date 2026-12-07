/**
 * زبانه‌های صفحهٔ پرونده (به‌جز «مسیر»): سطرهای کالا، اسناد + ساختِ PDF، بندهای انطباق، محموله‌ها، پرداخت و L/C،
 * اظهارنامهٔ گمرکی، هزینه‌ها و «برآورد در برابر واقعی»، و تاریخچه.
 * نمادهای اصلی: LinesTab()، DocsTab()، ComplianceTab()، ShipTab()، PayTab()، CustomsPanel()، CostsTab()،
 * EventsTab()، VariancePanel().
 * وابسته به: features/trade/{api,context,forms,ui,format,ShipmentParts,PayParts,DealJourney}.
 * استفاده می‌شود در: DealPage.tsx (و CustomsPanel در ShipmentsPage.tsx).
 * API: deals/<id>/lines|documents|compliance|generate|generated/<gid>/pdf|shipments|lc|events|cost-variance، customs/، costs/.
 */

import { useState } from "react";

import { Alert, Badge, Button, Select } from "../../components/ui";
import { latinIdText } from "../../components/numberInput";
import { del, downloadFile, get, openFile, patch, post, problemOf, tradePath, useLoad, type Problem, type Rec } from "./api";
import { countryOptions, currencyOptions, useLookup, useRefs, useTrade, type Option, type Refs } from "./context";
import { DocModal, DocRow } from "./DealJourney";
import { RecordModal, type FieldSpec } from "./forms";
import { money } from "./format";
import { CommitmentsPanel, LcEditor, PaymentsPanel } from "./PayParts";
import { ShipmentCard, ShipmentModal, ShipmentRows } from "./ShipmentParts";
import { ConfirmButton, DateField, ErrorNote, HelpBtn, JDate, Money, MoneyField, Muted, Section, StatusBadge } from "./ui";
import { Fld } from "./forms";

/** ------------------------------------------------------------------ سطرهای کالا */

/** تبِ سطرهای کالا: جدولِ سطرها، جمع، افزودن/ویرایش (با پرکردنِ خودکار از کالاهای ثبت‌شده). */
export function LinesTab({ full, reload }: { full: Rec; reload: () => void }) {
  const { storeId, canWrite, bump } = useTrade();
  const refs = useRefs();
  const deal: Rec = full.deal;
  const api = `${tradePath(storeId)}/deals/${deal.id}/lines/`;
  const products = useLookup("products");
  const [edit, setEdit] = useState<Rec | "new" | null>(null);
  const cur = refs?.currencies.find((c) => c.id === deal.currency)?.code ?? "";
  const fields: FieldSpec[] = [
    { key: "product", label: "کالای ثبت‌شده (اختیاری؛ فیلدها را پر می‌کند)", type: "select", options: products.options, span: 2 },
    { key: "description_en", label: "Description (English) — روی اسناد", ltr: true, required: true, span: 2 },
    { key: "description_fa", label: "شرحِ فارسی", span: 2 },
    { key: "hs_code", label: "کدِ HS", ltr: true, code: true, help: "field_hs_code" },
    { key: "qty", label: "تعداد", type: "number", required: true },
    { key: "unit", label: "واحد", placeholder: "pcs, kg, m" },
    { key: "unit_price", label: `قیمتِ هر واحد (${cur || "ارز"})`, type: "number", required: true },
    { key: "net_weight_kg", label: "وزنِ خالصِ کل (کیلو)", type: "number" },
    { key: "gross_weight_kg", label: "وزنِ ناخالصِ کل (کیلو)", type: "number" },
    { key: "packages", label: "تعدادِ بسته", type: "number", decimals: false },
    { key: "package_type", label: "نوعِ بسته", placeholder: "carton, pallet" },
    { key: "volume_cbm", label: "حجمِ کل (مترمکعب)", type: "number" },
    { key: "origin_country", label: "کشورِ مبدأِ کالا", type: "select", options: countryOptions(refs) },
    { key: "remarks", label: "ملاحظات", span: 2 },
  ];
  // پرکردنِ خودکارِ فیلدهای سطر از روی کالای ثبت‌شده
  const fill = (key: string, value: unknown): Rec | void => {
    if (key !== "product" || !value) return;
    const p = products.rows.find((r) => String(r.id) === String(value));
    if (!p) return;
    return {
      description_en: p.description_en || p.name_en || "",
      description_fa: p.name_fa || "",
      hs_code: p.hs_code || "",
      unit: p.unit || "",
      unit_price: p.list_price ? String(p.list_price) : "",
      origin_country: p.origin_country ?? "",
    };
  };
  return (
    <Section title="سطرهای کالا" help="field_hs_code" actions={canWrite && <Button size="sm" type="button" onClick={() => setEdit("new")} data-testid="new-line">+ سطرِ کالا</Button>}>
      {full.lines.length === 0 && <Alert tone="info" title="هنوز کالایی ثبت نشده">پیش‌فاکتور، فاکتور و پکینگ‌لیست از روی سطرهای کالا ساخته می‌شود. کالا را اول در «کالا و HS» ثبت کنید یا مستقیم همین‌جا بنویسید.</Alert>}
      {full.lines.length > 0 && (
        <div className="overflow-x-auto">
          <table className="u-table" data-testid="lines-table">
            <thead>
              <tr><th>#</th><th>شرح</th><th>HS</th><th>تعداد</th><th>قیمتِ واحد</th><th>مبلغ</th><th>وزن ناخالص</th><th /></tr>
            </thead>
            <tbody>
              {full.lines.map((l: Rec, i: number) => (
                <tr key={l.id}>
                  <td>{money(i + 1, 0)}</td>
                  <td><div dir="ltr" style={{ textAlign: "start" }}>{l.description_en}</div><Muted>{l.description_fa}</Muted></td>
                  <td dir="ltr" style={{ textAlign: "start" }}>{l.hs_code || "—"}</td>
                  <td><Money v={l.qty} max={3} /> {l.unit}</td>
                  <td><Money v={l.unit_price} max={4} /></td>
                  <td><Money v={l.amount} cur={cur} strong /></td>
                  <td><Money v={l.gross_weight_kg} max={1} /></td>
                  <td>{canWrite && (<span className="flex justify-end gap-1.5"><Button size="sm" variant="ghost" type="button" onClick={() => setEdit(l)}>ویرایش</Button><ConfirmButton onConfirm={async () => { await del(`${api}${l.id}/`); reload(); bump(); }}>حذف</ConfirmButton></span>)}</td>
                </tr>
              ))}
            </tbody>
            <tfoot>
              <tr><td colSpan={5} style={{ textAlign: "end" }}><b>جمعِ ارزشِ کالا</b></td><td colSpan={3}><Money v={deal.goods_total} cur={cur} strong /></td></tr>
            </tfoot>
          </table>
        </div>
      )}
      {edit && (
        <RecordModal
          title={edit === "new" ? "سطرِ کالای تازه" : "ویرایشِ سطر"}
          wide
          fields={fields}
          row={edit === "new" ? null : edit}
          seed={edit === "new" ? { unit: "pcs", packages: "0" } : undefined}
          onField={fill}
          save={(body) => (edit === "new" ? post<Rec>(api, body) : patch<Rec>(`${api}${(edit as Rec).id}/`, body))}
          onClose={() => setEdit(null)}
          onSaved={() => { setEdit(null); reload(); bump(); }}
        />
      )}
    </Section>
  );
}

/** ------------------------------------------------------------------ اسناد و PDF */

/** تبِ اسناد: سندهای پرونده به‌تفکیکِ مرحله (آپلود/دانلود) و ساختِ PDFِ پیش‌فاکتور، فاکتور، پکینگ‌لیست و قیمت‌دهی. */
export function DocsTab({ full, reload }: { full: Rec; reload: () => void }) {
  const { storeId, canWrite, bump } = useTrade();
  const refs = useRefs();
  const deal: Rec = full.deal;
  const api = `${tradePath(storeId)}/deals/${deal.id}`;
  const gen = useLoad(() => get<Rec[]>(`${api}/generate/`), [api]);
  const [f, setF] = useState<Rec>({ kind: "proforma", lang: "bi", valid_until: "", freight: "", insurance: "", discount: "", notes: "", marks: "" });
  const [problem, setProblem] = useState<Problem | null>(null);
  const [busy, setBusy] = useState(false);
  const [upload, setUpload] = useState(false);
  // تغییرِ یک فیلدِ فرم در state (کلید، مقدار)
  const set = (k: string, v: string) => setF((s) => ({ ...s, [k]: v }));
  const kinds = refs?.enums.generated_kinds ?? [];
  // کدِ ارزِ پرونده برای نمایشِ «= ۱٬۲۰۰ USD» زیرِ کادرِ مبلغ
  const curCode: string = refs?.currencies.find((c) => c.id === deal.currency)?.code ?? "";
  const stages: Rec[] = full.stages;
  const docs: Rec[] = full.documents;
  // ساختِ سندِ PDF از پرونده و باز کردنش در تبِ تازه
  const generate = async () => {
    setBusy(true);
    setProblem(null);
    try {
      const body: Rec = { kind: f.kind, lang: f.lang };
      for (const k of ["valid_until", "freight", "insurance", "discount", "notes", "marks"]) if (f[k]) body[k] = f[k];
      const r = await post<Rec>(`${api}/generate/`, body);
      await openFile(`${api}/generated/${r.id}/pdf/`).catch(() => undefined);
      gen.reload();
      bump();
    } catch (e) {
      setProblem(problemOf(e));
    } finally {
      setBusy(false);
    }
  };
  const ordered = stages.map((s) => ({ stage: s, rows: docs.filter((d) => d.stage_key === s.key) })).filter((g) => g.rows.length);
  const orphan = docs.filter((d) => !stages.some((s) => s.key === d.stage_key));
  return (
    <div className="space-y-4">
      <Section title="ساختِ سندِ PDF" help="doc_proforma_invoice">
        <p className="mb-3 text-xs leading-6" style={{ color: "var(--text-3)" }}>
          برنامه از روی سطرهای کالا و مشخصاتِ پرونده یک سندِ PDF می‌سازد (فارسی، انگلیسی یا دوزبانه). هر سند «عکسِ لحظه‌ای» است: اگر بعداً پرونده را عوض کنید سندِ قبلی همان می‌ماند و برای تغییر سندِ تازه می‌سازید. مشخصاتِ شرکت و بانک را در «تنظیماتِ اسناد» بنویسید.
        </p>
        <div className="tr-form-grid">
          <Fld label="نوعِ سند">
            <Select value={f.kind} onChange={(e) => set("kind", e.target.value)} data-field="kind">
              {kinds.map((o) => (<option key={String(o.value)} value={String(o.value)}>{o.label}</option>))}
            </Select>
          </Fld>
          <Fld label="زبان" help="doc_lang">
            <Select value={f.lang} onChange={(e) => set("lang", e.target.value)} data-field="lang">
              {(refs?.enums.generated_langs ?? []).map((o) => (<option key={String(o.value)} value={String(o.value)}>{o.label}</option>))}
            </Select>
          </Fld>
          {["proforma", "quote"].includes(f.kind) && <Fld label="معتبر تا"><DateField value={f.valid_until} onChange={(v) => set("valid_until", v)} /></Fld>}
          {/* مبلغ‌ها با همان کادرِ عددیِ مشترکِ پنل: ارقامِ فارسی/عربی و جداکنندهٔ هزارگان پذیرفته و لاتین می‌شود (پیش‌تر ارقامِ فارسی بی‌صدا پاک می‌شد) */}
          <Fld label="کرایه (به ارزِ پرونده)"><MoneyField value={f.freight} onChange={(v) => set("freight", v)} unit={curCode} id="gen-freight" /></Fld>
          <Fld label="بیمه (به ارزِ پرونده)"><MoneyField value={f.insurance} onChange={(v) => set("insurance", v)} unit={curCode} id="gen-insurance" /></Fld>
          <Fld label="تخفیف (به ارزِ پرونده)"><MoneyField value={f.discount} onChange={(v) => set("discount", v)} unit={curCode} id="gen-discount" /></Fld>
          {f.kind === "packing_list" && <Fld label="علامت‌گذاریِ بسته‌ها (Marks)" help="packing_marking"><input className="u-input" dir="ltr" value={f.marks} onChange={(e) => set("marks", latinIdText(e.target.value))} /></Fld>}
          <div className="tr-span2"><Fld label="توضیحاتِ پایانِ سند"><input className="u-input" value={f.notes} onChange={(e) => set("notes", e.target.value)} /></Fld></div>
        </div>
        <div className="mt-3 flex flex-wrap items-center gap-3">
          {canWrite ? <Button type="button" onClick={generate} disabled={busy} data-testid="generate-pdf">{busy ? "در حالِ ساخت…" : "ساخت و مشاهدهٔ PDF"}</Button> : <Muted>(ساختِ سند فقط برای مالک و مدیر است)</Muted>}
          {full.lines.length === 0 && <Muted>اول در تبِ «کالاها» دست‌کم یک سطرِ کالا بنویسید.</Muted>}
        </div>
        <div className="mt-2"><ErrorNote problem={problem} /></div>
        <div className="mt-4">
          <h4 className="mb-1 text-sm font-extrabold" style={{ color: "var(--text)" }}>سندهای ساخته‌شده</h4>
          {(gen.data ?? []).length === 0 && <Muted>هنوز سندی ساخته نشده.</Muted>}
          {(gen.data ?? []).map((g) => (
            <div className="tr-row" key={g.id} data-generated={g.kind}>
              <div className="grow">
                <div className="title"><b dir="ltr">{g.number}</b> — {kinds.find((o) => o.value === g.kind)?.label ?? g.kind} <Badge tone="neutral">{refs?.enums.generated_langs?.find((o) => o.value === g.lang)?.label ?? g.lang}</Badge></div>
                <Muted>صدور: <JDate v={g.issued_on} /> {g.total && <>— جمع: <Money v={g.total} cur={g.currency} /></>}</Muted>
              </div>
              <Button size="sm" variant="secondary" type="button" onClick={() => openFile(`${api}/generated/${g.id}/pdf/`)}>مشاهده</Button>
              <Button size="sm" variant="ghost" type="button" onClick={() => downloadFile(`${api}/generated/${g.id}/pdf/`, `${g.number}.pdf`)}>دانلود</Button>
            </div>
          ))}
        </div>
      </Section>

      <Section title="اسنادِ پرونده (دریافتی و لازم)" help="doc_other" actions={canWrite && <Button size="sm" type="button" variant="secondary" onClick={() => setUpload(true)}>+ سندِ دریافتی</Button>}>
        <p className="mb-2 text-xs leading-6" style={{ color: "var(--text-3)" }}>سندهای «الزامی» برای تکمیلِ مرحلهٔ خودشان باید «دریافت یا تأیید» شوند. فایلِ سند خصوصی می‌ماند و فقط اعضای مجاز می‌بینند.</p>
        {ordered.map((g) => (
          <div key={g.stage.key} className="mb-3">
            <div className="mb-1 text-sm font-bold" style={{ color: "var(--text)" }}>{g.stage.title}</div>
            {g.rows.map((d) => (<DocRow key={d.id} deal={deal} doc={d} onChanged={() => reload()} />))}
          </div>
        ))}
        {orphan.map((d) => (<DocRow key={d.id} deal={deal} doc={d} onChanged={() => reload()} />))}
        {docs.length === 0 && <Muted>سندی ثبت نشده.</Muted>}
      </Section>
      {upload && <DocModal deal={deal} doc={null} onClose={() => setUpload(false)} onSaved={() => { setUpload(false); reload(); }} />}
    </div>
  );
}

/** ------------------------------------------------------------------ انطباق */

/** تبِ بندهای انطباق: وضعیت، شمارهٔ مجوز، اعتبار و یادداشتِ هر بند؛ افزودنِ بندِ دستی. */
export function ComplianceTab({ full, reload }: { full: Rec; reload: () => void }) {
  const { storeId, canWrite, bump } = useTrade();
  const refs = useRefs();
  const api = `${tradePath(storeId)}/deals/${full.deal.id}/compliance/`;
  const [edit, setEdit] = useState<Rec | "new" | null>(null);
  const fields: FieldSpec[] = [
    { key: "title", label: "عنوان", span: 2, required: true },
    { key: "kind", label: "نوع", type: "select", options: refs?.enums.compliance_kinds ?? [] },
    { key: "authority", label: "مرجع" },
    { key: "status", label: "وضعیت", type: "select", options: refs?.enums.compliance_statuses ?? [] },
    { key: "ref_no", label: "شمارهٔ مجوز/رهگیری", ltr: true },
    { key: "valid_until", label: "اعتبار تا", type: "date" },
    { key: "required", label: "الزامی", type: "check", placeholder: "الزامی است" },
    { key: "note", label: "یادداشت", span: 2 },
  ];
  const items: Rec[] = full.compliance;
  return (
    <Section title="چک‌لیستِ انطباق (مجوز، استاندارد، قرنطینه، غربالگری)" help="stage_screening" actions={canWrite && <Button size="sm" variant="secondary" type="button" onClick={() => setEdit("new")}>+ بندِ دستی</Button>}>
      <p className="mb-2 text-xs leading-6" style={{ color: "var(--text-3)" }}>
        بندهای الزامی پیش از بستنِ مرحلهٔ آخر باید «تأیید/دریافت شد» یا «مشمول نیست» باشند. بندها از شرایطِ پرونده (کالا، روشِ پرداخت، حمل) ساخته شده‌اند؛ مرجعِ رسمی را از متنِ جاریِ مقررات بخوانید.
      </p>
      {items.map((c) => (
        <div className="tr-row" key={c.id} data-compliance={c.key}>
          <div className="grow">
            <div className="title">{c.title} {c.required && <Badge tone="warn">الزامی</Badge>} {c.help_key && <HelpBtn k={c.help_key} />}</div>
            <Muted>{c.authority} {c.ref_no && <>— № <span dir="ltr">{c.ref_no}</span></>} {c.valid_until && <>— اعتبار تا <JDate v={c.valid_until} rel /></>}</Muted>
            {c.note && <div><Muted>{c.note}</Muted></div>}
          </div>
          <StatusBadge value={c.status} label={refs?.enums.compliance_statuses?.find((o) => o.value === c.status)?.label} />
          {canWrite && (
            <span className="flex flex-wrap items-center gap-1.5">
              <Select value={c.status} style={{ width: 150 }} aria-label="وضعیتِ بند" onChange={async (e) => { await patch(`${api}${c.id}/`, { status: e.target.value }); reload(); }}>
                {(refs?.enums.compliance_statuses ?? []).map((o) => (<option key={String(o.value)} value={String(o.value)}>{o.label}</option>))}
              </Select>
              <Button size="sm" variant="ghost" type="button" onClick={() => setEdit(c)}>ویرایش</Button>
              {!c.key && <ConfirmButton onConfirm={async () => { await del(`${api}${c.id}/`); reload(); }}>حذف</ConfirmButton>}
            </span>
          )}
        </div>
      ))}
      {items.length === 0 && <Muted>بندی ثبت نشده.</Muted>}
      {edit && (
        <RecordModal title={edit === "new" ? "بندِ تازه" : "ویرایشِ بند"} fields={fields} row={edit === "new" ? null : edit} seed={edit === "new" ? { kind: "other", status: "todo", required: true } : undefined}
          save={(b) => (edit === "new" ? post<Rec>(api, b) : patch<Rec>(`${api}${(edit as Rec).id}/`, b))} onClose={() => setEdit(null)} onSaved={() => { setEdit(null); reload(); bump(); }} />
      )}
    </Section>
  );
}

/** ------------------------------------------------------------------ محموله‌ها */

/** تبِ محموله‌های پرونده: فهرست + کارتِ جزئیات. */
export function ShipTab({ full, reload }: { full: Rec; reload: () => void }) {
  const { canWrite } = useTrade();
  const [open, setOpen] = useState<number | null>(null);
  const [create, setCreate] = useState(false);
  const rows: Rec[] = full.shipments.map((s: Rec) => ({ ...s, deal_number: full.deal.number }));
  return (
    <Section title="محموله‌ها" help="shipment_booking" actions={canWrite && <Button size="sm" type="button" onClick={() => setCreate(true)} data-testid="new-shipment">+ محمولهٔ تازه</Button>}>
      {rows.length === 0 && <Muted>محموله‌ای ثبت نشده. پس از رزروِ حمل، آن را بسازید تا ETA و مسیر را پیگیری کنید.</Muted>}
      {rows.length > 0 && <ShipmentRows rows={rows} showDeal={false} onOpen={(s) => setOpen(s.id)} />}
      {open && <div className="mt-4 rounded-2xl p-4" style={{ border: "1px solid var(--line)" }}><ShipmentCard id={open} onChanged={reload} onClose={() => setOpen(null)} /></div>}
      {create && <ShipmentModal dealId={full.deal.id} onClose={() => setCreate(false)} onSaved={(s) => { setCreate(false); reload(); setOpen(s.id); }} />}
    </Section>
  );
}

/** ------------------------------------------------------------------ پرداخت و L/C */

/** تبِ پرداخت‌ها، اعتبارِ اسنادی و تعهدِ ارزیِ پرونده. */
export function PayTab({ full, reload }: { full: Rec; reload: () => void }) {
  const deal: Rec = full.deal;
  const isLc = ["lc_sight", "lc_usance"].includes(deal.payment_method);
  return (
    <div className="space-y-4">
      <PaymentsPanel dealId={deal.id} />
      <Section title="اعتبارِ اسنادی (L/C)" help="doc_lc_copy">
        {!isLc && <div className="tr-note mb-2" data-tone="info">روشِ پرداختِ این پرونده L/C نیست؛ فقط اگر بخشی از معامله با اعتبار اسنادی است آن را بسازید.</div>}
        <LcEditor dealId={deal.id} onChanged={reload} />
      </Section>
      {deal.direction === "export" && <CommitmentsPanel dealId={deal.id} />}
    </div>
  );
}

/** ------------------------------------------------------------------ اظهارنامهٔ گمرکی */

/** مشخصاتِ فرمِ اظهارنامه. */
function customsFields(refs: Refs | null, deals?: Option[], brokers?: Option[], ships?: Option[]): FieldSpec[] {
  return [
    ...(deals ? ([{ key: "deal", label: "پرونده", type: "select", options: deals, required: true, span: 2 }] as FieldSpec[]) : []),
    { key: "procedure", label: "رویه", type: "select", options: refs?.enums.customs_procedures ?? [] },
    { key: "status", label: "وضعیت", type: "select", options: refs?.enums.customs_statuses ?? [] },
    { key: "declaration_no", label: "شمارهٔ اظهارنامه", ltr: true, help: "customs_declaration" },
    { key: "cotage_no", label: "کوتاژ", ltr: true },
    { key: "cotage_date", label: "تاریخِ کوتاژ", type: "date" },
    { key: "customs_office", label: "گمرک" },
    { key: "lane", label: "مسیر (سبز/زرد/قرمز)", type: "select", options: refs?.enums.customs_lanes ?? [], help: "customs_lane", empty: "— هنوز مشخص نیست —" },
    { key: "broker", label: "ترخیص‌کار", type: "select", options: brokers ?? [] },
    ...(ships ? ([{ key: "shipment", label: "محموله", type: "select", options: ships }] as FieldSpec[]) : []),
    { key: "hs_code", label: "کدِ HS", ltr: true, code: true },
    { key: "foreign_value", label: "ارزشِ ارزی", type: "number" },
    { key: "currency", label: "ارز", type: "select", options: currencyOptions(refs) },
    { key: "customs_value_irr", label: "ارزشِ گمرکی (ریال)", type: "number", unit: "ریال" },
    { key: "duty_irr", label: "حقوقِ گمرکی (ریال)", type: "number", unit: "ریال" },
    { key: "commercial_profit_irr", label: "سودِ بازرگانی (ریال)", type: "number", unit: "ریال" },
    { key: "vat_irr", label: "ارزش‌افزوده (ریال)", type: "number", unit: "ریال" },
    { key: "other_charges_irr", label: "سایرِ عوارض و هزینه‌ها (ریال)", type: "number", unit: "ریال" },
    { key: "lodged_on", label: "تاریخِ ثبت", type: "date" },
    { key: "released_on", label: "تاریخِ ترخیص/پروانه", type: "date" },
    { key: "exit_on", label: "تاریخِ خروج از مرز", type: "date" },
    { key: "notes", label: "یادداشت", type: "textarea", span: 2 },
  ];
}

/** پنلِ اظهارنامه‌های گمرکی؛ `dealId` ⇒ فقط همان پرونده. */
export function CustomsPanel({ dealId, shipments }: { dealId?: number; shipments?: Rec[] }) {
  const { storeId, canWrite, version, bump } = useTrade();
  const refs = useRefs();
  const api = tradePath(storeId);
  const deals = useLookup("deals");
  const brokers = useLookup("parties", { kind: "customs_broker" });
  const q = useLoad(() => get<{ results: Rec[] }>(`${api}/customs/`, { deal: dealId, limit: 300 }), [storeId, dealId, version]);
  const [edit, setEdit] = useState<Rec | "new" | null>(null);
  const rows = q.data?.results ?? [];
  const shipOpts = shipments?.map((s) => ({ value: s.id, label: s.number }));
  return (
    <Section title="اظهارنامه‌های گمرکی" help="customs_declaration" actions={canWrite && <Button size="sm" type="button" onClick={() => setEdit("new")} data-testid="new-customs">+ اظهارنامه</Button>}>
      <ErrorNote problem={q.error} />
      {rows.length === 0 && !q.loading && <Muted>اظهارنامه‌ای ثبت نشده. پس از ثبت در گمرک، شماره، مسیر (سبز/زرد/قرمز) و حقوقِ واقعی را اینجا نگه دارید تا با برآورد مقایسه شود.</Muted>}
      {rows.length > 0 && (
        <div className="overflow-x-auto">
          <table className="u-table" data-testid="customs-table">
            <thead><tr><th>پرونده</th><th>رویه</th><th>شمارهٔ اظهارنامه / کوتاژ</th><th>مسیر</th><th>جمعِ حقوق و عوارض (ریال)</th><th>وضعیت</th><th /></tr></thead>
            <tbody>
              {rows.map((c) => (
                <tr key={c.id}>
                  <td>{c.deal_number}</td>
                  <td>{refs?.enums.customs_procedures?.find((o) => o.value === c.procedure)?.label ?? c.procedure}</td>
                  <td dir="ltr" style={{ textAlign: "start" }}>{c.declaration_no || "—"} {c.cotage_no && <Muted>/ {c.cotage_no}</Muted>}</td>
                  <td>{c.lane ? <Badge tone={c.lane === "green" ? "ok" : c.lane === "yellow" ? "warn" : "bad"}>{refs?.enums.customs_lanes?.find((o) => o.value === c.lane)?.label}</Badge> : "—"}</td>
                  <td><Money v={c.total_charges_irr} max={0} strong /></td>
                  <td><StatusBadge value={c.status} label={refs?.enums.customs_statuses?.find((o) => o.value === c.status)?.label} /></td>
                  <td>{canWrite && <span className="flex justify-end gap-1.5"><Button size="sm" variant="ghost" type="button" onClick={() => setEdit(c)}>ویرایش</Button><ConfirmButton onConfirm={async () => { await del(`${api}/customs/${c.id}/`); q.reload(); bump(); }}>حذف</ConfirmButton></span>}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {edit && (
        <RecordModal
          title={edit === "new" ? "اظهارنامهٔ تازه" : "ویرایشِ اظهارنامه"}
          wide
          fields={customsFields(refs, dealId ? undefined : deals.options, brokers.options, shipOpts)}
          row={edit === "new" ? null : edit}
          seed={edit === "new" ? { status: "draft", procedure: "export_final", ...(dealId ? { deal: dealId } : {}) } : undefined}
          save={(b) => (edit === "new" ? post<Rec>(`${api}/customs/`, { ...b, ...(dealId ? { deal: dealId } : {}) }) : patch<Rec>(`${api}/customs/${(edit as Rec).id}/`, b))}
          onClose={() => setEdit(null)}
          onSaved={() => { setEdit(null); q.reload(); bump(); }}
        />
      )}
    </Section>
  );
}

/** تبِ اظهارنامهٔ پرونده. */
export function CustomsTab({ full }: { full: Rec }) {
  return <CustomsPanel dealId={full.deal.id} shipments={full.shipments} />;
}

/** ------------------------------------------------------------------ هزینه‌ها */

/** نمودارِ «برآورد در برابر واقعی» یک پرونده. */
export function VariancePanel({ dealId }: { dealId: number }) {
  const { storeId, version } = useTrade();
  const q = useLoad(() => get<Rec>(`${tradePath(storeId)}/deals/${dealId}/cost-variance/`), [storeId, dealId, version]);
  const v = q.data;
  return (
    <Section title="برآورد در برابر واقعی" help="cost_variance">
      <ErrorNote problem={q.error} />
      {v && v.categories?.length === 0 && <Muted>هنوز هزینه‌ای (برآوردی یا واقعی) ثبت نشده.</Muted>}
      {v && v.categories?.length > 0 && (
        <div className="overflow-x-auto">
          <table className="u-table" data-testid="variance-table">
            <thead><tr><th>دسته</th><th>برآورد (ریال)</th><th>واقعی (ریال)</th><th>اختلاف</th><th>٪</th></tr></thead>
            <tbody>
              {v.categories.map((c: Rec) => (
                <tr key={c.category}>
                  <td>{c.label}</td>
                  <td><Money v={c.estimate_irr} max={0} /></td>
                  <td><Money v={c.actual_irr} max={0} /></td>
                  <td style={{ color: Number(c.diff_irr) > 0 ? "var(--bad)" : Number(c.diff_irr) < 0 ? "var(--ok)" : undefined }}><Money v={c.diff_irr} max={0} /></td>
                  <td>{c.diff_pct === null || c.diff_pct === undefined ? "—" : `${money(c.diff_pct, 1)}٪`}</td>
                </tr>
              ))}
              <tr><td><b>جمع</b></td><td><Money v={v.totals?.estimate_irr} max={0} strong /></td><td><Money v={v.totals?.actual_irr} max={0} strong /></td><td><Money v={v.totals?.diff_irr} max={0} strong /></td><td>{v.totals?.diff_pct == null ? "—" : `${money(v.totals.diff_pct, 1)}٪`}</td></tr>
            </tbody>
          </table>
        </div>
      )}
      {v?.per_unit && Number(v.per_unit.actual_irr) > 0 && <div className="mt-2 text-sm" style={{ color: "var(--text-2)" }}>هر واحد: برآورد <Money v={v.per_unit.estimate_irr} max={0} /> ⇐ واقعی <Money v={v.per_unit.actual_irr} max={0} /> ریال</div>}
      {v && v.missing_rates > 0 && <div className="tr-note mt-2" data-tone="warn">برای {money(v.missing_rates, 0)} هزینه نرخِ ارز ثبت نشده و ریالِ آن صفر محاسبه شد؛ نرخ را در «ارز و تعهد» ثبت و «بازمحاسبه» را بزنید.</div>}
      <Muted>هر پرونده که می‌بندید، اختلافِ برآورد و واقعی درسِ پروندهٔ بعدی است.</Muted>
    </Section>
  );
}

/** تبِ هزینه‌ها: فهرستِ هزینه‌ها (برآوردی/واقعی)، افزودن، بازمحاسبه و نمودارِ اختلاف. */
export function CostsTab({ full }: { full: Rec }) {
  const { storeId, canWrite, version, bump } = useTrade();
  const refs = useRefs();
  const api = tradePath(storeId);
  const deal: Rec = full.deal;
  const q = useLoad(() => get<{ results: Rec[] }>(`${api}/costs/`, { deal: deal.id, limit: 300 }), [storeId, deal.id, version]);
  const [edit, setEdit] = useState<Rec | "new" | null>(null);
  const [msg, setMsg] = useState("");
  const rows = q.data?.results ?? [];
  const dealCur = deal.currency;
  const fields: FieldSpec[] = [
    { key: "category", label: "دسته", type: "select", options: refs?.enums.cost_categories ?? [], required: true },
    { key: "title", label: "شرح", required: true },
    { key: "amount", label: "مبلغ", type: "number", required: true },
    { key: "currency", label: "ارز", type: "select", options: currencyOptions(refs), required: true },
    { key: "rate_irr", label: "نرخِ ریالی (اختیاری)", type: "number", unit: "ریال", hint: "خالی = آخرین نرخِ ثبت‌شده؛ اگر نبود ریالِ این هزینه صفر می‌ماند (حدس زده نمی‌شود)." },
    { key: "is_estimate", label: "نوع", type: "check", placeholder: "این هزینه «برآوردی» است (نه پرداخت‌شده)" },
    { key: "paid_on", label: "تاریخِ پرداخت", type: "date" },
    { key: "reference", label: "مرجع/شمارهٔ فاکتور", ltr: true },
    { key: "note", label: "یادداشت", span: 2 },
  ];
  return (
    <div className="space-y-4">
      <Section
        title="هزینه‌های پرونده"
        help="deal_cost"
        actions={
          canWrite && (
            <>
              <Button size="sm" variant="secondary" type="button" onClick={async () => { const r = await post<Rec>(`${api}/costs/recalc/`, { deal: deal.id }); setMsg(`${money(r.updated, 0)} هزینه بازمحاسبه شد؛ ${money(r.still_missing, 0)} همچنان بی‌نرخ است.`); q.reload(); bump(); }}>بازمحاسبهٔ ریالی</Button>
              <Button size="sm" type="button" onClick={() => setEdit("new")} data-testid="new-cost">+ هزینه</Button>
            </>
          )
        }
      >
        {msg && <div className="tr-note mb-2" data-tone="info">{msg}</div>}
        {rows.length === 0 && !q.loading && <Muted>هزینه‌ای ثبت نشده. برآوردِ ماشین‌حساب را به‌صورتِ هزینهٔ «برآوردی» و فاکتورهای واقعی را «واقعی» ثبت کنید تا اختلاف دیده شود.</Muted>}
        {rows.length > 0 && (
          <div className="overflow-x-auto">
            <table className="u-table" data-testid="costs-table">
              <thead><tr><th>دسته</th><th>شرح</th><th>مبلغ</th><th>معادلِ ریالی</th><th>نوع</th><th /></tr></thead>
              <tbody>
                {rows.map((c) => (
                  <tr key={c.id}>
                    <td>{refs?.enums.cost_categories?.find((o) => o.value === c.category)?.label ?? c.category}</td>
                    <td>{c.title}</td>
                    <td><Money v={c.amount} cur={refs?.currencies.find((x) => x.id === c.currency)?.code ?? ""} /></td>
                    <td>{c.rate_missing ? <Badge tone="warn">بی‌نرخ</Badge> : <Money v={c.amount_irr} max={0} />}</td>
                    <td><Badge tone={c.is_estimate ? "info" : "ok"}>{c.is_estimate ? "برآوردی" : "واقعی"}</Badge></td>
                    <td>{canWrite && <span className="flex justify-end gap-1.5"><Button size="sm" variant="ghost" type="button" onClick={() => setEdit(c)}>ویرایش</Button><ConfirmButton onConfirm={async () => { await del(`${api}/costs/${c.id}/`); q.reload(); bump(); }}>حذف</ConfirmButton></span>}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {edit && (
          <RecordModal
            title={edit === "new" ? "هزینهٔ تازه" : "ویرایشِ هزینه"}
            fields={fields}
            row={edit === "new" ? null : edit}
            seed={edit === "new" ? { category: "other", is_estimate: false, currency: dealCur ?? "" } : undefined}
            save={(b) => (edit === "new" ? post<Rec>(`${api}/costs/`, { ...b, deal: deal.id }) : patch<Rec>(`${api}/costs/${(edit as Rec).id}/`, b))}
            onClose={() => setEdit(null)}
            onSaved={() => { setEdit(null); q.reload(); bump(); }}
          />
        )}
      </Section>
      <VariancePanel dealId={deal.id} />
    </div>
  );
}

/** ------------------------------------------------------------------ تاریخچه */

/** تبِ تاریخچه: هر تغییرِ پرونده با زمان و کاربر. */
export function EventsTab({ full }: { full: Rec }) {
  const events: Rec[] = full.events;
  return (
    <Section title="تاریخچهٔ پرونده">
      {events.length === 0 && <Muted>رویدادی ثبت نشده.</Muted>}
      {events.map((e) => (
        <div className="tr-row" key={e.id}>
          <div className="grow">
            <div className="title">{e.text}</div>
            <Muted>{e.user_name || "سیستم"} — <JDate v={String(e.at).slice(0, 10)} /> {String(e.at).slice(11, 16)}</Muted>
          </div>
        </div>
      ))}
      <Muted>(۵۰ رویدادِ آخر)</Muted>
    </Section>
  );
}
