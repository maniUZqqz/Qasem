# -*- coding: utf-8 -*-
"""`manage.py insight_check` — وضعیتِ اتصالِ NM به «کنترل بازدید و بازخورد مارکتینگ» را یک‌جا می‌گوید.

برای بعد از استقرار و عیب‌یابی: بسته نصب است؟ middleware و آدرس‌ها وصل‌اند؟ ردیس جواب می‌دهد و صف چند رکورد دارد؟
جدول‌ها هستند؟ فایلِ GeoIP و فایل‌های ایستا هست؟ زمان‌بندیِ Celery ثبت شده؟ کلیدهای پیام (تلگرام/یادآوری/ضبط) خاموش‌اند؟
خروجیِ ۱ (شکست) فقط برای مشکلِ جدی؛ هشدارهای معمولی خروجی را عوض نمی‌کنند. چیزی را تغییر نمی‌دهد.
"""
import os

from django.conf import settings
from django.core.management.base import BaseCommand

#: کلیدهای زمان‌بندیِ Celery که باید ثبت باشند (۵ مورد از بسته + «پرداختِ ناتمام» از این اپ). به‌روزرسانیِ GeoIP در beat نیست:
#: فایلِ GeoIP بینِ NM، چغر و InstAI مشترک است و فقط تایمرِ systemdِ `nm-insight-geoip.timer` آن را تازه می‌کند (`NM_INSIGHT_GEOIP_BEAT=1` برش می‌گرداند).
EXPECTED_BEAT = ("nm-insight-flush", "nm-insight-alerts", "nm-insight-reminders", "nm-insight-analysis",
                 "nm-insight-cleanup", "insight-rearm-unpaid")


class Command(BaseCommand):
    """فرمانِ وارسیِ اتصال (فقط می‌خواند)."""

    help = "وارسیِ اتصالِ کنترل بازدید و بازخورد مارکتینگ به NM (فقط خواندن)."

    def handle(self, *args, **options):
        """همهٔ بررسی‌ها را اجرا و هر کدام را با «بله/خیر/هشدار» چاپ می‌کند؛ اگر مورد جدی خراب باشد با کدِ ۱ تمام می‌شود."""
        bad = []

        def line(ok, text, serious=True):
            """یک خطِ نتیجه می‌نویسد؛ اگر `ok` نادرست و `serious` باشد در فهرستِ مشکل‌ها می‌رود."""
            self.stdout.write(("  [بله]   " if ok else ("  [خیر]   " if serious else "  [هشدار] ")) + text)
            if not ok and serious:
                bad.append(text)

        self.stdout.write("کنترل بازدید و بازخورد مارکتینگ در NM")
        try:
            import nm_insight
        except ImportError:
            line(False, "بستهٔ nm_insight نصب نیست (pip install /opt/nm-insight/dist/nm_insight-*.whl)")
            raise SystemExit(1)
        line(True, "بسته نصب است: نسخهٔ %s" % nm_insight.__version__)
        line(bool(getattr(settings, "NM_INSIGHT_ACTIVE", False)), "اتصال روشن است (NM_INSIGHT_ENABLED)")
        line("nm_insight.middleware.InsightMiddleware" in settings.MIDDLEWARE, "middleware در MIDDLEWARE هست")
        line("nm_insight" in settings.INSTALLED_APPS, "اپ در INSTALLED_APPS هست")
        from django.urls import resolve

        try:
            resolve("/insight/t.js")
            resolve("/go/test/")
            line(True, "آدرس‌های /insight/ و /go/ وصل‌اند")
        except Exception as exc:  # noqa: BLE001
            line(False, "آدرس‌ها وصل نیستند: %s" % type(exc).__name__)

        from nm_insight import conf, runtime
        from nm_insight.store import get_store

        st = get_store()
        line(bool(st.uses_redis), "صف روی ردیس است (%s)" % (conf.get("REDIS_URL") or "بدونِ ردیس"), serious=False)
        try:
            line(bool(st.ping()), "ردیس جواب می‌دهد؛ رکوردهای منتظرِ فلاشر: %s" % st.qlen())
        except Exception as exc:  # noqa: BLE001
            line(False, "ردیس جواب نداد: %s" % type(exc).__name__)

        from nm_insight.models import Event, Funnel, InsightSettings, Visitor

        try:
            line(True, "جدول‌ها هستند؛ بازدیدکننده=%d رویداد=%d قیف=%d" % (Visitor.objects.count(), Event.objects.count(), Funnel.objects.count()))
        except Exception as exc:  # noqa: BLE001
            line(False, "جدول‌ها نیستند — python manage.py migrate nm_insight (%s)" % type(exc).__name__)
        cfg = runtime.runtime(allow_db=True)
        for key, label in (("telegram_enabled", "هشدار تلگرام"), ("reminders_enabled", "یادآوری سبد (پیامک/ایمیل)"),
                           ("replay_enabled", "ضبط نشست")):
            line(not cfg.get(key), "%s: %s" % (label, "روشن" if cfg.get(key) else "خاموش (پیش‌فرض)"), serious=False)
        line(bool(cfg.get("enabled")), "ثبت بازدیدها (کلیدِ اصلیِ ادمین): %s" % ("روشن" if cfg.get("enabled") else "خاموش"))
        from nm_insight import geoip

        geo = geoip.db_path()
        have_geo = os.path.exists(geo)
        line(have_geo, "فایلِ GeoIP (شهر/کشور): %s" % (("%.0f MB، %s" % (os.path.getsize(geo) / 1048576, geo)) if have_geo
                                                      else "نیست — systemctl start nm-insight-geoip.service (فایلِ مشترکِ %s)" % geoip.write_path()), serious=False)
        from django.contrib.staticfiles import finders

        line(bool(finders.find("nm_insight/vendor/chart.umd.js")), "فایل‌های ایستای ادمین (نمودار/نقشه) پیدا می‌شوند", serious=False)
        beat = getattr(settings, "CELERY_BEAT_SCHEDULE", {})
        line(all(k in beat for k in EXPECTED_BEAT), "زمان‌بندیِ Celery (فلاشر، هشدار، یادآوری، تحلیل، پاکسازی، پرداختِ ناتمام) ثبت است؛ GeoIP را تایمرِ systemdِ مشترک تازه می‌کند")
        sites_on = bool(getattr(settings, "NM_INSIGHT_SITES", False))
        line(sites_on, "ردیاب در سایت‌های منتشرشده (NM_INSIGHT_SITES): %s" % ("روشن" if sites_on else "خاموش"), serious=False)
        try:
            seeded = InsightSettings.objects.filter(pk=1).exists()
        except Exception:  # noqa: BLE001 — جدول‌ها نیستند؛ خطِ بالا همین را گفته
            seeded = False
        line(seeded, "ردیفِ «تنظیمات» و پیش‌فرض‌ها ساخته شده (manage.py insight_seed)", serious=False)
        if bad:
            self.stdout.write("\nمشکل‌های جدی: %d" % len(bad))
            raise SystemExit(1)
        self.stdout.write("\nهمه‌چیز سر جایش است.")
