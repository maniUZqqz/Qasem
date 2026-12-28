# نودِ پردازش (processing)

> مسیر: `processing/` — این فایل را کسی که بخواهد این بخش را **بدونِ کمکِ Claude** بفهمد و تغییر بدهد می‌خواند. فهرستِ کاملِ فایل‌ها: `docs/FILES-fa.md`.

## این بخش چه می‌کند

برنامه‌ای که روی کامپیوترِ GPU (ویندوز) اجرا می‌شود؛ هیچ IP عمومی و هیچ پورتی باز نمی‌کند، به سایتِ NM وصل می‌شود، با توکنِ خودش کار می‌گیرد، روی سرویس‌های محلی (ComfyUI، Ollama، PersianAiKit، Blender، ffmpeg، Chromium) اجرا می‌کند و نتیجه را آپلود می‌کند. نقطهٔ ورود `agent.py` است؛ هر نوعِ کار یک ماژولِ `*_jobs.py` دارد که `agent.py` آن را ثبت می‌کند.

اصل‌ها: فقط کتابخانهٔ استانداردِ پایتون در هستهٔ عامل (کارگرهای سنگین در محیط‌های جدا)؛ نتیجهٔ تمام‌شده هرگز گم نمی‌شود (`outbox.py`)؛ نصبِ وابستگی‌ها خودکار و idempotent (`bootstrap.py`)؛ همه‌چیز GPU-first (`gpu.py`).

بخشِ نودِ کاری ⇐ سمتِ سرورِ NM: `backend/apps/compute` (صف و نودها).

## ساختارِ فایل‌ها

