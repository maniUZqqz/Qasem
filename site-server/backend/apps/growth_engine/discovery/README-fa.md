# کشفِ سرنخ (discovery)

> مسیر: `backend/apps/growth_engine/discovery/` — این فایل را کسی که بخواهد این بخش را **بدونِ کمکِ Claude** بفهمد و تغییر بدهد می‌خواند. فهرستِ کاملِ فایل‌ها: `docs/FILES-fa.md`.

## این بخش چه می‌کند

وارد کردنِ CSV (آپلودِ امن ⇒ بررسی ⇒ نگاشتِ ستون ⇒ وارد کردن) و کشفِ خودکار با ارائه‌دهنده‌ها (`providers/`: OpenStreetMap، Brave، Google CSE، Nominatim برای تبدیلِ شهر به ناحیه) و ورودِ دستی.

## ساختارِ فایل‌ها

| فایل | کار |
|---|---|
| `admin.py` | ادمینِ کارهای کشف (DiscoveryJob) با ردیف‌های درون‌خطی. |
| `apps.py` | پیکربندیِ AppConfig این اپ در Django (اپ «growth_engine/discovery»). |
| `models.py` | مدل‌های کشف: کارِ کشف (وارد کردنِ CSV و جست‌وجوی ارائه‌دهنده)، تنظیماتِ ذخیره‌شدهٔ ارائه‌دهنده‌ها و کشِ جغرافیایی. |
| `serializers.py` | سریالایزرهای کشف: کارها و ردیف‌هایشان، بررسی/وارد کردنِ CSV، ثبتِ دستی و تعیینِ تکراری‌ها. |
| `signals.py` | signalهایی که ماژول‌های دیگر می‌توانند بشنوند، بی‌آنکه کشف از آن‌ها خبر داشته باشد. |
| `tasks.py` | تسک‌های Celeryِ ماژولِ کشف. |
| `urls.py` | مسیرهای URLِ این اپ (به urls اصلی include می‌شود) (اپ «growth_engine/discovery»). استفاده‌کننده‌ها: growth_engine/urls.py. |
| `views.py` | APIهای کشف: ورودِ دستی و وارد کردنِ CSV (آپلود ⇐ بررسی ⇐ وارد کردن ⇐ کار). |

زیرپوشه‌ها:

- `providers/` — 5 فایلِ پایتون
- `services/` — 8 فایلِ پایتون

## مدل‌های دیتابیس

- `DiscoveryJob` — یک کارِ کشفِ سرنخ (نوع، فایلِ ورودی، رمزگذاری، شمارندهٔ ساخته/ادغام‌شده) که از BackgroundJob ارث
- `DiscoveryJobRow` — A row of an import that did not simply become a lead: it has errors, or it is a duplicate
- `ProviderConfig` — The operator's settings of one discovery provider (one row per provider key).
- `GeoCache` — Answers of the city lookup (Nominatim), kept so the same city is never asked twice within ``max_age``.

> تغییرِ مدل یعنی مهاجرت: `cd backend && ../venv/bin/python manage.py makemigrations <app>` سپس `migrate`؛ پیش از مهاجرتِ دیتابیسِ زنده نسخهٔ پشتیبان بگیرید.

## مسیرهای API/صفحه (از urlهای واقعیِ Django)

- `POST /api/v1/growth/discovery/manual/check/` ⇐ ManualCheckView
- `POST /api/v1/growth/discovery/manual/` ⇐ ManualSubmitView
- `POST /api/v1/growth/discovery/csv/upload/` ⇐ CsvUploadView
- `POST /api/v1/growth/discovery/csv/check/` ⇐ CsvCheckView
- `POST /api/v1/growth/discovery/csv/import/` ⇐ CsvImportView
- `GET /api/v1/growth/discovery/providers/` ⇐ ProviderListView
- `GET / PATCH /api/v1/growth/discovery/providers/<str:key>/` ⇐ ProviderDetailView
- `POST /api/v1/growth/discovery/search/check/` ⇐ SearchCheckView
- `POST /api/v1/growth/discovery/search/` ⇐ SearchStartView
- `GET /api/v1/growth/discovery/jobs/` ⇐ JobListView
- `GET /api/v1/growth/discovery/jobs/<int:pk>/` ⇐ JobDetailView
- `GET /api/v1/growth/discovery/jobs/<int:pk>/rows/` ⇐ JobRowsView
- `GET /api/v1/growth/discovery/jobs/<int:pk>/errors.csv` ⇐ JobErrorsCsvView
- `POST /api/v1/growth/discovery/jobs/<int:pk>/cancel/` ⇐ JobCancelView
- `POST /api/v1/growth/discovery/jobs/<int:pk>/resume/` ⇐ JobResumeView
- `POST /api/v1/growth/discovery/jobs/<int:pk>/resolve/` ⇐ JobResolveView

## کارهای پس‌زمینه (Celery)

- تسک `run_csv_import` در `tasks.py`
- تسک `run_search_job` در `tasks.py`

## وابستگی به اپ‌های دیگر

از این اپ‌ها import می‌کند (تعدادِ importها): `growth_engine` (48)، `common` (1).

## آزمون‌ها

5 فایلِ آزمون: `tests/helpers.py`، `tests/test_csv.py`، `tests/test_manual.py`، `tests/test_providers.py`، `tests/test_search.py`.

## اگر خواستید X را عوض کنید ⇐ این فایل‌ها

- **ارائه‌دهندهٔ تازه** ⇐ providers/<نام>.py بر پایهٔ providers/base.py
- **ستونِ تازهٔ CSV** ⇐ services/csv_mapping.py

## قراردادِ مستندسازی

هر فایل یک docstring ماژول (کارِ فایل، اجزای اصلی، چه کسی آن را صدا می‌زند) و هر کلاس/تابع یک docstring (کار، ورودی/خروجی، اثرِ جانبی) دارد. اگر کدی را عوض کردید، docstringِ همان تابع را هم به‌روز کنید. بررسیِ اینکه یک تغییرِ مستندسازی «فقط کامنت» بوده: `python tools/check_comments_only.py`.
