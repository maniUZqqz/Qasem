# اپِ سرورهای پردازش (compute)

> راهنمای توسعه‌دهنده (فارسی). مسیر: `backend/apps/compute/`. این فایل را هر کسی که اپ را تغییر می‌دهد باید به‌روز نگه دارد؛ بخشِ «نقشهٔ فایل‌ها»، مدل‌ها، مسیرها و تسک‌ها از روی کد ساخته شده‌اند.

## این اپ چه می‌کند

**صفِ ماندگارِ کارهای سنگین** که روی یک «گرهٔ پردازش» (کامپیوترِ گرافیکی با GPU) اجرا می‌شوند، نه روی سرورِ وب. این اپ بزرگ‌ترین اپِ NM است.

جریانِ یک کار:
1. هر قابلیت (عکس، ویدیو، صدا، مدلِ زبانی، چندزاویه، ...) با `services.enqueue` یا `services.enqueue_durable` یک `ComputeJob` می‌سازد.
2. گرهٔ پردازش با `heartbeat` حضور و توانایی‌هایش را اعلام می‌کند و با `claim` یک کار می‌گیرد (`api.py`؛ سرآیندِ `Authorization: Node <token>`).
3. گره بستهٔ کار را می‌گیرد (`package`)، اجرا می‌کند، `progress` می‌دهد، خروجی‌ها را `upload` می‌کند و `finish` می‌زند.
4. اگر گره خاموش باشد، کارِ کاربر نمی‌میرد: یا «پارک» می‌شود (`park.py`؛ کارِ Celery که به گره نیاز دارد) یا به‌صورتِ «درخواستِ هوش مصنوعیِ به‌تعویق‌افتاده» می‌ماند (`deferred.py`) و با روشن شدنِ گره خودش اجرا می‌شود.
5. هر دقیقه تسکِ `maintenance` (beat) کارهای گرهٔ خاموش‌شده را دوباره صف می‌کند، خودکارها (`autopilot.py`)، پارک/به‌تعویق/خودترمیمی، آمارِ گزارش و پاک‌سازیِ فایل‌ها را پیش می‌برد.

⚠ گرهٔ DESKTOP-EAFBTGQ از ۲۰۲۶-۱۱-۱۳ خاموش است؛ هیچ بخشی نباید منتظرِ آن بماند (کارهای وابسته به گره باید ماندگار صف شوند).

بقیهٔ کارها: پنلِ «صفِ پردازش» (`queue.py`)، گزارشِ سرورها (`report.py`)، صفحهٔ «پیشرفتِ روشن‌شدنِ سرورِ پردازش» (بخشی از «برنامهٔ زمانیِ پردازش») (`tonight.py`)، بستهٔ به‌روزرسانیِ خودکارِ گره (`updates.py`)، فهرستِ مدل‌های دانلودی (`model_packages.py`، `voice_models.py`، `auto_models.py`)، جداسازیِ پس‌زمینه (`matting.py`) و خودآزمون‌های گره (`selftests/`).

## نقشهٔ فایل‌ها