| فایل | کار |
|---|---|
| `abagram_jobs.py` | اباگرام (خوانندهٔ اینستاگرام) به‌عنوان سرویسِ محلیِ مدیریت‌شدهٔ این نود + انواعِ کارِ ig.scrape و ig.health. |
| `agent.py` | عاملِ نودِ پردازشِ UpMarket (کامپیوترِ GPU): از سرور کار می‌گیرد، اجرا می‌کند و نتیجه را برمی‌گرداند. |
| `asr_jobs.py` | asr.transcribe: تبدیلِ گفتار به متن با faster-whisper روی GPU (فقط کتابخانهٔ استانداردِ پایتون). |
| `asr_worker.py` | کارگرِ گفتار به متن با faster-whisper؛ داخلِ محیطِ asr اجرا می‌شود و asr_jobs.py آن را شروع می‌کند. |
| `autostart.py` | راه‌اندازیِ خودکارِ نود وقتی کامپیوتر روشن می‌شود. |
| `bootstrap.py` | نصبِ خودکار و idempotentِ هرچه یک قابلیت روی نود لازم دارد. |
| `brandchar_jobs.py` | استودیوی شخصیتِ برند روی نودِ GPU: کارِ brandchar.render (نسخهٔ تصویرسازی‌شده/سه‌بعدی از شخصیتِ مالک). |
| `crawl21_jobs.py` | کارِ نودیِ crawl21.run: خزندهٔ 21st.dev سایت‌ساز با مرورگرِ واقعی. |
| `crawl_jobs.py` | نیمهٔ سنگینِ «مشتری‌یاب» روی نودِ پردازش: کارهای crawl.run / crawl.render / crawl.selftest. |
| `design_jobs.py` | Node side of the Design studio («استودیوی طراحی»): `edit.slides_mp4` - a deck's slide pictures -> one MP4 with cross-fades, on this GPU. |
| `download_models.py` | یک دانلودکننده برای هر مدلی که این نود می‌تواند اجرا کند. |
| `edit_jobs.py` | edit.track و edit.matte: دو کارِ کوچکترِ ویرایشگرِ ویدئو روی نود. |
| `edit_render.py` | edit.render: رندرِ نهاییِ ویرایشگرِ ویدئو روی همین کامپیوتر. |
| `edit_rvm.py` | Robust Video Matting روی نود: روشِ سریع و پایدارِ جداکردنِ سوژه از ویدئو. |
| `edit_track.py` | ردگیریِ حرکت: دنبال‌کردنِ یک نقطه یا ناحیهٔ کوچک در بازه‌ای از ویدئو (OpenCV Lucas–Kanade). |
| `gpu.py` | کمک‌های «اولویت با GPU» نودِ پردازش. |
| `instai_jobs.py` | InstAI (استودیوی انیمیشن/داستانِ مالک) به‌عنوان همسایهٔ این نود: پیدا کردن، نگهداری و به‌روزرسانی. |
| `instance_lock.py` | فقط یک عامل برای هر پوشهٔ داده (قفلِ تک‌نمونه). |
| `model_auto.py` | دانلودِ خودکارِ مدل‌های نودِ پردازش (کاتالوگِ مدل). |
| `motion_jobs.py` | استودیوی موشن روی نود: motion.render — ویدئوی کدمحور (Remotion 4) که روی GPU همین کامپیوتر رندر می‌شود. |
| `multiangle_core.py` | Multi-angle video from ONE camera: the pure math (agent 2.11, feature «چندزاویه»). |
| `multiangle_engine.py` | The pixels of «چندزاویه»: subject tracking, virtual cameras, the auto-edit and 2.5D camera moves (agent 2.11). |
| `multiangle_jobs.py` | Node side of «چندزاویه» (multi-angle video from one camera): job kinds, heartbeat capabilities and the AUTOMATIC install (agent 2.11). |
| `hear.py` | «گوشِ گوینده»: گفتارِ ساخته‌شده را می‌شنود (ASR در پردازشِ جدا)، با متن می‌سنجد و اگر واژه‌ای جا افتاده یا عوض شده، برداشتِ بهتر را نگه می‌دارد. `compare` همان سنجه‌ای است که آزمونِ موتورها هم با آن انجام شد. آزمون: `tests/test_hear.py`. |
| `wan_speed.py` | تعدادِ گام و چیدمانِ شتاب‌دهندهٔ Wan 2.2 (`fast` / `steady` / `best` / `old`)؛ تنها جای تغییرِ سرعت و کیفیتِ ویدیو. آزمون: `tests/test_wan_speed.py`. |
| `lipsync_jobs.py` | سمتِ نودِ لب‌خوانی: کارِ `lipsync.video` و `caps.lipsync_ready`. آزمون: `tests/test_lipsync_jobs.py`. |
| `lipsync_engine.py` | خودِ لب‌خوانی (LatentSync 1.5): ردیابیِ چهره، بریدن، ساختِ دهان، برگرداندن روی فیلم. اجرا در `venvs\lipsync`. آزمون: `tests/test_lipsync_engine.py`. |
| `vguard_jobs.py` | سمتِ نودِ نگهبانِ همهٔ فریم‌ها: `vguard.scan` و `vguard.selftest`، `caps.vguard_ready`، نصبِ خودکارِ مدل‌ها (`downloads/vguard.json`)؛ پایتونِ محیطِ multiangle؛ آزمون: `tests/test_vguard_jobs.py`. |
| `vguard_engine.py` | مشاهدهٔ فریم‌به‌فریم (آدم و نقطه‌های بدن، چهره، شیء، جریانِ نوری)؛ حکم در سایت است (`backend/services/video/guard_core.py`). |
| `product3d_jobs.py` | Node side of «مدل سه‌بعدی از عکس محصول»: kinds `product3d.build/fetch/drop/selftest`, heartbeat `caps.product3d_ready`, assets kept on this node (`<data>/assets/product3d`). Pipeline code: `product3d/` (README-fa.md there); installs: `requirements.d/product3d*.json`. |
| `nm_data.py` | جایی که این نود هر چیزِ دانلودشده، ساخته‌شده یا شخصی را نگه می‌دارد (جدا از کد). |
| `nm_fetch.py` | یک دانلودکنندهٔ پایدار برای هر چیزِ بزرگی که نود از سایت می‌گیرد (بستهٔ به‌روزرسانی، ویرایشگرها، Blender …). |
| `ollama_jobs.py` | ollama.chat / ollama.generate روی نود با خروجیِ جریانی. |
| `outbox.py` | صندوقِ خروجی: نتیجهٔ تمام‌شده هرگز به‌خاطرِ در دسترس نبودنِ لحظه‌ایِ سایت گم نمی‌شود. |
| `photo_matting.py` | جداسازیِ پس‌زمینهٔ عکس روی نود (u2netp، IS-Net، BiRefNet-lite با ONNX) ⇐ PNG برش‌خورده با آلفا و ماسک. |
| `pron_asr_worker.py` | گفتار به متنِ دسته‌ای برای بررسیِ تلفظ؛ داخلِ محیطِ asr اجرا می‌شود. |
| `pron_jobs.py` | بررسیِ تلفظ روی نودِ GPU (کارهای pron.*). |
| `pron_synth_worker.py` | گفتارِ Piper برای بررسیِ تلفظ؛ داخلِ محیطِ pron اجرا می‌شود. |
| `selftest_jobs.py` | انواعِ کارِ نودیِ آزمونِ پذیرشِ خودکار: کارهای کوچکِ واقعی که مسیرِ GPU این کامپیوتر را ثابت می‌کنند. |
| `setup_kit.py` | آماده‌سازیِ ویرایشگرهای PersianAiKit (عکس/ویدئو/صدا) روی این نود یک‌جا. |
| `motionlib_jobs.py` | کتابخانهٔ حرکت و مدل: کارهای motionlib.* (وارسی/اسکلت‌گذاریِ مدل، وارد کردنِ FBX/blend، خروجیِ Blender و رُبلاکس، پیش‌نمایش) با Blender بی‌سر. هسته: `motionlib_core/`، ابزار: `motionlib_node/`. |
| `up3d_jobs.py` | up3d.render: موتورِ ویدئوی سه‌بعدی (Blender 4.5، Cycles روی GPU) به‌عنوان کارِ صفِ پردازش. |
| `update.py` | به‌روزرسانیِ درجای پوشهٔ سرورِ پردازش بدونِ git و بدونِ خطِ فرمان (Update.bat آن را اجرا می‌کند). |

