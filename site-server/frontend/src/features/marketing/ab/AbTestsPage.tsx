/**
 * صفحهٔ «آزمایش A/B» (فقط کارکنان): دو نسخه از یک صفحه یا دکمه را به‌طور تصادفی به بازدیدکننده‌ها نشان می‌دهد و می‌گوید کدام بهتر است.
 * نسخه را ردیابِ nm_insight روی صفحه اعمال می‌کند (هم پنل و هم سایت‌های منتشرشدهٔ فروشگاه)، و هر بازدیدکننده همیشه همان نسخه را می‌بیند.
 * این صفحه: فهرستِ آزمایش‌ها، فرمِ ساخت/ویرایش (نام، صفحه/المان، نسخه‌ها با وزن، رویدادِ هدف)، شروع/توقف و نتیجه با جملهٔ ساده
 * («هنوز کافی نیست» / «برنده: …»).
 * نمادهای اصلی: default AbTestsPage()؛ زیرکامپوننت‌ها: ExperimentCard، ResultsPanel، ExperimentForm.
 * وابسته به: api/client.ts (errorMessage)، components/ui.tsx، features/marketing/ab/api.ts، features/marketing/ab/model.ts.
 * استفاده می‌شود در: App.tsx (مسیرِ /tools/ab، کلیدِ marketing_ab).
 */
import { useCallback, useEffect, useState, type ReactNode } from "react";

import { errorMessage } from "../../../api/client";
import { Alert, Badge, Button, Card, EmptyState, ErrorBox, Field, Input, PageHeader, Select, Spinner, Stat, Table } from "../../../components/ui";
import { abMeta, createExperiment, deleteExperiment, experimentReport, listExperiments, startExperiment, stopExperiment, updateExperiment } from "./api";
import {
  STATUS_LABEL,
  STATUS_TONE,
  draftError,
  draftFromExperiment,
  draftToPayload,
  emptyDraft,
  emptyVariant,
  faNum,
  goalLabel,
  pct,
  shareText,
  upliftText,
  verdictTone,
  type Draft,
  type Experiment,
  type Meta,
  type Report,
} from "./model";

/** چند ثانیه یک‌بار نتیجهٔ آزمایشِ در حال اجرا تازه می‌شود. */
const REFRESH_MS = 30_000;

/** پیشنهادهای آمادهٔ «المانِ مورد آزمایش» (انتخابگر CSS). */
const ELEMENT_HINTS: { label: string; css: string }[] = [
  { label: "عنوانِ اصلی", css: "h1" },
  { label: "دکمهٔ اصلی", css: ".btn-primary, button[type=submit]" },
  { label: "المانی با شناسه", css: "#buy" },
];

/**
 * کامپوننت «ResultsPanel»: نتیجهٔ یک آزمایش — جملهٔ ساده، جمع‌ها و جدولِ هر نسخه (بازدیدکننده، تبدیل، نرخ، بهبود).
 * ورودی: report (نتیجه)، minPerArm (کمینهٔ بازدید برای هر نسخه). خروجی: JSX. اثر جانبی ندارد.
 */
