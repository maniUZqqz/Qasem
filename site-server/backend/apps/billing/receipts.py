"""رسیدِ «کارت به کارت / واریز بانکی»: بارگذاریِ امن، وضعیتی که مشتری می‌بیند و خبر دادن به دو طرف.

فایلِ رسید بیرون از پوشهٔ عمومیِ رسانه نگه داشته می‌شود و فقط از راهِ نمای احرازشده (اعضای دارای دسترسیِ مالیِ
فروشگاه) یا صفحهٔ مدیریت (کارکنان) خوانده می‌شود.
"""
from __future__ import annotations

import secrets

from django.conf import settings
from django.core.files.base import ContentFile
from django.db import transaction
from django.http import FileResponse, Http404
from django.utils import timezone

from apps.common.numbers import fa_digits, fa_money, normalize_number_text
from apps.common.staff_notify import notify_staff, send_email

from .payment_models import BillingEvent, Payment

CONTENT_TYPES = {"jpg": "image/jpeg", "png": "image/png", "webp": "image/webp", "pdf": "application/pdf"}


class ReceiptError(Exception):
    """رسید پذیرفته نشد؛ متنِ خطا فارسی و برای خودِ مشتری است."""


def max_bytes() -> int:
    """بیشترین حجمِ فایلِ رسید."""
    return int(getattr(settings, "RECEIPT_MAX_MB", 8)) * 1024 * 1024


def read_receipt(upload) -> tuple[bytes, str]:
    """محتوای فایل را (نه نام یا سرآیندش را) می‌سنجد و `(بایت‌ها، پسوند)` برمی‌گرداند."""
    if upload is None:
        raise ReceiptError("فایلِ رسید را انتخاب کنید (عکس یا PDF).")
    if upload.size > max_bytes():
        raise ReceiptError(f"حجمِ فایل نباید بیشتر از {fa_digits(max_bytes() // (1024 * 1024))} مگابایت باشد.")
    data = upload.read()
    if data[:5] == b"%PDF-":
        return data, "pdf"
    import io

    from PIL import Image

    try:
        with Image.open(io.BytesIO(data)) as image:
            kind = (image.format or "").lower()
            image.verify()
    except Exception as exc:  # noqa: BLE001
        raise ReceiptError("فقط عکس (JPG، PNG یا WebP) یا فایلِ PDF پذیرفته می‌شود.") from exc
    ext = {"jpeg": "jpg", "mpo": "jpg", "png": "png", "webp": "webp"}.get(kind)
    if ext is None:
        raise ReceiptError("فقط عکس (JPG، PNG یا WebP) یا فایلِ PDF پذیرفته می‌شود.")
    return data, ext


@transaction.atomic
def submit(payment: Payment, *, upload, tracking_number: str, actor) -> Payment:
    """رسید و شمارهٔ پیگیری را روی پرداختِ دستی می‌گذارد و آن را «در حالِ بررسی» می‌کند."""
    payment = Payment.objects.select_for_update().select_related("store", "plan").get(pk=payment.pk)
    if payment.provider != "manual" or payment.status not in (Payment.Status.PENDING, Payment.Status.FAILED):
        raise ReceiptError("برای این پرداخت رسیدی لازم نیست.")
    tracking = normalize_number_text(str(tracking_number or "")).strip()
    if not 4 <= len(tracking) <= 40:
        raise ReceiptError("شمارهٔ پیگیریِ واریز را وارد کنید (روی رسیدِ بانک نوشته شده است).")
    data, ext = read_receipt(upload)
    old = payment.receipt.name
    payment.receipt.save(f"{secrets.token_hex(16)}.{ext}", ContentFile(data), save=False)
    payment.tracking_number = tracking
    payment.receipt_uploaded_at = timezone.now()
    payment.status = Payment.Status.PENDING
    payment.error = ""
    payment.save(update_fields=["receipt", "tracking_number", "receipt_uploaded_at", "status", "error", "updated_at"])
    if old and old != payment.receipt.name:
        storage = payment.receipt.storage
        transaction.on_commit(lambda: storage.delete(old))
    BillingEvent.objects.create(
        store=payment.store, kind=BillingEvent.Kind.PAYMENT_STARTED, payment=payment, actor=actor,
        summary=f"رسیدِ واریز با شمارهٔ پیگیری {tracking} فرستاده شد",
    )
    notify_staff(
        "رسیدِ واریزِ تازه برای بررسی",
        f"فروشگاه «{payment.store.name}» برای پلنِ «{payment.plan.name}» مبلغ {fa_money(payment.amount_toman)} تومان واریز کرده است. "
        f"شمارهٔ پیگیری: {tracking}",
        link=f"/admin/billing/payment/{payment.pk}/change/",
    )
    return payment


def review_state(payment: Payment) -> tuple[str, str]:
    """وضعیتی که مشتری می‌بیند: `(کلید، برچسبِ فارسی)`."""
    if payment.status == Payment.Status.PAID:
        return "approved", "تأیید شد"
    if payment.provider == "manual" and payment.status == Payment.Status.PENDING:
        return ("in_review", "در حالِ بررسی") if payment.receipt else ("awaiting_receipt", "منتظرِ رسید")
    if payment.provider == "manual" and payment.status == Payment.Status.FAILED:
        return "rejected", "رد شد"
    return payment.status.lower(), payment.get_status_display()


def tell_owner(payment: Payment, title: str, body: str) -> None:
    """نتیجهٔ بررسی را داخلِ پنل (و اگر ایمیل تنظیم است با ایمیل) به صاحبِ فروشگاه می‌گوید."""
    from apps.customers.models import Notification, notify

    notify(payment.store, Notification.Type.BILLING, title, body=body, link=f"/stores/{payment.store_id}/plan")
    send_email([payment.store.owner.email], f"NMarketing: {title}", body)


def file_response(payment: Payment) -> FileResponse:
    """خودِ فایلِ رسید با سرآیندهایی که مرورگر آن را جز فایل اجرا نکند."""
    if not payment.receipt:
        raise Http404("برای این پرداخت رسیدی فرستاده نشده است.")
    try:
        handle = payment.receipt.open("rb")
    except FileNotFoundError as exc:
        raise Http404("فایلِ رسید پیدا نشد.") from exc
    ext = payment.receipt.name.rsplit(".", 1)[-1].lower()
    response = FileResponse(handle, content_type=CONTENT_TYPES.get(ext, "application/octet-stream"),
                            filename=f"receipt-{payment.invoice_number}.{ext}")
    response["X-Content-Type-Options"] = "nosniff"
    response["Cache-Control"] = "private, no-store"
    return response
