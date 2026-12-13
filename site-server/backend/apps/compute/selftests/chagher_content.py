"""آزمونِ «محتوای چغر خودش رها می‌شود؟» — پیوندِ قراردادِ `docs/selftests/chagher-content.md`.

فروشگاهِ دارای «بستهٔ برندِ chagher» (تنظیمِ ``Store.brand_pack``؛ پیش‌تر شناسهٔ ثابتِ ۳۴) سیاستِ «فقط لوکال» دارد؛ کارهایش تا روشن شدنِ سرورِ پردازش در صفِ «منتظرِ گره» (wait.node) می‌مانند.
وقتی سرور روشن شد باید خودشان رها شوند و بی‌هیچ کلیکی اجرا شوند. این آزمون (بی کارِ تازه) می‌سنجد: تا ۲۰ دقیقه پس از شروعِ اجرا
هیچ کارِ منتظرِ چغر نباید در صف بماند، خطای «dtype» ِ گویندگیِ MOSS نباید برگشته باشد، و هر محصولِ چغر یا تحلیل دارد یا تحلیلش در صف است."""
# ── نقشهٔ فایل (خودکار؛ با تغییرِ ساختار به‌روز کنید) ──
# وابسته به: ai.models، compute.models، compute.park، jobs.models، products.models
from __future__ import annotations

from datetime import timedelta

from django.utils import timezone

from . import SelfTest, Verdict, register
from .brandword import brand_title

PACK = "chagher"        # کلیدِ بستهٔ برندِ فروشگاه‌هایی که این آزمون روی آن‌ها اجرا می‌شود (apps.stores.brand_packs)
BRAND = brand_title(PACK)      # نامِ برند برای متنِ آزمون (از بستهٔ برند؛ نه ثابت در کد)
WAIT_S = 20 * 60


def store_ids() -> list[int]:
    """شناسهٔ فروشگاه‌هایی که «بستهٔ برندِ chagher» دارند (از دیتابیس؛ هیچ شناسهٔ ثابتی در کد نیست). خروجی: list[int]."""
    from apps.stores import brand_packs

    return list(brand_packs.stores_with_pack(PACK).values_list("pk", flat=True))


def products_without_analysis(ids=None):
    """Products of the pack's stores (``ids``، پیش‌فرض ``store_ids()``) that have no «هوش محصول» and no analysis waiting to run.

    Job 371 (the flagship product) was cancelled once and never re-queued: its tab said
    «هنوز تحلیلی انجام نشده» and nothing would ever change that when the node came back.
    """
    from apps.ai.models import ProductIntelligence
    from apps.jobs.models import Job
    from apps.products.models import Product

    live = (Job.State.QUEUED, Job.State.PROCESSING, Job.State.PREVIEW, Job.State.WAITING_APPROVAL)
    ids = store_ids() if ids is None else list(ids)
    have = set(ProductIntelligence.objects.filter(product__store_id__in=ids).values_list("product_id", flat=True))
    for job in Job.objects.filter(store_id__in=ids, type=Job.Type.PRODUCT_ANALYSIS, state__in=live):
        pid = (job.context or {}).get("product_id")
        if pid:
            have.add(pid)
    return [p for p in Product.objects.filter(store_id__in=ids, is_available=True).order_by("id") if p.pk not in have]


def virtual(ctx):
    """آزمونِ مجازی: محتوای چغر به‌خودیِ خود رها می‌شود (کارِ ComputeJob ِ مربوط را می‌سنجد).
    ورودی: ctx؛ خروجی: نتیجهٔ failed | نتیجهٔ passed | نتیجهٔ waiting.
    مدل‌ها: ComputeJob؛ فراخوانی‌ها: products_without_analysis، Verdict.failed، Verdict.passed،
    Verdict.waiting.
    """
    from ..models import ComputeJob
    from ..park import PARK_KIND

    now = timezone.now()
    ids = store_ids()
    if not ids:
        return Verdict.passed("فروشگاهی با «بستهٔ برندِ chagher» ثبت نیست؛ چیزی برای سنجیدن نیست", extra={"stores": 0})
    missing = products_without_analysis(ids)
    if missing:
        return Verdict.failed(
            "%d محصولِ %s نه تحلیل دارند و نه تحلیلشان در صف است (شمارهٔ %s) — «هوش محصول» برایشان هرگز پر نمی‌شود." % (
                len(missing), BRAND, "، ".join(str(p.pk) for p in missing)),
            extra={"no_analysis": [p.pk for p in missing]})
    parked = ComputeJob.objects.filter(kind=PARK_KIND, state=ComputeJob.State.QUEUED, store_id__in=ids).count()
    bad = ComputeJob.objects.filter(store_id__in=ids, state=ComputeJob.State.FAILED, finished_at__gte=now - timedelta(hours=24),
                                    error__icontains="same dtype").count()
    if bad:
        return Verdict.failed("%d کارِ %s با خطای «dtype» (گویندگیِ MOSS) ناموفق شد؛ این خطا باید رفع شده باشد." % (bad, BRAND))
    if not parked:
        return Verdict.passed("کارِ منتظری برای %s در صف نیست" % BRAND, extra={"parked": 0})
    started = ctx.result.started_at if ctx.result is not None and ctx.result.started_at else now
    if (now - started).total_seconds() < WAIT_S:
        return Verdict.waiting("%d کارِ %s هنوز منتظرِ بیدار شدن است (هر دقیقه چند تا رها می‌شود)" % (parked, BRAND), extra={"parked": parked})
    return Verdict.failed("%d کارِ %s بیش از %d دقیقه پس از روشن شدنِ سرور هنوز «منتظرِ گره» است." % (parked, BRAND, WAIT_S // 60),
                          extra={"parked": parked})


register(SelfTest(key="chagher_content", label="کارهای منتظرِ %s خودشان رها می‌شوند" % BRAND, group="system", virtual=virtual, optional=True, order=95,
                  wait_install_s=WAIT_S + 120, describe="بدونِ کلیک: کارهای «فقط لوکالِ» %s که منتظرِ سرور بودند اجرا می‌شوند" % BRAND))
