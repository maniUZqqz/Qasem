# اپِ استودیوی موشن (motion)

> راهنمای توسعه‌دهنده (فارسی). مسیر: `backend/apps/motion/`. این فایل را هر کسی که اپ را تغییر می‌دهد باید به‌روز نگه دارد؛ بخشِ «نقشهٔ فایل‌ها»، مدل‌ها، مسیرها و تسک‌ها از روی کد ساخته شده‌اند.

## این اپ چه می‌کند

ویدیوی موشن‌گرافیک با **Remotion**. منبعِ حقیقت یک «طرحِ صحنه» (Scene Plan، JSON — `specs.py`) است که اعتبارسنجی و پاک‌سازی می‌شود؛ رندرِ آن روی سرورِ سایت یا روی گرهٔ پردازش انجام می‌شود (`runner.py`، `services.py`).

سه راهِ ساختِ طرح: قالبی (کاتالوگِ سبک‌ها و قطعه‌ها)، **هوش مصنوعی** (ایدهٔ فارسی ⇒ پارامترها یا کد — `ai.py`، `promptkit.py`) و **کد (Remotion)** با اسکنرِ امنیتی (`safety.py`، نمونه‌ها در `samples.py`).

اجزا: کاتالوگِ سبک‌ها (`catalog.py`، `catalog_looks.py`) و «سبکِ تازه»ٔ کاربر (`custom.py`، `custom_ai.py`، `stylecheck.py`)؛ قطعه‌ها (`components.py`)؛ خطِ زمان (`timeline.py`)؛ صدا (`sound.py`)؛ کنترلِ کیفیتِ قاعده‌ای و بصری (`qa.py`، `qa_browser.py`، `critique.py`)؛ ویرایشِ تکه‌ای (`patch.py`) و تاریخچهٔ نسخه‌ها (`plans.py`)؛ ساختِ ابزار و بستهٔ رندر (`buildlib.py`، فرمانِ `motion_build`)؛ ممیزیِ سبک‌ها (`styleaudit.py`).

کدِ جاوااسکریپتیِ رندر (Remotion) بیرون از این اپ، در پوشهٔ `motion/remotion` ریشهٔ پروژه است.

## نقشهٔ فایل‌ها

