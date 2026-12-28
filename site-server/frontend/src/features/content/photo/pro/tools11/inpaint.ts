/**
 * پرکردنِ آگاه از محتوا (دورِ ۱۱): «وصله‌چسبانی» به روشِ PatchMatch در چند مقیاس.
 * برای هر تکهٔ کوچکِ داخلِ حفره، شبیه‌ترین تکه از بیرونِ حفره پیدا و روی هم رأی‌گیری می‌شود؛ برای همین بافت (چوب، پارچه، دیوار)
 * ادامه پیدا می‌کند و لکهٔ محو نمی‌ماند. همه‌چیز در مرورگر است و عدد تصادفی‌اش دانه‌دار (نتیجهٔ تکرارپذیر).
 */
import { Box, Mask, Rgba, growBox, maskBounds } from "./img";
import { membrane } from "./membrane";

const HALF = 3; // تکه ۷×۷

type Level = { w: number; h: number; rgb: Float32Array; hole: Uint8Array; bad: Uint8Array };

function rng(seed: number) {
  let s = seed >>> 0 || 1;
  return () => {
    s ^= s << 13;
    s >>>= 0;
    s ^= s >> 17;
    s ^= s << 5;
    s >>>= 0;
    return s / 4294967296;
  };
}

/** نصف‌کردنِ سطح: رنگ از پیکسل‌های سالم میانگین می‌شود؛ حفره/ممنوع اگر حتی یکی از چهارتا باشد */
function half(l: Level): Level {
  const w = Math.max(1, l.w >> 1);
  const h = Math.max(1, l.h >> 1);
  const out: Level = { w, h, rgb: new Float32Array(w * h * 3), hole: new Uint8Array(w * h), bad: new Uint8Array(w * h) };
  for (let y = 0; y < h; y++) {
    for (let x = 0; x < w; x++) {
      let n = 0;
      let hole = 0;
      let bad = 0;
      let r = 0;
      let g = 0;
      let b = 0;
      for (let dy = 0; dy < 2; dy++) {
        for (let dx = 0; dx < 2; dx++) {
          const i = Math.min(l.h - 1, y * 2 + dy) * l.w + Math.min(l.w - 1, x * 2 + dx);
          if (l.hole[i]) hole++;
          if (l.bad[i]) bad++;
          if (!l.hole[i]) {
            r += l.rgb[i * 3];
            g += l.rgb[i * 3 + 1];
            b += l.rgb[i * 3 + 2];
            n++;
          }
        }
      }
      const o = y * w + x;
      if (n) out.rgb.set([r / n, g / n, b / n], o * 3);
      out.hole[o] = hole >= 2 ? 1 : 0;
      out.bad[o] = bad ? 1 : 0;
    }
  }
  return out;
}

/** مقدارِ اولیهٔ حفره در کوچک‌ترین مقیاس: لایه‌لایه از لبه به داخل */
function onionFill(l: Level) {
  const { w, h, rgb } = l;
  const known = new Uint8Array(w * h);
  for (let i = 0; i < w * h; i++) known[i] = l.hole[i] ? 0 : 1;
  let left = l.hole.reduce((a, v) => a + v, 0);
  while (left > 0) {
    const done: number[] = [];
    for (let y = 0; y < h; y++) {
      for (let x = 0; x < w; x++) {
        const i = y * w + x;
        if (known[i]) continue;
        let n = 0;
        let r = 0;
        let g = 0;
        let b = 0;
        for (let dy = -1; dy <= 1; dy++) {
          for (let dx = -1; dx <= 1; dx++) {
            const xx = x + dx;
            const yy = y + dy;
            if (xx < 0 || yy < 0 || xx >= w || yy >= h || !known[yy * w + xx]) continue;
            const j = (yy * w + xx) * 3;
            r += rgb[j];
            g += rgb[j + 1];
            b += rgb[j + 2];
            n++;
          }
        }
        if (!n) continue;
        rgb[i * 3] = r / n;
        rgb[i * 3 + 1] = g / n;
        rgb[i * 3 + 2] = b / n;
        done.push(i);
      }
    }
    if (!done.length) break;
    for (const i of done) known[i] = 1;
    left -= done.length;
  }
}

