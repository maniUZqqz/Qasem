# فراخوانیِ هوشِ مصنوعی

> مسیر: `backend/services/ai/` — این فایل را برای توسعه‌دهنده‌ای نوشته‌ایم که قرار است بدونِ Claude کد را بفهمد و عوض کند.

همهٔ راه‌های رسیدن به مدل: دروازهٔ سیاست‌دار (`gateway.py`)، حل‌کنندهٔ ارائه‌دهنده‌ها (`providers.py`، `factory.py`)، مسیریابیِ دومسیرهٔ لوکال/متیس (`routing.py`، `priority.py`، `status.py`)، کلاینت‌ها (`ollama.py`، `ollama_remote.py`، `openai_compat.py`)، فهرستِ مدل‌ها و دانلودشان (`model_catalog.py`، `model_pull.py`، `models_registry.py`، `router.py`)، embeddings و پرامپت‌های نسخه‌دار (`prompts/`).

## فایل‌ها

| فایل | کارش |
|---|---|
| `__init__.py` | بستهٔ فراخوانیِ هوشِ مصنوعی: دروازهٔ سیاست‌دار (gateway.py)، حل‌کنندهٔ ارائه‌دهنده‌ها (providers.py، factory.py)، مسیریابیِ لوکال/متیس (routing.py، priority.py، status.py)، کلاینت‌ها (ollama.py، ollama_remote.py،… |
| `embeddings.py` | جست‌وجوی معنایی (برداری) محصول با embeddingهای Ollama. |
| `factory.py` | ساختِ کلاینتِ قابل‌استفاده از یک ردیفِ ارائه‌دهنده: می‌داند «چگونه» با Ollama، ComfyUI یا API سازگار با OpenAI صحبت کند، ولی «آیا» اجازه دارد یا نه را gateway تعیین می‌کند. |
| `gateway.py` | تنها دروازهٔ بینِ منطقِ کسب‌وکار و هر ارائه‌دهندهٔ AI. |
| `model_catalog.py` | فهرستِ مدل‌های لوکالِ شناخته‌شده: اندازه، کار، زنجیرهٔ جایگزین و فهرستِ مجازِ دانلود (۱۴۰۵/۰۸/۱۲). |
| `model_pull.py` | دانلودِ مدلِ لوکال از پنل: کارِ `ollama.pull` در صفِ سرورِ پردازش (۱۴۰۵/۰۸/۱۲). |
| `models_registry.py` | «این ماشین واقعاً چه مدل‌های Ollamaای دارد؟» — نامِ مدل در کد ثابت نیست؛ این ماژول مدل‌های نصب‌شده را می‌خواند و برای هر کار بهترین موجود را برمی‌گرداند: `installed`، `resolve_installed`، `candidates`. |
| `ollama.py` | تنها جایی که با APIِ Ollama صحبت می‌کند (`OllamaProvider`): تولیدِ متن/JSON، چتِ تصویری، بازیابی از خروجیِ ناقص (`repair_json`، `close_truncated_json`) و حذفِ زنجیرهٔ استدلال. |
| `ollama_remote.py` | Ollama روی سرورِ پردازش (agent://) — همان OllamaProvider، ولی درخواست به‌جای HTTP ِ مستقیم به صفِ apps.compute می‌رود و گره‌ای که Ollama دارد آن را اجرا می‌کند (همان قراردادِ ComfyUI در services/comfyui/remote.py). |
| `openai_compat.py` | ارائه‌دهندهٔ چتِ سازگار با OpenAI هم‌شکل با OllamaProvider (OpenAI، OpenRouter، Metis، Groq و …): `OpenAICompatProvider`، با تصویر به‌صورت data-URL و بازیابی از خطاهای موقت. |
| `priority.py` | اولویتِ هوش مصنوعی: «اول لوکال» یا «اول متیس» (تصمیمِ مالک، ۱۴۰۵/۰۸/۱۲). |
| `providers.py` | «هر قابلیت را چه کسی انجام می‌دهد؟» — منطقِ کسب‌وکار می‌پرسد «چه کسی می‌تواند TEXT را انجام دهد؟» و فهرستِ مرتبِ ارائه‌دهنده‌های حل‌شده (`Resolved`) را می‌گیرد؛ نمی‌داند جواب از ردیفِ دیتابیس آمد یا از پیش‌فرضِ `.env`. |
| `router.py` | نگاشتِ «نوعِ کار ⇒ مدل» — نامِ مدل هرگز در منطقِ کسب‌وکار ثابت نمی‌شود: `models_for` فهرستِ مرتبِ مدل‌های واقعاً نصب‌شده را می‌دهد، `model_for` بهترین‌شان را و `configured_model` مقدارِ تنظیم‌شده را. |
| `routing.py` | مسیریابیِ هوش مصنوعی: لوکال (Ollama روی سرورِ پردازش) و متیس (API)، با اولویتِ قابلِ تنظیم. |
| `status.py` | وضعِ زندهٔ دو مسیرِ هوش مصنوعی (لوکال / متیس) برای پنل و جنگو ادمین، و دکمه‌های «آزمون». |
| `prompts/` | زیرپوشه — جزئیات در `prompts/README-fa.md` (اگر هست) یا فهرستِ `docs/FILES-fa.md` |

## اگر خواستید X را عوض کنید ⇒ این فایل‌ها

- **اولویتِ لوکال/متیس یا قطعِ مدار** ⇒ `priority.py`، `routing.py`، `status.py`
- **نامِ مدلِ پیش‌فرض** ⇒ `router.py`، `models_registry.py` و تنظیماتِ `UPMARKET_AI`
- **سیاستِ داده (چه چیزی بیرون برود)** ⇒ `gateway.py`
- **یک مدلِ قابلِ‌دانلودِ تازه** ⇒ `model_catalog.py`

## ارتباط با بقیه

`apps/ai`، `apps/ai_engine` و `apps/compute` (سرورهای پردازش) با این بسته کار می‌کنند.

## قراردادِ کد

- بالای هر فایل یک docstringِ فارسی می‌گوید فایل چه می‌کند؛ هر تابع/کلاس هم docstring دارد (ورودی، خروجی، اثرِ جانبی).
- مهاجرت‌ها (`migrations/`) فقط یک سرفایلِ کوتاه دارند.
- برای اطمینان از اینکه فقط کامنت عوض شده: `python tools/check_comments_only.py` (از ریشهٔ مخزن).
