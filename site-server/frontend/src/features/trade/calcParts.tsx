/**
 * اجزای مشترکِ ماشین‌حساب‌ها: هوکِ اجرا (`useCalc`)، جدولِ ریز و میلهٔ سهمِ هر جزء (`Breakdown`)،
 * فهرستِ هشدارها و منبعِ پیش‌فرض‌ها (`CalcNotes`)، دکمهٔ «ذخیرهٔ برآورد» و کادرهای کوچکِ ورودی.
 * نمادهای اصلی: useCalc()، Breakdown()، CalcNotes()، SaveEstimate()، NumInput()، RowsEditor()، cleanBody().
 * وابسته به: features/trade/{api,context,ui,format}.
 * استفاده می‌شود در: CalcLanded.tsx، CalcExport.tsx، CalcSmall.tsx، CalcPage.tsx و تبِ «محاسبه» در صفحهٔ پرونده.
 * API: POST calc/<name>/ (با save_title برای ذخیره).
 */

import { ReactNode, useState } from "react";

import { latinIdText } from "../../components/numberInput";
import { Button, Input, Select } from "../../components/ui";
import { post, problemOf, tradePath, type Problem, type Rec } from "./api";
import { useTrade } from "./context";
import { money } from "./format";
import { Fld } from "./forms";
import { ErrorNote, Money, MoneyField, Muted } from "./ui";

/** رنگ‌های میلهٔ سهم (به‌ترتیب). */
const SEG = ["var(--aurora-1)", "var(--aurora-2)", "var(--aurora-3)", "var(--ok)", "var(--warn)", "var(--info)", "var(--brand-strong)", "var(--bad)"];

/**
 * هوکِ اجرای ماشین‌حساب: `run(body)` به `calc/<name>/` می‌فرستد و `result` یا `problem` را نگه می‌دارد.
 * ورودیِ خالی («» یا null) از بدنه حذف می‌شود تا سرور پیش‌فرض‌ها را پر کند.
 */
export function useCalc(name: string) {
  const { storeId } = useTrade();
  const [result, setResult] = useState<Rec | null>(null);
  const [problem, setProblem] = useState<Problem | null>(null);
  const [busy, setBusy] = useState(false);
  // اجرای ماشین‌حساب: بدنه را پاک‌سازی و به `calc/<name>/` می‌فرستد؛ نتیجه یا خطا را در state می‌گذارد
  const run = async (body: Rec): Promise<Rec | null> => {
    setBusy(true);
    setProblem(null);
    try {
      const r = await post<Rec>(`${tradePath(storeId)}/calc/${name}/`, cleanBody(body));
      setResult(r);
      return r;
    } catch (e) {
      setResult(null);
      setProblem(problemOf(e));
      return null;
    } finally {
      setBusy(false);
    }
  };
  return { result, problem, busy, run, setResult };
}

/** فیلدهای خالی را (به‌صورتِ بازگشتی) از بدنه حذف می‌کند؛ `false` و `0` می‌مانند. */
export function cleanBody<T>(v: T): T {
  if (Array.isArray(v)) return v.map((x) => cleanBody(x)) as unknown as T;
  if (v && typeof v === "object") {
    const out: Rec = {};
    for (const [k, x] of Object.entries(v as Rec)) {
      if (x === "" || x === null || x === undefined) continue;
      out[k] = cleanBody(x);
    }
    return out as T;
  }
  return v;
}

