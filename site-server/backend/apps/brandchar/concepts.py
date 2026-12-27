"""خلقِ هوشمند: «شخصیت را فارسی توصیف کن» ⇒ چند ایدهٔ دیداری (هر کدام یک سندِ کامل) ⇒ انتخاب ⇒ برگهٔ مدل.

* **قاعده‌محور (همیشه کار می‌کند):** واژه‌های فارسیِ توصیف (مربی، دختر، موی بلند، عینک، هدبند، دمبل، «قرمز»، «چیبی» ...) به ویژگی‌های کتابخانه نگاشت می‌شوند و چهار ایده با
  سبک‌ها و حال‌وهواهای مختلف ساخته می‌شود. رنگ‌های برندِ فروشگاه پیش‌فرض‌اند مگر رنگی را صریح بگویید.
* **هوش مصنوعی (اگر در دسترس باشد):** مدل فقط **ویژگی‌های کتابخانه** (از فهرستِ بسته) را پیشنهاد می‌دهد، نه تصویر؛ جوابش با ``doc.normalize`` پاک‌سازی می‌شود.
  متیس بی‌اعتبار (۴۰۲)، گرهٔ خاموش یا زمانِ آزمون ⇒ همان قاعده‌محور و یک جملهٔ فارسیِ دلیل.
* هیچ ایده‌ای شخصیتِ واقعی، چهرهٔ آدمِ واقعی یا شخصیتِ نام‌دارِ دیگران نیست؛ ویژگی‌ها فقط از کتابخانهٔ «اصل» می‌آیند.
"""
# ── نقشهٔ فایل (خودکار؛ با تغییرِ ساختار به‌روز کنید) ──
# اجزای اصلی: parse_traits، preview_pose، rule_options، build_prompt، default_ask، deferred_generate، generate
# وابسته به: ai.models، ai.services، brandchar.engine، brandchar.engine.doc، brandchar.models، brandchar.services،
# brandchar.views و 10 مورد دیگر
# توسط: brandchar.views
# آزمون‌ها: brandchar.tests_api، brandchar.tests_fixes2، compute.tests_deferred
from __future__ import annotations

import re
from typing import Callable

from apps.common.fatext import has_word
from services.ai.away import away
from apps.mascot.engine import brand as B

from .engine import doc as D

COLOUR_WORDS: dict[str, str] = {
    "فیروزه": "#126f85", "سرمه": "#163f75", "آبی": "#2f7fd1", "قرمز": "#d94a3d", "سبز": "#2e9e5b", "زرد": "#e8a22b", "نارنجی": "#f26b21", "بنفش": "#8a4fd1",
    "صورتی": "#e0568f", "مشکی": "#1f2430", "سیاه": "#1f2430", "سفید": "#ffffff", "خاکستری": "#6b7280", "قهوه": "#8a5a2c", "طلایی": "#d6a21d",
}
ROLE_WORDS = {"farmer": ("کشاورز", "باغدار", "باغبان", "گلخانه", "دهقان"), "coach": ("مربی", "ورزش", "باشگاه", "تمرین", "بدنساز"), "shopkeeper": ("فروشنده", "فروشگاه", "مغازه"), "cook": ("آشپز", "غذا", "سرآشپز"), "courier": ("پیک", "ارسال", "پست‌چی"),
              "advisor": ("مشاور", "راهنما", "کارشناس", "پشتیبان")}
HAIR_WORDS = [("موبلند", "long"), ("موکوتاه", "short"), ("موفر", "curly"), ("بدون مو", "none"), ("کچل", "none"), ("تراشیده", "buzz"), ("موی بلند", "long"), ("مو بلند", "long"), ("فر", "curly"), ("سیخ", "spikes"), ("دم‌اسبی", "ponytail"),
              ("دم اسبی", "ponytail"), ("گیس", "bun"), ("بافت", "bun"), ("موی کوتاه", "short"), ("مو کوتاه", "short"), ("باب", "bob")]
