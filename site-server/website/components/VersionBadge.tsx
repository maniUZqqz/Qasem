/**
 * نشانِ «v2.60» گوشهٔ فوتر با پیوند به صفحهٔ «چه چیزی تازه است» ِ پنل.
 * نمادهای اصلی: default VersionBadge().
 * وابسته به: lib/version.ts.
 * استفاده می‌شود در: components/Footer.tsx.
 */

import VersionLive from "@/components/VersionLive";
import { getVersion } from "@/lib/version";

/**
 * «v2.60» in the corner of the footer, linking to the panel's "what's new" page.
 *
 * Absolutely positioned inside the footer (which is `position: relative`), 10px
 * from the bottom: the footer's content block ends 48px above the bottom edge,
 * so the badge never touches the legal links or the contact address.
 *
 * sweep4: the number is also refreshed in the visitor's browser (components/VersionLive.tsx), because the prerendered HTML is built before
 * VERSION is bumped and would otherwise stay one patch behind. Without a version at render time the live part still tries once in the browser.
 *
 * کامپوننتِ «VersionBadge»: نشانِ نسخه در گوشهٔ فوتر (سمتِ سرور، با VersionLive برای تازه‌کردن در مرورگر).
 * ورودی: locale (fa|en)، panelUrl (نشانیِ پنل برای پیوندِ «تازه‌ها»). خروجی: JSX. اثر جانبی: یک بار پرسیدنِ نسخه از بک‌اند (getVersion).
 */
export default async function VersionBadge({ locale, panelUrl }: { locale: "fa" | "en"; panelUrl: string }) {
  const v = await getVersion();
  return (
    <VersionLive
      initial={v}
      locale={locale}
      panelUrl={panelUrl}
      style={{
        position: "absolute",
        insetBlockEnd: 10,
        insetInlineEnd: 14,
        padding: "1px 9px",
        border: "1px solid var(--line)",
        borderRadius: 999,
        color: "var(--text-3)",
        fontSize: ".72rem",
        lineHeight: 1.6,
        opacity: 0.8,
        textDecoration: "none",
        // no `direction` here: logical insets resolve against the element's own direction
        unicodeBidi: "isolate",
      }}
    />
  );
}
