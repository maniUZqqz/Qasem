# لایهٔ تلفظ — `frontend/src/features/audio/pronunciation`

صفحهٔ «تلفظ»: آزمونِ پیش/پس، واژه‌نامه و تنظیمات؛ همخوان با backend/apps/pronunciation.

## فایل‌ها

| فایل | کار |
|---|---|
| `PronunciationPage.tsx` | صفحهٔ «تلفظ»: آزمونِ پیش/پس، واژه‌نامهٔ مشترک و فروشگاهی، تنظیماتِ لایهٔ تلفظِ فارسی پیش از موتورِ صدا. |
| `api.ts` | کلاینتِ API ِ لایهٔ تلفظ (بک‌اند apps/pronunciation): تنظیمات، موتورها و اجرای آزمون. |

## API های بک‌اند که این پوشه صدا می‌زند (نمونه)

- `GET {}/`
- `PATCH {}/settings/`
- `POST {}/preview/`
- `POST {}/convert/`
- `POST {}/listen/`
- `GET {}/listen/{}/`
- `GET {}/shared/`
- `GET {}/lexicon/`

> نکته: این فایل با توضیحِ هر فایل در `docs/FILES-fa.md` و معماریِ کلی در `docs/ARCHITECTURE-fa.md` هماهنگ است. همهٔ تغییرِ این دستهٔ مستندسازی «فقط کامنت» بوده و با `tools/check_comments_only.py` اثبات شده است.
