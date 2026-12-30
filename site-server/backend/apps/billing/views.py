"""API پلن و مصرف برای رسمِ نمودارهای پنل: فهرستِ پلن‌ها، مصرفِ فروشگاه، اشتراک، تاریخچهٔ مصرف و
بازگشتِ اعتبارِ یک مصرفِ ناخوب (`UsageQualityView`).

Plans and usage over the API — what the panel needs to draw its meters.
"""
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.insight_hooks import events as insight_events
from apps.stores.models import Store

from . import credits, services
from .models import Plan, Subscription, Usage
from .serializers import PlanSerializer, SubscriptionSerializer, UsageSerializer
from apps.stores import access


class PlanListView(APIView):
    """Public — the pricing page reads this, logged in or not."""

    permission_classes = [AllowAny]

    def get(self, request):
        """پلن‌های عمومی (`is_public`) را به ترتیبِ نمایش و قیمت برمی‌گرداند."""
        plans = Plan.objects.filter(is_public=True).order_by("sort_order", "price_toman")
        return Response(PlanSerializer(plans, many=True).data)


def _owned_store(request, pk, *, write: bool = True) -> Store:
    """The store, if this user may reach its billing.

    `write=False` is for READING: `access.READ` lets a «مدیر» (ADMIN) see billing
    while `access.WRITE` keeps choosing a plan, paying and rejecting an output
    for the owner. Without this flag every read — the sidebar meter asks on
    every page — went through the write table and answered 403 to the admin.
    """
    return access.get_store(request.user, pk, access.BILLING, write=write)


class StoreUsageView(APIView):
    """Live quota state for one store: plan, period and every meter."""

    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        """خلاصهٔ مصرف/سهمیهٔ فروشگاه (`services.snapshot`) به‌علاوهٔ اینکه کاربر می‌تواند دکمه‌های پلن
        را ببیند یا فقط یادداشتِ فقط‌خواندنی. دسترسی: BILLING (خواندن).
        """
        store = _owned_store(request, pk, write=False)
        data = dict(services.snapshot(store))
        # tells the plan page whether to draw the buttons or the read-only note
        data["can_manage"] = access.can(request.user, store, access.BILLING)
        return Response(data)


class StoreSubscriptionView(APIView):
    """Read the subscription, or switch plan."""

    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        """اشتراکِ فروشگاه یا `null` اگر ندارد."""
        store = _owned_store(request, pk, write=False)
        sub = Subscription.objects.filter(store=store).select_related("plan").first()
        if sub is None:
            return Response(None)
        return Response(SubscriptionSerializer(sub).data)

    def post(self, request, pk):
        """انتخابِ پلن. پلنِ پولی فقط «خواسته‌شده» ثبت می‌شود و دورهٔ آزمایشی یا اشتراکِ فعلی دست
        نمی‌خورد؛ فعال‌سازی فقط کارِ پرداخت است.
        """
        store = _owned_store(request, pk)
        slug = str(request.data.get("plan") or "")
        plan = Plan.objects.filter(slug=slug, is_public=True).first()
        if plan is None:
            return Response(
                {"error": {"code": "unknown_plan", "message": "چنین پلنی وجود ندارد."}},
                status=status.HTTP_400_BAD_REQUEST,
            )

        sub = services.current_subscription(store)
        if sub is None:
            return Response(
                {"error": {"code": "no_subscription", "message": "برای این پلن، از دکمهٔ پرداخت استفاده کنید."}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if sub.complimentary:
            return Response(
                {"error": {"code": "complimentary", "message": "این فروشگاه دسترسیِ همیشگی دارد و نیازی به انتخابِ پلن نیست."}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if plan.price_toman == 0:
            sub.plan, sub.status, sub.wanted_plan = plan, Subscription.Status.ACTIVE, None
        else:
            # the quota gate cannot be opened by simply picking an expensive package
            paying_for_it = sub.plan_id == plan.pk and sub.status == Subscription.Status.ACTIVE
            sub.wanted_plan = None if paying_for_it else plan
        sub.save(update_fields=["plan", "status", "wanted_plan", "updated_at"])
        insight_events.plan_selected(request, store, plan)  # «افزودن به سبد» در کنترل بازدید (فقط پلنِ پولی)
        return Response(SubscriptionSerializer(sub).data)


class StoreUsageHistoryView(APIView):
    """GET تاریخچهٔ مصرفِ فروشگاه (۱۰۰ ردیفِ آخر)؛ نیازمندِ ورود."""

    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        """۱۰۰ ردیفِ آخرِ مصرف (`Usage`) فروشگاه."""
        store = _owned_store(request, pk, write=False)
        rows = Usage.objects.filter(store=store).select_related("job")[:100]
        return Response(UsageSerializer(rows, many=True).data)


class UsageQualityView(APIView):
    """"This output is not good" — the store's half of the quality guarantee.

    POST returns the credit for one generation and reports where the chain now
    stands against the guarantee, so the panel can say "one attempt left" or
    "the next one is free" instead of leaving the owner to count.
    """

    permission_classes = [IsAuthenticated]

    def post(self, request, pk, usage_id):
        """«این خروجی خوب نبود»: اعتبارِ یک تولید را برمی‌گرداند (`credits.refund` با دلیل، حداکثر ۲۰۰
        نویسه) و وضعیتِ ضمانت و مصرفِ تازه را می‌دهد؛ اگر قابل‌بازگشت نبود ۴۰۹. دسترسی: عضوِ فروشگاه
        با حقِ نوشتن.
        """
        store = _owned_store(request, pk)
        row = get_object_or_404(Usage, pk=usage_id, store=store)

        try:
            refunded = credits.refund(
                row,
                reason=str(request.data.get("reason", ""))[:200],
                source=credits.CUSTOMER,
                actor=request.user,
            )
        except credits.NotRefundable as exc:
            return Response(
                {"error": {"code": "not_refundable", "message": str(exc)}},
                status=status.HTTP_409_CONFLICT,
            )

        return Response({
            "usage": UsageSerializer(refunded).data,
            "guarantee": credits.guarantee_status(refunded),
            "snapshot": services.snapshot(store),
        })
