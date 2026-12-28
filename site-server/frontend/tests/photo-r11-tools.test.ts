// آزمونِ دورِ ۱۱: الگوریتم‌های ابزارهای تازه روی تصویرهای ساختگی + دستورهای منو + هندسهٔ نمای چرخیده.
import { contentAwareMove, editToOverlay, patchRegion } from "../src/features/content/photo/pro/tools11/blend";
import { colorDistance, recolor, replaceDab } from "../src/features/content/photo/pro/tools11/colorReplace";
import { freehandPath, simplify } from "../src/features/content/photo/pro/tools11/freehand";
import { dilate, feather, maskBounds, maskOf, rgba, type Mask, type Rgba } from "../src/features/content/photo/pro/tools11/img";
import { inpaint } from "../src/features/content/photo/pro/tools11/inpaint";
import {
  addGuide, alignBoxes, applyComp, applyXformTo, captureComp, fillOpacity, nearGuide, rulerStep, sampleAt, xformFromStates, type LBox,
} from "../src/features/content/photo/pro/tools11/layerTools";
import { LiveWire, MagneticDraft, edgeMap, snapToEdge, trimSpurs, type P } from "../src/features/content/photo/pro/tools11/magnetic";
import { controlGrid, meshWarpGrid, mlsRigid, puppetGrid, renderWarp } from "../src/features/content/photo/pro/tools11/warp";
import { tools11Commands } from "../src/features/content/photo/pro/menu/tools11Cmds";
import { TOOL_META, buildCommands, searchCommands, type Host, type HostState } from "../src/features/content/photo/pro/menu/registry";
import { GEO_IDENTITY, Geo } from "../src/features/content/photo/pro/geo";
import { PenPath } from "../src/features/content/photo/pro/pen";
import { makeBase, makeShape, makeText, type ProState } from "../src/features/content/photo/pro/types";

let fails = 0;
let total = 0;
const ok = (c: unknown, msg: string) => {
  total++;
  if (!c) {
    fails++;
    console.log("FAIL:", msg);
  }
};
const near = (a: number, b: number, eps = 1e-6) => Math.abs(a - b) <= eps;

const image = (w: number, h: number, f: (x: number, y: number) => [number, number, number]): Rgba => {
  const im = rgba(w, h);
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) im.data.set([...f(x, y), 255], (y * w + x) * 4);
  return im;
};
const rectMask = (w: number, h: number, x0: number, y0: number, x1: number, y1: number): Mask => {
  const m = maskOf(w, h);
  for (let y = y0; y < y1; y++) for (let x = x0; x < x1; x++) m.data[y * w + x] = 255;
  return m;
};
const at = (im: Rgba, x: number, y: number) => Array.from(im.data.subarray((y * im.w + x) * 4, (y * im.w + x) * 4 + 4));
/** میانگینِ قدرِ مطلقِ خطا در کادر */
const err = (im: Rgba, ref: Rgba, x0: number, y0: number, x1: number, y1: number) => {
  let s = 0;
  let n = 0;
  for (let y = y0; y < y1; y++) for (let x = x0; x < x1; x++) for (let k = 0; k < 3; k++) {
    s += Math.abs(im.data[(y * im.w + x) * 4 + k] - ref.data[(y * ref.w + x) * 4 + k]);
    n++;
  }
  return s / n;
};

// ── ماسک
{
  const m = rectMask(20, 20, 5, 5, 10, 10);
  ok(JSON.stringify(maskBounds(m)) === JSON.stringify({ x0: 5, y0: 5, x1: 10, y1: 10 }), "کادرِ ماسک");
  ok(JSON.stringify(maskBounds(dilate(m, 2))) === JSON.stringify({ x0: 3, y0: 3, x1: 12, y1: 12 }), "گسترشِ ماسک");
  const f = feather(m, 2);
  ok(f.data[7 * 20 + 7] > 200 && f.data[7 * 20 + 4] > 0 && f.data[7 * 20 + 4] < 200, "نرمیِ لبه");
  ok(maskBounds(maskOf(4, 4)) === null, "ماسکِ خالی");
}

