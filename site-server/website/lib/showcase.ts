/**
 * نمونه‌کارهای واقعی از ادمین با پشتیبانِ همراهِ کد (`getWorks`).
 * نمادهای اصلی: type Work، getWorks()، getFeaturedWork().
 * وابسته به: @/content/showcase/works.json، lib/api.ts، lib/i18n.ts.
 * استفاده می‌شود در: app/[locale]/page.tsx، app/[locale]/showcase/page.tsx.
 */

/**
 * The real outputs, from the admin — with the shipped copy as the fallback.
 *
 * **One video per work, not five.** The pipeline renders in five-second shots
 * whose last frame is the next shot's first frame, so they are one continuous
 * take that happens to arrive as five files. The site used to render them as
 * five `<video>` tags autoplaying side by side, which showed a visitor our
 * rendering architecture rather than our work — and made a twenty-five second
 * result look like five disconnected clips.
 *
 * They are stitched now: `python manage.py stitch_showcase` on the backend,
 * `node scripts/sync-showcase.mjs` for the copy in this repo. Both produce one
 * file, and this module only ever exposes `video` — singular, on purpose, so a
 * future page cannot go back to rendering a strip.
 */
import works from "@/content/showcase/works.json";

import { announce, askReach, reachOf } from "./api";
import type { Locale } from "./i18n";

/**
 * نوع داده «Work».
 * فیلدها (9): id، category، product، image، video?، videoPoster?، caption، segmentCount، featured?.
 */
export type Work = {
  id: string;
  category: string;
  product: string;
  image: string;
  /** عکسِ ورودیِ خامِ همین نمونه («قبل»)؛ هر وقت باشد کنارِ خروجی نشان داده می‌شود. */
  input?: string;
  /** The stitched video. Absent when a work has no video yet. */
  video?: string;
  /** Shown before the video is played, so the card is not a black rectangle. */
  videoPoster?: string;
  caption: string;
  /** How many five-second shots it was stitched from. `0` when unknown.
   *  Worth showing: it is the part people do not believe. */
  segmentCount: number;
  featured?: boolean;
};

/** نوعِ «ApiWork»: یک ردیفِ /api/v1/site/showcase/ (فارسی و انگلیسی کنارِ هم). */
type ApiWork = {
  id: string;
  category: string;
  categoryEn: string;
  product: string;
  productEn: string;
  image: string | null;
  input?: string | null;
  video: string | null;
  videoPoster: string | null;
  caption: string;
  captionEn: string;
  featured: boolean;
  segmentCount: number;
};

/** نوعِ «FileWork»: یک ردیفِ content/showcase/works.json (کپیِ همراهِ کد). */
type FileWork = {
  id: string;
  category: string;
  product: string;
  image: string;
  input?: string;
  video?: string;
  videoPoster?: string;
  segmentCount?: number;
  caption: string;
};

/** سرتیترِ جامانده‌ی «کپشن:» (از خروجیِ قدیمی) را از متنِ کپشن برمی‌دارد. */
function cleanCaption(text: string): string {
  return (text || "").replace(/^\s*کپشن\s*[::]\s*$\r?\n(\r?\n)?/m, "");
}

/**
 * تابع «fromApi»: API from.
 * ورودی: row: ApiWork، locale: Locale.
 * خروجی: Work.
 */
function fromApi(row: ApiWork, locale: Locale): Work {
  const en = locale === "en";
  return {
    id: row.id,
    category: (en && row.categoryEn) || row.category,
    product: (en && row.productEn) || row.product,
    image: row.image ?? "",
    input: row.input ?? undefined,
    video: row.video ?? undefined,
    videoPoster: row.videoPoster ?? row.image ?? undefined,
    caption: cleanCaption((en && row.captionEn) || row.caption),
    segmentCount: row.segmentCount ?? 0,
    featured: row.featured,
  };
}

/**
 * تابع «fromFiles»: فایلِ from.
 * خروجی: Work[].
 */
function fromFiles(): Work[] {
  return (works as FileWork[]).map((w, i) => ({
    id: w.id,
    category: w.category,
    product: w.product,
    image: w.image,
    input: w.input,
    video: w.video,
    videoPoster: w.videoPoster ?? w.image,
    caption: cleanCaption(w.caption),
    segmentCount: w.segmentCount ?? 0,
    // Whichever shipped work has a video is the one the home page can honestly
    // use for "one product, three outputs".
    featured: Boolean(w.video) || i === 0,
  }));
}

/**
 * تابع «getWorks»: دریافتِ کار.
 * ورودی: locale?: Locale.
 * خروجی: Promise ⇐ Promise<Work[]>.
 */
export async function getWorks(locale: Locale = "fa"): Promise<Work[]> {
  // nmpolish: «جوابِ خالی» (هنوز نمونه‌کاری در ادمین نیست) از «بک‌اند در دسترس نیست» جداست؛ هر دو کپیِ مخزن را نشان می‌دهند ولی لاگشان فرق دارد.
  const r = await askReach<ApiWork[]>("/site/showcase/", 300, "showcase");
  const rows = r.data;
  if (rows && rows.length) {
    announce("showcase", "live", `${rows.length} works`);
    return rows.map((row) => fromApi(row, locale));
  }
  const files = fromFiles();
  announce("showcase", reachOf(r), `${files.length} works`);
  return files;
}

/** تابع «getFeaturedWork»: نمونه‌کارِ صفحهٔ اصلی (برگزیدهٔ ویدیودار ⇐ هر ویدیودار ⇐ برگزیده ⇐ اولی). ورودی: locale؛ خروجی: Promise<Work | null>.
 *
 *  The one shown on the home page. Falls back to the first work with a video,
 *  then to the first work at all — a home page with an empty slot where the
 *  sample should be is worse than one showing a poster without a video. */
export async function getFeaturedWork(locale: Locale = "fa"): Promise<Work | null> {
  const all = await getWorks(locale);
  return (
    all.find((w) => w.featured && w.video) ??
    all.find((w) => w.video) ??
    all.find((w) => w.featured) ??
    all[0] ??
    null
  );
}
