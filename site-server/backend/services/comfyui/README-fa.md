# کلاینتِ ComfyUI

> مسیر: `backend/services/comfyui/` — این فایل را برای توسعه‌دهنده‌ای نوشته‌ایم که قرار است بدونِ Claude کد را بفهمد و عوض کند.

ساختِ تصویر/ویدیو با گردش‌کارِ JSON در ComfyUI: `client.py` (HTTP مستقیم)، `remote.py` (از طریقِ سرورِ پردازش) و `workflows.py` (الگوهای نسخه‌دار).

## فایل‌ها

| فایل | کارش |
|---|---|
| `__init__.py` | کلاینتِ ComfyUI برای ساختِ تصویر/ویدیو با گردش‌کارِ JSON: `client.py` (مستقیم HTTP)، `remote.py` (از طریقِ سرورِ پردازش `agent://`) و `workflows.py` (الگوهای نسخه‌دارِ گردش‌کار). |
| `client.py` | کلاینتِ ComfyUI (برگرفته از نمونهٔ Flask) با timeout، خطاهای نوع‌دار و نشانیِ قابل‌تنظیم: `ComfyUIClient.generate(workflow, dest_dir, filename)` گردش‌کار را می‌فرستد، منتظر می‌ماند و خروجی را دانلود می‌کند. |
| `remote.py` | ComfyUI روی سرورِ پردازش (agent://) — همان ComfyUIClient، ولی کار به‌جای HTTP ِ مستقیم به صفِ apps.compute می‌رود و یکی از سرورهای پردازش (GPU) آن را انجام می‌دهد. |
| `workflows.py` | الگوهای نسخه‌دارِ گردش‌کارِ ComfyUI: هر کدام `<name>_<version>.json` + مانیفستِ `<name>_<version>.manifest.json`؛ `load_workflow` بار می‌کند و `patch_workflow` ورودی‌ها (پرامپت، seed، تصویر) را جایگزین می‌کند. |
| `workflows/` | فایل‌های داده (JSON گردش‌کار، فونت، مدل نویزگیر و …) — بدونِ کدِ اجرایی؛ فهرستِ دقیق در `docs/FILES-fa.md` |

## اگر خواستید X را عوض کنید ⇒ این فایل‌ها

- **گردش‌کارِ تازه** ⇒ `workflows.py` (+ فایل‌های `<name>_<version>.json`)

## ارتباط با بقیه

توسطِ `apps/content` و `apps/design_studio` برای تصویر/ویدیو صدا زده می‌شود.

## قراردادِ کد

- بالای هر فایل یک docstringِ فارسی می‌گوید فایل چه می‌کند؛ هر تابع/کلاس هم docstring دارد (ورودی، خروجی، اثرِ جانبی).
- مهاجرت‌ها (`migrations/`) فقط یک سرفایلِ کوتاه دارند.
- برای اطمینان از اینکه فقط کامنت عوض شده: `python tools/check_comments_only.py` (از ریشهٔ مخزن).