// ── پرکردن: راه‌راه باید ادامه پیدا کند
{
  const stripes = image(120, 90, (x) => (Math.floor(x / 6) % 2 ? [200, 180, 40] : [30, 60, 120]));
  const broken: Rgba = { ...stripes, data: stripes.data.slice() };
  const hole = rectMask(120, 90, 48, 30, 72, 60);
  for (let i = 0; i < hole.data.length; i++) if (hole.data[i]) broken.data.set([255, 0, 255, 255], i * 4);
  const out = inpaint(broken, hole);
  ok(err(out, stripes, 48, 30, 72, 60) < 22, `پرکردن: خطای راه‌راه ${err(out, stripes, 48, 30, 72, 60).toFixed(1)}`);
  ok(err(out, broken, 0, 0, 40, 90) === 0, "بیرونِ حفره دست‌نخورده");
  ok(at(out, 60, 45)[0] !== 255 || at(out, 60, 45)[2] !== 255, "رنگِ عیب نمانده");
}

// ── وصله: لکه روی شیبِ روشنایی، منبع جای دیگرِ همان شیب ⇒ رنگ خودش تطبیق می‌یابد
{
  const grad = image(100, 60, (x) => [60 + x, 80 + x, 100 + x]);
  const dirty: Rgba = { ...grad, data: grad.data.slice() };
  for (let y = 25; y < 33; y++) for (let x = 20; x < 30; x++) dirty.data.set([255, 0, 0, 255], (y * 100 + x) * 4);
  const sel = rectMask(100, 60, 18, 23, 32, 35);
  const e = patchRegion(dirty, sel, 45, 0, "source");
  ok(err(e.image, grad, 18, 23, 32, 35) < 3, `وصلهٔ بی‌درز (خطا ${err(e.image, grad, 18, 23, 32, 35).toFixed(2)})`);
  const raw = patchRegion(dirty, sel, 45, 0, "source", 0);
  ok(err(raw.image, grad, 20, 25, 30, 33) > 30, "بدونِ تطبیق اختلافِ نور دیده می‌شود");
  const over = editToOverlay(e);
  ok(over.data[(29 * 100 + 25) * 4 + 3] === 255 && over.data[(5 * 100 + 5) * 4 + 3] === 0, "لایهٔ نتیجه فقط جای عوض‌شده را دارد");
  const d = patchRegion(grad, rectMask(100, 60, 10, 10, 20, 20), 50, 20, "destination");
  ok(d.changed.data[35 * 100 + 65] === 255 && d.changed.data[15 * 100 + 15] === 0, "حالتِ مقصد: تغییر در جای تازه");
}

// ── جابه‌جاییِ آگاه از محتوا
{
  const bg = image(140, 80, () => [90, 140, 90]);
  const im: Rgba = { ...bg, data: bg.data.slice() };
  for (let y = 30; y < 50; y++) for (let x = 20; x < 40; x++) im.data.set([220, 30, 30, 255], (y * 140 + x) * 4);
  const sel = rectMask(140, 80, 17, 27, 43, 53);
  const mv = contentAwareMove(im, sel, 70, 0, "move");
  ok(at(mv.image, 100, 40)[0] > 190 && at(mv.image, 100, 40)[1] < 70, `شیء در جای تازه (${at(mv.image, 100, 40)})`);
  ok(err(mv.image, bg, 20, 30, 40, 50) < 4, `جای خالی پر شد (خطا ${err(mv.image, bg, 20, 30, 40, 50).toFixed(2)})`);
  const ex = contentAwareMove(im, sel, 70, 0, "extend");
  ok(at(ex.image, 30, 40)[0] > 190 && at(ex.image, 100, 40)[0] > 190, "تکثیر: هر دو هستند");
}

