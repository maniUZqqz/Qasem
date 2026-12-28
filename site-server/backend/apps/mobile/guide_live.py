"""تماسِ زنده و کارتِ «چه کسی پشتِ خط است»، فقط از دادهٔ همان فروشگاه؛ هیچ درخواستِ هوش مصنوعی در این‌جا نیست.

گوشیِ یک فروشگاه = گوشیِ کاربری که مالک یا عضوِ آن است. کسی که عضوِ چند فروشگاه است، تماسش فقط به خودش نشان داده می‌شود تا
تماسِ یک فروشگاه به همکارانِ فروشگاهِ دیگر نرسد. توابع: visible_devices، current_call، caller_card، contacts.
"""
from __future__ import annotations

from datetime import timedelta

from django.db.models import Q
from django.utils import timezone

from apps.stores import access

from . import phone
from .models import CallGuideSession, MobileCall, MobileDevice

#: تماسی که بیش از این «زنده» مانده، تمام شده و گوشی خبرش را نرسانده
LIVE_WINDOW = timedelta(minutes=60)


def visible_devices(store, user) -> list[int]:
    """شناسهٔ گوشی‌هایی که تماس‌شان در این فروشگاه به این کاربر نشان داده می‌شود."""
    members = {store.owner_id} | set(store.memberships.filter(is_active=True).values_list("user_id", flat=True))
    out = []
    for device in MobileDevice.objects.filter(revoked_at__isnull=True, user_id__in=members).select_related("user"):
        if device.user_id == getattr(user, "pk", None) or access.stores_for(device.user).count() == 1:
            out.append(device.pk)
    return out


def current_call(store, user) -> MobileCall | None:
    """تازه‌ترین تماسِ زنده‌ای که هنوز فروشنده «تمامش» نکرده."""
    done = CallGuideSession.objects.filter(Q(ended_at__isnull=False) | ~Q(store=store), call__isnull=False).values("call_id")
    return (MobileCall.objects.filter(device_id__in=visible_devices(store, user), live=True,
                                      started_at__gte=timezone.now() - LIVE_WINDOW)
            .exclude(pk__in=done).order_by("-started_at", "-id").first())


def call_brief(call: MobileCall | None) -> dict | None:
    """خلاصهٔ تماسِ زنده برای صفحه."""
    if call is None:
        return None
    return {"uid": str(call.uid), "number": phone.national(call.number), "direction": call.direction, "started_at": call.started_at,
            "name": call.contact_name}


def _matching(queryset, k: str) -> list:
    """ردیف‌هایی که ده رقمِ آخرِ تلفنشان یکی است (شماره‌ها با شکل‌های گوناگون ذخیره شده‌اند)."""
    if len(k) < 7:
        return []
    ids = [pk for pk, raw in queryset.exclude(phone="").values_list("pk", "phone").iterator(chunk_size=1000) if phone.key(raw) == k]
    return list(queryset.filter(pk__in=ids[:20]))


def caller_card(store, user, *, number: str = "", customer=None, prospect=None, call: MobileCall | None = None) -> dict:
    """نام، سفارش‌های آخر، تماس‌های قبلی و قول‌های داده‌شده. «قول» یعنی آنچه در تماس‌های قبلی ثبت شده، نه اینکه انجام نشده."""
    from apps.customers.models import Customer, Order
    from apps.customers.outreach import Prospect

    number = number or (call.number if call else "") or getattr(customer, "phone", "") or getattr(prospect, "phone", "")
    norm = phone.normalize(number)
    k = phone.key(norm)
    customers = [customer] if customer else _matching(Customer.objects.filter(store=store), k)
    prospects = [prospect] if prospect else _matching(Prospect.objects.filter(store=store), k)
    customer = next((c for c in customers if c.name), customers[0] if customers else None)
    prospect = prospects[0] if prospects else None
    name = (customer.name if customer else "") or (prospect.person or prospect.company if prospect else "") \
        or (call.contact_name if call else "")

    orders = []
    if customers:
        qs = (Order.objects.filter(store=store, customer__in=customers).prefetch_related("items__product").order_by("-created_at")[:3])
        for o in qs:
            items = list(o.items.all())
            orders.append({"id": o.pk, "at": o.created_at, "status": o.get_status_display(), "total": int(o.total or 0),
                           "items": [f"{i.product.name} × {i.quantity}" for i in items[:3]],
                           "product_id": items[0].product_id if items else None})

    calls, promises = [], []
    sessions = []
    if norm:
        sessions = list(CallGuideSession.objects.filter(store=store, number=norm).exclude(call_id=call.pk if call else None)
                        .prefetch_related("taps").order_by("-started_at")[:3]) if call else list(
            CallGuideSession.objects.filter(store=store, number=norm).prefetch_related("taps").order_by("-started_at")[:3])
        past = MobileCall.objects.filter(number=norm, device_id__in=visible_devices(store, user))
        if call:
            past = past.exclude(pk=call.pk)
        for c in past.order_by("-started_at")[:4]:
            calls.append({"at": c.started_at, "duration_s": c.duration_s, "direction": c.direction, "summary": c.summary,
                          "notes": "", "outcome": "", "objections": []})
            promises += [{"text": str(t), "at": c.started_at} for t in (c.commitments or [])[:3]]
    for s in sessions:
        calls.append({"at": s.started_at, "duration_s": 0, "direction": "", "summary": "", "notes": s.notes,
                      "outcome": s.get_outcome_display() if s.outcome else "", "objections": [t.title for t in s.taps.all()]})
    calls.sort(key=lambda c: c["at"], reverse=True)
    if prospect and prospect.next_action:
        promises.insert(0, {"text": prospect.next_action, "at": prospect.next_action_at})

    return {
        "number": phone.national(norm) if norm else "", "name": name, "known": bool(customer or prospect),
        "customer_id": customer.pk if customer else None, "prospect_id": prospect.pk if prospect else None,
        "prospect": ({"company": prospect.company, "stage": prospect.get_stage_display(), "last_outcome": prospect.last_outcome,
                      "notes": prospect.notes[:300]} if prospect else None),
        "orders": orders, "calls": calls[:4], "promises": promises[:4],
    }


def contacts(store, q: str) -> list[dict]:
    """جست‌وجوی مشتری و سرنخِ فروش برای شروعِ دستیِ تماس (نام یا بخشی از شماره)."""
    from apps.customers.models import Customer
    from apps.customers.outreach import Prospect

    q = str(q or "").strip()
    digits = phone.ascii_digits(q).replace(" ", "")
    customers = Customer.objects.filter(store=store)
    prospects = Prospect.objects.filter(store=store)
    if q:
        customers = customers.filter(Q(name__icontains=q) | Q(phone__icontains=digits))
        prospects = prospects.filter(Q(company__icontains=q) | Q(person__icontains=q) | Q(phone__icontains=digits))
    out = [{"kind": "customer", "id": c.pk, "name": c.name or "مشتریِ بی‌نام", "phone": c.phone}
           for c in customers.order_by("-updated_at")[:10]]
    out += [{"kind": "prospect", "id": p.pk, "name": " — ".join(x for x in (p.company, p.person) if x), "phone": p.phone}
            for p in prospects.order_by("-updated_at")[:10]]
    return out
