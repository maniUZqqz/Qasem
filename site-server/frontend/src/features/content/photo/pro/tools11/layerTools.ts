/**
 * منطقِ ناب‌ِ ابزارهای لایه و نما (دورِ ۱۱): ترکیب‌های لایه، تبدیلِ دوباره، تراز و پخشِ چند لایه، شفافیتِ پرکننده،
 * خط‌کش و راهنما، و نمونه‌گیرِ رنگ. هیچ‌چیزِ DOM/React اینجا نیست.
 */
import type { Layer, ProState } from "../types";
import { Rgba, rgba } from "./img";

export type Guides = { x: number[]; y: number[] };
export type LayerComp = { id: string; name: string; layers: Record<string, Record<string, unknown>> };

// ───────────────────────── ترکیب‌های لایه
/** ویژگی‌هایی که یک ترکیب نگه می‌دارد: دیده‌شدن، پیدایی، ترکیب و جا/اندازه (نه محتوا) */
export const COMP_KEYS = ["visible", "opacity", "blend", "cx", "cy", "w", "h", "size", "width", "rot", "flip_h", "flip_v"] as const;
export const MAX_COMPS = 20;

export function captureComp(s: ProState, id: string, name: string): LayerComp {
  const layers: LayerComp["layers"] = {};
  for (const l of s.layers) {
    if (l.type === "base") continue;
    const rec = l as unknown as Record<string, unknown>;
    layers[l.id] = Object.fromEntries(COMP_KEYS.filter((k) => rec[k] !== undefined).map((k) => [k, rec[k]]));
  }
  return { id, name: name.slice(0, 40), layers };
}

/** لایه‌هایی که بعد از ساختِ ترکیب اضافه شده‌اند پنهان می‌شوند؛ لایه‌های پاک‌شده نادیده */
export function applyComp(s: ProState, comp: LayerComp): ProState {
  return {
    ...s,
    layers: s.layers.map((l) => {
      if (l.type === "base") return l;
      const v = comp.layers[l.id];
      return (v ? { ...l, ...v } : { ...l, visible: false }) as Layer;
    }),
  };
}

// ───────────────────────── تبدیلِ دوباره
export type Xform = { dx: number; dy: number; sw: number; sh: number; ss: number; drot: number; flipH: boolean; flipV: boolean };

type Geom = { cx?: number; cy?: number; w?: number; h?: number; size?: number; width?: number; rot?: number; flip_h?: boolean; flip_v?: boolean };

const ratio = (a?: number, b?: number) => (a && b ? b / a : 1);

export function xformBetween(a: Layer, b: Layer): Xform | null {
  const p = a as unknown as Geom;
  const q = b as unknown as Geom;
  if (p.cx === undefined || q.cx === undefined) return null;
  const t: Xform = {
    dx: q.cx - p.cx, dy: q.cy! - p.cy!, sw: ratio(p.w, q.w), sh: ratio(p.h, q.h), ss: ratio(p.size, q.size),
    drot: (q.rot ?? 0) - (p.rot ?? 0), flipH: !!p.flip_h !== !!q.flip_h, flipV: !!p.flip_v !== !!q.flip_v,
  };
  const none = Math.abs(t.dx) < 1e-7 && Math.abs(t.dy) < 1e-7 && Math.abs(t.sw - 1) < 1e-7 && Math.abs(t.sh - 1) < 1e-7 && Math.abs(t.ss - 1) < 1e-7 && Math.abs(t.drot) < 1e-7 && !t.flipH && !t.flipV;
  return none ? null : t;
}

/** اگر میانِ دو حالت فقط جا/اندازه/چرخشِ لایه(ها) عوض شده باشد، همان تبدیل (از لایهٔ ترجیحی یا اولین تغییریافته) */
export function xformFromStates(before: ProState, after: ProState, prefer: string | null): Xform | null {
  const was = new Map(before.layers.map((l) => [l.id, l]));
  if (before.layers.length !== after.layers.length) return null;
  let first: Xform | null = null;
  for (const l of after.layers) {
    const o = was.get(l.id);
    if (!o) return null;
    if (o === l) continue;
    const t = xformBetween(o, l);
    if (!t) continue;
    if (l.id === prefer) return t;
    first ??= t;
  }
  return first;
}