/** ردیف‌های «برچسب ← مبلغ» با میلهٔ سهم؛ `rows[].amount` رشته (ریال). */
export function Breakdown({ rows, unit = "ریال", total }: { rows: { key?: string; label: string; amount: string }[]; unit?: string; total?: string }) {
  const nums = rows.map((r) => Math.max(0, Number(r.amount) || 0));
  const sum = nums.reduce((a, b) => a + b, 0) || 1;
  return (
    <div>
      <div className="mb-3 flex h-3 w-full overflow-hidden rounded-full" style={{ background: "var(--surface-2)" }} aria-hidden>
        {nums.map((n, i) => (
          <span key={i} title={rows[i].label} style={{ width: `${(n / sum) * 100}%`, background: SEG[i % SEG.length] }} />
        ))}
      </div>
      <table className="tr-breakdown w-full" style={{ borderCollapse: "collapse" }}>
        <tbody>
          {rows.map((r, i) => (
            <tr key={r.key ?? i}>
              <td>
                <span className="me-2 inline-block h-2.5 w-2.5 rounded-full align-middle" style={{ background: SEG[i % SEG.length] }} />
                {r.label}
              </td>
              <td className="u-num" style={{ textAlign: "end" }}>
                <Money v={r.amount} max={0} /> <Muted>{unit}</Muted>
              </td>
              <td className="u-num" style={{ textAlign: "end", color: "var(--text-3)", width: 56 }}>
                {money(((nums[i] / sum) * 100).toFixed(1), 1)}٪
              </td>
            </tr>
          ))}
          {total !== undefined && (
            <tr className="total">
              <td>جمع</td>
              <td className="u-num" style={{ textAlign: "end" }}>
                <Money v={total} max={0} strong /> <Muted>{unit}</Muted>
              </td>
              <td />
            </tr>
          )}
        </tbody>
      </table>
    </div>
  );
}

