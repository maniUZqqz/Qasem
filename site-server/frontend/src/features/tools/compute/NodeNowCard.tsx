/**
 * کارتِ «الان» ِ یک سرورِ پردازش (عاملِ ۲٫۴۵): همان چیزی که صفحهٔ محلیِ «الان چه کاری انجام می‌شود» روی خودِ آن کامپیوتر نشان
 * می‌دهد — کارهای در حالِ اجرا و «برای چه»، دانلودها، اتصال‌های راه‌دور، منابع، مدل‌های بارشده، برنامه‌ها، صفِ انتظار — به‌اضافهٔ
 * همان کنترل‌ها برای کارکنان (هر کدام با تأیید و توضیحِ اثر). کنترل با همگام‌سازیِ بعدیِ گره (حداکثر ~۱۵ ثانیه) اجرا می‌شود.
 * API: GET/POST `/compute/nodes/{id}/now/` (apps/compute/views_now.py).
 * نمادهای اصلی: default NodeNowCard().
 * وابسته به: api/client.ts، components/Icon.tsx، components/ui.tsx.
 * استفاده می‌شود در: features/tools/compute/index.tsx.
 */

import { useCallback, useEffect, useRef, useState, type ReactNode } from "react";

import { api, errorMessage } from "../../../api/client";
import Icon from "../../../components/Icon";
import { Badge, Button, ErrorBox, Spinner, fa } from "../../../components/ui";

type Args = Record<string, unknown>;
type Row = Record<string, any>; // eslint-disable-line @typescript-eslint/no-explicit-any

type NowView = {
  node: { id: number; name: string; online: boolean; agent: string; supported: boolean; min_agent: string; paused: Row | null };
  snapshot: Row | null;
  snapshot_at: number | null;
  age_s: number | null;
  pending: Row[];
  results: Row[];
  catalog: Record<string, { title: string; effect: string }>;
  limits: { max: Record<string, number>; default: Record<string, number> };
  queue: { running: Row[]; waiting: Row[]; recent: Row[] };
};

/** گزینه‌های زمان برای هر کنترلِ زمان‌دار (دقیقه، برچسب). */
const MINUTES: Record<string, [number, string][]> = {
  "node.pause": [[0, "تا وقتی «ادامه» بزنیم"], [60, "۱ ساعت"], [120, "۲ ساعت"], [240, "۴ ساعت"], [480, "۸ ساعت"]],
  "instai.pause": [[0, "تا وقتی «ادامه» بزنیم"], [60, "۱ ساعت"], [120, "۲ ساعت"], [240, "۴ ساعت"], [480, "۸ ساعت"]],
  "link.pause": [[15, "۱۵ دقیقه"], [30, "۳۰ دقیقه"], [60, "۱ ساعت"], [120, "۲ ساعت"], [240, "۴ ساعت"]],
  "job.pause": [[5, "۵ دقیقه"], [15, "۱۵ دقیقه"], [30, "۳۰ دقیقه"]],
  "remote.block": [[15, "۱۵ دقیقه"], [60, "۱ ساعت"], [180, "۳ ساعت"], [480, "۸ ساعت"], [1440, "۲۴ ساعت"]],
};

/**
 * اندازهٔ بایت به فارسی.
 * ورودی: n؛ خروجی: string.
 */
function size(n?: number | null): string {
  if (n == null) return "—";
  const u = ["بایت", "کیلوبایت", "مگابایت", "گیگابایت", "ترابایت"];
  let i = 0;
  let v = Number(n);
  while (v >= 1024 && i < 4) {
    v /= 1024;
    i++;
  }
  return `${fa(v.toFixed(v < 10 && i > 0 ? 1 : 0))} ${u[i]}`;
}

/**
 * مدت (ثانیه) به فارسی.
 * ورودی: s؛ خروجی: string.
 */
function dur(s?: number | null): string {
  if (s == null) return "";
  const x = Math.max(0, Math.round(s));
  if (x < 60) return `${fa(x)} ثانیه`;
  if (x < 3600) return `${fa(Math.round(x / 60))} دقیقه`;
  if (x < 172800) return `${fa((x / 3600).toFixed(1))} ساعت`;
  return `${fa(Math.round(x / 86400))} روز`;
}

/**
 * ساعتِ تهران از epoch (ثانیه) یا ISO.
 * ورودی: v؛ خروجی: string.
 */
