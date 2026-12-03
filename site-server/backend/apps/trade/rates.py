"""نرخِ ارز: ثبتِ دستی و «دریافتِ اختیاری» از یک نشانیِ JSON که خودِ مدیر تنظیم کرده است (پیش‌فرض خاموش).

هیچ نشانیِ پیش‌فرضی در کد نیست؛ تا مدیر در تنظیمات `rates_url` را بنویسد و `rates_enabled` را روشن کند هیچ تماسی به بیرون نمی‌رود. دریافت فقط با
دکمهٔ «دریافتِ نرخ» (`POST rates/fetch/`) انجام می‌شود، نه خودکار. نشانیِ محلی/خصوصی رد می‌شود (جلوگیری از SSRF).

قالبِ قابل‌قبولِ پاسخ: {"as_of": "2026-12-03T10:00:00", "kind": "free", "source": "نام", "rates": {"USD": 600000, "EUR": 650000}} (ریال به ازای هر واحد)
یا فهرستِ {"code": "USD", "rate": 600000}.
"""
from __future__ import annotations

import ipaddress
import socket
from decimal import Decimal
from urllib.parse import urlparse

from django.utils import timezone

from . import params
from .models_core import ExchangeRate
from .models_ref import Currency
from .services import TradeError


def check_public_url(url: str) -> str:
    """نشانی باید http/https و به یک آی‌پیِ عمومی ختم شود؛ وگرنه TradeError. نشانیِ سالم را برمی‌گرداند."""
    u = urlparse(url or "")
    if u.scheme not in ("http", "https") or not u.hostname:
        raise TradeError("نشانیِ دریافتِ نرخ باید با http یا https شروع شود.", "bad_url")
    try:
        infos = socket.getaddrinfo(u.hostname, u.port or (443 if u.scheme == "https" else 80), proto=socket.IPPROTO_TCP)
    except OSError:
        raise TradeError("نشانیِ دریافتِ نرخ پیدا نشد (DNS).", "dns")
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
            raise TradeError("نشانیِ محلی یا خصوصی مجاز نیست.", "private_url")
    return url


def parse_rates(data) -> tuple[list[tuple[str, Decimal]], dict]:
    """پاسخِ JSON را به فهرستِ (کدِ ارز، نرخِ ریالی) و فراداده (as_of، kind، source) تبدیل می‌کند؛ ساختارِ ناشناخته ⇒ TradeError."""
    meta = {}
    pairs: list[tuple[str, Decimal]] = []
    items = data
    if isinstance(data, dict):
        meta = {k: data.get(k) for k in ("as_of", "kind", "source")}
        items = data.get("rates")
    if isinstance(items, dict):
        for code, v in items.items():
            pairs.append((str(code).upper(), Decimal(str(v))))
    elif isinstance(items, list):
        for it in items:
            pairs.append((str(it["code"]).upper(), Decimal(str(it["rate"]))))
    else:
        raise TradeError("قالبِ پاسخِ نرخ شناخته نشد.", "bad_format")
    return pairs, meta


def save_rates(store, pairs: list[tuple[str, Decimal]], kind: str = "manual", source: str = "", as_of=None, user=None) -> int:
    """نرخ‌ها را برای فروشگاه ذخیره می‌کند (ارزِ ناشناخته و نرخِ نامثبت رد می‌شوند). تعدادِ ذخیره‌شده را برمی‌گرداند."""
    n = 0
    valid_kinds = {k for k, _ in ExchangeRate.KINDS}
    kind = kind if kind in valid_kinds else "manual"
    for code, rate in pairs:
        cur = Currency.objects.filter(code=code).first()
        if cur is None or rate <= 0 or code == "IRR":
            continue
        ExchangeRate.objects.create(store=store, currency=cur, kind=kind, rate_irr=rate, as_of=as_of or timezone.now(), source=source[:300],
                                    created_by=user if getattr(user, "pk", None) else None)
        n += 1
    return n


def fetch_rates(store, user=None, http_get=None) -> dict:
    """نرخ‌ها را از `rates_url` تنظیماتِ فروشگاه می‌گیرد و ذخیره می‌کند. فقط وقتی `rates_enabled` روشن باشد.

    `http_get(url, timeout)` برای آزمون تزریق می‌شود؛ پیش‌فرض requests.get. خروجی: {saved, source, as_of}.
    """
    s = params.get_settings(store)
    if not s.rates_enabled or not s.rates_url:
        raise TradeError("دریافتِ خودکارِ نرخ خاموش است؛ نشانی را در تنظیماتِ تجارت بنویسید و روشن کنید.", "rates_disabled")
    check_public_url(s.rates_url)
    if http_get is None:
        import requests

        def http_get(url, timeout):
            """درخواستِ GET با مهلت و بدونِ دنبال‌کردنِ تغییرمسیر به نشانی‌های دیگر."""
            r = requests.get(url, timeout=timeout, allow_redirects=False, headers={"Accept": "application/json", "User-Agent": "nm-trade-rates/1"})
            r.raise_for_status()
            return r.json()
    try:
        data = http_get(s.rates_url, 10)
        pairs, meta = parse_rates(data)
    except TradeError:
        raise
    except Exception as exc:  # شبکه، JSON یا عددِ بد
        raise TradeError(f"دریافتِ نرخ ناموفق بود: {exc.__class__.__name__}", "fetch_failed")
    as_of = None
    if meta.get("as_of"):
        from django.utils.dateparse import parse_datetime

        as_of = parse_datetime(str(meta["as_of"]))
        if as_of is not None and timezone.is_naive(as_of):
            as_of = timezone.make_aware(as_of)
    source = meta.get("source") or s.rates_url
    saved = save_rates(store, pairs, meta.get("kind") or "manual", source, as_of, user)
    return {"saved": saved, "source": source, "as_of": as_of}
