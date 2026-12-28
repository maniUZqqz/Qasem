/**
 * قلمِ آزاد (دورِ ۱۱): خطِ دستیِ لرزان ⇒ مسیرِ بزیهٔ تمیز با نقطه‌های کم. اول ساده‌سازی (Ramer–Douglas–Peucker)،
 * بعد دستگیرهٔ نرم برای پیچ‌ها و «گوشه» برای شکستگی‌های تیز.
 */
import type { PathPt, Pt2 } from "../types";

export type P = [number, number];

export function simplify(pts: P[], eps: number): P[] {
  if (pts.length <= 2) return pts.slice();
  const keep = new Uint8Array(pts.length);
  keep[0] = keep[pts.length - 1] = 1;
  const stack: [number, number][] = [[0, pts.length - 1]];
  while (stack.length) {
    const [a, b] = stack.pop()!;
    const [ax, ay] = pts[a];
    const dx = pts[b][0] - ax;
    const dy = pts[b][1] - ay;
    const L = Math.hypot(dx, dy);
    let worst = 0;
    let at = -1;
    for (let i = a + 1; i < b; i++) {
      const d = L < 1e-9 ? Math.hypot(pts[i][0] - ax, pts[i][1] - ay) : Math.abs(dy * (pts[i][0] - ax) - dx * (pts[i][1] - ay)) / L;
      if (d > worst) {
        worst = d;
        at = i;
      }
    }
    if (worst > eps && at > 0) {
      keep[at] = 1;
      stack.push([a, at], [at, b]);
    }
  }
  return pts.filter((_, i) => keep[i]);
}

/**
 * نقطه‌های پیکسلی ⇒ لنگرهای مسیر (کسری از W و H). اگر دو سر نزدیک باشند مسیر بسته می‌شود.
 * `max`: سقفِ تعدادِ نقطه (با بزرگ کردنِ eps رعایت می‌شود).
 */
export function freehandPath(raw: P[], W: number, H: number, eps = 2.5, closeDist = 14, max = 120): { pts: PathPt[]; closed: boolean } | null {
  if (raw.length < 2) return null;
  const closed = raw.length > 8 && Math.hypot(raw[0][0] - raw[raw.length - 1][0], raw[0][1] - raw[raw.length - 1][1]) <= closeDist;
  let e = eps;
  let s = simplify(raw, e);
  while (s.length > max) s = simplify(raw, (e *= 1.4));
  if (closed && s.length > 3) s = s.slice(0, -1);
  const n = s.length;
  if (n < 2) return null;
  const pts: PathPt[] = s.map((p, i) => {
    const prev = s[i - 1] ?? (closed ? s[n - 1] : null);
    const next = s[i + 1] ?? (closed ? s[0] : null);
    let hi: Pt2 | null = null;
    let ho: Pt2 | null = null;
    if (prev && next) {
      const ix = p[0] - prev[0];
      const iy = p[1] - prev[1];
      const ox = next[0] - p[0];
      const oy = next[1] - p[1];
      const li = Math.hypot(ix, iy);
      const lo = Math.hypot(ox, oy);
      const cos = (ix * ox + iy * oy) / (li * lo || 1);
      if (cos > Math.cos((62 * Math.PI) / 180)) {
        const tx = ix / (li || 1) + ox / (lo || 1);
        const ty = iy / (li || 1) + oy / (lo || 1);
        const t = Math.hypot(tx, ty) || 1;
        hi = [(-(tx / t) * li) / 3 / W, (-(ty / t) * li) / 3 / H];
        ho = [((tx / t) * lo) / 3 / W, ((ty / t) * lo) / 3 / H];
      }
    }
    return { x: +(p[0] / W).toFixed(5), y: +(p[1] / H).toFixed(5), hi, ho };
  });
  return { pts, closed: closed && n >= 3 };
}