زیرپوشه‌ها:

- `abagram/` — 39 فایلِ پایتون
- `audio/` — 4 فایلِ پایتون
- `engine/` — 19 فایلِ پایتون
- `requirements.d/` — 0 فایلِ پایتون
- `tools/` — 8 فایلِ پایتون
- `up3d/` — 27 فایلِ پایتون
- `upmarket_comfyui_flask/` — 1 فایلِ پایتون

## آزمون‌ها

42 فایلِ آزمون: `abagram/tests/mock_ig.py`، `abagram/tests/nm_fixture.py`، `abagram/tests/nm_node_e2e.py`، `abagram/tests/test_node_mode.py`، `abagram/tests/test_trend_unit.py`، `tests/test_abagram_jobs.py`، `tests/test_agent_audio.py`، `tests/test_agent_commands.py`، `tests/test_agent_downloads.py`، `tests/test_agent_ollama_pull.py`، `tests/test_agent_platform.py`، `tests/test_agent_service_start.py` (+30).

اجرا:

```
cd processing && python -m unittest discover -s tests   (آزمون‌ها از unittest استفاده می‌کنند)
```

(روی سرور، کارهای سنگین با `flock -w 3600 /root/nm-heavy.lock <دستور>` پشتِ هم اجرا شوند.)

## اگر خواستید X را عوض کنید ⇐ این فایل‌ها

- **نوعِ کارِ تازه** ⇐ یک ماژولِ <نام>_jobs.py با handler بنویس و در دیکشنریِ HANDLERS در agent.py ثبتش کن؛ سمتِ سرور نوعِ کار را در apps/compute بشناسان
- **وابستگی/مدلِ تازه** ⇐ bootstrap.py (نصب) و download_models.py (مدل‌ها) و model_auto.py
- **به‌روزرسانیِ نود** ⇐ update.py و nm_fetch.py
- **اینستاگرام** ⇐ abagram/ و abagram_jobs.py
- **ویدئوی سه‌بعدی** ⇐ up3d/ (سمتِ کار) و engine/ (سمتِ Blender)

