/**
 * کارتِ «قاعدهٔ زمانیِ یک دستهٔ کار» در صفحهٔ «برنامهٔ زمانیِ پردازش»: وضعیتِ الان («چه می‌شود و کِی»)، فرمِ تغییرِ زمانِ اجرا،
 * پیش‌نمایشِ زنده پیش از ذخیره، «الان اجرا کن» برای کارهای منتظر و «برگرداندن به پیش‌فرض».
 * نمادهای اصلی: default RuleCard().
 * وابسته به: api/client.ts، components/Icon.tsx، components/ui.tsx، ./model.ts.
 * استفاده می‌شود در: ./index.tsx.
 */

import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import { api, errorMessage } from "../../../../api/client";
import Icon from "../../../../components/Icon";
import { Alert, Badge, Button, Card, ErrorBox, Input, Select, Spinner, fa } from "../../../../components/ui";
import {
  canReset,
  countsText,
  formError,
  formFromCategory,
  needsAfter,
  needsNight,
  nextLabel,
  ruleBody,
  sameForm,
  sourceText,
  stateText,
  stateTone,
  type CategoryReport,
  type Decision,
  type RuleForm,
  type ScheduleReport,
} from "./model";

/** نمادِ هر دسته در سربرگِ کارت */
const ICONS = { download: "download", render: "image", ai_text: "chat", voice: "mic", video: "film" } as const;

/**
 * کارتِ یک دستهٔ کار.
 * ورودی‌ها (props): cat (دسته با قاعده و تصمیمِ الان)، report (سندِ کامل برای برچسب‌ها)، storeId (null = پیش‌فرضِ همه)،
 * onReport (سندِ تازه پس از ذخیره/برگرداندن)، onReload (بارگذاریِ دوبارهٔ سند، مثلاً پس از «الان اجرا کن»).
 * اثر جانبی: PUT/DELETE /compute/schedule/rules/، POST /compute/schedule/preview/ و /compute/schedule/release/.
 * خروجی: JSX.
 */
