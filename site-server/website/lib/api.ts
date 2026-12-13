/**
 * یک راهِ واحدِ فراخوانیِ بک‌اند با timeout یکسان (`ask`، `announce`).
 * نمادهای اصلی: ask()، announce().
 * وابسته به: lib/apiBase.ts.
 * استفاده می‌شود در: lib/blog.ts، lib/faq.ts، lib/proof.ts، lib/seoPages.ts و 2 فایل دیگر.
 */

/**
 * One way to ask the backend, so every caller times out the same way.
 *
 * `lib/blog.ts` and `lib/plans.ts` each grew their own copy of this, with
 * different timeouts and different revalidate windows — which meant a slow
 * backend produced a site that was partly fresh and partly a month old, and
 * nothing in the build log said which parts.
 *
 * The rule everywhere: **a dead backend falls back to what is in the repo, it
 * never fails the build.** The public site is SEO surface. Shipping a page
 * with last week's FAQ beats shipping a page with no FAQ, and beats a red
 * build that ships nothing at all.
 */
import { internalApiBase } from "./apiBase";

const BASE = internalApiBase();

/** Long enough to ride out a cold first query, short enough that a build does
 *  not hang on a sick backend. */
const TIMEOUT_MS = 8000;

/**
 * sweep4 (2026-12-12): پس از ری‌استارتِ سرویس‌ها، چند دقیقه بک‌اندِ شلوغ/کند دیرتر از ۸ ثانیه جواب می‌دهد؛ سه صفحه (نمونه‌کارها، پرسش‌ها، وبلاگ)
 * نسخهٔ «کپیِ داخلِ مخزن» را ساختند و Next همان را تا پایانِ revalidate نگه داشت («backend unreachable — using the copy in this repo»).
 * حالا هر درخواست پیش از تسلیم یک تلاشِ دوباره دارد (مهلتِ بلندتر، کمی مکث)، و فقط برای خطای اتصال/زمان/۵xx (بک‌اندی که بالا می‌آید)؛ ۴xx دوباره نمی‌رود.
 * هنگامِ ساختِ سایت (`next build`) تلاشِ دوباره نیست تا بک‌اندِ مرده ساخت را طولانی نکند.
 * Retries once with a longer timeout (a backend that is still warming up after a restart) before falling back; never during `next build`.
 */
const ATTEMPT_TIMEOUTS_MS = process.env.NEXT_PHASE === "phase-production-build" ? [TIMEOUT_MS] : [TIMEOUT_MS, 20000];
/** مکث میانِ دو تلاش (میلی‌ثانیه). */
const RETRY_PAUSE_MS = 1500;

/**
 * @param tag  names this data so Django can expire it the instant it changes
 *   (app/api/revalidate/route.ts). Without a tag the only way back is to wait
 *   out `revalidate`, which is what made an admin edit look like it had been
 *   ignored. The time window stays as the backstop.
 */
export async function ask<T>(
  pathname: string,
  revalidate = 120,
  tag?: string,
): Promise<T | null> {
  for (let attempt = 0; attempt < ATTEMPT_TIMEOUTS_MS.length; attempt++) {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), ATTEMPT_TIMEOUTS_MS[attempt]);
    try {
      const res = await fetch(`${BASE}/api/v1${pathname}`, {
        next: { revalidate, ...(tag ? { tags: [tag] } : {}) },
        signal: controller.signal,
      });
      if (res.ok) return (await res.json()) as T;
      if (res.status < 500) return null; // 4xx: a real answer; asking again will not change it
    } catch {
      /* refused / timed out: the backend is probably still starting - try once more below */
    } finally {
      clearTimeout(timer);
    }
    if (attempt + 1 < ATTEMPT_TIMEOUTS_MS.length) await new Promise((resolve) => setTimeout(resolve, RETRY_PAUSE_MS));
  }
  return null;
}

/** Said once per build per subject, not once per page that asks. */
const said = new Set<string>();

/**
 * تابع «announce»: announce.
 * ورودی: subject: string، live: boolean، detail: string.
 * خروجی: بدون مقدار.
 * اثر جانبی: لاگ در کنسول.
 */
export function announce(subject: string, live: boolean, detail: string) {
  if (said.has(subject)) return;
  said.add(subject);
  if (live) {
    console.log(`[${subject}] ${detail} — from the API`);
  } else {
    console.warn(
      `[${subject}] backend unreachable — using the copy in this repo (${detail}). ` +
        `Edits made in the Django admin are NOT in this build.`,
    );
  }
}
