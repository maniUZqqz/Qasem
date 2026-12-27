# اپِ ویدیوی سه‌بعدی (up3d)

> راهنمای توسعه‌دهنده (فارسی). مسیر: `backend/apps/up3d/`. این فایل را هر کسی که اپ را تغییر می‌دهد باید به‌روز نگه دارد؛ بخشِ «نقشهٔ فایل‌ها»، مدل‌ها، مسیرها و تسک‌ها از روی کد ساخته شده‌اند.

## این اپ چه می‌کند

پنلِ «ویدیوی سه‌بعدی» NM: پروژه، نسخهٔ صحنه، کار و کارگر. موتورِ سه‌بعدی (Blender/رندر) مستقل از NM است (پوشهٔ `up3d-engine/` ریشهٔ پروژه) و کارگرِ رندر با پروتکلِ `/3d/api/worker/` کار می‌گیرد.
- منطق: `services.py`؛ API پنل (ری‌اکت) زیرِ `/api/v1/up3d/` (`api.py`، `api_urls.py`، `panel.py`)؛ پروتکلِ کارگر و فایل‌های سه‌بعدی زیرِ `/3d/` (`urls.py`).
- فرمان‌ها: `up3d_setup` (راه‌اندازیِ اولیه)، `up3d_orchestrator` (برنامه‌ریزی/آماده‌سازیِ کارها)، `up3d_import_legacy` (واردکردنِ پنلِ مستقلِ قدیمی).
- `apps.py`: گویندگیِ سه‌بعدی از لایهٔ تلفظِ فارسیِ NM رد می‌شود.

## نقشهٔ فایل‌ها

- `admin.py` — ثبتِ مدل‌های اپِ «up3d» در ادمینِ جنگو (/admin/): AiSettings، Project، SceneVersion، Job، Worker، Upload.
- `api.py` — REST API (DRF) — زیرِ /api/v1/up3d/ (api_urls.py). پروتکلِ کارگر زیرِ /3d/api/worker/ (urls.py).
- `api_urls.py` — نشانی‌های JSON ِ پنلِ «ویدیوی سه‌بعدی» — زیرِ /api/v1/up3d/ (config/urls.py):
- `apps.py` — پیکربندیِ اپِ «ویدیوی سه‌بعدی» (up3d).
- `models.py` — مدل‌های دیتابیسِ اپِ «up3d»: هر کلاسِ Model یک جدول است (AiSettings، Project، SceneVersion، Worker، Job، Upload). تغییرِ فیلد ⇒ python manage.py makemigrations و migrate.
- `panel.py` — نماهای JSON ِ پنلِ ری‌اکت — جایگزینِ صفحه‌های HTML ِ قدیمی (views.py).
- `services.py` — منطقِ پنل: پروژه، نسخهٔ صحنه، کار، کارگر. وب‌ها و API فقط این‌ها را صدا می‌زنند.
- `urls.py` — نشانی‌های «ویدیوی سه‌بعدی» که باید بی‌سرآیندِ احراز هویت زیرِ /3d/ بمانند (config/urls.py: path("3d/", ...)):

**پوشهٔ `management/commands/`**

- `up3d_import_legacy.py` — واردکردنِ داده‌های پنلِ مستقلِ قدیمیِ UpMarket 3D (data/up3d.sqlite3) به جدول‌های up3d_* ِ همین دیتابیس.
- `up3d_orchestrator.py` — هماهنگ‌کنندهٔ کارها (نیمهٔ پنل): برنامه‌ریزی، آماده‌سازی (صدا/لب/برچسب)، کنترلِ کیفیت و مونتاژ. رندرِ سنگین این‌جا نیست؛ کارگرها انجامش می‌دهند.
- `up3d_setup.py` — راه‌اندازیِ اولیه: کاربرِ مدیر، کارگرِ محلی، تنظیماتِ AI (اختیاری از متغیرهای محیطی).

## اگر خروجیِ سه‌بعدی خوب نبود، کجا را ببینم؟ (۴٫۵۶)