HAT_WORDS = [("کلاه آشپز", "chef"), ("حصیری", "straw"), ("بافتنی", "beanie"), ("هدبند", "headband"), ("کلاه لبه", "cap"), ("کپ", "cap"), ("کلاه بلند", "tophat"), ("کلاه", "cap")]
OUTFIT_WORDS = [("هودی", "hoodie"), ("رکابی", "tank"), ("گرمکن", "track"), ("ورزشی", "jersey"), ("کت", "suit"), ("رسمی", "suit"), ("تی‌شرت", "tshirt"), ("تیشرت", "tshirt")]
BOTTOM_WORDS = [("شلوارک", "shorts"), ("دامن", "skirt"), ("گرمکن", "joggers"), ("شلوار", "pants")]
PROP_WORDS = [("دمبل", "dumbbell"), ("هالتر", "barbell"), ("گوشی", "phone"), ("تبلت", "tablet"), ("کیف", "bag"), ("بلندگو", "megaphone"), ("نقشه", "map"), ("کلید", "key"),
              ("برگه", "clipboard"), ("تابه", "pan"), ("بسته", "box"), ("مشعل", "torch")]
BODY_WORDS = [("لاغر", "slim"), ("باریک", "slim"), ("عضله", "athletic"), ("عضلانی", "athletic"), ("ورزشکار", "athletic"), ("قوی", "athletic"), ("چاق", "round"), ("تپل", "round"), ("گرد", "round")]
STYLE_WORDS = [("چیبی", "chibi"), ("بامزه", "chibi"), ("کودکانه", "chibi"), ("عروسکی", "chibi"), ("استیکر", "sticker"), ("آدمک", "stick"), ("چوبی", "stick"), ("مینیمال", "flat"),
               ("ساده", "flat"), ("فلت", "flat")]
SKIN_WORDS = [("روشن", 0), ("گندمی", 2), ("برنزه", 3), ("تیره", 5), ("سبزه", 3)]

TITLES = ["ساده و مدرن", "بامزه (گردِ کوچک)", "استیکرِ خط‌دور", "ورزشی و پرانرژی"]


def parse_traits(description: str) -> dict:
    """توصیفِ فارسی ⇒ ویژگی‌های سند (فقط آن‌چه گفته شده). کلیدهای ``_colours``/``_expression``/``_role`` اضافه‌اند."""
    t = " ".join(str(description or "").replace("‌", "‌").split())
    out: dict = {}
    for words, key in ((HAIR_WORDS, "hair"), (HAT_WORDS, "hat"), (OUTFIT_WORDS, "outfit"), (BOTTOM_WORDS, "bottoms"), (PROP_WORDS, "prop"), (BODY_WORDS, "body"), (STYLE_WORDS, "style")):
        for w, v in words:
            if has_word(t, w):
                out[key] = v
                break
    if "عینک" in t:
        out["extra"] = "glasses"
    elif "کوله" in t:
        out["extra"] = "backpack"
    elif "پیش‌بند" in t or "پیشبند" in t:
        out["extra"] = "apron"
    elif "ماسک" in t:
        out["extra"] = "mask"
    if "شال" in t:
        out["neck"] = "scarf"
    elif "کراوات" in t:
        out["neck"] = "tie"
    elif "پاپیون" in t:
        out["neck"] = "bowtie"
    if "ریش" in t:
        out["beard"] = True
    if "کک" in t:
        out["freckles"] = True
    if re.search(r"دختر|خانم|زن\b|بانو", t):
        out.setdefault("hair", "long")
        out["blush"] = True
    if re.search(r"پسر|آقا|مرد\b", t):
        out.setdefault("hair", "short")
    if "چشم درشت" in t or "چشم‌درشت" in t:
        out["eye_style"] = "big"
    if "خندان" in t or "شاد" in t:
        out["eye_style"] = out.get("eye_style", "happy")
        out["_expression"] = "happy"
    for word, idx in SKIN_WORDS:
        if f"پوست {word}" in t or f"پوستِ {word}" in t:
            out["skin"] = D.SKIN_PRESETS[idx]
    for words, role in ROLE_WORDS.items():
        if has_word(t, *role):
            out["_role"] = words
            break
    cols = []
    for w, hx in COLOUR_WORDS.items():
        m = re.search(rf"(\w+)?\s*{w}\w*", t)
        if m:
            cols.append((t.find(w), hx, w))
    cols.sort()
    out["_colours"] = [(w, hx) for _, hx, w in cols]
    return out


