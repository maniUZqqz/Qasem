/**
 * متنِ قیمت و موجودیِ یک محصول برای کارت و قابِ صفحهٔ محصول.
 * نمادهای اصلی: isInquiry()، priceLabel()، stockBadge().
 * وابسته به: components/ui.tsx (fa، toman)، types.ts.
 * استفاده می‌شود در: features/stores/StoreProductsPage.tsx، features/products/ProductLayout.tsx، features/products/ProductDetailsPage.tsx (فرمِ قیمت)،
 * features/customers/ChatPage.tsx (کارتِ محصول) و features/mobile/MobilePage.tsx (بَجِ قیمت).
 *
 * چرا: محصولی که از سایتِ خودِ مالک وارد شده و سایت قیمتش را ننوشته `price = 0` دارد و در یادداشتِ بازاریابی
 * «استعلام» نوشته شده (بک‌اند: `apps/products/pricing.py`). «۰ تومان» و «ناموجود» دربارهٔ چنین محصولی غلط است: قیمتش
 * «استعلام» است و موجودی‌اش «پیش‌سفارش/استعلام». قیمتِ صفرِ بدونِ آن نشانه همان‌طور که بود نشان داده می‌شود.
 */

import { fa, toman } from "../../components/ui";
import type { Product } from "../../types";

/** واژه‌ای که ورودِ از سایت در یادداشتِ محصولِ بی‌قیمت می‌نویسد (همان `INQUIRY_WORD` ِ بک‌اند). */
export const INQUIRY_WORD = "استعلام";
/** برچسبی که به‌جای قیمتِ منتشرنشده چاپ می‌شود (همان `INQUIRY_LABEL` ِ بک‌اند). */
export const INQUIRY_LABEL = "استعلام قیمت";

type PriceFields = Pick<Product, "price"> & { marketing_notes?: string | null; price_inquiry?: boolean };

/**
 * آیا قیمتِ این محصول منتشر نشده است؟ اگر سرور پرچمِ `price_inquiry` را فرستاده باشد همان تصمیمِ نهایی است؛ وگرنه (پاسخِ قدیمی یا دادهٔ محلی)
 * همان قاعدهٔ همیشگی: قیمتِ صفر + واژهٔ «استعلام» در یادداشتِ بازاریابی.
 */
export function isInquiry(product: PriceFields): boolean {
  if (typeof product.price_inquiry === "boolean") return product.price_inquiry;
  const price = Number(product.price);
  return (!Number.isFinite(price) || price === 0) && (product.marketing_notes ?? "").includes(INQUIRY_WORD);
}

/** متنِ قیمت: «استعلام قیمت» برای محصولِ بی‌قیمت، وگرنه «۱٬۲۰۰ تومان». */
export function priceLabel(product: PriceFields): string {
  return isInquiry(product) ? INQUIRY_LABEL : `${toman(Number(product.price))} تومان`;
}

/** برچسبِ موجودی: «N قابل فروش» | «موجودی: استعلام» | «پیش‌سفارش» | «ناموجود» با رنگِ مناسب. */
export function stockBadge(
  product: PriceFields & Pick<Product, "available_quantity" | "stock_status">,
): { tone: "ok" | "info" | "warn"; text: string } {
  if (product.available_quantity > 0) return { tone: "ok", text: `${fa(product.available_quantity)} قابل فروش` };
  if (isInquiry(product)) return { tone: "info", text: "موجودی: استعلام" };
  if (product.stock_status === "PREORDER") return { tone: "info", text: "پیش‌سفارش" };
  return { tone: "warn", text: "ناموجود" };
}
