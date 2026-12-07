/**
 * اجزای مشترکِ رابطِ بخشِ تجارت: دکمهٔ «؟» و راهنمای بافتاری، «این صفحه چه می‌کند؟»، نشانِ اطمینان
 * (رسمی/ثانویه/حدس)، مبلغ و تاریخِ شمسی، کادرِ تاریخ، پنجرهٔ مودال، زبانه، نوارِ پیشرفت، تأییدِ دومرحله‌ای
 * و نمایشِ خطای API (با موانعِ تکمیلِ مرحله).
 * نمادهای اصلی: HelpBtn، HelpDrawer، PageHelp، ConfidenceBadge، StatusBadge، Money، JDate، DateField،
 * MoneyField، Modal، Tabs، Progress، ConfirmButton، ErrorNote، Section، KV، Muted.
 * وابسته به: components/ui.tsx، components/Icon.tsx، components/NumberField.tsx، features/trade/{api,context,dates,format}.
 * استفاده می‌شود در: همهٔ صفحه‌های features/trade.
 */

import { ReactNode, useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";

import Icon from "../../components/Icon";
import NumberField from "../../components/NumberField";
import { Badge, Button, Card, Input } from "../../components/ui";
import { get, type Problem, type Rec } from "./api";
import { useRefs, useTrade } from "./context";
import { isoToday, jalaliLong, jalaliText, parseDateInput, relativeDays } from "./dates";
import { money, moneyUnit } from "./format";
import { statusLabelFa } from "./labels";

/** متنِ کم‌رنگ (توضیحِ فرعی). */
export function Muted({ children, className = "", dir }: { children: ReactNode; className?: string; dir?: "ltr" | "rtl" }) {
  return (
    <span className={`text-xs ${className}`} dir={dir} style={{ color: "var(--text-3)" }}>
      {children}
    </span>
  );
}

/**
 * دکمهٔ کوچکِ «؟»: با کلیک، راهنمای بافتاریِ همین کلید (`learn/help/?keys=`) در پنجرهٔ کناری باز می‌شود
 * («این چیست؟ / چرا مهم است؟ / نکتهٔ عملی» و پیوند به درس).
 */
export function HelpBtn({ k, label = "راهنما" }: { k: string; label?: string }) {
  const { openHelp } = useTrade();
  return (
    <button
      type="button"
      className="tr-help-btn"
      aria-label={`${label}: ${k}`}
      title="این چیست؟ راهنمای همین بخش"
      data-help={k}
      onClick={(e) => {
        e.preventDefault();
        e.stopPropagation();
        openHelp(k);
      }}
    >
      ؟
    </button>
  );
}

/** نامِ نشانِ اطمینانِ منبع. */
const CONF: Record<string, { label: string; tone: "ok" | "info" | "warn" }> = {
  official: { label: "منبعِ رسمی", tone: "ok" },
  secondary: { label: "منبعِ ثانویه", tone: "info" },
  guess: { label: "حدس / تأییدنشده", tone: "warn" },
};

/** نشانِ اطمینانِ یک عددِ مقرراتی: رسمی (سبز)، ثانویه (آبی)، حدس (زرد). */
export function ConfidenceBadge({ c }: { c: string | null | undefined }) {
  const x = CONF[c ?? ""] ?? { label: c || "نامشخص", tone: "warn" as const };
  return <Badge tone={x.tone}>{x.label}</Badge>;
}

/** رنگِ نشانِ وضعیت بر پایهٔ مقدار (open/done/blocked …). */
const TONES: Record<string, "neutral" | "brand" | "ok" | "warn" | "bad" | "info"> = {
  open: "brand", active: "brand", in_transit: "info", booked: "info", planned: "neutral",
  done: "ok", paid: "ok", received: "ok", verified: "ok", approved: "ok", delivered: "ok", cleared: "ok", settled: "ok",
  released: "ok", exited: "ok", decided: "ok", accepted: "ok", issued: "ok", attended: "ok", clear: "ok",
  blocked: "bad", rejected: "bad", cancelled: "bad", discrepant: "bad", overdue: "bad", missing: "warn", todo: "warn",
  on_hold: "warn", pending: "neutral", requested: "info", partial: "warn", review: "warn", unscreened: "neutral",
  prospect: "neutral", contacted: "info", negotiating: "warn", inactive: "neutral",
  danger: "bad", warn: "warn", info: "info", skipped: "neutral", draft: "neutral", not_needed: "neutral",
};

/**
 * نشانِ وضعیت: `value` کلیدِ سرور، `label` نامِ فارسی. اگر `label` ندهید نامِ فارسی از جدولِ `STATUS_FA` یا فهرست‌های سرور
 * (`labels.ts`) می‌آید؛ هیچ‌وقت کلیدِ انگلیسیِ خام («planned»، «in_transit») به کاربر نشان داده نمی‌شود.
 */
export function StatusBadge({ value, label }: { value: string | null | undefined; label?: string }) {
  const refs = useRefs();
  if (!value) return null;
  return <Badge tone={TONES[value] ?? "neutral"}>{label ?? statusLabelFa(value, refs?.enums)}</Badge>;
}

/** مبلغ با جداکنندهٔ هزارگان و واحد (کدِ ارز یا «ریال»)؛ مقدارِ خالی «—». */
export function Money({ v, cur = "", max = 2, strong = false }: { v: unknown; cur?: string; max?: number; strong?: boolean }) {
  const text = cur ? moneyUnit(v, cur === "IRR" ? "ریال" : cur, max) : money(v, max);
  return (
    <span className="u-num" dir="ltr" style={{ fontWeight: strong ? 800 : undefined, unicodeBidi: "isolate" }}>
      {text}
    </span>
  );
}

/** تاریخِ شمسی از ISO، با «n روز مانده/گذشته» اختیاری. */
export function JDate({ v, rel = false, long = false }: { v: string | null | undefined; rel?: boolean; long?: boolean }) {
  if (!v) return <Muted>—</Muted>;
  const text = long ? jalaliLong(v) : jalaliText(v);
  return (
    <span className="u-num" title={String(v).slice(0, 10)}>
      {text}
      {rel && relativeDays(v) ? <Muted className="ms-1.5">({relativeDays(v)})</Muted> : null}
    </span>
  );
}

/**
 * کادرِ تاریخ: شمسی تایپ می‌شود («۱۴۰۵/۰۹/۱۴»؛ میلادیِ «2026-12-05» هم خوانده می‌شود) و مقدارِ بیرونی
 * همیشه «YYYY-MM-DD» میلادی است. زیرِ کادر معادلِ میلادی/شمسی و دکمهٔ «امروز» نشان داده می‌شود.
 */
export function DateField({ value, onChange, id, disabled }: { value: string; onChange: (v: string) => void; id?: string; disabled?: boolean }) {
  const [text, setText] = useState(jalaliText(value));
  const [bad, setBad] = useState(false);
  const last = useRef(value);
  useEffect(() => {
    if (value !== last.current) {
      last.current = value;
      setText(jalaliText(value));
      setBad(false);
    }
  }, [value]);
  // اعمالِ متنِ تایپ‌شدهٔ تاریخ: خالی ⇒ پاک، نامعتبر ⇒ خطا، معتبر ⇒ مقدارِ ISO
  const commit = (t: string) => {
    setText(t);
    if (!t.trim()) {
      last.current = "";
      setBad(false);
      onChange("");
      return;
    }
    const iso = parseDateInput(t);
    setBad(!iso);
    if (iso) {
      last.current = iso;
      onChange(iso);
    }
  };
  return (
    <span className="block">
      <span className="flex items-center gap-1.5">
        <Input
          id={id}
          dir="ltr"
          style={{ textAlign: "right" }}
          inputMode="numeric"
          autoComplete="off"
          placeholder="۱۴۰۵/۰۹/۱۴"
          value={text}
          disabled={disabled}
          aria-invalid={bad || undefined}
          onChange={(e) => commit(e.target.value)}
          onBlur={() => {
            if (!bad && last.current) setText(jalaliText(last.current));
          }}
        />
        {!disabled && (
          <Button type="button" variant="ghost" size="sm" onClick={() => commit(jalaliText(isoToday()))} title="امروز">
            امروز
          </Button>
        )}
      </span>
      <span className="mt-1 block text-xs" style={{ color: bad ? "var(--bad)" : "var(--text-3)", minHeight: "1.1em" }}>
        {bad ? "تاریخ را مثل ۱۴۰۵/۰۹/۱۴ بنویسید." : value ? `میلادی: ${value}` : ""}
      </span>
    </span>
  );
}

/** کادرِ مبلغ/عدد (ارقامِ فارسی را می‌پذیرد، مقدارِ بیرونی رشتهٔ لاتین است). `unit` زیرِ کادر کنارِ مقدار می‌آید. */
export function MoneyField({ value, onChange, unit = "", decimals = true, id }: { value: string; onChange: (v: string) => void; unit?: string; decimals?: boolean; id?: string }) {
  return <NumberField value={value} onChange={onChange} unit={unit} decimals={decimals} id={id} />;
}

/** پنجرهٔ مودال با بستنِ Escape؛ محتوا اسکرول می‌شود و روی موبایل تمام‌عرض است. */
export function Modal({
  title,
  onClose,
  children,
  footer,
  wide = false,
}: {
  title: string;
  onClose: () => void;
  children: ReactNode;
  footer?: ReactNode;
  wide?: boolean;
}) {
  useEffect(() => {
    // بستن با Escape
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    const prev = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      window.removeEventListener("keydown", onKey);
      document.body.style.overflow = prev;
    };
  }, [onClose]);
  return (
    <div className="tr-modal-back" role="presentation" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div className={`tr-modal ${wide ? "tr-modal-wide" : ""}`} role="dialog" aria-modal="true" aria-label={title}>
        <div className="tr-modal-head">
          <h3 className="text-base font-extrabold" style={{ color: "var(--text)" }}>
            {title}
          </h3>
          <button type="button" className="tr-x" onClick={onClose} aria-label="بستن">
            <Icon name="x" size={16} />
          </button>
        </div>
        <div className="tr-modal-body">{children}</div>
        {footer && <div className="tr-modal-foot">{footer}</div>}
      </div>
    </div>
  );
}

