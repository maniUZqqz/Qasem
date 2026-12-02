"""ویجتِ چتِ سایت: چیزی برای تحویل ندارد (مشتری خودش می‌خواند).

Site-chat widget: nothing to deliver.

The visitor's browser polls `/widget/<key>/messages/`, so the stored message row
*is* the delivery. The adapter exists so `send` has one shape on every channel
and so a switched-off widget refuses replies like any other channel does.
"""
from __future__ import annotations

from .base import Adapter, Health, SendResult


class WebchatAdapter(Adapter):
    """آداپتورِ ویجتِ چتِ سایت: ارسالِ پاسخ به نشستِ ویجت و سلامتِ کانال.

    متدها: send, health.
    """
    key = "WEBCHAT"
    slug = "webchat"
    title = "چت سایت"
    needs_token = False
    can_receive_webhook = False
    can_poll = False
    max_chars = 4000

    def send(self, to: str, text: str) -> SendResult:
        """ارسال (متدِ «send»)

        ورودی: to, text؛ خروجی: SendResult.
        """
        problem = self.too_long(text)
        return SendResult(False, problem) if problem else SendResult(True, "")

    def health(self) -> Health:
        """سلامتِ ویجتِ چتِ سایت: همیشه «آماده» (چیزی برای اتصال ندارد).

        خروجی: Health.
        """
        return Health(True, "ویجت آماده است.")
