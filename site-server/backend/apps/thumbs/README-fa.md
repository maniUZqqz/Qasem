# اپِ تامنیل‌ساز (thumbs)

> راهنمای توسعه‌دهنده (فارسی). مسیر: `backend/apps/thumbs/`. این فایل را هر کسی که اپ را تغییر می‌دهد باید به‌روز نگه دارد؛ بخشِ «نقشهٔ فایل‌ها»، مدل‌ها، مسیرها و تسک‌ها از روی کد ساخته شده‌اند.

## این اپ چه می‌کند

ساختِ تامنیل و کاورِ تبلیغاتی (پنل › فروشگاه › محتوا) **بدونِ مرورگر**، با Pillow: مشخصات (`spec`) ⇒ تصویرِ لایه‌ایِ نهایی (`render.py`).
- ایده‌پردازی: «موضوع یا محصول» ⇒ عنوان‌های قلاب‌دار + مفهومِ تصویری (`ideation.py`، `hooks.py`، `archetypes.py`، `references.py`).
- طراحی: سبک‌ها (`styles.py`)، پالت (`palette.py`)، متنِ فارسی (`typo.py`، `phrases.py`)، شکل‌ها و تکه‌های تصویری (`shapes.py`، `primitives.py`)، اندازه‌ها و حاشیهٔ امنِ هر پلتفرم (`formats.py`).
- پس‌زمینهٔ هوش مصنوعی (FLUX روی گره — `aibg.py`) و برشِ سوژه (`cutout.py`)؛ تامنیلِ منتظرِ تصویر را تسکِ `tasks.py` پیگیری می‌کند.
- «سریِ هم‌شکل»: از یک کاور، برای هر عنوان یک کاور با همان طرح و شمارهٔ قسمت (`services.series`؛ `POST items/<id>/series/`).
- منطقِ اصلی: `services.py`؛ API زیرِ `stores/<id>/thumbnails/` در `views.py`.

## نقشهٔ فایل‌ها