/** زبانه‌های درونِ صفحه (حالتِ کنترل‌شده). `count` عددِ کوچکِ کنارِ نام. */
export function Tabs({
  tabs,
  value,
  onChange,
}: {
  tabs: { key: string; label: string; count?: number | null; hint?: string }[];
  value: string;
  onChange: (key: string) => void;
}) {
  return (
    <nav className="u-tabs tr-nav" role="tablist">
      {tabs.map((t) => (
        <button
          key={t.key}
          type="button"
          role="tab"
          aria-selected={value === t.key}
          title={t.hint}
          className={`u-tab ${value === t.key ? "active" : ""}`}
          onClick={() => onChange(t.key)}
        >
          {t.label}
          {t.count ? <span className="u-num ms-1.5 text-[11px]" style={{ color: "var(--text-3)" }}>{money(t.count, 0)}</span> : null}
        </button>
      ))}
    </nav>
  );
}

/** نوارِ پیشرفت (۰ تا ۱۰۰). */
export function Progress({ pct, tone = "brand" }: { pct: number; tone?: "brand" | "ok" | "warn" | "bad" }) {
  const p = Math.max(0, Math.min(100, pct));
  return (
    <div className="u-meter" role="progressbar" aria-valuenow={p} aria-valuemin={0} aria-valuemax={100}>
      <span style={{ width: `${p}%`, background: `var(--${tone})` }} />
    </div>
  );
}