## قراردادِ مستندسازی

هر فایل یک docstring ماژول (کارِ فایل، اجزای اصلی، چه کسی آن را صدا می‌زند) و هر کلاس/تابع یک docstring (کار، ورودی/خروجی، اثرِ جانبی) دارد. اگر کدی را عوض کردید، docstringِ همان تابع را هم به‌روز کنید. بررسیِ اینکه یک تغییرِ مستندسازی «فقط کامنت» بوده: `python tools/check_comments_only.py`.

## دانلودِ خودکار و حالتِ «فقط دستی» (۲٫۳۹)

- سایت در هر heartbeat بلوکِ `downloads` را می‌دهد: `mode`/`window` (همیشه) و از «برنامهٔ زمانیِ پردازش» (`backend/apps/compute/rules.py`) کلیدهای `manual`، `allowed`، `next_open`.
- **حالتِ «فقط دستی» (۲٫۳۹):** `manual: true` یا `allowed: false` ⇒ `download_manual()` درست است و `download_allowed()` برای هر دانلودِ بی‌پنجره (دانلودِ خودکار، نصبِ پس‌زمینه) نادرست؛ هیچ بازهٔ یک‌دقیقه‌ای باز نمی‌شود. دانلودی که کاربر با دکمه زده پنجرهٔ خودش را دارد (`window` صریح؛ «» = همین الان) و معاف است.
- عاملِ قدیمی (≤ ۲٫۳۸) `manual` را نمی‌شناسد؛ سایت برایش بازهٔ بستهٔ `04:00-04:01` می‌فرستد (همان میان‌بُرِ پیشین). با به‌روزرسانیِ خودکارِ گره به ۲٫۳۹ این میان‌بُر دیگر لازم نیست.
- «هر شب» و «امشب» را عامل با همان `window` نگه می‌دارد؛ «فردا شب/تاریخ» تا رسیدنِ زمان `allowed: false` است.
- آزمون: `python -m unittest tests.test_agent_downloads` (کلاسِ `ControlTests`: چهار آزمونِ «manual»).

## پذیرشِ نصبِ قدیمیِ Blender (sweep4، ۱۴۰۵/۰۹/۲۱)

`bootstrap.py` نصبی را که پیش‌تر (بدونِ نشانگرِ `.nm-bootstrap.json`، مثلاً از `worker-3d.bat`) با **همان بسته** انجام شده می‌پذیرد، به‌جای دانلودِ دوبارهٔ ۳۸۰ مگابایتی روی خطِ ناپایدار: قلمِ `adopt` در `requirements.d/blender-3d.json` (اندازه و CRC32ِ `blender.exe` و `python.exe`ِ همراهش از زیپِ رسمیِ ۴٫۵٫۱۴، sha256 ِ `blender.exe` + پوشه‌های `4.5/datafiles` و `4.5/scripts`). همهٔ نشانه‌ها نخواند ⇒ پذیرش نیست و همان دانلودِ سنجاق‌شده انجام می‌شود. پس از پذیرش، آیتمِ `gpu` (Cycles کارت را می‌بیند) Blender را یک بار اجرا می‌کند؛ نشانگر با `source: "adopted"` نوشته می‌شود. بدونِ این، `blocked_kinds["up3d.render"]` برقرار می‌ماند و رندرهای سه‌بعدی در صفِ سایت می‌ماندند. آزمون: `tests/test_bootstrap.py` (پنج آزمونِ `adopt`، از جمله سنجاقِ sha256).

## صفحهٔ «الان چه کاری انجام می‌شود» + کنترل‌ها (عاملِ ۲٫۴۵، ۱۴۰۵/۰۹/۲۸)

