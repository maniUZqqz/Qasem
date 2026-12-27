import { random } from "remotion";
import type { Pal } from "./types";

/** palette name ("accent") or a literal colour ("#fff", "rgba(...)", "transparent") -> CSS colour */
export function col(pal: Pal, name: string | undefined, fallback = "#000"): string {
  if (!name) return fallback;
  return (pal as any)[name] ?? name;
}

export function hex2rgb(h: string): [number, number, number] {
  let s = (h || "").trim();
  if (s.startsWith("rgb")) {
    const m = s.match(/[\d.]+/g) || ["0", "0", "0"];
    return [Number(m[0]), Number(m[1]), Number(m[2])];
  }
  s = s.replace("#", "");
  if (s.length === 3) s = s.split("").map((c) => c + c).join("");
  const n = parseInt(s.slice(0, 6) || "0", 16);
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
}

export function rgba(h: string, a: number): string {
  const [r, g, b] = hex2rgb(h);
  return `rgba(${r},${g},${b},${a})`;
}

export function toHex(r: number, g: number, b: number): string {
  const c = (v: number) => Math.max(0, Math.min(255, Math.round(v))).toString(16).padStart(2, "0");
  return `#${c(r)}${c(g)}${c(b)}`;
}

export function mix(a: string, b: string, t: number): string {
  const x = hex2rgb(a), y = hex2rgb(b);
  return toHex(x[0] + (y[0] - x[0]) * t, x[1] + (y[1] - x[1]) * t, x[2] + (y[2] - x[2]) * t);
}