- **دست و انگشت**: `up3d-engine/engine/up3d_engine/products.py` (`held_by_edge`، `edge_grasp`، `fit_fingers`) و `rig.py` (`_curl_axes`، `lean_for`). گزارشِ هر رندر `grasp_mm` را دارد: بالای ۱۵ هشدار، بالای ۳۵ خطا.
- **نوارِ سوخته روی بدن**: نوری از مجری رد شده؛ `tests_presenter.LightTests` نامش را می‌گوید.
- **لباس**: `assets/characters/<مجری>/manifest.json`؛ لباس‌های ممنوع در `tests_presenter.NEVER`.
- **کالا بریده یا تار**: `up3d/templates_ad.py` ⇐ `fit_height` و `engine/up3d_engine/camera.py` ⇐ `product_fstop`.
- **شکلِ کالا اشتباه است**: `up3d/shape.py` ⇐ `shape_for`.
- **صدا نیامد**: `own_voice.py`؛ دلیل در لاگِ همان کار است.
- هر تغییرِ `up3d-engine/` را در `processing/` هم بزنید؛ `tests_camera_floor.NodeCopyTests` دو رونوشت را می‌سنجد.
- عکسِ کوچکِ دارایی کهنه شد؟ `POST /api/v1/up3d/assets/thumbnails/` با `{kind, ids}`.

## مدل‌های دیتابیس

- `AiSettings` (`models.py`) — فیلدها: `enabled`، `base_url`، `api_key`، `model`، `temperature`، `tts_enabled`، `tts_model`، `tts_base_url`، `tts_api_key`، `updated`
- `Project` (`models.py`) — فیلدها: `uid`، `title`، `brief`، `owner`، `current`، `poster`، `created`، `updated`
- `SceneVersion` (`models.py`) — فیلدها: `project`، `number`، `document`، `source`، `note`، `valid`، `report`، `created`
- `Worker` (`models.py`) — فیلدها: `name`، `token`، `enabled`، `profiles`، `capabilities`، `stats`، `last_seen`، `jobs_done`، `created`
- `Job` (`models.py`) — فیلدها: `uid`، `project`، `version`، `kind`، `profile`، `params`، `state`، `owner`، `worker`، `progress`، `frames_done`، `frames_total` …
- `Upload` (`models.py`) — فیلدها: `uid`، `kind`، `name`، `path`، `size`، `owner`، `created`

تغییرِ فیلد یا مدلِ تازه ⇒ در پوشهٔ `backend/`: `../venv/bin/python manage.py makemigrations up3d` و سپس `migrate` (روی سرورِ زنده فقط از راهِ پروتکلِ استقرار؛ پیش از migrate از دیتابیس با sqlite3 backup نسخه بگیرید).

## مسیرهای API

