"""APIهای ارتباط‌گیری (/api/v1/growth/outreach/…): view درخواست را می‌خواند، سرویس را صدا می‌زند و
پاسخ را شکل می‌دهد.

Outreach endpoints (``/api/v1/growth/outreach/...``). Views read the request, call a service, shape the answer."""
from __future__ import annotations

import logging

from django.db.models import Count, Q
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.growth_engine.compliance.models import GrowthSettings
from apps.growth_engine.compliance.services import limits
from apps.growth_engine.core import normalization as nz
from apps.growth_engine.core.pagination import GrowthPagination
from apps.growth_engine.core.permissions import IsGrowthStaff
from apps.growth_engine.core.throttles import GrowthBulkThrottle
from apps.growth_engine.leads.api_utils import validation_response
from apps.growth_engine.leads.models import Lead
from apps.growth_engine.leads.services.editing import ValidationFailed

from .models import Campaign, MessageTemplate, OutreachItem, OutreachJob
from .serializers import (
    AddLeadsSerializer,
    CampaignCreateSerializer,
    ChannelReorderSerializer,
    ChannelUpdateSerializer,
    CampaignPatchSerializer,
    ItemIdsSerializer,
    ItemPatchSerializer,
    OutcomeSerializer,
    PreviewSerializer,
    TemplateInputSerializer,
    campaign_json,
    item_json,
    job_json,
    template_json,
)
from .channels import email as email_channel
from .channels import sms as sms_channel
from .services import approval, campaigns, channel_config, items, manual, preparing, rendering, sending, templates
from .tasks import enqueue

logger = logging.getLogger(__name__)


class GrowthView(APIView):
    """ViewSet/APIِ «GrowthView»

    permission_classes = [IsGrowthStaff].
    """
    permission_classes = [IsGrowthStaff]


class ThrottledPost(GrowthView):
    """Views whose POST starts real work share the bulk throttle."""

    def get_throttles(self):
        """دریافتِ «throttles»

        خروجی: مقدار.
        """
        throttles = super().get_throttles()
        return throttles + [GrowthBulkThrottle()] if self.request.method == "POST" else throttles


def _problem(exc: campaigns.CampaignError | ValidationFailed) -> Response:
    """پاسخِ خطایِ مناسب (CampaignError یا ValidationFailed) را برای API می‌سازد.

    ورودی: exc؛ خروجی: Response.
    """
    if isinstance(exc, campaigns.CampaignError):
        return validation_response(ValidationFailed([{"field": "campaign", "code": exc.code, "message": exc.message}]))
    return validation_response(exc)


def _campaign_or_404(pk: int) -> Campaign:
    """کمپین را با pk (با پیش‌واکشیِ قالب و…) برمی‌گرداند؛ نبود ⇒ ۴۰۴.

    ورودی: pk؛ خروجی: Campaign.
    مدل‌ها ⇐ خواندن: Campaign.
    """
    return get_object_or_404(Campaign.objects.select_related("template", "created_by"), pk=pk)


def _item_queryset():
    """queryset موردهای ارتباط‌گیری را با رابطه‌های پیش‌واکشی‌شده می‌سازد.

    خروجی: select_related(…).
    مدل‌ها ⇐ خواندن: OutreachItem.
    """
    return OutreachItem.objects.select_related("lead", "campaign", "campaign__template", "approved_record", "approved_record__approved_by", "attempt")


# --------------------------------------------------------------------------- templates


class PlaceholdersView(GrowthView):
    """نمای فهرستِ جایگزین‌های (placeholder) قابلِ استفاده در قالبِ پیام."""
    # متدها: get.
    # مسیر: GET /api/v1/growth/outreach/placeholders/.
    def get(self, request):
        """GET: جایگزین‌های قالبِ پیام (کلید، برچسب، منبعِ نمونه)."""
        # مسیر: GET /api/v1/growth/outreach/placeholders/.
        # ورودی: request؛ خروجی: Response(…).
        return Response([{"key": k, "label": label, "example_source": source} for k, label, source in rendering.PLACEHOLDERS])


