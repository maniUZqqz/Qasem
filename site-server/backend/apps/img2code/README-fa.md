# تصویر به کد (img2code)

> مسیر: `backend/apps/img2code/` — این فایل را کسی که بخواهد این بخش را **بدونِ کمکِ Claude** بفهمد و تغییر بدهد می‌خواند. فهرستِ کاملِ فایل‌ها: `docs/FILES-fa.md`.

## این بخش چه می‌کند

تبدیلِ عکس/نشانیِ یک صفحه به سندِ سایت‌ساز یا طراحیِ UI: یک `Conversion` ساخته می‌شود، کارِ سنگین در پردازهٔ جدا (`runner.py`) با سقفِ حافظه و زمان اجرا می‌شود، درختِ اجزا (`mapping.py`) به بلوک‌ها نگاشت می‌شود و سپس `sitedraft.py` (پیش‌نویسِ صفحه) یا `uidesign.py` (سندِ طراحی) آن را می‌سازد.

امنیت: `netguard.py` اجازه نمی‌دهد عکس‌گرفتن از صفحه به شبکهٔ داخلیِ سرور برسد (SSRF).

## ساختارِ فایل‌ها

| فایل | کار |
|---|---|
| `admin.py` | ادمینِ تبدیل‌های تصویر به کد (Conversion). |
| `apps.py` | پیکربندیِ AppConfig این اپ در Django (اپ «img2code»). |
| `mapping.py` | درختِ اجزای mv2code (tree_json) ⇒ سندهای سایت‌ساز (بلوک‌های «بخش»، «ستون‌ها»، «تیتر»، «متن»، «دکمه»، «تصویر»، «فرمِ تماس»…). |
| `models.py` | «تصویر به کد»: هر تبدیل یک ردیفِ ``Conversion`` است (تاریخچهٔ هر فروشگاه). فایل‌ها در ``<NM_DATA_DIR>/img2code/conv<id>/`` می‌مانند، نه در پوشهٔ وب؛ همه از راهِ APIِ… |
| `netguard.py` | محافظِ نشانی برای «عکس گرفتن از صفحه»: سرورِ ما نباید بتواند به شبکهٔ داخلی (Redis، پایگاه‌داده، پنل‌های محلی، متادیتای ابر) سر بزند. |
| `runner.py` | کارگرِ جدا برای «تصویر به کد»: هر کارِ سنگین در یک پردازهٔ خودش اجرا می‌شود (از services.py)، نه داخلِ worker ِ celery. |
| `selftest.py` | آزمونِ پذیرشِ «تصویر به کد» (بی‌پایگاه‌داده): یک صفحهٔ کوچکِ ساختگی از آغاز تا سندِ سایت‌ساز؛ هم‌ریشهٔ ``manage.py img2code_check`` و آزمونِ خودکارِ سرورِ پردازش… |
| `services.py` | «تصویر به کد»: ساختنِ تبدیل (بارگذاری یا نشانی)، اجرای پس‌زمینه با سقفِ حافظه و زمان، امتیازهای فارسی، فایل‌ها و حذف. |
| `sitedraft.py` | «ساختِ صفحه در سایت‌ساز»: درختِ اجزای یک تبدیل ⇒ **پیش‌نویسِ** صفحه (Page + Design) در یک پروژهٔ سایت‌ساز که به همین فروشگاه وصل است. |
| `tasks.py` | کارهای پس‌زمینهٔ «تصویر به کد»: اجرای یک تبدیل (یکی‌یکی؛ اگر قفل دست دیگری بود صبر در صف، بدونِ نگه‌داشتنِ نخِ worker) و رُفتن‌های دوره‌ای. |
| `uidesign.py` | «باز کردن در طراحیِ UI»: درختِ اجزای یک تبدیل ⇒ یک **سندِ طراحیِ UI/UX** در «استودیوی طراحی» (فریمِ دسکتاپ + گوشی) که همان‌جا ویرایش، با نمونهٔ کلیک‌پذیر دیده و در پایان… |
| `urls.py` | مسیرهای URLِ این اپ (به urls اصلی include می‌شود) (اپ «img2code»). استفاده‌کننده‌ها: config/urls.py. |
| `views.py` | API ِ «تصویر به کد» (پنل › ابزارها). |

