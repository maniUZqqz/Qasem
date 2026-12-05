/**
 * نگاشتِ «ابزارِ پیشنهادیِ هر درس» (`tool_hint`) به صفحه/زبانهٔ رابط، تا از هر درس یک دکمهٔ «همین را در برنامه
 * امتحان کنید» به جای درست برود.
 * نمادهای اصلی: toolLink()، TOOL_LABELS.
 * استفاده می‌شود در: features/trade/LearnPage.tsx؛ آزمون: tests/trade-format.test.ts.
 */

/** برچسبِ دکمه برای هر `tool_hint` شناخته‌شده. */
export const TOOL_LABELS: Record<string, string> = {
  deals: "پرونده‌ها",
  parties: "طرف‌ها",
  payments: "پرداخت‌ها",
  lc: "اعتبارِ اسنادی",
  rates: "نرخِ ارز",
  "incoterm-convert": "تبدیلِ اینکوترمز",
  "landed-cost": "ماشین‌حسابِ بهای تمام‌شده",
  "export-price": "ماشین‌حسابِ قیمتِ صادراتی",
  container: "ماشین‌حسابِ کانتینر",
  "hs-browser": "مرورگرِ کدِ HS",
  market: "بازارشناسی",
  products: "کالاها",
  shipments: "محموله‌ها",
  commitments: "تعهدِ ارزی",
  reports: "گزارش‌ها",
  settings: "تنظیماتِ اسناد",
  fairs: "نمایشگاه‌ها",
  rfqs: "استعلام‌ها",
  customs: "اظهارنامه‌های گمرکی",
  costs: "برآورد در برابر واقعی",
  "market-intel": "تحلیلِ بازار",
};

/**
 * مسیرِ نسبیِ (زیرِ `/stores/<id>/trade`) هر ابزار؛ مقدارِ `"#settings"` یعنی پنجرهٔ تنظیمات باز شود.
 * ابزارِ ناشناخته ⇒ null.
 */
export function toolLink(hint: string | null | undefined): { to: string; label: string } | null {
  if (!hint) return null;
  const map: Record<string, string> = {
    deals: "deals",
    parties: "parties",
    payments: "payments",
    lc: "payments?tab=lc",
    rates: "currency",
    "incoterm-convert": "calculators?tab=incoterm",
    "landed-cost": "calculators?tab=landed",
    "export-price": "calculators?tab=export",
    container: "calculators?tab=container",
    "hs-browser": "products?tab=hs",
    market: "market",
    products: "products",
    shipments: "shipments",
    commitments: "currency?tab=commitments",
    reports: "reports",
    settings: "#settings",
    fairs: "fairs",
    rfqs: "rfqs",
    customs: "shipments?tab=customs",
    costs: "reports?tab=variance",
    "market-intel": "market?tab=intel",
  };
  const to = map[hint];
  return to ? { to, label: TOOL_LABELS[hint] ?? hint } : null;
}
