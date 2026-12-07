"""همگام‌سازیِ نامِ فارسیِ برند در متن‌های ذخیره‌شدهٔ فروشگاه (عمومی؛ هیچ‌چیزِ مخصوصِ یک فروشگاه ندارد).

چرا (۱۲/۰۶): ``Store.brand_name_fa`` («اباوان») فقط متنِ برنامهٔ بازاریابی را فارسی می‌کرد؛ جاهای دیگر هنوز نامِ لاتینِ «ABAone» وسطِ جملهٔ فارسی داشتند و
هم به مشتری می‌رسید هم به پرامپتِ هوش مصنوعی: پیامکِ ارسالِ گروهیِ پیش‌نویس، پاسخِ آماده، کارتِ کمپین، توضیحِ ۴۲ محصول («در سایتِ ABAone با ۱۷ سایز…»)،
دانشِ برند (``business_rules``). این ماژول همان جایگزینیِ مطمئنِ ``fatext.replace_latin_brand`` را روی همهٔ آن‌ها می‌گذارد.

قاعده‌ها:

* نشانی، دامنه، ایمیل و کدِ کالا («abaone.net») دست‌نخورده می‌ماند (``replace_latin_brand``)؛ فیلدِ «برندِ محصول» و برچسب‌های محصول (``Product.brand/tags``) هم
  نشانِ لاتین‌اند و عوض نمی‌شوند.
* فقط متنِ **پیش‌نویس** عوض می‌شود: ارسالِ گروهیِ تأییدشده/ارسال‌شده و کمپینِ منتشرشده/بایگانی‌شده هرگز.
* خطِ «۸) یادداشتِ مالک: نامِ فارسیِ برند «…» است…» در دانشِ برند عمداً هر دو نام را دارد و دست‌نخورده می‌ماند.
* نامِ فارسی با لاتین یکی (فروشگاهِ فارسی‌نام) یا نامِ فارسی خالی ⇒ هیچ‌چیز عوض نمی‌شود. اجرای دوباره بی‌اثر است. هیچ‌چیز منتشر یا فرستاده نمی‌شود.

ورودیِ اصلی: ``persianize_store_texts(store, log=print, dry_run=False)`` ⇒ {مدل: شمارِ ردیفِ عوض‌شده}. از ``mktplan.repair.fix_brand`` و پس از ویرایشِ
``brand_name_fa`` در API فراخوانی می‌شود.
"""
from __future__ import annotations

import logging
from typing import Any, Callable

from apps.common import fatext

from . import brand as brand_mod

logger = logging.getLogger(__name__)

#: خطی از دانشِ برند که عمداً نامِ لاتین را کنارِ فارسی می‌آورد (یادداشتِ مالک)؛ جایگزینی رویش اعمال نمی‌شود
_OWNER_NOTE = "یادداشتِ مالک: نامِ فارسیِ برند"


def _rep(text, latin: str, fa: str) -> str:
    """نامِ لاتین ⇒ فارسی در یک رشته (نشانی/دامنه/ایمیل دست‌نخورده)."""
    return fatext.replace_latin_brand(text, latin, fa)


def _rules_text(text: str, latin: str, fa: str) -> str:
    """دانشِ برند (``business_rules``) با نامِ فارسی؛ خطِ «یادداشتِ مالک: نامِ فارسیِ برند …» (و ادامهٔ تورفته‌اش) دست‌نخورده."""
    out, keep = [], False
    for ln in str(text or "").split("\n"):
        if _OWNER_NOTE in ln:
            keep = True
        elif keep and (not ln.strip() or not ln.startswith((" ", "\t"))):
            keep = False
        out.append(ln if keep else _rep(ln, latin, fa))
    return "\n".join(out)


def _walk(obj: Any, latin: str, fa: str) -> Any:
    """همهٔ رشته‌های یک ساختارِ JSON (فهرست/دیکشنری تودرتو) را با نامِ فارسی می‌نویسد؛ کلیدها و بقیهٔ نوع‌ها دست‌نخورده."""
    if isinstance(obj, str):
        return _rep(obj, latin, fa)
    if isinstance(obj, list):
        return [_walk(x, latin, fa) for x in obj]
    if isinstance(obj, dict):
        return {k: _walk(v, latin, fa) for k, v in obj.items()}
    return obj


def _update_fields(row, fields: dict[str, Any], dry_run: bool) -> bool:
    """فیلدهای عوض‌شدهٔ یک ردیف را می‌نویسد (``updated_at`` هم اگر داشت). ⇒ آیا چیزی عوض شد؟ ``dry_run`` فقط می‌سنجد."""
    changed = {k: v for k, v in fields.items() if v != getattr(row, k)}
    if not changed:
        return False
    if not dry_run:
        for k, v in changed.items():
            setattr(row, k, v)
        names = list(changed) + (["updated_at"] if hasattr(row, "updated_at") else [])
        row.save(update_fields=names)
    return True


