# پیکربندیِ پروژهٔ جنگو

> مسیر: `backend/config/` — این فایل را برای توسعه‌دهنده‌ای نوشته‌ایم که قرار است بدونِ Claude کد را بفهمد و عوض کند.

هستهٔ پروژهٔ جنگوی NMarketing: تنظیمات (`settings.py`)، نقشهٔ مسیرها (`urls.py`)، ورودی‌های اجرا (`wsgi.py` برای gunicorn، `asgi.py`)، برنامهٔ Celery (`celery.py`)، ادمینِ فارسی (`admin_site.py`، `admin_labels.py`)، لاگ (`logging_utils.py`)، روتِرِ دیتابیسِ استودیو (`studio_router.py`) و اجراکنندهٔ آزمون (`test_runner.py`).

## فایل‌ها

| فایل | کارش |
|---|---|
| `__init__.py` | بستهٔ پیکربندیِ پروژهٔ جنگو (NMarketing / UpMarket). |
| `admin_labels.py` | واژه‌نامه‌ی فارسیِ نام فیلدها. چرا یک فایل، و نه `verbose_name=` کنار تک‌تک فیلدها ==================================================== ۵۱۲ برچسب فیلدِ انگلیسی مانده بود. |
| `admin_site.py` | پنل ادمین NMarketing — نام‌ها، توضیح‌ها، و چیدمان فهرست اصلی. |
| `asgi.py` | ورودیِ ASGI (برای سرورهای ناهمگام مثل uvicorn/daphne). |
| `celery.py` | ساختِ برنامهٔ Celery (`app`) برای کارهای پس‌زمینه. |
| `logging_utils.py` | لاگِ NMarketing: قالبِ یکدست، زمانِ UTC، خطاها با نشانی و کاربر، و کم‌کردنِ نویزِ تسک‌های هر‌دقیقه. |
| `settings.py` | تنظیماتِ جنگوی NMarketing (UpMarket) — یک فایل، هر چیزِ قابل‌تنظیم. |
| `studio_router.py` | جدول‌های استودیو همیشه از دیتابیسِ خودِ استودیو خوانده/نوشته شوند. |
| `test_runner.py` | آزمون‌ها در /tmp هیچ ردپایی نگذارند. مشکل (۱۴۰۵/۰۸/۲۳): حدود ۶۰ ماژولِ آزمون در لحظهٔ import (بالای فایل) `tempfile.mkdtemp()` می‌زدند و هیچ‌کدام پاک‌اش نمی‌کردند؛ هر اجرا — حتی فقط «پیدا کردنِ آزمون‌ها» — پوشه‌ای به‌جا می‌گذاشت. |
| `urls.py` | نقشهٔ مسیرهای (URL) کلِ پروژه — هر اپ مسیرهای خودش را در `apps/<app>/urls.py` دارد و اینجا زیرِ `/api/v1/` سوار می‌شود. |
| `wsgi.py` | ورودیِ WSGI برای gunicorn/waitress (راهِ اصلیِ اجرای NM در تولید). |

## اگر خواستید X را عوض کنید ⇒ این فایل‌ها

- **یک اپِ تازه اضافه کنم** ⇒ `settings.py` (INSTALLED_APPS) و `urls.py` (مسیرش قبل از `api-not-found`)
- **یک تسکِ زمان‌بندی‌شده اضافه کنم** ⇒ `settings.py` ⇒ `CELERY_BEAT_SCHEDULE` (+ تسک در `apps/<app>/tasks.py`)
- **کنترل بازدید و بازخورد مارکتینگ (nm_insight) را تنظیم/خاموش کنم** ⇒ انتهای `settings.py` (بلوکِ `NM_INSIGHT_*`: کلیدها `NM_INSIGHT_ENABLED`، `NM_INSIGHT_SITES`، `NM_INSIGHT_REDIS_URL`) و `urls.py` (`include("nm_insight.urls")`)؛ راهنما: `docs/insight-fa.md`
- **یک متغیرِ محیطیِ تازه بخوانم** ⇒ `settings.py` (از `env_bool`/`env_list`/`os.getenv` استفاده کنید) و `backend/.env`
- **نامِ فارسیِ یک فیلد/جدول در ادمین** ⇒ `admin_labels.py` و `admin_site.py`
- **قالبِ لاگ یا نویزِ لاگ** ⇒ `logging_utils.py` + بخشِ LOGGING در `settings.py`

## ارتباط با بقیه

همهٔ اپ‌ها در `apps/` از اینجا بارگذاری می‌شوند؛ `services/` به تنظیماتِ `UPMARKET_AI` و … از `settings` وابسته است.

## قراردادِ کد

- بالای هر فایل یک docstringِ فارسی می‌گوید فایل چه می‌کند؛ هر تابع/کلاس هم docstring دارد (ورودی، خروجی، اثرِ جانبی).
- مهاجرت‌ها (`migrations/`) فقط یک سرفایلِ کوتاه دارند.
- برای اطمینان از اینکه فقط کامنت عوض شده: `python tools/check_comments_only.py` (از ریشهٔ مخزن).
