"""سریالایزرهای DRF اپِ `ai` (تبدیلِ مدل ⇄ JSON و اعتبارسنجیِ ورودی): MarketResearchSerializer،
ProductIntelligenceSerializer، AIRequestSerializer.
"""

from rest_framework import serializers

from .models import AIRequest, MarketResearch, ProductIntelligence


def _answer(obj):
    """«جواب از: لوکال (qwq:32b)» — از AIRequest ِ منبعِ این نتیجه (None اگر نتیجه از جای دیگری آمده)."""
    row = getattr(obj, "source_request", None)
    return row.answer_info() if row is not None else None


class MarketResearchSerializer(serializers.ModelSerializer):
    """سریالایزرِ DRF برای مدلِ `MarketResearch`.
    فیلدها: id، product، research_inputs، web_results، observations، conclusions، confidence،
    answer، created_at، updated_at.
    """

    answer = serializers.SerializerMethodField()

    def get_answer(self, obj):
        """اطلاعاتِ «چه کسی جواب داد» برای تحلیلِ بازار (`_answer`)."""
        return _answer(obj)

    class Meta:
        """تنظیماتِ فراداده‌ٔ مدل: مدلِ MarketResearch؛ فیلدها id، product، research_inputs،
        web_results، observations، conclusions، confidence، answer، created_at، updated_at.
        """

        model = MarketResearch
        fields = [
            "id",
            "product",
            "research_inputs",
            "web_results",
            "observations",
            "conclusions",
            "confidence",
            "answer",
            "created_at",
            "updated_at",
        ]


class ProductIntelligenceSerializer(serializers.ModelSerializer):
    """سریالایزرِ DRF برای مدلِ `ProductIntelligence`.
    فیلدها: id، product، summary، target_audience، selling_points، weaknesses، objections،
    marketing_angles، positioning، recommended_tone … (+6).
    """

    answer = serializers.SerializerMethodField()

    def get_answer(self, obj):
        """اطلاعاتِ «چه کسی جواب داد» برای هوشِ محصول (`_answer`)."""
        return _answer(obj)

    class Meta:
        """تنظیماتِ فراداده‌ٔ مدل: مدلِ ProductIntelligence؛ فیلدها id، product، summary،
        target_audience، selling_points، weaknesses، objections، marketing_angles، positioning،
        recommended_tone … (+6).
        """

        model = ProductIntelligence
        fields = [
            "id",
            "product",
            "summary",
            "target_audience",
            "selling_points",
            "weaknesses",
            "objections",
            "marketing_angles",
            "positioning",
            "recommended_tone",
            "content_ideas",
            "use_cases",
            "visual_analysis",
            "answer",
            "created_at",
            "updated_at",
        ]


class AIRequestSerializer(serializers.ModelSerializer):
    """سریالایزرِ DRF برای مدلِ `AIRequest`.
    فیلدها: id، task_type، model، prompt_id، prompt_version، status، attempts، latency_ms، error، via … (+4).
    """

    answer_label = serializers.CharField(read_only=True)

    class Meta:
        """تنظیماتِ فراداده‌ٔ مدل: مدلِ AIRequest؛ فیلدها id، task_type، model، prompt_id،
        prompt_version، status، attempts، latency_ms، error، via … (+4).
        """

        model = AIRequest
        fields = [
            "id",
            "task_type",
            "model",
            "prompt_id",
            "prompt_version",
            "status",
            "attempts",
            "latency_ms",
            "error",
            "via",
            "fell_back",
            "fallback_reason",
            "answer_label",
            "created_at",
        ]
