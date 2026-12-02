/**
 * قابِ «فضای کارِ دستی» (فتوشاپ‌مانند/پریمیرمانند): نوارِ عنوان و دکمهٔ تمام‌صفحه (Esc می‌بندد).
 * نمادهای اصلی: default Workspace().
 * وابسته به: components/Icon.tsx، ./editors.css.
 * استفاده می‌شود در: features/content/photo/manual/PhotoWorkspace.tsx،
 * features/content/photo/pro/ProWorkspace.tsx، features/content/video/manual/VideoWorkspace.tsx.
 */

import { ReactNode, useEffect, useState } from "react";

import Icon from "./Icon";
import "./editors.css";

/**
 * قابِ فضای کارِ دستی (فتوشاپ‌مانند / پریمیرمانند): یک نوارِ عنوان و دکمهٔ «تمام‌صفحه».
 * تمام‌صفحه با Esc بسته می‌شود. محتوا خودش چیدمانِ چپ‌به‌راست (dir=ltr) دارد؛ متن‌ها داخلِ پنل‌ها راست‌به‌چپ‌اند.
 */
export default function Workspace({
  title,
  actions,
  children,
  testId,
  autoFull,
}: {
  title: string;
  actions?: ReactNode;
  children: ReactNode;
  testId?: string;
  /** شمارنده؛ با هر بار بالا رفتن، روی گوشی (عرضِ ≤ ۷۰۰) تمام‌صفحه باز می‌شود. دکمهٔ «خروج از تمام‌صفحه» همیشه در نوارِ عنوان است. */
  autoFull?: number;
}) {
  const [full, setFull] = useState(false);

  useEffect(() => {
    if (!autoFull) return;
    try {
      if (window.matchMedia("(max-width: 700px)").matches) setFull(true);
    } catch {
      /* matchMedia نیست؛ همان حالتِ معمولی */
    }
  }, [autoFull]);

  useEffect(() => {
    if (!full) return;
    /**
     * رویدادگردان «onKey»: رویدادِ کلید.
     * ورودی: e: KeyboardEvent.
     * خروجی: بدون مقدار.
     * اثر جانبی: تغییر state: setFull.
     */
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setFull(false);
    };
    window.addEventListener("keydown", onKey);
    const prev = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      window.removeEventListener("keydown", onKey);
      document.body.style.overflow = prev;
    };
  }, [full]);

  return (
    <div className={`ws-root ${full ? "is-full" : ""}`} data-testid={testId} data-full={full ? "1" : "0"}>
      <div className="ws-titlebar" dir="rtl">
        <span className="ws-title">{title}</span>
        <span className="ws-spacer" />
        {actions}
        <button
          type="button"
          className="ws-btn"
          onClick={() => setFull((v) => !v)}
          title={full ? "بستنِ تمام‌صفحه (Esc)" : "تمام‌صفحه"}
          aria-pressed={full}
          data-testid="ws-fullscreen"
        >
          <Icon name={full ? "x" : "copy"} size={15} />
          <span>{full ? "خروج از تمام‌صفحه" : "تمام‌صفحه"}</span>
        </button>
      </div>
      <div className="ws-body">{children}</div>
    </div>
  );
}
