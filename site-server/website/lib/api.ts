/**
 * یک راهِ واحدِ فراخوانیِ بک‌اند با timeout یکسان (`ask`، `askReach`، `announce`).
 * نمادهای اصلی: ask()، askReach()، announce()، type Reach، reachOf().
 * وابسته به: lib/apiBase.ts.
 * استفاده می‌شود در: lib/blog.ts، lib/faq.ts، lib/proof.ts، lib/seoPages.ts، lib/showcase.ts، lib/site.ts.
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
 * sweep4 (2026-12-12): هر درخواست پیش از تسلیم یک تلاشِ دوباره دارد (مهلتِ بلندتر، کمی مکث)، فقط برای خطای اتصال/زمان/۵xx؛ ۴xx دوباره نمی‌رود.
 * هنگامِ ساختِ سایت (`next build`) تلاشِ دوباره نیست تا بک‌اندِ مرده ساخت را طولانی نکند.
 *
 * nmpolish (۱۴۰۵/۰۹/۲۸): علتِ واقعیِ پیامِ «backend unreachable» پس از ری‌استارت کندیِ بک‌اند نبود: بک‌اند در چند ده میلی‌ثانیه جواب می‌داد،
 * ولی جوابش «فهرستِ خالی» بود (هنوز نمونه‌کار/پرسش/مقاله‌ای در ادمین ثبت نشده). showcase/faq/blog «خالی» را با «در دسترس نیست» یکی می‌گرفتند و
 * همان پیامِ گمراه‌کننده را می‌نوشتند؛ برای همین گرم‌کردن و تلاشِ دوباره اثری نداشت. حالا `askReach` جدا می‌گوید بک‌اند جواب داد یا نه،
 * و `announce` سه حالت دارد: live / empty / unreachable.
 * Retries once with a longer timeout before falling back; never during `next build`.
 */
const ATTEMPT_TIMEOUTS_MS = process.env.NEXT_PHASE === "phase-production-build" ? [TIMEOUT_MS] : [TIMEOUT_MS, 20000];
/** مکث میانِ دو تلاش (میلی‌ثانیه). */
const RETRY_PAUSE_MS = 1500;

/**
 * نتیجهٔ یک پرسش از بک‌اند.
 * data: بدنهٔ JSON (یا null)؛ reached: آیا بک‌اند اصلاً جواب داد (۲xx یا ۴xx = بله؛ قطع/زمان/۵xx = نه).
 */
export type Reached<T> = { data: T | null; reached: boolean };

/**
 * تابع «askReach»: همان `ask` ولی می‌گوید بک‌اند جواب داد یا نه.
 * ورودی: pathname (زیرِ /api/v1)، revalidate (ثانیه)، tag (برچسبِ کشِ Next، اختیاری).
 * خروجی: Promise<Reached<T>> — data برای ۲xx، و reached=true برای هر جوابِ ۲xx/۴xx.
 * اثر جانبی: درخواستِ GET به بک‌اند (با کشِ Next)؛ تا ۲ تلاش.
 *
 * @param tag  names this data so Django can expire it the instant it changes
 *   (app/api/revalidate/route.ts). Without a tag the only way back is to wait
 *   out `revalidate`, which is what made an admin edit look like it had been
 *   ignored. The time window stays as the backstop.
 */
export async function askReach<T>(
  pathname: string,
  revalidate = 120,
  tag?: string,
): Promise<Reached<T>> {
  for (let attempt = 0; attempt < ATTEMPT_TIMEOUTS_MS.length; attempt++) {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), ATTEMPT_TIMEOUTS_MS[attempt]);
    try {
      const res = await fetch(`${BASE}/api/v1${pathname}`, {
        next: { revalidate, ...(tag ? { tags: [tag] } : {}) },
        signal: controller.signal,
      });
      if (res.ok) return { data: (await res.json()) as T, reached: true };
      if (res.status < 500) return { data: null, reached: true }; // 4xx: a real answer; asking again will not change it
    } catch {
      /* refused / timed out: the backend is probably still starting - try once more below */
    } finally {
      clearTimeout(timer);
    }
    if (attempt + 1 < ATTEMPT_TIMEOUTS_MS.length) await new Promise((resolve) => setTimeout(resolve, RETRY_PAUSE_MS));
  }
  return { data: null, reached: false };
}

/**
 * تابع «ask»: پرسش از بک‌اند؛ فقط داده را برمی‌گرداند (null یعنی «چیزی نیامد»، چه قطع چه ۴xx).
 * ورودی/خروجی: مثلِ `askReach`، ولی فقط data.
 * اثر جانبی: درخواستِ GET به بک‌اند.
 */
export async function ask<T>(
  pathname: string,
  revalidate = 120,
  tag?: string,
): Promise<T | null> {
  return (await askReach<T>(pathname, revalidate, tag)).data;
}

/**
 * حالتِ منبعِ داده برای لاگ:
 * live = از بک‌اند؛ empty = بک‌اند جواب داد ولی خالی بود (کپیِ مخزن نشان داده می‌شود)؛ unreachable = بک‌اند جواب نداد.
 */
export type Reach = "live" | "empty" | "unreachable";

/**
 * تابع «reachOf»: از نتیجهٔ `askReach` برای یک فهرست، حالتِ لاگ را می‌سازد.
 * ورودی: r — نتیجهٔ askReach برای یک آرایه.
 * خروجی: "live" اگر ردیف داشت، "empty" اگر بک‌اند جواب داد ولی ردیفی نبود، وگرنه "unreachable".
 */
export function reachOf(r: Reached<unknown[]>): Reach {
  if (r.data && r.data.length) return "live";
  return r.reached ? "empty" : "unreachable";
}

/** Said once per process per subject *and state*: a change of state (e.g. unreachable → live) is logged again. */
const said = new Set<string>();

/**
 * تابع «announce»: یک خطِ لاگ دربارهٔ منبعِ دادهٔ یک موضوع (هر موضوع/حالت یک بار در هر پروسه).
 * ورودی: subject (مثلاً "faq")، state (Reach؛ true = live، false = unreachable برای سازگاری با فراخوان‌های قدیمی)، detail.
 * خروجی: بدون مقدار.
 * اثر جانبی: لاگ در کنسول؛ فقط حالتِ unreachable هشدار (warn) است و فقط همان عبارتِ «backend unreachable» را دارد.
 */
export function announce(subject: string, state: Reach | boolean, detail: string) {
  const s: Reach = state === true ? "live" : state === false ? "unreachable" : state;
  const key = `${subject}:${s}`;
  if (said.has(key)) return;
  said.add(key);
  if (s === "live") {
    console.log(`[${subject}] ${detail} — from the API`);
  } else if (s === "empty") {
    console.log(
      `[${subject}] the backend answered with no rows yet — showing the copy in this repo (${detail}) ` +
        `until rows are added in the Django admin.`,
    );
  } else {
    console.warn(
      `[${subject}] backend unreachable — using the copy in this repo (${detail}). ` +
        `Edits made in the Django admin are NOT in this build.`,
    );
  }
}
