/**
 * «مدل سه‌بعدی از عکس محصول» — رندرِ کارت‌ها و صفحهٔ جزئیات به HTML (react-dom/server، بی مرورگر) و کمک‌های خالصِ api.ts.
 *
 *   cd frontend && node_modules/.bin/esbuild tests/product3d-render.test.tsx --bundle --platform=node --format=cjs --jsx=automatic --outfile=/tmp/p3d-render.test.cjs
 *   node /tmp/p3d-render.test.cjs
 */
import assert from "node:assert/strict";

import { renderToStaticMarkup } from "react-dom/server";
import { MemoryRouter } from "react-router-dom";

import { PAGES } from "../src/features/panel/registry";
import { ModelCard, ModelDetailView, NewModelCard, NodeBanner, QcCard } from "../src/features/content/product3d/Product3DPage";
import { Model, ModelDetail, Presets, parseDim, product3dApi, sizeText, stateTone, verdictTone } from "../src/features/content/product3d/api";

let checks = 0;
const has = (html: string, text: string, msg?: string) => {
  assert.ok(html.includes(text), `${msg ?? "در HTML نیست"}: «${text}»`);
  checks += 1;
};
const hasNot = (html: string, text: string) => {
  assert.ok(!html.includes(text), `نباید در HTML باشد: «${text}»`);
  checks += 1;
};
const eq = <T,>(a: T, b: T, msg?: string) => {
  assert.deepEqual(a, b, msg);
  checks += 1;
};

const presets: Presets = {
  engines: [
    { key: "triposr", label: "TripoSR", default: true, territory: false, license: "MIT", note: "سریع" },
    { key: "hunyuan", label: "Hunyuan3D-2 mini", default: false, territory: true, license: "Tencent Hunyuan 3D 2.0 Community", note: "شکلِ تیزتر" },
  ],
  qualities: [{ key: "standard", label: "استاندارد", hint: "" }],
  materials: [{ key: "auto", label: "تشخیصِ خودکار (پلاستیک)" }],
  formats: [{ key: "glb", label: "GLB" }],
  limits: { max_photos: 6, max_upload_mb: 15 },
  defaults: { engine: "triposr", quality: "standard", material: "auto" },
};

const model: Model = {
  id: 5, title: "شیر انشعاب", state: "READY", state_label: "آماده", active: false, engine: "triposr", engine_label: "TripoSR", quality: "standard", progress: 1, message: "آماده",
  error: "", product_id: 7, created_at: "2026-12-12T10:00:00Z", is_public: false, token: "tok", attempt: 2, parent: 4, score: 82.4, verdict: "excellent", verdict_fa: "عالی — آمادهٔ انتشار",
  poster: "/media/generated/product3d/tok/poster.jpg",
};

const detail: ModelDetail = {
  ...model,
  params: { dims_cm: { height: 15 }, material: "metal" },
  photos: [{ url: "/media/x/src_0.jpg", name: "src_0.jpg", w: 800, h: 600, source: "upload" }],
  qc: {
    score: 82.4, verdict: "excellent", verdict_fa: "عالی — آمادهٔ انتشار",
    issues: [{ code: "photo_low_res", level: "warn", text: "وضوحِ عکس پایین است" }, { code: "floaters", level: "info", text: "۱ تکهٔ شناورِ اضافی حذف شد." }],
    actions: [{ action: "add_photos", text: "عکسِ دیگری از زاویهٔ متفاوت اضافه کنید" }], metrics: { silhouette_iou: 0.9, size_cm: [8, 8, 15] },
  },
  files: [
    { name: "web.glb", label: "مدلِ وب (GLB سبک)", bytes: 2_500_000, role: "web_glb", where: "site", url: "/media/generated/product3d/tok/web.glb", why: "" },
    { name: "model.fbx", label: "FBX", bytes: 9_000_000, role: "fbx", where: "node", url: null, why: "" },
    { name: "model.blend", label: "فایلِ Blender", bytes: 12_000_000, role: "blend", where: "node", url: null, why: "disk" },
    { name: "result.json", label: "گزارشِ ساخت", bytes: 5000, role: "report", where: "site", url: "/media/x/result.json", why: "" },
  ],
  glb_url: "/media/generated/product3d/tok/web.glb", usdz_url: "/media/generated/product3d/tok/web.usdz", turntable_url: "/media/generated/product3d/tok/turntable.mp4",
  angles: [{ key: "front", label: "روبه‌رو", url: "/media/generated/product3d/tok/angle_front.jpg" }],
  timings: { total: 120.5, infer: 9.1 }, pulls: [{ id: 3, state: "RUNNING", state_label: "در حال انتقال", progress: 0.4, message: "در حالِ انتقال از سرورِ پردازش", error: "", names: ["model.fbx"], expires_at: null }],
  embed: null, library: null, up3d: null, can_retry_alt: true, alt_engine: "hunyuan", alt_ready: true, alt_wait: "", actions_ready: true, can_up3d: true,
};

