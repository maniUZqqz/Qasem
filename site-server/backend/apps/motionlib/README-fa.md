# اپِ کتابخانهٔ حرکت و مدل (motionlib)

> راهنمای توسعه‌دهنده (فارسی). مسیر: `backend/apps/motionlib/`. این فایل را هر کسی که اپ را تغییر می‌دهد باید به‌روز نگه دارد.

## این اپ چه می‌کند

**یک سرویسِ مشترک برای همهٔ جاهایی که شخصیت را حرکت می‌دهند.** مالک گفته بود حرکت‌های شخصیت «خیلی غیرطبیعی» است؛ این اپ حرکتِ واقعی (موشن‌کپچر و دست‌کلیدیِ
با مجوزِ تجاریِ آزاد) و مدل‌های انسان‌نما را در یک کتابخانه جمع می‌کند و برای هر فروشگاه بارگذاری، ساخت و خروجی (Blender و رُبلاکس) می‌دهد.

- **کتابخانه:** ۲۱۷ کلیپ (CMU، 100STYLE، Quaternius UAL CC0، NM Original) با دسته، برچسب، مدت، حلقه‌شدنی، حرکتِ ریشه، تماسِ پا، پیش‌نمایشِ mp4، و **مجوز + ذکرِ منبعِ هر کلیپ**؛ ۱۲ مدلِ انسان‌نمای CC0.
- **اسکلتِ مشترکِ NM-H22** (۲۲ استخوانِ VRM، ژستِ T، Y بالا، +Z جلو): هر منبعی (BVH/glTF/FBX/blend) به آن بازهدف‌گیری و از آن روی هر مدل پخش می‌شود (`processing/motionlib_core/retarget.py`).
- **پاک‌سازی:** نمونه‌برداریِ ۳۰fps، هموارسازی، جهتِ شروع، زمین، **رفعِ لغزشِ پا با IK**، حلقه‌کردن (`clean.py`، `pipeline.py`).
- **طبیعی‌ساز:** کراس‌فید، نفس، ریزحرکت، نگاهِ سر، قلابِ لب‌خوانی (Rhubarb ⇒ VRM)، جابه‌جاییِ وزن (`natural.py`).
- **بارگذاری** (BVH/GLB/glTF/VRM همین‌جا؛ FBX/OBJ/blend و اسکلت‌گذاریِ خودکار روی گره)، **سازندهٔ شخصیت** (بدنه + رنگ + قد)، **حرکت‌ساز** (نوارِ زمانی)، **خروجی** (blend/glb/fbx/بستهٔ R15) و **وارد کردن از Blender** (`.blend`).
- **اتصال‌ها:** up3d (بستهٔ دارایی با BVH)، ماسکوت/شخصیتِ برند (ژستِ `lib:<حرکت>@<ثانیه>`؛ تا ۲۴ «ژستِ طبیعی» با لحظهٔ گویای هر حرکت در همهٔ انتخابگرهای ژست — `puppet.natural_options`)، InstAI (API با `X-Api-Key`؛ کلاینت در مخزنِ InstAI).

## معماری و جریان

```
BVH/glTF/FBX/blend ──(بارگذاری یا ساختِ کتابخانه)──▶ بازهدف‌گیری ▶ پاک‌سازی ▶ NM-Clip (JSON+int16، ≈۱۵–۳۰KB) ─▶ سایت (فراداده + کلیپ + بندانگشتی)
                                                                                                   │
فایل‌های سنگین (BVH/FBX/GLB اصلی، blend، خروجی‌ها) ◀── سرورِ پردازش (C:\NM-Server\node-data\motionlib\…) ◀─ کارهای motionlib.* (Blender بی‌سر)
```