export function applyXformTo(l: Layer, t: Xform): Layer {
  const g = { ...(l as unknown as Geom & Record<string, unknown>) };
  if (g.cx === undefined) return l;
  g.cx = +(g.cx + t.dx).toFixed(5);
  g.cy = +(g.cy! + t.dy).toFixed(5);
  if (g.w !== undefined) g.w = +Math.max(0.005, Math.min(4, g.w * t.sw)).toFixed(5);
  if (g.h !== undefined) g.h = +Math.max(0.005, Math.min(4, g.h * t.sh)).toFixed(5);
  if (g.size !== undefined) g.size = +Math.max(0.005, Math.min(1, g.size * t.ss)).toFixed(5);
  if (t.drot) g.rot = +((((g.rot ?? 0) + t.drot + 180) % 360 + 360) % 360 - 180).toFixed(3);
  if (t.flipH && g.flip_h !== undefined) g.flip_h = !g.flip_h;
  if (t.flipV && g.flip_v !== undefined) g.flip_v = !g.flip_v;
  return g as unknown as Layer;
}

// ───────────────────────── تراز و پخشِ چند لایه (کادرها کسری از بوم)
export type LBox = { id: string; x0: number; y0: number; x1: number; y1: number };
export type AlignKind = "left" | "hcenter" | "right" | "top" | "vcenter" | "bottom" | "distH" | "distV";

/** جابه‌جاییِ لازمِ هر لایه. `ref` = بوم یا کادرِ خودِ لایه‌ها. پخش: فاصلهٔ خالیِ برابر، دو سرِ بیرونی ثابت */
export function alignBoxes(boxes: LBox[], kind: AlignKind, ref: "layers" | "canvas"): Record<string, [number, number]> {
  const out: Record<string, [number, number]> = {};
  if (!boxes.length) return out;
  const R = ref === "canvas" ? { x0: 0, y0: 0, x1: 1, y1: 1 } : {
    x0: Math.min(...boxes.map((b) => b.x0)), y0: Math.min(...boxes.map((b) => b.y0)), x1: Math.max(...boxes.map((b) => b.x1)), y1: Math.max(...boxes.map((b) => b.y1)),
  };
  if (kind === "distH" || kind === "distV") {
    const h = kind === "distH";
    const lo = (b: LBox) => (h ? b.x0 : b.y0);
    const hi = (b: LBox) => (h ? b.x1 : b.y1);
    const s = [...boxes].sort((a, b) => lo(a) + hi(a) - (lo(b) + hi(b)));
    const start = ref === "canvas" ? 0 : lo(s[0]);
    const end = ref === "canvas" ? 1 : hi(s[s.length - 1]);
    const used = s.reduce((a, b) => a + hi(b) - lo(b), 0);
    // روی بوم فاصلهٔ کناره‌ها هم برابر است
    const gap = ref === "canvas" ? (end - start - used) / (s.length + 1) : s.length > 1 ? (end - start - used) / (s.length - 1) : 0;
    let at = start + (ref === "canvas" ? gap : 0);
    for (const b of s) {
      out[b.id] = h ? [at - b.x0, 0] : [0, at - b.y0];
      at += hi(b) - lo(b) + gap;
    }
    return out;
  }
  for (const b of boxes) {
    let dx = 0;
    let dy = 0;
    if (kind === "left") dx = R.x0 - b.x0;
    else if (kind === "right") dx = R.x1 - b.x1;
    else if (kind === "hcenter") dx = (R.x0 + R.x1 - b.x0 - b.x1) / 2;
    else if (kind === "top") dy = R.y0 - b.y0;
    else if (kind === "bottom") dy = R.y1 - b.y1;
    else dy = (R.y0 + R.y1 - b.y0 - b.y1) / 2;
    out[b.id] = [dx, dy];
  }
  return out;
}

// ───────────────────────── شفافیتِ پرکننده (Fill)
/**
 * `full` = لایه با سبک‌هایش (سایه، درخشش، دورخط)، `content` = همان لایه بی‌سبک؛ هر دو روی زمینهٔ شفاف.
 * فقط سهمِ «محتوا» کم‌رنگ می‌شود: نتیجهٔ پیش‌ضرب‌شده = full − content × (1 − fill).
 */
