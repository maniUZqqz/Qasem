# تامنیل‌ساز — `frontend/src/features/content/thumbs`

ساختِ تامنیل با ایده، مرجع، لایه‌ها و تاریخچه (apps/thumbs).

## فایل‌ها

| فایل | کار |
|---|---|
| `IdeasPanel.tsx` | پنلِ «ایده» تامنیل‌ساز: عنوانِ قلاب‌دار + مفهومِ تصویری + سبک. |
| `ImagePicker.tsx` | انتخابِ عکس برای تامنیل: کتابخانه، آپلود یا عکسِ محصول. |
| `ReferenceBoard.tsx` | «مرجع»: پین/پوستر/عکس ⇒ رنگ و حال‌وهوا. |
| `SeriesForm.tsx` | «سریِ هم‌شکل»: از یک کاور، برای هر عنوان یک کاور با شمارهٔ خودش. |
| `ThumbnailMakerPage.tsx` | «تامنیل‌ساز»: لایه‌ها، سبک‌ها، قالب‌ها و تاریخچه. |
| `api.ts` | کلاینتِ API ِ تامنیل‌ساز (بک‌اند apps/thumbs). |
| `historyUtil.ts` | منطقِ خالصِ تاریخچه و هشدارهای تامنیل‌ساز. |
| `thumbs.css` | سبکِ تامنیل‌ساز. |

## API های بک‌اند که این پوشه صدا می‌زند (نمونه)

- `GET {}/`
- `GET {}/moodboard/`
- `POST {}/ideas/`
- `GET {}/references/`
- `POST {}/references/search/`
- `POST {}/references/`
- `DELETE {}/references/{}/`
- `POST {}/preview/`

> نکته: این فایل با توضیحِ هر فایل در `docs/FILES-fa.md` و معماریِ کلی در `docs/ARCHITECTURE-fa.md` هماهنگ است. همهٔ تغییرِ این دستهٔ مستندسازی «فقط کامنت» بوده و با `tools/check_comments_only.py` اثبات شده است.
