/**
 * زبانه‌های «هویتِ کانال» جز فرمِ ویرایش: ویزارد (پیشنهاد با شاهد)، امتیازِ هم‌خوانی و سنجشِ یک متن با اصلاحِ یک‌کلیکی،
 * پنلِ الگوریتمِ منبع‌دار و تاریخچهٔ نسخه‌ها با بازگشت.
 * نمادهای اصلی: WizardPanel()، ConsistencyPanel()، AlgorithmPanel()، HistoryPanel().
 * وابسته به: components/ui.tsx، features/identity/api.ts.
 * استفاده می‌شود در: features/identity/ChannelIdentityPage.tsx.
 */

import { useEffect, useState } from "react";

import { errorMessage } from "../../api/client";
import { Alert, Badge, Button, Card, Field, SectionTitle, Select, Spinner, TextArea, fa } from "../../components/ui";
import {
  type AlgorithmResponse,
  type Consistency,
  type GuardFix,
  type GuardReport,
  type Identity,
  type IdentityVersion,
  type WizardProposal,
  checkText,
  fixText,
  loadAlgorithm,
  loadConsistency,
  loadHistory,
  loadWizard,
  rollbackTo,
} from "./api";

/** برچسبِ فارسیِ مسیرِ فیلد در شاهدِ ویزارد. */
const PATH_FA: Record<string, string> = {
  "goal.primary": "هدفِ اصلی",
  "niche.topic": "موضوعِ اصلی",
  "niche.summary": "خلاصهٔ حوزه",
  "niche.keywords": "واژه‌های کلیدی",
  "audience.summary": "مخاطب",
  "visual.colors": "رنگ‌های برند",
  "visual.fonts": "فونت",
  "visual.filter": "فیلتر / ظاهر",
  "visual.caption.length": "طولِ کپشن",
  "visual.caption.emoji": "سیاستِ شکلک",
  "visual.caption.hashtag_min": "بازهٔ هشتگ",
  "visual.caption.branded_hashtag": "هشتگِ برند",
  "voice.tone": "لحنِ صدا",
  "voice.formality": "سطحِ زبان",
  "rhythm.posts_per_week": "ریتمِ هفتگی",
  "pillars": "ستون‌های محتوا",
  never: "«هرگز نکن»ها",
};
const CONF_FA = { high: "اطمینانِ بالا", medium: "اطمینانِ متوسط", low: "حدس؛ تأیید کنید" } as const;
const CONF_TONE = { high: "ok", medium: "info", low: "warn" } as const;
const VERDICT_FA = { ok: "هم‌خوان", warn: "کمی منحرف", drift: "منحرف" } as const;
const VERDICT_TONE = { ok: "ok", warn: "warn", drift: "bad" } as const;
const AXIS_FA: Record<string, string> = { topic: "موضوع", style: "سبک", tone: "لحن" };

/**
 * کامپوننت «WizardPanel»: پیشنهادِ هویت از داده‌های فروشگاه با شاهدِ هر فیلد؛ «پر کردنِ فرم» فقط پیش‌نویس را عوض می‌کند و ذخیره
 * با تأییدِ کاربر در زبانهٔ «هویت» است.
 */
