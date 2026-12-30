/**
 * فهرستِ منوی پنل — تنها منبعِ حقیقتِ دسته‌ها و صفحه‌ها (کلیدها با backend/apps/panel/registry.py
 * یکی است).
 * نمادهای اصلی: type SectionKey، type PanelSection، type PanelPage، SECTIONS، DASHBOARD، PAGES،
 * pageHref().
 * وابسته به: components/Icon.tsx.
 * استفاده می‌شود در: components/Layout.tsx، features/panel/notFound.ts، features/panel/tabTitle.ts،
 * frontend/tests/domain-card.test.tsx و 1 فایل دیگر.
 */

import type { IconName } from "../../components/Icon";

/**
 * فهرستِ منوی پنل — تنها منبعِ حقیقت. (ممیزیِ کاملِ منو، ۱۴۰۵/۰۹/۱۶: `docs/panel/MENU-AUDIT-fa.md` — برای هر کلید می‌گوید «برای همه»، «فقط کارکنان»،
 * «جابه‌جا شد»، «حذف از منو (تکراری)» یا «زبانه»؛ آزمونِ `apps.panel.tests_menu_audit` هماهنگیِ آن جدول با همین فایل را می‌سنجد.)
 *
 * کلیدِ دسته‌ها و صفحه‌ها با `backend/apps/panel/registry.py` یکی است؛ سرور با
 * همین کلیدها می‌گوید کدام صفحه روشن است (`GET /panel/flags/`) و اینجا
 * می‌گوییم هر کلید کجای منو، با چه برچسب و آیکونی، و به کدام آدرس می‌رود.
 *
 * سایدبار از همین فهرست ساخته می‌شود؛ زبانه‌های درونِ قاب‌ها (فروشگاه، محصول،
 * فروش، کمپین‌ها) فهرستِ خودشان را دارند و فقط کلید را از اینجا قرض می‌گیرند.
 */

export type SectionKey =
  | "home"
  | "store"
  | "market"
  | "sales"
  | "trade"
  | "content"
  | "brandchar"
  | "design"
  | "audio"
  | "settings"
  | "product"
  | "growth"
  | "admin"
  | "tools";

/**
 * نوع داده «PanelSection».
 * فیلدها (5): key، title، storeScoped?، staffOnly?، menu?.
 */
export type PanelSection = {
  key: SectionKey;
  /** سرِ گروه در سایدبار — و کلیدِ ذخیره‌ی باز/بسته در localStorage «nav-groups». */
  title: string;
  /** صفحه‌هایش به فروشگاهِ فعال نیاز دارند (`to(storeId)`). */
  storeScoped?: boolean;
  /** فقط برای کارکنان کشیده می‌شود؛ سرور هم جداگانه چک می‌کند. */
  staffOnly?: boolean;
  /** گروهی در سایدبار ندارد (داشبورد جداگانه می‌آید؛ صفحه‌ی محصول فقط زبانه است). */
  menu?: false;
};

/**
 * نوع داده «PanelPage».
 * فیلدها (9): key، section، label، icon، to، end?، staffOnly?، menu?، external?.
 */
export type PanelPage = {
  key: string;
  section: SectionKey;
  label: string;
  icon: IconName;
  /** آدرسِ مطلق، یا تابعی از شناسه (فروشگاه — یا محصول برای صفحه‌ی محصول). */
  to: string | ((id: string) => string);
  end?: boolean;
  staffOnly?: boolean;
  /** در سایدبار نیاید (فقط زبانه‌ی درونِ قاب است). */
  menu?: false;
  /** صفحه‌ی جنگو: با پلِ ورود در زبانه‌ی تازه باز می‌شود، نه با NavLink. */
  external?: true;
};

/**
 * ثابت «SECTIONS»: بخش — آرایه با 13 عنصر.
 */
export const SECTIONS: PanelSection[] = [
  { key: "home", title: "خانه", menu: false },
  { key: "store", title: "فروشگاه", storeScoped: true },
  { key: "market", title: "بازار", storeScoped: true },
  { key: "sales", title: "فروش و پشتیبانی", storeScoped: true },
  { key: "trade", title: "تجارت خارجی", storeScoped: true },
  { key: "content", title: "محتوا", storeScoped: true },
  { key: "brandchar", title: "شخصیتِ برند", storeScoped: true },
  { key: "design", title: "استودیوی طراحی", storeScoped: true },
  { key: "audio", title: "صدا", storeScoped: true },
  { key: "settings", title: "تنظیمات", storeScoped: true },
  { key: "product", title: "صفحهٔ محصول", menu: false },
  { key: "growth", title: "جذب مشتری", staffOnly: true },
  { key: "admin", title: "ادمین", staffOnly: true },
  { key: "tools", title: "ابزارها", staffOnly: true },
];

