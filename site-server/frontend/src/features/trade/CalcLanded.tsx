/**
 * ماشین‌حسابِ «بهای تمام‌شدهٔ واردات» (Landed cost): از قیمتِ فروشنده تا قیمتِ تمام‌شدهٔ کالا در انبارِ ما با
 * ارزشِ گمرکی، حقوقِ ورودی، عوارض، ارزش‌افزوده و هزینه‌های محلی؛ با ریزِ هر جزء و سهمِ آن.
 * نمادهای اصلی: default LandedCostCalc().
 * وابسته به: features/trade/{calcParts,context,forms,ui,format,api}.
 * استفاده می‌شود در: CalcPage.tsx و تبِ «محاسبه»ی صفحهٔ پروندهٔ واردات (با `initial` و `dealId`).
 * API: POST calc/landed-cost/ (با save_title + deal برای ذخیره).
 */

import { useEffect, useMemo, useState } from "react";

import { Button, Card, Select } from "../../components/ui";
import { type Rec } from "./api";
import { BigResult, Breakdown, CalcError, CalcNotes, NumInput, RowsEditor, SaveEstimate, useCalc } from "./calcParts";
import { useRefs } from "./context";
import { Fld } from "./forms";
import { money, rialToToman } from "./format";
import { HelpBtn, Money, Muted, Section } from "./ui";

/** مقدارِ اولیه‌ای که پروندهٔ واردات به ماشین‌حساب می‌دهد. */
export type LandedInitial = { currency?: string; incoterm?: string; fx_rate_pay?: string; lines?: Rec[]; vat_pct?: string };

const EMPTY_LINE = { name: "", qty: "", unit: "", unit_price: "", weight_kg: "", hs_code: "", customs_duty_pct: "", commercial_profit_pct: "" };