function clock(v?: number | string | null): string {
  if (v == null || v === "") return "";
  const t = typeof v === "number" ? v * 1000 : Date.parse(v);
  if (Number.isNaN(t)) return "";
  return new Date(t).toLocaleTimeString("fa-IR", { hour: "2-digit", minute: "2-digit", timeZone: "Asia/Tehran" });
}

/**
 * بخشِ تاشونده با عنوان و شمار (قاعدهٔ «هر کادر باز/بسته»).
 * ورودی‌ها (props): title، count، open، children؛ خروجی: JSX.
 */
function Section({ title, count, open, children }: { title: string; count?: number; open?: boolean; children: ReactNode }) {
  return (
    <details open={open} className="rounded-lg px-3" style={{ border: "1px solid var(--line)", background: "var(--surface)" }}>
      <summary className="cursor-pointer py-2 text-sm font-bold" style={{ color: "var(--text)" }}>
        {title} {count != null ? <span style={{ color: "var(--text-3)", fontWeight: 400 }}>({fa(count)})</span> : null}
      </summary>
      <div className="space-y-2 pb-3 text-xs" style={{ color: "var(--text-2)" }}>
        {children}
      </div>
    </details>
  );
}

/**
 * نوارِ پیشرفت.
 * ورودی‌ها (props): pct؛ خروجی: JSX.
 */
function Bar({ pct }: { pct: number }) {
  return (
    <div className="h-1.5 overflow-hidden rounded" style={{ background: "var(--surface-2)" }}>
      <div style={{ width: `${Math.max(0, Math.min(100, pct))}%`, height: "100%", background: "var(--brand)" }} />
    </div>
  );
}

/**
 * کامپوننت React «NodeNowCard»: کارتِ «الان» ِ گره با کنترل‌ها.
 * ورودی‌ها (props): nodeId، nodeName، onClose.
 * هوک‌ها: useState×5، useRef×1، useEffect×3، useCallback×1.
 * اثر جانبی: GET/POST /compute/nodes/{…}/now/؛ زمان‌بندی (هر ۵ ثانیه تا کارت باز است).
 * خروجی: JSX.
 */
