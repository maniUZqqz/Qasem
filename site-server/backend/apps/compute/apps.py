"""پیکربندیِ اپِ «سرورهای پردازش» (compute).

یک کارِ مهم در ready () انجام می‌شود: سیگنالِ pre_save روی ComputeJob وصل می‌شود تا کارِ تازه‌ای
که درونِ تسکِ یک Job ساخته می‌شود شناسهٔ همان Job را در job_ref بگیرد؛ بدونِ آن «پردازشِ دوباره»
در صفِ پردازش نمی‌داند کارِ گره مالِ کدام Job است.

نقشهٔ فایل (خودکار):
اجزای اصلی: ComputeConfig
وابسته به: compute.models، jobs.retry
"""

from django.apps import AppConfig
from django.db.models.signals import pre_save


def _link_job(sender, instance, **_kwargs):
    """کارِ تازهٔ سرورِ پردازش که درونِ تسکِ یک Job ساخته می‌شود، شناسهٔ همان Job را می‌گیرد («پردازشِ دوباره» در صف)."""
    if not instance._state.adding or instance.job_ref:
        return
    try:
        from apps.jobs.retry import current_job_id

        jid = current_job_id()
    except Exception:  # noqa: BLE001
        jid = None
    if jid:
        instance.job_ref = jid


class ComputeConfig(AppConfig):
    """پیکربندیِ اپِ Django «compute»؛ متدِ ready هنگامِ بالا آمدنِ اپ اجرا می‌شود."""
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.compute"
    verbose_name = "سرورهای پردازش"

    def ready(self):
        """اجرا هنگامِ آماده شدنِ اپ: ثبتِ سیگنال‌ها و راه‌اندازیِ اولیه.
        فراخوانی‌ها: pre_save.connect.
        """
        from .models import ComputeJob

        pre_save.connect(_link_job, sender=ComputeJob, weak=False, dispatch_uid="compute.link_job")
