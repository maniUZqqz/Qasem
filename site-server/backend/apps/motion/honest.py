"""«حرفِ راست در موشن»: پیش از ساختِ فیلم، ادعایی که در دانسته‌های کالا/فروشگاه نیست و سایزی که خوانده نمی‌شود از صحنه‌ها برداشته می‌شود.

چرا: مدل با وجودِ «فقط همین دانسته‌ها» باز «نصبِ آسان و اتصالِ محکم»، «جنسِ باکیفیت» و «سر اول: ۱۲ تا ۲۰» می‌نوشت (موشنِ ۹۹ اباوان). مشتری با چنین
فیلمی به فروشگاه اعتماد نمی‌کند، و ادعای نادرست برای فروشگاه دردسر است.

قاعده‌ها (`clean`):
* بندِ فهرست/کارتِ نادرست حذف می‌شود و جایش مشخصهٔ واقعیِ کالا می‌آید؛ اگر کمتر از دو بند ماند کلِ صحنه حذف می‌شود.
* زیرتیتر، نشان و یادداشتِ نادرست خالی می‌شود؛ تیترِ نادرست نامِ کالا می‌شود؛ جملهٔ کاملِ نادرست (`text`) صحنه‌اش حذف می‌شود.
* چیزی که در یک فهرستِ پیش از این آمده دوباره فهرست نمی‌شود.
اندازهٔ ناقص کامل و اندازهٔ نادرست حذف می‌شود (`apps.common.sizes`). معیارِ ادعا همان معیارِ پوستر است: `apps.content.poster_copy.unsupported`؛ واژه‌ای که خودِ کاربر در ایده نوشته یا در خبر آمده آزاد است.

استفاده: `apps.motion.ai.script_from_idea`. آزمون: `apps.motion.tests_honest`.
"""
from __future__ import annotations

import re

from apps.common import sizes
from apps.common.fatext import normalize

#: فهرستِ متنیِ صحنه‌ها؛ در این‌ها هر بند یک ادعاست
_LISTS = ("items", "cards", "steps", "features", "bullets", "tags")
#: این‌ها بی فهرست هم صحنهٔ کاملی‌اند؛ فهرستِ خالی‌شده صحنه را حذف نمی‌کند
_LIST_OPTIONAL = ("product", "price_card", "app", "phone")
_OPTIONAL = ("subtitle", "note", "badge", "kicker", "caption_note")
#: عددهای این صحنه‌ها نمودار است، نه جمله؛ دست نمی‌خورد
_SKIP = ("bar_chart", "line_chart", "donut", "counter", "progress_ring", "progress_bars", "testimonial", "logo", "captions")
_CODE = re.compile(r"^\s*(?:کد|نمونه ?کد|شناسه)\b.*\d{4,}")
_FRACTION = re.compile(r"(?<![\d۰-۹])[1-9۱-۹]\s*/\s*[248۲۴۸]")
_PLAIN_BIG = re.compile(r"(?<![\d۰-۹/.])[1-9۱-۹][0-9۰-۹](?![\d۰-۹/.])")
_UNIT = re.compile(r"میلی|سانتی|متر|اینچ|\bmm\b|\bcm\b|\bin\b|\"", re.I)
_CONTACT = re.compile(r"تماس با ما")
#: واژه‌ای که مدل به‌جای واژهٔ درست می‌نویسد؛ فقط وقتی عوض می‌شود که خودِ کاربر آن را نگفته باشد («برنامه‌نویسی در کمتر از یک دقیقه» برای برنامهٔ تمرین)
_SLIPS = ((re.compile("برنامه[\u200c ]?نویسی"), "برنامه‌ریزی"),)


def _bad_keys(product) -> set:
    """نامِ مشخصه‌هایی که اینچ و میلی‌متر در مقدارشان قاطی است («سر اول»)؛ هیچ بندی با این نام خوانده نمی‌شود."""
    if product is None:
        return set()
    return {normalize(a.key) for a in product.attributes.all() if mixed_units(str(a.value or "")) and not _UNIT.search(f"{a.key} {a.value}")}


def mixed_units(text: str) -> bool:
    """«۱۲، ۱/۲، ۳/۴، ۱۶» کسرِ اینچ و میلی‌متر را بی یکا کنارِ هم دارد؟"""
    return bool(_FRACTION.search(text) and _PLAIN_BIG.search(text) and not _UNIT.search(text))


