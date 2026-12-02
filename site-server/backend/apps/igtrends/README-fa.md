# ترندهای اینستاگرام (igtrends)

> مسیر: `backend/apps/igtrends/` — این فایل را کسی که بخواهد این بخش را **بدونِ کمکِ Claude** بفهمد و تغییر بدهد می‌خواند. فهرستِ کاملِ فایل‌ها: `docs/FILES-fa.md`.

## این بخش چه می‌کند

خواندنِ اینستاگرام روی نودِ پردازش (کارِ `ig.scrape` با اباگرام) و ساختِ ترند برای هر فروشگاه: ورودیِ یکدست (`normalize.py`)، ذخیره (`ingest.py`، idempotent)، امتیاز (`scoring.py`)، خوشه‌بندی موضوعی (`clustering.py`)، آمارِ هشتگ/آهنگ (`engine.py`)، seed (`seeds.py`) و وضعیتِ نود (`status.py`). زمان‌بندی در config/settings.py (`auto_scan` و `sync`).

## ساختارِ فایل‌ها

| فایل | کار |
|---|---|
| `admin.py` | ادمینِ ترندهای اینستاگرام: seed، حساب، پست، خوشهٔ ترند و اجرای اسکن. |
| `apps.py` | پیکربندیِ AppConfig این اپ در Django (اپ «igtrends»). |
| `clustering.py` | خوشه‌بندیِ موضوعیِ پست‌های اینستاگرام: «صفحه‌های این نیش همین الان چه می‌سازند». |
| `dispatch.py` | درخواست از نودِ پردازش برای خواندنِ اینستاگرام (کارِ ig.scrape) و گرفتنِ پاسخ در دیتابیس. |
| `engine.py` | امتیازدهیِ پست‌های یک صفحه و بازسازیِ خوشه‌های موضوعی، آمارِ هشتگ و آمارِ آهنگِ یک فروشگاه. |
| `explain.py` | Persian sentences for the numbers: «چرا ترند است» for a topic and for a post. Pure functions. |
| `ideas.py` | «ایده بساز» for an Instagram topic: a content brief (hook, what to film, outline, caption draft, hashtags) and a `TrendIdea`. |
| `ingest.py` | اعمالِ یک دسته داده (از نود، درخواستِ push یا فایلِ خروجیِ اباگرام) روی دیتابیس؛ idempotent است. |
| `models.py` | دادهٔ ترندِ اینستاگرام: حساب‌ها، پست‌ها (با عددها در زمان)، هشتگ، آهنگ، seedِ هر فروشگاه، خوشه‌ها و اجراهای اسکن. |
| `normalize.py` | یک شکلِ یکسان برای هر چیزی که می‌رسد: دستهٔ نود، دستهٔ push و خروجیِ JSON اباگرام. |
| `scoring.py` | امتیازِ ترندِ پست‌های اینستاگرام: چقدر بهتر از معمولِ صفحه است، چقدر سریع رشد می‌کند و چقدر تازه است. |
| `seeds.py` | آنچه فروشگاه پایش می‌کند: صفحه‌ها (اسکن‌شونده)، هشتگ‌ها و کلیدواژه‌ها؛ در پنل ویرایش می‌شود. |
| `selftest.py` | آزمونِ پذیرشِ خواننده‌ی اینستاگرام روی نودِ پردازش (برای اجرای خودکارِ خودآزماییِ نود). |
| `status.py` | «نود الان می‌تواند اینستاگرام را بخواند؟ اگر نه، آدم دقیقاً چه کند»؛ فقط خواندنِ گزارشِ نود. |
| `tasks.py` | تسک‌های Celery ترندهای اینستاگرام: auto_scan (اسکنِ خودکار) و sync (همگام‌سازیِ نتایجِ نود)؛ زمان‌بندی در config/settings.py. |
| `textproc.py` | Persian-aware text handling for Instagram captions: normalization, hashtags, topic terms, and the «قلاب» (hook). |
| `urls.py` | مسیرهای ترندهای اینستاگرام که زیرِ /api/v1/ سوار می‌شوند. |
| `views.py` | The panel's «ترندهای اینستاگرام» tab and the token-authenticated ingest door. |

زیرپوشه‌ها:

- `management/` — 1 فایلِ پایتون

## مدل‌های دیتابیس