- `admin.py` — ثبتِ مدل‌های اپِ «thumbs» در ادمینِ جنگو (/admin/): Thumbnail، IdeaSet.
- `aibg.py` — پس‌زمینهٔ هوش مصنوعی برای تامنیل: FLUX روی کارتِ گرافیکِ سرورِ پردازش (ComfyUI)، از همان مسیرِ «پرکردنِ هوشمند».
- `apps.py` — پیکربندیِ اپِ Django «thumbs»: نام، برچسب و (در صورتِ وجود) کارهای هنگامِ بالا آمدنِ اپ.
- `archetypes.py` — «مودبرد»: الگوهای رایجِ چیدمان در تامنیل‌های پربازدید، پوسترِ فیلم و تخته‌های پینترست — به‌صورتِ توضیحِ گزیده.
- `cutout.py` — بُرشِ سوژه (حذفِ پس‌زمینه) برای تامنیل — از همان ابزارهای ادیتورِ عکس، بدونِ مدلِ تازه.
- `fixtures.py` — تصویرهای ساختگیِ برداری برای پیش‌نمایشِ سبک‌ها و آزمون (هیچ عکسِ آدمِ واقعی یا داده‌ای از کسی در کار نیست).
- `formats.py` — اندازه‌ها و «حاشیهٔ امن» هر پلتفرم برای تامنیل‌ساز.
- `hooks.py` — فرمول‌های آمادهٔ «قلاب» (عنوانِ تامنیل) و مفهومِ تصویری — بخشِ بدونِ هوش مصنوعیِ ایده‌پردازی.
- `ideation.py` — ایده‌پردازیِ تامنیل: «موضوع یا محصول» ⇒ عنوان‌های قلاب‌دار + مفهومِ تصویری + سبکِ پیشنهادی + دستورِ پس‌زمینه.
- `models.py` — تامنیل‌ساز (پنل › فروشگاه › محتوا): تامنیل‌ها و کاورهای ساخته‌شده + تاریخچهٔ ایده‌ها.
- `palette.py` — پالتِ رنگیِ هر طراحی: از رنگ‌های برندِ فروشگاه + «حالِ‌وهوا»ی سبک.
- `phrases.py` — ابزارِ کوتاه‌کردنِ هوشمندِ عبارت‌های فارسی برای عنوان و زیرعنوانِ تامنیل (بدونِ هوش مصنوعی).
- `primitives.py` — تکه‌های تصویریِ سطحِ پایین: گرادیان، پرتو، هاف‌تون، سایه، حاشیهٔ استیکری، ترکیبِ لایه‌ها.
- `references.py` — «مرجع» برای ایده‌پردازیِ تامنیل: یک تصویرِ نمونه (پینِ پینترست، پوسترِ فیلم، یا هر عکسی که شما می‌پسندید) ⇒ رنگ، حال‌وهوا، چیدمان ⇒ ایده‌هایی که با همان حس ساخته می‌شوند.
- `render.py` — موتورِ ساختِ تامنیل: مشخصات (spec) ⇒ تصویرِ لایه‌ایِ نهایی با Pillow (بدونِ مرورگر، بدونِ Django).
- `selftest.py` — خودآزمونِ بخشِ «پس‌زمینهٔ هوش مصنوعی» ِ تامنیل‌ساز روی سرورِ پردازش.
- `services.py` — منطقِ تامنیل‌ساز: ورودی‌ها از فروشگاه ⇒ ساخت (پیش‌نمایش/کامل/نسخه‌های A-B) ⇒ ذخیره، تاریخچه، دانلود، ادیتور عکس.
- `shapes.py` — شکل‌های تزئینیِ تامنیل: فلش، انفجارِ نشان، خطِ زیرِ کلمه، حلقه، کنفتی، چسب‌نواری، آیکنِ فهرست…
- `styles.py` — سبک‌های تامنیل و پوستر — هر کدام یک ترکیبِ لایه‌ایِ واقعی (پس‌زمینه، سوژهٔ بریده، عنوان با حاشیه و سایه، تزئین، نشان، لوگو).
- `tasks.py` — کارِ Celery ِ تامنیل‌ساز: تامنیلِ منتظرِ «پس‌زمینهٔ هوش مصنوعی» را تا رسیدنِ تصویر پیگیری می‌کند (بدونِ باز بودنِ پنل).
- `typo.py` — متنِ فارسیِ تامنیل: چیدمان، جاگیریِ خودکار، حاشیه/سایه/درخشش/برجسته و کلمهٔ پررنگ‌شده.
- `urls.py` — مسیرهای HTTP اپِ «thumbs» (پیشوند: /api/v1/): 22 مسیر؛ هر مسیر به یک نما در views.py وصل است.
- `views.py` — تامنیل‌ساز — API پنل (همه زیرِ ``stores/<id>/thumbnails/``).

**پوشهٔ `management/commands/`**

- `thumbs_demo.py` — «تامنیل‌ساز» را با رنگ‌ها و لوگوی واقعیِ یک فروشگاه امتحان می‌کند (فقط می‌خواند؛ هیچ ردیفی در دیتابیس نمی‌سازد).
- `thumbs_selftest.py` — خودآزمونِ «پس‌زمینهٔ هوش مصنوعی» روی سرورِ پردازش.

## مدل‌های دیتابیس

- `Thumbnail` (`models.py`) — فیلدها: `store`، `created_by`، `title`، `format`، `style`، `batch`، `variant`، `variant_note`، `state`، `spec`، `files`، `width` …
- `IdeaSet` (`models.py`) — فیلدها: `store`، `created_by`، `product`، `topic`، `format`، `via`، `result`

تغییرِ فیلد یا مدلِ تازه ⇒ در پوشهٔ `backend/`: `../venv/bin/python manage.py makemigrations thumbs` و سپس `migrate` (روی سرورِ زنده فقط از راهِ پروتکلِ استقرار؛ پیش از migrate از دیتابیس با sqlite3 backup نسخه بگیرید).

## مسیرهای API