- **سایت فقط فراداده، کلیپِ فشرده، GLBِ سبک و بندانگشتی نگه می‌دارد** (دیسک کم است)؛ فایلِ کاملِ مدل‌های بارگذاری‌شده و دارایی‌های سنگین روی گره می‌ماند (`node_ref`).
- **ریاضی یک جاست:** `processing/motionlib_core/` (پایتونِ خالص + numpy) هم روی سایت (از راهِ `core.py` که `sys.path` را می‌گذارد) و هم روی گره (و داخلِ پایتونِ Blender) اجرا می‌شود؛ نسخهٔ TypeScriptِ مرورگر (`frontend/.../runtime/retarget.ts`) با دادهٔ طلاییِ پایتون آزموده می‌شود.
- **کارهای سنگین** با `compute.services.enqueue_durable` (نوعِ `motionlib.*`، ظرفیتِ `any`) در صفِ ماندگار می‌روند؛ اگر گره خاموش یا بدونِ Blender باشد کار نمی‌میرد (`motionlib_blocked`، `kind_unsupported`). نتیجه با `nodejobs.sync_pending` (Celery هر دقیقه + هنگامِ خواندنِ API) وارد می‌شود.
- **خروجی فقط با عاملِ تازه:** `motionlib_blocked` کارِ `motionlib.export` را به گره‌ای با `caps.motionlib.version` کمتر از ۱٫۱ نمی‌دهد. `nodejobs.public_result` گزارشِ عامل‌های قدیمی را نشانه می‌گذارد: بستهٔ رُبلاکسِ بی‌هندسه از فهرست و دانلود بیرون می‌رود و بقیه «ساختِ قدیمی» نشان داده می‌شوند (دیتابیس عوض نمی‌شود).
- **دیدپذیری:** `global` (کتابخانه) · `store` (اعضای فروشگاه) · `private` (فقط سازنده)؛ نوشتن فقط با دسترسیِ «محتوا»؛ بیننده فقط می‌خواند؛ `global` را فقط ابزارِ مدیریتی می‌سازد.
- **مجوز همیشه همراه است:** حرکتِ ساخته‌شده از چند کلیپ سخت‌گیرانه‌ترین مجوز و همهٔ ذکرِ منبع‌ها را می‌گیرد (`builder.merged_licence`).

## نقشهٔ فایل‌ها

