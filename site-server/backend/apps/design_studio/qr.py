"""QR به‌صورتِ عنصرهای برداریِ صحنه (مستطیل‌های تیره)، بدونِ وابستگیِ تازه: ``segno`` (همان وابستگیِ ``nm_insight``) اگر نصب باشد؛ نبود ⇒ بی‌QR.

چرا: پشتِ جلدِ کاتالوگ باید دکمهٔ واتساپ/سایت را «قابلِ‌اسکن» بدهد (۱۲/۰۵: نشانیِ آن با رقمِ فارسی چاپ می‌شد و نه لمس می‌شد نه اسکن). QR برداری است (در PDF و SVG تیز می‌ماند)؛
ردیف‌های پیاپیِ تیره یک مستطیل می‌شوند تا تعدادِ عنصرها از سقفِ صحنه (۴۰۰) کم بماند.
"""
from __future__ import annotations

from . import scene


def matrix(data: str, *, error: str = "m", border: int = 0) -> list[list[bool]] | None:
    """ماتریسِ QR برای ``data`` (True = مربعِ تیره)؛ ``segno`` نصب نباشد یا داده نامعتبر باشد ⇒ None."""
    try:
        import segno
    except Exception:  # noqa: BLE001 — وابستگیِ اختیاری
        return None
    try:
        q = segno.make(str(data), error=error, boost_error=False)
        return [[bool(c) for c in row] for row in q.matrix_iter(scale=1, border=border)]
    except Exception:  # noqa: BLE001 — داده‌ای که QR نمی‌شود
        return None


def elements(prefix: str, data: str, x: float, y: float, size: float, *, color: str = "#111111", bg: str | None = "#ffffff", pad: float = 0.0) -> list[dict]:
    """عنصرهای صحنهٔ یک QR مربعیِ ``size``×``size`` (واحدِ صحنه) با گوشهٔ بالا-چپِ (x, y)؛ پس‌زمینهٔ سفید (quiet zone) به‌اندازهٔ ``pad``.

    ورودی: prefix (پیشوندِ شناسهٔ عنصرها)، data (نشانی)، رنگ‌ها. ⇒ [] اگر QR ساخته نشد. ردیف‌های تیرهٔ پیاپی یک مستطیل می‌شوند."""
    m = matrix(data)
    if not m:
        return []
    n = len(m)
    els: list[dict] = []
    if bg:
        els.append(scene.rect(f"{prefix}-bg", x - pad, y - pad, size + 2 * pad, size + 2 * pad, bg, radius=max(0.5, pad * 0.5), role="qr"))
    cell = size / n
    k = 0
    for r, row in enumerate(m):
        c = 0
        while c < n:
            if row[c]:
                start = c
                while c < n and row[c]:
                    c += 1
                els.append(scene.rect(f"{prefix}-{k}", x + start * cell, y + r * cell, (c - start) * cell + 0.02, cell + 0.02, color, role="qr"))
                k += 1
            else:
                c += 1
    return els