// ── کمندِ مغناطیسی: لبهٔ دایره
{
  const disc = image(160, 160, (x, y) => (Math.hypot(x - 80, y - 80) < 50 ? [230, 230, 230] : [40, 40, 40]));
  const e = edgeMap(disc);
  const s = snapToEdge(e, [135, 80], 10);
  ok(Math.abs(Math.hypot(s[0] - 80, s[1] - 80) - 50) <= 2, `چسبیدن به لبه (${s})`);
  ok(JSON.stringify(snapToEdge(e, [10, 10], 5)) === "[10,10]", "بی‌لبه ⇒ همان نقطه");
  const w = new LiveWire(e, [130, 80], 100);
  const path = w.path([80, 130]);
  const off = path.map(([x, y]) => Math.abs(Math.hypot(x - 80, y - 80) - 50));
  ok(path.length > 60 && Math.max(...off) <= 3, `مسیر روی کمانِ دایره می‌ماند (بیشترین فاصله ${Math.max(...off).toFixed(1)})`);
  const d = new MagneticDraft(e, 8, 40, 90);
  const click: P[] = [[132, 80], [80, 133], [27, 80], [80, 27]];
  for (const p of click) {
    d.move(p);
    d.click(p);
  }
  const loop = d.close()!;
  ok(!!loop && loop.every(([x, y]) => Math.abs(Math.hypot(x - 80, y - 80) - 50) <= 3), "حلقهٔ کامل روی لبه");
  let area = 0;
  loop.forEach((p, i) => {
    const q = loop[(i + 1) % loop.length];
    area += p[0] * q[1] - q[0] * p[1];
  });
  ok(Math.abs(Math.abs(area / 2) - Math.PI * 2500) / (Math.PI * 2500) < 0.08, `مساحتِ انتخاب ≈ دایره (${Math.abs(area / 2).toFixed(0)})`);
  const n = d.anchors.length;
  d.back();
  ok(d.anchors.length === n - 1, "برداشتنِ آخرین لنگر");
  ok(trimSpurs([[0, 0], [1, 0], [2, 0], [3, 0], [4, 0], [3, 0], [2, 0], [2, 1]]).length === 4, "خارِ رفت‌وبرگشت بریده می‌شود");
}

// ── جایگزینیِ رنگ
{
  const red: [number, number, number] = [200, 40, 40];
  const shade: [number, number, number] = [110, 22, 22];
  ok(colorDistance(red, shade) < 26 && colorDistance(red, [40, 40, 200]) > 60 && colorDistance([20, 20, 20], [220, 220, 220]) > 30, "فاصلهٔ رنگ: سایه نزدیک، رنگِ دیگر دور");
  const q = recolor(shade, [0, 0, 255], "color");
  const L = (c: number[]) => 0.3 * c[0] + 0.59 * c[1] + 0.11 * c[2];
  ok(Math.abs(L(q) - L(shade)) < 1.5 && q[2] > q[0], "روشنی حفظ و رنگ عوض");
  const src = image(40, 20, (x) => (x < 20 ? red : [40, 160, 60]));
  const out = rgba(40, 20);
  replaceDab(src, out, new Float32Array(800), new Uint8ClampedArray(3200), 20, 10, 15, 0.9, red, [0, 90, 220], 26, "color", 1);
  ok(at(out, 15, 10)[3] === 255 && at(out, 15, 10)[2] > at(out, 15, 10)[0], "رنگِ نمونه عوض شد");
  ok(at(out, 25, 10)[3] === 0, "رنگِ دیگر دست‌نخورده");
  const clip = new Uint8Array(800);
  const o2 = rgba(40, 20);
  replaceDab(src, o2, new Float32Array(800), new Uint8ClampedArray(3200), 10, 10, 8, 0.9, red, [0, 0, 255], 26, "color", 1, clip);
  ok(o2.data.every((v) => v === 0), "بیرونِ انتخاب نقاشی نمی‌شود");
}

