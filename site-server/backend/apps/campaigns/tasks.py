"""تسک‌های انتشار (فاز ۱۵): بسته‌های تأییدشدهٔ کمپین را برای n8n می‌فرستد.

Publishing tasks (Phase 15) — deliver approved campaign packages to n8n."""
import logging

from celery import shared_task
from django.conf import settings
from django.utils import timezone

from apps.jobs.models import Job
from apps.products.pricing import INQUIRY_LABEL, product_is_inquiry
from services.publishing import novinhub
from services.publishing.n8n import PublishError, send_to_n8n

from .models import Campaign, PublishJob

logger = logging.getLogger(__name__)


def _absolute_media_url(filefield) -> str | None:
    """نشانیِ «absolute media»

    ورودی: filefield؛ خروجی: str | None.
    فراخوانی‌شده از: همین فایل: build_payload.
    """
    if not filefield:
        return None
    base = settings.UPMARKET_PUBLISHING["PUBLIC_BASE_URL"]
    return f"{base}{filefield.url}"


def build_payload(campaign: Campaign, platform: str) -> dict:
    """Content package for n8n. Only real, stored data — nothing invented."""
    store = campaign.store
    product = campaign.product
    caption = campaign.caption
    video = campaign.video_script
    video_url = None
    if video is not None:
        video_url = _absolute_media_url(video.final_video_voiced) or _absolute_media_url(
            video.final_video
        )
    return {
        "platform": platform,
        "store": {
            "id": store.id,
            "name": store.name,
            "business_type": store.business_type,
            "social_links": store.social_links,
        },
        "campaign": {
            "id": campaign.id,
            "name": campaign.name,
            "goal": campaign.goal,
            "audience": campaign.audience,
        },
        "product": {
            "id": product.id,
            "name": product.name,
            # محصولِ «استعلام قیمت» عددِ «0.00» نمی‌گیرد؛ گیرنده (n8n/قالبِ پیام) باید «استعلام» بنویسد، نه «۰»
            "price": None if product_is_inquiry(product) else str(product.price),
            **({"price_note": INQUIRY_LABEL} if product_is_inquiry(product) else {}),
            "currency": product.currency,
        },
        "content": {
            "caption": (
                {
                    "short": caption.short_text,
                    "medium": caption.medium_text,
                    "long": caption.long_text,
                    "hashtags": caption.hashtags,
                    "cta": caption.cta,
                }
                if caption
                else None
            ),
            "poster_url": _absolute_media_url(campaign.poster.image) if campaign.poster else None,
            "product_image_url": (
                _absolute_media_url(campaign.product_image.image)
                if campaign.product_image
                else None
            ),
            "video_url": video_url,
        },
    }


def _deliver(campaign, publish_job, payload: dict) -> dict:
    """Send one platform out, through NovinHub when it can carry it.

    Instagram goes through NovinHub whenever a token and at least one account
    id are configured, because that publishes for real. Everything else — and
    Instagram with no token — keeps going to the n8n webhook the owner wires
    up themselves, so an unconfigured install still works exactly as before.
    """
    if publish_job.platform.upper() == "INSTAGRAM":
        profile = getattr(campaign.store, "profile", None)
        account_ids = list(getattr(profile, "novinhub_account_ids", None) or [])
        shared = settings.UPMARKET_PUBLISHING.get("NOVINHUB_TOKEN", "")
        has_token = bool(getattr(profile, "novinhub_token", "") or shared)
        if account_ids and has_token:
            logger.info("campaign %s → NovinHub", campaign.id)
            return novinhub.publish_campaign(campaign, account_ids=account_ids)
        logger.info(
            "campaign %s → n8n (NovinHub not configured: token=%s accounts=%s)",
            campaign.id, has_token, len(account_ids),
        )
    return send_to_n8n(payload)


@shared_task(bind=True)
def publish_campaign_task(self, job_id, campaign_id, publish_job_ids):
    """تسکِ Celery انتشارِ کمپین: کارهای انتشارِ (PublishJob) یک کمپین را یکی‌یکی روی کانال‌ها منتشر
    می‌کند، وضعیتِ هر کدام و کارِ مادر (Job) را به‌روز می‌کند.

    ورودی: job_id, campaign_id, publish_job_ids؛ خروجی: dict(error) | dict(published) |
    dict(published, failed).
    مدل‌ها ⇐ خواندن: Job، PublishJob، Campaign.
    اثر جانبی: نوشتن در دیتابیس.
    خطا: RuntimeError.
    فراخوانی می‌کند: build_payload, _deliver.
    """
    job = Job.objects.get(id=job_id)
    try:
        campaign = Campaign.objects.select_related("store", "product").get(id=campaign_id)
        # scoped to THIS campaign — foreign ids are ignored, never delivered
        publish_jobs = list(
            PublishJob.objects.filter(campaign=campaign, id__in=publish_job_ids)
        )
        if not publish_jobs:
            raise RuntimeError("هیچ PublishJob معتبری برای این کمپین یافت نشد.")
        job.total_steps = len(publish_jobs)
        job.mark_running("در حال انتشار")

        failures = []
        for step, publish_job in enumerate(publish_jobs, start=1):
            job.mark_progress(step, f"ارسال به {publish_job.platform}")
            payload = build_payload(campaign, publish_job.platform)
            publish_job.payload = payload
            publish_job.attempts += 1
            try:
                response = _deliver(campaign, publish_job, payload)
                publish_job.status = PublishJob.Status.SENT
                publish_job.response = response
                publish_job.published_at = timezone.now()
                publish_job.last_error = ""
            except (PublishError, novinhub.NovinHubError) as exc:
                publish_job.status = PublishJob.Status.FAILED
                publish_job.last_error = str(exc)
                failures.append(f"{publish_job.platform}: {exc}")
            publish_job.save()

        sent = [p.platform for p in publish_jobs if p.status == PublishJob.Status.SENT]
        # SENT rows are final — a later retry re-dispatches only failed/new
        # platforms (the view skips SENT ones), so nothing is ever posted twice.
        if sent:
            campaign.approval_state = Campaign.ApprovalState.PUBLISHED
            campaign.save(update_fields=["approval_state", "updated_at"])
        if failures:
            job.mark_failed(
                "ارسال ناموفق برای: " + "; ".join(failures)
                + (f" (ارسال‌شده: {', '.join(sent)})" if sent else "")
            )
            return {"published": len(sent), "failed": len(failures)}
        job.mark_completed({"campaign_id": campaign.id, "published": len(sent)})
        return {"published": len(sent)}
    except Exception as exc:  # noqa: BLE001
        logger.exception("Publish job %s failed", job_id)
        job.mark_failed(exc)
        return {"error": str(exc)}