- `/api/v1/up3d/dashboard/` ⇒ `dashboard`
- `/api/v1/up3d/status/` ⇒ `status`
- `/api/v1/up3d/templates/` ⇒ `templates_list`
- `/api/v1/up3d/catalog/` ⇒ `catalog`
- `/api/v1/up3d/assets/thumbnails/` ⇒ `asset_thumbnails`
- `/api/v1/up3d/asset-packs/` ⇒ `asset_packs`
- `/api/v1/up3d/asset-packs/example.zip` ⇒ `asset_pack_example`
- `/api/v1/up3d/asset-packs/<str:pack_id>/toggle/` ⇒ `asset_pack_toggle`
- `/api/v1/up3d/asset-packs/<str:pack_id>/` ⇒ `asset_pack_delete`
- `/api/v1/up3d/workers/` ⇒ `workers`
- `/api/v1/up3d/workers/bundle.zip` ⇒ `worker_bundle`
- `/api/v1/up3d/workers/<int:pk>/toggle/` ⇒ `worker_toggle`
- `/api/v1/up3d/workers/<int:pk>/start-worker.bat` ⇒ `worker_bat`
- `/api/v1/up3d/upload/` ⇒ `upload`
- `/api/v1/up3d/token/` ⇒ `api_token`
- `/api/v1/up3d/video-projects/` ⇒ `projects`
- `/api/v1/up3d/projects/` ⇒ `projects`
- `/api/v1/up3d/video-projects/<int:pk>/` ⇒ `project_detail`
- `/api/v1/up3d/video-projects/<int:pk>/plan/` ⇒ `project_plan`
- `/api/v1/up3d/video-projects/<int:pk>/scene/` ⇒ `project_scene`
- `/api/v1/up3d/video-projects/<int:pk>/edit/` ⇒ `project_edit`
- `/api/v1/up3d/video-projects/<int:pk>/preview/` ⇒ `project_preview`
- `/api/v1/up3d/video-projects/<int:pk>/render/` ⇒ `project_render`
- `/api/v1/up3d/video-projects/<int:pk>/export/` ⇒ `project_export`
- `/api/v1/up3d/video-projects/<int:pk>/contact/` ⇒ `project_contact`
- `/api/v1/up3d/video-projects/<int:pk>/result/` ⇒ `project_result`
- `/api/v1/up3d/scenes/` ⇒ `scenes`
- `/api/v1/up3d/scenes/<int:pk>/render/` ⇒ `project_preview`
- `/api/v1/up3d/validate/` ⇒ `validate_doc`
- `/api/v1/up3d/jobs/` ⇒ `jobs_list`
- `/api/v1/up3d/jobs/<int:pk>/` ⇒ `job_detail`
- `/api/v1/up3d/jobs/<int:pk>/cancel/` ⇒ `job_cancel`
- `/api/v1/up3d/jobs/<int:pk>/allow-cpu/` ⇒ `job_allow_cpu`
- `/api/v1/up3d/assets/` ⇒ `assets`
- `/api/v1/up3d/asset-preview/<str:kind>/<str:asset_id>/` ⇒ `asset_preview`
- `/api/v1/up3d/asset-preview/<str:kind>/<str:asset_id>/file/` ⇒ `asset_preview_file`
- `/api/v1/up3d/estimate/` ⇒ `estimate`
- `/3d/asset-file/<str:kind>/<str:asset_id>/<str:name>` ⇒ `asset_file` (GET) در `api.py`
- `/3d/api/worker/heartbeat/` ⇒ `w_heartbeat`
- `/3d/api/worker/bundle/` ⇒ `w_bundle`
- `/3d/api/worker/claim/` ⇒ `w_claim`
- `/3d/api/worker/jobs/<int:pk>/package/` ⇒ `w_package`
- `/3d/api/worker/jobs/<int:pk>/progress/` ⇒ `w_progress`
- `/3d/api/worker/jobs/<int:pk>/upload/` ⇒ `w_upload`
- `/3d/api/worker/jobs/<int:pk>/finish/` ⇒ `w_finish`
- `/3d/^files/jobs/(?P<path>.*)$` ⇒ `serve`
- `/3d/^files/uploads/(?P<path>.*)$` ⇒ `serve`

## فرمان‌های مدیریتی

- `python manage.py up3d_import_legacy` — واردکردنِ داده‌های پنلِ مستقلِ قدیمیِ UpMarket 3D (data/up3d.sqlite3) به جدول‌های up3d_* ِ همین دیتابیس.
- `python manage.py up3d_orchestrator` — هماهنگ‌کنندهٔ کارها (نیمهٔ پنل): برنامه‌ریزی، آماده‌سازی (صدا/لب/برچسب)، کنترلِ کیفیت و مونتاژ. رندرِ سنگین این‌جا نیست؛
- `python manage.py up3d_setup` — راه‌اندازیِ اولیه: کاربرِ مدیر، کارگرِ محلی، تنظیماتِ AI (اختیاری از متغیرهای محیطی).

## آزمون‌ها

4 فایلِ آزمون با حدودِ 95 آزمون. اجرا (روی سرور، سنگین است ⇒ زیرِ قفل): 

