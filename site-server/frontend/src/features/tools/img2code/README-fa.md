# تصویر به کد — `frontend/src/features/tools/img2code`

اسکرین‌شات ⇒ HTML/CSSِ قابل‌ویرایش (apps/img2code).

## فایل‌ها

| فایل | کار |
|---|---|
| `ImageToCodePage.tsx` | صفحهٔ «تصویر به کد»: اسکرین‌شات ⇒ HTML/CSSِ قابل‌ویرایش و پیش‌نویسِ صفحه در سایت‌ساز. |
| `NewForm.tsx` | فرمِ «تبدیلِ تازه»: اسکرین‌شات یا نشانیِ صفحه + حالتِ دقیق/واکنش‌گرا + زبان. |
| `ResultView.tsx` | نمایشِ نتیجهٔ تبدیل: پیش‌نمایش، کد، امتیاز و بازبینی. |
| `api.ts` | کلاینتِ API ِ «تصویر به کد» (بک‌اند apps/img2code). |
| `img2code.css` | سبکِ «تصویر به کد». |

## API های بک‌اند که این پوشه صدا می‌زند (نمونه)

- `GET /stores/`
- `GET {}{}/`
- `DELETE {}{}/`
- `POST {}{}/cancel/`
- `POST {}{}/again/`
- `GET {}{}/code/`
- `GET {}{}/files/{}`
- `GET {}{}/site-targets/`

> نکته: این فایل با توضیحِ هر فایل در `docs/FILES-fa.md` و معماریِ کلی در `docs/ARCHITECTURE-fa.md` هماهنگ است. همهٔ تغییرِ این دستهٔ مستندسازی «فقط کامنت» بوده و با `tools/check_comments_only.py` اثبات شده است.
