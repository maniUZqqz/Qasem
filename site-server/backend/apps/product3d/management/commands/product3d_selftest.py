"""آزمونِ پذیرشِ «مدل سه‌بعدی از عکس» روی سرورهای پردازش: برای هر گرهٔ روشنِ آماده یک کارِ `product3d.selftest` می‌گذارد (بطریِ ساختگی از همهٔ لوله:
Blender، پخت، خروجی‌ها، رندر، QC) و نتیجهٔ چک‌ها را چاپ می‌کند. کد خروج ۰ فقط اگر همهٔ گره‌ها گذشتند.

    cd backend && ../venv/bin/python manage.py product3d_selftest [--wait 1200] [--node نام]

(پس از استقرار و نصبِ خودکارِ گره اجرا کنید؛ گرهٔ خاموش/در حالِ نصب رد می‌شود و گزارش می‌شود.)"""
# ── نقشهٔ فایل (خودکار؛ با تغییرِ ساختار به‌روز کنید) ──
# اجزای اصلی: Command
# وابسته به: compute، compute.models، compute.services، product3d.services
import json
import time

from django.core.management.base import BaseCommand

from apps.compute import services as SV
from apps.compute.models import ComputeJob

from ... import services


class Command(BaseCommand):
    """فرمانِ product3d_selftest: صف‌کردنِ آزمونِ خودکار برای هر گرهٔ آماده و انتظار برای نتیجه."""
    help = "Run the product-3D acceptance self-test on every ready processing node and print the checks."

    def add_arguments(self, parser):
        """گزینه‌ها: --wait (ثانیه، پیش‌فرض ۱۲۰۰)، --node (فقط همین گره)."""
        parser.add_argument("--wait", type=int, default=1200)
        parser.add_argument("--node", default="")

    def handle(self, *args, **opts):
        """اجرا: کار می‌گذارد، تا پایان صبر می‌کند، نتیجه را چاپ می‌کند و کد خروج می‌دهد (۱ اگر چیزی نگذشت)."""
        rows = [r for r in services.status()["nodes"] if r["online"] and r["ready"] and (not opts["node"] or r["name"] == opts["node"])]
        if not rows:
            self.stderr.write("no online node with the product3d feature ready: " + services.status()["message"])
            raise SystemExit(2)
        jobs = {}
        for r in rows:
            jobs[r["name"]] = SV.enqueue(services.KIND_SELFTEST, {}, {}, origin="product3d-selftest", priority=140, node=r["name"], dedupe=False,
                                         timeout_s=max(600, int(opts["wait"])), max_attempts=1)
            self.stdout.write("queued on %s: %s" % (r["name"], jobs[r["name"]].uid))
        deadline = time.time() + int(opts["wait"])
        ok_all = True
        for name, job in jobs.items():
            while not job.final and time.time() < deadline:
                time.sleep(5)
                job.refresh_from_db()
            if job.state != ComputeJob.State.COMPLETED:
                ok_all = False
                self.stdout.write("%s: NOT FINISHED (%s) %s" % (name, job.state, (job.error or job.message or "")[:200]))
                continue
            try:
                doc = json.loads(SV.output_path(job, "selftest.json").read_text(encoding="utf-8"))
            except (OSError, ValueError):
                ok_all = False
                self.stdout.write("%s: selftest.json missing" % name)
                continue
            self.stdout.write("%s: %s" % (name, "OK" if doc.get("ok") else "FAILED"))
            for c in doc.get("checks", []):
                self.stdout.write("   [%s] %s %s" % ("x" if c.get("ok") else " ", c.get("name"), c.get("detail", "")))
            ok_all = ok_all and bool(doc.get("ok"))
        raise SystemExit(0 if ok_all else 1)
