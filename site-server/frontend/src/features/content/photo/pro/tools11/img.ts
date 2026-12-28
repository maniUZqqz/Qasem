/**
 * تصویرِ خامِ RGBA و کارهای کوچکِ مشترکِ ابزارهای تازه (دورِ ۱۱).
 * هیچ‌چیزِ DOM/React اینجا نیست تا الگوریتم‌ها در Node آزموده شوند.
 */
export type Rgba = { data: Uint8ClampedArray; w: number; h: number };
/** ماسک: ۰ = بیرون، ۲۵۵ = کاملاً داخل */
export type Mask = { data: Uint8Array; w: number; h: number };
export type Box = { x0: number; y0: number; x1: number; y1: number };

export const rgba = (w: number, h: number): Rgba => ({ data: new Uint8ClampedArray(w * h * 4), w, h });
export const maskOf = (w: number, h: number): Mask => ({ data: new Uint8Array(w * h), w, h });

/** کادرِ محیطیِ پیکسل‌های ماسک (x1/y1 بیرون از کادر)؛ ماسکِ خالی ⇒ null */
export function maskBounds(m: Mask, th = 1): Box | null {
  let x0 = m.w;
  let y0 = m.h;
  let x1 = 0;
  let y1 = 0;
  for (let y = 0; y < m.h; y++) {
    for (let x = 0; x < m.w; x++) {
      if (m.data[y * m.w + x] < th) continue;
      if (x < x0) x0 = x;
      if (x >= x1) x1 = x + 1;
      if (y < y0) y0 = y;
      if (y >= y1) y1 = y + 1;
    }
  }
  return x1 > x0 && y1 > y0 ? { x0, y0, x1, y1 } : null;
}

export const growBox = (b: Box, pad: number, w: number, h: number): Box => ({
  x0: Math.max(0, Math.floor(b.x0 - pad)), y0: Math.max(0, Math.floor(b.y0 - pad)), x1: Math.min(w, Math.ceil(b.x1 + pad)), y1: Math.min(h, Math.ceil(b.y1 + pad)),
});

/** گسترشِ دودوییِ ماسک به اندازهٔ r پیکسل (مربعی، دو گذرِ جدا) */
export function dilate(m: Mask, r: number): Mask {
  const { w, h } = m;
  if (r <= 0) return { w, h, data: m.data.slice() };
  const pass = (src: Uint8Array, stride: number, step: number, lines: number, len: number) => {
    const out = new Uint8Array(src.length);
    for (let l = 0; l < lines; l++) {
      const base = l * stride;
      let last = -1e9;
      for (let i = 0; i < len; i++) {
        if (src[base + i * step] > 127) last = i;
        if (i - last <= r) out[base + i * step] = 255;
      }
      last = 1e9;
      for (let i = len - 1; i >= 0; i--) {
        if (src[base + i * step] > 127) last = i;
        if (last - i <= r) out[base + i * step] = 255;
      }
    }
    return out;
  };
  const a = pass(m.data, w, 1, h, w);
  return { w, h, data: pass(a, 1, w, w, h) };
}

/** نرمیِ لبهٔ ماسک: میانگینِ جعبه‌ای با شعاعِ r */
export function feather(m: Mask, r: number): Mask {
  const { w, h } = m;
  r = Math.round(r);
  if (r <= 0) return { w, h, data: m.data.slice() };
  const tmp = new Float32Array(w * h);
  const out = new Uint8Array(w * h);
  const n = 2 * r + 1;
  for (let y = 0; y < h; y++) {
    let s = 0;
    for (let i = -r; i <= r; i++) s += m.data[y * w + Math.min(w - 1, Math.max(0, i))];
    for (let x = 0; x < w; x++) {
      tmp[y * w + x] = s / n;
      s += m.data[y * w + Math.min(w - 1, x + r + 1)] - m.data[y * w + Math.max(0, x - r)];
    }
  }
  for (let x = 0; x < w; x++) {
    let s = 0;
    for (let i = -r; i <= r; i++) s += tmp[Math.min(h - 1, Math.max(0, i)) * w + x];
    for (let y = 0; y < h; y++) {
      out[y * w + x] = Math.round(s / n);
      s += tmp[Math.min(h - 1, y + r + 1) * w + x] - tmp[Math.max(0, y - r) * w + x];
    }
  }
  return { w, h, data: out };
}

/** ماسک از کانالِ قرمز/آلفای یک تصویر (بومِ انتخاب: سفیدِ مات = انتخاب) */
export function maskFromRgba(img: Rgba): Mask {
  const m = maskOf(img.w, img.h);
  for (let i = 0; i < m.data.length; i++) m.data[i] = Math.round((img.data[i * 4] * img.data[i * 4 + 3]) / 255);
  return m;
}
