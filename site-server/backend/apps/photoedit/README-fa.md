# اپِ ادیتورِ عکس (photoedit)

> راهنمای توسعه‌دهنده (فارسی). مسیر: `backend/apps/photoedit/`. این فایل را هر کسی که اپ را تغییر می‌دهد باید به‌روز نگه دارد؛ بخشِ «نقشهٔ فایل‌ها»، مدل‌ها، مسیرها و تسک‌ها از روی کد ساخته شده‌اند.

## این اپ چه می‌کند

ادیتورِ عکسِ پنل (فروشگاه › محتوا): کتابخانهٔ عکس‌ها، پروژه‌های لایه‌دار، نسخه‌های ویرایش.
- **ترکیبِ لایه‌ها** (`layers.py`، `blend.py`، `fx.py`، `textlayer.py`، `paths.py`) با Pillow و numpy؛ مدلِ «قاب‌اول» (`frames.py`).
- **ابزارهای سبک** روی سرورِ سایت (`ops.py`، `effects.py`، `develop_np.py`، `liquify.py`، `redeye.py`، `colortools.py`)؛ **کارهای سنگین** (پرکردنِ هوشمند `inpaint*.py`، جداسازیِ پس‌زمینه `matting*.py`، ویرایشِ هوشمند `smart.py`) روی گرهٔ پردازش از راهِ صفِ `compute`.
- **فایلِ لایه‌دار**: PSD (خواندن/نوشتن) و خروجی با قالب‌های دیگر (`psd*.py`، `exportfmt.py`).
- **طراحِ خودکار** (پوشهٔ `designer/`): دستور ⇒ تحلیلِ عکس ⇒ برنامه (هوش مصنوعی + الگو) ⇒ ساخت ⇒ وارسی/اصلاح.
- کارهای چندعکسی (`multi.py`: شیتِ تماس، HDR، پانوراما)، طراحیِ گروهی (`batch.py`)، فونت‌های فارسی (`fontreg.py`).
- منطقِ اصلی و صفِ کارها در `services.py`؛ نمایِ API در `views*.py`؛ تسک‌ها در `tasks.py` (هیچ‌کدام منتظرِ گره نمی‌مانند).

## نقشهٔ فایل‌ها

