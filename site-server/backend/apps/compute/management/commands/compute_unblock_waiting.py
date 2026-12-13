"""python manage.py compute_unblock_waiting [--kind motion.render --kind up3d.render] [--dry-run]

«کارهای منتظرِ نصبِ ناتمام» را وارسی و آزاد می‌کند (sweep4، ۱۴۰۵/۰۹/۲۱):

۱. گزارش: هر کارِ منتظرِ این نوع‌ها (پیش‌فرض `motion.render` و `up3d.render`) همان جملهٔ فارسیِ «چرا منتظر است» را که پنل نشان می‌دهد چاپ می‌شود
   (نصبِ ناتمامِ Blender، آزمونِ رندرِ موشن، گرهٔ خاموش…) به‌تفکیکِ علت؛ و یک خط که می‌گوید بستهٔ رندرِ موشنِ منتشرشده برای گره با کدِ فعلیِ
   `render.mjs` یکی است یا باید `manage.py motion_build --only pack` اجرا شود (`motion_pack_note`).
۲. تلاشِ دوباره: کارهای **ناموفق**ی که خطایشان همان باگِ «You can only pass the `quality` option if `imageFormat` is 'jpeg'» بوده، با
   راهِ تلاشِ دوبارهٔ خودِ NM به صف برمی‌گردند: رندرِ موشنی که صفحهٔ «استودیوی موشن» دنبالش می‌کند (`MotionRender` با همان `job_uid`) با همان کارِ
   دکمهٔ «دوباره» ِ آن صفحه (`views.RenderActionView` ⇐ `retry`: بازنشانی + `tasks.dispatch`)؛ بقیه با `queue.retry_ex` (دکمهٔ «پردازشِ دوباره» ِ صف).
   کارِ منتظر (QUEUED) نیازی به بازگرداندن ندارد: خودش با آماده‌شدنِ گره اجرا می‌شود؛ لغوشده‌ها (CANCELLED) را کاربر لغو کرده و این فرمان زنده‌شان نمی‌کند.
۳. دستورِ «تلاش دوباره برای نصبِ نیازمندی‌ها» (`bootstrap`) به گره‌های **روشنِ** دارای مانع فرستاده می‌شود تا نصبِ ناموفق همین حالا دوباره تلاش کند
   (گرهٔ خاموش خودش با اولین روشن‌شدن تلاشِ تازه می‌کند).

هیچ داده‌ای پاک نمی‌شود؛ `--dry-run` فقط گزارش می‌دهد. بی‌خطر و idempotent است (بارها قابلِ اجراست).
"""
# ── نقشهٔ فایل (خودکار؛ با تغییرِ ساختار به‌روز کنید) ──
# اجزای اصلی: Command، _retry_motion_render، motion_pack_note
# وابسته به: compute.commands، compute.install_wait، compute.models، compute.queue، motion.buildlib، motion.models، motion.tasks
from __future__ import annotations

from collections import Counter

from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.compute import commands as node_commands
from apps.compute import install_wait as IW
from apps.compute import queue as QV
from apps.compute.models import ComputeJob, ComputeNode

#: خطایی که باگِ render.mjs می‌داد (فقط کارهایی با این خطا خودکار دوباره می‌روند)
BUG_TEXT = "only pass the `quality` option"
DEFAULT_KINDS = ("motion.render", "up3d.render")


def _retry_motion_render(job: ComputeJob) -> bool:
    """اگر این کارِ ناموفق مالِ یک رندرِ «استودیوی موشن» است، همان رندر را با راهِ دکمهٔ «دوباره» ِ آن صفحه دوباره می‌فرستد.

    همان دو گامِ `motion.views.RenderActionView` (action="retry"): بازنشانیِ وضعیت/خطا/پیشرفت/شناسهٔ کار و `tasks.dispatch(render)` که کارِ تازه را
    در صفِ پردازش می‌گذارد؛ کارِ ناموفقِ قدیمی در تاریخچه می‌ماند. ورودی: job (ComputeJob)؛ خروجی: True اگر رندرِ موشنِ ناموفقی پیدا و دوباره فرستاده شد،
    False اگر این کار رندرِ موشنِ صفحه‌دار ندارد (فراخواننده `queue.retry_ex` را امتحان می‌کند). اثرِ جانبی: نوشتن در MotionRender و ComputeJob.
    """
    if job.kind != "motion.render":
        return False
    try:
        from apps.motion.models import MotionRender
        from apps.motion.tasks import dispatch
    except Exception:  # noqa: BLE001 — اپِ موشن نصب نیست
        return False
    r = MotionRender.objects.filter(job_uid=str(job.uid)).select_related("store").first()
    if r is None or r.state != MotionRender.State.FAILED:
        return False
    r.state, r.progress, r.error, r.message, r.job_uid, r.finished_at = MotionRender.State.QUEUED, 0.0, "", "در صف", "", None
    r.save()
    dispatch(r)
    return True


