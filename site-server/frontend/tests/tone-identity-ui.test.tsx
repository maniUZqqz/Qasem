/**
 * رابطِ «لحن و احساسِ صدا» و «هویتِ کانال»: انتخابگرِ لحن (کارت‌ها، شدت، ریزتنظیم، راهنمای صادقانهٔ موتورها)، کمکی‌های
 * `toneLabel`/`toneBody`، فرمِ ویرایشِ هویت و نمایشِ گزارشِ نگهبان با دکمهٔ اصلاحِ یک‌کلیکی.
 *
 *   cd frontend && node_modules/.bin/esbuild tests/tone-identity-ui.test.tsx --bundle --platform=node --format=cjs --jsx=automatic --loader:.css=empty --outfile=/tmp/tone-identity-ui.test.cjs
 *   node /tmp/tone-identity-ui.test.cjs
 */
import assert from "node:assert/strict";

import { renderToStaticMarkup } from "react-dom/server";

import ToneSelector, { NO_TONE, toneBody, toneLabel } from "../src/features/audio/ToneSelector";
import IdentityEditor from "../src/features/identity/IdentityEditor";
import { ReportView } from "../src/features/identity/IdentityPanels";
import type { Identity, IdentityOptions } from "../src/features/identity/api";
import type { ToneOptions } from "../src/types";

let checks = 0;
/** بررسیِ آزمون: شرط را با پیامِ فارسی می‌سنجد و شمارِ بررسی‌ها را بالا می‌برد. */
const ok = (cond: unknown, msg: string) => {
  assert.ok(cond, msg);
  checks += 1;
};

/** React بینِ متن و عبارت‌های JSX نشانهٔ `<!-- -->` می‌گذارد؛ برای جست‌وجوی متن حذفش می‌کنیم. */
const text = (html: string) => html.replace(/<!-- -->/g, "");

const axes = { rate: 0, pitch: 0, bright: 0, loud: 0, pause: 1, variation: 0.5 };
const options: ToneOptions = {
  tones: [
    { key: "neutral", label: "بدونِ لحن (خنثی)", short: "همان‌طور که موتور می‌خواند.", fits: [], axes },
    { key: "warm_friendly", label: "گرم و صمیمی", short: "نرم و گرم.", fits: ["story"], axes },
    { key: "excited", label: "هیجان‌زده", short: "پرشور و تند.", fits: ["reel"], axes },
  ],
  intensities: [
    { key: "low", label: "کم", factor: 0.5 },
    { key: "medium", label: "متوسط", factor: 1 },
    { key: "high", label: "زیاد", factor: 1.5 },
  ],
  fine: { rate: { min: -15, max: 15, unit: "٪", label: "ریزتنظیمِ سرعت" }, pitch: { min: -2, max: 2, step: 0.1, unit: "نیم‌پرده", label: "ریزتنظیمِ زیروبمی" } },
  engines: { piper: { label: "Piper (آفلاین)", level: "native", native: ["سرعت"], post: ["زیروبمی"] }, gtts: { label: "gTTS", level: "post", native: [], post: ["همهٔ محورها"] } },
  note: "این یک تغییرِ اندازه‌گیری‌شده است، نه احساسِ واقعیِ انسان.",
};

// کمکی‌ها
assert.equal(toneLabel(options, { tone: "excited", tone_intensity: "high" }), "هیجان‌زده · زیاد");
assert.equal(toneLabel(options, { tone: "neutral", tone_intensity: "high" }), "بدونِ لحن (خنثی)");
assert.equal(toneLabel(options, { tone: "", tone_intensity: "high" }), "");
assert.deepEqual(toneBody(NO_TONE), {});
assert.deepEqual(toneBody({ tone: "excited", tone_intensity: "low", tone_rate: 3, tone_pitch: -0.5 }), { tone: "excited", tone_intensity: "low", tone_rate: 3, tone_pitch: -0.5 });
checks += 5;

// انتخابگر: بدونِ لحن ⇒ فقط کارت‌ها؛ با لحن ⇒ شدت و دو لغزنده
const none = renderToStaticMarkup(<ToneSelector options={options} value={NO_TONE} onChange={() => undefined} allowAuto autoLabel="خودکار" />);
ok(none.includes("data-testid=\"tone-warm_friendly\"") && none.includes("data-testid=\"tone-excited\""), "کارتِ هر لحن");
ok(none.includes("خودکار"), "گزینهٔ خودکار");
ok(!none.includes("intensity-high"), "بدونِ لحن شدت نشان داده نمی‌شود");
const hot = renderToStaticMarkup(<ToneSelector options={options} value={{ tone: "excited", tone_intensity: "high", tone_rate: 4, tone_pitch: 0 }} onChange={() => undefined} onHear={() => undefined} />);
ok(hot.includes("intensity-low") && hot.includes("intensity-high"), "شدت‌ها");
ok(hot.includes("ریزتنظیمِ سرعت") && hot.includes("ریزتنظیمِ زیروبمی"), "ریزتنظیم‌ها");
ok(hot.includes("tone-hear"), "دکمهٔ بشنو");
ok(hot.includes("aria-checked=\"true\""), "حالتِ انتخاب‌شده برای خواننده‌های صفحه");
ok(!hot.includes("tone-engines"), "راهنمای موتورها تا باز نشود نیست");