- `admin.py` — ثبتِ مدل‌های اپِ «motion» در ادمینِ جنگو (/admin/): MotionRender، MotionAsset.
- `ai.py` — حالتِ «هوش مصنوعی»: ایده به فارسی ⇒ پارامترهای ترکیب (یا کدِ Remotion).
- `apps.py` — پیکربندیِ اپِ Django «motion»: نام، برچسب و (در صورتِ وجود) کارهای هنگامِ بالا آمدنِ اپ.
- `assets.py` — تصویرهای ویدیوی موشن: لوگو، عکسِ محصول، اسکرین‌شات.
- `buildlib.py` — ساختنِ همهٔ چیزهایی که استودیوی موشن لازم دارد؛ idempotent (هر کدام اگر آماده باشد رد می‌شود).
- `catalog.py` — کاتالوگِ سبک‌های «استودیوی موشن» — منبعِ یگانه (motion/remotion/src/styles.generated.json از همین ساخته می‌شود).
- `catalog_looks.py` — سی سبکِ تازه از کتابخانهٔ هنریِ InstAI — فایلِ تولیدشده؛ دستی ویرایش نکنید.
- `components.py` — کتابخانهٔ قطعه‌های آماده (component library): هر «صحنه» یکی از این قطعه‌هاست؛ مدل فقط قطعه را برمی‌دارد و عددهایش را می‌گذارد.
- `critique.py` — نقدِ بصری: ۳ تا ۶ فریمِ کلیدی + طرح ⇒ مدلِ بینایی (qwen3-vl مالک روی گره؛ متیس پشتیبان) ⇒ مشکل‌ها + patch ⇒ اعمال ⇒ فریم‌های تازه، حداکثر ۳ دور.
- `custom.py` — «سبکِ تازه»: سبک‌هایی که کاربر خودش می‌سازد (کاتالوگِ ثابتِ catalog.py دست‌نخورده می‌ماند).
- `custom_ai.py` — «توصیف کن، بساز»: توصیفِ فارسیِ یک سبک ⇒ پیش‌نویسِ توکن‌های سبک.
- `director_bridge.py` — پلِ «کارگردان» ⇄ استودیوی موشن: ابزارِ `motion` ِ کارگردانِ ویدیو از اینجا صحنهٔ موشن می‌سازد، رندر می‌کند و ردیفِ ویدیوی فروشگاه (video:<id>) را برمی‌گرداند تا روی …
- `models.py` — «استودیوی موشن»: تاریخچهٔ رندرها و دارایی‌های بارگذاری‌شده (لوگو، عکسِ محصول، اسکرین‌شات).
- `motionlib.py` — کتابخانهٔ ثابت‌های حرکت: منحنی‌های شتاب، فنرها، حرکت‌های دوربین، خروج‌ها، گذارها و «ناحیهٔ امنِ» هر پلتفرم.
- `patch.py` — ویرایشِ تکه‌ای (patch): «تیتر بزرگ‌تر شود» فقط همان صحنه/فیلد را عوض می‌کند — JSON منبعِ حقیقت است.
- `pipeline.py` — خطِ تولید پیش از رندر: طرح ⇒ [کنترلِ کیفیتِ قاعده‌ای و اصلاحِ خودکار] ⇒ [صدا: گوینده، موسیقی، بیت، مخلوط] ⇒ طرحِ نهایی برای رندر.
- `plans.py` — طرحِ زنده و تاریخچهٔ نسخه‌ها: هر تغییر (کاربر، چت، هوش مصنوعی، اصلاحِ خودکارِ QA) یک نسخه است؛ برگشت و جلوتر فقط نشانگر را جابه‌جا می‌کنند.
- `promptkit.py` — کیتِ پرامپت برای مدل: راهنمای فشردهٔ طراحیِ موشن + نشانه‌های سبکِ انتخابی + فقط قطعه‌هایی که به درخواست می‌خورند + چند نمونهٔ آماده + شمای JSON برای خروجیِ مقیدشده …
- `qa.py` — کنترلِ کیفیتِ قاعده‌ای (بدونِ مدل) + حلقهٔ «بسنج ⇒ اصلاح کن ⇒ دوباره بسنج».
- `qa_browser.py` — اندازه‌گیری روی فریم‌های واقعی: همان بستهٔ رندر (Remotion) در حالتِ QA، با مرورگرِ بی‌سرِ سایت.
- `runner.py` — اجرای رندر روی سرورِ سایت (و ساختنِ توضیحِ کارِ رندر برای گره).
- `safety.py` — اسکنرِ امنیتیِ کدِ کاربر (حالتِ «کد»).
- `samples.py` — کدهای نمونهٔ حالتِ «کد (Remotion)». هر سه با اسکنرِ امنیتی و کامپایلر می‌گذرند و رندر می‌شوند (آزمون: tests_code.py).
- `selftest.py` — آزمونِ خودکارِ گره برای «استودیوی موشن»: یک رندرِ قالبیِ ۳ ثانیه‌ای (۵۴۰×۹۶۰) با متنِ فارسی.
- `services.py` — منطقِ «استودیوی موشن»: ساختنِ رندر، فرستادن به گرهٔ پردازش یا رندرِ سایت، پیگیری و ثبتِ ویدیو در رسانهٔ فروشگاه.
- `sound.py` — صدای ویدیوی موشن: گویندهٔ فارسی با زمانِ هر کلمه، موسیقیِ زمینه با بیت، افکت‌های ساختهٔ خودِ سامانه، مخلوط با ducking و -۱۴ LUFS.
- `specs.py` — «طرحِ صحنه» (Scene Plan) نسخهٔ ۲ — تنها منبعِ حقیقتِ ویدیو؛ اعتبارسنجی و پاک‌سازیِ سمتِ سرور.
- `styleaudit.py` — «ممیزیِ سبک‌ها»: هر سبکِ کاتالوگ × {۹:۱۶، ۱۶:۹} با یک طرحِ واقعی، در همان مرورگرِ بی‌سر و همان موتورِ رندرِ تولید، رندر و سنجیده می‌شود (همان `qa_browser.make_measure` + …
- `stylecheck.py` — کنترلِ کیفیتِ «سبکِ تازه» پیش از ذخیره.
- `tasks.py` — کارهای Celery ِ استودیوی موشن.
- `timeline.py` — خطِ زمانِ ویدیو: طولِ هر صحنه (فریم)، هم‌پوشانیِ گذارها، شروعِ هر صحنه و کلِ ویدیو.
- `urls.py` — مسیرهای HTTP اپِ «motion» (پیشوند: /api/v1/): 33 مسیر؛ هر مسیر به یک نما در views.py وصل است.
- `views.py` — API ِ «استودیوی موشن» (پنل › فروشگاه › محتوا).
- `views_custom.py` — API ِ «سبکِ تازه» (ویرایشگرِ سبکِ استودیوی موشن).
- `views_v2.py` — API ِ نسخهٔ ۲ استودیوی موشن: کتابخانهٔ قطعه‌ها، «طرحِ صحنه»ی زنده با تاریخچه، ویرایشِ تکه‌ای/چت، کنترلِ کیفیت، نقدِ بصری، صدا.

**پوشهٔ `management/commands/`**

- `motion_build.py` — فرمانِ مدیریتیِ motion_build: ابزار، فونت‌ها، بستهٔ رندر، پخش‌کننده، مرورگرِ سایت و بستهٔ گرهٔ ویندوزی استودیوی موشن را می‌سازد (idempotent).
- `motion_style_audit.py` — فرمانِ مدیریتیِ motion_style_audit: ممیزیِ دسته‌ایِ سبک‌های استودیوی موشن (هر سبک در ۹:۱۶ و ۱۶:۹ با یک طرحِ واقعی، با QA و برگهٔ تماس). سنگین است؛

## مدل‌های دیتابیس

- `MotionAsset` (`models.py`) — فیلدها: `store`، `title`، `path`، `width`، `height`، `has_alpha`، `sha1`
- `MotionRender` (`models.py`) — فیلدها: `store`، `user`، `mode`، `title`، `style`، `aspect`، `spec`، `code`، `options`، `target`، `state`، `progress` …
- `MotionPlan` (`models.py`) — فیلدها: `store`، `user`، `title`، `spec`، `cursor`، `qa`، `critique`
- `MotionPlanRev` (`models.py`) — فیلدها: `plan`، `n`، `spec`، `label`، `source`، `ops`، `created_at`
- `MotionCustomStyle` (`models.py`) — فیلدها: `store`، `style_id`، `name_fa`، `name_en`، `data`، `base_style`، `qa`، `qa_hash`، `thumb`، `user`
- `MotionStyleCheck` (`models.py`) — فیلدها: `store`، `user`، `style_hash`، `style`، `state`، `report`، `thumb`

تغییرِ فیلد یا مدلِ تازه ⇒ در پوشهٔ `backend/`: `../venv/bin/python manage.py makemigrations motion` و سپس `migrate` (روی سرورِ زنده فقط از راهِ پروتکلِ استقرار؛ پیش از migrate از دیتابیس با sqlite3 backup نسخه بگیرید).

## مسیرهای API

- `/api/v1/motion/styles/` ⇒ `StylesView` (GET) در `views.py`
- `/api/v1/motion/styles/<str:style_id>/thumb/` ⇒ `style_thumb`
- `/api/v1/motion/player/` ⇒ `player_page`
- `/api/v1/motion/player/player.js` ⇒ `player_js`
- `/api/v1/motion/player/fonts/<str:name>` ⇒ `player_font`
- `/api/v1/motion/library/` ⇒ `LibraryView` (GET) در `views_v2.py`
- `/api/v1/motion/style-schema/` ⇒ `SchemaView` (GET) در `views_custom.py`
- `/api/v1/motion/components/<str:cid>/thumb/` ⇒ `component_thumb`
- `/api/v1/stores/<int:store_id>/motion/` ⇒ `OverviewView` (GET) در `views.py`
- `/api/v1/stores/<int:store_id>/motion/custom-styles/` ⇒ `ListView` (GET، POST) در `views_custom.py`
- `/api/v1/stores/<int:store_id>/motion/custom-styles/validate/` ⇒ `ValidateView` (POST) در `views_custom.py`
- `/api/v1/stores/<int:store_id>/motion/custom-styles/describe/` ⇒ `DescribeView` (POST) در `views_custom.py`
- `/api/v1/stores/<int:store_id>/motion/custom-styles/palette/` ⇒ `PaletteView` (POST) در `views_custom.py`
- `/api/v1/stores/<int:store_id>/motion/custom-styles/preview/` ⇒ `PreviewView` (POST) در `views_custom.py`
- `/api/v1/stores/<int:store_id>/motion/custom-styles/import/` ⇒ `ImportView` (POST) در `views_custom.py`
- `/api/v1/stores/<int:store_id>/motion/custom-styles/check/` ⇒ `CheckView` (POST) در `views_custom.py`
- `/api/v1/stores/<int:store_id>/motion/custom-styles/check/<int:cid>/` ⇒ `CheckDetailView` (GET) در `views_custom.py`
- `/api/v1/stores/<int:store_id>/motion/custom-styles/<int:pk>/` ⇒ `DetailView` (GET، PUT، DELETE) در `views_custom.py`
- `/api/v1/stores/<int:store_id>/motion/custom-styles/<int:pk>/export/` ⇒ `ExportView` (GET) در `views_custom.py`
- `/api/v1/stores/<int:store_id>/motion/sound/` ⇒ `SoundView` (GET) در `views_v2.py`
- `/api/v1/stores/<int:store_id>/motion/plans/` ⇒ `PlansView` (GET، POST) در `views_v2.py`
- `/api/v1/stores/<int:store_id>/motion/plans/<int:pk>/` ⇒ `PlanView` (GET، PUT، DELETE) در `views_v2.py`
- `/api/v1/stores/<int:store_id>/motion/plans/<int:pk>/<str:action>/` ⇒ `PlanActionView` (POST) در `views_v2.py`
- `/api/v1/stores/<int:store_id>/motion/assets/` ⇒ `AssetsView` (GET، POST) در `views.py`
- `/api/v1/stores/<int:store_id>/motion/assets/<int:pk>/` ⇒ `AssetView` (DELETE) در `views.py`
- `/api/v1/stores/<int:store_id>/motion/sources/` ⇒ `SourcesView` (GET) در `views.py`
- `/api/v1/stores/<int:store_id>/motion/preview/` ⇒ `PreviewView` (POST) در `views_custom.py`
- `/api/v1/stores/<int:store_id>/motion/ai/` ⇒ `AiView` (POST) در `views.py`
- `/api/v1/stores/<int:store_id>/motion/ai-code/` ⇒ `AiCodeView` (POST) در `views.py`
- `/api/v1/stores/<int:store_id>/motion/code/check/` ⇒ `CodeCheckView` (POST) در `views.py`
- `/api/v1/stores/<int:store_id>/motion/renders/` ⇒ `RenderListView` (GET، POST) در `views.py`
- `/api/v1/stores/<int:store_id>/motion/renders/<int:pk>/` ⇒ `RenderView` (GET، DELETE) در `views.py`
- `/api/v1/stores/<int:store_id>/motion/renders/<int:pk>/<str:action>/` ⇒ `RenderActionView` (POST) در `views.py`

## تسک‌های Celery

- `apps.motion.tasks.poll_render_task` (`tasks.py`) — پایشِ تسکِ رندر. ورودی: render_id: int. مدل‌ها: MotionRender؛ فراخوانی‌ها: shared_task، services.refresh، schedule_poll.
- `apps.motion.tasks.site_render_task` (`tasks.py`) — تسکِ رندرِ سایت. ورودی: render_id: int. مدل‌ها: MotionRender؛ فراخوانی‌ها: shared_task، services.render_on_site.
- `apps.motion.tasks.prepare_render_task` (`tasks.py`) — کنترلِ کیفیت + صدا، سپس رندر. صدای منتظرِ گره ⇒ خودش را هر ۶۰ ثانیه دوباره می‌آورد (تا ۴۸ ساعت) و با روشن‌شدنِ گره …
- `apps.motion.tasks.critique_task` (`tasks.py`) — نقدِ بصریِ طرح؛ مدل نبود ⇒ «منتظر» و هر ۶۰ ثانیه دوباره (تا ۴۸ ساعت).
- `apps.motion.tasks.qa_task` (`tasks.py`) — کنترلِ کیفیتِ یک طرح (قاعده‌ای + هندسهٔ فریم‌ها)؛ اصلاح‌ها یک نسخهٔ قابل‌برگشت می‌شوند و گزارش روی plan.qa می‌ماند.
- `apps.motion.tasks.style_check_task` (`tasks.py`) — کنترلِ کیفیتِ یک «سبکِ تازه» (رندرِ واقعیِ فریم‌ها با متنِ فروشگاه)؛ نتیجه روی MotionStyleCheck می‌ماند.

زمان‌بندی‌ها در `backend/config/settings.py` ⇒ `CELERY_BEAT_SCHEDULE` اند.

## فرمان‌های مدیریتی

- `python manage.py motion_build` — فرمانِ مدیریتیِ motion_build: ابزار، فونت‌ها، بستهٔ رندر، پخش‌کننده، مرورگرِ سایت و بستهٔ گرهٔ ویندوزی استودیوی موشن را می‌سازد …
- `python manage.py motion_style_audit` — فرمانِ مدیریتیِ motion_style_audit: ممیزیِ دسته‌ایِ سبک‌های استودیوی موشن (هر سبک در ۹:۱۶ و ۱۶:۹ با یک طرحِ واقعی، با QA و برگهٔ تماس).

## آزمون‌ها

23 فایلِ آزمون با حدودِ 389 آزمون. اجرا (روی سرور، سنگین است ⇒ زیرِ قفل): 

```
cd /var/www/NM/upmarket/backend
flock -w 3600 /root/nm-heavy.lock ../venv/bin/python -X utf8 manage.py test apps.motion --noinput
```

## اگر خواستید X را عوض کنید ⇐ این فایل‌ها

- سبکِ تازهٔ ثابت ⇒ `catalog.py` (منبعِ یگانه؛ فایلِ JSONِ Remotion از آن ساخته می‌شود ⇒ `motion_build`).
- قاعدهٔ کنترلِ کیفیت ⇒ `qa.py`؛ مرحله‌های پیش از رندر ⇒ `pipeline.py`.
- فیلدِ تازه در طرح ⇒ `specs.py` (اعتبارسنجی) + قطعه‌ها در `components.py` + بخشِ Remotion.
- نشانی‌ها ⇒ `urls.py`؛ نماهای نسخهٔ ۲ ⇒ `views_v2.py`؛ سبکِ تازه ⇒ `views_custom.py`.

## متنِ طرح پیش از رندر (۴٫۵۶)

`ai.script_from_idea` پس از گرفتنِ طرح این‌ها را به ترتیب اجرا می‌کند: `own_contacts_only`، `one_ending`، `hollow_plan` (وعدهٔ توخالی)،
`true_advice` (درستیِ توصیه‌ها یک بار جدا پرسیده می‌شود)، `no_dead_time` (صحنهٔ کم‌حرف کوتاه می‌شود) و `polish` (نیم‌فاصله و کوتاهی). ضرباهنگِ آمدنِ ردیف‌ها در `motion/remotion/src/kit.tsx` ⇐ `itemDelay` است.

## نکته‌های ایمنی

- هر فایلِ پایتون با یک docstring/کامنتِ سرفایل شروع می‌شود و هر کلاس/تابع توضیحِ خودش را دارد؛ پیش از تغییر همان‌ها را بخوانید و پس از تغییرِ رفتار، توضیح را هم درست کنید.
- بیشترِ فایل‌ها (نه همه) در سرِ خود یک «نقشهٔ فایل» دارند (اجزا و وابستگی‌ها؛ و «توسط» وقتی فایلِ دیگری آن را import می‌کند)؛ فایل‌هایی که اجزا/وابستگیِ خاصی ندارند (کوچک، مایگریشن، آزمونِ ساده) نقشه ندارند. با تغییرِ ساختار نقشه را به‌روز کنید.
- استثنا: `catalog_looks.py` فایلِ تولیدشده است (دستی ویرایش نمی‌شود و آزمونِ `tests_looks` آن را بایت‌به‌بایت با خروجیِ مولدِ `backend/tools/gen_instai_looks.py` می‌سنجد)؛ توضیحش را در همان مولد بنویسید.
- ابزارِ اثباتِ «فقط کامنت عوض شده»: `tools/check_comments_only.py`.

## باگِ «You can only pass the `quality` option if `imageFormat` is 'jpeg'» (sweep4، ۱۴۰۵/۰۹/۲۱)

- **چه شد:** `motion/tools/render.mjs` برای تصویرِ ثابتِ PNG هم `jpegQuality` می‌فرستاد؛ Remotion با imageFormat غیرِ jpeg حتی یک کلیدِ `jpegQuality` را رد می‌کند. آزمونِ رندرِ موشنِ روی گره (`processing/motion_jobs.py: smoke_test` با `image_format: png`) می‌شکست ⇒ ابزارِ موشنِ گره «ناموفق» ⇒ هر `motion.render` در صف می‌ماند (۱۴ کار).
- **اصلاح:** تابعِ `frameFormat()` در `render.mjs` (بینِ نشانه‌های `FRAME-FORMAT-BEGIN/END`) تنها جای ساختنِ فرمت و کیفیتِ فریم است: jpeg ⇒ `{imageFormat, jpegQuality}`، png/webp ⇒ فقط `{imageFormat}`؛ هم برای `renderStill` و هم `renderMedia` (فریم‌های ویدیو).
- **رسیدن به گره (بی‌دست‌زدن به رایانه):** `render.mjs` داخلِ **بستهٔ رندر** است. `buildlib.source_hash()` هشِ `render.mjs` را در شناسهٔ بسته می‌گیرد، پس با تغییرِ فایل، `manage.py motion_build --only pack` بستهٔ تازه با شناسهٔ تازه می‌سازد و `nm-motion-pack.json` را عوض می‌کند؛ نودِ موشن (`motion_jobs._loop`: هر ۲/۵/۱۵/۳۰ دقیقه، و فوراً با هر شروعِ عامل) مانیفست را می‌خواند، بستهٔ تازه را می‌گیرد، آزمونِ رندر را دوباره می‌زند و `ready` می‌شود؛ کارهای منتظر خودشان اجرا می‌شوند. هیچ تغییری در نرم‌افزارِ گره لازم نیست.
- **دلیلِ انتظار در صفحهٔ موشن:** `services.refresh` برای رندرِ «در صف» متنِ زندهٔ صفِ پردازش را می‌گذارد (`services._queue_reason` ⇐ `compute.queue._wait_reason`)، نه متنِ لحظهٔ ساختِ کار؛ پس اگر گره روشن ولی ابزارِ موشنش ناموفق باشد، همان دلیلِ دقیق («نصبِ خودکارِ «ابزارِ رندرِ موشن…» روی سرورِ پردازشِ «…» ناموفق بود…») دیده می‌شود.
- **آزمون:** `tests_frame_format.py` (تابع با node، نگهبانِ متنِ `render.mjs`، خودِ Remotion با ورودیِ قدیم/جدید، و رندرِ واقعیِ PNG/JPEG/ویدیو با فریمِ PNG).
