# منطقِ کسب‌وکارِ مستقل از جنگو

> مسیر: `backend/services/` — این فایل را برای توسعه‌دهنده‌ای نوشته‌ایم که قرار است بدونِ Claude کد را بفهمد و عوض کند.

پوشهٔ `services/` همهٔ «کارهای سنگین و مستقل از ویو» را نگه می‌دارد: هوشِ مصنوعی، صدا، ComfyUI، ویرایشِ ویدیو، خروجیِ شبکه با پراکسی، تصویر، رسانه، انتشار، پژوهش و ویدیو. اپ‌های `apps/*` این ماژول‌ها را صدا می‌زنند؛ این‌جا ویو و سریالایزر نیست. فایل‌های `tests_*.py` آزمونِ همین ماژول‌ها هستند و با `python manage.py test services.tests_<نام>` اجرا می‌شوند. فایل‌های داده (فونت، مدل onnx/rnnn، json) در فهرستِ پایینِ README هر زیرپوشه آمده‌اند.

## فایل‌ها

| فایل | کارش |
|---|---|
| `__init__.py` | پوشهٔ `services/` = منطقِ کسب‌وکارِ مستقل از جنگو/ویوها: هوشِ مصنوعی (ai)، صدا (audio)، ComfyUI، ویرایشِ ویدیو (editing)، خروجیِ شبکه با پراکسی (egress)، تصویر (imaging)، رسانه (media)، انتشار (publishing)، پژوهش (research)،… |
| `gpu.py` | هماهنگیِ حافظهٔ GPU بینِ Ollama و ComfyUI روی یک کارت (به‌صورتِ best-effort): پیش از کارِ ComfyUI مدل‌های Ollama را خالی می‌کند و برعکس (`before_comfyui_work`، `before_ollama_work`، `free_comfyui_memory`، `unload_ollama_models`). |
| `hardware.py` | «این ماشین واقعاً چیست؟» (نقشهٔ راه ۸٫۵: ظرفیت را از اندازه‌گیری حساب کن نه از نامِ مدل): GPUها (`gpus`)، VRAM، تعدادِ هسته، RAM و اثرِ انگشت و پروفایلِ سخت‌افزار (`profile`، `fingerprint`). |
| `net.py` | بررسیِ سریعِ «آیا این سرویس اصلاً گوش می‌دهد؟» با اتصالِ TCP کوتاه (روی ویندوز رد شدنِ اتصال به localhost چند ثانیه طول می‌کشد): `is_listening(url)` و `clear_cache()`. |
| `safenet.py` | GET امنِ خروجی برای قابلیت‌هایی که چیزی را از نشانیِ کاربر/کاتالوگ می‌گیرند (تصویر، صفحه، JSON): فقط http/https، فقط IPهای عمومی (ضدِ SSRF)، سقفِ حجم و ریدایرکت، و redact کردنِ نشانی در لاگ. |
| `tests.py` | آزمون‌های «services» — موضوع: عمومی (29 آزمون در 5 کلاس). |
| `tests_audio.py` | آزمون‌های «services» — موضوع: audio (51 آزمون در 13 کلاس). |
| `tests_autoedit_asr.py` | آزمون‌های «services» — موضوع: autoedit asr (4 آزمون در 2 کلاس). |
| `tests_autoedit_audio.py` | «خروجی همزمان پخش می‌شود و صداها روی هم می‌افتند» — the regression tests of the overlapping-sound bug (1405/08/22). |
| `tests_autoedit_brief.py` | آزمون‌های «services» — موضوع: autoedit brief (14 آزمون در 5 کلاس). |
| `tests_autoedit_director.py` | آزمون‌های «services» — موضوع: autoedit director (5 آزمون در 1 کلاس). |
| `tests_autoedit_fixes.py` | آزمون‌های «services» — موضوع: autoedit fixes (22 آزمون در 5 کلاس). |
| `tests_autoedit_more.py` | آزمون‌های «services» — موضوع: autoedit more (29 آزمون در 5 کلاس). |
| `tests_autoedit_quality.py` | آزمون‌های «services» — موضوع: autoedit quality (40 آزمون در 5 کلاس). |
| `tests_autoedit_selftest.py` | آزمون‌های «services» — موضوع: autoedit selftest (9 آزمون در 1 کلاس). |
| `tests_broll.py` | آزمون‌های «services» — موضوع: broll (20 آزمون در 4 کلاس). |
| `tests_caption_styles_render.py` | آزمون‌های «services» — موضوع: caption styles render (4 آزمون در 2 کلاس). |
| `tests_captions.py` | آزمون‌های «services» — موضوع: captions (19 آزمون در 6 کلاس). |
| `tests_color.py` | آزمون‌های «services» — موضوع: color (20 آزمون در 3 کلاس). |
| `tests_director.py` | آزمون‌های «services» — موضوع: director (108 آزمون در 16 کلاس). |
| `tests_director_titles.py` | آزمون‌های «services» — موضوع: director titles (16 آزمون در 5 کلاس). |
| `tests_editing.py` | آزمون‌های «services» — موضوع: editing (61 آزمون در 10 کلاس). |
| `tests_editing_digits.py` | دورِ دومِ آزمونِ چغر: رقم‌های نتیجهٔ تدوینِ خودکار فارسی‌اند («۲۰ سکوت، روی‌هم ۱۵ ثانیه»؛ پنل پیش‌تر نیمی را لاتین نشان می‌داد). |
| `tests_editing_language.py` | آزمون‌های «services» — موضوع: editing language (15 آزمون در 4 کلاس). |
| `tests_editor_pro.py` | آزمون‌های «services» — موضوع: editor pro (31 آزمون در 4 کلاس). |
| `tests_editor_pro2.py` | آزمون‌های «services» — موضوع: editor pro2 (38 آزمون در 9 کلاس). |
| `tests_effects.py` | آزمون‌های «services» — موضوع: effects (18 آزمون در 2 کلاس). |
| `tests_enhance.py` | آزمون‌های «services» — موضوع: enhance (26 آزمون در 8 کلاس). |
| `tests_fa_pron.py` | آزمون‌های «services» — موضوع: fa pron (136 آزمون در 19 کلاس). |
| `tests_fa_pron_round2.py` | آزمون‌های «services» — موضوع: fa pron round2 (64 آزمون در 11 کلاس). |
| `tests_fa_pron_round3.py` | آزمون‌های «services» — موضوع: fa pron round3 (39 آزمون در 8 کلاس). |
| `tests_fa_pron_round4.py` | آزمون‌های «services» — موضوع: fa pron round4 (45 آزمون در 6 کلاس). |
| `tests_fa_pron_round5.py` | آزمون‌های «services» — موضوع: fa pron round5 (44 آزمون در 8 کلاس). |
| `tests_fa_pron_round6.py` | آزمون‌های «services» — موضوع: fa pron round6 (29 آزمون در 5 کلاس). |
| `tests_faces.py` | آزمون‌های «services» — موضوع: faces (32 آزمون در 7 کلاس). |
| `tests_ffmpeg_real.py` | آزمون‌های «services» — موضوع: ffmpeg real (7 آزمون در 1 کلاس). |
| `tests_hardening.py` | آزمون‌های «services» — موضوع: hardening (28 آزمون در 9 کلاس). |
| `tests_library.py` | آزمون‌های «services» — موضوع: library (22 آزمون در 6 کلاس). |
| `tests_media.py` | آزمون‌های «services» — موضوع: media (11 آزمون در 3 کلاس). |
| `tests_media_cache.py` | آزمون‌های «services» — موضوع: media cache (16 آزمون در 6 کلاس). |
| `tests_music.py` | آزمون‌های «services» — موضوع: music (21 آزمون در 5 کلاس). |
| `tests_placement.py` | آزمون‌های «services» — موضوع: placement (19 آزمون در 2 کلاس). |
| `tests_profile.py` | آزمون‌های «services» — موضوع: profile (20 آزمون در 5 کلاس). |
| `tests_qc.py` | آزمون‌های «services» — موضوع: qc (34 آزمون در 6 کلاس). |
| `tests_repurpose.py` | آزمون‌های «services» — موضوع: repurpose (20 آزمون در 4 کلاس). |
| `tests_scene_state.py` | آزمون‌های «services» — موضوع: scene state (18 آزمون در 5 کلاس). |
| `tests_silence_intel.py` | آزمون‌های «services» — موضوع: silence intel (28 آزمون در 6 کلاس). |
| `tests_subtitles.py` | آزمون‌های «services» — موضوع: subtitles (30 آزمون در 5 کلاس). |
| `tests_subtitles_stamp.py` | آزمون‌های «services» — موضوع: subtitles stamp (7 آزمون در 3 کلاس). |
| `tests_timeline.py` | آزمون‌های «services» — موضوع: timeline (26 آزمون در 4 کلاس). |
| `tests_timeline_project.py` | The «دستی» workspace's timeline: what the panel's JSON becomes, the filtergraph it builds, and a few REAL ffmpeg renders (clip sound, speed, stills, text, transitions, per-clip effects, program-wide tools in stage two). |
| `tests_titles.py` | آزمون‌های «services» — موضوع: titles (25 آزمون در 3 کلاس). |
| `tests_transcribe.py` | آزمون‌های «services» — موضوع: transcribe (20 آزمون در 5 کلاس). |
| `tests_trust.py` | آزمون‌های «services» — موضوع: trust (10 آزمون در 1 کلاس). |
| `ai/` | زیرپوشه — جزئیات در `ai/README-fa.md` (اگر هست) یا فهرستِ `docs/FILES-fa.md` |
| `audio/` | زیرپوشه — جزئیات در `audio/README-fa.md` (اگر هست) یا فهرستِ `docs/FILES-fa.md` |
| `comfyui/` | زیرپوشه — جزئیات در `comfyui/README-fa.md` (اگر هست) یا فهرستِ `docs/FILES-fa.md` |
| `content/` | زیرپوشه — جزئیات در `content/README-fa.md` (اگر هست) یا فهرستِ `docs/FILES-fa.md` |
| `editing/` | زیرپوشه — جزئیات در `editing/README-fa.md` (اگر هست) یا فهرستِ `docs/FILES-fa.md` |
| `egress/` | زیرپوشه — جزئیات در `egress/README-fa.md` (اگر هست) یا فهرستِ `docs/FILES-fa.md` |
| `imaging/` | زیرپوشه — جزئیات در `imaging/README-fa.md` (اگر هست) یا فهرستِ `docs/FILES-fa.md` |
| `media/` | زیرپوشه — جزئیات در `media/README-fa.md` (اگر هست) یا فهرستِ `docs/FILES-fa.md` |
| `publishing/` | زیرپوشه — جزئیات در `publishing/README-fa.md` (اگر هست) یا فهرستِ `docs/FILES-fa.md` |
| `research/` | زیرپوشه — جزئیات در `research/README-fa.md` (اگر هست) یا فهرستِ `docs/FILES-fa.md` |
| `video/` | زیرپوشه — جزئیات در `video/README-fa.md` (اگر هست) یا فهرستِ `docs/FILES-fa.md` |

