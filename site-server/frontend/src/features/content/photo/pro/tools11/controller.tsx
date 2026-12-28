/**
 * کنترل‌کنندهٔ ابزارهای تازهٔ روی بوم (دورِ ۱۱): کمندِ چندضلعی و مغناطیسی، وصله، جابه‌جاییِ آگاه از محتوا، جایگزینیِ رنگ،
 * قلمِ آزاد، نمونه‌گیرِ رنگ، چرخشِ نما و خط‌های راهنما. Stage رویدادهای موس/لمس را به آن می‌دهد و فضای کار کارِ نهایی را
 * (انتخاب، لایهٔ تازه، تاریخچه) از راهِ `env` انجام می‌دهد.
 */
import type { Geo } from "../geo";
import type { PenPath } from "../pen";
import type { Selection, ToolId, ToolOpts } from "../session";
import type { ProState, Pt2 } from "../types";
import { hexRgb, selectionMask, type PaintStore } from "../paint";
import { replaceDab } from "./colorReplace";
import { freehandPath } from "./freehand";
import { Mask, Rgba, maskBounds, maskFromRgba } from "./img";
import { runEditAsync } from "./jobs";
import { Sample, addGuide, nearGuide, sampleAt } from "./layerTools";
import { EdgeMap, MagneticDraft, P, edgeMap } from "./magnetic";

export const TOOLS11 = new Set<ToolId>(["polylasso", "maglasso", "patch", "camove", "creplace", "freepen", "sampler", "rotateview"]);
export const RULER = 20;

export type Env = {
  tool: ToolId;
  opts: ToolOpts;
  setOpts: (p: Partial<ToolOpts>) => void;
  selection: Selection;
  onSelection: () => void;
  pen: PenPath;
  onPen: () => void;
  paints: PaintStore;
  ensurePaint: () => { layerId: string; paintId: string } | null;
  commitPaint: (layerId: string, paintId: string, label: string) => void;
  /** تصویرِ شفافِ هم‌اندازهٔ بوم ⇒ یک لایهٔ نقاشیِ تازه (یک گامِ تاریخچه) */
  commitOverlay: (img: Rgba, label: string) => void;
  /** ترکیبِ فعلیِ همهٔ لایه‌ها (اندازهٔ بومِ کاری) */
  read: () => Rgba | null;
  state: ProState;
  live: (fn: (s: ProState) => ProState) => void;
  end: (label: string) => void;
  status: (s: string) => void;
  setBusy: (s: string) => void;
  error: (s: string) => void;
  /** خط‌کش روشن است؟ */
  rulers: boolean;
  /** راهنمای پنهان گرفته نمی‌شود */
  guidesShown: boolean;
  bump: () => void;
};

export type Ctx = {
  sx: number;
  sy: number;
  pt: Pt2;
  geo: Geo;
  box: { w: number; h: number };
  shift: boolean;
  alt: boolean;
  touch: boolean;
};

type SelMode = "new" | "add" | "sub";
type Gesture =
  | { k: "lassofree"; pts: P[]; mode: SelMode }
  | { k: "float"; p0: P; dx: number; dy: number }
  | { k: "mag"; moved: boolean; p0: P }
  | { k: "freepen"; pts: P[] }
  | { k: "cr"; layerId: string; paintId: string; src: Rgba; base: Uint8ClampedArray; out: ImageData; cover: Float32Array; sample: [number, number, number]; last: P; clip: Uint8Array | null; k2: number }
  | { k: "rot"; a0: number; r0: number }
  | { k: "guide"; axis: "x" | "y"; i: number };

export class Tools11 {
  env!: Env;
  g: Gesture | null = null;
  mag: MagneticDraft | null = null;
  private edges: { state: ProState; map: EdgeMap } | null = null;
  poly: P[] = [];
  polyCur: P | null = null;
  private mode: SelMode = "new";
  /** جای واقعیِ اولین لمس (پیش از چسبیدن) تا بستنِ مسیر همان‌جایی باشد که کاربر انتظار دارد */
  private magStart: P = [0, 0];
  private lastDown = { t: 0, x: 0, y: 0 };
  samples: { x: number; y: number; s: Sample }[] = [];
  hover: Sample | null = null;
  private cache: Rgba | null = null;
  private cacheState: ProState | null = null;
  /** تصویرِ شناورِ وصله/جابه‌جایی برای پیش‌نمایش */
  float: { img: HTMLCanvasElement; cut: HTMLCanvasElement; outline: HTMLCanvasElement } | null = null;
  busy = false;
  cursor: [number, number] | null = null;

