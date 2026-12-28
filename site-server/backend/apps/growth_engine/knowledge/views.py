"""APIهای دانش (/api/v1/growth/knowledge/…) و APIهای نویسندهٔ هوش مصنوعی روی یک مورد.

Knowledge endpoints (``/api/v1/growth/knowledge/...``) and the AI-writer endpoints on an outreach item (``.../items/<id>/ai|versions``)."""
from __future__ import annotations

from django.shortcuts import get_object_or_404
from rest_framework import serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.growth_engine.core.permissions import IsGrowthStaff
from apps.growth_engine.core.throttles import GrowthBulkThrottle
from apps.growth_engine.leads.api_utils import validation_response
from apps.growth_engine.leads.services.editing import ValidationFailed
from apps.growth_engine.outreach.models import OutreachItem

from . import products
from .models import GeneratedMessage, KnowledgeItem
from .services import ai, kb, research, seed, versions, writer
from .tasks import enqueue

MAX_BULK = 30


class GrowthView(APIView):
    """ViewSet/APIِ «GrowthView»

    permission_classes = [IsGrowthStaff].
    """
    permission_classes = [IsGrowthStaff]


class KnowledgeInputSerializer(serializers.Serializer):
    """سریالایزرِ DRF «KnowledgeInputSerializer»: تبدیلِ مدل ⇄ JSON و اعتبارسنجی"""
    section = serializers.CharField(required=False, max_length=12)
    title = serializers.CharField(required=False, allow_blank=True, max_length=2000)
    body = serializers.CharField(required=False, allow_blank=True, max_length=20000)
    url = serializers.CharField(required=False, allow_blank=True, max_length=2000)
    note = serializers.CharField(required=False, allow_blank=True, max_length=2000)
    sort_order = serializers.IntegerField(required=False)
    is_active = serializers.BooleanField(required=False)
    product = serializers.ChoiceField(choices=products.keys(), required=False)


class WriteSerializer(serializers.Serializer):
    """سریالایزرِ DRF «WriteSerializer»: تبدیلِ مدل ⇄ JSON و اعتبارسنجی"""
    instructions = serializers.CharField(required=False, allow_blank=True, max_length=2000, default="")
    tone = serializers.ChoiceField(choices=[k for k in writer.TONES if k], required=False, allow_blank=True, default="")
    language = serializers.ChoiceField(choices=["fa", "en"], required=False, default="fa")

    def options(self) -> dict:
        """لحن و زبانِ خواسته‌شده، آمادهٔ ``versions.request_version``."""
        return {"tone": self.validated_data["tone"], "language": self.validated_data["language"]}


class BulkWriteSerializer(WriteSerializer):
    """سریالایزرِ DRF «BulkWriteSerializer»: تبدیلِ مدل ⇄ JSON و اعتبارسنجی"""
    item_ids = serializers.ListField(child=serializers.IntegerField(min_value=1), allow_empty=False, max_length=MAX_BULK)


class ApproveSerializer(serializers.Serializer):
    """سریالایزرِ DRF «ApproveSerializer»: تبدیلِ مدل ⇄ JSON و اعتبارسنجی"""
    acknowledge_warnings = serializers.BooleanField(required=False, default=False)


# --------------------------------------------------------------------------- knowledge


class KnowledgeListView(GrowthView):
    """نمای فهرست و افزودنِ موردِ دانش (محصول/پیام‌های آماده)."""
    # متدها: get, post.
    # مسیر: GET / POST /api/v1/growth/knowledge/.
    def get(self, request):
        """GET: فهرستِ موردهای دانش (با فیلترِ ?product)."""
        # مسیر: GET /api/v1/growth/knowledge/.
        # ورودی: request؛ خروجی: Response(…).
        return Response(kb.listing(request.query_params.get("product") or "nm"))

    def post(self, request):
        """POST: موردِ دانشِ تازه می‌سازد (KnowledgeInputSerializer)."""
        # مسیر: POST /api/v1/growth/knowledge/.
        # ورودی: request؛ خروجی: Response(…) | validation_response(…).
        serializer = KnowledgeInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            item = kb.create(serializer.validated_data, request.user, serializer.validated_data.get("product") or "nm")
        except ValidationFailed as exc:
            return validation_response(exc)
        return Response(kb.item_json(item), status=status.HTTP_201_CREATED)