def motion_pack_note() -> str:
    """آیا بستهٔ رندرِ موشنی که سایت به سرورِ پردازش می‌دهد با کدِ فعلیِ `motion/tools/render.mjs` یکی است؟ جملهٔ فارسیِ یک‌خطی.

    گره `render.mjs` را فقط از راهِ این بسته می‌گیرد (`nm-motion-pack.json`)؛ اگر شناسهٔ بستهٔ منتشرشده با `buildlib.source_hash()` ِ کدِ فعلی فرق کند،
    اصلاحِ تازهٔ `render.mjs` هنوز به گره نرسیده و باید `manage.py motion_build --only pack` اجرا شود. فقط می‌خواند؛ هر خطا ⇒ جملهٔ «نامعلوم».
    خروجی: str.
    """
    try:
        import json

        from apps.motion import buildlib

        current = buildlib.source_hash()
        path = buildlib.downloads_dir() / buildlib.MANIFEST_NAME
        if not path.is_file():
            return "بستهٔ رندرِ موشن برای سرورِ پردازش هنوز ساخته نشده: manage.py motion_build --only pack"
        published = str(json.loads(path.read_text(encoding="utf-8")).get("version") or "")
        if published == current:
            return "بستهٔ رندرِ موشنِ سرورِ پردازش با کدِ فعلی یکی است (%s)؛ گره آن را خودش می‌گیرد" % current
        return ("بستهٔ رندرِ موشنِ منتشرشده (%s) با کدِ فعلی (%s) فرق دارد؛ اصلاحِ render.mjs هنوز به گره نمی‌رسد: "
                "manage.py motion_build --only pack" % (published or "؟", current))
    except Exception as exc:  # noqa: BLE001 — گزارش است؛ نبودِ ابزارِ موشن نباید فرمان را بشکند
        return "وضعِ بستهٔ رندرِ موشن نامعلوم است (%s)" % str(exc)[:120]


class Command(BaseCommand):
    """فرمانِ مدیریتی `compute_unblock_waiting`: گزارشِ علتِ انتظار، تلاشِ دوبارهٔ کارهای ناموفقِ باگِ کیفیتِ jpeg و درخواستِ تلاشِ نصب از گره‌های روشن."""

    help = "Report why motion/3D render jobs wait, retry the ones the jpeg-quality bug failed, ask online nodes to retry a failed install (--dry-run: report only)."

    def add_arguments(self, parser):
        """آرگومان‌ها: --kind (چندبار)، --dry-run، --no-node-command."""
        parser.add_argument("--kind", action="append", default=[], help="job kind to look at (repeatable); default motion.render and up3d.render")
        parser.add_argument("--dry-run", action="store_true", help="report only; change nothing")
        parser.add_argument("--no-node-command", action="store_true", help="do not send the `bootstrap` command to online nodes")

    def handle(self, *args, **opts):
        """اجرا: گزارشِ منتظرها، تلاشِ دوبارهٔ ناموفق‌های باگ، دستورِ نصب به گره‌های روشن. خروجی در stdout به فارسی.
        مدل‌ها: ComputeJob، ComputeNode؛ فراخوانی‌ها: QV._wait_reason، _retry_motion_render، QV.retry_ex، node_commands.request.
        """
        kinds = tuple(opts["kind"]) or DEFAULT_KINDS
        dry = bool(opts["dry_run"])
        now = timezone.now()
        nodes = list(ComputeNode.objects.all())
        out = self.stdout.write

        queued = list(ComputeJob.objects.filter(state=ComputeJob.State.QUEUED, kind__in=kinds).order_by("pk"))
        positions = QV._positions(queued)
        by_reason: Counter = Counter()
        for j in queued:
            reason, text = QV._wait_reason(j, now, nodes, positions.get(j.pk, 0))
            by_reason[(j.kind, reason, text)] += 1
        out("کارهای منتظر: %d" % len(queued))
        for (kind, reason, text), n in sorted(by_reason.items()):
            out("  %-14s %3d  [%s] %s" % (kind, n, reason, text))
        if "motion.render" in kinds:
            out(motion_pack_note())

        retried = skipped = 0
        failed = [j for j in ComputeJob.objects.filter(state=ComputeJob.State.FAILED, kind__in=kinds).order_by("pk") if BUG_TEXT in (j.error or "")]
        for j in failed:
            if dry:
                retried += 1
                continue
            try:
                if not _retry_motion_render(j):
                    QV.retry_ex(j)
                retried += 1
            except ValueError as exc:
                skipped += 1
                out("  رد شد (%s): %s" % (str(j.uid)[:8], exc))
        out("ناموفق به‌خاطرِ باگِ کیفیتِ jpeg: %d ⇒ %s %d، ردشده %d" % (len(failed), "برمی‌گردد" if dry else "به صف برگشت", retried, skipped))

        asked = 0
        if not opts["no_node_command"]:
            for n in nodes:
                if not n.enabled or not n.online or not any(IW.blocker(n, k) for k in kinds):
                    continue
                if dry:
                    asked += 1
                    continue
                try:
                    node_commands.request(n, "bootstrap", by="compute_unblock_waiting")
                    asked += 1
                except node_commands.CommandError as exc:
                    out("  دستور به «%s» نرفت: %s" % (n.name, exc))
        out("دستورِ تلاشِ دوبارهٔ نصب به گره‌های روشنِ دارای مانع: %d" % asked)
        if dry:
            out("(--dry-run: هیچ چیز عوض نشد)")
