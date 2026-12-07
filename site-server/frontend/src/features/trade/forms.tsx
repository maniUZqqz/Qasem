/**
 * فرم‌سازِ داده‌محورِ بخشِ تجارت: هر فیلد با یک «مشخصه» (برچسب، نوع، راهنما) توصیف می‌شود و `FormGrid` آن را
 * رندر می‌کند؛ `RecordModal` فرم را در پنجره می‌گذارد و ذخیره (POST/PATCH) را با نمایشِ خطای سرور انجام می‌دهد.
 * نمادهای اصلی: type FieldSpec، FormGrid، RecordModal، initialValues()، bodyFrom()، Fld.
 * وابسته به: components/ui.tsx، features/trade/{api,context,ui}.
 * استفاده می‌شود در: صفحه‌های features/trade (طرف‌ها، کالا، پرونده، پرداخت، محموله و …).
 */

import { ReactNode, useState } from "react";

import { cleanCodeInput, latinIdText } from "../../components/numberInput";
import { Button, Input, Select, TextArea } from "../../components/ui";
import { problemOf, type Problem, type Rec } from "./api";
import { type Option } from "./context";
import { DateField, ErrorNote, HelpBtn, MoneyField, Modal } from "./ui";

/** انواعِ فیلدِ فرم. */
export type FieldType = "text" | "textarea" | "number" | "money" | "date" | "select" | "check" | "multi" | "email" | "url" | "tel";

/** مشخصهٔ یک فیلدِ فرم. */
export type FieldSpec = {
  key: string;
  label: string;
  type?: FieldType;
  /** گزینه‌های `select`. */
  options?: Option[];
  /** کلیدِ راهنمای بافتاری (دکمهٔ «؟» کنارِ برچسب). */
  help?: string;
  /** توضیحِ کوتاهِ زیرِ فیلد. */
  hint?: string;
  required?: boolean;
  /** `2` = تمام‌عرض. */
  span?: 1 | 2;
  placeholder?: string;
  /** فقط وقتی تابع true بدهد نشان داده می‌شود (مثلاً پیش‌پرداخت فقط برای بعضی روش‌ها). */
  show?: (v: Rec) => boolean;
  /** واحدِ زیرِ کادرِ مبلغ/عدد. */
  unit?: string;
  /** آیا اعشار مجاز است (پیش‌فرض بله برای money/number). */
  decimals?: boolean;
  /** متنِ چپ‌به‌راست (کد، URL، شماره). ارقامِ فارسی/عربیِ این کادرها همان لحظه لاتین می‌شوند (`latinIdText`). */
  ltr?: boolean;
  /** کدِ عددی‌نما (HS، پیشوندِ تعرفه): فقط رقم و نقطه؛ ارقامِ فارسی لاتین می‌شوند (`cleanCodeInput`). */
  code?: boolean;
  /** گزینهٔ «بدونِ انتخاب» برای select (پیش‌فرض: «— انتخاب کنید —»). */
  empty?: string;
  /** کنترلِ دلخواه به‌جای کنترلِ پیش‌فرضِ نوع (مثلاً کادرِ کدِ HS با دکمهٔ «پیدا کردنِ کد»). */
  render?: (ctx: { value: any; set: (v: unknown) => void; values: Rec; disabled?: boolean }) => ReactNode; // eslint-disable-line @typescript-eslint/no-explicit-any
};

/** برچسب + کنترل + راهنمای یک فیلد (چیدمانِ مشترک). */
export function Fld({ label, help, hint, required, children, span }: { label: string; help?: string; hint?: string; required?: boolean; children: ReactNode; span?: 1 | 2 }) {
  return (
    <div className={span === 2 ? "tr-span2" : ""}>
      <div className="mb-1.5 flex items-center gap-1.5 text-sm font-medium" style={{ color: "var(--text-2)" }}>
        <span>
          {label}
          {required && <span style={{ color: "var(--bad)" }}> *</span>}
        </span>
        {help && <HelpBtn k={help} />}
      </div>
      {children}
      {hint && (
        <div className="mt-1 text-xs leading-5" style={{ color: "var(--text-3)" }}>
          {hint}
        </div>
      )}
    </div>
  );
}

