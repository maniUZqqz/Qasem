"""هشدارهای درون‌برنامه‌ای (فقط داخلِ پنل؛ هیچ پیام/ایمیل/پیامکی بیرون نمی‌رود) از روی دادهٔ جاری.

هشدارها ذخیره نمی‌شوند؛ هر بار از وضعیتِ پرونده‌ها، پرداخت‌ها، اعتبارهای اسنادی، تعهدهای ارزی، محموله‌ها، سررسیدِ کارتِ بازرگانی و تازگیِ
نرخ‌ها و پارامترها محاسبه می‌شوند. هر کاربر می‌تواند یک هشدار را «دیدم» کند (`AlertAck`)؛ تا دلیلِ آن عوض نشود یا تاریخِ `until` نرسد پنهان می‌ماند.
سطح‌ها: danger (گذشته/فوری)، warn (نزدیک)، info (یادآوری).
"""
from __future__ import annotations

import datetime as dt

from django.utils import timezone

from . import params, services
from .models_core import (
    AlertAck, CurrencyCommitment, Deal, DealDocument, ExchangeRate, LetterOfCredit, Party, PartyNote, Payment, Shipment, TariffEntry,
)
from .models_ext import Rfq, TradeFair

LEVELS = {"danger": 0, "warn": 1, "info": 2}
#: سقفِ «هشدار چند روز زودتر» (۱۰ سال). مقدارِ بزرگ‌تر در دیتابیس (از نسخه‌های پیش از اعتبارسنجی) به همین سقف بریده می‌شود تا `date + timedelta` سرریز نکند
MAX_AHEAD_DAYS = 3650
DEFAULT_AHEAD_DAYS = 7


def ahead_days(settings_obj) -> int:
    """«هشدار چند روز زودتر» را از تنظیماتِ فروشگاه می‌خواند و در بازهٔ [۰، MAX_AHEAD_DAYS] نگه می‌دارد.

    مقدارِ خالی/خراب/منفی ⇒ پیش‌فرض (۷ روز)؛ مقدارِ بسیار بزرگِ ذخیره‌شده ⇒ سقف. «۰» معتبر است (فقط گذشته‌ها هشدار می‌شوند). هرگز استثنا نمی‌دهد.
    """
    raw = getattr(settings_obj, "alert_days_ahead", None)
    try:
        n = int(raw)
    except (TypeError, ValueError, OverflowError):
        return DEFAULT_AHEAD_DAYS
    return DEFAULT_AHEAD_DAYS if n < 0 else min(n, MAX_AHEAD_DAYS)


def _a(key, level, kind, title, detail="", due_on=None, deal=None, **link) -> dict:
    """ساختِ یک هشدار: کلیدِ یکتا، سطح، نوع، عنوان، توضیح، سررسید و پیوند به پرونده/موضوع."""
    return {"key": key, "level": level, "kind": kind, "title": title, "detail": detail, "due_on": due_on,
            "deal_id": deal.pk if deal else None, "deal_number": deal.number if deal else "", "link": link}


def _level_for(due: dt.date, today: dt.date, ahead: int) -> str | None:
    """گذشته ⇒ danger؛ تا `ahead` روزِ دیگر ⇒ warn؛ وگرنه None."""
    if due < today:
        return "danger"
    if due <= today + dt.timedelta(days=ahead):
        return "warn"
    return None


def _fair_and_rfq_alerts(store, today: dt.date, ahead: int) -> list[dict]:
    """هشدارهای نمایشگاه (نزدیک‌شدن، ثبتِ نتیجه پس از پایان) و استعلام (مهلتِ پاسخِ گذشته، پیشنهادِ آمادهٔ مقایسه)."""
    out: list[dict] = []
    for f in TradeFair.objects.filter(store=store, status__in=("registered", "attending")):
        end = f.end_on or f.start_on
        if f.start_on and today <= f.start_on <= today + dt.timedelta(days=ahead * 4):
            out.append(_a(f"fair-soon:{f.pk}", "info", "fair_soon", f"نمایشگاهِ «{f}» تا {services.fa_digits((f.start_on - today).days)} روزِ دیگر شروع می‌شود؛ کاتالوگ، نمونه و قرارِ ملاقات‌ها را آماده کنید",
                          f.city, f.start_on, None, fair_id=f.pk))
        elif end and end < today:
            out.append(_a(f"fair-result:{f.pk}", "info", "fair_result", f"نمایشگاهِ «{f}» تمام شده؛ نتیجه (تماس‌ها و سرنخ‌ها) را ثبت و وضعیت را «شرکت کردیم» کنید", "", end, None, fair_id=f.pk))
    for r in Rfq.objects.filter(store=store, status__in=("sent", "comparing")).select_related("deal"):
        if r.due_on and r.due_on < today:
            n = r.offers.count()
            out.append(_a(f"rfq-late:{r.pk}", "warn", "rfq_due", f"مهلتِ پاسخِ استعلامِ {r.number} گذشته" + (" و هنوز پیشنهادی نرسیده" if not n else "؛ مقایسه و انتخاب را انجام دهید"),
                          r.title[:80], r.due_on, r.deal, rfq_id=r.pk))
    return out