export function lum(h: string): number {
  const [r, g, b] = hex2rgb(h).map((v) => {
    const s = v / 255;
    return s <= 0.03928 ? s / 12.92 : Math.pow((s + 0.055) / 1.055, 2.4);
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

export function contrast(a: string, b: string): number {
  const la = lum(a), lb = lum(b);
  return (Math.max(la, lb) + 0.05) / (Math.min(la, lb) + 0.05);
}

/** readable text colour on a background */
export function onColor(bg: string, light = "#ffffff", dark = "#111111"): string {
  // the light colour keeps its place wherever it reads (contrast >= 3, the WCAG floor for large/bold text); on a mid-tone background (coral, amber,
  // mid green) where the light colour would be hard to read, the dark one is used instead of a pale label that the quality check flags
  if (lum(bg) > 0.42) return dark;
  return contrast(light, bg) >= 3 || contrast(dark, bg) <= contrast(light, bg) ? light : dark;
}

export function shade(h: string, t: number): string {
  return t >= 0 ? mix(h, "#ffffff", t) : mix(h, "#000000", -t);
}

export const R = (seed: string | number): number => random(String(seed));

export function pick<T>(arr: T[], seed: string | number): T {
  return arr[Math.floor(R(seed) * arr.length) % arr.length];
}

export function clamp(v: number, a = 0, b = 1): number {
  return Math.max(a, Math.min(b, v));
}

/** may a style set this text in capitals? A web address, a handle and a name with its own capitals («ABAone») are written as they are, never «PANEL.CHAGHER.IR» */
export const canUpper = (s: string): boolean => !/[a-z0-9-]\.[a-z]{2,}|@|:\/\//i.test(s || "") && !/[A-Z]{2,}[a-z]|[a-z][A-Z]/.test(s || "");

export const hasArabic = (s: string): boolean => /[؀-ۿݐ-ݿ]/.test(s || "");

const FA_DIGITS = "۰۱۲۳۴۵۶۷۸۹";
export function toFaDigits(s: string): string {
  return String(s).replace(/[0-9]/g, (d) => FA_DIGITS[Number(d)]);
}
export function toEnDigits(s: string): string {
  return String(s).replace(/[۰-۹]/g, (d) => String(FA_DIGITS.indexOf(d))).replace(/[٠-٩]/g, (d) => String(d.charCodeAt(0) - 0x660));
}

/** Persian digits for Persian text, but never inside a Latin token: «PS2», «3D», «4K», «Chrome 22K», «2.5D» keep their Latin digits
 *  (a Persian ۲ glued to Latin letters is the mixed-digit bug). `en`: force Latin digits everywhere. */
export function fixDigits(s: string, fa: boolean, en: boolean): string {
  if (fa) return String(s).replace(/\S+/g, (tok) => (/[A-Za-z]/.test(tok) ? tok : toFaDigits(tok)));
  return en ? toEnDigits(s) : s;
}

/** The words of a line in groups that must stay on one line: a number and the word it counts («۱۵ توپ», «۳۰ ثانیه», "600 g").
 *
 *  Every word is its own animated box, so a normal no-break space cannot hold them together. In the news motion of 2026-12-27 a row ended with
 *  «رقابت‌ها: ۱۵» and the next line began with «توپ تیمی آسیا». Used by the wrapping measure (fit.tsx) and by the text itself (text.tsx).
 *  The same function is in InstAI (remotion/src/components/util.ts): change both. */
const COUNT = /^[(«"]?[\d۰-۹٠-٩](?:[\d۰-۹٠-٩.,٫٬/:]*[\d۰-۹٠-٩])?[٪%]?$/;
export function glueWords(line: string): string[][] {
  const words = line.split(/[ \t\n]+/).filter(Boolean);
  const out: string[][] = [];
  for (let i = 0; i < words.length; i++) {
    const next = words[i + 1];
    if (next && COUNT.test(words[i]) && /^\p{L}/u.test(next) && words[i].length + next.length <= 14) out.push([words[i], words[++i]]);
    else out.push([words[i]]);
  }
  return out;
}

export function fmtNumber(n: number, fa: boolean, decimals = 0): string {
  const fixed = n.toFixed(decimals);
  const [ip, dp] = fixed.split(".");
  const grouped = ip.replace(/\B(?=(\d{3})+(?!\d))/g, fa ? "٬" : ",");
  const out = dp ? grouped + (fa ? "٫" : ".") + dp : grouped;
  return fa ? toFaDigits(out) : out;
}

/** font size that keeps a long line inside the frame: base for <= ok chars, shrinking above */
export function fitSize(text: string, base: number, ok: number, min = 0.55): number {
  const len = Array.from(text || "").length;
  if (len <= ok) return base;
  return base * Math.max(min, Math.sqrt(ok / len));
}

/** Moves a floating decoration out of the text area to the border of the frame, in the direction it already had.
 *
 *  Text of every scene lives in a rounded box around the middle (90 % of the width; from 72 % above to 60 % below the centre, because the lower
 *  part of a reel is under the platform's buttons). A decoration in the ink colour behind ink text made words unreadable («برای چه کسی» lost its
 *  «چه», motion 91, 2026-12-26). `on` = false (style parameter avoid: false) leaves the point where it is. */
export function avoidText(x: number, y: number, W: number, H: number, on: boolean): [number, number] {
  if (!on) return [x, y];
  let dx = (x - W / 2) / (W / 2), dy = (y - H / 2) / (H / 2);
  if (Math.abs(dx) < 0.02 && Math.abs(dy) < 0.02) dy = -0.02;                     // exactly in the middle: it has no direction, send it up
  const a = Math.abs(dx) / 0.94, b = Math.abs(dy) / (dy < 0 ? 0.76 : 0.64);
  const r = Math.pow(Math.pow(a, 6) + Math.pow(b, 6), 1 / 6);                      // superellipse: nearly a rectangle, so the corners are kept free too
  if (r >= 1) return [x, y];
  dx /= r;
  dy /= r;
  return [clamp(W / 2 + dx * (W / 2), 0, W), clamp(H / 2 + dy * (H / 2), 0, H)];
}

export function lerp(a: number, b: number, t: number): number {
  return a + (b - a) * t;
}

/** the candidate colour with the best contrast on `bg` */
export function bestText(bg: string, cands: string[]): string {
  // the first candidate that is comfortably readable (style colours come first); else the best contrast
  let best = cands[0], bc = 0;
  for (const c of cands) {
    if (!/^#|^rgb/.test(c)) continue;
    const k = contrast(c, bg);
    if (k >= 4.5) return c;
    if (k > bc) { best = c; bc = k; }
  }
  return best;
}