خواستهٔ مالک: روی هر کامپیوترِ پردازش ببینیم چه کاری، برای چه، و چه اتصالِ راه‌دوری انجام می‌شود و بتوانیم کنترلش کنیم.

- `now_info.py` — منطقِ خالص (بی‌اثرِ جانبی): نامِ فارسیِ هر نوع کار، توضیحِ هر برنامه از خطِ فرمان، شناختنِ اتصال‌های راه‌دور
  (تونلِ پیوندِ NM = `ssh -R`، نشستِ SSH از رخدادهای OpenSSH + فرمانِ نشست، RustDesk، Remote Desktop، جریانِ رله/سایت)،
  پوشاندنِ رازها (`mask`)، ETA از شیبِ پیشرفت، «چرا کند است؟» (`diagnose`) و فهرستِ مجازِ کنترل‌ها (`ACTIONS`، `check_action`).
- `now_page.py` — درونِ عامل: `Control` (مکثِ کلی/حالتِ بازی در `<data>/control/node-pause.json`، دروازهٔ `Job.progress` برای
  مکث/لغو/برگرداندن، مکثِ دانلود، دفترِ کنترل‌ها `control/actions.jsonl` با زمان و «چه کسی»)، `Now` (جمع‌آوری فقط وقتی صفحه باز است
  یا پنل نگاه می‌کند)، سرورِ HTTP فقط روی `127.0.0.1:8799` (محافظِ Host/Origin + توکنِ CSRF)، همگام‌سازی با کارتِ پنل.
  خاموش: `NM_NOW_PAGE=0`؛ پورت: `NM_NOW_PORT`؛ میان‌بر: `NM_NOW_SHORTCUT=0`.
  تونلِ برگشتیِ یک ابزارِ راه‌دورِ جدا از NM (اگر روی این کامپیوتر هست) با الگوی اختیاریِ `NM_NOW_OTHER_TUNNEL_RX` جدا نشان داده می‌شود؛
  بی آن، هر تونلِ `ssh -R` «پیوندِ NM» حساب می‌شود (NM نامِ ابزارهای جدا را در کد نمی‌آورد؛ `tests_remote_split`).
- `now_page.html` — صفحهٔ فارسی/RTL، رقمِ فارسی، هر ۵ ثانیه، همهٔ کادرها تاشو، عرضِ موبایل؛ هر کنترل کادرِ تأیید با متنِ اثر دارد.
- `node_helper.py` — «دستیارِ مدیریتیِ NM» (کارِ زمان‌بندی‌شدهٔ SYSTEM ِ `NM-Node-Helper`): خطِ فرمانِ برنامه‌های سیستمی و رخدادهای SSH
  را می‌خواند و کنترل‌های راه‌دور را اجرا می‌کند: قطعِ نشست، بستنِ موقتِ دسترسی (دیوارِ آتش + RustDesk) و مکثِ تونل — هر دو با
  بازکردنِ خودکار (پیش‌فرض ۱ ساعت؛ حداکثر ۲۴ و ۴ ساعت) و کارِ پشتیبانِ `NM-Remote-Reallow` که حتی اگر دستیار بمیرد سرِ وقت باز می‌کند.
  نصب: `Install-Now-Helper.bat` (یک بار با تأییدِ مدیر؛ `Setup-Services.bat` هم صدایش می‌زند).
- `autostart.ensure_now_shortcut` — میان‌برِ «الان چه کاری انجام می‌شود» (.url) روی دسکتاپ و منوی شروع؛ هر نسخه یک بار.
- قلاب‌ها در `agent.py`: `Job.progress` ⇒ `Control.on_progress`؛ `run_job` ثبت/پایان و خروجِ تازهٔ `Requeued` ⇒
  `POST /api/v1/compute/node/jobs/<uid>/requeue/`؛ در مکثِ کلی نه کار برداشته می‌شود، نه سرویسِ خواسته‌شده روشن می‌شود، نه دانلودِ خودکار؛
  `DownloadManager.hold/release`؛ `caps.now_page` و `caps.paused` در heartbeat.
