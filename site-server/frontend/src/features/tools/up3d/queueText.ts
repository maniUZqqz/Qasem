/**
 * متنِ «در صف بگذار» وقتی کارگرِ مناسب (GPU) آنلاین نیست.
 * نمادهای اصلی: estimateText()، queueNote()، queuedText()، waitText().
 * وابسته به: features/tools/up3d/format.ts، features/tools/up3d/types.ts.
 * استفاده می‌شود در: features/tools/up3d/editor/QualityPanel.tsx، features/tools/up3d/shared.tsx،
 * frontend/tests/up3d-queue.test.ts.
 */

import { dur, faDigits as fa } from "./format";
import type { Estimate, Job } from "./types";

/**
 * متنِ «در صف بگذار»: وقتی کارگرِ مناسب (معمولاً GPU) آنلاین نیست، کار در صفِ ماندگار می‌ماند و بی‌هیچ کاری از مالک
 * (به‌روزرسانیِ خودکار ⇐ نصبِ Blender ⇐ رندر) وقتی سرورِ پردازش روشن شد اجرا می‌شود. این‌ها فقط توابعِ خالص‌اند (آزمون: tests/up3d-queue.test.ts).
 */

/** جملهٔ تخمین برای یک پروفایل (در کارتِ پروفایل و در خلاصه). */
export function estimateText(e: Estimate | undefined): { text: string; tone: "ok" | "warn" | "bad" | "neutral" } {
  if (!e) return { text: "در حالِ تخمین…", tone: "neutral" };
  if (e.available) return { text: `${fa(e.frames)} فریم · ~${dur(e.seconds)} روی ${e.worker}`, tone: "ok" };
  if (e.cpu_seconds)
    return { text: `${fa(e.frames)} فریم · کارگرِ GPU آنلاین نیست · در صف می‌ماند تا روشن شود (یا روی CPU ِ سرور ~${dur(e.cpu_seconds)})`, tone: "warn" };
  return { text: `${fa(e.frames)} فریم · هیچ کارگری آنلاین نیست · در صف می‌ماند تا کارگری آنلاین شود`, tone: "warn" };
}

/** دقیقاً منتظرِ چه چیزی هستیم؟ (از وضعیتِ سرورهای پردازشِ GPU که تخمین گزارش کرده) */
export function queueNote(e: Estimate | undefined): string {
  const nodes = e?.gpu_nodes || [];
  if (nodes.length === 0) return "کار در صفِ ماندگار می‌ماند و وقتی یک کارگرِ مناسب آنلاین شد خودکار اجرا می‌شود.";
  const lines = nodes.map((n) => {
    // sweep4: نصبِ ناموفقِ Blender (معمولاً قطعیِ اینترنتِ سرورِ پردازش) دیگر «در حالِ نصب» یا «همین که روشن شود کار را برمی‌دارد» گفته نمی‌شود
    if (!n.online) {
      if (n.install === "failed")
        return `سرورِ پردازشِ ${n.name} آفلاین است و نصبِ خودکارِ Blender روی آن ناتمام مانده (آخرین تلاش ناموفق بود)؛ همین که روشن شود دوباره امتحان می‌کند و بعد از آن این رندر را اجرا می‌کند.`;
      return `سرورِ پردازشِ ${n.name} آفلاین است؛ همین که روشن شود، خودش را به‌روز می‌کند، Blender را نصب می‌کند و این رندر را اجرا می‌کند — کاری از شما لازم نیست.`;
    }
    if (!n.via_queue) return `سرورِ پردازشِ ${n.name} آنلاین است و در حالِ به‌روزرسانیِ خودکار؛ بعد از آن کار را برمی‌دارد.`;
    if (n.install === "failed") return `سرورِ پردازشِ ${n.name}: نصبِ خودکارِ Blender ناموفق بود (معمولاً قطعیِ اینترنتِ آن)؛ خودش دوباره تلاش می‌کند و رندر بعد از نصب شروع می‌شود.`;
    if (n.install && n.install !== "ready") return `سرورِ پردازشِ ${n.name}: Blender در حالِ نصبِ خودکار است؛ بعد از آن رندر شروع می‌شود.`;
    return `سرورِ پردازشِ ${n.name} آماده است؛ کار به نوبتِ کارتِ گرافیک (یکی‌یکی با کارهای سنگینِ دیگر) اجرا می‌شود.`;
  });
  return lines.join(" ");
}