/** تکه‌های منبعِ معتبر: کاملاً داخلِ تصویر و بی‌هیچ پیکسلِ حفره/ممنوع */
function validSources(l: Level): { ok: Uint8Array; list: Int32Array } {
  const { w, h } = l;
  const sum = new Int32Array((w + 1) * (h + 1));
  for (let y = 0; y < h; y++) {
    let row = 0;
    for (let x = 0; x < w; x++) {
      row += l.hole[y * w + x] || l.bad[y * w + x] ? 1 : 0;
      sum[(y + 1) * (w + 1) + x + 1] = sum[y * (w + 1) + x + 1] + row;
    }
  }
  const ok = new Uint8Array(w * h);
  const list: number[] = [];
  for (let y = HALF; y < h - HALF; y++) {
    for (let x = HALF; x < w - HALF; x++) {
      const a = (y - HALF) * (w + 1) + (x - HALF);
      const c = (y + HALF + 1) * (w + 1) + (x - HALF);
      const s = sum[c + 2 * HALF + 1] - sum[c] - sum[a + 2 * HALF + 1] + sum[a];
      if (s === 0) {
        ok[y * w + x] = 1;
        list.push(y * w + x);
      }
    }
  }
  return { ok, list: Int32Array.from(list) };
}

function patchDist(l: Level, ti: number, si: number, limit: number): number {
  const { w, h, rgb } = l;
  const tx = ti % w;
  const ty = (ti / w) | 0;
  const sx = si % w;
  const sy = (si / w) | 0;
  let d = 0;
  let n = 0;
  for (let dy = -HALF; dy <= HALF; dy++) {
    const yy = ty + dy;
    if (yy < 0 || yy >= h) continue;
    for (let dx = -HALF; dx <= HALF; dx++) {
      const xx = tx + dx;
      if (xx < 0 || xx >= w) continue;
      const a = (yy * w + xx) * 3;
      const b = ((sy + dy) * w + sx + dx) * 3;
      const r = rgb[a] - rgb[b];
      const g = rgb[a + 1] - rgb[b + 1];
      const bl = rgb[a + 2] - rgb[b + 2];
      d += r * r + g * g + bl * bl;
      n++;
    }
    if (d > limit * 49) return Infinity;
  }
  return n ? d / n : Infinity;
}

/** «اطمینانِ» هر پیکسل: بیرونِ حفره ۱ و هرچه به وسطِ حفره نزدیک‌تر کمتر؛ تا پرشدن از لبه به داخل منسجم بماند */
function confidence(l: Level): Float32Array {
  const { w, h, hole } = l;
  const d = new Float32Array(w * h);
  for (let i = 0; i < w * h; i++) d[i] = hole[i] ? 1e6 : 0;
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
    const i = y * w + x;
    if (x) d[i] = Math.min(d[i], d[i - 1] + 1);
    if (y) d[i] = Math.min(d[i], d[i - w] + 1);
  }
  for (let y = h - 1; y >= 0; y--) for (let x = w - 1; x >= 0; x--) {
    const i = y * w + x;
    if (x < w - 1) d[i] = Math.min(d[i], d[i + 1] + 1);
    if (y < h - 1) d[i] = Math.min(d[i], d[i + w] + 1);
  }
  for (let i = 0; i < w * h; i++) d[i] = Math.max(0.05, Math.pow(1.2, -d[i]));
  return d;
}

/** جریمهٔ دوریِ منبع: از میانِ تکه‌های هم‌ارز، نزدیک‌تر بهتر است (کمتر «شیءِ دیگر» تکرار می‌شود) */
function farPenalty(l: Level, t: number, s: number): number {
  const dx = (t % l.w) - (s % l.w);
  const dy = ((t / l.w) | 0) - ((s / l.w) | 0);
  return (Math.sqrt(dx * dx + dy * dy) / Math.max(l.w, l.h)) * 260;
}

/** یک مقیاس: چند دور «جستجو سپس رأی‌گیری» */
function solveLevel(l: Level, nnf: Int32Array, targets: Int32Array, ems: number, rand: () => number, sharp: boolean) {
  const { w, h } = l;
  const src = validSources(l);
  if (!src.list.length) return;
  const rnd = () => src.list[(rand() * src.list.length) | 0];
  const cost = new Float32Array(w * h);
  const conf = confidence(l);
  for (const t of targets) if (nnf[t] < 0 || !src.ok[nnf[t]]) nnf[t] = rnd();
  const radius = Math.max(w, h);
  for (let em = 0; em < ems; em++) {
    for (const t of targets) cost[t] = patchDist(l, t, nnf[t], Infinity) + farPenalty(l, t, nnf[t]);
    for (let it = 0; it < 4; it++) {
      const fwd = it % 2 === 0;
      const step = fwd ? 1 : -1;
      for (let k = 0; k < targets.length; k++) {
        const t = targets[fwd ? k : targets.length - 1 - k];
        const x = t % w;
        const y = (t / w) | 0;
        let best = nnf[t];
        let bd = cost[t];
        const tryS = (s: number) => {
          if (s === best || s < 0 || s >= w * h || !src.ok[s]) return;
          const far = farPenalty(l, t, s);
          if (far >= bd) return;
          const d = patchDist(l, t, s, bd - far) + far;
          if (d < bd) {
            bd = d;
            best = s;
          }
        };
        // انتشار از همسایه‌ها
        if (x - step >= 0 && x - step < w && nnf[t - step] >= 0) tryS(nnf[t - step] + step);
        if (y - step >= 0 && y - step < h && nnf[t - step * w] >= 0) tryS(nnf[t - step * w] + step * w);
        // جستجوی تصادفی دورِ بهترین
        for (let r = radius; r >= 1; r >>= 1) {
          const bx = (best % w) + Math.round((rand() * 2 - 1) * r);
          const by = ((best / w) | 0) + Math.round((rand() * 2 - 1) * r);
          if (bx >= 0 && by >= 0 && bx < w && by < h) tryS(by * w + bx);
        }
        nnf[t] = best;
        cost[t] = bd;
      }
    }
    vote(l, nnf, targets, cost, sharp && em >= ems - 2, conf);
  }
}

