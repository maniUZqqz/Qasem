/**
 * پرسش‌های متداول از ادمین با پشتیبانِ نسخهٔ همراهِ کد.
 * نمادهای اصلی: type Question، type FaqGroup، getFaq()، getFaqGroups()، getHomeFaq().
 * وابسته به: lib/api.ts، lib/content.ts، lib/i18n.ts.
 * استفاده می‌شود در: app/[locale]/faq/page.tsx، app/[locale]/page.tsx،
 * app/[locale]/pricing/page.tsx.
 */

/**
 * The FAQ, from the admin — with the shipped copy as the fallback.
 *
 * Grouped, because `سایت عمومی.md` §14 asks for sections (محصول، هوش مصنوعی،
 * قیمت، امنیت، فروش) and a flat list would have to guess them back from the
 * text. The fallback has no groups to guess with, so it renders as one
 * section — a page with every answer on it and no headings, rather than a page
 * with headings the backend never agreed to.
 *
 * The home page shows only the handful marked `on_home`: those are the
 * questions that decide whether somebody keeps reading, and they are picked in
 * the admin rather than by `slice(0, 4)` here.
 */
import { announce, askReach, reachOf, type Reach } from "./api";
import { contentFor } from "./content";
import type { Locale } from "./i18n";

/** نوعِ «Question»: یک پرسش و پاسخ. */
export type Question = { q: string; a: string };

/** نوعِ «FaqGroup»: یک بخشِ صفحهٔ پرسش‌ها (کلید، عنوان، پرسش‌ها). */
export type FaqGroup = { key: string; label: string; items: Question[] };

/** نوعِ «ApiFaq»: یک ردیفِ /api/v1/site/faq/. */
type ApiFaq = {
  group: string;
  groupLabel: string;
  q: string;
  a: string;
  qEn: string;
  aEn: string;
  onHome: boolean;
};

const LABELS_EN: Record<string, string> = {
  PRODUCT: "Product",
  AI: "AI",
  PRICING: "Pricing",
  SECURITY: "Security",
  SALES: "Sales",
};

/**
 * تابع «localise»: localise.
 * ورودی: row: ApiFaq، locale: Locale.
 * خروجی: Question.
 */
function localise(row: ApiFaq, locale: Locale): Question {
  const en = locale === "en";
  return { q: (en && row.qEn) || row.q, a: (en && row.aEn) || row.a };
}

/**
 * تابع «rows»: پرسش‌های منتشرشده را از بک‌اند می‌گیرد.
 * ورودی: locale: Locale، homeOnly: boolean (فقط پرسش‌های صفحهٔ اصلی).
 * خروجی: Promise<{ data, reach }> — data فهرستِ ناخالی یا null؛ reach حالتِ منبع برای لاگ
 * (nmpolish: «empty» = بک‌اند جواب داد ولی پرسشی ثبت نشده؛ «unreachable» = جواب نداد).
 */
async function rows(locale: Locale, homeOnly: boolean): Promise<{ data: ApiFaq[] | null; reach: Reach }> {
  const r = await askReach<ApiFaq[]>(
    `/site/faq/${homeOnly ? "?home=1" : ""}`,
    300,
    "settings",
  );
  const reach = reachOf(r);
  return { data: reach === "live" ? r.data : null, reach };
}

/**
 * تابع «getFaq»: همهٔ پرسش‌های منتشرشده، بی‌گروه (برای دادهٔ ساختاریافتهٔ FAQPage)؛ اگر بک‌اند پرسشی نداد، کپیِ مخزن.
 * ورودی: locale. خروجی: Promise<Question[]>. اثر جانبی: یک خطِ لاگِ منبع (announce).
 *
 * Every published question, flat. Used for the FAQPage structured data, which
 * has no notion of sections. */
export async function getFaq(locale: Locale): Promise<Question[]> {
  const { data, reach } = await rows(locale, false);
  if (data) {
    announce("faq", "live", `${data.length} questions`);
    return data.map((r) => localise(r, locale));
  }
  const local = contentFor(locale).faq;
  announce("faq", reach, `${local.length} questions`);
  return local.map((f) => ({ q: f.q, a: f.a }));
}

/**
 * تابع «getFaqGroups»: همان پرسش‌ها در بخش‌هایی که صفحهٔ پرسش‌ها نشان می‌دهد؛ بی‌دادهٔ بک‌اند یک بخشِ بی‌عنوان از کپیِ مخزن.
 * ورودی: locale. خروجی: Promise<FaqGroup[]>. اثر جانبی: لاگِ منبع (announce).
 * The same questions, in the sections the FAQ page renders. */
export async function getFaqGroups(locale: Locale): Promise<FaqGroup[]> {
  const { data } = await rows(locale, false);
  if (!data) {
    // One unlabelled section: the fallback copy has no groups, and inventing
    // them here would put answers under headings nobody chose.
    return [{ key: "ALL", label: "", items: (await getFaq(locale)) }];
  }
  announce("faq", "live", `${data.length} questions`);

  const out: FaqGroup[] = [];
  for (const row of data) {
    const label =
      locale === "en" ? LABELS_EN[row.group] ?? row.groupLabel : row.groupLabel;
    let group = out.find((g) => g.key === row.group);
    if (!group) {
      group = { key: row.group, label, items: [] };
      out.push(group);
    }
    group.items.push(localise(row, locale));
  }
  return out;
}

/**
 * تابع «getHomeFaq»: چند پرسشِ صفحهٔ اصلی (انتخابِ ادمین)؛ بی‌دادهٔ بک‌اند ۴ پرسشِ اولِ کپیِ مخزن.
 * ورودی: locale. خروجی: Promise<Question[]>. اثر جانبی: ندارد (لاگ را getFaq می‌نویسد).
 * The few that belong on the home page, chosen in the admin. */
export async function getHomeFaq(locale: Locale): Promise<Question[]> {
  const { data } = await rows(locale, true);
  if (data) return data.map((r) => localise(r, locale));
  return contentFor(locale).faq.slice(0, 4).map((f) => ({ q: f.q, a: f.a }));
}