def compute_alerts(store, user=None, today: dt.date | None = None) -> list[dict]:
    """همهٔ هشدارهای فعالِ فروشگاه، مرتب‌شده بر پایهٔ سطح و سررسید. اگر `user` داده شود، هشدارهای «دیدم»شده حذف می‌شوند."""
    today = today or timezone.localdate()
    s = params.peek_settings(store)  # فقط خواندن: GET روی داشبورد/هشدار نباید ردیفِ تنظیمات بسازد
    ahead = ahead_days(s)  # بریده‌شده در [۰، ۳۶۵۰]؛ مقدارِ سرریزکنندهٔ ذخیره‌شده ۵۰۰ نمی‌سازد
    out: list[dict] = []
    open_deals = Deal.objects.filter(store=store, status="open")

    for deal in open_deals:
        for stage in deal.stages.filter(status__in=("active", "blocked")):
            title = (services._stage_title(deal, stage.key))
            if stage.status == "blocked":
                out.append(_a(f"stage-blocked:{deal.pk}:{stage.key}", "warn", "stage_blocked", f"مرحلهٔ «{title}» مسدود است", stage.blocked_reason, stage.due_on, deal))
            if stage.due_on:
                lv = _level_for(stage.due_on, today, ahead)
                if lv:
                    out.append(_a(f"stage-due:{deal.pk}:{stage.key}:{stage.due_on}", lv, "stage_due",
                                  f"مرحلهٔ «{title}» " + ("از سررسید گذشته" if lv == "danger" else "به سررسید نزدیک است"), "", stage.due_on, deal))
        if deal.registration_expires_on:
            lv = _level_for(deal.registration_expires_on, today, ahead * 4)
            if lv:
                out.append(_a(f"reg-exp:{deal.pk}", lv, "registration_expiry", "اعتبارِ ثبت سفارش رو به پایان است" if lv == "warn" else "ثبت سفارش منقضی شده است",
                              deal.registration_no, deal.registration_expires_on, deal))
        for t in deal.tasks.filter(done=False, due_on__isnull=False):
            lv = _level_for(t.due_on, today, ahead)
            if lv:
                out.append(_a(f"task:{t.pk}", lv, "task_due", f"کار: {t.title[:90]}", "", t.due_on, deal))
    for d in DealDocument.objects.filter(deal__store=store, deal__status="open", expires_on__isnull=False).exclude(status="not_needed").select_related("deal"):
        lv = _level_for(d.expires_on, today, ahead * 2)
        if lv:
            out.append(_a(f"doc-exp:{d.pk}", lv, "document_expiry", f"اعتبارِ سند «{d.title or d.kind}» " + ("تمام شده" if lv == "danger" else "رو به پایان است"), d.number, d.expires_on, d.deal))

    for lc in LetterOfCredit.objects.filter(store=store).exclude(status__in=("paid", "closed", "expired", "draft")).select_related("deal"):
        for field, label in (("expiry_date", "انقضای اعتبار اسنادی"), ("latest_shipment_date", "آخرین مهلتِ بارگیریِ اعتبار اسنادی")):
            due = getattr(lc, field)
            lv = _level_for(due, today, ahead) if due else None
            if lv:
                out.append(_a(f"lc-{field}:{lc.pk}", lv, "lc", label, lc.lc_number, due, lc.deal))

    for p in Payment.objects.filter(store=store, status="planned", due_on__isnull=False).select_related("deal", "currency"):
        lv = _level_for(p.due_on, today, ahead)
        if lv:
            what = "پرداخت" if p.direction == "out" else "دریافت"
            out.append(_a(f"pay:{p.pk}", lv, "payment_due", f"{what} {p.get_kind_display()} {services.fa_amount(p.amount)} {p.currency.code if p.currency_id else ''}".strip() +
                          (" عقب افتاده" if lv == "danger" else " نزدیک است"), p.reference, p.due_on, p.deal))

    for c in CurrencyCommitment.objects.filter(store=store).select_related("deal", "currency"):
        if c.remaining <= 0 or not c.due_on:
            continue
        lv = _level_for(c.due_on, today, ahead * 4)
        if lv:
            out.append(_a(f"fx:{c.pk}", lv, "currency_commitment", f"تعهدِ ارزی {services.fa_amount(c.remaining)} {c.currency.code if c.currency_id else ''} " + ("از مهلت گذشته" if lv == "danger" else "به مهلت نزدیک است"),
                          c.declaration_no, c.due_on, c.deal))

    for sh in Shipment.objects.filter(store=store).exclude(status__in=("delivered", "cancelled", "cleared")).select_related("deal"):
        if sh.eta and not sh.ata:
            if sh.eta < today and sh.status not in ("arrived", "customs"):
                out.append(_a(f"ship-late:{sh.pk}", "warn", "shipment_late", f"محمولهٔ {sh.number} از موعدِ رسیدن (ETA) گذشته و هنوز نرسیده", sh.transport_doc_no, sh.eta, sh.deal))
            elif today <= sh.eta <= today + dt.timedelta(days=ahead):
                out.append(_a(f"ship-soon:{sh.pk}", "info", "shipment_soon", f"محمولهٔ {sh.number} تا {services.fa_digits((sh.eta - today).days)} روزِ دیگر می‌رسد؛ ترخیص‌کار را هماهنگ کنید", sh.transport_doc_no, sh.eta, sh.deal))

    if s.commercial_card_expiry:
        lv = _level_for(s.commercial_card_expiry, today, 60)
        if lv:
            out.append(_a("card-expiry", lv, "commercial_card", "کارتِ بازرگانی منقضی شده؛ بدونِ آن ثبت سفارش و ترخیص ممکن نیست" if lv == "danger" else "کارتِ بازرگانی به پایانِ اعتبار نزدیک است؛ تمدید را زود شروع کنید",
                          s.commercial_card_no, s.commercial_card_expiry))
    else:
        out.append(_a("card-missing", "info", "commercial_card", "سررسیدِ کارتِ بازرگانی را در تنظیماتِ تجارت ثبت کنید تا پیش از انقضا هشدار بگیرید"))

    used = set(open_deals.exclude(currency__code="IRR").values_list("currency__code", flat=True))
    for code in sorted(c for c in used if c):
        r = ExchangeRate.objects.filter(store=store, currency__code=code).first()
        if r is None:
            out.append(_a(f"rate-missing:{code}", "info", "rate_stale", f"برای {code} هنوز نرخی ثبت نکرده‌اید"))
        elif (today - r.as_of.date()).days > 7:
            out.append(_a(f"rate-stale:{code}", "info", "rate_stale", f"نرخِ {code} {services.fa_digits((today - r.as_of.date()).days)} روز قدیمی است", r.source, r.as_of.date()))

    for note in PartyNote.objects.filter(party__store=store, done=False, next_action_on__isnull=False, next_action_on__lte=today + dt.timedelta(days=ahead)).select_related("party"):
        lv = "danger" if note.next_action_on < today else "info"
        out.append(_a(f"followup:{note.pk}", lv, "followup", f"پیگیری «{note.party}»: {note.next_action[:80]}", "", note.next_action_on, None, party_id=note.party_id))

    stale = TariffEntry.objects.filter(store=store).filter(last_checked__isnull=True).count() + TariffEntry.objects.filter(store=store, last_checked__lt=today - dt.timedelta(days=90)).count()
    if stale:
        out.append(_a("tariff-stale", "info", "tariff_stale", f"{services.fa_digits(stale)} ردیفِ تعرفه بیش از ۹۰ روز بررسی نشده (یا تاریخ ندارد)؛ پیش از تکیه بر آن‌ها با تعرفهٔ جاری بسنجید"))
    pstale = params.stale_report(today)
    if pstale:
        out.append(_a("params-stale", "info", "param_stale", f"{services.fa_digits(len(pstale))} پارامترِ مقرراتی حدسی است یا مدت‌هاست بررسی نشده (مثل نرخِ ارزش‌افزوده)", "، ".join(x["title"] for x in pstale[:4])))
    unscreened = Party.objects.filter(store=store, is_active=True, status__in=("negotiating", "active"), screening_status="unscreened").count()
    if unscreened:
        out.append(_a("screening-open", "warn", "screening", f"{services.fa_digits(unscreened)} طرفِ فعال/در مذاکره هنوز غربالگریِ انطباق نشده‌اند"))

    out.extend(_fair_and_rfq_alerts(store, today, ahead))

    if user is not None and getattr(user, "pk", None):
        acks = {a.key: a for a in AlertAck.objects.filter(store=store, user=user)}
        out = [a for a in out if not (a["key"] in acks and (acks[a["key"]].until is None or acks[a["key"]].until >= today))]
    out.sort(key=lambda a: (LEVELS[a["level"]], a["due_on"] or dt.date.max, a["key"]))
    return out
