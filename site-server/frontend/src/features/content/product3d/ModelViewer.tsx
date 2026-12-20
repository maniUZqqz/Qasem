/**
 * نمایشگرِ سه‌بعدیِ مدل (model-viewer؛ Apache-2.0) با بارِ تنبل: کتابخانه فقط وقتی نمایشگر دیده شد از همین سرور (/api/v1/p3d/model-viewer.min.js) بار می‌شود.
 * بدونِ وابستگیِ تازهٔ npm: <model-viewer> یک عنصرِ وب است و با createElement ساخته می‌شود.
 * ورودی: src (GLB)، iosSrc (USDZ برای AR روی آیفون)، poster، alt، height.
 * نمادهای اصلی: default ModelViewer().
 * استفاده می‌شود در: features/content/product3d/Product3DPage.tsx.
 */

import { createElement, useEffect, useRef, useState } from "react";

let loader: Promise<void> | null = null;

/** کتابخانهٔ model-viewer را یک بار بار می‌کند (اسکریپتِ module). خروجی: Promise که پس از ثبتِ عنصر حل می‌شود. */
function loadViewerLibrary(): Promise<void> {
  if (customElements.get("model-viewer")) return Promise.resolve();
  if (!loader) {
    loader = new Promise<void>((resolve, reject) => {
      const s = document.createElement("script");
      s.type = "module";
      s.src = "/api/v1/p3d/model-viewer.min.js";
      s.onload = () => resolve();
      s.onerror = () => {
        loader = null;
        reject(new Error("model-viewer"));
      };
      document.head.appendChild(s);
    });
  }
  return loader;
}

/**
 * کامپوننت React «ModelViewer»: نمایشگرِ چرخان و قابلِ‌بزرگ‌نمایی با دکمهٔ AR (گوشی).
 * ورودی‌ها (props): src، iosSrc?، poster?، alt?، height?.
 */
export default function ModelViewer({ src, iosSrc, poster, alt, height = 420 }: { src: string; iosSrc?: string | null; poster?: string | null; alt?: string; height?: number }) {
  const box = useRef<HTMLDivElement | null>(null);
  const [visible, setVisible] = useState(false);
  const [ready, setReady] = useState(false);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    const el = box.current;
    if (!el || visible) return;
    if (typeof IntersectionObserver === "undefined") {
      setVisible(true);
      return;
    }
    const io = new IntersectionObserver((entries) => {
      if (entries.some((e) => e.isIntersecting)) {
        setVisible(true);
        io.disconnect();
      }
    }, { rootMargin: "200px" });
    io.observe(el);
    return () => io.disconnect();
  }, [visible]);

  useEffect(() => {
    if (!visible) return;
    let alive = true;
    loadViewerLibrary().then(() => alive && setReady(true)).catch(() => alive && setFailed(true));
    return () => {
      alive = false;
    };
  }, [visible]);

  return (
    <div ref={box} data-testid="model-viewer-box" style={{ width: "100%", height, borderRadius: 16, overflow: "hidden", background: "var(--surface-2)", position: "relative" }}>
      {ready &&
        createElement("model-viewer", {
          src,
          "ios-src": iosSrc || undefined,
          poster: poster || undefined,
          alt: alt || "مدل سه‌بعدی",
          "camera-controls": "",
          "auto-rotate": "",
          ar: "",
          "ar-modes": "webxr scene-viewer quick-look",
          "shadow-intensity": "1",
          style: { width: "100%", height: "100%" },
        })}
      {!ready && !failed && poster && <img src={poster} alt={alt || ""} style={{ width: "100%", height: "100%", objectFit: "contain" }} />}
      {failed && <div style={{ padding: 16, color: "var(--text-3)", fontSize: 13 }}>نمایشگرِ سه‌بعدی بار نشد؛ از تصاویر و ویدیوی چرخان استفاده کنید.</div>}
    </div>
  );
}