/**
 * ثابت «DASHBOARD»: داشبورد.
 * کلیدها: key، section، label، icon، to، end.
 */
export const DASHBOARD: PanelPage = {
  key: "dashboard",
  section: "home",
  label: "داشبورد",
  icon: "dashboard",
  to: "/",
  end: true,
};

/**
 * ثابت «PAGES»: صفحه — آرایه با 101 عنصر.
 */
export const PAGES: PanelPage[] = [
  DASHBOARD,

  // ------------------------------------------------------------- فروشگاه
  { key: "products", section: "store", label: "محصولات", icon: "box", to: (id) => `/stores/${id}`, end: true },
  { key: "analytics", section: "store", label: "آمار", icon: "chart", to: (id) => `/stores/${id}/analytics` },
  { key: "brand", section: "store", label: "پروفایل برند", icon: "sparkle", to: (id) => `/stores/${id}/brand` },
  { key: "channel_identity", section: "store", label: "هویتِ کانال", icon: "target", to: (id) => `/stores/${id}/channel-identity` },
  { key: "voice", section: "store", label: "صدا و گوینده", icon: "mic", to: (id) => `/stores/${id}/voice`, menu: false },
  { key: "voice_clone", section: "store", label: "کلونِ صدا", icon: "mic", to: (id) => `/stores/${id}/voice/clone`, menu: false },
  { key: "agent", section: "store", label: "ایجنت فروش", icon: "settings", to: (id) => `/stores/${id}/agent` },
  { key: "connections", section: "store", label: "اتصال شبکه‌ها", icon: "link", to: (id) => `/stores/${id}/connections`, menu: false },
  { key: "team", section: "store", label: "اعضا و دسترسی", icon: "users", to: (id) => `/stores/${id}/team` },
  { key: "data", section: "store", label: "سیاست داده", icon: "shield", to: (id) => `/stores/${id}/data` },

  // --------------------------------------------------------------- بازار
  { key: "competitors", section: "market", label: "رقبا", icon: "swords", to: (id) => `/stores/${id}/competitors` },
  { key: "opportunities", section: "market", label: "فرصت‌های فروش", icon: "target", to: (id) => `/stores/${id}/opportunities` },
  { key: "trends", section: "market", label: "ترندها", icon: "trending", to: (id) => `/stores/${id}/trends` },

  // ------------------------------------------------------ فروش و پشتیبانی
  { key: "sales", section: "sales", label: "نمای فروش", icon: "chart", to: (id) => `/stores/${id}/sales`, end: true },
  { key: "orders", section: "sales", label: "سفارش‌ها", icon: "receipt", to: (id) => `/stores/${id}/sales/orders` },
  { key: "receipts", section: "sales", label: "رسیدها", icon: "wallet", to: (id) => `/stores/${id}/sales/receipts` },
  { key: "tickets", section: "sales", label: "تیکت‌ها", icon: "ticket", to: (id) => `/stores/${id}/sales/tickets` },
  { key: "inbox", section: "sales", label: "صندوق پیام", icon: "inbox", to: (id) => `/stores/${id}/inbox`, end: true },
  { key: "inbox_channels", section: "sales", label: "کانال‌های صندوق", icon: "link", to: (id) => `/stores/${id}/inbox/channels`, menu: false },
  { key: "inbox_team", section: "sales", label: "تیم و مهلتِ پاسخ", icon: "users", to: (id) => `/stores/${id}/inbox/team`, menu: false },
  { key: "inbox_bot", section: "sales", label: "ربات و تنظیمات صندوق", icon: "sparkle", to: (id) => `/stores/${id}/inbox/bot`, menu: false },
  { key: "inbox_crm", section: "sales", label: "مشتریان و بخش‌ها", icon: "tag", to: (id) => `/stores/${id}/inbox/crm`, menu: false },
  { key: "inbox_broadcasts", section: "sales", label: "ارسال گروهی", icon: "send", to: (id) => `/stores/${id}/inbox/broadcasts`, menu: false },
  { key: "inbox_followups", section: "sales", label: "پیگیری‌ها", icon: "clock", to: (id) => `/stores/${id}/inbox/followups`, menu: false },
  { key: "inbox_dev", section: "sales", label: "توسعه‌دهندگان صندوق", icon: "key", to: (id) => `/stores/${id}/inbox/developers`, menu: false },
  // «چت آزمایشی»: ابزارِ امتحانِ ایجنتِ فروش است، نه صفحهٔ کار؛ دکمهٔ «چت فروش (آزمایشی)» در سربرگِ فروشگاه و پیوندِ زیرِ «ایجنت فروش» به آن می‌رسانَد (منوی ۱۴۰۵/۰۹/۱۶)
  { key: "chat", section: "sales", label: "چت آزمایشی", icon: "chat", to: (id) => `/stores/${id}/chat`, menu: false },
  { key: "outreach", section: "sales", label: "بازاریابی تلفنی", icon: "mic", to: (id) => `/stores/${id}/outreach` },
  { key: "call_guide", section: "sales", label: "راهنمای تماس", icon: "mic", to: (id) => `/stores/${id}/call-guide` },

  // ----------------------------------------------------- تجارت خارجی
  { key: "trade_home", section: "trade", label: "نمای کلیِ تجارت", icon: "dashboard", to: (id) => `/stores/${id}/trade`, end: true },
  { key: "trade_deals", section: "trade", label: "پرونده‌های واردات و صادرات", icon: "file", to: (id) => `/stores/${id}/trade/deals` },
  { key: "trade_parties", section: "trade", label: "طرف‌های معامله", icon: "users", to: (id) => `/stores/${id}/trade/parties` },
  { key: "trade_fairs", section: "trade", label: "نمایشگاه‌ها", icon: "rocket", to: (id) => `/stores/${id}/trade/fairs` },
  { key: "trade_rfqs", section: "trade", label: "استعلام‌ها", icon: "inbox", to: (id) => `/stores/${id}/trade/rfqs` },
  { key: "trade_market", section: "trade", label: "بازار: آمار و قیمت", icon: "target", to: (id) => `/stores/${id}/trade/market` },
  { key: "trade_products", section: "trade", label: "کالاها و کدِ HS", icon: "box", to: (id) => `/stores/${id}/trade/products` },
  { key: "trade_calc", section: "trade", label: "ماشین‌حساب‌های تجارت", icon: "receipt", to: (id) => `/stores/${id}/trade/calculators` },
  { key: "trade_shipments", section: "trade", label: "محموله‌ها", icon: "send", to: (id) => `/stores/${id}/trade/shipments` },
  { key: "trade_payments", section: "trade", label: "پرداخت‌ها و اعتبار اسنادی", icon: "wallet", to: (id) => `/stores/${id}/trade/payments` },
  { key: "trade_currency", section: "trade", label: "نرخِ ارز و تعهدِ ارزی", icon: "trending", to: (id) => `/stores/${id}/trade/currency` },
  { key: "trade_reports", section: "trade", label: "گزارش‌های تجارت", icon: "chart", to: (id) => `/stores/${id}/trade/reports` },
  { key: "trade_learn", section: "trade", label: "آموزشِ تجارت، واردات و صادرات", icon: "bulb", to: (id) => `/stores/${id}/trade/learn` },

  // --------------------------------------------------------------- محتوا
  { key: "marketing_plan", section: "content", label: "برنامهٔ بازاریابی", icon: "rocket", to: (id) => `/stores/${id}/marketing-plan` },
  { key: "test_guide", section: "content", label: "راهنمای آزمونِ بخش‌ها", icon: "bulb", to: (id) => `/stores/${id}/test-guide`, staffOnly: true },
  { key: "studio", section: "content", label: "تولید محتوا", icon: "sparkle", to: (id) => `/stores/${id}/studio` },
  { key: "ideas", section: "content", label: "بانکِ ایده", icon: "bulb", to: (id) => `/stores/${id}/ideas` },
  { key: "campaigns", section: "content", label: "کمپین‌ها", icon: "rocket", to: (id) => `/stores/${id}/campaigns`, end: true },
  { key: "calendar", section: "content", label: "تقویم انتشار", icon: "clock", to: (id) => `/stores/${id}/campaigns/calendar` },
  { key: "publish_queue", section: "content", label: "صف انتشار", icon: "upload", to: (id) => `/stores/${id}/campaigns/queue` },
  { key: "performance", section: "content", label: "چه چیزی جواب داد", icon: "target", to: (id) => `/stores/${id}/campaigns/performance` },
  { key: "production_queue", section: "content", label: "صف تولید", icon: "cpu", to: (id) => `/stores/${id}/queue` },
  { key: "editor", section: "content", label: "ادیتور ویدیو", icon: "film", to: (id) => `/stores/${id}/editor` },
  { key: "motion", section: "content", label: "استودیوی موشن", icon: "play", to: (id) => `/stores/${id}/motion` },
  { key: "photo_editor", section: "content", label: "ادیتور عکس", icon: "image", to: (id) => `/stores/${id}/photo-editor` },
  { key: "thumbnail_maker", section: "content", label: "تامنیل‌ساز", icon: "image", to: (id) => `/stores/${id}/thumbnails` },
  // ماسکوتِ قدیمی جایش را به بخشِ «شخصیتِ برند» داده؛ صفحه می‌ماند و از «شخصیتِ برند ⇐ نمای کلی» (پیوندِ پایینِ صفحه) باز می‌شود (منوی ۱۴۰۵/۰۹/۱۶)
  { key: "mascot", section: "content", label: "ماسکوتِ قدیمی (آدمک‌چوبی)", icon: "users", to: (id) => `/stores/${id}/mascot`, menu: false },
  { key: "multiangle", section: "content", label: "چندزاویه", icon: "camera", to: (id) => `/stores/${id}/multiangle` },
  { key: "product3d", section: "content", label: "مدل سه‌بعدی از عکس", icon: "box", to: (id) => `/stores/${id}/product3d` },
  { key: "guided_shoot", section: "content", label: "فیلم‌برداریِ هدایت‌شده", icon: "camera", to: (id) => `/stores/${id}/shoot` },
  { key: "piece_regen", section: "content", label: "بازسازیِ یک تکه", icon: "refresh", to: (id) => `/stores/${id}/regen` },

  // --------------------------------------------------------- شخصیتِ برند
  { key: "brandchar", section: "brandchar", label: "نمای کلی", icon: "dashboard", to: (id) => `/stores/${id}/brand-character`, end: true },
  { key: "brandchar_persona", section: "brandchar", label: "شخصیتِ گفتار", icon: "mic", to: (id) => `/stores/${id}/brand-character/persona` },
  { key: "brandchar_studio", section: "brandchar", label: "استودیوی شخصیت", icon: "sparkle", to: (id) => `/stores/${id}/brand-character/studio` },
  { key: "brandchar_scenes", section: "brandchar", label: "ژست و صحنه", icon: "image", to: (id) => `/stores/${id}/brand-character/scenes` },
  { key: "brandchar_gallery", section: "brandchar", label: "گالری و کاربرد", icon: "rocket", to: (id) => `/stores/${id}/brand-character/gallery` },
  { key: "brandchar_export", section: "brandchar", label: "خروجی", icon: "download", to: (id) => `/stores/${id}/brand-character/export` },
  { key: "motionlib", section: "brandchar", label: "کتابخانهٔ حرکت و مدل", icon: "film", to: (id) => `/stores/${id}/motion-library` },

  // ------------------------------------------------------- استودیوی طراحی
  { key: "design_home", section: "design", label: "خانهٔ استودیو", icon: "sparkle", to: (id) => `/stores/${id}/design`, end: true },
  { key: "design_catalog", section: "design", label: "کاتالوگ محصولات", icon: "file", to: (id) => `/stores/${id}/design/catalog` },
  { key: "design_deck", section: "design", label: "ارائه (اسلاید)", icon: "play", to: (id) => `/stores/${id}/design/deck` },
  { key: "design_ui", section: "design", label: "طراحی UI/UX", icon: "edit", to: (id) => `/stores/${id}/design/ui` },
  { key: "img2code", section: "design", label: "تصویر به کد", icon: "file", to: (id) => `/stores/${id}/design/image-to-code` },
  { key: "design_guide", section: "design", label: "راهنمای فایل‌ها", icon: "bulb", to: (id) => `/stores/${id}/design/guide` },

  // ------------------------------------------------------------------ صدا
  { key: "audio_speech", section: "audio", label: "گفتار", icon: "mic", to: (id) => `/stores/${id}/audio`, end: true },
  { key: "audio_clone", section: "audio", label: "کلونِ صدا", icon: "sparkle", to: (id) => `/stores/${id}/audio/clone` },
  { key: "audio_revoice", section: "audio", label: "تغییرِ صدا", icon: "refresh", to: (id) => `/stores/${id}/audio/revoice` },
  { key: "audio_pronunciation", section: "audio", label: "تلفظ", icon: "bulb", to: (id) => `/stores/${id}/audio/pronunciation` },
  { key: "audio_sfx", section: "audio", label: "صدای محیط و افکت", icon: "cloud", to: (id) => `/stores/${id}/audio/sfx` },
  { key: "audio_music", section: "audio", label: "موسیقیِ زمینه", icon: "music", to: (id) => `/stores/${id}/audio/music` },
  { key: "audio_library", section: "audio", label: "کتابخانهٔ صداها", icon: "inbox", to: (id) => `/stores/${id}/audio/library` },

  // ------------------------------------------------------------- تنظیمات
  { key: "plan", section: "settings", label: "پلن و مصرف", icon: "wallet", to: (id) => `/stores/${id}/plan` },
  { key: "api_keys", section: "settings", label: "کلیدهای API", icon: "key", to: (id) => `/stores/${id}/api` },

  // ------------------------------------------- صفحه‌ی محصول (فقط زبانه)
  { key: "product", section: "product", label: "مشخصات", icon: "box", to: (id) => `/products/${id}`, end: true, menu: false },
  { key: "product_intelligence", section: "product", label: "هوش محصول", icon: "sparkle", to: (id) => `/products/${id}/intelligence`, menu: false },
  { key: "product_market", section: "product", label: "تحلیل بازار", icon: "swords", to: (id) => `/products/${id}/market`, menu: false },
  { key: "product_images", section: "product", label: "استودیو تصویر", icon: "image", to: (id) => `/products/${id}/images`, menu: false },
  { key: "product_captions", section: "product", label: "کپشن", icon: "subtitles", to: (id) => `/products/${id}/captions`, menu: false },
  { key: "product_video", section: "product", label: "استودیو ویدیو", icon: "film", to: (id) => `/products/${id}/video`, menu: false },
  { key: "product_advanced", section: "product", label: "حالت پیشرفته", icon: "settings", to: (id) => `/products/${id}/advanced`, menu: false },

  // ------------------------------------------------------------ جذب مشتری
  { key: "growth_dashboard", section: "growth", label: "داشبورد جذب مشتری", icon: "chart", to: "/growth", end: true, staffOnly: true },
  { key: "growth_finder", section: "growth", label: "مشتری‌یاب", icon: "target", to: "/growth/finder", staffOnly: true },
  { key: "growth_finder_results", section: "growth", label: "نتایجِ مشتری‌یاب", icon: "search", to: "/growth/finder/results", staffOnly: true, menu: false },
  { key: "growth_finder_pipeline", section: "growth", label: "پایپ‌لاینِ فروش", icon: "trending", to: "/growth/finder/pipeline", staffOnly: true, menu: false },
  { key: "growth_finder_drafts", section: "growth", label: "پیش‌نویسِ پیام‌ها", icon: "send", to: "/growth/finder/drafts", staffOnly: true, menu: false },
  { key: "growth_discovery", section: "growth", label: "کشف مشتری", icon: "search", to: "/growth/discovery", staffOnly: true },
  { key: "growth_leads", section: "growth", label: "دیتابیس لیدها", icon: "users", to: "/growth/leads", staffOnly: true },
  { key: "growth_lead", section: "growth", label: "جزئیات لید", icon: "users", to: "/growth/leads", staffOnly: true, menu: false },
  { key: "growth_outreach", section: "growth", label: "پیام‌رسانی", icon: "send", to: "/growth/outreach", staffOnly: true },
  { key: "growth_templates", section: "growth", label: "قالب‌های پیام", icon: "file", to: "/growth/templates", staffOnly: true },
  { key: "growth_channels", section: "growth", label: "کانال‌های ارسال", icon: "inbox", to: "/growth/channels", staffOnly: true },
  { key: "growth_knowledge", section: "growth", label: "دانشِ محصول", icon: "bulb", to: "/growth/knowledge", staffOnly: true },
  { key: "growth_suppression", section: "growth", label: "تماس نگیر", icon: "ban", to: "/growth/do-not-contact", staffOnly: true },
  { key: "growth_settings", section: "growth", label: "تنظیمات جذب مشتری", icon: "settings", to: "/growth/settings", staffOnly: true },

  // ---------------------------------------------------------------- ادمین
  { key: "crm", section: "admin", label: "CRM", icon: "users", to: "/admin", end: true, staffOnly: true },
  { key: "marketing_report", section: "admin", label: "گزارش بازاریابی", icon: "trending", to: "/admin/marketing", staffOnly: true },
  { key: "rewards", section: "admin", label: "پاداش‌ها", icon: "wallet", to: "/admin/rewards", staffOnly: true },
  { key: "providers", section: "admin", label: "موتورهای AI", icon: "cpu", to: "/admin/providers", staffOnly: true },

  // -------------------------------------------------------------- ابزارها
  { key: "studio_builder", section: "tools", label: "سایت‌ساز", icon: "box", to: "/tools/studio", staffOnly: true },
  { key: "video3d", section: "tools", label: "ویدیوی سه‌بعدی", icon: "film", to: "/tools/3d", staffOnly: true },
  { key: "compute", section: "tools", label: "سرورهای پردازش", icon: "cpu", to: "/tools/compute", end: true, staffOnly: true },
  // «برنامهٔ زمانیِ پردازش» (کارهای سنگین کِی اجرا شوند + پیشرفتِ روشن‌شدنِ سرور): زبانهٔ بخشِ پردازش، نه گزینهٔ جدایِ منو (جایگزینِ صفحهٔ یک‌شبهٔ «امشب»)
  { key: "compute_schedule", section: "tools", label: "برنامهٔ زمانیِ پردازش", icon: "clock", to: "/tools/compute/schedule", end: true, staffOnly: true, menu: false },
  // صف، آزمون، گزارش و دانلودِ مدل‌ها هم زبانهٔ همان بخش‌اند (نوارِ زبانهٔ «سرورهای پردازش» بالای هر پنج صفحه): فقط یک گزینه در منو می‌ماند (منوی ۱۴۰۵/۰۹/۱۶)
  { key: "compute_queue", section: "tools", label: "صفِ پردازش", icon: "clock", to: "/tools/compute/queue", end: true, staffOnly: true, menu: false },
  { key: "compute_selftest", section: "tools", label: "آزمونِ خودکارِ سرورِ پردازش", icon: "check", to: "/tools/compute/selftest", end: true, staffOnly: true, menu: false },
  { key: "compute_report", section: "tools", label: "گزارشِ سرورهای پردازش", icon: "chart", to: "/tools/compute/report", end: true, staffOnly: true, menu: false },
  { key: "compute_models", section: "tools", label: "دانلودِ مدل‌ها", icon: "download", to: "/tools/models", end: true, staffOnly: true, menu: false },
  { key: "egress", section: "tools", label: "پراکسی و VPN", icon: "shield", to: "/tools/egress", end: true, staffOnly: true },
  { key: "mobile", section: "tools", label: "دستگاه‌های موبایل", icon: "link", to: "/tools/mobile", end: true, staffOnly: true },
  { key: "domain_ssl", section: "tools", label: "دامنه و SSL", icon: "shield", to: "/tools/domain", end: true, staffOnly: true },
  { key: "marketing_insight", section: "tools", label: "کنترل بازدید و بازخورد مارکتینگ", icon: "chart", to: "/admin/nm_insight/dashboardpage/", staffOnly: true, external: true },
  { key: "marketing_ab", section: "tools", label: "آزمایش A/B", icon: "chart", to: "/tools/ab", end: true, staffOnly: true },
  { key: "django_admin", section: "tools", label: "ادمینِ جنگو", icon: "settings", to: "/admin/", staffOnly: true, external: true },
];

/** آدرسِ نهایی یک صفحه؛ برای صفحه‌های وابسته به فروشگاه، شناسه‌ی فروشگاهِ فعال را می‌گیرد. */
export function pageHref(page: PanelPage, id: string | null): string {
  return typeof page.to === "function" ? page.to(id ?? "") : page.to;
}