// ---- کمک‌های خالص
eq(sizeText(2_500_000), "۲٫۴ مگابایت");
eq(sizeText(5000), "۵ کیلوبایت");
eq(stateTone("READY"), "ok");
eq(stateTone("FAILED"), "bad");
eq(stateTone("QUEUED"), "warn");
eq(verdictTone("poor"), "bad");
eq(verdictTone("failed"), "bad");
eq(verdictTone("good"), "info");
eq(typeof product3dApi.create, "function");
eq(typeof product3dApi.sizeHints, "function");
// اندازه با کیبوردِ فارسی/عربی (پیش از اصلاح Number("۹") = NaN و اندازه بی‌صدا دور ریخته می‌شد)
eq(parseDim("۹"), 9);
eq(parseDim("۱۴٫۵"), 14.5);
eq(parseDim("١٢"), 12);
eq(parseDim(" 3,5 "), 3.5);
eq(parseDim("16"), 16);
eq(parseDim(""), undefined);
eq(parseDim("   "), undefined);
eq(Number.isNaN(parseDim("abc")), true);
eq(Number.isNaN(parseDim("۱۲ سانت")), true);
eq(parseDim("-3"), -3);

// ---- نوارِ وضعیتِ سرور
has(renderToStaticMarkup(<NodeBanner status={{ ready: true, message: "", nodes: [{ name: "gpu-1", online: true, ready: true, gpu: "RTX 3060", engines: { triposr: true, hunyuan: false }, blender: true, detail: "", version: "1.0" }] }} />), "سرورِ پردازش آماده است");
has(renderToStaticMarkup(<NodeBanner status={{ ready: true, message: "", nodes: [{ name: "gpu-1", online: true, ready: true, gpu: "RTX 3060", engines: { triposr: true, hunyuan: false }, blender: true, detail: "", version: "1.0" }] }} />), "شبانه و خودکار نصب می‌شود");
const waiting = renderToStaticMarkup(<NodeBanner status={{ ready: false, message: "سرورِ پردازش خاموش است؛ کارها در صف می‌مانند", nodes: [] }} />);
has(waiting, "کارها در صف می‌مانند");
has(waiting, "هنوز آماده نیست");

// ---- فرمِ ساخت (حالتِ اولیه)
const form = renderToStaticMarkup(<MemoryRouter><NewModelCard storeId="1" presets={presets} initialProduct={null} onCreated={() => undefined} /></MemoryRouter>);
has(form, "ساختِ مدلِ سه‌بعدی");
has(form, 'data-testid="p3d-submit"');
has(form, "disabled");                                            // بدونِ عکس دکمه خاموش است
has(form, "اندازهٔ واقعیِ محصول");
has(form, "تنظیماتِ مدلِ هوش مصنوعی");
hasNot(form, "Hunyuan3D-2 mini");                                 // گزینه‌های مدل تا بازکردنِ «تنظیمات» پنهان‌اند
const form2 = renderToStaticMarkup(<MemoryRouter><NewModelCard storeId="1" presets={presets} initialProduct={null} onCreated={() => undefined} enginesReady={{ triposr: true, hunyuan: false }} /></MemoryRouter>);
has(form2, 'data-testid="p3d-submit"');                            // با موتورِ پیش‌فرض فرم سالم می‌ماند