- `admin.py` — ثبتِ مدل‌های گره/کار/لاگ/تنظیمات/آزمون‌ها در ادمینِ جنگو.
- `api.py` — پروتکلِ گره‌های پردازش (همه با سرآیندِ Authorization: Node <token>) + API ِ کارکنان.
- `apps.py` — پیکربندیِ اپ + سیگنالِ pre_save که job_ref را برای کارهای گره می‌گذارد.
- `auto_models.py` — «دانلودِ خودکارِ مدل‌ها»: مدل‌هایی که قابلیتِ روشنِ پنل لازم دارد خودشان روی سرورِ پردازش می‌آیند.
- `autopilot.py` — خودکارها (۱۴۰۵/۰۸/۲۱): شب می‌روم خانه و سرورِ پردازش را روشن می‌کنم؛ همه‌چیز خودش انجام شود.
- `bench_models.py` — جدولِ «آزمونِ مدلِ صدا» روی یک گره: هزینهٔ یک کارِ کوتاهِ استاندارد (تاریخچه، تازه‌ترین اول).
- `bootstrap_fa.py` — متنِ فارسیِ «نصبِ خودکارِ نیازمندی‌ها» برای پنل (۱۴۰۵/۰۸/۲۳).
- `install_wait.py` — (sweep4) «چرا کارِ صف منتظر است وقتی نصبِ خودکارِ چیزی روی گره تمام نشده»: جملهٔ فارسی از `caps.bootstrap` و `caps.motion`؛ `queue._wait_reason` آن را در ردیفِ صف نشان می‌دهد.
- `management/commands/compute_unblock_waiting.py` — (sweep4) گزارشِ علتِ انتظارِ `motion.render`/`up3d.render`، تلاشِ دوبارهٔ ناموفق‌های باگِ کیفیتِ jpeg و دستورِ «تلاش دوباره برای نصب» به گره‌های روشنِ دارای مانع.
- `commands.py` — «دستورها» ِ سرورِ پردازش از پنل (۱۴۰۵/۰۸/۱۹).
- `dbretry.py` — SQLite «database is locked» یک خطای واقعی نیست؛ فقط یعنی همین لحظه یک نویسندهٔ دیگر کارش را تمام نکرده.
- `deferred.py` — درخواست‌های هوش مصنوعی که «در صف تا روشن شدنِ سرورِ پردازش» می‌مانند و خودشان اجرا می‌شوند (۱۴۰۵/۰۸/۲۸).
- `heal.py` — «خودترمیمی» پس از روشن شدنِ سرورِ پردازش (۱۴۰۵/۰۸/۲۸) — کارهایی که کاربر یک بار خواسته بود ولی چیزی دوباره راهشان نمی‌اندازد.
- `matting.py` — جداسازیِ پس‌زمینهٔ عکس روی سرورِ پردازش — سه مدل (u2netp، isnet، birefnet-lite) که **فقط روی گره** اجرا می‌شوند.
- `model_packages.py` — «مدل‌های سرورِ پردازش»: همهٔ بسته‌های دانلودیِ گره در یک فهرست — نه فقط Ollama.
- `models.py` — سرورهای پردازش (compute nodes) و کارهایی که به آن‌ها سپرده می‌شود.
- `models_platform.py` — مدل‌های «پلتفرمِ گره» (۱۴۰۵/۰۸/۲۱): آزمونِ خودکار، به‌روزرسانیِ خودکار و زمان‌بندیِ عادلانهٔ صف.
- `models_rules.py` — مدلِ «قاعدهٔ زمانیِ پردازش» (ProcessingRule): کارهای سنگینِ هر دسته کِی اجرا شوند؛ برای یک فروشگاه یا پیش‌فرضِ سراسری.
- `models_report.py` — «گزارشِ سرورهای پردازش»: دو جدولِ سبک که از روی heartbeat ِ گره‌ها پر می‌شوند.
- `ops_status.py` — «آخرین بکاپ» و «آزمون‌های شبانهٔ سایت» برای پنل — فقط خواندنِ فایل‌هایی که اسکریپت‌های سرور می‌نویسند.
- `owner_steps.py` — «کارهایی که فقط خودِ مالک می‌تواند بکند» — در پنل (ابزارها ⇒ سرورهای پردازش ⇒ آزمونِ خودکار) روشن و زنده، نه فقط در یک فایل.
- `park.py` — «پارک»: کارِ کاربر که به سرورِ پردازش نیاز دارد و سرور خاموش است، شکست نمی‌خورد؛ در صف می‌ماند.
- `queue.py` — نمای «صفِ پردازش»: فهرستِ کارها با وضعیتِ فارسی، جایگاه در صف، چرایِ انتظار، لغو و تلاشِ دوباره.
- `readiness.py` — «آمادگیِ صبحِ مالک» — فقط‌خواندنی، بی‌دست‌زدن به گره (۱۴۰۵/۰۸/۲۳).
- `rules.py` — «برنامهٔ زمانیِ پردازش» (۱۴۰۵/۰۹/۱۵): ارزیابیِ قاعده (همین الان، امشب، فردا شب، تاریخ، هر شب، فقط وقتی بیکار، فقط دستی)، نگهبانِ `claim()`، «الان اجرا کن»، بلوکِ دانلودِ عامل و گزارشِ صفحه.
- `report.py` — «گزارشِ سرورهای پردازش» — نوشتن و نگه‌داریِ آمار + چند تابعِ خالصِ محاسبه (نماها در views_report.py).
- `retention.py` — نگه‌داریِ فایل‌های کارها (۱۴۰۵/۰۸/۲۴): پوشهٔ هر کارِ تمام‌شده برای همیشه نمی‌ماند.
- `sched.py` — نوبت‌دهیِ عادلانهٔ صف (۱۴۰۵/۰۸/۲۱): کارِ کوتاه پشتِ کارِ بلند گرسنه نمی‌ماند.
- `schedule.py` — زمان‌بندیِ دانلودها: «همین الان»، «در ساعتِ ۰۳:۳۰» یا «در بازهٔ شبانه» (همه به وقتِ تهران).
- `services.py` — منطقِ صفِ پردازش: ثبتِ کار، انتظار برای نتیجه، گرفتنِ کار توسطِ گره، خروجی و پایان.
- `tasks.py` — تسک‌های Celeryِ compute: maintenance (هر دقیقه؛ صف، پارک، خودکارها، گزارش، نگه‌داری) و run_deferred.
- `tonight.py` — «پیشرفتِ روشن‌شدنِ سرورِ پردازش» (بخشی از «برنامهٔ زمانیِ پردازش») (۱۴۰۵/۰۸/۲۸) — یک گزارشِ زنده برای مالک: چه می‌شود، الان کجاییم، چه چیزی قرمز است.
- `transfer.py` — انتقالِ فایل‌های بزرگ برای کارهای گره (رندرِ نهایی): دانلودِ ازسرگیرِ ورودی‌ها و آپلودِ ازسرگیرِ خروجی.
- `updates.py` — بستهٔ کدِ «سرورِ پردازش» که گره‌ها خودشان را با آن به‌روز می‌کنند (update.py / Update.bat روی کامپیوترِ گرافیکی).
- `urls.py` — نشانی‌های «سرورهای پردازش» — mounted at /api/v1/compute/ (config/urls.py).
- `views_commands.py` — «دستورها» ِ سرورِ پردازش (۱۴۰۵/۰۸/۱۹) — منطق در commands.py.
- `views_matting.py` — «جداسازیِ پس‌زمینه» برای کارکنان: وضعیتِ سه مدل روی گره‌ها، دانلود (با زمان‌بندی) و تست. ادیتورِ عکس از خودِ ماژولِ `apps.compute.matting` استفاده می‌کند؛
- `views_models.py` — GET /api/v1/compute/models/ — «مدل‌های سرورِ پردازش»: همهٔ بسته‌های دانلودیِ هر گره با وضعیتِ نصب (apps.compute.model_packages) و مدل‌های Ollama کنارشان؛
- `views_ollama.py` — Ollama روی سرورِ پردازش: فهرستِ مجازِ دانلودِ مدل (۱۴۰۵/۰۸/۱۲).
- `views_ops.py` — «عملیاتِ سرور» برای پنل (فقط کارکنان): آخرین بکاپ + آزمون‌های شبانهٔ سایت. GET /api/v1/compute/ops/
- `views_platform.py` — «آزمونِ خودکارِ سرورِ پردازش» و خودکارهای گره (۱۴۰۵/۰۸/۲۱) — فقط کارکنان.
- `views_readiness.py` — GET /api/v1/compute/readiness/ — «اگر همین حالا گره را روشن کنند چه می‌شود؟» (کارکنان؛ فقط‌خواندنی). نگاه کنید به readiness.py.
- `views_report.py` — «گزارشِ سرورهای پردازش» (فقط کارکنان):
- `views_retry.py` — «پردازشِ دوباره» در «صفِ پردازش» (فقط کارکنان).
- `views_rules.py` — API ِ `/api/v1/compute/schedule/…` (فقط کارکنان): گزارش، ذخیره/برداشتنِ قاعده، پیش‌نمایش، «الان اجرا کن».
- `views_tonight.py` — «پیشرفتِ روشن‌شدنِ سرورِ پردازش» (بخشی از «برنامهٔ زمانیِ پردازش») + «درخواست‌های هوش مصنوعیِ صف‌دار».
- `views_update.py` — به‌روزرسانیِ کدِ سرورهای پردازش از خودِ سایت (بی git و بی GitHub) — توضیح در updates.py.
- `views_voice.py` — «سرورهای پردازش › مدل‌های صدا» (کارکنان): کلیدِ روشن/خاموش، تست، وضعیت و دانلودِ هر مدل روی هر گره.
- `voice_models.py` — «مدل‌های صدا» روی یک گرهٔ پردازش: روشن/خاموشِ هر مدل، تست، نصب‌شده/در حالِ دانلود/نیست، و دانلود.

