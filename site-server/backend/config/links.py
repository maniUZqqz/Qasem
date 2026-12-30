"""نشانی‌های بیرونیِ پیام‌ها و برگشتِ پرداخت از یک تنظیم (`PUBLIC_BASE_URL`) ساخته می‌شوند.

چرا: `PANEL_URL` و `PAYMENT_CALLBACK_BASE` پیش‌فرضِ 127.0.0.1 داشتند و بعد از گرفتنِ دامنه روی نشانیِ قدیمِ
IP ماندند، پس ایمیلِ رمز و برگشت از درگاه به جای اشتباه می‌رفت. آزمون: `apps.common.tests_public_links`.
"""
from __future__ import annotations

import ipaddress
from urllib.parse import urlsplit


def _local_or_ip(url: str) -> bool:
    """True اگر نشانی خالی، localhost یا یک IP خام باشد (نه نشانیِ عمومیِ دامنه‌دار)."""
    host = urlsplit(url or "").hostname or ""
    if not host or host == "localhost":
        return True
    try:
        ipaddress.ip_address(host)
        return True
    except ValueError:
        return False


def public_link(explicit: str, public_base: str, suffix: str, dev_default: str) -> str:
    """نشانیِ نهایی: مقدارِ صریح، مگر آن‌که IP/محلی باشد و سایت دامنهٔ عمومی داشته باشد.

    ورودی: مقدارِ تنظیمِ اختصاصی، نشانیِ عمومیِ سایت، پسوند («/panel» یا «»)، پیش‌فرضِ توسعه.
    """
    explicit = (explicit or "").strip().rstrip("/")
    public = (public_base or "").strip().rstrip("/")
    if public and not _local_or_ip(public) and _local_or_ip(explicit):
        return public + suffix
    if explicit:
        return explicit
    if public and urlsplit(public).hostname not in ("localhost", "127.0.0.1"):
        return public + suffix
    return dev_default