/**
 * پیامِ کوتاهِ بعد از ساختنِ یک کار (توست). درست بعد از ساخت کار هنوز مالِ خودِ پنل است و `waiting` ندارد؛
 * پس اگر تخمین گفته بود کارگری آماده نیست، همان را می‌گوییم (کار نمی‌پرد و خودکار اجرا می‌شود).
 */
export function queuedText(j: Job, e?: Estimate): string {
  const w = j.waiting;
  if (!w && e && !e.available) return `کار #${fa(j.id)} در صفِ انتظار گذاشته شد؛ ${queueNote(e)}`;
  if (!w || w.eligible.length > 0) return `کار #${fa(j.id)} در صف گذاشته شد`;
  if (w.node_queue && w.node_queue.length > 0) return `کار #${fa(j.id)} در صفِ سرورِ پردازشِ ${w.node_queue.join("، ")} است و خودکار اجرا می‌شود`;
  const nodes = w.gpu_nodes || [];
  if (nodes.length > 0)
    return `کار #${fa(j.id)} در صفِ انتظار ماند؛ وقتی سرورِ پردازشِ ${nodes.map((n) => n.name).join("، ")} روشن شد خودکار اجرا می‌شود`;
  return `کار #${fa(j.id)} در صفِ انتظار ماند؛ وقتی کارگری آنلاین شد خودکار اجرا می‌شود`;
}

/**
 * nmpolish (۱۴۰۵/۰۹/۲۸): وضعیتِ یکسانِ کارِ بی‌کارگر برای هر جای پنل (سرصفحه، کادرِ وضعیت، هشدار، فهرستِ کارها).
 * ورودی: job. خروجی: null وقتی کار منتظرِ کارگر نیست؛ وگرنه { text: جملهٔ کامل، badge: برچسبِ کوتاه، tone }.
 * متن از سرور می‌آید (`waiting.status` = services.waiting_status ⇐ compute.install_wait.status_fa)؛ سرورِ قدیمی که آن را ندارد ⇒ جملهٔ جایگزینِ فارسی.
 */
export function waitText(j: Pick<Job, "waiting">): { text: string; badge: string; tone: "info" | "warn" } | null {
  const w = j.waiting;
  if (!w) return null;
  if (w.status) return { text: w.status, badge: w.badge || "در صف", tone: w.tone || "info" };
  if (w.eligible.length > 0)
    return { text: `کارگرِ «${w.eligible.join("، ")}» آماده است؛ کار تا چند ثانیهٔ دیگر شروع می‌شود`, badge: "در انتظارِ گرفتنِ کار", tone: "info" };
  if ((w.node_queue || []).length > 0 || (w.gpu_nodes || []).length > 0)
    return { text: "در صف — منتظرِ سرورِ پردازش؛ با روشن‌بودنِ آن خودکار اجرا می‌شود", badge: "در صفِ سرورِ پردازش", tone: "info" };
  if (w.needs_gpu && !w.allow_cpu)
    return { text: "در صف — این کیفیت کارتِ گرافیک می‌خواهد و هیچ کارگرِ GPU آنلاین نیست؛ با آنلاین شدنِ آن خودکار اجرا می‌شود", badge: "منتظرِ کارگرِ GPU", tone: "warn" };
  return { text: "در صف — هیچ کارگری آنلاین نیست؛ با آنلاین شدنِ یک کارگر خودکار اجرا می‌شود", badge: "منتظرِ کارگر", tone: "warn" };
}
