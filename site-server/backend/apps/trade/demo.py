"""«نمونهٔ آموزشی» بخشِ تجارت: دو پروندهٔ پُرشده با دادهٔ فرضی برای یادگیریِ بی‌ریسک.

* صادرات: آبپاش به عراق (همسایه)، حملِ جاده‌ای، پرداختِ ترکیبی (۳۰٪ پیش‌پرداخت)، سه مرحلهٔ اول انجام‌شده، یک پیش‌پرداختِ ثبت‌شده،
  یک محموله و دو هزینه.
* واردات: گرانولِ پلی‌اتیلن از امارات، حملِ دریایی، اعتبارِ اسنادی، دو مرحلهٔ اول انجام‌شده و چک‌لیستِ اسنادِ اعتبار.

همهٔ نام‌ها، شماره‌ها و مبلغ‌ها ساختگی‌اند و با «نمونهٔ آموزشی» (در عنوان) و برچسبِ `demo` (طرف) و پیشوندِ `DEMO-` (کالا) علامت می‌خورند؛
هیچ نرخِ ارزی ساخته نمی‌شود (نرخ‌ها را کاربر خودش ثبت می‌کند). ساخت دوباره‌اجراپذیر است: اگر نمونه باشد چیزی دوباره ساخته نمی‌شود.
`remove_demo` فقط همین ردیف‌های علامت‌دار را پاک می‌کند، نه چیزی از داده‌های واقعیِ فروشگاه را.
"""
from __future__ import annotations

import datetime as dt
from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from . import services
from .models_core import Deal, DealLine, Party, Payment, TradeProduct
from .models_ext import DealCost
from .models_ref import Country, Currency, Incoterm

#: نشانِ نمونه در عنوانِ پرونده‌ها (آزمون و رابط با همین رشته نمونه را می‌شناسند).
DEMO_TAG = "نمونهٔ آموزشی"
#: پیشوندِ کدِ کالاهای نمونه.
DEMO_SKU = "DEMO-"
#: برچسبِ طرف‌های نمونه (در `Party.tags`).
DEMO_PARTY_TAG = "demo"


def demo_deals(store):
    """پرونده‌های نمونهٔ این فروشگاه (عنوان شاملِ «نمونهٔ آموزشی»)."""
    return Deal.objects.filter(store=store, title__contains=DEMO_TAG).order_by("id")


def status(store) -> dict:
    """وضعیتِ نمونه: `{exists, deals:[{id, number, title, direction}]}` (فقط می‌خواند)."""
    rows = [{"id": d.pk, "number": d.number, "title": d.title, "direction": d.direction} for d in demo_deals(store)]
    return {"exists": bool(rows), "deals": rows}


def _complete_first(deal: Deal, user, n: int) -> None:
    """`n` مرحلهٔ اولِ پرونده را «انجام‌شده» می‌کند (با عبور از موانع) و کارهای آن مرحله‌ها را تیک می‌زند؛ بعد از آن مرحلهٔ بعدی فعال می‌شود."""
    for _ in range(n):
        key = deal.stage
        for t in deal.tasks.filter(stage_key=key):
            services.set_task_done(t, user, True)
        services.complete_stage(deal, user, note=f"{DEMO_TAG}: این مرحله برای نمایش انجام‌شده علامت خورده است.", force=True)
        deal.refresh_from_db()


def _line(deal: Deal, order: int, product: TradeProduct, **f) -> DealLine:
    """یک سطرِ کالای نمونه."""
    return DealLine.objects.create(deal=deal, order=order, product=product, hs_code=product.hs_code, unit=product.unit, **f)