class TemplateListView(GrowthView):
    """نمای فهرست و ساختِ قالبِ پیام."""
    # متدها: get, post.
    # مسیر: GET / POST /api/v1/growth/outreach/templates/.
    def get(self, request):
        """GET: فهرستِ قالب‌های پیام (با ?active=1 فقط فعال‌ها)."""
        # مسیر: GET /api/v1/growth/outreach/templates/.
        # ورودی: request؛ خروجی: get_paginated_response(…).
        # مدل‌ها ⇐ خواندن: MessageTemplate.
        queryset = MessageTemplate.objects.select_related("created_by").annotate(n_campaigns=Count("campaigns")).order_by("-id")
        if request.query_params.get("active") == "1":
            queryset = queryset.filter(is_active=True)
        paginator = GrowthPagination()
        page = paginator.paginate_queryset(queryset, request, view=self)
        return paginator.get_paginated_response([template_json(t, t.n_campaigns) for t in page])

    def post(self, request):
        """POST: قالبِ پیامِ تازه می‌سازد (TemplateInputSerializer)."""
        # مسیر: POST /api/v1/growth/outreach/templates/.
        # ورودی: request؛ خروجی: Response(…) | validation_response(…).
        serializer = TemplateInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            template = templates.create(serializer.validated_data, request.user)
        except ValidationFailed as exc:
            return validation_response(exc)
        return Response(template_json(template, 0), status=status.HTTP_201_CREATED)


class TemplateDetailView(GrowthView):
    """نمای جزئیات، ویرایش و حذفِ یک قالبِ پیام."""
    # متدها: get, patch, delete.
    # مسیر: DELETE / GET / PATCH /api/v1/growth/outreach/templates/<int:pk>/.
    def get(self, request, pk):
        """GET: یک قالبِ پیام."""
        # مسیر: GET /api/v1/growth/outreach/templates/<int:pk>/.
        # ورودی: request, pk؛ خروجی: Response(…).
        # مدل‌ها ⇐ خواندن: MessageTemplate.
        return Response(template_json(get_object_or_404(MessageTemplate.objects.select_related("created_by"), pk=pk)))

    def patch(self, request, pk):
        """PATCH: قالبِ پیام را جزئی ویرایش می‌کند."""
        # مسیر: PATCH /api/v1/growth/outreach/templates/<int:pk>/.
        # ورودی: request, pk؛ خروجی: Response(…) | validation_response(…).
        template = get_object_or_404(MessageTemplate, pk=pk)
        serializer = TemplateInputSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        try:
            template = templates.update(template, serializer.validated_data)
        except ValidationFailed as exc:
            return validation_response(exc)
        return Response(template_json(template))

    def delete(self, request, pk):
        """DELETE: قالبِ پیام را حذف می‌کند؛ اگر در کمپینی استفاده شده باشد خطا می‌دهد."""
        # مسیر: DELETE /api/v1/growth/outreach/templates/<int:pk>/.
        # ورودی: request, pk؛ خروجی: Response(…) | validation_response(…).
        template = get_object_or_404(MessageTemplate, pk=pk)
        try:
            templates.delete(template)
        except ValidationFailed as exc:
            return validation_response(exc)
        return Response(status=status.HTTP_204_NO_CONTENT)


class TemplatePreviewView(GrowthView):
    """نمای پیش‌نمایشِ قالبِ پیام."""
    # متدها: post.
    # مسیر: POST /api/v1/growth/outreach/templates/preview/.
    def post(self, request):
        """POST: قالب را با دادهٔ نمونه رندر می‌کند و متنِ پیش‌نمایش را برمی‌گرداند (PreviewSerializer)."""
        # مسیر: POST /api/v1/growth/outreach/templates/preview/.
        # ورودی: request؛ خروجی: Response(…).
        serializer = PreviewSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        lead = get_object_or_404(Lead, pk=data["lead_id"]) if data.get("lead_id") else None
        return Response(templates.preview(data["body"], data.get("subject", ""), lead, data.get("channel") or None, "en" if data.get("language") == "en" else "fa"))


# --------------------------------------------------------------------------- campaigns


