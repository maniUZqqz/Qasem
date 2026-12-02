# انطباق (compliance)

> مسیر: `backend/apps/growth_engine/compliance/` — این فایل را کسی که بخواهد این بخش را **بدونِ کمکِ Claude** بفهمد و تغییر بدهد می‌خواند. فهرستِ کاملِ فایل‌ها: `docs/FILES-fa.md`.

## این بخش چه می‌کند

تنظیماتِ رشد (هویتِ فرستنده، سقف‌ها، توقفِ اضطراری)، فهرستِ «تماس نگیر» و سابقهٔ حسابرسیِ فقط‌افزودنی.

## ساختارِ فایل‌ها

| فایل | کار |
|---|---|
| `admin.py` | ادمینِ بخشِ انطباق (compliance): تنظیماتِ رشد، فهرستِ مسدودها (suppression) و سابقهٔ حسابرسی. |
| `apps.py` | پیکربندیِ AppConfig این اپ در Django (اپ «growth_engine/compliance»). |
| `models.py` | مدل‌های انطباق: تنظیماتِ رشد (هویتِ فرستنده، سقف‌ها، توقفِ اضطراری)، فهرستِ «تماس نگیر» و سابقهٔ حسابرسی. |
| `urls.py` | مسیرهای URLِ این اپ (به urls اصلی include می‌شود) (اپ «growth_engine/compliance»). استفاده‌کننده: از طریقِ include در urlهای بالادستی به مسیرها وصل می‌شود. |
| `views.py` | APIهای انطباق: تنظیماتِ رشد، توقفِ اضطراری، حسابرسی و فهرستِ مسدود. |

زیرپوشه‌ها:

- `services/` — 5 فایلِ پایتون

## مدل‌های دیتابیس

- `GrowthSettings` — One row (pk=1) with everything an operator may change about outreach. Safe defaults: sending is OFF.
- `SuppressionEntry` — An identifier that must never be contacted. No link to a lead: the identifier itself is what is blocked.
- `AuditEntry` — Append-only trail of the actions that matter for outreach compliance.

> تغییرِ مدل یعنی مهاجرت: `cd backend && ../venv/bin/python manage.py makemigrations <app>` سپس `migrate`؛ پیش از مهاجرتِ دیتابیسِ زنده نسخهٔ پشتیبان بگیرید.

## مسیرهای API/صفحه (از urlهای واقعیِ Django)

- `GET / PATCH /api/v1/growth/settings/` ⇐ SettingsView
- `POST /api/v1/growth/settings/emergency-stop/` ⇐ EmergencyStopView
- `GET /api/v1/growth/settings/audit/` ⇐ AuditView
- `GET / POST /api/v1/growth/compliance/suppression/` ⇐ SuppressionListView
- `DELETE /api/v1/growth/compliance/suppression/<int:pk>/` ⇐ SuppressionDetailView
- `DELETE / POST /api/v1/growth/leads/<int:pk>/do-not-contact/` ⇐ LeadDoNotContactView

## وابستگی به اپ‌های دیگر

از این اپ‌ها import می‌کند (تعدادِ importها): `growth_engine` (13).

## آزمون‌ها

1 فایلِ آزمون: `tests/test_compliance.py`.

## اگر خواستید X را عوض کنید ⇐ این فایل‌ها

- **سقفِ روزانه** ⇐ services/limits.py
- **فهرستِ مسدود** ⇐ services/suppression.py

## قراردادِ مستندسازی

هر فایل یک docstring ماژول (کارِ فایل، اجزای اصلی، چه کسی آن را صدا می‌زند) و هر کلاس/تابع یک docstring (کار، ورودی/خروجی، اثرِ جانبی) دارد. اگر کدی را عوض کردید، docstringِ همان تابع را هم به‌روز کنید. بررسیِ اینکه یک تغییرِ مستندسازی «فقط کامنت» بوده: `python tools/check_comments_only.py`.
