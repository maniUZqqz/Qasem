"""سریالایزرهای DRF اپِ `billing` (تبدیلِ مدل ⇄ JSON و اعتبارسنجیِ ورودی): PlanSerializer،
SubscriptionSerializer، UsageSerializer.
"""

from rest_framework import serializers

from .models import Plan, Subscription, Usage


class PlanSerializer(serializers.ModelSerializer):
    """سریالایزرِ DRF برای مدلِ `Plan`.
    فیلدها: id، slug، name، description، price_toman، video_seconds، images، captions، max_products،
    max_stores … (+5).
    """

    class Meta:
        """تنظیماتِ فراداده‌ٔ مدل: مدلِ Plan؛ فیلدها id، slug، name، description، price_toman،
        video_seconds، images، captions، max_products، max_stores … (+5).
        """

        model = Plan
        fields = [
            "id", "slug", "name", "description", "price_toman",
            "video_seconds", "images", "captions",
            "max_products", "max_stores",
            "allows_publishing", "allows_sales_agent",
            "is_trial", "trial_days", "sort_order",
        ]


class SubscriptionSerializer(serializers.ModelSerializer):
    """سریالایزرِ DRF برای مدلِ `Subscription`.
    فیلدها: id، plan، status، period_start، period_end، days_left، is_usable، cancel_at_period_end،
    bonus_video_seconds، bonus_images … (+1).
    """

    plan = PlanSerializer(read_only=True)
    days_left = serializers.IntegerField(read_only=True)
    is_usable = serializers.BooleanField(read_only=True)

    class Meta:
        """تنظیماتِ فراداده‌ٔ مدل: مدلِ Subscription؛ فیلدها id، plan، status، period_start،
        period_end، days_left، is_usable، cancel_at_period_end، bonus_video_seconds، bonus_images …
        (+1).
        """

        model = Subscription
        fields = [
            "id", "plan", "status", "period_start", "period_end",
            "days_left", "is_usable", "cancel_at_period_end",
            "bonus_video_seconds", "bonus_images", "bonus_captions",
            "complimentary",
        ]


class UsageSerializer(serializers.ModelSerializer):
    """سریالایزرِ DRF برای مدلِ `Usage`.
    فیلدها: id، metric، metric_label، quantity، state، state_label، external، detail، attempt،
    quality_reason … (+2).
    """

    metric_label = serializers.CharField(source="get_metric_display", read_only=True)
    state_label = serializers.CharField(source="get_state_display", read_only=True)

    class Meta:
        """تنظیماتِ فراداده‌ٔ مدل: مدلِ Usage؛ فیلدها id، metric، metric_label، quantity، state،
        state_label، external، detail، attempt، quality_reason … (+2).
        """

        model = Usage
        fields = ["id", "metric", "metric_label", "quantity", "state", "state_label",
                  "external", "detail", "attempt", "quality_reason", "quality_source",
                  "created_at"]