class CampaignListView(GrowthView):
    """نمای فهرست و ساختِ کمپینِ ارتباط‌گیری."""
    # متدها: get, post.
    # مسیر: GET / POST /api/v1/growth/outreach/campaigns/.
    def get(self, request):
        """GET: فهرستِ کمپین‌های ارتباط‌گیری (با فیلترِ ?status)."""
        # مسیر: GET /api/v1/growth/outreach/campaigns/.
        # ورودی: request؛ خروجی: get_paginated_response(…).
        # مدل‌ها ⇐ خواندن: Campaign.
        queryset = Campaign.objects.select_related("template", "created_by")
        wanted = [s for s in (request.query_params.get("status") or "").split(",") if s]
        if wanted:
            queryset = queryset.filter(status__in=wanted)
        paginator = GrowthPagination()
        page = paginator.paginate_queryset(queryset, request, view=self)
        counted = campaigns.counts([c.pk for c in page])
        return paginator.get_paginated_response([campaign_json(c, counted[c.pk]) for c in page])

    def post(self, request):
        """POST: کمپینِ ارتباط‌گیریِ تازه با قالب و سرنخ‌ها می‌سازد (CampaignCreateSerializer)."""
        # مسیر: POST /api/v1/growth/outreach/campaigns/.
        # ورودی: request؛ خروجی: Response(…) | _problem(…) | validation_response(…).
        # مدل‌ها ⇐ خواندن: MessageTemplate.
        # فراخوانی می‌کند: _problem.
        serializer = CampaignCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        template = MessageTemplate.objects.filter(pk=data["template_id"]).first()
        if template is None:
            return validation_response(ValidationFailed([{"field": "template_id", "code": "not_found", "message": "این قالب پیدا نشد."}]))
        try:
            campaign = campaigns.create_campaign(name=data["name"], template=template, mode=data["mode"], user=request.user, channel=data["channel"], product=data.get("product") or "nm")
        except campaigns.CampaignError as exc:
            return _problem(exc)
        body = campaign_json(campaign)
        if data.get("lead_ids"):
            result = campaigns.add_leads(campaign, data["lead_ids"], user=request.user, force=data.get("force", False))
            body = campaign_json(campaign, campaigns.counts([campaign.pk])[campaign.pk])
            body["add_result"] = {"added": len(result.added), "skipped": result.skipped}
        return Response(body, status=status.HTTP_201_CREATED)


class CampaignDetailView(GrowthView):
    """نمای جزئیات و ویرایشِ کمپینِ ارتباط‌گیری."""
    # متدها: get, patch.
    # مسیر: GET / PATCH /api/v1/growth/outreach/campaigns/<int:pk>/.
    def get(self, request, pk):
        """GET: جزئیاتِ کمپین به‌همراهِ شمارنده‌های ردیف‌هایش."""
        # مسیر: GET /api/v1/growth/outreach/campaigns/<int:pk>/.
        # ورودی: request, pk؛ خروجی: Response(…).
        # فراخوانی می‌کند: _campaign_or_404.
        campaign = _campaign_or_404(pk)
        return Response(campaign_json(campaign, campaigns.counts([campaign.pk])[campaign.pk]))

    def patch(self, request, pk):
        """PATCH: مشخصاتِ کمپین را ویرایش می‌کند (CampaignPatchSerializer)."""
        # مسیر: PATCH /api/v1/growth/outreach/campaigns/<int:pk>/.
        # ورودی: request, pk؛ خروجی: Response(…) | validation_response(…).
        # اثر جانبی: نوشتن در دیتابیس.
        # فراخوانی می‌کند: _campaign_or_404.
        campaign = _campaign_or_404(pk)
        serializer = CampaignPatchSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        name = nz.normalize_text(serializer.validated_data["name"])
        if not name or len(name) > 150:
            return validation_response(ValidationFailed([{"field": "name", "code": "invalid", "message": "نامِ کمپین باید بین ۱ تا ۱۵۰ نویسه باشد."}]))
        campaign.name = name
        campaign.save(update_fields=["name", "updated_at"])
        return Response(campaign_json(campaign, campaigns.counts([campaign.pk])[campaign.pk]))