def _doc_for(role: str, brand: list[str], name: str, traits: dict, *, logo: bool, tweak: dict) -> dict:
    """سندِ کاملِ شخصیت را از نقش، رنگ‌های برند، نام و ویژگی‌ها می‌سازد و normalize می‌کند.
    ورودی: role: str، brand: list[str]، name: str، traits: dict، logo: bool، tweak: dict؛ خروجی:
    dict.
    فراخوانی‌ها: S.new_doc، D.normalize.
    """
    from . import services as S

    base = S.new_doc(role, brand, name, style=traits.get("style", "flat"), logo=logo)
    for k, v in traits.items():
        if not k.startswith("_") and k in D.DEFAULTS:
            base[k] = v
    return D.normalize({**base, **tweak}, name=name)


#: وقتی دلیلِ مدل فقط دو سه واژه است («شادی و کمک‌رسانی»)
WHY_AI = "پیشنهادِ هوش مصنوعی از روی توصیفِ شما؛ هر تکه را بعداً می‌توانید عوض کنید."


def look_title(role: str, doc: dict) -> str:
    """عنوانِ ایده از خودِ ظاهرش («مربی با هدبند و گوشی»). ورودی: نقش، سند؛ خروجی: متن.

    مدلِ کوچک عنوانِ بی‌معنا می‌نوشت («پروانه چغر»)؛ این عنوان همیشه همان چیزی است که در تصویر دیده می‌شود."""
    seen = [D.CHOICE_LABELS_FA[k][doc[k]] for k in ("hat", "extra", "prop") if doc.get(k) not in (None, "none")]
    who = (B.ROLES.get(role) or B.ROLES[B.DEFAULT_ROLE])["fa"]
    return f"{who} با " + " و ".join(seen[:2]) if seen else f"{who}، {D.CHOICE_LABELS_FA['outfit'].get(doc.get('outfit'), 'ساده')}"


def _role_of(store) -> str:
    """نقشی که از حوزهٔ کارِ خودِ فروشگاه برمی‌آید (`services.suggest_role`) وقتی توصیف نقشی نگفته؛ پیش‌تر همه «مربیِ ورزش» با دمبل می‌شدند."""
    from . import services as S

    return S.suggest_role(store)


def _colour_targets(description: str) -> dict:
    """«لباس قرمز»، «موی مشکی» ... ⇒ {کلید: رنگ}."""
    t = str(description or "")
    out: dict = {}
    for word, hx in COLOUR_WORDS.items():
        for target, key in (("لباس", "top"), ("تی‌شرت", "top"), ("تیشرت", "top"), ("هودی", "top"), ("مو", "hair_colour"), ("شلوار", "bottom"), ("کفش", "shoes"), ("کلاه", "hat_colour"),
                            ("شال", "neck_colour"), ("هدبند", "hat_colour"), ("عینک", "extra_colour")):
            if re.search(rf"{target}\w*\s*(?:ی\s*)?{word}", t) or re.search(rf"{word}\w*\s+{target}", t):
                out[key] = hx
    return out


def preview_pose(doc: dict) -> str:
    """ژستِ پیش‌نمایشِ کارتِ ایده. «سلام» دستِ خالی است و وسیله را نشان نمی‌دهد؛ پس وقتی ایده وسیله‌ای دارد (دمبل، گوشی، ...) با ژستِ ایستاده نمایش می‌دهیم تا آنچه
    در عنوان و توصیف قول داده‌ایم دیده شود."""
    prop = str((doc or {}).get("prop") or "none")
    return "stand" if prop != "none" else "wave"


