# کارگرهای صوتی (audio)

> مسیر: `processing/audio/` — این فایل را کسی که بخواهد این بخش را **بدونِ کمکِ Claude** بفهمد و تغییر بدهد می‌خواند. فهرستِ کاملِ فایل‌ها: `docs/FILES-fa.md`.

## این بخش چه می‌کند

کارگرهای GPUِ صدا که هر کدام یک سرورِ HTTPِ کوچک‌اند: گفتارِ فارسی (MOSS-TTS)، جلوه‌های صوتی (MOSS-SFX) و موسیقی (ACE-Step)؛ اسکلتِ مشترک در `_common.py`.

## ساختارِ فایل‌ها

| فایل | کار |
|---|---|
| `_common.py` | اسکلتِ مشترکِ کارگرهای صوتیِ GPU (MOSS-TTS و MOSS-SoundEffect). |
| `acestep_server.py` | موسیقیِ پس‌زمینه با ACE-Step 1.5 از راهِ REST API خودش. |
| `moss_sfx_server.py` | فضاسازی و جلوه‌های صوتی با MOSS-SoundEffect v2.0. |
| `tone_probe.py` | آزمونِ لحن روی همین سرورِ پردازش: یک جمله را با MOSS در چند لحن می‌سازد (طرح را `backend/tools/tone_node_plan.py` می‌نویسد)؛ `--fake` بدونِ مدل؛ `--engine piper --voice-model <onnx>` همان آزمون با Piper (گرهی که هنوز MOSS ندارد). |
| `moss_tts_server.py` | گفتارِ فارسی و کلونِ صدا با MOSS-TTS-Realtime به‌همراهِ LoRA فارسی. |

## آزمون‌ها

## اگر خواستید X را عوض کنید ⇐ این فایل‌ها

- **کارگرِ صوتیِ تازه** ⇐ کلاسی از Worker در _common.py با load/run

## قراردادِ مستندسازی

هر فایل یک docstring ماژول (کارِ فایل، اجزای اصلی، چه کسی آن را صدا می‌زند) و هر کلاس/تابع یک docstring (کار، ورودی/خروجی، اثرِ جانبی) دارد. اگر کدی را عوض کردید، docstringِ همان تابع را هم به‌روز کنید. بررسیِ اینکه یک تغییرِ مستندسازی «فقط کامنت» بوده: `python tools/check_comments_only.py`.


## ۲٫۴۶: پوشهٔ داده و بی‌دانلود داخلِ کار (acestep_server.py)

- `--home` پیش‌فرض NM_DATA (پوشهٔ دادهٔ گره)؛ پوشهٔ کد فقط عقب‌نشینیِ نصب‌های قدیمی.
- بخش‌های لازمی که فقط در `models\acestep\checkpoints` هست با junction به `vendor\ACE-Step-1.5\checkpoints` (جایی که API ِ ACE-Step می‌خواند) پیوند می‌شوند.
- فقط سه بخش لازم است (`acestep-v15-turbo`، `vae`، `Qwen3-Embedding-0.6B`)؛ هر دانلودِ خودکارِ ACE-Step ممنوع است ⇐ خطِ `NM_MODELS_INCOMPLETE` و کدِ خروجِ ۳ (عامل کار را بی‌شمارشِ تلاش برمی‌گرداند و دانلود را کارِ خودِ گره می‌کند).
