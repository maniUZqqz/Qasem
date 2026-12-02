# سرنخ‌ها (leads)

> مسیر: `backend/apps/growth_engine/leads/` — این فایل را کسی که بخواهد این بخش را **بدونِ کمکِ Claude** بفهمد و تغییر بدهد می‌خواند. فهرستِ کاملِ فایل‌ها: `docs/FILES-fa.md`.

## این بخش چه می‌کند

مدل‌های Lead، ContactPoint (ثبتِ شناسه‌ها با قیدِ یکتایی)، BusinessProfile، برچسب، یادداشت و فعالیت؛ سرویس‌ها: ورودِ سرنخ (`intake.py`)، تشخیصِ تکراری (`dedupe.py`)، ویرایش (`editing.py`)، تاریخچه (`history.py`)، جست‌وجو/فیلتر (`queries.py`)، دسته‌ای (`bulk.py`) و خروجیِ CSV (`export.py`).

## ساختارِ فایل‌ها

| فایل | کار |
|---|---|
| `admin.py` | ادمینِ سرنخ‌ها با راه‌های تماس و پروفایل درون‌خطی، برچسب‌ها، یادداشت‌ها و فعالیت‌ها. |
| `api_utils.py` | کمک‌های پاسخ که بینِ viewهای سرنخ و کشف مشترک است. |
| `apps.py` | پیکربندیِ AppConfig این اپ در Django (اپ «growth_engine/leads»). |
| `choices.py` | واژگانِ ماژولِ سرنخ (مقدارها ذخیره و برچسب‌ها به تیم نشان داده می‌شوند). |
| `models.py` | مدل‌های سرنخ: Lead، ContactPoint، BusinessProfile، LeadTag، LeadNote و LeadActivity. |
| `serializers.py` | سریالایزرهای ماژولِ سرنخ. |
| `urls.py` | مسیرهای URLِ این اپ (به urls اصلی include می‌شود) (اپ «growth_engine/leads»). استفاده‌کننده‌ها: growth_engine/urls.py. |
| `views.py` | APIهای سرنخ: فهرست، جزئیات، ویرایش، راه‌های تماس، یادداشت، تاریخچه، عملیاتِ دسته‌ای، خروجی و برچسب. |

زیرپوشه‌ها:

- `services/` — 10 فایلِ پایتون

## مدل‌های دیتابیس

- `LeadTag` — برچسبِ سرنخ (نام، کلیدِ یکتا و رنگ).
- `Lead` — سرنخِ فروش (کسب‌وکار): نام، وب‌سایت، اینستاگرام، دسته، توضیح، مرحله و …؛ save کلیدِ یکتای نام را
- `ContactPoint` — یک راهِ تماسِ سرنخ (تلفن/ایمیل/…)؛ مقدارِ نرمال‌شده و برچسب و اولیه‌بودن.
- `BusinessProfile` — Structured facts about the business, filled by hand now and by extraction later.
- `LeadNote` — یادداشتِ یک کاربر روی سرنخ.
- `LeadActivity` — One thing that happened to a lead. Append-only: it is the lead's history.

> تغییرِ مدل یعنی مهاجرت: `cd backend && ../venv/bin/python manage.py makemigrations <app>` سپس `migrate`؛ پیش از مهاجرتِ دیتابیسِ زنده نسخهٔ پشتیبان بگیرید.

## مسیرهای API/صفحه (از urlهای واقعیِ Django)

- `GET /api/v1/growth/leads/` ⇐ LeadListView
- `POST /api/v1/growth/leads/bulk/` ⇐ LeadBulkView
- `GET /api/v1/growth/leads/export/` ⇐ LeadExportView
- `DELETE / GET / PATCH /api/v1/growth/leads/<int:pk>/` ⇐ LeadDetailView
- `GET /api/v1/growth/leads/<int:pk>/activity/` ⇐ LeadActivityView
- `GET / POST /api/v1/growth/leads/<int:pk>/notes/` ⇐ LeadNotesView
- `DELETE / PATCH /api/v1/growth/leads/<int:pk>/notes/<int:note_id>/` ⇐ LeadNoteDetailView
- `POST /api/v1/growth/leads/<int:pk>/contacts/` ⇐ LeadContactsView
- `DELETE / PATCH /api/v1/growth/leads/<int:pk>/contacts/<int:contact_id>/` ⇐ LeadContactDetailView
- `GET /api/v1/growth/tags/` ⇐ TagListView

## وابستگی به اپ‌های دیگر

از این اپ‌ها import می‌کند (تعدادِ importها): `growth_engine` (22)، `common` (1).

## آزمون‌ها

4 فایلِ آزمون: `tests/test_api.py`، `tests/test_editing.py`، `tests/test_intake.py`، `tests/test_scoring.py`.

## اگر خواستید X را عوض کنید ⇐ این فایل‌ها

- **فیلدِ تازهٔ سرنخ** ⇐ models.py + serializers.py + services/editing.py
- **فیلترِ تازه در فهرست** ⇐ services/queries.py

## قراردادِ مستندسازی

هر فایل یک docstring ماژول (کارِ فایل، اجزای اصلی، چه کسی آن را صدا می‌زند) و هر کلاس/تابع یک docstring (کار، ورودی/خروجی، اثرِ جانبی) دارد. اگر کدی را عوض کردید، docstringِ همان تابع را هم به‌روز کنید. بررسیِ اینکه یک تغییرِ مستندسازی «فقط کامنت» بوده: `python tools/check_comments_only.py`.