function ResultsPanel({ report, minPerArm }: { report: Report; minPerArm: number }) {
  const v = report.verdict;
  return (
    <div className="space-y-4" data-testid="ab-results">
      <Alert tone={verdictTone(v.state)} title={v.state === "winner" ? "نتیجه روشن است" : v.state === "not_enough" ? "هنوز کافی نیست" : "نتیجه تا اینجا"}>
        <span data-testid="ab-verdict">{v.text}</span>
      </Alert>
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
        <Stat value={faNum(report.visitors)} label="بازدیدکنندهٔ شرکت‌کننده" />
        <Stat value={faNum(report.conversions)} label="تعدادِ هدف‌های رخ‌داده" hint="رویدادِ هدف پس از دیدنِ نسخه" />
        <Stat value={faNum(minPerArm)} label="کمینهٔ بازدید برای هر نسخه" hint="کمتر از آن قضاوت نمی‌شود" />
      </div>
      <Table>
        <thead>
          <tr>
            <th>نسخه</th>
            <th>بازدیدکننده</th>
            <th>هدف رخ داد</th>
            <th>نرخِ تبدیل</th>
            <th>نسبت به نسخهٔ پایه</th>
            <th>وضعیت</th>
          </tr>
        </thead>
        <tbody>
          {report.rows.map((r) => (
            <tr key={r.key} data-testid={`ab-row-${r.key}`}>
              <td>
                <b>{r.key}</b> {r.name && r.name !== r.key ? <span className="opacity-70">— {r.name}</span> : null}
                {v.winner === r.key && v.state === "winner" ? <Badge tone="ok">برنده</Badge> : null}
              </td>
              <td className="u-num">{faNum(r.visitors)}</td>
              <td className="u-num">{faNum(r.conversions)}</td>
              <td className="u-num">{pct(r.rate)}</td>
              <td className="u-num">{upliftText(r.uplift, r.is_control)}</td>
              <td>{r.verdict}</td>
            </tr>
          ))}
        </tbody>
      </Table>
      <p className="text-xs leading-6" style={{ color: "var(--text-3)" }}>
        چطور خوانده شود: هر بازدیدکننده فقط یک بار شمرده می‌شود (اولین نسخه‌ای که دیده) و «هدف» یعنی رویدادِ هدف بعد از آن. «برنده» فقط وقتی اعلام می‌شود که
        برای هر نسخه دست‌کم {faNum(minPerArm)} بازدیدکننده بوده و تفاوت با اطمینانِ بیش از ۹۵٪ اتفاقی نباشد.
      </p>
    </div>
  );
}

/**
 * کامپوننت «ExperimentForm»: فرمِ ساخت/ویرایشِ آزمایش — نام، صفحه و المان، نسخه‌ها (وزن، نسخهٔ پایه، تغییر) و رویدادِ هدف.
 * ورودی: draft (پیش‌نویس)، meta (گزینه‌ها)، locked (نسخه‌ها قفل است چون آزمایش در حال اجراست)، busy، error، onChange، onSave، onCancel.
 * خروجی: JSX. اثر جانبی ندارد (ذخیره را والد انجام می‌دهد).
 */
