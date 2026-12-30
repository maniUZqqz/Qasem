# -*- coding: utf-8 -*-
"""آداپتورهای NM برای «کنترل بازدید و بازخورد مارکتینگ» (nm_insight): هشدارِ تلگرام، یادآوریِ پیامکی و ایمیلی.

چرا هست: خودِ بستهٔ nm_insight هیچ پیامی نمی‌فرستد؛ فقط وقتی مالک در ادمین (بخش «تنظیمات») روشن کند، از این
توابع که در `settings.NM_INSIGHT` معرفی شده‌اند کمک می‌گیرد. اینجا همان ابزارهای موجودِ NM به آن وصل می‌شوند:
  • تلگرام  ⇐ `services.egress` (سرویسِ «telegram»؛ مسیرِ پراکسی/VPN را از «پراکسی و VPN» در پنل می‌خواند)
  • پیامک   ⇐ دروازهٔ پیامکِ `apps.mobile.sms` (صف می‌شود و گوشیِ جفت‌شده می‌فرستد؛ نیازمندِ تأییدِ کمپین)
  • ایمیل   ⇐ `django.core.mail` (همان SMTPِ بازیابیِ رمز)
  • لغوِ دریافت ⇐ فهرستِ «تماس نگیر»ِ جذب مشتری (پیوندِ لغوِ پایانِ ایمیل هم همان را پر می‌کند: `stop.py`) و فهرستِ لغوِ پیامک

قاعدهٔ ایمنی: هیچ‌چیز خودبه‌خود نمی‌رود. سه کلیدِ جدا باید روشن شود: «هشدار تلگرام فعال باشد» (+ توکن و چت)، «یادآوری
سبد رهاشده فعال باشد» و خودِ قانونِ یادآوری؛ و برای پیامک تأییدِ کمپینِ `insight-cart` در «دستگاه‌های موبایل».
هر آداپتور اگر نتواند بفرستد با `NotSent` و یک جملهٔ فارسی خطا می‌دهد؛ nm_insight همین جمله را در «سابقهٔ هشدارها /
سابقهٔ یادآوری‌ها» نشان می‌دهد (توکنِ تلگرام هرگز در هیچ پیام و لاگی نمی‌آید).
"""
from __future__ import annotations

import logging
from datetime import date

from django.conf import settings

logger = logging.getLogger(__name__)

#: شناسهٔ کمپینِ پیامکِ یادآوری؛ باید در «دستگاه‌های موبایل» تأیید شود (پیامکِ تبلیغاتی فقط از کمپینِ تأییدشده می‌رود)
SMS_CAMPAIGN_REF = "insight-cart"
#: پایانِ هر پیامک/ایمیلِ یادآوری (راهِ لغو)
SMS_FOOTER = "\nلغو پیام‌ها: «لغو» را پاسخ دهید."
EMAIL_FOOTER = "\n\nاگر دیگر این یادآوری‌ها را نمی‌خواهید، اینجا لغو کنید:\n%s"
#: کلیدهایی از `Store.contact` که شمارهٔ تلفن را نگه می‌دارند (به همین ترتیب جست‌وجو می‌شود)
PHONE_KEYS = ("phone", "mobile", "tel", "whatsapp", "تلفن", "موبایل")


class NotSent(Exception):
    """پیام ارسال نشد؛ متنِ استثنا یک جملهٔ فارسیِ قابل‌نمایش به مالک است (دلیل: خاموش بودن، نبودنِ شماره، ...)."""


# ───────────────────────────── کمک‌های کاربر ─────────────────────────────
def _user(user_id):
    """کاربرِ فعالِ `user_id` یا None.

    ورودی: user_id (عدد). خروجی: User | None. اثر: یک کوئریِ خواندن.
    """
    from django.contrib.auth import get_user_model

    try:
        return get_user_model().objects.filter(pk=user_id, is_active=True).first()
    except Exception:  # noqa: BLE001
        return None


def display_name(user_id) -> str:
    """نامی که در یادآوری می‌آید («سلام مریم، …»): نامِ کوچک و اگر نبود نامِ خانوادگیِ حساب؛ هیچ‌کدام نبود ⇒ '' (پیام بی‌نام نوشته می‌شود).

    نامِ کاربری عمداً نمی‌آید: «سلام sara_1990،» در پیامِ فارسی ناشیانه است. ورودی: user_id. خروجی: نام یا ''. اثر: یک کوئریِ خواندن.
    """
    user = _user(user_id)
    return str(getattr(user, "first_name", "") or getattr(user, "last_name", "") or "").strip()


