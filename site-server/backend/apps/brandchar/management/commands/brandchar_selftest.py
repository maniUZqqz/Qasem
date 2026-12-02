"""فرمانِ مدیریتیِ brandchar_selftest: خودآزمونِ شخصیتِ برند (چهار سبک × ژست‌های نمونه × چهار
اندازه). منطق در brandchar/selftest.py؛ اگر چیزی رد شود کدِ خروج ۱ است.

نقشهٔ فایل (خودکار):
اجزای اصلی: Command
وابسته به: brandchar.selftest
"""

import sys

from django.core.management.base import BaseCommand

from apps.brandchar import selftest


class Command(BaseCommand):
    """فرمانِ مدیریتی: python manage.py brandchar_selftest — خودآزمونِ شخصیتِ برند: هر چهار سبک ×
    ژست‌های نمونه × چهار اندازه (کدِ خروج ۱ اگر چیزی رد شد)
    """
    help = "خودآزمونِ شخصیتِ برند: هر چهار سبک × ژست‌های نمونه × چهار اندازه (کدِ خروج ۱ اگر چیزی رد شد)"

    def handle(self, *args, **opts):
        """اجرای فرمانِ مدیریتی (همان کارِ اصلیِ فرمان).
        فراخوانی‌ها: selftest.run_engine، sys.exit.
        """
        res = selftest.run_engine()
        self.stdout.write("%d/%d تصویر قبول (%ss)" % (res["passed"], res["total"], res["seconds"]))
        for f in res["failed"][:20]:
            self.stdout.write("  رد: %s / %s / %s: %s" % (f["style"], f["pose"], f["size"], "؛ ".join(f["notes"])))
        if not res["ok"]:
            sys.exit(1)