// ── تاب
{
  const box = { x0: 0, y0: 0, x1: 60, y1: 60 };
  const im = image(60, 60, (x, y) => [x * 4, y * 4, 100]);
  const id = renderWarp(im, meshWarpGrid(box, 4, 4, controlGrid(box, 4, 4)));
  ok(err(id, im, 1, 1, 59, 59) < 1.5, "تابِ بی‌تغییر = همان عکس");
  const moved = controlGrid(box, 4, 4).map(([x, y]) => [x + 5, y] as P);
  const out = renderWarp(im, meshWarpGrid(box, 4, 4, moved));
  ok(Math.abs(at(out, 35, 30)[0] - at(im, 30, 30)[0]) <= 4 && at(out, 2, 30)[3] === 0, "جابه‌جاییِ همهٔ نقطه‌ها = انتقال");
  const ctl = controlGrid(box, 3, 3);
  ctl[4] = [40, 30];
  const bend = meshWarpGrid(box, 3, 3, ctl, 5);
  const mid = bend.src.findIndex(([x, y]) => near(x, 30, 1e-6) && near(y, 30, 1e-6));
  ok(mid >= 0 && near(bend.dst[mid][0], 40, 0.01), "سطح از نقطهٔ کنترل می‌گذرد");
  const pins = [{ from: [10, 10] as P, to: [10, 10] as P }, { from: [50, 50] as P, to: [56, 44] as P }];
  ok(mlsRigid([10, 10], pins)[0] === 10 && mlsRigid([50, 50], pins)[0] === 56, "سنجاق‌ها دقیقاً سرِ جای تازه‌اند");
  ok(JSON.stringify(mlsRigid([7, 8], [])) === "[7,8]", "بی‌سنجاق بی‌تغییر");
  ok(near(mlsRigid([20, 20], [pins[1]])[0], 26), "یک سنجاق = انتقال");
  // صلب بودن: چرخشِ دو سنجاق ⇒ فاصله‌ها حفظ می‌شود
  const rp = [{ from: [0, 0] as P, to: [0, 0] as P }, { from: [10, 0] as P, to: [0, 10] as P }];
  const a = mlsRigid([5, 0], rp);
  ok(near(a[0], 0, 0.01) && near(a[1], 5, 0.01), `چرخشِ صلب (${a})`);
  ok(err(renderWarp(im, puppetGrid(box, [], 8)), im, 1, 1, 59, 59) < 1.5, "عروسکیِ بی‌سنجاق = همان عکس");
  const locked = puppetGrid(box, [{ from: [30, 30], to: [45, 30] }], 10, true);
  ok(locked.src.every((v, i) => (v[0] === 0 || v[0] === 60 || v[1] === 0 || v[1] === 60 ? locked.dst[i] === v : true)), "عروسکیِ بخشی: لبه ثابت");
  const keep = renderWarp(im, meshWarpGrid({ x0: 20, y0: 20, x1: 40, y1: 40 }, 3, 3, controlGrid({ x0: 20, y0: 20, x1: 40, y1: 40 }, 3, 3)), true);
  ok(at(keep, 5, 5)[3] === 255 && at(keep, 30, 30)[3] === 255, "تابِ بخشی: بیرونِ کادر می‌ماند");
}

// ── قلمِ آزاد
{
  const circle: P[] = [];
  for (let i = 0; i <= 120; i++) circle.push([100 + 60 * Math.cos((i / 120) * Math.PI * 2) + (i % 2) * 0.6, 100 + 60 * Math.sin((i / 120) * Math.PI * 2)]);
  const f = freehandPath(circle, 200, 200)!;
  ok(f.closed && f.pts.length >= 6 && f.pts.length <= 30 && f.pts.every((p) => p.hi && p.ho), `دایرهٔ دستی ⇒ مسیرِ بسته و نرم (${f.pts.length})`);
  const L: P[] = [];
  for (let i = 0; i <= 50; i++) L.push([i * 2, 10]);
  for (let i = 1; i <= 50; i++) L.push([100, 10 + i * 2]);
  const g = freehandPath(L, 200, 200)!;
  ok(!g.closed && g.pts.length === 3 && !g.pts[1].hi, "گوشهٔ تیز گوشه می‌ماند");
  ok(simplify([[0, 0], [5, 0.1], [10, 0]], 1).length === 2 && freehandPath([[1, 1]], 10, 10) === null, "ساده‌سازی");
  const pen = new PenPath();
  pen.load(f, true);
  ok(pen.closed && pen.pts.length === f.pts.length, "مسیر در قلم بارگذاری می‌شود");
}

