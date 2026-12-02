# سایت‌ساز و استودیوی پروژه (projects)

> مسیر: `backend/apps/projects/` — این فایل را کسی که بخواهد این بخش را **بدونِ کمکِ Claude** بفهمد و تغییر بدهد می‌خواند. فهرستِ کاملِ فایل‌ها: `docs/FILES-fa.md`.

## این بخش چه می‌کند

این اپ دو کار اصلی دارد: (۱) «استودیو»: تعریفِ ساختاریافتهٔ یک پروژهٔ Django (اپ‌ها، مدل‌ها، فیلدها، viewها، صفحه‌ها) که موتورِ `apps.code_generation` از روی آن کد می‌سازد؛ (۲) «سایت‌ساز» (`builder/`): ویرایشگرِ دیداریِ صفحه‌ها با بلوک، سبک (style)، قطعهٔ آماده و رندر به HTML/CSS.

انتشارِ واقعیِ سایت روی اینترنت (نسخه‌سازی، nginx، systemd، certbot، بازگشتِ خودکار) در `hosting/` است. کتابخانهٔ قطعه‌های 21st.dev (خزش ⇒ تبدیل ⇒ بررسیِ راست‌به‌چپ) در `builder/c21_*.py` و دستورهای `c21_*` است.

قاعدهٔ مهم: هیچ تغییری مستقیم روی فایل‌های پروژهٔ تولیدشده نوشته نمی‌شود؛ کاربر «تعریف» را عوض می‌کند و سپس «تولیدِ کد» را می‌زند (متادیتا و سورس هرگز از هم جدا نمی‌افتند).

## ساختارِ فایل‌ها

| فایل | کار |
|---|---|
| `admin.py` | تنظیمِ پنلِ ادمینِ Django برای مدل‌های این اپ (اپ «projects»). |
| `api.py` | APIِ JSONِ استودیو (زیرِ /api/v1/studio/) — همان منطقِ رابطِ HTML ِ قدیمی، بی‌قالب. |
| `api_urls.py` | همهٔ نشانی‌های APIِ استودیو — در config/urls.py با `path("api/v1/studio/", include("apps.projects.api_urls"))` سوار می‌شود. رابطِ گرافیکی صفحه‌های پنلِ React است… |
| `apps.py` | پیکربندیِ AppConfig این اپ در Django (اپ «projects»). |
| `c21_api.py` | API ِ قطعه‌های 21st در سایت‌ساز (فقط مدیر): پیش‌نمایشِ تصویری، پیش‌نمایشِ زنده با پوستهٔ پروژه، گرفتنِ بلوکِ آمادهٔ درج، و فرمانِ تبدیل. |
| `c21st_api.py` | API ِ کاتالوگِ 21st.dev (فقط مدیر): جست‌وجو، وضعیتِ خزش، شروعِ خزش، کلیدِ API ِ مالک و گرفتنِ کدِ یک قطعه. |
| `design_sources_api.py` | API ِ «منبع‌های طراحی» (فقط مدیر): کلِ دادهٔ ui-ux-pro-max با جست‌وجو، توکن‌های سبک‌ها، و رهنمودهایی که به هوشِ مصنوعی می‌رسد. |
| `helpers.py` | منطقِ مشترکِ APIِ استودیو. |
| `models.py` | مدل‌های استودیو — «تعریفِ ساختاریافته»ای که موتورِ تولید از رویش کد می‌سازد. |
| `tasks.py` | کارهای پس‌زمینهٔ انتشارِ سایت. |
| `validators.py` | وارسیِ ورودی‌های فرم‌های گرافیکی — تا هیچ فرمی کدِ خراب نسازد. |

زیرپوشه‌ها:

- `browser_checks/` — 7 فایلِ پایتون
- `builder/` — 55 فایلِ پایتون
- `hosting/` — 4 فایلِ پایتون
- `management/` — 6 فایلِ پایتون
- `tests_data/` — 0 فایلِ پایتون

## مدل‌های دیتابیس

