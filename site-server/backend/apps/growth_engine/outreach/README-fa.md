# ارتباط‌گیری (outreach)

> مسیر: `backend/apps/growth_engine/outreach/` — این فایل را کسی که بخواهد این بخش را **بدونِ کمکِ Claude** بفهمد و تغییر بدهد می‌خواند. فهرستِ کاملِ فایل‌ها: `docs/FILES-fa.md`.

## این بخش چه می‌کند

کمپین ⇒ موردِ پیام برای هر سرنخ ⇒ تولیدِ پیام (قالب/هوش مصنوعی) ⇒ تأییدِ انسان (اثرانگشتِ تغییرناپذیر) ⇒ نگهبانِ شش‌گانه ⇒ ارسال با کانال (ایمیل، پیامک، لینک‌های دستی، فرمِ تماسِ سایت) ⇒ ثبتِ تلاش. سقفِ روزانه از خودِ تلاش‌ها شمرده می‌شود.

## ساختارِ فایل‌ها

| فایل | کار |
|---|---|
| `admin.py` | ادمینِ ارتباط‌گیری (outreach): قالب‌ها، کمپین‌ها، موردها، تأییدها و تلاش‌های ارسال (بیشترش فقط‌خواندنی). |
| `apps.py` | پیکربندیِ AppConfig این اپ در Django (اپ «growth_engine/outreach»). |
| `models.py` | مدل‌های ارتباط‌گیری: کانال، تنظیمِ کانال، قالبِ پیام، کمپین، مورد، تأیید، تلاشِ ارسال و کارِ ارسال. |
| `serializers.py` | سریالایزرهای ارتباط‌گیری؛ شکلِ خروجی همان است که صفحه‌های پنل می‌خوانند. |
| `tasks.py` | تسک‌های Celeryِ ارتباط‌گیری (کارِ بلند هرگز در خودِ درخواست اجرا نمی‌شود). |
| `urls.py` | مسیرهای URLِ این اپ (به urls اصلی include می‌شود) (اپ «growth_engine/outreach»). استفاده‌کننده: از طریقِ include در urlهای بالادستی به مسیرها وصل می‌شود. |
| `views.py` | APIهای ارتباط‌گیری (/api/v1/growth/outreach/…): view درخواست را می‌خواند، سرویس را صدا می‌زند و پاسخ را شکل می‌دهد. |

زیرپوشه‌ها:

- `channels/` — 4 فایلِ پایتون
- `services/` — 20 فایلِ پایتون

## مدل‌های دیتابیس

- `ChannelConfig` — The operator's settings of one channel (one row per channel, created on first change; a missing row means the defaults).
- `MessageTemplate` — قالبِ پیام (موضوع، متن، زبان، مولد، کانال).
- `Campaign` — کمپینِ ارتباط‌گیری: قالب، حالت، کانال، محصول و وضعیت.
- `OutreachItem` — یک پیامِ برنامه‌ریزی‌شده برای یک سرنخ در یک کمپین (گیرنده، کانال، وضعیت).
- `ApprovalRecord` — Who approved exactly what, when. Never updated, never deleted except together with its item.
- `SendAttempt` — The one and only attempt to post an item's message. Its existence blocks any second attempt.
- `OutreachJob` — کارِ پس‌زمینهٔ ارسال/آماده‌سازیِ پیام‌های یک کمپین با شمارندهٔ ارسال/شکست/مسدود.

> تغییرِ مدل یعنی مهاجرت: `cd backend && ../venv/bin/python manage.py makemigrations <app>` سپس `migrate`؛ پیش از مهاجرتِ دیتابیسِ زنده نسخهٔ پشتیبان بگیرید.

## مسیرهای API/صفحه (از urlهای واقعیِ Django)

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
- `POST /api/v1/growth/outreach/campaigns/<int:pk>/items/<int:item_id>/rerender/` ⇐ ItemRerenderView
- `POST /api/v1/growth/outreach/campaigns/<int:pk>/items/<int:item_id>/outcome/` ⇐ ItemOutcomeView
- `GET /api/v1/growth/outreach/jobs/<int:pk>/` ⇐ JobDetailView
- `POST /api/v1/growth/outreach/jobs/<int:pk>/cancel/` ⇐ JobCancelView
- `POST /api/v1/growth/outreach/jobs/<int:pk>/resume/` ⇐ JobResumeView

## کارهای پس‌زمینه (Celery)

- تسک `run_prepare_job` در `tasks.py`
- تسک `run_send_job` در `tasks.py`

## وابستگی به اپ‌های دیگر

از این اپ‌ها import می‌کند (تعدادِ importها): `growth_engine` (76)، `mobile` (3)، `common` (1).

## آزمون‌ها

11 فایلِ آزمون: `tests/helpers.py`، `tests/test_api.py`، `tests/test_campaigns.py`، `tests/test_channels_core.py`، `tests/test_channels_email.py`، `tests/test_channels_sms.py`، `tests/test_form_analysis.py`، `tests/test_manual.py`، `tests/test_prepare_approve.py`، `tests/test_rendering.py`، `tests/test_sending.py`.

## اگر خواستید X را عوض کنید ⇐ این فایل‌ها

- **کانالِ تازه** ⇐ channels/<نام>.py + افزودن به SPECS در channels/__init__.py
- **قاعدهٔ نگهبان** ⇐ services/guard.py
- **تحلیلِ فرم** ⇐ services/form_*.py

## قراردادِ مستندسازی

هر فایل یک docstring ماژول (کارِ فایل، اجزای اصلی، چه کسی آن را صدا می‌زند) و هر کلاس/تابع یک docstring (کار، ورودی/خروجی، اثرِ جانبی) دارد. اگر کدی را عوض کردید، docstringِ همان تابع را هم به‌روز کنید. بررسیِ اینکه یک تغییرِ مستندسازی «فقط کامنت» بوده: `python tools/check_comments_only.py`.