class AddLeadsView(GrowthView):
    """نمای افزودنِ سرنخ به کمپین."""
    # متدها: post.
    # مسیر: POST /api/v1/growth/outreach/campaigns/<int:pk>/add-leads/.
    def post(self, request, pk):
        """POST: سرنخ‌هایی را به کمپین اضافه می‌کند (AddLeadsSerializer)."""
        # مسیر: POST /api/v1/growth/outreach/campaigns/<int:pk>/add-leads/.
        # ورودی: request, pk؛ خروجی: Response(…) | _problem(…).
        # فراخوانی می‌کند: _campaign_or_404, _problem.
        campaign = _campaign_or_404(pk)
        serializer = AddLeadsSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            result = campaigns.add_leads(campaign, data["lead_ids"], user=request.user, force=data.get("force", False))
        except campaigns.CampaignError as exc:
            return _problem(exc)
        return Response({"added": len(result.added), "skipped": result.skipped})


class RemoveItemsView(GrowthView):
    """نمای برداشتنِ ردیف‌ها از کمپین."""
    # متدها: post.
    # مسیر: POST /api/v1/growth/outreach/campaigns/<int:pk>/remove-items/.
    def post(self, request, pk):
        """POST: ردیف‌های (item_ids) کمپین را حذف می‌کند."""
        # مسیر: POST /api/v1/growth/outreach/campaigns/<int:pk>/remove-items/.
        # ورودی: request, pk؛ خروجی: Response(…).
        # فراخوانی می‌کند: _campaign_or_404.
        campaign = _campaign_or_404(pk)
        serializer = ItemIdsSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return Response(campaigns.remove_items(campaign, serializer.validated_data.get("item_ids", []), request.user))


class PrepareView(ThrottledPost):
    """نمای آماده‌سازیِ کمپین (با محدودیتِ نرخِ درخواست)."""
    # متدها: post.
    # مسیر: POST /api/v1/growth/outreach/campaigns/<int:pk>/prepare/.
    def post(self, request, pk):
        """POST: کمپین را آماده می‌کند (پیش‌نویسِ پیام برای ردیف‌ها)؛ خطای قانونی ⇒ پاسخِ خطا."""
        # مسیر: POST /api/v1/growth/outreach/campaigns/<int:pk>/prepare/.
        # ورودی: request, pk؛ خروجی: Response(…) | _problem(…).
        # فراخوانی می‌کند: _campaign_or_404, _problem.
        campaign = _campaign_or_404(pk)
        try:
            job = preparing.create_prepare_job(campaign, request.user)
        except campaigns.CampaignError as exc:
            return _problem(exc)
        if job.status == OutreachJob.Status.QUEUED and not job.celery_task_id:
            enqueue(job)
        return Response(job_json(job), status=status.HTTP_202_ACCEPTED)


class ApproveView(ThrottledPost):
    """نمای تأییدِ ردیف‌های کمپین (با محدودیتِ نرخِ درخواست)."""
    # متدها: post.
    # مسیر: POST /api/v1/growth/outreach/campaigns/<int:pk>/approve/.
    def post(self, request, pk):
        """POST: ردیف‌های (item_ids) کمپین را تأیید می‌کند تا قابلِ ارسال شوند."""
        # مسیر: POST /api/v1/growth/outreach/campaigns/<int:pk>/approve/.
        # ورودی: request, pk؛ خروجی: Response(…) | validation_response(…).
        # فراخوانی می‌کند: _campaign_or_404.
        campaign = _campaign_or_404(pk)
        serializer = ItemIdsSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        if not data.get("all_ready") and not data.get("item_ids"):
            return validation_response(ValidationFailed([{"field": "item_ids", "code": "empty", "message": "موردی انتخاب نشده است."}]))
        return Response(approval.approve_items(campaign, item_ids=data.get("item_ids"), all_ready=data.get("all_ready", False), actor=request.user))