**پوشهٔ `management/commands/`**

- `node_readiness.py` — گزارشِ «آمادگیِ صبحِ مالک» برای گره‌ها (فقط‌خواندنی)؛ گزینه‌ها: --node NAME (فقط یک گره)، --json (خروجیِ ماشینی).

## مدل‌های دیتابیس

- `AudioBenchmark` (`bench_models.py`) — فیلدها: `node`، `model`، `status`، `job_uid`، `result`، `verdict`، `error`، `requested_by`، `created_at`، `finished_at`
- `ComputeNode` (`models.py`) — فیلدها: `name`، `token`، `enabled`، `capabilities`، `stats`، `last_seen`، `jobs_done`، `notes`، `desired`، `auto_switch`
- `ComputeJob` (`models.py`) — فیلدها: `uid`، `kind`، `payload`، `inputs`، `priority`، `state`، `node`، `node_wanted`، `request_hash`، `dedupe_of`، `origin`، `store` …
- `ComputeNodeLog` (`models.py`) — فیلدها: `node`، `level`، `message`، `logged_at`، `created_at`
- `ComputeSettings` (`models.py`) — فیلدها: `image_video_node`، `enroll_key`، `max_wait_hours`، `download_mode`، `download_window`، `retention_days`، `auto_update`، `auto_selftest`، `nightly_selftest`، `nightly_time`، `requeue_after_pass`، `short_burst` …
- `NodeAuto` (`models_platform.py`) — فیلدها: `node`، `last_selftest_key`، `last_nightly`، `update_pkg`، `update_tries`، `update_last_at`، `update_note`، `short_streak`، `last_engine`، `updated_at`
- `SelfTestRun` (`models_platform.py`) — فیلدها: `node`، `trigger`، `state`، `agent_version`، `code_id`، `by`، `finished_at`، `note`، `requeued`
- `SelfTestResult` (`models_platform.py`) — فیلدها: `run`، `key`، `label`، `group`، `order`، `optional`، `state`، `job_uid`، `detail`، `device`، `warning`، `seconds` …
- `RequeueRecord` (`models_platform.py`) — فیلدها: `job_uid`، `run`، `key`، `at`
- `ProcessingRule` (`models_rules.py`) — فیلدها: `store`، `category`، `mode`، `night_start`، `night_end`، `run_at`، `starts_at`، `ends_at`، `after`، `updated_by`
- `ComputeNodeSession` (`models_report.py`) — فیلدها: `node`، `started_at`، `last_beat`، `ended_at`، `agent`، `hostname`، `gpu`
- `ComputeNodeSample` (`models_report.py`) — فیلدها: `node`، `at`، `kind`، `ram_free_mb`، `ram_total_mb`، `vram_used_mb`، `vram_total_mb`، `disk_free_gb`، `disk_total_gb`، `gpu_util_pct`، `gpu_temp_c`، `running_jobs` …

