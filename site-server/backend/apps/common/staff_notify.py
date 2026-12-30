"""خبر دادن به آدم‌ها: اعلانِ داخلِ پنل برای همهٔ کارکنان و (اگر ایمیلِ سرور تنظیم باشد) ایمیل.

پیامِ فرمِ تماس، گزارشِ ایراد، رسیدِ واریز و درخواستِ بستنِ حساب از همین‌جا به دستِ پشتیبانی می‌رسد؛ پیش از
این فقط در پایگاه‌داده می‌ماند و کسی خبر نمی‌شد. هیچ‌کدام از خطاهای این‌جا کارِ مشتری را نمی‌شکند.
"""
from __future__ import annotations

import logging
import threading

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.mail import send_mail

logger = logging.getLogger(__name__)


def send_email(recipients, subject: str, body: str) -> None:
    """ایمیلِ ساده، فقط وقتی سرورِ ایمیل تنظیم است؛ در پس‌زمینه تا SMTPِ کند پاسخِ مشتری را نگه ندارد."""
    recipients = sorted({r.strip() for r in recipients if r and r.strip()})
    if not recipients or not getattr(settings, "EMAIL_HOST", ""):
        return

    def deliver():
        """ارسالِ واقعی؛ شکست فقط در لاگ می‌ماند."""
        try:
            # هر گیرنده جدا تا نشانیِ کارکنان برای هم دیده نشود
            for address in recipients:
                send_mail(subject[:150], body, settings.DEFAULT_FROM_EMAIL, [address], fail_silently=False)
        except Exception:  # noqa: BLE001
            logger.exception("sending notification e-mail failed")

    if getattr(settings, "IS_TEST", False):
        deliver()
    else:
        threading.Thread(target=deliver, daemon=True).start()


def notify_staff(title: str, body: str = "", link: str = "") -> None:
    """برای تک‌تکِ کارکنانِ فعال اعلانِ داخلِ پنل می‌سازد و به نشانی‌های کارکنان ایمیل می‌زند.

    `link` یا مسیرِ پنل است یا نشانیِ صفحهٔ مدیریت (`/admin/…`) که زنگِ اعلان با ورودِ خودکار بازش می‌کند.
    """
    from apps.customers.models import Notification

    try:
        staff = list(get_user_model().objects.filter(is_staff=True, is_active=True))
        Notification.objects.bulk_create([
            Notification(recipient=user, type=Notification.Type.SYSTEM, title=title[:200], body=body[:1000], link=link[:200])
            for user in staff
        ])
        extra = [a for a in str(getattr(settings, "STAFF_NOTIFY_EMAILS", "") or "").split(",") if a.strip()]
        send_email(extra or [u.email for u in staff], f"NMarketing: {title}", body)
    except Exception:  # noqa: BLE001
        logger.exception("notify_staff failed: %s", title)
