"""``manage.py motionlib_load_pack <پوشه> [--up3d]`` — بستهٔ ساخته‌شده روی سرورِ پردازش (pack/) را به سایت می‌آورد.

بسته: catalog.json + clips/*.nmclip + thumbs/*.jpg + models/<slug>/{model.glb، meta.json}. idempotent است.
--up3d: پس از بارگذاری، کلیپ‌های مناسب را به بستهٔ دارایی‌های up3d هم می‌نویسد.
"""
from django.core.management.base import BaseCommand, CommandError

from apps.motionlib import catalog, up3d_bridge


class Command(BaseCommand):
    """فرمانِ بارگذاریِ بستهٔ کتابخانه."""
    help = "بستهٔ کتابخانهٔ حرکت و مدل (pack/) را وارد می‌کند."

    def add_arguments(self, parser):
        """آرگومان‌ها: pack_dir و --up3d."""
        parser.add_argument("pack_dir")
        parser.add_argument("--up3d", action="store_true")

    def handle(self, *a, **o):
        """اجرا."""
        try:
            r = catalog.load_pack(o["pack_dir"], log=self.stdout.write)
        except FileNotFoundError as e:
            raise CommandError("catalog.json پیدا نشد: %s" % e)
        if o["up3d"]:
            up3d_bridge.sync_pack(log=self.stdout.write)
        self.stdout.write(self.style.SUCCESS("OK %s" % r))
