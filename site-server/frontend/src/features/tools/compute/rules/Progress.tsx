/**
 * بخشِ «پیشرفتِ روشن‌شدنِ سرورِ پردازش» در صفحهٔ «برنامهٔ زمانیِ پردازش» (فقط کارکنان): چک‌لیستِ «وقتی سرور روشن شود چه می‌شود»، پیشرفتِ
 * زندهٔ به‌روزرسانی ⇒ نصب ⇒ آزمون ⇒ کارهای منتظر، و کارهایی که فقط صاحبِ حساب می‌تواند بکند. (قبلاً صفحهٔ جدا و منوی «امشب» بود؛
 * حالا بخشی از بخشِ پردازش است و به هیچ شب و هیچ ماشینِ مشخصی وابسته نیست.)
 * چند سرور (۱۴۰۵/۰۹/۱۶): بالای بخش یک کارتِ جدا برای «هر» سرورِ پردازشِ فعال هست (روشن/خاموش، آخرین ارتباط، نسخه)؛ هر کدام را می‌شود برای دیدنِ
 * پیشرفتش انتخاب کرد، و بی‌انتخاب همان که روشن است نشان داده می‌شود؛ هیچ سروری دیگری را منتظر نگه نمی‌دارد.
 * نمادهای اصلی: default Progress().
 * وابسته به: api/client.ts، components/Icon.tsx، components/ui.tsx، ../selftest/selftest.css، ../faDigits.ts، ../queue/model.ts (relativeTime)،
 * ./progress.css.
 * استفاده می‌شود در: ./index.tsx.
 */

