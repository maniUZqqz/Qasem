# پلن و پرداخت — `frontend/src/features/billing`

صفحهٔ پلن/مصرف و نگهداریِ موقتِ پلن/کدِ آمده از سایتِ عمومی.

## فایل‌ها

| فایل | کار |
|---|---|
| `PlanPage.tsx` | صفحهٔ پلن و مصرف: پلن‌های موجود، سهمیه، ارتقا (`/plans/`, `/stores/{id}/usage/`). |
| `pendingCode.ts` | نگهداریِ موقتِ کدِ معرفی/تخفیفِ آمده از پیوند تا هنگامِ ساختنِ فروشگاه. |
| `pendingPlan.ts` | نگهداریِ موقتِ پلنی که بازدیدکننده در سایتِ عمومی برگزیده تا پایانِ ثبت‌نام. |

## API های بک‌اند که این پوشه صدا می‌زند (نمونه)

- `GET /stores/{}/usage/`
- `GET /plans/`
- `GET /stores/{}/usage/history/`
- `POST /stores/{}/usage/{}/reject/`
- `GET /payment-providers/`
- `POST /stores/{}/subscription/`
- `POST /stores/{}/payments/`

> نکته: این فایل با توضیحِ هر فایل در `docs/FILES-fa.md` و معماریِ کلی در `docs/ARCHITECTURE-fa.md` هماهنگ است. همهٔ تغییرِ این دستهٔ مستندسازی «فقط کامنت» بوده و با `tools/check_comments_only.py` اثبات شده است.
