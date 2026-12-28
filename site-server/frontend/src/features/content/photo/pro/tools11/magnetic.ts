/**
 * کمندِ مغناطیسی (دورِ ۱۱): مسیر خودش به لبهٔ شیء می‌چسبد. نقشهٔ «قدرتِ لبه» از عکس ساخته و میانِ دو لنگر، کم‌هزینه‌ترین
 * راه (Dijkstra) پیدا می‌شود؛ هرچه لبه قوی‌تر، رد شدن از آن ارزان‌تر.
 */
import { Rgba } from "./img";

export type EdgeMap = { w: number; h: number; g: Float32Array };
export type P = [number, number];

/** قدرتِ لبهٔ هر پیکسل (۰..۱): بیشینهٔ سوبلِ سه کانال، روی تصویرِ کمی نرم‌شده */
export function edgeMap(img: Rgba): EdgeMap {
  const { w, h, data } = img;
  const soft = new Float32Array(w * h * 3);
  for (let y = 0; y < h; y++) {
    for (let x = 0; x < w; x++) {
      for (let k = 0; k < 3; k++) {
        let s = 0;
        for (let dy = -1; dy <= 1; dy++) {
          const yy = y + dy < 0 ? 0 : y + dy >= h ? h - 1 : y + dy;
          for (let dx = -1; dx <= 1; dx++) {
            const xx = x + dx < 0 ? 0 : x + dx >= w ? w - 1 : x + dx;
            s += data[(yy * w + xx) * 4 + k] * (dx === 0 ? 2 : 1) * (dy === 0 ? 2 : 1);
          }
        }
        soft[(y * w + x) * 3 + k] = s / 16;
      }
    }
  }
  const g = new Float32Array(w * h);
  for (let y = 1; y < h - 1; y++) {
    for (let x = 1; x < w - 1; x++) {
      let best = 0;
      for (let k = 0; k < 3; k++) {
        const v = (dx: number, dy: number) => soft[((y + dy) * w + x + dx) * 3 + k];
        const gx = v(1, -1) + 2 * v(1, 0) + v(1, 1) - v(-1, -1) - 2 * v(-1, 0) - v(-1, 1);
        const gy = v(-1, 1) + 2 * v(0, 1) + v(1, 1) - v(-1, -1) - 2 * v(0, -1) - v(1, -1);
        const m = Math.hypot(gx, gy);
        if (m > best) best = m;
      }
      g[y * w + x] = best;
    }
  }
  // صدکِ ۹۹ = ۱ (یک لبهٔ خیلی تیز بقیه را بی‌ارزش نکند)
  const hist = new Uint32Array(1024);
  for (let i = 0; i < g.length; i++) hist[Math.min(1023, g[i] | 0)]++;
  let acc = 0;
  let top = 1023;
  for (let i = 0; i < 1024; i++) {
    acc += hist[i];
    if (acc >= g.length * 0.99) {
      top = i;
      break;
    }
  }
  const k = 1 / Math.max(40, top);
  for (let i = 0; i < g.length; i++) g[i] = Math.min(1, g[i] * k);
  return { w, h, g };
}

/** نزدیک‌ترین لبهٔ قوی دورِ نقطه (شعاعِ r)؛ لبه‌ای نبود ⇒ همان نقطه */
export function snapToEdge(e: EdgeMap, p: P, r: number): P {
  let best: P = [Math.round(Math.max(0, Math.min(e.w - 1, p[0]))), Math.round(Math.max(0, Math.min(e.h - 1, p[1])))];
  let bs = 0.12;
  const [cx, cy] = best;
  for (let y = Math.max(0, cy - r); y <= Math.min(e.h - 1, cy + r); y++) {
    for (let x = Math.max(0, cx - r); x <= Math.min(e.w - 1, cx + r); x++) {
      const d = Math.hypot(x - cx, y - cy);
      if (d > r) continue;
      const s = e.g[y * e.w + x] * (1 - 0.5 * (d / (r + 1)));
      if (s > bs) {
        bs = s;
        best = [x, y];
      }
    }
  }
  return best;
}

