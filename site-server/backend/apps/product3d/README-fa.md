# اپِ «مدل سه‌بعدی از عکس محصول» (product3d)

> راهنمای توسعه‌دهنده (فارسی). مسیر: `backend/apps/product3d/`. هر کس اپ را تغییر می‌دهد باید این فایل را به‌روز نگه دارد. معماریِ کامل و گردشِ سرورِ پردازش: [`docs/product3d/README-fa.md`](../../../docs/product3d/README-fa.md).

## این اپ چه می‌کند

از **یک تا شش عکسِ محصول** (بارگذاری یا عکسِ محصول/کتابخانهٔ عکسِ فروشگاه) یک **مدلِ سه‌بعدیِ تمیز و بافت‌دار با اندازهٔ واقعی** می‌سازد و خروجی‌های GLB، USDZ (AR آیفون)، FBX، OBJ و Blender، ویدیوی چرخان و چهار زاویه می‌دهد. هر بار ساختن یک «مدل» (`Product3D`) است.

- کارِ سنگین (حذفِ پس‌زمینه، تبدیلِ تصویر به سه‌بعدی با TripoSR یا Hunyuan3D-2 mini، Blender) روی **سرورِ پردازش** انجام می‌شود: کارِ `product3d.build` در صفِ ماندگار (`compute`) می‌ماند؛ گره خاموش یا در حالِ نصب باشد کار منتظر می‌ماند و **متنِ فارسیِ انتظار** نشان داده می‌شود (`services.waiting_text`).
- **دارایی‌ها روی سرورِ پردازش می‌مانند** (دیسکِ سایت کم است). روی سایت فقط «بستهٔ وب» (`web.glb`، `web.usdz`، `poster.jpg`، `angle_*.jpg`، `turntable.mp4`، `result.json`؛ سقفِ ~۱۴ مگابایت و با توجه به جای خالیِ دیسک) نگه داشته می‌شود. فایل‌های بزرگ را «درخواستِ دریافت» (`Product3DPull`، کارِ `product3d.fetch`) چند روز به سایت می‌آورد و نگهبان پاکشان می‌کند.
- کنترلِ کیفیت (`processing/product3d/p3d_qc.py`) امتیازِ ۰..۱۰۰، حکمِ فارسی (عالی/خوب/قابل‌قبول/ضعیف)، مشکل‌ها و پیشنهادها (`retry_alt` «دوباره با مدلِ جایگزین»، `add_photos` «عکسِ بیشتر»، `give_dims`، `new_photo`) می‌دهد؛ دکمه‌های پنل همان‌ها را اجرا می‌کنند (`services.retry`).
- استفاده در NM: نمایشگرِ سه‌بعدیِ تنبل (model-viewer) در پنل؛ صفحهٔ عمومیِ iframe-پذیر و کدِ جاسازی برای سایت/لندینگ/کاتالوگ (`public.py`)؛ زاویه‌ها و ویدیو ⇒ کتابخانهٔ عکسِ فروشگاه و سطلِ رسانهٔ ادیتور (ورودیِ پوستر و ریل: `services.add_to_library`)؛ مدل ⇒ دارایی (`product`/`file`) در «بسته‌های داراییِ» ویدیوی سه‌بعدی up3d (`services.register_up3d_prop`).

## نقشهٔ فایل‌ها

