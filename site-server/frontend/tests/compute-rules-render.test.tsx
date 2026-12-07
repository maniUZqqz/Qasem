/**
 * آزمونِ رندرِ ایستای «برنامهٔ زمانیِ پردازش» (بدونِ مرورگر): کارتِ هر دسته، حالت‌های مجاز برای هر دسته، متنِ «الان چه می‌شود»، نوارِ زبانه‌ها،
 * و اینکه متنِ دیده‌شده فارسی است (بدونِ واژهٔ انگلیسی و رقمِ لاتین) و هیچ نامِ ماشینی ندارد.
 *
 *   cd frontend && node_modules/.bin/esbuild tests/compute-rules-render.test.tsx --bundle --platform=node --format=cjs --jsx=automatic --loader:.css=empty --outfile=/tmp/compute-rules-render.test.cjs
 *   node /tmp/compute-rules-render.test.cjs
 */
import assert from "node:assert/strict";

import { renderToStaticMarkup } from "react-dom/server";
import { MemoryRouter } from "react-router-dom";

import ComputeTabs from "../src/features/tools/compute/ComputeTabs";
import RuleCard from "../src/features/tools/compute/rules/RuleCard";
import type { CategoryReport, ScheduleReport } from "../src/features/tools/compute/rules/model";

const MODES = [
  { key: "now", label: "همین الان", help: "بدونِ محدودیت" },
  { key: "tonight", label: "امشب", help: "تا شبِ امشب" },
  { key: "tomorrow_night", label: "فردا شب", help: "تا فردا شب" },
  { key: "at", label: "تاریخ و ساعتِ مشخص", help: "تا آن لحظه" },
  { key: "nightly", label: "هر شب", help: "فقط بین دو ساعت" },
  { key: "idle", label: "فقط وقتی سرورِ پردازش بیکار است", help: "پشتِ بقیه" },
  { key: "manual", label: "فقط دستی", help: "هیچ دانلودی خودکار شروع نمی‌شود" },
] as ScheduleReport["modes"];
const report = { modes: MODES, after_labels: { nightly: "هر شب (همین ساعت‌ها)", now: "همین الان (بدونِ محدودیت)", manual: "فقط دستی" } } as ScheduleReport;
const rule = { night_start: "02:00", night_end: "07:00", run_at: null, starts_at: null, ends_at: null, after: "nightly", store_id: null, updated_by: "", updated_at: null };

const download: CategoryReport = {
  key: "download", label: "دانلودِ مدل‌ها و بسته‌ها", hint: "مدل‌های هوش مصنوعی و بسته‌های تصویر", kinds: ["ollama.pull"], default_night: ["02:00", "07:00"],
  modes: MODES.map((m) => m.key) as CategoryReport["modes"],
  rule: { ...rule, mode: "manual", source: "builtin" },
  decision: { state: "manual", open: true, mode: "manual", text: "فقط دستی — هیچ دانلودی خودکار شروع نمی‌شود.", opens_at: null, closes_at: null, window: "", needs_idle: false, manual: true, expired: false },
  queued: 3, held: 0, running: 1,
};
const render: CategoryReport = {
  key: "render", label: "تصویر و رندر", hint: "ساختِ تصویر", kinds: ["comfy.*"], default_night: ["23:00", "07:00"],
  modes: MODES.filter((m) => m.key !== "manual").map((m) => m.key) as CategoryReport["modes"],
  rule: { ...rule, mode: "nightly", night_start: "23:00", night_end: "07:00", source: "store", store_id: 5, updated_by: "کارمند" },
  decision: { state: "waiting", open: false, mode: "nightly", text: "هر شب بین ۲۳:۰۰ تا ۰۷:۰۰ — شبِ بعدی: امروز ۲۳:۰۰.", opens_at: new Date(Date.now() + 3600e3).toISOString(), closes_at: null, window: "23:00-07:00", needs_idle: false, manual: false, expired: false },
  queued: 4, held: 2, running: 0,
};

const noop = () => undefined;
const html = (c: CategoryReport, storeId: number | null = null) =>
  renderToStaticMarkup(<MemoryRouter><RuleCard cat={c} report={report} storeId={storeId} onReport={noop} onReload={async () => undefined} /></MemoryRouter>);
