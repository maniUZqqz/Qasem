"""هماهنگیِ عاملِ فروش: داده‌های واقعیِ فروشگاه را می‌گیرد، یک بار مدل (qwq) را صدا می‌زند و سپس در
کد پاسخ را به واقعیت‌ها گره می‌زند (اعتبارسنجیِ شناسهٔ محصول و …).


Sales-agent orchestration: retrieve real store data → one structured qwq call →
code-side grounding (validate product ids, create orders ONLY from DB data).
"""
import json
import logging
import math
import re
from decimal import Decimal

from apps.ai.models import AIRequest
from apps.ai.services import recorded_json_call
from apps.brandchar.inject import with_persona
from apps.common.fatext import en_digits, normalize
from services.ai.embeddings import semantic_product_ids
from services.ai import gateway
from services.ai.gateway import text_provider
from services.ai.prompts import sales_agent as prompts
from services.ai.ollama import OllamaMalformedOutput
from services.ai.background import person_waiting
from services.ai.router import TASK_REASONING, models_for

from apps.products.pricing import inquiry_ways_en, product_is_inquiry
from apps.stores import agent_settings

from . import stock
from .models import Conversation, Message, Order, OrderItem, SupportTicket

logger = logging.getLogger(__name__)


class SalesRulesUnmet(OllamaMalformedOutput):
    """هیچ مدلی پاسخی نداد که با «عبارت‌های ممنوعِ» خودِ فروشگاه بخواند؛ مشتری به همکارِ انسانی سپرده می‌شود.

    No model produced a reply that obeyed the shop's own `never_say` rules.

    Subclasses the malformed-output error so existing callers — which already
    hand the conversation to a person when the AI cannot answer — keep working
    without knowing this case exists.
    """


CATALOG_LIMIT = 12
HISTORY_LIMIT = 10
#: یادداشتی که به‌جای «قیمتِ ۰ و موجودیِ ۰» برای محصولِ «استعلام قیمت» (سایتِ مالک قیمت ننوشته) به مدل داده می‌شود
INQUIRY_PRICE_NOTE = (
    "Price and stock are NOT published on the shop's site (inquiry-priced product). Never quote a number, never say it is free, "
    "zero or out of stock; say the price is given on inquiry (استعلام قیمت) and offer to pass the request to the team."
)

#: پیامِ خطا وقتی مشتری برای محصولِ «استعلام قیمت» سفارش می‌خواهد: سفارشِ پیش‌نویس با قیمتِ صفر ساخته نمی‌شود (پیش‌تر مجموعِ ۰ تومان ثبت می‌شد)
INQUIRY_ORDER_ERROR = "قیمتِ این محصول «استعلام قیمت» است و هنوز قیمتی ندارد؛ سفارشِ پیش‌نویس با قیمتِ صفر ساخته نمی‌شود. درخواست را به تیمِ فروش بسپارید تا قیمت را اعلام کند."

# order states the customer can still pay for
OPEN_ORDER_STATES = [Order.Status.DRAFT, Order.Status.AWAITING_RECEIPT]


#: واژه‌هایی که در پیامِ مشتری هستند ولی محصول را نشان نمی‌دهند (به شکلِ `normalize`)
_STOP_WORDS = frozenset(
    "سلام درود خسته نباشید لطفا ممنون مرسی این اون آن که از به با در بر تا یا هم را رو و چه چی چیه چند چنده چقدر کدوم کدام آیا است هست هستش نیست هستند "
    "دارید دارین داری دارد داره داریم میخوام میخواهم میخواستم بخرم خرید قیمت قیمتش موجود موجوده موجودی سایز سایزهای اندازه مدل نوع برای واسه من ما شما "
    "یک یه دو سه بفرمایید بگید بگویید بگو کنید کنم میشه میشود چطور چگونه توضیح بده بدید دربارهٔ درباره مورد محصول محصولات کالا the a an is of for and".split())
_TOKEN = re.compile(r"\w+")
#: بیش از این تعداد کالا یک‌جا در حافظه رتبه‌بندی نمی‌شود (اول با دیتابیس غربال می‌شود)
_RANK_LIMIT = 1500


