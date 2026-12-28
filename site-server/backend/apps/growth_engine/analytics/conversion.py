"""نرخِ تبدیل: از کسانی که پیام گرفتند چند نفر جواب دادند، علاقه‌مند شدند و مشتری شدند؛ یک‌جا و به تفکیکِ کانال.

قاعده‌ها (هیچ عددی تخمینی نیست):

* «پیام گرفته» = لیدی که وضعیتش از «تماس گرفته‌شده» به بعد است یا دست‌کم یک پیامِ فرستاده‌شده در کمپین‌ها دارد. لیدی که پیش از هر
  پیامی «از دست رفت» یا «علاقه‌ای ندارد» خورده، در مخرج نمی‌آید.
* «جواب داده» = پاسخ داده، علاقه‌مند، دمو، مذاکره، مشتری، و «علاقه‌ای ندارد» (نه گفتن هم جواب است). «از دست رفت» جواب حساب نمی‌شود.
* هر لید در هر کانال یک بار شمرده می‌شود، هر چند پیام گرفته باشد.
* تا وقتی کمتر از ``MIN_SAMPLE`` نفر پیام گرفته‌اند درصد نمی‌دهیم (``None``): «۱ از ۲ = ۵۰٪» آدم را گمراه می‌کند.
"""
from __future__ import annotations

from django.db.models import Count, Exists, OuterRef, Q

from apps.growth_engine.leads.choices import LeadStatus
from apps.growth_engine.leads.models import Lead
from apps.growth_engine.outreach.models import Channel, ItemStatus, OutreachItem

MIN_SAMPLE = 10
#: پیام واقعاً رفته است («ناموفق» و «در حال ارسال» نه)
SENT = (ItemStatus.SENT, ItemStatus.MANUAL_SENT, ItemStatus.HANDED_OFF)
WON = (LeadStatus.WON,)
INTERESTED = (LeadStatus.INTERESTED, LeadStatus.DEMO_SCHEDULED, LeadStatus.NEGOTIATION, *WON)
REPLIED = (LeadStatus.REPLIED, LeadStatus.NOT_INTERESTED, *INTERESTED)
AFTER_CONTACT = (LeadStatus.CONTACTED, LeadStatus.REPLIED, *INTERESTED)


def rate(part: int, whole: int) -> int | None:
    """درصدِ گردشده؛ نمونهٔ کوچک ⇒ None (صفحه می‌نویسد «هنوز کم است»)."""
    return round(part * 100 / whole) if whole >= MIN_SAMPLE else None


def _row(contacted: int, replied: int, interested: int, won: int) -> dict:
    """یک سطرِ شمارش به‌همراهِ سه نرخ."""
    return {
        "contacted": contacted, "replied": replied, "interested": interested, "won": won,
        "reply_rate": rate(replied, contacted), "interest_rate": rate(interested, contacted), "win_rate": rate(won, contacted),
    }


def summary() -> dict:
    """``{"total": سطر, "by_channel": [سطر + key/label], "min_sample"}`` روی لیدهای بایگانی‌نشده."""
    sent = OutreachItem.objects.filter(lead_id=OuterRef("pk"), status__in=SENT)
    leads = Lead.objects.filter(is_archived=False).filter(Q(status__in=AFTER_CONTACT) | Exists(sent))
    total = leads.aggregate(
        contacted=Count("id"), replied=Count("id", filter=Q(status__in=REPLIED)),
        interested=Count("id", filter=Q(status__in=INTERESTED)), won=Count("id", filter=Q(status__in=WON)),
    )
    rows = (
        OutreachItem.objects.filter(status__in=SENT, lead__is_archived=False).order_by().values("channel")
        .annotate(
            contacted=Count("lead", distinct=True), replied=Count("lead", distinct=True, filter=Q(lead__status__in=REPLIED)),
            interested=Count("lead", distinct=True, filter=Q(lead__status__in=INTERESTED)), won=Count("lead", distinct=True, filter=Q(lead__status__in=WON)),
        )
    )
    labels = dict(Channel.choices)
    channels = [{"key": r.pop("channel") or Channel.CONTACT_FORM.value, **_row(**r)} for r in rows]
    for row in channels:
        row["label"] = labels.get(row["key"], row["key"])
    channels.sort(key=lambda r: (-(r["reply_rate"] if r["reply_rate"] is not None else -1), -r["contacted"]))
    return {"total": _row(**total), "by_channel": channels, "min_sample": MIN_SAMPLE}