class KnowledgeDetailView(GrowthView):
    """نمای ویرایش و حذفِ یک موردِ دانش."""
    # متدها: patch, delete.
    # مسیر: DELETE / PATCH /api/v1/growth/knowledge/<int:pk>/.
    def patch(self, request, pk):
        """PATCH: یک موردِ دانش را جزئی ویرایش می‌کند."""
        # مسیر: PATCH /api/v1/growth/knowledge/<int:pk>/.
        # ورودی: request, pk؛ خروجی: Response(…) | validation_response(…).
        item = get_object_or_404(KnowledgeItem, pk=pk)
        serializer = KnowledgeInputSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        try:
            item = kb.update(item, serializer.validated_data, request.user)
        except ValidationFailed as exc:
            return validation_response(exc)
        return Response(kb.item_json(item))

    def delete(self, request, pk):
        """DELETE: یک موردِ دانش را حذف می‌کند (۲۰۴)."""
        # مسیر: DELETE /api/v1/growth/knowledge/<int:pk>/.
        # ورودی: request, pk؛ خروجی: Response(…).
        # اثر جانبی: نوشتن در دیتابیس.
        get_object_or_404(KnowledgeItem, pk=pk).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class KnowledgeResetView(GrowthView):
    """نمای بازگرداندنِ یک موردِ دانش به متنِ پیش‌فرض."""
    # متدها: post.
    # مسیر: POST /api/v1/growth/knowledge/<int:pk>/reset/.
    def post(self, request, pk):
        """POST: موردِ دانش را به مقدارِ پیش‌فرضش برمی‌گرداند؛ اگر پیش‌فرض نداشته باشد خطا می‌دهد."""
        # مسیر: POST /api/v1/growth/knowledge/<int:pk>/reset/.
        # ورودی: request, pk؛ خروجی: validation_response(…) | Response(…).
        item = get_object_or_404(KnowledgeItem, pk=pk)
        try:
            return Response(kb.item_json(kb.reset_to_default(item, request.user)))
        except ValidationFailed as exc:
            return validation_response(exc)


class ProductsView(GrowthView):
    """GET - the products campaigns and knowledge can be about (key, label and the interface texts of each); the panel builds its pickers from this.

    نمای API: فهرستِ محصول‌های قابلِ معرفی با متن‌های رابطِ هر کدام (فقط کارکنانِ جذب مشتری)؛ پنل انتخابگرهایش را از همین می‌سازد و هیچ محصولی را ثابت نمی‌داند.
    """

    def get(self, request):
        """GET: فهرستِ محصول‌های قابلِ معرفی (کلید، برچسب و متن‌های رابط) — رابطِ کاربری هیچ محصولی را ثابت نمی‌داند."""
        # مسیر: GET /api/v1/growth/knowledge/products/.
        # ورودی: request؛ خروجی: Response({"products": [...]}).
        return Response({"products": products.public()})


class RestoreDefaultsView(GrowthView):
    """نمای API (فقط کارکنانِ جذب مشتری): موردهای دانش و قالب‌های پیش‌فرضِ حذف‌شده را برمی‌گرداند؛ هر چه ویرایش شده دست‌نخورده می‌ماند.

    POST - put back the default knowledge items and default templates that were deleted (nothing edited is touched)."""

    def post(self, request):
        """POST: موردهای دانش و قالب‌های پیش‌فرضِ حذف‌شده را برمی‌گرداند (چیزِ موجود را عوض
        نمی‌کند)؛ با product می‌شود محدودش کرد."""
        # مسیر: POST /api/v1/growth/knowledge/restore-defaults/.
        # ورودی: request؛ خروجی: Response(…).
        out = seed.restore_defaults()
        wants = (request.data.get("product") if hasattr(request.data, "get") else "") or request.query_params.get("product")
        if wants in products.keys() and wants != products.DEFAULT:
            out = {k: out[k] + v for k, v in seed.seed_product(wants).items()}
        return Response(out)


class WriterStatusView(GrowthView):
    """نمای API: وضعِ فعلیِ مسیرِ هوش مصنوعی برای نوشتنِ پیام‌ها (GET، با بیشترین تلاش).

    GET - what the AI routing looks like right now (best effort)."""

    def get(self, request):
        """GET: مسیریابیِ فعلیِ هوش مصنوعی برای نوشتنِ پیام (تلاشِ بهینه)."""
        # مسیر: GET /api/v1/growth/knowledge/writer-status/.
        # ورودی: request؛ خروجی: Response(…).
        return Response(ai.status())


# --------------------------------------------------------------------------- the writer on an item