- `Project` — یک پروژهٔ جنگو — ساختهٔ استودیو یا واردشده.
- `App` — یک اپِ جنگو داخلِ پروژه.
- `Model` — یک مدلِ جنگو داخلِ یک اپ.
- `Field` — یک فیلدِ مدل — همان چیزی که کاربر گرافیکی می‌سازد.
- `View` — یک ویو — استاندارد (فهرست/جزئیات/ساخت/ویرایش/حذف/قالب) یا دستی.
- `Route` — یک خطِ urlpatterns — در اپ (urls.py همان اپ) یا در ریشه (config/urls.py).
- `Page` — یک صفحهٔ فرانت — معماریِ سه‌بخشی (هدر/بدنه/فوتر) از idea.md §۶.
- `SharedPart` — هدر و فوترِ مشترکِ پروژه — عمداً جدا از صفحه‌ها.
- `Design` — سندِ بلوک‌های ویرایشگرِ دیداری برای یک صفحه یا سربرگ/پابرگ.
- `DesignVersion` — نسخه‌های قبلیِ یک طراحی: هر انتشار و هر پیش‌نویسی که قرار بود روی آن نوشته شود.
- `SiteTheme` — پوسته و منوی سایت. `active` یعنی این پروژه از ویرایشگرِ دیداری منتشر کرده؛ تا پیش از آن خروجی دست نمی‌خورد.
- `MediaAsset` — یک فایل در کتابخانهٔ رسانهٔ پروژه؛ خودِ فایل در static/site-media ِ همان پروژه است.
- `SavedSection` — بخشی که کاربر برای استفادهٔ دوباره ذخیره کرده.
- `BuildLog` — هر بار تولیدِ کد یک ردیف — تا معلوم باشد چه وقت چه چیزی نوشته شد.
- `PublishedSite` — سایتی که واقعاً روی اینترنت است (یا بوده). کد در releases/، داده در shared/؛ hosting/publisher.py
- `SiteRelease` — یک انتشارِ سایتِ میزبانی‌شده (شناسهٔ انتشار، وضعیت، کاربر، یادداشت، نسخهٔ پشتیبانِ دیتابیس).
- `SiteJob` — یک کارِ پس‌زمینه با پیشرفتِ قابلِ دیدن در پنل.

> تغییرِ مدل یعنی مهاجرت: `cd backend && ../venv/bin/python manage.py makemigrations <app>` سپس `migrate`؛ پیش از مهاجرتِ دیتابیسِ زنده نسخهٔ پشتیبان بگیرید.

## مسیرهای API/صفحه (از urlهای واقعیِ Django)