export default function NodeNowCard({ nodeId, nodeName, onClose }: { nodeId: number; nodeName: string; onClose: () => void }) {
  const [v, setV] = useState<NowView | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [ask, setAsk] = useState<{ action: string; args: Args } | null>(null);
  const [minutes, setMinutes] = useState<number>(60);
  const [understand, setUnderstand] = useState(false);
  const [requeue, setRequeue] = useState(true);
  const [note, setNote] = useState<string | null>(null);
  const alive = useRef(true);

  useEffect(() => {
    alive.current = true;
    return () => {
      alive.current = false;
    };
  }, []);

  /**
   * تابعِ پایدار «load»: خواندنِ کارت.
   * خروجی: Promise.
   * اثر جانبی: GET /compute/nodes/{…}/now/؛ setV، setErr.
   */
  const load = useCallback(async () => {
    try {
      const { data } = await api.get<NowView>(`/compute/nodes/${nodeId}/now/`);
      if (!alive.current) return;
      setV(data);
      setErr(null);
    } catch (e) {
      if (alive.current) setErr(errorMessage(e));
    }
  }, [nodeId]);

  useEffect(() => {
    void load();
    const t = window.setInterval(() => void load(), 5000);
    return () => window.clearInterval(t);
  }, [load]);

  /**
   * باز کردنِ کادرِ تأیید برای یک کنترل.
   * ورودی: action، args.
   */
  const open = (action: string, args: Args = {}) => {
    setAsk({ action, args });
    setMinutes(v?.limits.default[action] ?? 60);
    setUnderstand(false);
    setRequeue(true);
  };

  /**
   * فرستادنِ کنترلِ تأییدشده.
   * خروجی: Promise.
   * اثر جانبی: POST /compute/nodes/{…}/now/.
   */
  const send = async () => {
    if (!ask) return;
    const args: Args = { ...ask.args };
    if (MINUTES[ask.action]) args.minutes = minutes;
    if (ask.action === "link.pause") args.i_understand = understand;
    if (ask.action === "node.pause" || ask.action === "instai.pause") args.requeue = requeue;
    try {
      await api.post(`/compute/nodes/${nodeId}/now/`, { action: ask.action, args });
      setNote("فرستاده شد؛ با همگام‌سازیِ بعدیِ سرورِ پردازش (حدودِ ۱۵ ثانیه) اجرا می‌شود.");
      setAsk(null);
      await load();
    } catch (e) {
      setErr(errorMessage(e));
    }
  };

  const s = v?.snapshot || null;
  const act = (action: string, args: Args, label: string, danger = false) => (
    <Button size="sm" variant={danger ? "danger" : "secondary"} disabled={!v?.node.online || !v?.node.supported} onClick={() => open(action, args)}>
      {label}
    </Button>
  );
  const paused = (s?.paused || v?.node.paused) as Row | null;
  const sys = (s?.system || {}) as Row;
  const gpu = (sys.gpu || {}) as Row;
  const remote = (s?.remote || {}) as Row;
  const timers = (remote.timers || {}) as Row;
  const instai = (s?.instai || null) as Row | null;

  return (
    <div className="space-y-2 py-1">
      <div className="flex flex-wrap items-center gap-2">
        <span className="text-sm font-bold" style={{ color: "var(--text)" }}>
          الان روی «{nodeName}» چه می‌گذرد؟
        </span>
        {v && (v.node.online ? <Badge tone="ok">برنامه روشن است</Badge> : <Badge tone="bad">خاموش</Badge>)}
        {paused ? <Badge tone="warn">مکث شده{paused.until ? ` تا ${clock(paused.until)}` : ""}</Badge> : null}
        {v?.age_s != null && <span className="text-xs" style={{ color: "var(--text-3)" }}>به‌روز: {dur(v.age_s)} پیش</span>}
        <span className="flex-1" />
        {v?.node.supported && (paused ? act("node.resume", {}, "ادامهٔ کارِ سرور") : act("node.pause", {}, "مکثِ کلِ سرور (حالتِ بازی)…"))}
        {v?.node.supported && act("diagnose", {}, "چرا کند است؟")}
        <Button size="sm" variant="secondary" onClick={() => void load()}>
          <Icon name="refresh" size={13} /> تازه‌سازی
        </Button>
        <Button size="sm" variant="ghost" onClick={onClose}>
          <Icon name="x" size={13} /> بستن
        </Button>
      </div>
      <ErrorBox message={err} />
      {note && <div className="text-xs" style={{ color: "var(--text-3)" }}>{note}</div>}
      {ask && v && (
        <div className="space-y-2 rounded-lg p-3 text-xs" style={{ border: "1px solid var(--warn)", background: "var(--surface)" }}>
          <div className="text-sm font-bold" style={{ color: "var(--text)" }}>{v.catalog[ask.action]?.title || ask.action}</div>
          <div style={{ color: "var(--text-2)" }}>{v.catalog[ask.action]?.effect}</div>
          {MINUTES[ask.action] && (
            <label className="flex items-center gap-2">
              مدت:
              <select value={minutes} onChange={(e) => setMinutes(Number(e.target.value))} className="rounded px-1" style={{ background: "var(--surface-2)", color: "var(--text)" }}>
                {MINUTES[ask.action].map(([m, l]) => (
                  <option key={m} value={m}>{l}</option>
                ))}
              </select>
            </label>
          )}
          {ask.action === "link.pause" && (
            <label className="flex items-center gap-2" style={{ color: "var(--warn)" }}>
              <input type="checkbox" checked={understand} onChange={(e) => setUnderstand(e.target.checked)} />
              می‌دانم که تا پایانِ این زمان پشتیبانیِ NM به آن کامپیوتر راه ندارد.
            </label>
          )}
          {(ask.action === "node.pause" || ask.action === "instai.pause") && (
            <label className="flex items-center gap-2">
              <input type="checkbox" checked={requeue} onChange={(e) => setRequeue(e.target.checked)} />
              کارهای در حالِ اجرا به صف برگردند (پیشنهادی)
            </label>
          )}
          <div className="flex gap-2">
            <Button size="sm" variant="primary" disabled={ask.action === "link.pause" && !understand} onClick={() => void send()}>
              بله، انجام بده
            </Button>
            <Button size="sm" variant="ghost" onClick={() => setAsk(null)}>
              نه
            </Button>
          </div>
        </div>
      )}
      {!v ? (
        !err && <Spinner size={16} />
      ) : !v.node.supported ? (
        <div className="text-xs" style={{ color: "var(--text-3)" }}>
          برنامهٔ آن کامپیوتر (نسخهٔ <span dir="ltr">{v.node.agent || "?"}</span>) هنوز صفحهٔ «الان» را ندارد؛ با به‌روزرسانیِ خودکار به نسخهٔ{" "}
          <span dir="ltr">{v.node.min_agent}</span> یا تازه‌تر می‌رسد.
        </div>
      ) : (
        <div className="space-y-2">
          {!s && <div className="text-xs" style={{ color: "var(--text-3)" }}>هنوز گزارشی از آن کامپیوتر نرسیده (چند ثانیه صبر کنید).</div>}
          {s && !s.fresh && (
            <div className="text-xs" style={{ color: "var(--text-3)" }}>
              جزئیاتِ کارتِ گرافیک، اتصال‌ها و برنامه‌ها تا چند ثانیهٔ دیگر می‌رسد (آن کامپیوتر فقط وقتی کسی نگاه می‌کند جمع‌آوری می‌کند).
            </div>
          )}
          <Section title="کارهایی که همین الان انجام می‌شود" count={(s?.running || []).length} open>
            {(s?.running || []).map((j: Row) => (
              <div key={j.uid} className="space-y-1">
                <div className="font-bold" style={{ color: "var(--text)" }}>
                  {j.kind_fa} {j.paused ? <Badge tone="warn">مکث</Badge> : j.want ? <Badge tone="warn">در حالِ برگشت/لغو</Badge> : <Badge tone="ok">در حالِ اجرا</Badge>}
                </div>
                <div>{j.purpose}</div>
                <Bar pct={(j.progress || 0) * 100} />
                <div style={{ color: "var(--text-3)" }}>
                  {fa(Math.round((j.progress || 0) * 100))}٪ {j.message ? `— ${j.message}` : ""} — شروع {clock(j.started)}
                  {j.eta_s != null ? ` — حدوداً ${dur(j.eta_s)} مانده` : ""} — <code dir="ltr">{j.short}</code>
                </div>
                <div className="flex flex-wrap gap-1">
                  {j.paused ? act("job.resume", { uid: j.uid }, "ادامه") : act("job.pause", { uid: j.uid }, "مکث")}
                  {act("job.requeue", { uid: j.uid }, "برگرداندن به صف")}
                  {act("job.cancel", { uid: j.uid }, "لغو", true)}
                </div>
              </div>
            ))}
            {!(s?.running || []).length && <div>الان کاری روی این سرور اجرا نمی‌شود.</div>}
            {instai && (
              <div className="space-y-1" data-testid="instai-row">
                <div className="font-bold" style={{ color: "var(--text)" }}>
                  InstAI{instai.task ? ` — ${instai.task.title}` : ""}{" "}
                  {!instai.alive ? <Badge tone="warn">خاموش</Badge>
                    : instai.paused ? <Badge tone="warn">مکث شده{instai.paused.until ? ` تا ${clock(instai.paused.until)}` : ""}</Badge>
                    : instai.task ? <Badge tone="ok">در حالِ اجرا</Badge>
                    : instai.online ? <Badge>منتظرِ کار</Badge> : <Badge tone="warn">سایت جواب نمی‌دهد</Badge>}
                </div>
                <div>{instai.task ? instai.task.text : "کارهای سایتِ InstAI هم روی همین کارت انجام می‌شود؛ دو برنامه نوبتی کار می‌کنند."}</div>
                {instai.task ? <Bar pct={(instai.task.progress || 0) * 100} /> : null}
                <div className="flex flex-wrap gap-1">
                  {instai.paused ? act("instai.resume", {}, "ادامهٔ InstAI") : instai.alive ? act("instai.pause", {}, "مکثِ InstAI…") : null}
                </div>
              </div>
            )}
          </Section>
          <Section title="دانلودها و نصب‌ها" count={(s?.downloads || []).length}>
            <div className="flex flex-wrap gap-1">
              {s?.downloads_held ? act("download.resume", {}, "ادامهٔ دانلودِ مدل‌ها") : act("download.pause", {}, "مکثِ دانلودِ مدل‌ها")}
            </div>
            {(s?.downloads || []).map((d: Row) => (
              <div key={d.key}>
                <div className="font-bold" style={{ color: "var(--text)" }}>{d.what} {d.held ? <Badge tone="warn">مکث</Badge> : null}</div>
                <div>{d.why}</div>
                {d.total ? <Bar pct={(100 * (d.bytes || 0)) / d.total} /> : null}
                <div style={{ color: "var(--text-3)" }}>
                  {d.bytes != null ? `${size(d.bytes)}${d.total ? ` از ${size(d.total)}` : ""}` : ""}
                  {d.speed ? ` — ${size(d.speed)} در ثانیه` : ""}
                  {d.eta_s != null ? ` — حدوداً ${dur(d.eta_s)} مانده` : ""}
                </div>
              </div>
            ))}
          </Section>
          <Section title="اتصال‌های راه‌دور به آن کامپیوتر" count={(remote.items || []).length}>
            {remote.helper === false && <div style={{ color: "var(--warn)" }}>«دستیارِ مدیریتیِ NM» روی آن کامپیوتر روشن نیست؛ دیدنِ کاملِ نشست‌ها و قطع/بستن به آن نیاز دارد (Install-Now-Helper.bat، یک بار با تأییدِ مدیر).</div>}
            {timers.remote_block && (
              <div style={{ color: "var(--warn)" }}>
                دسترسیِ مستقیم بسته است تا {clock(timers.remote_block.until)} ({timers.remote_block.by}). {act("remote.allow", {}, "همین حالا باز کن")}
              </div>
            )}
            {timers.link_pause && (
              <div style={{ color: "var(--warn)" }}>
                تونلِ پیوند مکث است تا {clock(timers.link_pause.until)} ({timers.link_pause.by}). {act("link.resume", {}, "همین حالا وصل کن")}
              </div>
            )}
            {(remote.items || []).map((i: Row) => (
              <div key={i.id}>
                <div className="font-bold" style={{ color: "var(--text)" }}>{i.title}</div>
                <div>{i.meaning}</div>
                <div style={{ color: "var(--text-3)" }}>
                  {i.from ? `از: ${i.from}` : ""} {i.user ? `— کاربر: ${i.user}` : ""} {i.key ? `— کلید: ${i.key}` : ""} {i.since ? `— از ${clock(i.since)}` : ""}
                </div>
                <div className="flex flex-wrap gap-1">
                  {i.can_disconnect && i.kind !== "tunnel" ? act("remote.disconnect", { id: i.id }, "قطعِ این اتصال", true) : null}
                  {i.kind === "tunnel" && !timers.link_pause ? act("link.pause", {}, "مکثِ تونلِ پیوند…", true) : null}
                </div>
              </div>
            ))}
            {!timers.remote_block && <div>{act("remote.block", {}, "بستنِ موقتِ دسترسیِ راه‌دور", true)}</div>}
          </Section>
          {s?.system && (
            <Section title="کارتِ گرافیک، پردازنده، حافظه، دیسک و اینترنت">
              {gpu.name ? (
                <div>
                  کارتِ گرافیک <span dir="ltr">{gpu.name}</span>: مصرف {fa(gpu.util ?? "؟")}٪ — حافظه {fa(gpu.mem_used ?? "؟")} از {fa(gpu.mem_total ?? "؟")} مگابایت — {fa(gpu.temp ?? "؟")} درجه
                </div>
              ) : (
                <div>کارتِ NVIDIA گزارش نشده.</div>
              )}
              {sys.cpu != null && <div>پردازنده: {fa(Math.round(sys.cpu))}٪</div>}
              {sys.mem_total ? <div>رم: {size(sys.mem_total - sys.mem_free)} از {size(sys.mem_total)}</div> : null}
              {sys.line ? <div>اینترنت: دریافت {size(sys.line.down || 0)}/ثانیه — ارسال {size(sys.line.up || 0)}/ثانیه</div> : null}
              {(sys.disks || []).map((d: Row) => (
                <div key={d.drive}>دیسکِ <span dir="ltr">{d.drive}</span>: {size(d.free)} آزاد از {size(d.total)}</div>
              ))}
            </Section>
          )}
          {s?.models && (
            <Section title="مدل‌های بارشده در حافظه" count={(s.models.ollama?.loaded || []).length}>
              {(s.models.ollama?.loaded || []).map((m: Row) => (
                <div key={m.name} className="flex flex-wrap items-center gap-2">
                  <span>Ollama: «<span dir="ltr">{m.name}</span>» {m.vram ? `— ${size(m.vram)}` : ""}</span>
                  {act("model.unload", { service: "ollama", model: m.name }, "خالی کردنِ حافظه")}
                </div>
              ))}
              <div className="flex flex-wrap items-center gap-2">
                <span>ComfyUI: {s.models.comfyui?.up ? `روشن — در حالِ اجرا ${fa(s.models.comfyui.running || 0)}، در صف ${fa(s.models.comfyui.pending || 0)}` : "خاموش"}</span>
                {s.models.comfyui?.up ? act("model.unload", { service: "comfyui" }, "خالی کردنِ حافظه") : null}
              </div>
            </Section>
          )}
          <Section title="صفِ انتظارِ این سرور و دلیلِ انتظار" count={(v.queue.waiting || []).length}>
            {(v.queue.waiting || []).map((j: Row, i: number) => (
              <div key={j.uid}>
                <div className="font-bold" style={{ color: "var(--text)" }}>{fa(i + 1)}. {j.kind_label}</div>
                <div>{j.purpose_fa}</div>
                <div style={{ color: "var(--text-3)" }}>{j.status_text}</div>
              </div>
            ))}
            {!(v.queue.waiting || []).length && <div>صف خالی است.</div>}
          </Section>
          {s?.programs && (
            <Section title="برنامه‌های در حالِ اجرا و اینکه هر کدام چیست" count={s.programs.length}>
              {s.programs.map((p: Row) => (
                <div key={`${p.pid}-${p.title}`} className="flex flex-wrap items-center gap-2">
                  <span className="font-bold" style={{ color: "var(--text)" }}>{p.title}</span>
                  <span>{p.why}</span>
                  {p.by_node ? <Badge>NM اجرا کرده</Badge> : null}
                  {p.can_stop ? act("program.stop", p.key ? { key: p.key } : { pid: p.pid }, "بستن", true) : null}
                </div>
              ))}
            </Section>
          )}
          {s?.autopilot && (
            <Section title="کارهای پس‌زمینهٔ خودکار" count={(s.autopilot.jobs || []).length}>
              {(s.autopilot.jobs || []).map((j: Row) => (
                <div key={j.name} className="flex flex-wrap items-center gap-2">
                  <span className="font-bold" style={{ color: "var(--text)" }}>{j.title}</span>
                  <span>{j.state_fa}</span>
                  {j.can_pause ? act("autopilot.pause", { name: j.name }, "مکث") : null}
                  {j.can_resume ? act("autopilot.resume", { name: j.name }, "ادامه") : null}
                </div>
              ))}
            </Section>
          )}
          {s?.diagnosis && (
            <Section title="چرا کند است؟" count={(s.diagnosis as Row[]).filter((d) => d.level !== "ok").length}>
              {(s.diagnosis as Row[]).map((d, i) => (
                <div key={i}>
                  <span style={{ color: d.level === "bad" ? "var(--bad)" : d.level === "warn" ? "var(--warn)" : "var(--ok)" }}>{d.text}</span> {d.hint}
                </div>
              ))}
            </Section>
          )}
          <Section title="کنترل‌ها (چه کسی، کِی، نتیجه)" count={(v.pending || []).length + (v.results || []).length}>
            {(v.pending || []).map((a) => (
              <div key={a.id}>
                <Badge tone="info">در راه</Badge> {a.title} — {a.by} — {clock(a.at)}
              </div>
            ))}
            {(v.results || []).map((a) => (
              <div key={a.id}>
                {a.ok ? <Badge tone="ok">انجام شد</Badge> : <Badge tone={a.state === "expired" ? "warn" : "bad"}>{a.state === "expired" ? "بی‌جواب" : "ناموفق"}</Badge>}{" "}
                {a.title} — {a.by} — {clock(a.done_at || a.at)} — {a.text}
              </div>
            ))}
            {(s?.actions || []).map((a: Row, i: number) => (
              <div key={`l${i}`} style={{ color: "var(--text-3)" }}>
                روی همان کامپیوتر: {a.title || a.action} — {a.who} — {clock(a.at)} — {a.text}
              </div>
            ))}
          </Section>
        </div>
      )}
    </div>
  );
}