class RevokeView(GrowthView):
    """نمای پس‌گرفتنِ تأییدِ ردیف‌های کمپین."""
    # متدها: post.
    # مسیر: POST /api/v1/growth/outreach/campaigns/<int:pk>/revoke/.
    def post(self, request, pk):
        """POST: تأییدِ ردیف‌های (item_ids) را پس می‌گیرد."""
        # مسیر: POST /api/v1/growth/outreach/campaigns/<int:pk>/revoke/.
        # ورودی: request, pk؛ خروجی: Response(…).
        # فراخوانی می‌کند: _campaign_or_404.
        campaign = _campaign_or_404(pk)
        serializer = ItemIdsSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return Response({"revoked": approval.revoke_items(campaign, serializer.validated_data.get("item_ids", []), request.user)})


class StartView(ThrottledPost):
    """نمای شروعِ ارسالِ کمپین (با محدودیتِ نرخِ درخواست)."""
    # متدها: post.
    # مسیر: POST /api/v1/growth/outreach/campaigns/<int:pk>/start/.
    def post(self, request, pk):
        """POST: ارسالِ کمپین را شروع می‌کند؛ اگر شرایطِ قانونی/انطباق اجازه ندهد خطا می‌دهد."""
        # مسیر: POST /api/v1/growth/outreach/campaigns/<int:pk>/start/.
        # ورودی: request, pk؛ خروجی: Response(…) | _problem(…).
        # فراخوانی می‌کند: _campaign_or_404, _problem.
        campaign = _campaign_or_404(pk)
        try:
            campaign, job, created = campaigns.start(campaign, request.user)
        except campaigns.CampaignError as exc:
            return _problem(exc)
        if created and job is not None:
            enqueue(job)
        body = campaign_json(campaign, campaigns.counts([campaign.pk])[campaign.pk])
        body["job"] = job_json(job)
        return Response(body, status=status.HTTP_202_ACCEPTED if created else status.HTTP_200_OK)


class PauseView(GrowthView):
    """نمای توقفِ موقتِ کمپین."""
    # متدها: post.
    # مسیر: POST /api/v1/growth/outreach/campaigns/<int:pk>/pause/.
    def post(self, request, pk):
        """POST: ارسالِ کمپین را موقتاً متوقف می‌کند."""
        # مسیر: POST /api/v1/growth/outreach/campaigns/<int:pk>/pause/.
        # ورودی: request, pk؛ خروجی: Response(…) | _problem(…).
        # فراخوانی می‌کند: _campaign_or_404, _problem.
        campaign = _campaign_or_404(pk)
        try:
            campaign = campaigns.pause(campaign, request.user)
        except campaigns.CampaignError as exc:
            return _problem(exc)
        return Response(campaign_json(campaign, campaigns.counts([campaign.pk])[campaign.pk]))


class CancelView(GrowthView):
    """نمای «CancelView» — POST: کمپینِ ارتباط‌گیری را لغو می‌کند."""
    # متدها: post.
    # مسیر: POST /api/v1/growth/outreach/campaigns/<int:pk>/cancel/.
    def post(self, request, pk):
        """POST: کمپینِ ارتباط‌گیری را لغو می‌کند."""
        # مسیر: POST /api/v1/growth/outreach/campaigns/<int:pk>/cancel/.
        # ورودی: request, pk؛ خروجی: Response(…) | _problem(…).
        # فراخوانی می‌کند: _campaign_or_404, _problem.
        campaign = _campaign_or_404(pk)
        try:
            campaign = campaigns.cancel(campaign, request.user)
        except campaigns.CampaignError as exc:
            return _problem(exc)
        return Response(campaign_json(campaign, campaigns.counts([campaign.pk])[campaign.pk]))


