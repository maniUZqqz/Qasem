"""APIِ «راهنمای زندهٔ تماس» زیرِ /api/v1/stores/<store_id>/call-guide/ (ورودِ پنل).

دسترسی مثلِ همسایه‌اش «بازاریابی تلفنی» با `access.get_store(..., CONVERSATIONS)`: غیرعضو ۴۰۴، عضوِ بی‌اجازه ۴۰۳.
هیچ‌کدام پیامک نمی‌فرستد، تماس نمی‌گیرد و وسطِ تماس سراغِ هوش مصنوعی نمی‌رود.
"""
from __future__ import annotations

import uuid

from django.utils import timezone
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.stores import access

from . import guide_ai, guide_live, guide_playbook, guide_sessions, products
from .models import CallGuideSession, MobileCall


def _uuid(value):
    """شناسهٔ تماس یا None."""
    try:
        return uuid.UUID(str(value or ""))
    except ValueError:
        return None


def _int(value) -> int | None:
    """عددِ صحیحِ مثبت یا None."""
    value = str(value or "")
    return int(value) if value.isdigit() and len(value) < 12 else None


class GuideView(APIView):
    """پایهٔ همه: فروشگاه را با دسترسیِ «گفتگوها» می‌دهد."""

    permission_classes = [IsAuthenticated]

    def store(self, store_id, *, write: bool = False):
        """فروشگاه یا ۴۰۴/۴۰۳."""
        return access.get_store(self.request.user, store_id, access.CONVERSATIONS, write=write)

    def product(self, store, value):
        """محصولِ همین فروشگاه (یا None)."""
        from apps.products.models import Product

        pk = _int(value)
        if pk is None:
            return None
        return (Product.objects.filter(store=store, pk=pk).select_related("store", "mobile_pricing")
                .prefetch_related("attributes", "variants").first())


class LiveView(GuideView):
    """GET: همه‌چیزِ صفحهٔ تماس در یک درخواست: تماسِ زنده، کارتِ مشتری، جمله‌ها و محصول‌ها."""

    def get(self, request, store_id):
        """?call= ، ?customer= ، ?prospect= ، ?number= برای تماسِ دستی؛ بدونِ آن‌ها تماسِ زندهٔ گوشی. ?product= محصولِ صحبت."""
        from apps.customers.models import Customer
        from apps.customers.outreach import Prospect
        from apps.products.models import Product

        store = self.store(store_id)
        q = request.query_params
        customer = Customer.objects.filter(store=store, pk=_int(q.get("customer"))).first() if _int(q.get("customer")) else None
        prospect = Prospect.objects.filter(store=store, pk=_int(q.get("prospect"))).first() if _int(q.get("prospect")) else None
        number = str(q.get("number") or "")[:40]
        call = None
        if _uuid(q.get("call")):                       # تماسی که صفحه همین حالا رویش است (شاید دیگر زنده نباشد)
            call = MobileCall.objects.filter(uid=_uuid(q.get("call")), device_id__in=guide_live.visible_devices(store, request.user)).first()
        elif not (customer or prospect or number):
            call = guide_live.current_call(store, request.user)
        caller = None
        if call or customer or prospect or number:
            caller = guide_live.caller_card(store, request.user, number=number, customer=customer, prospect=prospect, call=call)
        product = self.product(store, q.get("product"))
        if product is None and q.get("product") != "0" and caller:
            last = next((o["product_id"] for o in caller["orders"] if o["product_id"]), None)
            product = self.product(store, last)
        direction = str(q.get("direction") or "") or (call.direction if call else ("out" if (customer or prospect or number) else "in"))
        book = guide_playbook.render(store, product, name=caller["name"] if caller else "", direction=direction)
        chips = [{"id": p["id"], "name": p["name"]} for p in
                 Product.objects.filter(store=store, is_available=True).order_by("-updated_at").values("id", "name")[:30]]
        if product and not any(c["id"] == product.pk for c in chips):
            chips.insert(0, {"id": product.pk, "name": product.name})
        shop = book["shop"]
        reminders = [{"label": label, "text": shop[key]} for key, label in
                     (("always_say", "همیشه بگویید"), ("sale_terms", "شرایطِ فروش"), ("limits", "محدودیت‌ها")) if shop.get(key)]
        if shop.get("never_say"):
            reminders.append({"label": "هرگز نگویید", "text": "، ".join(shop["never_say"])})
        return Response({
            "server_now": timezone.now(), "call": guide_live.call_brief(call), "caller": caller, "sections": book["sections"],
            "product": {"id": product.pk, "name": product.name} if product else None, "products": chips, "reminders": reminders,
            "ai": guide_ai.state_of(store), "can_edit": access.can(request.user, store, access.CONVERSATIONS),
        })


class PollView(GuideView):
    """GET: فقط «تماسِ تازه‌ای هست؟»؛ سبک، چون صفحه هر چند ثانیه می‌پرسد."""

    def get(self, request, store_id):
        """تماسِ زنده یا null."""
        store = self.store(store_id)
        return Response({"call": guide_live.call_brief(guide_live.current_call(store, request.user)), "server_now": timezone.now()})