def rule_options(store, description: str, brand: list[str], *, logo: bool, n: int = 4) -> list[dict]:
    """گزینه‌های ایدهٔ شخصیت را بدونِ هوش‌مصنوعی و فقط با قاعده می‌سازد: ویژگی‌ها را از توضیح
    می‌خواند و برای هر نقش یک سند می‌دهد.
    ورودی: store، description: str، brand: list[str]، logo: bool، n: int = 4؛ خروجی: list[dict].
    فراخوانی‌ها: parse_traits، _colour_targets، _doc_for، D.normalize.
    """
    traits = parse_traits(description)
    role = traits.get("_role") or _role_of(store)
    colours = _colour_targets(description)
    name = store.name
    variants = [
        {"style": "flat", "title": TITLES[0], "why": "رنگ‌های تخت و تمیز؛ برای پست و سایت مناسب است."},
        {"style": "chibi", "title": TITLES[1], "why": "سرِ بزرگ و چشمِ درشت؛ دوست‌داشتنی‌تر و برای استیکر و استوری عالی است.", "tweak": {"eye_style": "big", "blush": True}},
        {"style": "sticker", "title": TITLES[2], "why": "خطِ دورِ پررنگ و حاشیهٔ سفید؛ روی هر زمینه‌ای از پس‌زمینه جدا می‌شود.", "tweak": {"outfit": "hoodie" if role != "coach" else "jersey"}},
        {"style": "flat", "title": TITLES[3], "why": "یک حالتِ پرانرژی‌تر با لباس و وسیلهٔ دیگر.", "tweak": {"outfit": "track", "bottoms": "joggers", "prop": "dumbbell", "body": "athletic"}}
        if role == "coach" else
        {"style": "flat", "title": "خبررسانِ پرانرژی", "why": "با بلندگو در دست؛ برای اعلامِ محصولِ تازه و پیشنهادِ روز.", "tweak": {"prop": "megaphone", "eye_style": "big"}},
    ]
    out = []
    for v in variants[:n]:
        tw = dict(v.get("tweak") or {})
        for k in list(tw):
            if k in traits and not k.startswith("_"):
                tw.pop(k)                                # چیزی که کاربر گفته از ایده‌ی پیش‌فرض مهم‌تر است
        style = traits.get("style") or v["style"]
        if "style" in traits and len(out) > 0:
            style = v["style"]                           # سبکِ گفته‌شده فقط در ایدهٔ اول، بقیه تنوع
        doc = _doc_for(role, brand, name, {**traits, "style": style}, logo=logo, tweak=tw)
        for k, hx in colours.items():
            doc[k] = hx
        out.append({"title": v["title"], "why": v["why"], "doc": D.normalize(doc, name=name), "source": "rule", "role": role})
    return out


# ───────────────────────────── هوش مصنوعی

SYSTEM = ("You help a brand design a cartoon mascot from a short Persian description. Reply with ONE JSON object only. "
          "You may ONLY choose values from the given option lists (never invent new values, never describe a real person or a famous character). "
          "Give 4 different concepts. Colours are #rrggbb. why = one full natural Persian sentence of 8 to 16 words: what the viewer feels and why it suits this business; never give the character a personal name. "
          "prop and outfit belong to THIS business: a barbell or a tank top only for a gym or a coach, a pan only for food.")


#: وسیله‌ای که به کارِ هر نقش می‌آید (برای پیشنهادِ بی‌ربطِ مدل). آزمونِ دو فروشگاه، ۱۴۰۵/۱۰/۰۵: مدل برای فروشندهٔ آبپاش «کشاورز با هالتر» داد
ROLE_PROPS = {"coach": ("clipboard", "dumbbell", "phone"), "farmer": ("clipboard", "box", "map"), "cook": ("pan", "clipboard"), "courier": ("box", "phone", "map"),
              "advisor": ("tablet", "clipboard", "phone")}
#: وسیله و لباسی که فقط با یک نقش معنا دارد (یا فقط وقتی خودِ کاربر گفته)
ONLY_FOR = {"dumbbell": "coach", "barbell": "coach", "pan": "cook", "torch": "", "bat": "", "tank": "coach", "jersey": "coach"}
_GYM_TALK = re.compile(r"ورزش|هالتر|دمبل|باشگاه|عضل|تمرین")


def fit_to_trade(traits: dict, role: str, said: dict, used: set[str]) -> tuple[dict, bool]:
    """وسیله و لباسِ پیشنهادیِ مدل را با کارِ فروشگاه می‌سنجد؛ بی‌ربط ⇒ وسیلهٔ همان نقش (تکراری نباشد). گفتهٔ خودِ کاربر دست نمی‌خورد.

    ورودی: ویژگی‌های مدل، نقش، ویژگی‌های گفته‌شدهٔ کاربر، وسیله‌های گزینه‌های پیشین؛ خروجی: (ویژگی‌ها، عوض شد؟)."""
    out, changed = dict(traits), False
    prop = out.get("prop")
    if "prop" not in said and ONLY_FOR.get(prop, role) != role:
        choices = ROLE_PROPS.get(role, ("box", "tablet", "clipboard"))
        out["prop"], changed = next((p for p in choices if p not in used), choices[0]), True
    if "outfit" not in said and ONLY_FOR.get(out.get("outfit"), role) != role:
        out["outfit"], changed = "tshirt", True
    return out, changed