```
cd /var/www/NM/upmarket/backend
flock -w 3600 /root/nm-heavy.lock ../venv/bin/python -X utf8 manage.py test apps.up3d --noinput
```

## اگر خواستید X را عوض کنید ⇐ این فایل‌ها

- مرحلهٔ تازه در پروژه/کار ⇒ `services.py`.
- نشانیِ پنل ⇒ `api_urls.py` + `panel.py`/`api.py`؛ نشانیِ کارگر ⇒ `urls.py`.

## کالای واقعی و صدای خودی (۴٫۵۶)

- موتور دو رونوشت دارد: `up3d-engine/` و `processing/`. هر تغییرِ `engine/` و `assets/` در هر دو (آزمون: `tests_camera_floor.NodeCopyTests`).
- قاب از `templates_ad.fit_height`، وضوح از `camera.product_fstop`، جای مدل از `products.from_file`. حرکتِ تازهٔ دوربین ⇐ یک ردیف در `MOVE_REACH` و یک ردیف در `SWING`.
- گوینده از `own_voice.speak` می‌آید (صدای سیستمِ خودمان)؛ سرویسِ بیرونی فقط وقتی آن نشد.
- پیش از انتشار چند قابِ واقعی را با چشم ببینید؛ آزمون‌ها فقط قرارداد را می‌سنجند، نه زیبایی را.

## نکته‌های ایمنی

- هر فایلِ پایتون با یک docstring/کامنتِ سرفایل شروع می‌شود و هر کلاس/تابع توضیحِ خودش را دارد؛ پیش از تغییر همان‌ها را بخوانید و پس از تغییرِ رفتار، توضیح را هم درست کنید.
- بیشترِ فایل‌ها (نه همه) در سرِ خود یک «نقشهٔ فایل» دارند (اجزا و وابستگی‌ها؛ و «توسط» وقتی فایلِ دیگری آن را import می‌کند)؛ فایل‌هایی که اجزا/وابستگیِ خاصی ندارند (کوچک، مایگریشن، آزمونِ ساده) نقشه ندارند. با تغییرِ ساختار نقشه را به‌روز کنید.
- ابزارِ اثباتِ «فقط کامنت عوض شده»: `tools/check_comments_only.py`.

## nmpolish (۱۴۰۵/۰۹/۲۸) — وضعیتِ یکسانِ کارِ منتظر

- `services.waiting_status(job, info)` — `status` (جملهٔ فارسی)، `badge` و `tone` برای کارِ بی‌کارگر، هر نوعِ کار؛ مسیرِ سرورِ پردازش عیناً `compute.install_wait.status_fa("up3d.render")`. `waiting_info` آن را ضمیمه می‌کند و پنل (`queueText.waitText`) فقط همین را نشان می‌دهد.
- `services.profile_title(profile)` / `fa_num` — نامِ فارسیِ کیفیت و رقمِ فارسی؛ `api.job_json` کلیدِ `profile_label` را دارد. پیامِ لحظهٔ آماده‌سازی و خطِ «درخواست» ِ لاگ رقمِ فارسی و نامِ فارسیِ کیفیت دارند.
- `node_install_state` متنِ نصب را با `install_wait.detail_fa` فارسی می‌کند (نه «MB of …»).
- آزمون: `tests_wait_status.py`.

## insightup (۱۴۰۵/۰۹/۲۹) — برچسب‌های فارسی

- `api.project_json` — `result.profile_label`: نامِ فارسیِ کیفیتِ آخرین ویدئو (برای نشانِ «ویدئو آماده (…)» ِ داشبورد).
- `services.waiting_status` — راهنمای «(یا «اجرا روی CPU» را بزنید …)» فقط وقتی کارگری آنلاین است (همان شرطِ دکمهٔ `WaitingAlert`)؛ وگرنه جمله به دکمه‌ای که نیست اشاره نمی‌کند.
- گزارشِ کار (`Job.log`) عوض نمی‌شود؛ پنل آن را با `format.logFa` فارسی نشان می‌دهد.
- آزمون: `tests_insightup.py`.