  /** ابزار عوض شد ⇒ کارِ نیمه‌تمام پاک شود */
  reset(): void {
    this.g = null;
    this.mag = null;
    this.poly = [];
    this.polyCur = null;
    this.float = null;
    this.cache = null;
    this.hover = null;
    this.env?.bump();
  }

  get drawing(): boolean {
    return !!this.mag?.active || this.poly.length > 0;
  }

  // ───────────────────────── کمکی‌ها
  private size(): { w: number; h: number } {
    return { w: this.env.selection.w, h: this.env.selection.h };
  }
  private px(c: Ctx): P {
    const { w, h } = this.size();
    return [c.pt[0] * w, c.pt[1] * h];
  }
  /** چند پیکسلِ بوم برابرِ n پیکسلِ صفحه است */
  private canvasPx(c: Ctx, n: number): number {
    const { w } = this.size();
    return (n * w) / Math.max(1, c.geo.Wo * c.geo.s);
  }
  private inDoc(c: Ctx): boolean {
    return c.pt[0] >= 0 && c.pt[1] >= 0 && c.pt[0] <= 1 && c.pt[1] <= 1;
  }
  private dbl(c: Ctx): boolean {
    const now = Date.now();
    const hit = now - this.lastDown.t < 350 && Math.hypot(c.sx - this.lastDown.x, c.sy - this.lastDown.y) < 10;
    this.lastDown = { t: now, x: c.sx, y: c.sy };
    return hit;
  }
  /** این نقطه مسیرِ مغناطیسی را می‌بندد؟ (نزدیکِ لنگرِ اول یا جای لمسِ اول) */
  private closes(c: Ctx, p: P): boolean {
    const m = this.mag;
    if (!m || m.anchors.length < 3) return false;
    const r = this.canvasPx(c, c.touch ? 24 : 10);
    return m.nearStart(p, r) || Math.hypot(p[0] - this.magStart[0], p[1] - this.magStart[1]) <= r;
  }
  private selMode(c: Ctx): SelMode {
    return c.alt ? "sub" : c.shift ? "add" : "new";
  }
  private selectPolygon(pts: P[], mode: SelMode): void {
    const env = this.env;
    env.selection.paint((x) => {
      pts.forEach((q, i) => (i ? x.lineTo(q[0], q[1]) : x.moveTo(q[0], q[1])));
      x.closePath();
    }, mode === "new" || !env.selection.active ? (mode === "sub" ? "sub" : "new") : mode);
    if (env.opts.feather >= 0.5) env.selection.feather(env.opts.feather);
    env.onSelection();
  }
  selectionMask(): Mask | null {
    const s = this.env.selection;
    if (!s.canvas) return null;
    const d = s.canvas.getContext("2d", { willReadFrequently: true })!.getImageData(0, 0, s.canvas.width, s.canvas.height);
    const m = maskFromRgba({ data: d.data, w: d.width, h: d.height });
    return maskBounds(m, 128) ? m : null;
  }

