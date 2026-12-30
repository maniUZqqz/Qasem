# -*- coding: utf-8 -*-
"""ردیابِ بازدید در «سایت‌های فروشگاهیِ منتشرشده» (خروجیِ سایت‌ساز) — از راهِ nginxِ همان سایت.

مسئله: هر سایتِ منتشرشده یک پروژهٔ جنگوی جدا با دامنه/پورتِ خودش است؛ ردیابِ nm_insight (`/insight/t.js`) باید هم‌مبدأ
(first-party) باشد تا کوکیِ بازدیدکننده و UTM درست کار کنند. به‌جای دست‌زدن به کدِ تولیدشدهٔ سایت (و فایل ZIP ِ
دانلودی و پیش‌نمایش) همه‌چیز در nginxِ هر سایت انجام می‌شود (apps/projects/hosting/publisher.py ← `_locations`):

  1. `/insight/…` را به جنگوی NM می‌رساند (پراکسیِ هم‌مبدأ؛ فقط این مسیر، نه چیزِ دیگر).
  2. در صفحه‌های HTMLِ سایت پیش از `</body>` یک خط `<script src="/insight/t.js" defer>` می‌گذارد (sub_filter)؛ این ردیاب
     فقط ثبت می‌کند و (از ۱٫۱) هیچ نوار و پرسشی به بازدیدکننده نشان نمی‌دهد.
     در `<head>` هم یک فایلِ خیلی کوچک (`/insight/h.js`) می‌آید که فقط وقتی آزمایشِ A/B در حال اجراست المانِ زیرِ آزمایش را تا رسیدنِ نسخهٔ
     بازدیدکننده ناپیدا نگه می‌دارد (بی‌آزمایش خالی است و یک دقیقه در مرورگر می‌ماند)؛ مهلتش کوتاه است تا صفحه هیچ‌وقت منتظرِ NM نماند.
  3. هنگامِ رسیدنِ خودِ t.js و h.js مسیرِ صفحه را با پیشوندِ `/sites/<کلیدِ سایت>` می‌فرستد؛ در گزارش‌های ادمین صفحه‌های هر
     فروشگاه از صفحه‌های خودِ NM (`/pricing`، `/panel/…`) جدا و قابلِ فیلتر (پیشوندِ مسیر) می‌مانند و قیف‌های NM
     را آلوده نمی‌کنند. (nm_insight بُعدِ «سایت» ندارد؛ بازدیدکننده‌ها در یک فهرست‌اند.)

خاموش‌کردن: متغیرِ محیطیِ `NM_INSIGHT_SITES=0` (و انتشارِ دوبارهٔ سایت‌ها). پیش‌فرض روشن است. اگر nm_insight نصب نباشد هیچ‌چیز
به nginx اضافه نمی‌شود.

چه کسی صدا می‌زند: `publisher._locations` (فقط متنِ آماده می‌گیرد؛ خودش چیزی را نمی‌نویسد).
"""
from __future__ import annotations

from django.conf import settings

#: خطی از ردیابِ nm_insight (نسخهٔ پین‌شده) که مسیرِ صفحه را می‌دهد؛ آزمونِ `tests_sites.TrackerDriftTests` می‌سنجد که هنوز هست
TRACKER_PATH_FUNC = "function path() { return location.pathname; }"
#: تگِ اسکریپتِ ردیاب که در هر صفحه می‌نشیند
SCRIPT_TAG = '<script src="/insight/t.js" defer></script>'
#: فایلِ کوچکِ نگه‌داشتنِ المان‌های زیرِ آزمایش؛ در `<head>` و بی `defer` تا پیش از اولین رسمِ صفحه اجرا شود (nm_insight ۱٫۲٫۵)
HOLD_TAG = '<script src="/insight/h.js"></script>'


def enabled() -> bool:
    """آیا ردیاب باید در nginxِ سایت‌های منتشرشده گذاشته شود؟ (nm_insight فعال و `NM_INSIGHT_SITES` خاموش نشده)

    خروجی: bool. اثرِ جانبی ندارد.
    """
    return bool(getattr(settings, "NM_INSIGHT_ACTIVE", False) and getattr(settings, "NM_INSIGHT_SITES", False)
                and "nm_insight" in settings.INSTALLED_APPS)


