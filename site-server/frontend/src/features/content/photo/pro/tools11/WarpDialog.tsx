/** پنجرهٔ «تابِ مش» و «تابِ عروسکی»: نقطه‌ها/سنجاق‌ها را بکشید و نتیجه را زنده ببینید (موس و لمس، بزرگ‌نمایی) */
import { useEffect, useMemo, useRef, useState } from "react";

import { fa } from "../../../../../components/ui";
import type { Box, Rgba } from "./img";
import { P, Pin, controlGrid, meshWarpGrid, puppetGrid, renderWarp } from "./warp";

type Props = { mode: "mesh" | "puppet"; source: Rgba; box: Box; keep: boolean; onApply: (img: Rgba) => void; onClose: () => void };

const VIEW = 640;

export function shrink(img: Rgba, max: number): { img: Rgba; k: number } {
  const k = Math.min(1, max / Math.max(img.w, img.h));
  if (k === 1) return { img, k };
  const w = Math.max(1, Math.round(img.w * k));
  const h = Math.max(1, Math.round(img.h * k));
  const src = document.createElement("canvas");
  src.width = img.w;
  src.height = img.h;
  src.getContext("2d")!.putImageData(new ImageData(new Uint8ClampedArray(img.data), img.w, img.h), 0, 0);
  const out = document.createElement("canvas");
  out.width = w;
  out.height = h;
  const x = out.getContext("2d", { willReadFrequently: true })!;
  x.drawImage(src, 0, 0, w, h);
  return { img: { data: x.getImageData(0, 0, w, h).data, w, h }, k };
}

/** سنجاق‌های ثابتِ دورِ کادر تا حاشیه از جا کنده نشود */
const frame = (b: Box): Pin[] => {
  const mx = (b.x0 + b.x1) / 2;
  const my = (b.y0 + b.y1) / 2;
  return ([[b.x0, b.y0], [mx, b.y0], [b.x1, b.y0], [b.x1, my], [b.x1, b.y1], [mx, b.y1], [b.x0, b.y1], [b.x0, my]] as P[]).map((p) => ({ from: p, to: p }));
};