- `admin.py` — ثبتِ مدل‌های اپِ «photoedit» در ادمینِ جنگو (/admin/): PhotoAsset، PhotoEdit، PhotoProject، PhotoPreset.
- `apps.py` — پیکربندیِ اپِ Django «photoedit»: نام، برچسب و (در صورتِ وجود) کارهای هنگامِ بالا آمدنِ اپ.
- `batch.py` — «طراحیِ گروهی» (نوبت ۴): یک الگو/دستور + سبکِ برند روی چند عکس ⇒ برای هر عکس یک طراحی (۱ پیشنهاد، دقتِ «سریع») ⇒ مرور در جدول ⇒ ویرایشِ تکی در ویرایشگر ⇒ خروجیِ همه در …
- `blend.py` — حالت‌های ترکیبِ لایه‌ها (W3C Compositing and Blending Level 1) روی آرایه‌های numpy.
- `brand.py` — تنظیماتِ ادیتورِ عکسِ هر فروشگاه (نوبت ۴): «پیش‌فرضِ کمکِ هوش مصنوعی» و «سبکِ برند».
- `catalog.py` — ابزارها و دستورهای خودکارِ «ادیتور عکس».
- `colortools.py` — ابزارهای رنگِ تازه (دورِ ۸): LUT (فایلِ .cube)، «تطبیقِ رنگ با یک عکسِ دیگر»، «انتخابِ آسمان» و «ناحیهٔ تمرکز».
- `develop_np.py` — «ظهور» (develop) روی سرورِ سایت: پورتِ numpy/cv2 ِ موتورِ عکسِ کیت (PersianAiKit.Photo ⇐ Engine/*.cs).
- `effects.py` — «جعبهٔ فیلترها» (نوبت ۴): محو، تیز کردن، نویز، تغییر شکل، سبک‌سازی، رندر، تنظیم‌های رنگیِ «پخته‌شده» و کارهای اندازه/بوم.
- `examples.py` — مثال‌های آمادهٔ دستور برای «طراح خودکار»: از خودِ فروشگاه ساخته می‌شود (نامِ فروشگاه و محصول‌ها).
- `exportfmt.py` — خروجی با قالب‌های دیگر (نوبت ۶ و ۸): TIFF، GIF، PDF، BMP + PSD لایه‌دار + SVGِ شکل‌ها. همه روی سرورِ سایت و بی وابستگیِ تازه.
- `fontreg.py` — فونت‌های فارسیِ ادیتورِ عکس (همه با مجوزِ SIL OFL 1.1؛ متنِ مجوزها کنارِ فایل‌ها در ``fonts/``).
- `frames.py` — «قاب‌اول» (frame-first): هندسهٔ «سند ⇒ بومِ نهایی» و کوچِ پروژه‌های قدیمی (fv=1) به مدلِ جدید (fv=2).
- `fx.py` — افکتِ لایه (سایه، درخشش، خطِ دور) ⇒ داخلِ خودِ تایلِ لایه «پخته» می‌شود، پیش از حالتِ ترکیب، پیدایی و ماسک.
- `inpaint.py` — «پرکردنِ هوشمند»: برشِ اطرافِ ماسک برای FLUX و چسباندنِ برگشتیِ نتیجه روی پیکسل‌های اصل.
- `inpaint_graph.py` — گرافِ ComfyUI برای «پرکردنِ هوشمند» (حذفِ شیء / ساختنِ محتوا در ناحیهٔ ماسک‌شده) با FLUX.
- `layers.py` — لایه‌های پروژهٔ ادیتورِ عکس: وارسیِ JSON و ترکیب (compose) با Pillow + numpy.
- `liquify.py` — مایع‌سازی (Liquify): نقشهٔ جابه‌جاییِ ``liquify.bin`` ⇒ عکسِ پایه.
- `matting.py` — جداسازیِ سوژه روی پردازندهٔ سرورِ سایت با مدلِ ONNX ِ آمادهٔ روی همین سرور (بی دانلودِ تازه).
- `matting_nodes.py` — حذفِ پس‌زمینه با چند مدل (دورِ ۸): RVM روی خودِ سایت و u2netp / IS-Net / BiRefNet-lite روی سرورِ پردازش.
- `models.py` — ادیتورِ عکس (پنل › فروشگاه › محتوا): کتابخانهٔ عکس‌ها و نسخه‌های ویرایش.
- `multi.py` — کارهای چندعکسی (دورِ ۸): شیتِ تماس، ادغامِ HDR، پانوراما، پردازشگرِ چند اندازه، و اجرای اکشن روی یک عکس.
- `ops.py` — کارهای سبکِ ادیتورِ عکس روی سرورِ سایت (Pillow + numpy) و اندازه‌گیریِ عکس.
- `paths.py` — مسیرِ قلم (Pen): خمِ بزیه ⇒ چندضلعی ⇒ پوششِ پیکسلی (برای لایهٔ شکلِ ``path`` و برای ماسک).
- `psd.py` — نویسندهٔ فایلِ لایه‌دار (PSD، نسخهٔ ۱، RGB هشت‌بیتی، بی‌فشرده؛ خواندنِ برگشتی خام و ZIP را می‌فهمد) — بدونِ وابستگیِ تازه.
- `psd_import.py` — «بازکردنِ PSD» (دورِ ۸): فایلِ لایه‌دار ⇒ عکسِ تازه در کتابخانه (بومِ شفاف) + پروژهٔ ویرایشگر با هر لایه به‌صورتِ «لایهٔ نقاشی».
- `psd_read.py` — خواندنِ فایلِ لایه‌دار (PSD، نسخهٔ ۱) برای «بازکردنِ PSD» (دورِ ۸) — بدونِ وابستگیِ تازه.
- `redeye.py` — رفعِ قرمزیِ چشم (لایهٔ ``redeye``)، فقط روی کادرِ هر چشم.
- `services.py` — منطقِ ادیتورِ عکس: کتابخانه، نسخه‌ها، صفِ سرورِ پردازش و کارهای سرورِ سایت.
- `smart.py` — «ویرایشِ هوشمند با دستور» روی سرورِ سایت — وقتی سرورِ پردازش (کیت) خاموش است یا اولویتِ هوشِ مصنوعی «اول متیس» است.
- `tasks.py` — کارهای Celery ِ ادیتورِ عکس. هیچ‌کدام منتظرِ سرورِ پردازش نمی‌ماند (نخِ Celery گرو نمی‌رود): poll خودش را دوباره در صف می‌گذارد
- `textlayer.py` — متنِ لایه‌ها: Pillow + raqm (شکل‌دهی و چیدمانِ درستِ فارسی/عربی، دوسویه) با فونتِ وزیرمتن.
- `translate.py` — ترجمهٔ توضیحِ «پرکردنِ هوشمند» از فارسی به انگلیسیِ کوتاه و تحت‌اللفظی (FLUX فارسی را خوب نمی‌فهمد).
- `urls.py` — مسیرهای HTTP اپِ «photoedit» (پیشوند: /api/v1/): 56 مسیر؛ هر مسیر به یک نما در views.py وصل است.
- `views.py` — API ِ «ادیتور عکس» (پنل › فروشگاه › محتوا).
- `views_designer.py` — API ِ «طراحِ خودکار» (نیمه‌خودکار با دستور) — کنارِ API ِ ادیتورِ عکس.
- `views_effects.py` — API ِ «جعبهٔ فیلترها» (نوبت ۴) — کنارِ API ِ ادیتورِ عکس.
- `views_matting.py` — حذفِ پس‌زمینه با چند مدل (دورِ ۸) — API پنل. منطق در ``matting_nodes``.
- `views_multi.py` — کارهای چندعکسی (دورِ ۸) — API. منطق در ``multi``.

**پوشهٔ `designer/`**

- `ai.py` — بخش‌های هوش مصنوعیِ طراحِ خودکار: برنامه‌ریز (planner) و منتقد (critic).
- `analyze.py` — تحلیلِ قطعیِ عکس برای طراحی (بی هوشِ مصنوعی): روشنایی، پالتِ محصول، زمینه، جای سوژه و جاهای «آرام» برای متن.
- `build.py` — مجری: برنامهٔ طراحی (plan) ⇒ «حالتِ ادیتور» (تنظیم‌ها + لایه‌ها) — همان JSON ِ پروژهٔ ادیتورِ دستی.
- `colorx.py` — رنگ در طراحیِ خودکار: کنتراستِ WCAG، هارمونیِ رنگ از روی پالتِ محصول، پالتِ عکس.
- `engine.py` — رشتهٔ کارِ «طراحِ خودکار»: تحلیل ⇒ برنامه (هوش مصنوعی + الگو) ⇒ ساخت ⇒ وارسی/اصلاحِ قطعی ⇒ پیش‌نمایش ⇒ نقدِ هوش مصنوعی ⇒ اصلاح (حداکثر N دور) ⇒ ۲ تا ۳ پیشنهاد.
- `grid.py` — قاب‌ها، حاشیهٔ امن و شبکهٔ چیدمان.
- `matte.py` — جداکردنِ محصول از زمینه روی سرورِ سایت (بی سرورِ پردازش): GrabCut با شروعِ هوشمند.
- `qa.py` — وارسیِ قطعیِ طراحی (بی هوشِ مصنوعی) و اصلاحِ خودکار.
- `recipes.py` — الگوهای طراحی (recipes): هر الگو از «تحلیلِ عکس + متن‌ها + حال‌وهوا» یک برنامهٔ کامل می‌سازد — بی هوشِ مصنوعی.
- `render.py` — از «حالتِ ادیتور» (همان JSON ِ پروژه) به کارهای سرورِ سایت و تصویر.
- `toolspec.py` — کاتالوگِ ابزارهای «طراحِ خودکار» و وارسیِ سخت‌گیرانهٔ برنامه (plan).
- `typo.py` — تایپوگرافیِ طراحیِ خودکار: مقیاسِ اندازه، جاگیریِ متن بی‌سرریز (فارسیِ راست‌به‌چپ با همان موتورِ سرور)، رقم و قیمتِ فارسی.

**پوشهٔ `management/commands/`**

- `photoedit_fake_node.py` — گرهٔ پردازشِ ساختگی برای آزمونِ «پیش‌نمایشِ دقیق» و «انتخابِ سوژه» در مرورگر (بی GPU).
- `photoedit_migrate_frames.py` — همهٔ پروژه‌های ادیتورِ عکس را به مدلِ «قاب‌اول» (fv=2) کوچ می‌دهد.
- `photoedit_reanalyze_findings.py` — هشدارهای «کیفیتِ عکس» را برای عکس‌های موجودِ کتابخانه دوباره حساب می‌کند (بازبینیِ ۱۴ آبان).

## مدل‌های دیتابیس

- `PhotoAsset` (`models.py`) — فیلدها: `store`، `created_by`، `product`، `title`، `source_kind`، `source_ref`، `original`، `thumb`، `width`، `height`، `size_bytes`، `has_alpha` …
- `PhotoEdit` (`models.py`) — فیلدها: `asset`، `number`، `batch`، `created_by`، `recipe`، `operations`، `state`، `progress`، `message`، `error`، `compute_job`، `files` …
- `PhotoProject` (`models.py`) — فیلدها: `store`، `asset`، `title`، `data`، `rev`، `legacy`
- `PhotoDesign` (`models.py`) — فیلدها: `store`، `asset`، `created_by`، `prompt`، `recipe`، `fmt`، `mood`، `quality`، `copy`، `options`، `state`، `progress` …
- `PhotoStoreSetting` (`models.py`) — فیلدها: `store`، `ai_assist`، `brand`، `smart_offline`، `matting_model`
- `PhotoDesignBatch` (`models.py`) — فیلدها: `store`، `created_by`، `title`، `recipe`، `prompt`، `fmt`، `mood`، `copy`، `options`، `assets`، `state`، `progress` …
- `PhotoPreset` (`models.py`) — فیلدها: `store`، `created_by`، `name`، `kind`، `data`

تغییرِ فیلد یا مدلِ تازه ⇒ در پوشهٔ `backend/`: `../venv/bin/python manage.py makemigrations photoedit` و سپس `migrate` (روی سرورِ زنده فقط از راهِ پروتکلِ استقرار؛ پیش از migrate از دیتابیس با sqlite3 backup نسخه بگیرید).

## مسیرهای API

- `/api/v1/stores/<int:store_id>/photo-editor/` ⇒ `OverviewView` (GET) در `views.py`
- `/api/v1/stores/<int:store_id>/photo-editor/sources/` ⇒ `SourcesView` (GET) در `views.py`
- `/api/v1/stores/<int:store_id>/photo-editor/assets/` ⇒ `AssetListView` (POST) در `views.py`
- `/api/v1/stores/<int:store_id>/photo-editor/assets/<int:pk>/` ⇒ `AssetView` (GET، PATCH، DELETE) در `views.py`
- `/api/v1/stores/<int:store_id>/photo-editor/assets/<int:pk>/analyze/` ⇒ `AssetAnalyzeView` (POST) در `views.py`
- `/api/v1/stores/<int:store_id>/photo-editor/plan/` ⇒ `PlanView` (POST) در `views.py`
- `/api/v1/stores/<int:store_id>/photo-editor/preview/` ⇒ `PreviewView` (POST) در `views.py`
- `/api/v1/stores/<int:store_id>/photo-editor/edits/` ⇒ `EditListView` (GET، POST) در `views.py`
- `/api/v1/stores/<int:store_id>/photo-editor/edits/<int:pk>/` ⇒ `EditView` (GET، DELETE، POST) در `views.py`
- `/api/v1/stores/<int:store_id>/photo-editor/edits/<int:pk>/<str:action>/` ⇒ `EditView` (GET، DELETE، POST) در `views.py`
- `/api/v1/stores/<int:store_id>/photo-editor/batches/<str:batch>/zip/` ⇒ `BatchZipView` (GET) در `views_designer.py`
- `/api/v1/stores/<int:store_id>/photo-editor/projects/` ⇒ `ProjectListView` (GET، POST) در `views.py`
- `/api/v1/stores/<int:store_id>/photo-editor/projects/<int:pk>/` ⇒ `ProjectView` (GET، PUT، DELETE) در `views.py`
- `/api/v1/stores/<int:store_id>/photo-editor/projects/<int:pk>/masks/<str:mid>/` ⇒ `MaskView` (PUT، GET، DELETE) در `views.py`
- `/api/v1/stores/<int:store_id>/photo-editor/projects/<int:pk>/paints/<str:mid>/` ⇒ `PaintView` (PUT، GET، DELETE) در `views.py`
- `/api/v1/stores/<int:store_id>/photo-editor/projects/<int:pk>/export/` ⇒ `ProjectExportView` (GET) در `views.py`
- `/api/v1/stores/<int:store_id>/photo-editor/exact/` ⇒ `ExactView` (POST) در `views.py`
- `/api/v1/stores/<int:store_id>/photo-editor/exact/<uuid:uid>/` ⇒ `ExactStatusView` (GET، DELETE) در `views.py`
- `/api/v1/stores/<int:store_id>/photo-editor/subject/` ⇒ `SubjectView` (POST) در `views.py`
- `/api/v1/stores/<int:store_id>/photo-editor/subject/<uuid:uid>/` ⇒ `SubjectStatusView` (GET، DELETE) در `views.py`
- `/api/v1/stores/<int:store_id>/photo-editor/presets/` ⇒ `PresetListView` (GET، POST) در `views.py`
- `/api/v1/stores/<int:store_id>/photo-editor/presets/<int:pk>/` ⇒ `PresetView` (PATCH، DELETE) در `views.py`
- `/api/v1/stores/<int:store_id>/photo-editor/presets/<int:pk>/apply/` ⇒ `PresetApplyView` (POST) در `views.py`
- `/api/v1/stores/<int:store_id>/photo-editor/fonts/` ⇒ `FontsView` (GET) در `views.py`
- `/api/v1/stores/<int:store_id>/photo-editor/genfill/` ⇒ `GenFillView` (POST) در `views.py`
- `/api/v1/stores/<int:store_id>/photo-editor/genfill/translate/` ⇒ `GenFillTranslateView` (POST) در `views.py`
- `/api/v1/stores/<int:store_id>/photo-editor/genfill/<uuid:uid>/` ⇒ `GenFillStatusView` (GET، DELETE) در `views.py`
- `/api/v1/stores/<int:store_id>/photo-editor/genfill/<uuid:uid>/prompt/` ⇒ `GenFillPromptView` (POST) در `views.py`
- `/api/v1/stores/<int:store_id>/photo-editor/projects/<int:pk>/liquify/` ⇒ `LiquifyView` (PUT، GET، DELETE) در `views.py`
- `/api/v1/stores/<int:store_id>/photo-editor/designer/` ⇒ `DesignerInfoView` (GET) در `views_designer.py`
- `/api/v1/stores/<int:store_id>/photo-editor/designer/analyze/` ⇒ `DesignerAnalyzeView` (POST) در `views_designer.py`
- `/api/v1/stores/<int:store_id>/photo-editor/designer/designs/` ⇒ `DesignListView` (GET، POST) در `views_designer.py`
- `/api/v1/stores/<int:store_id>/photo-editor/designer/designs/<int:pk>/` ⇒ `DesignView` (GET، DELETE) در `views_designer.py`
- `/api/v1/stores/<int:store_id>/photo-editor/designer/designs/<int:pk>/rerender/` ⇒ `DesignRerenderView` (POST) در `views_designer.py`
- `/api/v1/stores/<int:store_id>/photo-editor/designer/designs/<int:pk>/apply/` ⇒ `DesignApplyView` (POST) در `views_designer.py`
- `/api/v1/stores/<int:store_id>/photo-editor/settings/` ⇒ `SettingsView` (GET، PUT) در `views_designer.py`
- `/api/v1/stores/<int:store_id>/photo-editor/designer/batches/` ⇒ `BatchListView` (GET، POST) در `views_designer.py`
- `/api/v1/stores/<int:store_id>/photo-editor/designer/batches/<int:pk>/` ⇒ `BatchView` (GET، POST، DELETE) در `views_designer.py`
- `/api/v1/stores/<int:store_id>/photo-editor/designer/batches/<int:pk>/zip/` ⇒ `BatchZipView` (GET) در `views_designer.py`
- `/api/v1/stores/<int:store_id>/photo-editor/matting/` ⇒ `MattingStatusView` (GET) در `views_matting.py`
- `/api/v1/stores/<int:store_id>/photo-editor/matting/run/` ⇒ `MattingRunView` (POST) در `views_matting.py`
- `/api/v1/stores/<int:store_id>/photo-editor/matting/jobs/` ⇒ `MattingJobsView` (GET) در `views_matting.py`
- `/api/v1/stores/<int:store_id>/photo-editor/matting/jobs/<uuid:uid>/cutout.png` ⇒ `MattingCutoutView` (GET) در `views_matting.py`
- `/api/v1/stores/<int:store_id>/photo-editor/matting/site/<int:asset_id>/` ⇒ `MattingSiteResultView` (GET) در `views_matting.py`
- `/api/v1/stores/<int:store_id>/photo-editor/matting/apply/` ⇒ `MattingApplyView` (POST) در `views_matting.py`
- `/api/v1/stores/<int:store_id>/photo-editor/psd/import/` ⇒ `PsdImportView` (POST) در `views_matting.py`
- `/api/v1/stores/<int:store_id>/photo-editor/multi/contact-sheet/` ⇒ `ContactSheetView` (POST) در `views_multi.py`
- `/api/v1/stores/<int:store_id>/photo-editor/multi/merge/` ⇒ `MergeView` (POST) در `views_multi.py`
- `/api/v1/stores/<int:store_id>/photo-editor/multi/processor/` ⇒ `ProcessorView` (POST) در `views_multi.py`
- `/api/v1/stores/<int:store_id>/photo-editor/multi/action/` ⇒ `ActionRunView` (POST) در `views_multi.py`
- `/api/v1/stores/<int:store_id>/photo-editor/select/auto/` ⇒ `SelectAutoView` (POST) در `views_multi.py`
- `/api/v1/stores/<int:store_id>/photo-editor/color/lut/` ⇒ `LutApplyView` (POST) در `views_multi.py`
- `/api/v1/stores/<int:store_id>/photo-editor/color/match/` ⇒ `MatchColorView` (POST) در `views_multi.py`
- `/api/v1/stores/<int:store_id>/photo-editor/effects/` ⇒ `EffectsCatalogView` (GET) در `views_effects.py`
- `/api/v1/stores/<int:store_id>/photo-editor/effects/preview/` ⇒ `EffectPreviewView` (POST) در `views_effects.py`
- `/api/v1/stores/<int:store_id>/photo-editor/effects/apply/` ⇒ `EffectApplyView` (POST) در `views_effects.py`

## تسک‌های Celery

- `apps.photoedit.tasks.start_edit_task` (`tasks.py`) — شروعِ تسکِ ویرایش. ورودی: edit_id: int. فراخوانی‌ها: shared_task، _edit، services.start، services.refresh، …
- `apps.photoedit.tasks.poll_edit_task` (`tasks.py`) — پایشِ تسکِ ویرایش. ورودی: edit_id: int، started: str \| None = None. اثر: صف‌کردنِ finish_edit_task؛
- `apps.photoedit.tasks.finish_edit_task` (`tasks.py`) — پایانِ تسکِ ویرایش. ورودی: edit_id: int.
- `apps.photoedit.tasks.run_design_task` (`tasks.py`) — یک طراحی را کامل می‌کند (تحلیل ⇒ برنامه ⇒ ساخت ⇒ نقد). از ``designer.engine.run`` است؛
- `apps.photoedit.tasks.run_batch_task` (`tasks.py`) — «طراحیِ گروهی»: عکس‌ها تک‌به‌تک (batch.run)؛ پیشرفت روی خودِ گروه می‌نشیند.
- `apps.photoedit.tasks.genfill_translate_job_task` (`tasks.py`) — کارِ منتظرِ ترجمه را یک گام جلو می‌برد؛ مترجمی نبود ⇒ بعد از GENFILL_TR_RETRY_S ثانیه دوباره (مثلِ poll ِ بالا؛
- `apps.photoedit.tasks.genfill_preview_task` (`tasks.py`) — ترجمهٔ پیش‌نمایشِ پنل (پیش از «اجرا»)؛ نتیجه یا دلیلِ شکست در فایلِ کَش/وضعیت می‌ماند و پنل می‌خواندش.

زمان‌بندی‌ها در `backend/config/settings.py` ⇒ `CELERY_BEAT_SCHEDULE` اند.

## فرمان‌های مدیریتی

- `python manage.py photoedit_fake_node` — گرهٔ پردازشِ ساختگی برای آزمونِ «پیش‌نمایشِ دقیق» و «انتخابِ سوژه» در مرورگر (بی GPU).
- `python manage.py photoedit_migrate_frames` — همهٔ پروژه‌های ادیتورِ عکس را به مدلِ «قاب‌اول» (fv=2) کوچ می‌دهد.
- `python manage.py photoedit_reanalyze_findings` — هشدارهای «کیفیتِ عکس» را برای عکس‌های موجودِ کتابخانه دوباره حساب می‌کند (بازبینیِ ۱۴ آبان).

## آزمون‌ها

28 فایلِ آزمون با حدودِ 606 آزمون. اجرا (روی سرور، سنگین است ⇒ زیرِ قفل): 

```
cd /var/www/NM/upmarket/backend
flock -w 3600 /root/nm-heavy.lock ../venv/bin/python -X utf8 manage.py test apps.photoedit --noinput
```

## اگر خواستید X را عوض کنید ⇐ این فایل‌ها

- افکت/فیلترِ تازه ⇒ `effects.py`؛ فهرستِ ابزارها و دستورهای خودکار ⇒ `catalog.py`.
- حالتِ ترکیبِ لایه ⇒ `blend.py`؛ افکتِ لایه (سایه/درخشش) ⇒ `fx.py`.
- الگوی طراحِ خودکار ⇒ `designer/recipes.py`؛ وارسیِ طراحی ⇒ `designer/qa.py`.
- قالبِ خروجیِ تازه ⇒ `exportfmt.py`.
- نشانی‌ها ⇒ `urls.py` + `views*.py`.

## نکته‌های ایمنی

- هر فایلِ پایتون با یک docstring/کامنتِ سرفایل شروع می‌شود و هر کلاس/تابع توضیحِ خودش را دارد؛ پیش از تغییر همان‌ها را بخوانید و پس از تغییرِ رفتار، توضیح را هم درست کنید.
- بیشترِ فایل‌ها (نه همه) در سرِ خود یک «نقشهٔ فایل» دارند (اجزا و وابستگی‌ها؛ و «توسط» وقتی فایلِ دیگری آن را import می‌کند)؛ فایل‌هایی که اجزا/وابستگیِ خاصی ندارند (کوچک، مایگریشن، آزمونِ ساده) نقشه ندارند. با تغییرِ ساختار نقشه را به‌روز کنید.
- ابزارِ اثباتِ «فقط کامنت عوض شده»: `tools/check_comments_only.py`.
