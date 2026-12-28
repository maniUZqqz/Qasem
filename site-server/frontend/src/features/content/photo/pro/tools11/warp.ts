/**
 * تابِ مش و تابِ عروسکی (دورِ ۱۱). هر دو یک «توریِ ریز» می‌سازند که جای تازهٔ هر گره را دارد؛ تصویر مثلث‌به‌مثلث روی آن کشیده می‌شود.
 *   مش: چند نقطهٔ کنترل (۳×۳ تا ۵×۵) با خمِ نرمِ Catmull-Rom.
 *   عروسکی: سنجاق‌ها؛ تغییرشکلِ «کمترین مربعات، صلب» (Schaefer و همکاران) تا تکه‌ها کش نیایند.
 */
import { Box, Rgba, rgba } from "./img";

export type P = [number, number];
export type Grid = { cols: number; rows: number; src: P[]; dst: P[] };
export type Pin = { from: P; to: P };

/** نقطه‌های کنترلِ منظم روی کادر (cols×rows گره) */
export function controlGrid(box: Box, cols: number, rows: number): P[] {
  const out: P[] = [];
  for (let j = 0; j < rows; j++) for (let i = 0; i < cols; i++) out.push([box.x0 + ((box.x1 - box.x0) * i) / (cols - 1), box.y0 + ((box.y1 - box.y0) * j) / (rows - 1)]);
  return out;
}

const fineGrid = (box: Box, step: number): { cols: number; rows: number; src: P[] } => {
  const cols = Math.max(3, Math.min(81, Math.ceil((box.x1 - box.x0) / step) + 1));
  const rows = Math.max(3, Math.min(81, Math.ceil((box.y1 - box.y0) / step) + 1));
  return { cols, rows, src: controlGrid(box, cols, rows) };
};

const spline = (p0: number, p1: number, p2: number, p3: number, t: number) =>
  0.5 * (2 * p1 + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (3 * p1 - p0 - 3 * p2 + p3) * t * t * t);

/** نقطهٔ سطحِ خمیده در پارامترِ (u,v) ∈ [0,1]؛ بیرون از لبه با ادامهٔ خطی */
function surface(ctl: P[], n: number, m: number, u: number, v: number): P {
  const at = (i: number, j: number, k: 0 | 1): number => {
    if (i < 0) return 2 * at(0, j, k) - at(1, j, k);
    if (i > n - 1) return 2 * at(n - 1, j, k) - at(n - 2, j, k);
    if (j < 0) return 2 * at(i, 0, k) - at(i, 1, k);
    if (j > m - 1) return 2 * at(i, m - 1, k) - at(i, m - 2, k);
    return ctl[j * n + i][k];
  };
  const fx = u * (n - 1);
  const fy = v * (m - 1);
  const i = Math.min(n - 2, Math.floor(fx));
  const j = Math.min(m - 2, Math.floor(fy));
  const tx = fx - i;
  const ty = fy - j;
  const one = (k: 0 | 1) => {
    const col = [-1, 0, 1, 2].map((dj) => spline(at(i - 1, j + dj, k), at(i, j + dj, k), at(i + 1, j + dj, k), at(i + 2, j + dj, k), tx));
    return spline(col[0], col[1], col[2], col[3], ty);
  };
  return [one(0), one(1)];
}

/** توریِ ریزِ تابِ مش از نقطه‌های کنترلِ جابه‌جاشده */
export function meshWarpGrid(box: Box, cols: number, rows: number, ctl: P[], step = 14): Grid {
  const f = fineGrid(box, step);
  const dst = f.src.map(([x, y]) => surface(ctl, cols, rows, (x - box.x0) / (box.x1 - box.x0), (y - box.y0) / (box.y1 - box.y0)));
  return { ...f, dst };
}

/** جای تازهٔ نقطهٔ v با سنجاق‌ها (MLS صلب). بی‌سنجاق ⇒ همان؛ یک سنجاق ⇒ جابه‌جاییِ ساده */
export function mlsRigid(v: P, pins: Pin[]): P {
  if (!pins.length) return v;
  let sw = 0;
  let px = 0;
  let py = 0;
  let qx = 0;
  let qy = 0;
  const w: number[] = [];
  for (const p of pins) {
    const d2 = (p.from[0] - v[0]) ** 2 + (p.from[1] - v[1]) ** 2;
    if (d2 < 1e-6) return [p.to[0], p.to[1]];
    const wi = 1 / d2;
    w.push(wi);
    sw += wi;
    px += wi * p.from[0];
    py += wi * p.from[1];
    qx += wi * p.to[0];
    qy += wi * p.to[1];
  }
  px /= sw;
  py /= sw;
  qx /= sw;
  qy /= sw;
  if (pins.length === 1) return [v[0] + qx - px, v[1] + qy - py];
  let a = 0;
  let b = 0;
  pins.forEach((p, i) => {
    const ax = p.from[0] - px;
    const ay = p.from[1] - py;
    const bx = p.to[0] - qx;
    const by = p.to[1] - qy;
    a += w[i] * (ax * bx + ay * by);
    b += w[i] * (ax * by - ay * bx);
  });
  const mu = Math.hypot(a, b) || 1;
  const c = a / mu;
  const s = b / mu;
  const dx = v[0] - px;
  const dy = v[1] - py;
  return [c * dx - s * dy + qx, s * dx + c * dy + qy];
}