export function WizardPanel({ storeId, onApply }: { storeId: string; onApply: (data: Identity) => void }) {
  const [p, setP] = useState<WizardProposal | null>(null);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => {
    loadWizard(storeId).then(setP).catch((e) => setErr(errorMessage(e)));
  }, [storeId]);
  if (err) return <Alert tone="bad">{err}</Alert>;
  if (!p) return <div className="py-8 text-center"><Spinner /></div>;
  return (
    <div className="space-y-4" data-testid="wizard-panel">
      <Alert tone="brand" title="چطور کار می‌کند">
        از داده‌های خودِ فروشگاه (توضیح و پروفایلِ برند، شخصیتِ گفتار، محصول‌ها، کپشن‌های گذشته و برنامهٔ بازاریابی) یک پیش‌نویس ساخته می‌شود. هر
        فیلد منبعش را می‌گوید؛ چیزی که شاهد نداشته باشد خالی می‌ماند. «پر کردنِ فرم» فقط فرم را پر می‌کند؛ ذخیره فقط وقتی انجام می‌شود که شما
        مرور و تأیید کنید.
      </Alert>
      <Card>
        <SectionTitle>منبع‌هایی که خوانده شد</SectionTitle>
        <div className="ci-chips">
          {p.sources.map((s) => (
            <Badge key={s.label} tone={s.count ? "ok" : "neutral"}>
              {s.label}: {fa(s.count)}
            </Badge>
          ))}
        </div>
      </Card>
      {p.empty ? (
        <Alert tone="warn" title="دادهٔ کافی نیست">
          چیزی در فروشگاه پیدا نشد که پیشنهادی از آن بسازیم. فرمِ «هویت» را خودتان پر کنید؛ بعد از ساختنِ محصول، برنامه و کپشن دوباره بیایید.
        </Alert>
      ) : (
        <Card>
          <SectionTitle
            action={
              <Button onClick={() => onApply(p.data)} data-testid="wizard-apply">
                پر کردنِ فرم با این پیشنهاد
              </Button>
            }
          >
            پیشنهاد و شاهدها
          </SectionTitle>
          <ul className="ci-evidence">
            {Object.entries(p.evidence).map(([path, srcs]) => (
              <li key={path}>
                <strong>{PATH_FA[path] ?? path}</strong>
                <Badge tone={CONF_TONE[p.confidence[path] ?? "medium"]}>{CONF_FA[p.confidence[path] ?? "medium"]}</Badge>
                <span className="ci-muted"> {srcs.join(" · ")}</span>
              </li>
            ))}
          </ul>
          {p.notes.length > 0 && (
            <ul className="ci-notes">
              {p.notes.map((n) => (
                <li key={n}>{n}</li>
              ))}
            </ul>
          )}
        </Card>
      )}
    </div>
  );
}

/** نوارِ یک امتیاز (۰..۱۰۰) با رنگِ وضعیت. */
function Bar({ label, value }: { label: string; value: number }) {
  const tone = value >= 80 ? "ok" : value >= 62 ? "warn" : "bad";
  return (
    <div className="ci-bar" aria-label={`${label} ${value}`}>
      <span className="ci-bar-label">{label}</span>
      <span className="ci-bar-track">
        <span className={`ci-bar-fill ci-${tone}`} style={{ width: `${Math.max(2, Math.min(100, value))}%` }} />
      </span>
      <span className="ci-bar-num">{fa(Math.round(value))}</span>
    </div>
  );
}

/**
 * نمایشِ یک گزارشِ نگهبان با هشدارها و دکمهٔ اصلاحِ یک‌کلیکی.
 * `hide`: اصلاح‌هایی که این‌جا دکمه نمی‌گیرند (مثلاً «بازنویسی در حوزه» در ابزارِ متنِ آزاد که فقط روی کارهای برنامه کار می‌کند؛ ۱۲/۲۰).
 */
