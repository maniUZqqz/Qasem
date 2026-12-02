# جذب مشتری (موتورِ رشد) — `frontend/src/features/growth`

پایگاهِ لید، ورودِ CSV/دستی/خودکار، پیام‌رسانیِ انطباق‌محور (کمپین، قالب، صفِ دستی) و «مشتری‌یاب» (`finder/`) (apps/growth_engine). فقط کارکنان.

## فایل‌ها

| فایل | کار |
|---|---|
| `GrowthLayout.tsx` | قابِ «جذب مشتری» (فقط کارکنان): عنوان و زبانه‌ها؛ سرور هر درخواست را دوباره بررسی می‌کند. |
| `MetaContext.tsx` | Context ِ متادیتای موتورِ رشد (`GET /growth/meta/`: وضعیت‌ها، نوع‌ها، کشورها، سقفِ CSV) و هوکِ `useMeta`. |
| `api.ts` | کمکی‌های نازکِ روی کلاینتِ axios برای موتورِ رشد: تابعِ `g(...)`، دانلود، مدیریتِ خطای فیلدی. |
| `format.ts` | قالب‌بندیِ تاریخِ جلالی، «چند وقت پیش»، عدد و حجم برای صفحه‌های رشد. |
| `index.tsx` | مسیرهای `/growth/…` (هر صفحه پشتِ `PageGate` با کلیدِ registry). |
| `types.ts` | نوع‌های API ِ موتورِ رشد (بازتابِ serializer های backend/apps/growth_engine). |

## زیرپوشه‌ها

- `components/` — اجزای موتورِ رشد (جزئیات: `components/README-fa.md`)
- `finder/` — مشتری‌یاب (جزئیات: `finder/README-fa.md`)
- `outreach/` — 3 فایل
- `pages/` — صفحه‌های جذب مشتری (جزئیات: `pages/README-fa.md`)

> نکته: این فایل با توضیحِ هر فایل در `docs/FILES-fa.md` و معماریِ کلی در `docs/ARCHITECTURE-fa.md` هماهنگ است. همهٔ تغییرِ این دستهٔ مستندسازی «فقط کامنت» بوده و با `tools/check_comments_only.py` اثبات شده است.
