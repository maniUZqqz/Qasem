# کمپین‌ها و انتشار (campaigns)

> مسیر: `backend/apps/campaigns/` — این فایل را کسی که بخواهد این بخش را **بدونِ کمکِ Claude** بفهمد و تغییر بدهد می‌خواند. فهرستِ کاملِ فایل‌ها: `docs/FILES-fa.md`.

## این بخش چه می‌کند

کمپینِ محتوایی یک فروشگاه، بسته‌های انتشارِ تأییدشده (PublishJob) که از طریقِ n8n در کانال‌ها منتشر می‌شوند (`tasks.py`)، زمان‌بندیِ انتشار (`scheduling.py`)، بوردِ کارهای کمپین (`tasks_board.py`، `views_board.py`) و یادگیری از نتیجهٔ پست‌ها (`learning.py`).

## ساختارِ فایل‌ها

| فایل | کار |
|---|---|
| `admin.py` | تنظیمِ پنلِ ادمینِ کمپین‌ها: Campaign و PublishJob (کارِ انتشار) با ردیفِ درون‌خطیِ کارهای انتشار. |
| `apps.py` | پیکربندیِ AppConfig این اپ در Django (اپ «campaigns»). |
| `learning.py` | یادگیری از نتیجهٔ پست‌های منتشرشده (فاز ۲۵): آنچه واقعاً بعد از انتشار اتفاق افتاد خوانده و ثبت می‌شود. |
| `models.py` | مدل‌های کمپین: Campaign (کمپینِ محتوایی روی یک فروشگاه) و PublishJob (یک کارِ انتشارِ زمان‌بندی‌شده یا فوریِ یک محتوا در یک کانال). |
| `scheduling.py` | انتشار در زمانِ آینده (فاز ۲۴): زمان‌بندیِ انتشارِ کمپین بی‌آنکه کسی بیدار باشد. |
| `serializers.py` | سریالایزرهای کمپین/کارِ انتشار؛ فیلدهای «مالک‌دار» تضمین می‌کنند محصول/عکس/کپشن/اسکریپتِ انتخاب‌شده متعلق به همان فروشگاهِ کاربر باشد. |
| `tasks.py` | تسک‌های انتشار (فاز ۱۵): بسته‌های تأییدشدهٔ کمپین را برای n8n می‌فرستد. |
| `tasks_board.py` | Campaign as a task manager. §29.1 of `ایده‌ها پنل.md`. |
| `urls.py` | مسیرهای API کمپین‌ها (/api/v1/campaigns/…): CRUD، انتشار، زمان‌بندی، بوردِ کارها و عملکرد. استفاده‌کننده‌ها: config/urls.py. |
| `views.py` | viewهای کمپین: ViewSetِ CRUD کمپین با اکشن‌های تأیید/رد/انتشار، زمان‌بندی، فهرستِ انتشارهای زمان‌بندی‌شده و گزارشِ عملکرد. |
| `views_board.py` | APIِ بوردِ کارهای کمپین (کارِ مدیریتی روی هر کمپین). |

## مدل‌های دیتابیس

- `Campaign` — Groups approved marketing content for one product (Phase 14).
- `PublishJob` — One delivery attempt of a campaign package to n8n for one platform.

> تغییرِ مدل یعنی مهاجرت: `cd backend && ../venv/bin/python manage.py makemigrations <app>` سپس `migrate`؛ پیش از مهاجرتِ دیتابیسِ زنده نسخهٔ پشتیبان بگیرید.

## مسیرهای API/صفحه (از urlهای واقعیِ Django)

- `GET / POST /api/v1/campaigns/` ⇐ CampaignViewSet
- `GET / PUT / PATCH / DELETE /api/v1/campaigns/<pk>/` ⇐ CampaignViewSet
- `POST /api/v1/campaigns/<pk>/approve/` ⇐ CampaignViewSet
- `POST /api/v1/campaigns/<pk>/publish/` ⇐ CampaignViewSet
- `POST /api/v1/campaigns/<pk>/reject/` ⇐ CampaignViewSet
- `POST /api/v1/campaigns/<int:pk>/schedule/` ⇐ CampaignScheduleView
- `DELETE / GET /api/v1/stores/<int:store_id>/scheduled/` ⇐ ScheduledPublishesView
- `GET / POST /api/v1/stores/<int:store_id>/performance/` ⇐ PerformanceView
- `GET /api/v1/stores/<int:store_id>/planned/` ⇐ StorePlannedView
- `GET / POST /api/v1/campaigns/<int:pk>/board/` ⇐ CampaignBoardView
- `DELETE / PATCH /api/v1/campaigns/<int:pk>/board/<int:task_id>/` ⇐ CampaignTaskView

## کارهای پس‌زمینه (Celery)

- تسک `publish_campaign_task` در `tasks.py`
- تسک `publish_scheduled_job` در `tasks.py`
- تسک `run_scheduled_publishes` در `tasks.py`
- تسک `collect_performance` در `tasks.py`
- زمان‌بندی (beat، config/settings.py): `apps.campaigns.tasks.run_scheduled_publishes` هر float(os.getenv("SCHEDULE_TICK_SECONDS" ثانیه
- زمان‌بندی (beat، config/settings.py): `apps.campaigns.tasks.collect_performance` هر float(os.getenv("PERFORMANCE_TICK_SECONDS" ثانیه

## وابستگی به اپ‌های دیگر

از این اپ‌ها import می‌کند (تعدادِ importها): `stores` (8)، `common` (4)، `jobs` (4)، `content` (3)، `customers` (2)، `products` (2).

## آزمون‌ها

6 فایلِ آزمون: `tests.py`، `tests_board.py`، `tests_linked_orders.py`، `tests_planned.py`، `tests_scheduling.py`، `tests_scheduling_guard.py`.

اجرا:

```
cd backend && ../venv/bin/python -X utf8 manage.py test apps.campaigns --noinput
```

(روی سرور، کارهای سنگین با `flock -w 3600 /root/nm-heavy.lock <دستور>` پشتِ هم اجرا شوند.)

## اگر خواستید X را عوض کنید ⇐ این فایل‌ها

- **قاعدهٔ زمان‌بندی** ⇐ scheduling.py
- **نحوهٔ انتشار** ⇐ tasks.py
- **API** ⇐ views.py، views_board.py و urls.py

## قراردادِ مستندسازی

هر فایل یک docstring ماژول (کارِ فایل، اجزای اصلی، چه کسی آن را صدا می‌زند) و هر کلاس/تابع یک docstring (کار، ورودی/خروجی، اثرِ جانبی) دارد. اگر کدی را عوض کردید، docstringِ همان تابع را هم به‌روز کنید. بررسیِ اینکه یک تغییرِ مستندسازی «فقط کامنت» بوده: `python tools/check_comments_only.py`.
