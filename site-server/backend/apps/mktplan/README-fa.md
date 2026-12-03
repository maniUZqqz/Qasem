# برنامهٔ بازاریابی (mktplan)

> مسیر: `backend/apps/mktplan/` — این فایل را کسی که بخواهد این بخش را **بدونِ کمکِ Claude** بفهمد و تغییر بدهد می‌خواند. فهرستِ کاملِ فایل‌ها: `docs/FILES-fa.md`.

## این بخش چه می‌کند

برنامهٔ دوهفته‌ایِ بازاریابی برای هر فروشگاه (دو برنامه: `starter` = عمومی، `lines` = «خط‌های محصول» با `plan=lines` در API و `--plan lines` در فرمان): `planner.py` کارها را می‌چیند، `producers.py` برای هر نوعِ کار «کارِ واقعیِ بخشِ مربوط» را می‌سازد (محتوا، صندوق، ویدئو، موشن، گویندگی، شخصیتِ برند، UP3D)، `runner.py` وضعیت‌ها را همگام می‌کند و `facts.py` فقط از واقعیت‌های ثبت‌شدهٔ فروشگاه می‌خواند. گزارشِ ایرادِ آزمونِ کاربر (BugReport) و «راهنمای آزمونِ بخش‌ها» (`guide.py`) هم اینجاست.

## ساختارِ فایل‌ها

| فایل | کار |
|---|---|
| `ai.py` | پولیشِ متنِ پیش‌نویس‌ها با هوش مصنوعی — به ترتیبِ تنظیمِ مالک: اول گرهٔ پردازش (Ollama روی GPU)، بعد متیس. |
| `apps.py` | پیکربندیِ AppConfig این اپ در Django (اپ «mktplan»). |
| `clock.py` | تاریخ و ساعتِ برنامه (وقتِ تهران، تقویمِ شمسی). |
| `drafts.py` | پیش‌نویسِ متنی بدونِ هوش مصنوعی — فقط از واقعیت‌های فروشگاه (``facts.store_facts``) و قالب‌های بی‌ادعا. |
| `facts.py` | واقعیت‌های فروشگاه برای ساختِ برنامه — فقط از چیزهایی که خودِ فروشگاه در NM ثبت کرده. |
| `guide.py` | «راهنمای آزمونِ بخش‌ها» — برای هر بخشِ پنل، به بهترین ترتیب: کجاست، چه چیزی را بزنید، چه باید ببینید، چه چیزی منتظرِ سرورِ پردازش است. |
| `kinds.py` | نوع‌های کارِ برنامه و پیوندشان به بخش‌های پنل. |
| `lines.py` | برنامهٔ «خط‌های محصول»: برای هر خطِ اصلیِ کالا پوستر، ریلز، کپشنِ هشتگ‌دار و کاتالوگ (کلیدِ برنامه: `lines`؛ فقط از دادهٔ ثبت‌شدهٔ همان دسته). آمارِ هر خط (چند خانواده، چند کد) برای فروشگاهِ «سبک» (apps/site_import) شمارِ **واقعیِ سایت** است، نه شمارِ محصولِ شاخصِ آمده در NM. |
| `models.py` | برنامهٔ بازاریابیِ فروشگاه + گزارشِ ایرادِ آزمون. |
| `planner.py` | سازندهٔ «برنامهٔ بازاریابی» — یک برنامهٔ دو‌هفته‌ای عمومی برای هر فروشگاه. |
| `repair.py` | اصلاحِ محتوای ساخته‌شده با نسخهٔ قبلیِ سازنده (فقط دست‌نخورده‌ها؛ idempotent): قیمتِ «رایگان»ِ ساختگی ⇒ «استعلام قیمت»، شخصیتِ «مربی»ِ نابه‌جا، عددِ خط با آمارِ اعلام‌شدهٔ سایت، پیش‌نویس‌های تکراری، املای تلفظ. فرمان: `mktplan_repair`. |
| `producers.py` | تولیدکننده‌ها: برای هر نوعِ کارِ برنامه یک تابع که «کارِ واقعیِ آن بخش» را با همان سرویسِ آن بخش می‌سازد. |
| `refs.py` | پیوندِ کارِ برنامه به چیزهای ساخته‌شده در بخش‌های دیگرِ NM، و خواندنِ وضعیتِ زندهٔ آن‌ها. |
| `runner.py` | اجرای برنامه: ساختنِ کارها، همگام‌کردنِ وضعیت‌ها از روی چیزهای ساخته‌شده، و تیکِ پس‌زمینه. |
| `tasks.py` | کارهای پس‌زمینهٔ برنامهٔ بازاریابی (Celery). |
| `urls.py` | مسیرهای URLِ این اپ (به urls اصلی include می‌شود) (اپ «mktplan»). استفاده‌کننده‌ها: config/urls.py. |
| `views.py` | API برنامهٔ بازاریابی، راهنمای آزمون و گزارشِ ایراد. |

زیرپوشه‌ها:

- `management/` — 4 فایلِ پایتون

## مدل‌های دیتابیس

