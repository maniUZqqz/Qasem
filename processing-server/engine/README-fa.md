# موتورِ سه‌بعدی (engine)

> مسیر: `processing/engine/` — این فایل را کسی که بخواهد این بخش را **بدونِ کمکِ Claude** بفهمد و تغییر بدهد می‌خواند. فهرستِ کاملِ فایل‌ها: `docs/FILES-fa.md`.

## این بخش چه می‌کند

کدی که داخلِ Blender اجرا می‌شود (`up3d_engine/`): ساختِ صحنه (`main.py`)، محیط‌ها، شخصیت‌ها (MPFB)، اسکلت و حرکت‌ها (`rig.py`، `motions.py`، `clips.py`)، چهره، نور و رندر (Cycles). `run.py` نقطهٔ ورود است و ریگ‌ها در `rigs/*.json`.

## ساختارِ فایل‌ها

| فایل | کار |
|---|---|
| `run.py` | ورودیِ Blender: blender -b --python engine/run.py -- --mode render --compiled job/compiled.json --out job/ |

زیرپوشه‌ها:

- `rigs/` — 0 فایلِ پایتون
- `up3d_engine/` — 18 فایلِ پایتون

## آزمون‌ها

## اگر خواستید X را عوض کنید ⇐ این فایل‌ها

- **محیطِ تازه** ⇐ up3d_engine/environments.py
- **حرکتِ تازه** ⇐ up3d_engine/motions.py
- **محصولِ تازه** ⇐ up3d_engine/products.py

## قراردادِ مستندسازی

هر فایل یک docstring ماژول (کارِ فایل، اجزای اصلی، چه کسی آن را صدا می‌زند) و هر کلاس/تابع یک docstring (کار، ورودی/خروجی، اثرِ جانبی) دارد. اگر کدی را عوض کردید، docstringِ همان تابع را هم به‌روز کنید. بررسیِ اینکه یک تغییرِ مستندسازی «فقط کامنت» بوده: `python tools/check_comments_only.py`.