export function ReportView({ report, onFix, busy, hide = [] }: { report: GuardReport; onFix?: (fix: GuardFix) => void; busy?: boolean; hide?: string[] }) {
  return (
    <div className="space-y-2" data-testid="guard-report">
      <div className="ci-score-row">
        <span className={`ci-score ci-${VERDICT_TONE[report.verdict]}`} data-testid="guard-score">
          {fa(Math.round(report.score))}
        </span>
        <Badge tone={VERDICT_TONE[report.verdict]}>{VERDICT_FA[report.verdict]}</Badge>
        <div className="ci-bars">
          <Bar label="موضوع" value={report.topic} />
          <Bar label="سبک" value={report.style} />
          <Bar label="لحن" value={report.tone} />
        </div>
      </div>
      {report.warnings.length === 0 && <Alert tone="ok">با هویتِ کانال می‌خواند؛ هشداری نیست.</Alert>}
      {report.warnings.map((w) => (
        <Alert key={w.code} tone={w.severity === "high" ? "bad" : w.severity === "mid" ? "warn" : "info"} title={`${AXIS_FA[w.axis]}: ${w.text}`}>
          {w.fix && onFix && !hide.includes(w.fix.action) && (
            <Button size="sm" variant="secondary" disabled={busy} onClick={() => onFix(w.fix as GuardFix)} data-testid={`fix-${w.fix.action}`}>
              {w.fix.label}
            </Button>
          )}
          {w.fix && hide.includes(w.fix.action) && w.fix.action === "refocus_niche" && (
            <span className="text-sm" style={{ color: "var(--text-2)" }} data-testid="refocus-hint">
              متن را در حوزهٔ کانال بازنویسی کنید؛ برای کارهای برنامهٔ بازاریابی دکمهٔ «بازنویسی در حوزهٔ کانال» با هوش مصنوعی هست.
            </span>
          )}
        </Alert>
      ))}
    </div>
  );
}

/**
 * کامپوننت «ConsistencyPanel»: امتیازِ ثباتِ کانال روی N محتوای اخیر + ابزارِ «یک متن را بسنج» با اصلاحِ یک‌کلیکی.
 */