import { useCallback, useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";

import { api, errorMessage } from "../../../../api/client";
import Icon from "../../../../components/Icon";
import { Alert, Badge, Button, Card, ErrorBox, Spinner, fa } from "../../../../components/ui";
import { faDigits } from "../faDigits";
import { relativeTime } from "../queue/model";
import "../selftest/selftest.css";
import "./progress.css";

/**
 * «پیشرفتِ روشن‌شدنِ سرورِ پردازش» (فقط کارکنان؛ ۱۴۰۵/۰۸/۲۸ به‌عنوانِ «امشب»، ۱۴۰۵/۰۹/۱۵ به بخشِ پردازش آمد).
 *
 * پیش از روشن شدنِ گره: چک‌لیستِ «چه می‌شود» و فهرستِ نصب‌ها. بعد از روشن شدن: پیشرفتِ زندهٔ
 * به‌روزرسانی ⇒ نصب ⇒ آزمون ⇒ کارهای منتظر ⇒ درخواست‌های هوش مصنوعیِ صف‌دار، با خطای فارسی و دکمهٔ «دوباره».
 * هیچ‌چیز کلیک نمی‌خواهد؛ دکمه‌ها فقط برای وقتی است که چیزی قرمز شد. داده از GET /compute/startup/ می‌آید
 * (نامِ قدیمیِ /compute/tonight/ هم جواب می‌دهد؛ backend/apps/compute/tonight.py). هر سرورِ پردازشی که باشد (یکی، چند تا یا هیچ) کار می‌کند.
 */

type StepState = "todo" | "waiting" | "doing" | "done" | "warn" | "fail" | "skip" | "standby";
type Row = {
  key: string;
  title: string;
  state: StepState;
  detail: string;
  action?: string;
  progress?: number | null;
  feature?: string;
  kind?: string;
  items?: { id: string; title: string; state: StepState; progress?: number | null; detail: string; error: string; tries: number }[];
  results?: { key: string; label: string; state: string }[];
  bytes?: number;
  queued?: number;
  running?: number;
  done?: number;
  failed?: number;
  kinds?: { kind: string; label: string; model: string; installed: boolean; substitute: string; reason: string }[] | string[];
  models?: string[];
  comfyui?: boolean;
};
/** کارتِ یک سرورِ پردازش در انتخابگرِ سرور (از `nodes` در گزارش) */
export type NodeCard = { id: number; name: string; online: boolean; last_seen: string; age_s: number | null; agent: string; running: number; selected: boolean };
type Report = {
  at: string;
  phase: "off" | "standby" | "update" | "installs" | "tests" | "jobs" | "attention" | "done";
  phase_text: string;
  node: { id: number; name: string; online: boolean; agent: string; last_seen: string } | null;
  nodes: NodeCard[];
  any_online: boolean;
  node_auto: boolean;
  latest_agent: string;
  steps: Row[];
  installs: Row[];
  tests: Row[];
  queue: Row[];
  checklist: { n: string; title: string; detail: string }[];
  owner: { key: string; title: string; state: string; detail: string; how: string }[];
  auto: { auto_update: boolean; auto_selftest: boolean; requeue_after_pass: boolean };
  counts: Record<string, number>;
};

const TONE: Record<StepState, "ok" | "bad" | "warn" | "neutral" | "info" | "brand"> = { done: "ok", fail: "bad", warn: "warn", doing: "brand", waiting: "info", todo: "neutral", skip: "neutral", standby: "info" };
const TEXT: Record<StepState, string> = { done: "انجام شد", fail: "قرمز", warn: "نیازِ توجه", doing: "در جریان", waiting: "منتظرِ روشن شدنِ سرور", todo: "هنوز نه", skip: "برای این سیستم نیست", standby: "آماده‌باش؛ سرورِ دیگر کار می‌کند" };
const ACTION_TEXT: Record<string, string> = { update: "به‌روزرسانیِ دوباره", bootstrap: "نصبِ دوباره", selftest: "آزمونِ دوباره", requeue: "کارهای ناموفق را دوباره بفرست" };
const PHASE_TONE: Record<Report["phase"], "ok" | "bad" | "warn" | "neutral" | "info" | "brand"> = { off: "warn", standby: "info", update: "brand", installs: "brand", tests: "brand", jobs: "brand", attention: "bad", done: "ok" };
const POLL_FAST = 5000;
const POLL_SLOW = 20000;

/**
 * تابع «pct»: درصد.
 * ورودی: p: number | null | undefined.
 * خروجی: number.
 */
function pct(p: number | null | undefined): number {
  return Math.max(0, Math.min(100, Math.round((p ?? 0) * 100)));
}

/**
 * کامپوننت React «Bar»: نوار.
 * ورودی‌ها (props): value.
 * خروجی: JSX.
 */
function Bar({ value }: { value: number | null | undefined }) {
  if (value === null || value === undefined) return null;
  return (
    <div className="nmt-bar" role="progressbar" aria-valuenow={pct(value)} aria-valuemin={0} aria-valuemax={100}>
      <span style={{ width: `${pct(value)}%` }} />
    </div>
  );
}

/**
 * تابع «mb»: مگابایت.
 * ورودی: bytes?: number.
 * خروجی: string.
 */
function mb(bytes?: number): string {
  if (!bytes) return "";
  return bytes >= 1e9 ? `${fa((bytes / 1e9).toFixed(1).replace(".", "٫"))} گیگابایت` : `${fa(Math.round(bytes / 1e6))} مگابایت`;
}

/**
 * «آخرین ارتباط» یک سرور به فارسی و با رقمِ فارسی: روشن ⇒ «همین الان/۴ ثانیه پیش»، خاموش ⇒ «۳۰ ساعت پیش»، هرگز وصل نشده ⇒ «هرگز وصل نشده».
 * ورودی: n: NodeCard، nowMs؛ خروجی: string.
 */
export function lastSeenText(n: Pick<NodeCard, "last_seen" | "online">, nowMs: number = Date.now()): string {
  if (!n.last_seen) return "هرگز وصل نشده";
  if (Date.parse(n.last_seen) > nowMs) return "همین الان";        // ساعتِ گره چند دقیقه جلوتر از سایت است ⇒ «۲ ساعت دیگر» نمی‌نویسیم
  return relativeTime(n.last_seen, nowMs);
}

/**
 * کامپوننت React «NodePicker»: یک کارت برای هر سرورِ پردازشِ فعال (روشن/خاموش، آخرین ارتباط، نسخه، کارهای در حالِ اجرا)؛ کلیک = دیدنِ پیشرفتِ همان سرور.
 * ورودی‌ها (props): nodes، auto (آیا انتخاب خودکار است)، onPick(id | null).
 * خروجی: JSX.
 */
export function NodePicker({ nodes, auto, onPick }: { nodes: NodeCard[]; auto: boolean; onPick: (id: number | null) => void }) {
  return (
    <Card padded={false}>
      <div className="nmt-sec" data-testid="progress-nodes">
        <div className="nmt-sec-title">
          <h2>سرورهای پردازش</h2>
          <span>
            {nodes.length === 0
              ? "هنوز سروری ثبت نشده"
              : `${fa(nodes.filter((n) => n.online).length)} از ${fa(nodes.length)} روشن است · هر کدام روشن باشد کارها را انجام می‌دهد`}
          </span>
        </div>
        {nodes.length > 0 && (
          <div className="nmr-nodes">
            {nodes.map((n) => (
              <button
                key={n.id}
                type="button"
                className={`nmr-rule-node ${n.selected ? "selected" : ""}`}
                aria-pressed={n.selected}
                data-node={n.id}
                data-online={n.online ? "1" : "0"}
                onClick={() => onPick(n.id)}
              >
                <span className="nmr-rule-node-head">
                  <span className={`nmt-dot ${n.online ? "online" : "offline"}`} />
                  <b className="nmt-wrap">{n.name}</b>
                  <Badge tone={n.online ? "ok" : "neutral"}>{n.online ? "روشن" : "خاموش"}</Badge>
                </span>
                <span className="nmt-small">آخرین ارتباط: {lastSeenText(n)}</span>
                <span className="nmt-small">
                  {n.agent ? <>نرم‌افزارِ گره <span dir="ltr">{n.agent}</span></> : "نسخهٔ نرم‌افزار نامعلوم"}
                  {n.online ? ` · ${n.running ? `${fa(n.running)} کار در حالِ اجرا` : "بیکار"}` : ""}
                </span>
              </button>
            ))}
          </div>
        )}
        {nodes.length > 1 && !auto && (
          <p className="nmt-small">
            <button type="button" className="nmr-link" onClick={() => onPick(null)} data-testid="progress-auto">نمایشِ خودکار (سرورِ روشن)</button>
          </p>
        )}
      </div>
    </Card>
  );
}

/**
 * کامپوننت React «Progress»: بخشِ پیشرفتِ روشن‌شدنِ سرورِ پردازش.
 * بدونِ props.
 * هوک‌ها: useState×5، useRef×1، useEffect×3، useCallback×1.
 * زیرکامپوننت‌ها: Link، Icon، Button، ErrorBox، Alert، Spinner، Card و 2 مورد دیگر.
 * اثر جانبی: فراخوانی GET /compute/startup/، POST /compute/startup/retry/؛ زمان‌بندی (setInterval).
 * خروجی: JSX.
 */
export default function Progress() {
  const [data, setData] = useState<Report | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [notice, setNotice] = useState<{ tone: "ok" | "bad"; text: string } | null>(null);
  const [open, setOpen] = useState<Record<string, boolean>>({});
  const [pick, setPick] = useState<number | null>(null);      // null ⇒ خودکار (سرورِ روشن)
  const alive = useRef(true);

  useEffect(() => {
    alive.current = true;
    return () => {
      alive.current = false;
    };
  }, []);

  /**
   * تابعِ پایدار (useCallback) «load»: بارگذاری.
   * خروجی: Promise.
   * اثر جانبی: فراخوانی GET /compute/startup/؛ تغییر state: setData، setErr.
   * وابسته به: [pick].
   */
  const load = useCallback(async () => {
    try {
      const { data: d } = await api.get<Report>("/compute/startup/", { params: pick ? { node: pick } : {} });
      if (!alive.current) return;
      setData(d);
      setErr(null);
    } catch (e) {
      if (alive.current) setErr(errorMessage(e));
    }
  }, [pick]);

  useEffect(() => {
    void load();
  }, [load]);

  const fast = !!data && ["update", "installs", "tests", "jobs"].includes(data.phase);
  useEffect(() => {
    const t = window.setInterval(() => {
      if (document.visibilityState === "visible") void load();
    }, fast ? POLL_FAST : POLL_SLOW);
    return () => window.clearInterval(t);
  }, [load, fast]);

  /**
   * تابع «retry»: تلاش مجدد برای.
   * ورودی: what: string.
   * خروجی: Promise.
   * اثر جانبی: فراخوانی POST /compute/tonight/retry/؛ تغییر state: setBusy، setNotice.
   */
  async function retry(what: string) {
    setBusy(what);
    setNotice(null);
    try {
      const { data: r } = await api.post<{ ok: boolean; message: string }>("/compute/startup/retry/", { what, node: data?.node?.id });
      setNotice({ tone: r.ok ? "ok" : "bad", text: r.message });
    } catch (e) {
      setNotice({ tone: "bad", text: errorMessage(e) });
    } finally {
      setBusy(null);
      void load();
    }
  }

  const node = data?.node;
  const bad = data?.steps.filter((s) => s.state === "fail").length ?? 0;

  /**
   * تابع «detailRows»: ردیفِ جزئیات.
   * ورودی: step: Row.
   * خروجی: Row[].
   */
  function detailRows(step: Row): Row[] {
    if (step.key === "installs") return data?.installs ?? [];
    if (step.key === "selftests") return data?.tests ?? [];
    if (step.key === "queue") return data?.queue ?? [];
    return [];
  }

  return (
    <div className="nmtn nmr-progress" data-testid="progress" data-phase={data?.phase}>
      <div className="nmt-head-end">
        <Button size="sm" variant="secondary" onClick={() => void load()}>
          <Icon name="refresh" size={13} /> تازه‌سازی
        </Button>
      </div>
      <ErrorBox message={err} />
      {notice && <Alert tone={notice.tone === "ok" ? "ok" : "bad"}>{notice.text}</Alert>}
      {!data && !err && <Spinner size={18} />}

      {data && (
        <>
          <NodePicker nodes={data.nodes ?? []} auto={data.node_auto ?? true} onPick={(id) => setPick(id)} />

          <Card padded={false}>
            <div className="nmt-sec" data-testid="progress-status">
              <div className="nmt-head">
                <span className={`nmt-dot ${node?.online ? "online" : "offline"}`} />
                <span className="nmt-name">{node ? node.name : "سرورِ پردازشی ثبت نیست"}</span>
                <Badge tone={PHASE_TONE[data.phase]}>{faDigits(data.phase_text)}</Badge>
                <span className="nmt-head-end">
                  {node?.online && (
                    <Button size="sm" variant="secondary" disabled={busy !== null} onClick={() => void retry("kick")}>
                      <Icon name="rocket" size={13} /> {busy === "kick" ? "…" : "همین حالا بررسی کن"}
                    </Button>
                  )}
                </span>
              </div>
              <div className="nmt-chips">
                {node?.agent && <span className="nmt-chip ltr">نرم‌افزارِ گره {node.agent}</span>}
                {data.latest_agent && <span className="nmt-chip ltr">نسخهٔ سایت {data.latest_agent}</span>}
                <span className={`nmt-chip ${data.auto.auto_update ? "ok" : "warn"}`}>به‌روزرسانیِ خودکار {data.auto.auto_update ? "روشن" : "خاموش"}</span>
                <span className={`nmt-chip ${data.auto.auto_selftest ? "ok" : "warn"}`}>آزمونِ خودکار {data.auto.auto_selftest ? "روشن" : "خاموش"}</span>
                <span className={`nmt-chip ${data.auto.requeue_after_pass ? "ok" : "warn"}`}>اجرای دوبارهٔ کارهای ناموفق {data.auto.requeue_after_pass ? "روشن" : "خاموش"}</span>
              </div>
              {bad > 0 && <Alert tone="bad">{fa(bad)} بخش قرمز است؛ دلیل و دکمهٔ «دوباره» زیرِ همان بخش هست.</Alert>}
            </div>
          </Card>

          {data.checklist.length > 0 && (
            <Card padded={false}>
              <div className="nmt-sec" data-testid="progress-checklist">
                <div className="nmt-sec-title">
                  <h2>وقتی روشنش کنید این‌ها خودشان اتفاق می‌افتد</h2>
                  <span>کارِ دیگری از شما لازم نیست</span>
                </div>
                <ol className="nmtn-check">
                  {data.checklist.map((c) => (
                    <li key={c.n}>
                      <b className="nmt-wrap">{faDigits(c.title)}</b>
                      <p className="nmt-detail">{faDigits(c.detail)}</p>
                    </li>
                  ))}
                </ol>
              </div>
            </Card>
          )}

          <Card padded={false}>
            <div className="nmt-sec" data-testid="progress-steps">
              <div className="nmt-sec-title">
                <h2>پیشرفت</h2>
                <span>{data.node?.online ? "هر ۵ ثانیه تازه می‌شود" : data.any_online ? "این سرور خاموش است؛ سرورِ دیگر کار می‌کند" : "با روشن شدنِ گره زنده می‌شود"}</span>
              </div>
              <div className="nmt-list">
                {data.steps.map((s, i) => {
                  const rows = detailRows(s);
                  const isOpen = open[s.key] ?? (s.state === "fail" || s.state === "doing");
                  return (
                    <div key={s.key} className="nmt-test" data-step={s.key} data-state={s.state}>
                      <div className="nmt-test-row">
                        <span className="nmtn-n">{fa(i + 1)}</span>
                        <Badge tone={TONE[s.state]}>{TEXT[s.state]}</Badge>
                        <b className="nmt-test-title">{faDigits(s.title)}</b>
                        <span className="nmt-test-end">
                          {s.action && ACTION_TEXT[s.action] && (s.state === "fail" || s.state === "warn" || (s.action === "update" && s.state === "doing")) && (
                            <Button size="sm" variant="secondary" disabled={busy !== null} onClick={() => void retry(s.action!)}>
                              <Icon name="refresh" size={13} /> {busy === s.action ? "…" : ACTION_TEXT[s.action]}
                            </Button>
                          )}
                          {rows.length > 0 && (
                            <Button size="sm" variant="secondary" onClick={() => setOpen({ ...open, [s.key]: !isOpen })}>
                              {isOpen ? "بستن" : `جزئیات (${fa(rows.length)})`}
                            </Button>
                          )}
                        </span>
                      </div>
                      <p className="nmt-detail">{faDigits(s.detail)}</p>
                      {s.key === "models" && Array.isArray(s.kinds) && (s.kinds as { kind: string; label: string; model: string; installed: boolean; substitute: string; reason: string }[]).length > 0 && (
                        <div className="nmt-chips">
                          {(s.kinds as { kind: string; label: string; model: string; installed: boolean; substitute: string; reason: string }[]).map((k) => (
                            <span key={k.kind} className={`nmt-chip ${k.installed ? "ok" : "bad"}`} title={k.reason}>
                              {k.label}: <span className="nmt-chip ltr">{k.model || "—"}</span>
                              {k.substitute ? " (جایگزین)" : ""}
                            </span>
                          ))}
                        </div>
                      )}
                      {isOpen && rows.length > 0 && (
                        <div className="nmtn-rows">
                          {rows.map((r) => (
                            <div key={r.key} className="nmt-feat" data-row={r.key} data-state={r.state}>
                              <div className="nmt-feat-head">
                                <Badge tone={TONE[r.state]}>{TEXT[r.state]}</Badge>
                                <span className="nmt-feat-title">{faDigits(r.title)}</span>
                                {r.bytes ? <span className="nmt-small">حدود {mb(r.bytes)}</span> : null}
                              </div>
                              {r.detail && <p className="nmt-detail">{faDigits(r.detail)}</p>}
                              <Bar value={r.progress} />
                              {r.items?.some((it) => it.state === "fail" || it.state === "doing") && (
                                <div>
                                  {r.items
                                    .filter((it) => it.state === "fail" || it.state === "doing")
                                    .map((it) => (
                                      <div key={it.id} className="nmt-item">
                                        <div className="nmt-item-row">
                                          <Badge tone={TONE[it.state]}>{TEXT[it.state]}</Badge>
                                          <span>{faDigits(it.title)}</span>
                                          {it.tries > 1 && <span className="nmt-small">تلاشِ {fa(it.tries)}</span>}
                                        </div>
                                        <Bar value={it.progress} />
                                        {(it.error || it.detail) && <p className="nmt-detail nmtn-ltr">{it.error || it.detail}</p>}
                                      </div>
                                    ))}
                                </div>
                              )}
                            </div>
                          ))}
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>
            </div>
          </Card>

          {data.owner.length > 0 && (
            <Card padded={false}>
              <div className="nmt-sec" data-testid="progress-owner">
                <div className="nmt-sec-title">
                  <h2>کارهایی که فقط خودِ شما می‌توانید بکنید</h2>
                  <span>
                    {fa(data.owner.length)} مورد · <Link to="/tools/compute/selftest">همهٔ جزئیات</Link>
                  </span>
                </div>
                <p className="nmt-small">همهٔ چیزهای دیگر خودکار است؛ این‌ها به حساب، اعتبار، مجوز یا تأییدِ شما بسته‌اند (و انتشار و ارسال هم همیشه به تأییدِ شماست).</p>
                <div className="nmt-list">
                  {data.owner.map((o) => (
                    <div key={o.key} className="nmt-test" data-owner={o.key}>
                      <div className="nmt-test-row">
                        <Badge tone={o.state === "todo" ? "bad" : "warn"}>{o.state === "todo" ? "مانده" : "منتظرِ تأییدِ شما"}</Badge>
                        <b className="nmt-wrap">{faDigits(o.title)}</b>
                      </div>
                      <p className="nmt-detail">{faDigits(o.detail)}</p>
                      <p className="nmt-small nmt-wrap">
                        <b>چه کنید: </b>
                        {faDigits(o.how)}
                      </p>
                    </div>
                  ))}
                </div>
              </div>
            </Card>
          )}
        </>
      )}
    </div>
  );
}
