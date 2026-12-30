"""نقطه‌های API پرداخت: فهرستِ درگاه‌ها، شروعِ پرداخت، بازگشت از درگاه (callback؛ تنها نقطهٔ عمومی) و
تاریخچهٔ پرداخت. درستیِ callback با تأییدِ سمتِ سرور ثابت می‌شود نه با آنچه مرورگر می‌گوید.

Payment endpoints.

The callback is the only public one — the gateway sends the customer's browser
there, and it carries no authentication. That is fine, because it authenticates
nothing: it looks the payment up by the gateway's own token and then asks the
gateway whether it was paid. Knowing a token gets you nothing you did not
already do.
"""
from __future__ import annotations

import logging

from django.conf import settings
from django.shortcuts import get_object_or_404, redirect
from rest_framework import status
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.cms.models import SiteSettings
from apps.insight_hooks import events as insight_events
from apps.stores import access

from . import receipts
from .models import Plan, Subscription
from .payment_models import BillingEvent, Payment
from .payment_services import period_days, start_payment, verify_payment
from .payments import PaymentError, available_providers, default_provider_key
from .views import _owned_store

logger = logging.getLogger(__name__)


def _conf() -> dict:
    """تنظیماتِ پرداخت (`UPMARKET_PAYMENT`) را به‌صورت dict برمی‌گرداند."""
    return getattr(settings, "UPMARKET_PAYMENT", {})