- `__init__.py` — «کتابخانهٔ حرکت و مدل» (motionlib): یک سرویسِ مشترک برای همهٔ جاهایی که شخصیت را حرکت می‌دهند.
- `admin.py` — ثبتِ مدل‌های کتابخانهٔ حرکت و مدل در ادمینِ جنگو (فقط‌خواندنیِ تقریبی؛ ویرایشِ اصلی از پنل است).
- `apps.py` — پیکربندیِ اپِ Django «motionlib»: نام، برچسب و نامِ نمایشی.
- `builder.py` — سازندهٔ شخصیت و «حرکت‌ساز» (نوارِ زمانی).
- `catalog.py` — جست‌وجو، دیدپذیری، سریال‌سازی و بارگذاریِ «بسته»ی کتابخانه.
- `core.py` — دسترسی به هستهٔ مشترکِ ریاضی (``processing/motionlib_core``) از داخلِ Django.
- `exporters.py` — خروجی به Blender و رُبلاکس — اعتبارسنجیِ درخواست، ساختِ کارِ گره، و راهنمای فارسیِ وارد کردن.
- `ingest.py` — بارگذاریِ حرکت و مدل توسطِ کاربر — وارسیِ امن، بازهدف‌گیری و ذخیره.
- `models.py` — مدل‌های دیتابیسِ «کتابخانهٔ حرکت و مدل».
- `nodejobs.py` — کارهای سنگین روی سرورِ پردازش (Blender بی‌سر) از راهِ صفِ ماندگارِ compute.
- `puppet.py` — ژستِ دوبعدیِ عروسک (ماسکوت / شخصیتِ برند) از یک حرکتِ کتابخانه: «lib:<slug>@<ثانیه>».
- `sources.py` — شناسنامهٔ منبع‌ها و مجوزها — هر کلیپ و مدلِ کتابخانه به یکی از این منبع‌ها وصل است و مجوز/ارجاعش در پنل نشان داده می‌شود.
- `storage.py` — مسیرهای فایلِ کتابخانهٔ حرکت و مدل روی سایت (فقط فراداده، کلیپ‌های فشرده و پیش‌نمایش‌های کوچک).
- `tasks.py` — تسک‌های Celeryِ «کتابخانهٔ حرکت و مدل»: همگام‌سازیِ نتیجهٔ کارهای گره (هر دقیقه).
- `tests_api.py` — API ِ «کتابخانهٔ حرکت و مدل»: جست‌وجو و فیلتر، جزئیات و مجوزِ هر کلیپ، دادهٔ کلیپ/BVH/ژستِ دوبعدی، مدل‌ها، بارگذاریِ حرکت و مدل
- `tests_nodejobs.py` — کارهای سرورِ پردازش برای کتابخانهٔ حرکت: صفِ ماندگار، قراردادِ ورودی/خروجی، همگام‌سازیِ نتیجه (مدل، حرکت، خروجی، پیش‌نمایش)،
- `tests_puppet.py` — ژستِ دوبعدیِ عروسک از حرکتِ کتابخانه («lib:<slug>@<t>») و اتصال به موتورِ ماسکوت/شخصیتِ برند: نامِ معتبر، قراردادِ زاویه‌ها،
- `tests_support.py` — کمکِ آزمون‌های motionlib: ساختِ «بستهٔ کتابخانه»ی ساختگی (کلیپ‌های دست‌کلیدی + دو مدلِ ساختگی)، کاربر و فروشگاه، و پایهٔ آزمونِ API.
- `tests_up3d.py` — پل به «ویدیوی سه‌بعدی» (up3d): کلیپ‌های کتابخانه ⇒ بستهٔ دارایی (BVH + manifest) که دفترِ دارایی‌های موتور می‌پذیرد؛
- `up3d_bridge.py` — پل به «ویدیوی سه‌بعدی» (up3d): کلیپ‌های کتابخانه ⇒ بستهٔ دارایی (asset pack) از نوعِ «motion» با فایلِ BVH.
- `urls.py` — مسیرهای HTTP اپِ «motionlib» (پیشوند: /api/v1/): خواندنِ کتابخانه (motionlib/…) و نوشتنِ فروشگاه (stores/<id>/motionlib/…).
- `views.py` — API ِ «کتابخانهٔ حرکت و مدل» (همه زیرِ ``/api/v1/``).

**پوشهٔ `management/commands/`**

- `__init__.py` — بستهٔ پایتونیِ «commands»؛ جز علامتِ بسته بودن چیزِ دیگری در این فایل نیست.
- `motionlib_load_pack.py` — ``manage.py motionlib_load_pack <پوشه> [--up3d]`` — بستهٔ ساخته‌شده روی سرورِ پردازش (pack/) را به سایت می‌آورد.
- `motionlib_selftest.py` — ``manage.py motionlib_selftest`` — خودآزمونِ سریعِ هسته و کتابخانه (بدونِ شبکه و گره).

## مدل‌های دیتابیس

- `MotionClip` — کلیپ: نام، دسته، برچسب، نوع (mocap/keyframed/user/built)، منبع، **مجوز + ذکرِ منبع**، مدت، حلقه‌شدنی، حرکتِ ریشه، تماسِ پا، مسیرِ فایل/بندانگشتی/پیش‌نمایش، `node_ref`، دیدپذیری.
- `CharacterModel` — مدل: نوع (library/brand/uploaded/built)، آمارِ مش، `bone_map` (NM-H22 ⇒ نامِ استخوانِ مدل)، `rig_status`، گزارشِ وارسی، `build_params`، `glb` (پیش‌نمایشِ سبک)، `node_ref`، `is_brand` («شخصیتِ برندِ فروشگاه»: یکی در هر فروشگاه، با `PATCH … {is_brand: true}`؛ فقط مدلِ آماده با اسکلت؛ نمایشگر، خروجی و فهرستِ مدل‌ها آن را اول/پیش‌فرض می‌گیرند).
- `MotionTimeline` — سندِ «حرکت‌ساز» (نوارِ زمانی) + کلیپِ پخته‌شده.
- `AssetJob` — ردگیریِ کارِ سنگین روی گره (ورود، خروجی، پیش‌نمایش) با `uid` کارِ compute.

