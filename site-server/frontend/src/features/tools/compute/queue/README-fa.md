# صفِ پردازش — `frontend/src/features/tools/compute/queue`

صفحهٔ صفِ کارهای نودِ پردازش با گروه‌بندی، علتِ انتظار و تلاشِ دوباره.

## فایل‌ها

| فایل | کار |
|---|---|
| `DeviceInfo.tsx` | «روی چه دستگاهی اجرا شد؟» (GPU/CPU و علتِ آن) برای کارهای پردازشی. |
| `JobOutputs.tsx` | خروجیِ یک کارِ پردازشی در جزئیاتِ آن. |
| `StoreJobs.tsx` | پنلِ «کارهای فروشگاه‌ها که ناموفق یا لغو شدند» با تلاشِ دوباره (`/compute/store-jobs/`). |
| `index.tsx` | صفحهٔ «صفِ پردازش»: کارهای منتظرِ نود، فیلترها، لغو/تلاشِ دوباره (`/compute/queue/`). |
| `model.ts` | منطقِ خالصِ صفحهٔ صفِ پردازش و نشانِ بالای صفحه (گروه‌بندی، علتِ انتظار، متن‌ها). |
| `queue.css` | سبکِ صفحهٔ صفِ پردازش. |

## API های بک‌اند که این پوشه صدا می‌زند (نمونه)

- `GET /compute/store-jobs/?state=bad&days=7&limit=50`
- `POST /compute/store-jobs/{}/retry/`
- `POST /compute/store-jobs/retry-all/`
- `GET /compute/queue/?{}`
- `POST /compute/queue/{}/{}/`
- `POST /compute/queue/cancel-waiting/`
- `POST /compute/queue/retry-failed/`

> نکته: این فایل با توضیحِ هر فایل در `docs/FILES-fa.md` و معماریِ کلی در `docs/ARCHITECTURE-fa.md` هماهنگ است. همهٔ تغییرِ این دستهٔ مستندسازی «فقط کامنت» بوده و با `tools/check_comments_only.py` اثبات شده است.
