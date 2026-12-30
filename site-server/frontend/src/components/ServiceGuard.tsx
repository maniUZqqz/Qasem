/**
 * نگهبانِ پنل: (۱) `PanelErrorBoundary` خطای کشیدنِ هر صفحه را به یک پیامِ فارسی با دکمهٔ تازه‌سازی تبدیل می‌کند؛
 * (۲) `Reconnect` وقتی سرور چند ثانیه جواب نمی‌دهد (مثلاً هنگامِ به‌روزرسانی) «در حالِ وصل شدن» نشان می‌دهد و خودش برمی‌گردد.
 * استفاده می‌شود در: App.tsx.
 */

import { Component, useEffect, useRef, useState, type ErrorInfo, type ReactNode } from "react";

import { api } from "../api/client";
import { Button, Spinner } from "./ui";

const PING = "/api/v1/version/";
const PING_MS = 3000;

/** کارتِ وسطِ صفحه برای خطا و قطعی. */
function Notice({ children, testId }: { children: ReactNode; testId: string }) {
  return (
    <div
      className="mx-auto my-12 max-w-md rounded-xl border p-5 text-center text-sm leading-7"
      style={{ borderColor: "var(--line)", background: "var(--surface)", color: "var(--text-2)" }}
      role="alert"
      data-testid={testId}
    >
      {children}
    </div>
  );
}

/** خطای پیش‌بینی‌نشده هنگامِ کشیدنِ صفحه به‌جای صفحهٔ سفید؛ با عوض شدنِ نشانی (`path`) پاک می‌شود. */
export class PanelErrorBoundary extends Component<{ children: ReactNode; path: string }, { error: Error | null }> {
  state: { error: Error | null } = { error: null };

  /** خطا را در حالت نگه می‌دارد تا به‌جای بچه‌ها پیام کشیده شود. */
  static getDerivedStateFromError(error: Error) {
    return { error };
  }

  /** متنِ کامل را برای پشتیبانی در کنسول می‌گذارد. */
  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error("[panel]", error, info.componentStack);
  }

  /** رفتن به صفحهٔ دیگر خطا را پاک می‌کند. */
  componentDidUpdate(prev: { path: string }) {
    if (prev.path !== this.props.path && this.state.error) this.setState({ error: null });
  }

  /** بچه‌ها، یا پیامِ خطا با دکمهٔ تازه‌سازی و متنِ تاشده برای کارمند. */
  render() {
    const { error } = this.state;
    if (!error) return this.props.children;
    return (
      <Notice testId="panel-error">
        <p>این صفحه درست باز نشد. تازه‌اش کنید؛ اگر باز هم همین شد، از دکمهٔ گزارشِ ایراد یا صفحهٔ «تماس» خبر دهید.</p>
        <div className="mt-3">
          <Button onClick={() => window.location.reload()}>تازه‌سازیِ صفحه</Button>
        </div>
        <details className="mt-3">
          <summary className="cursor-pointer text-xs">جزئیات برای پشتیبانی</summary>
          <pre className="mt-2 overflow-auto text-xs" dir="ltr" style={{ maxHeight: 160 }}>
            {String(error.message || error)}
          </pre>
        </details>
      </Notice>
    );
  }
}

/** آیا این خطا یعنی سرور در دسترس نیست (نه پاسخِ خطای خودِ برنامه)؟ */
export function isServerDown(error: unknown): boolean {
  const e = error as { code?: string; response?: { status?: number; data?: unknown } };
  if (e?.code === "ERR_CANCELED") return false;
  if (!e?.response) return Boolean(e?.code);
  const { status, data } = e.response;
  if (status === 502 || status === 504) return true;
  // ۵۰۳ با بدنهٔ JSON پیامِ خودِ برنامه است (مثلاً «صف در دسترس نیست»)
  return status === 503 && typeof data !== "object";
}

/** آیا سرور الان جواب می‌دهد؟ */
async function alive(): Promise<boolean> {
  try {
    const res = await fetch(PING, { cache: "no-store" });
    return res.ok || res.status === 429;
  } catch {
    return false;
  }
}

/**
 * تا سرور برنگشته «در حالِ وصل شدن» نشان می‌دهد و خودش دوباره امتحان می‌کند. اگر فقط خواندن شکست خورده بود،
 * بعد از وصل شدن بچه‌ها از نو سوار می‌شوند تا داده بیاید؛ اگر ذخیره‌ای شکست خورده بود، فرم دست نمی‌خورد.
 */
export function Reconnect({ children }: { children: ReactNode }) {
  const [down, setDown] = useState<"no" | "banner" | "full">("no");
  const [epoch, setEpoch] = useState(0);
  const wrote = useRef(false);

  useEffect(() => {
    let checking = false;
    const id = api.interceptors.response.use(undefined, async (error) => {
      const method = String((error as { config?: { method?: string } })?.config?.method ?? "get").toLowerCase();
      const url = String((error as { config?: { url?: string } })?.config?.url ?? "");
      if (isServerDown(error)) {
        if (method !== "get") wrote.current = true;
        // ورود هنوز معلوم نشده: صفحه را نگه می‌داریم تا کاربر بی‌دلیل به صفحهٔ ورود پرت نشود
        if (url.includes("/auth/me/")) setDown("full");
        else if (!checking) {
          checking = true;
          if (!(await alive())) setDown((d) => (d === "full" ? d : "banner"));
          checking = false;
        }
      }
      return Promise.reject(error);
    });
    return () => api.interceptors.response.eject(id);
  }, []);

  useEffect(() => {
    if (down === "no") return;
    let stopped = false;
    let timer = 0;
    const tick = async () => {
      const ok = await alive();
      if (stopped) return;
      if (!ok) {
        timer = window.setTimeout(tick, PING_MS);
        return;
      }
      if (down === "full" || !wrote.current) setEpoch((n) => n + 1);
      wrote.current = false;
      setDown("no");
    };
    timer = window.setTimeout(tick, PING_MS);
    return () => {
      stopped = true;
      window.clearTimeout(timer);
    };
  }, [down]);

  const message = (
    <span className="inline-flex items-center gap-2">
      <Spinner size={16} /> در حالِ وصل شدنِ دوباره… معمولاً کمتر از یک دقیقه طول می‌کشد.
    </span>
  );
  if (down === "full") return <Notice testId="reconnecting">{message}</Notice>;
  return (
    <>
      {down === "banner" && (
        <div
          className="fixed inset-x-4 bottom-4 z-50 mx-auto max-w-md rounded-xl border p-3 text-center text-sm"
          style={{ borderColor: "var(--line)", background: "var(--surface)", color: "var(--text-2)" }}
          role="status"
          data-testid="reconnecting-banner"
        >
          {message}
        </div>
      )}
      <div key={epoch} style={{ display: "contents" }}>
        {children}
      </div>
    </>
  );
}