export function fillOpacity(full: Rgba, content: Rgba, fill: number): Rgba {
  const out = rgba(full.w, full.h);
  const k = 1 - Math.max(0, Math.min(1, fill));
  for (let i = 0; i < full.data.length; i += 4) {
    const fa = full.data[i + 3] / 255;
    const ca = content.data[i + 3] / 255;
    const a = Math.max(0, fa - ca * k);
    if (a <= 0.001) continue;
    for (let c = 0; c < 3; c++) out.data[i + c] = (full.data[i + c] * fa - content.data[i + c] * ca * k) / a;
    out.data[i + 3] = a * 255;
  }
  return out;
}

// ───────────────────────── خط‌کش و راهنما
/** گامِ خواناى خط‌کش (۱، ۲، ۵ × ۱۰ⁿ پیکسل) تا دو برچسب دست‌کم minPx فاصله داشته باشند */
export function rulerStep(screenPerPx: number, minPx = 56): number {
  const need = minPx / Math.max(1e-6, screenPerPx);
  const p = Math.pow(10, Math.floor(Math.log10(Math.max(1, need))));
  for (const m of [1, 2, 5, 10]) if (m * p >= need) return Math.max(1, m * p);
  return 10 * p;
}

export function addGuide(g: Guides | undefined, axis: "x" | "y", at: number): Guides {
  const cur: Guides = { x: [...(g?.x ?? [])], y: [...(g?.y ?? [])] };
  const v = +Math.max(0, Math.min(1, at)).toFixed(5);
  if (cur[axis].length < 30 && !cur[axis].some((q) => Math.abs(q - v) < 1e-4)) cur[axis].push(v);
  return cur;
}

/** نزدیک‌ترین راهنما به مقدارِ v (در فاصلهٔ thr)؛ اندیس یا -1 */
export function nearGuide(list: number[], v: number, thr: number): number {
  let best = -1;
  let bd = thr;
  list.forEach((q, i) => {
    if (Math.abs(q - v) <= bd) {
      bd = Math.abs(q - v);
      best = i;
    }
  });
  return best;
}

// ───────────────────────── نمونه‌گیرِ رنگ
export type Sample = { r: number; g: number; b: number; a: number; hex: string; h: number; s: number; l: number };

export function sampleAt(img: Rgba, x: number, y: number, radius = 1): Sample {
  let r = 0;
  let g = 0;
  let b = 0;
  let a = 0;
  let n = 0;
  const cx = Math.max(0, Math.min(img.w - 1, Math.round(x)));
  const cy = Math.max(0, Math.min(img.h - 1, Math.round(y)));
  for (let yy = Math.max(0, cy - radius); yy <= Math.min(img.h - 1, cy + radius); yy++) {
    for (let xx = Math.max(0, cx - radius); xx <= Math.min(img.w - 1, cx + radius); xx++) {
      const i = (yy * img.w + xx) * 4;
      r += img.data[i];
      g += img.data[i + 1];
      b += img.data[i + 2];
      a += img.data[i + 3];
      n++;
    }
  }
  r = Math.round(r / n);
  g = Math.round(g / n);
  b = Math.round(b / n);
  const mx = Math.max(r, g, b) / 255;
  const mn = Math.min(r, g, b) / 255;
  const l = (mx + mn) / 2;
  const d = mx - mn;
  let h = 0;
  if (d) {
    const R = r / 255;
    const G = g / 255;
    const B = b / 255;
    h = mx === R ? ((G - B) / d) % 6 : mx === G ? (B - R) / d + 2 : (R - G) / d + 4;
    h = (h * 60 + 360) % 360;
  }
  const s = d ? d / (1 - Math.abs(2 * l - 1)) : 0;
  return { r, g, b, a: Math.round(a / n), hex: "#" + [r, g, b].map((v) => v.toString(16).padStart(2, "0")).join(""), h: Math.round(h), s: Math.round(s * 100), l: Math.round(l * 100) };
}