export default function WarpDialog({ mode, source, box, keep, onApply, onClose }: Props) {
  const small = useMemo(() => shrink(source, VIEW), [source]);
  const b = useMemo<Box>(() => ({ x0: box.x0 * small.k, y0: box.y0 * small.k, x1: box.x1 * small.k, y1: box.y1 * small.k }), [box, small.k]);
  const [n, setN] = useState(4);
  const [ctl, setCtl] = useState<P[]>(() => controlGrid(b, 4, 4));
  const [pins, setPins] = useState<Pin[]>([]);
  const [sel, setSel] = useState<number | null>(null);
  const [hist, setHist] = useState<{ ctl: P[]; pins: Pin[] }[]>([]);
  // اول کلِ عکس در پنجره جا می‌شود (گوشی و صفحهٔ کوتاه)
  const [zoom, setZoom] = useState(() => Math.min(1, (window.innerHeight * 0.56) / small.img.h, (Math.min(980, window.innerWidth) - 40) / small.img.w));
  const [busy, setBusy] = useState(false);
  const cv = useRef<HTMLCanvasElement>(null);
  const svg = useRef<SVGSVGElement>(null);
  const drag = useRef<number | null>(null);
  const down = useRef<{ x: number; y: number } | null>(null);
  const root = useRef<HTMLDivElement>(null);

  const locked = (i: number) => keep && (i % n === 0 || i % n === n - 1 || i < n || i >= n * (n - 1));
  const dirty = mode === "mesh" ? ctl.some((p, i) => { const o = controlGrid(b, n, n)[i]; return !o || Math.hypot(p[0] - o[0], p[1] - o[1]) > 0.5; }) : pins.some((p) => Math.hypot(p.to[0] - p.from[0], p.to[1] - p.from[1]) > 0.5);

  const gridFor = (k: number, bx: Box, step: number) =>
    mode === "mesh"
      ? meshWarpGrid(bx, n, n, ctl.map(([x, y]) => [x * k, y * k] as P), step)
      : puppetGrid(bx, [...(keep ? frame(bx) : []), ...pins.map((p) => ({ from: [p.from[0] * k, p.from[1] * k] as P, to: [p.to[0] * k, p.to[1] * k] as P }))], step, keep);

  useEffect(() => {
    const raf = requestAnimationFrame(() => {
      const c = cv.current;
      if (!c) return;
      const out = dirty ? renderWarp(small.img, gridFor(1, b, 12), keep) : small.img;
      c.getContext("2d")!.putImageData(new ImageData(new Uint8ClampedArray(out.data), out.w, out.h), 0, 0);
    });
    return () => cancelAnimationFrame(raf);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ctl, pins, small, mode, keep, n]);

  const remember = () => setHist((h) => [...h, { ctl, pins }].slice(-40));
  const undo = () => {
    const last = hist[hist.length - 1];
    if (!last) return;
    setHist(hist.slice(0, -1));
    setCtl(last.ctl);
    setPins(last.pins);
    setSel(null);
    if (Math.round(Math.sqrt(last.ctl.length)) !== n) setN(Math.round(Math.sqrt(last.ctl.length)));
  };
  const removePin = () => {
    if (sel === null) return;
    remember();
    setPins(pins.filter((_, i) => i !== sel));
    setSel(null);
  };
  const keys = useRef({ undo, removePin });
  keys.current = { undo, removePin };

  useEffect(() => {
    root.current?.focus();
    const onKey = (e: KeyboardEvent) => {
      e.stopPropagation(); // کلیدهای ادیتور زیرِ پنجره کار نکنند
      if (e.key === "Escape") onClose();
      else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "z") {
        e.preventDefault();
        keys.current.undo();
      } else if (e.key === "Delete" || e.key === "Backspace") keys.current.removePin();
    };
    window.addEventListener("keydown", onKey, true);
    return () => window.removeEventListener("keydown", onKey, true);
  }, [onClose]);

  const at = (e: React.PointerEvent): P => {
    const r = svg.current!.getBoundingClientRect();
    return [((e.clientX - r.left) / r.width) * small.img.w, ((e.clientY - r.top) / r.height) * small.img.h];
  };
  const grab = (e: React.PointerEvent, i: number) => {
    e.stopPropagation();
    remember();
    drag.current = i;
    setSel(i);
    svg.current!.setPointerCapture(e.pointerId);
  };
  const move = (e: React.PointerEvent) => {
    const i = drag.current;
    if (i === null) return;
    const p = at(e);
    if (mode === "mesh") setCtl((c) => c.map((q, k) => (k === i ? p : q)));
    else setPins((c) => c.map((q, k) => (k === i ? { from: q.from, to: p } : q)));
  };
  const apply = () => {
    setBusy(true);
    window.setTimeout(() => {
      onApply(renderWarp(source, gridFor(1 / small.k, box, 10), keep));
    }, 30);
  };

  const w = small.img.w * zoom;
  const h = small.img.h * zoom;
  const r = 7 / zoom;
  return (
    <div className="fx-overlay" data-testid={`warp-${mode}`}>
      <div className="fx-dialog" role="dialog" aria-modal="true" aria-label={mode === "mesh" ? "تابِ مش" : "تابِ عروسکی"} dir="rtl" tabIndex={-1} ref={root}>
        <div className="fx-head"><b>{mode === "mesh" ? "تابِ مش" : "تابِ عروسکی"}</b><button type="button" className="fx-x" onClick={onClose} aria-label="بستن">✕</button></div>
        <div style={{ padding: 12, display: "grid", gap: 8, minHeight: 0 }}>
          <p className="fx-note" style={{ margin: 0 }}>{mode === "mesh" ? "نقطه‌ها را بکشید تا عکس نرم خم شود." : "روی جاهایی که باید ثابت بمانند یک بار بزنید تا سنجاق شوند؛ بعد سنجاقِ بخشی را که باید تکان بخورد بکشید."}</p>
          <div style={{ overflow: "auto", maxHeight: "60vh", direction: "ltr", background: "repeating-conic-gradient(#1c2233 0% 25%, #151a28 0% 50%) 0 0 / 18px 18px", borderRadius: 10 }}>
            <div style={{ position: "relative", width: w, height: h, margin: "0 auto" }}>
              <canvas ref={cv} width={small.img.w} height={small.img.h} style={{ width: w, height: h, maxWidth: "none", display: "block" }} />
              <svg ref={svg} viewBox={`0 0 ${small.img.w} ${small.img.h}`} style={{ position: "absolute", inset: 0, width: w, height: h, overflow: "visible", touchAction: mode === "mesh" ? "none" : "pan-x pan-y" }}
                onPointerDown={(e) => { down.current = { x: e.clientX, y: e.clientY }; }}
                onPointerMove={move}
                onPointerUp={(e) => {
                  const d = down.current;
                  down.current = null;
                  if (drag.current !== null) { drag.current = null; return; }
                  if (mode !== "puppet" || !d || Math.hypot(e.clientX - d.x, e.clientY - d.y) > 6 || pins.length >= 40) return;
                  const p = at(e);
                  remember();
                  setPins([...pins, { from: p, to: p }]);
                  setSel(pins.length);
                }}>
                {mode === "mesh" && ctl.map((p, i) => (
                  <g key={i}>
                    {i % n < n - 1 && <line x1={p[0]} y1={p[1]} x2={ctl[i + 1]?.[0]} y2={ctl[i + 1]?.[1]} stroke="#22d3ee" strokeWidth={1 / zoom} opacity={0.6} />}
                    {i + n < ctl.length && <line x1={p[0]} y1={p[1]} x2={ctl[i + n][0]} y2={ctl[i + n][1]} stroke="#22d3ee" strokeWidth={1 / zoom} opacity={0.6} />}
                  </g>
                ))}
                {mode === "mesh" && ctl.map((p, i) => (locked(i) ? null : <circle key={`p${i}`} data-warp-point={i} cx={p[0]} cy={p[1]} r={r} fill="#fff" stroke="#0b1220" strokeWidth={2 / zoom} style={{ cursor: "grab", touchAction: "none" }} onPointerDown={(e) => grab(e, i)} />))}
                {mode === "puppet" && pins.map((p, i) => <circle key={i} data-pin={i} cx={p.to[0]} cy={p.to[1]} r={r} fill={sel === i ? "#22d3ee" : "#facc15"} stroke="#0b1220" strokeWidth={2 / zoom} style={{ cursor: "grab", touchAction: "none" }} onPointerDown={(e) => grab(e, i)} />)}
              </svg>
            </div>
          </div>
        </div>
        <div className="fx-foot">
          <button type="button" className="ws-btn primary" onClick={apply} disabled={!dirty || busy} data-testid="warp-apply">{busy ? "در حالِ اعمال…" : "اعمال"}</button>
          <button type="button" className="ws-btn" onClick={undo} disabled={!hist.length}>↶ برگشت</button>
          <button type="button" className="ws-btn" onClick={() => { remember(); setCtl(controlGrid(b, n, n)); setPins([]); setSel(null); }}>از نو</button>
          {mode === "mesh" && (
            <label style={{ display: "flex", gap: 6, alignItems: "center" }}>نقطه‌ها
              <select value={n} onChange={(e) => { const v = Number(e.target.value); setN(v); setCtl(controlGrid(b, v, v)); setHist([]); }}>
                {[3, 4, 5, 6].map((v) => <option key={v} value={v}>{fa(v)}×{fa(v)}</option>)}
              </select>
            </label>
          )}
          {mode === "puppet" && <button type="button" className="ws-btn" onClick={removePin} disabled={sel === null || !pins[sel]} data-testid="pin-remove">برداشتنِ سنجاق</button>}
          <button type="button" className="ws-btn" onClick={() => setZoom((z) => Math.max(0.5, z / 1.25))} aria-label="کوچک‌نمایی">−</button>
          <button type="button" className="ws-btn" onClick={() => setZoom((z) => Math.min(4, z * 1.25))} aria-label="بزرگ‌نمایی">+</button>
          <button type="button" className="ws-btn" onClick={onClose}>انصراف</button>
        </div>
      </div>
    </div>
  );
}
