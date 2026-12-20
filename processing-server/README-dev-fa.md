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
