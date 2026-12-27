"""حالتِ «هوش مصنوعی»: ایده به فارسی ⇒ پارامترهای ترکیب (یا کدِ Remotion).

همهٔ فراخوانی‌ها از مسیریابِ متنِ پروژه می‌گذرند (لوکال روی گرهٔ پردازش ⇄ متیس؛ services.ai.gateway.text_provider). اعتبارِ متیس
تمام شده است (HTTP 402): این‌جا هیچ‌وقت خطا نمی‌ترکد — پیامِ روشنِ فارسی می‌دهد و برای «پارامترها» یک پیش‌نویسِ ساده از روی خودِ متنِ کاربر
می‌سازد (بی‌هوش‌مصنوعی)، تا صفحه کار کند و وقتی هوش مصنوعی برگشت، همان مسیر خودکار فعال شود. حالتِ قالبی اصلاً به AI نیاز ندارد.
"""
# ── نقشهٔ فایل (خودکار؛ با تغییرِ ساختار به‌روز کنید) ──
# اجزای اصلی: AIUnavailable، ensure_available، get_provider، tidy، explain، salvage_scenes، polish، script_from_idea،
# patch_from_chat و 4 مورد دیگر
# وابسته به: brandchar.inject، compute.deferred، motion.assets، motion.catalog، motion.components، motion.motionlib،
# motion.patch و 9 مورد دیگر
# توسط: motion.critique، motion.custom_ai، motion.views، motion.views_v2
# آزمون‌ها: brandchar.tests_persona، compute.tests_deferred، compute.tests_deferred_e، motion.tests_api و 6 مورد دیگر
from __future__ import annotations

import json
import logging
import re

from services.research import news as real_news
from services.ai.away import away
from services.ai.promise import PROMISE, promised_points
from apps.brandchar.inject import with_persona

from . import assets, catalog, components, motionlib, patch as patch_mod, promptkit, safety, specs
from . import honest, icon_words, scene_photo, sense
from .product_shot import facts_line, product_facts, product_in_idea, with_product_photo

logger = logging.getLogger(__name__)

MSG_UNAVAILABLE = "هوش مصنوعی الان در دسترس نیست"
CALL_TIMEOUT = 150


class AIUnavailable(Exception):
    """هوش مصنوعی جواب نداد؛ ``parkable`` = با صبر درست می‌شود (گره خاموش/شلوغ، اعتبار، مهلت) ⇒ می‌شود «در صف» گذاشت (compute.deferred)."""

    def __init__(self, *args, parkable: bool | None = None):
        """سازندهٔ کلاس: مقداردهیِ اولیهٔ شیء و ویژگی‌های آن. ورودی: *args، parkable: bool | None =
        None. ویژگی‌ها: parkable.
        """
        super().__init__(*args)
        self.parkable = None if parkable is None else bool(parkable)         # None = نامعلوم (از روی متنِ خطا حدس زده می‌شود)


def _outage(exc) -> bool:
    """آیا استثنا یعنی «سرورِ هوش‌مصنوعی در دسترس نیست»؟
    ورودی: exc؛ خروجی: bool.
    فراخوانی‌ها: is_outage.
    """
    try:
        from apps.compute.deferred import is_outage

        return is_outage(exc)
    except Exception:  # noqa: BLE001
        return False


def ensure_available(prov) -> None:
    """هیچ مسیری (گرهٔ پردازش / متیس) الان قابل‌امتحان نیست ⇒ `AIUnavailable` با «با صبر درست می‌شود؟» از علتِ واقعی.

    پیش‌تر این‌جا `AIUnavailable(why)` بی‌علت (parkable=None) می‌افتاد و «فقط لوکالِ + گره خاموش» (مثلِ فروشگاهِ چغر) قابلِ صف حساب نمی‌شد
    (is_outage روی خطای بی‌زنجیره False می‌داد). حالا همان خطای مسیریاب (`unavailable_error`) علتِ این استثنا می‌شود: گرهٔ خاموش/شلوغ،
    اعتبارِ تمام‌شده، مهلت ⇒ parkable=True؛ کلیدِ نادرست / «مدل نصب نیست» ⇒ False. ارائه‌دهنده‌ای که فقط availability دارد مثلِ قبل (None) می‌ماند."""
    avail = getattr(prov, "availability", None)
    if not callable(avail):
        return
    ok, why = avail()
    if ok:
        return
    make = getattr(prov, "unavailable_error", None)
    cause = make() if callable(make) else None
    raise AIUnavailable(why or MSG_UNAVAILABLE, parkable=(_outage(cause) if cause is not None else None)) from cause


def get_provider(store, kind: str | None = None):
    """تأمین‌کنندهٔ هوش‌مصنوعیِ فروشگاه برای نوعِ kind را می‌گیرد؛ نبود ⇒ خطا.
    ورودی: store، kind: str | None = None؛ خروجی: نتیجهٔ vision_provider.
    خطا: RuntimeError؛ فراخوانی‌ها: RuntimeError، gateway.vision_provider، fn.
    """
    from django.conf import settings

    from services.ai import gateway

    fn = gateway.text_provider
    if getattr(settings, "IS_TEST", False) and getattr(fn, "__module__", "") == gateway.__name__:
        raise RuntimeError("زیرِ آزمون هوشِ مصنوعیِ واقعی صدا زده نمی‌شود.")
    if kind == "vision":                                       # the owner's qwen3-vl on the node (Metis vision as the fallback)
        return gateway.vision_provider(store)
    return fn(store, kind=kind) if kind else fn(store)        # kind="code": the owner's coder model (qwen3-coder) first, like the site builder