- `GET / POST /api/v1/studio/projects/` ⇐ project_list
- `DELETE / GET /api/v1/studio/projects/<slug:slug>/` ⇐ project_detail
- `GET / POST / PUT /api/v1/studio/projects/<slug:slug>/settings/` ⇐ project_settings
- `POST /api/v1/studio/projects/<slug:slug>/build/` ⇐ do_build
- `POST /api/v1/studio/projects/<slug:slug>/migrate/` ⇐ do_migrate
- `GET /api/v1/studio/projects/<slug:slug>/export/` ⇐ do_export
- `GET /api/v1/studio/projects/<slug:slug>/backend/` ⇐ backend_studio
- `POST /api/v1/studio/projects/<slug:slug>/apps/` ⇐ app_add
- `DELETE / GET / POST / PUT /api/v1/studio/projects/<slug:slug>/apps/<int:pk>/` ⇐ app_detail
- `POST /api/v1/studio/projects/<slug:slug>/models/` ⇐ model_add
- `DELETE / GET / POST / PUT /api/v1/studio/projects/<slug:slug>/models/<int:pk>/` ⇐ model_detail
- `POST /api/v1/studio/projects/<slug:slug>/models/<int:pk>/crud/` ⇐ model_crud
- `POST /api/v1/studio/projects/<slug:slug>/fields/` ⇐ field_add
- `DELETE / GET / POST / PUT /api/v1/studio/projects/<slug:slug>/fields/<int:pk>/` ⇐ field_detail
- `POST /api/v1/studio/projects/<slug:slug>/fields/<int:pk>/move/` ⇐ field_move
- `POST /api/v1/studio/projects/<slug:slug>/views/` ⇐ view_add
- `DELETE / GET / POST / PUT /api/v1/studio/projects/<slug:slug>/views/<int:pk>/` ⇐ view_detail
- `POST /api/v1/studio/projects/<slug:slug>/views/<int:pk>/reset/` ⇐ view_reset
- `GET / POST /api/v1/studio/projects/<slug:slug>/routes/` ⇐ routes_page
- `DELETE / GET / POST / PUT /api/v1/studio/projects/<slug:slug>/routes/<int:pk>/` ⇐ route_detail
- `GET /api/v1/studio/projects/<slug:slug>/frontend/` ⇐ frontend_studio
- `POST /api/v1/studio/projects/<slug:slug>/pages/` ⇐ page_add
- `DELETE / GET / POST / PUT /api/v1/studio/projects/<slug:slug>/pages/<int:pk>/` ⇐ page_detail
- `GET / POST / PUT /api/v1/studio/projects/<slug:slug>/shared/<str:kind>/` ⇐ shared_detail
- `GET /api/v1/studio/projects/<slug:slug>/hosting/` ⇐ status
- `POST /api/v1/studio/projects/<slug:slug>/hosting/publish/` ⇐ do_publish
- `POST /api/v1/studio/projects/<slug:slug>/hosting/stop/` ⇐ view
- `POST /api/v1/studio/projects/<slug:slug>/hosting/start/` ⇐ view
- `POST /api/v1/studio/projects/<slug:slug>/hosting/rollback/` ⇐ view
- `POST /api/v1/studio/projects/<slug:slug>/hosting/unpublish/` ⇐ view
- `POST /api/v1/studio/projects/<slug:slug>/hosting/purge/` ⇐ do_purge
- `POST /api/v1/studio/projects/<slug:slug>/hosting/reset-admin/` ⇐ view
- `DELETE / POST /api/v1/studio/projects/<slug:slug>/hosting/domain/` ⇐ domain
- `POST /api/v1/studio/projects/<slug:slug>/hosting/domain/check/` ⇐ domain_check
- `GET / POST /api/v1/studio/projects/<slug:slug>/hosting/messages/` ⇐ messages
- `GET /api/v1/studio/projects/<slug:slug>/builder/catalog/` ⇐ catalog
- `GET /api/v1/studio/projects/<slug:slug>/builder/bootstrap/` ⇐ bootstrap
- `POST / PUT /api/v1/studio/projects/<slug:slug>/builder/design/` ⇐ design_save
- `POST /api/v1/studio/projects/<slug:slug>/builder/render/` ⇐ render_canvas
- `POST /api/v1/studio/projects/<slug:slug>/builder/publish/` ⇐ publish
- `POST /api/v1/studio/projects/<slug:slug>/builder/check/` ⇐ check_publish
- `GET / POST /api/v1/studio/projects/<slug:slug>/builder/versions/<int:pk>/` ⇐ version_detail
- `POST /api/v1/studio/projects/<slug:slug>/builder/pages/` ⇐ page_create
- `POST /api/v1/studio/projects/<slug:slug>/builder/pages/<int:pk>/starter/` ⇐ page_starter
- `POST / PUT /api/v1/studio/projects/<slug:slug>/builder/pages/<int:pk>/meta/` ⇐ page_meta
- `POST /api/v1/studio/projects/<slug:slug>/builder/pages/<int:pk>/roundtrip-check/` ⇐ roundtrip_check
- `POST /api/v1/studio/projects/<slug:slug>/builder/shared/<str:kind>/roundtrip-check/` ⇐ shared_roundtrip_check
- `POST /api/v1/studio/projects/<slug:slug>/quick-edit/upload/` ⇐ quick_upload
- `GET / POST /api/v1/studio/projects/<slug:slug>/quick-edit/<str:kind>/<int:pk>/` ⇐ quick_edit
- `GET / POST / PUT /api/v1/studio/projects/<slug:slug>/builder/theme/` ⇐ theme_detail
- `POST /api/v1/studio/projects/<slug:slug>/builder/style/apply/` ⇐ style_apply
- `GET /api/v1/studio/projects/<slug:slug>/builder/components/<str:key>/preview/` ⇐ component_preview
- `POST /api/v1/studio/projects/<slug:slug>/builder/ai-context/` ⇐ ai_context_preview
- `GET / POST /api/v1/studio/projects/<slug:slug>/builder/media/` ⇐ media_list
- `DELETE / POST / PUT /api/v1/studio/projects/<slug:slug>/builder/media/<int:pk>/` ⇐ media_detail
- `GET / POST /api/v1/studio/projects/<slug:slug>/builder/sections/` ⇐ section_list
- `DELETE / GET /api/v1/studio/projects/<slug:slug>/builder/sections/<int:pk>/` ⇐ section_detail
- `POST /api/v1/studio/projects/<slug:slug>/builder/models/<int:pk>/seed/` ⇐ model_seed
- `/api/v1/studio/builder-media/<slug:slug>/u/<path:rel>` ⇐ public_user_media
- `/api/v1/studio/builder-media/<slug:slug>/<str:name>` ⇐ public_media
- … و 25 مسیرِ دیگر (برای فهرستِ کامل: `/api/schema/` یا `manage.py show_urls`)

## کارهای پس‌زمینه (Celery)

