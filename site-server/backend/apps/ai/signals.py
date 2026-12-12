"""سیگنالِ `schedule_product_embedding`: با ذخیرهٔ هر محصول (فقط اگر EMBEDDINGS_ENABLED=true) ساختِ
embedding را زمان‌بندی می‌کند.

Keep product embeddings fresh (only when EMBEDDINGS_ENABLED=true).
"""
import logging

from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver

from apps.ai.models import AudioAsset
from apps.products.models import Product
from services.ai import embeddings as embedding_service

logger = logging.getLogger(__name__)


@receiver(post_save, sender=Product, dispatch_uid="ai_embed_product_on_save")
def schedule_product_embedding(sender, instance, **kwargs):
    """بعد از ذخیرهٔ محصول، اگر قابلیتِ embedding روشن باشد تسکِ ساخت را صف می‌کند؛ وگرنه کاری نمی‌کند."""
    if not embedding_service.is_enabled():
        return
    from .tasks import embed_product_task

    try:
        embed_product_task.delay(instance.id)
    except Exception as exc:  # broker down — search just falls back to keywords
        logger.warning("Could not queue embedding for product %s: %s", instance.id, exc)


@receiver(post_delete, sender=AudioAsset, dispatch_uid="ai_audio_asset_cancel_job")
def cancel_job_of_deleted_audio(sender, instance, **kwargs):
    """صدایی پاک شد ⇒ کارِ صفِ ساختش (هنوز تمام‌نشده) لغو می‌شود، تا سرورِ پردازش بعداً گفتارِ بی‌صاحب نسازد.

    ورودی: instance (AudioAsset پاک‌شده). اگر صدای دیگری هنوز همان ``job_uid`` را دارد (مثلاً «دوباره بساز»ِ یک صدای ناموفق شناسهٔ کار را به ردیفِ اصلی منتقل
    می‌کند و ردیفِ موقت پاک می‌شود) کاری نمی‌کند. مدل‌ها ⇐ خواندن: ComputeJob؛ اثر جانبی: لغوِ کار. هیچ خطایی بالا نمی‌رود (پاک‌کردنِ صدا نباید بشکند)."""
    uid = getattr(instance, "job_uid", None)
    if not uid:
        return
    try:
        from apps.compute import services as compute_services
        from apps.compute.models import ComputeJob

        if AudioAsset.objects.filter(job_uid=uid).exists():
            return
        job = ComputeJob.objects.filter(uid=uid).first()
        if job is not None and not job.final:
            compute_services.cancel(job, "صدای این کار پاک شد؛ ساختنش دیگر لازم نیست")
    except Exception as exc:  # noqa: BLE001 — لغوِ کار فقط پاک‌سازی است
        logger.warning("Could not cancel the job of deleted audio asset %s: %s", getattr(instance, "pk", "?"), exc)