def search_tokens(text) -> list[str]:
    """واژه‌های جست‌وجوی پیامِ مشتری: بی نشانه‌گذاری، یکدست‌شده و بی واژه‌های عمومی («قیمت»، «دارید»، …). خروجی: حداکثر ۱۲ واژهٔ یکتا."""
    return list(dict.fromkeys(t for t in _TOKEN.findall(normalize(text)) if len(t) >= 2 and t not in _STOP_WORDS))[:12]


def keyword_products(store, text, limit=CATALOG_LIMIT):
    """جست‌وجوی واقعیِ کالا در دیتابیسِ فروشگاه با رتبه‌بندی: واژه در نام از همه مهم‌تر است، بعد برند و ویژگی، بعد توضیح؛ واژهٔ کمیاب
    («گیربکسی») از واژهٔ همه‌جا («آبپاش») وزنِ بیشتری دارد. در نبودِ نتیجه تازه‌ترین‌ها.

    پیش‌تر هر کالایی که یک واژهٔ پیام را داشت بی‌ترتیب برمی‌گشت؛ در فروشگاهی با ده‌ها کالا همان کالای پرسیده‌شده به مدل نمی‌رسید و مدل از خودش مشخصات می‌ساخت.
    وقتی نامِ کالایی پیدا شد فقط چند کالای دیگر کنارش می‌آید تا مدل سراغِ کالای نامربوط نرود و پاسخ هم سریع‌تر شود.

    ورودی: store، متنِ مشتری، سقفِ تعداد (CATALOG_LIMIT)؛ خروجی: فهرستِ Product. فقط می‌خواند."""
    from django.db.models import Q

    qs = store.products.filter(is_available=True)
    tokens = search_tokens(text)
    if not tokens:
        return list(qs[:limit])
    pool = qs
    if qs.count() > _RANK_LIMIT:
        query = Q()
        for token in tokens:
            query |= Q(name__icontains=token) | Q(description__icontains=token) | Q(brand__icontains=token) | Q(attributes__value__icontains=token)
        pool = qs.filter(query).distinct()[:_RANK_LIMIT]
    rows = []
    for order, product in enumerate(pool.prefetch_related("attributes")):
        rows.append((order, product, normalize(product.name), normalize(product.brand),
                     normalize(" ".join(str(a.value) for a in product.attributes.all())),
                     normalize(f"{product.short_description} {product.description}"[:4000])))

    def has(field: str, token: str) -> bool:
        """واژه در متن هست؟ واژهٔ کوتاه فقط به‌صورتِ واژهٔ کامل («۲» داخلِ «۱۲» نیست)."""
        return token in field if len(token) >= 4 else token in _TOKEN.findall(field)

    weight = {}
    for token in tokens:
        seen = sum(1 for r in rows if any(has(f, token) for f in r[2:]))
        weight[token] = math.log(1 + (len(rows) + 1) / (seen + 1))
    scored = []
    for order, product, name, brand, attrs, body in rows:
        in_name = sum(weight[t] for t in tokens if has(name, t))
        score = 4 * in_name + sum(weight[t] * (2 * has(brand, t) + 1.5 * has(attrs, t) + has(body, t)) for t in tokens)
        if score > 0:
            scored.append((-score, order, product, in_name))
    if not scored:
        return list(qs[:limit])
    scored.sort(key=lambda r: r[:2])
    best = -scored[0][0]
    named = any(r[3] for r in scored)
    found = [r[2] for r in scored if not named or -r[0] >= 0.25 * best][:limit]
    room = (min(limit, len(found) + 3) if named else limit) - len(found)
    if room > 0:
        found += list(qs.exclude(id__in=[p.id for p in found])[:room])
    return found


