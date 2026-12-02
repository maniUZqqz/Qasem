# طراحِ خودکارِ عکس — `frontend/src/features/content/photo/designer`

طراحی گروهی با الگو/دستور و سبکِ برند؛ تحلیل ⇒ برنامه ⇒ اعمال.

## فایل‌ها

| فایل | کار |
|---|---|
| `BatchPanel.tsx` | «طراحیِ گروهی»: چند عکس + الگو/دستور + سبکِ برند ⇒ جدولِ نتیجه. |
| `BrandForm.tsx` | فرمِ سبکِ برند (رنگ، قلم، لوگو) برای طراحِ خودکار. |
| `DesignerPanel.tsx` | پنلِ «طراحِ خودکار»: تحلیل ⇒ برنامه ⇒ اعمال، با گزارشِ دورها. |
| `EditorSettings.tsx` | «تنظیماتِ ادیتور عکس»: پیش‌فرضِ کمکِ هوش مصنوعی و سبکِ برند. |
| `StepEditor.tsx` | ویرایشِ یک مرحلهٔ طراحی (روشن/خاموش، دلیل، پارامترهای مهم). |
| `api.ts` | کلاینتِ API ِ «طراحِ خودکار» (بک‌اند apps/photoedit/views_designer). |
| `brandApi.ts` | تنظیماتِ فروشگاه برای ادیتور و برند (`/settings/`). |
| `designer.css` | سبکِ طراحِ خودکار. |
| `labels.ts` | برچسب‌های فارسیِ گزینه‌ها و پارامترهای طراحِ خودکار. |

## API های بک‌اند که این پوشه صدا می‌زند (نمونه)

- `GET {}/`
- `POST {}/analyze/`
- `POST {}/designs/`
- `GET {}/designs/{}/`
- `GET {}/designs/`
- `DELETE {}/designs/{}/`
- `POST {}/designs/{}/rerender/`
- `POST {}/designs/{}/apply/`
- `GET {}/settings/`
- `PUT {}/settings/`

> نکته: این فایل با توضیحِ هر فایل در `docs/FILES-fa.md` و معماریِ کلی در `docs/ARCHITECTURE-fa.md` هماهنگ است. همهٔ تغییرِ این دستهٔ مستندسازی «فقط کامنت» بوده و با `tools/check_comments_only.py` اثبات شده است.