def upstream() -> str:
    """نشانیِ جنگوی NM که nginxِ سایت‌ها `/insight/` را به آن می‌رساند (پیش‌فرض http://127.0.0.1:8041).

    خروجی: رشتهٔ نشانی بدونِ `/` پایانی.
    """
    return str(getattr(settings, "NM_INSIGHT_UPSTREAM", "http://127.0.0.1:8041")).rstrip("/")


def html_filter() -> str:
    """خط‌هایی که داخلِ `location /` ِ سایت می‌روند تا `<script …/insight/t.js>` پیش از `</body>` و `h.js` پیش از `</head>` بنشیند.

    خروجی: متنِ nginx یا '' وقتی خاموش است. `Accept-Encoding` خالی می‌شود چون sub_filter روی پاسخِ فشرده کار نمی‌کند.
    """
    if not enabled():
        return ""
    return ('        proxy_set_header Accept-Encoding "";\n'
            "        sub_filter '</head>' '%s</head>';\n"
            "        sub_filter '</body>' '%s</body>';\n"
            "        sub_filter_once on;\n") % (HOLD_TAG, SCRIPT_TAG)


def _proxy_lines(connect: int = 3, read: int = 10) -> str:
    """خط‌های مشترکِ پراکسی به NM (آی‌پیِ واقعیِ بازدیدکننده را می‌رساند تا nm_insight درست بشمارد). connect و read مهلت‌ها به ثانیه‌اند."""
    return ("        proxy_pass %s;\n"
            "        proxy_set_header X-Real-IP $remote_addr;\n"
            "        proxy_set_header X-Forwarded-For $remote_addr;\n"
            "        proxy_set_header X-Forwarded-Proto $scheme;\n"
            "        proxy_set_header Accept-Encoding \"\";\n"
            "        proxy_connect_timeout %ds;\n"
            "        proxy_read_timeout %ds;\n"
            "        error_page 502 503 504 = @nmi_empty;\n") % (upstream(), connect, read)


def relay_locations(key: str, local_port: int) -> str:
    """بلوک‌های nginx برای یک سایت: ردیاب با پیشوندِ مسیرِ سایت، پراکسیِ بقیهٔ `/insight/`، و مدیریتِ خودِ سایت بدونِ ردیاب.

    ورودی: key (کلیدِ سایت؛ پیش‌تر با `sysops.check_key` سنجیده شده)، local_port (پورتِ برنامهٔ جنگوی همان سایت).
    خروجی: متنِ nginx (ته‌نشین‌شونده در server{}) یا '' وقتی خاموش است.
    اگر NM پایین باشد، پاسخِ خالیِ ۲۰۴ می‌دهد تا صفحهٔ «سایت پایین است» جای جاوااسکریپت ننشیند. صفحه‌های `/admin/` ِ
    خودِ سایت از فیلترِ HTML بیرون می‌مانند (رفتارِ مدیرِ فروشگاه در ادمینِ سایتش ثبت نمی‌شود).
    """
    if not enabled():
        return ""
    port = int(local_port)
    safe = "".join(ch for ch in str(key) if ch.isalnum() or ch in "-_")
    # h.js جلوی رسمِ صفحه را می‌گیرد، پس مهلتش یک ثانیه است؛ دیرتر برسد صفحه بی آن نشان داده می‌شود
    exact = "".join(
        ("    location = /insight/%s {\n%s"
         "        sub_filter_types application/javascript text/javascript;\n"
         "        sub_filter '%s' 'function path() { return \"/sites/%s\" + location.pathname; }';\n"
         "        sub_filter_once on;\n    }\n") % (name, lines, TRACKER_PATH_FUNC, safe)
        for name, lines in (("t.js", _proxy_lines()), ("h.js", _proxy_lines(1, 1))))
    rest = ("    location ^~ /insight/ {\n%s"
            "        client_max_body_size 1m;\n    }\n") % _proxy_lines()
    admin = ("    location ^~ /admin/ {\n"
             "        proxy_pass http://127.0.0.1:%d;\n"
             "        proxy_set_header Host $http_host;\n"
             "        proxy_set_header X-Real-IP $remote_addr;\n"
             "        proxy_set_header X-Forwarded-For $remote_addr;\n"
             "        proxy_set_header X-Forwarded-Proto $scheme;\n"
             "        proxy_connect_timeout 8s;\n"
             "        proxy_read_timeout 70s;\n    }\n") % port
    return exact + rest + admin + "    location @nmi_empty { return 204; }\n"