تغییرِ فیلد یا مدلِ تازه ⇒ در پوشهٔ `backend/`: `../venv/bin/python manage.py makemigrations compute` و سپس `migrate` (روی سرورِ زنده فقط از راهِ پروتکلِ استقرار؛ پیش از migrate از دیتابیس با sqlite3 backup نسخه بگیرید).

## مسیرهای API

- `/api/v1/compute/heartbeat/` ⇒ `heartbeat`
- `/api/v1/compute/claim/` ⇒ `claim`
- `/api/v1/compute/jobs/<uuid:uid>/package/` ⇒ `package`
- `/api/v1/compute/jobs/<uuid:uid>/progress/` ⇒ `progress` (GET) در `views_platform.py`
- `/api/v1/compute/jobs/<uuid:uid>/upload/` ⇒ `upload`
- `/api/v1/compute/jobs/<uuid:uid>/finish/` ⇒ `finish`
- `/api/v1/compute/jobs/<uuid:uid>/files/<str:fid>/` ⇒ `job_file`
- `/api/v1/compute/jobs/<uuid:uid>/chunks/<str:name>/` ⇒ `output_chunks`
- `/api/v1/compute/jobs/<uuid:uid>/outputs/<str:name>` ⇒ `output_file` (GET) در `api.py`
- `/api/v1/compute/log/` ⇒ `node_log`
- `/api/v1/compute/enroll/` ⇒ `enroll` (POST) در `api.py`
- `/api/v1/compute/commands/<str:cid>/` ⇒ `command_report` (POST) در `views_commands.py`
- `/api/v1/compute/ollama/pullable/` ⇒ `pullable`
- `/api/v1/compute/update/` ⇒ `manifest`
- `/api/v1/compute/update/package/` ⇒ `package`
- `/api/v1/compute/update/Update.bat` ⇒ `update_bat`
- `/api/v1/compute/update/bootstrap/` ⇒ `bootstrap`
- `/api/v1/compute/downloads/` ⇒ `downloads`
- `/api/v1/compute/nodes/` ⇒ `nodes` (GET، POST) در `api.py`
- `/api/v1/compute/nodes/<int:pk>/` ⇒ `node_action` (POST) در `api.py`
- `/api/v1/compute/nodes/<int:pk>/start.bat` ⇒ `node_bat` (GET) در `api.py`
- `/api/v1/compute/jobs/` ⇒ `jobs` (GET) در `api.py`
- `/api/v1/compute/jobs/<uuid:uid>/` ⇒ `job_detail` (GET، DELETE) در `api.py`
- `/api/v1/compute/submit/` ⇒ `submit` (POST) در `api.py`
- `/api/v1/compute/nodes/<int:pk>/logs/` ⇒ `node_logs` (GET، DELETE) در `api.py`
- `/api/v1/compute/nodes/<int:pk>/desired/` ⇒ `node_desired` (POST) در `api.py`
- `/api/v1/compute/settings/` ⇒ `compute_settings` (GET، POST) در `api.py`
- `/api/v1/compute/matting/` ⇒ `matting_status` (GET) در `views_matting.py`
- `/api/v1/compute/matting/download/` ⇒ `matting_download` (POST) در `views_matting.py`
- `/api/v1/compute/matting/test/` ⇒ `matting_test` (POST) در `views_matting.py`
- `/api/v1/compute/queue/` ⇒ `queue_list` (GET) در `api.py`
- `/api/v1/compute/queue/summary/` ⇒ `queue_summary` (GET) در `api.py`
- `/api/v1/compute/queue/cancel-waiting/` ⇒ `queue_cancel_waiting` (POST) در `api.py`
- `/api/v1/compute/queue/retry-failed/` ⇒ `queue_retry_failed` (POST) در `views_retry.py`
- `/api/v1/compute/store-jobs/` ⇒ `store_jobs` (GET) در `views_retry.py`
- `/api/v1/compute/store-jobs/retry-all/` ⇒ `store_jobs_retry_all` (POST) در `views_retry.py`
- `/api/v1/compute/store-jobs/<int:pk>/retry/` ⇒ `store_job_retry` (POST) در `views_retry.py`
- `/api/v1/compute/models/` ⇒ `models_listing` (GET) در `views_models.py`
- `/api/v1/compute/models/auto/` ⇒ `models_auto` (GET، POST) در `views_models.py`
- `/api/v1/compute/queue/<uuid:uid>/cancel/` ⇒ `queue_cancel` (POST) در `api.py`
- `/api/v1/compute/queue/<uuid:uid>/retry/` ⇒ `queue_retry` (POST) در `api.py`
- `/api/v1/compute/report/` ⇒ `report` (GET) در `views_report.py`
- `/api/v1/compute/report/logs/` ⇒ `logs` (GET) در `views_report.py`
- `/api/v1/compute/report/export.csv` ⇒ `export_csv` (GET) در `views_report.py`
- `/api/v1/compute/nodes/<int:pk>/audio/` ⇒ `node_audio` (GET، PATCH) در `views_voice.py`
- `/api/v1/compute/nodes/<int:pk>/audio/test/` ⇒ `node_audio_test` (POST) در `views_voice.py`
- `/api/v1/compute/nodes/<int:pk>/audio/tests/` ⇒ `node_audio_tests` (GET) در `views_voice.py`
- `/api/v1/compute/nodes/<int:pk>/models/download/` ⇒ `node_models_download` (POST) در `views_voice.py`
- `/api/v1/compute/nodes/<int:pk>/update/` ⇒ `node_update` (POST) در `views_update.py`
- `/api/v1/compute/nodes/<int:pk>/commands/` ⇒ `node_commands` (GET، POST) در `views_commands.py`
- `/api/v1/compute/selftests/` ⇒ `overview` (GET) در `views_platform.py`
- `/api/v1/compute/ops/` ⇒ `ops` (GET) در `views_ops.py`
- `/api/v1/compute/tonight/` ⇒ `tonight_report` (GET) در `views_tonight.py`
- `/api/v1/compute/tonight/retry/` ⇒ `tonight_retry` (POST) در `views_tonight.py`
- `/api/v1/compute/startup/` ⇒ `tonight_report` (GET) در `views_tonight.py` (نامِ تازهٔ همان `/tonight/`)
- `/api/v1/compute/startup/retry/` ⇒ `tonight_retry` (POST) در `views_tonight.py`
- `/api/v1/compute/schedule/` ⇒ `schedule_report` (GET) در `views_rules.py`
- `/api/v1/compute/schedule/rules/` ⇒ `schedule_rule` (PUT/POST/DELETE) در `views_rules.py`
- `/api/v1/compute/schedule/preview/` ⇒ `schedule_preview` (POST) در `views_rules.py`
- `/api/v1/compute/schedule/release/` ⇒ `schedule_release` (POST) در `views_rules.py`
- `/api/v1/compute/deferred/<uuid:uid>/` ⇒ `deferred_status` (GET) در `views_tonight.py`
- `/api/v1/compute/deferred/<uuid:uid>/cancel/` ⇒ `deferred_cancel` (POST) در `views_tonight.py`
- `/api/v1/compute/readiness/` ⇒ `readiness_report` (GET) در `views_readiness.py`
- `/api/v1/compute/selftests/run/` ⇒ `start` (POST) در `views_platform.py`
- `/api/v1/compute/selftests/history/` ⇒ `history` (GET) در `views_platform.py`
- `/api/v1/compute/selftests/<int:pk>/` ⇒ `run_detail` (GET) در `views_platform.py`
- … و 5 مسیرِ دیگر؛ فهرستِ کامل در فایل‌های `urls*.py`.