- `now_files.py` (۲٫۵۱) — «فایل‌ها کجا هستند»: GET /api/files؛ پوشه‌های دیگر در `<data>/now-folders.json`. `now_open.py` — باز شدنِ خودکار پس از ورود؛ خاموش: `NM_NOW_OPEN=0` یا پاک کردنِ NM-Now-Open از Startup.
- آزمون: `tests/test_now_page.py` (۳۳ آزمون، بی ویندوز/شبکه).
- بازبینیِ مرورگری: `tests/now_page_headless.py` (Chromiumِ headless روی VPS با دادهٔ ساختگی؛ عکس‌ها در پوشهٔ خروجی؛ PASS/FAIL).


## عاملِ ۲٫۴۶ — سخت‌سازیِ تولید (۱۴۰۵/۰۹/۲۹)

- `node_ready.py`: «گره آماده نیست» (`NodeNotReady` در `agent.py`) ⇐ کار بی‌شمارشِ تلاش به صف برمی‌گردد و همان نوع مدتی روی این گره بسته می‌شود (`caps.env_blocked`)؛ فضای درایوِ سیستم (`caps.disk_sys_free_gb`).
- مدل‌ها هرگز داخلِ کار دانلود نمی‌شوند: `prepare_models_on_node` (بازهٔ دانلود / «فقط دستی» رعایت می‌شود؛ `NM_NODE_AUTO_PREPARE=0` خاموشش می‌کند).
- موسیقی: `audio/acestep_server.py --home <پوشهٔ داده>` (پیش‌فرض NM_DATA)؛ junction ِ `<code>\vendor` لازم نیست؛ `NM_ACESTEP_ALLOW_DOWNLOAD=1` فقط برای کارِ دستی.
- `ollama_guard.py`: Ollama ِ برنامهٔ سینیِ مالک ⇐ هشدار + نوشتنِ تنظیم‌های جاافتاده در محیطِ کاربر (`NM_OLLAMA_FIX_ENV=0` ⇐ فقط هشدار).
- `ollama_jobs.choose_model`: اگر مدلِ خواسته‌شده این‌جا نیست، اولین `model_alternatives` ِ نصب‌شده.
- `START.bat`: حلقه بی `timeout.exe`.
- آزمون: `python -m unittest tests.test_node_prod`.
- قراردادِ تازه در آزمون‌های قدیمی هم آمد: `test_agent_audio` (و `test_agent_setup` که از آن ارث می‌برد) «مدل نیست» را دیگر شکستِ نهایی نمی‌دانند (NodeNotReady، تکرارپذیر، دانلودِ کارِ گره)؛ بدلِ `start` در `test_agent_platform` مثلِ `start()` ِ واقعی True برمی‌گرداند.

## عاملِ ۲٫۴۷ (nodeprod-fix، ۱۴۰۵/۰۹/۳۰)

- `outbox.py`: پاسخِ «HTTP 507» (دیسکِ سایت پر) ⇐ «wait»: نتیجه روی همین رایانه می‌ماند و بقیهٔ نتیجه‌ها فرستاده می‌شوند؛ سایت کار را
  بی‌شمارشِ تلاش در صف نگه می‌دارد و با آزاد شدنِ جا همین نتیجه را می‌پذیرد.
- `agent.audio_jobs_ready` ⇐ `caps.audio_jobs_ready`: موتورِ صوتیِ در حالِ دانلود یا با وزنِ ناقص (`node_ready.weights_complete`) از پیش
  «آماده نیست» اعلام می‌شود تا سایت کار را اصلاً به این گره ندهد.
- آزمون: `tests/test_node_prod_fix.py`.

## عاملِ ۲٫۵۳ — کارِ واقعی با دو فروشگاه (۱۴۰۵/۱۰/۰۵)