- `admin.py` — ثبتِ مدل‌های اپ در ادمین (برای پشتیبانی).
- `apps.py` — پیکربندیِ اپِ Django «product3d».
- `management/commands/product3d_selftest.py` — آزمونِ پذیرشِ گره‌ها: کارِ `product3d.selftest` (بطریِ ساختگی از همهٔ لوله) را برای هر گرهٔ آماده می‌گذارد و چک‌ها را چاپ می‌کند (`manage.py product3d_selftest`؛ کد خروج ۰ = گذشت).
- `models.py` — `Product3D` (مدل + وضعیت + گزارش + جدولِ فایل‌ها) و `Product3DPull` (درخواستِ دریافتِ فایل از سرورِ پردازش).
- `services.py` — منطقِ سایت: `create`، `retry`، `refresh`، `ingest`، `request_pull`، `sweep`، `add_to_library`، `register_up3d_prop`، `set_public`، `run_dict`، `public_dict` و متن‌های انتظار/خطا.
- `views.py` / `urls.py` — API پنل (`/api/v1/stores/<id>/product3d/…`) و مسیرهای عمومی (`/api/v1/p3d/…`).
- `public.py` — صفحهٔ عمومیِ نمایش (`/api/v1/p3d/<token>/view/`)، JSON ِ عمومی و کتابخانهٔ model-viewer.
- `tasks.py` — نگهبانِ دوره‌ایِ هر ۳ دقیقه (`apps.product3d.tasks.sweep`): نتیجهٔ کارهای تمام‌شده را بی‌حضورِ کاربر به سایت می‌آورد و دریافت‌های منقضی را پاک می‌کند.
- `vendor/model-viewer.min.js` — model-viewer ۴٫۴٫۰ (Google، **Apache-2.0**؛ متنِ مجوز در `vendor/LICENSE-model-viewer.txt`). از npm (`@google/model-viewer@4.4.0`، `dist/model-viewer.min.js`) بدونِ تغییر؛ از همین سرور سرو می‌شود (بدونِ CDN؛ از ایران هم کار می‌کند).
- `tests.py` — API، صف و انتظار، گردشِ کامل با «گرهٔ» شبیه‌سازی‌شده، تلاشِ دوباره، دریافتِ فایل، صفحهٔ عمومی، کتابخانه، دارایی up3d، قاعده‌های صف.
- `tests_embed.py` — بلوکِ «مدل سه‌بعدی» در سایت‌ساز (`projects.builder`): تبدیلِ پیوند/کدِ iframe/توکن به نشانیِ امن، ردِ ورودیِ ناامن، رندرِ iframe ِ تنبل و جای‌نگهدارِ بوم؛ و QR ِ «سه‌بعدی و AR» در کاتالوگِ استودیوی طراحی.
- `tests_sizes.py` — اندازهٔ واقعی از مشخصاتِ محصول (`size_hints`، `auto_dims`)، API ِ `size-hints` و پرشدنِ خودکارِ `dims_cm` هنگامِ ساخت.
- `tests_wait.py` — سقفِ انتظارِ یک‌هفته‌ای کارِ ساخت و پیامِ فارسی پس از تمام شدنِ مهلت.
- `tests_pipeline.py` — لولهٔ سرورِ پردازش: ریاضیِ مش، آماده‌سازیِ عکس، حکمِ کیفیت؛ و (اگر Blender هست) اجرای واقعیِ build/render/encode، **اعتبارسنجی با ورودِ دوباره در Blender** و لولهٔ کامل با موتورِ synthetic.

## مدل‌های دیتابیس

- `Product3D` — فیلدها: `store`، `product`، `created_by`، `parent` (تلاشِ پیشین)، `title`، `engine`، `quality`، `state`، `params`، `photos`، `job_uid`، `progress`، `message`، `error`، `result` (QC و زمان‌ها)، `files` ({نام: bytes/sha256/role/where=site|node/rel})، `token` (نشانیِ عمومیِ غیرقابل‌حدس + کلیدِ دارایی)، `is_public`، `node_name`، `attempt`.
- `Product3DPull` — `model`، `names`، `job_uid`، `state`، `progress`، `message`، `error`، `files`، `expires_at`.

مهاجرت: `migrations/0001_initial.py`. تغییرِ فیلد ⇒ در `backend/`: `../venv/bin/python manage.py makemigrations product3d` (روی سرورِ زنده فقط از راهِ پروتکلِ استقرار؛ پیش از migrate از دیتابیس با sqlite3 backup نسخه بگیرید).

## مسیرهای API (پیشوند `/api/v1/`)

| مسیر | کار |
|---|---|
| `GET stores/<id>/product3d/` | مدل‌ها (`?product=<id>`) + گزینه‌ها + وضعیتِ سرورِ پردازش |
| `GET stores/<id>/product3d/status/` | فقط وضعیتِ سرورِ پردازش |
| `GET stores/<id>/product3d/size-hints/?product=<id>` | اندازه‌های واقعیِ پیشنهادی از مشخصاتِ محصول (`hints`) و اندازه‌های بی‌ابهامی که خودکار پر می‌شوند (`auto`) |
| `POST stores/<id>/product3d/models/` | multipart: `photos[]`، `refs` (JSON: `product_image:12`، `photo:3`)، `product_id`، `title`، `engine`، `quality`، `material`، `dims_cm`، `accept_territory` |
| `GET/DELETE stores/<id>/product3d/models/<pk>/` | یک مدل (وضعیت تازه می‌شود و کارِ تمام‌شده به سایت می‌آید) / حذف (فایل‌های سایت + کارِ `product3d.drop` برای داراییِ گره) |
| `POST …/models/<pk>/<action>/` | `cancel`، `retry` (`engine`، `accept_territory`، `photos[]`؛ موتورِ ناآماده ⇐ ۴۰۹ `engine_not_ready`)، `pull` (`names`)، `library`، `up3d` (فقط مدیرِ سامانه؛ بقیه ۴۰۳ `up3d_admin_only`)، `public`، `unpublish` |
| `GET p3d/<token>/`، `p3d/<token>/view/`، `p3d/model-viewer.min.js` | عمومی (بی‌ورود)؛ فقط مدل‌هایی که مالک «نمایشِ عمومی» کرده |

