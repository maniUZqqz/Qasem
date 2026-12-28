"""آزمونِ دو ابزارِ «آدمِ ویدیو»: لب‌خوانی (LatentSync 1.5) و نگهبانِ همهٔ فریم‌ها.

چرا: لب‌خوانی ماه‌ها در سایت بود و هیچ‌وقت اجرا نشد، چون مدلی خواسته می‌شد که در کارت جا نمی‌گرفت و هیچ آزمونی آن را نمی‌دید (۱۴۰۵/۱۰/۰۷).
هر دو کار بی ویدیو و بی چهرهٔ آدم‌اند: خودِ گره ورودیِ ساختگی می‌سازد و `selftest.json` = {"ok", "checks"} برمی‌گرداند.
تا مدل روی گره نصب نباشد «اجرا نشد» ثبت می‌شود، نه «رد» (دانلود دستِ مالک است).
گره: `processing/lipsync_jobs.py`، `processing/vguard_jobs.py`؛ سایت: `services/video/lipsync.py`، `services/video/autofix.py`."""
# ── نقشهٔ فایل (خودکار؛ با تغییرِ ساختار به‌روز کنید) ──
# وابسته به: compute.selftests
from . import SelfTest, Spec, Verdict, register


def _ready(kind, cap, fa):
    """شرطِ اجرا: عامل این کار را می‌شناسد و مدلش نصب است. ورودی: نوعِ کار، کلیدِ ضربان، نامِ فارسی؛ خروجی: تابعِ node ⇒ (bool, چرا نه)."""
    def available(node):
        """آیا این گره آماده است؟"""
        caps = node.capabilities or {}
        if kind not in (caps.get("kinds") or []):
            return False, "عاملِ این سرور «%s» را نمی‌شناسد" % kind
        return (True, "") if caps.get(cap) else (False, "مدلِ %s روی این سرور نصب نیست" % fa)
    return available


def check(ctx, job):
    """`selftest.json` را می‌سنجد. ورودی: ctx، job؛ خروجی: Verdict."""
    rep = ctx.read_json(job, "selftest.json")
    if not isinstance(rep, dict):
        return Verdict.failed("selftest.json از گره نرسید")
    bad = [c for c in rep.get("checks") or [] if not c.get("ok")]
    if not rep.get("ok") or bad:
        return Verdict.failed("رد شد: " + "؛ ".join("%s (%s)" % (c.get("name"), str(c.get("detail"))[:80]) for c in bad)[:600])
    meta = ctx.meta(job)
    parts = ["کار کرد"] + (["%s گیگ حافظهٔ کارت" % meta["vram_gb"]] if meta.get("vram_gb") else [])
    return Verdict.passed(" · ".join(parts), device=meta.get("device", ""))


register(SelfTest(key="lipsync", label="لب‌خوانی: دهانِ آدمِ ویدیو با صدای گوینده", group="video", kind="lipsync.video",
                  build=lambda ctx: Spec("lipsync.video", {"selftest": True}, timeout_s=1500), check=check,
                  available=_ready("lipsync.video", "lipsync_ready", "لب‌خوانی"), optional=True, gpu_required=True, order=86, min_agent="2.60",
                  requeue={"kinds": ("lipsync.video",)}, describe="کلِ مدل با ۱۶ قابِ ساختگی روی کارت اجرا می‌شود"))
register(SelfTest(key="video_guard", label="نگهبانِ ویدیو: پیدا کردنِ تکهٔ خراب", group="video", kind="vguard.selftest",
                  build=lambda ctx: Spec("vguard.selftest", {"selftest": True}, timeout_s=900), check=check,
                  available=_ready("vguard.selftest", "vguard_ready", "نگهبانِ ویدیو"), optional=True, order=87, min_agent="2.60",
                  requeue={"kinds": ("vguard.scan",)}, describe="ویدیوی ساختگیِ ۱۲ قابی فریم به فریم دیده می‌شود (بی کارت)"))