/** ماشین‌حسابِ بهای تمام‌شدهٔ واردات؛ `dealId` یعنی برآوردِ ذخیره‌شده به آن پرونده وصل شود. */
export default function LandedCostCalc({ initial, dealId }: { initial?: LandedInitial; dealId?: number }) {
  const refs = useRefs();
  const calc = useCalc("landed-cost");
  const [f, setF] = useState<Rec>({
    currency: initial?.currency ?? "USD",
    incoterm: initial?.incoterm ?? "FOB",
    fx_rate_pay: initial?.fx_rate_pay ?? "",
    fx_rate_customs: "",
    origin_inland: "", export_clearance: "", origin_port: "", freight: "", insurance: "",
    customs_duty_pct: "", commercial_profit_pct: "", vat_pct: initial?.vat_pct ?? "", vat_exempt: false, vat_recoverable: true,
    other_customs_additions: "", allocation: "value",
  });
  const [lines, setLines] = useState<Rec[]>(initial?.lines?.length ? initial.lines : [{ ...EMPTY_LINE }]);
  const [levies, setLevies] = useState<Rec[]>([]);
  const [local, setLocal] = useState<Rec[]>([]);
  // تغییرِ یک فیلدِ فرم در state (کلید، مقدار)
  const set = (k: string, v: unknown) => setF((s) => ({ ...s, [k]: v }));

  useEffect(() => {
    if (initial?.lines?.length) setLines(initial.lines);
    if (initial?.currency) set("currency", initial.currency);
    if (initial?.incoterm) set("incoterm", initial.incoterm);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [JSON.stringify(initial)]);

  const inc = useMemo(() => refs?.incoterms.find((i) => i.code === f.incoterm), [refs, f.incoterm]);
  // بدنهٔ درخواست از روی state (سطرها، عوارض و هزینه‌های محلی؛ `extra` برای ذخیرهٔ برآورد)
  const body = (extra?: Rec): Rec => ({ ...f, lines, levies: levies.filter((l) => l.name || l.pct || l.amount), local_costs: local.filter((l) => l.name || l.amount), ...(extra ?? {}) });
  const r = calc.result;

  return (
    <div className="space-y-4">
      <Section title="۱) قیمتِ کالا و نرخِ ارز" help="calc_landed_cost">
        <div className="tr-form-grid">
          <Fld label="ارزِ فاکتورِ فروشنده">
            <Select value={f.currency} onChange={(e) => set("currency", e.target.value)} data-field="currency">
              {(refs?.currencies ?? []).filter((c) => c.code !== "IRR").map((c) => (
                <option key={c.code} value={c.code}>
                  {c.code} — {c.name_fa}
                </option>
              ))}
            </Select>
          </Fld>
          <Fld label="شرطِ تحویل (اینکوترمز)" help="field_incoterm" hint={inc?.summary_fa}>
            <Select value={f.incoterm} onChange={(e) => set("incoterm", e.target.value)} data-field="incoterm">
              {(refs?.incoterms ?? []).map((i) => (
                <option key={i.code} value={i.code}>
                  {i.code} — {i.name_fa}
                </option>
              ))}
            </Select>
          </Fld>
          <NumInput label="نرخِ ارزِ پرداخت (ریال به ازای هر واحد)" value={f.fx_rate_pay} onChange={(v) => set("fx_rate_pay", v)} unit="ریال" hint="خالی بگذارید تا آخرین نرخِ ثبت‌شده در «ارز و تعهد» برداشته شود." />
          <NumInput label="نرخِ مبنای گمرک (اختیاری)" value={f.fx_rate_customs} onChange={(v) => set("fx_rate_customs", v)} unit="ریال" hint="اگر گمرک با نرخی غیر از نرخِ پرداخت ارزش‌گذاری می‌کند." />
        </div>
      </Section>

      <Section title="۲) کالاها" help="field_hs_code">
        <RowsEditor
          rows={lines}
          onChange={setLines}
          min={1}
          empty={EMPTY_LINE}
          addLabel="افزودنِ کالا"
          cols={[
            { key: "name", label: "نام", width: 150 },
            { key: "hs_code", label: "کدِ HS", ltr: true, width: 100 },
            { key: "qty", label: "تعداد", type: "num", width: 100 },
            { key: "unit", label: "واحد", width: 70 },
            { key: "unit_price", label: "قیمتِ واحد (ارز)", type: "num", width: 120 },
            { key: "weight_kg", label: "وزن (کیلو)", type: "num", width: 100 },
            { key: "customs_duty_pct", label: "حقوق ٪", type: "num", width: 80 },
            { key: "commercial_profit_pct", label: "سود بازرگانی ٪", type: "num", width: 90 },
          ]}
        />
        <Muted>اگر کدِ HS را در «کالا و HS ← تعرفه‌ها» ثبت کرده باشید، درصدها خودکار پر می‌شوند.</Muted>
      </Section>

      <Section title="۳) هزینه‌هایی که خودمان جدا می‌پردازیم (به ارز)" help="calc_landed_cost">
        <p className="mb-2 text-xs leading-6" style={{ color: "var(--text-3)" }}>
          فقط هزینه‌هایی را بنویسید که در قیمتِ فروشنده نیست: در FOB کرایه و بیمه با ماست؛ در CIF هر دو در قیمت است و نوشتنشان بی‌اثر است (برنامه هشدار می‌دهد).
        </p>
        <div className="tr-form-grid">
          <NumInput label="حملِ داخلیِ مبدأ" value={f.origin_inland} onChange={(v) => set("origin_inland", v)} unit={f.currency} />
          <NumInput label="ترخیصِ صادراتیِ مبدأ" value={f.export_clearance} onChange={(v) => set("export_clearance", v)} unit={f.currency} />
          <NumInput label="هزینهٔ بندرِ مبدأ (THC)" value={f.origin_port} onChange={(v) => set("origin_port", v)} unit={f.currency} />
          <NumInput label="کرایهٔ حملِ اصلی" value={f.freight} onChange={(v) => set("freight", v)} unit={f.currency} />
          <NumInput label="بیمهٔ باربری" value={f.insurance} onChange={(v) => set("insurance", v)} unit={f.currency} />
          <NumInput label="سایرِ افزوده‌های ارزشِ گمرکی" value={f.other_customs_additions} onChange={(v) => set("other_customs_additions", v)} unit={f.currency} hint="مثلاً حق‌امتیاز یا هزینهٔ بسته‌بندیِ جدا." />
        </div>
      </Section>

      <Section title="۴) گمرک و مالیات" help="field_hs_code">
        <div className="tr-form-grid">
          <NumInput label="حقوقِ گمرکیِ پیش‌فرض ٪" value={f.customs_duty_pct} onChange={(v) => set("customs_duty_pct", v)} hint="برای کالاهایی که درصدِ خودشان را ندارند." />
          <NumInput label="سودِ بازرگانیِ پیش‌فرض ٪" value={f.commercial_profit_pct} onChange={(v) => set("commercial_profit_pct", v)} />
          <NumInput label="ارزش‌افزوده ٪" value={f.vat_pct} onChange={(v) => set("vat_pct", v)} hint="خالی = از تنظیمات/پارامترِ مقرراتی (با برچسبِ منبع)." />
          <Fld label="تخصیصِ هزینه‌های مشترک">
            <Select value={f.allocation} onChange={(e) => set("allocation", e.target.value)}>
              <option value="value">به نسبتِ ارزشِ کالا</option>
              <option value="weight">به نسبتِ وزن</option>
            </Select>
          </Fld>
          <label className="flex items-center gap-2 text-sm" style={{ color: "var(--text-2)" }}>
            <input type="checkbox" checked={!!f.vat_exempt} onChange={(e) => set("vat_exempt", e.target.checked)} /> معاف از ارزش‌افزوده
          </label>
          <label className="flex items-center gap-2 text-sm" style={{ color: "var(--text-2)" }}>
            <input type="checkbox" checked={!!f.vat_recoverable} onChange={(e) => set("vat_recoverable", e.target.checked)} /> ارزش‌افزوده قابلِ استرداد است (از بهای تمام‌شده بیرون می‌رود)
          </label>
        </div>
        <div className="mt-3">
          <div className="mb-1 text-sm font-medium" style={{ color: "var(--text-2)" }}>عوارضِ دیگر (اختیاری)</div>
          <RowsEditor
            rows={levies}
            onChange={setLevies}
            empty={{ name: "", pct: "", base: "customs_value" }}
            addLabel="افزودنِ عوارض"
            cols={[
              { key: "name", label: "نام" },
              { key: "pct", label: "درصد", type: "num", width: 90 },
              { key: "base", label: "مبنا", type: "select", options: (refs?.enums.levy_bases ?? []).map((o) => ({ value: String(o.value), label: o.label })), width: 200 },
            ]}
          />
        </div>
      </Section>

      <Section title="۵) هزینه‌های محلیِ بعد از گمرک (ریال)">
        <RowsEditor
          rows={local}
          onChange={setLocal}
          empty={{ name: "", amount: "" }}
          addLabel="افزودنِ هزینه"
          cols={[
            { key: "name", label: "شرح (ترخیص‌کار، انبار، حملِ داخلی …)" },
            { key: "amount", label: "مبلغ (ریال)", type: "num", width: 160 },
          ]}
        />
      </Section>

      <div className="flex flex-wrap items-center gap-3">
        <Button type="button" onClick={() => calc.run(body())} disabled={calc.busy} data-testid="calc-run">
          {calc.busy ? "در حالِ محاسبه…" : "محاسبهٔ بهای تمام‌شده"}
        </Button>
        <SaveEstimate canRun={!!r} onSave={(title) => calc.run(body({ save_title: title, ...(dealId ? { deal: dealId } : {}) }))} />
      </div>
      <CalcError problem={calc.problem} />

      {r && (
        <Card>
          <div data-testid="calc-result" className="space-y-4">
            <div className="tr-cards">
              <BigResult title="بهای تمام‌شدهٔ کل" sub={`≈ ${money(rialToToman(r.landed_cost_irr))} تومان`}>
                <Money v={r.landed_cost_irr} max={0} /> <span className="text-sm">ریال</span>
              </BigResult>
              {r.per_unit_irr && (
                <BigResult title="بهای تمام‌شدهٔ هر واحد">
                  <Money v={r.per_unit_irr} max={0} /> <span className="text-sm">ریال</span>
                </BigResult>
              )}
              {r.per_kg_irr && Number(r.per_kg_irr) > 0 && (
                <BigResult title="هر کیلوگرم">
                  <Money v={r.per_kg_irr} max={0} /> <span className="text-sm">ریال</span>
                </BigResult>
              )}
              <BigResult title="پولِ نقدِ واقعی که می‌پردازیم" sub="شاملِ ارزش‌افزوده‌ای که بعداً پس می‌گیریم">
                <Money v={r.total_cash_irr} max={0} /> <span className="text-sm">ریال</span>
              </BigResult>
            </div>
            <div className="tr-two">
              <div>
                <h3 className="mb-2 text-sm font-extrabold" style={{ color: "var(--text)" }}>
                  ریزِ بهای تمام‌شده <HelpBtn k="calc_landed_cost" />
                </h3>
                <Breakdown rows={r.breakdown ?? []} total={r.landed_cost_irr} />
              </div>
              <div className="space-y-1 text-sm" style={{ color: "var(--text-2)" }}>
                <h3 className="mb-2 text-sm font-extrabold" style={{ color: "var(--text)" }}>ارزش‌ها</h3>
                <div>ارزشِ کالا: <Money v={r.goods_foreign} cur={f.currency} /></div>
                <div>ارزشِ گمرکی: <Money v={r.customs_value_foreign} cur={f.currency} /> = <Money v={r.customs_value_irr} cur="IRR" max={0} /></div>
                <div>حقوقِ ورودی (حقوق + سود بازرگانی): <Money v={r.duties_total_irr} cur="IRR" max={0} /></div>
                <div>عوارض: <Money v={r.levies_irr} cur="IRR" max={0} /></div>
                <div>ارزش‌افزوده: <Money v={r.vat_irr} cur="IRR" max={0} /> {r.vat_recoverable ? <Muted>(قابلِ استرداد)</Muted> : <Muted>(جزءِ هزینه)</Muted>}</div>
                <div>هزینه‌های محلی: <Money v={r.local_costs_irr} cur="IRR" max={0} /></div>
                <div>
                  نسبتِ «بهای تمام‌شده به قیمتِ کالا»: <b className="u-num">{money(r.uplift_pct, 1)}٪ بیشتر</b> <Muted>(هر چه این عدد بزرگ‌تر، هزینه‌های جانبی سنگین‌ترند)</Muted>
                </div>
              </div>
            </div>
            {Array.isArray(r.lines) && r.lines.length > 0 && (
              <div className="overflow-x-auto">
                <table className="u-table">
                  <thead>
                    <tr>
                      <th>کالا</th><th>ارزشِ گمرکی (ریال)</th><th>حقوق</th><th>سود بازرگانی</th><th>ارزش‌افزوده</th><th>بهای تمام‌شده</th><th>هر واحد</th>
                    </tr>
                  </thead>
                  <tbody>
                    {r.lines.map((l: Rec) => (
                      <tr key={l.i}>
                        <td>{l.name}</td>
                        <td><Money v={l.cv} max={0} /></td>
                        <td><Money v={l.duty} max={0} /></td>
                        <td><Money v={l.profit} max={0} /></td>
                        <td><Money v={l.vat} max={0} /></td>
                        <td><Money v={l.landed} max={0} strong /></td>
                        <td><Money v={l.unit_landed} max={0} /></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
            <CalcNotes result={r} />
            <Muted>نرخ‌های حقوق و عوارض را با تعرفهٔ جاری و ترخیص‌کار تطبیق دهید؛ این محاسبه برآورد است نه اظهارنامهٔ رسمی.</Muted>
          </div>
        </Card>
      )}
    </div>
  );
}