/** هر پیکسلِ حفره = میانگینِ وزنیِ رأیِ همهٔ تکه‌هایی که رویش می‌افتند (وزن بیشتر برای تکه‌های شبیه‌تر) */
function vote(l: Level, nnf: Int32Array, targets: Int32Array, cost: Float32Array, sharp: boolean, conf: Float32Array) {
  const { w, h, rgb, hole } = l;
  const acc = new Float32Array(w * h * 3);
  const wt = new Float32Array(w * h);
  let mean = 0;
  for (const t of targets) mean += cost[t] === Infinity ? 0 : cost[t];
  mean = Math.max(20, mean / Math.max(1, targets.length)) * (sharp ? 0.25 : 1);
  for (const t of targets) {
    const s = nnf[t];
    const tx = t % w;
    const ty = (t / w) | 0;
    const sx = s % w;
    const sy = (s / w) | 0;
    const k = (Math.exp(-Math.min(30, cost[t] / mean)) + 1e-6) * conf[t];
    for (let dy = -HALF; dy <= HALF; dy++) {
      const yy = ty + dy;
      if (yy < 0 || yy >= h) continue;
      for (let dx = -HALF; dx <= HALF; dx++) {
        const xx = tx + dx;
        if (xx < 0 || xx >= w) continue;
        const i = yy * w + xx;
        if (!hole[i]) continue;
        const j = ((sy + dy) * w + sx + dx) * 3;
        acc[i * 3] += rgb[j] * k;
        acc[i * 3 + 1] += rgb[j + 1] * k;
        acc[i * 3 + 2] += rgb[j + 2] * k;
        wt[i] += k;
      }
    }
  }
  for (let i = 0; i < w * h; i++) {
    if (!wt[i]) continue;
    rgb[i * 3] = acc[i * 3] / wt[i];
    rgb[i * 3 + 1] = acc[i * 3 + 1] / wt[i];
    rgb[i * 3 + 2] = acc[i * 3 + 2] / wt[i];
  }
}

/** مرکزهایی که تکه‌شان دست‌کم یک پیکسلِ حفره دارد */
function targetsOf(l: Level): Int32Array {
  const { w, h } = l;
  const out: number[] = [];
  for (let y = 0; y < h; y++) {
    for (let x = 0; x < w; x++) {
      let hit = false;
      for (let dy = -HALF; dy <= HALF && !hit; dy++) {
        const yy = y + dy;
        if (yy < 0 || yy >= h) continue;
        for (let dx = -HALF; dx <= HALF; dx++) {
          const xx = x + dx;
          if (xx >= 0 && xx < w && l.hole[yy * w + xx]) {
            hit = true;
            break;
          }
        }
      }
      if (hit) out.push(y * w + x);
    }
  }
  return Int32Array.from(out);
}

/**
 * درزِ لبه: روی نوارِ باریکِ بیرونِ حفره می‌سنجیم منبع‌ها چقدر با عکسِ واقعی فرق دارند و همان اختلاف را نرم به داخل می‌بریم.
 */
function seamFix(img: Rgba, l: Level, roi: Box, nnf: Int32Array) {
  const { w, h, rgb, hole } = l;
  const c = new Float32Array(w * h * 3);
  const known = new Uint8Array(w * h);
  for (let y = 0; y < h; y++) {
    for (let x = 0; x < w; x++) {
      const i = y * w + x;
      if (hole[i]) continue;
      const edge = (x > 0 && hole[i - 1]) || (x < w - 1 && hole[i + 1]) || (y > 0 && hole[i - w]) || (y < h - 1 && hole[i + w]);
      if (!edge || nnf[i] < 0) continue;
      const s = nnf[i];
      const g = ((y + roi.y0) * img.w + x + roi.x0) * 4;
      known[i] = 1;
      for (let k = 0; k < 3; k++) c[i * 3 + k] = Math.max(-30, Math.min(30, img.data[g + k] - rgb[s * 3 + k]));
    }
  }
  membrane(c, hole, known, w, h);
  for (let i = 0; i < w * h; i++) if (hole[i]) for (let k = 0; k < 3; k++) rgb[i * 3 + k] = Math.max(0, Math.min(255, rgb[i * 3 + k] + c[i * 3 + k]));
}