class PaymentProviderListView(APIView):
    """What the customer can actually pay with right now."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        """درگاه‌های قابل‌استفاده و درگاهِ پیش‌فرض را فهرست می‌کند."""
        return Response(
            {
                "default": default_provider_key(),
                "providers": [
                    {"key": p.key, "label": p.label, "automatic": p.automatic}
                    for p in available_providers()
                ],
            }
        )


class PaymentStartView(APIView):
    """`POST /stores/{id}/payments/` — begin paying for a plan."""

    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        """پلنِ انتخاب‌شده (`plan` = slug) و درگاه (`provider`، پیش‌فرض درگاهِ پیش‌فرض) را می‌گیرد، با
        `start_payment` یک `Payment` می‌سازد و ۲۰۱ با شمارهٔ فاکتور، مبلغ، نشانیِ هدایت یا
        دستورالعملِ واریز برمی‌گرداند. خطاها: پلنِ ناموجود ۴۰۰، بدونِ درگاه ۵۰۳، خطای درگاه ۵۰۲.
        """
        store = _owned_store(request, pk)

        slug = str(request.data.get("plan") or "")
        plan = Plan.objects.filter(slug=slug, is_public=True).first()
        if plan is None:
            return Response(
                {"error": {"code": "unknown_plan", "message": "چنین پلنی وجود ندارد."}},
                status=status.HTTP_400_BAD_REQUEST,
            )

        provider_key = str(request.data.get("provider") or default_provider_key())
        if not provider_key:
            return Response(
                {"error": {"code": "no_provider",
                           "message": "پرداختِ آنلاین هنوز فعال نیست؛ برای خرید با پشتیبانی تماس بگیرید."}},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        callback = f"{_conf().get('CALLBACK_BASE', '').rstrip('/')}/api/v1/payments/callback/"

        try:
            payment, redirect_url = start_payment(
                store=store, plan=plan, provider_key=provider_key,
                callback_url=callback, actor=request.user,
            )
        except PaymentError as exc:
            return Response(
                {"error": {"code": "gateway_error", "message": str(exc)}},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        insight_events.checkout_started(request, store, plan, payment)  # «شروع پرداخت» در کنترل بازدید

        return Response(
            {
                "invoice_number": payment.invoice_number,
                "amount_toman": payment.amount_toman,
                "provider": payment.provider,
                "redirect_url": redirect_url,
                # Manual transfer has no redirect; the panel shows these
                # instructions and waits for a receipt instead.
                "instructions": payment.gateway_response.get("account_info", ""),
                "payment_id": payment.pk,
            },
            status=status.HTTP_201_CREATED,
        )


class PaymentCallbackView(APIView):
    """Where the gateway returns the customer's browser.

    Accepts both GET (every Iranian gateway redirects) and POST (some also
    send a server-side notification). Both paths do the same thing: verify
    with the gateway, then send the person somewhere readable.
    """

    permission_classes = [AllowAny]
    authentication_classes: list = []

    def get(self, request):
        """بازگشتِ مرورگر از درگاه (پارامترها در query) ⇒ `_handle`."""
        return self._handle(request.query_params)

    def post(self, request):
        """همانندِ GET برای درگاه‌هایی که POST می‌کنند ⇒ `_handle`."""
        return self._handle(request.data)

    def _handle(self, data):
        """توکن را از پارامترها می‌خواند، پرداخت را سمتِ سرور تأیید و در صورتِ موفقیت اشتراک را فعال
        می‌کند؛ سپس کاربر را به پنل با `?payment=ok|failed|error|missing` هدایت می‌کند.
        """
        # Gateways disagree on the parameter name; accept the common ones.
        token = (
            data.get("Authority")
            or data.get("authority")
            or data.get("token")
            or data.get("trackId")
            or ""
        )
        panel = _conf().get("PANEL_URL", "").rstrip("/")

        if not token:
            return redirect(f"{panel}/?payment=missing")

        try:
            payment = verify_payment(token=str(token))
        except PaymentError as exc:
            logger.warning("Payment callback failed for %s: %s", token, exc)
            return redirect(f"{panel}/?payment=error")

        outcome = "ok" if payment.status == Payment.Status.PAID else "failed"
        store_id = payment.store_id
        return redirect(
            f"{panel}/stores/{store_id}/plan?payment={outcome}"
            f"&invoice={payment.invoice_number}"
        )


class PaymentHistoryView(APIView):
    """Invoices and billing history for one store."""

    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        """۵۰ پرداختِ آخر و ۵۰ رویدادِ مالیِ آخرِ فروشگاه (فقط خواندن؛ دسترسیِ BILLING)."""
        store = _owned_store(request, pk, write=False)
        payments = Payment.objects.filter(store=store).select_related("plan")[:50]
        events = BillingEvent.objects.filter(store=store)[:50]
        sub = Subscription.objects.filter(store=store).select_related("plan").first()

        return Response(
            {
                "subscription": (
                    {
                        "plan": sub.plan.name,
                        "status": sub.status,
                        "status_display": sub.get_status_display(),
                        "period_end": sub.period_end,
                        "days_left": sub.days_left,
                        "in_grace": sub.in_grace,
                        "is_usable": sub.is_usable,
                    }
                    if sub
                    else None
                ),
                "payments": [
                    {
                        "id": p.pk,
                        "review_state": receipts.review_state(p)[0],
                        "review_label": receipts.review_state(p)[1],
                        "reject_reason": p.error if receipts.review_state(p)[0] == "rejected" else "",
                        "has_receipt": bool(p.receipt),
                        "tracking_number": p.tracking_number,
                        "instructions": p.gateway_response.get("account_info", "") if p.provider == "manual" else "",
                        "invoice_number": p.invoice_number,
                        "amount_toman": p.amount_toman,
                        "plan": p.plan.name,
                        "provider": p.provider,
                        "status": p.status,
                        "status_display": p.get_status_display(),
                        "reference": p.reference,
                        "paid_at": p.paid_at,
                        "created_at": p.created_at,
                    }
                    for p in payments
                ],
                "events": [
                    {
                        "kind": e.kind,
                        "kind_display": e.get_kind_display(),
                        "summary": e.summary,
                        "at": e.created_at,
                    }
                    for e in events
                ],
            }
        )


class PaymentReceiptView(APIView):
    """`/stores/{id}/payments/{pid}/receipt/`: فرستادن (مالک) و دیدنِ رسیدِ واریز (اعضای مالی و کارکنان)."""

    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]

    def get(self, request, pk, payment_id):
        """خودِ فایلِ رسید؛ برای دیگران مثلِ نبودنِ فروشگاه ۴۰۴."""
        if not request.user.is_staff:
            _owned_store(request, pk, write=False)
        return receipts.file_response(get_object_or_404(Payment, pk=payment_id, store_id=pk))

    def post(self, request, pk, payment_id):
        """`receipt` (فایل) و `tracking_number` را می‌گیرد و پرداخت را «در حالِ بررسی» می‌کند."""
        store = _owned_store(request, pk)
        payment = get_object_or_404(Payment, pk=payment_id, store=store)
        try:
            payment = receipts.submit(
                payment, upload=request.FILES.get("receipt"),
                tracking_number=request.data.get("tracking_number", ""), actor=request.user,
            )
        except receipts.ReceiptError as exc:
            return Response(
                {"error": {"code": "bad_receipt", "message": str(exc)}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        key, label = receipts.review_state(payment)
        return Response({"id": payment.pk, "review_state": key, "review_label": label})


class InvoiceView(APIView):
    """`/stores/{id}/invoices/{number}/`: همهٔ چیزی که برگهٔ فاکتورِ چاپی لازم دارد."""

    permission_classes = [IsAuthenticated]

    def get(self, request, pk, number):
        """فاکتورِ یک پرداخت؛ مبلغ همان مبلغِ روزِ خرید است."""
        if request.user.is_staff:
            store_id = pk
        else:
            store_id = _owned_store(request, pk, write=False).pk
        payment = get_object_or_404(
            Payment.objects.select_related("plan", "store"), store_id=store_id, invoice_number=number,
        )
        site = SiteSettings.load()
        owner = payment.store.owner
        key, label = receipts.review_state(payment)
        return Response({
            "invoice_number": payment.invoice_number,
            "paid": payment.status == Payment.Status.PAID,
            "status_label": label,
            "created_at": payment.created_at,
            "paid_at": payment.paid_at,
            "reference": payment.reference,
            "plan": payment.plan.name,
            "amount_toman": payment.amount_toman,
            "period_days": period_days(),
            "buyer": {"store": payment.store.name, "name": owner.get_full_name() or owner.username, "email": owner.email},
            "seller": {
                "name": "NMarketing", "info": _conf().get("INVOICE_SELLER_INFO", ""),
                "address": site.address, "phone": site.phone, "email": site.email,
            },
        })