## تسک‌های Celery

- `apps.compute.tasks.maintenance` (`tasks.py`) — زمان‌بندی (beat): `60.0` — کارهای گره‌های خاموش‌شده را دوباره در صف می‌گذارد (هر دقیقه از beat).
- `apps.compute.tasks.run_deferred` (`tasks.py`) — یک درخواستِ هوش مصنوعیِ صف‌دار را اجرا می‌کند (deferred.run)؛ هر دقیقه حداکثر یکی از maintenance فرستاده می‌شود.

زمان‌بندی‌ها در `backend/config/settings.py` ⇒ `CELERY_BEAT_SCHEDULE` اند.

## فرمان‌های مدیریتی

- `python manage.py node_readiness` — گزارشِ «آمادگیِ صبحِ مالک» برای گره‌ها (فقط‌خواندنی)؛ گزینه‌ها: --node NAME (فقط یک گره)، --json (خروجیِ ماشینی).

## آزمون‌ها

33 فایلِ آزمون با حدودِ 666 آزمون. اجرا (روی سرور، سنگین است ⇒ زیرِ قفل): 

```
cd /var/www/NM/upmarket/backend
flock -w 3600 /root/nm-heavy.lock ../venv/bin/python -X utf8 manage.py test apps.compute --noinput
```

## اگر خواستید X را عوض کنید ⇐ این فایل‌ها

