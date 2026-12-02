# آمار — `frontend/src/features/analytics`

صفحهٔ آمارِ فروشگاه (خلاصه و سری زمانی).

## فایل‌ها

| فایل | کار |
|---|---|
| `AnalyticsPage.tsx` | صفحهٔ آمارِ فروشگاه: خلاصه و سری زمانیِ ۱۴ روزه (`/stores/{id}/analytics/`). |

## API های بک‌اند که این پوشه صدا می‌زند (نمونه)

- `GET /stores/{}/analytics/`
- `GET /stores/{}/analytics/timeseries/?days=14`

> نکته: این فایل با توضیحِ هر فایل در `docs/FILES-fa.md` و معماریِ کلی در `docs/ARCHITECTURE-fa.md` هماهنگ است. همهٔ تغییرِ این دستهٔ مستندسازی «فقط کامنت» بوده و با `tools/check_comments_only.py` اثبات شده است.
