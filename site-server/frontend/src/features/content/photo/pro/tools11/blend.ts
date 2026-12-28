/**
 * وصله و جابه‌جایی (دورِ ۱۱): چسباندنِ بی‌درز. اختلافِ رنگِ «مقصد − منبع» روی لبهٔ ناحیه اندازه گرفته و نرم به داخل پخش می‌شود
 * (معادلهٔ لاپلاس)، پس بافتِ منبع می‌ماند ولی نور و رنگ با دور و برِ مقصد یکی می‌شود.
 */
import { Mask, Rgba, dilate, feather, growBox, maskBounds, maskOf } from "./img";
import { inpaint } from "./inpaint";
import { membrane } from "./membrane";

export { membrane };

/**
 * پیکسل‌های `src` (جابه‌جا به‌اندازهٔ sx,sy: مقصدِ (x,y) از منبعِ (x+sx, y+sy)) را داخلِ `region` می‌چسباند.
 * `adapt` از ۰ (کپیِ خام) تا ۱ (کاملاً هم‌رنگِ مقصد). تصویرِ تازه برمی‌گرداند.
 */
export function seamlessClone(dst: Rgba, src: Rgba, region: Mask, sx: number, sy: number, adapt = 1, limit = 255): Rgba {
  const out: Rgba = { w: dst.w, h: dst.h, data: dst.data.slice() };
  const b0 = maskBounds(region, 8);
  if (!b0) return out;
  const b = growBox(b0, 3, dst.w, dst.h);
  const w = b.x1 - b.x0;
  const h = b.y1 - b.y0;
  const c = new Float32Array(w * h * 3);
  const inside = new Uint8Array(w * h);
  const known = new Uint8Array(w * h);
  const sIdx = (x: number, y: number) => (Math.min(src.h - 1, Math.max(0, y + sy)) * src.w + Math.min(src.w - 1, Math.max(0, x + sx))) * 4;
  for (let y = 0; y < h; y++) {
    for (let x = 0; x < w; x++) {
      const gx = x + b.x0;
      const gy = y + b.y0;
      const i = y * w + x;
      const g = gy * dst.w + gx;
      if (region.data[g] > 127) {
        inside[i] = 1;
        continue;
      }
      if (dst.data[g * 4 + 3] < 128) continue;
      known[i] = 1;
      const s = sIdx(gx, gy);
      for (let k = 0; k < 3; k++) c[i * 3 + k] = Math.max(-limit, Math.min(limit, dst.data[g * 4 + k] - src.data[s + k]));
    }
  }
  if (adapt > 0) membrane(c, inside, known, w, h);
  for (let y = 0; y < h; y++) {
    for (let x = 0; x < w; x++) {
      const gx = x + b.x0;
      const gy = y + b.y0;
      const g = gy * dst.w + gx;
      const a = region.data[g] / 255;
      if (a <= 0) continue;
      const s = sIdx(gx, gy);
      const i = y * w + x;
      for (let k = 0; k < 3; k++) {
        const v = src.data[s + k] + (inside[i] ? c[i * 3 + k] * adapt : 0);
        out.data[g * 4 + k] = dst.data[g * 4 + k] * (1 - a) + Math.max(0, Math.min(255, v)) * a;
      }
      out.data[g * 4 + 3] = Math.max(dst.data[g * 4 + 3], src.data[s + 3] * a);
    }
  }
  return out;
}

/** خروجیِ ابزارها: تصویرِ کامل + ماسکِ پیکسل‌هایی که عوض شده‌اند (فقط همین‌ها روی لایهٔ نقاشی می‌نشینند) */
export type Edit = { image: Rgba; changed: Mask };

const hard = (m: Mask): Mask => ({ w: m.w, h: m.h, data: m.data.map((v) => (v > 127 ? 255 : 0)) });
const shift = (m: Mask, dx: number, dy: number): Mask => {
  const out = maskOf(m.w, m.h);
  for (let y = 0; y < m.h; y++) {
    const sy = y - dy;
    if (sy < 0 || sy >= m.h) continue;
    for (let x = 0; x < m.w; x++) {
      const sx = x - dx;
      if (sx >= 0 && sx < m.w) out.data[y * m.w + x] = m.data[sy * m.w + sx];
    }
  }
  return out;
};

/**
 * ابزارِ وصله: (dx,dy) = جابه‌جاییِ کشیدنِ انتخاب.
 * mode «source»: انتخاب دورِ عیب است و به جای سالم کشیده شده ⇒ عیب با بافتِ آن‌جا پوشانده می‌شود.
 * mode «destination»: انتخاب دورِ تکهٔ خوب است و به مقصد کشیده شده ⇒ تکه آن‌جا چسبانده می‌شود.
 */
export function patchRegion(img: Rgba, sel: Mask, dx: number, dy: number, mode: "source" | "destination", adapt = 1): Edit {
  const base = hard(sel);
  const target = mode === "source" ? base : shift(base, dx, dy);
  const grown = dilate(target, 2);
  const sx = mode === "source" ? dx : -dx;
  const sy = mode === "source" ? dy : -dy;
  const image = seamlessClone(img, img, grown, sx, sy, adapt, 90);
  return { image, changed: dilate(grown, 1) };
}

/**
 * جابه‌جاییِ آگاه از محتوا: شیءِ داخلِ انتخاب به (dx,dy) می‌رود. حالتِ «move» جای خالی را از دور و بر پر می‌کند؛
 * حالتِ «extend» (تکثیر) جای اصلی را دست نمی‌زند. `adapt` = تطبیقِ رنگِ لبه با جای تازه.
 */
export function contentAwareMove(img: Rgba, sel: Mask, dx: number, dy: number, mode: "move" | "extend", adapt = 0.8): Edit {
  const base = hard(sel);
  // کمی بزرگ‌تر از انتخاب تا هاله و خطِ روشنِ لبهٔ شیء جا نماند
  const grown = dilate(base, Math.max(3, Math.round(Math.max(img.w, img.h) * 0.006)));
  let under = img;
  const changed = maskOf(img.w, img.h);
  const moved = shift(grown, dx, dy);
  if (mode === "move") {
    // جای تازهٔ شیء منبعِ پرکردن نیست، ولی خودِ شیءِ قدیمی هم نیست (حفره است)
    under = inpaint(img, grown, null);
    changed.data.set(grown.data);
  }
  const soft = feather(moved, 2);
  // اختلافِ خیلی بزرگِ لبه (مثلاً پنجرهٔ روشن پشتِ جای تازه) روی خودِ شیء پخش نشود
  const image = seamlessClone(under, img, soft, -dx, -dy, adapt, 24);
  for (let i = 0; i < changed.data.length; i++) if (soft.data[i] > 0) changed.data[i] = 255;
  return { image, changed: dilate(changed, 1) };
}

/** پیکسل‌های عوض‌شده ⇒ تصویرِ شفافی که فقط همان‌ها را دارد (برای لایهٔ نقاشی)، با لبهٔ نرم */
export function editToOverlay(e: Edit): Rgba {
  const a = feather(e.changed, 1);
  const out: Rgba = { w: e.image.w, h: e.image.h, data: new Uint8ClampedArray(e.image.data.length) };
  for (let i = 0; i < a.data.length; i++) {
    if (!a.data[i]) continue;
    out.data[i * 4] = e.image.data[i * 4];
    out.data[i * 4 + 1] = e.image.data[i * 4 + 1];
    out.data[i * 4 + 2] = e.image.data[i * 4 + 2];
    out.data[i * 4 + 3] = Math.min(a.data[i], e.image.data[i * 4 + 3]);
  }
  return out;
}
