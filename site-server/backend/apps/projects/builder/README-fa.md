# سایت‌سازِ دیداری (builder)

> مسیر: `backend/apps/projects/builder/` — این فایل را کسی که بخواهد این بخش را **بدونِ کمکِ Claude** بفهمد و تغییر بدهد می‌خواند. فهرستِ کاملِ فایل‌ها: `docs/FILES-fa.md`.

## این بخش چه می‌کند

موتورِ بلوک‌ها: سند (JSON) ⇒ پاک‌سازی (`clean.py`) ⇒ رندر (`render.py`) ⇒ HTML + CSS؛ فهرستِ بلوک‌ها در `catalog.py`، سبک‌ها در `styles/`، قطعه‌های آماده در `components/`، واردکنندهٔ HTML در `importer.py`، پیش‌نویس/انتشار در `publish.py`.

قطعه‌های 21st.dev: `c21_crawl.py` (خزش مؤدبانه) ⇒ `c21_convert.py` (React/Tailwind ⇒ قطعهٔ امن) ⇒ `c21_pipeline.py` ⇒ `c21_embed.py` (بلوکِ c21).

## ساختارِ فایل‌ها

| فایل | کار |
|---|---|
| `ai_context.py` | آنچه در «حالتِ AI» به مدل می‌رسد: سبکِ انتخاب‌شده (توکن‌ها) + چند قطعهٔ کم‌وبیش مرتبط به‌عنوان آجر — نه کلِ کتابخانه. |
| `api.py` | APIِ ویرایشگرِ دیداری — زیرِ /api/v1/studio/projects/<slug>/builder/… |
| `blocks_css.py` | CSSِ پایهٔ بلوک‌ها؛ در پروژهٔ تولیدشده می‌شود static/css/blocks.css و بی‌جاوااسکریپت کار می‌کند. |
| `c21_contrast.py` | خوانایی قطعه‌های 21st.dev روی پوسته‌های روشن و تیره («جزیرهٔ رنگ»). |
| `c21_convert.py` | تبدیلِ قطعهٔ React/Tailwind به «قطعهٔ جاسازی‌شدهٔ امنِ» سایت‌ساز (HTML ساکن + CSSِ محدود به خودش + شکاف‌های متن/تصویر/پیوند). |
| `c21_crawl.py` | خزندهٔ مؤدبِ 21st.dev: کلِ فهرستِ عمومی (نقشهٔ سایت)، جزئیاتِ هر قطعه (مجوز، برچسب، وابستگی، کتابخانه)، صفحهٔ کتابخانه‌ها (مخزنِ GitHub) و تصویرِ پیش‌نمایش. قابلِ… |
| `c21_embed.py` | بلوکِ «قطعهٔ 21st» (نوعِ ``c21``): یک قطعهٔ تبدیل‌شده (c21_convert) در صفحه؛ رندر، CSS، پیش‌نمایش، پیشنهاد برای AI. |
| `c21_net.py` | اتصالِ پایدار به 21st.dev از اینترنتِ ایران (خزندهٔ c21_crawl). |
| `c21_node.py` | خزشِ 21st.dev روی سرورِ گرافیکی (کارِ ``crawl21.run``) — راهِ جایگزین وقتی سرورِ سایت نمی‌تواند (مسدود شد، یا صفحه نیازِ مرورگرِ واقعی دارد). |
| `c21_pipeline.py` | از کاتالوگِ خزیده‌شده تا قطعهٔ قابلِ درج: برای هر کتابخانه‌ای که مخزنِ عمومیِ GitHub دارد (و مجوزش آزاد است)، قطعه‌های با مجوزِ آزادِ 21st.dev را پیدا می‌کند، «نمونهٔ… |
| `c21_rtl.py` | سنجشِ راست‌به‌چپ و موبایلِ قطعه‌های تبدیل‌شده در مرورگرِ واقعی (Chromium بی‌سر) — ``deploy/c21/rtl_check.py``. |
| `c21_runtime.py` | رانتایمِ کوچکِ «تعامل» برای قطعه‌های 21st (دورِ ۵، ۱۱/۱۸). |
| `c21_source.py` | منبعِ کدِ قطعه‌های 21st.dev — فقط راه‌های روا: |
| `c21_translate.py` | فارسی‌کردنِ متن‌های نمونهٔ قطعه‌های 21st.dev (همه انگلیسی‌اند؛ بازبینیِ ۱۱/۱۷: «all text is English»). |
| `c21st.py` | کاتالوگِ 21st.dev برای سایت‌ساز: خزیدنِ فهرستِ عمومی (نه کد)، جست‌وجو، «الهام برای AI»، و گرفتنِ کد فقط با کلیدِ API ِ خودِ مالک. |
| `canvas.py` | ساختِ پیش‌نمایشِ بوم با همان رندرکننده. |
| `canvas_tags.py` | جایگزینِ بی‌خطرِ چند تگ برای بوم: روی بوم نشانی‌های پروژه وجود ندارند. |
| `catalog.py` | فهرستِ بلوک‌ها و تنظیماتشان — تنها منبعِ حقیقت. بلوکِ `model3d` («مدل سه‌بعدی»): iframe ِ تنبل به نمایشگرِ عمومیِ `apps.product3d` (پیوند با `render.model3d_embed` امن می‌شود). |
| `chagher_draft.py` | پیش‌نویسِ صفحهٔ فرودِ «چغر» با سبکِ طراحی و قطعه‌های آماده — بررسیِ واقعیِ کیفیتِ سایت‌ساز با محصولِ خودِ مالک. |
| `clean.py` | پاک‌سازیِ سندِ بلوک‌ها: چیزی که از مرورگر می‌آید هرگز مستقیم به خروجی نمی‌رسد. |
| `fonts_extra.py` | قلم‌های فارسی‌پذیرِ افزوده (همه OFL از fontsource؛ پ چ ژ گ ک ی و رقم‌های فارسی در فایلِ هر قلم هست و آزمون با fontTools می‌سنجد). |
| `genhook.py` | نقطه‌های اتصال به موتورِ تولید. |
| `icons.py` | نمادهای خطیِ درون‌خطی (SVG) — بی‌وابستگی به CDN یا فونتِ نمادین؛ هم در پنل و هم در خروجی. |
| `importer.py` | HTML ⇐⇒ بلوک‌ها: هر چیزی که شناخته نشود «کدِ سفارشی» می‌شود؛ هیچ‌وقت حذف نمی‌شود. |
| `media.py` | کتابخانهٔ رسانهٔ هر پروژه. |
| `nb_filters.py` | عدد و تاریخِ فارسی در بلوک‌های پویا — ساختهٔ استودیو؛ دستی ویرایش نکن. |
| `placeholders.py` | «هنوز نمونه است» — جاهایی از سایت که پیش از انتشار روی اینترنت باید با چیزِ واقعی عوض شوند. |
| `publish.py` | پیش‌نویس، انتشار، نسخه‌ها و هم‌زمانی با AI/کد. |
| `render.py` | تنها رندرکنندهٔ بلوک‌ها: سند ⇐ HTML (قالبِ جنگو) + CSS. |
| `safe_edit.py` | ویرایشِ متن و عکسِ قالب‌های کدی (پروژهٔ واردشده و قالبِ ویوهای CRUD) بی‌دست‌زدن به تگ‌های قالب. |
| `starters.py` | صفحه‌های آمادهٔ فارسی برای شروع + سربرگ و پابرگِ پیش‌فرض. |
| `theme.py` | پوستهٔ سایت: رنگ‌ها، فونت‌ها، شکلِ دکمه — یک رنگ را عوض کن، کلِ سایت عوض می‌شود. |
| `variants.py` | چیدمانِ بخش‌ها (section variants): هر بلوکِ آماده می‌تواند چند چیدمانِ دیگر هم داشته باشد. |