## اگر خواستید X را عوض کنید ⇒ این فایل‌ها

- **یک ارائه‌دهندهٔ AI تازه یا مسیرِ مدل** ⇒ `ai/providers.py`، `ai/factory.py`، `ai/gateway.py`، `ai/routing.py`
- **پرامپتِ یک قابلیت** ⇒ `ai/prompts/*.py`
- **موتورِ صدا یا گویندگی** ⇒ `audio/engines.py`، `audio/tts.py`، `audio/fa_pron/`
- **افزودنِ یک ابزارِ ویرایشِ ویدیو** ⇒ `editing/tools.py` یا (برای کارگردانِ خودکار) `editing/director/tools.py`
- **افزودنِ سرویسِ بیرونیِ پشتِ پراکسی** ⇒ `egress/catalog.py`

## ارتباط با بقیه

اپ‌های `apps/ai`، `apps/content`، `apps/jobs`، `apps/inbox` و … این‌جا را صدا می‌زنند؛ تنظیمات از `config/settings.py`.

## قراردادِ کد

- بالای هر فایل یک docstringِ فارسی می‌گوید فایل چه می‌کند؛ هر تابع/کلاس هم docstring دارد (ورودی، خروجی، اثرِ جانبی).
- مهاجرت‌ها (`migrations/`) فقط یک سرفایلِ کوتاه دارند.
- برای اطمینان از اینکه فقط کامنت عوض شده: `python tools/check_comments_only.py` (از ریشهٔ مخزن).
