# بخشِ مدیریت (فقط مدیر) — `frontend/src/features/admin`

صفحه‌های مدیر: CRM ِ سایت، گزارشِ بازاریابی، سرویس‌دهنده‌های هوش مصنوعی و پاداش‌ها.

## فایل‌ها

| فایل | کار |
|---|---|
| `AdminLayout.tsx` | قابِ بخشِ مدیریت (فقط مدیر): زبانه‌ها و کارتِ «دسترسی ندارید». |
| `CrmPage.tsx` | صفحهٔ CRM ِ مدیر: مشتریانِ سایت و وضعیتِ قیف (`/marketing/crm/`). |
| `MarketingReportPage.tsx` | گزارشِ بازاریابیِ مدیر (بازدید، ثبت‌نام، منبع‌ها) برای n روز (`/marketing/report/`). |
| `ProvidersPage.tsx` | صفحهٔ سرویس‌دهنده‌های هوش مصنوعی: سلامتِ هر کدام و آزمونِ اتصال (`/ai/providers/health/`). |
| `RewardsPage.tsx` | صفحهٔ پاداش‌ها و معرفی‌ها (`/marketing/rewards/`). |

## API های بک‌اند که این پوشه صدا می‌زند (نمونه)

- `GET /marketing/crm/`
- `GET /marketing/report/?days={}`
- `GET /ai/status/`
- `POST /ai/providers/health/`
- `GET /marketing/rewards/?state={}`
- `POST /marketing/rewards/`

> نکته: این فایل با توضیحِ هر فایل در `docs/FILES-fa.md` و معماریِ کلی در `docs/ARCHITECTURE-fa.md` هماهنگ است. همهٔ تغییرِ این دستهٔ مستندسازی «فقط کامنت» بوده و با `tools/check_comments_only.py` اثبات شده است.