def tidy(text: str) -> str:
    """نقطه‌گذاریِ فارسی: «است.؛ متیس» ⇒ «است؛ متیس»، «است.. یک» ⇒ «است. یک»، فاصله‌های تکراری. سه‌نقطه (…) دست‌نخورده می‌ماند."""
    t = str(text or "")
    t = re.sub(r"\s*([.،؛:!؟?])\s*([؛،])", lambda m: m.group(2), t)             # «.؛» «.،» «!؛» ⇒ فقط جداکننده
    t = re.sub(r"(?<!\.)\.{2}(?!\.)", ".", t)                   # «..» ⇒ «.»  (نه «...»)
    t = re.sub(r"([؛،])(?:\s*\1)+", lambda m: m.group(1), t)
    t = re.sub(r"[ \t]{2,}", " ", t)
    return t.strip()


def _then(msg: str, tail: str) -> str:
    """msg + tail بدونِ دو نقطه‌گذاریِ پشتِ‌سرهم (msg اغلب خودش با «.» تمام می‌شود)."""
    return tidy(str(msg or "").rstrip(" .،؛:") + tail)


def explain(exc: Exception) -> str:
    """خطای هوش‌مصنوعی را به پیامِ فارسیِ قابلِ فهم برای کاربر تبدیل می‌کند.
    ورودی: exc: Exception؛ خروجی: str.
    فراخوانی‌ها: hooks.reason_from_exception، sentence، priority.classify.
    """
    text = str(exc or "").strip()
    try:                                   # یک جملهٔ کوتاه («سرورِ پردازش خاموش است؛ متیس: …») به‌جای متنِ بلندِ تکراریِ هر دو مسیر
        from apps.thumbs import hooks

        short = hooks.reason_from_exception(exc, text, limit=200)
        if short:
            return short
    except Exception:  # noqa: BLE001
        pass
    if exc.__class__.__name__ in ("AllProvidersFailed", "PolicyBlocked") and text:
        return text[:400]
    try:
        from services.ai import priority

        return priority.classify(exc).sentence()[:400]
    except Exception:  # noqa: BLE001
        return (text or exc.__class__.__name__)[:300]


def _json_from(text: str) -> dict:
    """اولین JSON را از متنِ پاسخِ مدل بیرون می‌کشد؛ نامعتبر ⇒ خطا.
    ورودی: text: str؛ خروجی: dict.
    خطا: ValueError؛ فراخوانی‌ها: ValueError.
    """
    t = (text or "").strip()
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", t, flags=re.I)
    m = re.search(r"\{.*\}", t, re.S)
    if not m:
        raise ValueError("پاسخِ هوش مصنوعی JSON نبود.")
    return json.loads(m.group(0))


def _call_json(prov, user: str, system: str, schema: dict, *, temperature: float, num_predict: int, images=None):
    """مدل را با شمای JSON صدا می‌زند (Ollama: format=schema؛ متیس: json_mode) و JSON را برمی‌گرداند."""
    kw = dict(system=system, temperature=temperature, num_predict=num_predict, timeout=CALL_TIMEOUT, json_schema=schema, json_mode=True)
    if images:
        kw["images"] = images
    try:
        raw = prov.generate(user, **kw)
    except TypeError:                           # a provider that does not know structured output: the same call without the schema (the prompt still carries it)
        raw = prov.generate(user, **{k: v for k, v in kw.items() if k not in ("json_schema", "json_mode")})
    return _json_from(raw if isinstance(raw, str) else str(raw or ""))


def salvage_scenes(scenes: list, base: dict) -> tuple:
    """هر صحنه جداگانه اعتبارسنجی می‌شود؛ صحنهٔ خراب دور ریخته می‌شود نه کلِ طرح. ⇒ (spec معتبر, یادداشت‌ها)."""
    good, notes = [], []
    for i, sc in enumerate(scenes[: specs.MAX_SCENES]):
        if not isinstance(sc, dict) or sc.get("type") not in components.COMPONENTS:     # an invented component name = a model that is not following the catalogue: refuse the whole answer
            raise specs.SpecError(f"نوعِ صحنهٔ «{sc.get('type') if isinstance(sc, dict) else sc}» در کتابخانه نیست.")
        try:
            specs.normalize_scene(sc, i)
            good.append(sc)
        except specs.SpecError as exc:
            notes.append(f"صحنهٔ {i + 1} کنار گذاشته شد: {exc}")
    if not good:
        raise specs.SpecError("هیچ‌کدام از صحنه‌های پیشنهادی معتبر نبود.")
    return specs.normalize_spec({**base, "scenes": good}), notes


