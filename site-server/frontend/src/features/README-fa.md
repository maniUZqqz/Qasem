# ویژگی‌های پنل (دامنه‌های کاری) — `frontend/src/features`

هر پوشه یک دامنهٔ کاری است و معمولاً شاملِ صفحه‌ها، اجزای مخصوصِ خودش، `api.ts` (کلاینتِ همان بخشِ بک‌اند) و گاهی منطقِ خالصِ آزمون‌پذیر (`model.ts`، `logic.ts`) و `*.css` است. نامِ پوشه با اپِ هم‌نامش در `backend/apps/` هماهنگ است (مثلاً `features/shoot` ⇔ `apps/shoot`). صفحه‌ها فقط در `App.tsx` به مسیر وصل می‌شوند.

## زیرپوشه‌ها

- `admin/` — بخشِ مدیریت (فقط مدیر) (جزئیات: `admin/README-fa.md`)
- `ai/` — کارت‌های هوش مصنوعی (جزئیات: `ai/README-fa.md`)
- `analytics/` — آمار (جزئیات: `analytics/README-fa.md`)
- `audio/` — صدا (جزئیات: `audio/README-fa.md`)
- `auth/` — احراز هویت (جزئیات: `auth/README-fa.md`)
- `billing/` — پلن و پرداخت (جزئیات: `billing/README-fa.md`)
- `brandchar/` — شخصیتِ برند (جزئیات: `brandchar/README-fa.md`)
- `campaigns/` — کمپین‌ها (جزئیات: `campaigns/README-fa.md`)
- `changelog/` — تاریخچهٔ تغییرات (جزئیات: `changelog/README-fa.md`)
- `content/` — تولید محتوا (جزئیات: `content/README-fa.md`)
- `customers/` — مشتریان و فروش (جزئیات: `customers/README-fa.md`)
- `design/` — استودیوی طراحی (جزئیات: `design/README-fa.md`)
- `growth/` — جذب مشتری (موتورِ رشد) (جزئیات: `growth/README-fa.md`)
- `inbox/` — صندوق پیامِ یکپارچه (جزئیات: `inbox/README-fa.md`)
- `looks/` — سبکِ تصویر (جزئیات: `looks/README-fa.md`)
- `marketing/` — برنامهٔ بازاریابی و گزارشِ ایراد (جزئیات: `marketing/README-fa.md`)
- `mobile/` — دستگاه‌های موبایل (جزئیات: `mobile/README-fa.md`)
- `panel/` — هستهٔ پنل (جزئیات: `panel/README-fa.md`)
- `products/` — محصول (جزئیات: `products/README-fa.md`)
- `shoot/` — فیلم‌برداریِ هدایت‌شده (جزئیات: `shoot/README-fa.md`)
- `stores/` — فروشگاه (جزئیات: `stores/README-fa.md`)
- `tools/` — ابزارها (کارکنان) (جزئیات: `tools/README-fa.md`)

## اگر خواستید چیزی را عوض کنید

- دامنهٔ تازه ⇐ پوشهٔ تازه + `api.ts` + صفحه‌ها؛ سپس `App.tsx` و `features/panel/registry.ts`

> نکته: این فایل با توضیحِ هر فایل در `docs/FILES-fa.md` و معماریِ کلی در `docs/ARCHITECTURE-fa.md` هماهنگ است. همهٔ تغییرِ این دستهٔ مستندسازی «فقط کامنت» بوده و با `tools/check_comments_only.py` اثبات شده است.
