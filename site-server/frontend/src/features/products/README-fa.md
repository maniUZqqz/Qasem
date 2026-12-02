# محصول — `frontend/src/features/products`

صفحهٔ محصول با زبانه‌ها: مشخصات، هوش، بازار، تصاویر، کپشن، ویدیو و پیشرفته.

## فایل‌ها

| فایل | کار |
|---|---|
| `ProductDetailsPage.tsx` | صفحهٔ مشخصات، عکس‌ها و ویژگی‌های محصول (آنچه کاربر خودش وارد می‌کند). |
| `ProductLayout.tsx` | قابِ صفحهٔ محصول با زبانه‌ها و هوکِ `useProduct`. |
| `tabs.tsx` | زبانه‌های محصول (هوش، بازار، تصاویر، کپشن، ویدیو، پیشرفته) که پنل‌های موجود را رندر می‌کنند. |

## API های بک‌اند که این پوشه صدا می‌زند (نمونه)

- `PATCH /products/{}/`
- `POST /products/{}/images/`
- `DELETE /products/{}/images/{}/`
- `POST /products/{}/attributes/`
- `GET /products/{}/`
- `DELETE /products/{}/`

> نکته: این فایل با توضیحِ هر فایل در `docs/FILES-fa.md` و معماریِ کلی در `docs/ARCHITECTURE-fa.md` هماهنگ است. همهٔ تغییرِ این دستهٔ مستندسازی «فقط کامنت» بوده و با `tools/check_comments_only.py` اثبات شده است.