def polish(spec: dict) -> dict:
    """«صیقلِ کارگردان» روی هر طرحی (هوش مصنوعی یا قاعده‌ای): پلتفرم، حرکتِ دوربین، تأکیدِ عددها؛ فقط چیزهایی که کاربر نگذاشته."""
    out = dict(spec)
    if not out.get("platform") and out.get("aspect") in motionlib.DEFAULT_PLATFORM:
        out["platform"] = motionlib.DEFAULT_PLATFORM[out["aspect"]]
    scenes = []
    for i, sc in enumerate(spec["scenes"]):
        # نشانِ بی‌ربط («ترازو» برای بدن‌سازی)، «۱ ۱/۲ اینچ» و دکمهٔ بی‌فعل درست می‌شود
        sc = dict(sense.cta_button(sense.walk(icon_words.fix(dict(sc)), sense.inch_decimals)))
        if "camera" not in sc and sc["type"] in ("title", "kinetic_title", "quote", "stat", "image_hero", "logo", "counter") and i % 2 == 0:
            sc["camera"] = {"move": "push-in", "amount": 0.35}
        elif "camera" not in sc and sc["type"] in ("product", "app", "price_card") and i % 2 == 1:
            sc["camera"] = {"move": "drift", "amount": 0.4}
        if "emphasis" not in sc and sc["type"] in ("title", "kinetic_title", "cta", "quote"):
            text = str(sc.get("title") or sc.get("text") or "")
            nums = re.findall(r"[\d۰-۹][\d۰-۹.,٬]*", text)
            if nums:
                sc["emphasis"] = nums[:2]
        if sc["type"] == "price_card" and not re.search(r"[\d۰-۹]", str(sc.get("price") or "")):
            sc.pop("unit", None)                     # «استعلام ریال» روی کارتِ قیمت
        scenes.append(sc)
    out["scenes"] = scenes
    return specs.normalize_spec(out)


#: فیلدهایی که متنِ روی صفحه‌اند (برای شمردنِ نکته‌ها و پیدا کردنِ شماره و نشانی)
_POINT_FIELDS = ("items", "steps", "cards", "rows", "points")


def _on_screen(scenes: list) -> str:
    """همهٔ متنِ روی صفحهٔ صحنه‌ها پشتِ هم. ورودی: فهرستِ صحنه‌ها؛ خروجی: str."""
    out: list[str] = []

    def walk(value):
        """رشته‌های تودرتو را جمع می‌کند."""
        if isinstance(value, str):
            out.append(value)
        elif isinstance(value, dict):
            for key, inner in value.items():
                if key not in ("type", "icon", "style", "transition", "ease", "camera"):
                    walk(inner)
        elif isinstance(value, list):
            for inner in value:
                walk(inner)

    walk(scenes)
    return " ".join(out)


def missing_points(scenes: list, idea: str) -> str:
    """آیا طرح به قولِ ایده عمل کرده؟ «سه عادت» ⇒ سه مورد در فهرست/گام/کارت. خروجی: توضیحِ انگلیسیِ کمبود برای مدل، یا «» اگر کامل است."""
    promised = min(promised_points(idea), 5)
    if not promised:
        return ""
    listed = max([len(sc.get(f) or []) for sc in scenes if isinstance(sc, dict) for f in _POINT_FIELDS if isinstance(sc.get(f), list)] or [0])
    if listed >= promised:
        return ""
    # هر نکته می‌تواند صحنهٔ خودش را داشته باشد: عنوان، سه صحنهٔ میانی، دعوت
    middle = [sc for sc in scenes[1:] if isinstance(sc, dict) and sc.get("type") not in ("cta", "social_cta", "logo", "title")]
    if len(middle) >= promised:
        return ""
    return (f"Your plan promises {promised} items but names {listed}. Rewrite the plan with a checklist, steps or list scene that names "
            f"all {promised} as concrete actions the viewer can do today.")


# ── «اول خودِ نکته‌ها» ─────────────────────────────────────────────────────────
# شمردنِ موردها کافی نبود: موشنِ ۹۲ چغر «سه عادتِ کوچک» را وعده می‌داد و سه کارتِ تعریف از برند داشت. حالا مدل پیش از صحنه‌ها ``points`` را می‌نویسد
# (کلیدِ اولِ شِما) و اگر همان‌ها در هیچ صحنه‌ای ننشسته باشد، این‌جا صحنهٔ فهرست از خودشان ساخته می‌شود.

_BENEFIT = re.compile(r"مزیت|دلیل|ویژگی|benefits?|reasons?|features?", re.I)
_HEAD_STOP = re.compile(r"\s+(?:که|برای|از|در|با|تا|و|تو|توی|به)\s|[،؛:.!؟?\n(«]")
_POINT_MIN_WORDS = 3
LIST_SCENE = "checklist"


def points_rule(idea: str) -> str:
    """جمله‌ای که از مدل خودِ نکته‌ها را (پیش از صحنه‌ها) می‌خواهد؛ ایدهٔ بی‌وعده ⇒ ''."""
    n = min(promised_points(idea), 5)
    if not n:
        return ""
    what = ("a true benefit of the product for its buyer, taken only from the product facts above (what it does and what the buyer gains)" if _BENEFIT.search(idea) else
            "something the viewer can do today: what, how much, how often (example of the form: «شبِ قبل لباسِ تمرین را کنارِ در بگذارید»)")
    return (f'\nFirst write "points": the {n} items themselves in Persian, each ONE complete sentence of 4 to 10 words, {what}. '
            f"They are about the topic of the idea, never praise of the brand. Then write the scenes; one list scene shows exactly these {n} points.")


def with_points_key(schema: dict, idea: str) -> dict:
    """شِمای طرح با کلیدِ ``points`` در آغاز (مدل به ترتیبِ کلیدها می‌نویسد). بی‌وعده ⇒ همان شِما."""
    n = min(promised_points(idea), 5)
    if not n:
        return schema
    return {**schema, "properties": {"points": {"type": "array", "minItems": n, "maxItems": n, "items": {"type": "string"}}, **schema["properties"]},
            "required": ["points", *schema.get("required", [])]}


def _tokens(text: str) -> set:
    """واژه‌های معنادارِ متن برای سنجیدنِ هم‌پوشانی."""
    return {w for w in re.findall(r"\w{3,}", real_news.plain(str(text)))}