- نوعِ کارِ تازه‌ای که روی گره اجرا شود ⇒ پیشوندِ نوع در `services.CAPABILITY_PREFIXES` / `models.capability_for`، برچسبِ فارسی در `queue.KIND_LABELS`، و کدِ اجرا در پوشهٔ `processing/` (برنامهٔ گره، بیرون از این اپ).
- متنِ وضعیت و «چرا در صف است» در پنل ⇒ `queue.py` (`_wait_reason`، `status_text`، `KIND_LABELS`).
- کارِ دوره‌ایِ دقیقه‌ای ⇒ `tasks.maintenance` (هر گام در یک try جدا؛ گامِ تازه را همان‌جا اضافه کنید).
- مدتِ نگه‌داریِ فایل‌های کارها ⇒ `retention.py`.
- خودآزمونِ شبانه/خودکارها ⇒ `selftests/` + `models_platform.py` + `autopilot.py`.
- به‌روزرسانیِ گره از خودِ سایت ⇒ `updates.py` + `views_update.py`.
- نشانیِ تازهٔ API ⇒ `urls.py` (پیشوندِ `/api/v1/compute/` در `config/urls.py`) و نمایِ آن در `views_*.py` یا `api.py`.

## نکته‌های ایمنی

- هر فایلِ پایتون با یک docstring/کامنتِ سرفایل شروع می‌شود و هر کلاس/تابع توضیحِ خودش را دارد؛ پیش از تغییر همان‌ها را بخوانید و پس از تغییرِ رفتار، توضیح را هم درست کنید.
- بیشترِ فایل‌ها (نه همه) در سرِ خود یک «نقشهٔ فایل» دارند (اجزا و وابستگی‌ها؛ و «توسط» وقتی فایلِ دیگری آن را import می‌کند)؛ فایل‌هایی که اجزا/وابستگیِ خاصی ندارند (کوچک، مایگریشن، آزمونِ ساده) نقشه ندارند. با تغییرِ ساختار نقشه را به‌روز کنید.
- ابزارِ اثباتِ «فقط کامنت عوض شده»: `tools/check_comments_only.py`.

## برنامهٔ زمانیِ پردازش (۱۴۰۵/۰۹/۱۵)

- هر دستهٔ کار (`download`، `render`، `ai_text`، `voice`، `video`) یک قاعده دارد: ردیفِ `ProcessingRule` برای فروشگاه ⇒ ردیفِ پیش‌فرضِ سراسری ⇒ (دانلود) تنظیمِ قدیمیِ `ComputeSettings` ⇒ پیش‌فرضِ داخلی.
- پیش‌فرضِ دانلود «فقط دستی» است؛ بقیه «همین الان». مهاجرتِ `0010` میان‌بُرِ قدیمیِ بازهٔ ۰۴:۰۰-۰۴:۰۱ را به حالتِ واقعیِ «manual» برمی‌گرداند و هر تنظیمِ دیگر را دست نمی‌زند.
- `services.claim()` از `rules.gate()` می‌گذرد: دستهٔ بسته به گره داده نمی‌شود، «فقط وقتی بیکار» فقط به گرهٔ بیکار و پشتِ بقیه؛ کارِ سیستمی و کارِ `released_at` دار معاف است. خطای قاعده هرگز گرفتنِ کار را نمی‌بندد.
- به عامل: `schedule.control_block()` ⇒ `rules.agent_block()`؛ عاملِ قدیمی بازهٔ بستهٔ `NEVER_WINDOW` را می‌گیرد، عاملِ ۲٫۳۹ به بعد `manual`/`allowed` را می‌خواند.
- API (فقط کارکنان): `GET/PUT/DELETE /compute/schedule/…`، `POST /compute/schedule/preview/` و `/release/`؛ پیشرفتِ روشن‌شدنِ سرور: `/compute/startup/` (نامِ قدیمیِ `/compute/tonight/` هم می‌ماند).
- مستندِ کاربر: `docs/node/schedule-fa.md`.

### دورِ دوم (۱۴۰۵/۰۹/۱۶)