// ---- کارتِ مدل
const card = renderToStaticMarkup(<ModelCard m={model} selected={false} onOpen={() => undefined} onRemove={() => undefined} />);
has(card, "شیر انشعاب");
has(card, "آماده");
has(card, "۸۲/۱۰۰");
has(card, "تلاشِ ۲");
const running = renderToStaticMarkup(<ModelCard m={{ ...model, state: "RUNNING", state_label: "در حال ساخت", active: true, progress: 0.5, message: "پختنِ بافتِ رنگ" }} selected={true} onOpen={() => undefined} onRemove={() => undefined} />);
has(running, "width:50%");
has(running, "پختنِ بافتِ رنگ");
has(running, "بستن");
const failed = renderToStaticMarkup(<ModelCard m={{ ...model, state: "FAILED", state_label: "ناموفق", error: "حافظهٔ کارت پر شد", score: null, verdict: null }} selected={false} onOpen={() => undefined} onRemove={() => undefined} />);
has(failed, "حافظهٔ کارت پر شد");

// ---- QC
const qc = renderToStaticMarkup(<QcCard qc={detail.qc as never} />);
has(qc, "عالی — آمادهٔ انتشار");
has(qc, "وضوحِ عکس پایین است");
has(qc, "۸۲");

// ---- جزئیات
const html = renderToStaticMarkup(<MemoryRouter><ModelDetailView storeId="1" m={detail} presets={presets} onChange={() => undefined} onCreated={() => undefined} onError={() => undefined} /></MemoryRouter>);
has(html, 'data-testid="model-viewer-box"');                       // نمایشگرِ تنبل (کتابخانه بعداً بار می‌شود)
has(html, 'data-testid="p3d-turntable"');
has(html, "angle_front.jpg");
has(html, 'data-testid="p3d-issues"');
has(html, "عکسِ دیگری از زاویهٔ متفاوت اضافه کنید");
has(html, 'data-testid="p3d-retry-alt"');
has(html, "ساختِ دوباره با Hunyuan3D-2 mini");
has(html, "شرطِ قلمرو");                                           // مدلِ جایگزین: تأییدِ قلمرو
has(html, "دانلود");                                               // فایلِ روی سایت
has(html, "دریافت از سرورِ پردازش");                               // فایلِ روی گره
has(html, "جای سایت کم بود");                                     // علتِ نماندنِ فایل روی سایت
has(html, "۲٫۴ مگابایت");
hasNot(html, "result.json");                                       // گزارشِ فنی در جدولِ کاربر نیست
hasNot(html, ">cut_");
has(html, "انتقال ۳: در حالِ انتقال از سرورِ پردازش");
has(html, "افزودنِ زاویه‌ها و ویدیو به کتابخانه");
has(html, "گذاشتن در صحنه‌های ویدیوی سه‌بعدی");
has(html, "روشن‌کردنِ نمایشِ عمومی");
hasNot(html, "<iframe");                                           // کدِ جاسازی فقط وقتی عمومی است
const pub = renderToStaticMarkup(<MemoryRouter><ModelDetailView storeId="1" m={{ ...detail, is_public: true, embed: { view_url: "https://x.ir/api/v1/p3d/tok/view/", iframe: '<iframe src="https://x.ir/api/v1/p3d/tok/view/"></iframe>', model_viewer: "<model-viewer></model-viewer>" } }} presets={presets} onChange={() => undefined} onCreated={() => undefined} onError={() => undefined} /></MemoryRouter>);
has(pub, "نمایشِ عمومی روشن است");
has(pub, "&lt;iframe src=");
has(pub, "https://x.ir/api/v1/p3d/tok/view/");
has(pub, "بلوکِ «مدل سه‌بعدی»"); // راهنمای سایت‌ساز کنارِ پیوندِ نمایش
// موتورِ جایگزین هنوز روی هیچ گره‌ای آماده نیست: دکمهٔ «ساختِ دوباره» نیست، متنِ انتظار هست
const noAlt = renderToStaticMarkup(<MemoryRouter><ModelDetailView storeId="1" m={{ ...detail, can_retry_alt: false, alt_ready: false, alt_wait: "مدلِ جایگزین (Hunyuan3D-2 mini) هنوز روی هیچ سرورِ پردازشی نصب و آزموده نشده" }} presets={presets} onChange={() => undefined} onCreated={() => undefined} onError={() => undefined} /></MemoryRouter>);
hasNot(noAlt, 'data-testid="p3d-retry-alt"');
has(noAlt, 'data-testid="p3d-alt-wait"');
has(noAlt, "هنوز روی هیچ سرورِ پردازشی نصب و آزموده نشده");
// صاحبِ فروشگاهِ عادی: دکمهٔ up3d (فقط مدیرِ سامانه) و پیوندِ /tools/3d نیست
const shopOwner = renderToStaticMarkup(<MemoryRouter><ModelDetailView storeId="1" m={{ ...detail, can_up3d: false, up3d: { asset_id: "p3d_1_5", pack: "nm_product3d_1" } }} presets={presets} onChange={() => undefined} onCreated={() => undefined} onError={() => undefined} /></MemoryRouter>);
hasNot(shopOwner, "گذاشتن در صحنه‌های ویدیوی سه‌بعدی");
hasNot(shopOwner, "/tools/3d");
has(shopOwner, "افزودنِ زاویه‌ها و ویدیو به کتابخانه");
// مدلِ لغوشده: دکمه‌های «استفاده در NM» خاموش‌اند (پیش از اصلاح «کتابخانه» روشن بود و ۴۰۰ می‌داد)
const cancelled = renderToStaticMarkup(<MemoryRouter><ModelDetailView storeId="1" m={{ ...detail, state: "CANCELLED", state_label: "لغو شد", actions_ready: false, glb_url: null, qc: {} as never, can_retry_alt: false }} presets={presets} onChange={() => undefined} onCreated={() => undefined} onError={() => undefined} /></MemoryRouter>);
const libBtn = cancelled.match(/<button[^>]*data-testid="p3d-library"[^>]*>/);
assert.ok(libBtn, "دکمهٔ کتابخانه پیدا نشد");
has(libBtn![0], "disabled");
const pubBtn = cancelled.match(/<button[^>]*data-testid="p3d-public"[^>]*>/);
assert.ok(pubBtn, "دکمهٔ نمایشِ عمومی پیدا نشد");
has(pubBtn![0], "disabled");
const libReady = html.match(/<button[^>]*data-testid="p3d-library"[^>]*>/);
assert.ok(libReady && !libReady[0].includes("disabled"), "روی مدلِ آماده دکمهٔ کتابخانه باید روشن باشد");
// مدلِ در حالِ ساخت: نوارِ پیشرفت و لغو
const busy = renderToStaticMarkup(<MemoryRouter><ModelDetailView storeId="1" m={{ ...detail, state: "QUEUED", state_label: "در صف", active: true, progress: 0, message: "سرورِ پردازش خاموش است" }} presets={presets} onChange={() => undefined} onCreated={() => undefined} onError={() => undefined} /></MemoryRouter>);
has(busy, "سرورِ پردازش خاموش است");
has(busy, "لغو");
hasNot(busy, "کنترلِ کیفیت");