// ── ترکیب‌ها، تبدیلِ دوباره، تراز، پرکننده، خط‌کش، نمونه‌گیر
{
  const t = makeText(0.3, 0.3);
  const s = makeShape("rect");
  const state = { layers: [makeBase(), t, s] } as unknown as ProState;
  const comp = captureComp(state, "c1", "طرحِ ۱");
  const changed = { ...state, layers: [state.layers[0], { ...t, cx: 0.8, visible: false }, s, makeShape("ellipse")] } as ProState;
  const back = applyComp(changed, comp);
  ok((back.layers[1] as typeof t).cx === 0.3 && back.layers[1].visible && !back.layers[3].visible, "ترکیب: جا برمی‌گردد و لایهٔ تازه پنهان می‌شود");
  const before = { layers: [makeBase(), s] } as unknown as ProState;
  const after = { layers: [before.layers[0], { ...s, cx: s.cx + 0.1, w: s.w * 2, rot: 15 }] } as ProState;
  const x = xformFromStates(before, after, s.id)!;
  ok(near(x.dx, 0.1) && near(x.sw, 2) && x.drot === 15, "تبدیل خوانده شد");
  const again = applyXformTo(after.layers[1], x) as typeof s;
  ok(near(again.cx, s.cx + 0.2, 1e-4) && near(again.w, Math.min(4, s.w * 4), 1e-4) && again.rot === 30, "تبدیلِ دوباره");
  ok(xformFromStates(before, before, null) === null, "بی‌تغییر ⇒ هیچ");
  const boxes: LBox[] = [{ id: "a", x0: 0.1, y0: 0.1, x1: 0.2, y1: 0.2 }, { id: "b", x0: 0.3, y0: 0.4, x1: 0.5, y1: 0.5 }, { id: "c", x0: 0.8, y0: 0.2, x1: 0.9, y1: 0.3 }];
  ok(near(alignBoxes(boxes, "left", "layers").c[0], -0.7) && near(alignBoxes(boxes, "right", "canvas").a[0], 0.8) && near(alignBoxes(boxes, "vcenter", "canvas").a[1], 0.35), "تراز");
  const d = alignBoxes(boxes, "distH", "layers");
  const moved = boxes.map((b) => ({ ...b, x0: b.x0 + d[b.id][0], x1: b.x1 + d[b.id][0] })).sort((p, q) => p.x0 - q.x0);
  ok(near(moved[1].x0 - moved[0].x1, moved[2].x0 - moved[1].x1) && near(d.a[0], 0) && near(d.c[0], 0), "فاصلهٔ برابر");
  const full = rgba(3, 1);
  const content = rgba(3, 1);
  full.data.set([255, 0, 0, 255, 0, 0, 0, 128, 0, 0, 0, 0]); // محتوا، سایه، خالی
  content.data.set([255, 0, 0, 255, 0, 0, 0, 0, 0, 0, 0, 0]);
  const z = fillOpacity(full, content, 0);
  ok(z.data[3] === 0 && z.data[7] === 128, "پرکنندهٔ صفر: محتوا محو، سایه می‌ماند");
  ok(fillOpacity(full, content, 1).data[3] === 255 && Math.abs(fillOpacity(full, content, 0.5).data[3] - 128) <= 1, "پرکنندهٔ ۱۰۰ و ۵۰");
  ok(rulerStep(1) === 100 && rulerStep(10) === 10 && rulerStep(0.1) === 1000, "گامِ خط‌کش");
  let g = addGuide(undefined, "x", 0.5);
  g = addGuide(addGuide(g, "x", 0.5), "y", 2);
  ok(g.x.length === 1 && g.y[0] === 1 && nearGuide(g.x, 0.505, 0.01) === 0 && nearGuide(g.x, 0.6, 0.01) === -1, "راهنما");
  const sm = sampleAt(image(5, 5, () => [255, 0, 0]), 2, 2);
  ok(sm.hex === "#ff0000" && sm.h === 0 && sm.s === 100 && sm.l === 50, "نمونه‌گیر");
}

