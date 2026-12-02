"""ثبتِ مدل‌های اپِ `ai` در ادمینِ جنگو (ستون‌ها، فیلتر، جست‌وجو، اقدام‌ها): AIResponseInline،
AIRequestAdmin، ProductIntelligenceAdmin، MarketResearchAdmin.
"""

from django.contrib import admin

from .models import AIRequest, AIResponse, MarketResearch, ProductIntelligence


class AIResponseInline(admin.StackedInline):
    """نمایشِ درون‌خطیِ رکوردهای `AIResponse` داخلِ صفحهٔ والد در ادمین."""

    model = AIResponse
    extra = 0
    readonly_fields = ["raw_output", "parsed", "valid"]


@admin.register(AIRequest)
class AIRequestAdmin(admin.ModelAdmin):
    """تنظیمِ ادمینِ مدل «AIRequest».
    دفتر ثبت هر تماسی که با موتور هوش مصنوعی گرفته شده — چه مدلی، چه هزینه‌ای، چه جوابی. وقتی کسی
    می‌پرسد «چرا این‌قدر مصرف شد؟»، جواب اینجاست.
    ستون‌ها: id، task_type، model، via، fell_back، prompt_id، status، latency_ms … (+1)؛ فیلتر:
    task_type، status، via، fell_back، model.
    """

    name_en = "AI requests"
    description = (
        "دفتر ثبت هر تماسی که با موتور هوش مصنوعی گرفته شده — چه مدلی، چه هزینه‌ای، چه "
        "جوابی. وقتی کسی می‌پرسد «چرا این‌قدر مصرف شد؟»، جواب اینجاست."
    )
    list_display = ["id", "task_type", "model", "via", "fell_back", "prompt_id", "status", "latency_ms", "created_at"]
    list_filter = ["task_type", "status", "via", "fell_back", "model"]
    inlines = [AIResponseInline]


@admin.register(ProductIntelligence)
class ProductIntelligenceAdmin(admin.ModelAdmin):
    """تنظیمِ ادمینِ مدل «ProductIntelligence».
    برداشت هوش مصنوعی از هر محصول: مخاطب، لحن، نقاط قوت. کپشن و پوستر و سناریو همه از روی همین ساخته می‌شوند.
    ستون‌ها: product، recommended_tone، updated_at.
    """

    name_en = "Product intelligence"
    description = (
        "برداشت هوش مصنوعی از هر محصول: مخاطب، لحن، نقاط قوت. کپشن و پوستر و سناریو همه "
        "از روی همین ساخته می‌شوند."
    )
    list_display = ["product", "recommended_tone", "updated_at"]


@admin.register(MarketResearch)
class MarketResearchAdmin(admin.ModelAdmin):
    """تنظیمِ ادمینِ مدل «MarketResearch».
    تحلیل رقبا و بازار برای یک محصول. «مشاهدات» فقط از داده‌ای است که کاربر داده؛ «نتیجه‌گیری» حرف
    هوش مصنوعی است. این دو عمداً جدا نگه داشته شده‌اند.
    ستون‌ها: product، store، confidence، created_at؛ فیلتر: confidence.
    """

    name_en = "Market research"
    description = (
        "تحلیل رقبا و بازار برای یک محصول. «مشاهدات» فقط از داده‌ای است که کاربر داده؛ "
        "«نتیجه‌گیری» حرف هوش مصنوعی است. این دو عمداً جدا نگه داشته شده‌اند."
    )
    list_display = ["product", "store", "confidence", "created_at"]
    list_filter = ["confidence"]
from .admin_providers import ModelProviderAdmin  # noqa: F401
from .admin_audio import AudioEngineAdmin  # noqa: E402,F401
from .admin_voice_clone import ClonedVoiceAdmin  # noqa: E402,F401
from .admin_priority import AiPriorityAdmin, AiProviderStateAdmin  # noqa: E402,F401
