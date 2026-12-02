# کارگردانِ ویدیو — `frontend/src/features/content/video/director`

ساختِ مرحله‌به‌مرحلهٔ تدوین با ابزارها و پارامترها، پیش‌نویس‌ها و تنظیماتِ ویرایشگر.

## فایل‌ها

| فایل | کار |
|---|---|
| `DraftsList.tsx` | پیش‌نویس‌های بازنشدهٔ کارگردان. |
| `EditorSettings.tsx` | تنظیماتِ ویرایشگرِ ویدیو برای فروشگاه (کمکِ هوش مصنوعی و …). |
| `VideoDirector.tsx` | «کارگردان»: ساختِ مرحله‌به‌مرحلهٔ تدوین با ابزارها و پارامترها. |
| `api.ts` | کلاینتِ API ِ «کارگردان» (بک‌اند apps/content). |
| `director.css` | سبکِ کارگردان. |

## API های بک‌اند که این پوشه صدا می‌زند (نمونه)

- `GET {}/catalogue/`
- `POST {}/run/`
- `POST {}/rerun/`
- `GET {}/drafts/`
- `POST {}/drafts/{}/open/`
- `DELETE {}/drafts/{}/`
- `GET /stores/{}/editor/settings/`
- `PUT /stores/{}/editor/settings/`

> نکته: این فایل با توضیحِ هر فایل در `docs/FILES-fa.md` و معماریِ کلی در `docs/ARCHITECTURE-fa.md` هماهنگ است. همهٔ تغییرِ این دستهٔ مستندسازی «فقط کامنت» بوده و با `tools/check_comments_only.py` اثبات شده است.
