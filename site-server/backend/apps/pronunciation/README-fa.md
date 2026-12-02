# تلفظ (pronunciation)

> مسیر: `backend/apps/pronunciation/` — این فایل را کسی که بخواهد این بخش را **بدونِ کمکِ Claude** بفهمد و تغییر بدهد می‌خواند. فهرستِ کاملِ فایل‌ها: `docs/FILES-fa.md`.

## این بخش چه می‌کند

لایهٔ تلفظِ فارسی برای صداهای فروشگاه: واژه‌نامهٔ اصلاحِ تلفظ، فهرستِ واژه‌های مشکل‌دار و سنجشِ «صدا ⇒ تشخیصِ گفتار ⇒ نرخِ خطای واژه» برای اینکه معلوم شود لایهٔ تلفظ واقعاً کمک کرده (`evalrun.py`). کارهای سنگین روی نودِ پردازش (`pron_jobs.py`) اجرا می‌شوند.

## ساختارِ فایل‌ها

| فایل | کار |
|---|---|
| `admin.py` | تنظیمِ پنلِ ادمینِ Django برای مدل‌های این اپ (اپ «pronunciation»). |
| `apps.py` | پیکربندیِ AppConfig این اپ در Django (اپ «pronunciation»). |
| `evalrun.py` | «صدا ← تشخیصِ گفتار ← نرخِ خطای واژه»: سنجشِ این‌که لایهٔ تلفظ صدا را واقعاً روشن‌تر کرده. |
| `models.py` | «تلفظ»: واژه‌نامهٔ فروشگاه، فهرستِ مشکل‌دارها و نتیجهٔ سنجشِ صدا → متن (ASR). |
| `services.py` | منطقِ صفحهٔ «تلفظ»: واژه‌نامهٔ فروشگاه، پیش‌نمایشِ پیش/پس، فهرستِ مشکل‌دار. |
| `tasks.py` | کارِ Celery ِ «تلفظ»: هر ۵ دقیقه (beat) سنجش‌های در جریان را یک گام جلو می‌برد و آزمونِ خودکارِ گره را نگه می‌دارد. |
| `urls.py` | مسیرهای URLِ این اپ (به urls اصلی include می‌شود) (اپ «pronunciation»). استفاده‌کننده‌ها: config/urls.py. |
| `views.py` | «تلفظ» — API پنل (همه زیرِ ``stores/<id>/pronunciation/``). |

## مدل‌های دیتابیس

- `PronSettings` — تنظیمِ تلفظِ هر فروشگاه (فعال؟ اضافه، عمق).
- `LexiconEntry` — یک واژهٔ فرهنگِ تلفظ (کلمه، بازنویسی، توضیح) که فروشگاه اصلاح کرده است.
- `ProblemWord` — واژهٔ مشکل‌دار گزارش‌شده یا خودکارِ تلفظ (منبع، وضعیت، موتور).
- `EvalRun` — یک اجرای ارزیابیِ کیفیتِ تلفظ برای یک موتور/صدا/نمونه.

> تغییرِ مدل یعنی مهاجرت: `cd backend && ../venv/bin/python manage.py makemigrations <app>` سپس `migrate`؛ پیش از مهاجرتِ دیتابیسِ زنده نسخهٔ پشتیبان بگیرید.

## مسیرهای API/صفحه (از urlهای واقعیِ Django)

- `GET /api/v1/stores/<int:store_id>/pronunciation/` ⇐ OverviewView
- `PATCH /api/v1/stores/<int:store_id>/pronunciation/settings/` ⇐ SettingsView
- `POST /api/v1/stores/<int:store_id>/pronunciation/preview/` ⇐ PreviewView
- `POST /api/v1/stores/<int:store_id>/pronunciation/convert/` ⇐ ConvertView
- `POST /api/v1/stores/<int:store_id>/pronunciation/listen/` ⇐ ListenView
- `GET /api/v1/stores/<int:store_id>/pronunciation/listen/<str:token>/` ⇐ ListenResultView
- `GET /api/v1/stores/<int:store_id>/pronunciation/audio/<str:name>` ⇐ AudioFileView
- `GET /api/v1/stores/<int:store_id>/pronunciation/shared/` ⇐ SharedView
- `GET / POST /api/v1/stores/<int:store_id>/pronunciation/lexicon/` ⇐ LexiconView
- `DELETE / PATCH /api/v1/stores/<int:store_id>/pronunciation/lexicon/<int:pk>/` ⇐ LexiconItemView
- `GET / POST /api/v1/stores/<int:store_id>/pronunciation/problems/` ⇐ ProblemsView
- `DELETE / PATCH /api/v1/stores/<int:store_id>/pronunciation/problems/<int:pk>/` ⇐ ProblemItemView
- `GET / POST /api/v1/stores/<int:store_id>/pronunciation/eval/` ⇐ EvalListView
- `DELETE / GET /api/v1/stores/<int:store_id>/pronunciation/eval/<int:pk>/` ⇐ EvalItemView
- `GET /api/v1/stores/<int:store_id>/pronunciation/ezafe-check/` ⇐ EzafeCheckView
- `GET /api/v1/stores/<int:store_id>/pronunciation/samples/` ⇐ SamplesView
- `GET /api/v1/stores/<int:store_id>/pronunciation/samples/<str:set_id>/<str:name>` ⇐ SampleFileView

## کارهای پس‌زمینه (Celery)

- تسک `step` در `tasks.py`
- زمان‌بندی (beat، config/settings.py): `apps.pronunciation.tasks.step` هر 300.0 ثانیه

## وابستگی به اپ‌های دیگر

از این اپ‌ها import می‌کند (تعدادِ importها): `compute` (6)، `common` (1)، `stores` (1).

## آزمون‌ها

7 فایلِ آزمون: `tests.py`، `tests_integration.py`، `tests_round2.py`، `tests_round3.py`، `tests_round4.py`، `tests_round5.py`، `tests_round6.py`.

اجرا:

```
cd backend && ../venv/bin/python -X utf8 manage.py test apps.pronunciation --noinput
```

(روی سرور، کارهای سنگین با `flock -w 3600 /root/nm-heavy.lock <دستور>` پشتِ هم اجرا شوند.)

## اگر خواستید X را عوض کنید ⇐ این فایل‌ها

- **منطقِ واژه‌نامه/پیش‌نمایش** ⇐ services.py
- **ارزیابی** ⇐ evalrun.py
- **API** ⇐ views.py و urls.py

## قراردادِ مستندسازی

هر فایل یک docstring ماژول (کارِ فایل، اجزای اصلی، چه کسی آن را صدا می‌زند) و هر کلاس/تابع یک docstring (کار، ورودی/خروجی، اثرِ جانبی) دارد. اگر کدی را عوض کردید، docstringِ همان تابع را هم به‌روز کنید. بررسیِ اینکه یک تغییرِ مستندسازی «فقط کامنت» بوده: `python tools/check_comments_only.py`.
