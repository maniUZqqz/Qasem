/**
 * ماشین‌حساب‌های کوچک: تبدیلِ اینکوترمز، چینشِ کانتینر، تاریخ‌های اعتبارِ اسنادی (L/C)، تبدیلِ ارز و
 * امتیازِ بازار. هر کدام فرمِ کوتاه + نتیجهٔ روشن + توضیحِ «چرا این عدد».
 * نمادهای اصلی: IncotermCalc()، ContainerCalc()، LcDatesCalc()، CurrencyCalc()، MarketScoreCalc().
 * وابسته به: features/trade/{calcParts,context,forms,ui,format,dates}.
 * استفاده می‌شود در: CalcPage.tsx و MarketPage.tsx (MarketScoreCalc).
 * API: POST calc/incoterm-convert|container|lc-dates|currency|market-score/.
 */

import { useState } from "react";

import { Button, Card, Select } from "../../components/ui";
import { type Rec } from "./api";
import { BigResult, CalcError, CalcNotes, NumInput, SaveEstimate, useCalc } from "./calcParts";
import { useRefs } from "./context";
import { Fld } from "./forms";
import { money } from "./format";
import { DateField, HelpBtn, JDate, Money, Muted, Section, StatusBadge } from "./ui";

/** منوی اینکوترمز با کد. */
function TermSelect({ value, onChange, label }: { value: string; onChange: (v: string) => void; label: string }) {
  const refs = useRefs();
  return (
    <Fld label={label} help="field_incoterm">
      <Select value={value} onChange={(e) => onChange(e.target.value)}>
        {(refs?.incoterms ?? []).map((i) => (
          <option key={i.code} value={i.code}>
            {i.code} — {i.name_fa}
          </option>
        ))}
      </Select>
    </Fld>
  );
}