export function ConsistencyPanel({ storeId, hasIdentity }: { storeId: string; hasIdentity: boolean }) {
  const [n, setN] = useState(20);
  const [data, setData] = useState<Consistency | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [text, setText] = useState("");
  const [kind, setKind] = useState("post");
  const [report, setReport] = useState<GuardReport | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!hasIdentity) return;
    setData(null);
    loadConsistency(storeId, n).then(setData).catch((e) => setErr(errorMessage(e)));
  }, [storeId, n, hasIdentity]);

  const run = async (t = text) => {
    setBusy(true);
    setErr(null);
    try {
      setReport(await checkText(storeId, { text: t, kind }));
    } catch (e) {
      setErr(errorMessage(e));
    } finally {
      setBusy(false);
    }
  };
  const applyFix = async (fix: GuardFix) => {
    setBusy(true);
    try {
      const out = await fixText(storeId, text, fix, kind);
      setText(out.text);
      setReport(out.report);
    } catch (e) {
      setErr(errorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  if (!hasIdentity) return <Alert tone="warn" title="هویتِ کانال هنوز ثبت نشده">اول زبانهٔ «هویت» را پر و ذخیره کنید؛ بعد امتیازِ هم‌خوانی و سنجشِ متن کار می‌کند.</Alert>;
  return (
    <div className="space-y-4" data-testid="consistency-panel">
      {err && <Alert tone="bad">{err}</Alert>}
      <Card>
        <SectionTitle
          action={
            <Select value={n} onChange={(e) => setN(Number(e.target.value))} aria-label="تعدادِ محتوای اخیر">
              {[10, 20, 30, 50].map((x) => (
                <option key={x} value={x}>
                  {fa(x)} محتوای اخیر
                </option>
              ))}
            </Select>
          }
        >
          امتیازِ ثباتِ کانال
        </SectionTitle>
        {!data ? (
          <div className="py-6 text-center"><Spinner /></div>
        ) : data.n === 0 ? (
          <p className="ci-muted">هنوز محتوایی تأیید یا منتشر نشده تا سنجیده شود. هر کاری را در «برنامهٔ بازاریابی» تأیید کنید یا کمپینی را تأیید/منتشر کنید.</p>
        ) : (
          <div className="space-y-3">
            <div className="ci-score-row">
              <span className={`ci-score ci-${(data.score ?? 0) >= 80 ? "ok" : (data.score ?? 0) >= 62 ? "warn" : "bad"}`} data-testid="consistency-score">
                {fa(Math.round(data.score ?? 0))}
              </span>
              <span className="ci-muted">از {fa(data.n)} محتوا</span>
              {data.trend !== null && <Badge tone={data.trend >= 0 ? "ok" : "warn"}>روند: {data.trend >= 0 ? "بهتر شده" : "ضعیف‌تر شده"} ({fa(Math.abs(data.trend))})</Badge>}
              <div className="ci-bars">
                {Object.entries(data.axes).map(([k, v]) => (
                  <Bar key={k} label={AXIS_FA[k] ?? k} value={v} />
                ))}
              </div>
            </div>
            {data.pillar_balance.length > 0 && (
              <div>
                <div className="ci-sub">توازنِ ستون‌ها (هدف ⇐ واقعی)</div>
                <ul className="ci-balance">
                  {data.pillar_balance.map((p) => (
                    <li key={p.key}>
                      {p.label}: {fa(p.target)}٪ ⇐ {fa(p.actual)}٪
                    </li>
                  ))}
                </ul>
              </div>
            )}
            {data.top_warnings.length > 0 && (
              <div>
                <div className="ci-sub">رایج‌ترین مشکل‌ها</div>
                <ul className="ci-notes">
                  {data.top_warnings.map((w) => (
                    <li key={w.code}>
                      {w.text} <Badge tone="neutral">{fa(w.count)} بار</Badge>
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        )}
      </Card>
      <Card>
        <SectionTitle>یک متن را بسنج</SectionTitle>
        <div className="ci-grid">
          <Field label="قالب">
            <Select value={kind} onChange={(e) => setKind(e.target.value)}>
              <option value="post">پست</option>
              <option value="carousel">کاروسل</option>
              <option value="reel">ریلز</option>
              <option value="story">استوری</option>
            </Select>
          </Field>
        </div>
        <Field label="کپشن یا متنِ گوینده">
          <TextArea rows={6} value={text} onChange={(e) => setText(e.target.value)} data-testid="check-text" placeholder="متن را اینجا بچسبانید…" />
        </Field>
        <div className="ci-row">
          <Button onClick={() => void run()} disabled={busy || !text.trim()} data-testid="check-run">
            {busy ? "در حال سنجش…" : "بسنج"}
          </Button>
        </div>
        {report && <ReportView report={report} onFix={applyFix} busy={busy} hide={["refocus_niche"]} />}
      </Card>
    </div>
  );
}

/** وضعِ یک بررسی در پنلِ الگوریتم. */
const STATUS_FA = { pass: "می‌خواند", warn: "نمی‌خواند", info: "اطلاعات", na: "داده کافی نیست" } as const;
const STATUS_TONE = { pass: "ok", warn: "warn", info: "info", na: "neutral" } as const;
const CONF_CLASS_TONE = { official: "ok", reported: "info", inference: "neutral" } as const;

/**
 * کامپوننت «AlgorithmPanel»: اصولِ منبع‌دارِ رتبه‌بندیِ اینستاگرام و بررسیِ برنامهٔ بازاریابی با آن‌ها؛ هر اصل منبع، تاریخ و کلاسِ
 * اطمینانِ خودش را دارد و هشدارِ «تضمین نیست» بالای صفحه است.
 */
export function AlgorithmPanel({ storeId }: { storeId: string }) {
  const [data, setData] = useState<AlgorithmResponse | null>(null);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => {
    loadAlgorithm(storeId).then(setData).catch((e) => setErr(errorMessage(e)));
  }, [storeId]);
  if (err) return <Alert tone="bad">{err}</Alert>;
  if (!data) return <div className="py-8 text-center"><Spinner /></div>;
  return (
    <div className="space-y-4" data-testid="algorithm-panel">
      <Alert tone="warn" title="تضمین نیست">
        {data.disclaimer}
      </Alert>
      {data.summary.percent !== null && (
        <p className="ci-muted" data-testid="algorithm-summary">
          از اصولِ سنجیده‌شده روی برنامهٔ شما: {fa(data.summary.pass)} مورد می‌خواند، {fa(data.summary.warn)} مورد نمی‌خواند ({fa(data.summary.percent)}٪).
        </p>
      )}
      {data.principles.map((p) => (
        <Card key={p.key}>
          <div className="ci-principle-head">
            <strong>{p.title}</strong>
            <Badge tone={STATUS_TONE[p.status]}>{STATUS_FA[p.status]}</Badge>
            <Badge tone={CONF_CLASS_TONE[p.confidence]}>{p.confidence_label}</Badge>
          </div>
          <p className="ci-claim">{p.claim}</p>
          <p className="ci-result" data-testid={`principle-${p.key}`}>
            {p.summary}
          </p>
          <p className="ci-muted">{p.note}</p>
          <ul className="ci-sources">
            {p.sources.map((s) => (
              <li key={s.url}>
                <a href={s.url} target="_blank" rel="noreferrer noopener" dir="ltr">
                  {s.title}
                </a>
                <span className="ci-muted">
                  {" "}
                  — {s.publisher} — {s.date}
                </span>
              </li>
            ))}
          </ul>
        </Card>
      ))}
    </div>
  );
}

/** خلاصهٔ مقدارِ یک فیلد در تفاوتِ نسخه‌ها. */
function show(v: unknown): string {
  if (Array.isArray(v)) return v.length ? v.map((x) => (typeof x === "object" ? JSON.stringify(x) : String(x))).join("، ") : "—";
  if (v && typeof v === "object") return JSON.stringify(v);
  return v === null || v === undefined || v === "" ? "—" : String(v);
}

/**
 * کامپوننت «HistoryPanel»: تاریخچهٔ نسخه‌ها (تازه‌ترین اول) با فهرستِ تغییرها و «بازگشت به این نسخه» که یک نسخهٔ تازه می‌سازد.
 */
export function HistoryPanel({ storeId, version, onRolledBack }: { storeId: string; version: number; onRolledBack: () => void }) {
  const [rows, setRows] = useState<IdentityVersion[] | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    loadHistory(storeId).then(setRows).catch((e) => setErr(errorMessage(e)));
  }, [storeId, version]);
  if (err) return <Alert tone="bad">{err}</Alert>;
  if (!rows) return <div className="py-8 text-center"><Spinner /></div>;
  if (rows.length === 0) return <Alert tone="info">هنوز نسخه‌ای ثبت نشده؛ بعد از اولین ذخیره اینجا می‌آید.</Alert>;
  return (
    <div className="space-y-3" data-testid="history-panel">
      {rows.map((v) => (
        <Card key={v.version}>
          <div className="ci-principle-head">
            <strong>نسخهٔ {fa(v.version)}</strong>
            {v.active && <Badge tone="ok">فعال</Badge>}
            {v.source === "wizard" && <Badge tone="info">ساخته با ویزارد</Badge>}
            {v.source === "rollback" && <Badge tone="neutral">بازگشت</Badge>}
            <span className="ci-muted">
              {new Date(v.created_at).toLocaleString("fa-IR")} {v.by && `· ${v.by}`}
            </span>
            {!v.active && (
              <Button
                size="sm"
                variant="secondary"
                disabled={busy}
                data-testid={`rollback-${v.version}`}
                onClick={async () => {
                  setBusy(true);
                  try {
                    await rollbackTo(storeId, v.version);
                    onRolledBack();
                  } catch (e) {
                    setErr(errorMessage(e));
                  } finally {
                    setBusy(false);
                  }
                }}
              >
                بازگشت به این نسخه
              </Button>
            )}
          </div>
          {v.note && <p className="ci-claim">«{v.note}»</p>}
          {v.changes.length > 0 ? (
            <ul className="ci-notes">
              {v.changes.slice(0, 12).map((c) => (
                <li key={c.path}>
                  <strong>{c.label}:</strong> {show(c.before)} ⇐ {show(c.after)}
                </li>
              ))}
            </ul>
          ) : (
            <p className="ci-muted">{v.version === 1 ? "اولین نسخه" : "بدونِ تغییرِ قابلِ‌نمایش"}</p>
          )}
        </Card>
      ))}
    </div>
  );
}
