"""``manage.py motionlib_selftest`` — خودآزمونِ سریعِ هسته و کتابخانه (بدونِ شبکه و گره)."""
import numpy as np
from django.core.management.base import BaseCommand

from apps.motionlib import core
from apps.motionlib.models import CharacterModel, MotionClip


class Command(BaseCommand):
    """بررسیِ سلامتِ هسته (بازهدف‌گیری، قالبِ کلیپ) و شمارِ کتابخانه."""
    help = "خودآزمونِ کتابخانهٔ حرکت و مدل."

    def handle(self, *a, **o):
        """اجرا."""
        rot, root, c = core.author.make("wave_hello")
        blob = core.packfmt.to_bytes_gz(rot, root, 30.0)
        r2, p2, fps, _ = core.packfmt.from_bytes_gz(blob)
        err = float(np.degrees(core.quat.angle_between(rot, r2)).max())
        self.stdout.write("pack roundtrip max error: %.4f deg" % err)
        self.stdout.write("library: %d clips, %d models" % (MotionClip.objects.filter(visibility="global").count(),
                                                             CharacterModel.objects.filter(visibility="global").count()))
        if err > 0.05:
            raise SystemExit(1)