/**
 * پیکسل‌های داخلِ `hole` را از بیرونش پر می‌کند و تصویرِ تازه برمی‌گرداند (ورودی دست‌نخورده).
 * `exclude`: جاهایی که نباید منبع باشند (مثلاً خودِ شیئی که جابه‌جا شده). پیکسل‌های شفافِ عکس هم منبع نیستند.
 */
export function inpaint(img: Rgba, hole: Mask, exclude?: Mask | null, seed = 7): Rgba {
  const out: Rgba = { w: img.w, h: img.h, data: img.data.slice() };
  const hb = maskBounds(hole, 128);
  if (!hb) return out;
  const size = Math.max(hb.x1 - hb.x0, hb.y1 - hb.y0);
  const roi: Box = growBox(hb, Math.max(48, size * 0.9), img.w, img.h);
  const w = roi.x1 - roi.x0;
  const h = roi.y1 - roi.y0;
  const base: Level = { w, h, rgb: new Float32Array(w * h * 3), hole: new Uint8Array(w * h), bad: new Uint8Array(w * h) };
  let holeN = 0;
  for (let y = 0; y < h; y++) {
    for (let x = 0; x < w; x++) {
      const s = (y + roi.y0) * img.w + x + roi.x0;
      const i = y * w + x;
      base.rgb[i * 3] = img.data[s * 4];
      base.rgb[i * 3 + 1] = img.data[s * 4 + 1];
      base.rgb[i * 3 + 2] = img.data[s * 4 + 2];
      base.hole[i] = hole.data[s] > 127 ? 1 : 0;
      base.bad[i] = (exclude && exclude.data[s] > 127) || img.data[s * 4 + 3] < 128 ? 1 : 0;
      holeN += base.hole[i];
    }
  }
  const pyr: Level[] = [base];
  while (pyr.length < 7) {
    const top = pyr[pyr.length - 1];
    if (Math.min(top.w, top.h) < 28) break;
    const nx = half(top);
    if (!validSources(nx).list.length) break;
    pyr.push(nx);
  }
  const rand = rng(seed);
  let prev: { l: Level; nnf: Int32Array } | null = null;
  for (let k = pyr.length - 1; k >= 0; k--) {
    const l = pyr[k];
    const nnf = new Int32Array(l.w * l.h).fill(-1);
    const targets = targetsOf(l);
    if (!prev) onionFill(l);
    else {
      // نقشهٔ مقیاسِ قبل دو برابر می‌شود و حفره با همان منبع‌ها بازسازی می‌شود (بافت تیز می‌ماند)
      const src = validSources(l);
      const cost = new Float32Array(l.w * l.h);
      for (const t of targets) {
        const x = t % l.w;
        const y = (t / l.w) | 0;
        const px = Math.min(prev.l.w - 1, x >> 1);
        const py = Math.min(prev.l.h - 1, y >> 1);
        const ps = prev.nnf[py * prev.l.w + px];
        let s = -1;
        if (ps >= 0) {
          const sx = Math.min(l.w - 1, (ps % prev.l.w) * 2 + (x & 1));
          const sy = Math.min(l.h - 1, ((ps / prev.l.w) | 0) * 2 + (y & 1));
          s = sy * l.w + sx;
        }
        nnf[t] = s >= 0 && src.ok[s] ? s : src.list.length ? src.list[(rand() * src.list.length) | 0] : -1;
        cost[t] = 0;
      }
      if (src.list.length) vote(l, nnf, targets, cost, false, confidence(l));
    }
    // حفره‌های خیلی بزرگ: در مقیاسِ آخر فقط یک دور تا مرورگر گیر نکند
    const ems = k === 0 ? (holeN > 90000 ? 1 : holeN > 35000 ? 2 : 3) : k === pyr.length - 1 ? 16 : k === 1 ? 4 : 7;
    solveLevel(l, nnf, targets, ems, rand, k === 0);
    prev = { l, nnf };
  }
  seamFix(img, base, roi, prev!.nnf);
  for (let y = 0; y < h; y++) {
    for (let x = 0; x < w; x++) {
      const i = y * w + x;
      if (!base.hole[i]) continue;
      const s = (y + roi.y0) * img.w + x + roi.x0;
      out.data[s * 4] = base.rgb[i * 3];
      out.data[s * 4 + 1] = base.rgb[i * 3 + 1];
      out.data[s * 4 + 2] = base.rgb[i * 3 + 2];
      out.data[s * 4 + 3] = 255;
    }
  }
  return out;
}