def relevant_products(store, text, limit=CATALOG_LIMIT):
    """کالاهای مرتبط با پیامِ مشتری برای کاتالوگِ عامل: اگر جست‌وجوی معنایی (embedding) روشن باشد اول آن، وگرنه همان جست‌وجوی واژه‌ای.

    ورودی: store، متنِ مشتری، سقف؛ خروجی: فهرستِ Product (حداکثر `limit`). فقط می‌خواند؛ خطای embedding بی‌صدا به جست‌وجوی واژه‌ای برمی‌گردد.

    Catalog retrieval for the agent.

    With EMBEDDINGS_ENABLED, semantic (vector) search ranks first and keyword
    matches fill the rest; otherwise (or on any embedding failure) it is the
    plain keyword retrieval — behavior is identical to before the feature.
    """
    semantic_ids = semantic_product_ids(store, text, limit=limit)
    if not semantic_ids:
        return keyword_products(store, text, limit)
    by_id = {
        p.id: p
        for p in store.products.filter(id__in=semantic_ids, is_available=True)
    }
    products = [by_id[pid] for pid in semantic_ids if pid in by_id]
    if len(products) < limit:
        seen = {p.id for p in products}
        for product in keyword_products(store, text, limit):
            if product.id not in seen:
                products.append(product)
                seen.add(product.id)
            if len(products) >= limit:
                break
    return products[:limit]


def catalog_payload(products, store=None):
    """کاتالوگِ محصول‌ها را به فهرستِ سادهٔ دیکشنری (شناسه، نام، قیمت، موجودی) برای دادن به مدل تبدیل
    می‌کند.

    ورودی: products و (اختیاری) store برای راهِ استعلامِ فروشگاه؛ خروجی: payload. محصولِ «استعلام قیمت» `price=None` و `price_note` می‌گیرد؛ اگر فروشگاه
    تلفن/واتساپ/سایت ثبت کرده باشد همان راه‌ها هم در یادداشت می‌آید تا مدل بداند مشتری از کجا قیمت بپرسد (چیزی ساخته نمی‌شود).
    فراخوانی‌شده از: همین فایل: run_sales_agent؛ آزمون‌ها.
    """
    payload = []
    ways = None  # راه‌های استعلامِ فروشگاه؛ فقط یک بار و فقط اگر محصولِ استعلامی بود ساخته می‌شود
    for product in products:
        # «استعلام قیمت»: قیمتِ صفرِ محصولی که سایتش قیمت ننوشته «۰» نیست؛ به مدل null می‌دهیم + یادداشت تا هرگز «رایگان/۰ تومان/ناموجود» نگوید
        inquiry = product_is_inquiry(product)
        if inquiry and ways is None:
            ways = inquiry_ways_en(store if store is not None else getattr(product, "store", None))
        payload.append(
            {
                "id": product.id,
                "name": product.name,
                "price": None if inquiry else str(product.price),
                **({"price_note": INQUIRY_PRICE_NOTE + (f" The shop's own inquiry channels: {ways}." if ways else "")} if inquiry else {}),
                "currency": product.currency,
                # What is actually sellable. The model quotes this number to
                # the customer, and quoting the shelf count would promise
                # items another customer is paying for right now.
                "stock_quantity": None if inquiry else product.available_quantity,
                "stock_status": product.stock_status,
                "short_description": product.short_description or product.description[:300],
                "attributes": {a.key: a.value for a in product.attributes.all()},
                "variants": [
                    {
                        "id": v.id,
                        "name": v.name,
                        "stock_quantity": v.available_quantity,
                        "price": None if inquiry and not v.price_override else str(v.price_override or product.price),
                    }
                    for v in product.variants.all()
                ],
            }
        )
    return payload


def history_text(conversation, limit=HISTORY_LIMIT):
    """متنِ «history»

    ورودی: conversation, limit=HISTORY_LIMIT؛ خروجی: '/n'.join(…).
    فراخوانی‌شده از: همین فایل: run_sales_agent.
    """
    messages = list(conversation.messages.order_by("-created_at")[:limit])[::-1]
    labels = {Message.Role.CUSTOMER: "Customer", Message.Role.AI: "Agent", Message.Role.HUMAN: "Human agent"}
    return "\n".join(f"{labels.get(m.role, m.role)}: {m.text}" for m in messages)