/** دکمه‌ای که کنشِ خطرناک را با یک پرسشِ درجا («مطمئنید؟ بله / نه») تأیید می‌کند. */
export function ConfirmButton({
  children,
  onConfirm,
  question = "مطمئنید؟",
  variant = "danger",
  size = "sm",
  disabled,
}: {
  children: ReactNode;
  onConfirm: () => void | Promise<void>;
  question?: string;
  variant?: "danger" | "secondary" | "ghost";
  size?: "sm";
  disabled?: boolean;
}) {
  const [ask, setAsk] = useState(false);
  if (!ask) {
    return (
      <Button type="button" variant={variant} size={size} disabled={disabled} onClick={() => setAsk(true)}>
        {children}
      </Button>
    );
  }
  return (
    <span className="inline-flex items-center gap-1.5">
      <Muted>{question}</Muted>
      <Button
        type="button"
        variant="danger"
        size="sm"
        onClick={async () => {
          setAsk(false);
          await onConfirm();
        }}
      >
        بله
      </Button>
      <Button type="button" variant="ghost" size="sm" onClick={() => setAsk(false)}>
        نه
      </Button>
    </span>
  );
}

/**
 * نمایشِ خطای API: پیامِ فارسی و، اگر کدِ `requirements` باشد، فهرستِ موانعِ تکمیلِ مرحله (کارها، اسناد،
 * بندهای انطباق)؛ اگر `in_use` باشد، جاهایی که آن مورد در آن‌ها به‌کار رفته.
 */
