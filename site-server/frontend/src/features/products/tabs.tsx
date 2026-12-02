/**
 * زبانه‌های محصول (هوش، بازار، تصاویر، کپشن، ویدیو، پیشرفته) که پنل‌های موجود را رندر می‌کنند.
 * نمادهای اصلی: IntelligenceTab()، MarketTab()، ImagesTab()، CaptionsTab()، VideoTab()،
 * AdvancedTab().
 * وابسته به: features/ai/IntelligencePanel.tsx، features/ai/MarketPanel.tsx،
 * features/content/AdvancedModePanel.tsx، features/content/CaptionsPanel.tsx،
 * features/content/ImageStudioPanel.tsx و 2 فایل دیگر.
 * استفاده می‌شود در: App.tsx.
 */

/**
 * زیرصفحه‌های محصول.
 *
 * هرکدام یک پنل موجود را می‌گیرد و محصول را از قاب به آن می‌دهد. پنل‌ها
 * دست‌نخورده‌اند — کاری که اینجا شد، *کجا* رندر شدنشان بود نه *چه* بودنشان.
 */
import IntelligencePanel from "../ai/IntelligencePanel";
import MarketPanel from "../ai/MarketPanel";
import AdvancedModePanel from "../content/AdvancedModePanel";
import CaptionsPanel from "../content/CaptionsPanel";
import ImageStudioPanel from "../content/ImageStudioPanel";
import VideoStudioPanel from "../content/VideoStudioPanel";
import { useProduct } from "./ProductLayout";

/**
 * کامپوننت React «IntelligenceTab»: تبِ هوش.
 * بدونِ props.
 * هوک‌های دیگر: useProduct.
 * زیرکامپوننت‌ها: IntelligencePanel.
 * خروجی: JSX.
 */
export function IntelligenceTab() {
  return <IntelligencePanel productId={useProduct().product.id} />;
}

/**
 * کامپوننت React «MarketTab»: تبِ بازار.
 * بدونِ props.
 * هوک‌های دیگر: useProduct.
 * زیرکامپوننت‌ها: MarketPanel.
 * خروجی: JSX.
 */
export function MarketTab() {
  const { product } = useProduct();
  return <MarketPanel productId={product.id} digital={!!product.is_digital} />;
}

/**
 * کامپوننت React «ImagesTab»: تبِ images.
 * بدونِ props.
 * هوک‌های دیگر: useProduct.
 * زیرکامپوننت‌ها: ImageStudioPanel.
 * خروجی: JSX.
 */
export function ImagesTab() {
  return <ImageStudioPanel product={useProduct().product} />;
}

/**
 * کامپوننت React «CaptionsTab»: تبِ زیرنویس.
 * بدونِ props.
 * هوک‌های دیگر: useProduct.
 * زیرکامپوننت‌ها: CaptionsPanel.
 * خروجی: JSX.
 */
export function CaptionsTab() {
  return <CaptionsPanel productId={useProduct().product.id} />;
}

/**
 * کامپوننت React «VideoTab»: تبِ ویدیو.
 * بدونِ props.
 * هوک‌های دیگر: useProduct.
 * زیرکامپوننت‌ها: VideoStudioPanel.
 * خروجی: JSX.
 */
export function VideoTab() {
  const { product } = useProduct();
  return <VideoStudioPanel productId={product.id} storeId={product.store} />;
}

/**
 * کامپوننت React «AdvancedTab»: تبِ پیشرفته.
 * بدونِ props.
 * هوک‌های دیگر: useProduct.
 * زیرکامپوننت‌ها: AdvancedModePanel.
 * خروجی: JSX.
 */
export function AdvancedTab() {
  return <AdvancedModePanel productId={useProduct().product.id} />;
}