def people_said(conversation, limit=HISTORY_LIMIT) -> str:
    """حرف‌های مشتری و همکارِ انسانی در گفتگو (بی پاسخ‌های خودِ دستیار). عددِ ساختگیِ یک پاسخِ قبلیِ دستیار نباید «منبع»ِ پاسخِ بعدی شود."""
    rows = conversation.messages.exclude(role=Message.Role.AI).order_by("-created_at").values_list("text", flat=True)[:limit]
    return "\n".join(rows)


_NUMBER = re.compile(r"\d+(?:[,٬،]\d{3})+(?:[.٫/]\d+)?|\d+(?:[.٫/]\d+)?")


def numbers_in(text) -> set[float]:
    """عددهای یک متن (رقمِ فارسی/لاتین، جداکنندهٔ هزارگان، اعشارِ «٫» یا «/») به‌شکلِ float."""
    out = set()
    for raw in _NUMBER.findall(en_digits(str(text or ""))):
        value = re.sub(r"[,٬،](?=\d{3})", "", raw)
        parts = re.split(r"[.٫/]", value)
        out.update(float(p) for p in parts)                      # «1/2» هم کسر است هم دو عدد
        if len(parts) == 2:
            out.add(float(f"{parts[0]}.{parts[1]}"))
    return out


_WORD_NUMBER = {"یک": 1, "دو": 2, "سه": 3, "چهار": 4, "پنج": 5, "شش": 6, "هفت": 7, "هشت": 8, "نه": 9, "ده": 10}
#: «یک میلیون و ۸۰۰ هزار» یک عدد است (۱٬۸۰۰٬۰۰۰)، نه ۸۰۰ ِ بی‌منبع
_MILLIONS = re.compile(r"(\d+|" + "|".join(_WORD_NUMBER) + r")\s*میلیون\s*و\s*(\d{1,3})\s*هزار")


def _as_number(match) -> str:
    """عددِ ترکیبیِ «X میلیون و Y هزار» به رقم. ورودی: match ِ `_MILLIONS`؛ خروجی: رشتهٔ عدد."""
    millions = _WORD_NUMBER.get(match[1]) or int(match[1])
    return str(millions * 1_000_000 + int(match[2]) * 1_000)


def invented_numbers(reply: str, *facts) -> list[str]:
    """عددهایی از پاسخ که در هیچ دادهٔ داده‌شده به مدل نیست: اندازه، وزن یا قیمتِ ساختگی.

    مجاز: عددهای تا ۱۰ (شمردن، «۲ تا ۳ روز»)، همان عددِ داده با واژهٔ هزار/میلیون یا تبدیلِ ریال و تومان، و حاصلِ ضربِ قیمت در تعداد (جمعِ سفارش).
    ورودی: reply، facts (متن یا دادهٔ JSON‌پذیر)؛ خروجی: فهرستِ عددها برای پیامِ خطا.
    """
    known = set()
    for fact in facts:
        known |= numbers_in(fact if isinstance(fact, str) else json.dumps(fact, ensure_ascii=False, default=str))
    big = {k for k in known if k >= 1000}
    allowed = known | {k / d for k in big for d in (10, 1_000, 10_000, 1_000_000, 10_000_000)} | {k * 10 for k in big}
    totals = {k * q for k in big for q in range(2, 101)}
    bad = []
    for raw in _NUMBER.findall(_MILLIONS.sub(_as_number, en_digits(str(reply or "")))):
        for value in numbers_in(raw):
            if value > 10 and value not in allowed and value not in totals and not any(abs(value * m - t) < 0.5 for m in (1_000, 1_000_000) for t in totals):
                bad.append(raw)
                break
    return list(dict.fromkeys(bad))


#: واحدِ اعتباریِ بسته‌ها («۵۰ توکن»، «۱۰ جلسه»). فقط واژه‌هایی که خودشان «اعتبارِ مصرف‌شدنی»اند
_CREDIT = re.compile(r"(\d+)\s*(توکن|اعتبار|سکه|امتیاز|جلسه|tokens?|credits?)")
#: ویژگی‌ای که هزینهٔ هر کار را می‌گوید («هزینه: ۲۵ توکن») و ویژگی‌ای که اندازهٔ بسته را
_COST_KEY = re.compile("هزینه|مصرف|cost")


