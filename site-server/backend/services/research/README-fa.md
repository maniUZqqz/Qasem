# پژوهش: رقبا، بازارگاه‌ها و ترندها

> مسیر: `backend/services/research/` — این فایل را برای توسعه‌دهنده‌ای نوشته‌ایم که قرار است بدونِ Claude کد را بفهمد و عوض کند.

خزشِ سایتِ رقیب (`shop_crawler.py`)، دادهٔ دیجی‌کالا/ترب/باسلام و جست‌وجوی وب (`web.py`)، تطبیقِ محصولِ رقیب با محصولِ ما (`product_match.py`)، حضورِ محصول در کانال‌ها (`channels.py`)، ترندها (`trends.py`) و تحلیلِ تماسِ فروش (`call_analysis.py`).

## فایل‌ها

| فایل | کارش |
|---|---|
| `__init__.py` | پژوهش: خزشِ سایتِ رقیب (shop_crawler)، دادهٔ بازارگاه‌ها و وب (web)، تطبیقِ محصول (product_match)، حضورِ محصول در کانال‌ها (channels)، ترندها (trends)، تحلیلِ تماسِ فروش (call_analysis). |
| `call_analysis.py` | «تماسِ فروشِ ضبط‌شده واقعاً چه گفت؟» (صفحهٔ ۷ بند ۲): دو گامِ جدا — رونویسی با Whisper (روی ماشینِ خودمان) و تحلیل با مدل؛ `run(...)` کلِ مسیر را اجرا می‌کند. |
| `channels.py` | «کجا بفروشم؟» — is this product sold on Digikala / Basalam / Torob, and how. |
| `product_match.py` | «رقیبِ کالایی» — does this competitor sell the same (or a substitutable) product? This module is the one place that decides it. |
| `shop_crawler.py` | خواندنِ سایتِ خودِ رقیب: کدام محصول و چه قیمت. |
| `trends.py` | «الان مردم دربارهٔ چه حرف می‌زنند؟» (بند ۶ ایده‌ها): منبعِ ترندها (RSS گوگل‌ترندز و …) و آنچه عمداً وانمود نمی‌کنیم؛ `fetch`، `fetch_region`، `parse_rss`، `expand`؛ خطا: `TrendsUnavailable`. |
| `web.py` | پژوهشِ خودکارِ رقبا (فاز ۶): کد دادهٔ واقعیِ بازارگاه‌ها را می‌گیرد تا مالک مجبور نباشد دستی وارد کند — `search_digikala`، `search_torob`، `search_basalam`، جست‌وجوی وب (`searxng`/`brave`)، `google_news`؛ منبع‌ها در `SOURCES`. |

## اگر خواستید X را عوض کنید ⇒ این فایل‌ها

- **منبعِ دادهٔ بازارگاهِ تازه** ⇒ `web.py` ⇒ `SOURCES`
- **قاعدهٔ «همان محصول»** ⇒ `product_match.py`

## ارتباط با بقیه

از `apps/ai` (رقبا/فرصت‌ها/ترندها) فراخوانی می‌شود.

## قراردادِ کد

- بالای هر فایل یک docstringِ فارسی می‌گوید فایل چه می‌کند؛ هر تابع/کلاس هم docstring دارد (ورودی، خروجی، اثرِ جانبی).
- مهاجرت‌ها (`migrations/`) فقط یک سرفایلِ کوتاه دارند.
- برای اطمینان از اینکه فقط کامنت عوض شده: `python tools/check_comments_only.py` (از ریشهٔ مخزن).