// هشدارِ عکسِ ورودی (پیش‌بررسی) و مدلِ خراب: ساخت «ناموفق»، دلیل و حکمِ کیفیت دیده می‌شود
hasNot(html, 'data-testid="p3d-photo-notes"');
const broken = renderToStaticMarkup(<MemoryRouter><ModelDetailView storeId="1" m={{ ...detail, state: "FAILED", state_label: "ناموفق", actions_ready: false, error: "مدل ساخته شد ولی خراب است", photos: [{ ...detail.photos[0], note: "این تصویر به نقشه می‌ماند" }], qc: { ...(detail.qc as never as object), score: 19, verdict: "failed", verdict_fa: "ناموفق — مدل خراب است و نباید منتشر شود" } as never }} presets={presets} onChange={() => undefined} onCreated={() => undefined} onError={() => undefined} /></MemoryRouter>);
has(broken, 'data-testid="p3d-photo-notes"');
has(broken, "این تصویر به نقشه می‌ماند");
has(broken, "مدل ساخته شد ولی خراب است");
has(broken, "نباید منتشر شود");
has(broken.match(/<button[^>]*data-testid="p3d-public"[^>]*>/)![0], "disabled");

// ---- منوی پنل
const page = PAGES.find((p) => p.key === "product3d");
assert.ok(page, "صفحهٔ product3d در registry نیست");
eq(page!.section, "content");
eq(page!.to("9"), "/stores/9/product3d");

console.log(`product3d-render: ${checks} بررسی گذشت`);
