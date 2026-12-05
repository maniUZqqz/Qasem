/**
 * ماشین‌حسابِ «قیمتِ صادراتی»: از هزینهٔ تمام‌شدهٔ هر واحد و حاشیهٔ سود تا قیمتِ EXW، FCA، FOB، CFR، CIF،
 * CIP و DAP به ارز؛ همراه با سودِ ریالی، تعهدِ ارزیِ ناشی از فروش و یادداشت‌های هر قاعده.
 * نمادهای اصلی: default ExportPriceCalc().
 * وابسته به: features/trade/{calcParts,context,forms,ui,format,api}.
 * استفاده می‌شود در: CalcPage.tsx و تبِ «محاسبه»ی صفحهٔ پروندهٔ صادرات (با `initial` و `dealId`).
 * API: POST calc/export-price/.
 */

import { useEffect, useState } from "react";

import { Button, Card, Select } from "../../components/ui";
import { type Rec } from "./api";
import { BigResult, CalcError, CalcNotes, NumInput, RowsEditor, SaveEstimate, useCalc } from "./calcParts";
import { useRefs } from "./context";
import { Fld } from "./forms";
import { money } from "./format";
import { HelpBtn, Money, Muted, Section } from "./ui";

/** مقدارِ اولیه از پروندهٔ صادرات. */
export type ExportInitial = { currency?: string; incoterm?: string; qty?: string; fx_rate?: string };