def _item(pk: int, item_id: int) -> OutreachItem:
    """موردِ ارتباط‌گیری را در کمپینِ pk پیدا می‌کند؛ نبود ⇒ ۴۰۴.

    ورودی: pk, item_id؛ خروجی: OutreachItem.
    مدل‌ها ⇐ خواندن: OutreachItem.
    """
    return get_object_or_404(
        OutreachItem.objects.select_related("lead", "campaign", "campaign__template", "template"), pk=item_id, campaign_id=pk
    )


def _version(pk: int, item_id: int, vid: int) -> GeneratedMessage:
    """نسخهٔ vid را برای مورد پیدا می‌کند؛ نبود ⇒ ۴۰۴.

    ورودی: pk, item_id, vid؛ خروجی: GeneratedMessage.
    مدل‌ها ⇐ خواندن: GeneratedMessage.
    """
    return get_object_or_404(GeneratedMessage.objects.select_related("item", "created_by", "decided_by"), pk=vid, item_id=item_id, item__campaign_id=pk)


class WriteView(GrowthView):
    """نمای API: درخواستِ نسخهٔ تازهٔ پیامِ این مورد از هوش مصنوعی (POST ⇒ ۲۰۲؛ نسخه‌ها را دنبال کنید).

    POST - ask the AI for a new version of this item's message (202; poll the versions)."""

    def get_throttles(self):
        """دریافتِ «throttles»

        خروجی: مقدار.
        """
        return super().get_throttles() + [GrowthBulkThrottle()]

    def post(self, request, pk, item_id):
        """POST: از هوش مصنوعی نسخهٔ تازه‌ای از پیامِ این مورد می‌خواهد (۲۰۲)؛ نسخه‌ها را باید پایش کرد."""
        # مسیر: POST /api/v1/growth/outreach/campaigns/<int:pk>/items/<int:item_id>/ai/.
        # ورودی: request, pk, item_id؛ خروجی: Response(…) | validation_response(…).
        # فراخوانی می‌کند: _item.
        item = _item(pk, item_id)
        serializer = WriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            version, created = versions.request_version(item, request.user, serializer.validated_data["instructions"], **serializer.options())
        except ValidationFailed as exc:
            return validation_response(exc)
        if created:
            enqueue(version.pk)
        return Response({**versions.version_json(version, current_text=item.rendered_text), "created": created}, status=status.HTTP_202_ACCEPTED)


class BulkWriteView(GrowthView):
    """نمای API: درخواستِ نسخهٔ تازه برای چند مورد با هم (حداکثر ۳۰)؛ موردهایی که نوشته نمی‌شوند فهرست می‌شوند.

    POST {item_ids, instructions?} - ask for a version for several items (at most 30); items that cannot be written are listed."""

    def get_throttles(self):
        """دریافتِ «throttles»

        خروجی: مقدار.
        """
        return super().get_throttles() + [GrowthBulkThrottle()]

    def post(self, request, pk):
        """POST: برای چند مورد (item_ids، حداکثر ۳۰) یک‌جا نسخهٔ تازه می‌خواهد؛ instructions اختیاری است."""
        # مسیر: POST /api/v1/growth/outreach/campaigns/<int:pk>/ai-write/.
        # ورودی: request, pk؛ خروجی: Response(…).
        # مدل‌ها ⇐ خواندن: OutreachItem.
        serializer = BulkWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        started, refused = [], []
        for item in OutreachItem.objects.select_related("lead", "campaign", "campaign__template", "template").filter(campaign_id=pk, pk__in=data["item_ids"]):
            try:
                version, created = versions.request_version(item, request.user, data["instructions"], **serializer.options())
            except ValidationFailed as exc:
                refused.append({"item_id": item.pk, "text": exc.errors[0]["message"]})
                continue
            if created:
                enqueue(version.pk)
            started.append({"item_id": item.pk, "version_id": version.pk})
        return Response({"started": started, "refused": refused}, status=status.HTTP_202_ACCEPTED)


class VersionListView(GrowthView):
    """نمای فهرستِ نسخه‌های پیشنهادیِ یک مورد."""
    # متدها: get.
    # مسیر: GET /api/v1/growth/outreach/campaigns/<int:pk>/items/<int:item_id>/versions/.
    def get(self, request, pk, item_id):
        """GET: نسخه‌های پیشنهادیِ یک موردِ دانش (با سازنده و تصمیم‌گیرنده)."""
        # مسیر: GET /api/v1/growth/outreach/campaigns/<int:pk>/items/<int:item_id>/versions/.
        # ورودی: request, pk, item_id؛ خروجی: Response(…).
        # فراخوانی می‌کند: _item.
        item = _item(pk, item_id)
        rows = item.versions.select_related("created_by", "decided_by")
        return Response({"versions": [versions.version_json(v, current_text=item.rendered_text) for v in rows], "current_text": item.rendered_text, "current_subject": item.subject,
                         "research": research.as_json(research.current(item.lead))})