  // ───────────────────────── رویدادها
  /** برمی‌گرداند: "drag" (ادامهٔ کشیدن)، "done" (تمام شد) یا null (مالِ این کنترل‌کننده نیست) */
  down(c: Ctx): "drag" | "done" | null {
    const env = this.env;
    // خط‌کش و راهنماها
    if (env.rulers && env.opts.viewRot === 0 && (c.sy < RULER || c.sx < RULER)) {
      const axis: "x" | "y" = c.sy < RULER ? "y" : "x";
      const v = axis === "x" ? c.pt[0] : c.pt[1];
      const list = [...(env.state.guides?.[axis] ?? []), v];
      env.live((s) => ({ ...s, guides: { x: [...(s.guides?.x ?? [])], y: [...(s.guides?.y ?? [])], [axis]: list } }));
      this.g = { k: "guide", axis, i: list.length - 1 };
      return "drag";
    }
    if (env.tool === "move" && env.guidesShown && env.state.guides) {
      for (const axis of ["x", "y"] as const) {
        const v = axis === "x" ? c.pt[0] : c.pt[1];
        const span = axis === "x" ? c.geo.Wo : c.geo.Ho;
        const i = nearGuide(env.state.guides[axis], v, (c.touch ? 12 : 5) / (c.geo.s * span));
        if (i >= 0) {
          this.g = { k: "guide", axis, i };
          return "drag";
        }
      }
    }
    if (!TOOLS11.has(env.tool)) return null;
    if (this.busy) return "done";
    switch (env.tool) {
      case "rotateview": {
        if (this.dbl(c)) {
          env.setOpts({ viewRot: 0 });
          return "done";
        }
        this.g = { k: "rot", a0: Math.atan2(c.sy - c.box.h / 2, c.sx - c.box.w / 2), r0: env.opts.viewRot };
        return "drag";
      }
      case "polylasso": {
        const p = this.px(c);
        const close = this.dbl(c) || (this.poly.length >= 3 && Math.hypot(p[0] - this.poly[0][0], p[1] - this.poly[0][1]) <= this.canvasPx(c, 10));
        if (close && this.poly.length >= 3) {
          this.finishLasso();
          return "done";
        }
        if (!this.poly.length) this.mode = this.selMode(c);
        this.poly.push(p);
        this.polyCur = p;
        env.status("کلیک: نقطهٔ بعدی · کلیک روی نقطهٔ اول یا دوبار کلیک: بستن · Backspace: برداشتنِ آخرین");
        env.bump();
        return "done";
      }
      case "maglasso": {
        const p = this.px(c);
        const twice = this.dbl(c);
        if (!this.mag?.active) {
          const img = env.read();
          if (!img) return "done";
          if (this.edges?.state !== env.state || this.edges.map.w !== img.w) this.edges = { state: env.state, map: edgeMap(img) };
          this.mag = new MagneticDraft(this.edges.map);
          this.mode = this.selMode(c);
          this.magStart = p;
        }
        const m = this.mag;
        m.snap = Math.max(2, Math.round(this.canvasPx(c, env.opts.magWidth * (c.touch ? 1.2 : 1))));
        m.spacing = Math.max(20, Math.round(this.canvasPx(c, 70)));
        m.radius = Math.max(80, Math.min(220, Math.round(this.canvasPx(c, 160))));
        if (m.active && (this.closes(c, p) || (twice && m.anchors.length >= 2))) {
          this.finishLasso();
          return "done";
        }
        m.click(p);
        this.g = { k: "mag", moved: false, p0: p };
        env.status("دورِ شیء بروید؛ خط به لبه می‌چسبد. کلیک: ثابت‌کردنِ نقطه · کلیک روی نقطهٔ اول: بستن · Backspace: برگشتِ یک نقطه");
        env.bump();
        return "drag";
      }
      case "patch":
      case "camove": {
        const p = this.px(c);
        const mask = this.selectionMask();
        const { w, h } = this.size();
        const ix = Math.round(p[0]);
        const iy = Math.round(p[1]);
        const inside = !!mask && ix >= 0 && iy >= 0 && ix < w && iy < h && mask.data[iy * w + ix] > 127;
        if (inside && !c.shift && !c.alt) {
          this.startFloat(mask!);
          this.g = { k: "float", p0: p, dx: 0, dy: 0 };
          env.bump();
          return "drag";
        }
        this.g = { k: "lassofree", pts: [p], mode: this.selMode(c) };
        env.bump();
        return "drag";
      }
      case "freepen": {
        if (!this.inDoc(c)) return "done";
        env.pen.clear();
        this.g = { k: "freepen", pts: [this.px(c)] };
        env.onPen();
        return "drag";
      }
      case "sampler": {
        if (!this.inDoc(c)) return "done";
        const img = (this.cache = env.read());
        if (!img) return "done";
        const near = this.samples.findIndex((s) => Math.hypot((s.x - c.pt[0]) * c.geo.Wo, (s.y - c.pt[1]) * c.geo.Ho) * c.geo.s < 12);
        if (near >= 0) this.samples.splice(near, 1);
        else this.samples = [...this.samples, { x: c.pt[0], y: c.pt[1], s: sampleAt(img, c.pt[0] * img.w, c.pt[1] * img.h) }].slice(-4);
        env.bump();
        return "done";
      }
      case "creplace": {
        if (!this.inDoc(c)) return "done";
        const src = env.read();
        const pl = src && env.ensurePaint();
        if (!src || !pl) return "done";
        const ent = env.paints.get(pl.paintId);
        if (!ent) return "done";
        const cw = ent.canvas.width;
        const ch = ent.canvas.height;
        const x = ent.canvas.getContext("2d", { willReadFrequently: true })!;
        const out = x.getImageData(0, 0, cw, ch);
        const scaled = cw === src.w && ch === src.h ? src : resample(src, cw, ch);
        const p: P = [c.pt[0] * cw, c.pt[1] * ch];
        const s = sampleAt(scaled, p[0], p[1], 2);
        const clip = env.selection.canvas ? selectionMask(env.selection.canvas, cw, ch) : null;
        const g: Gesture = {
          k: "cr", layerId: pl.layerId, paintId: pl.paintId, src: scaled, base: new Uint8ClampedArray(out.data), out, cover: new Float32Array(cw * ch),
          sample: [s.r, s.g, s.b], last: p, clip, k2: cw,
        };
        this.g = g;
        this.dabs(g, p, p);
        return "drag";
      }
      default:
        return null;
    }
  }

