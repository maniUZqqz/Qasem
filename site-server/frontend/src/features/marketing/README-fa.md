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