- تسک `run_site_job` در `tasks.py`
- تسک `published_sites_daily` در `tasks.py`
- تسک `c21st_refresh` در `tasks.py`
- تسک `c21_node_collect` در `tasks.py`
- تسک `c21_convert` در `tasks.py`
- زمان‌بندی (beat، config/settings.py): `apps.projects.tasks.c21st_refresh` هر 21600.0 ثانیه
- زمان‌بندی (beat، config/settings.py): `apps.projects.tasks.c21_convert` هر 21600.0 ثانیه
- زمان‌بندی (beat، config/settings.py): `apps.projects.tasks.c21_node_collect` هر 600.0 ثانیه
- زمان‌بندی (beat، config/settings.py): `apps.projects.tasks.published_sites_daily` هر 86400.0 ثانیه

## دستورهای manage.py

- `python manage.py c21_crawl` — خزشِ مؤدبانهٔ 21st.dev تا تمام شدن (یا تا سقفِ زمان)؛ قابلِ ازسرگیری.
- `python manage.py c21_pipeline` — تبدیلِ قطعه‌های 21st.dev به «قطعهٔ قابلِ درج» (نوبتی؛ قابلِ ازسرگیری).
- `python manage.py c21_recheck` — سنجشِ دوبارهٔ همهٔ قطعه‌های تبدیل‌شده در مرورگر (RTL، «خالیِ ایستا»، خوانایی روی پوستهٔ روشن/تیره، رویِ‌هم‌افتادگی، «بی‌متن»).
- `python manage.py c21_reconvert` — قطعه‌های 21st.dev که پیش‌تر تبدیل شده‌اند را با مبدّلِ تازه دوباره می‌سازد (از همان commit ِ ذخیره‌شده) و در مرورگر می‌سنجد.
- `python manage.py chagher_landing_draft` — ساختِ پروژهٔ پیش‌نویسِ «صفحهٔ فرودِ چغر» در سایت‌ساز (فقط پیش‌نویس؛ منتشر نمی‌شود).
- `python manage.py refresh_chagher_draft` — پیش‌نویس‌های ساخته‌شدهٔ «صفحهٔ فرودِ چغر» را به آخرین طرح می‌رساند: لوگو در سربرگ و پابرگ، نمادهای درست، بی‌پیوندِ «#»، جای تصویرِ بالای صفحه.

## وابستگی به اپ‌های دیگر

از این اپ‌ها import می‌کند (تعدادِ importها): `code_generation` (8)، `ai_engine` (6)، `compute` (5)، `project_importer` (2).

## آزمون‌ها

14 فایلِ آزمون: `tests_builder.py`، `tests_c21fix.py`، `tests_c21r3.py`، `tests_c21r4.py`، `tests_c21r5.py`، `tests_c21st.py`، `tests_c21x.py`، `tests_chagher_draft.py`، `tests_hosting.py`، `tests_placeholders.py`، `tests_style_layout.py`، `tests_styles.py` (+2).

اجرا:

```
cd backend && ../venv/bin/python -X utf8 manage.py test apps.projects --noinput
```

(روی سرور، کارهای سنگین با `flock -w 3600 /root/nm-heavy.lock <دستور>` پشتِ هم اجرا شوند.)

## اگر خواستید X را عوض کنید ⇐ این فایل‌ها

- **یک بلوکِ تازه به سایت‌ساز اضافه کنم** ⇐ builder/catalog.py (تعریف و تنظیمات) + builder/render.py (رندر) + builder/clean.py (اعتبارسنجی/پاک‌سازی ورودی)
- **یک سبکِ طراحی یا پالت را عوض کنم** ⇐ builder/styles/data.py (توکن‌ها)، builder/styles/css.py (CSS)، builder/theme.py (پوسته)
- **یک قطعهٔ آماده اضافه کنم** ⇐ builder/components/lib_*.py + builder/components/provenance.py (مبدأ و مجوز) + builder/components/spec.py
- **APIِ استودیو (پروژه/اپ/مدل/فیلد/view) را عوض کنم** ⇐ api.py، api_urls.py، helpers.py و validators.py
- **انتشار روی اینترنت/دامنه را عوض کنم** ⇐ hosting/publisher.py، hosting/sysops.py، hosting/domains.py، hosting/api.py
- **کتابخانهٔ 21st.dev** ⇐ builder/c21_crawl.py، c21_convert.py، c21_pipeline.py، c21_rtl.py و دستورهای management/commands/c21_*.py

## قراردادِ مستندسازی

هر فایل یک docstring ماژول (کارِ فایل، اجزای اصلی، چه کسی آن را صدا می‌زند) و هر کلاس/تابع یک docstring (کار، ورودی/خروجی، اثرِ جانبی) دارد. اگر کدی را عوض کردید، docstringِ همان تابع را هم به‌روز کنید. بررسیِ اینکه یک تغییرِ مستندسازی «فقط کامنت» بوده: `python tools/check_comments_only.py`.
