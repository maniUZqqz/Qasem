"""فرمانِ مدیریتیِ motion_build: ابزار، فونت‌ها، بستهٔ رندر، پخش‌کننده، مرورگرِ سایت و بستهٔ گرهٔ
ویندوزی استودیوی موشن را می‌سازد (idempotent). گام‌ها در motion/buildlib.py اند؛ با --only و
--skip می‌شود گام‌ها را انتخاب کرد.

نقشهٔ فایل (خودکار):
اجزای اصلی: Command
وابسته به: motion.buildlib
"""

from django.core.management.base import BaseCommand, CommandError

from apps.motion import buildlib


class Command(BaseCommand):
    """فرمانِ مدیریتی: python manage.py motion_build — استودیوی موشن: ابزار، فونت‌ها، بستهٔ رندر،
    پخش‌کننده، مرورگرِ سایت و بستهٔ گرهٔ ویندوزی را می‌سازد (idempotent).
    """
    help = "استودیوی موشن: ابزار، فونت‌ها، بستهٔ رندر، پخش‌کننده، مرورگرِ سایت و بستهٔ گرهٔ ویندوزی را می‌سازد (idempotent)."

    def add_arguments(self, parser):
        """تعریفِ آرگومان‌های خط فرمان.
        فراخوانی‌ها: parser.add_argument.
        """
        parser.add_argument("--only", nargs="+", choices=buildlib.ORDER, help="فقط این مرحله‌ها")
        parser.add_argument("--skip", nargs="+", choices=buildlib.ORDER, help="این مرحله‌ها را نساز")

    def handle(self, *args, **opts):
        """اجرای فرمانِ مدیریتی (همان کارِ اصلیِ فرمان).
        خطا: CommandError؛ فراخوانی‌ها: buildlib.build، CommandError، style.SUCCESS.
        """
        failures = buildlib.build(opts.get("only"), opts.get("skip"))
        if failures:
            raise CommandError(f"{failures} مرحله ناموفق بود")
        self.stdout.write(self.style.SUCCESS("motion_build: همه چیز آماده است"))
