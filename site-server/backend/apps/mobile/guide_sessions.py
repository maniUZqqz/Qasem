"""ذخیرهٔ تماسِ راهنمایی‌شده (یادداشت، نتیجه، دکمه‌ها) و گزارشِ «مشتری‌ها چه می‌گویند».

ذخیره «کلِ وضعِ تماس» است و با `client_key` تکرارش بی‌خطر است، تا بعد از قطعِ اینترنت همان را دوباره بفرستیم.
توابع: sync، session_dict، report، for_call.
"""
from __future__ import annotations

import uuid
from collections import defaultdict
from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from apps.stores import access

from . import calls, guide_live, phone
from .models import CallGuideSession, CallGuideTap, MobileCall


def _find_call(store, user, session) -> MobileCall | None:
    """تماسی که گوشی برای همین شماره و همین حوالی ثبت کرده (شروعِ دستی پیش از رسیدنِ خبرِ گوشی)."""
    if not session.number:
        return None
    window = timedelta(minutes=10)
    return (MobileCall.objects.filter(device_id__in=guide_live.visible_devices(store, user), number=session.number,
                                      started_at__gte=session.started_at - window, started_at__lte=session.started_at + window)
            .exclude(guide_sessions__isnull=False).order_by("-started_at").first())


@transaction.atomic
def sync(store, user, client_key, data: dict) -> CallGuideSession:
    """وضعِ یک تماس را می‌سازد یا به‌روز می‌کند. شناسه‌های بیرون از این فروشگاه نادیده گرفته می‌شوند. ValueError: دادهٔ بد."""
    from apps.customers.models import Customer
    from apps.products.models import Product

    key = uuid.UUID(str(client_key))
    session = CallGuideSession.objects.select_for_update().filter(client_key=key).first()
    if session is not None and session.store_id != store.pk:
        raise LookupError
    if session is None:
        session = CallGuideSession(store=store, client_key=key, user=user,
                                   started_at=calls.parse_time(data.get("started_at")))
    session.number = phone.normalize(data.get("number"))[:20] or session.number
    session.name = str(data.get("name") or session.name or "")[:200]
    for field, model in (("customer_id", Customer), ("product_id", Product)):
        value = str(data.get(field) or "")
        if value.isdigit():
            row = model.objects.filter(pk=int(value), store=store).first()
            if row is not None:
                setattr(session, field, row.pk)
    if "notes" in data:
        session.notes = str(data.get("notes") or "")[:4000]
    if "outcome" in data:
        outcome = str(data.get("outcome") or "")
        if outcome and outcome not in CallGuideSession.Outcome.values:
            raise ValueError("نتیجهٔ تماس ناشناخته است.")
        session.outcome = outcome
    if data.get("ended") and session.ended_at is None:
        session.ended_at = timezone.now()
    if session.call_id is None:
        uid = str(data.get("call_uid") or "")
        if uid:
            try:
                session.call = MobileCall.objects.filter(uid=uuid.UUID(uid),
                                                         device_id__in=guide_live.visible_devices(store, user)).first()
            except ValueError:
                pass
        if session.call is None:
            session.call = _find_call(store, user, session)
    session.save()
    taps = data.get("taps")
    if isinstance(taps, list):
        keep = []
        for t in taps[:60]:
            if not isinstance(t, dict) or not str(t.get("key") or "").strip():
                continue
            tap_key = str(t["key"])[:40]
            keep.append(tap_key)
            CallGuideTap.objects.update_or_create(
                session=session, key=tap_key,
                defaults={"title": str(t.get("title") or "")[:120], "answer": str(t.get("answer") or "")[:500]},
                create_defaults={"title": str(t.get("title") or "")[:120], "answer": str(t.get("answer") or "")[:500],
                                 "at": calls.parse_time(t.get("at"))})
        session.taps.exclude(key__in=keep).delete()
    return session


def session_dict(s: CallGuideSession) -> dict:
    """یک تماسِ راهنمایی‌شده برای نمایش."""
    return {"client_key": str(s.client_key), "number": phone.national(s.number) if s.number else "", "name": s.name,
            "started_at": s.started_at, "ended_at": s.ended_at, "outcome": s.outcome,
            "outcome_label": s.get_outcome_display() if s.outcome else "", "notes": s.notes,
            "call_uid": str(s.call.uid) if s.call_id else None,
            "taps": [{"key": t.key, "title": t.title, "answer": t.answer, "at": t.at} for t in s.taps.all()]}


def for_call(user, call: MobileCall) -> list[dict]:
    """یادداشت‌های «راهنمای تماس» ِ یک تماس، فقط از فروشگاه‌هایی که این کاربر به گفتگوهایشان دسترسی دارد."""
    out = []
    for s in call.guide_sessions.select_related("store", "call").prefetch_related("taps"):
        if access.can(user, s.store, access.CONVERSATIONS, write=False):
            out.append(session_dict(s))
    return out


def report(store, days: int = 90) -> dict:
    """شمارشِ صادقانه از ردیف‌های واقعی: چه گفته شد، چند بار، و از تماس‌های نتیجه‌دار چند تا به فروش رسید."""
    since = timezone.now() - timedelta(days=days)
    sessions = CallGuideSession.objects.filter(store=store, started_at__gte=since)
    outcomes = defaultdict(int)
    for value in sessions.values_list("outcome", flat=True):
        outcomes[value or "none"] += 1
    objections: dict[str, dict] = {}
    for tap in (CallGuideTap.objects.filter(session__store=store, session__started_at__gte=since)
                .select_related("session").order_by("at")):
        o = objections.setdefault(tap.key, {"key": tap.key, "title": tap.title, "count": 0, "decided": 0, "sales": 0, "answers": {}})
        a = o["answers"].setdefault(tap.answer, {"answer": tap.answer, "count": 0, "decided": 0, "sales": 0})
        o["title"] = tap.title
        for row in (o, a):
            row["count"] += 1
            # «جواب نداد» نتیجهٔ گفتگو نیست
            if tap.session.outcome in ("sale", "followup", "no"):
                row["decided"] += 1
            if tap.session.outcome == "sale":
                row["sales"] += 1
    rows = sorted(objections.values(), key=lambda o: (-o["count"], o["title"]))
    for o in rows:
        o["answers"] = sorted(o["answers"].values(), key=lambda a: (-a["sales"], -a["count"]))[:3]
    return {"days": days, "calls": sum(outcomes.values()), "outcomes": dict(outcomes), "objections": rows[:20]}