/**
 * درختِ کم‌هزینه‌ترین راه از یک لنگر در پنجرهٔ دورِ آن. یک بار ساخته می‌شود و با هر حرکتِ نشانگر فقط مسیر خوانده می‌شود.
 */
export class LiveWire {
  private x0: number;
  private y0: number;
  private w: number;
  private h: number;
  private prev: Int32Array;

  constructor(e: EdgeMap, readonly seed: P, readonly radius: number) {
    const sx = Math.round(Math.max(0, Math.min(e.w - 1, seed[0])));
    const sy = Math.round(Math.max(0, Math.min(e.h - 1, seed[1])));
    this.x0 = Math.max(0, sx - radius);
    this.y0 = Math.max(0, sy - radius);
    this.w = Math.min(e.w, sx + radius + 1) - this.x0;
    this.h = Math.min(e.h, sy + radius + 1) - this.y0;
    const n = this.w * this.h;
    const dist = new Float64Array(n).fill(Infinity);
    this.prev = new Int32Array(n).fill(-1);
    const heapI = new Int32Array(n * 8 + 8);
    const heapD = new Float64Array(n * 8 + 8);
    let len = 0;
    const push = (i: number, d: number) => {
      let c = len++;
      while (c > 0) {
        const p = (c - 1) >> 1;
        if (heapD[p] <= d) break;
        heapI[c] = heapI[p];
        heapD[c] = heapD[p];
        c = p;
      }
      heapI[c] = i;
      heapD[c] = d;
    };
    const pop = () => {
      const top = heapI[0];
      const d = heapD[--len];
      const i = heapI[len];
      let c = 0;
      for (;;) {
        let k = c * 2 + 1;
        if (k >= len) break;
        if (k + 1 < len && heapD[k + 1] < heapD[k]) k++;
        if (heapD[k] >= d) break;
        heapI[c] = heapI[k];
        heapD[c] = heapD[k];
        c = k;
      }
      heapI[c] = i;
      heapD[c] = d;
      return top;
    };
    const done = new Uint8Array(n);
    const s = (sy - this.y0) * this.w + (sx - this.x0);
    dist[s] = 0;
    push(s, 0);
    while (len) {
      const i = pop();
      if (done[i]) continue;
      done[i] = 1;
      const x = i % this.w;
      const y = (i / this.w) | 0;
      for (let dy = -1; dy <= 1; dy++) {
        for (let dx = -1; dx <= 1; dx++) {
          if (!dx && !dy) continue;
          const xx = x + dx;
          const yy = y + dy;
          if (xx < 0 || yy < 0 || xx >= this.w || yy >= this.h) continue;
          const j = yy * this.w + xx;
          if (done[j]) continue;
          const f = 1 - e.g[(yy + this.y0) * e.w + xx + this.x0];
          const d = dist[i] + (0.03 + f * f) * (dx && dy ? Math.SQRT2 : 1);
          if (d < dist[j]) {
            dist[j] = d;
            this.prev[j] = i;
            push(j, d);
          }
        }
      }
    }
  }

  contains(p: P): boolean {
    return p[0] >= this.x0 && p[1] >= this.y0 && p[0] <= this.x0 + this.w - 1 && p[1] <= this.y0 + this.h - 1;
  }

  /** مسیر از لنگر تا `to` (نقطه‌های پیکسلی، شاملِ هر دو سر) */
  path(to: P): P[] {
    let x = Math.round(Math.max(this.x0, Math.min(this.x0 + this.w - 1, to[0]))) - this.x0;
    let y = Math.round(Math.max(this.y0, Math.min(this.y0 + this.h - 1, to[1]))) - this.y0;
    let i = y * this.w + x;
    const out: P[] = [];
    while (i >= 0) {
      x = i % this.w;
      y = (i / this.w) | 0;
      out.push([x + this.x0, y + this.y0]);
      i = this.prev[i];
    }
    return out.reverse();
  }
}

