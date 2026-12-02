# پراکسی و VPN خروجی (egress)

> مسیر: `backend/apps/egress/` — این فایل را کسی که بخواهد این بخش را **بدونِ کمکِ Claude** بفهمد و تغییر بدهد می‌خواند. فهرستِ کاملِ فایل‌ها: `docs/FILES-fa.md`.

## این بخش چه می‌کند

تنظیمِ اینکه ترافیکِ خروجیِ هر سرویسِ NM (مثلاً تلگرام یا هوش مصنوعی) مستقیم برود یا از کدام پراکسی/VPN: مدل‌ها (`EgressProxy` و جدولِ مسیریابی)، وضعیتِ بدونِ رمز برای صفحهٔ تنظیمات و نودِ GPU (`state.py`)، بررسیِ سلامتِ زمان‌بندی‌شده (`tasks.py`) و بی‌اعتبار کردنِ کش با هر تغییر (`signals.py`). منطقِ اتصال در `services/egress` است.

آزمون‌ها با پراکسی‌ها و مقصدهای جعلیِ محلی (`fakes.py`) انجام می‌شوند و به اینترنتِ واقعی نمی‌روند.

## ساختارِ فایل‌ها

| فایل | کار |
|---|---|
| `apps.py` | پیکربندیِ AppConfig این اپ در Django (اپ «egress»). |
| `fakes.py` | پراکسی‌ها و مقصدهای جعلیِ محلی برای آزمون‌های egress؛ هیچ‌چیز به اینترنتِ واقعی نمی‌رود. |
| `models.py` | مدل‌های egress: پراکسی/VPN و جدولِ مسیریابیِ هر سرویس (EgressProxy و مسیرها). |
| `signals.py` | تغییرِ پراکسی/مسیر باید فوراً اثر کند: کشِ جدول را پاک می‌کند و پاسخِ «سرور به تلگرام می‌رسد؟» را فراموش می‌کند. |
| `state.py` | وضعیتِ egress برای صفحهٔ تنظیمات، کارت‌های صندوق و نودِ GPU (بدونِ هیچ رمزی). |
| `tasks.py` | بررسیِ سلامتِ زمان‌بندی‌شدهٔ سرویس‌هایی که از پراکسی می‌روند (تا VPNِ مرده زود دیده شود). |
| `urls.py` | مسیرهای URLِ این اپ (به urls اصلی include می‌شود) (اپ «egress»). استفاده‌کننده‌ها: config/urls.py. |
| `views.py` | The API of the «پراکسی و VPN» settings page (staff only) and the one endpoint the GPU node reads. |

## مدل‌های دیتابیس

- `EgressProxy` — یک پراکسی/VPNِ خروجی (نوع، میزبان، پورت، کاربر/رمز) که سرویس‌های NM می‌توانند ترافیکِ خروجی‌شان
- `EgressSwitch` — The master switch (one row, pk=1): off = EVERY service goes direct, whatever the table says. The table is kept, so switching it on
- `EgressRoute` — One row per catalogue service: through which proxy does it leave? No proxy = direct (the default).

> تغییرِ مدل یعنی مهاجرت: `cd backend && ../venv/bin/python manage.py makemigrations <app>` سپس `migrate`؛ پیش از مهاجرتِ دیتابیسِ زنده نسخهٔ پشتیبان بگیرید.

## مسیرهای API/صفحه (از urlهای واقعیِ Django)

- `GET /api/v1/egress/overview/` ⇐ OverviewView
- `GET / POST /api/v1/egress/proxies/` ⇐ ProxyListView
- `POST /api/v1/egress/proxies/test/` ⇐ ProxyTestView
- `DELETE / PATCH /api/v1/egress/proxies/<int:pk>/` ⇐ ProxyDetailView
- `POST /api/v1/egress/proxies/<int:pk>/test/` ⇐ ProxyTestView
- `PUT /api/v1/egress/routes/` ⇐ RoutesView
- `PUT /api/v1/egress/switch/` ⇐ SwitchView
- `POST /api/v1/egress/services/<str:key>/test/` ⇐ ServiceTestView
- `POST /api/v1/egress/check-routed/` ⇐ CheckRoutedView
- `POST /api/v1/egress/test-direct/` ⇐ DirectTestView
- `GET /api/v1/egress/node/` ⇐ node_proxy

## کارهای پس‌زمینه (Celery)

- تسک `check_routed` در `tasks.py`

## وابستگی به اپ‌های دیگر

از این اپ‌ها import می‌کند (تعدادِ importها): `compute` (2)، `inbox` (1).

## آزمون‌ها

3 فایلِ آزمون: `tests.py`، `tests_sites.py`، `tests_tunnel.py`.

اجرا:

```
cd backend && ../venv/bin/python -X utf8 manage.py test apps.egress --noinput
```

(روی سرور، کارهای سنگین با `flock -w 3600 /root/nm-heavy.lock <دستور>` پشتِ هم اجرا شوند.)

## اگر خواستید X را عوض کنید ⇐ این فایل‌ها

- **سرویسِ تازه‌ای که باید از پراکسی برود** ⇐ جدولِ مسیریابی در models.py + services/egress
- **API صفحهٔ «پراکسی و VPN»** ⇐ views.py

## قراردادِ مستندسازی

هر فایل یک docstring ماژول (کارِ فایل، اجزای اصلی، چه کسی آن را صدا می‌زند) و هر کلاس/تابع یک docstring (کار، ورودی/خروجی، اثرِ جانبی) دارد. اگر کدی را عوض کردید، docstringِ همان تابع را هم به‌روز کنید. بررسیِ اینکه یک تغییرِ مستندسازی «فقط کامنت» بوده: `python tools/check_comments_only.py`.
