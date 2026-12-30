"""viewهای اصلیِ مشتری: چتِ عمومیِ فروشگاه، فهرستِ گفتگو/پیام/سفارش/تیکت، رسیدِ پرداخت و تصمیمِ
سفارش.

شامل: کلاس‌ها: ChatView, ConversationListView, MessageListView, HandoffView, OrderListView,
OrderReceiptView, OrderDecisionView, TicketListView (+3)؛ توابع: _owned_store, _owned_order.
استفاده‌کننده‌ها: customers/urls.py.
"""
from django.conf import settings
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import generics, status
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.billing import guards as billing_guards
from apps.products.pricing import product_is_inquiry
from apps.stores.models import Store
from services.ai.gateway import PolicyBlocked
from services.ai.ollama import OllamaError

from . import ai_retry, links, stock
from .agent import OPEN_ORDER_STATES, open_orders_payload
from .turn import answer
from .models import (
    Conversation,
    Customer,
    Message,
    Notification,
    Order,
    PaymentReceipt,
    SupportTicket,
    notify,
)
from .serializers import (
    ConversationSerializer,
    MessageSerializer,
    NotificationSerializer,
    OrderSerializer,
    SupportTicketSerializer,
)
from apps.stores import access


def product_card(p, request) -> dict:
    """کارتِ محصول کنارِ پاسخِ چت: {id, name, price, price_inquiry, currency, stock_quantity, image}.

    محصولِ «استعلام قیمت» (قیمتِ صفر + یادداشتِ «استعلام»؛ `apps.products.pricing`) `price=None`، `stock_quantity=None` و `price_inquiry=True` می‌گیرد
    تا پنل «۰ تومان» و «موجودی ۰» ننویسد؛ محصولِ عادی همان قیمتِ متنی و موجودیِ قابل‌فروش را دارد و `price_inquiry=False` است.
    ورودی: Product و request (برای نشانیِ مطلقِ تصویر)؛ خروجی: dict.
    """
    inquiry = product_is_inquiry(p)
    first_image = p.images.first()
    return {
        "id": p.id,
        "name": p.name,
        "price": None if inquiry else str(p.price),
        "price_inquiry": inquiry,
        "currency": p.currency,
        # Sellable, like the catalogue the agent was given — the card
        # next to the reply must not say 3 left when 3 are promised.
        "stock_quantity": None if inquiry else p.available_quantity,
        "image": request.build_absolute_uri(first_image.image.url) if first_image else None,
    }


def _owned_store(request, store_id) -> Store:
    """ذخیرهٔ «owned»

    ورودی: request, store_id؛ خروجی: Store.
    """
    return access.get_store(request.user, store_id, access.CONVERSATIONS)


