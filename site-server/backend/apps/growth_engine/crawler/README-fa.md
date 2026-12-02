# مشتری‌یاب (crawler)

> مسیر: `backend/apps/growth_engine/crawler/` — این فایل را کسی که بخواهد این بخش را **بدونِ کمکِ Claude** بفهمد و تغییر بدهد می‌خواند. فهرستِ کاملِ فایل‌ها: `docs/FILES-fa.md`.

## این بخش چه می‌کند

ماموریتِ خزش (نوعِ کسب‌وکار + شهر + منبع‌ها) ⇒ اجرا ⇒ کار (task) به ازای هر منبع ⇒ کاندیدا ⇒ سرنخ. موتور در `engine/` (برنامه‌ریز/اجراکننده `runner.py`، واکشیِ مؤدبانه `fetch.py`، منبع‌ها `sources/`، قاعده‌های مکان و تماس، امتیازِ تناسب)، پل به نودِ پردازش (`nodebridge.py`) برای کارهای نیازمندِ مرورگر، قیفِ فروش و یادآور (`services/pipeline.py`) و پیش‌نویسِ پیام (`services/drafts.py`).

## ساختارِ فایل‌ها

| فایل | کار |
|---|---|
| `admin.py` | ادمینِ خزنده (crawler): ماموریت‌ها (CrawlMission)، اجراها (CrawlRun) و کارها (CrawlTask). |
| `apps.py` | پیکربندیِ AppConfig این اپ در Django (اپ «growth_engine/crawler»). |
| `models.py` | مشتری‌یاب (the customer finder): a general crawling tool on top of the Growth Engine. |
| `presets.py` | آنچه می‌شود جست‌وجو کرد: نوع‌های کسب‌وکار (با واژه‌های لازم برای همهٔ منبع‌ها) و ماموریت‌های آماده. |
| `tasks.py` | تسک‌های Celeryِ یابنده: اجرای خزش و «tick» دوره‌ای که همه‌چیز را خودکار پیش می‌برد. |
| `urls.py` | مسیرهای URLِ این اپ (به urls اصلی include می‌شود) (اپ «growth_engine/crawler»). استفاده‌کننده: از طریقِ include در urlهای بالادستی به مسیرها وصل می‌شود. |
| `views.py` | مشتری‌یاب API - mounted under /api/v1/growth/finder/ (``crawler/urls.py``). Staff only, like the rest of the Growth Engine. |

زیرپوشه‌ها:

- `engine/` — 18 فایلِ پایتون
- `management/` — 2 فایلِ پایتون
- `services/` — 6 فایلِ پایتون

## مدل‌های دیتابیس

- `CrawlMission` — The saved brief: whom to find, where, from which sources, how often. One mission = one repeatable search.
- `CrawlRun` — One execution of a mission. ``status`` is the shared job vocabulary; ``paused`` / ``stage`` / ``message`` say more.
- `CrawlTask` — One unit of the plan: a search query, a map query, a directory page, a website, an Instagram page.
- `CrawlLog` — The run's diary, newest last. Capped per run (``runner.MAX_LOG_ROWS``) so a huge crawl cannot fill the database.
- `CrawlCandidate` — A business as the sources described it, merged across sources, before (and after) it becomes a lead.
- `CandidateKey` — An identity key of a candidate (phone, domain, handle, OSM object, name+place ...): two candidates of one run that
- `FetchCache` — The page cache: the same URL is not downloaded twice within ``expires_at`` (one run, or the next run of the same mission).
- `CrawlFinding` — «این لید برای این مأموریت چقدر مناسب است» - a lead can be a good fit for one mission and a poor one for another, so the
- `LeadInsight` — What the crawler knows about a lead beyond the Growth Engine's own columns: where it is on the map, when it is open.
- `LeadReminder` — A follow-up: «زنگ بزن»، «دوباره پیام بده» on a date.
- `OutreachDraft` — A drafted message for one lead on one channel, in the mission's brand voice. Written by the system, approved by a person.

> تغییرِ مدل یعنی مهاجرت: `cd backend && ../venv/bin/python manage.py makemigrations <app>` سپس `migrate`؛ پیش از مهاجرتِ دیتابیسِ زنده نسخهٔ پشتیبان بگیرید.

## مسیرهای API/صفحه (از urlهای واقعیِ Django)

