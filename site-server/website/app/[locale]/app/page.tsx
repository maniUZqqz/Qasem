/**
 * صفحهٔ «برنامهٔ گوشی»: دکمهٔ دانلودِ اندروید، QR برای رایانه، قدم‌های نصب و «چه چیزی تازه است».
 * نمادهای اصلی: generateStaticParams()، generateMetadata()، default MobileAppPage().
 * وابسته به: lib/mobileApp.ts (نسخه از بک‌اند)، ./copy.ts، components/SectionHead.tsx، components/JsonLd.tsx.
 * توسط فریم‌ورک Next.js بر پایهٔ نامِ فایل/مسیر بارگذاری می‌شود (import مستقیم ندارد).
 */

import type { Metadata } from "next";
import { notFound } from "next/navigation";

import JsonLd from "@/components/JsonLd";
import SectionHead from "@/components/SectionHead";
import { alternatesFor, isLocale, LOCALES, type Locale } from "@/lib/i18n";
import { androidName, APP_DOWNLOAD, APP_QR, getMobileApp, megabytes } from "@/lib/mobileApp";
import { publicApiUrl } from "@/lib/publicApi";
import { breadcrumbs } from "@/lib/seo";
import { getSite } from "@/lib/site";
import { COPY } from "./copy";

export const revalidate = 120;

/** ورودی‌های (props) صفحه. */
type Props = { params: Promise<{ locale: string }> };

/** تابع «generateStaticParams»: هر دو زبان. */
export function generateStaticParams() {
  return LOCALES.map((locale) => ({ locale }));
}

/** تابع «generateMetadata»: عنوان و توضیحِ صفحه. */
export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { locale } = await params;
  if (!isLocale(locale)) return {};
  return {
    title: COPY[locale].metaTitle,
    description: COPY[locale].metaDesc,
    alternates: alternatesFor(locale, "/app"),
  };
}

/**
 * کامپوننت React «MobileAppPage»: صفحهٔ دانلود. اگر هنوز نسخه‌ای نیست، «به‌زودی» با دکمهٔ پنل.
 * ورودی‌ها (props): params. خروجی: JSX.
 */
export default async function MobileAppPage({ params }: Props) {
  const { locale } = await params;
  if (!isLocale(locale)) notFound();
  const l = locale as Locale;
  const c = COPY[l];
  const [app, site] = await Promise.all([getMobileApp(), getSite(l)]);
  const digits = (s: string) => (l === "fa" ? s.replace(/\d/g, (d) => "۰۱۲۳۴۵۶۷۸۹"[Number(d)]) : s);
  const android = app ? androidName(app.min_sdk, l) : "";
  const facts = app
    ? [`${c.version} ${digits(app.version)}`, megabytes(app.size, l), android && c.android(android)].filter(Boolean).join(" · ")
    : "";

  return (
    <>
      <JsonLd data={breadcrumbs([{ name: c.eyebrow, path: "/app" }], l)} />
      <section>
        <div className="wrap" style={{ maxWidth: 860 }}>
          <SectionHead as="h1" eyebrow={c.eyebrow} title={app ? c.title : c.soonTitle} lead={app ? c.lead : c.soon} />

          {app ? (
            <>
              <div className="card mt-md" style={{ display: "flex", flexWrap: "wrap", gap: 28, alignItems: "center", justifyContent: "space-between" }}>
                <div style={{ flex: "1 1 280px" }}>
                  <a href={publicApiUrl(APP_DOWNLOAD)} className="btn btn-primary" style={{ fontSize: "1.05rem", minHeight: 52 }} rel="nofollow">
                    {c.download}
                  </a>
                  <p className="muted mt-sm">{facts}</p>
                  <p className="muted mt-sm" style={{ fontSize: ".85rem" }}>{c.ios}</p>
                </div>
                <div className="app-qr" style={{ flex: "0 1 260px", textAlign: "center" }}>
                  {/* eslint-disable-next-line @next/next/no-img-element -- یک SVG کوچک از بک‌اندِ همین سرور */}
                  <img src={publicApiUrl(APP_QR)} alt={c.qrAlt} width={168} height={168} style={{ borderRadius: 12, background: "#fff" }} />
                  <p className="muted mt-sm" style={{ fontSize: ".85rem", lineHeight: 1.9 }}>{c.qr}</p>
                </div>
              </div>

              <h2 style={{ marginTop: 48 }}>{c.stepsTitle}</h2>
              <div className="grid g3 mt-md">
                {c.steps.map((s, i) => (
                  <div key={s.t} className="card">
                    <div className="gradient-text" style={{ fontWeight: 800, fontSize: "1.4rem" }}>{digits(String(i + 1))}</div>
                    <h3 className="mt-sm">{s.t}</h3>
                    <p className="muted mt-sm">{s.d}</p>
                  </div>
                ))}
              </div>

              <div className="grid g2 mt-md">
                <div className="card">
                  <h3>{c.updateTitle}</h3>
                  <p className="muted mt-sm">{c.update}</p>
                </div>
                {l === "fa" && app.notes && (
                  <div className="card">
                    <h3>{c.newsTitle}</h3>
                    <p className="muted mt-sm" style={{ whiteSpace: "pre-line" }}>{app.notes}</p>
                  </div>
                )}
              </div>
            </>
          ) : (
            <p className="mt-md" style={{ textAlign: "center" }}>
              <a href={site.panelUrl} className="btn btn-primary">{c.panel}</a>
            </p>
          )}
        </div>
      </section>
    </>
  );
}
