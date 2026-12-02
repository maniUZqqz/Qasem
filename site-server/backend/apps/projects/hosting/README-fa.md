# انتشارِ سایت روی اینترنت (hosting)

> مسیر: `backend/apps/projects/hosting/` — این فایل را کسی که بخواهد این بخش را **بدونِ کمکِ Claude** بفهمد و تغییر بدهد می‌خواند. فهرستِ کاملِ فایل‌ها: `docs/FILES-fa.md`.

## این بخش چه می‌کند

انتشارِ واقعیِ سایتِ ساخته‌شده: نسخه‌سازی، مهاجرت، جابه‌جاییِ اتمی، آزمایشِ سلامت و بازگشتِ خودکار (`publisher.py`)؛ تنها جایی که به سیستم‌عامل دست می‌زند `sysops.py` (کاربر، systemd، nginx، certbot) است؛ دامنهٔ سفارشی و DNS در `domains.py`؛ API در `api.py`.

## ساختارِ فایل‌ها

| فایل | کار |
|---|---|
| `api.py` | APIِ انتشار روی اینترنت — زیرِ /api/v1/studio/projects/<slug>/hosting/ . فقط کارمند (مثلِ بقیهٔ سایت‌ساز). |
| `domains.py` | دامنهٔ سفارشی: پاک‌سازیِ ورودی، سایت‌های ممنوع، بررسیِ DNS و متنِ راهنمای فارسی. |
| `publisher.py` | انتشارِ واقعیِ سایت روی اینترنت: نسخه‌سازی، مهاجرت، جابه‌جاییِ اتمی، آزمایشِ سلامت، بازگشتِ خودکار. |
| `sysops.py` | تنها جایی که انتشارِ سایت به سیستم‌عامل دست می‌زند (کاربر، systemd، nginx، certbot). |

## مسیرهای API/صفحه (از urlهای واقعیِ Django)

- `GET /api/v1/studio/projects/<slug:slug>/hosting/` ⇐ status
- `POST /api/v1/studio/projects/<slug:slug>/hosting/publish/` ⇐ do_publish
- `POST /api/v1/studio/projects/<slug:slug>/hosting/stop/` ⇐ view
- `POST /api/v1/studio/projects/<slug:slug>/hosting/start/` ⇐ view
- `POST /api/v1/studio/projects/<slug:slug>/hosting/rollback/` ⇐ view
- `POST /api/v1/studio/projects/<slug:slug>/hosting/unpublish/` ⇐ view
- `POST /api/v1/studio/projects/<slug:slug>/hosting/purge/` ⇐ do_purge
- `POST /api/v1/studio/projects/<slug:slug>/hosting/reset-admin/` ⇐ view
- `DELETE / POST /api/v1/studio/projects/<slug:slug>/hosting/domain/` ⇐ domain
- `POST /api/v1/studio/projects/<slug:slug>/hosting/domain/check/` ⇐ domain_check
- `GET / POST /api/v1/studio/projects/<slug:slug>/hosting/messages/` ⇐ messages

## وابستگی به اپ‌های دیگر

از این اپ‌ها import می‌کند (تعدادِ importها): `projects` (7)، `code_generation` (2).

## آزمون‌ها

## اگر خواستید X را عوض کنید ⇐ این فایل‌ها

- **قاعده‌های دامنه/DNS** ⇐ domains.py
- **مراحلِ انتشار** ⇐ publisher.py
- **فرمان‌های سیستم‌عامل** ⇐ sysops.py

## قراردادِ مستندسازی

هر فایل یک docstring ماژول (کارِ فایل، اجزای اصلی، چه کسی آن را صدا می‌زند) و هر کلاس/تابع یک docstring (کار، ورودی/خروجی، اثرِ جانبی) دارد. اگر کدی را عوض کردید، docstringِ همان تابع را هم به‌روز کنید. بررسیِ اینکه یک تغییرِ مستندسازی «فقط کامنت» بوده: `python tools/check_comments_only.py`.
