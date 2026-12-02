"""ثبتِ آداپتورها: کلیدِ کانال ⇒ کلاسِ آداپتور؛ بقیهٔ اپ فقط for_connection(conn) را صدا می‌زند.

Adapter registry: channel key -> adapter class.

`for_connection(conn)` is the only thing the rest of the app calls. SMS and the
website widget have no HTTP bot API to wrap; they live in `sms.py` /
`webchat.py` as adapters too, so `send` has one shape everywhere.
"""
from __future__ import annotations

from .base import Adapter, AdapterError, Health, Incoming, PollResult, SendResult  # noqa: F401
from .eitaa import EitaaAdapter
from .rubika import RubikaAdapter
from .tgcompat import BaleAdapter, TelegramAdapter
from .whatsapp import WhatsAppAdapter


def _registry() -> dict[str, type[Adapter]]:
    """ثبتِ آداپتورها را (با import تنبل) می‌سازد: {کلیدِ کانال: کلاس}.

    خروجی: dict[str, type[Adapter]].
    فراخوانی‌شده از: همین فایل: adapter_class, by_slug.
    """
    from .sms import SmsAdapter
    from .webchat import WebchatAdapter

    return {
        cls.key: cls
        for cls in (
            TelegramAdapter, BaleAdapter, EitaaAdapter, RubikaAdapter,
            WhatsAppAdapter, SmsAdapter, WebchatAdapter,
        )
    }


def adapter_class(key: str) -> type[Adapter] | None:
    """کلاسِ آداپتورِ کلیدِ کانال را برمی‌گرداند؛ ناشناخته ⇒ None.

    ورودی: key؛ خروجی: type[Adapter] | None.
    فراخوانی می‌کند: _registry.
    فراخوانی‌شده از: همین فایل: for_connection؛ فایل‌های دیگر: egress/signals.py,
    inbox/views_channels.py, inbox/dispatch.py؛ آزمون‌ها.
    """
    return _registry().get((key or "").upper())


def by_slug(slug: str) -> type[Adapter] | None:
    """کلاسِ آداپتور را از slug ِ کانال پیدا می‌کند؛ نبود ⇒ None.

    ورودی: slug؛ خروجی: type[Adapter] | None.
    فراخوانی می‌کند: _registry.
    فراخوانی‌شده از: فایل‌های دیگر: inbox/views_channels.py.
    """
    for cls in _registry().values():
        if cls.slug == slug:
            return cls
    return None


def for_connection(connection) -> Adapter | None:
    """آداپتورِ مناسبِ یک اتصال (ChannelConnection) را می‌سازد؛ نوعِ ناشناخته ⇒ None.

    ورودی: connection؛ خروجی: Adapter | None.
    فراخوانی می‌کند: adapter_class.
    فراخوانی‌شده از: آزمون‌ها.
    """
    cls = adapter_class(connection.kind)
    return cls(connection) if cls else None