- مهاجرتِ `0011_reset_workaround_window`: بازهٔ میان‌بُرِ «04:00-04:01» در `ComputeSettings.download_window` به بازهٔ شبانهٔ عادیِ «02:00-07:00» برمی‌گردد (و اگر حالتش هنوز «window» بود، «manual» می‌شود)؛ هیچ تنظیمِ دیگری دست نمی‌خورد. بلوکِ ضربان برای عاملِ قدیمی همچنان خودش `NEVER_WINDOW` می‌فرستد.
- چند سرورِ پردازش: `tonight.build()` فهرستِ `nodes` (روشن/خاموش، آخرین دیدن، نسخه، کارهای در حالِ اجرا)، `any_online` و `node_auto` را می‌دهد؛ `?node=` گرهٔ نمایش را انتخاب می‌کند؛ گرهٔ خاموش وقتی دیگری روشن است مرحلهٔ `standby` دارد و «منتظرِ روشن شدن» نمی‌گوید.
- رقم‌های فارسی: `digits.py` (`prose_digits`/`prose_tree`) در خروجیِ `tonight.build` و `owner_steps.build` اعمال می‌شود؛ همتای فرانت‌اند `faDigits.ts`.
- کارهای مخصوصِ یک نصب (مثلاً «تأییدِ واقعیت‌های یک برند») از `NM_DATA_DIR/owner-steps-extra.json` می‌آید: فهرستی از `{"key","title","detail","how","decision"}`؛ در کد هیچ کارِ مخصوصِ یک برند نیست. نمونه (کارِ «تأییدِ واقعیت‌های چغر» که پیش‌تر در کد بود): `deploy/nm/owner-steps-extra.example.json` — برای نگه‌داشتنِ آن کار، آن را (اگر `data/owner-steps-extra.json` نیست) همان‌جا کپی کنید.
- آزمون‌های «چغر» (`selftests/chagher_content.py`، `chagher_audio.py`) فروشگاه‌ها را با «بستهٔ برند» (`Store.brand_pack`) پیدا می‌کنند، نه شناسهٔ ثابت؛ کلیدِ آزمون‌ها برای پیوستگیِ تاریخچه همان ماند.
- «فردا شب» درست بعد از نیمه‌شب: «از ساعتِ ۲۳:۰۰ همین امروز (…)» (نه «از امروز ۲۳:۰۰»).

## چرا `up3d.render` / `motion.render` در صف می‌ماند (sweep4، ۱۴۰۵/۰۹/۲۱)

- **علت‌های واقعی:** (۱) `motion.render`: باگِ `render.mjs` (`jpegQuality` همراهِ تصویرِ PNG) آزمونِ رندرِ موشنِ روی گره را می‌شکست ⇒ `caps.motion.state = failed` ⇒ `services.motion_blocked` هر ۱۴ کار را نگه می‌داشت. (۲) `up3d.render`: نصبِ خودکارِ Blender (بخشِ `blender-3d`) با خطِ ناپایدار شکست خورده بود (`bootstrap.blocked_kinds["up3d.render"] = "blender-3d: failed"`)؛ در حالی که Blender کامل روی گره بود و فقط نشانگرِ نصب نداشت — از اکنون نودِ `bootstrap.py` آن را می‌پذیرد (قلمِ `adopt` در `requirements.d/blender-3d.json`).
- **نگه‌داشتنِ کار درست بود؛ دلیلش پنهان بود.** `install_wait.py` حالا در ردیفِ صف می‌نویسد «نصبِ خودکارِ «…» روی سرورِ پردازشِ «…» ناموفق بود (ارتباطِ … قطع شد)؛ خودش دوباره تلاش می‌کند …» (کلیدِ `wait_reason` همان `model` می‌ماند). گرهٔ خاموش: «در صف — منتظرِ روشن شدنِ سرورِ پردازش؛ آخرین گزارشِ سرور: …».
- **فرمان:** `python manage.py compute_unblock_waiting [--dry-run] [--kind motion.render --kind up3d.render] [--no-node-command]` — گزارش (به‌اضافهٔ «بستهٔ رندرِ موشنِ گره با `render.mjs` ِ فعلی یکی است؟») + بازگرداندنِ ناموفق‌های باگ (رندرِ استودیوی موشن: همان کارِ دکمهٔ «دوباره» ِ صفحهٔ موشن؛ بقیه: `queue.retry_ex`) + دستورِ `bootstrap` به گرهٔ روشنِ دارای مانع. کارِ QUEUED نیازی به بازگرداندن ندارد (خودش اجرا می‌شود)؛ CANCELLED زنده نمی‌شود.
- **آزمون:** `tests_install_wait.py`.

## «الان چه کاری انجام می‌شود» (عاملِ ۲٫۴۵، ۱۴۰۵/۰۹/۲۸) — `now.py`، `views_now.py`

- `GET /api/v1/compute/node/now/` (توکنِ گره) — صفِ همین گره برای صفحهٔ محلی: کارهای در حالِ اجرای خودش، منتظرهایی که خودش می‌تواند
  بگیرد (با دلیلِ انتظار)، ۲۰ کارِ تمام‌شدهٔ خودش؛ هر ردیف با `purpose_fa` («برای چه»، حداکثر ~۸۰ نویسه از متن، بی راز). کارِ در حالِ اجرای
  گره‌های دیگر و کارِ سنجاق‌شده به گرهٔ دیگر هرگز نمی‌آید.
- `POST /api/v1/compute/node/now/` (توکنِ گره) `{snapshot, done}` ⇒ `{actions, watch}` — عکسِ فشردهٔ کارتِ پنل (حداکثر ۱۶ KB) در
  `<NM_DATA_DIR>/node-now/<name>.json` (بی مهاجرت)، و کنترل‌هایی که کارکنان زده‌اند (هر کدام یک بار)؛ نتیجه دورِ بعد برمی‌گردد.
- `POST /api/v1/compute/node/jobs/<uid>/requeue/` (توکنِ گره) — «برگرداندن به صف» ِ کارِ خودِ گره بی‌شمارشِ تلاش (`requeue_by_node`)،
  دو دقیقه بعد دوباره گرفتنی.