// فرمِ هویت
const identity: Identity = {
  goal: { primary: "sales", secondary: [], note: "" },
  niche: { topic: "قهوه", summary: "", include: ["قهوه"], exclude: ["سیاست"], keywords: ["اسپرسو"] },
  audience: { summary: "", age_min: null, age_max: null, gender: "", regions: [], interests: [], pain_points: [] },
  pillars: [{ key: "tips", label: "نکتهٔ دم‌آوری", share: 60, keywords: ["آسیاب"], tone: "", kinds: [], note: "" }],
  visual: { colors: ["#3B2A20"], fonts: [], look: "warm", filter: "", framing: "", caption: { length: "medium", emoji: "light", hashtag_min: 3, hashtag_max: 5, branded_hashtag: "قهوه_خانه", cta: "" } },
  voice: { tone: "warm_friendly", intensity: "medium", formality: "friendly" },
  rhythm: { posts_per_week: 3, reels_per_week: 2, stories_per_week: 5, days: [0, 2], hours: [] },
  never: [{ text: "ادعای بهترین", words: ["بهترین"] }],
};
const idOptions: IdentityOptions = {
  goals: [{ key: "sales", label: "فروش" }, { key: "education", label: "آموزش" }],
  caption_lengths: [{ key: "medium", label: "متوسط", min: 60, max: 700 }],
  emoji: [{ key: "light", label: "کم", max: 3 }],
  formality: [{ key: "friendly", label: "دوستانه" }],
  looks: [{ key: "warm", label: "گرم" }],
  framing: [{ key: "product", label: "محصول‌محور" }],
  channels: [{ key: "instagram", label: "اینستاگرام" }],
  weekdays: ["شنبه", "یکشنبه", "دوشنبه", "سه‌شنبه", "چهارشنبه", "پنجشنبه", "جمعه"],
  tones: options.tones,
  intensities: options.intensities,
};
const editor = text(renderToStaticMarkup(<IdentityEditor value={identity} onChange={() => undefined} options={idOptions} toneOptions={options} />));
for (const id of ["goal", "niche", "audience", "pillars", "visual", "voice", "rhythm", "never"]) ok(editor.includes(`data-testid="ci-section-${id}"`), `بخشِ ${id}`);
ok(editor.includes("pillar-tips") && editor.includes("نکتهٔ دم‌آوری"), "ستونِ محتوا");
ok(editor.includes("مجموعِ سهم‌ها: ۶۰٪"), "جمعِ سهم‌ها هشدار می‌دهد (۶۰ ≠ ۱۰۰)");
ok(editor.includes("never-0") && editor.includes("ادعای بهترین"), "قاعدهٔ هرگز نکن");
ok(editor.includes("tone-warm_friendly"), "انتخابگرِ لحن در بخشِ صدا");
ok(editor.includes("#3B2A20"), "رنگِ برند");

// گزارشِ نگهبان با اصلاحِ یک‌کلیکی
const report = {
  score: 54, topic: 40, style: 70, tone: 80, verdict: "drift" as const, pillar: "", matched: [], version: 2, fp: "x",
  warnings: [
    { code: "hashtag_over", axis: "style" as const, severity: "mid" as const, text: "۷ هشتگ دارد؛ سیاستِ کانال حداکثر ۵ است.", fix: { action: "trim_hashtags", label: "نگه‌داشتنِ ۵ هشتگِ اول", params: { max: 5 } } },
    { code: "topic_off", axis: "topic" as const, severity: "high" as const, text: "از حوزهٔ کانال بیرون رفته.", fix: null },
  ],
};
const view = text(renderToStaticMarkup(<ReportView report={report} onFix={() => undefined} />));
ok(view.includes("منحرف") && view.includes("۵۴"), "حکم و امتیاز");
ok(view.includes("fix-trim_hashtags") && view.includes("نگه‌داشتنِ ۵ هشتگِ اول"), "دکمهٔ اصلاحِ یک‌کلیکی");
ok(!view.includes("fix-null"), "هشدارِ بدونِ اصلاح دکمه ندارد");
const clean = renderToStaticMarkup(<ReportView report={{ ...report, verdict: "ok", score: 95, warnings: [] }} />);
ok(clean.includes("هشداری نیست"), "گزارشِ تمیز");

// «بازنویسی در حوزهٔ کانال» (۱۲/۲۰): روی کارِ برنامه دکمه دارد؛ در ابزارِ متنِ آزاد (`hide`) دکمه نه، راهنما بله
const refocus = { ...report, warnings: [{ code: "topic_off", axis: "topic" as const, severity: "high" as const, text: "از حوزهٔ کانال بیرون رفته.", fix: { action: "refocus_niche", label: "بازنویسی در حوزهٔ کانال (با هوش مصنوعی)", params: { needs: "item" } } }] };
const withBtn = text(renderToStaticMarkup(<ReportView report={refocus} onFix={() => undefined} />));
ok(withBtn.includes("fix-refocus_niche") && withBtn.includes("بازنویسی در حوزهٔ کانال"), "دکمهٔ بازنویسی در حوزه");
const hidden = text(renderToStaticMarkup(<ReportView report={refocus} onFix={() => undefined} hide={["refocus_niche"]} />));
ok(!hidden.includes("fix-refocus_niche") && hidden.includes("refocus-hint"), "ابزارِ متنِ آزاد: بی‌دکمه، با راهنما");

console.log(`tone-identity-ui: همهٔ ${checks} بررسی درست`);
