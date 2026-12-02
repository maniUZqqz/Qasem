# موتورِ رشد (growth_engine)

> مسیر: `backend/apps/growth_engine/` — این فایل را کسی که بخواهد این بخش را **بدونِ کمکِ Claude** بفهمد و تغییر بدهد می‌خواند. فهرستِ کاملِ فایل‌ها: `docs/FILES-fa.md`.

## این بخش چه می‌کند

مجموعه‌ای از اپ‌های کوچک زیرِ /api/v1/growth/ برای پیدا کردن و پرورشِ مشتریِ بالقوه: `leads` (سرنخ)، `discovery` (کشف و واردکردنِ CSV)، `crawler` («مشتری‌یاب»: خزش از نقشه/وب/اینستاگرام)، `extraction` (استخراجِ تماس از وب‌سایت)، `outreach` (ارتباط‌گیریِ تأییدشده)، `knowledge` (دانشِ محصول و پیامِ هوش مصنوعی)، `compliance` (انطباق: فهرستِ مسدود، سقف‌ها، حسابرسی)، `analytics` (داشبورد)، `sources` (منشأ) و `core` (ابزارهای مشترک).

اصل‌ها: هر عددِ داشبورد شمارشِ واقعی است؛ هیچ پیامی بدونِ تأییدِ انسان و بدونِ گذشتن از نگهبان (`outreach/services/guard.py`) نمی‌رود؛ هیچ چیز پیش‌فرض ارسال نمی‌شود.

## ساختارِ فایل‌ها

| فایل | کار |
|---|---|
| `meta.py` | GET /growth/meta/: واژگان و محدودیت‌هایی که فرانت لازم دارد، از یک منبعِ واحد. |
| `urls.py` | همهٔ مسیرهای موتورِ رشد زیرِ /api/v1/growth/ (از config/urls.py). |

زیرپوشه‌ها:

- `analytics/` — 4 فایلِ پایتون
- `compliance/` — 10 فایلِ پایتون
- `core/` — 9 فایلِ پایتون
- `crawler/` — 33 فایلِ پایتون
- `discovery/` — 21 فایلِ پایتون
- `extraction/` — 13 فایلِ پایتون
- `integrations/` — 1 فایلِ پایتون
- `knowledge/` — 14 فایلِ پایتون
- `leads/` — 18 فایلِ پایتون
- `outreach/` — 31 فایلِ پایتون
- `sources/` — 3 فایلِ پایتون

## مسیرهای API/صفحه (از urlهای واقعیِ Django)

- `GET /api/v1/growth/meta/` ⇐ MetaView
- `GET /api/v1/growth/dashboard/` ⇐ DashboardView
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
- `GET / POST /api/v1/growth/extraction/jobs/` ⇐ JobListCreateView
- `GET /api/v1/growth/extraction/jobs/<int:pk>/` ⇐ JobDetailView
- `POST /api/v1/growth/extraction/jobs/<int:pk>/cancel/` ⇐ JobCancelView
- `POST /api/v1/growth/extraction/jobs/<int:pk>/resume/` ⇐ JobResumeView
- `GET /api/v1/growth/leads/<int:lead_id>/extraction/` ⇐ LeadExtractionView
- `GET / PATCH /api/v1/growth/settings/` ⇐ SettingsView
- `POST /api/v1/growth/settings/emergency-stop/` ⇐ EmergencyStopView
- `GET /api/v1/growth/settings/audit/` ⇐ AuditView
- `GET / POST /api/v1/growth/compliance/suppression/` ⇐ SuppressionListView
- `DELETE /api/v1/growth/compliance/suppression/<int:pk>/` ⇐ SuppressionDetailView
- `DELETE / POST /api/v1/growth/leads/<int:pk>/do-not-contact/` ⇐ LeadDoNotContactView
- `GET /api/v1/growth/outreach/placeholders/` ⇐ PlaceholdersView
- `GET / POST /api/v1/growth/outreach/templates/` ⇐ TemplateListView
- `POST /api/v1/growth/outreach/templates/preview/` ⇐ TemplatePreviewView
- `DELETE / GET / PATCH /api/v1/growth/outreach/templates/<int:pk>/` ⇐ TemplateDetailView
- `GET /api/v1/growth/outreach/channels/` ⇐ ChannelListView
- `POST /api/v1/growth/outreach/channels/reorder/` ⇐ ChannelReorderView
- `POST /api/v1/growth/outreach/channels/email/verify/` ⇐ EmailVerifyView
- `GET / PATCH /api/v1/growth/outreach/channels/<str:key>/` ⇐ ChannelDetailView
- `GET / POST /api/v1/growth/outreach/campaigns/` ⇐ CampaignListView
- `GET / PATCH /api/v1/growth/outreach/campaigns/<int:pk>/` ⇐ CampaignDetailView
- `POST /api/v1/growth/outreach/campaigns/<int:pk>/add-leads/` ⇐ AddLeadsView
- `POST /api/v1/growth/outreach/campaigns/<int:pk>/remove-items/` ⇐ RemoveItemsView
- `POST /api/v1/growth/outreach/campaigns/<int:pk>/prepare/` ⇐ PrepareView
- `POST /api/v1/growth/outreach/campaigns/<int:pk>/approve/` ⇐ ApproveView
- `POST /api/v1/growth/outreach/campaigns/<int:pk>/revoke/` ⇐ RevokeView
- `POST /api/v1/growth/outreach/campaigns/<int:pk>/start/` ⇐ StartView
- `POST /api/v1/growth/outreach/campaigns/<int:pk>/pause/` ⇐ PauseView
- `POST /api/v1/growth/outreach/campaigns/<int:pk>/cancel/` ⇐ CancelView
- `GET /api/v1/growth/outreach/campaigns/<int:pk>/status/` ⇐ StatusView
- `GET /api/v1/growth/outreach/campaigns/<int:pk>/items/` ⇐ ItemListView
- `GET / PATCH /api/v1/growth/outreach/campaigns/<int:pk>/items/<int:item_id>/` ⇐ ItemDetailView
- … و 43 مسیرِ دیگر (برای فهرستِ کامل: `/api/schema/` یا `manage.py show_urls`)

