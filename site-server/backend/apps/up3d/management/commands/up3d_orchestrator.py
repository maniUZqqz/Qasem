"""هماهنگ‌کنندهٔ کارها (نیمهٔ پنل): برنامه‌ریزی، آماده‌سازی (صدا/لب/برچسب)، کنترلِ کیفیت و مونتاژ.
رندرِ سنگین این‌جا نیست؛ کارگرها انجامش می‌دهند.   python manage.py orchestrator"""
# ── نقشهٔ فایل (خودکار؛ با تغییرِ ساختار به‌روز کنید) ──
# اجزای اصلی: Command
# وابسته به: up3d.services
import os
import time

from django.core.management.base import BaseCommand
from django.db import close_old_connections

from apps.up3d import services


class Command(BaseCommand):
    """فرمانِ مدیریتی: python manage.py up3d_orchestrator — اجرای مداومِ صفِ کارهای پنل"""
    help = 'اجرای مداومِ صفِ کارهای پنل'

    def add_arguments(self, parser):
        """تعریفِ آرگومان‌های خط فرمان.
        فراخوانی‌ها: parser.add_argument.
        کار: parser.add_argument ('--once', action='store_true')
        """
        parser.add_argument('--once', action='store_true')

    def handle(self, *args, **opts):
        """اجرای فرمانِ مدیریتی (همان کارِ اصلیِ فرمان).
        اثر: انتظار (sleep)؛ فراخوانی‌ها: services.recover_interrupted، os.nice،
        close_old_connections، services.orchestrate_once.
        """
        if hasattr(os, 'nice'):
            os.nice(5)
        n = services.recover_interrupted()
        self.stdout.write('orchestrator started (recovered %d)' % n)
        while True:
            close_old_connections()
            try:
                did = services.orchestrate_once()
            except Exception as e:   # حلقه نباید بمیرد
                self.stderr.write('orchestrator error: %s' % e)
                did = 0
            if opts['once']:
                return
            time.sleep(0.5 if did else 2.0)