- `GET|POST /api/v1/compute/nodes/<pk>/now/` (کارمند) — کارتِ «الان» در صفحهٔ سرورهای پردازش (دکمهٔ «الان»؛ `NodeNowCard.tsx`) و
  همان کنترل‌های صفحهٔ محلی؛ کنترل‌ها با `check_action` سنجیده می‌شوند (همان فهرستِ `processing/now_info.ACTIONS`؛ آزمونِ برابری)،
  حداکثر ۱۰ در راه، بی‌جواب پس از ۱۰ دقیقه.
- `queue._wait_reason`: گرهٔ «مکث‌شده» (حالتِ بازی، `caps.paused`) کار نمی‌گیرد و دلیلِ `paused` به فارسی گفته می‌شود.
- آزمون: `tests_now.py`.

## nmpolish (۱۴۰۵/۰۹/۲۸)

- `install_wait.status_fa(kind, nodes=None)` — یک جملهٔ فارسیِ یکسان برای کاری که منتظرِ سرورِ پردازش است (بی گرهٔ روشن ⇐ «در صف — منتظرِ روشن شدنِ سرورِ پردازش» + آخرین گزارشِ نصب؛ همهٔ گره‌های روشن نصبِ ناتمام ⇐ جملهٔ `reason_for`؛ وگرنه «… آنلاین است؛ به نوبت اجرا می‌شود»). صفحهٔ کارِ سه‌بعدی (`up3d.services.waiting_status`) همین را نشان می‌دهد.
- `install_wait.detail_fa(text)` — پیشرفتِ دانلودِ گره («150.5 MB of 380.2 MB (39%) 17 KB/s») ⇐ «۱۵۰٫۵ از ۳۸۰٫۲ مگابایت دانلود شده (۳۹٪)، ۱۷ کیلوبایت در ثانیه»؛ جملهٔ آشنا از `bootstrap_fa`؛ متنِ انگلیسیِ ناشناخته ⇐ «» (به پنل نمی‌رود).
- آزمون: `up3d/tests_wait_status.py` (و `tests_install_wait.py` بی‌تغییر سبز).


## سخت‌سازیِ تولید (nodeprod، ۱۴۰۵/۰۹/۲۹)

- `node_guard.py` — قاعده‌های عمومیِ «کار به‌خاطرِ گره نسوزد»: `note_not_ready` (پایانِ `meta.node_not_ready` ⇐ بی‌شمارشِ تلاش، پیامِ `why_fa`، سقفِ `NM_COMPUTE_MAX_NOT_READY`)، `not_ready_here` (همان کار تا مهلت به همان گره نه)، `env_blocked` (`caps.env_blocked` ِ عامل)، `ollama_blocked` + `model_alternatives` (مدلِ متنِ هر گره)، `release_pins` (آزمونِ گرهٔ خاموش لغو / کارِ واقعی آزاد؛ دانلود/نصب/سنجشِ مدل روی همان گره، کارِ زمان‌بندی‌شدهٔ هنوز-نرسیده و نگه‌داشتنِ «~…» یا نامِ ناموجود هرگز)، `requeue_restarted` (عاملِ تازه‌راه‌افتاده ⇐ کارِ فرایندِ قبلی بی‌شمارشِ تلاش به صف).
- `node_health.py` — `health(node)` برای کلیدِ `health` ِ `nodes/`: دما/مصرفِ کارت، VRAM، فضای C: و درایوِ داده، نوع‌های بسته، هشدارِ Ollama ِ بیرونی و هشدارهای فارسی (`down`، `sys_disk`، `data_disk`، `gpu_hot`).
- آزمون: `tests_nodeprod.py`.

## رفعِ کمبودهای سخت‌سازیِ تولید (nodeprod-fix، ۱۴۰۵/۰۹/۳۰)

- دیسکِ پرِ سایت: `transfer.output_chunks` ۵۰۷ را به `node_guard.requeue_for_site_disk` می‌دهد (کار بی‌شمارشِ تلاش، پیامِ انتظارِ فارسی،
  `result.site_disk`)؛ `node_guard.site_disk_blocked` تا جا باز نشده کار را به هیچ گره‌ای نمی‌دهد و `transfer.disk_hold` نتیجهٔ نگه‌داشتهٔ
  صندوقِ خروجیِ عامل را تا آن موقع با ۵۰۷ جواب می‌دهد. تنظیم‌ها: `NM_COMPUTE_UPLOAD_RESERVE_MB` (۲۰۴۸)، `NM_COMPUTE_SITE_DISK_MAX_REQUEUE` (۲۰).
- مسیریابیِ پیش‌دستانهٔ صدا/موسیقی: `audio_blocked` + `caps.audio_jobs_ready` ِ عاملِ ۲٫۴۷.
- پنل: `last_error_fa` (توضیحِ فارسیِ آخرین خطای گره؛ قاعدهٔ `dll_missing`).
- آزمون: `tests_nodeprod_fix.py`.
