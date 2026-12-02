# کلاینتِ API — `frontend/src/api`

کلاینتِ axios (`client.ts`) با توکن و تازه‌سازیِ خودکار، و خواندنِ جریانِ SSE ِ پیشرفتِ کارها (`jobStream.ts`).

## فایل‌ها

| فایل | کار |
|---|---|
| `client.ts` | کلاینتِ axios به `/api/v1`: افزودنِ توکن JWT، تازه‌سازیِ خودکارِ توکن روی 401، ثبتِ آخرین خطاهای API، `fetchAllPages` و `errorMessage`. |
| `jobStream.ts` | خواندنِ جریانِ SSE ِ پیشرفتِ کارها (`/jobs/{id}/stream/`) با fetch (چون EventSource هدرِ Authorization نمی‌فرستد). |

## API های بک‌اند که این پوشه صدا می‌زند (نمونه)

- `POST /api/v1/auth/refresh/`
- `/api/v1/jobs/{}/stream/`

> نکته: این فایل با توضیحِ هر فایل در `docs/FILES-fa.md` و معماریِ کلی در `docs/ARCHITECTURE-fa.md` هماهنگ است. همهٔ تغییرِ این دستهٔ مستندسازی «فقط کامنت» بوده و با `tools/check_comments_only.py` اثبات شده است.