/** رفت‌وبرگشت‌های کوتاه (خارِ دورِ لنگر) بریده می‌شوند: اگر مسیر دوباره به نزدیکیِ نقطه‌ای در کمی قبل برگشت، حلقهٔ میانشان حذف می‌شود */
export function trimSpurs(pts: P[], back = 60): P[] {
  const out: P[] = [];
  for (const p of pts) {
    for (let j = Math.max(0, out.length - back); j < out.length - 2; j++) {
      if (Math.abs(out[j][0] - p[0]) <= 1 && Math.abs(out[j][1] - p[1]) <= 1) {
        out.length = j + 1;
        break;
      }
    }
    out.push(p);
  }
  return out;
}

/**
 * حالتِ کشیدنِ کمندِ مغناطیسی: لنگرها و پاره‌های ثابت‌شده. نشانگر که دور شود، بخشِ پایدارِ مسیر خودش لنگر می‌شود.
 */
export class MagneticDraft {
  anchors: P[] = [];
  segs: P[][] = [];
  live: P[] = [];
  private wire: LiveWire | null = null;

  constructor(readonly edges: EdgeMap, public snap = 10, public spacing = 60, public radius = 140) {}

  get active(): boolean {
    return this.anchors.length > 0;
  }

  get points(): P[] {
    const out: P[] = [];
    for (const s of this.segs) out.push(...s.slice(out.length ? 1 : 0));
    if (this.live.length) out.push(...this.live.slice(out.length ? 1 : 0));
    else if (!out.length && this.anchors.length) out.push(this.anchors[0]);
    return trimSpurs(out);
  }

  /** کلیک: لنگرِ تازه */
  click(p: P): void {
    const q = snapToEdge(this.edges, p, this.snap);
    if (!this.anchors.length) {
      this.anchors.push(q);
      this.wire = null;
      return;
    }
    this.commit(this.route(q));
  }

  /** حرکتِ نشانگر: مسیرِ زنده؛ اگر از فاصلهٔ لنگرها بیشتر شد، تکه‌ای ثابت می‌شود */
  move(p: P): void {
    if (!this.anchors.length) return;
    const q = snapToEdge(this.edges, p, this.snap);
    let path = this.route(q);
    let guard = 0;
    while (path.length > this.spacing * 1.6 && guard++ < 20) {
      this.commit(path.slice(0, Math.round(this.spacing) + 1));
      path = this.route(q);
    }
    this.live = path;
  }

  private route(q: P): P[] {
    const last = this.anchors[this.anchors.length - 1];
    if (!this.wire || this.wire.seed !== last) this.wire = new LiveWire(this.edges, last, this.radius);
    if (this.wire.contains(q)) return this.wire.path(q);
    // بیرون از پنجره: پنجرهٔ بزرگ‌تر برای همین پاره
    const far = Math.ceil(Math.max(Math.abs(q[0] - last[0]), Math.abs(q[1] - last[1]))) + 20;
    return new LiveWire(this.edges, last, Math.min(far, 420)).path(q);
  }

  private commit(path: P[]): void {
    if (path.length < 2) return;
    this.segs.push(path);
    this.anchors.push(path[path.length - 1]);
    this.live = [];
    this.wire = null;
  }

  /** برداشتنِ آخرین لنگر */
  back(): void {
    this.live = [];
    this.wire = null;
    this.segs.pop();
    this.anchors.pop();
  }

  /** آیا نقطه روی لنگرِ اول است (برای بستن)؟ */
  nearStart(p: P, r: number): boolean {
    return this.anchors.length >= 2 && Math.hypot(p[0] - this.anchors[0][0], p[1] - this.anchors[0][1]) <= r;
  }

  /** بستنِ مسیر به نقطهٔ اول و برگرداندنِ چندضلعی؛ کمتر از سه نقطه ⇒ null */
  close(): P[] | null {
    if (!this.anchors.length) return null;
    this.live = [];
    this.commit(this.route(this.anchors[0]));
    const pts = this.points;
    return pts.length >= 3 ? pts : null;
  }

  clear(): void {
    this.anchors = [];
    this.segs = [];
    this.live = [];
    this.wire = null;
  }
}