- `IgSeed` — A page, hashtag or keyword a store watches. Pages are scanned; hashtags/keywords say what the niche is about.
- `IgAccount` — یک حسابِ اینستاگرامِ خوانده‌شده (نام کاربری، بیو، دنبال‌کننده/دنبال‌شونده).
- `IgPost` — یک پستِ اینستاگرام (کد، قالب، نوع، زمان) متعلق به یک حساب.
- `IgPostSnapshot` — The numbers of a post at one reading; two readings give the growth.
- `IgHashtag` — How a hashtag does among the pages a store watches (recomputed with the clusters).
- `IgAudio` — A sound used by reels of the watched pages.
- `IgTrendCluster` — One topic the watched pages are making right now (rebuilt after every ingest; identified by `key`).
- `IgStoreConfig` — تنظیمِ اسکنِ خودکارِ ترندها برای هر فروشگاه (فاصله، سقفِ حساب، …).
- `IgScanRun` — یک اجرای اسکن (وضعیت، شناسهٔ کارِ نود، تعدادِ حساب‌ها).
- `IgSettings` — One row: the key that lets something other than the node (e.g. an Abagram on another computer) post a batch.

> تغییرِ مدل یعنی مهاجرت: `cd backend && ../venv/bin/python manage.py makemigrations <app>` سپس `migrate`؛ پیش از مهاجرتِ دیتابیسِ زنده نسخهٔ پشتیبان بگیرید.

## مسیرهای API/صفحه (از urlهای واقعیِ Django)

- `GET /api/v1/stores/<int:store_id>/igtrends/` ⇐ OverviewView
- `POST /api/v1/stores/<int:store_id>/igtrends/scan/` ⇐ ScanView
- `GET / POST /api/v1/stores/<int:store_id>/igtrends/seeds/` ⇐ SeedsView
- `POST /api/v1/stores/<int:store_id>/igtrends/seeds/reset/` ⇐ SeedsResetView
- `DELETE / PATCH /api/v1/stores/<int:store_id>/igtrends/seeds/<int:pk>/` ⇐ SeedView
- `POST /api/v1/stores/<int:store_id>/igtrends/config/` ⇐ ConfigView
- `POST /api/v1/stores/<int:store_id>/igtrends/import/` ⇐ ImportView
- `POST /api/v1/stores/<int:store_id>/igtrends/clusters/<int:pk>/brief/` ⇐ ClusterBriefView
- `POST /api/v1/stores/<int:store_id>/igtrends/clusters/<int:pk>/dismiss/` ⇐ ClusterDismissView
- `POST /api/v1/igtrends/ingest/` ⇐ ingest_view
- `GET / POST /api/v1/igtrends/settings/` ⇐ settings_view

## کارهای پس‌زمینه (Celery)

- تسک `auto_scan` در `tasks.py`
- تسک `sync` در `tasks.py`
- زمان‌بندی (beat، config/settings.py): `apps.igtrends.tasks.auto_scan` هر 1800.0 ثانیه
- زمان‌بندی (beat، config/settings.py): `apps.igtrends.tasks.sync` هر 600.0 ثانیه

## دستورهای manage.py

- `python manage.py igtrends` — دستورِ manage.py igtrends: وارد کردنِ خروجی‌های اباگرام و اجرای اسکن/همگام‌سازی از خطِ فرمان.

## وابستگی به اپ‌های دیگر

از این اپ‌ها import می‌کند (تعدادِ importها): `compute` (6)، `stores` (4)، `ai` (2)، `products` (2)، `common` (2)، `brandchar` (1).

## آزمون‌ها

8 فایلِ آزمون: `testkit.py`، `tests_api.py`، `tests_cluster.py`، `tests_dispatch.py`، `tests_ideas.py`، `tests_ingest.py`، `tests_scoring.py`، `tests_text.py`.

اجرا:

```
cd backend && ../venv/bin/python -X utf8 manage.py test apps.igtrends --noinput
```

(روی سرور، کارهای سنگین با `flock -w 3600 /root/nm-heavy.lock <دستور>` پشتِ هم اجرا شوند.)

## اگر خواستید X را عوض کنید ⇐ این فایل‌ها

- **فرمولِ امتیاز** ⇐ scoring.py
- **گروه‌بندی موضوعی** ⇐ clustering.py
- **درخواست به نود** ⇐ dispatch.py

## قراردادِ مستندسازی

هر فایل یک docstring ماژول (کارِ فایل، اجزای اصلی، چه کسی آن را صدا می‌زند) و هر کلاس/تابع یک docstring (کار، ورودی/خروجی، اثرِ جانبی) دارد. اگر کدی را عوض کردید، docstringِ همان تابع را هم به‌روز کنید. بررسیِ اینکه یک تغییرِ مستندسازی «فقط کامنت» بوده: `python tools/check_comments_only.py`.
