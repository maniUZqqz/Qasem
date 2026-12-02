# بازاریابیِ سایتِ عمومی (marketing)

> مسیر: `backend/apps/marketing/` — این فایل را کسی که بخواهد این بخش را **بدونِ کمکِ Claude** بفهمد و تغییر بدهد می‌خواند. فهرستِ کاملِ فایل‌ها: `docs/FILES-fa.md`.

## این بخش چه می‌کند

دریافتِ سرنخ از سایتِ عمومی (`views.py`، `models.py`)، آنالیتیکسِ درون‌خانگی (`events.py`، `event_views.py`، `funnel.py`)، CRM سرنخ⇐مشتری⇐پشتیبانی⇐نگهداشت (`crm.py`) و «کدِ معرفی/تبلیغ» (GTM: `gtm.py`، `views_gtm.py`).

## ساختارِ فایل‌ها

| فایل | کار |
|---|---|
| `admin.py` | ادمینِ صندوقِ سرنخ‌های سایتِ عمومی (Lead). |
| `apps.py` | پیکربندیِ AppConfig این اپ در Django (اپ «marketing»). |
| `crm.py` | سرنخ ⇐ مشتری ⇐ آغاز به کار ⇐ پشتیبانی ⇐ نگهداشت، به‌صورتِ یک چیز (فاز ۲۶). |
| `event_views.py` | دریافتِ رویدادها از سایتِ عمومی (ingest). |
| `events.py` | آنالیتیکسِ درون‌خانگی: ثبتِ رویدادهای بازدید/کنش بدونِ سرویس بیرونی. |
| `funnel.py` | قیفِ بازاریابی از روی رویدادهای واقعی. |
| `gtm.py` | مشتری‌ها از کجا می‌آیند و به کسانی که آن‌ها را آورده‌اند چه بدهکاریم (فاز ۲۶). |
| `intelligence.py` | «کدام Campaign/Channel/محتوا/Plan مشتری آورد». Phase 26's DoD. |
| `models.py` | مدل‌های سرنخ‌های سایتِ عمومی و رویدادهای بازاریابی. |
| `serializers.py` | اعتبارسنجیِ ورودیِ فرمِ سرنخ. |
| `urls.py` | مسیرهای API بازاریابی: رویدادها، CRM و بررسیِ کدِ معرفی/تبلیغ (GTM)؛ کدِ معرفی پیش از ساختِ حساب بررسی می‌شود. استفاده‌کننده‌ها: config/urls.py. |
| `views.py` | نقطهٔ عمومیِ دریافتِ سرنخ از سایت. |
| `views_gtm.py` | APIهای GTM (کدِ معرفی/تبلیغ) — فاز ۲۶. |

## مدل‌های دیتابیس

- `Lead` — Someone who filled the contact form on the public site.

> تغییرِ مدل یعنی مهاجرت: `cd backend && ../venv/bin/python manage.py makemigrations <app>` سپس `migrate`؛ پیش از مهاجرتِ دیتابیسِ زنده نسخهٔ پشتیبان بگیرید.

## مسیرهای API/صفحه (از urlهای واقعیِ Django)

- `/admin/marketing/event/` ⇐ changelist_view
- `POST /api/v1/leads/` ⇐ LeadCreateView
- `POST /api/v1/events/` ⇐ EventIngestView
- `POST /api/v1/codes/check/` ⇐ CodeCheckView
- `GET / POST /api/v1/stores/<int:store_id>/referral/` ⇐ MyReferralView
- `GET /api/v1/stores/<int:store_id>/attribution/` ⇐ AttributionView
- `GET /api/v1/marketing/report/` ⇐ MarketingReportView
- `GET / POST /api/v1/marketing/rewards/` ⇐ RewardListView
- `GET /api/v1/marketing/crm/` ⇐ CRMView

## وابستگی به اپ‌های دیگر

از این اپ‌ها import می‌کند (تعدادِ importها): `common` (4)، `billing` (2)، `stores` (2)، `content` (1)، `jobs` (1)، `customers` (1).

## آزمون‌ها

5 فایلِ آزمون: `tests.py`، `tests_crm.py`، `tests_events.py`، `tests_gtm.py`، `tests_website_guard.py`.

اجرا:

```
cd backend && ../venv/bin/python -X utf8 manage.py test apps.marketing --noinput
```

(روی سرور، کارهای سنگین با `flock -w 3600 /root/nm-heavy.lock <دستور>` پشتِ هم اجرا شوند.)

## اگر خواستید X را عوض کنید ⇐ این فایل‌ها

- **رویدادِ تازه** ⇐ events.py
- **قیف** ⇐ funnel.py
- **کدهای معرفی** ⇐ gtm.py

## قراردادِ مستندسازی

هر فایل یک docstring ماژول (کارِ فایل، اجزای اصلی، چه کسی آن را صدا می‌زند) و هر کلاس/تابع یک docstring (کار، ورودی/خروجی، اثرِ جانبی) دارد. اگر کدی را عوض کردید، docstringِ همان تابع را هم به‌روز کنید. بررسیِ اینکه یک تغییرِ مستندسازی «فقط کامنت» بوده: `python tools/check_comments_only.py`.
