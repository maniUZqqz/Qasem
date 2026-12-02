# مشتری‌یاب (crawler)

> مسیر: `backend/apps/growth_engine/crawler/` — این فایل را کسی که بخواهد این بخش را **بدونِ کمکِ Claude** بفهمد و تغییر بدهد می‌خواند. فهرستِ کاملِ فایل‌ها: `docs/FILES-fa.md`.

## این بخش چه می‌کند

ماموریتِ خزش (نوعِ کسب‌وکار + شهر + منبع‌ها) ⇒ اجرا ⇒ کار (task) به ازای هر منبع ⇒ کاندیدا ⇒ سرنخ. موتور در `engine/` (برنامه‌ریز/اجراکننده `runner.py`، واکشیِ مؤدبانه `fetch.py`، منبع‌ها `sources/`، قاعده‌های مکان و تماس، امتیازِ تناسب)، پل به نودِ پردازش (`nodebridge.py`) برای کارهای نیازمندِ مرورگر، قیفِ فروش و یادآور (`services/pipeline.py`) و پیش‌نویسِ پیام (`services/drafts.py`).

## ساختارِ فایل‌ها

| فایل | کار |
|---|---|
| `admin.py` | ادمینِ خزنده (crawler): ماموریت‌ها (CrawlMission)، اجراها (CrawlRun) و کارها (CrawlTask). |
| `apps.py` | پیکربندیِ AppConfig این اپ در Django (اپ «growth_engine/crawler»). |
| `models.py` | «مشتری‌یاب»: ابزارِ عمومیِ خزش روی موتورِ رشد؛ مدل‌های ماموریت، اجرا، کار، لاگ، کاندیدا و یافته. |
| `presets.py` | آنچه می‌شود جست‌وجو کرد: نوع‌های کسب‌وکار (با واژه‌های لازم برای همهٔ منبع‌ها) و ماموریت‌های آماده. |
| `tasks.py` | تسک‌های Celeryِ یابنده: اجرای خزش و «tick» دوره‌ای که همه‌چیز را خودکار پیش می‌برد. |
| `urls.py` | مسیرهای URLِ این اپ (به urls اصلی include می‌شود) (اپ «growth_engine/crawler»). استفاده‌کننده: از طریقِ include در urlهای بالادستی به مسیرها وصل می‌شود. |
| `views.py` | APIِ مشتری‌یاب — زیرِ /api/v1/growth/finder/ (crawler/urls.py)؛ فقط کارکنان، مثلِ بقیهٔ موتورِ رشد. |

زیرپوشه‌ها:

- `engine/` — 18 فایلِ پایتون
- `management/` — 2 فایلِ پایتون
- `services/` — 6 فایلِ پایتون

## مدل‌های دیتابیس

- `CrawlMission` — بریفِ ذخیره‌شده: چه کسی را پیدا کنیم، کجا، از کدام منبع‌ها و هر چند وقت؛ یک ماموریت = یک جست‌وجوی تکرارپذیر.
- `CrawlRun` — یک بار اجرای ماموریت؛ status واژگانِ مشترکِ کارهاست و paused/stage/message جزئیاتِ بیشتر می‌دهند.
- `CrawlTask` — یک واحد از برنامه: یک پرس‌وجوی جست‌وجو یا نقشه، یک صفحهٔ دایرکتوری، یک وب‌سایت یا یک صفحهٔ اینستاگرام.
- `CrawlLog` — دفترچهٔ اجرا، تازه‌ترین در آخر؛ برای هر اجرا سقف دارد (runner.MAX_LOG_ROWS) تا خزشِ بزرگ دیتابیس را پر نکند.
- `CrawlCandidate` — کسب‌وکار همان‌طور که منبع‌ها توصیف کردند، ادغام‌شده میانِ منبع‌ها، پیش از (و پس از) تبدیل به سرنخ.
- `CandidateKey` — کلیدِ هویتیِ یک کاندیدا (تلفن، دامنه، هندل، شیءِ OSM، نام+مکان…): دو کاندیدای یک اجرا که کلیدِ یکسان دارند یکی حساب می‌شوند.
- `FetchCache` — کشِ صفحه‌ها: یک نشانی در بازهٔ expires_at (یک اجرا یا اجرای بعدیِ همان ماموریت) دو بار دانلود نمی‌شود.
- `CrawlFinding` — «این سرنخ برای این ماموریت چقدر مناسب است»: امتیاز و یافته‌های هر جفتِ (سرنخ، ماموریت).
- `LeadInsight` — آنچه خزنده دربارهٔ یک سرنخ می‌داند، فراتر از ستون‌های خودِ موتورِ رشد: جای آن روی نقشه، ساعتِ بازبودن و…
- `LeadReminder` — A follow-up: «زنگ بزن»، «دوباره پیام بده» on a date.
- `OutreachDraft` — پیش‌نویسِ پیام برای یک سرنخ در یک کانال، به لحنِ برندِ ماموریت؛ سیستم می‌نویسد، آدم تأیید می‌کند.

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
