# منطق و دادهٔ سایتِ عمومی — `website/lib`

کلاینتِ API، زبان، متن‌های بازاریابی، صفحه‌های ویژگی/راه‌حل/مورد استفاده/مقایسه، وبلاگ، قیمت، سئو (JSON-LD)، تحلیلِ درونی (`track.ts`) و موتورِ ابزارهای رایگان (`tools/`).

## فایل‌ها

| فایل | کار |
|---|---|
| `api.ts` | یک راهِ واحدِ فراخوانیِ بک‌اند با timeout یکسان (`ask`، `askReach`، `announce`). nmpolish: «جوابِ خالی» (هنوز ردیفی در ادمین نیست) با «empty» لاگ می‌شود، نه «backend unreachable»؛ این پیام فقط وقتی است که بک‌اند واقعاً جواب ندهد. `site.ts`، `seoPages.ts`، `faq.ts`، `showcase.ts` و `blog.ts` همه از `askReach`/`reachOf` استفاده می‌کنند. |
| `apiBase.ts` | نشانیِ Django برای سرورِ Next (فقط سمتِ سرور، `internalApiBase`). |
| `blog.ts` | مقاله‌های وبلاگ از بک‌اند با فایل‌های Markdown به‌عنوان پشتیبان (`getPosts`). |
| `compare.ts` | دادهٔ صفحه‌های مقایسه (`comparisonsFor`، `getComparison`). |
| `content.ts` | متن‌های بازاریابی در دو زبان (هر ادعایی که سایت می‌کند اینجاست؛ قیمت‌ها از بک‌اند). |
| `dict.ts` | واژه‌های رابط (ناوبری، دکمه‌ها، فوتر) در دو زبان (`dict`). |
| `faq.ts` | پرسش‌های متداول از ادمین با پشتیبانِ نسخهٔ همراهِ کد. |
| `featurePages.ts` | صفحه‌های اختصاصیِ ویژگی‌ها (`featurePagesFor`، `getFeaturePage`). |
| `i18n.ts` | زیرساختِ زبان: فارسی در ریشه و انگلیسی با پیشوندِ `/en` (`LOCALES`، `isLocale`). |
| `legal.ts` | متنِ صفحه‌های حقوقی (پیش‌نویسِ صادقانه؛ مشاورهٔ حقوقی نیست). |
| `plans.ts` | دریافتِ پلن‌ها از بک‌اند و قالبِ تومان (`getPlans`، `toman`). |
| `proof.ts` | مطالعه‌های موردی، مشتریان، نظرات و منابع (§11، §12، §13، §19). |
| `publicApi.ts` | نشانیِ API برای کدی که در مرورگرِ بازدیدکننده اجرا می‌شود (`NEXT_PUBLIC_*`). |
| `seo.ts` | کمکی‌های داده‌ساختار (Organization، WebSite، BreadcrumbList، …) و `SITE_URL`. |
| `seoPages.ts` | راه‌حل‌ها، موردهای استفاده، صفحه‌های ویژگی و مقایسه‌ها از ادمین روی نسخهٔ همراهِ کد ادغام می‌شوند. |
| `showcase.ts` | نمونه‌کارهای واقعی از ادمین با پشتیبانِ همراهِ کد (`getWorks`). |
| `site.ts` | نام، شعار، تماس و کلیدواژه‌های سایت از ادمین (`getSite`). |
| `solutions.ts` | صفحه‌های راه‌حلِ صنفی (`solutionsFor`، `getSolution`). |
| `track.ts` | کلاینتِ تحلیلِ درونی (first-party): جلسه، رویدادها، `flush` و ثبتِ هنگامِ ترک صفحه. |
| `useCases.ts` | صفحه‌های «مورد استفاده» (`useCasesFor`، `getUseCase`). |
| `version.ts` | نسخهٔ نرم‌افزار برای نشانِ فوتر از `/api/v1/version/` (سمتِ سرور؛ نوع و قالب‌بندی را از `versionFormat.ts` می‌گیرد و دوباره export می‌کند). |
| `versionFormat.ts` | (sweep4) بخشِ خالصِ نسخه: نوع، `parseVersion`، `versionTitle`؛ مرورگر هم import می‌کند (بدونِ `apiBase`). |

## زیرپوشه‌ها

- `tools/` — 2 فایل

## API های بک‌اند که این پوشه صدا می‌زند (نمونه)

- `{}/api/v1{}`
- `{}/api/v1/plans/`
- `{}/api/v1/version/`

> نکته: این فایل با توضیحِ هر فایل در `docs/FILES-fa.md` و معماریِ کلی در `docs/ARCHITECTURE-fa.md` هماهنگ است. همهٔ تغییرِ این دستهٔ مستندسازی «فقط کامنت» بوده و با `tools/check_comments_only.py` اثبات شده است.