function ExperimentForm(props: {
  draft: Draft;
  meta: Meta;
  locked: boolean;
  busy: boolean;
  error: string | null;
  isNew: boolean;
  onChange: (d: Draft) => void;
  onSave: () => void;
  onCancel: () => void;
}) {
  const { draft, meta, locked, busy, error, isNew, onChange, onSave, onCancel } = props;
  /** یک فیلدِ پیش‌نویس را عوض می‌کند و پیش‌نویسِ تازه را به والد می‌دهد. */
  const set = <K extends keyof Draft>(k: K, v: Draft[K]) => onChange({ ...draft, [k]: v });
  /** نسخهٔ شمارهٔ i را اصلاح می‌کند؛ اگر «نسخهٔ پایه» شد، بقیه از پایه‌بودن درمی‌آیند (فقط یک پایه). */
  const setVariant = (i: number, patch: Partial<Draft["variants"][number]>) =>
    onChange({ ...draft, variants: draft.variants.map((v, j) => (j === i ? { ...v, ...patch } : patch.is_control ? { ...v, is_control: false } : v)) });
  /** یک نسخهٔ تازه (با حرفِ بعدی) به انتهای فهرست می‌افزاید. */
  const addVariant = () => onChange({ ...draft, variants: [...draft.variants, emptyVariant(draft.variants.length)] });
  /** نسخهٔ شمارهٔ i را از فهرست برمی‌دارد. */
  const removeVariant = (i: number) => onChange({ ...draft, variants: draft.variants.filter((_, j) => j !== i) });
  const goalNeedsName = draft.goal_event_type === "custom";

  return (
    <Card>
      <div className="space-y-5" data-testid="ab-form">
        <h2 className="text-lg font-bold">{isNew ? "آزمایشِ تازه" : "ویرایشِ آزمایش"}</h2>
        {locked && <Alert tone="warn">آزمایش در حال اجراست؛ نسخه‌ها و وزن‌ها را نمی‌شود عوض کرد (نتیجه را بی‌اعتبار می‌کند). برای تغییرِ آن‌ها اول آزمایش را متوقف کنید.</Alert>}
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="نامِ آزمایش" hint="فقط برای خودتان؛ مثلاً «دکمهٔ خریدِ سبز»">
            <Input value={draft.name} onChange={(e) => set("name", e.target.value)} placeholder="دکمهٔ خریدِ سبز" data-testid="ab-name" />
          </Field>
          <Field label="توضیح (اختیاری)">
            <Input value={draft.description} onChange={(e) => set("description", e.target.value)} />
          </Field>
        </div>

        <div className="space-y-3">
          <h3 className="text-sm font-bold">کجا؟ (صفحه و المان)</h3>
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="صفحه (پیشوندِ مسیر)" hint="خالی = همهٔ صفحه‌ها. برای سایتِ منتشرشده با «/sites/کلید/» شروع می‌شود.">
              <Input value={draft.page_path} onChange={(e) => set("page_path", e.target.value)} placeholder="/pricing" dir="ltr" data-testid="ab-page" />
            </Field>
            <Field label="المانِ مورد آزمایش (انتخابگر CSS)" hint="تغییرِ هر نسخه روی همین المان اعمال می‌شود. خالی = فقط برای کدِ خودِ صفحه (nmInsight.variant).">
              <Input value={draft.element} onChange={(e) => set("element", e.target.value)} placeholder="#buy" dir="ltr" data-testid="ab-element" />
            </Field>
          </div>
          <div className="flex flex-wrap items-center gap-2 text-xs">
            <span style={{ color: "var(--text-3)" }}>پیشنهاد:</span>
            {ELEMENT_HINTS.map((h) => (
              <Button key={h.css} variant="ghost" size="sm" type="button" onClick={() => set("element", h.css)}>
                {h.label}
              </Button>
            ))}
            {meta.sites.map((s) => (
              <Button key={s.key} variant="ghost" size="sm" type="button" onClick={() => set("page_path", s.page_path)} title={s.page_path}>
                سایتِ «{s.name}»
              </Button>
            ))}
            <Button variant="ghost" size="sm" type="button" onClick={() => set("page_path", "")}>
              همهٔ صفحه‌ها
            </Button>
          </div>
        </div>

        <div className="space-y-3">
          <h3 className="text-sm font-bold">نسخه‌ها</h3>
          {draft.variants.map((v, i) => (
            <div key={i} className="rounded-xl p-3" style={{ border: "1px solid var(--line)" }} data-testid={`ab-variant-${i}`}>
              <div className="grid gap-3 sm:grid-cols-[5rem_1fr_6rem_auto]">
                <Field label="کلید">
                  <Input value={v.key} onChange={(e) => setVariant(i, { key: e.target.value })} disabled={locked} dir="ltr" />
                </Field>
                <Field label="نام">
                  <Input value={v.name} onChange={(e) => setVariant(i, { name: e.target.value })} disabled={locked} placeholder={i === 0 ? "نسخهٔ اصلی" : "نسخهٔ تازه"} />
                </Field>
                <Field label={`وزن (${shareText(Number.parseInt(v.weight, 10) || 0, draft.variants.map((x) => ({ weight: Number.parseInt(x.weight, 10) || 0 })))})`}>
                  <Input value={v.weight} onChange={(e) => setVariant(i, { weight: e.target.value })} disabled={locked} inputMode="numeric" dir="ltr" />
                </Field>
                <div className="flex items-end gap-2">
                  <label className="flex items-center gap-1 text-sm">
                    <input type="radio" name="ab-control" checked={v.is_control} onChange={() => setVariant(i, { is_control: true })} disabled={locked} />
                    نسخهٔ پایه
                  </label>
                  {draft.variants.length > 2 && !locked && (
                    <Button variant="ghost" size="sm" type="button" onClick={() => removeVariant(i)} aria-label="حذفِ نسخه">
                      حذف
                    </Button>
                  )}
                </div>
              </div>
              {!v.is_control && (
                <div className="mt-3 grid gap-3 sm:grid-cols-3">
                  <Field label="متنِ تازهٔ المان">
                    <Input value={v.text} onChange={(e) => setVariant(i, { text: e.target.value })} disabled={locked} placeholder="همین حالا بخرید" data-testid={`ab-text-${i}`} />
                  </Field>
                  <Field label="سبکِ CSS (اختیاری)">
                    <Input value={v.css} onChange={(e) => setVariant(i, { css: e.target.value })} disabled={locked} placeholder="background:#0a0;color:#fff" dir="ltr" />
                  </Field>
                  <Field label="پیوندِ تازه (اختیاری)">
                    <Input value={v.href} onChange={(e) => setVariant(i, { href: e.target.value })} disabled={locked} placeholder="/checkout?plan=b" dir="ltr" />
                  </Field>
                  <label className="flex items-center gap-2 text-sm sm:col-span-3">
                    <input type="checkbox" checked={v.hide} onChange={(e) => setVariant(i, { hide: e.target.checked })} disabled={locked} />
                    این المان را در این نسخه پنهان کن
                  </label>
                </div>
              )}
            </div>
          ))}
          {draft.variants.length < meta.max_variants && !locked && (
            <Button variant="secondary" size="sm" type="button" onClick={addVariant}>
              + نسخهٔ دیگر
            </Button>
          )}
        </div>

        <div className="space-y-3">
          <h3 className="text-sm font-bold">هدف: چه چیزی «موفقیت» است؟</h3>
          <div className="grid gap-4 sm:grid-cols-3">
            <Field label="رویدادِ هدف">
              <Select value={draft.goal_event_type} onChange={(e) => set("goal_event_type", e.target.value)} data-testid="ab-goal">
                {meta.goal_events.map((g) => (
                  <option key={g.key} value={g.key}>
                    {g.label}
                  </option>
                ))}
              </Select>
            </Field>
            <Field label="نامِ رویداد (اختیاری)" hint={goalNeedsName ? "نامِ رویدادِ سفارشی، مثلاً clicked_phone" : "فقط رویدادهایی با همین نام"}>
              <Input value={draft.goal_event_name} onChange={(e) => set("goal_event_name", e.target.value)} dir="ltr" />
            </Field>
            <Field label="مسیرِ هدف (اختیاری)" hint="مثلاً /thanks تا فقط آن صفحه هدف حساب شود">
              <Input value={draft.goal_path} onChange={(e) => set("goal_path", e.target.value)} dir="ltr" />
            </Field>
          </div>
        </div>

        <ErrorBox message={error} />
        <div className="flex flex-wrap gap-2">
          <Button type="button" onClick={onSave} disabled={busy} data-testid="ab-save">
            {busy ? <Spinner size={14} /> : null}
            {isNew ? "ساختِ آزمایش" : "ذخیره"}
          </Button>
          <Button variant="secondary" type="button" onClick={onCancel} disabled={busy}>
            انصراف
          </Button>
        </div>
      </div>
    </Card>
  );
}

