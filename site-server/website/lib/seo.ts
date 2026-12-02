/**
 * کمکی‌های داده‌ساختار (Organization، WebSite، BreadcrumbList، …) و `SITE_URL`.
 * نمادهای اصلی: SITE_URL، abs()، organization()، website()، breadcrumbs()، offers()، howTo()،
 * faqPage()، ….
 * وابسته به: lib/content.ts، lib/i18n.ts.
 * استفاده می‌شود در: app/[locale]/about/page.tsx، app/[locale]/blog/[slug]/page.tsx،
 * app/[locale]/blog/category/[slug]/page.tsx، app/[locale]/blog/page.tsx و 27 فایل دیگر.
 */

/**
 * Structured data helpers.
 *
 * Google reads these to build rich results — a price shown in search, an FAQ
 * expanded under the link, a breadcrumb trail. Each builder returns a plain
 * object; the caller drops it into a <script type="application/ld+json">.
 */
import { siteFor } from "./content";
import { DEFAULT_LOCALE, LOCALE_META, localePath, type Locale } from "./i18n";

/**
 * The builders that name the organisation take an optional `site`.
 *
 * They are synchronous, and the settings now come from the backend, which is
 * not. Rather than turn every JSON-LD helper async — and with it every page
 * that builds a breadcrumb — the two callers that already awaited the
 * settings hand them in. Everything else keeps the shipped copy, which is the
 * same text until somebody edits it in the admin.
 */
type SiteLike = Pick<
  ReturnType<typeof siteFor>,
  "name" | "nameEn" | "oneLiner" | "email" | "instagram"
>;

/**
 * ثابت «SITE_URL»: نشانیِ سایت.
 */
export const SITE_URL = process.env.NEXT_PUBLIC_SITE_URL || "https://nmarketing.ir";

/**
 * تابع «abs»: abs.
 * ورودی: path = "".
 * خروجی: string.
 */
export function abs(path = ""): string {
  return `${SITE_URL}${path}`;
}

/**
 * تابع «organization»: organization.
 * ورودی: locale?: Locale، override?: SiteLike.
 * خروجی: شیء {"@context", "@type", name, alternateName, url, logo, email, sameAs, …}.
 */
export function organization(locale: Locale = DEFAULT_LOCALE, override?: SiteLike) {
  const site = override ?? siteFor(locale);
  return {
    "@context": "https://schema.org",
    "@type": "Organization",
    name: site.name,
    alternateName: site.nameEn,
    url: abs(localePath(locale, "/")),
    logo: abs("/icon.png"),
    email: site.email,
    sameAs: [site.instagram],
    description: site.oneLiner,
    areaServed: { "@type": "Country", name: locale === "fa" ? "ایران" : "Iran" },
  };
}

/**
 * تابع «website»: website.
 * ورودی: locale?: Locale، override?: SiteLike.
 * خروجی: شیء {"@context", "@type", name, url, inLanguage, publisher}.
 */
export function website(locale: Locale = DEFAULT_LOCALE, override?: SiteLike) {
  const site = override ?? siteFor(locale);
  return {
    "@context": "https://schema.org",
    "@type": "WebSite",
    name: site.name,
    url: abs(localePath(locale, "/")),
    inLanguage: LOCALE_META[locale].htmlLang,
    publisher: { "@type": "Organization", name: site.name },
  };
}

/** Breadcrumbs help Google show the section instead of a bare URL. */
export function breadcrumbs(
  trail: { name: string; path: string }[],
  locale: Locale = DEFAULT_LOCALE,
) {
  const home = locale === "fa" ? "خانه" : "Home";
  return {
    "@context": "https://schema.org",
    "@type": "BreadcrumbList",
    itemListElement: [{ name: home, path: "/" }, ...trail].map((item, i) => ({
      "@type": "ListItem",
      position: i + 1,
      name: item.name,
      item: abs(localePath(locale, item.path)),
    })),
  };
}

/** One offer per plan, so search can show the real starting price. */
export function offers(
  plans: { name: string; slug: string; price_toman: number; description: string }[],
  override?: SiteLike,
) {
  const site = override ?? siteFor(DEFAULT_LOCALE);
  return {
    "@context": "https://schema.org",
    "@type": "Product",
    name: site.name,
    description: site.oneLiner,
    brand: { "@type": "Brand", name: site.name },
    offers: plans.map((p) => ({
      "@type": "Offer",
      name: p.name,
      price: p.price_toman,
      priceCurrency: "IRR",
      description: p.description,
      url: abs(`/pricing#${p.slug}`),
      availability: "https://schema.org/InStock",
      priceValidUntil: `${new Date().getFullYear() + 1}-01-01`,
    })),
  };
}

/**
 * تابع «howTo»: how to.
 * ورودی: steps: { title: string; desc: string }[].
 * خروجی: شیء {"@context", "@type", name, description, step}.
 */
export function howTo(steps: { title: string; desc: string }[]) {
  return {
    "@context": "https://schema.org",
    "@type": "HowTo",
    name: "چطور با NMarketing محتوای تبلیغاتی بسازیم",
    description: "از ثبت فروشگاه تا انتشار خودکار در اینستاگرام.",
    step: steps.map((s, i) => ({
      "@type": "HowToStep",
      position: i + 1,
      name: s.title,
      text: s.desc,
    })),
  };
}

/**
 * تابع «faqPage»: صفحهٔ پرسش‌های متداول.
 * ورودی: items: { q: string; a: string }[].
 * خروجی: شیء {"@context", "@type", mainEntity}.
 */
export function faqPage(items: { q: string; a: string }[]) {
  return {
    "@context": "https://schema.org",
    "@type": "FAQPage",
    mainEntity: items.map((f) => ({
      "@type": "Question",
      name: f.q,
      acceptedAnswer: { "@type": "Answer", text: f.a },
    })),
  };
}

/**
 * تابع «blogPosting»: blog posting.
 * ورودی: post: { title: string; description: str….
 * خروجی: شیء {"@context", "@type", headline, description, datePublished, keywords, inLanguage,
 * author, …}.
 */
export function blogPosting(post: {
  title: string;
  description: string;
  date: string;
  author: string;
  slug: string;
  tags: string[];
}) {
  return {
    "@context": "https://schema.org",
    "@type": "BlogPosting",
    headline: post.title,
    description: post.description,
    datePublished: post.date,
    keywords: post.tags.join(", "),
    inLanguage: "fa-IR",
    author: { "@type": "Organization", name: post.author },
    publisher: {
      "@type": "Organization",
      name: siteFor(DEFAULT_LOCALE).name,
      logo: { "@type": "ImageObject", url: abs("/icon.png") },
    },
    mainEntityOfPage: { "@type": "WebPage", "@id": abs(`/blog/${post.slug}`) },
  };
}

/** Small component-free helper so pages stay tidy. */
export function jsonLd(data: unknown) {
  return {
    type: "application/ld+json",
    dangerouslySetInnerHTML: { __html: JSON.stringify(data) },
  };
}
