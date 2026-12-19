# برنامهٔ بازاریابی و گزارشِ ایراد — `frontend/src/features/marketing`

صفحهٔ برنامهٔ بازاریابی، راهنمای آزمون و دکمهٔ «گزارشِ ایراد».

## فایل‌ها

| فایل | کار |
|---|---|
| `BugReportButton.tsx` | دکمهٔ «گزارشِ ایراد» کنارِ قرصِ نسخه: بخش، توضیح و تصویر را به `/bug-reports/` می‌فرستد. |
| `ItemTone.tsx` | لحنِ صدای هر کارِ برنامه (پیشنهادِ برنامه‌ریز + تغییر + نمونهٔ شنیداری) و هشدارهای نگهبانِ هویتِ کانال با «اصلاحِ یک‌کلیکی» و «انحرافِ عمدی». |
| `MarketingPlanPage.tsx` | صفحهٔ «برنامهٔ بازاریابی»: وضعیتِ هر قلم، تصمیم‌ها و اجرا (`/stores/{id}/marketing-plan/`)؛ زبانهٔ «برنامهٔ دو هفته» / «خط‌های محصول». |
| `TestGuidePage.tsx` | راهنمای آزمونِ بخش‌ها برای مالک. |
| `api.ts` | کلاینتِ API ِ برنامهٔ بازاریابی و رویدادِ بازکردنِ پنجرهٔ گزارشِ ایراد. |
| `marketing.css` | سبکِ صفحه‌های بازاریابی. |
| `ab/` | صفحهٔ «آزمایش A/B» (`/tools/ab`، فقط کارکنان): `AbTestsPage.tsx`، `api.ts`، `model.ts`؛ جزئیات در `ab/README-fa.md`. |

## دورِ «بازبینیِ بازارِ ۴» (۱۲/۱۳)

- `MarketingPlanPage.tsx` ⇐ `Counters`: کارت‌های «در حالِ ساخت» (`counts.running`) و «هنوز ساخته نشده» (`counts.planned`) وقتی صفر نیستند می‌آیند تا جمعِ کارت‌های وضعیت همان «کار در برنامه» باشد؛ عقب‌نشینیِ بازنویسیِ هوشمند با دلیلِ کهنه (`ai.backoff.stale`: دلیل «سرورِ پردازش خاموش» بود و سرور حالا روشن است) با عنوانِ «به‌زودی دوباره امتحان می‌شود» و بی‌تاریخِ «تا …» نشان داده می‌شود.
- `api.ts` ⇐ `PlanCounts.running/planned` و `AiState.backoff.stale` (اختیاری؛ سرورِ قدیمی‌تر ندارد).
- یادداشت و برچسبِ هر پیوند (RefRow) از سرور فارسی و با نامِ امروزِ برند می‌آید؛ صفحه متنِ خام را تغییر نمی‌دهد.

## API های بک‌اند که این پوشه صدا می‌زند (نمونه)

- `POST /bug-reports/`
- `GET /stores/{}/marketing-plan/`
- `POST /stores/{}/marketing-plan/`
- `PATCH /stores/{}/marketing-plan/items/{}/`
- `POST /stores/{}/marketing-plan/items/{}/`
- `GET /stores/{}/test-guide/`
- `GET /stores/{}/bug-reports/`
- `PATCH /bug-reports/{}/`
- `GET /bug-reports/sections/`

> نکته: این فایل با توضیحِ هر فایل در `docs/FILES-fa.md` و معماریِ کلی در `docs/ARCHITECTURE-fa.md` هماهنگ است. همهٔ تغییرِ این دستهٔ مستندسازی «فقط کامنت» بوده و با `tools/check_comments_only.py` اثبات شده است.