## API (همه زیرِ `/api/v1/`؛ توضیحِ کامل در بالای `views.py`)

خواندن (کاربرِ واردشده یا `X-Api-Key` با دامنهٔ `motionlib` — برای InstAI): `motionlib/`، `motionlib/clips/` (+ `<slug>/`، `data/`، `pose2d/`، `bvh/`)، `motionlib/models/` (+ `<slug>/glb/`)، `compose/`، `visemes/`، `sources/`، `howto/`، `builder/`، `files/…` (عمومی).
نوشتن (اعضای فروشگاه): `stores/<id>/motionlib/clips|models|models/build|timelines|bake|blend|exports|preview|jobs`.

## کارهای گره (processing/motionlib_jobs.py + motionlib_node/blender_ops.py)

`motionlib.ingest_model` (وارسی، اسکلت‌گذاریِ خودکار، GLBِ نرمال + پیش‌نمایشِ سبک + بندانگشتی)، `motionlib.ingest_motion`، `motionlib.import_blend`، `motionlib.export` (blend/glb/fbx/roblox + بازخوانیِ اعتبارسنج و راستی‌آزماییِ ژست در Blender)، `motionlib.preview` (mp4).
Blender همان ۴٫۵ LTSِ موتورِ سه‌بعدی است (`<data>/vendor/blender`)؛ فایلِ کاربر با `--factory-startup --disable-autoexec` باز می‌شود.

## ساختنِ کتابخانه (یک‌باره، روی سرورِ پردازش)

`processing/motionlib_node/fetch_sources.py` (دانلود: CMU از آینهٔ GitHub، 100STYLE با HTTP Range از Zenodo، Quaternius از Poly Pizza و GitHub) ⇒ `build_library.py` (بازهدف‌گیری و پاک‌سازی ⇒ `pack/`) ⇒ `build_previews.py` (mp4 و بندانگشتی با Blender) ⇒ روی سایت: `python manage.py motionlib_load_pack <pack> --up3d`.

## اگر خواستید X را عوض کنید ⇒ این فایل‌ها

- **منبع/مجوزِ تازه** ⇒ `sources.py` (و `fetch_sources.py`/`build_library.py` برای دریافت و پردازش).
- **حرکتِ دست‌کلیدیِ تازه** ⇒ `processing/motionlib_core/author.py` (`_clips`) سپس `build_library.py --only author`.
- **قاعدهٔ بازهدف‌گیری/نگاشتِ استخوان** ⇒ `processing/motionlib_core/retarget.py` (+ همان در `runtime/retarget.ts`؛ دادهٔ طلایی را با `frontend/tests/fixtures/gen_motionlib_golden.py` بسازید).
- **سقف‌های بارگذاری** ⇒ `ingest.LIMITS` (یا `settings.NM_MOTIONLIB_LIMITS`).
- **قالبِ خروجی/رُبلاکس** ⇒ `exporters.py`، `processing/motionlib_node/blender_ops.py` (`to_r15`، `op_export`)، `processing/motionlib_core/roblox.py` (حدّ‌ها).
- **اتصال به up3d** ⇒ `up3d_bridge.py` + `up3d-engine/engine/rigs/nmh22.json` (و کپیِ `processing/engine/rigs/`).

## آزمون‌ها

`python manage.py test apps.motionlib` (API، بارگذاری، دیدپذیری، سازنده، حرکت‌ساز، کارهای گره با گرهٔ شبیه‌سازی‌شده، up3d، ژستِ عروسک)؛ هستهٔ ریاضی: `python -m unittest tests.test_motionlib_core` در `processing/`؛ مرورگر: `frontend/tests/motionlib-runtime.test.ts` (esbuild + node)؛ Blender: `processing/tests/test_motionlib_jobs.py` (اگر Blender باشد).

## نکته‌ها و تله‌ها