def credit_math(products) -> list[str]:
    """حسابِ آمادهٔ بسته‌های اعتباری: هر بسته به چند کار می‌رسد. در کد حساب می‌شود تا مدل حدس نزند.

    دستیارِ چغر گفته بود «با یک بستهٔ ۵۰ توکنی چندین برنامه بسازید»، در حالی که یک برنامهٔ کامل خودش ۵۰ توکن است.
    ورودی: products (با ویژگی‌هایشان)؛ خروجی: جمله‌های انگلیسی برای پرامپت (خالی اگر فروشگاه بستهٔ اعتباری ندارد).
    """
    packs, costs = [], []
    for product in products:
        rows = [(str(a.key), normalize(en_digits(str(a.value)))) for a in product.attributes.all()]
        cost = next((m for key, value in rows if _COST_KEY.search(normalize(key)) for m in [_CREDIT.search(value)] if m), None)
        if cost and int(cost[1]) > 0:
            costs.append((product.name, int(cost[1]), cost[2]))
            continue
        size = _CREDIT.search(normalize(en_digits(product.name)))
        if size and int(size[1]) > 0:
            packs.append((product.name, int(size[1]), size[2]))
    lines = []
    for pack, amount, unit in packs:
        for thing, price, cost_unit in costs:
            if unit != cost_unit:
                continue
            count, left = divmod(amount, price)
            lines.append(f"One «{pack}» ({amount} {unit}) = exactly {count} × «{thing}» ({price} {unit} each)" + (f", {left} {unit} left over" if left else "")
                         if count else f"One «{pack}» ({amount} {unit}) is NOT enough for one «{thing}» ({price} {unit})")
    return lines[:12]


#: «چندین برنامه»، «تعدادِ زیادی دوره» وقتی حسابِ دقیق موجود است
_VAGUE_COUNT = re.compile(r"(?:چندین|تعداد زیادی|کلی)\s+(?!سال|روز|ماه|ساعت|دقیقه)\w+")


def _try_create_order(store, conversation, order_request, products_by_id):
    """سفارشِ پیش‌نویس را فقط از دادهٔ دیتابیس می‌سازد؛ خروجی: (order, None) یا (None, پیامِ خطای فارسی).

    رد می‌شود اگر: تعداد نامعتبر، محصول/تنوع ناموجود، موجودی ناکافی، یا محصول «استعلام قیمت» باشد (قیمتِ صفر = قیمتِ نامعلوم، نه رایگان؛ بازبینِ دورِ ششم).
    محصولِ استعلامی که تنوعِ دارای قیمتِ خودش را دارد سفارش‌پذیر است. اثر جانبی: ساختِ Order و OrderItem.

    Create a DRAFT order strictly from database data. Returns (order, error)."""
    product_id = order_request.get("product_id")
    try:
        quantity = int(order_request.get("quantity") or 1)
    except (TypeError, ValueError):
        quantity = 1
    if quantity < 1:
        return None, "تعداد سفارش نامعتبر است."

    product = products_by_id.get(product_id) or store.products.filter(
        id=product_id, is_available=True
    ).first()
    if product is None:
        return None, "محصول انتخاب‌شده در فروشگاه یافت نشد."

    variant = None
    variant_id = order_request.get("variant_id")
    if variant_id:
        variant = product.variants.filter(id=variant_id).first()
        if variant is None:
            return None, "واریانت انتخاب‌شده برای این محصول وجود ندارد."
    # «استعلام قیمت»: قیمتِ صفرِ محصولِ بی‌قیمت «رایگان» نیست؛ پیش از بررسیِ موجودی (که برای چنین محصولی همیشه «کافی نیست» می‌گفت) رد می‌شود
    if product_is_inquiry(product) and not (variant and variant.price_override):
        return None, INQUIRY_ORDER_ERROR
    if variant is not None:
        # `available_quantity`, not `stock_quantity`: an item already
        # promised to someone who is paying for it right now is not for sale.
        if variant.available_quantity < quantity:
            return None, "موجودی این واریانت کافی نیست."
    elif product.available_quantity < quantity:
        return None, "موجودی محصول کافی نیست."

    unit_price = (variant.price_override if variant and variant.price_override else product.price)
    order = Order.objects.create(
        store=store,
        customer=conversation.customer,
        conversation=conversation,
        status=Order.Status.DRAFT,
        total=Decimal(unit_price) * quantity,
    )
    OrderItem.objects.create(
        order=order, product=product, variant=variant, quantity=quantity, unit_price=unit_price
    )
    return order, None


