"""``manage.py motionlib_model_thumbs`` — بندانگشتیِ مدل‌هایی که تصویر ندارند (پیش‌فرض: مدل‌های کتابخانه).

برای هر مدل، GLBِ سبکِ روی سایت با Blenderِ بی‌سر (عملیاتِ «thumb» در processing/motionlib_node/blender_ops.py) در ژستِ استراحت رندر
می‌شود (۲۵۶×۲۵۶، Workbench یا Cycles ِ CPU) و در models/<slug>/thumb.jpg ذخیره می‌شود. کارِ کوچکی است (چند ثانیه برای هر مدل) و با
Blenderِ vendored ِ up3d روی سایت هم اجرا می‌شود؛ روی سایت آن را زیرِ /root/nm-heavy.lock اجرا کنید.

    manage.py motionlib_model_thumbs [--all-missing] [--slug man] [--blender /path/to/blender] [--force]
"""
from __future__ import annotations

import os
import shutil
import tempfile
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from apps.motionlib import core, storage
from apps.motionlib.models import CharacterModel


def default_blender() -> str:
    """مسیرِ Blender: UP3D_BLENDER، سپس up3d-engine/vendor/blender ِ همین پروژه، سپس PATH. خروجی: مسیر یا ''."""
    import sys
    sys.path.insert(0, str(core.PROCESSING_DIR))
    from motionlib_node import runner
    vend = Path(settings.BASE_DIR).parent / "up3d-engine"
    return runner.find_blender(str(vend)) or ""


class Command(BaseCommand):
    """ساختِ بندانگشتیِ مدل‌ها با Blenderِ بی‌سر."""
    help = "برای مدل‌های بی‌تصویر بندانگشتی می‌سازد."

    def add_arguments(self, p):
        """گزینه‌ها."""
        p.add_argument("--slug", action="append", default=[], help="فقط این مدل(ها)")
        p.add_argument("--all-missing", action="store_true", help="همهٔ مدل‌های آماده و بی‌تصویر (نه فقط کتابخانه)")
        p.add_argument("--force", action="store_true", help="بندانگشتیِ موجود را هم دوباره بساز")
        p.add_argument("--blender", default="", help="مسیرِ Blender")
        p.add_argument("--timeout", type=int, default=300)

    def handle(self, *a, **o):
        """اجرا: برای هر مدل یک بار Blender (جدا، تا خطای یکی بقیه را نخواباند)."""
        import sys
        sys.path.insert(0, str(core.PROCESSING_DIR))
        from motionlib_node import runner
        exe = o["blender"] or default_blender()
        if not exe or not os.path.exists(exe):
            raise CommandError("Blender پیدا نشد (UP3D_BLENDER یا --blender).")
        qs = CharacterModel.objects.filter(status="ready").exclude(glb="")
        if o["slug"]:
            qs = qs.filter(slug__in=o["slug"])
        elif not o["all_missing"]:
            qs = qs.filter(visibility="global")
        if not o["force"]:
            qs = qs.filter(thumb="")
        made = failed = 0
        for m in qs.order_by("slug"):
            src = storage.path(m.glb)
            if not src.is_file():
                self.stdout.write("skip %s: GLB missing" % m.slug)
                failed += 1
                continue
            work = tempfile.mkdtemp(prefix="nm-mlthumb-")
            try:
                out = os.path.join(work, "out")
                rep, _tail = runner.run_op(exe, "thumb", os.path.join(work, "w"), out, inputs={"model.glb": str(src)}, payload={"size": 256},
                                           timeout=o["timeout"])
                jpg = os.path.join(out, "thumb.jpg")
                if rep.get("error") or not os.path.isfile(jpg):
                    self.stdout.write("FAIL %s: %s" % (m.slug, rep.get("error") or "no image"))
                    failed += 1
                    continue
                m.thumb = "models/%s/thumb.jpg" % m.slug
                with open(jpg, "rb") as fh:
                    storage.write_bytes(m.thumb, fh.read())
                m.save(update_fields=["thumb"])
                made += 1
                self.stdout.write("ok %s (%s)" % (m.slug, rep.get("engine")))
            except Exception as e:  # noqa: BLE001
                self.stdout.write("FAIL %s: %s" % (m.slug, str(e)[:200]))
                failed += 1
            finally:
                shutil.rmtree(work, ignore_errors=True)
        self.stdout.write("thumbs: %d made, %d failed" % (made, failed))