export function ErrorNote({ problem }: { problem: Problem | string | null | undefined }) {
  if (!problem) return null;
  const p: Problem = typeof problem === "string" ? { message: problem } : problem;
  const d = p.data ?? {};
  const names: [string, string][] = [["tasks", "کارهای الزامیِ انجام‌نشده"], ["documents", "سندهای الزامیِ دریافت‌نشده"], ["compliance", "بندهای انطباقِ الزامیِ انجام‌نشده"]];
  return (
    <div role="alert" className="rounded-xl px-4 py-3 text-sm" style={{ background: "var(--bad-soft)", color: "var(--text)", border: "1px solid color-mix(in srgb, var(--bad) 30%, transparent)" }}>
      <div style={{ color: "var(--bad)", fontWeight: 700 }}>{p.message}</div>
      {p.code === "requirements" &&
        names.map(([k, label]) =>
          Array.isArray(d[k]) && d[k].length ? (
            <div key={k} className="mt-2">
              <div className="text-xs font-bold" style={{ color: "var(--text-2)" }}>{label}:</div>
              <ul className="ms-5 list-disc text-xs leading-6" style={{ color: "var(--text-2)" }}>
                {d[k].map((x: Rec, i: number) => (
                  <li key={i}>{x.title ?? x.name ?? JSON.stringify(x)}</li>
                ))}
              </ul>
            </div>
          ) : null,
        )}
      {p.code === "in_use" && Array.isArray(d.used_in) && (
        <ul className="ms-5 mt-1 list-disc text-xs leading-6" style={{ color: "var(--text-2)" }}>
          {d.used_in.map((x: Rec, i: number) => (
            <li key={i}>{x.label}: {money(x.count, 0)}</li>
          ))}
        </ul>
      )}
    </div>
  );
}

