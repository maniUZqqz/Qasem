"""سریالایزرهای DRF اپِ «jobs»: تبدیلِ مدل‌ها به JSON و اعتبارسنجیِ ورودیِ API (JobSerializer).

نقشهٔ فایل (خودکار):
اجزای اصلی: JobSerializer
وابسته به: jobs.machine، jobs.models، jobs.retry
توسط: ai.views، api_platform.views، campaigns.views، content.views، jobs.services، jobs.stream،
jobs.views و 1 مورد دیگر
"""

from rest_framework import serializers

from . import machine
from .models import Job


class JobSerializer(serializers.ModelSerializer):
    """سریالایزرِ DRF «کار» — تبدیلِ داده بین API و پایتون؛ مدل: Job؛ فیلدها: id، store، type،
    state، state_label، awaiting_human، mode، preview، cancel_requested، progress_step،
    total_steps، current_step_label، ret….
    """
    state_label = serializers.SerializerMethodField()
    #: Whether the panel should draw approve/reject buttons. Derived rather than
    #: inferred in the UI, so one list of human-waiting states exists.
    awaiting_human = serializers.BooleanField(read_only=True)
    #: «پردازشِ دوباره» برای کارِ ناموفق/لغوشده (apps.jobs.retry) — بی پرس‌وجوی اضافه
    can_retry = serializers.SerializerMethodField()

    class Meta:
        """تنظیماتِ Django برای «JobSerializer»: model، fields."""
        model = Job
        fields = [
            "id",
            "store",
            "type",
            "state",
            "state_label",
            "awaiting_human",
            "mode",
            "preview",
            "cancel_requested",
            "progress_step",
            "total_steps",
            "current_step_label",
            "retry_count",
            "can_retry",
            "error",
            "context",
            "result",
            "created_at",
            "updated_at",
        ]

    def get_state_label(self, obj) -> str:
        """فیلدِ state_label: برچسبِ فارسیِ وضعِ کار.
        ورودی: obj؛ خروجی: str.
        برمی‌گرداند: machine.label (obj.state)
        """
        return machine.label(obj.state)

    def get_can_retry(self, obj) -> bool:
        """فیلدِ can_retry: آیا این کار را می‌شود دوباره پردازش کرد؟ (retry.why_not خالی باشد).
        ورودی: obj؛ خروجی: bool.
        فراخوانی‌ها: retry.can_retry.
        """
        from . import retry

        try:
            return retry.can_retry(obj)
        except Exception:  # noqa: BLE001 — یک دکمهٔ کم، نه یک فهرستِ خراب
            return False