/** تبدیلِ قیمت از یک شرطِ تحویل به دیگری (مثلاً FOB ⇒ CIF) با هزینه‌های هر جزء. */
export function IncotermCalc() {
  const calc = useCalc("incoterm-convert");
  const refs = useRefs();
  const [f, setF] = useState<Rec>({ from_term: "FOB", to_term: "CIF", price: "", insurance_rate_pct: "" });
  const [c, setC] = useState<Rec>({});
  const r = calc.result;
  const comps = refs?.enums.incoterm_components ?? [];
  // بدنهٔ درخواست از روی state (سطرها، عوارض و هزینه‌های محلی؛ `extra` برای ذخیرهٔ برآورد)
  const body = (extra?: Rec) => ({ ...f, costs: c, ...(extra ?? {}) });
  return (
    <div className="space-y-4">
      <Section title="تبدیلِ قیمت بینِ اینکوترمزها" help="field_incoterm">
        <p className="mb-2 text-xs leading-6" style={{ color: "var(--text-3)" }}>
          فروشنده‌ای قیمتِ FOB داده و شما قیمتِ CIF می‌خواهید؟ هزینه‌های جاافتاده (کرایه، بیمه …) را به همان ارز بنویسید؛ برنامه می‌گوید قیمتِ برابر در شرطِ دیگر چند است.
        </p>
        <div className="tr-form-grid">
          <TermSelect label="قیمت در شرطِ" value={f.from_term} onChange={(v) => setF({ ...f, from_term: v })} />
          <TermSelect label="می‌خواهم در شرطِ" value={f.to_term} onChange={(v) => setF({ ...f, to_term: v })} />
          <NumInput label="قیمتِ کل در شرطِ مبدأ" value={f.price} onChange={(v) => setF({ ...f, price: v })} />
          <NumInput label="نرخِ بیمه ٪ (اگر مبلغ را نمی‌دانید)" value={f.insurance_rate_pct} onChange={(v) => setF({ ...f, insurance_rate_pct: v })} />
        </div>
        <div className="mt-3 text-sm font-medium" style={{ color: "var(--text-2)" }}>هزینه‌ها (به همان ارز؛ هر چه ندارید خالی بگذارید)</div>
        <div className="tr-form-grid mt-2">
          {comps.map((o: Rec) => (
            <NumInput key={o.key} label={o.label} value={c[o.key] ?? ""} onChange={(v) => setC({ ...c, [o.key]: v })} />
          ))}
        </div>
      </Section>
      <div className="flex flex-wrap items-center gap-3">
        <Button type="button" onClick={() => calc.run(body())} disabled={calc.busy} data-testid="calc-run">
          تبدیل کن
        </Button>
        <SaveEstimate canRun={!!r} onSave={(title) => calc.run(body({ save_title: title }))} />
      </div>
      <CalcError problem={calc.problem} />
      {r && (
        <Card>
          <div data-testid="calc-result" className="space-y-3">
            <div className="tr-cards">
              <BigResult title={`قیمت در ${f.to_term}`}>
                <Money v={r.price_to} />
              </BigResult>
              <BigResult title="ارزشِ EXW (کارخانه)">
                <Money v={r.exw_value} />
              </BigResult>
            </div>
            {Array.isArray(r.steps) && r.steps.length > 0 && (
              <table className="u-table">
                <thead>
                  <tr><th>مرحله</th><th>مبلغ</th></tr>
                </thead>
                <tbody>
                  {r.steps.map((s: Rec, i: number) => (
                    <tr key={i}>
                      <td>{s.sign === "-" ? "کم می‌شود: " : s.sign === "+" ? "اضافه می‌شود: " : ""}{s.label}</td>
                      <td><Money v={s.amount} /></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
            <CalcNotes result={r} />
          </div>
        </Card>
      )}
    </div>
  );
}

/** چینشِ کالا در کانتینر بر پایهٔ حجم و وزن. */
export function ContainerCalc() {
  const calc = useCalc("container");
  const refs = useRefs();
  const [f, setF] = useState<Rec>({ volume_cbm: "", weight_kg: "", efficiency_pct: "" });
  const r = calc.result;
  return (
    <div className="space-y-4">
      <Section title="چند کانتینر لازم دارم؟" help="shipment_booking">
        <div className="tr-form-grid">
          <NumInput label="حجمِ کلِ بار (مترمکعب)" value={f.volume_cbm} onChange={(v) => setF({ ...f, volume_cbm: v })} unit="m³" />
          <NumInput label="وزنِ کلِ بار (کیلوگرم)" value={f.weight_kg} onChange={(v) => setF({ ...f, weight_kg: v })} unit="کیلوگرم" />
          <NumInput label="بازدهِ چینش ٪ (اختیاری)" value={f.efficiency_pct} onChange={(v) => setF({ ...f, efficiency_pct: v })} hint="خالی = مقدارِ پیش‌فرضِ برنامه (حدسی؛ با ۸۵٪ شروع می‌شود). بسته‌بندیِ نامنظم بازده را کم می‌کند." />
        </div>
        <Muted>انواعِ کانتینر: {(refs?.containers ?? []).map((c) => c.code).join("، ")}</Muted>
      </Section>
      <Button type="button" onClick={() => calc.run(f)} disabled={calc.busy} data-testid="calc-run">
        محاسبه
      </Button>
      <CalcError problem={calc.problem} />
      {r && (
        <Card>
          <div data-testid="calc-result" className="space-y-3">
            <table className="u-table">
              <thead>
                <tr><th>نوع</th><th>تعداد</th><th>بر پایهٔ حجم</th><th>بر پایهٔ وزن</th><th>پرشدنِ حجم</th><th>پرشدنِ وزن</th><th>عاملِ محدودکننده</th></tr>
              </thead>
              <tbody>
                {(r.options ?? []).map((o: Rec) => (
                  <tr key={o.code}>
                    <td><b>{o.code}</b></td>
                    <td><b className="u-num">{money(o.count, 0)}</b></td>
                    <td className="u-num">{money(o.by_volume, 0)}</td>
                    <td className="u-num">{money(o.by_weight, 0)}</td>
                    <td className="u-num">{money(o.volume_util_pct, 1)}٪</td>
                    <td className="u-num">{money(o.weight_util_pct, 1)}٪</td>
                    <td>{o.limiting === "volume" ? "حجم" : o.limiting === "weight" ? "وزن" : String(o.limiting ?? "")}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            {r.lcl_hint && <div className="tr-note" data-tone="info">{r.lcl_hint}</div>}
            <CalcNotes result={r} />
          </div>
        </Card>
      )}
    </div>
  );
}

/** بررسیِ تاریخ‌ها و مبلغِ اعتبارِ اسنادی: آخرین مهلتِ بارگیری، ارائهٔ اسناد و انقضا. */
export function LcDatesCalc() {
  const calc = useCalc("lc-dates");
  const [f, setF] = useState<Rec>({ amount: "", lc_amount: "", tolerance_pct: "", shipment_date: "", latest_shipment_date: "", expiry_date: "", presentation_days: "21" });
  const r = calc.result;
  return (
    <div className="space-y-4">
      <Section title="تاریخ‌های اعتبارِ اسنادی (L/C)" help="lc_presentation">
        <p className="mb-2 text-xs leading-6" style={{ color: "var(--text-3)" }}>
          بسیاری از «مغایرت»های اعتبارِ اسنادی از تاریخ می‌آید: بارگیریِ دیرتر از مهلت، یا اسنادی که پس از انقضا یا بعد از مهلتِ ارائه به بانک می‌رسد. اینجا پیش از بارگیری بسنجید.
        </p>
        <div className="tr-form-grid">
          <NumInput label="مبلغِ فاکتور" value={f.amount} onChange={(v) => setF({ ...f, amount: v })} />
          <NumInput label="مبلغِ اعتبار" value={f.lc_amount} onChange={(v) => setF({ ...f, lc_amount: v })} />
          <NumInput label="رواداریِ مبلغ ٪" value={f.tolerance_pct} onChange={(v) => setF({ ...f, tolerance_pct: v })} />
          <NumInput label="مهلتِ ارائهٔ اسناد پس از بارگیری (روز)" value={f.presentation_days} onChange={(v) => setF({ ...f, presentation_days: v })} decimals={false} hint="در متنِ اعتبار آمده؛ اگر نیامده ۲۱ روز (قاعدهٔ UCP 600)." />
          <Fld label="تاریخِ بارگیریِ واقعی/برنامه‌ای"><DateField value={f.shipment_date} onChange={(v) => setF({ ...f, shipment_date: v })} /></Fld>
          <Fld label="آخرین مهلتِ بارگیری (در اعتبار)"><DateField value={f.latest_shipment_date} onChange={(v) => setF({ ...f, latest_shipment_date: v })} /></Fld>
          <Fld label="تاریخِ انقضای اعتبار"><DateField value={f.expiry_date} onChange={(v) => setF({ ...f, expiry_date: v })} /></Fld>
        </div>
      </Section>
      <Button type="button" onClick={() => calc.run(f)} disabled={calc.busy} data-testid="calc-run">
        بررسی کن
      </Button>
      <CalcError problem={calc.problem} />
      {r && (
        <Card>
          <div data-testid="calc-result" className="space-y-3 text-sm">
            <div className="tr-note" data-tone={r.ok ? "ok" : "bad"}>{r.ok ? "مشکلی دیده نشد؛ ولی متنِ اعتبار را با بانک تطبیق دهید." : "مشکل پیدا شد:"}</div>
            {(r.issues ?? []).length > 0 && (
              <ul className="ms-5 list-disc leading-7">
                {r.issues.map((x: string, i: number) => (
                  <li key={i}>{x}</li>
                ))}
              </ul>
            )}
            {r.dates && (
              <div className="space-y-1" style={{ color: "var(--text-2)" }}>
                <div>آخرین روزِ ارائهٔ اسناد به بانک: <JDate v={r.dates.latest_presentation} rel /></div>
                <div>تاریخِ الزام‌آور (زودترین): <JDate v={r.dates.binding} rel /></div>
                {r.dates.days_left !== undefined && r.dates.days_left !== null && <div>روزِ باقی‌مانده: <b className="u-num">{money(r.dates.days_left, 0)}</b></div>}
                {(r.dates.warnings ?? []).map((w: string, i: number) => (
                  <div key={i} className="tr-note" data-tone="warn">{w}</div>
                ))}
              </div>
            )}
          </div>
        </Card>
      )}
    </div>
  );
}

/** تبدیلِ ارز با نرخ‌های ثبت‌شده یا نرخِ دستی. */
export function CurrencyCalc() {
  const calc = useCalc("currency");
  const refs = useRefs();
  const [f, setF] = useState<Rec>({ amount: "", from: "USD", to: "IRR", from_rate: "", to_rate: "" });
  const r = calc.result;
  const opts = (refs?.currencies ?? []).map((c) => ({ value: c.code, label: `${c.code} — ${c.name_fa}` }));
  return (
    <div className="space-y-4">
      <Section title="تبدیلِ ارز" help="payment_methods">
        <div className="tr-form-grid">
          <NumInput label="مبلغ" value={f.amount} onChange={(v) => setF({ ...f, amount: v })} />
          <span />
          <Fld label="از">
            <Select value={f.from} onChange={(e) => setF({ ...f, from: e.target.value })}>{opts.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}</Select>
          </Fld>
          <Fld label="به">
            <Select value={f.to} onChange={(e) => setF({ ...f, to: e.target.value })}>{opts.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}</Select>
          </Fld>
          <NumInput label="نرخِ دستیِ «از» (ریال؛ اختیاری)" value={f.from_rate} onChange={(v) => setF({ ...f, from_rate: v })} hint="خالی = آخرین نرخِ ثبت‌شده در «ارز و تعهد»." />
          <NumInput label="نرخِ دستیِ «به» (ریال؛ اختیاری)" value={f.to_rate} onChange={(v) => setF({ ...f, to_rate: v })} />
        </div>
      </Section>
      <Button type="button" onClick={() => calc.run(f)} disabled={calc.busy} data-testid="calc-run">
        تبدیل کن
      </Button>
      <CalcError problem={calc.problem} />
      {r && (
        <Card>
          <div data-testid="calc-result" className="tr-cards">
            <BigResult title={`مبلغ به ${f.to}`}>
              <Money v={r.to_amount} />
            </BigResult>
            <BigResult title="معادلِ ریال" sub={`${money(r.toman, 0)} تومان`}>
              <Money v={r.irr} max={0} />
            </BigResult>
          </div>
        </Card>
      )}
    </div>
  );
}

/**
 * امتیازِ بازار: شش معیار ۱ تا ۵ با وزنِ ثابت ⇒ نمرهٔ ۰ تا ۱۰۰ و پیشنهاد (هدف/زیرِ نظر/رد). `onResult` برای
 * صفحهٔ «بازار» تا نمره در بازارشناسی ذخیره شود.
 */
export function MarketScoreCalc({ scores: scoresIn, onScores }: { scores?: Rec; onScores?: (s: Rec) => void }) {
  const calc = useCalc("market-score");
  const refs = useRefs();
  const crit = (refs?.enums.market_criteria ?? []) as unknown as Rec[];
  const [own, setOwn] = useState<Rec>({});
  const scores = scoresIn ?? own;
  // ثبتِ نمره‌ها در والد (اگر `onScores` هست) یا در state محلی
  const setScores = (s: Rec) => (onScores ? onScores(s) : setOwn(s));
  const r = calc.result;
  return (
    <div className="space-y-4">
      <Section title="امتیازِ جذابیتِ بازار" help="market_study">
        <p className="mb-2 text-xs leading-6" style={{ color: "var(--text-3)" }}>
          برای هر معیار از ۱ (بد) تا ۵ (عالی) نمره بدهید؛ نمره‌ها بر پایهٔ منبع‌های واقعی (آمار، استعلام، گفت‌وگو با خریدار) باشد نه حدس.
        </p>
        <div className="space-y-2">
          {crit.map((c) => (
            <div key={c.key} className="flex flex-wrap items-center gap-3">
              <span className="text-sm" style={{ color: "var(--text-2)", minWidth: 230 }}>
                {c.label} <Muted>(وزن {money(c.weight, 0)})</Muted>
              </span>
              <div className="flex gap-1.5">
                {[1, 2, 3, 4, 5].map((n) => (
                  <button
                    key={n}
                    type="button"
                    className={`u-btn u-btn-sm ${String(scores[c.key]) === String(n) ? "u-btn-primary" : "u-btn-secondary"}`}
                    onClick={() => setScores({ ...scores, [c.key]: n })}
                    aria-pressed={String(scores[c.key]) === String(n)}
                    data-score={`${c.key}-${n}`}
                  >
                    {money(n, 0)}
                  </button>
                ))}
              </div>
            </div>
          ))}
        </div>
      </Section>
      <Button type="button" onClick={() => calc.run({ scores })} disabled={calc.busy} data-testid="calc-run">
        محاسبهٔ نمره
      </Button>
      <CalcError problem={calc.problem} />
      {r && (
        <Card>
          <div data-testid="calc-result" className="space-y-2">
            <div className="tr-cards">
              <BigResult title="نمرهٔ بازار (۰ تا ۱۰۰)">{money(r.total, 1)}</BigResult>
              <BigResult title="پیشنهاد">
                <StatusBadge value={r.suggestion === "target" ? "done" : r.suggestion === "watch" ? "warn" : "blocked"} label={r.suggestion === "target" ? "بازارِ هدف" : r.suggestion === "watch" ? "زیرِ نظر" : "رد"} />
              </BigResult>
            </div>
            {(r.missing ?? []).length > 0 && <div className="tr-note" data-tone="warn">معیارهای نمره‌نداده: {(r.missing as string[]).join("، ")}؛ نمره با آن‌ها کامل نیست.</div>}
            <HelpBtn k="market_study" />
          </div>
        </Card>
      )}
    </div>
  );
}
