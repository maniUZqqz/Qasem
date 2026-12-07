/**
 * صفحهٔ «کالاها و کدِ HS»: فهرستِ کالاهای تجاری (با وزن، حجم، هزینه و برچسب‌های انطباق)، مرورگر و جست‌وجوی
 * کدِ HS، و تعرفه‌هایی که خودتان از منبعِ رسمی ثبت کرده‌اید (با نشانِ کهنگی و اطمینان).
 * نمادهای اصلی: default ProductsPage()، ProductsTab()، TariffsTab().
 * وابسته به: features/trade/{api,context,forms,ui,format,HsBrowser}.
 * استفاده می‌شود در: features/trade/routes.tsx.
 * API: products/، products/<id>/، tariffs/ (+ lookup/)، سراسری hs/*.
 */

import { useState } from "react";
import { useSearchParams } from "react-router-dom";

import { cleanCodeInput } from "../../components/numberInput";
import { Badge, Button, Card, EmptyState, Input } from "../../components/ui";
import { del, get, patch, post, problemOf, tradePath, useLoad, type Problem, type Rec } from "./api";
import { countryOptions, currencyOptions, useRefs, useTrade } from "./context";
import { daysFromToday } from "./dates";
import { RecordModal, type FieldSpec } from "./forms";
import { money } from "./format";
import HsBrowser, { HsField } from "./HsBrowser";
import { ConfidenceBadge, ConfirmButton, ErrorNote, HelpBtn, JDate, Money, Muted, PageHelp, Section, Tabs } from "./ui";