def _has_content(payload: dict) -> bool:
    """Whether the package carries anything a follower could see.

    A campaign whose caption and pictures were all removed after approval would
    otherwise post an empty message (or an error page) at 9 a.m.
    """
    content = (payload or {}).get("content") or {}
    caption = content.get("caption") or {}
    if any(str(caption.get(key) or "").strip() for key in ("short", "medium", "long")):
        return True
    return any(content.get(key) for key in ("poster_url", "product_image_url", "video_url"))


def _scheduled_failed(publish_job, reason: str) -> dict:
    """Close a scheduled post as FAILED and tell the shop now, not when they
    notice the post never appeared."""
    from . import scheduling

    publish_job.status = PublishJob.Status.FAILED
    publish_job.last_error = reason[:2000]
    publish_job.save()
    scheduling.notify_failure(publish_job, reason)
    return {"published": False, "error": reason[:200]}


@shared_task
def publish_scheduled_job(publish_job_id):
    """Publish one scheduled post. Called by the beat, never by a person.

    Separate from `publish_campaign_task` because the entry points differ: a
    person publishing picks platforms and watches a Job; the scheduler has one
    row whose time arrived and nobody watching. Reusing the interactive task
    would mean inventing a Job nobody opens and a progress bar nobody reads.

    Nobody is watching, so this checks again at the minute it fires what the
    owner decided when they pressed «زمان‌بندی»: days may have passed, and the
    campaign may have been rejected or emptied since. Any failure — expected or
    not — ends as a FAILED row with a reason and a notification; nothing may
    leave the row RUNNING for ever.
    """
    from apps.billing import services as billing

    from . import scheduling
    from .models import PublishJob

    publish_job = (
        PublishJob.objects
        .select_related("campaign", "campaign__store", "campaign__product", "store")
        .filter(pk=publish_job_id)
        .first()
    )
    if publish_job is None:
        logger.info("Scheduled publish %s vanished before it ran", publish_job_id)
        return {"error": "not_found"}
    if publish_job.status not in (PublishJob.Status.PENDING, PublishJob.Status.RUNNING):
        # delivered, failed or swept already: a second dispatch must not post twice
        logger.info(
            "Scheduled publish %s is %s; nothing to do", publish_job.pk, publish_job.status,
        )
        return {"skipped": publish_job.status}

    campaign = publish_job.campaign
    try:
        if not billing.feature_allowed(campaign.store, "publishing"):
            return _scheduled_failed(publish_job, billing.feature_message(campaign.store, "publishing"))
        if not scheduling.publishable(campaign):
            return _scheduled_failed(
                publish_job,
                "کمپین دیگر تأیید نیست؛ انتشار انجام نشد. "
                "اگر هنوز می‌خواهیدش، دوباره تأیید و زمان‌بندی کنید.",
            )
        payload = build_payload(campaign, publish_job.platform)
        if not _has_content(payload):
            return _scheduled_failed(
                publish_job,
                "کمپین محتوایی برای انتشار ندارد (کپشن، پوستر و ویدیو خالی است)؛ انتشار انجام نشد.",
            )
        publish_job.payload = payload
        publish_job.attempts += 1
        response = _deliver(campaign, publish_job, payload)
    except (PublishError, novinhub.NovinHubError) as exc:
        return _scheduled_failed(publish_job, str(exc))
    except Exception as exc:  # noqa: BLE001 — a bug must not leave the post RUNNING for ever
        logger.exception("Scheduled publish %s crashed", publish_job.pk)
        return _scheduled_failed(
            publish_job, f"خطای پیش‌بینی‌نشده هنگام انتشار: {type(exc).__name__}: {exc}",
        )

    publish_job.status = PublishJob.Status.SENT
    publish_job.response = response
    publish_job.published_at = timezone.now()
    publish_job.last_error = ""
    publish_job.save()

    campaign.approval_state = Campaign.ApprovalState.PUBLISHED
    campaign.save(update_fields=["approval_state", "updated_at"])
    logger.info("Scheduled publish %s went out on %s", publish_job.pk, publish_job.platform)
    return {"published": True, "platform": publish_job.platform}


@shared_task
def run_scheduled_publishes():
    """The beat's minute tick: publish everything whose time has come."""
    from . import scheduling

    return scheduling.run_due()


@shared_task
def collect_performance():
    """Ask each platform how the posts we published actually did. Phase 25."""
    from . import learning

    return learning.collect_all()