- `load_services_cfg` + `comfy_start_gone` + `comfy_env_follow`: مسیرِ ذخیره‌شدهٔ ComfyUI اگر دیگر وجود ندارد (پوشه جابه‌جا شده)، دوباره جست‌وجو می‌شود و
  `NM_COMFY_DIR`/`NM_COMFYUI_DIR` ِ همان اجرا هم درست می‌شود؛ تنظیمِ دستیِ مالک که هنوز معتبر است دست نمی‌خورد.
- `ollama_jobs.choose_model`: مدلی که در حافظهٔ این رایانه جا نمی‌شود کنار می‌رود و جایگزینِ نصب‌شده برداشته می‌شود (پیش‌تر یک مدلِ ۳۰B صف را بیش از ۱۸ دقیقه نگه می‌داشت).
- Vosk: بستهٔ ویندوز بی DLLهایش «نصب‌شده» شمرده نمی‌شود و فایل‌های جامانده گرفته می‌شود.
- آزمون: `python -m unittest tests.test_node_prod tests.test_agent_downloads`.

## عاملِ ۲٫۶۰ — مرحلهٔ دوم: صدا و ویدیو (۱۴۰۵/۱۰/۰۷)

- **گوشِ گوینده (`hear.py`)**: بعد از ساختِ گفتار، همان صدا با شنوندهٔ فارسی به متن برمی‌گردد و با متنِ اصلی سنجیده می‌شود. اگر واژه‌ای غلط شنیده شد، گفتار با بذرِ دیگر دوباره ساخته و بهترین برداشت نگه داشته می‌شود. در آزمونِ ۴۱۱ واژه‌ای، غلط‌ها از ۱۷ به ۱۱ رسید. سایت نتیجه را در `services/audio/listen.py` می‌خواند. هم‌ارزِ InstAI: `instai/voicetone/hear.py` و `ear.py`.
- **ویدیو (`wan_speed.py`)**: گامِ کم با LoRA شتاب‌دهنده. حالتِ پیش‌فرض با `DEFAULT` عوض می‌شود، نه در گرافِ ComfyUI. هم‌ارزِ InstAI: `instai/providers/comfy/wan_speed.py`.
  نتیجهٔ آزمون (۱۴۰۵/۱۰/۰۷، همان عکس‌ها، نگاه کردن به همهٔ فریم‌ها): «fast + متنی که فقط حرکت را می‌گوید» در هر دو نما بهترین بود (حدودِ ۳۷۰ ثانیه)؛ «best» ۲٫۴ برابر کندتر بود و پا یا دست را در ثلثِ آخر خراب کرد. پس متنِ ویدیو همیشه با حرکت شروع می‌شود و صحنه کوتاه می‌ماند (`services/video/scene_state.compile_prompt`).
- **لب‌خوانی (`lipsync_*.py`)**: پیش از این سایت LatentSync 1.6 را می‌خواست که ۱۸ گیگ حافظهٔ کارت لازم دارد و روی هیچ‌یک از کارت‌های ۱۲ گیگی اجرا نمی‌شد. نسخهٔ ۱٫۵ با ۸ گیگ کار می‌کند. کدِ مدل در `lipsync_net/latentsync` است (Apache-2.0، وزن‌ها openrail++). InsightFace برای کارِ تجاری مجاز نیست، پس چهره با MediaPipe پیدا می‌شود. بارِ اول وزنِ ۵ گیگی به `latentsync_unet_fp16.safetensors` تبدیل می‌شود. خاموش: `NM_LIPSYNC=0`.
- **محیطِ ارثی در `bootstrap.py`**: در `requirements.d/*.json` کلیدِ `inherit` یعنی «torch را از محیطِ دیگری بگیر» (فایلِ `nm-inherit.pth`)؛ چند گیگ دانلودِ تکراری حذف می‌شود.
- **قانونِ دانلود**: بسته‌ای که مدلِ بزرگ دارد باید `"respect_window": true` داشته باشد. بدونِ آن، سیستمی که با اینترنتِ گوشی کار می‌کند هم خودش چند گیگ دانلود می‌کند.