  private dabs(g: Extract<Gesture, { k: "cr" }>, a: P, b: P): void {
    const env = this.env;
    const o = env.opts;
    const r = Math.max(1, o.size * g.k2);
    const n = Math.max(1, Math.ceil(Math.hypot(b[0] - a[0], b[1] - a[1]) / Math.max(1, r / 4)));
    const out: Rgba = { data: g.out.data, w: g.out.width, h: g.out.height };
    for (let i = 0; i <= n; i++) {
      replaceDab(g.src, out, g.cover, g.base, a[0] + ((b[0] - a[0]) * i) / n, a[1] + ((b[1] - a[1]) * i) / n, r, o.hardness, g.sample, hexRgb(o.color), o.crTol, o.crMode, o.flow, g.clip);
    }
    const ent = env.paints.get(g.paintId);
    if (!ent) return;
    const x0 = Math.max(0, Math.floor(Math.min(a[0], b[0]) - r - 1));
    const y0 = Math.max(0, Math.floor(Math.min(a[1], b[1]) - r - 1));
    const x1 = Math.min(out.w, Math.ceil(Math.max(a[0], b[0]) + r + 2));
    const y1 = Math.min(out.h, Math.ceil(Math.max(a[1], b[1]) + r + 2));
    ent.canvas.getContext("2d", { willReadFrequently: true })!.putImageData(g.out, 0, 0, x0, y0, Math.max(1, x1 - x0), Math.max(1, y1 - y0));
    env.paints.touch(g.paintId);
  }

  private startFloat(mask: Mask): void {
    const img = this.env.read();
    if (!img) return;
    const make = () => {
      const cv = document.createElement("canvas");
      cv.width = img.w;
      cv.height = img.h;
      return cv;
    };
    const full = make();
    full.getContext("2d")!.putImageData(new ImageData(new Uint8ClampedArray(img.data), img.w, img.h), 0, 0);
    const cut = make();
    const outline = make();
    const cd = cut.getContext("2d")!.createImageData(img.w, img.h);
    const od = outline.getContext("2d")!.createImageData(img.w, img.h);
    const t = Math.max(1, Math.round(img.w / 700));
    for (let y = 0; y < img.h; y++) {
      for (let x = 0; x < img.w; x++) {
        const i = y * img.w + x;
        const a = mask.data[i];
        if (!a) continue;
        cd.data.set([255, 255, 255, a], i * 4);
        if (a > 127 && (x < t || y < t || x >= img.w - t || y >= img.h - t || mask.data[i - t] < 128 || mask.data[i + t] < 128 || mask.data[i - t * img.w] < 128 || mask.data[i + t * img.w] < 128)) {
          od.data.set((x + y) % 10 < 5 ? [34, 211, 238, 255] : [11, 18, 32, 255], i * 4);
        }
      }
    }
    cut.getContext("2d")!.putImageData(cd, 0, 0);
    outline.getContext("2d")!.putImageData(od, 0, 0);
    this.float = { img: full, cut, outline };
  }