- `MarketingPlan` — طرحِ بازاریابیِ یک فروشگاه (کلید، نام، هدف، تاریخِ شروع، تعدادِ روز).
- `PlanItem` — یک کار در طرحِ بازاریابی (روز، ترتیب، نوع، بخش) که تولیدکننده‌ها آن را اجرا می‌کنند.
- `BugReport` — گزارشِ باگِ کاربر از یک بخشِ پنل (بخش، نشانیِ صفحه، یادداشت).

> تغییرِ مدل یعنی مهاجرت: `cd backend && ../venv/bin/python manage.py makemigrations <app>` سپس `migrate`؛ پیش از مهاجرتِ دیتابیسِ زنده نسخهٔ پشتیبان بگیرید.

## مسیرهای API/صفحه (از urlهای واقعیِ Django)

- `GET / POST /api/v1/stores/<int:store_id>/marketing-plan/` ⇐ PlanView
- `PATCH / POST /api/v1/stores/<int:store_id>/marketing-plan/items/<int:item_id>/` ⇐ ItemView
- `GET /api/v1/stores/<int:store_id>/test-guide/` ⇐ GuideView
- `GET / POST /api/v1/stores/<int:store_id>/bug-reports/` ⇐ BugReportsView
- `GET / POST /api/v1/bug-reports/` ⇐ BugReportsView
- `GET /api/v1/bug-reports/sections/` ⇐ BugSectionsView
- `PATCH /api/v1/bug-reports/<int:pk>/` ⇐ BugReportDetailView

## کارهای پس‌زمینه (Celery)

- تسک `run_plan_task` در `tasks.py`
- تسک `tick` در `tasks.py`
- زمان‌بندی (beat، config/settings.py): `apps.mktplan.tasks.tick` هر 600.0 ثانیه

## دستورهای manage.py

- `python manage.py bug_reports` — گزارش‌های ایرادی که مالک از پنل فرستاده را می‌خواند (برای رفعِ ایراد).
- `python manage.py marketing_plan_run` — «برنامهٔ بازاریابی» را برای یک فروشگاه می‌سازد و اجرا می‌کند (تکرارپذیر؛ چیزِ موجود دوباره ساخته نمی‌شود).
- `python manage.py mktplan_repair --store <شناسه> [--only prices,character,numbers,spoken,texts] [--respell "نام=املا"]` — محتوای ساخته‌شدهٔ برنامه‌ها را با سازنده‌های امروز اصلاح می‌کند (قیمتِ منتشرنشده «رایگان» نیست، شخصیتِ دیداری با حوزهٔ کار، عددِ خطِ محصول با آمارِ سایت، متنِ تکراری، املای تلفظ). فقط دست‌نخورده‌ها؛ اجرای دوباره بی‌اثر؛ چیزی منتشر یا فرستاده نمی‌شود.
- `python manage.py mktplan_guide_md` — سندِ «راهنمای آزمونِ بخش‌ها» را از ``apps/mktplan/guide.py`` می‌سازد.

## وابستگی به اپ‌های دیگر

از این اپ‌ها import می‌کند (تعدادِ importها): `campaigns` (10)، `design_studio` (10)، `brandchar` (9)، `compute` (8)، `ideabank` (7)، `ai` (6)، `common` (6)، `stores` (6)، `igtrends` (5)، `motion` (5)، `thumbs` (5)، `growth_engine` (4).

## آزمون‌ها

8 فایلِ آزمون: `testkit.py`، `tests_api.py`، `tests_fixes.py`، `tests_guide.py`، `tests_lines.py`، `tests_planner.py`، `tests_repair.py`، `tests_runner.py`.

اجرا:

```
cd backend && ../venv/bin/python -X utf8 manage.py test apps.mktplan --noinput
```

(روی سرور، کارهای سنگین با `flock -w 3600 /root/nm-heavy.lock <دستور>` پشتِ هم اجرا شوند.)

## اگر خواستید X را عوض کنید ⇐ این فایل‌ها

- **نوعِ کارِ تازه در برنامه** ⇐ kinds.py + producers.py + planner.py
- **متنِ پیش‌نویس** ⇐ drafts.py (فروشگاهِ چندخطی: موضوعِ هر زاویه از `facts.subjects` می‌چرخد)
- **قیمتِ منتشرنشده در کاتالوگ/ارائه** ⇐ producers.py (`apply_inquiry`) + `apps/products/pricing.py` + `apps/design_studio/products.py`
- **اصلاحِ محتوای قدیمی پس از رفعِ ایرادِ سازنده** ⇐ repair.py (+ فرمانِ mktplan_repair)
- **راهنمای آزمون** ⇐ guide.py (و دستورِ mktplan_guide_md)

## قراردادِ مستندسازی

هر فایل یک docstring ماژول (کارِ فایل، اجزای اصلی، چه کسی آن را صدا می‌زند) و هر کلاس/تابع یک docstring (کار، ورودی/خروجی، اثرِ جانبی) دارد. اگر کدی را عوض کردید، docstringِ همان تابع را هم به‌روز کنید. بررسیِ اینکه یک تغییرِ مستندسازی «فقط کامنت» بوده: `python tools/check_comments_only.py`.