## کارهای پس‌زمینه (Celery)

- تسک `run_crawl_task` در `crawler/tasks.py`
- تسک `tick` در `crawler/tasks.py`
- تسک `run_csv_import` در `discovery/tasks.py`
- تسک `run_search_job` در `discovery/tasks.py`
- تسک `run_extraction_job` در `extraction/tasks.py`
- تسک `write_version` در `knowledge/tasks.py`
- تسک `run_prepare_job` در `outreach/tasks.py`
- تسک `run_send_job` در `outreach/tasks.py`
- زمان‌بندی (beat، config/settings.py): `apps.growth_engine.crawler.tasks.tick` هر 300.0 ثانیه

## وابستگی به اپ‌های دیگر

از این اپ‌ها import می‌کند (تعدادِ importها): `common` (5)، `compute` (4)، `mobile` (3)، `stores` (2)، `igtrends` (1).

## آزمون‌ها

44 فایلِ آزمون: `analytics/tests/test_dashboard.py`، `compliance/tests/test_compliance.py`، `core/testing.py`، `core/tests/test_csvio.py`، `core/tests/test_dbretry.py`، `core/tests/test_normalization.py`، `core/tests/test_panel_registration.py`، `crawler/tests/helpers.py`، `crawler/tests/test_api_pipeline_drafts.py`، `crawler/tests/test_engine_units.py`، `crawler/tests/test_fixes.py`، `crawler/tests/test_round3.py` (+32).

اجرا:

```
cd backend && ../venv/bin/python -X utf8 manage.py test apps.growth_engine --noinput
```

(روی سرور، کارهای سنگین با `flock -w 3600 /root/nm-heavy.lock <دستور>` پشتِ هم اجرا شوند.)

## اگر خواستید X را عوض کنید ⇐ این فایل‌ها

- **منبعِ تازه برای یابنده** ⇐ crawler/engine/sources/<منبع>.py (بر پایهٔ sources/base.py) + افزودن به SOURCES در crawler/engine/runner.py
- **ارائه‌دهندهٔ کشفِ تازه** ⇐ discovery/providers/<نام>.py (بر پایهٔ providers/base.py)
- **کانالِ ارتباط‌گیری** ⇐ outreach/channels/
- **قاعدهٔ انطباق/سقف** ⇐ compliance/services/
- **بلوکِ داشبورد** ⇐ analytics/registry.py

## قراردادِ مستندسازی

هر فایل یک docstring ماژول (کارِ فایل، اجزای اصلی، چه کسی آن را صدا می‌زند) و هر کلاس/تابع یک docstring (کار، ورودی/خروجی، اثرِ جانبی) دارد. اگر کدی را عوض کردید، docstringِ همان تابع را هم به‌روز کنید. بررسیِ اینکه یک تغییرِ مستندسازی «فقط کامنت» بوده: `python tools/check_comments_only.py`.