class VersionCompareView(GrowthView):
    """نمای API: تفاوتِ واژه‌به‌واژهٔ دو نسخه (a قدیم، b تازه؛ «current» یعنی متنِ فعلی).

    GET ?a=<version id | current>&b=<version id | current> - a word-level difference (old side ``a``, new side ``b``)."""

    def get(self, request, pk, item_id):
        """GET: تفاوتِ واژه‌به‌واژهٔ دو نسخه (?a و ?b: شناسهٔ نسخه یا current) را می‌دهد."""
        # مسیر: GET /api/v1/growth/outreach/campaigns/<int:pk>/items/<int:item_id>/versions/compare/.
        # ورودی: request, pk, item_id؛ خروجی: Response(…) | validation_response(…) | tuple(2).
        # خطا: ValidationFailed.
        # فراخوانی می‌کند: _item.
        item = _item(pk, item_id)

        def side(token: str) -> tuple[str, str]:
            """یک سوی مقایسه را (شناسهٔ نسخه یا current) به (متن، برچسب) تبدیل می‌کند.

            ورودی: token؛ خروجی: tuple[str, str].
            خطا: ValidationFailed.
            """
            if token in ("current", "", None):
                return "متنِ فعلیِ پیام", item.rendered_text
            if not str(token).isdigit():
                raise ValidationFailed([{"field": "compare", "code": "invalid", "message": "نسخه درست انتخاب نشده است."}])
            version = get_object_or_404(GeneratedMessage, pk=int(token), item=item)
            return f"نسخهٔ {version.version}", version.text

        try:
            (a_label, a_text), (b_label, b_text) = side(request.query_params.get("a", "current")), side(request.query_params.get("b", "current"))
        except ValidationFailed as exc:
            return validation_response(exc)
        return Response({"a": {"label": a_label, "text": a_text}, "b": {"label": b_label, "text": b_text}, "ops": versions.compare(a_text, b_text)})


class VersionApproveView(GrowthView):
    """نمای تأییدِ یک نسخهٔ پیشنهادی."""
    # متدها: post.
    # مسیر: POST
    # /api/v1/growth/outreach/campaigns/<int:pk>/items/<int:item_id>/versions/<int:vid>/approve/.
    def post(self, request, pk, item_id, vid):
        """POST: نسخه را تأیید می‌کند (ApproveSerializer) تا متنِ جاریِ مورد شود."""
        # مسیر: POST
        # /api/v1/growth/outreach/campaigns/<int:pk>/items/<int:item_id>/versions/<int:vid>/approve/.
        # ورودی: request, pk, item_id, vid؛ خروجی: Response(…) | validation_response(…).
        # فراخوانی می‌کند: _version, _item.
        version = _version(pk, item_id, vid)
        serializer = ApproveSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            versions.approve(version, request.user, acknowledge_warnings=serializer.validated_data["acknowledge_warnings"])
        except ValidationFailed as exc:
            return validation_response(exc)
        item = _item(pk, item_id)
        return Response({"version": versions.version_json(version, current_text=item.rendered_text), "item": {"id": item.pk, "status": item.status, "rendered_text": item.rendered_text, "subject": item.subject}})


class VersionRejectView(GrowthView):
    """نمای ردِ یک نسخهٔ پیشنهادی."""
    # متدها: post.
    # مسیر: POST
    # /api/v1/growth/outreach/campaigns/<int:pk>/items/<int:item_id>/versions/<int:vid>/reject/.
    def post(self, request, pk, item_id, vid):
        """POST: نسخه را رد می‌کند؛ نسخهٔ نامناسب ⇒ خطا."""
        # مسیر: POST
        # /api/v1/growth/outreach/campaigns/<int:pk>/items/<int:item_id>/versions/<int:vid>/reject/.
        # ورودی: request, pk, item_id, vid؛ خروجی: Response(…) | validation_response(…).
        # فراخوانی می‌کند: _version.
        version = _version(pk, item_id, vid)
        try:
            versions.reject(version, request.user)
        except ValidationFailed as exc:
            return validation_response(exc)
        return Response(versions.version_json(version))
