/**
 * «نمای کلیِ تجارت»: شمارنده‌ها، قدمِ بعدی، هشدارها (با «دیدم»)، پرونده‌های بازِ هر مرحله، تعهدهای ارزیِ باز،
 * محموله‌های نزدیک، «پول در راه» و ادامهٔ آموزش؛ و ساختِ «نمونهٔ آموزشی» برای تازه‌کارها.
 * نمادهای اصلی: default HomePage().
 * وابسته به: features/trade/{api,context,ui,format,dates}.
 * استفاده می‌شود در: features/trade/routes.tsx (مسیرِ index).
 * API: GET dashboard/، alerts/، alerts/ack/، demo/، learn/course/.
 */

import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";

import { Alert, Badge, Button, Card, EmptyState, Stat } from "../../components/ui";
import { get, post, problemOf, tradePath, useLoad, type Problem, type Rec } from "./api";
import { useTrade } from "./context";
import { money } from "./format";
import { ErrorNote, HelpBtn, JDate, Money, Muted, PageHelp, Progress, Section, StatusBadge } from "./ui";

/** ردیفِ نمودارِ میله‌ایِ «پرونده‌ها در هر مرحله». */
function StageBars({ rows, base, direction }: { rows: Rec[]; base: string; direction: string }) {
  const max = Math.max(1, ...rows.map((r) => r.count));
  return (
    <div>
      {rows.map((r) => (
        <div className="tr-bar-row" key={r.key}>
          <Link to={`${base}/deals?direction=${direction}&stage=${r.key}`} className="lbl" title={r.title}>
            {r.title}
          </Link>
          <div className="tr-bar">
            <span style={{ width: `${(r.count / max) * 100}%`, opacity: r.count ? 1 : 0.15 }} />
          </div>
          <span className="u-num text-xs" style={{ color: "var(--text-2)" }}>
            {money(r.count, 0)}
          </span>
        </div>
      ))}
    </div>
  );
}