/** مقدارِ اولیهٔ فرم از یک ردیفِ موجود (`row`) یا خالی: همه‌چیز رشته؛ `null` ⇒ ««»؛ چک‌باکس ⇒ بولین. */
export function initialValues(fields: FieldSpec[], row?: Rec | null): Rec {
  const out: Rec = {};
  for (const f of fields) {
    const raw = row ? row[f.key] : undefined;
    if (f.type === "check") out[f.key] = raw === undefined || raw === null ? false : !!raw;
    else if (f.type === "multi") out[f.key] = Array.isArray(raw) ? raw : [];
    else if (raw === null || raw === undefined) out[f.key] = "";
    else out[f.key] = typeof raw === "number" ? String(raw) : raw;
  }
  return out;
}

/**
 * بدنهٔ API از مقدارِ فرم. قاعده‌ها: فیلدِ پنهان (`show` نادرست) فرستاده نمی‌شود؛ تاریخ/عدد/انتخابِ **خالی** فرستاده نمی‌شود
 * (فیلدهای غیرِ nullِ سرور با `null` خطا می‌دهند)، مگر در ویرایش که مقدارِ قبلی پر بوده و کاربر پاکش کرده ⇒ `null`؛
 * انتخابِ عددی (شناسه) ⇒ عدد؛ متنِ خالی همان «» می‌ماند (فیلدهای متنیِ سرور null نمی‌پذیرند).
 * `row` ردیفِ قبلی (ویرایش) یا undefined (ساخت) است.
 */
export function bodyFrom(fields: FieldSpec[], values: Rec, row?: Rec | null): Rec {
  const body: Rec = {};
  for (const f of fields) {
    if (f.show && !f.show(values)) continue;
    const v = values[f.key];
    if (f.type === "check") body[f.key] = !!v;
    else if (f.type === "multi") body[f.key] = Array.isArray(v) ? v : [];
    else if (f.type === "date" || f.type === "number" || f.type === "money" || f.type === "select") {
      if (v === "" || v === null || v === undefined) {
        const was = row ? row[f.key] : undefined;
        if (was !== undefined && was !== null && was !== "") body[f.key] = null;
        continue;
      }
      if (f.type === "select") body[f.key] = f.options?.some((o) => typeof o.value === "number") && /^\d+$/.test(String(v)) ? Number(v) : v;
      else body[f.key] = v;
    } else body[f.key] = v;
  }
  return body;
}

/** شبکهٔ فیلدها: دو ستون روی دسکتاپ، یک ستون روی موبایل. `errors` خطای هر فیلد از سرور. */
export function FormGrid({
  fields,
  values,
  onChange,
  errors,
  disabled,
}: {
  fields: FieldSpec[];
  values: Rec;
  onChange: (key: string, value: unknown) => void;
  errors?: Record<string, string>;
  disabled?: boolean;
}) {
  return (
    <div className="tr-form-grid">
      {fields.map((f) => {
        if (f.show && !f.show(values)) return null;
        const v = values[f.key];
        const err = errors?.[f.key];
        let control: ReactNode;
        if (f.render) {
          control = f.render({ value: v, set: (x) => onChange(f.key, x), values, disabled });
        } else
        switch (f.type) {
          case "textarea":
            control = <TextArea rows={3} value={v ?? ""} placeholder={f.placeholder} disabled={disabled} onChange={(e) => onChange(f.key, e.target.value)} dir={f.ltr ? "ltr" : undefined} />;
            break;
          case "number":
          case "money":
            control = <MoneyField value={v ?? ""} onChange={(x) => onChange(f.key, x)} unit={f.unit ?? ""} decimals={f.decimals ?? true} />;
            break;
          case "date":
            control = <DateField value={v ?? ""} onChange={(x) => onChange(f.key, x)} disabled={disabled} />;
            break;
          case "select":
            control = (
              <Select value={v ?? ""} disabled={disabled} onChange={(e) => onChange(f.key, e.target.value)} data-field={f.key}>
                <option value="">{f.empty ?? "— انتخاب کنید —"}</option>
                {(f.options ?? []).map((o) => (
                  <option key={String(o.value)} value={String(o.value)}>
                    {o.label}
                  </option>
                ))}
              </Select>
            );
            break;
          case "multi":
            control = (
              <div className="flex flex-wrap gap-x-4 gap-y-1.5">
                {(f.options ?? []).map((o) => {
                  const arr: string[] = Array.isArray(v) ? v : [];
                  const on = arr.includes(String(o.value));
                  return (
                    <label key={String(o.value)} className="flex items-center gap-1.5 text-sm" style={{ color: "var(--text-2)" }}>
                      <input
                        type="checkbox"
                        checked={on}
                        disabled={disabled}
                        onChange={() => onChange(f.key, on ? arr.filter((x) => x !== String(o.value)) : [...arr, String(o.value)])}
                      />
                      {o.label}
                    </label>
                  );
                })}
              </div>
            );
            break;
          case "check":
            control = (
              <label className="flex items-center gap-2 text-sm" style={{ color: "var(--text-2)" }}>
                <input type="checkbox" checked={!!v} disabled={disabled} onChange={(e) => onChange(f.key, e.target.checked)} />
                {f.placeholder ?? "بله"}
              </label>
            );
            break;
          default:
            control = (
              <Input
                type={f.type === "email" ? "email" : f.type === "tel" ? "tel" : "text"}
                value={v ?? ""}
                placeholder={f.placeholder}
                disabled={disabled}
                dir={f.ltr || f.type === "email" || f.type === "url" || f.type === "tel" ? "ltr" : undefined}
                style={f.ltr || f.type === "email" || f.type === "url" || f.type === "tel" ? { textAlign: "right" } : undefined}
                inputMode={f.code ? "decimal" : f.type === "tel" ? "tel" : undefined}
                onChange={(e) => onChange(f.key, f.code ? cleanCodeInput(e.target.value) : f.ltr || f.type === "tel" || f.type === "email" || f.type === "url" ? latinIdText(e.target.value) : e.target.value)}
                data-field={f.key}
              />
            );
        }
        return (
          <Fld key={f.key} label={f.label} help={f.help} hint={f.hint} required={f.required} span={f.span}>
            {control}
            {err && (
              <div className="mt-1 text-xs" style={{ color: "var(--bad)" }} role="alert">
                {err}
              </div>
            )}
          </Fld>
        );
      })}
    </div>
  );
}