def _schema() -> str:
    """شمای JSON ِ مورد انتظار از مدلِ هوش‌مصنوعی را به‌صورتِ متن برمی‌گرداند.
    خروجی: str.
    """
    opts = {k: list(v) for k, v in D.CHOICES.items() if k not in ("logo",)}
    return ('{"concepts": [{"title": str, "why": str, "traits": {' + ", ".join(f'"{k}": one of {v}' for k, v in opts.items()) + ', "skin": "#rrggbb", "hair_colour": "#rrggbb", "top": "#rrggbb", "bottom": "#rrggbb", '
            '"blush": bool, "freckles": bool, "beard": bool}}]}')


def build_prompt(store, description: str, brand: list[str]) -> str:
    """پرامپتِ «توصیفِ شخصیت ⇒ چند ایده» را برای مدلِ هوش‌مصنوعی می‌سازد.
    ورودی: store، description: str، brand: list[str]؛ خروجی: str.
    """
    return (f"Brand: {store.name}\nBusiness: {getattr(store, 'business_type', '')}\nBrand colours: {', '.join(brand) or 'none'}\nPersian description of the character:\n{description.strip()[:600]}\n"
            f"Return JSON of this shape: {_schema()}")


def _valid(d) -> tuple[bool, list[str]]:
    """پاسخِ هوش‌مصنوعی را از نظرِ ساختار می‌سنجد؛ برمی‌گرداند (معتبر؟، فهرستِ مشکل‌ها).
    ورودی: d؛ خروجی: tuple[bool, list[str]].
    """
    ok = isinstance(d, dict) and isinstance(d.get("concepts"), list) and len(d["concepts"]) >= 1
    return ok, [] if ok else ["concepts خالی است"]


def default_ask(store, prompt: str):
    """پرسشِ هوش‌مصنوعی را از راهِ دروازهٔ AI (با سقفِ زمان) می‌فرستد؛ در دسترس نبودن ⇒ AIUnavailable.
    ورودی: store، prompt: str؛ خروجی: نتیجهٔ run_bounded.
    خطا: IA.AIUnavailable؛ فراخوانی‌ها: IA.AIUnavailable، gateway.text_provider،
    recorded_json_call، IA.run_bounded، models_for، translate._describe.
    """
    from apps.ideabank import ai as IA
    from django.conf import settings

    if getattr(settings, "IS_TEST", False):
        raise IA.AIUnavailable("زیرِ آزمون هوشِ مصنوعیِ واقعی صدا زده نمی‌شود.")

    def go():
        """اجرای واقعیِ فراخوانیِ مدلِ متنی با ثبتِ JSON و فهرستِ مدل‌ها؛ برمی‌گرداند (نتیجه، مدل).
        خروجی: tuple (2 مقدار).
        فراخوانی‌ها: gateway.text_provider، recorded_json_call، models_for، translate._describe.
        """
        from apps.ai.models import AIRequest
        from apps.ai.services import recorded_json_call
        from apps.photoedit import translate
        from services.ai import gateway
        from services.ai.priority import TEXT
        from services.ai.router import TASK_REASONING, models_for

        provider = gateway.text_provider(store, kind=TEXT)
        parsed, _row = recorded_json_call(store=store, task_type=AIRequest.TaskType.REASONING, prompt_id="brandchar_concepts", prompt_version="1", provider=provider,
                                          models=models_for(TASK_REASONING), prompt=prompt, system=SYSTEM, validate=_valid, validation_message="ایده‌های شخصیت ناقص بود")
        return parsed, (translate._describe(provider) or {})

    try:
        return IA.run_bounded(("concepts", getattr(store, "pk", 0) or 0), go)
    except IA.AIUnavailable:
        raise
    except Exception as exc:  # noqa: BLE001
        raise IA.AIUnavailable(IA.reason_text(exc), parkable=IA._outage(exc)) from exc


