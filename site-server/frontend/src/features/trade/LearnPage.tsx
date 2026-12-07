/**
 * صفحه‌های «آموزش»: درخت و پیشرفتِ دوره (۱۴ فصل)، جست‌وجوی سراسریِ آموزش، صفحهٔ درس (متنِ ساده، مثال، نکته‌ها،
 * «حقیقت‌های متغیر» با منبع و تاریخ و اطمینان، واژه‌های مرتبط و دکمهٔ ابزار)، آزمونِ هر فصل با نمره‌دهیِ سرور و
 * واژه‌نامهٔ قابلِ جست‌وجو.
 * نمادهای اصلی: default CoursePage()، LessonPage()، QuizPage()، GlossaryPage().
 * وابسته به: features/trade/{api,context,ui,format,learnTools}.
 * استفاده می‌شود در: features/trade/routes.tsx.
 * API (سراسری): learn/course|lessons/<key>(/complete)|quiz/<module>|glossary|search.
 */

import { useEffect, useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";

import { Alert, Badge, Button, Card, Input, Select, Spinner } from "../../components/ui";
import { del, get, post, problemOf, useLoad, type Problem, type Rec } from "./api";
import { useTrade } from "./context";
import { money, parseLesson, safeUrl } from "./format";
import { quizBestPct } from "./labels";
import { toolLink } from "./learnTools";
import { ConfidenceBadge, ErrorNote, JDate, Muted, PageHelp, Progress, Section } from "./ui";

/** رندرِ متنِ ساده‌ی درس به عناصرِ امن (بدونِ HTML خام). */
function LessonBody({ body }: { body: string }) {
  return (
    <div className="tr-lesson" data-testid="lesson-body">
      {parseLesson(body).map((b, i) => {
        if (b.type === "h") return <h2 key={i}>{b.text}</h2>;
        if (b.type === "p") return <p key={i}>{b.text}</p>;
        const Tag = b.type === "ul" ? "ul" : "ol";
        return (
          <Tag key={i}>
            {b.items.map((it, j) => (<li key={j}>{it}</li>))}
          </Tag>
        );
      })}
    </div>
  );
}

/** صفحهٔ دوره: فصل‌ها، درس‌ها، پیشرفت و جست‌وجو. */
export default function CoursePage() {
  const { storeId, version } = useTrade();
  const base = `/stores/${storeId}/trade/learn`;
  const course = useLoad(() => get<Rec>("/trade/learn/course/"), [version]);
  const [q, setQ] = useState("");
  const [hits, setHits] = useState<Rec[] | null>(null);
  useEffect(() => {
    if (q.trim().length < 2) {
      setHits(null);
      return;
    }
    const t = window.setTimeout(() => {
      get<{ results: Rec[] }>("/trade/learn/search/", { q: q.trim() }).then((d) => setHits(d.results)).catch(() => setHits([]));
    }, 300);
    return () => window.clearTimeout(t);
  }, [q]);
  const d = course.data;
  // رفتن به گامِ بعد (در گامِ طرف، طرفِ تازهٔ سریع را هم می‌سازد)
  const next = (() => {
    for (const m of d?.modules ?? []) for (const l of m.lessons) if (!l.done) return l;
    return null;
  })();
  return (
    <div className="space-y-4">
      <PageHelp
        id="learn"
        what="دوره‌ای گام‌به‌گام برای کسی که واردات و صادرات را از صفر یاد می‌گیرد: ۱۴ فصل، درس‌های کوتاه، واژه‌نامه و آزمونِ هر فصل. هر چه در برنامه می‌بینید در همین‌جا توضیح داده شده است."
        steps={["از فصلِ ۱ شروع کنید؛ هر درس چند دقیقه است.", "بعد از خواندنِ هر درس «خواندم» را بزنید تا پیشرفتتان ثبت شود.", "آزمونِ فصل را بدهید؛ پاسخِ درست و توضیحِ آن را می‌بینید."]}
        tip="هر عددِ مقرراتی که مدام عوض می‌شود با منبع، تاریخِ بررسی و نشانِ اطمینان نوشته شده؛ همیشه با منبعِ جاری تطبیق دهید."
      />
      {d && (
        <Card>
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="min-w-0">
              <h2 className="text-lg font-extrabold" style={{ color: "var(--text)" }}>{d.course.title_fa}</h2>
              <p className="mt-1 text-sm leading-7" style={{ color: "var(--text-2)" }}>{d.course.summary_fa}</p>
              <Muted>سطح: {d.course.level_fa} — نسخهٔ {money(d.course.version, 0)} — آخرین بازبینی <JDate v={d.course.reviewed_on} /></Muted>
            </div>
            <div style={{ minWidth: 220 }}>
              <div className="mb-1 flex justify-between text-sm" style={{ color: "var(--text-2)" }}><span>{money(d.progress.done, 0)} از {money(d.progress.total, 0)} درس</span><b className="u-num">{money(d.progress.pct, 0)}٪</b></div>
              <Progress pct={d.progress.pct} tone="ok" />
              <div className="mt-2 flex gap-2">
                {next && <Link className="u-btn u-btn-primary u-btn-sm" to={`${base}/lesson/${next.key}`} data-testid="continue-learning">ادامهٔ آموزش</Link>}
                <Link className="u-btn u-btn-secondary u-btn-sm" to={`${base}/glossary`}>واژه‌نامه</Link>
              </div>
            </div>
          </div>
        </Card>
      )}
      <Card>
        <Input placeholder="جست‌وجو در درس‌ها و واژه‌نامه (مثلاً «اینکوترمز» یا «کوتاژ»)" value={q} onChange={(e) => setQ(e.target.value)} data-testid="learn-search" />
        {hits && (
          <div className="mt-2" data-testid="learn-hits">
            {hits.length === 0 && <Muted>چیزی پیدا نشد.</Muted>}
            {hits.map((h) => (
              <div className="tr-row" key={`${h.type}-${h.key}`}>
                <Badge tone={h.type === "lesson" ? "brand" : h.type === "glossary" ? "info" : "neutral"}>{h.type === "lesson" ? "درس" : h.type === "glossary" ? "واژه" : "راهنما"}</Badge>
                <div className="grow">
                  <Link to={h.type === "lesson" ? `${base}/lesson/${h.key}` : h.type === "glossary" ? `${base}/glossary?term=${h.key}` : `${base}`} style={{ color: "var(--brand-strong)" }}>{h.title}</Link>
                </div>
              </div>
            ))}
          </div>
        )}
      </Card>
      <ErrorNote problem={course.error} />
      {course.loading && !d && <div className="flex justify-center py-8"><Spinner /></div>}
      <div className="space-y-3">
        {d?.modules.map((m: Rec) => {
          const done = m.lessons.filter((l: Rec) => l.done).length;
          return (
            <Card key={m.key}>
              <div data-module={m.key}>
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div className="min-w-0">
                    <h3 className="text-base font-extrabold" style={{ color: "var(--text)" }}>{money(m.order, 0)}. {m.title_fa}</h3>
                    <p className="text-sm leading-7" style={{ color: "var(--text-2)" }}>{m.summary_fa}</p>
                  </div>
                  <div style={{ minWidth: 150 }}>
                    <Muted>{money(done, 0)} از {money(m.lessons.length, 0)} درس</Muted>
                    <Progress pct={(done / Math.max(1, m.lessons.length)) * 100} tone="ok" />
                  </div>
                </div>
                <ul className="mt-2">
                  {m.lessons.map((l: Rec) => (
                    <li key={l.key} className="tr-row">
                      <span style={{ color: l.done ? "var(--ok)" : "var(--text-3)", width: 18 }}>{l.done ? "✓" : "○"}</span>
                      <div className="grow"><Link to={`${base}/lesson/${l.key}`} style={{ color: "var(--text)" }} className={l.done ? "tr-done" : ""}>{l.title_fa}</Link></div>
                      <Muted>{money(l.minutes, 0)} دقیقه</Muted>
                    </li>
                  ))}
                </ul>
                {m.has_quiz && (
                  <div className="mt-2 flex items-center gap-2">
                    <Link className="u-btn u-btn-secondary u-btn-sm" to={`${base}/quiz/${m.key}`}>آزمونِ این فصل</Link>
                    {quizBestPct(m.quiz_best) !== null && <Badge tone={(m.quiz_best?.passed ?? (quizBestPct(m.quiz_best) as number) >= 60) ? "ok" : "warn"}>بهترین نمره: {money(quizBestPct(m.quiz_best), 0)}٪</Badge>}
                  </div>
                )}
              </div>
            </Card>
          );
        })}
      </div>
    </div>
  );
}

/** صفحهٔ یک درس. */
export function LessonPage() {
  const { key = "" } = useParams<{ key: string }>();
  const { storeId, openSettings, bump } = useTrade();
  const nav = useNavigate();
  const base = `/stores/${storeId}/trade`;
  const q = useLoad(() => get<Rec>(`/trade/learn/lessons/${key}/`), [key]);
  const [problem, setProblem] = useState<Problem | null>(null);
  const l = q.data;
  useEffect(() => { window.scrollTo({ top: 0 }); }, [key]);
  if (!l) return q.error ? <ErrorNote problem={q.error} /> : <div className="flex justify-center py-10"><Spinner /></div>;
  const tool = toolLink(l.tool_hint);
  // روشن/خاموش‌کردن (و ماندن در حافظهٔ مرورگر یا ثبت در سرور)
  const toggle = async () => {
    try {
      if (l.done) await del(`/trade/learn/lessons/${key}/complete/`);
      else await post(`/trade/learn/lessons/${key}/complete/`);
      q.reload();
      bump();
    } catch (e) {
      setProblem(problemOf(e));
    }
  };
  return (
    <div className="space-y-4" data-testid="lesson-page" data-lesson={l.key}>
      <Link to={`${base}/learn`} className="u-back">بازگشت به دوره</Link>
      <PageHelp
        id="lesson"
        what="یک درسِ کوتاه از دورهٔ تجارتِ خارجی: متنِ ساده، مثالِ عددی، نکته‌های کلیدی و واژه‌های همین درس. هر عددِ مقرراتی با منبع و تاریخِ بررسی آمده است."
        steps={["درس را بخوانید و مثال را با عددهای خودتان بسنجید.", "«خواندم» را بزنید تا پیشرفتتان ثبت شود.", "اگر دکمهٔ «همین را در برنامه امتحان کنید» هست، همان ابزار را باز کنید؛ آخرِ فصل هم آزمونش را بدهید."]}
        tip="عددهای مقرراتیِ «حقیقت‌های متغیر» مدام عوض می‌شوند؛ پیش از تکیه، با منبعِ جاری یا ترخیص‌کار تطبیق دهید."
      />
      <Card>
        <Muted>{l.module_title} — {money(l.minutes, 0)} دقیقه</Muted>
        <h2 className="mt-1 text-xl font-extrabold" style={{ color: "var(--text)" }}>{l.title_fa}</h2>
        <div className="mt-3"><LessonBody body={l.body} /></div>
        {l.example && (
          <div className="tr-note mt-4" data-tone="info"><b>مثال:</b> {l.example}</div>
        )}
        {(l.key_points ?? []).length > 0 && (
          <div className="mt-4">
            <h3 className="mb-1 text-sm font-extrabold" style={{ color: "var(--text)" }}>نکته‌های کلیدی</h3>
            <ul className="ms-5 list-disc leading-8" style={{ color: "var(--text-2)" }}>{l.key_points.map((k: string, i: number) => (<li key={i}>{k}</li>))}</ul>
          </div>
        )}
      </Card>
      {(l.changing_facts ?? []).length > 0 && (
        <Section title="حقیقت‌هایی که مدام عوض می‌شوند">
          <p className="mb-2 text-xs leading-6" style={{ color: "var(--text-3)" }}>این‌ها مقرراتی‌اند که تغییر می‌کنند. هر کدام با منبع و تاریخِ آخرین بررسی نوشته شده؛ پیش از تکیه، با منبعِ جاری و کارشناس تطبیق دهید.</p>
          {l.changing_facts.map((f: Rec, i: number) => (
            <div className="tr-row" key={i}>
              <div className="grow">
                <div className="title">{f.text}</div>
                <Muted>
                  منبع: {safeUrl(f.source_url) ? <a href={safeUrl(f.source_url)} target="_blank" rel="noopener noreferrer" style={{ color: "var(--brand-strong)" }}>{f.source_title}</a> : f.source_title} — بررسی‌شده در <JDate v={f.checked_on} />
                </Muted>
              </div>
              <ConfidenceBadge c={f.confidence} />
            </div>
          ))}
        </Section>
      )}
      {(l.glossary ?? []).length > 0 && (
        <Section title="واژه‌های این درس">
          <div className="space-y-2">
            {l.glossary.map((g: Rec) => (
              <details key={g.key} className="rounded-xl p-3" style={{ border: "1px solid var(--line)" }}>
                <summary className="cursor-pointer text-sm font-bold" style={{ color: "var(--text)" }}>{g.term_fa} <span dir="ltr" style={{ color: "var(--text-3)" }}>{g.term_en}{g.abbreviation ? ` (${g.abbreviation})` : ""}</span></summary>
                <p className="mt-1 text-sm leading-7" style={{ color: "var(--text-2)" }}>{g.definition_fa}</p>
                {g.example_fa && <Muted>مثال: {g.example_fa}</Muted>}
              </details>
            ))}
          </div>
        </Section>
      )}
      <ErrorNote problem={problem} />
      <Card>
        <div className="flex flex-wrap items-center gap-2">
          <Button type="button" variant={l.done ? "secondary" : "primary"} onClick={toggle} data-testid="lesson-done">{l.done ? "✓ خواندم (برگرداندن)" : "خواندم"}</Button>
          {tool && (tool.to === "#settings" ? <Button type="button" variant="secondary" onClick={openSettings}>همین را در برنامه امتحان کنید: {tool.label}</Button> : <Link className="u-btn u-btn-secondary" to={`${base}/${tool.to}`} data-testid="lesson-tool">همین را در برنامه امتحان کنید: {tool.label}</Link>)}
          <span className="grow" />
          {l.prev && <Button type="button" variant="ghost" onClick={() => nav(`${base}/learn/lesson/${l.prev}`)}>→ درسِ قبل</Button>}
          {l.next && <Button type="button" variant="ghost" onClick={() => nav(`${base}/learn/lesson/${l.next}`)} data-testid="lesson-next">درسِ بعد ←</Button>}
          <Link className="u-btn u-btn-ghost" to={`${base}/learn/quiz/${l.module}`}>آزمونِ فصل</Link>
        </div>
      </Card>
    </div>
  );
}

/** صفحهٔ آزمونِ یک فصل. */
export function QuizPage() {
  const { module = "" } = useParams<{ module: string }>();
  const { storeId, bump } = useTrade();
  const base = `/stores/${storeId}/trade/learn`;
  const q = useLoad(() => get<Rec>(`/trade/learn/quiz/${module}/`), [module]);
  const [answers, setAnswers] = useState<Array<number | null>>([]);
  const [result, setResult] = useState<Rec | null>(null);
  const [problem, setProblem] = useState<Problem | null>(null);
  const [busy, setBusy] = useState(false);
  const quiz = q.data;
  useEffect(() => {
    if (quiz) setAnswers((quiz.questions as Rec[]).map(() => null));
    setResult(null);
  }, [quiz]);
  if (!quiz) return q.error ? <ErrorNote problem={q.error} /> : <div className="flex justify-center py-10"><Spinner /></div>;
  // ذخیره (اعتبارسنجی/ارسال) و نمایشِ خطا
  const submit = async () => {
    setBusy(true);
    setProblem(null);
    try {
      setResult(await post<Rec>(`/trade/learn/quiz/${module}/`, { answers }));
      bump();
      window.scrollTo({ top: 0, behavior: "smooth" });
    } catch (e) {
      setProblem(problemOf(e));
    } finally {
      setBusy(false);
    }
  };
  const qs: Rec[] = quiz.questions;
  return (
    <div className="space-y-4" data-testid="quiz-page">
      <Link to={base} className="u-back">بازگشت به دوره</Link>
      <PageHelp id="quiz" what="پنج پرسشِ چهارگزینه‌ای از همین فصل. جواب‌ها در سرور نمره می‌گیرند و بعد از ثبت، پاسخِ درست و توضیحِ آن را می‌بینید؛ هر چند بار خواستید دوباره امتحان کنید." />
      <Card>
        <h2 className="text-lg font-extrabold" style={{ color: "var(--text)" }}>آزمون: {quiz.title_fa}</h2>
        <Muted>{money(qs.length, 0)} پرسش؛ نمرهٔ قبولی {money(quiz.pass_pct, 0)}٪. پاسخ‌ها در سرور نمره‌دهی می‌شود.</Muted>
        {result && (
          <div className="tr-note mt-3" data-tone={result.passed ? "ok" : "warn"} data-testid="quiz-result">
            <b>{result.passed ? "قبول شدید! " : "هنوز نه — "}</b> {money(result.correct, 0)} پاسخِ درست از {money(result.total, 0)} ({money(result.pct, 0)}٪). {!result.passed && "درس‌ها را دوباره بخوانید و دوباره امتحان کنید."}
          </div>
        )}
      </Card>
      {qs.map((qn, i) => {
        const r = result?.results?.find((x: Rec) => x.id === qn.id);
        return (
          <Card key={qn.id}>
            <div data-question={qn.id}>
              <div className="mb-2 text-sm font-bold leading-7" style={{ color: "var(--text)" }}>{money(i + 1, 0)}. {qn.text_fa}</div>
              <div className="space-y-1.5">
                {(qn.options as string[]).map((opt, j) => {
                  const state = r ? (j === r.correct_index ? "right" : j === r.your ? "wrong" : "") : answers[i] === j ? "chosen" : "";
                  return (
                    <label className="tr-opt" key={j} data-state={state} data-option={j}>
                      <input type="radio" name={`q-${qn.id}`} checked={answers[i] === j} disabled={!!result} onChange={() => setAnswers((a) => a.map((x, k) => (k === i ? j : x)))} />
                      <span>{opt}</span>
                    </label>
                  );
                })}
              </div>
              {r && (
                <div className="mt-2 text-sm leading-7" style={{ color: r.ok ? "var(--ok)" : "var(--text-2)" }}>
                  {r.ok ? "درست ✓ " : "پاسخِ درست: " + String(qn.options[r.correct_index]) + " — "}{r.explanation_fa}
                </div>
              )}
            </div>
          </Card>
        );
      })}
      <ErrorNote problem={problem} />
      <div className="flex gap-2">
        {!result ? (
          <Button type="button" onClick={submit} disabled={busy || answers.some((a) => a === null)} data-testid="quiz-submit">{busy ? "در حالِ ثبت…" : "ثبتِ پاسخ‌ها"}</Button>
        ) : (
          <>
            <Button type="button" variant="secondary" onClick={() => { setResult(null); setAnswers(qs.map(() => null)); }}>دوباره امتحان</Button>
            <Link className="u-btn u-btn-ghost" to={base}>بازگشت به دوره</Link>
          </>
        )}
        {!result && answers.some((a) => a === null) && <Muted>برای ثبت باید به همهٔ پرسش‌ها جواب بدهید.</Muted>}
      </div>
    </div>
  );
}

/** صفحهٔ واژه‌نامه با جست‌وجو و دسته؛ `?term=<key>` همان واژه را باز می‌کند. */
export function GlossaryPage() {
  const { storeId } = useTrade();
  const [sp, setSp] = useSearchParams();
  const [q, setQ] = useState("");
  const [cat, setCat] = useState("");
  const [applied, setApplied] = useState("");
  useEffect(() => {
    const t = window.setTimeout(() => setApplied(q), 300);
    return () => window.clearTimeout(t);
  }, [q]);
  const g = useLoad(() => get<Rec>("/trade/learn/glossary/", { q: applied, category: cat, limit: 400 }), [applied, cat]);
  const term = sp.get("term");
  const rows: Rec[] = g.data?.results ?? [];
  return (
    <div className="space-y-4">
      <Link to={`/stores/${storeId}/trade/learn`} className="u-back">بازگشت به دوره</Link>
      <PageHelp id="glossary" what="معنیِ واژه‌های تجارتِ خارجی (اینکوترمز، کوتاژ، ترخیص، L/C …) به فارسیِ ساده با مثال. بنویسید یا دسته را انتخاب کنید؛ هر واژه را باز کنید تا تعریف و مثال را ببینید." />
      <Card>
        <h2 className="mb-2 text-lg font-extrabold" style={{ color: "var(--text)" }}>واژه‌نامهٔ تجارتِ خارجی</h2>
        <div className="tr-filters">
          <Input placeholder="جست‌وجو (فارسی یا انگلیسی؛ مثل FOB، کوتاژ، ترخیص)" value={q} onChange={(e) => setQ(e.target.value)} data-testid="glossary-q" />
          <Select value={cat} onChange={(e) => setCat(e.target.value)} aria-label="دسته">
            <option value="">همهٔ دسته‌ها</option>
            {(g.data?.categories ?? []).map((c: string | Rec) => { const v = typeof c === "string" ? c : c.key ?? c.value; const l = typeof c === "string" ? c : c.label ?? c.key; return (<option key={v} value={v}>{l}</option>); })}
          </Select>
        </div>
        <Muted>{money(g.data?.count ?? rows.length, 0)} واژه</Muted>
      </Card>
      <ErrorNote problem={g.error} />
      <Card padded={false}>
        <div data-testid="glossary-list">
          {rows.length === 0 && !g.loading && <div className="p-4"><Muted>واژه‌ای پیدا نشد.</Muted></div>}
          {rows.map((t) => (
            <details key={t.key} open={term === t.key} className="px-4 py-3" style={{ borderBottom: "1px solid var(--line)" }} onToggle={(e) => { if ((e.target as HTMLDetailsElement).open && term !== t.key) setSp({ term: t.key }, { replace: true }); }}>
              <summary className="cursor-pointer text-sm font-bold" style={{ color: "var(--text)" }}>
                {t.term_fa} <span dir="ltr" style={{ color: "var(--text-3)", fontWeight: 400 }}>{t.term_en}{t.abbreviation ? ` — ${t.abbreviation}` : ""}</span>
              </summary>
              <p className="mt-1 text-sm leading-7" style={{ color: "var(--text-2)" }}>{t.definition_fa}</p>
              {t.example_fa && <Muted>مثال: {t.example_fa}</Muted>}
            </details>
          ))}
        </div>
      </Card>
      {rows.length === 0 && g.loading && <Alert tone="info">در حالِ خواندن…</Alert>}
    </div>
  );
}
