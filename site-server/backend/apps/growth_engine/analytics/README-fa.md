# داشبوردِ رشد (analytics)

> مسیر: `backend/apps/growth_engine/analytics/` — این فایل را کسی که بخواهد این بخش را **بدونِ کمکِ Claude** بفهمد و تغییر بدهد می‌خواند. فهرستِ کاملِ فایل‌ها: `docs/FILES-fa.md`.

## این بخش چه می‌کند

اعدادِ داشبورد از شمارشِ دیتابیس (`services.py`)؛ هر اپِ دیگر بلوکِ خودش را در `registry.py` ثبت می‌کند.

## ساختارِ فایل‌ها

| فایل | کار |
|---|---|
| `registry.py` | نقطهٔ توسعهٔ داشبورد: هر بخش بلوکِ خودش را ثبت می‌کند. |
| `services.py` | اعدادِ داشبوردِ موتورِ رشد؛ هر عدد شمارشی از دیتابیس است و چیزی تخمینی نیست. |
| `urls.py` | مسیرهای URLِ این اپ (به urls اصلی include می‌شود) (اپ «growth_engine/analytics»). استفاده‌کننده‌ها: growth_engine/urls.py. |
| `views.py` | APIِ داشبوردِ موتورِ رشد (DashboardView) که از analytics/services.py تغذیه می‌شود. |

## مسیرهای API/صفحه (از urlهای واقعیِ Django)

- `GET /api/v1/growth/dashboard/` ⇐ DashboardView

## وابستگی به اپ‌های دیگر

از این اپ‌ها import می‌کند (تعدادِ importها): `growth_engine` (4).

## آزمون‌ها

1 فایلِ آزمون: `tests/test_dashboard.py`.

## اگر خواستید X را عوض کنید ⇐ این فایل‌ها

- **بلوکِ تازه** ⇐ registry.py + services/dashboard.py در اپ مربوطه

## قراردادِ مستندسازی

هر فایل یک docstring ماژول (کارِ فایل، اجزای اصلی، چه کسی آن را صدا می‌زند) و هر کلاس/تابع یک docstring (کار، ورودی/خروجی، اثرِ جانبی) دارد. اگر کدی را عوض کردید، docstringِ همان تابع را هم به‌روز کنید. بررسیِ اینکه یک تغییرِ مستندسازی «فقط کامنت» بوده: `python tools/check_comments_only.py`.
