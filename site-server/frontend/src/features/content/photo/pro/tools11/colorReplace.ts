/**
 * قلمِ جایگزینیِ رنگ (دورِ ۱۱): فقط پیکسل‌هایی که رنگشان به رنگِ زیرِ مرکزِ قلم نزدیک است رنگِ پیش‌زمینه را می‌گیرند؛
 * روشنی و سایه‌روشنِ خودِ پیکسل می‌ماند، پس چینِ پارچه و برقِ بدنه از بین نمی‌رود.
 */
import { Rgba } from "./img";

export type ReplaceMode = "color" | "hue";

const lum = (r: number, g: number, b: number) => 0.3 * r + 0.59 * g + 0.11 * b;

/** رنگِ c با روشناییِ L (همان «SetLum» ِ حالتِ ترکیبِ رنگ) */
function setLum(r: number, g: number, b: number, L: number): [number, number, number] {
  const d = L - lum(r, g, b);
  r += d;
  g += d;
  b += d;
  const l = lum(r, g, b);
  const mn = Math.min(r, g, b);
  const mx = Math.max(r, g, b);
  if (mn < 0) {
    const k = l / (l - mn || 1);
    r = l + (r - l) * k;
    g = l + (g - l) * k;
    b = l + (b - l) * k;
  }
  if (mx > 255) {
    const k = (255 - l) / (mx - l || 1);
    r = l + (r - l) * k;
    g = l + (g - l) * k;
    b = l + (b - l) * k;
  }
  return [r, g, b];
}

export function recolor(px: [number, number, number], to: [number, number, number], mode: ReplaceMode): [number, number, number] {
  const L = lum(px[0], px[1], px[2]);
  if (mode === "color") return setLum(to[0], to[1], to[2], L);
  // فقط فام: اشباعِ پیکسل می‌ماند
  const sat = Math.max(...px) - Math.min(...px);
  const mn = Math.min(...to);
  const d = Math.max(...to) - mn;
  const k = d ? sat / d : 0;
  return setLum((to[0] - mn) * k, (to[1] - mn) * k, (to[2] - mn) * k, L);
}

/**
 * فاصلهٔ دو رنگ (۰..۱۰۰ تقریبی): «رنگ‌مایهٔ نسبی» مهم‌تر از روشنی است؛ پس سایه‌روشنِ همان جنس گرفته می‌شود ولی شیءِ تیرهٔ
 * هم‌جوار (سیاه و خاکستری) نه.
 */
export function colorDistance(a: [number, number, number], b: [number, number, number]): number {
  const sa = a[0] + a[1] + a[2] + 24;
  const sb = b[0] + b[1] + b[2] + 24;
  const c = Math.hypot((a[0] + 8) / sa - (b[0] + 8) / sb, (a[1] + 8) / sa - (b[1] + 8) / sb, (a[2] + 8) / sa - (b[2] + 8) / sb);
  return c * 150 + Math.abs(lum(...a) - lum(...b)) * 0.22;
}

/**
 * یک ضربهٔ قلم: از `src` (ترکیبِ عکس پیش از ضربه) می‌خواند و روی `out` (لایهٔ نقاشی) می‌نویسد.
 * `cover` بیشترین پوششِ هر پیکسل در همین ضربه است تا ضربه‌های روی‌هم رنگ را غلیظ‌تر نکنند.
 */
export function replaceDab(
  src: Rgba, out: Rgba, cover: Float32Array, base: Uint8ClampedArray,
  cx: number, cy: number, r: number, hardness: number, sample: [number, number, number], to: [number, number, number],
  tol: number, mode: ReplaceMode, opacity: number, clip?: Uint8Array | null,
): void {
  const x0 = Math.max(0, Math.floor(cx - r));
  const x1 = Math.min(src.w - 1, Math.ceil(cx + r));
  const y0 = Math.max(0, Math.floor(cy - r));
  const y1 = Math.min(src.h - 1, Math.ceil(cy + r));
  const inner = r * Math.min(0.95, hardness);
  for (let y = y0; y <= y1; y++) {
    for (let x = x0; x <= x1; x++) {
      const d = Math.hypot(x - cx, y - cy);
      if (d > r) continue;
      const i = y * src.w + x;
      if (clip && !clip[i]) continue;
      const p: [number, number, number] = [src.data[i * 4], src.data[i * 4 + 1], src.data[i * 4 + 2]];
      const cd = colorDistance(p, sample);
      if (cd > tol) continue;
      const fall = d <= inner ? 1 : (r - d) / (r - inner || 1);
      const edge = Math.min(1, (tol - cd) / (tol * 0.25 || 1));
      const c = fall * edge * opacity;
      if (c <= cover[i]) continue;
      cover[i] = c;
      const q = recolor(p, to, mode);
      // روی نقاشیِ پیشینِ همین لایه (base) می‌نشیند
      const ba = base[i * 4 + 3] / 255;
      const a = c + ba * (1 - c);
      for (let k = 0; k < 3; k++) out.data[i * 4 + k] = a ? (q[k] * c + base[i * 4 + k] * ba * (1 - c)) / a : 0;
      out.data[i * 4 + 3] = a * 255 * (src.data[i * 4 + 3] / 255);
    }
  }
}