/** فقط متنِ دیده‌شده (بدونِ تگ و صفت) */
const visible = (h: string) => h.replace(/<[^>]*>/g, " ").replace(/&[a-z]+;/g, " ").replace(/\s+/g, " ").trim();

let checks = 0;
const ok = (cond: unknown, msg: string) => {
  assert.ok(cond, msg);
  checks += 1;
};

const dl = html(download);
ok(dl.includes('data-testid="rule-card-download"') && dl.includes('data-state="manual"') && dl.includes('data-mode="manual"'), "کارتِ دانلود: حالتِ دستی");
ok(dl.includes('data-testid="rule-mode-download-manual"'), "دانلود «فقط دستی» دارد");
ok(MODES.every((m) => dl.includes(`data-testid="rule-mode-download-${m.key}"`)), "دانلود هر هفت حالت را دارد");
ok(dl.includes("فقط دستی — هیچ دانلودی خودکار شروع نمی‌شود."), "جملهٔ «الان چه می‌شود»");
ok(dl.includes("۳ کار در صف") && dl.includes("۱ در حال اجرا") && dl.includes("تنظیمِ آماده"), "شمارِ کارها و منبعِ قاعده");
ok(!dl.includes("rule-release-download") && !dl.includes("rule-reset-download"), "بی‌کارِ منتظر و بی‌ردیف: نه «الان اجرا کن» نه «برگرداندن»");
ok(!dl.includes("rule-start-download") && !dl.includes("rule-at-download"), "حالتِ دستی ساعت و تاریخ نمی‌خواهد");

const rd = html(render, 5);
ok(rd.includes('data-state="waiting"') && rd.includes('data-mode="nightly"'), "کارتِ رندر: منتظر، هر شب");
ok(!rd.includes('data-testid="rule-mode-render-manual"'), "«فقط دستی» برای رندر نیست");
ok(MODES.filter((m) => m.key !== "manual").every((m) => rd.includes(`data-testid="rule-mode-render-${m.key}"`)), "رندر شش حالت را دارد");
ok(rd.includes('data-testid="rule-start-render"') && rd.includes('value="23:00"') && rd.includes('value="07:00"'), "ساعتِ شبِ ذخیره‌شده در فرم");
ok(rd.includes("rule-release-render") && rd.includes("الان اجرا کن (۲)"), "«الان اجرا کن» با شمارِ کارهای منتظر");
ok(rd.includes("rule-reset-render") && rd.includes("تنظیمِ مخصوصِ همین فروشگاه") && rd.includes("آخرین ویرایش: کارمند"), "بازنویسیِ فروشگاه: برگرداندن و منبع");
ok(rd.includes("بازشدن:"), "لحظهٔ بازشدن نوشته می‌شود");
ok(rd.includes('role="radiogroup"') && rd.includes("هر شب از ساعتِ"), "گروهِ رادیویی و برچسبِ ساعتِ شب");

const tabs = renderToStaticMarkup(<MemoryRouter initialEntries={["/tools/compute/schedule"]}><ComputeTabs /></MemoryRouter>);
ok((tabs.match(/<a /g) ?? []).length === 6, "شش زبانه");
ok(/href="\/tools\/compute\/schedule"[^>]*class="[^"]*\bon\b|class="[^"]*\bon\b[^"]*"[^>]*href="\/tools\/compute\/schedule"/.test(tabs), "زبانهٔ برنامهٔ زمانی فعال است");
ok(!/class="[^"]*\bon\b[^"]*"[^>]*href="\/tools\/compute"[ >]/.test(tabs), "زبانهٔ «سرورها» با مسیرِ دقیق فعال نیست");

for (const [name, h] of [["دانلود", dl], ["رندر", rd], ["زبانه‌ها", tabs]] as const) {
  const t = visible(h);
  ok(!/[A-Za-z]/.test(t), `واژهٔ لاتین در متنِ دیده‌شدهٔ ${name}: «${t.match(/[A-Za-z]+/)?.[0]}»`);
  ok(!/[0-9]/.test(t), `رقمِ لاتین در متنِ دیده‌شدهٔ ${name}`);
  ok(!/DESKTOP|EAFBTGQ|D1292JE/i.test(h), `نامِ ماشین در ${name}`);
}

console.log(`compute-rules-render: همهٔ ${checks} بررسی درست`);
