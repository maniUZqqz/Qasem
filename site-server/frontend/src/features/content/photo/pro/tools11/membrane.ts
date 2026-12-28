/** حل‌کنندهٔ مشترکِ «غشا» (معادلهٔ لاپلاس) برای وصله، جابه‌جایی و درزگیریِ پرکردن. */
/** حلِ Δc = 0 درونِ `inside` با مقدارهای معلومِ بیرون؛ چندمقیاسی تا سریع همگرا شود. c: سه کانال */
export function membrane(c: Float32Array, inside: Uint8Array, known: Uint8Array, w: number, h: number): void {
  if (w > 8 && h > 8) {
    const cw = (w + 1) >> 1;
    const ch = (h + 1) >> 1;
    const cc = new Float32Array(cw * ch * 3);
    const ci = new Uint8Array(cw * ch);
    const ck = new Uint8Array(cw * ch);
    for (let y = 0; y < ch; y++) {
      for (let x = 0; x < cw; x++) {
        let n = 0;
        let inn = 0;
        const o = y * cw + x;
        for (let dy = 0; dy < 2; dy++) {
          for (let dx = 0; dx < 2; dx++) {
            const i = Math.min(h - 1, y * 2 + dy) * w + Math.min(w - 1, x * 2 + dx);
            if (inside[i]) inn++;
            else if (known[i]) {
              for (let k = 0; k < 3; k++) cc[o * 3 + k] += c[i * 3 + k];
              n++;
            }
          }
        }
        if (n) {
          for (let k = 0; k < 3; k++) cc[o * 3 + k] /= n;
          ck[o] = 1;
        } else ci[o] = inn ? 1 : 0;
      }
    }
    membrane(cc, ci, ck, cw, ch);
    for (let y = 0; y < h; y++) {
      for (let x = 0; x < w; x++) {
        const i = y * w + x;
        if (!inside[i]) continue;
        const o = (y >> 1) * cw + (x >> 1);
        for (let k = 0; k < 3; k++) c[i * 3 + k] = cc[o * 3 + k];
      }
    }
  }
  const cells: number[] = [];
  for (let i = 0; i < w * h; i++) if (inside[i]) cells.push(i);
  const iters = w <= 8 || h <= 8 ? 80 : 40;
  for (let it = 0; it < iters; it++) {
    for (const i of cells) {
      const x = i % w;
      const y = (i / w) | 0;
      let n = 0;
      let r = 0;
      let g = 0;
      let b = 0;
      for (let d = 0; d < 4; d++) {
        const xx = x + (d === 0 ? -1 : d === 1 ? 1 : 0);
        const yy = y + (d === 2 ? -1 : d === 3 ? 1 : 0);
        if (xx < 0 || yy < 0 || xx >= w || yy >= h) continue;
        const j = yy * w + xx;
        if (!inside[j] && !known[j]) continue;
        r += c[j * 3];
        g += c[j * 3 + 1];
        b += c[j * 3 + 2];
        n++;
      }
      if (!n) continue;
      const k = 1.6; // SOR
      c[i * 3] += k * (r / n - c[i * 3]);
      c[i * 3 + 1] += k * (g / n - c[i * 3 + 1]);
      c[i * 3 + 2] += k * (b / n - c[i * 3 + 2]);
    }
  }
}

