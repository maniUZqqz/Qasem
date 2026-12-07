/**
 * آزمونِ رندرِ «انتخابگرِ سرور» در بخشِ پیشرفتِ روشن‌شدن (بدونِ مرورگر): برای هر سرورِ پردازشِ فعال یک کارت (روشن/خاموش، آخرین ارتباط با رقمِ فارسی،
 * نسخه، کارهای در حالِ اجرا)، نشانِ سرورِ انتخاب‌شده، و پیوندِ «نمایشِ خودکار» فقط وقتی انتخاب دستی است؛ و اینکه هیچ نامِ مدل/نسخهٔ ثابتی در کد نیست.
 *
 *   cd frontend && node_modules/.bin/esbuild tests/compute-progress-nodes.test.tsx --bundle --platform=node --format=cjs --jsx=automatic --loader:.css=empty --outfile=/tmp/compute-progress-nodes.test.cjs
 *   node /tmp/compute-progress-nodes.test.cjs
 */
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";

import { renderToStaticMarkup } from "react-dom/server";

import { NodePicker, lastSeenText, type NodeCard } from "../src/features/tools/compute/rules/Progress";

let checks = 0;
const ok = (cond: unknown, msg: string) => {
  assert.ok(cond, msg);
  checks += 1;
};
const visible = (h: string) => h.replace(/<[^>]*>/g, " ").replace(/&[a-z]+;/g, " ").replace(/\s+/g, " ").trim();

const NOW = Date.now();            // NodePicker زمانِ «الان» را از ساعتِ واقعی می‌گیرد
const node = (over: Partial<NodeCard>): NodeCard => ({ id: 1, name: "node-a", online: false, last_seen: new Date(NOW - 30 * 3600e3).toISOString(), age_s: 108000, agent: "2.39", running: 0, selected: false, ...over });
const noop = () => undefined;

// ۱) دو سرور: یکی روشن، یکی خاموش — هر دو کارت دارند و جمع‌بندیِ «۱ از ۲»
const two = [node({ id: 5, name: "node-b", online: true, last_seen: new Date(NOW - 4000).toISOString(), running: 2, selected: true }), node({ id: 42, name: "node-a" })];
const h2 = renderToStaticMarkup(<NodePicker nodes={two} auto onPick={noop} />);
const t2 = visible(h2);
ok(h2.includes('data-testid="progress-nodes"'), "بخشِ سرورها هست");
ok(h2.includes('data-node="5"') && h2.includes('data-node="42"'), "برای هر دو سرور کارت هست");
ok(h2.includes('data-online="1"') && h2.includes('data-online="0"'), "وضعِ روشن/خاموشِ هر کدام");
ok(t2.includes("روشن") && t2.includes("خاموش"), "برچسب‌های روشن و خاموش");
ok(t2.includes("۱ از ۲ روشن است"), "جمع‌بندیِ «۱ از ۲» با رقمِ فارسی: " + t2);
ok(t2.includes("هر کدام روشن باشد کارها را انجام می‌دهد"), "جمله‌ای که می‌گوید خاموشِ یکی دیگری را منتظر نگه نمی‌دارد");
ok(t2.includes("۱ روز پیش"), "آخرینِ ارتباطِ سرورِ خاموش (۳۰ ساعت ⇒ «۱ روز») با رقمِ فارسی: " + t2);
ok(t2.includes("۲ کار در حالِ اجرا"), "کارهای در حالِ اجرایِ سرورِ روشن");
ok(/aria-pressed="true"[^>]*data-node="5"|data-node="5"[^>]*aria-pressed="true"|nmr-node selected/.test(h2), "سرورِ انتخاب‌شده نشان دارد");
ok(!t2.includes("نمایشِ خودکار"), "در حالتِ خودکار پیوندِ «نمایشِ خودکار» نیست");
ok(!/[0-9]/.test(t2.replace(/2\.39/g, "")), "هیچ رقمِ لاتینی در متنِ دیده‌شده نیست (جز نسخهٔ نرم‌افزار): " + t2);

// ۲) انتخابِ دستی ⇒ پیوندِ بازگشت به «خودکار»
const manual = renderToStaticMarkup(<NodePicker nodes={two} auto={false} onPick={noop} />);
ok(manual.includes('data-testid="progress-auto"') && visible(manual).includes("نمایشِ خودکار"), "پس از انتخابِ دستی راهِ برگشت به خودکار هست");

// ۳) هیچ سرور / یک سرور / هرگز وصل‌نشده
const none = visible(renderToStaticMarkup(<NodePicker nodes={[]} auto onPick={noop} />));
ok(none.includes("هنوز سروری ثبت نشده"), "بدونِ سرور پیامِ فارسی");
const one = renderToStaticMarkup(<NodePicker nodes={[node({ id: 9, name: "solo", online: true, selected: true, last_seen: new Date(NOW - 2000).toISOString() })]} auto onPick={noop} />);
ok(one.includes('data-node="9"') && !visible(one).includes("نمایشِ خودکار"), "یک سرور هم کارت دارد و پیوندِ خودکار ندارد");
ok(lastSeenText({ last_seen: "", online: false }) === "هرگز وصل نشده", "هرگز وصل نشده");
ok(lastSeenText({ last_seen: new Date(NOW - 5000).toISOString(), online: true }, NOW) === "همین الان", "همین الان");
ok(lastSeenText({ last_seen: new Date(NOW + 120e3).toISOString(), online: true }, NOW) === "همین الان", "ساعتِ گرهٔ جلوتر از سایت ⇒ همین الان");
ok(lastSeenText({ last_seen: new Date(NOW - 2 * 86400e3 - 3600e3).toISOString(), online: false }, NOW) === "۲ روز پیش", "روز با رقمِ فارسی");

// ۴) در کدِ بخشِ پیشرفت نامِ مدلِ ثابت یا نسخهٔ ثابت نیست
const src = readFileSync(resolve(process.cwd(), "src/features/tools/compute/rules/Progress.tsx"), "utf8");
for (const bad of ["qwen3", "qwq", "DESKTOP-", "۲٫۱۰", "2.10"]) ok(!src.includes(bad), `«${bad}» در Progress.tsx نیست`);

console.log(`compute-progress-nodes: همهٔ ${checks} بررسی درست`);
