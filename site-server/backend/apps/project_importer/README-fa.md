# واردکنندهٔ پروژهٔ Django (project_importer)

> مسیر: `backend/apps/project_importer/` — این فایل را کسی که بخواهد این بخش را **بدونِ کمکِ Claude** بفهمد و تغییر بدهد می‌خواند. فهرستِ کاملِ فایل‌ها: `docs/FILES-fa.md`.

## این بخش چه می‌کند

ZIP یک پروژهٔ Django موجود ⇒ Workspace ⇒ تحلیلِ ایستا با `ast` بدونِ اجرای کد (`analyzer.py`) ⇒ متادیتای استودیو + گزارشِ سازگاری (`ImportReport`). `api.py` فرم/اجرا، گزارش و نصبِ وابستگی‌ها در محیطِ جدا را می‌دهد.

## ساختارِ فایل‌ها

| فایل | کار |
|---|---|
| `admin.py` | تنظیمِ پنلِ ادمینِ Django برای مدل‌های این اپ (اپ «project_importer»). |
| `analyzer.py` | تحلیلِ ایستای یک پروژهٔ جنگوی موجود (idea.md §۸) — فقط با `ast`، بدونِ اجرای کد. |
| `api.py` | APIِ واردکردنِ پروژهٔ جنگوی موجود: فرم/اجرای واردکردن، گزارشِ سازگاری، نصبِ وابستگی‌ها در محیطِ جدا، بازخوانیِ قالب از دیسک. |
| `apps.py` | پیکربندیِ AppConfig این اپ در Django (اپ «project_importer»). |
| `importer.py` | واردکردنِ پروژهٔ جنگوی موجود: ZIP ⇒ Workspace ⇒ تحلیل ⇒ متادیتای استودیو + گزارشِ سازگاری. |
| `models.py` | مدلِ ImportReport: گزارشِ تحلیل/وارد کردنِ یک پروژهٔ Django (سطح و پیام‌ها). |

## مدل‌های دیتابیس

- `ImportReport` — گزارشِ سازگاریِ یک پروژهٔ واردشده (idea.md §۸ گامِ ۳).

> تغییرِ مدل یعنی مهاجرت: `cd backend && ../venv/bin/python manage.py makemigrations <app>` سپس `migrate`؛ پیش از مهاجرتِ دیتابیسِ زنده نسخهٔ پشتیبان بگیرید.

## مسیرهای API/صفحه (از urlهای واقعیِ Django)

- `POST /api/v1/studio/projects/<slug:slug>/pages/<int:pk>/reload/` ⇐ page_reload
- `GET / POST /api/v1/studio/import/` ⇐ import_form
- `GET /api/v1/studio/projects/<slug:slug>/import-report/` ⇐ import_report
- `POST /api/v1/studio/projects/<slug:slug>/deps/` ⇐ deps_install

## وابستگی به اپ‌های دیگر

از این اپ‌ها import می‌کند (تعدادِ importها): `code_generation` (6)، `projects` (3).

## آزمون‌ها

## اگر خواستید X را عوض کنید ⇐ این فایل‌ها

- **تحلیلِ چیزی تازه (مثلاً signalها)** ⇐ analyzer.py
- **جریانِ واردکردن** ⇐ importer.py

## قراردادِ مستندسازی

هر فایل یک docstring ماژول (کارِ فایل، اجزای اصلی، چه کسی آن را صدا می‌زند) و هر کلاس/تابع یک docstring (کار، ورودی/خروجی، اثرِ جانبی) دارد. اگر کدی را عوض کردید، docstringِ همان تابع را هم به‌روز کنید. بررسیِ اینکه یک تغییرِ مستندسازی «فقط کامنت» بوده: `python tools/check_comments_only.py`.