- `bpy` فقط در `blender_ops.py` است؛ هسته هرگز bpy را وارد نمی‌کند.
- واردکنندهٔ glTFِ Blender: انیمیشن‌های داخلِ فایل و ژستِ پیش‌فرضِ گره‌ها را پاک کنید (`clear_animations`)، ماتریس‌های جهانی را بعد از وارد کردن `update()` کنید، و چرخشِ ماتریسِ مقیاس‌دار را با `rot_of` بگیرید (ریشهٔ ×۱۰۰ی FBX2glTF).
- بعضی مدل‌ها (Quaternius) پای IK دارند که زیرِ ساق نیست: `retarget.detached_bones/solve_locations` جابه‌جایی می‌دهد.
- فایل‌های `.blend` و `.fbx` را روی سایت هرگز باز نکنید؛ فقط روی گره.
- `tags` یک JSONField است و SQLite متنِ آن را با گریزِ یونیکد (`\uXXXX`) نگه می‌دارد؛ جست‌وجوی برچسبِ فارسی با `catalog._tag_q` (هر دو شکل) است، نه `tags__icontains` ِ خام.
- آزمون‌ها پایگاهِ موقتشان را در TMPDIR می‌سازند؛ روی سرور با `TMPDIR=/root/stage/<کلید>-tmp` اجرا کنید (`/root/nm-disk-emergency.sh` فایل‌های `/tmp/nm-test-*` را وسطِ آزمون پاک می‌کند).
- «ژستِ طبیعی»: `puppet.peak_time` لحظه‌ای را برمی‌دارد که دست‌وپا بیشترین فاصله را از حالتِ آویزان دارند (۶ نمونه در ثانیه)؛ فهرست تا تغییرِ کتابخانه (تعداد + آخرین `updated_at`) کَش می‌شود.

## نکته‌های ۱۲/۱۹
- فهرستِ `GET motionlib/models/` هم `bone_map` و `build_params` دارد (نمایشگرِ سه‌بعدیِ پنل مدل را از فهرست می‌گیرد؛ بی این دو اسکلت «ناشناخته» دیده می‌شد و رنگ‌های سازنده اعمال نمی‌شد).
- بندانگشتی/پیش‌نمایشِ عمومی (`motionlib/files/…`) سقفِ درخواستِ جدا دارد: `PublicFilesThrottle` (پیش‌فرض ۹۰۰ در دقیقه برای هر IP؛ `THROTTLE_MOTIONLIB_FILES` در .env)، چون شبکهٔ کتابخانه یک‌جا تا ۲۰۰ تصویر می‌خواهد و سقفِ عمومیِ anon (۳۰ در دقیقه) آن‌ها را با 429 رد می‌کرد.

