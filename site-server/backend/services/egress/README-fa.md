# پراکسی/VPN به‌ازای هر سرویسِ بیرونی

> مسیر: `backend/services/egress/` — این فایل را برای توسعه‌دهنده‌ای نوشته‌ایم که قرار است بدونِ Claude کد را بفهمد و عوض کند.

هر تماس با یک سرویسِ فیلترشده (تلگرام، NovinHub، …) از این بسته می‌گذرد: `route_for(سرویس)` می‌گوید مستقیم یا از کدام پراکسی؛ `session_for/get/post` تماس را می‌زنند. فهرستِ بستهٔ سرویس‌ها در `catalog.py` است؛ هر چیزِ بیرونِ آن همیشه مستقیم می‌رود. کلاینتِ SOCKS5 خودمان (`socks.py`) و تونلِ TCP (`tunnel.py`) هم این‌جاست.

## فایل‌ها

| فایل | کارش |
|---|---|
| `__init__.py` | بستهٔ پراکسی/VPN به‌ازای هر سرویس. استفاده: `from services import egress` ⇒ `egress.get("telegram", url)` یا `egress.session_for("novinhub")`. |
| `catalog.py` | فهرستِ بستهٔ سرویس‌های بیرونی که اجازهٔ عبور از پراکسی/VPN دارند؛ هر چیزِ بیرون از این فهرست همیشه مستقیم می‌رود. |
| `core.py` | «تماس با سرویسِ بیرونی از کدام راه خارج شود؟» — جایی واحد: `route_for(service)` می‌گوید مستقیم یا از کدام پراکسی؛ `session_for`/`get`/`post`/`request` تماس را از همان مسیر می‌زنند. |
| `errors.py` | خطای پراکسی به فارسی و بدونِ هیچ رازی: `EgressError`/`EgressTimeout`، `classify` (نوعِ خطا از استثنای requests/httpx/socks)، `message_for` (جملهٔ فارسی) و `from_exception`. |
| `probe.py` | دکمهٔ «آزمون»: «دنیا من را از کدام IP می‌بیند و این مسیر به کدام سرویس‌ها می‌رسد؟»؛ `run(route)` و `check_service(...)` با یک مسیر سه پرسش را جواب می‌دهند. |
| `socks.py` | کلاینتِ کوچکِ SOCKS5 (RFC 1928 و ۱۹۲۹ نام/رمز) بدونِ بستهٔ ثالث: برای پراکسیِ V2Ray/Xray؛ `connect` تونل را باز می‌کند و `requests_adapter`/`httpx_transport` آن را به requests/httpx وصل می‌کنند. |
| `tunnel.py` | سوکتِ خامِ TCP به `host:port` از «درونِ» پراکسیِ یک مسیر، برای کلاینت‌هایی با پروتکلِ خودشان (مثل MTProtoِ تلگرام): `open_socket` و `telethon_kwargs`. |
| `util.py` | خواندنِ آنچه مالک برای پراکسی می‌نویسد: نشانی (URL)، `host:port`، `user:pass@host:port` یا `host:port:user:pass`؛ توابع: `parse`، `clean_fields`، `valid_host`، `is_local_host`. |

## اگر خواستید X را عوض کنید ⇒ این فایل‌ها

- **سرویسِ بیرونیِ تازه که پشتِ پراکسی برود** ⇒ `catalog.py`
- **پیامِ فارسیِ خطای پراکسی** ⇒ `errors.py`
- **دکمهٔ «آزمون» پراکسی** ⇒ `probe.py`

## ارتباط با بقیه

تنظیماتِ پراکسی در پنل «پراکسی و VPN» و اپِ `apps/egress`.

## قراردادِ کد

- بالای هر فایل یک docstringِ فارسی می‌گوید فایل چه می‌کند؛ هر تابع/کلاس هم docstring دارد (ورودی، خروجی، اثرِ جانبی).
- مهاجرت‌ها (`migrations/`) فقط یک سرفایلِ کوتاه دارند.
- برای اطمینان از اینکه فقط کامنت عوض شده: `python tools/check_comments_only.py` (از ریشهٔ مخزن).