/** کارتِ بخش‌دار با عنوان، دکمهٔ «؟» و کنش‌های سمتِ دیگر. */
export function Section({
  title,
  help,
  actions,
  children,
  id,
}: {
  title: ReactNode;
  help?: string;
  actions?: ReactNode;
  children: ReactNode;
  id?: string;
}) {
  return (
    <Card className="tr-section" padded>
      <div id={id} className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <h2 className="flex items-center gap-1.5 text-base font-extrabold" style={{ color: "var(--text)" }}>
          {title}
          {help && <HelpBtn k={help} />}
        </h2>
        {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
      </div>
      {children}
    </Card>
  );
}

/** جدولِ «برچسب: مقدار» فشرده. */
export function KV({ rows }: { rows: [ReactNode, ReactNode][] }) {
  return (
    <dl className="tr-kv">
      {rows.map(([k, v], i) => (
        <div key={i}>
          <dt>{k}</dt>
          <dd>{v === null || v === undefined || v === "" ? <Muted>—</Muted> : v}</dd>
        </div>
      ))}
    </dl>
  );
}

/**
 * «این صفحه چه می‌کند؟» — نوارِ راهنمای کوچکِ بالای هر صفحه. بازبودنش در حافظهٔ مرورگر می‌ماند؛ اولین بار
 * باز است تا کاربرِ تازه‌کار بداند صفحه برای چیست.
 */
export function PageHelp({
  id,
  what,
  steps = [],
  tip,
  lesson,
}: {
  id: string;
  what: string;
  steps?: string[];
  tip?: string;
  /** کلیدِ درسی که این صفحه را توضیح می‌دهد (پیوند به آموزش). */
  lesson?: string;
}) {
  const { storeId } = useTrade();
  const storageKey = `trade-pagehelp-${id}`;
  const [open, setOpen] = useState<boolean>(() => {
    try {
      return localStorage.getItem(storageKey) !== "closed";
    } catch {
      return true;
    }
  });
  // روشن/خاموش‌کردن (و ماندن در حافظهٔ مرورگر یا ثبت در سرور)
  const toggle = () => {
    setOpen((o) => {
      try {
        localStorage.setItem(storageKey, o ? "closed" : "open");
      } catch {
        /* حافظهٔ مرورگر بسته است */
      }
      return !o;
    });
  };
  return (
    <div className="tr-pagehelp" data-testid="page-help">
      <button type="button" className="tr-pagehelp-head" onClick={toggle} aria-expanded={open}>
        <Icon name="bulb" size={15} />
        این صفحه چه می‌کند؟
        <Icon name={open ? "up" : "down"} size={14} />
      </button>
      {open && (
        <div className="tr-pagehelp-body">
          <p>{what}</p>
          {steps.length > 0 && (
            <ol className="ms-5 mt-1 list-decimal leading-7">
              {steps.map((s, i) => (
                <li key={i}>{s}</li>
              ))}
            </ol>
          )}
          {tip && (
            <p className="mt-1" style={{ color: "var(--text-3)" }}>
              نکته: {tip}
            </p>
          )}
          {lesson && (
            <Link className="mt-1 inline-block text-xs" style={{ color: "var(--brand)" }} to={`/stores/${storeId}/trade/learn/lesson/${lesson}`}>
              درسِ مربوط را بخوانید ←
            </Link>
          )}
        </div>
      )}
    </div>
  );
}

/** حافظهٔ متنِ راهنماها (کلید ⇒ ردیفِ `learn/help` یا null اگر نبود). */
const helpCache = new Map<string, Rec | null>();

/**
 * متنِ راهنمای بافتاریِ یک کلید را برمی‌گرداند (با حافظه)؛ اگر نبود یا خطا شد null.
 * اثر جانبی: `GET /trade/learn/help/?keys=<کلید>` (فقط بارِ اول).
 */
export async function fetchHelp(key: string): Promise<Rec | null> {
  if (helpCache.has(key)) return helpCache.get(key) ?? null;
  try {
    const d = await get<{ results: Rec[] }>("/trade/learn/help/", { keys: key });
    const row = d.results?.[0] ?? null;
    helpCache.set(key, row);
    return row;
  } catch {
    return null;
  }
}

/** هوکِ خواندنِ یک راهنما؛ تا نرسیده `undefined`، اگر نبود `null`. */
export function useHelpItem(key: string | null | undefined): Rec | null | undefined {
  const [item, setItem] = useState<Rec | null | undefined>(key && helpCache.has(key) ? helpCache.get(key) : undefined);
  useEffect(() => {
    if (!key) {
      setItem(null);
      return;
    }
    setItem(helpCache.has(key) ? helpCache.get(key) : undefined);
    let alive = true;
    fetchHelp(key).then((r) => alive && setItem(r));
    return () => {
      alive = false;
    };
  }, [key]);
  return item;
}

/** پنجرهٔ کناریِ راهنمای بافتاری؛ متنِ هر کلید را از `learn/help/?keys=` می‌خواند و در حافظه نگه می‌دارد. */

/** پنجرهٔ راهنما: `k` کلیدِ راهنما یا null (بسته). */
export function HelpDrawer({ k, onClose }: { k: string | null; onClose: () => void }) {
  const { storeId } = useTrade();
  const item = useHelpItem(k);
  useEffect(() => {
    if (!k) return;
    // بستن با Escape
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [k, onClose]);
  if (!k) return null;
  const base = `/stores/${storeId}/trade/learn`;
  return (
    <div className="tr-drawer-back" role="presentation" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <aside className="tr-drawer" role="dialog" aria-label="راهنما" data-testid="help-drawer">
        <div className="tr-modal-head">
          <h3 className="text-base font-extrabold" style={{ color: "var(--text)" }}>
            {item?.title_fa ?? "راهنما"}
          </h3>
          <button type="button" className="tr-x" onClick={onClose} aria-label="بستن راهنما">
            <Icon name="x" size={16} />
          </button>
        </div>
        <div className="tr-modal-body text-sm leading-7" style={{ color: "var(--text-2)" }}>
          {item === undefined && <Muted>در حالِ خواندن…</Muted>}
          {item === null && <p>برای این بخش هنوز راهنمایی نوشته نشده است. از «آموزش» و «واژه‌نامه» کمک بگیرید.</p>}
          {item && (
            <>
              {item.volatile && (
                <div className="mb-3 rounded-lg px-3 py-2 text-xs" style={{ background: "var(--warn-soft)", color: "var(--text)" }}>
                  <b>این بخش مدام تغییر می‌کند.</b> {item.volatile_note}
                </div>
              )}
              {item.what_fa && (
                <>
                  <h4 className="font-bold" style={{ color: "var(--text)" }}>این چیست؟</h4>
                  <p>{item.what_fa}</p>
                </>
              )}
              {item.why_fa && (
                <>
                  <h4 className="mt-3 font-bold" style={{ color: "var(--text)" }}>چرا مهم است؟</h4>
                  <p>{item.why_fa}</p>
                </>
              )}
              {item.tip_fa && (
                <>
                  <h4 className="mt-3 font-bold" style={{ color: "var(--text)" }}>نکتهٔ عملی</h4>
                  <p>{item.tip_fa}</p>
                </>
              )}
              <div className="mt-4 flex flex-wrap gap-2">
                {item.lesson_key && (
                  <Link className="u-btn u-btn-secondary u-btn-sm" to={`${base}/lesson/${item.lesson_key}`} onClick={onClose}>
                    درسِ مربوط
                  </Link>
                )}
                {item.glossary_key && (
                  <Link className="u-btn u-btn-ghost u-btn-sm" to={`${base}/glossary?term=${item.glossary_key}`} onClick={onClose}>
                    در واژه‌نامه
                  </Link>
                )}
              </div>
            </>
          )}
        </div>
      </aside>
    </div>
  );
}
