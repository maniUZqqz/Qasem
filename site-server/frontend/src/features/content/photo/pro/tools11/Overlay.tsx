/** رویهٔ ابزارهای دورِ ۱۱ روی بوم: خط‌کش، راهنماها، مسیرِ کمند، پیش‌نمایشِ وصله و نقطه‌های نمونه‌گیر */
import { useEffect, useRef } from "react";

import { fa } from "../../../../../components/ui";
import type { Geo } from "../geo";
import { RULER, type Tools11 } from "./controller";
import { rulerStep, type Guides } from "./layerTools";

type Props = { ctl: Tools11; geo: Geo; box: { w: number; h: number }; guides?: Guides; rulers: boolean; tool: string; realW: number; realH: number; rot: number };

export default function Overlay11({ ctl, geo, box, guides, rulers, tool, realW, realH, rot }: Props) {
  const floatRef = useRef<HTMLCanvasElement>(null);
  const showRulers = rulers && rot === 0;
  const sel = ctl.env.selection;
  useEffect(() => {
    if (floatRef.current) ctl.drawFloat(floatRef.current);
  });
  const sc = (x: number, y: number) => geo.toScreen(x, y);
  const px = (p: [number, number]) => sc(p[0] / Math.max(1, sel.w), p[1] / Math.max(1, sel.h));
  const line = (pts: [number, number][]) => pts.map((p, i) => `${i ? "L" : "M"}${px(p).map((v) => v.toFixed(1)).join(" ")}`).join(" ");
  const O = sc(0, 0);
  const X = sc(1, 0);
  const Y = sc(0, 1);
  const g = ctl.g;
  const draft = tool === "maglasso" ? (ctl.mag?.active ? ctl.mag.points : null) : tool === "polylasso" && ctl.poly.length ? [...ctl.poly, ...(ctl.polyCur ? [ctl.polyCur] : [])] : g?.k === "lassofree" ? g.pts : g?.k === "freepen" ? g.pts : null;
  const anchors = tool === "maglasso" ? ctl.mag?.anchors ?? [] : tool === "polylasso" ? ctl.poly : [];

  const ticks = (axis: "x" | "y") => {
    const real = axis === "x" ? realW : realH;
    const a = axis === "x" ? O[0] : O[1];
    const b = axis === "x" ? X[0] : Y[1];
    const per = (b - a) / Math.max(1, real);
    const step = rulerStep(Math.abs(per));
    const end = axis === "x" ? box.w : box.h;
    const out: JSX.Element[] = [];
    for (let v = Math.floor(-a / per / step) * step; a + v * per <= end; v += step / 5) {
      const s = a + v * per;
      if (s < RULER) continue;
      const major = Math.abs(v / step - Math.round(v / step)) < 1e-6;
      const len = major ? 10 : 5;
      out.push(<line key={`l${v.toFixed(2)}`} x1={axis === "x" ? s : RULER - len} y1={axis === "x" ? RULER - len : s} x2={axis === "x" ? s : RULER} y2={axis === "x" ? RULER : s} stroke="#94a3b8" strokeWidth={1} />);
      if (major) out.push(<text key={`t${v.toFixed(2)}`} x={axis === "x" ? s + 2 : 9} y={axis === "x" ? 9 : s - 2} fill="#cbd5e1" fontSize={9} transform={axis === "y" ? `rotate(-90 9 ${s - 2})` : undefined}>{fa(Math.round(v))}</text>);
    }
    return out;
  };

  return (
    <>
      {g?.k === "float" && (
        <canvas ref={floatRef} width={sel.w} height={sel.h} data-testid="float-preview"
          style={{ position: "absolute", left: 0, top: 0, width: sel.w, height: sel.h, maxWidth: "none", pointerEvents: "none", transformOrigin: "0 0", transform: `matrix(${(X[0] - O[0]) / sel.w}, ${(X[1] - O[1]) / sel.w}, ${(Y[0] - O[0]) / sel.h}, ${(Y[1] - O[1]) / sel.h}, ${O[0]}, ${O[1]})` }} />
      )}
      <svg width={box.w} height={box.h} style={{ position: "absolute", left: 0, top: 0, pointerEvents: "none", direction: "ltr" }} aria-hidden="true">
        {guides && (["x", "y"] as const).flatMap((axis) => (guides[axis] ?? []).map((v, i) => {
          const a = axis === "x" ? sc(v, 0) : sc(0, v);
          const b = axis === "x" ? sc(v, 1) : sc(1, v);
          return <line key={`${axis}${i}`} data-guide={axis} x1={a[0]} y1={a[1]} x2={b[0]} y2={b[1]} stroke="#e879f9" strokeWidth={1} />;
        }))}
        {draft && draft.length > 1 && (
          <g data-testid="lasso-draft">
            <path d={line(draft)} fill="none" stroke="#0b1220" strokeWidth={3} strokeLinejoin="round" opacity={0.6} />
            <path d={line(draft)} fill="none" stroke="#22d3ee" strokeWidth={1.5} strokeLinejoin="round" />
          </g>
        )}
        {anchors.map((p, i) => {
          const c = px(p);
          return <rect key={i} x={c[0] - (i ? 3 : 5)} y={c[1] - (i ? 3 : 5)} width={i ? 6 : 10} height={i ? 6 : 10} fill={i ? "#fff" : "#22d3ee"} stroke="#0b1220" />;
        })}
        {tool === "sampler" && ctl.samples.map((s, i) => {
          const c = sc(s.x, s.y);
          return <g key={i}><circle cx={c[0]} cy={c[1]} r={7} fill="none" stroke="#fff" strokeWidth={2} /><circle cx={c[0]} cy={c[1]} r={8.5} fill="none" stroke="#0b1220" /><text x={c[0] + 10} y={c[1] - 6} fill="#fff" stroke="#0b1220" strokeWidth={3} paintOrder="stroke" fontSize={12}>{fa(i + 1)}</text></g>;
        })}
        {showRulers && (
          <g data-testid="rulers">
            <rect x={0} y={0} width={box.w} height={RULER} fill="rgba(15,20,32,.94)" />
            <rect x={0} y={0} width={RULER} height={box.h} fill="rgba(15,20,32,.94)" />
            {ticks("x")}
            {ticks("y")}
            <rect x={0} y={0} width={RULER} height={RULER} fill="#0f1420" />
          </g>
        )}
      </svg>
    </>
  );
}