  /** پیش‌نمایشِ وصله/جابه‌جایی روی یک بومِ هم‌اندازهٔ بوم */
  drawFloat(cv: HTMLCanvasElement): void {
    const f = this.float;
    const g = this.g;
    const x = cv.getContext("2d")!;
    x.clearRect(0, 0, cv.width, cv.height);
    if (!f || g?.k !== "float") return;
    const { dx, dy } = g;
    const fromElsewhere = this.env.tool === "patch" && this.env.opts.patchMode === "source";
    x.save();
    if (fromElsewhere) {
      x.drawImage(f.cut, 0, 0);
      x.globalCompositeOperation = "source-in";
      x.drawImage(f.img, -dx, -dy);
    } else {
      x.drawImage(f.cut, dx, dy);
      x.globalCompositeOperation = "source-in";
      x.drawImage(f.img, dx, dy);
    }
    x.restore();
    x.drawImage(f.outline, dx, dy);
  }

  move(c: Ctx): void {
    const env = this.env;
    const g = this.g;
    if (!g) return;
    switch (g.k) {
      case "rot": {
        let r = g.r0 + ((Math.atan2(c.sy - c.box.h / 2, c.sx - c.box.w / 2) - g.a0) * 180) / Math.PI;
        r = ((((r + 180) % 360) + 360) % 360) - 180;
        if (c.shift) r = Math.round(r / 15) * 15;
        env.setOpts({ viewRot: Math.round(r) });
        return;
      }
      case "guide": {
        const v = +(g.axis === "x" ? c.pt[0] : c.pt[1]).toFixed(5);
        env.live((s) => {
          const gs = { x: [...(s.guides?.x ?? [])], y: [...(s.guides?.y ?? [])] };
          gs[g.axis][g.i] = v;
          return { ...s, guides: gs };
        });
        return;
      }
      case "lassofree":
        g.pts.push(this.px(c));
        break;
      case "float": {
        const p = this.px(c);
        g.dx = Math.round(p[0] - g.p0[0]);
        g.dy = Math.round(p[1] - g.p0[1]);
        break;
      }
      case "mag": {
        const p = this.px(c);
        if (Math.hypot(p[0] - g.p0[0], p[1] - g.p0[1]) > this.canvasPx(c, 6)) g.moved = true;
        this.mag?.move(p);
        break;
      }
      case "freepen": {
        const p = this.px(c);
        const last = g.pts[g.pts.length - 1];
        if (Math.hypot(p[0] - last[0], p[1] - last[1]) >= 1.5) g.pts.push(p);
        break;
      }
      case "cr": {
        const p: P = [c.pt[0] * g.out.width, c.pt[1] * g.out.height];
        this.dabs(g, g.last, p);
        g.last = p;
        break;
      }
    }
    env.bump();
  }

  /** حرکتِ موس بدونِ دکمه */
  moveFree(c: Ctx): void {
    const env = this.env;
    if (env.tool === "maglasso" && this.mag?.active) {
      this.mag.move(this.px(c));
      env.bump();
    } else if (env.tool === "polylasso" && this.poly.length) {
      this.polyCur = this.px(c);
      env.bump();
    } else if (env.tool === "sampler" && this.inDoc(c)) {
      if (this.cacheState !== env.state) this.cache = null;
      this.cache ??= env.read();
      this.cacheState = env.state;
      if (this.cache) {
        this.hover = sampleAt(this.cache, c.pt[0] * this.cache.w, c.pt[1] * this.cache.h);
        env.bump();
      }
    }
  }

  up(c: Ctx | null): void {
    const env = this.env;
    const g = this.g;
    this.g = null;
    if (!g) return;
    switch (g.k) {
      case "guide": {
        // رها کردن روی خط‌کش یا بیرونِ عکس = برداشتن
        const v = env.state.guides?.[g.axis][g.i] ?? -1;
        const onRuler = !!c && env.rulers && (g.axis === "x" ? c.sx < RULER : c.sy < RULER);
        const gone = v < 0 || v > 1 || onRuler;
        env.live((s) => {
          const gs = { x: [...(s.guides?.x ?? [])], y: [...(s.guides?.y ?? [])] };
          const [val] = gs[g.axis].splice(g.i, 1);
          return { ...s, guides: gone ? gs : addGuide(gs, g.axis, val) };
        });
        env.end(gone ? "برداشتنِ راهنما" : "خطِ راهنما");
        break;
      }
      case "lassofree":
        if (g.pts.length >= 3) {
          this.selectPolygon(g.pts, g.mode);
          env.status(env.tool === "patch" ? "حالا داخلِ انتخاب را بگیرید و بکشید" : "حالا داخلِ انتخاب را بگیرید و به جای تازه بکشید");
        } else if (g.mode === "new") {
          env.selection.clear();
          env.onSelection();
        }
        break;
      case "float":
        if (Math.hypot(g.dx, g.dy) >= 3) void this.apply(g.dx, g.dy);
        else this.float = null;
        break;
      case "mag":
        // لمس/کشیدن: نقطهٔ برداشتنِ انگشت ثابت می‌شود
        if (g.moved && c && this.mag) {
          const p = this.px(c);
          if (this.closes(c, p)) this.finishLasso();
          else this.mag.click(p);
        }
        break;
      case "freepen": {
        const { w, h } = this.size();
        const path = freehandPath(g.pts, w, h, c ? Math.max(1.2, this.canvasPx(c, 2.5)) : 2.5, c ? this.canvasPx(c, 16) : 14);
        if (path) {
          env.pen.load(path, true);
          env.status(path.closed ? "مسیر بسته شد؛ از نوارِ بالا انتخاب/ماسک/لایهٔ شکل بسازید" : "مسیر ساخته شد؛ برای بستن، خط را به نقطهٔ شروع برسانید");
        }
        env.onPen();
        break;
      }
      case "cr":
        env.commitPaint(g.layerId, g.paintId, "جایگزینیِ رنگ");
        break;
    }
    env.bump();
  }

