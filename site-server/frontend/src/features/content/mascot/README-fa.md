# ماسکوتِ برند — `frontend/src/features/content/mascot`

صفحهٔ ساخت/ویرایشِ ماسکوت (apps/mascot).

## فایل‌ها

| فایل | کار |
|---|---|
| `MascotPage.tsx` | صفحهٔ «ماسکوتِ برند»: ساخت/ویرایشِ ماسکوت، بررسی و دانلود با توکن. |
| `api.ts` | کلاینتِ API ِ ماسکوت (بک‌اند apps/mascot). |
| `mascot.css` | سبکِ ماسکوت. |

## API های بک‌اند که این پوشه صدا می‌زند (نمونه)

- `GET {}/`
- `POST {}/`
- `PATCH {}/{}/`
- `DELETE {}/{}/`
- `POST {}/{}/lock/`
- `POST {}/{}/unlock/`
- `POST {}/{}/preview/`
- `POST {}/{}/render/`

> نکته: این فایل با توضیحِ هر فایل در `docs/FILES-fa.md` و معماریِ کلی در `docs/ARCHITECTURE-fa.md` هماهنگ است. همهٔ تغییرِ این دستهٔ مستندسازی «فقط کامنت» بوده و با `tools/check_comments_only.py` اثبات شده است.
