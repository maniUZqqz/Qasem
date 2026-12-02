# خودآزمونِ نود — `frontend/src/features/tools/compute/selftest`

اجرای آزمون‌های خودکارِ سرورِ پردازش و چک‌لیستِ مالک.

## فایل‌ها

| فایل | کار |
|---|---|
| `OwnerSteps.tsx` | «کارهایی که فقط خودِ شما می‌توانید بکنید»: چک‌لیستِ مالک برای سرورِ پردازش (`/compute/owner-steps/`). |
| `index.tsx` | صفحهٔ «آزمونِ خودکارِ سرورِ پردازش» (فقط کارکنان): اجرا و نتیجهٔ آزمون‌ها (`/compute/selftests/`). |
| `model.ts` | نوع‌ها و واژه‌های فارسیِ صفحهٔ آزمونِ خودکار. |
| `selftest.css` | سبکِ صفحهٔ آزمونِ خودکار. |

## API های بک‌اند که این پوشه صدا می‌زند (نمونه)

- `GET /compute/owner-steps/`
- `POST /compute/owner-steps/`
- `GET /compute/selftests/`
- `POST /compute/selftests/run/`
- `POST /compute/selftests/{}/rerun/`
- `POST /compute/nodes/{}/bootstrap/`
- `POST /compute/nodes/{}/autostart/`
- `POST /compute/settings/`

> نکته: این فایل با توضیحِ هر فایل در `docs/FILES-fa.md` و معماریِ کلی در `docs/ARCHITECTURE-fa.md` هماهنگ است. همهٔ تغییرِ این دستهٔ مستندسازی «فقط کامنت» بوده و با `tools/check_comments_only.py` اثبات شده است.
