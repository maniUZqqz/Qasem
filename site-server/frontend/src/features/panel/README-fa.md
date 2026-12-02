# هستهٔ پنل — `frontend/src/features/panel`

ثبتِ منو (`registry.ts`)، پرچم‌های روشن/خاموشِ صفحه‌ها، عنوانِ تب و «صفحه پیدا نشد».

## فایل‌ها

| فایل | کار |
|---|---|
| `FlagsContext.tsx` | پرچم‌های پنل (`GET /panel/flags/`): کدام دسته/صفحه/قابلیت برای کاربر روشن است؛ `FlagsProvider`، `useFlags`، `useFeature`، `Feature`، `PageGate`. |
| `NotFoundCard.tsx` | کارتِ «صفحه پیدا نشد» (بدونِ هوکِ احراز هویت و قاب، برای آزمونِ ساده). |
| `NotFoundPage.tsx` | مسیرِ «پیدا نشد» و `LegacyRedirect` برای آدرس‌های قدیمیِ پنل. |
| `PageTitle.tsx` | عنوانِ تبِ مرورگر را از `titleFor` می‌گذارد. |
| `notFound.ts` | پیشنهادِ «شاید این صفحه‌ها را می‌خواستید» با فاصلهٔ ویرایشی (`suggestPages`). |
| `registry.ts` | فهرستِ منوی پنل — تنها منبعِ حقیقتِ دسته‌ها و صفحه‌ها (کلیدها با backend/apps/panel/registry.py یکی است). |
| `tabTitle.ts` | ساختنِ عنوانِ تبِ مرورگر از registry.ts. |

## API های بک‌اند که این پوشه صدا می‌زند (نمونه)

- `GET /panel/flags/`

## اگر خواستید چیزی را عوض کنید

- صفحهٔ تازه در منو ⇐ `registry.ts`

> نکته: این فایل با توضیحِ هر فایل در `docs/FILES-fa.md` و معماریِ کلی در `docs/ARCHITECTURE-fa.md` هماهنگ است. همهٔ تغییرِ این دستهٔ مستندسازی «فقط کامنت» بوده و با `tools/check_comments_only.py` اثبات شده است.
