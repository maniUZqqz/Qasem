# کمپین‌ها — `frontend/src/features/campaigns`

فهرست، تابلو، تقویم، صفِ انتشار و عملکردِ کمپین‌ها.

## فایل‌ها

| فایل | کار |
|---|---|
| `CalendarPage.tsx` | تقویمِ محتوا/انتشارِ کمپین‌ها (جلالی). |
| `CampaignBoard.tsx` | تابلوی کانبانِ یک کمپین (قطعه‌ها در ستون‌های وضعیت). |
| `CampaignListPage.tsx` | فهرستِ کمپین‌ها: ساخت، انتشار، لغو و عملیاتِ هر کمپین. |
| `CampaignsLayout.tsx` | قابِ بخشِ کمپین‌ها با زبانه‌ها و هوکِ `useCampaigns` (برنامه‌ریزی‌شده‌ها و زمان‌بندی‌شده‌ها). |
| `PerformancePage.tsx` | عملکردِ کمپین‌ها/پست‌ها (`/stores/{id}/performance/`) و ثبتِ اعدادِ دستی. |
| `PublishQueuePage.tsx` | صفِ انتشار: پست‌های آمادهٔ انتشار/در انتظار. |

## API های بک‌اند که این پوشه صدا می‌زند (نمونه)

- `GET /campaigns/{}/board/`
- `POST /campaigns/{}/board/`
- `PATCH /campaigns/{}/board/{}/`
- `DELETE /campaigns/{}/board/{}/`
- `POST /campaigns/{}/{}/`
- `POST /campaigns/{}/publish/`
- `POST /campaigns/{}/schedule/`
- `GET /products/{}/image-studio/`
- `GET /products/{}/captions/`
- `GET /products/{}/video-script/`

> نکته: این فایل با توضیحِ هر فایل در `docs/FILES-fa.md` و معماریِ کلی در `docs/ARCHITECTURE-fa.md` هماهنگ است. همهٔ تغییرِ این دستهٔ مستندسازی «فقط کامنت» بوده و با `tools/check_comments_only.py` اثبات شده است.
