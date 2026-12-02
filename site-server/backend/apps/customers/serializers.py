"""سریالایزرهای مشتری، گفتگو، پیام، سفارش (با اقلام) و رسید پرداخت.

شامل: کلاس‌ها: CustomerSerializer, MessageSerializer, ConversationSerializer,
OrderItemSerializer, PaymentReceiptSerializer, OrderSerializer, SupportTicketSerializer,
NotificationSerializer.
استفاده‌کننده‌ها: customers/views.py.
"""
from rest_framework import serializers

from .models import (
    Conversation,
    Customer,
    Message,
    Notification,
    Order,
    OrderItem,
    PaymentReceipt,
    SupportTicket,
)


class CustomerSerializer(serializers.ModelSerializer):
    """سریالایزرِ DRF «CustomerSerializer»: تبدیلِ مدل ⇄ JSON و اعتبارسنجی

    مدل: Customer.
    """
    class Meta:
        """تعیینِ مدل و فیلدهای سریالایزر"""
        model = Customer
        fields = ["id", "name", "phone", "channel", "created_at"]


class MessageSerializer(serializers.ModelSerializer):
    """سریالایزرِ DRF «MessageSerializer»: تبدیلِ مدل ⇄ JSON و اعتبارسنجی

    مدل: Message.
    """
    class Meta:
        """تعیینِ مدل و فیلدهای سریالایزر"""
        model = Message
        fields = ["id", "role", "text", "intent", "grounding", "created_at"]


class ConversationSerializer(serializers.ModelSerializer):
    """سریالایزرِ DRF «ConversationSerializer»: تبدیلِ مدل ⇄ JSON و اعتبارسنجی

    مدل: Conversation.
    """
    customer = CustomerSerializer(read_only=True)
    last_message = serializers.SerializerMethodField()

    class Meta:
        """تعیینِ مدل و فیلدهای سریالایزر"""
        model = Conversation
        fields = ["id", "state", "customer", "last_message", "created_at", "updated_at"]

    def get_last_message(self, obj):
        """مقدارِ فیلدِ محاسبه‌شدهٔ «last_message» در خروجیِ سریالایزر

        ورودی: obj؛ خروجی: مقدار.
        """
        message = obj.messages.order_by("-created_at").first()
        return message.text[:120] if message else ""


class OrderItemSerializer(serializers.ModelSerializer):
    """سریالایزرِ DRF «OrderItemSerializer»: تبدیلِ مدل ⇄ JSON و اعتبارسنجی

    مدل: OrderItem.
    """
    product_name = serializers.CharField(source="product.name", read_only=True)
    variant_name = serializers.CharField(source="variant.name", read_only=True, default=None)

    class Meta:
        """تعیینِ مدل و فیلدهای سریالایزر"""
        model = OrderItem
        fields = ["id", "product", "product_name", "variant", "variant_name", "quantity", "unit_price"]


class PaymentReceiptSerializer(serializers.ModelSerializer):
    """سریالایزرِ DRF «PaymentReceiptSerializer»: تبدیلِ مدل ⇄ JSON و اعتبارسنجی

    مدل: PaymentReceipt.
    """
    class Meta:
        """تعیینِ مدل و فیلدهای سریالایزر"""
        model = PaymentReceipt
        fields = ["id", "image", "note", "status", "review_note", "reviewed_at", "created_at"]


class OrderSerializer(serializers.ModelSerializer):
    """سریالایزرِ DRF «OrderSerializer»: تبدیلِ مدل ⇄ JSON و اعتبارسنجی

    مدل: Order.
    """
    items = OrderItemSerializer(many=True, read_only=True)
    customer = CustomerSerializer(read_only=True)
    receipts = PaymentReceiptSerializer(many=True, read_only=True)

    class Meta:
        """تعیینِ مدل و فیلدهای سریالایزر"""
        model = Order
        fields = [
            "id",
            "status",
            "total",
            "items",
            "customer",
            "conversation",
            "receipts",
            "confirmed_at",
            "stock_state",
            "reserved_until",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["confirmed_at", "stock_state", "reserved_until"]


class SupportTicketSerializer(serializers.ModelSerializer):
    """سریالایزرِ DRF «SupportTicketSerializer»: تبدیلِ مدل ⇄ JSON و اعتبارسنجی

    مدل: SupportTicket.
    """
    customer = CustomerSerializer(read_only=True)

    class Meta:
        """تعیینِ مدل و فیلدهای سریالایزر"""
        model = SupportTicket
        fields = [
            "id",
            "subject",
            "description",
            "status",
            "priority",
            "customer",
            "conversation",
            "resolution_note",
            "resolved_at",
            "created_at",
        ]


class NotificationSerializer(serializers.ModelSerializer):
    """سریالایزرِ DRF «NotificationSerializer»: تبدیلِ مدل ⇄ JSON و اعتبارسنجی

    مدل: Notification.
    """
    store_name = serializers.CharField(source="store.name", read_only=True)

    class Meta:
        """تعیینِ مدل و فیلدهای سریالایزر"""
        model = Notification
        fields = [
            "id",
            "store",
            "store_name",
            "type",
            "title",
            "body",
            "link",
            "context",
            "is_read",
            "created_at",
        ]