/** هشدارهای محاسبه (`warnings`) و منبعِ پیش‌فرض‌هایی که سرور خودش پر کرد (`defaults_used`). */
export function CalcNotes({ result }: { result: Rec | null }) {
  if (!result) return null;
  const used = (result.defaults_used ?? {}) as Rec;
  const warns: string[] = result.warnings ?? result.notes ?? [];
  const tariffs: Rec[] = Array.isArray(used.tariffs) ? used.tariffs : [];
  const simple = Object.entries(used).filter(([k]) => k !== "tariffs");
  if (!warns.length && !simple.length && !tariffs.length) return null;
  const label: Record<string, string> = { fx_rate_pay: "نرخِ ارزِ پرداخت", fx_rate: "نرخِ ارز", vat_pct: "ارزش‌افزوده" };
  return (
    <div className="space-y-2">
      {warns.length > 0 && (
        <div className="tr-note" data-tone="warn">
          <b>توجه:</b>
          <ul className="ms-5 list-disc">
            {warns.map((w, i) => (
              <li key={i}>{w}</li>
            ))}
          </ul>
        </div>
      )}
      {(simple.length > 0 || tariffs.length > 0) && (
        <div className="tr-note" data-tone="info">
          <b>مقدارهایی که خودکار پر شد:</b>
          <ul className="ms-5 list-disc">
            {simple.map(([k, v]) => (
              <li key={k}>
                {label[k] ?? k}: {String(v)}
              </li>
            ))}
            {tariffs.map((t, i) => (
              <li key={i}>
                حقوقِ کدِ {t.hs} از تعرفهٔ ثبت‌شده با پیشوندِ {t.prefix} (آخرین بررسی {String(t.last_checked ?? "؟")}، اطمینان: {t.confidence})
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}

/** دکمهٔ «ذخیرهٔ برآورد»: عنوان می‌گیرد و همان ورودی را با `save_title` (و `deal` اختیاری) دوباره می‌فرستد. */
export function SaveEstimate({
  canRun,
  onSave,
  disabled,
}: {
  canRun: boolean;
  onSave: (title: string) => Promise<Rec | null>;
  disabled?: boolean;
}) {
  const { canWrite } = useTrade();
  const [open, setOpen] = useState(false);
  const [title, setTitle] = useState("");
  const [saved, setSaved] = useState<number | null>(null);
  if (!canWrite) return <Muted>(ذخیرهٔ برآورد فقط برای مالک و مدیر است)</Muted>;
  if (!open)
    return (
      <span className="inline-flex items-center gap-2">
        <Button type="button" variant="secondary" size="sm" disabled={!canRun || disabled} onClick={() => setOpen(true)}>
          ذخیرهٔ این برآورد
        </Button>
        {saved && <Muted>ذخیره شد (شمارهٔ {money(saved, 0)}).</Muted>}
      </span>
    );
  return (
    <span className="inline-flex flex-wrap items-center gap-2">
      <Input placeholder="عنوانِ برآورد (مثلاً «لولهٔ PE — سفارش ۱»)" value={title} onChange={(e) => setTitle(e.target.value)} style={{ minWidth: 220 }} />
      <Button
        type="button"
        size="sm"
        disabled={!title.trim()}
        onClick={async () => {
          const r = await onSave(title.trim());
          if (r?.estimate_id) {
            setSaved(r.estimate_id);
            setOpen(false);
            setTitle("");
          }
        }}
      >
        ذخیره
      </Button>
      <Button type="button" variant="ghost" size="sm" onClick={() => setOpen(false)}>
        انصراف
      </Button>
    </span>
  );
}

/** کادرِ عدد با برچسب و راهنما. */
export function NumInput({
  label,
  value,
  onChange,
  unit,
  help,
  hint,
  decimals = true,
}: {
  label: string;
  value: string;
  onChange: (v: string) => void;
  unit?: string;
  help?: string;
  hint?: string;
  decimals?: boolean;
}) {
  return (
    <Fld label={label} help={help} hint={hint}>
      <MoneyField value={value} onChange={onChange} unit={unit ?? ""} decimals={decimals} />
    </Fld>
  );
}

/**
 * ویرایشگرِ ردیف‌های جدولی (سطرهای کالا، عوارض، هزینه‌های محلی): هر ردیف یک شیء با ستون‌های `cols`؛ دکمهٔ
 * «افزودن» و «حذف». `cols[].type`: text | num | select.
 */
export function RowsEditor({
  rows,
  onChange,
  cols,
  addLabel = "افزودنِ ردیف",
  empty,
  min = 0,
}: {
  rows: Rec[];
  onChange: (rows: Rec[]) => void;
  cols: { key: string; label: string; type?: "text" | "num" | "select"; options?: { value: string; label: string }[]; width?: number; ltr?: boolean }[];
  addLabel?: string;
  empty: Rec;
  min?: number;
}) {
  // تغییرِ یک فیلدِ فرم در state (کلید، مقدار)
  const set = (i: number, k: string, v: string) => onChange(rows.map((r, j) => (j === i ? { ...r, [k]: v } : r)));
  return (
    <div className="space-y-2">
      <div className="overflow-x-auto">
        <table className="u-table" style={{ minWidth: cols.length * 130 }}>
          <thead>
            <tr>
              {cols.map((c) => (
                <th key={c.key}>{c.label}</th>
              ))}
              <th />
            </tr>
          </thead>
          <tbody>
            {rows.map((r, i) => (
              <tr key={i}>
                {cols.map((c) => (
                  <td key={c.key} style={{ minWidth: c.width ?? 110 }}>
                    {c.type === "select" ? (
                      <Select value={r[c.key] ?? ""} onChange={(e) => set(i, c.key, e.target.value)}>
                        {c.options?.map((o) => (
                          <option key={o.value} value={o.value}>
                            {o.label}
                          </option>
                        ))}
                      </Select>
                    ) : c.type === "num" ? (
                      <MoneyField value={r[c.key] ?? ""} onChange={(v) => set(i, c.key, v)} decimals unit="" />
                    ) : (
                      <Input value={r[c.key] ?? ""} onChange={(e) => set(i, c.key, c.ltr ? latinIdText(e.target.value) : e.target.value)} dir={c.ltr ? "ltr" : undefined} />
                    )}
                  </td>
                ))}
                <td style={{ width: 40 }}>
                  {rows.length > min && (
                    <button type="button" className="tr-x" aria-label="حذفِ ردیف" onClick={() => onChange(rows.filter((_, j) => j !== i))}>
                      ×
                    </button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <Button type="button" variant="ghost" size="sm" onClick={() => onChange([...rows, { ...empty }])}>
        + {addLabel}
      </Button>
    </div>
  );
}

/** یک جعبهٔ نتیجهٔ بزرگ: عنوان، عددِ درشت و توضیحِ کوچک. */
export function BigResult({ title, children, sub }: { title: string; children: ReactNode; sub?: ReactNode }) {
  return (
    <div className="rounded-2xl p-4" style={{ background: "var(--brand-soft)", border: "1px solid color-mix(in srgb, var(--brand) 30%, transparent)" }}>
      <div className="text-xs" style={{ color: "var(--text-3)" }}>{title}</div>
      <div className="tr-result-big u-num">{children}</div>
      {sub && <div className="mt-1 text-xs" style={{ color: "var(--text-2)" }}>{sub}</div>}
    </div>
  );
}

/** نمایشِ خطای محاسبه. */
export function CalcError({ problem }: { problem: Problem | null }) {
  return <ErrorNote problem={problem} />;
}