class ContactsView(GuideView):
    """GET ?q= : مشتری و سرنخ برای شروعِ دستیِ تماس."""

    def get(self, request, store_id):
        """تا ۲۰ نتیجه."""
        return Response({"results": guide_live.contacts(self.store(store_id), request.query_params.get("q"))})


class ProductsView(GuideView):
    """GET ?q= : جست‌وجوی محصول‌های همین فروشگاه."""

    def get(self, request, store_id):
        """نام و شناسه؛ قیمتِ تمام‌شده و سود بیرون نمی‌رود."""
        from apps.products.models import Product

        store = self.store(store_id)
        qs = Product.objects.filter(store=store, is_available=True)
        for term in products.normalize_query(request.query_params.get("q")).split()[:5]:
            cond = None
            for v in products.term_variants(term):
                part = qs.filter(name__icontains=v) | qs.filter(sku__icontains=v)
                cond = part if cond is None else cond | part
            if cond is not None:
                qs = cond
        return Response({"results": list(qs.order_by("-updated_at").values("id", "name")[:20])})


class LinesView(GuideView):
    """GET: همهٔ سطرها (با پنهان‌ها) برای ویرایش. PUT: ویرایشِ یک سطر."""

    def get(self, request, store_id):
        """?product= برای دیدن و ویرایشِ متن‌های همان محصول."""
        store = self.store(store_id)
        product = self.product(store, request.query_params.get("product"))
        book = guide_playbook.render(store, product, name="{مشتری}", include_hidden=True)
        return Response({"sections": book["sections"], "product": {"id": product.pk, "name": product.name} if product else None,
                         "can_edit": access.can(request.user, store, access.CONVERSATIONS), "ai": guide_ai.state_of(store)})

    def put(self, request, store_id):
        """{section, key, product?, title?, text?, hidden?}؛ text خالی = جملهٔ آماده."""
        store = self.store(store_id, write=True)
        data = request.data
        product = self.product(store, data.get("product"))
        if data.get("product") and product is None:
            return Response({"detail": "این محصول در این فروشگاه نیست."}, status=404)
        try:
            row = guide_playbook.save_line(store, request.user, section=str(data.get("section") or ""), key=data.get("key"),
                                           product=product, title=data.get("title"), text=data.get("text"), hidden=data.get("hidden"))
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=400)
        warnings = []
        # متنی که جای‌خالیِ محصول دارد و برای «همهٔ محصول‌ها» ذخیره شده، بدونِ محصول قابلِ سنجیدن نیست
        general = row is not None and product is None and ("{قیمت}" in row.text or "{محصول}" in row.text)
        if row is not None and row.text and row.section != "benefit" and not general:
            book = guide_playbook.render(store, product, include_hidden=True)
            line = next((ln for ln in book["sections"][row.section] if ln["key"] == row.key), None)
            warnings = line["warnings"] if line else []
        return Response({"ok": True, "key": row.key if row else data.get("key"), "warnings": warnings})


class PrepareView(GuideView):
    """POST {product?}: «جواب‌های بهتر» را با هوش مصنوعی در صف می‌گذارد."""

    def post(self, request, store_id):
        """همان لحظه برمی‌گردد؛ وضعیت در پاسخ و در live/."""
        store = self.store(store_id, write=True)
        product = self.product(store, request.data.get("product"))
        if request.data.get("product") and product is None:
            return Response({"detail": "این محصول در این فروشگاه نیست."}, status=404)
        return Response({"ai": guide_ai.request(store, product)}, status=202)


class SessionView(GuideView):
    """PUT: ذخیرهٔ کلِ وضعِ یک تماس (یادداشت، نتیجه، دکمه‌ها)؛ تکرارش بی‌خطر است."""

    def put(self, request, store_id, client_key):
        """کلید را مرورگر می‌سازد."""
        store = self.store(store_id, write=True)
        try:
            session = guide_sessions.sync(store, request.user, client_key, request.data)
        except LookupError:
            return Response({"detail": "پیدا نشد."}, status=404)
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=400)
        return Response(guide_sessions.session_dict(session))


class SessionsView(GuideView):
    """GET: تماس‌های اخیر با یادداشت‌هایشان."""

    def get(self, request, store_id):
        """۳۰ تماسِ آخر."""
        store = self.store(store_id)
        qs = CallGuideSession.objects.filter(store=store).select_related("call").prefetch_related("taps")[:30]
        return Response({"results": [guide_sessions.session_dict(s) for s in qs]})


class ReportView(GuideView):
    """GET: پرتکرارترین حرف‌های مشتری و جواب‌هایی که به فروش رسید (شمارش از ردیف‌های واقعی)."""

    def get(self, request, store_id):
        """۹۰ روزِ اخیر."""
        return Response(guide_sessions.report(self.store(store_id)))
