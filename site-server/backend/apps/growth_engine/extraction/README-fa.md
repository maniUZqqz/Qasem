# استخراجِ اطلاعات (extraction)

> مسیر: `backend/apps/growth_engine/extraction/` — این فایل را کسی که بخواهد این بخش را **بدونِ کمکِ Claude** بفهمد و تغییر بدهد می‌خواند. فهرستِ کاملِ فایل‌ها: `docs/FILES-fa.md`.

## این بخش چه می‌کند

وب‌سایتِ هر سرنخ را می‌خواند (صفحهٔ اصلی و تماس/درباره/پشتیبانی) و راه‌های تماس را بدونِ بازنویسیِ دادهٔ موجود ذخیره می‌کند: `services/crawler.py` (خواندن)، `parser.py` (HTML ⇒ یافته)، `apply.py` (ذخیره)، `runner.py` (کار و اجرا).

## ساختارِ فایل‌ها

| فایل | کار |
|---|---|
| `admin.py` | ادمینِ کارها و اجراهای استخراجِ اطلاعاتِ تماس از وب‌سایتِ سرنخ‌ها. |
| `apps.py` | پیکربندیِ AppConfig این اپ در Django (اپ «growth_engine/extraction»). |
| `models.py` | مدل‌های استخراج: ExtractionJob، ExtractionRun و ExtractionPageLog. |
| `receivers.py` | گیرنده‌های signal که در AppConfig.ready وصل می‌شوند. |
| `serializers.py` | سریالایزرهای استخراج: کار، جزئیاتِ کار، ساختِ کار، اجرا و لاگِ صفحه‌ها. |
| `tasks.py` | تسک‌های Celeryِ ماژولِ استخراج. |
| `urls.py` | مسیرهای URLِ این اپ (به urls اصلی include می‌شود) (اپ «growth_engine/extraction»). استفاده‌کننده: از طریقِ include در urlهای بالادستی به مسیرها وصل می‌شود. |
| `views.py` | APIهای استخراج (/api/v1/growth/extraction/… و استخراجِ یک سرنخ). |

زیرپوشه‌ها:

- `services/` — 5 فایلِ پایتون

## مدل‌های دیتابیس

- `ExtractionJob` — کارِ استخراجِ اطلاعات (دامنه: همهٔ سرنخ‌ها/یک کارِ کشف) با شمارنده‌های انجام/ناموفق/ردشده و
- `ExtractionRun` — نتیجهٔ استخراج برای یک سرنخ (وضعیت، دلیل، زمان شروع/پایان).
- `ExtractionPageLog` — لاگِ هر صفحه‌ای که هنگامِ استخراجِ یک سرنخ خوانده شد (نشانی، نوع، نتیجه، زمان).

> تغییرِ مدل یعنی مهاجرت: `cd backend && ../venv/bin/python manage.py makemigrations <app>` سپس `migrate`؛ پیش از مهاجرتِ دیتابیسِ زنده نسخهٔ پشتیبان بگیرید.

## مسیرهای API/صفحه (از urlهای واقعیِ Django)

- `GET / POST /api/v1/growth/extraction/jobs/` ⇐ JobListCreateView
- `GET /api/v1/growth/extraction/jobs/<int:pk>/` ⇐ JobDetailView
- `POST /api/v1/growth/extraction/jobs/<int:pk>/cancel/` ⇐ JobCancelView
- `POST /api/v1/growth/extraction/jobs/<int:pk>/resume/` ⇐ JobResumeView
- `GET /api/v1/growth/leads/<int:lead_id>/extraction/` ⇐ LeadExtractionView

## کارهای پس‌زمینه (Celery)

- تسک `run_extraction_job` در `tasks.py`

## وابستگی به اپ‌های دیگر

از این اپ‌ها import می‌کند (تعدادِ importها): `growth_engine` (29).

## آزمون‌ها

6 فایلِ آزمون: `tests/helpers.py`، `tests/test_api.py`، `tests/test_apply.py`، `tests/test_crawler.py`، `tests/test_parser.py`، `tests/test_runner.py`.

## اگر خواستید X را عوض کنید ⇐ این فایل‌ها

- **یافتهٔ تازه از HTML** ⇐ services/parser.py
- **قاعدهٔ ذخیره** ⇐ services/apply.py

## قراردادِ مستندسازی

هر فایل یک docstring ماژول (کارِ فایل، اجزای اصلی، چه کسی آن را صدا می‌زند) و هر کلاس/تابع یک docstring (کار، ورودی/خروجی، اثرِ جانبی) دارد. اگر کدی را عوض کردید، docstringِ همان تابع را هم به‌روز کنید. بررسیِ اینکه یک تغییرِ مستندسازی «فقط کامنت» بوده: `python tools/check_comments_only.py`.