- `/api/v1/stores/<int:store_id>/thumbnails/` ⇒ `OverviewView` (GET) در `views.py`
- `/api/v1/stores/<int:store_id>/thumbnails/styles/<str:key>/sample.jpg` ⇒ `StyleSampleView` (GET) در `views.py`
- `/api/v1/stores/<int:store_id>/thumbnails/moodboard/` ⇒ `MoodboardView` (GET) در `views.py`
- `/api/v1/stores/<int:store_id>/thumbnails/ideas/` ⇒ `IdeasView` (POST) در `views.py`
- `/api/v1/stores/<int:store_id>/thumbnails/references/` ⇒ `ReferencesView` (GET، POST) در `views.py`
- `/api/v1/stores/<int:store_id>/thumbnails/references/search/` ⇒ `ReferenceSearchView` (POST) در `views.py`
- `/api/v1/stores/<int:store_id>/thumbnails/references/<str:rid>/` ⇒ `ReferenceView` (DELETE) در `views.py`
- `/api/v1/stores/<int:store_id>/thumbnails/preview/` ⇒ `PreviewView` (POST) در `views.py`
- `/api/v1/stores/<int:store_id>/thumbnails/render/` ⇒ `RenderView` (POST) در `views.py`
- `/api/v1/stores/<int:store_id>/thumbnails/items/` ⇒ `ItemListView` (GET) در `views.py`
- `/api/v1/stores/<int:store_id>/thumbnails/items/<int:pk>/` ⇒ `ItemView` (GET، PATCH، DELETE) در `views.py`
- `/api/v1/stores/<int:store_id>/thumbnails/items/<int:pk>/download/` ⇒ `ItemDownloadView` (GET) در `views.py`
- `/api/v1/stores/<int:store_id>/thumbnails/items/<int:pk>/editor/` ⇒ `ItemEditorView` (POST) در `views.py`
- `/api/v1/stores/<int:store_id>/thumbnails/items/<int:pk>/layers/` ⇒ `ItemLayersView` (GET) در `views.py`
- `/api/v1/stores/<int:store_id>/thumbnails/batches/<str:batch>/zip/` ⇒ `BatchZipView` (GET) در `views.py`
- `/api/v1/stores/<int:store_id>/thumbnails/backgrounds/` ⇒ `BackgroundsView` (GET، POST) در `views.py`
- `/api/v1/stores/<int:store_id>/thumbnails/backgrounds/<uuid:uid>/` ⇒ `BackgroundStatusView` (GET، DELETE) در `views.py`
- `/api/v1/stores/<int:store_id>/thumbnails/cutout/` ⇒ `CutoutView` (GET، POST) در `views.py`
- `/api/v1/stores/<int:store_id>/thumbnails/cutout/<uuid:uid>/` ⇒ `CutoutStatusView` (GET) در `views.py`
- `/api/v1/stores/<int:store_id>/thumbnails/library/` ⇒ `LibraryView` (GET) در `views.py`
- `/api/v1/stores/<int:store_id>/thumbnails/library/upload/` ⇒ `LibraryUploadView` (POST) در `views.py`
- `/api/v1/stores/<int:store_id>/thumbnails/library/import/` ⇒ `LibraryImportView` (POST) در `views.py`

## تسک‌های Celery

- `apps.thumbs.tasks.selftest_when_online` (`tasks.py`) — زمان‌بندی (beat): `300.0` — هر ۵ دقیقه (beat): آزمونِ پس‌زمینهٔ هوش مصنوعی را بدونِ دخالتِ کسی در صفِ سرورِ پردازش نگه می‌دارد …
- `apps.thumbs.tasks.poll_thumb_task` (`tasks.py`) — پایشِ تسکِ بندانگشتی. ورودی: thumb_id: int، started: str \| None = None. مدل‌ها: Thumbnail؛

زمان‌بندی‌ها در `backend/config/settings.py` ⇒ `CELERY_BEAT_SCHEDULE` اند.

## فرمان‌های مدیریتی

