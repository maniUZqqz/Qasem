# دانشِ محصول و نویسندهٔ هوش مصنوعی (knowledge)

> مسیر: `backend/apps/growth_engine/knowledge/` — این فایل را کسی که بخواهد این بخش را **بدونِ کمکِ Claude** بفهمد و تغییر بدهد می‌خواند. فهرستِ کاملِ فایل‌ها: `docs/FILES-fa.md`.

## این بخش چه می‌کند

بندهای دانشِ محصول (به زبانِ تیم) و قالب‌های پیش‌فرض، و «نویسنده»ای که یک نسخهٔ پیام می‌نویسد فقط بر پایهٔ دانشِ محصول و واقعیت‌های سرنخ (`services/writer.py`، `context.py`، `versions.py`). تسکِ آن روی صفِ `ai` اجرا می‌شود.

## ساختارِ فایل‌ها

| فایل | کار |
|---|---|
| `admin.py` | ادمینِ پایگاهِ دانش و پیام‌های تولیدشده. |
| `apps.py` | پیکربندیِ AppConfig این اپ در Django (اپ «growth_engine/knowledge»). |
| `models.py` | دانشِ محصول (آنچه NM واقعاً ارائه می‌دهد، به زبانِ تیم) و نسخه‌های پیامِ نوشته‌شده با هوش مصنوعی. |
| `products.py` | اینکه هر بندِ دانش (و هر کمپین) دربارهٔ کدام محصول است؛ متن‌های رابطِ هر محصول (نکتهٔ نویسنده، زیرعنوان و هشدارِ صفحهٔ دانش) هم همین‌جا «داده» است و با `GET /growth/knowledge/products/` به پنل می‌رسد (۱۴۰۵/۰۹/۱۶؛ رابط هیچ محصولی را ثابت نمی‌داند). |
| `tasks.py` | تسکِ Celeryِ نویسندهٔ هوش مصنوعی؛ روی صفِ ai اجرا می‌شود (تا کارِ ارسال معطل نماند). |
| `urls.py` | مسیرهای URLِ این اپ (به urls اصلی include می‌شود) (اپ «growth_engine/knowledge»). استفاده‌کننده: از طریقِ include در urlهای بالادستی به مسیرها وصل می‌شود. |
| `views.py` | APIهای دانش (/api/v1/growth/knowledge/…) و APIهای نویسندهٔ هوش مصنوعی روی یک مورد. |

زیرپوشه‌ها:

- `services/` — 7 فایلِ پایتون

## مدل‌های دیتابیس

- `KnowledgeItem` — یک بندِ پایگاهِ دانشِ کسب‌وکار (بخش، عنوان، متن، نشانی، ترتیب) که در تولیدِ پیام به‌کار می‌رود.
- `GeneratedMessage` — یک پیامِ تولیدشده برای یک مورد (نسخه، وضعیت، موضوع، متن) و هشدارهای مانع‌شونده.

> تغییرِ مدل یعنی مهاجرت: `cd backend && ../venv/bin/python manage.py makemigrations <app>` سپس `migrate`؛ پیش از مهاجرتِ دیتابیسِ زنده نسخهٔ پشتیبان بگیرید.

## مسیرهای API/صفحه (از urlهای واقعیِ Django)

- `GET / POST /api/v1/growth/knowledge/` ⇐ KnowledgeListView
- `POST /api/v1/growth/knowledge/restore-defaults/` ⇐ RestoreDefaultsView
- `GET /api/v1/growth/knowledge/writer-status/` ⇐ WriterStatusView
- `DELETE / PATCH /api/v1/growth/knowledge/<int:pk>/` ⇐ KnowledgeDetailView
- `POST /api/v1/growth/knowledge/<int:pk>/reset/` ⇐ KnowledgeResetView
- `POST /api/v1/growth/outreach/campaigns/<int:pk>/ai-write/` ⇐ BulkWriteView
- `POST /api/v1/growth/outreach/campaigns/<int:pk>/items/<int:item_id>/ai/` ⇐ WriteView
- `GET /api/v1/growth/outreach/campaigns/<int:pk>/items/<int:item_id>/versions/` ⇐ VersionListView
- `GET /api/v1/growth/outreach/campaigns/<int:pk>/items/<int:item_id>/versions/compare/` ⇐ VersionCompareView
- `POST /api/v1/growth/outreach/campaigns/<int:pk>/items/<int:item_id>/versions/<int:vid>/approve/` ⇐ VersionApproveView
- `POST /api/v1/growth/outreach/campaigns/<int:pk>/items/<int:item_id>/versions/<int:vid>/reject/` ⇐ VersionRejectView

## کارهای پس‌زمینه (Celery)

- تسک `write_version` در `tasks.py`

## وابستگی به اپ‌های دیگر

از این اپ‌ها import می‌کند (تعدادِ importها): `growth_engine` (24)، `common` (1)، `compute` (1).

## آزمون‌ها

3 فایلِ آزمون: `tests/test_knowledge.py`، `tests/test_product_scope.py`، `tests/test_writer.py`.

## اگر خواستید X را عوض کنید ⇐ این فایل‌ها

- **بندِ پیش‌فرضِ دانش** ⇐ services/seed_data.py
- **آنچه مدل اجازهٔ دانستن دارد** ⇐ services/context.py

## قراردادِ مستندسازی

هر فایل یک docstring ماژول (کارِ فایل، اجزای اصلی، چه کسی آن را صدا می‌زند) و هر کلاس/تابع یک docstring (کار، ورودی/خروجی، اثرِ جانبی) دارد. اگر کدی را عوض کردید، docstringِ همان تابع را هم به‌روز کنید. بررسیِ اینکه یک تغییرِ مستندسازی «فقط کامنت» بوده: `python tools/check_comments_only.py`.