def deferred_generate(store, *, description: str, logo: bool = False, _user_id=None) -> dict:
    """اجرای صف‌دار (compute.deferred): همان generate با هوش مصنوعیِ واقعی؛ یک «مجموعهٔ ایده» (CharacterConcept) تازه می‌سازد و همان JSON ِ view را برمی‌گرداند."""
    from django.contrib.auth import get_user_model

    from .models import CharacterConcept
    from .views import _concept_dict

    out = generate(store, description, logo=logo, use_ai=True)
    if out["source"] != "ai":
        # هوش مصنوعی هنوز آزاد نیست ⇒ درخواست در صف می‌ماند و دوباره می‌آید. این‌جا هیچ ردیفی ساخته نمی‌شود، چون ایده‌های
        # قاعده‌ای همان لحظهٔ درخواست (در view) یک بار ذخیره شده‌اند؛ پیش‌تر هر تلاشِ دوباره یک ردیفِ تکراری به فهرستِ مشتری می‌افزود.
        return {"ai_used": False, "source": out["source"], "ai": {"used": False, "reason": out["note"]}}
    user = get_user_model().objects.filter(pk=_user_id).first() if _user_id else None
    row = CharacterConcept.objects.create(store=store, created_by=user, description=description[:600], options=out["options"], source=out["source"], note=out["note"][:240])
    return {**_concept_dict(row, store=store, previews=True), "ai_used": out["source"] == "ai"}


def generate(store, description: str, *, logo: bool = False, n: int = 4, use_ai: bool = True, ask: Callable | None = None) -> dict:
    """⇒ {options[{title، why، doc، source}]، source: ai|rule، note}. همیشه دست‌کم یک ایده برمی‌گرداند."""
    from . import services as S

    description = " ".join(str(description or "").split())[:600]
    brand = S.brand_colours(store)
    rule = rule_options(store, description, brand, logo=logo, n=n)
    note = ""
    if not use_ai:
        return {"options": rule, "source": "rule", "note": "ساخته‌شده با قاعده‌های فارسی (بدونِ هوش مصنوعی)."}
    try:
        prompt = build_prompt(store, description, brand)
        parsed = ask(store, prompt) if ask is not None else default_ask(store, prompt)[0]
    except Exception as exc:  # noqa: BLE001
        reason = getattr(exc, "args", [""])[0] or str(exc) or exc.__class__.__name__
        from apps.ideabank import ai as IA

        return {"options": rule, "source": "rule", "parkable": bool(IA._outage(exc)),
                "note": away(reason) + ". ایده‌ها با قاعده‌های فارسی ساخته شد؛ بعداً دوباره امتحان کنید."}
    options = []
    base_traits = parse_traits(description)
    role = base_traits.get("_role") or _role_of(store)
    for item in (parsed.get("concepts") or [])[:n] if isinstance(parsed, dict) else []:
        if not isinstance(item, dict) or not isinstance(item.get("traits"), dict):
            continue
        traits = {k: v for k, v in item["traits"].items() if k in D.DEFAULTS and k != "layers"}
        traits, changed = fit_to_trade(traits, role, base_traits, {o["doc"].get("prop") for o in options})
        doc = _doc_for(role, brand, store.name, {**base_traits, **{k: v for k, v in traits.items() if k in D.CHOICES}}, logo=logo, tweak={k: v for k, v in traits.items() if k in D.COLOUR_KEYS or k in D.BOOLS})
        why = " ".join(str(item.get("why") or "").split())[:200]
        if changed and role != "coach" and _GYM_TALK.search(why):
            why = ""                                       # دلیلِ «استایلِ ورزشی» دیگر با شخصیت جور نیست
        options.append({"title": look_title(role, doc), "why": why if len(why.split()) >= 5 else WHY_AI, "doc": doc, "source": "ai", "role": role})
    if not options:
        return {"options": rule, "source": "rule", "note": "پاسخِ مدل قابلِ‌استفاده نبود؛ ایده‌ها با قاعده‌های فارسی ساخته شد."}
    for r in rule:                                     # اگر مدل کمتر از n ایده داد، با ایده‌های قاعده‌محور کامل شود
        if len(options) >= n:
            break
        options.append(r)
    return {"options": options[:n], "source": "ai", "note": note}
