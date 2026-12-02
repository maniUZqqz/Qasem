# پراکسی و VPN — `frontend/src/features/tools/egress`

پراکسیِ خروجیِ هر سرویس (backend/services/egress) با آزمون و سلامت.

## فایل‌ها

| فایل | کار |
|---|---|
| `egress.css` | سبکِ صفحهٔ پراکسی. |
| `index.tsx` | صفحهٔ «پراکسی و VPN» (فقط کارکنان): پراکسیِ خروجیِ هر سرویس، آزمون و وضعیتِ سلامت (`/egress/…`). |
| `model.ts` | شکلِ پاسخ‌های `/api/v1/egress/` و چند تابعِ کوچکِ نمایش. |

## API های بک‌اند که این پوشه صدا می‌زند (نمونه)

- `GET /egress/overview/`
- `PATCH /egress/proxies/{}/`
- `POST /egress/proxies/`
- `POST /egress/proxies/test/`
- `POST /egress/proxies/{}/test/`
- `DELETE /egress/proxies/{}/`
- `PUT /egress/routes/`
- `PUT /egress/switch/`

> نکته: این فایل با توضیحِ هر فایل در `docs/FILES-fa.md` و معماریِ کلی در `docs/ARCHITECTURE-fa.md` هماهنگ است. همهٔ تغییرِ این دستهٔ مستندسازی «فقط کامنت» بوده و با `tools/check_comments_only.py` اثبات شده است.