زیرپوشه‌ها:

- `components/` — 11 فایلِ پایتون
- `styles/` — 11 فایلِ پایتون

## مسیرهای API/صفحه (از urlهای واقعیِ Django)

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
- `/api/v1/studio/builder-fonts/<str:name>` ⇐ public_font

## وابستگی به اپ‌های دیگر

از این اپ‌ها import می‌کند (تعدادِ importها): `projects` (23)، `code_generation` (4)، `compute` (4)، `ai_engine` (4).

## آزمون‌ها

## اگر خواستید X را عوض کنید ⇐ این فایل‌ها

- **ظاهرِ همهٔ بلوک‌ها** ⇐ blocks_css.py و styles/css.py
- **متنِ آمادهٔ صفحه‌های شروع** ⇐ starters.py
- **مدیریتِ رسانه** ⇐ media.py
- **ویرایشِ امنِ متن/عکسِ قالب‌های کدی** ⇐ safe_edit.py

## قراردادِ مستندسازی

هر فایل یک docstring ماژول (کارِ فایل، اجزای اصلی، چه کسی آن را صدا می‌زند) و هر کلاس/تابع یک docstring (کار، ورودی/خروجی، اثرِ جانبی) دارد. اگر کدی را عوض کردید، docstringِ همان تابع را هم به‌روز کنید. بررسیِ اینکه یک تغییرِ مستندسازی «فقط کامنت» بوده: `python tools/check_comments_only.py`.