class StatusView(GrowthView):
    """Everything the campaign page polls: counters, the latest job, today's allowance, readiness."""

    def get(self, request, pk):
        """وضعیتِ یک کمپین: شمارنده‌های هر مرحله و آخرین کارِ ارسال."""
        # مسیر: GET /api/v1/growth/outreach/campaigns/<int:pk>/status/.
        # ورودی: request, pk؛ خروجی: Response(…).
        # فراخوانی می‌کند: _campaign_or_404.
        campaign = _campaign_or_404(pk)
        sms_channel.reconcile(campaign.pk)  # what the phone has sent / failed since the last look
        settings_obj = GrowthSettings.load()
        readiness = settings_obj.readiness()
        job = campaign.jobs.first()
        return Response(
            {
                "campaign": campaign_json(campaign, campaigns.counts([campaign.pk])[campaign.pk]),
                "counts": campaigns.counts([campaign.pk])[campaign.pk],
                "job": job_json(job),
                "sent_today": limits.sent_today(),
                "daily_cap": settings_obj.daily_cap,
                "cap_remaining": limits.cap_remaining(settings_obj),
                "readiness": readiness,
                "emergency_stop": settings_obj.emergency_stop,
                "channels": {c["key"]: {"label": c["label"], "enabled": c["enabled"], "sent_today": c["sent_today"], "cap_remaining": c["cap_remaining"],
                                        "ready": c["ready"], "not_ready_reason": c["not_ready_reason"]}
                             for c in channel_config.snapshot_all() if c["kind"] == "auto"},
                "settings": {"sending_enabled": settings_obj.sending_enabled, "emergency_stop": settings_obj.emergency_stop, "ready": readiness},
            }
        )


# --------------------------------------------------------------------------- items


class ItemListView(GrowthView):
    """نمای «ItemListView» — GET: ردیف‌های (پیام‌های ساخته‌شده) یک کمپینِ ارتباط‌گیری."""
    # متدها: get.
    # مسیر: GET /api/v1/growth/outreach/campaigns/<int:pk>/items/.
    def get(self, request, pk):
        """GET: ردیف‌های (پیام‌های ساخته‌شده) یک کمپینِ ارتباط‌گیری."""
        # مسیر: GET /api/v1/growth/outreach/campaigns/<int:pk>/items/.
        # ورودی: request, pk؛ خروجی: get_paginated_response(…).
        # فراخوانی می‌کند: _campaign_or_404, _item_queryset.
        campaign = _campaign_or_404(pk)
        sms_channel.reconcile(campaign.pk)
        queryset = _item_queryset().filter(campaign=campaign)
        channel = request.query_params.get("channel")
        if channel:
            queryset = queryset.filter(channel=channel)
        wanted = [s for s in (request.query_params.get("status") or "").split(",") if s]
        if wanted:
            queryset = queryset.filter(status__in=wanted)
        q = nz.normalize_text(request.query_params.get("q", ""))
        if q:
            queryset = queryset.filter(
                Q(lead__name_key__contains=nz.search_key(q)) | Q(lead__website__icontains=q) | Q(domain__icontains=q) | Q(lead__city__icontains=q)
            )
        paginator = GrowthPagination()
        page = paginator.paginate_queryset(queryset.order_by("id"), request, view=self)
        return paginator.get_paginated_response([item_json(i) for i in page])


class ItemDetailView(GrowthView):
    """نمای «ItemDetailView» — GET: جزئیاتِ یک ردیفِ کمپین (پیام، سرنخ، وضعیت) ؛ PATCH: متنِ/وضعیتِ
    یک ردیفِ کمپین را ویرایش می‌کند."""
    # متدها: get, patch.
    # مسیر: GET / PATCH /api/v1/growth/outreach/campaigns/<int:pk>/items/<int:item_id>/.
    def get(self, request, pk, item_id):
        """GET: جزئیاتِ یک ردیفِ کمپین (پیام، سرنخ، وضعیت)."""
        # مسیر: GET /api/v1/growth/outreach/campaigns/<int:pk>/items/<int:item_id>/.
        # ورودی: request, pk, item_id؛ خروجی: Response(…).
        # فراخوانی می‌کند: _item_queryset.
        return Response(item_json(get_object_or_404(_item_queryset(), pk=item_id, campaign_id=pk)))

    def patch(self, request, pk, item_id):
        """PATCH: متنِ/وضعیتِ یک ردیفِ کمپین را ویرایش می‌کند."""
        # مسیر: PATCH /api/v1/growth/outreach/campaigns/<int:pk>/items/<int:item_id>/.
        # ورودی: request, pk, item_id؛ خروجی: Response(…) | validation_response(…).
        # فراخوانی می‌کند: _item_queryset.
        item = get_object_or_404(_item_queryset(), pk=item_id, campaign_id=pk)
        serializer = ItemPatchSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            items.edit_item(item, text=data.get("rendered_text"), subject=data.get("subject"), actor=request.user)
        except ValidationFailed as exc:
            return validation_response(exc)
        return Response(item_json(get_object_or_404(_item_queryset(), pk=item_id)))


