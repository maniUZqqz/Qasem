"""ثبتِ درگاه‌ها: `get_provider(key)` تنها راهِ گرفتنِ یک درگاه است؛ `available_providers()` فقط
درگاه‌های پیکربندی‌شده، و `default_provider_key()` درگاهِ پیش‌فرض.

Provider registry.

`get_provider()` is the only way the rest of the code obtains a gateway, so
there is exactly one place that decides what is available and whether it is
usable.
"""
from __future__ import annotations

from django.conf import settings

from .base import PaymentError, PaymentProvider, StartResult, VerifyResult
from .manual import ManualTransferProvider
from .sandbox import SandboxProvider
from .zarinpal import ZarinPalProvider

_CLASSES = [ZarinPalProvider, ManualTransferProvider, SandboxProvider]


def all_providers() -> list[PaymentProvider]:
    """نمونه‌ای از هر درگاهِ ثبت‌شده (پیکربندی‌شده یا نه)."""
    return [cls() for cls in _CLASSES]


def available_providers() -> list[PaymentProvider]:
    """Only the ones that could actually take a payment right now."""
    return [p for p in all_providers() if p.is_configured()]


def get_provider(key: str) -> PaymentProvider:
    """درگاهِ `key` را برمی‌گرداند؛ ناشناخته یا پیکربندی‌نشده ⇒ `PaymentError` با پیامِ فارسی."""
    for provider in all_providers():
        if provider.key == key:
            if not provider.is_configured():
                raise PaymentError(f"درگاه «{provider.label}» پیکربندی نشده است.")
            return provider
    raise PaymentError(f"درگاه «{key}» شناخته نشد.")


def default_provider_key() -> str:
    """What the UI should pre-select."""
    configured = getattr(settings, "UPMARKET_PAYMENT", {}).get("DEFAULT_PROVIDER", "")
    available = {p.key for p in available_providers()}
    # درگاهِ آزمایشی هیچ‌وقت بر راهِ واقعیِ پرداخت مقدم نمی‌شود
    if configured in available and (configured != "sandbox" or available == {"sandbox"}):
        return configured
    for key in ("zarinpal", "manual", "sandbox"):
        if key in available:
            return key
    return ""


__all__ = [
    "PaymentError",
    "PaymentProvider",
    "StartResult",
    "VerifyResult",
    "all_providers",
    "available_providers",
    "get_provider",
    "default_provider_key",
]