class ChatView(APIView):
    """چتِ مشتری با فروشگاه: یک نوبتِ عاملِ فروش که به دادهٔ واقعیِ فروشگاه گره خورده (همگام؛ پاسخِ AI + اثرهای اعتبارسنجی‌شده).

    POST /api/v1/stores/{store_id}/chat/ — one grounded sales-agent turn.

    Body: {"message": "...", "conversation_id"?: int, "customer_name"?: "..."}
    Runs synchronously (an LLM chat turn); returns the AI reply plus any
    validated side effects (order created, escalation).
    """

    def post(self, request, store_id):
        """نقطهٔ ورودیِ چتِ مشتری: پیام را می‌گیرد، Customer/Conversation/Message می‌سازد، عاملِ فروش (هوش
        مصنوعی) را صدا می‌زند و پاسخ را برمی‌گرداند.
        """
        # مسیر: POST /api/v1/stores/<int:store_id>/chat/.
        # ورودی: request, store_id؛ خروجی: Response(…).
        # مدل‌ها ⇐ نوشتن: Message، Customer، Conversation.
        # اثر جانبی: نوشتن در دیتابیس.
        # فراخوانی می‌کند: _owned_store.
        store = _owned_store(request, store_id)
        text = str(request.data.get("message", "") or "").strip()
        if not text:
            return Response(
                {"error": {"code": "empty_message", "message": "Field 'message' is required."}},
                status=status.HTTP_400_BAD_REQUEST,
            )

        denied = billing_guards.require_feature(store, "sales_agent", request.user)
        if denied:
            return denied

        conversation_id = request.data.get("conversation_id")
        if conversation_id:
            conversation = get_object_or_404(
                Conversation.objects.filter(store=store), pk=conversation_id
            )
        else:
            customer = Customer.objects.create(
                store=store,
                name=str(request.data.get("customer_name", "") or "مشتری آزمایشی"),
                channel="web-test",
            )
            conversation = Conversation.objects.create(store=store, customer=customer)

        Message.objects.create(
            conversation=conversation, role=Message.Role.CUSTOMER, text=text
        )

        # The inbox sorts by longest-waiting, measured from when the CUSTOMER
        # last wrote. Without this stamp that ordering is meaningless and the
        # person waiting since morning sits below the one we just answered.
        from django.utils import timezone

        conversation.last_customer_at = timezone.now()
        conversation.save(update_fields=["last_customer_at", "updated_at"])
        if conversation.state != Conversation.State.AI:
            conversation.save(update_fields=["updated_at"])
            return Response(
                {
                    "conversation_id": conversation.id,
                    "state": conversation.state,
                    "message": None,
                    "note": "این گفتگو در حالت پاسخ‌گویی انسانی است؛ AI پاسخ نمی‌دهد.",
                }
            )

        try:
            # The recording, the notifications and the escalation live in
            # `turn.answer` so the webhook path cannot drift from this one.
            turn = answer(conversation, text)
            result = turn.result
        except PolicyBlocked as exc:
            # Not an outage: the shop's own data policy forbids the only
            # provider that could answer. Saying "AI unavailable" here would
            # send the owner hunting a fault that does not exist.
            ai_retry.mark_failed(conversation, exc)
            notify(
                store,
                Notification.Type.AI_ERROR,
                "سیاست داده‌ی فروشگاه جلوی پاسخ AI را گرفت",
                body=f"گفتگو #{conversation.id}: {exc}",
                # «سیاست داده» is where it is explained and changed — the
                # webhook path always linked there; this one linked to a
                # `/settings` route that does not exist (a blank page).
                link=links.data_policy_link(store.id),
                context={"conversation_id": conversation.id, "policy": True},
            )
            return Response(
                {
                    "error": {
                        "code": "ai_policy_blocked",
                        "message": str(exc),
                    },
                    "conversation_id": conversation.id,
                },
                status=status.HTTP_409_CONFLICT,
            )
        except OllamaError as exc:
            # the one moment the AI can do nothing — tell the owner immediately,
            # and remember it on the thread so the inbox counts this customer
            # as waiting and the AI is asked again when it is back.
            ai_retry.mark_failed(conversation, exc)
            notify(
                store,
                Notification.Type.AI_ERROR,
                "AI پاسخ نداد — مشتری منتظر است",
                body=f"گفتگو #{conversation.id}: {ai_retry.failure_reason(exc)}",
                link=links.conversation_link(conversation),
                context={"conversation_id": conversation.id},
            )
            return Response(
                {
                    "error": {
                        "code": "ai_unavailable",
                        # این‌جا چتِ آزمایشیِ پنل است: صاحبِ فروشگاه باید بداند مشتریِ واقعی همین الان چه می‌بیند
                        "message": ("پاسخ AI در دسترس نیست: " + (str(exc) if request.user.is_staff else ai_retry.failure_reason(exc))
                                    + f" مشتریِ واقعی در این حالت این پیام را می‌گیرد: «{ai_retry.ACK_TEXT}»"
                                    + (" و هر وقت هوش مصنوعی برگردد جوابش خودکار فرستاده می‌شود." if request.user.is_staff else "")),
                    },
                    "conversation_id": conversation.id,
                },
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        ai_message = turn.message

        products = store.products.filter(id__in=result["product_ids"]).prefetch_related("images")
        product_cards = [product_card(p, request) for p in products]

        return Response(
            {
                "conversation_id": conversation.id,
                "state": conversation.state,
                "message": MessageSerializer(ai_message).data,
                "action": result["action"],
                "products": product_cards,
                "order": OrderSerializer(result["order"]).data if result["order"] else None,
                "order_error": result["order_error"],
                "payment_request": result.get("payment_request"),
                "ticket": SupportTicketSerializer(result["ticket"]).data
                if result.get("ticket")
                else None,
                # orders of this conversation the customer can still pay for —
                # drives the receipt-upload button in the chat UI
                "open_orders": open_orders_payload(conversation),
                # «جواب از: لوکال (qwq:32b)» / «متیس (پشتیبان)» — کدام مسیرِ هوش مصنوعی این پاسخ را داد
                "answer": result["ai_request"].answer_info() if result.get("ai_request") is not None else None,
            }
        )


class ConversationListView(generics.ListAPIView):
    """فهرستِ گفتگوهای یک فروشگاه."""
    # متدها: get_queryset.
    # مسیر: GET /api/v1/stores/<int:store_id>/conversations/.
    # serializer_class = ConversationSerializer.
    serializer_class = ConversationSerializer

    def get_queryset(self):
        """تعیینِ queryset (فیلتر دسترسی/جست‌وجو) برای این view

        خروجی: Conversation.objects.filter(…).
        مدل‌ها ⇐ خواندن: Conversation.
        فراخوانی می‌کند: _owned_store.
        """
        store = _owned_store(self.request, self.kwargs["store_id"])
        return Conversation.objects.filter(store=store)


class MessageListView(generics.ListAPIView):
    """فهرستِ پیام‌های یک گفتگو."""
    # متدها: get_queryset.
    # مسیر: GET /api/v1/conversations/<int:pk>/messages/.
    # serializer_class = MessageSerializer.
    serializer_class = MessageSerializer
    pagination_class = None

    def get_queryset(self):
        """تعیینِ queryset (فیلتر دسترسی/جست‌وجو) برای این view

        خروجی: مقدار.
        مدل‌ها ⇐ خواندن: Conversation.
        """
        conversation = get_object_or_404(
            Conversation.objects.filter(store__in=access.stores_for(self.request.user)), pk=self.kwargs["pk"]
        )
        return conversation.messages.all()[:500]


class HandoffView(APIView):
    """تحویلِ گفتگو میانِ هوش مصنوعی و آدم.

    POST /api/v1/conversations/{id}/handoff/ {"state": "HUMAN"|"AI"|"RESOLVED"}"""

    def post(self, request, pk):
        """تحویلِ گفتگو از هوش مصنوعی به آدم یا برعکس (تغییرِ state گفتگو)."""
        # مسیر: POST /api/v1/conversations/<int:pk>/handoff/.
        # ورودی: request, pk؛ خروجی: Response(…).
        # مدل‌ها ⇐ خواندن: Conversation.
        # اثر جانبی: نوشتن در دیتابیس.
        conversation = get_object_or_404(
            Conversation.objects.filter(store__in=access.stores_for(request.user)), pk=pk
        )
        new_state = str(request.data.get("state", "") or "").upper()
        allowed = {
            Conversation.State.AI,
            Conversation.State.HUMAN,
            Conversation.State.RESOLVED,
        }
        if new_state not in allowed:
            return Response(
                {"error": {"code": "invalid_state", "message": f"state must be one of {sorted(allowed)}"}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        conversation.state = new_state
        fields = ["state", "updated_at"]
        if new_state != Conversation.State.AI:
            # A person (or «closed») now owns the thread: the AI no longer
            # owes it an answer, so it must not stay «AI جواب نداد».
            ai_retry.clear_failed(conversation)
            fields += ai_retry.CLEAR_FIELDS
        conversation.save(update_fields=fields)
        return Response(ConversationSerializer(conversation).data)


class OrderListView(generics.ListAPIView):
    """فهرستِ سفارش‌های یک فروشگاه."""
    # متدها: get_queryset.
    # مسیر: GET /api/v1/stores/<int:store_id>/orders/.
    # serializer_class = OrderSerializer.
    serializer_class = OrderSerializer

    def get_queryset(self):
        """تعیینِ queryset (فیلتر دسترسی/جست‌وجو) برای این view

        خروجی: qs.
        مدل‌ها ⇐ خواندن: Order.
        فراخوانی می‌کند: _owned_store.
        """
        store = _owned_store(self.request, self.kwargs["store_id"])
        qs = Order.objects.filter(store=store).prefetch_related("items__product", "receipts")
        order_status = self.request.query_params.get("status")
        if order_status:
            qs = qs.filter(status=str(order_status).upper())
        return qs


def _owned_order(request, pk) -> Order:
    """سفارشِ pk را فقط اگر مالِ کاربرِ درخواست‌دهنده باشد برمی‌گرداند؛ وگرنه ۴۰۴.

    ورودی: request, pk؛ خروجی: Order.
    مدل‌ها ⇐ خواندن: Order.
    """
    return get_object_or_404(
        Order.objects.filter(store__in=access.stores_for(request.user)).select_related("store"), pk=pk
    )


class OrderReceiptView(APIView):
    """ارسالِ رسیدِ پرداخت توسطِ مشتری؛ سفارش پس از آن منتظرِ تأییدِ آدم می‌ماند (هرگز هوش مصنوعی).

    POST /api/v1/orders/{id}/receipt/ — the customer sends a payment receipt
    image in the chat; the order then waits for HUMAN approval (never AI)."""

    parser_classes = [MultiPartParser, FormParser]

    def post(self, request, pk):
        """ثبتِ رسیدِ پرداختِ یک سفارش (تصویر/مبلغ) و تحلیلِ آن؛ سفارش را برای تأیید آماده می‌کند."""
        # مسیر: POST /api/v1/orders/<int:pk>/receipt/.
        # ورودی: request, pk؛ خروجی: Response(…).
        # مدل‌ها ⇐ نوشتن: PaymentReceipt.
        # اثر جانبی: نوشتن در دیتابیس.
        # فراخوانی می‌کند: _owned_order.
        order = _owned_order(request, pk)
        if order.status not in {
            Order.Status.DRAFT,
            Order.Status.AWAITING_RECEIPT,
            Order.Status.AWAITING_APPROVAL,
        }:
            return Response(
                {
                    "error": {
                        "code": "invalid_state",
                        "message": f"برای سفارش در وضعیت «{order.status}» رسید پذیرفته نمی‌شود.",
                    }
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        upload = request.FILES.get("image")
        if upload is None:
            return Response(
                {"error": {"code": "missing_file", "message": "Field 'image' (file) is required."}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if upload.size > settings.MAX_UPLOAD_MB * 1024 * 1024:
            return Response(
                {
                    "error": {
                        "code": "file_too_large",
                        "message": f"حداکثر حجم مجاز {settings.MAX_UPLOAD_MB} مگابایت است.",
                    }
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        allowed_types = {"image/jpeg", "image/png", "image/webp"}
        if (upload.content_type or "") not in allowed_types:
            return Response(
                {"error": {"code": "invalid_type", "message": "فقط تصویر JPEG/PNG/WebP مجاز است."}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        from PIL import Image as PILImage

        try:
            PILImage.open(upload).verify()
            upload.seek(0)
        except Exception:
            return Response(
                {"error": {"code": "invalid_type", "message": "فایل تصویر معتبر نیست."}},
                status=status.HTTP_400_BAD_REQUEST,
            )

        receipt = PaymentReceipt.objects.create(
            order=order, image=upload, note=str(request.data.get("note", "") or "")[:300]
        )
        order.status = Order.Status.AWAITING_APPROVAL
        order.save(update_fields=["status", "updated_at"])
        notify(
            order.store,
            Notification.Type.RECEIPT,
            f"رسید پرداخت برای سفارش #{order.id} رسید",
            body=f"مبلغ سفارش: {order.total} — منتظر بررسی و تأیید شماست.",
            link=links.receipts_link(order.store_id),
            context={"order_id": order.id, "receipt_id": receipt.id},
        )
        return Response(OrderSerializer(order).data, status=status.HTTP_201_CREATED)


class OrderDecisionView(APIView):
    """تصمیمِ آدم دربارهٔ سفارش: تأیید، ردِ رسید یا پرداخت در محل.

    Human decision on an order:
    POST /api/v1/orders/{id}/confirm/ — approve latest receipt + CONFIRMED
    POST /api/v1/orders/{id}/reject/  — reject latest receipt → AWAITING_RECEIPT
    POST /api/v1/orders/{id}/cod/     — pay on delivery, no receipt expected
    POST /api/v1/orders/{id}/cancel/  — CANCELLED

    "Confirm" means *the money is in*. It used to be allowed on any order that
    was not already cancelled, so a draft nobody had paid a rial for could be
    booked as revenue with one click — and since that was also the only way to
    close a pay-on-delivery sale, owners had to do it. Both needs are real, so
    they now have separate buttons: `confirm` requires a receipt waiting (or
    an order already marked pay-on-delivery), and `cod` is the deliberate
    "there will be no receipt".
    """

    def post(self, request, pk, decision):
        """تصمیمِ مالک دربارهٔ سفارش (تأیید/رد/…)؛ وضعیتِ سفارش را تغییر می‌دهد."""
        # مسیر: POST /api/v1/orders/<int:pk>/confirm/ ؛ POST /api/v1/orders/<int:pk>/reject/ (+2).
        # ورودی: request, pk, decision؛ خروجی: Response(…).
        # اثر جانبی: نوشتن در دیتابیس.
        # فراخوانی می‌کند: _owned_order.
        order = _owned_order(request, pk)
        note = str(request.data.get("note", "") or "")[:300]
        latest_receipt = order.receipts.filter(status=PaymentReceipt.Status.PENDING).first()
        extra_fields: list[str] = []

        if decision == "confirm":
            if order.status == Order.Status.CANCELLED:
                return Response(
                    {"error": {"code": "invalid_state", "message": "سفارش لغوشده قابل تأیید نیست."}},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if order.status == Order.Status.CONFIRMED:
                return Response(OrderSerializer(order).data)
            if latest_receipt is None and order.status != Order.Status.CASH_ON_DELIVERY:
                return Response(
                    {
                        "error": {
                            "code": "no_receipt",
                            "message": (
                                "رسیدی برای این سفارش نرسیده. تا وقتی مشتری رسید نفرستاده "
                                "تأیید یعنی ثبت پولی که نگرفته‌اید؛ اگر قرار است پول را موقع "
                                "تحویل بگیرید، «پرداخت در محل» را بزنید."
                            ),
                        }
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if latest_receipt is not None:
                latest_receipt.status = PaymentReceipt.Status.APPROVED
                latest_receipt.review_note = note
                latest_receipt.reviewed_at = timezone.now()
                latest_receipt.save()
            order.status = Order.Status.CONFIRMED
            order.confirmed_at = timezone.now()
            extra_fields = ["confirmed_at"]
        elif decision == "cod":
            if order.status in (Order.Status.CONFIRMED, Order.Status.CANCELLED):
                return Response(
                    {
                        "error": {
                            "code": "invalid_state",
                            "message": "این سفارش بسته شده و دیگر نمی‌شود نوعش را عوض کرد.",
                        }
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )
            order.status = Order.Status.CASH_ON_DELIVERY
            # The goods are going out of the door: hold them like a paid one.
            stock.reserve(order)
        elif decision == "reject":
            if latest_receipt is None:
                return Response(
                    {
                        "error": {
                            "code": "no_receipt",
                            "message": "رسید در انتظاری برای رد کردن وجود ندارد.",
                        }
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )
            latest_receipt.status = PaymentReceipt.Status.REJECTED
            latest_receipt.review_note = note
            latest_receipt.reviewed_at = timezone.now()
            latest_receipt.save()
            order.status = Order.Status.AWAITING_RECEIPT
        elif decision == "cancel":
            if order.status == Order.Status.CONFIRMED:
                return Response(
                    {
                        "error": {
                            "code": "invalid_state",
                            "message": "سفارش تأییدشده را نمی‌توان لغو کرد.",
                        }
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )
            order.status = Order.Status.CANCELLED
        else:  # pragma: no cover - routed decisions only
            return Response(status=status.HTTP_404_NOT_FOUND)

        order.save(update_fields=["status", "updated_at", *extra_fields])
        # After the status is saved, so a failure here cannot leave the order
        # confirmed in the customer's eyes and unsold in the warehouse's.
        if order.status == Order.Status.CONFIRMED:
            stock.apply(order)
        elif order.status == Order.Status.CANCELLED:
            stock.release(order)
        return Response(OrderSerializer(order).data)


class TicketListView(generics.ListAPIView):
    """فهرستِ تیکت‌های پشتیبانیِ یک فروشگاه."""
    # متدها: get_queryset.
    # مسیر: GET /api/v1/stores/<int:store_id>/tickets/.
    # serializer_class = SupportTicketSerializer.
    serializer_class = SupportTicketSerializer

    def get_queryset(self):
        """تعیینِ queryset (فیلتر دسترسی/جست‌وجو) برای این view

        خروجی: qs.
        مدل‌ها ⇐ خواندن: SupportTicket.
        فراخوانی می‌کند: _owned_store.
        """
        store = _owned_store(self.request, self.kwargs["store_id"])
        qs = SupportTicket.objects.filter(store=store).select_related("customer")
        ticket_status = self.request.query_params.get("status")
        if ticket_status:
            qs = qs.filter(status=str(ticket_status).upper())
        return qs


class TicketResolveView(APIView):
    """حل‌شدنِ تیکتِ پشتیبانی.

    POST /api/v1/tickets/{id}/resolve/ {"note"?: "..."}"""

    def post(self, request, pk):
        """POST: تیکتِ پشتیبانی را «حل‌شده» می‌کند و یادداشتِ اختیاریِ note را در resolution_note می‌گذارد."""
        # مسیر: POST /api/v1/tickets/<int:pk>/resolve/.
        # ورودی: request, pk؛ خروجی: Response(…).
        # مدل‌ها ⇐ خواندن: SupportTicket.
        # اثر جانبی: نوشتن در دیتابیس.
        ticket = get_object_or_404(SupportTicket.objects.filter(store__in=access.stores_for(request.user)), pk=pk)
        ticket.status = SupportTicket.Status.RESOLVED
        ticket.resolution_note = str(request.data.get("note", "") or "")
        ticket.resolved_at = timezone.now()
        ticket.save(update_fields=["status", "resolution_note", "resolved_at", "updated_at"])
        return Response(SupportTicketSerializer(ticket).data)


def _notifications_of(user):
    """اعلان‌هایی که این کاربر می‌بیند: مالِ فروشگاه‌هایش و آن‌هایی که به خودش فرستاده شده."""
    return Notification.objects.filter(Q(store__in=access.stores_for(user)) | Q(recipient=user))


class NotificationListView(generics.ListAPIView):
    """فهرستِ اعلان‌های کاربر در همهٔ فروشگاه‌هایش (فیلتر: store و unread).

    GET /api/v1/notifications/?store=&unread=true — across the user's stores."""

    serializer_class = NotificationSerializer

    def get_queryset(self):
        """تعیینِ queryset (فیلتر دسترسی/جست‌وجو) برای این view

        خروجی: qs.
        مدل‌ها ⇐ خواندن: Notification.
        """
        qs = _notifications_of(self.request.user).select_related("store")
        store_id = self.request.query_params.get("store")
        if store_id:
            qs = qs.filter(store_id=store_id)
        if str(self.request.query_params.get("unread", "")).lower() in {"1", "true", "yes"}:
            qs = qs.filter(is_read=False)
        return qs

    def list(self, request, *args, **kwargs):
        """فهرستِ اشیاء (GET روی مجموعه)

        ورودی: request, *args, **kwargs؛ خروجی: response.
        فراخوانی می‌کند: self.get_queryset.
        """
        response = super().list(request, *args, **kwargs)
        response.data["unread_count"] = _notifications_of(request.user).filter(is_read=False).count()
        return response


class NotificationReadView(APIView):
    """خوانده‌شدنِ یک اعلان (یا همه با read-all).

    POST /api/v1/notifications/{id}/read/ — or /notifications/read-all/."""

    def post(self, request, pk=None):
        """POST: یک اعلانِ کاربر را خوانده‌شده می‌کند؛ بدونِ pk (مسیرِ read-all) همهٔ اعلان‌های
        خواندنی‌نشده را یک‌جا می‌خواند."""
        # مسیر: POST /api/v1/notifications/read-all/ ؛ POST /api/v1/notifications/<int:pk>/read/.
        # ورودی: request, pk=None؛ خروجی: Response(…).
        # مدل‌ها ⇐ خواندن: Notification.
        qs = _notifications_of(request.user)
        if pk is not None:
            get_object_or_404(qs, pk=pk)
            qs = qs.filter(pk=pk)
        updated = qs.filter(is_read=False).update(is_read=True, read_at=timezone.now())
        return Response({"marked_read": updated})