class ItemRerenderView(GrowthView):
    """نمای «ItemRerenderView» — POST: پیامِ یک ردیف را از روی قالب دوباره رندر می‌کند."""
    # متدها: post.
    # مسیر: POST /api/v1/growth/outreach/campaigns/<int:pk>/items/<int:item_id>/rerender/.
    def post(self, request, pk, item_id):
        """POST: پیامِ یک ردیف را از روی قالب دوباره رندر می‌کند."""
        # مسیر: POST /api/v1/growth/outreach/campaigns/<int:pk>/items/<int:item_id>/rerender/.
        # ورودی: request, pk, item_id؛ خروجی: Response(…) | validation_response(…).
        # فراخوانی می‌کند: _item_queryset.
        item = get_object_or_404(_item_queryset(), pk=item_id, campaign_id=pk)
        try:
            items.rerender_item(item, request.user)
        except ValidationFailed as exc:
            return validation_response(exc)
        return Response(item_json(get_object_or_404(_item_queryset(), pk=item_id)))


class ItemOutcomeView(GrowthView):
    """نمای «ItemOutcomeView» — POST: نتیجهٔ ارسالِ یک ردیف (مثلاً پاسخ‌داده/ناموفق) را ثبت می‌کند."""
    # متدها: post.
    # مسیر: POST /api/v1/growth/outreach/campaigns/<int:pk>/items/<int:item_id>/outcome/.
    def post(self, request, pk, item_id):
        """POST: نتیجهٔ ارسالِ یک ردیف (مثلاً پاسخ‌داده/ناموفق) را ثبت می‌کند."""
        # مسیر: POST /api/v1/growth/outreach/campaigns/<int:pk>/items/<int:item_id>/outcome/.
        # ورودی: request, pk, item_id؛ خروجی: Response(…) | validation_response(…).
        # فراخوانی می‌کند: _item_queryset.
        item = get_object_or_404(_item_queryset(), pk=item_id, campaign_id=pk)
        serializer = OutcomeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            manual.record_outcome(item, data["outcome"], data.get("note", ""), request.user)
        except ValidationFailed as exc:
            return validation_response(exc)
        return Response(item_json(get_object_or_404(_item_queryset(), pk=item_id)))


# --------------------------------------------------------------------------- jobs


class JobDetailView(GrowthView):
    """نمای «JobDetailView» — GET: وضعیتِ یک کارِ ارسال (OutreachJob)"""
    # متدها: get.
    # مسیر: GET /api/v1/growth/outreach/jobs/<int:pk>/.
    def get(self, request, pk):
        """GET: وضعیتِ یک کارِ ارسال (OutreachJob)."""
        # مسیر: GET /api/v1/growth/outreach/jobs/<int:pk>/.
        # ورودی: request, pk؛ خروجی: Response(…).
        return Response(job_json(get_object_or_404(OutreachJob, pk=pk)))


class JobCancelView(GrowthView):
    """نمای «JobCancelView» — POST: لغوِ کارِ ارسال را درخواست می‌کند."""
    # متدها: post.
    # مسیر: POST /api/v1/growth/outreach/jobs/<int:pk>/cancel/.
    def post(self, request, pk):
        """POST: لغوِ کارِ ارسال را درخواست می‌کند."""
        # مسیر: POST /api/v1/growth/outreach/jobs/<int:pk>/cancel/.
        # ورودی: request, pk؛ خروجی: Response(…).
        return Response(job_json(sending.request_cancel(get_object_or_404(OutreachJob, pk=pk))))