def user_phone(user_id) -> str:
    """شمارهٔ تلفنِ کاربر از «اطلاعات تماس»ِ فروشگاه‌هایی که مالکشان است (`Store.contact`)؛ نبود ⇒ ''.

    ورودی: user_id. خروجی: شمارهٔ بین‌المللی بدونِ + (مثلاً 989121234567) یا ''. اثر: یک کوئریِ خواندن.
    """
    from apps.mobile import phone as phonelib
    from apps.stores.models import Store

    for contact in Store.objects.filter(owner_id=user_id).order_by("-id").values_list("contact", flat=True):
        if not isinstance(contact, dict):
            continue
        for key in PHONE_KEYS:
            norm = phonelib.normalize(contact.get(key))
            if phonelib.is_valid(norm):
                return norm
    return ""


def plan_link(user_id) -> str:
    """نشانیِ صفحهٔ «پلن و مصرف»ِ آخرین فروشگاهِ کاربر در پنل (برای ادامهٔ پرداخت)؛ بدونِ فروشگاه ⇒ ''.

    ورودی: user_id. خروجی: نشانیِ کامل. اثر: یک کوئریِ خواندن.
    """
    from apps.stores.models import Store

    store_id = Store.objects.filter(owner_id=user_id).order_by("-id").values_list("pk", flat=True).first()
    panel = str(getattr(settings, "UPMARKET_PAYMENT", {}).get("PANEL_URL", "") or "").rstrip("/")
    if not (store_id and panel):
        return ""
    return "%s/stores/%s/plan" % (panel, store_id)


def _with_link(text: str, user_id) -> str:
    """نشانیِ عمومیِ `CART_URL` در متن را با نشانیِ صفحهٔ پلنِ همین کاربر عوض می‌کند (اگر پیدا شد)."""
    generic = str((getattr(settings, "NM_INSIGHT", {}) or {}).get("CART_URL") or "")
    link = plan_link(user_id)
    return text.replace(generic, link) if (generic and link and generic in text) else text


# ───────────────────────────── تلگرام ─────────────────────────────
def telegram(text, chat_id=None, proxy=None) -> bool:
    """پیامِ هشدارِ مدیر را با ربات تلگرام می‌فرستد؛ مسیرِ شبکه از `services.egress` (سرویسِ «telegram»).

    ورودی: text (متن)، chat_id (اختیاری؛ پیش‌فرض چتِ تنظیمات)، proxy (نشانیِ پراکسیِ نوشته‌شده در تنظیماتِ ادمین؛
    اگر پر باشد همان استفاده می‌شود، وگرنه مسیرِ «پراکسی و VPN»ِ پنل).
    خروجی: True وقتی تلگرام «ok» گفت؛ در غیر این صورت `NotSent` با دلیلِ فارسی.
    اثرِ جانبی: یک درخواستِ HTTPS به api.telegram.org — فقط اگر «هشدار تلگرام فعال باشد» روشن و توکن/چت پر باشد.
    """
    from nm_insight import runtime as rt

    cfg = dict(rt.runtime(allow_db=True))
    cfg.update({k: v for k, v in rt.secret_settings().items() if v})
    token, chat = cfg.get("telegram_bot_token"), chat_id or cfg.get("telegram_chat_id")
    if not cfg.get("telegram_enabled"):
        raise NotSent("هشدار تلگرام خاموش است (تنظیمات ← «هشدار تلگرام فعال باشد»).")
    if not (token and chat):
        raise NotSent("توکنِ ربات یا شناسهٔ چت در تنظیمات پر نشده است.")
    url = "https://api.telegram.org/bot%s/sendMessage" % token
    payload = {"chat_id": chat, "text": str(text)[:3900]}
    try:
        if proxy:
            import requests

            resp = requests.post(url, json=payload, timeout=15, proxies={"http": proxy, "https": proxy})
        else:
            from services import egress

            resp = egress.post("telegram", url, json=payload, timeout=15)
        ok = bool(resp.ok and (resp.json() or {}).get("ok"))
    except Exception as exc:  # noqa: BLE001
        # نشانیِ درخواست توکن دارد؛ پس متنِ استثنا (که نشانی را می‌آورد) هرگز لاگ/نمایش داده نمی‌شود
        why = None
        try:
            from services import egress

            why = egress.reason(exc)
        except Exception:  # noqa: BLE001
            why = None
        logger.warning("insight telegram failed: %s", type(exc).__name__)
        raise NotSent(why or "اتصال به تلگرام برقرار نشد (%s)؛ مسیرِ «پراکسی و VPN» را برای سرویسِ تلگرام بررسی کنید." % type(exc).__name__)
    if not ok:
        raise NotSent("تلگرام پیام را نپذیرفت (توکن یا شناسهٔ چت را بررسی کنید).")
    return True