  private async apply(dx: number, dy: number): Promise<void> {
    const env = this.env;
    const mask = this.selectionMask();
    const img = env.read();
    const tool = env.tool;
    if (!mask || !img) {
      this.float = null;
      return;
    }
    this.busy = true;
    env.setBusy(tool === "patch" ? "وصله‌کردن…" : "جابه‌جایی و پرکردنِ جای خالی…");
    try {
      const o = env.opts;
      const out = await runEditAsync(tool === "patch"
        ? { kind: "patch", img, sel: mask, dx, dy, mode: o.patchMode }
        : { kind: "camove", img, sel: mask, dx, dy, mode: o.camMode, adapt: o.camAdapt });
      env.commitOverlay(out, tool === "patch" ? "وصله" : o.camMode === "move" ? "جابه‌جاییِ آگاه از محتوا" : "تکثیرِ آگاه از محتوا");
      env.selection.clear();
      env.onSelection();
      env.status("انجام شد؛ نتیجه روی یک لایهٔ تازه است و با Ctrl+Z برمی‌گردد");
    } catch (e) {
      env.error(e instanceof Error ? e.message : "انجام نشد.");
    } finally {
      this.busy = false;
      this.float = null;
      env.setBusy("");
      env.bump();
    }
  }

  finishLasso(): boolean {
    if (this.env.tool === "maglasso" && this.mag?.active) {
      const pts = this.mag.anchors.length >= 2 ? this.mag.close() : null;
      if (!pts) return false;
      this.selectPolygon(pts, this.mode);
      this.mag = null;
    } else if (this.poly.length >= 3) {
      this.selectPolygon(this.poly, this.mode);
      this.poly = [];
      this.polyCur = null;
    } else return false;
    this.env.status("انتخاب ساخته شد");
    this.env.bump();
    return true;
  }

  backLasso(): boolean {
    if (this.mag?.active) this.mag.back();
    else if (this.poly.length) this.poly.pop();
    else return false;
    if (this.mag && !this.mag.active) this.mag = null;
    this.env.bump();
    return true;
  }

  /** کلیدها؛ true = مصرف شد */
  key(key: string): boolean {
    if (!this.drawing) return false;
    if (key === "Enter") return this.finishLasso();
    if (key === "Backspace" || key === "Delete") return this.backLasso();
    if (key === "Escape") {
      this.mag = null;
      this.poly = [];
      this.polyCur = null;
      this.g = null;
      this.env.bump();
      return true;
    }
    return false;
  }
}

/** نمونه‌گیریِ نزدیک‌ترین همسایه برای لایهٔ نقاشی با اندازهٔ دیگر */
function resample(src: Rgba, w: number, h: number): Rgba {
  const data = new Uint8ClampedArray(w * h * 4);
  for (let y = 0; y < h; y++) {
    const sy = Math.min(src.h - 1, ((y * src.h) / h) | 0);
    for (let x = 0; x < w; x++) {
      const s = (sy * src.w + Math.min(src.w - 1, ((x * src.w) / w) | 0)) * 4;
      data.set(src.data.subarray(s, s + 4), (y * w + x) * 4);
    }
  }
  return { data, w, h };
}