def points_head(idea: str) -> str:
    """تیترِ فهرست از خودِ ایده: «… سه عادتِ کوچک که تمرین را …» ⇒ «سه عادتِ کوچک». پیدا نشد ⇒ ''."""
    m = PROMISE.search(idea)
    if not m:
        return ""
    return _HEAD_STOP.split(idea[m.start():] + " ", maxsplit=1)[0].strip()[:60]


def place_points(scenes: list, points, idea: str) -> list:
    """نکته‌هایی را که مدل نوشته در طرح می‌نشاند. ورودی: صحنه‌ها، points ِ خام، ایده؛ خروجی: صحنه‌ها.

    اگر صحنه‌ای همان نکته‌ها را دارد چیزی عوض نمی‌شود؛ وگرنه پرجمعیت‌ترین فهرستِ میانی (که معمولاً تعریف از برند است) جایش را به فهرستِ نکته‌ها می‌دهد،
    و اگر فهرستی نبود یک صحنهٔ تازه پیش از دعوتِ آخر می‌آید."""
    promised = min(promised_points(idea), 5)
    rows = [re.sub(r"^[\s*•\-–\d۰-۹.)]+", "", re.sub(r"\s+", " ", str(p))).strip(" .") for p in (points or []) if isinstance(p, str)]
    rows = [p[:100] for p in dict.fromkeys(rows) if len(p.split()) >= _POINT_MIN_WORDS and re.search("[\u0600-\u06ff]|[A-Za-z]{3}", p)][:promised or 5]
    if not promised or len(rows) < min(promised, 2):
        return scenes
    middle = range(1, len(scenes))
    texts = {i: _tokens(_on_screen([scenes[i]])) for i in middle if isinstance(scenes[i], dict)}
    shown = [i for i, have in texts.items() if sum(len(_tokens(p) & have) >= 0.6 * max(1, len(_tokens(p))) for p in rows) >= max(2, len(rows) - 1)]
    if shown:
        return scenes
    words = sum(len(p.split()) for p in rows)
    scene = {"type": LIST_SCENE, "duration": round(min(12.0, max(6.0, 1.5 + 0.34 * words)), 1), "title": points_head(idea), "items": rows}
    lists = [i for i in texts if any(isinstance(scenes[i].get(f), list) and scenes[i][f] for f in _POINT_FIELDS)]
    if lists:
        i = max(lists, key=lambda k: max(len(scenes[k].get(f) or []) for f in _POINT_FIELDS if isinstance(scenes[k].get(f), list)))
        return [*scenes[:i], scene, *scenes[i + 1:]]
    at = len(scenes) - 1 if isinstance(scenes[-1], dict) and scenes[-1].get("type") in ("cta", "social_cta", "logo") else len(scenes)
    return [*scenes[:max(1, at)], scene, *scenes[max(1, at):]]