/** صفحهٔ نمای کلی. */
export default function HomePage() {
  const { storeId, canWrite, version, bump } = useTrade();
  const nav = useNavigate();
  const base = `/stores/${storeId}/trade`;
  const api = tradePath(storeId);
  const dash = useLoad(() => get<Rec>(`${api}/dashboard/`), [storeId, version]);
  const demo = useLoad(() => get<Rec>(`${api}/demo/`), [storeId, version]);
  const course = useLoad(() => get<Rec>("/trade/learn/course/"), []);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<Problem | null>(null);

  const d = dash.data;
  // نخستین درسِ خوانده‌نشده
  const nextLesson = (() => {
    for (const m of course.data?.modules ?? []) for (const l of m.lessons) if (!l.done) return { ...l, module: m.title_fa };
    return null;
  })();

  // «دیدم» برای یک هشدار (از فهرستِ من بیرون می‌رود)
  const ack = async (key: string) => {
    try {
      await post(`${api}/alerts/ack/`, { key });
      dash.reload();
    } catch (e) {
      setProblem(problemOf(e));
    }
  };

  // ساختِ نمونهٔ آموزشی و رفتن به پروندهٔ اول
  const makeDemo = async () => {
    setBusy(true);
    setProblem(null);
    try {
      const r = await post<Rec>(`${api}/demo/`);
      bump();
      const first = r.deals?.[0];
      if (first) nav(`${base}/deals/${first.id}`);
    } catch (e) {
      setProblem(problemOf(e));
    } finally {
      setBusy(false);
    }
  };

  const money_t = d?.money_in_transit as Rec | undefined;

  return (
    <div className="space-y-4">
      <PageHelp
        id="home"
        what="نمای کلیِ کارِ تجارتِ خارجیِ شما: چند پروندهٔ واردات و صادرات باز است، کدام مهلت‌ها نزدیک است، چه تعهدِ ارزی‌ای باید رفع شود و قدمِ بعدیِ پیشنهادی چیست."
        steps={[
          "اگر تازه‌کارید از «ادامهٔ آموزش» شروع کنید یا «نمونهٔ آموزشی» را بسازید و پرونده‌های آماده را ببینید.",
          "هشدارهای قرمز و زرد را اول ببینید؛ با «دیدم» از فهرست بیرون می‌روند.",
          "برای کارِ واقعی از «پرونده‌ها ← پروندهٔ تازه» استفاده کنید؛ برنامه قدم‌به‌قدم می‌گوید چه کنید.",
        ]}
        tip="همهٔ عددهای مقرراتی (نرخ‌ها، مهلت‌ها) با منبع و تاریخِ بررسی نشان داده می‌شوند؛ پیش از تصمیمِ مالی با بانک یا ترخیص‌کار تطبیق دهید."
        lesson="l01-what-is-trade"
      />

      <ErrorNote problem={problem} />
      {dash.error && <ErrorNote problem={dash.error} />}

      {/* قدمِ بعدی */}
      <Card>
        <div className="mb-2 flex items-center gap-2">
          <h2 className="text-base font-extrabold" style={{ color: "var(--text)" }}>قدمِ بعدیِ شما</h2>
        </div>
        <div className="tr-cards">
          {nextLesson ? (
            <div className="tr-note" data-tone="info">
              <b>یادگیری:</b> درسِ بعدی «{nextLesson.title_fa}» ({money(nextLesson.minutes, 0)} دقیقه)
              <div className="mt-2">
                <Link className="u-btn u-btn-secondary u-btn-sm" to={`${base}/learn/lesson/${nextLesson.key}`}>
                  ادامهٔ آموزش
                </Link>
              </div>
            </div>
          ) : (
            course.data && (
              <div className="tr-note" data-tone="ok">
                همهٔ درس‌ها را خوانده‌اید. آزمون‌های فصل‌ها را ببینید.
              </div>
            )
          )}
          {d && d.total_deals === 0 && (
            <div className="tr-note" data-tone="brand">
              <b>هنوز پرونده‌ای ندارید.</b> برای دیدنِ کلِ مسیر، نمونهٔ آموزشی را بسازید یا مستقیم پروندهٔ تازه باز کنید.
              <div className="mt-2 flex flex-wrap gap-2">
                {canWrite && (
                  <Button size="sm" onClick={makeDemo} disabled={busy} data-testid="make-demo">
                    {busy ? "در حالِ ساخت…" : "ساختِ نمونهٔ آموزشی"}
                  </Button>
                )}
                <Link className="u-btn u-btn-ghost u-btn-sm" to={`${base}/deals?new=export`}>
                  پروندهٔ صادرات
                </Link>
                <Link className="u-btn u-btn-ghost u-btn-sm" to={`${base}/deals?new=import`}>
                  پروندهٔ واردات
                </Link>
              </div>
            </div>
          )}
          {d && d.alerts.danger + d.alerts.warn > 0 && (
            <div className="tr-note" data-tone="warn">
              <b>{money(d.alerts.danger + d.alerts.warn, 0)} هشدارِ مهم</b> منتظرِ بررسیِ شماست (پایین‌تر در «هشدارها»).
            </div>
          )}
          {d && d.total_deals > 0 && d.alerts.danger + d.alerts.warn === 0 && (
            <div className="tr-note" data-tone="ok">
              هشدارِ مهمی نیست. از «پرونده‌ها» مرحلهٔ جاریِ هر پرونده را دنبال کنید.
              <div className="mt-2">
                <Link className="u-btn u-btn-secondary u-btn-sm" to={`${base}/deals`}>
                  رفتن به پرونده‌ها
                </Link>
              </div>
            </div>
          )}
        </div>
      </Card>

      {/* شمارنده‌ها */}
      {d && (
        <div className="tr-stats">
          <Stat value={money(d.open_deals.export, 0)} label="پروندهٔ بازِ صادرات" tone="brand" />
          <Stat value={money(d.open_deals.import, 0)} label="پروندهٔ بازِ واردات" tone="brand" />
          <Stat value={money(d.alerts.danger, 0)} label="هشدارِ فوری" tone={d.alerts.danger ? "bad" : "neutral"} />
          <Stat value={money(d.open_commitments.count, 0)} label="تعهدِ ارزیِ باز" hint={d.open_commitments.overdue ? `${money(d.open_commitments.overdue, 0)} عقب‌افتاده` : undefined} tone={d.open_commitments.overdue ? "warn" : "neutral"} />
          <Stat value={money(d.parties, 0)} label="طرفِ معامله" />
          <Stat value={money(d.products, 0)} label="کالا" />
          <Stat value={money(d.fairs_upcoming, 0)} label="نمایشگاهِ پیشِ رو" />
          <Stat value={money(d.open_rfqs, 0)} label="استعلامِ باز" />
          <Stat value={money(d.open_declarations, 0)} label="اظهارنامهٔ در جریان" />
        </div>
      )}

      <div className="tr-two">
        {/* هشدارها */}
        <Section title="هشدارها و مهلت‌ها" help="stage_screening">
          {d && d.alerts.top.length === 0 && <Muted>هشدارِ بازی نیست.</Muted>}
          {d?.alerts.top.map((a: Rec) => (
            <div className="tr-row" key={a.key}>
              <StatusBadge value={a.level} label={a.level === "danger" ? "فوری" : a.level === "warn" ? "مهم" : "توجه"} />
              <div className="grow">
                <div className="title">
                  {a.deal_id ? <Link to={`${base}/deals/${a.deal_id}`} style={{ color: "var(--brand-strong)" }}>{a.title}</Link> : a.title}
                </div>
                {a.detail && <Muted>{a.detail}</Muted>}
                {a.due_on && (
                  <div>
                    <Muted>سررسید: </Muted> <JDate v={a.due_on} rel />
                  </div>
                )}
              </div>
              <Button size="sm" variant="ghost" onClick={() => ack(a.key)} title="این هشدار را دیدم؛ از فهرستِ من برود">
                دیدم
              </Button>
            </div>
          ))}
          {d && d.alerts.info + d.alerts.warn + d.alerts.danger > d.alerts.top.length && (
            <Muted>(فقط ۸ هشدارِ مهم‌تر نشان داده شده است)</Muted>
          )}
        </Section>

        {/* پول در راه */}
        <Section title="پول در راه" help="fx_commitment">
          {!money_t && <Muted>در حالِ خواندن…</Muted>}
          {money_t && (
            <div className="space-y-3 text-sm">
              <MoneyBlock title="ارزِ باقی‌مانده از تعهدِ ارزیِ صادرات (باید رفع شود)" rows={money_t.commitments} tone="warn" />
              <MoneyBlock title="دریافت‌هایی که منتظرِ رسیدنشان هستیم" rows={money_t.payments_in} />
              <MoneyBlock title="پرداخت‌هایی که باید بدهیم (برنامه‌ریزی‌شده)" rows={money_t.payments_out} />
              <MoneyBlock title="ارزشِ کالاهای در راه (صادرات)" rows={money_t.goods?.export} />
              <MoneyBlock title="ارزشِ کالاهای در راه (واردات)" rows={money_t.goods?.import} />
              <Muted>مبلغ‌ها به‌تفکیکِ ارزند و با هم جمع نمی‌شوند؛ تبدیلِ ریالی در «ارز و تعهد».</Muted>
            </div>
          )}
        </Section>
      </div>

      <div className="tr-two">
        <Section title="پرونده‌های صادرات در هر مرحله" help="stage_export_market">
          {d && <StageBars rows={d.stages.export} base={base} direction="export" />}
        </Section>
        <Section title="پرونده‌های واردات در هر مرحله" help="stage_import_plan">
          {d && <StageBars rows={d.stages.import} base={base} direction="import" />}
        </Section>
      </div>

      <div className="tr-two">
        <Section
          title="تعهدهای ارزیِ باز"
          help="fx_commitment"
          actions={<Link to={`${base}/currency`} className="text-xs" style={{ color: "var(--brand)" }}>همه ←</Link>}
        >
          {d && d.open_commitments.items.length === 0 && <Muted>تعهدِ بازی نیست.</Muted>}
          {d?.open_commitments.items.map((c: Rec) => (
            <div className="tr-row" key={c.id}>
              <div className="grow">
                <div className="title">
                  <Link to={`${base}/deals/${c.deal_id}`} style={{ color: "var(--brand-strong)" }}>{c.deal_number}</Link>
                  {c.declaration_no ? <Muted> — کوتاژ {c.declaration_no}</Muted> : null}
                </div>
                <Muted>باقی‌مانده: </Muted> <Money v={c.remaining} cur={c.currency} />
                {c.due_on && (
                  <>
                    <Muted> — مهلت: </Muted> <JDate v={c.due_on} rel />
                  </>
                )}
              </div>
              <StatusBadge value={c.state} label={c.state === "overdue" ? "عقب‌افتاده" : c.state === "partial" ? "تسویهٔ بخشی" : "باز"} />
            </div>
          ))}
        </Section>

        <Section
          title="محموله‌های نزدیک (۳۰ روز)"
          help="shipment_eta"
          actions={<Link to={`${base}/shipments`} className="text-xs" style={{ color: "var(--brand)" }}>همه ←</Link>}
        >
          {d && d.shipments.length === 0 && <Muted>محموله‌ای در راهِ رسیدن نیست.</Muted>}
          {d?.shipments.map((s: Rec) => (
            <div className="tr-row" key={s.id}>
              <div className="grow">
                <div className="title">
                  {s.number} <Muted>— پروندهٔ {s.deal_number}</Muted>
                </div>
                <Muted>ETA: </Muted> <JDate v={s.eta} rel />
              </div>
              <StatusBadge value={s.status} />
            </div>
          ))}
        </Section>
      </div>

      {/* آموزش و نمونه */}
      <div className="tr-two">
        <Section title="پیشرفتِ آموزش" actions={<Link to={`${base}/learn`} className="text-xs" style={{ color: "var(--brand)" }}>همهٔ درس‌ها ←</Link>}>
          {course.data ? (
            <>
              <div className="mb-1 flex justify-between text-sm" style={{ color: "var(--text-2)" }}>
                <span>
                  {money(course.data.progress.done, 0)} از {money(course.data.progress.total, 0)} درس
                </span>
                <span className="u-num">{money(course.data.progress.pct, 0)}٪</span>
              </div>
              <Progress pct={course.data.progress.pct} tone="ok" />
            </>
          ) : (
            <Muted>در حالِ خواندن…</Muted>
          )}
        </Section>
        <Section title="نمونهٔ آموزشی">
          {demo.data?.exists ? (
            <div className="space-y-1.5 text-sm">
              <Muted>پرونده‌های نمونه آماده‌اند؛ هر مرحله را باز کنید و ببینید چه می‌شود:</Muted>
              {(demo.data.deals as Rec[]).map((x) => (
                <div key={x.id}>
                  <Link to={`${base}/deals/${x.id}`} style={{ color: "var(--brand-strong)" }}>
                    {x.number} — {x.title}
                  </Link>{" "}
                  <Badge tone="info">{x.direction === "export" ? "صادرات" : "واردات"}</Badge>
                </div>
              ))}
            </div>
          ) : (
            <EmptyState icon="rocket" title="نمونه‌ای ساخته نشده" description="دو پروندهٔ پرشده (صادرات آبپاش به عراق و واردات مواد اولیه) می‌سازد تا بدونِ ریسک تمرین کنید.">
              {canWrite && (
                <Button size="sm" onClick={makeDemo} disabled={busy} data-testid="make-demo">
                  ساختِ نمونهٔ آموزشی
                </Button>
              )}
            </EmptyState>
          )}
        </Section>
      </div>
      <Alert tone="info" title="یادآوری">
        این نرم‌افزار ابزارِ یادگیری و پیگیری است؛ نرخِ ارز، تعرفه و مهلت‌های قانونی مدام تغییر می‌کنند. پیش از اقدامِ مالی با بانکِ عامل یا ترخیص‌کار تطبیق دهید. <HelpBtn k="export_restrictions" />
      </Alert>
    </div>
  );
}

/** یک بلوکِ «عنوان + چند مبلغِ ارزی» برای «پول در راه». */
function MoneyBlock({ title, rows, tone }: { title: string; rows: Rec[] | undefined; tone?: "warn" }) {
  const list = rows ?? [];
  return (
    <div>
      <div className="text-xs" style={{ color: "var(--text-3)" }}>{title}</div>
      {list.length === 0 ? (
        <span style={{ color: "var(--text-3)" }}>—</span>
      ) : (
        <div className="flex flex-wrap gap-x-4 gap-y-1">
          {list.map((r) => (
            <span key={r.currency} style={{ color: tone === "warn" ? "var(--warn)" : "var(--text)", fontWeight: 700 }}>
              <Money v={r.amount} cur={r.currency} />
              {r.late && Number(r.late) > 0 ? <Badge tone="bad">{`عقب‌افتاده ${money(r.late)}`}</Badge> : null}
            </span>
          ))}
        </div>
      )}
    </div>
  );
}