زیرپوشه‌ها:

- `management/` — 2 فایلِ پایتون

## مدل‌های دیتابیس

- `Conversion` — یک کارِ تبدیلِ تصویر/صفحه به کد (منبع، حالت، وضعیت، پوشهٔ ورودی/خروجی).

> تغییرِ مدل یعنی مهاجرت: `cd backend && ../venv/bin/python manage.py makemigrations <app>` سپس `migrate`؛ پیش از مهاجرتِ دیتابیسِ زنده نسخهٔ پشتیبان بگیرید.

## مسیرهای API/صفحه (از urlهای واقعیِ Django)

- `GET / POST /api/v1/stores/<int:store_id>/image-to-code/` ⇐ OverviewView
- `DELETE / GET /api/v1/stores/<int:store_id>/image-to-code/<int:pk>/` ⇐ ItemView
- `POST /api/v1/stores/<int:store_id>/image-to-code/<int:pk>/cancel/` ⇐ CancelView
- `POST /api/v1/stores/<int:store_id>/image-to-code/<int:pk>/again/` ⇐ AgainView
- `GET /api/v1/stores/<int:store_id>/image-to-code/<int:pk>/code/` ⇐ CodeView
- `GET /api/v1/stores/<int:store_id>/image-to-code/<int:pk>/files/<str:name>` ⇐ FileView
- `GET /api/v1/stores/<int:store_id>/image-to-code/<int:pk>/site-targets/` ⇐ SiteTargetsView
- `POST /api/v1/stores/<int:store_id>/image-to-code/<int:pk>/site-draft/` ⇐ SiteDraftView
- `POST /api/v1/stores/<int:store_id>/image-to-code/<int:pk>/ui-design/` ⇐ UiDesignView

## کارهای پس‌زمینه (Celery)

- تسک `run_conversion` در `tasks.py`
- تسک `sweep` در `tasks.py`
- زمان‌بندی (beat، config/settings.py): `apps.img2code.tasks.sweep` هر 900.0 ثانیه

## دستورهای manage.py

- `python manage.py img2code_check` — آزمونِ پذیرشِ «تصویر به کد» روی همین سرور (بی‌پایگاه‌داده؛ فقط پوشهٔ موقت):
- `python manage.py img2code_demo` — نمونهٔ زنده با محصولِ مالک («چغر»، فروشگاهِ ۳۴): از یک صفحهٔ فرودِ واقعی عکس می‌گیرد، تبدیل می‌کند و **پیش‌نویسِ** صفحه را در سایت‌ساز (و، اگر استودیوی طراحی روشن است…

## وابستگی به اپ‌های دیگر

از این اپ‌ها import می‌کند (تعدادِ importها): `projects` (10)، `design_studio` (3)، `brandchar` (2)، `stores` (2)، `common` (1).

## آزمون‌ها

4 فایلِ آزمون: `tests_api.py`، `tests_browser.py`، `tests_chagher.py`، `tests_mapping.py`.

اجرا:

```
cd backend && ../venv/bin/python -X utf8 manage.py test apps.img2code --noinput
```

(روی سرور، کارهای سنگین با `flock -w 3600 /root/nm-heavy.lock <دستور>` پشتِ هم اجرا شوند.)

## اگر خواستید X را عوض کنید ⇐ این فایل‌ها

- **نگاشتِ اجزا به بلوک** ⇐ mapping.py
- **حدود منابع/صف** ⇐ services.py و tasks.py
- **خودآزمایی** ⇐ selftest.py و دستورهای img2code_check / img2code_demo

## قراردادِ مستندسازی

هر فایل یک docstring ماژول (کارِ فایل، اجزای اصلی، چه کسی آن را صدا می‌زند) و هر کلاس/تابع یک docstring (کار، ورودی/خروجی، اثرِ جانبی) دارد. اگر کدی را عوض کردید، docstringِ همان تابع را هم به‌روز کنید. بررسیِ اینکه یک تغییرِ مستندسازی «فقط کامنت» بوده: `python tools/check_comments_only.py`.