@transaction.atomic
def create_demo(store, user) -> dict:
    """دو پروندهٔ نمونه را می‌سازد (اگر پیش‌تر بود هیچ‌چیز ساخته نمی‌شود). خروجی: `{created, exists, deals}`."""
    if demo_deals(store).exists():
        return {"created": False, **status(store)}
    today = timezone.localdate()
    usd = Currency.objects.get(code="USD")
    irr = Currency.objects.filter(code="IRR").first()
    c = {x.iso2: x for x in Country.objects.filter(iso2__in=("IR", "IQ", "AE"))}
    inc = {x.code: x for x in Incoterm.objects.filter(code__in=("FCA", "CFR"))}

    # ---- طرف‌ها (ساختگی)
    buyer = Party.objects.create(store=store, kind="buyer", name_fa="[نمونه] شرکتِ بازرگانیِ بغداد", name_en="Sample Baghdad Trading Co.", country=c.get("IQ"), city="بغداد",
                                 contact_person="آقای نمونه", email="buyer@example.invalid", status="negotiating", source="fair", rating=4, tags=[DEMO_PARTY_TAG],
                                 preferred_lang="bi", notes="طرفِ ساختگیِ نمونهٔ آموزشی؛ هر وقت خواستید حذفش کنید.")
    supplier = Party.objects.create(store=store, kind="supplier", name_fa="[نمونه] تأمین‌کنندهٔ رزین (امارات)", name_en="Sample Resin Trading FZE", country=c.get("AE"), city="Dubai",
                                    email="supplier@example.invalid", status="active", source="website", rating=3, tags=[DEMO_PARTY_TAG], preferred_lang="en",
                                    notes="طرفِ ساختگیِ نمونهٔ آموزشی.")
    bank = Party.objects.create(store=store, kind="bank", name_fa="[نمونه] بانکِ عاملِ فرضی", name_en="Sample Agent Bank", status="active", tags=[DEMO_PARTY_TAG])

    # ---- کالاها
    sprinkler = TradeProduct.objects.create(store=store, sku=DEMO_SKU + "SPR-12", name_fa="[نمونه] آبپاشِ ضربه‌ایِ ۱/۲ اینچ", name_en="Impact sprinkler 1/2 inch", hs_code="8424.82",
                                            description_en="Impact sprinkler, brass/plastic, 1/2 inch male thread, for agricultural irrigation", unit="pcs",
                                            net_weight_kg=Decimal("0.085"), gross_weight_kg=Decimal("0.100"), volume_cbm=Decimal("0.00045"), pack_qty=Decimal("50"),
                                            origin_country=c.get("IR"), list_price=Decimal("2.40"), price_currency=usd, moq=Decimal("2000"), lead_time_days=30)
    resin = TradeProduct.objects.create(store=store, sku=DEMO_SKU + "PE100", name_fa="[نمونه] گرانولِ پلی‌اتیلنِ PE100", name_en="PE100 polyethylene granules",
                                        hs_code="3901.20", description_en="PE100 black polyethylene granules for pressure pipe, 25 kg bags", unit="kg",
                                        net_weight_kg=Decimal("1"), gross_weight_kg=Decimal("1.01"), volume_cbm=Decimal("0.0016"), pack_qty=Decimal("25"), origin_country=c.get("AE"))

    # ---- پروندهٔ صادرات
    ex = services.create_deal(
        store, user, direction="export", title=f"{DEMO_TAG} — صادرات آبپاش به عراق", party=buyer, bank=bank, currency=usd, incoterm=inc.get("FCA"),
        named_place="Tehran factory yard", transport_mode="road", origin_country=c.get("IR"), destination_country=c.get("IQ"), port_loading="Tehran", port_discharge="Baghdad",
        payment_method="mixed", advance_pct=Decimal("30"), payment_terms_en="30% advance by T/T, 70% before loading against copy of CMR", delivery_terms_en="Within 30 days after receipt of advance",
        validity_days=30, expected_close_on=today + dt.timedelta(days=120),
        notes=f"{DEMO_TAG}: دادهٔ ساختگی؛ آزادانه ویرایش یا حذفش کنید. مرحله‌های اول انجام‌شده علامت خورده‌اند تا مسیر را ببینید.")
    _line(ex, 1, sprinkler, description_en="Impact sprinkler 1/2 inch, brass/plastic", description_fa="آبپاشِ ضربه‌ایِ ۱/۲ اینچ", qty=Decimal("5000"), unit_price=Decimal("2.40"),
          net_weight_kg=Decimal("425"), gross_weight_kg=Decimal("500"), packages=100, package_type="carton", volume_cbm=Decimal("2.25"), origin_country=c.get("IR"))
    _line(ex, 2, sprinkler, description_en="Impact sprinkler 3/4 inch, plastic", description_fa="آبپاشِ پلاستیکیِ ۳/۴ اینچ", qty=Decimal("3000"), unit_price=Decimal("1.60"),
          net_weight_kg=Decimal("210"), gross_weight_kg=Decimal("255"), packages=60, package_type="carton", volume_cbm=Decimal("1.50"), origin_country=c.get("IR"))
    services.recalc_totals(ex)
    _complete_first(ex, user, 3)
    total = ex.goods_total
    Payment.objects.create(store=store, deal=ex, direction="in", kind="advance", method="transfer", amount=(total * Decimal("0.30")).quantize(Decimal("0.01")), currency=usd,
                           due_on=today - dt.timedelta(days=5), paid_on=today - dt.timedelta(days=5), status="paid", party=buyer, reference="SAMPLE-ADV-001", note="پیش‌پرداخت ۳۰٪ (نمونه)")
    Payment.objects.create(store=store, deal=ex, direction="in", kind="balance", method="transfer", amount=(total * Decimal("0.70")).quantize(Decimal("0.01")), currency=usd,
                           due_on=today + dt.timedelta(days=25), status="planned", party=buyer, note="باقی‌مانده پیش از بارگیری (نمونه)")
    services.create_shipment(store, ex, mode="road", carrier="Sample Transport Co.", vessel="Truck TRK-001", transport_doc_type="cmr", etd=today + dt.timedelta(days=20),
                             eta=today + dt.timedelta(days=26), status="planned", packages=160, gross_weight_kg=Decimal("755"), volume_cbm=Decimal("3.75"))
    DealCost.objects.create(store=store, deal=ex, category="packaging", title="بسته‌بندی و بارگیریِ صادراتی (برآورد)", amount=Decimal("90000000"), currency=irr, is_estimate=True, amount_irr=Decimal("90000000"))
    DealCost.objects.create(store=store, deal=ex, category="packaging", title="بسته‌بندی و بارگیریِ صادراتی (واقعی)", amount=Decimal("104000000"), currency=irr, is_estimate=False, amount_irr=Decimal("104000000"))

    # ---- پروندهٔ واردات
    im = services.create_deal(
        store, user, direction="import", title=f"{DEMO_TAG} — واردات گرانول پلی‌اتیلن (مواد اولیه)", party=supplier, bank=bank, currency=usd, incoterm=inc.get("CFR"),
        named_place="Bandar Abbas Port", transport_mode="sea", origin_country=c.get("AE"), destination_country=c.get("IR"), port_loading="Jebel Ali", port_discharge="Bandar Abbas",
        payment_method="lc_sight", registration_no="SAMPLE-0001", registration_expires_on=today + dt.timedelta(days=90), payment_terms_en="Irrevocable L/C at sight",
        delivery_terms_en="Shipment within 20 days after L/C advice", validity_days=15, expected_close_on=today + dt.timedelta(days=150),
        notes=f"{DEMO_TAG}: دادهٔ ساختگی؛ شمارهٔ ثبت سفارش و اعتبار فرضی است. دو مرحلهٔ اول انجام‌شده علامت خورده‌اند.")
    _line(im, 1, resin, description_en="PE100 black polyethylene granules, 25 kg bags", description_fa="گرانولِ پلی‌اتیلنِ PE100", qty=Decimal("20000"), unit_price=Decimal("1.10"),
          net_weight_kg=Decimal("20000"), gross_weight_kg=Decimal("20200"), packages=800, package_type="bag", volume_cbm=Decimal("32"), origin_country=c.get("AE"))
    services.recalc_totals(im)
    _complete_first(im, user, 2)
    services.create_lc(store, im, lc_number="SAMPLE-LC-001", issuing_bank=bank, expiry_date=today + dt.timedelta(days=75), latest_shipment_date=today + dt.timedelta(days=60),
                       expiry_place="Dubai", presentation_days=21, status="draft", goods_description="PE100 black polyethylene granules, 25 kg bags")
    DealCost.objects.create(store=store, deal=im, category="clearance", title="ترخیص و حق‌العمل (برآورد)", amount=Decimal("120000000"), currency=irr, is_estimate=True, amount_irr=Decimal("120000000"))
    return {"created": True, **status(store)}


@transaction.atomic
def remove_demo(store) -> dict:
    """پرونده‌ها، طرف‌ها و کالاهای نمونه را پاک می‌کند (فقط ردیف‌های علامت‌دار؛ چیزی از داده‌های واقعی دست نمی‌خورد). خروجی: شمارشِ حذف‌شده‌ها."""
    deals = list(demo_deals(store))
    n_deals = len(deals)
    for d in deals:
        d.delete()
    parties = [p for p in Party.objects.filter(store=store) if DEMO_PARTY_TAG in (p.tags or []) and not p.deals.exists()]
    n_parties = len(parties)
    for p in parties:
        p.delete()
    n_products = TradeProduct.objects.filter(store=store, sku__startswith=DEMO_SKU).delete()[0]
    return {"deals": n_deals, "parties": n_parties, "products": n_products}