// ── چرخشِ نما: فقط نمایش؛ رفت‌وبرگشتِ مختصات دقیق و قاب همیشه داخلِ پنجره
{
  for (const r of [0, 30, 90, -135]) {
    const geo = new Geo(1200, 800, GEO_IDENTITY, true, { w: 600, h: 500 }, { s: null, x: 0, y: 0, r });
    const p = geo.toScreen(0.2, 0.7);
    const q = geo.toDoc(p[0], p[1]);
    ok(near(q[0], 0.2, 1e-9) && near(q[1], 0.7, 1e-9), `رفت‌وبرگشت در ${r}°`);
    const corners = [[0, 0], [1, 0], [1, 1], [0, 1]].map(([x, y]) => geo.toScreen(x, y));
    ok(corners.every(([x, y]) => x >= 0 && y >= 0 && x <= 600 && y <= 500), `گوشه‌ها بیرون نمی‌زنند (${r}°)`);
  }
  const g90 = new Geo(100, 100, GEO_IDENTITY, true, { w: 200, h: 200 }, { s: 1, x: 0, y: 0, r: 90 });
  const c = g90.toScreen(1, 0);
  ok(near(c[0], 150) && near(c[1], 150), "۹۰° ساعتگرد: بالا-راست به پایین-راست");
}

// ── دستورها: نه مرده، نه تکراری، و با جستجوی فارسی پیدا می‌شوند
{
  const cmds = tools11Commands();
  const called: string[] = [];
  const host = { s: {} as HostState, extra: new Proxy({}, { get: (_t, k) => () => called.push(String(k)) }) } as unknown as Host;
  for (const c of cmds) c.run(host);
  ok(called.length === cmds.length && new Set(called).size === cmds.length, "هر دستور یک کارِ جدا صدا می‌زند");
  ok(new Set(cmds.map((c) => c.id)).size === cmds.length && cmds.every((c) => c.title && c.tip && /[؀-ۿ]/.test(c.title)), "نام و راهنمای فارسی و یکتا");
  const ids = ["polylasso", "maglasso", "patch", "camove", "creplace", "freepen", "sampler", "rotateview"];
  ok(ids.every((i) => TOOL_META[i]), "فرادادهٔ ابزارها");
  const all = buildCommands(ids.map((id) => ({ id, key: "", title: id === "patch" ? "وصله" : id, hint: "x" })), cmds);
  const has = (q: string, id: string) => searchCommands(all, q).some((x) => x.cmd.id === id);
  ok(has("magnetic", "tool.maglasso") && has("وصله", "tool.patch") && has("content aware move", "tool.camove") && has("color replacement", "tool.creplace") && has("rotate view", "tool.rotateview") && has("کمند چندضلعی", "tool.polylasso"), "جستجوی ابزارها");
  for (const [q, id] of [["شفافیت پرکننده", "t11.fillOpacity"], ["تراز و پخش", "t11.alignLayers"], ["رونوشت و تبدیل دوباره", "t11.xformDup"], ["تبدیل دوباره", "t11.xformAgain"], ["ذخیره ترکیب لایه", "t11.compSave"], ["تاب عروسکی", "t11.warpPuppet"], ["تاب مش", "t11.warpMesh"], ["راهنمای وسط", "t11.guidesCenter"], ["صاف کردن نما", "t11.rotReset"]]) {
    ok(has(q, id), `جستجوی «${q}»: ${searchCommands(all, q).slice(0, 2).map((x) => x.cmd.id)}`);
  }
  ok(has("خط کش", "t11.rulers") && has("puppet", "t11.warpPuppet") && has("تاب", "t11.warpMesh") && has("fill opacity", "t11.fillOpacity") && has("transform again", "t11.xformAgain") && has("layer comps", "t11.compSave") && has("align", "t11.alignLayers"), "جستجوی دستورها");
}

console.log(fails ? `photo-r11-tools: ${fails} FAIL از ${total}` : `photo-r11-tools: همهٔ ${total} بررسی درست`);
if (fails) process.exit(1);