export default function RuleCard({
  cat,
  report,
  storeId,
  onReport,
  onReload,
}: {
  cat: CategoryReport;
  report: ScheduleReport;
  storeId: number | null;
  onReport: (doc: ScheduleReport) => void;
  onReload: () => Promise<void>;
}) {
  const saved = useMemo(() => formFromCategory(cat), [cat]);
  const [form, setForm] = useState<RuleForm>(saved);
  const [open, setOpen] = useState(true);
  const [busy, setBusy] = useState<"save" | "reset" | "release" | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [preview, setPreview] = useState<Decision | null>(null);
  const [previewError, setPreviewError] = useState<string | null>(null);
  const seq = useRef(0);

  const dirty = !sameForm(saved, form);
  const problem = formError(form);

  // وقتی سند از سرور تازه شد و کاربر چیزی را نیمه‌ویرایش نکرده، فرم با قاعدهٔ ذخیره‌شده هم‌گام می‌شود
  useEffect(() => {
    setForm((f) => (sameForm(f, saved) ? saved : f));
  }, [saved]);

  // پیش‌نمایشِ زنده: «اگر همین را ذخیره کنید چه می‌شود؟» (۴۰۰ میلی‌ثانیه پس از آخرین تغییر؛ بدونِ نوشتن در دیتابیس)
  useEffect(() => {
    if (!dirty || problem) {
      setPreview(null);
      setPreviewError(null);
      return;
    }
    const body = ruleBody(cat.key, form, storeId);
    if (!body) return;
    const mine = ++seq.current;
    const t = window.setTimeout(async () => {
      try {
        const { data } = await api.post<{ decision: Decision }>("/compute/schedule/preview/", body);
        if (mine === seq.current) {
          setPreview(data.decision);
          setPreviewError(null);
        }
      } catch (e) {
        if (mine === seq.current) {
          setPreview(null);
          setPreviewError(errorMessage(e));
        }
      }
    }, 400);
    return () => window.clearTimeout(t);
  }, [form, dirty, problem, cat.key, storeId]);

  /** تغییرِ بخشی از فرم؛ پیام‌های قبلی پاک می‌شوند */
  const edit = (next: Partial<RuleForm>) => {
    setNotice(null);
    setError(null);
    setForm((f) => ({ ...f, ...next }));
  };

  /** ذخیرهٔ قاعده؛ پاسخ سندِ تازهٔ همین دامنه است */
  const save = useCallback(async () => {
    const body = ruleBody(cat.key, form, storeId);
    if (!body) return;
    setBusy("save");
    setError(null);
    try {
      const { data } = await api.put<ScheduleReport>("/compute/schedule/rules/", body);
      onReport(data);
      setNotice("ذخیره شد.");
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(null);
    }
  }, [cat.key, form, storeId, onReport]);

  /** برداشتنِ بازنویسی ⇒ برگشت به پیش‌فرض */
  const reset = async () => {
    setBusy("reset");
    setError(null);
    try {
      const { data } = await api.delete<ScheduleReport>("/compute/schedule/rules/", { params: { category: cat.key, store: storeId ?? "default" } });
      onReport(data);
      setNotice(storeId ? "به پیش‌فرضِ همهٔ فروشگاه‌ها برگشت." : "به پیش‌فرضِ داخلی برگشت.");
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(null);
    }
  };

  /** «الان اجرا کن»: فقط کارهای منتظرِ همین دسته از قاعده آزاد می‌شوند؛ خودِ قاعده عوض نمی‌شود */
  const release = async () => {
    setBusy("release");
    setError(null);
    try {
      const { data } = await api.post<{ released: number; message: string }>("/compute/schedule/release/", { category: cat.key, store: storeId ?? "default" });
      setNotice(data.message);
      await onReload();
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(null);
    }
  };

  const d = cat.decision;
  const afterOptions = Object.entries(report.after_labels).filter(([k]) => cat.key === "download" || k !== "manual");
  const next = d.opens_at && !d.open ? nextLabel(d.opens_at) : "";

  return (
    <Card padded={false}>
      <div className="nmt-sec nmr-card" data-testid={`rule-card-${cat.key}`} data-state={d.state} data-mode={cat.rule.mode}>
        <div className="nmt-head">
          <Icon name={ICONS[cat.key]} size={17} />
          <h2 className="nmr-title">{cat.label}</h2>
          <Badge tone={stateTone(d.state)}>{stateText(d.state)}</Badge>
          <span className="nmt-head-end">
            <Button size="sm" variant="ghost" onClick={() => setOpen((o) => !o)} aria-expanded={open} data-testid={`rule-toggle-${cat.key}`}>
              {open ? "بستن" : "باز کردن"}
            </Button>
          </span>
        </div>

        <p className="nmt-small">{cat.hint}</p>
        <div className="nmr-now" data-testid={`rule-decision-${cat.key}`}>
          <b>الان:</b> {d.text}
          {next && <span className="nmr-next"> (بازشدن: {next})</span>}
        </div>

        {open && (
          <>
            <p className="nmt-small">
              {countsText(cat)} · {sourceText(cat.rule, storeId)}
              {cat.rule.updated_by ? ` · آخرین ویرایش: ${cat.rule.updated_by}` : ""}
            </p>

            <div className="nmr-modes" role="radiogroup" aria-label={`زمانِ اجرای ${cat.label}`}>
              {cat.modes.map((m) => {
                const info = report.modes.find((x) => x.key === m);
                const on = form.mode === m;
                return (
                  <label key={m} className={`nmr-mode${on ? " on" : ""}`}>
                    <input
                      type="radio"
                      name={`mode-${cat.key}`}
                      checked={on}
                      disabled={busy !== null}
                      data-testid={`rule-mode-${cat.key}-${m}`}
                      onChange={() => edit({ mode: m })}
                    />
                    <span>
                      <b>{info?.label ?? m}</b>
                      <span className="nmr-help">{info?.help ?? ""}</span>
                    </span>
                  </label>
                );
              })}
            </div>

            {needsNight(form.mode) && (
              <div className="nmr-row">
                <span>{form.mode === "nightly" ? "هر شب از ساعتِ" : "شب یعنی از ساعتِ"}</span>
                <Input
                  type="time"
                  dir="ltr"
                  className="nmr-time"
                  value={form.night_start}
                  disabled={busy !== null}
                  aria-label="شروعِ شب (به وقتِ تهران)"
                  data-testid={`rule-start-${cat.key}`}
                  onChange={(e) => edit({ night_start: e.target.value })}
                />
                <span>تا</span>
                <Input
                  type="time"
                  dir="ltr"
                  className="nmr-time"
                  value={form.night_end}
                  disabled={busy !== null}
                  aria-label="پایانِ شب (به وقتِ تهران)"
                  data-testid={`rule-end-${cat.key}`}
                  onChange={(e) => edit({ night_end: e.target.value })}
                />
                <span className="nmt-small">(به وقتِ تهران)</span>
              </div>
            )}

            {form.mode === "at" && (
              <div className="nmr-row">
                <span>از تاریخ و ساعتِ</span>
                <Input
                  type="datetime-local"
                  dir="ltr"
                  className="nmr-datetime"
                  value={form.run_at}
                  disabled={busy !== null}
                  aria-label="تاریخ و ساعتِ شروع (به وقتِ تهران)"
                  data-testid={`rule-at-${cat.key}`}
                  onChange={(e) => edit({ run_at: e.target.value })}
                />
                <span className="nmt-small">(به وقتِ تهران)</span>
              </div>
            )}

            {needsAfter(form.mode) && (
              <div className="nmr-row">
                <span>بعد از تمام‌شدنِ آن شب:</span>
                <Select value={form.after} disabled={busy !== null} onChange={(e) => edit({ after: e.target.value })} aria-label="بعد از پایانِ آن شب" data-testid={`rule-after-${cat.key}`}>
                  {afterOptions.map(([k, label]) => (
                    <option key={k} value={k}>
                      {label}
                    </option>
                  ))}
                </Select>
              </div>
            )}

            {problem && dirty && <Alert tone="bad">{problem}</Alert>}
            {dirty && !problem && (
              <div className="nmr-preview" data-testid={`rule-preview-${cat.key}`}>
                <b>اگر ذخیره کنید:</b> {preview ? preview.text : previewError ? previewError : <Spinner size={12} />}
              </div>
            )}

            <div className="nmt-chips">
              <Button onClick={() => void save()} disabled={busy !== null || !dirty || Boolean(problem)} data-testid={`rule-save-${cat.key}`}>
                {busy === "save" ? <Spinner size={13} /> : <Icon name="check" size={13} />} ذخیره
              </Button>
              {dirty && (
                <Button variant="secondary" onClick={() => setForm(saved)} disabled={busy !== null}>
                  انصراف
                </Button>
              )}
              {cat.held > 0 && (
                <Button variant="secondary" onClick={() => void release()} disabled={busy !== null} data-testid={`rule-release-${cat.key}`}>
                  {busy === "release" ? <Spinner size={13} /> : <Icon name="rocket" size={13} />} الان اجرا کن ({fa(cat.held)})
                </Button>
              )}
              {canReset(cat.rule, storeId) && (
                <Button variant="ghost" onClick={() => void reset()} disabled={busy !== null} data-testid={`rule-reset-${cat.key}`}>
                  <Icon name="refresh" size={13} /> برگرداندن به پیش‌فرض
                </Button>
              )}
              {notice && !dirty && <span className="nmr-ok">{notice}</span>}
            </div>
            <ErrorBox message={error} />
          </>
        )}
      </div>
    </Card>
  );
}
