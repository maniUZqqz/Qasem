# -*- coding: utf-8 -*-
"""`manage.py insight_overhead` — سربارِ واقعیِ middlewareِ کنترل بازدید روی پشتهٔ خودِ NM (با و بدونِ آن).

برای «قبل/بعد»: همان درخواست‌ها را یک‌درمیان از دو کلاینتِ جدا می‌فرستد — یکی با پشتهٔ MIDDLEWARE ِ بدونِ nm_insight و یکی
با آن — و میانگین/میانه/p95 و تعدادِ کوئری‌های دیتابیس را برای هر نشانی چاپ می‌کند. فقط می‌خواند (نشانی‌های عمومی و یک
ورودِ ناموفق)؛ رکوردهای آزمایشی روی پیشوندِ کلیدِ ردیسِ خصوصی می‌روند و در پایان پاک می‌شوند، پس فلاشر هرگز آن‌ها را
نمی‌بیند. معیار پذیرش: میانگینِ سربار کمتر از ۲ میلی‌ثانیه و صفر کوئریِ اضافه.

⚠ درخواست‌ها ناشناس‌اند و NM محدودیتِ نرخ دارد (۳۰ در دقیقه)؛ برای اندازه‌گیریِ درست محدودیت را موقتاً بالا ببرید:
    THROTTLE_ANON=1000000/minute python manage.py insight_overhead
اگر پاسخِ ۴۲۹ بیاید فرمان همین را هشدار می‌دهد. روی سرورِ زنده اجرا نکنید؛ روی نسخهٔ آزمایشی (stage) اجرا کنید.
"""
import collections
import os
import statistics
import time

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import connection
from django.test import Client, override_settings
from django.test.utils import CaptureQueriesContext

UA = "Mozilla/5.0 (Linux; Android 13; SM-S918B) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Mobile Safari/537.36"
#: (برچسب، متد، نشانی، بدنه) — همه فقط‌خواندنی‌اند
CASES = (
    ("API عمومی: فهرست پلن‌ها (DRF + دیتابیس)", "get", "/api/v1/plans/", None),
    ("API عمومی: نسخهٔ نرم‌افزار (بدونِ دیتابیس)", "get", "/api/v1/version/", None),
    ("ورودِ ناموفق (POST، JWT، دیتابیس؛ هشِ رمز ≈ ۰٫۴ ثانیه ⇒ کمتر تکرار می‌شود)", "post", "/api/v1/auth/login/", {"username": "x-no-such-user", "password": "x"}),
    ("نشانیِ ناموجودِ API (۴۰۴ ِ JSON)", "get", "/api/v1/no-such-thing/", None),
)


def _call(client, method, url, body):
    """یک درخواست با کلاینتِ آزمون می‌فرستد (متد get یا post)؛ خروجی: پاسخ."""
    return getattr(client, method)(url, body) if body else getattr(client, method)(url)


class Command(BaseCommand):
    """فرمانِ اندازه‌گیریِ سربارِ middleware."""

    help = "اندازه‌گیریِ سربارِ nm_insight روی درخواست‌های NM (با/بدونِ middleware)."

    def add_arguments(self, parser):
        """گزینه‌ها: `--requests` (تعدادِ درخواست برای هر نشانی)، `--fail-over-ms` (اگر میانگین بیشتر شد خطا بده)."""
        parser.add_argument("--requests", type=int, default=400)
        parser.add_argument("--fail-over-ms", type=float, default=0.0)

    def handle(self, *args, **options):
        """پشتهٔ MIDDLEWARE را دو نسخه (با/بدونِ nm_insight) می‌کند، درخواست‌ها را یک‌درمیان می‌فرستد و جدول می‌نویسد."""
        mw_on = list(settings.MIDDLEWARE)
        if "nm_insight.middleware.InsightMiddleware" not in mw_on:
            raise CommandError("nm_insight در MIDDLEWARE نیست (NM_INSIGHT_ENABLED=0 یا بسته نصب نیست).")
        mw_off = [m for m in mw_on if not m.startswith("nm_insight.")]
        from nm_insight.store import get_store

        st = get_store()
        st.drain()
        real_prefix = st.prefix
        st.prefix = "%sbench%d:" % (real_prefix, os.getpid())
        worst = 0.0
        try:
            self.stdout.write("درخواست برای هر نشانی: %d؛ ردیس: %s" % (options["requests"], "بله" if st.uses_redis else "خیر (حافظه)"))
            for label, method, url, body in CASES:
                with override_settings(MIDDLEWARE=mw_off):
                    c_off = Client(SERVER_NAME="127.0.0.1", HTTP_USER_AGENT=UA)
                    _call(c_off, method, url, body)
                with override_settings(MIDDLEWARE=mw_on):
                    c_on = Client(SERVER_NAME="127.0.0.1", HTTP_USER_AGENT=UA)
                    _call(c_on, method, url, body)
                times = {"off": [], "on": []}
                queries = {"off": 0, "on": 0}
                statuses = collections.Counter()
                repeat = min(options["requests"], 60) if method == "post" else options["requests"]
                for i in range(repeat):
                    order = ("off", "on") if i % 2 == 0 else ("on", "off")
                    for which in order:
                        client = c_off if which == "off" else c_on
                        with CaptureQueriesContext(connection) as ctx:
                            t0 = time.perf_counter()
                            statuses[_call(client, method, url, body).status_code] += 1
                            times[which].append((time.perf_counter() - t0) * 1000.0)
                        queries[which] += len(ctx.captured_queries)
                delta = sorted(a - b for a, b in zip(times["on"], times["off"]))
                mean = statistics.mean(delta)
                worst = max(worst, mean)
                self.stdout.write(
                    "%s\n    بدونِ nm_insight: میانگین %.2f ms (میانه %.2f)   با nm_insight: میانگین %.2f ms (میانه %.2f)\n"
                    "    سربار: میانگین %.3f ms، میانه %.3f، p95 %.3f   کوئریِ دیتابیس: %d در برابر %d" % (
                        label, statistics.mean(times["off"]), statistics.median(times["off"]), statistics.mean(times["on"]),
                        statistics.median(times["on"]), mean, statistics.median(delta), delta[int(len(delta) * 0.95)],
                        queries["off"], queries["on"]))
                self.stdout.write("    کدهای پاسخ: %s%s" % (dict(statuses), "   ⚠ ۴۲۹ = محدودیتِ نرخ؛ THROTTLE_ANON را بالا ببرید" if statuses.get(429) else ""))
        finally:
            try:
                st.drain()
                keys = st.run("KEYS", st.k("*")) or []
                if keys:
                    st.run("DEL", *keys)
            finally:
                st.prefix = real_prefix
        if options["fail_over_ms"] and worst > options["fail_over_ms"]:
            raise CommandError("بیشترین میانگینِ سربار %.3f ms از حدِ %.3f ms بیشتر است." % (worst, options["fail_over_ms"]))
