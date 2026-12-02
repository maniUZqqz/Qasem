# استودیوی موشن — `frontend/src/features/content/motion`

ساختِ ویدیوی موشن از قطعه‌ها و سبک‌ها با پیش‌نمایشِ زنده (Remotion) و کنترلِ کیفیت (apps/motion).

## فایل‌ها

| فایل | کار |
|---|---|
| `FieldsForm.tsx` | فرمِ فیلدهای قطعه‌های موشن با نامِ فارسیِ فیلدها و انتخابگرِ تصویر. |
| `MotionStudioPage.tsx` | «استودیوی موشن»: طرح، قطعه‌ها، پیش‌نمایشِ زنده، چت‌ویرایش و کنترلِ کیفیت. |
| `PlanList.tsx` | طرح‌های ذخیره‌شدهٔ فروشگاه: بازکردن، حذف، طرحِ تازه. |
| `PlanTools.tsx` | ابزارهای طرح: تاریخچه، چت‌ویرایش، پنلِ کنترلِ کیفیت و صدا. |
| `PlayerFrame.tsx` | پیش‌نمایشِ زندهٔ ویدیو (Remotion Player) داخلِ iframe ِ سندباکس. |
| `RenderHistory.tsx` | تاریخچهٔ رندرهای طرحِ موشن. |
| `ScenePlan.tsx` | برنامهٔ صحنه‌ها و انتخابگرِ قطعه. |
| `StyleEditor.tsx` | ویرایشگرِ «سبکِ تازه»: پالت، قلم، پس‌زمینه، بافت و … |
| `StyleGallery.tsx` | گالریِ سبک‌های موشن با اقدام‌های سفارشی. |
| `api.ts` | کلاینتِ API ِ «استودیوی موشن» (بک‌اند apps/motion). |
| `ownerNames.ts` | نام‌هایی که مالک برای سبک‌های موشن نوشته ⇒ شناسهٔ سبک (`ownerLabel`، `styleMatches`). |

## API های بک‌اند که این پوشه صدا می‌زند (نمونه)

- `GET /motion/styles/`
- `GET {}/`
- `GET {}/sources/`
- `POST {}/assets/`
- `POST {}/preview/`
- `POST {}/ai/`
- `GET /motion/library/`
- `GET {}/sound/`

> نکته: این فایل با توضیحِ هر فایل در `docs/FILES-fa.md` و معماریِ کلی در `docs/ARCHITECTURE-fa.md` هماهنگ است. همهٔ تغییرِ این دستهٔ مستندسازی «فقط کامنت» بوده و با `tools/check_comments_only.py` اثبات شده است.