/**
 * کامپوننت «ExperimentCard»: کارتِ یک آزمایش با نشانِ وضعیت و دکمه‌های نتیجه / شروع‌ـ‌توقف / ویرایش / حذف.
 * ورودی: exp، goal (برچسبِ فارسیِ هدف، نه کلیدِ انگلیسی)، open (نتیجه باز است)، busy، و callbackها. خروجی: JSX. اثر جانبی ندارد.
 */
function ExperimentCard(props: {
  exp: Experiment;
  goal: string;
  open: boolean;
  busy: boolean;
  onResults: () => void;
  onStart: () => void;
  onStop: () => void;
  onEdit: () => void;
  onDelete: () => void;
  children?: ReactNode;
}) {
  const { exp, goal, open, busy, onResults, onStart, onStop, onEdit, onDelete, children } = props;
  return (
    <Card>
      <div className="space-y-3" data-testid={`ab-card-${exp.key}`}>
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h3 className="text-base font-bold">{exp.name}</h3>
              <Badge tone={STATUS_TONE[exp.status]}>{STATUS_LABEL[exp.status]}</Badge>
            </div>
            <p className="mt-1 text-xs leading-6" style={{ color: "var(--text-3)" }}>
              صفحه: <span dir="ltr">{exp.page_path || "همهٔ صفحه‌ها"}</span> · المان: <span dir="ltr">{exp.element || "—"}</span> · هدف: {goal}
              {exp.goal_event_name ? ` («${exp.goal_event_name}»)` : ""} · نسخه‌ها: {exp.variants.map((v) => v.key).join("، ")}
            </p>
            <p className="text-xs" style={{ color: "var(--text-3)" }}>
              کلید: <span dir="ltr">{exp.key}</span> — برای دیدنِ یک نسخه بدونِ اثر روی آمار، به آخرِ آدرسِ صفحه <span dir="ltr">?nmi_ab={exp.key}:B</span> را اضافه کنید.
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <Button variant={open ? "primary" : "secondary"} size="sm" onClick={onResults} data-testid={`ab-results-btn-${exp.key}`}>
              نتیجه
            </Button>
            {exp.status === "running" ? (
              <Button variant="secondary" size="sm" onClick={onStop} disabled={busy} data-testid={`ab-stop-${exp.key}`}>
                توقف
              </Button>
            ) : (
              <Button size="sm" onClick={onStart} disabled={busy} data-testid={`ab-start-${exp.key}`}>
                {exp.status === "stopped" ? "شروعِ دوباره (از صفر)" : "شروع"}
              </Button>
            )}
            <Button variant="secondary" size="sm" onClick={onEdit} disabled={busy}>
              ویرایش
            </Button>
            {exp.status !== "running" && (
              <Button variant="danger" size="sm" onClick={onDelete} disabled={busy}>
                حذف
              </Button>
            )}
          </div>
        </div>
        {children}
      </div>
    </Card>
  );
}

