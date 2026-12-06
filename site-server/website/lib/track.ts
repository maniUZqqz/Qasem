/**
 * کلاینتِ تحلیلِ درونی (first-party): جلسه، رویدادها، `flush` و ثبتِ هنگامِ ترک صفحه.
 * نمادهای اصلی: type EventName، currentSessionId()، flush()، track()، installFlushHandlers().
 * وابسته به: lib/publicApi.ts.
 * استفاده می‌شود در: components/Analytics.tsx، components/ContactForm.tsx،
 * components/tools/ToolRunner.tsx.
 */

/**
 * First-party analytics client.
 *
 * Design constraints, taken from what the site publicly says (privacy and cookie pages, kept truthful in lib/legal.ts):
 *   - no cookie set by THIS client (the returning-visitor cookies nmi_v/nmi_s come from the separate nm_insight tracker, /insight/t.js,
 *     and are described on the cookie page)
 *   - no third-party script (the privacy page says processing is ours)
 *   - nothing here that identifies a person across visits
 *
 * So: a random id in `sessionStorage`, gone when the tab closes. Enough to
 * stitch one visit into a funnel, useless for following anybody.
 *
 * Events are buffered and flushed on a timer or when the page is hidden, so a
 * visit costs a couple of requests rather than one per click. Everything is
 * best-effort — analytics must never be why a visitor sees an error, so every
 * failure path is a silent no-op.
 */
import { publicApiUrl } from "./publicApi";

const KEY = "upmarket.sid";
const FLUSH_MS = 3000;
const MAX_BUFFER = 20;

/**
 * نوع «EventName»: یکی از "page_view"، "cta_click"، "pricing_view"، "plan_selected"،
 * "contact_submitted"، "signup_started"، "signup_completed"، "tool_used".
 */
export type EventName =
  | "page_view"
  | "cta_click"
  | "pricing_view"
  | "plan_selected"
  | "contact_submitted"
  | "signup_started"
  | "signup_completed"
  | "tool_used";

type Payload = {
  name: EventName;
  session: string;
  path: string;
  locale: string;
  referrer: string;
  utm: Record<string, string>;
  props: Record<string, string>;
};

let buffer: Payload[] = [];
let timer: ReturnType<typeof setTimeout> | null = null;

/**
 * تابع «sessionId»: شناسهٔ نشست.
 * خروجی: string.
 * اثر جانبی: sessionStorage.خواندن، sessionStorage.نوشتن.
 */
function sessionId(): string {
  if (typeof window === "undefined") return "";
  try {
    let id = sessionStorage.getItem(KEY);
    if (!id) {
      id =
        typeof crypto !== "undefined" && "randomUUID" in crypto
          ? crypto.randomUUID()
          : `${Date.now().toString(36)}-${Math.random().toString(36).slice(2)}`;
      sessionStorage.setItem(KEY, id);
    }
    return id;
  } catch {
    // Private mode or storage disabled. Without an id the event is useless,
    // so we simply do not record it — rather than inventing a new id per
    // event, which would inflate every session count.
    return "";
  }
}

/**
 * Campaign parameters, remembered for the visit.
 *
 * They only appear on the landing URL, but the signup that matters happens
 * three pages later — so the first sighting is stored for the session.
 */
function utm(): Record<string, string> {
  if (typeof window === "undefined") return {};
  const STORE = "upmarket.utm";
  try {
    const q = new URLSearchParams(window.location.search);
    const fresh: Record<string, string> = {};
    for (const key of ["source", "medium", "campaign", "term", "content"]) {
      const v = q.get(`utm_${key}`);
      if (v) fresh[key] = v;
    }
    if (Object.keys(fresh).length > 0) {
      sessionStorage.setItem(STORE, JSON.stringify(fresh));
      return fresh;
    }
    return JSON.parse(sessionStorage.getItem(STORE) || "{}");
  } catch {
    return {};
  }
}

/**
 * تابع «send»: ارسال.
 * ورودی: rows: Payload[].
 * خروجی: void.
 * اثر جانبی: فراخوانی fetch (نشانی پویا).
 */
function send(rows: Payload[]): void {
  if (rows.length === 0) return;
  const body = JSON.stringify({ events: rows });
  const url = publicApiUrl("/api/v1/events/");

  try {
    // sendBeacon survives the page being closed, which is exactly when the
    // last and most interesting events fire. fetch would be cancelled.
    if (typeof navigator !== "undefined" && navigator.sendBeacon) {
      navigator.sendBeacon(url, new Blob([body], { type: "application/json" }));
      return;
    }
    void fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body,
      keepalive: true,
    }).catch(() => {});
  } catch {
    /* never surface */
  }
}

/** The current visit's id, for handing to the panel on a cross-origin link. */
export function currentSessionId(): string {
  return sessionId();
}

/**
 * تابع «flush»: تخلیه.
 * خروجی: void.
 */
export function flush(): void {
  if (timer) {
    clearTimeout(timer);
    timer = null;
  }
  const rows = buffer;
  buffer = [];
  send(rows);
}

/**
 * تابع «track»: ردیابی.
 * ورودی: name: EventName، props?: Record<string, string>، locale = "".
 * خروجی: void.
 * اثر جانبی: زمان‌بندی (setTimeout).
 */
export function track(
  name: EventName,
  props: Record<string, string> = {},
  locale = "",
): void {
  if (typeof window === "undefined") return;
  const session = sessionId();
  if (!session) return;

  buffer.push({
    name,
    session,
    path: window.location.pathname,
    locale,
    referrer: document.referrer || "",
    utm: utm(),
    props,
  });

  if (buffer.length >= MAX_BUFFER) {
    flush();
    return;
  }
  if (!timer) timer = setTimeout(flush, FLUSH_MS);
}

/** Attach the flush-on-leave handlers once. */
export function installFlushHandlers(): () => void {
  if (typeof document === "undefined") return () => {};
  /**
   * رویدادگردان «onHide»: رویدادِ hide.
   * خروجی: بدون مقدار.
   */
  const onHide = () => {
    if (document.visibilityState === "hidden") flush();
  };
  document.addEventListener("visibilitychange", onHide);
  window.addEventListener("pagehide", flush);
  return () => {
    document.removeEventListener("visibilitychange", onHide);
    window.removeEventListener("pagehide", flush);
  };
}