/** `lockEdge`: لبهٔ کادر تکان نمی‌خورد (برای تابِ بخشی از عکس؛ وگرنه کنار لبه شکاف می‌افتد) */
export function puppetGrid(box: Box, pins: Pin[], step = 14, lockEdge = false): Grid {
  const f = fineGrid(box, step);
  const edge = (i: number) => i % f.cols === 0 || i % f.cols === f.cols - 1 || i < f.cols || i >= f.cols * (f.rows - 1);
  return { ...f, dst: f.src.map((v, i) => (lockEdge && edge(i) ? v : mlsRigid(v, pins))) };
}

/** نمونه‌گیریِ دوخطی با آلفای پیش‌ضرب‌شده */
function sample(img: Rgba, x: number, y: number, out: Uint8ClampedArray, o: number) {
  const x0 = Math.floor(x);
  const y0 = Math.floor(y);
  const fx = x - x0;
  const fy = y - y0;
  let r = 0;
  let g = 0;
  let b = 0;
  let a = 0;
  for (let k = 0; k < 4; k++) {
    const xx = Math.min(img.w - 1, Math.max(0, x0 + (k & 1)));
    const yy = Math.min(img.h - 1, Math.max(0, y0 + (k >> 1)));
    const wt = (k & 1 ? fx : 1 - fx) * (k >> 1 ? fy : 1 - fy);
    const i = (yy * img.w + xx) * 4;
    const al = img.data[i + 3] * wt;
    r += img.data[i] * al;
    g += img.data[i + 1] * al;
    b += img.data[i + 2] * al;
    a += al;
  }
  if (a <= 0) return;
  out[o] = r / a;
  out[o + 1] = g / a;
  out[o + 2] = b / a;
  out[o + 3] = a;
}

/**
 * تصویر را با توری تغییر شکل می‌دهد. بیرونِ توری شفاف است (مگر `keep` که پیکسل‌های بیرون از کادرِ اصلی را نگه می‌دارد).
 */
export function renderWarp(img: Rgba, grid: Grid, keep = false): Rgba {
  const out = rgba(img.w, img.h);
  if (keep) {
    const [bx0, by0] = grid.src[0];
    const [bx1, by1] = grid.src[grid.src.length - 1];
    for (let y = 0; y < img.h; y++) {
      for (let x = 0; x < img.w; x++) {
        if (x >= bx0 && x < bx1 && y >= by0 && y < by1) continue;
        const i = (y * img.w + x) * 4;
        out.data.set(img.data.subarray(i, i + 4), i);
      }
    }
  }
  const tri = (i0: number, i1: number, i2: number) => {
    const [ax, ay] = grid.dst[i0];
    const [bx, by] = grid.dst[i1];
    const [cx, cy] = grid.dst[i2];
    const det = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy);
    if (Math.abs(det) < 1e-9) return;
    const minX = Math.max(0, Math.floor(Math.min(ax, bx, cx)));
    const maxX = Math.min(img.w - 1, Math.ceil(Math.max(ax, bx, cx)));
    const minY = Math.max(0, Math.floor(Math.min(ay, by, cy)));
    const maxY = Math.min(img.h - 1, Math.ceil(Math.max(ay, by, cy)));
    for (let y = minY; y <= maxY; y++) {
      for (let x = minX; x <= maxX; x++) {
        const px = x + 0.5;
        const py = y + 0.5;
        const l0 = ((by - cy) * (px - cx) + (cx - bx) * (py - cy)) / det;
        const l1 = ((cy - ay) * (px - cx) + (ax - cx) * (py - cy)) / det;
        const l2 = 1 - l0 - l1;
        if (l0 < -1e-4 || l1 < -1e-4 || l2 < -1e-4) continue;
        const sx = l0 * grid.src[i0][0] + l1 * grid.src[i1][0] + l2 * grid.src[i2][0];
        const sy = l0 * grid.src[i0][1] + l1 * grid.src[i1][1] + l2 * grid.src[i2][1];
        sample(img, sx - 0.5, sy - 0.5, out.data, (y * img.w + x) * 4);
      }
    }
  };
  for (let j = 0; j < grid.rows - 1; j++) {
    for (let i = 0; i < grid.cols - 1; i++) {
      const a = j * grid.cols + i;
      tri(a, a + 1, a + grid.cols + 1);
      tri(a, a + grid.cols + 1, a + grid.cols);
    }
  }
  return out;
}