/**
 * کامپوننت صفحهٔ «آزمایش A/B».
 * بدونِ props. وضعیت: فهرست، گزینه‌ها (meta)، فرمِ باز، آزمایشِ بازِ نتیجه و گزارشش.
 * اثر جانبی: فراخوانی API ِ `/insight/ab/…`؛ نتیجهٔ آزمایشِ در حال اجرا هر ۳۰ ثانیه تازه می‌شود. خروجی: JSX.
 */
export default function AbTestsPage() {
  const [list, setList] = useState<Experiment[] | null>(null);
  const [meta, setMeta] = useState<Meta | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [form, setForm] = useState<{ id: number | null; draft: Draft; locked: boolean } | null>(null);
  const [formError, setFormError] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [openId, setOpenId] = useState<number | null>(null);
  const [report, setReport] = useState<Report | null>(null);

  /** فهرست و گزینه‌ها را از سرور می‌خواند. */
  const load = useCallback(async () => {
    try {
      const [rows, m] = await Promise.all([listExperiments(), abMeta()]);
      setList(rows);
      setMeta(m);
      setError(null);
    } catch (e) {
      setError(errorMessage(e));
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  /** نتیجهٔ آزمایشِ بازشده را (دوباره) می‌خواند؛ اگر آزمایش دیگر نیست (۴۰۴، مثلاً حذف شده) فقط نتیجه را می‌بندد و خطا نشان نمی‌دهد. */
  const loadReport = useCallback(async (id: number) => {
    try {
      setReport(await experimentReport(id));
    } catch (e) {
      if ((e as { response?: { status?: number } })?.response?.status === 404) {
        setOpenId((cur) => (cur === id ? null : cur));
      } else {
        setError(errorMessage(e));
      }
    }
  }, []);

  useEffect(() => {
    if (openId === null) {
      setReport(null);
      return undefined;
    }
    void loadReport(openId);
    const t = window.setInterval(() => void loadReport(openId), REFRESH_MS);
    return () => window.clearInterval(t);
  }, [openId, loadReport]);

  /**
   * یک عملِ شبکه‌ای را با نشانِ «در حال انجام» و نمایشِ خطا اجرا می‌کند و بعد فهرست را تازه می‌کند.
   * `closedId`: شناسهٔ آزمایشی که این عمل حذفش می‌کند؛ اگر نتیجه‌اش باز بود بسته می‌شود و گزارشش دیگر خوانده نمی‌شود.
   */
  const act = async (label: string, fn: () => Promise<unknown>, closedId?: number) => {
    setBusy(label);
    setError(null);
    try {
      await fn();
      if (closedId !== undefined && closedId === openId) setOpenId(null);
      await load();
      if (openId !== null && openId !== closedId) await loadReport(openId);
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(null);
    }
  };

  /** فرم را ذخیره می‌کند (ساخت یا ویرایش)؛ خطای اعتبارسنجی همان‌جا زیرِ فرم می‌آید. */
  const save = async () => {
    if (!form) return;
    const problem = draftError(form.draft);
    if (problem) {
      setFormError(problem);
      return;
    }
    setBusy("save");
    setFormError(null);
    try {
      const body = draftToPayload(form.draft);
      if (form.id === null) await createExperiment(body);
      else await updateExperiment(form.id, form.locked ? { ...body, variants: undefined } : body);
      setForm(null);
      await load();
    } catch (e) {
      setFormError(errorMessage(e));
    } finally {
      setBusy(null);
    }
  };

  if (error && list === null) {
    return (
      <div className="space-y-4">
        <PageHeader title="آزمایش A/B" />
        <ErrorBox message={error} />
      </div>
    );
  }
  if (list === null || meta === null) {
    return (
      <div className="py-10 text-center">
        <Spinner />
      </div>
    );
  }

  return (
    <div className="space-y-5">
      <PageHeader
        title="آزمایش A/B"
        subtitle="دو نسخه از یک صفحه یا دکمه را به‌طور تصادفی به بازدیدکننده‌ها نشان بدهید و ببینید کدام نتیجهٔ بهتری می‌دهد. هر بازدیدکننده همیشه همان نسخه را می‌بیند."
        actions={
          <Button onClick={() => { setFormError(null); setForm({ id: null, draft: emptyDraft(), locked: false }); }} disabled={form !== null} data-testid="ab-new">
            آزمایشِ تازه
          </Button>
        }
      />
      <ErrorBox message={error} />
      {form && (
        <ExperimentForm
          draft={form.draft}
          meta={meta}
          locked={form.locked}
          busy={busy === "save"}
          error={formError}
          isNew={form.id === null}
          onChange={(d) => setForm({ ...form, draft: d })}
          onSave={() => void save()}
          onCancel={() => setForm(null)}
        />
      )}
      {list.length === 0 && !form ? (
        <Card>
          <EmptyState
            title="هنوز آزمایشی نساخته‌اید"
            description="با «آزمایشِ تازه» شروع کنید: یک صفحه و یک المان (مثلاً دکمهٔ خرید) را انتخاب کنید، نسخهٔ B را بنویسید و آزمایش را شروع کنید. ردیاب خودش نسخه‌ها را پخش و نتیجه را حساب می‌کند."
          />
        </Card>
      ) : (
        list.map((exp) => (
          <ExperimentCard
            key={exp.id}
            exp={exp}
            goal={goalLabel(meta.goal_events, exp.goal_event_type)}
            open={openId === exp.id}
            busy={busy !== null}
            onResults={() => setOpenId(openId === exp.id ? null : exp.id)}
            onStart={() => void act("start", () => startExperiment(exp.id))}
            onStop={() => void act("stop", () => stopExperiment(exp.id))}
            onEdit={() => { setFormError(null); setForm({ id: exp.id, draft: draftFromExperiment(exp), locked: exp.status === "running" }); }}
            onDelete={() => { if (window.confirm(`آزمایشِ «${exp.name}» حذف شود؟ نتیجه‌های ثبت‌شدهٔ آن در آمار می‌ماند.`)) void act("delete", () => deleteExperiment(exp.id), exp.id); }}
          >
            {openId === exp.id ? (report && report.experiment.id === exp.id ? <ResultsPanel report={report} minPerArm={meta.min_per_arm} /> : <Spinner />) : null}
          </ExperimentCard>
        ))
      )}
      <Card>
        <h3 className="mb-2 text-sm font-bold">چطور کار می‌کند؟</h3>
        <ol className="list-decimal space-y-1 ps-5 text-sm leading-7" style={{ color: "var(--text-2)" }}>
          <li>یک آزمایش بسازید: صفحه، المان و نسخهٔ B (متن، رنگ، پیوند یا پنهان‌کردن) را بنویسید و هدف را انتخاب کنید (مثلاً «خرید»).</li>
          <li>«شروع» را بزنید. ردیابِ سایت (پنل و سایت‌های منتشرشده) به هر بازدیدکننده یکی از نسخه‌ها را نشان می‌دهد و همان را برایش نگه می‌دارد. شروع و توقف تا چند ثانیه (معمولاً کمتر از ۵ ثانیه) بعد روی همهٔ بازدیدکننده‌ها اعمال می‌شود.</li>
          <li>صبر کنید تا برای هر نسخه دست‌کم ۳۰ بازدیدکننده بیاید؛ «نتیجه» می‌گوید «هنوز کافی نیست» یا «برنده: …».</li>
          <li>برنده را در خودِ سایت ثابت کنید و آزمایش را «توقف» بزنید.</li>
        </ol>
      </Card>
    </div>
  );
}
