/**
 * برچسب‌های فارسیِ نوعِ گره‌ها و مسیرِ سایت‌ساز.
 * نمادهای اصلی: nodeLabel()، siteBuilderPath().
 * وابسته به: features/design/api.ts.
 * استفاده می‌شود در: features/design/UiEditor.tsx، frontend/tests/design-labels.test.ts.
 */

import type { BlockCatalog, SiteInfo } from "./api";

type Node = Record<string, any>;

/** نوعِ بلوک‌های سایت‌ساز که در فهرستِ بلوک‌های «بخش» نیستند (فرزندِ ستون و …) ولی در لایه‌ها دیده می‌شوند؛ بدونِ این نگاشت نامِ انگلیسی بیرون می‌آمد. */
const BLOCK_FA: Record<string, string> = { column: "ستون", columns: "ستون‌ها", section: "بخش", heading: "تیتر", text: "متن", image: "تصویر", button: "دکمه", spacer: "فاصله", site_header: "سربرگ", site_footer: "پابرگ", contact_form: "فرم تماس", custom_html: "HTML دلخواه", divider: "جداکننده", icon: "نماد" };
const PRIM_FA: Record<string, string> = { frame: "قاب Auto Layout", text: "متن", button: "دکمه", image: "تصویر", rect: "مستطیل", input: "فیلد", spacer: "فاصله", icon: "نماد" };

/** نامِ یک لایه در فهرست. فرزندِ یک «بخش» فقط «type» دارد و «t» ندارد؛ پس هر دو شکل پشتیبانی می‌شود و هرگز «undefined» نشان داده نمی‌شود. */
export function nodeLabel(n: Node, catalog: BlockCatalog | null): string {
  const kind = n.type != null ? String(n.type) : "";
  if (kind === "c21") return "قطعهٔ 21st.dev";                                   // قطعهٔ آمادهٔ 21st.dev (منبعِ طراحی)
  if (n.t === "block" || (n.t == null && kind)) return catalog?.blocks.find((b) => b.type === kind)?.label ?? PRIM_FA[kind] ?? BLOCK_FA[kind] ?? (kind || "لایه");
  return n.name || PRIM_FA[String(n.t)] || "لایه";
}

/** پیوندِ «بازکردن در سایت‌ساز»: ویرایشگرِ صفحهٔ اصلی (نیازمندِ شناسهٔ صفحه)، یا اگر نبود نمای کلیِ پروژه. */
export function siteBuilderPath(site: SiteInfo): string {
  const pid = site.pages?.[0]?.page_id;
  return pid ? `/tools/studio/p/${site.slug}/builder/page/${pid}` : `/tools/studio/p/${site.slug}`;
}