class JobResumeView(GrowthView):
    """نمای «JobResumeView» — POST: کارِ ارسالِ متوقف را از سر می‌گیرد."""
    # متدها: post.
    # مسیر: POST /api/v1/growth/outreach/jobs/<int:pk>/resume/.
    def post(self, request, pk):
        """POST: کارِ ارسالِ متوقف را از سر می‌گیرد."""
        # مسیر: POST /api/v1/growth/outreach/jobs/<int:pk>/resume/.
        # ورودی: request, pk؛ خروجی: Response(…) | validation_response(…).
        job = get_object_or_404(OutreachJob, pk=pk)
        if not sending.prepare_resume(job):
            return validation_response(
                ValidationFailed([{"field": "job", "code": "not_resumable", "message": "این کار قابل ادامه نیست (یا تمام شده یا هنوز در حال اجراست)."}])
            )
        enqueue(job)
        job.refresh_from_db()
        return Response(job_json(job), status=status.HTTP_202_ACCEPTED)


# --------------------------------------------------------------------------- channels (settings; secrets are never returned)


class ChannelListView(GrowthView):
    """GET - every channel in priority order: on / off, readiness, caps, spacing, default template, which secrets are SET."""

    def get(self, request):
        """GET: همهٔ کانال‌ها به ترتیبِ اولویت: روشن/خاموش، آمادگی، سقف‌ها، فاصله و قالبِ پیش‌فرض."""
        # مسیر: GET /api/v1/growth/outreach/channels/.
        # ورودی: request؛ خروجی: Response(…).
        return Response({"channels": channel_config.snapshot_all()})


class ChannelReorderView(GrowthView):
    """نمای «ChannelReorderView» — POST: ترتیبِ اولویتِ کانال‌ها را عوض می‌کند (ChannelReorderSerializer)"""
    # متدها: post.
    # مسیر: POST /api/v1/growth/outreach/channels/reorder/.
    def post(self, request):
        """POST: ترتیبِ اولویتِ کانال‌ها را عوض می‌کند (ChannelReorderSerializer)."""
        # مسیر: POST /api/v1/growth/outreach/channels/reorder/.
        # ورودی: request؛ خروجی: Response(…) | validation_response(…).
        serializer = ChannelReorderSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            channel_config.reorder(serializer.validated_data["order"], request.user)
        except ValidationFailed as exc:
            return validation_response(exc)
        return Response({"channels": channel_config.snapshot_all()})


class ChannelDetailView(GrowthView):
    """نمای «ChannelDetailView» — GET: تنظیماتِ یک کانال (با کلیدِ key) ؛ PATCH: تنظیماتِ یک کانال را ویرایش می‌کند."""
    # متدها: get, patch.
    # مسیر: GET / PATCH /api/v1/growth/outreach/channels/<str:key>/.
    def get(self, request, key):
        """GET: تنظیماتِ یک کانال (با کلیدِ key)."""
        # مسیر: GET /api/v1/growth/outreach/channels/<str:key>/.
        # ورودی: request, key؛ خروجی: Response(…).
        try:
            channel_config.spec_or_404(key)
        except channel_config.UnknownChannel:
            return Response({"code": "not_found", "detail": "این کانال وجود ندارد."}, status=status.HTTP_404_NOT_FOUND)
        return Response(channel_config.snapshot(key))

    def patch(self, request, key):
        """PATCH: تنظیماتِ یک کانال را ویرایش می‌کند."""
        # مسیر: PATCH /api/v1/growth/outreach/channels/<str:key>/.
        # ورودی: request, key؛ خروجی: Response(…) | validation_response(…).
        try:
            channel_config.spec_or_404(key)
        except channel_config.UnknownChannel:
            return Response({"code": "not_found", "detail": "این کانال وجود ندارد."}, status=status.HTTP_404_NOT_FOUND)
        serializer = ChannelUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            channel_config.update(key, serializer.validated_data, request.user)
        except ValidationFailed as exc:
            return validation_response(exc)
        return Response(channel_config.snapshot(key))


class EmailVerifyView(ThrottledPost):
    """POST - open a session on the mail server and log in. Sends NOTHING."""

    def post(self, request):
        """POST: به سرورِ ایمیل وصل می‌شود و وارد می‌شود تا درستیِ تنظیمات معلوم شود؛ هیچ ایمیلی نمی‌فرستد."""
        # مسیر: POST /api/v1/growth/outreach/channels/email/verify/.
        # ورودی: request؛ خروجی: Response(…).
        ok, message = email_channel.verify()
        return Response({"ok": ok, "message": message})