/** تبِ کالاها. */
function ProductsTab() {
  const { storeId, canWrite, version, bump } = useTrade();
  const refs = useRefs();
  const api = tradePath(storeId);
  const [q, setQ] = useState("");
  const [edit, setEdit] = useState<Rec | "new" | null>(null);
  const [err, setErr] = useState<Problem | null>(null);
  const list = useLoad(() => get<{ results: Rec[] }>(`${api}/products/`, { q, limit: 300 }), [storeId, q, version]);
  const rows = list.data?.results ?? [];
  const fields: FieldSpec[] = [
    { key: "name_fa", label: "نامِ کالا (فارسی)" },
    { key: "name_en", label: "Product name (English)", ltr: true, hint: "دست‌کم یکی از دو نام لازم است." },
    { key: "sku", label: "کدِ کالا (SKU)", ltr: true },
    { key: "hs_code", label: "کدِ HS", help: "field_hs_code", render: ({ value, set }) => <HsField value={value} onChange={set} />, hint: "برای صادرات و واردات الزامی است؛ با «پیدا کردنِ کد» از نامِ کالا بجویید." },
    { key: "description_en", label: "Description (English، روی فاکتور)", type: "textarea", ltr: true, span: 2 },
    { key: "unit", label: "یکا", placeholder: "pcs, kg, m, set" },
    { key: "pack_qty", label: "تعداد در هر کارتن/بسته", type: "number" },
    { key: "net_weight_kg", label: "وزنِ خالصِ هر واحد (کیلو)", type: "number" },
    { key: "gross_weight_kg", label: "وزنِ ناخالصِ هر واحد با بسته‌بندی (کیلو)", type: "number" },
    { key: "volume_cbm", label: "حجمِ هر واحد با بسته‌بندی (مترمکعب)", type: "number", hint: "برای محاسبهٔ کانتینر." },
    { key: "origin_country", label: "کشورِ سازنده", type: "select", options: countryOptions(refs) },
    { key: "cost_irr", label: "هزینهٔ تمام‌شدهٔ کارخانه (ریال)", type: "number", unit: "ریال", hint: "برای ماشین‌حسابِ قیمتِ صادراتی." },
    { key: "list_price", label: "قیمتِ فهرست (هر واحد)", type: "number" },
    { key: "price_currency", label: "ارزِ قیمتِ فهرست", type: "select", options: currencyOptions(refs) },
    { key: "moq", label: "حداقلِ سفارش", type: "number" },
    { key: "lead_time_days", label: "زمانِ تحویل (روز)", type: "number", decimals: false },
    { key: "compliance_tags", label: "برچسب‌های انطباق (مجوز و استاندارد)", type: "multi", options: refs?.enums.product_tags ?? [], span: 2, hint: "هر برچسب کارها و سندهای مربوط را به پرونده‌ها اضافه می‌کند؛ مثلاً «استانداردِ اجباری» ⇒ گواهیِ استاندارد." },
    { key: "is_active", label: "فعال", type: "check", placeholder: "این کالا فعال است" },
    { key: "notes", label: "یادداشت", type: "textarea", span: 2 },
  ];
  return (
    <div className="space-y-4">
      <Card>
        <div className="tr-filters">
          <Input placeholder="جست‌وجو (نام، SKU، کدِ HS)" value={q} onChange={(e) => setQ(e.target.value)} data-testid="products-q" />
          {canWrite && <div className="tr-fixed"><Button type="button" onClick={() => setEdit("new")} data-testid="new-product">+ کالای تازه</Button></div>}
        </div>
      </Card>
      <ErrorNote problem={list.error ?? err} />
      {rows.length === 0 && !list.loading && <Card><EmptyState icon="box" title="کالایی ثبت نشده" description="کالاهایی را که می‌فروشید یا می‌خرید با کدِ HS و وزن ثبت کنید تا در پرونده‌ها و ماشین‌حساب‌ها از آن‌ها استفاده شود." /></Card>}
      {rows.length > 0 && (
        <Card padded={false}>
          <div className="overflow-x-auto">
            <table className="u-table" data-testid="products-table">
              <thead><tr><th>کالا</th><th>HS</th><th>یکا</th><th>وزن ناخالص</th><th>حجم</th><th>هزینهٔ کارخانه</th><th>برچسب‌ها</th><th /></tr></thead>
              <tbody>
                {rows.map((p) => (
                  <tr key={p.id} style={p.is_active ? undefined : { opacity: 0.55 }}>
                    <td><b>{p.name_fa || p.name_en}</b>{p.name_fa && p.name_en && <div dir="ltr" style={{ textAlign: "start" }}><Muted>{p.name_en}</Muted></div>}{p.sku && <Muted> № {p.sku}</Muted>}</td>
                    <td dir="ltr" style={{ textAlign: "start" }}><b>{p.hs_code || "—"}</b>{p.heading_name && <div><Muted>{p.heading_name}</Muted></div>}</td>
                    <td>{p.unit}</td>
                    <td><Money v={p.gross_weight_kg} max={3} /></td>
                    <td><Money v={p.volume_cbm} max={4} /></td>
                    <td>{p.cost_irr ? <Money v={p.cost_irr} cur="IRR" max={0} /> : "—"}</td>
                    <td>{(p.compliance_tags ?? []).map((t: string) => (<Badge key={t} tone="warn">{refs?.enums.product_tags?.find((o) => o.value === t)?.label ?? t}</Badge>))}</td>
                    <td>{canWrite && <span className="flex justify-end gap-1.5"><Button size="sm" variant="ghost" type="button" onClick={() => setEdit(p)}>ویرایش</Button><ConfirmButton onConfirm={async () => { try { await del(`${api}/products/${p.id}/`); list.reload(); bump(); } catch (e) { setErr(problemOf(e)); } }}>حذف</ConfirmButton></span>}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}
      {edit && (
        <RecordModal
          title={edit === "new" ? "کالای تازه" : "ویرایشِ کالا"}
          wide
          fields={fields}
          row={edit === "new" ? null : edit}
          seed={edit === "new" ? { unit: "pcs", pack_qty: "1", is_active: true } : undefined}
          save={(b) => (edit === "new" ? post<Rec>(`${api}/products/`, b) : patch<Rec>(`${api}/products/${(edit as Rec).id}/`, b))}
          onClose={() => setEdit(null)}
          onSaved={() => { setEdit(null); list.reload(); bump(); }}
        />
      )}
    </div>
  );
}

/** تبِ تعرفه‌ها: فهرست، جست‌وجوی «بلندترین پیشوندِ ثبت‌شده برای یک کد» و ثبت/ویرایش. */
function TariffsTab() {
  const { storeId, canWrite, version, bump } = useTrade();
  const refs = useRefs();
  const api = tradePath(storeId);
  const list = useLoad(() => get<{ results: Rec[] }>(`${api}/tariffs/`, { limit: 300 }), [storeId, version]);
  const [hs, setHs] = useState("");
  const [look, setLook] = useState<Rec | null>(null);
  const [edit, setEdit] = useState<Rec | "new" | null>(null);
  const rows = list.data?.results ?? [];
  const fields: FieldSpec[] = [
    { key: "hs_prefix", label: "پیشوندِ HS", ltr: true, code: true, required: true, hint: "۴ تا ۱۰ رقم؛ بلندترین پیشوند اولویت دارد." },
    { key: "country", label: "کشور (خالی = واردات به ایران)", type: "select", options: countryOptions(refs), empty: "ایران (واردات)" },
    { key: "title_fa", label: "شرح", span: 2 },
    { key: "customs_duty_pct", label: "حقوقِ گمرکی ٪", type: "number" },
    { key: "commercial_profit_pct", label: "سودِ بازرگانی ٪", type: "number" },
    { key: "vat_pct", label: "ارزش‌افزوده ٪ (خالی = پیش‌فرض)", type: "number" },
    { key: "source", label: "منبع (کجا خواندید؟)", span: 2, hint: "مثلاً «تعرفهٔ گمرک ۱۴۰۵، ردیفِ ...»؛ بدونِ منبع نرخ بی‌ارزش است." },
    { key: "last_checked", label: "آخرین بررسی", type: "date" },
    { key: "confidence", label: "اطمینان", type: "select", options: [{ value: "official", label: "منبعِ رسمی" }, { value: "secondary", label: "منبعِ ثانویه" }, { value: "guess", label: "حدس" }] },
    { key: "note", label: "یادداشت", span: 2 },
  ];
  return (
    <div className="space-y-4">
      <Section title="تعرفهٔ یک کد را بجویید" help="field_hs_code">
        <div className="flex flex-wrap gap-2">
          <Input dir="ltr" style={{ maxWidth: 220, textAlign: "right" }} placeholder="8424.82.00" value={hs} onChange={(e) => setHs(cleanCodeInput(e.target.value))} inputMode="decimal" data-testid="tariff-hs" />
          <Button type="button" variant="secondary" onClick={async () => setLook(await get<Rec>(`${api}/tariffs/lookup/`, { hs }))} disabled={!hs.trim()}>جست‌وجو</Button>
        </div>
        {look && (
          <div className="mt-3 text-sm" data-testid="tariff-lookup">
            {look.found ? (
              <div className="tr-note" data-tone={look.stale ? "warn" : "ok"}>
                پیشوندِ {look.tariff.hs_prefix}: حقوق {money(look.tariff.customs_duty_pct)}٪ + سودِ بازرگانی {money(look.tariff.commercial_profit_pct)}٪ {look.tariff.vat_pct != null && <>+ ارزش‌افزوده {money(look.tariff.vat_pct)}٪</>}
                {look.stale && <div>⚠ بیش از ۹۰ روز از آخرین بررسی گذشته؛ دوباره با تعرفهٔ جاری تطبیق دهید.</div>}
              </div>
            ) : (<div className="tr-note" data-tone="info">{look.message || "برای این کد تعرفه‌ای ثبت نکرده‌اید."}</div>)}
          </div>
        )}
      </Section>
      <Section title="تعرفه‌های ثبت‌شدهٔ شما" actions={canWrite && <Button size="sm" type="button" onClick={() => setEdit("new")} data-testid="new-tariff">+ تعرفه</Button>}>
        <p className="mb-2 text-xs leading-6" style={{ color: "var(--text-3)" }}>برنامه هیچ نرخِ تعرفه‌ای از خودش ندارد (نرخ‌ها مدام عوض می‌شوند). نرخ را از منبعِ رسمی بخوانید، اینجا با منبع و تاریخ ثبت کنید؛ ماشین‌حسابِ واردات از همین‌ها حقوقِ هر کالا را پر می‌کند.</p>
        {rows.length === 0 && !list.loading && <Muted>تعرفه‌ای ثبت نشده است.</Muted>}
        {rows.length > 0 && (
          <div className="overflow-x-auto">
            <table className="u-table">
              <thead><tr><th>پیشوند HS</th><th>شرح</th><th>حقوق ٪</th><th>سود بازرگانی ٪</th><th>ارزش‌افزوده ٪</th><th>منبع و بررسی</th><th /></tr></thead>
              <tbody>
                {rows.map((t) => {
                  const age = daysFromToday(t.last_checked);
                  const stale = age === null || age < -90;
                  return (
                    <tr key={t.id}>
                      <td dir="ltr" style={{ textAlign: "start" }}><b>{t.hs_prefix}</b></td>
                      <td>{t.title_fa}</td>
                      <td className="u-num">{money(t.customs_duty_pct)}</td>
                      <td className="u-num">{money(t.commercial_profit_pct)}</td>
                      <td className="u-num">{t.vat_pct == null ? "پیش‌فرض" : money(t.vat_pct)}</td>
                      <td><ConfidenceBadge c={t.confidence} /> {stale && <Badge tone="warn">کهنه</Badge>}<div><Muted>{t.source} — <JDate v={t.last_checked} /></Muted></div></td>
                      <td>{canWrite && <span className="flex justify-end gap-1.5"><Button size="sm" variant="ghost" type="button" onClick={() => setEdit(t)}>ویرایش</Button><ConfirmButton onConfirm={async () => { await del(`${api}/tariffs/${t.id}/`); list.reload(); bump(); }}>حذف</ConfirmButton></span>}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </Section>
      {edit && (
        <RecordModal
          title={edit === "new" ? "تعرفهٔ تازه" : "ویرایشِ تعرفه"}
          fields={fields}
          row={edit === "new" ? null : edit}
          seed={edit === "new" ? { confidence: "secondary" } : undefined}
          save={(b) => (edit === "new" ? post<Rec>(`${api}/tariffs/`, b) : patch<Rec>(`${api}/tariffs/${(edit as Rec).id}/`, b))}
          onClose={() => setEdit(null)}
          onSaved={() => { setEdit(null); list.reload(); bump(); }}
        />
      )}
    </div>
  );
}

/** صفحهٔ کالا و HS با زبانه‌های کالاها، مرورگرِ HS و تعرفه‌ها. */
export default function ProductsPage() {
  const [sp, setSp] = useSearchParams();
  const tab = sp.get("tab") || "products";
  return (
    <div className="space-y-4">
      <PageHelp
        id="products"
        what="کالاهای تجاریِ شما با کدِ HS (شناسهٔ جهانیِ کالا در گمرک)، وزن و حجم. کدِ HS تعیین می‌کند حقوقِ گمرکی چقدر است و چه مجوزهایی لازم است؛ پس از اشتباه در آن بپرهیزید."
        steps={["کالا را با نام، کدِ HS، وزن و حجمِ هر واحد ثبت کنید.", "اگر کدِ HS را نمی‌دانید «پیدا کردنِ کد» را بزنید و از نامِ کالا بجویید.", "تعرفهٔ جاری را از منبعِ رسمی بخوانید و در زبانهٔ «تعرفه‌ها» با منبع و تاریخ ثبت کنید."]}
        tip="کالای حساس یا دومنظوره را با برچسبِ انطباق علامت بزنید تا برنامه کارهای اضافه (مجوز، استاندارد، قرنطینه) را در پرونده بگذارد."
        lesson="l09-find-hs"
      />
      <Tabs value={tab} onChange={(k) => setSp({ tab: k }, { replace: true })} tabs={[{ key: "products", label: "کالاها" }, { key: "hs", label: "مرورگر و جست‌وجوی HS" }, { key: "tariffs", label: "تعرفه‌ها" }]} />
      {tab === "products" && <ProductsTab />}
      {tab === "hs" && <Section title="کدِ HS را پیدا کنید" help="field_hs_code"><HsBrowser /></Section>}
      {tab === "tariffs" && <TariffsTab />}
    </div>
  );
}
