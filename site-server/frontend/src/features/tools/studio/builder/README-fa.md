# ویرایشگرِ دیداریِ سایت‌ساز — `frontend/src/features/tools/studio/builder`

بوم (iframe با خروجیِ رندرِ سرور)، پنل‌ها، فرم‌سازِ بلوک‌ها، ذخیرهٔ خودکار و بررسیِ پیش از انتشار.

## فایل‌ها

| فایل | کار |
|---|---|
| `Builder.tsx` | ویرایشگرِ دیداریِ سایت‌ساز: تمام‌صفحه و lazy؛ بوم، پنل‌ها، ذخیرهٔ خودکار و انتشار. |
| `PublishCheck.tsx` | پنجرهٔ «پیش از انتشار»: یافته‌های متنِ نمونه/پیوندِ خالی و … قبل از انتشارِ زنده. |
| `StartPage.tsx` | گامِ اولِ کاربرِ تازه‌کار: انتخابِ قالبِ شروع. |
| `builder.css` | سبکِ ویرایشگرِ دیداری. |
| `canvas.ts` | کنترل‌کنندهٔ بوم (iframe): محتوا همان خروجیِ رندرکنندهٔ سرور است؛ کلاسِ `CanvasCtl`. |
| `designKit.tsx` | سبکِ طراحی و قطعه‌های آمادهٔ سایت‌ساز: `StylePicker`، `ComponentsPanel`. |
| `doc.ts` | مدلِ سند و عملیاتِ درختیِ ویرایشگرِ دیداری (رندر فقط سمتِ سرور). |
| `editSession.ts` | «ذخیرهٔ حینِ نوشتن»: تایمرها و کلاسِ `EditSession` برای ذخیرهٔ تأخیری. |
| `fields.tsx` | فرم‌سازِ تنظیماتِ بلوک‌ها از روی تعریفِ سرور (catalog.py). |
| `panels.tsx` | پنل‌های کناریِ ویرایشگر: کتابخانه، طرح، پوسته، منو، رسانه. |
| `publishFindings.ts` | بررسیِ پیش از انتشار: متنِ نمونه، شمارهٔ ساختگی، پیوندِ خالی، تصویرِ نمونه. |
| `saveSync.ts` | منطقِ خالصِ «ذخیرهٔ خودکار» (وضعیتِ ذخیره، تأخیرِ تلاشِ دوباره). |
| `types.ts` | نوع‌های ویرایشگرِ دیداری (رنگ‌های پوسته، سبک، منو). |

## API های بک‌اند که این پوشه صدا می‌زند (نمونه)

- `GET /studio/projects/{}/builder/bootstrap/`
- `PUT /studio/projects/{}/builder/design/`
- `/api/v1/studio/projects/{}/builder/design/`
- `PUT /studio/projects/{}/builder/theme/`
- `POST /studio/projects/{}/builder/sections/`
- `POST /studio/projects/{}/builder/render/`
- `GET /studio/projects/{}/builder/sections/{}/`
- `POST /studio/projects/{}/builder/check/`
- `GET /studio/projects/{}/builder/catalog/`
- `POST /studio/projects/{}/builder/pages/{}/starter/`

> نکته: این فایل با توضیحِ هر فایل در `docs/FILES-fa.md` و معماریِ کلی در `docs/ARCHITECTURE-fa.md` هماهنگ است. همهٔ تغییرِ این دستهٔ مستندسازی «فقط کامنت» بوده و با `tools/check_comments_only.py` اثبات شده است.