/**
 * پنجرهٔ ساخت/ویرایش: فرمِ `fields` را نشان می‌دهد، با «ذخیره» `save(body)` را صدا می‌زند و در صورتِ خطا
 * پیام و خطای هر فیلد را می‌نمایاند. `extra` بخشی بالای فرم (مثلاً هشدار). پس از موفقیت `onSaved(پاسخ)`.
 */
export function RecordModal({
  title,
  fields,
  row,
  save,
  onClose,
  onSaved,
  extra,
  submitLabel = "ذخیره",
  wide,
  seed,
  onField,
}: {
  title: string;
  fields: FieldSpec[];
  row?: Rec | null;
  save: (body: Rec) => Promise<Rec>;
  onClose: () => void;
  onSaved: (saved: Rec) => void;
  extra?: ReactNode;
  submitLabel?: string;
  wide?: boolean;
  /** مقدارهای پیش‌فرضِ تکمیلی (برای ساختِ تازه). */
  seed?: Rec;
  /** پس از تغییرِ هر فیلد صدا می‌شود؛ شیءِ برگردانده با مقدارها ادغام می‌شود (مثلاً پرکردنِ نام از روی کالای انتخاب‌شده). */
  onField?: (key: string, value: unknown, values: Rec) => Rec | void;
}) {
  const [values, setValues] = useState<Rec>(() => ({ ...initialValues(fields, row), ...(seed ?? {}) }));
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<Problem | null>(null);

  // ذخیره (اعتبارسنجی/ارسال) و نمایشِ خطا
  const submit = async () => {
    for (const f of fields) {
      if (f.required && (!f.show || f.show(values)) && (values[f.key] === "" || values[f.key] === null || values[f.key] === undefined)) {
        setProblem({ message: `«${f.label}» را پر کنید.`, fields: { [f.key]: "الزامی است" } });
        return;
      }
    }
    setBusy(true);
    setProblem(null);
    try {
      const saved = await save(bodyFrom(fields, values, row));
      onSaved(saved);
    } catch (e) {
      setProblem(problemOf(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Modal
      title={title}
      onClose={onClose}
      wide={wide}
      footer={
        <>
          <Button type="button" variant="ghost" onClick={onClose}>
            انصراف
          </Button>
          <Button type="button" onClick={submit} disabled={busy} data-testid="record-save">
            {busy ? "در حالِ ذخیره…" : submitLabel}
          </Button>
        </>
      }
    >
      <form
        onSubmit={(e) => {
          e.preventDefault();
          void submit();
        }}
        className="space-y-3"
      >
        {extra}
        <FormGrid
          fields={fields}
          values={values}
          onChange={(k, v) =>
            setValues((s) => {
              const next = { ...s, [k]: v };
              return { ...next, ...(onField?.(k, v, next) ?? {}) };
            })
          }
          errors={problem?.fields}
          disabled={busy}
        />
        <ErrorNote problem={problem} />
        <button type="submit" hidden />
      </form>
    </Modal>
  );
}