def persianize_store_texts(store, log: Callable[[str], None] = print, *, dry_run: bool = False) -> dict[str, int]:
    """نامِ لاتینِ برند را در متن‌های ذخیره‌شدهٔ فروشگاه با ``brand_mod.display_name(store)`` عوض می‌کند. ⇒ {مدل: شمارِ ردیفِ عوض‌شده}.

    ورودی: store، log(متن)، dry_run (فقط شمارش). مدل‌ها ⇐ نوشتن: ``Product`` (description/short_description)، ``StoreProfile`` (business_rules)،
    ``CannedReply`` (title/text)، ``Broadcast`` (فقط DRAFT: name/text)، ``Campaign`` (غیرِ منتشرشده: name/goal/audience/notes)، ``Caption`` (short/medium/long)،
    ``StoreIdea`` (data)، ``PhotoAsset`` (title)، ``BrandCharacter`` (name؛ فقط قفل‌نشده). خطای یک مدل (مثلاً اپِ نصب‌نشده) بقیه را نمی‌خواباند."""
    latin, fa = str(store.name or "").strip(), brand_mod.display_name(store)
    rep: dict[str, int] = {}
    if not fa or not latin or fa.lower() == latin.lower():
        return rep

    def run(label: str, fn: Callable[[], int]) -> None:
        """یک گروه را اجرا می‌کند؛ خطا ⇒ لاگ و رد شدن."""
        try:
            n = fn()
        except Exception as exc:  # noqa: BLE001 — اپِ اختیاری/جدولِ نبود نباید بقیه را بخواباند
            logger.info("brand_sync %s skipped: %s", label, exc)
            return
        if n:
            rep[label] = n
            log(f"  {label}: {n} ردیف با نامِ فارسیِ برند نوشته شد." if not dry_run else f"  {label}: {n} ردیف نامِ لاتین دارد.")

    def products() -> int:
        """توضیحِ محصول‌ها («در سایتِ ABAone با ۱۷ سایز…»)؛ فیلدِ برندِ محصول و برچسب‌ها دست‌نخورده."""
        from apps.products.models import Product

        n = 0
        for p in Product.objects.filter(store=store).filter(description__icontains=latin) | Product.objects.filter(store=store, short_description__icontains=latin):
            n += _update_fields(p, {"description": _rep(p.description, latin, fa), "short_description": _rep(p.short_description, latin, fa)}, dry_run)
        return n

    def rules() -> int:
        """دانشِ برندِ پروفایل (بی‌خطِ یادداشتِ مالک)."""
        from .models import StoreProfile

        prof = StoreProfile.objects.filter(store=store).first()
        return int(prof is not None and _update_fields(prof, {"business_rules": _rules_text(prof.business_rules, latin, fa)}, dry_run))

    def canned() -> int:
        """پاسخ‌های آمادهٔ صندوقِ پیام."""
        from apps.inbox.models import CannedReply

        return sum(_update_fields(c, {"title": _rep(c.title, latin, fa)[:80], "text": _rep(c.text, latin, fa)}, dry_run) for c in CannedReply.objects.filter(store=store))

    def broadcasts() -> int:
        """ارسال‌های گروهیِ پیش‌نویس (تأییدشده/ارسال‌شده هرگز)."""
        from apps.inbox.models import Broadcast

        return sum(_update_fields(b, {"name": _rep(b.name, latin, fa)[:120], "text": _rep(b.text, latin, fa)}, dry_run)
                   for b in Broadcast.objects.filter(store=store, status=Broadcast.Status.DRAFT))

    def campaigns() -> int:
        """کارت‌های کمپین (برنامهٔ بازاریابی «ABAone — … — هفتهٔ ۱»)؛ منتشرشده/بایگانی‌شده دست‌نخورده."""
        from apps.campaigns.models import Campaign

        skip = (Campaign.ApprovalState.PUBLISHED, Campaign.ApprovalState.ARCHIVED)
        return sum(_update_fields(c, {"name": _rep(c.name, latin, fa)[:200], "goal": _rep(c.goal, latin, fa)[:200], "audience": _rep(c.audience, latin, fa)[:200],
                                      "notes": _rep(c.notes, latin, fa)}, dry_run) for c in Campaign.objects.filter(store=store).exclude(approval_state__in=skip))

    def captions() -> int:
        """کپشن‌های ذخیره‌شدهٔ محصول."""
        from apps.content.models import Caption

        return sum(_update_fields(c, {"short_text": _rep(c.short_text, latin, fa), "medium_text": _rep(c.medium_text, latin, fa), "long_text": _rep(c.long_text, latin, fa)}, dry_run)
                   for c in Caption.objects.filter(store=store))

    def ideas() -> int:
        """ایده‌های بانکِ ایده (متنِ عنوان/خلاصه/…)."""
        from apps.ideabank.models import StoreIdea

        return sum(_update_fields(i, {"data": _walk(i.data, latin, fa)}, dry_run) for i in StoreIdea.objects.filter(store=store))

    def photos() -> int:
        """عنوانِ عکس‌های کتابخانهٔ ادیتور (استیکرِ شخصیتِ برند «مربی ABAone»)."""
        from apps.photoedit.models import PhotoAsset

        return sum(_update_fields(a, {"title": _rep(a.title, latin, fa)[:200]}, dry_run) for a in PhotoAsset.objects.filter(store=store, title__icontains=latin))

    def characters() -> int:
        """نامِ شخصیتِ برندِ قفل‌نشده («فروشنده ABAone» ⇒ «فروشنده اباوان»)؛ قفل‌شده را مالک نام‌گذاری کرده."""
        from apps.brandchar import services as BS
        from apps.brandchar.models import BrandCharacter

        n = 0
        for ch in BrandCharacter.objects.filter(store=store, locked=False, name__icontains=latin):
            new = _rep(ch.name, latin, fa)[:80]
            if new != ch.name:
                n += 1
                if not dry_run:
                    BS.update(ch, {"name": new})
        return n

    for label, fn in (("محصول", products), ("دانشِ برند", rules), ("پاسخِ آماده", canned), ("ارسالِ گروهیِ پیش‌نویس", broadcasts), ("کارتِ کمپین", campaigns),
                      ("کپشنِ ذخیره‌شده", captions), ("ایدهٔ بانکِ ایده", ideas), ("عنوانِ عکسِ کتابخانه", photos), ("نامِ شخصیتِ برند", characters)):
        run(label, fn)
    return rep