/** ماشین‌حسابِ قیمتِ صادراتی. */
export default function ExportPriceCalc({ initial, dealId }: { initial?: ExportInitial; dealId?: number }) {
  const refs = useRefs();
  const calc = useCalc("export-price");
  const [f, setF] = useState<Rec>({
    currency: initial?.currency ?? "USD", fx_rate: initial?.fx_rate ?? "", qty: initial?.qty ?? "1", unit_cost_irr: "", margin_pct: "20", margin_mode: "markup",
    origin_inland_irr: "", export_clearance_irr: "", origin_port_irr: "", freight: "", insurance: "", insurance_rate_pct: "", dest_port: "", dest_inland: "", unloading: "",
    bank_charges_pct: "", commission_pct: "", incentive_irr: "",
  });
  const [others, setOthers] = useState<Rec[]>([]);
  // تغییرِ یک فیلدِ فرم در state (کلید، مقدار)
  const set = (k: string, v: unknown) => setF((s) => ({ ...s, [k]: v }));
  useEffect(() => {
    if (initial?.currency) set("currency", initial.currency);
    if (initial?.qty) set("qty", initial.qty);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [JSON.stringify(initial)]);
  // بدنهٔ درخواست از روی state (سطرها، عوارض و هزینه‌های محلی؛ `extra` برای ذخیرهٔ برآورد)
  const body = (extra?: Rec): Rec => ({ ...f, other_costs_irr: others.filter((o) => o.amount), ...(extra ?? {}) });
  const r = calc.result;
  const order = ["EXW", "FCA", "FOB", "CFR", "CIF", "CIP", "DAP"];

  return (
    <div className="space-y-4">
      <Section title="۱) هزینه و سود" help="calc_export_price">
        <div className="tr-form-grid">
          <Fld label="ارزِ فروش">
            <Select value={f.currency} onChange={(e) => set("currency", e.target.value)} data-field="currency">
              {(refs?.currencies ?? []).filter((c) => c.code !== "IRR").map((c) => (
                <option key={c.code} value={c.code}>
                  {c.code} — {c.name_fa}
                </option>
              ))}
            </Select>
          </Fld>
          <NumInput label="نرخِ ارز (ریال به ازای هر واحد)" value={f.fx_rate} onChange={(v) => set("fx_rate", v)} unit="ریال" hint="خالی = آخرین نرخِ ثبت‌شده." />
          <NumInput label="تعدادِ کل" value={f.qty} onChange={(v) => set("qty", v)} />
          <NumInput label="هزینهٔ تمام‌شدهٔ هر واحد (ریال)" value={f.unit_cost_irr} onChange={(v) => set("unit_cost_irr", v)} unit="ریال" hint="از حسابداریِ تولید؛ قیمتِ واقعاً تمام‌شده، نه قیمتِ فروشِ داخلی." />
          <NumInput label="حاشیهٔ سود ٪" value={f.margin_pct} onChange={(v) => set("margin_pct", v)} />
          <Fld label="روشِ حاشیهٔ سود">
            <Select value={f.margin_mode} onChange={(e) => set("margin_mode", e.target.value)}>
              <option value="markup">٪ روی هزینه (Markup)</option>
              <option value="margin">٪ روی قیمتِ فروش (Margin)</option>
            </Select>
          </Fld>
        </div>
      </Section>

      <Section title="۲) هزینه‌های ریالیِ کل (تا بارگیری)">
        <div className="tr-form-grid">
          <NumInput label="حملِ داخلی تا مرز/بندر" value={f.origin_inland_irr} onChange={(v) => set("origin_inland_irr", v)} unit="ریال" />
          <NumInput label="ترخیصِ صادراتی" value={f.export_clearance_irr} onChange={(v) => set("export_clearance_irr", v)} unit="ریال" />
          <NumInput label="هزینهٔ بندر/ترمینالِ مبدأ" value={f.origin_port_irr} onChange={(v) => set("origin_port_irr", v)} unit="ریال" />
        </div>
        <div className="mt-3">
          <div className="mb-1 text-sm font-medium" style={{ color: "var(--text-2)" }}>سایرِ هزینه‌های ریالی (بسته‌بندی ویژه، آزمون، گواهی …)</div>
          <RowsEditor rows={others} onChange={setOthers} empty={{ name: "", amount: "" }} addLabel="افزودنِ هزینه" cols={[{ key: "name", label: "شرح" }, { key: "amount", label: "مبلغ (ریال)", type: "num", width: 160 }]} />
        </div>
      </Section>

      <Section title="۳) هزینه‌های ارزیِ کل و کارمزدها" help="field_incoterm">
        <p className="mb-2 text-xs leading-6" style={{ color: "var(--text-3)" }}>
          کرایه و هزینه‌های مقصد را از استعلامِ فورواردر بنویسید. اگر فقط نرخِ بیمه را می‌دانید، «نرخِ بیمه ٪» را پر کنید؛ برنامه قیمتِ CIF را درست (روی ۱۱۰٪ ارزش) حساب می‌کند.
        </p>
        <div className="tr-form-grid">
          <NumInput label="کرایهٔ حملِ اصلی" value={f.freight} onChange={(v) => set("freight", v)} unit={f.currency} />
          <NumInput label="بیمه (مبلغِ ثابت)" value={f.insurance} onChange={(v) => set("insurance", v)} unit={f.currency} />
          <NumInput label="نرخِ بیمه ٪" value={f.insurance_rate_pct} onChange={(v) => set("insurance_rate_pct", v)} />
          <NumInput label="هزینهٔ بندرِ مقصد" value={f.dest_port} onChange={(v) => set("dest_port", v)} unit={f.currency} />
          <NumInput label="حملِ داخلیِ مقصد" value={f.dest_inland} onChange={(v) => set("dest_inland", v)} unit={f.currency} />
          <NumInput label="تخلیه" value={f.unloading} onChange={(v) => set("unloading", v)} unit={f.currency} />
          <NumInput label="کارمزدِ بانکی ٪ از فاکتور" value={f.bank_charges_pct} onChange={(v) => set("bank_charges_pct", v)} />
          <NumInput label="کمیسیونِ نماینده ٪ از فاکتور" value={f.commission_pct} onChange={(v) => set("commission_pct", v)} />
          <NumInput label="مشوقِ صادراتیِ ثبت‌شده (ریال، فقط نمایش)" value={f.incentive_irr} onChange={(v) => set("incentive_irr", v)} unit="ریال" help="export_incentives" />
        </div>
      </Section>

      <div className="flex flex-wrap items-center gap-3">
        <Button type="button" onClick={() => calc.run(body())} disabled={calc.busy} data-testid="calc-run">
          {calc.busy ? "در حالِ محاسبه…" : "محاسبهٔ قیمتِ صادراتی"}
        </Button>
        <SaveEstimate canRun={!!r} onSave={(title) => calc.run(body({ save_title: title, ...(dealId ? { deal: dealId } : {}) }))} />
      </div>
      <CalcError problem={calc.problem} />

      {r && (
        <Card>
          <div data-testid="calc-result" className="space-y-4">
            <div className="tr-cards">
              <BigResult title={`قیمتِ FOB (کلِ سفارش)`} sub={r.terms?.FOB ? `هر واحد: ${money(r.terms.FOB.unit_foreign)} ${f.currency}` : undefined}>
                <Money v={r.terms?.FOB?.foreign} cur={f.currency} />
              </BigResult>
              <BigResult title="سودِ ریالی">
                <Money v={r.profit_irr} cur="IRR" max={0} />
              </BigResult>
              <BigResult title="سود نسبت به هزینه" sub={`و ${money(r.margin_pct_of_price, 1)}٪ از قیمتِ فروش`}>
                {money(r.profit_pct_of_cost, 1)}٪
              </BigResult>
              <BigResult title="تعهدِ ارزی (مبلغی که باید به کشور برگردد)" sub="برابر با ارزشِ FOB؛ در «ارز و تعهد» ثبت و رفع می‌شود">
                <Money v={r.fx_commitment_foreign} cur={f.currency} />
              </BigResult>
            </div>
            <div>
              <h3 className="mb-2 text-sm font-extrabold" style={{ color: "var(--text)" }}>
                قیمت به تفکیکِ شرطِ تحویل <HelpBtn k="field_incoterm" />
              </h3>
              <div className="overflow-x-auto">
                <table className="u-table" data-testid="terms-table">
                  <thead>
                    <tr>
                      <th>شرط</th><th>جمعِ کل ({f.currency})</th><th>هر واحد</th><th>معادلِ ریالی</th><th>سود (ریال)</th>
                    </tr>
                  </thead>
                  <tbody>
                    {order.filter((t) => r.terms?.[t]).map((t) => (
                      <tr key={t}>
                        <td><b>{t}</b></td>
                        <td><Money v={r.terms[t].foreign} strong /></td>
                        <td><Money v={r.terms[t].unit_foreign} /></td>
                        <td><Money v={r.terms[t].irr} max={0} /></td>
                        <td><Money v={r.terms[t].profit_irr} max={0} /></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <Muted>هر ردیف طوری حساب شده که پس از همهٔ هزینه‌ها، کارمزدها و بیمه دقیقاً همان سودِ خواسته بماند.</Muted>
            </div>
            <div className="text-sm" style={{ color: "var(--text-2)" }}>
              قیمتِ EXW (کارخانه): <Money v={r.exw_irr} cur="IRR" max={0} /> — هزینهٔ پایه: <Money v={r.base_cost_irr} cur="IRR" max={0} />
              {Number(r.incentive_irr) > 0 && (
                <> — سود با مشوق: <Money v={r.profit_with_incentive_irr} cur="IRR" max={0} /></>
              )}
            </div>
            <CalcNotes result={r} />
          </div>
        </Card>
      )}
    </div>
  );
}