## نکته‌های مهم

- **مجوزِ موتورها:** TripoSR = MIT (پیش‌فرض، برای همه). Hunyuan3D-2 mini = مجوزِ جامعهٔ Tencent: رایگانِ تجاری **به‌جز اتحادیهٔ اروپا، بریتانیا و کرهٔ جنوبی** و بالای ۱ میلیون کاربرِ ماهانه نیازمندِ مجوزِ جدا. چون NM برای همه است، پیش‌فرض نیست و بدونِ تأییدِ قلمرو (`accept_territory`) هم سایت (`clean_params`) هم گره (`product3d_jobs.run_build`) رد می‌کنند.
- **کار هرگز بی‌پایان منتظر نمی‌ماند:** `compute.services.product3d_blocked` کار را تا آماده‌شدنِ محیط/موتور در صف نگه می‌دارد؛ `waiting_text` دلیلش را فارسی می‌گوید (گره خاموش، نرم‌افزارِ قدیمی در حالِ به‌روزرسانی، نصبِ Blender/TripoSR، نصبِ شبانهٔ مدلِ جایگزین).
- **اندازهٔ واقعی:** اگر کاربر اندازه نداد و محصول مشخصهٔ تک‌مقداریِ ابعاد با واحد دارد (مثلاً «ارتفاع (cm): 22») `create` همان را به کار می‌برد (`services.size_hints` / `auto_dims`).
- **سقفِ انتظار:** کارِ ساخت `max_wait_s = BUILD_MAX_WAIT_S` (یک هفته) دارد؛ بعدش ناموفق با پیامِ فارسی (`error_fa`) و «دوباره بساز».
- **کاتالوگ:** `public_view_urls(store, ids)` ⇐ نشانیِ نمایشگرِ مدل‌های عمومی برای QR ِ «سه‌بعدی و AR» در صفحهٔ هیروی کاتالوگِ استودیوی طراحی (`design_studio.products.snapshot` + `catalog_pages.hero`).
- **آزمونِ پذیرشِ گره:** `compute/selftests/product3d.py` (`product3d` و `product3d_build`).
- **سایت‌ساز:** بلوکِ `model3d` در `projects/builder` (catalog + render + css + نمادِ cube) به صفحهٔ عمومیِ همین اپ iframe می‌زند.
- **قاعده‌های زمانیِ پردازش** (`compute.rules`): `product3d.build` در دستهٔ «تصویر و رندر» است؛ `product3d.fetch/drop` معاف‌اند (دانلودِ خواستهٔ کاربر).
- دیسکِ سایت: بسته‌های بزرگ‌تر از ۴ مگابایت با آپلودِ ازسرگیرِ `compute.transfer` می‌آیند که اگر جای خالی کمتر از ۳ گیگابایت بماند رد می‌کند؛ مدل در آن حالت هم موفق می‌شود و فایل «روی سرورِ پردازش» می‌ماند (`files[...].why == "disk"`).
- **اصلاحاتِ بازبینیِ ۰۹/۲۹:** `num_text` (رقمِ فارسی/عربی و «٫» در اندازه‌ها؛ متنِ غیرعددی ⇐ خطای `dims`)، `public_base` از `UPMARKET_PUBLISHING`،
  `engine_ready` / `engines_ready` / `_require_engine` (موتورِ جایگزین فقط وقتی روی گره‌ای آماده است)، `can_use_up3d` (فقط `is_staff`)، و در `run_dict`:
  `alt_ready`، `alt_wait`، `actions_ready`، `can_up3d` (با `user` از `views._rd`). جزئیات: `docs/product3d/README-fa.md` بخشِ «اصلاحاتِ بازبینی».

## پیش‌بررسی و حکمِ «ناموفق» (۱۴۰۵/۱۰/۰۱)

- `services.check_sources` پیش از صف عکس‌ها را با `processing/product3d/p3d_source.py` می‌سنجد. اگر همهٔ عکس‌ها نامناسب باشند پاسخ ۴۰۰ با `code=bad_source` و دلیلِ فارسی است؛ هشدارِ هر عکس در `photos[].note` می‌آید و پنل نشان می‌دهد.
- اگر گره حکمِ `failed` بدهد، `ingest` وضعیت را `FAILED` می‌کند: گزارش و پیش‌نمایش می‌ماند، ولی نمایشِ عمومی، کتابخانه و دریافتِ فایل بسته است و «دوباره بساز» باز.
- آزمون: `BadSourceAndBrokenModelTests`، `SourceCheckTests`، `SolidMeshTests`.