def known_text(store, product, *extra) -> str:
    """همهٔ دانسته‌هایی که ادعا با آن سنجیده می‌شود: کالا (یا توضیحِ فروشگاه) به‌علاوهٔ متن‌های `extra` (ایدهٔ کاربر، خبر). خروجی: متنِ normalize شده."""
    from apps.content import poster_copy

    own = poster_copy.facts(product) if product is not None else normalize(f"{getattr(store, 'name', '')} {getattr(store, 'description', '') or ''}")
    return own + " " + normalize(" ".join(str(x or "") for x in extra))


def clean(scenes: list, known: str, *, product=None, facts: list | None = None) -> list:
    """صحنه‌ها را از ادعای بی‌پشتوانه و بندِ ناخوانا پاک می‌کند (قاعده‌ها بالای فایل).

    ورودی: صحنه‌ها، `known` (خروجیِ `known_text`)، محصول، مشخصه‌های واقعیِ کوتاه (`product_facts`) برای پر کردنِ جای خالی؛
    خروجی: فهرستِ تازه. اگر کمتر از دو صحنه بماند همان ورودی برمی‌گردد تا فیلم خالی نشود."""
    from apps.content.poster_copy import CLICHE, unsupported

    keys, spare, shown = _bad_keys(product), list(facts or []), set()

    def sized(value):
        """اندازهٔ ناقص («۱/۲ اینچ» برای ۱ ۱/۲) در هر متنِ صحنه کامل می‌شود."""
        if isinstance(value, str):
            for wrong, right in _SLIPS:
                value = value if wrong.search(known) else wrong.sub(right, value)
            return sizes.true_sizes(value, known)
        if isinstance(value, list):
            return [sized(v) for v in value]
        return {k: sized(v) for k, v in value.items()} if isinstance(value, dict) else value

    def wrong(text) -> bool:
        text = str(text or "")
        head = normalize(text.split(":", 1)[0]) if ":" in text else ""
        return bool(_CODE.search(normalize(text)) or head in keys or mixed_units(text) or unsupported(_CONTACT.sub("", text), known))

    def item_text(item) -> str:
        return " ".join(str(v) for k, v in item.items() if isinstance(v, str) and k != "icon") if isinstance(item, dict) else str(item)

    def as_item(fact: str, like):
        """مشخصهٔ «جنس: پلی‌پروپیلن» به شکلِ بندهای همان صحنه (متن، یا کارتِ عنوان‌دار)."""
        if not isinstance(like, dict):
            return fact
        key, _, value = fact.partition(": ")
        if "title" in like:
            return {"title": key, "text": value}
        return {"label": fact} if "label" in like else {"text": fact}

    def fixed_list(items: list, repeat_ok: bool) -> list:
        out = []
        for item in items:
            said = normalize(item_text(item))
            if wrong(item_text(item)) or any(wrong(v) for v in (item.values() if isinstance(item, dict) else [])) or (said in shown and not repeat_ok):
                continue
            shown.add(said)
            out.append(item)
        lost = len(items) - len(out)
        for fact in spare if lost and items else []:
            new = as_item(fact, items[0])
            if lost <= 0 or normalize(item_text(new)) in shown or normalize(fact) in shown or wrong(fact):
                continue
            shown.update({normalize(item_text(new)), normalize(fact)})
            out.append(new)
            lost -= 1
        return out

    result = []
    for scene in scenes:
        if not isinstance(scene, dict) or scene.get("type") in _SKIP:
            result.append(scene)
            continue
        scene, keep = sized(scene), True
        for key in _OPTIONAL:
            if isinstance(scene.get(key), str) and wrong(scene[key]):
                scene.pop(key)
        for key in _LISTS:
            if isinstance(scene.get(key), list) and scene[key]:
                optional = scene.get("type") in _LIST_OPTIONAL
                before = len(scene[key])
                scene[key] = fixed_list(scene[key], optional)
                if len(scene[key]) < min(2, before):
                    if optional:
                        scene.pop(key)
                    else:
                        keep = False
        for key in ("text", "caption"):
            if isinstance(scene.get(key), str) and wrong(scene[key]):
                keep = False
        if scene.get("type") == "cta" and scene.get("button") and CLICHE.search(normalize(scene.get("title") or "")):
            scene["title"] = scene.pop("button")                       # «ABAone همراه شماست» بیننده را جایی نمی‌برد؛ خودِ دعوت بزرگ نوشته می‌شود
        if isinstance(scene.get("title"), str) and scene.get("type") != "cta" and wrong(scene["title"]):
            if product is None:
                keep = False
            else:
                scene["title"] = product.name
        if keep:
            result.append(scene)
    return result if len(result) >= 2 else scenes