# ───────────────────────────── پیامک ─────────────────────────────
def sms(user_id, text, **ctx) -> bool:
    """یادآوریِ پرداختِ ناتمام را در صفِ دروازهٔ پیامکِ NM می‌گذارد (گوشیِ جفت‌شده می‌فرستد).

    ورودی: user_id، text (متنِ قانون با {name}/{url} جایگزین‌شده)، ctx (visitor، rule).
    خروجی: True وقتی در صف گذاشته شد؛ وگرنه `NotSent` (شماره‌ای ثبت نیست، کمپین تأیید نشده، شماره لغو داده …).
    اثرِ جانبی: یک ردیفِ `SmsMessage` در دیتابیس. پیامِ «تبلیغاتی» است؛ بدونِ کمپینِ تأییدشدهٔ `insight-cart` رد می‌شود.
    """
    from apps.mobile import sms as gateway
    from apps.mobile.base import MobileError
    from apps.mobile.models import SmsMessage

    number = user_phone(user_id)
    if not number:
        raise NotSent("شمارهٔ تلفنِ این کاربر در «اطلاعات تماس»ِ فروشگاهش ثبت نشده است.")
    rule = ctx.get("rule")
    body = _with_link(str(text), user_id) + SMS_FOOTER
    key = "insight-cart:%s:%s:%s" % (getattr(rule, "pk", 0), user_id, date.today().isoformat())
    try:
        gateway.enqueue(number, body, kind=SmsMessage.Kind.MARKETING, campaign_ref=SMS_CAMPAIGN_REF, idempotency_key=key)
    except MobileError as exc:
        raise NotSent(str(exc.message if hasattr(exc, "message") else exc)[:100])
    return True


# ───────────────────────────── ایمیل ─────────────────────────────
def email(user_id, subject, text, **ctx) -> bool:
    """یادآوریِ پرداختِ ناتمام را به ایمیلِ کاربر می‌فرستد (SMTPِ NM).

    ورودی: user_id، subject، text، ctx (visitor، rule).
    خروجی: True وقتی ایمیل تحویلِ SMTP شد؛ وگرنه `NotSent` (کاربر یا ایمیل نیست، SMTP خطا داد).
    اثرِ جانبی: ارسالِ یک ایمیلِ واقعی.
    """
    from django.core.mail import EmailMessage

    from . import stop

    user = _user(user_id)
    if user is None or not user.email:
        raise NotSent("این کاربر ایمیل ندارد یا غیرفعال است.")
    off = stop.link(user_id)
    body = _with_link(str(text), user_id) + (EMAIL_FOOTER % off if off else "")
    # دو سرآیندِ لغو: دکمهٔ «لغوِ اشتراک» کنارِ نامِ فرستنده در جیمیل و یاهو (RFC 8058)
    headers = {"List-Unsubscribe": "<%s>" % off, "List-Unsubscribe-Post": "List-Unsubscribe=One-Click"} if off else {}
    try:
        sent = EmailMessage(str(subject)[:150], body, settings.DEFAULT_FROM_EMAIL, [user.email], headers=headers).send(fail_silently=False)
    except Exception as exc:  # noqa: BLE001
        logger.warning("insight reminder email failed: %s", type(exc).__name__)
        raise NotSent("ارسالِ ایمیل ممکن نشد (%s)." % type(exc).__name__)
    return bool(sent)


# ───────────────────────────── لغوِ دریافت ─────────────────────────────
def optout(user_id) -> bool:
    """True = به این کاربر پیامِ بازاریابی نفرست.

    ورودی: user_id. خروجی: bool. قاعده: کاربرِ غیرفعال، ایمیل در فهرستِ «تماس نگیر»ِ جذب مشتری، یا شمارهٔ لغوداده در
    دروازهٔ پیامک. اثر: چند کوئریِ خواندن.
    """
    user = _user(user_id)
    if user is None:
        return True
    if user.email:
        try:
            from apps.growth_engine.compliance.models import SuppressionEntry
            from apps.growth_engine.compliance.services import suppression

            kind, key, _value = suppression.classify(user.email)
            if key and SuppressionEntry.objects.filter(kind=kind, normalized=key).exists():
                return True
        except Exception:  # noqa: BLE001 — نبودنِ اپِ جذب مشتری دلیلِ لغو نیست
            logger.debug("insight optout email check skipped", exc_info=True)
    number = user_phone(user_id)
    if number:
        from apps.mobile import sms as gateway

        if gateway.is_opted_out(number):
            return True
    return False