def keep_contacts(scenes: list, idea: str) -> list:
    """شمارهٔ تماس و نشانیِ سایتی که کاربر در ایده نوشته اگر هیچ‌جای طرح نیامده، در یادداشتِ صحنهٔ دعوت می‌نشیند. خروجی: فهرستِ صحنه‌ها."""
    shown = re.sub(r"[\s\-]", "", _on_screen(scenes)).translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789")).lower()
    wanted = [m.group(0).strip() for m in (_PHONE.search(idea), _SITE.search(idea)) if m]
    lost = [w for w in wanted
            if re.sub(r"[\s\-]", "", w).translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789")).lower() not in shown]
    if not lost:
        return scenes
    for sc in reversed(scenes):
        if isinstance(sc, dict) and sc.get("type") == "cta":
            sc["note"] = " | ".join(x for x in [str(sc.get("note") or "").strip(), *lost] if x)
            break
    else:
        scenes = [*scenes, {"type": "cta", "duration": 4, "title": "با ما در تماس باشید", "button": lost[0], **({"note": lost[1]} if len(lost) > 1 else {})}]
    return scenes


def store_address(scenes: list, store) -> list:
    """ویدویی که هیچ شماره و نشانی ندارد، نشانیِ سایتِ ثبت‌شدهٔ فروشگاه را در صحنهٔ دعوت می‌گیرد (بیننده باید بداند کجا برود). سایت ثبت نشده ⇒ بی‌تغییر."""
    links = getattr(store, "social_links", None) or {}
    site = re.sub(r"^https?://(www\.)?", "", str(links.get("website") or "")).strip("/ ") if isinstance(links, dict) else ""
    said = _on_screen(scenes)
    if not site or len(site) > 40 or _PHONE.search(said) or _SITE.search(said):
        return scenes
    for sc in reversed(scenes):
        if isinstance(sc, dict) and sc.get("type") == "cta":
            sc["note"] = " | ".join(x for x in [str(sc.get("note") or "").strip(), site] if x)
            break
    return scenes


NEWS_RULE = (
    "This is a NEWS video. Choose the ONE item that suits this audience best. Scene 1 (title) is its headline, shortened to at most 9 words. Then say in one scene what "
    "happened, only from the item. Then a list or steps scene with the practical points the audience can use (general, true advice, no invented facts). End with the cta."
)


def news_for(store, idea: str) -> list:
    """خبرهای واقعی برای ایدهٔ خبری («خبرِ ورزشیِ روز»). ورودی: فروشگاه، متنِ ایده؛ خروجی: ردیف‌ها یا [] (ایدهٔ عادی، یا فید در دسترس نیست)."""
    if not real_news.wants_news(idea):
        return []
    return real_news.latest(idea, getattr(store, "description", "") or "", limit=6)


def credit_news(scenes: list, rows: list) -> list:
    """نامِ منبعِ خبری که مدل واقعاً نوشته روی صحنهٔ اول می‌آید («ایسنا، ۵ دی»). هیچ‌کدام پیدا نشد ⇒ بی‌تغییر (چیزی حدس زده نمی‌شود)."""
    said = set(re.findall(r"\w{3,}", real_news.plain(json.dumps(scenes, ensure_ascii=False))))
    best = max(rows, key=lambda x: len(said & set(re.findall(r"\w{3,}", real_news.plain(x["title"])))))
    words = set(re.findall(r"\w{3,}", real_news.plain(best["title"])))
    if len(said & words) < max(2, len(words) // 3) or not isinstance(scenes[0], dict):
        return scenes
    first = dict(scenes[0])
    first["kicker"] = f"منبع: {real_news.credit(best)}"
    return [first, *scenes[1:]]


def _brand_name(store) -> str:
    """نامِ برند برای نوشتهٔ روی فیلم: نامِ فارسیِ خودِ فروشگاه («اباوان»، نه «ABAone»). ورودی: Store؛ خروجی: str."""
    from apps.stores import brand

    try:
        return brand.display_name(store) or getattr(store, "name", "")
    except Exception:  # noqa: BLE001 — فروشگاهِ آزمایشیِ بی‌دیتابیس
        return getattr(store, "name", "")


def script_from_idea(store, idea: str, *, style: str, aspect: str = "9:16", lang: str = "fa", seconds: int = 24,
                     provider=None, brand: dict | None = None, platform: str = "", about: str = "", picture: bool = False) -> dict:
    """⇒ {"spec", "source": "ai"|"rules", "message", "title", "components", "prompt_chars"}.

    ``picture``: برای ایدهٔ بی‌عکس (خدمات، خبر) عکسِ آغاز هم ساخته شود (چند دقیقه کارِ کارت؛ فقط از مسیرِ صف‌دار)."""
    idea = (idea or "").strip()
    if len(idea) < 3:
        raise specs.SpecError("ایده را بنویسید (حداقل چند کلمه).")
    idea = idea[:2000]
    st = catalog.get(style)
    if not st:
        raise specs.SpecError("سبک را انتخاب کنید.")
    base = {"style": style, "aspect": aspect, "lang": lang, "fps": 30, "brand": brand or {}, "platform": platform}
    kit = None
    try:
        prov = provider if provider is not None else get_provider(store)
        ensure_available(prov)
        kit = promptkit.build_prompt(idea, style=style, aspect=aspect, lang=lang, seconds=seconds, brand_name=_brand_name(store),
                                     about=about or (getattr(store, "description", "") or ""), platform=platform)
        system = with_persona(store, kit["system"], "motion")
        named = product_in_idea(store, idea)
        facts = facts_line(named)
        if facts:
            kit["user"] += "\n" + facts
        rows = news_for(store, idea)
        if rows:
            kit["user"] += "\n\n" + real_news.block(rows) + NEWS_RULE
        kit["user"] += points_rule(idea)
        kit["schema"] = with_points_key(kit["schema"], idea)
        picture = picture and scene_photo.is_wanted(store, named)
        if picture:
            kit["user"] += scene_photo.rule(named, bool(rows))
            kit["schema"] = scene_photo.with_key(kit["schema"])
        data = _call_json(prov, kit["user"], system, kit["schema"], temperature=0.4, num_predict=2400)
        scenes = data.get("scenes") if isinstance(data, dict) else None
        if not isinstance(scenes, list) or not scenes:
            raise ValueError("پاسخِ هوش مصنوعی صحنه نداشت.")
        scenes = place_points(scenes, data.get("points"), idea)
        lacking = missing_points(scenes, idea)
        if lacking:                                  # یک بارِ دیگر با گفتنِ دقیقِ کمبود؛ اگر باز هم کم بود همان طرحِ اول می‌ماند
            try:
                again = _call_json(prov, kit["user"] + "\n\n" + lacking, system, kit["schema"], temperature=0.5, num_predict=2400)
                if isinstance(again.get("scenes"), list) and again["scenes"]:
                    better = place_points(again["scenes"], again.get("points"), idea)
                    if not missing_points(better, idea):
                        data, scenes = again, better
            except Exception as exc:  # noqa: BLE001 — تلاشِ دوم اختیاری است
                logger.info("motion ai: second try for the promised items failed (%s)", exc)
        # ادعای بی‌پشتوانه («نصبِ آسان»، «باکیفیت») و سایزِ ناخوانا پیش از هر چیزِ دیگر برداشته می‌شود
        scenes = honest.clean([s for s in scenes if isinstance(s, dict)], honest.known_text(store, named, about, idea, *[f"{r.get('title')} {r.get('summary')}" for r in rows or []]),
                              product=named, facts=product_facts(named, limit=6) if named is not None else None)
        if rows:
            scenes = sense.news_first(credit_news(scenes, rows), rows)
        scenes = with_product_photo(store_address(keep_contacts(scenes, idea), store), store, idea)
        if picture:
            scenes = scene_photo.with_scene_picture(scenes, store, data.get("picture"), aspect=aspect, news=bool(rows))
        spec, notes = salvage_scenes(scenes, base)
        return {"spec": polish(spec), "source": "ai", "message": "؛ ".join(notes), "title": str(data.get("title") or "")[:120],
                "components": kit["ids"], "prompt_chars": kit["chars"]}
    except Exception as exc:  # noqa: BLE001 — هر شکستِ مسیر ⇒ پیش‌نویسِ ساده
        logger.info("motion ai: falling back to rules (%s)", exc)
        msg = away(explain(exc)) if not isinstance(exc, (ValueError, specs.SpecError)) else "پاسخِ هوش مصنوعی قابل‌استفاده نبود"
        spec = polish(specs.normalize_spec({**base, "scenes": with_product_photo(rules_scenes(idea, lang), store, idea)}))
        return {"spec": spec, "source": "rules", "title": "", "components": (kit or {}).get("ids", []), "prompt_chars": (kit or {}).get("chars", 0),
                "parkable": not isinstance(exc, (ValueError, specs.SpecError)) and _outage(exc),
                "message": _then(msg, ". یک پیش‌نویسِ ساده از روی متنِ خودتان ساخته شد؛ ویرایشش کنید یا بعداً دوباره امتحان کنید.")}


def patch_from_chat(store, plan: dict, text: str, *, provider=None) -> dict:
    """«تیتر بزرگ‌تر شود» ⇒ {"ops", "say", "source": "ai"|"rules", "message"}. مدل فقط patch می‌نویسد؛ هر patch پیش از برگشت روی طرح آزموده می‌شود.
    مدل در دسترس نباشد یا patch معتبر نبود ⇒ قاعده‌های فارسیِ patch.rules_patch."""
    text = (text or "").strip()
    if len(text) < 2:
        raise specs.SpecError("بنویسید چه چیزی عوض شود.")
    note = ""
    try:
        prov = provider if provider is not None else get_provider(store)
        ensure_available(prov)
        kit = promptkit.build_patch_prompt(plan, text)
        data = _call_json(prov, kit["user"], kit["system"], kit["schema"], temperature=0.2, num_predict=900)
        ops = data.get("ops") if isinstance(data, dict) else None
        if not isinstance(ops, list) or not ops:
            raise ValueError("مدل تغییری پیشنهاد نداد.")
        patch_mod.apply_patch(plan, ops)                         # آزمایشی: نامعتبر ⇒ PatchError ⇒ قاعده‌ها
        return {"ops": ops[: patch_mod.MAX_OPS], "say": str(data.get("say") or "انجام شد.")[:240], "source": "ai", "message": ""}
    except Exception as exc:  # noqa: BLE001
        note = f"{MSG_UNAVAILABLE}: {explain(exc)}" if not isinstance(exc, (ValueError, patch_mod.PatchError)) else "پیشنهادِ مدل قابل‌اعمال نبود"
    res = patch_mod.rules_patch(text, plan)
    res.update(source="rules", message=_then(note, "؛ با قاعده‌های ساده انجام شد." if res["ops"] else "."))
    return res


#: «سه مزیت: الف، ب و ج» / «چهار قدم تا اولین برنامه: …» / "three benefits: …" ⇒ عنوانِ فهرست + بدنه
_COUNT = r"(?:[۰-۹0-9]+|دو|سه|چهار|پنج|شش|two|three|four|five|six)"
_NOUN = r"(?:مزیت|نکته|قدم|گام|دلیل|ویژگی|امکان|مرحله|راه|مورد|حرکت|ترفند|benefits?|tips?|steps?|reasons?|features?|moves?)(?:‌ها)?"
_LIST_INTRO = re.compile(r"^(?P<head>" + _COUNT + r"\s+" + _NOUN + r"(?:\s+[^\s:：]+){0,4})\s*[:：]\s*(?P<body>.+)$", re.S | re.I)
#: جمله‌ای که «دستور به سازنده» است نه متنِ روی صفحه («در پایان دعوت به ثبت‌نام»)
_CTA_SENTENCE = re.compile(r"^(?:و\s+|and\s+)?(?:در\s+(?:پایان|آخر|انتها)|پایان|آخر(?:ش)?|انتها|at the end|in the end|finally|lastly)\b", re.I)
#: مرزِ جمله؛ نقطهٔ وسطِ نشانی و عدد («abaone.net»، «۲.۵») مرز نیست، وگرنه «net، استعلام قیمت …» یک بندِ جدا می‌شد
_SENTENCE = re.compile(r"[\n؛;!؟?]+|\.(?=\s|$)")
#: دستور به سازنده که نباید روی صفحه بیاید («خبرِ ساختگی ننویس»)
_DIRECTIVE = re.compile(r"(?:ننویس|بنویس|نگو|نساز|بساز|نباشد|باشد|do not|don't)(?:ید)?$", re.I)
#: «معرفیِ آبپاش: مستقیم از تولیدکننده، جدولِ سایز، …» ⇒ عنوان + بندها
_HEAD_BODY = re.compile(r"^(?P<head>[^:：]{3,70})[:：]\s+(?P<body>.+)$", re.S)
#: شمارهٔ تماس یا نشانیِ سایت ⇒ جایش دکمهٔ دعوت است، نه بندِ فهرست
_PHONE = re.compile(r"(?:[+＋]?98|[0۰])[0-9۰-۹][0-9۰-۹\-\s]{7,12}[0-9۰-۹]")
_SITE = re.compile(r"\b(?:[a-z0-9\-]+\.)+[a-z]{2,}\b(?:/\S*)?", re.I)
_CTA_KINDS = (
    (("استعلام", "quote"), ("برای قیمت تماس بگیرید", "استعلامِ قیمت"), ("Ask for a quote", "Get a quote")),
    (("ثبت‌نام", "ثبت نام", "عضویت", "sign up", "signup", "register"), ("همین حالا ثبت‌نام کنید", "ثبت‌نام"), ("Sign up now", "Sign up")),
    (("خرید", "سفارش", "buy", "order"), ("همین حالا سفارش دهید", "سفارش"), ("Order now", "Order")),
    (("تماس", "contact", "call us"), ("با ما تماس بگیرید", "تماس"), ("Get in touch", "Contact")),
    (("دانلود", "نصب", "download", "install"), ("همین حالا دانلود کنید", "دانلود"), ("Download now", "Download")),
    (("مشاوره", "advice", "consult"), ("مشاوره بگیرید", "مشاوره"), ("Get advice", "Ask us")),
)


def _fit(text: str, words: int, chars: int) -> str:
    """متن را روی مرزِ واژه می‌برد و هیچ‌وقت وسطِ عبارت («بیش از | …») یا وسطِ واژه نمی‌شکند."""
    text = re.sub(r"\s+", " ", text or "").strip(" -•\t،,;؛:")
    if len(text.split()) <= words and len(text) <= chars:
        return text
    try:
        from apps.thumbs import phrases

        head, _ = phrases.clip(text, words, chars)
        if head:
            return head
    except Exception:  # noqa: BLE001
        pass
    cut = " ".join(text.split()[:words])[:chars]
    return cut.rsplit(" ", 1)[0] if " " in cut and len(cut) >= chars else cut


def _items(body: str) -> list[str]:
    """«الف، ب، و ج» ⇒ [الف، ب، ج]. جداکننده «،» است؛ «و»ِ آغازِ بند حذف می‌شود. در فهرستِ «الف، ب، ج و د» (بدونِ ویرگول پیش از «و») آخرین
    بند فقط وقتی دو نیم‌شدنی باشد (دست‌کم دو واژه در هر طرف) و فهرست دست‌کم سه بند داشته باشد، در آخرین «و» شکسته می‌شود؛ «برنامهٔ ورزشی و غذایی»
    (واژهٔ تک‌کلمه‌ای بعد از «و») هرگز نمی‌شکند."""
    parts = [re.sub(r"^\s*(?:و|and)\s+", "", x, flags=re.I).strip(" -•\t.؛;") for x in re.split(r"[،,\n]+", body)]
    parts = [x for x in parts if x]
    if len(parts) >= 3 and not re.match(r"^\s*(?:و|and)\s+", re.split(r"[،,\n]+", body)[-1].strip() or "", re.I):
        left, sep, right = parts[-1].rpartition(" و ") if " و " in parts[-1] else parts[-1].rpartition(" and ")
        if sep and len(left.split()) >= 2 and len(right.split()) >= 2:
            parts[-1:] = [left, right]
    return [_fit(x, 14, 100) for x in parts][:5]


def _cta_from(sentence: str, lang: str) -> tuple[str, str]:
    """از یک جمله، جملهٔ دعوتِ به اقدام (CTA) و زیرعنوانش را بیرون می‌کشد.
    ورودی: sentence: str، lang: str؛ خروجی: tuple[str, str].
    """
    low = sentence.lower()
    for keys, fa_pair, en_pair in _CTA_KINDS:
        if any(k in low for k in keys):
            return fa_pair if lang == "fa" else en_pair
    return ("همین حالا شروع کنید", "شروع") if lang == "fa" else ("Get started", "Start")


def rules_scenes(idea: str, lang: str = "fa") -> list[dict]:
    """بدونِ هوش مصنوعی: متنِ کاربر را به صحنه تقسیم می‌کند (عنوان، فهرست، دعوت به اقدام).

    «معرفیِ چغر؛ سه مزیت: الف، ب و ج. در پایان دعوت به ثبت‌نام.» ⇒ عنوان «معرفیِ چغر»، فهرستِ «سه مزیت» با بندهای کامل و
    دعوتِ «همین حالا ثبت‌نام کنید» با دکمهٔ «ثبت‌نام» (جمله‌های دستوری مثلِ «در پایان …» روی صفحه نمی‌آیند)."""
    parts = [p.strip(" -•\t") for p in _SENTENCE.split(idea) if p and p.strip(" -•\t")]
    parts = [p for n, p in enumerate(parts) if n == 0 or not _DIRECTIVE.search(p)]
    if not parts:
        parts = [idea.strip()]
    first, rest = parts[0], parts[1:]
    fa = lang == "fa"
    list_title, items, cta_src, others = "", [], "", []
    title_src = first
    m = _LIST_INTRO.match(first)
    if m:                                        # «چهار قدم تا اولین برنامه: …»: هم عنوانِ ویدیو است هم عنوانِ فهرست
        words = m.group("head").split()
        list_title, items = " ".join(words[:2]), _items(m.group("body"))
        title_src = m.group("head") if len(words) > 2 else ""
    else:
        hb = _HEAD_BODY.match(first)
        found = _items(hb.group("body")) if hb else []
        if len(found) >= 2:
            title_src, items = hb.group("head").strip(), found
        elif hb and _LIST_INTRO.match(hb.group("body")):      # «توسعهٔ فردی: سه عادت: الف، ب»
            title_src, rest = hb.group("head").strip(), [hb.group("body"), *rest]
        elif hb and len(first) > 90:
            title_src, rest = hb.group("head").strip(), [hb.group("body"), *rest]
    for part in rest:
        m = _LIST_INTRO.match(part)
        if m and not items:
            list_title, items = " ".join(m.group("head").split()[:2]), _items(m.group("body"))
        elif _CTA_SENTENCE.match(part):
            cta_src = cta_src or part
        else:
            others.append(part)
    contact = next((x for x in items if _PHONE.search(x)), "")      # «استعلام قیمت 0919…» دکمه است، نه بندِ فهرست
    items = [x for x in items if x is not contact] if contact else items
    scenes: list[dict] = []
    if title_src:
        scenes.append({"type": "title", "duration": 4, "title": _fit(title_src, 12, 90)})
    elif not items:
        scenes.append({"type": "title", "duration": 4, "title": _fit(idea, 12, 90)})
    if not items and others:                     # بدونِ «سه مزیت:»: بقیهٔ جمله‌ها بندهای فهرست‌اند (اگر چند تا باشد، آخری دعوت)
        if len(others) >= 2 and not cta_src:
            cta_src = others.pop()
        items = [_fit(x, 14, 100) for x in others[:5]]
    if items:
        scenes.append({"type": "list", "duration": round(min(9.0, 3 + 1.3 * len(items)), 1), "title": list_title or ("نکته‌ها" if fa else "Highlights"),
                       "items": items, "numbered": bool(list_title)})
    if cta_src or contact or len(scenes) > 1:
        title, button = _cta_from(cta_src or contact, lang)
        reach = _PHONE.search(contact or cta_src) or _SITE.search(cta_src or contact)
        if reach:                                              # شماره یا نشانیِ خودِ کاربر روی دکمه می‌نشیند
            button = f"{button}: {reach.group(0).strip()}" if fa else reach.group(0).strip()
        scenes.append({"type": "cta", "duration": 4, "title": title, "button": button})
    else:
        scenes.append({"type": "cta", "duration": 3, "title": "شروع کنید" if fa else "Get started", "button": "ادامه" if fa else "Go"})
    return scenes


SYSTEM_CODE = (
    "You write ONE Remotion 4 composition as a single TSX file. Reply with only the code (no markdown fences). Rules: "
    "import only from \"react\", \"remotion\", \"@remotion/shapes\", \"@remotion/paths\", \"@remotion/noise\" and \"nm-motion\". "
    "No network, no fetch, no window/document access, no external images or fonts. Export `config` = "
    "{{width, height, fps, durationInFrames}} and `export default` a React component. Animate with useCurrentFrame, interpolate, spring, Sequence. "
    "Persian text must be written as plain strings inside elements with direction:'rtl' (never split Persian words into letters). "
    "Use inline styles and SVG only. Keep it under 150 lines."
)


def code_from_idea(store, idea: str, *, style: str = "", aspect: str = "9:16", provider=None) -> dict:
    """از ایدهٔ فارسی یک طرحِ «کد (Remotion)» با مدلِ هوش‌مصنوعی می‌سازد؛ خطا ⇒ پیامِ فارسی.
    ورودی: store، idea: str، style: str = «»، aspect: str = «9:16»، provider = None؛ خروجی:
    dict.
    خطا: specs.SpecError، ValueError، AIUnavailable؛ فراخوانی‌ها: specs.SpecError،
    prov.generate، get_provider، ValueError، safety.scan، AIUnavailable.
    """
    idea = (idea or "").strip()[:2000]
    if len(idea) < 3:
        raise specs.SpecError("توضیحِ ویدیو را بنویسید.")
    w, h = specs.ASPECTS.get(aspect, (1080, 1920))
    try:
        prov = provider if provider is not None else get_provider(store, kind="code")
        st = catalog.get(style)
        hint = f" Use the look of the '{st['name_en']}' style (colours {st['palette']}, fonts {st['font']['latin']}/{st['font']['fa']})." if st else ""
        user = f"Canvas {w}x{h}, 30 fps, about 6 seconds.{hint}\nVideo idea (Persian):\n{idea}"
        raw = prov.generate(user, system=SYSTEM_CODE, temperature=0.3, num_predict=2600, timeout=CALL_TIMEOUT)
        code = re.sub(r"^```(?:tsx|typescript|ts|jsx|js)?\s*|\s*```$", "", (raw if isinstance(raw, str) else str(raw or "")).strip(), flags=re.I)
        if "export default" not in code:
            raise ValueError("کدِ نوشته‌شده ساختارِ لازم را نداشت.")
        try:
            safety.scan(code)
        except safety.UnsafeCode as exc:
            return {"code": code, "source": "ai", "warning": f"کدِ نوشته‌شده قاعده‌های امنیتی را رعایت نکرد: {exc}"}
        return {"code": code, "source": "ai", "warning": ""}
    except Exception as exc:  # noqa: BLE001
        raise AIUnavailable(f"{MSG_UNAVAILABLE}: {explain(exc)}", parkable=_outage(exc)) from exc


def deferred_code_from_idea(store, *, idea: str, style: str = "", aspect: str = "9:16", _user_id=None) -> dict:
    """اجرای صف‌دار (compute.deferred): همان code_from_idea با هوش مصنوعیِ واقعی."""
    return code_from_idea(store, idea, style=style, aspect=aspect)


def deferred_script_from_idea(store, *, idea: str, style: str, aspect: str = "9:16", lang: str = "fa", seconds: int = 24, brand=None, platform: str = "",
                              about: str = "", _user_id=None) -> dict:
    """اجرای صف‌دار (compute.deferred): همان script_from_idea با هوش مصنوعیِ واقعی."""
    return script_from_idea(store, idea, style=style, aspect=aspect, lang=lang, seconds=seconds, brand=brand or {}, platform=platform, about=about, picture=True)


__all__ = ["script_from_idea", "code_from_idea", "rules_scenes", "AIUnavailable", "assets"]