def open_orders_payload(conversation):
    """سفارش‌های بازِ (قابلِ پرداختِ) این گفتگو از دیتابیس: [{order_id, status, total, items}]؛ فقط می‌خواند.

    Open (payable) orders of this conversation, from the database."""
    orders = conversation.orders.filter(status__in=OPEN_ORDER_STATES).prefetch_related(
        "items__product"
    )
    return [
        {
            "order_id": order.id,
            "status": order.status,
            "total": str(order.total),
            "items": [f"{item.quantity}× {item.product.name}" for item in order.items.all()],
        }
        for order in orders
    ]


def run_sales_agent(conversation: Conversation, customer_text: str) -> dict:
    """یک نوبتِ عاملِ فروش، گره‌خورده به واقعیت: کاتالوگِ واقعی را می‌گیرد، مدل را صدا می‌زند و پاسخ را در کد اعتبارسنجی می‌کند.

    ورودی: گفتگو و متنِ مشتری. خروجی: دیکشنریِ {reply, intent, action, product_ids, order, order_error, payment_request, ticket, confidence, needs_human, ai_request}.
    اثر جانبی: ساختِ Order/OrderItem (CREATE_ORDER)، رزروِ موجودی و تغییرِ وضعیتِ سفارش (REQUEST_PAYMENT)، ساختِ SupportTicket.
    خطا: خانوادهٔ OllamaError (و `SalesRulesUnmet` وقتی هیچ پاسخی با قوانینِ فروشگاه نخواند) ⇒ بالادست گفتگو را به انسان می‌سپارد.

    One grounded agent turn. Returns a result dict; raises OllamaError family on failure."""
    store = conversation.store
    profile = store.profile
    products = relevant_products(store, customer_text)
    products_by_id = {p.id: p for p in products}
    catalog = catalog_payload(products, store)
    open_orders = open_orders_payload(conversation)
    packs = credit_math(products)

    # The shop's own rules for how this agent talks and what it may promise.
    settings = agent_settings.settings_for(store)
    banned = settings.banned_phrases
    rules = settings.as_prompt_rules()
    talk, said = history_text(conversation), people_said(conversation)
    store_facts = [store.description, profile.shipping_policy, profile.return_policy, profile.refund_policy, profile.payment_info, profile.business_rules]

    def check(parsed):
        """اعتبارسنجِ پاسخِ مدل: اول ساختار، بعد «عبارت‌های ممنوعِ» فروشگاه؛ خروجی (ok, فهرستِ ایرادها).

        Structure first, then the shop's own rules.

        A reply that breaks a `never_say` rule is treated exactly like malformed
        JSON: the next model gets a turn. Putting the phrases in the prompt makes
        the model *usually* comply; this is what makes it a rule. If no model
        produces a clean reply, the caller below hands the customer to a person
        rather than sending something the owner forbade.
        """
        ok, problems = prompts.validate_sales(parsed)
        if not ok:
            return ok, problems
        broken = agent_settings.violations(parsed.get("reply", ""), banned)
        if broken:
            return False, [f"عبارت ممنوع: {phrase}" for phrase in broken]
        if packs and _VAGUE_COUNT.search(normalize(parsed.get("reply", ""))):
            return False, ["به‌جای «چندین»، تعدادِ دقیق را از «PACK ARITHMETIC» بگو"]
        invented = invented_numbers(parsed.get("reply", ""), catalog, store_facts, said, customer_text, open_orders, rules or {}, packs)
        if invented:
            return False, [f"عددی که در دادهٔ فروشگاه نیست: {number}" for number in invented[:5]]
        return True, []

    # A customer's own words, not the shop's copy: this is the one call
    # site that carries third-party personal data, so it says so.
    provider = text_provider(store, gateway.CUSTOMER)
    try:
        with person_waiting():                     # جلوتر از کپشن و رندر در صفِ سرورِ پردازش
            parsed, request_row = recorded_json_call(
                store=store,
                task_type=AIRequest.TaskType.REASONING,
                prompt_id=prompts.SALES_PROMPT_ID,
                prompt_version=prompts.SALES_PROMPT_VERSION,
                provider=provider,
                models=models_for(TASK_REASONING),
                prompt=prompts.build_sales_prompt(
                    store, profile, catalog, talk, customer_text,
                    open_orders, rules=rules, packs=packs,
                ),
                system=with_persona(store, prompts.SALES_SYSTEM, "sales"),
                # a half-formed reply falls through to the next installed model rather
                # than leaving the customer with an error
                validate=check,
                validation_message="پاسخ فروشنده ناقص بود",
            )
    except OllamaMalformedOutput:
        # Every model produced something the owner forbade or a size/price that is not in the shop's data. Saying nothing is
        # better than saying the forbidden thing, so a person takes over.
        logger.warning(
            "Sales agent could not produce a reply within store #%s rules", store.id,
        )
        raise SalesRulesUnmet(
            "پاسخ AI با قوانین فروشگاه نخواند و به همکار انسانی ارجاع شد."
        )

    # Grounding: only real products of THIS store may be referenced.
    valid_ids = [pid for pid in parsed["product_ids"] if pid in products_by_id]
    dropped = set(parsed["product_ids"]) - set(valid_ids)
    if dropped:
        logger.warning("Sales agent referenced unknown product ids %s — dropped", dropped)

    action = parsed["action"]
    order = None
    order_error = None
    if action == "CREATE_ORDER":
        if parsed.get("order"):
            order, order_error = _try_create_order(
                store, conversation, parsed["order"], products_by_id
            )
        else:
            order_error = "درخواست سفارش ناقص بود."
        if order is None:
            action = "ANSWER"

    # REQUEST_PAYMENT is grounded in code: it needs a real open order AND real
    # payment_info; otherwise the turn degrades honestly instead of promising
    # payment steps that do not exist.
    payment_request = None
    if action == "REQUEST_PAYMENT":
        payable = conversation.orders.filter(status__in=OPEN_ORDER_STATES).first()
        if payable is None:
            order_error = "سفارش بازی برای پرداخت وجود ندارد."
            action = "ANSWER"
        elif not profile.payment_info.strip():
            # the model was told to escalate without payment_info; enforce it
            action = "ESCALATE"
        else:
            payable.status = Order.Status.AWAITING_RECEIPT
            payable.save(update_fields=["status", "updated_at"])
            # The customer has the payment details in hand; hold the goods for
            # them so the next chat cannot sell the same last one.
            stock.reserve(payable)
            payment_request = {"order_id": payable.id, "payment_info": profile.payment_info}

    # CREATE_TICKET: the ticket row is real and always visible to the owner.
    ticket = None
    if action == "CREATE_TICKET":
        ticket_data = parsed.get("ticket")
        if ticket_data:
            ticket = SupportTicket.objects.create(
                store=store,
                customer=conversation.customer,
                conversation=conversation,
                subject=ticket_data["subject"],
                description=ticket_data.get("description", ""),
                priority=(
                    SupportTicket.Priority.URGENT
                    if ticket_data.get("urgent")
                    else SupportTicket.Priority.NORMAL
                ),
            )
        else:
            action = "ESCALATE"

    return {
        "reply": parsed["reply"].strip(),
        "intent": parsed["intent"],
        "action": action,
        "product_ids": valid_ids,
        "order": order,
        "order_error": order_error,
        "payment_request": payment_request,
        "ticket": ticket,
        "confidence": parsed["confidence"],
        "needs_human": parsed["needs_human"] or action == "ESCALATE",
        "ai_request": request_row,
    }