## اصلاحیهٔ بازبینی ۰۹/۲۹
- **مجوزِ ترکیب** (`builder.merged_licence`): سخت‌گیرانه‌ترین جزء طبقِ `LICENCE_RANK` (user-upload > brand > CC-BY-4.0 > CMU-free-use > NM-Original > CC0-1.0)؛ مجوزِ ناشناخته = user-upload؛ هشدارِ «بارگذاریِ کاربر» در ذکرِ منبع می‌ماند؛ `stats.source_licences` همهٔ اجزا را نشان می‌دهد.
- **InstAI**: `manage.py motionlib_issue_key --store <N> --env-file /etc/instai/instai.env --url http://127.0.0.1:8040` کلیدِ دامنهٔ `motionlib` می‌سازد (فقط نماهای خواندنی؛ نماهای نوشتنیِ فروشگاه کلیدِ API نمی‌پذیرند) و NM_MOTIONLIB_URL/KEY را در env می‌نویسد؛ سپس `systemctl restart instai-web`. چرخش = اجرای دوباره (کلیدِ قبلیِ هم‌نام باطل می‌شود).
- **پیامِ کارها**: `nodejobs.node_status()` (همان که سرصفحه نشان می‌دهد) و `queued_text()`؛ دیگر همیشه «خاموش است» نمی‌گوید.
- **انسان‌نما نیست**: گره پیش از اسکلت‌گذاری `bodyshape.humanoid_shape` را می‌سنجد ⇒ `rig_status=not_humanoid` + دلیل؛ اگر عاملِ قدیمی بی `shape_check` مشِ زیرِ ۲۰۰ مثلث را اسکلت‌گذاری کرده باشد، سایت همان را `not_humanoid` می‌کند. محدودیت: شخصیت‌های «چیبی» (سرِ پهن‌تر از شانه) هم رد می‌شوند؛ آن‌ها را اسکلت‌دار بارگذاری کنید.
- **نام‌ها**: `ingest.clip_label` (نامِ کاربر روی کلیپ‌های FBX/blend؛ چندحرکتی ⇒ «نام — Walk»)؛ در خروجی نامِ فارسیِ Action حفظ (`motionlib_core.naming`)، رُبلاکس ASCII (`Motion_01` …) با نگاشت در `report.roblox.action_names`.
- **خروجیِ GLB**: `blender_ops.strip_stray_objects` شکلِ استخوان و Emptyهای بی‌فرزند را پاک می‌کند؛ `glb_file_stats` مش/مثلث/ریشهٔ خالی را از JSON ِ فایل می‌شمارد. Icosphereِ پس از وارد کردن در Blender ساختهٔ واردکنندهٔ glTF است (مجموعهٔ glTF_not_exported).
- **کاتالوگ**: قد به متر با `ingest.normalized_height` (همان قاعدهٔ `normalize_units` ِ خروجی؛ قدِ خام در `report.raw_height_units`)، نامِ یکتا با `catalog.dedupe_clip_names` (هر دو در `load_pack` و مهاجرتِ 0002)، بندانگشتیِ مدل با `manage.py motionlib_model_thumbs` (Blenderِ vendored ِ up3d روی سایت، زیرِ /root/nm-heavy.lock؛ هر مدل چند ثانیه) و در بارگذاریِ دوبارهٔ بسته حفظ می‌شود.
- **حذفِ مدل**: `storage.remove_empty_dir` پوشهٔ `models/<slug>/` را هم برمی‌دارد.
- **up3d**: `up3d-engine/up3d/templates.NATURAL_FOR` و `up3d_bridge.natural_slugs` (این کلیپ‌ها همیشه در بسته‌اند؛ کلیپِ حلقه‌شدنی تا ۳۰ ثانیه). از ۴٫۵۶ فقط `idle` جایگزین می‌شود: کلیپ‌های دست‌تکان‌دادن/شست انگشت ندارند و دست از قابِ عمودی بیرون می‌رود.
- **جای فایل‌ها**: روی سایت فقط کلیپ‌های فشرده، GLBِ سبک، بندانگشتی و MP4ِ کوتاه (≈۳۳ مگابایت)؛ بقیه روی گره.
- آزمون: `tests_fixes.py` و در processing `tests/test_motionlib_shape_names.py`.

### اصلاحیهٔ ۱۴۰۵/۱۰/۰۱ — خروجیِ رُبلاکس

- **علت:** `to_r15` مش را با `o.parent = None` از آرماتور جدا می‌کرد. در مدل‌های FBX2glTF چرخش و مقیاسِ ×۱۰۰ روی آرماتور است؛ مش در فضای خودش می‌ماند ولی اسکلتِ R15 در فضای جهانی ساخته می‌شد. «قد»ی که اعتبارسنج می‌دید در واقع ژرفای مشِ خوابیده بود.
- **اعتبارسنجی:** هر خروجی (blend، glb، fbx، رُبلاکس) در صحنهٔ تازه باز و جای رأس‌های پوست‌دارش در ژستِ استراحت و ۴ فریم از هر حرکت (تا ۴ حرکت) با مدلِ منبع مقایسه می‌شود (`report.checks[].detail.geometry`، درصدِ قد). حدها: `geomcheck.TOL` و برای تبدیل به R15 `TOL_R15_SOURCE` (R15 مهره‌ها و ترقوهٔ کمتری دارد؛ چند درصد اختلاف هنگامِ حرکت ذاتی است).
- **فایلِ خراب** تحویل نمی‌شود: `report.failed` + هشدارِ فارسی؛ اگر هیچ فایلِ سالمی نماند کار «ناموفق» است (`nodejobs._finish_export`، `_done_message`).