- `python manage.py thumbs_demo` — «تامنیل‌ساز» را با رنگ‌ها و لوگوی واقعیِ یک فروشگاه امتحان می‌کند (فقط می‌خواند؛ هیچ ردیفی در دیتابیس نمی‌سازد).
- `python manage.py thumbs_selftest` — خودآزمونِ «پس‌زمینهٔ هوش مصنوعی» روی سرورِ پردازش.

## آزمون‌ها

9 فایلِ آزمون با حدودِ 206 آزمون. اجرا (روی سرور، سنگین است ⇒ زیرِ قفل): 

```
cd /var/www/NM/upmarket/backend
flock -w 3600 /root/nm-heavy.lock ../venv/bin/python -X utf8 manage.py test apps.thumbs --noinput
```

## اگر خواستید X را عوض کنید ⇐ این فایل‌ها

- سبکِ تازهٔ تامنیل ⇒ `styles.py`؛ قلاب/عنوانِ آماده ⇒ `hooks.py`.
- اندازهٔ پلتفرمِ تازه ⇒ `formats.py`.
- ظاهرِ متنِ فارسی ⇒ `typo.py`.
- پس‌زمینهٔ هوش مصنوعی ⇒ `aibg.py`.

## جهتِ عدد و تلفن در متنِ تامبنیل (۱۲/۱۳)

`typo._shape` خطِ راست‌به‌چپ را با `apps.common.bidi.isolate_ltr` آماده می‌کند: قطعه‌های کد/عدد/تلفن — با رقمِ لاتین یا فارسی/عربی، مثلِ «۰۹۱۹ ۹۱۲ ۲۵۱۷» و «۱ ۱/۲» — چپ‌به‌راست و جدا کشیده می‌شوند (جداساز بی‌پهناست؛ اندازه‌گیری و رسم یکی می‌ماند). بی‌raqm همان قطعه‌ها با LRM نگه داشته و پس از چیدن برداشته می‌شوند. آزمون: `apps/common/tests_bidi.py` (`PersianDigitShapingHooksTests`).

## کارتِ عکس، کلاژ و فهرست (۱۴۰۵/۱۰/۰۵)

- `_collage_cells(area, n, gap)` در `styles.py` جای کارت‌ها را از شمارِ عکس‌ها می‌سازد: ۱ کارتِ بزرگ، ۲ کنارِ هم، ۳ یکی بزرگ و دو تا کوچک، ۴ شبکه. پیش‌تر با یک عکس سه قابِ رنگیِ خالی می‌ماند.
- `_cut_on_card`: کالای بریده‌شده کامل و با حاشیه روی کارتِ سفید می‌نشیند.
- سایهٔ `put_photo` روی بومی ۴۴ واحد بزرگ‌تر از کارت ساخته می‌شود؛ اگر هم‌اندازهٔ کارت باشد بریده می‌شود و گوشه‌ها مثلثِ خاکستری می‌گیرند.
- `number_list` بی‌عدد: نمادِ تیک‌ها زیرِ برچسب است و اگر جا کمتر از ۷۰ واحد باشد (بنر) کشیده نمی‌شود.
- آزمون: `CollageTests` و `ListIconTests` در `tests_fixes.py`. همین کد در InstAI (`instai/covers/engine/`) هم هست؛ تغییرِ یکی باید به دیگری برود.

## نکته‌های ایمنی

- هر فایلِ پایتون با یک docstring/کامنتِ سرفایل شروع می‌شود و هر کلاس/تابع توضیحِ خودش را دارد؛ پیش از تغییر همان‌ها را بخوانید و پس از تغییرِ رفتار، توضیح را هم درست کنید.
- بیشترِ فایل‌ها (نه همه) در سرِ خود یک «نقشهٔ فایل» دارند (اجزا و وابستگی‌ها؛ و «توسط» وقتی فایلِ دیگری آن را import می‌کند)؛ فایل‌هایی که اجزا/وابستگیِ خاصی ندارند (کوچک، مایگریشن، آزمونِ ساده) نقشه ندارند. با تغییرِ ساختار نقشه را به‌روز کنید.
- ابزارِ اثباتِ «فقط کامنت عوض شده»: `tools/check_comments_only.py`.