- `GET /api/v1/growth/finder/meta/` ⇐ MetaView
- `GET /api/v1/growth/finder/node/` ⇐ NodeStatusView
- `DELETE / GET / PUT /api/v1/growth/finder/neshan-key/` ⇐ NeshanKeyView
- `POST /api/v1/growth/finder/engines/probe/` ⇐ EnginesProbeView
- `GET / POST /api/v1/growth/finder/missions/` ⇐ MissionListView
- `POST /api/v1/growth/finder/missions/from-preset/` ⇐ MissionFromPresetView
- `DELETE / GET / PATCH /api/v1/growth/finder/missions/<int:pk>/` ⇐ MissionDetailView
- `POST /api/v1/growth/finder/missions/<int:pk>/run/` ⇐ MissionRunView
- `POST /api/v1/growth/finder/missions/<int:pk>/drafts/` ⇐ DraftGenerateView
- `GET /api/v1/growth/finder/runs/` ⇐ RunListView
- `GET /api/v1/growth/finder/runs/<int:pk>/` ⇐ RunDetailView
- `GET /api/v1/growth/finder/runs/<int:pk>/logs/` ⇐ RunLogsView
- `GET /api/v1/growth/finder/runs/<int:pk>/tasks/` ⇐ RunTasksView
- `POST /api/v1/growth/finder/runs/<int:pk>/<str:action>/` ⇐ RunActionView
- `GET /api/v1/growth/finder/results/` ⇐ ResultListView
- `GET /api/v1/growth/finder/results/map/` ⇐ ResultMapView
- `GET /api/v1/growth/finder/results/summary/` ⇐ ResultSummaryView
- `GET /api/v1/growth/finder/results/export/` ⇐ ResultExportView
- `GET /api/v1/growth/finder/pipeline/` ⇐ PipelineView
- `POST /api/v1/growth/finder/leads/<int:pk>/stage/` ⇐ LeadStageView
- `POST /api/v1/growth/finder/leads/<int:pk>/reminders/` ⇐ LeadReminderCreateView
- `GET /api/v1/growth/finder/reminders/` ⇐ ReminderListView
- `DELETE / PATCH /api/v1/growth/finder/reminders/<int:pk>/` ⇐ ReminderDetailView
- `GET /api/v1/growth/finder/drafts/` ⇐ DraftListView
- `POST /api/v1/growth/finder/drafts/bulk/` ⇐ DraftBulkView
- `PATCH /api/v1/growth/finder/drafts/<int:pk>/` ⇐ DraftDetailView
- `POST /api/v1/growth/finder/drafts/<int:pk>/<str:action>/` ⇐ DraftActionView

## کارهای پس‌زمینه (Celery)

- تسک `run_crawl_task` در `tasks.py`
- تسک `tick` در `tasks.py`
- زمان‌بندی (beat، config/settings.py): `apps.growth_engine.crawler.tasks.tick` هر 300.0 ثانیه

## دستورهای manage.py

- `python manage.py crawl_repair` — دستورِ پاک‌سازیِ آنچه اجراهای قدیمیِ یابنده جا گذاشته‌اند (سرنخ‌های شهرِ غلط، مقدارهای پرکننده/شخصی، املای شهرها).
- `python manage.py crawl_run` — اجرای یک ماموریتِ یابنده از خطِ فرمان (اجرای واقعی روی سرور یا تکرارِ دستی).

## وابستگی به اپ‌های دیگر

از این اپ‌ها import می‌کند (تعدادِ importها): `growth_engine` (93)، `compute` (3)، `stores` (2)، `common` (1)، `igtrends` (1).

## آزمون‌ها

7 فایلِ آزمون: `tests/helpers.py`، `tests/test_api_pipeline_drafts.py`، `tests/test_engine_units.py`، `tests/test_fixes.py`، `tests/test_round3.py`، `tests/test_runs.py`، `tests/test_selftest_and_node_contract.py`.

## اگر خواستید X را عوض کنید ⇐ این فایل‌ها

- **منبعِ تازه** ⇐ engine/sources/<نام>.py
- **نوعِ کسب‌وکار/پیش‌تنظیم** ⇐ presets.py
- **قاعدهٔ «این تماس مالِ خودِ کسب‌وکار است؟»** ⇐ engine/contactrules.py

## قراردادِ مستندسازی

هر فایل یک docstring ماژول (کارِ فایل، اجزای اصلی، چه کسی آن را صدا می‌زند) و هر کلاس/تابع یک docstring (کار، ورودی/خروجی، اثرِ جانبی) دارد. اگر کدی را عوض کردید، docstringِ همان تابع را هم به‌روز کنید. بررسیِ اینکه یک تغییرِ مستندسازی «فقط کامنت» بوده: `python tools/check_comments_only.py`.
