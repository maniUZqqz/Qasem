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
from apps.common import fatext
from apps.common.contacts import true_contacts

from . import assets, catalog, components, motionlib, patch as patch_mod, promptkit, safety, specs
from . import honest, icon_words, said_numbers, scene_photo, sense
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


def _seconds(scene: dict) -> float:
    """مدتِ صحنه (ثانیه)؛ نبود یا ناخوانا ⇒ ۴."""
    try:
        return max(1.0, float(scene.get("duration") or 4))
    except (TypeError, ValueError):
        return 4.0


def fit_seconds(scenes: list, seconds: int, *, lang: str = "fa", promised: bool = False) -> list:
    """مدتِ طرح را به خواستهٔ کاربر می‌رساند. ورودی: صحنه‌های معتبر، ثانیهٔ خواسته‌شده، زبان، ایده نکته وعده داده؟؛ خروجی: صحنه‌ها.

    «موشنِ ۲۰ ثانیه‌ای» ۳۳ ثانیه می‌شد: مدل به هر صحنه وقتِ دلخواه می‌داد و فهرستِ کامل‌شده طولانی‌تر هم می‌شد. اول هر صحنه تا وقتِ خواندنش کوتاه می‌شود
    (``qa.reading_needed``)؛ اگر باز بیش از ۲۰٪ بلندتر بود، صحنهٔ میانی‌ای می‌رود که مدت را به خواسته نزدیک‌تر کند. صحنهٔ اول، دعوتِ آخر و خودِ نکته‌ها می‌مانند."""
    from . import qa

    total = sum(map(_seconds, scenes))
    if not seconds or total <= seconds * 1.12:
        return scenes
    keep = list(scenes)

    def least(sc: dict) -> float:
        """کوتاه‌ترین مدتِ خواندنیِ صحنه (هیچ‌وقت بلندتر از مدتِ خودش نمی‌شود)."""
        return min(_seconds(sc), max(2.5, qa.reading_needed(sc, lang), qa.speech_needed(sc)))

    def rows(sc: dict) -> int:
        """تعدادِ نکته‌های صحنه؛ پرنکته‌ترین صحنه همان وعدهٔ ایده است."""
        return max((len(sc[f]) for f in _POINT_FIELDS if isinstance(sc.get(f), list)), default=0)

    while sum(map(least, keep)) > seconds * 1.2 and len(keep) > 3:
        middle = [i for i in range(1, len(keep)) if keep[i].get("type") not in ("cta", "social_cta", "logo")]
        if promised and middle and max(rows(keep[i]) for i in middle):
            middle.remove(max(middle, key=lambda i: rows(keep[i])))
        now = sum(map(least, keep))
        middle = [i for i in middle if now - least(keep[i]) >= seconds * 0.6]
        if not middle:
            break
        keep.pop(min(middle, key=lambda i: abs(now - least(keep[i]) - seconds)))
    floor, full = sum(map(least, keep)), sum(map(_seconds, keep))
    room = 0.0 if floor >= seconds or full <= floor else min(1.0, (seconds - floor) / (full - floor))
    return [{**sc, "duration": round(least(sc) + (_seconds(sc) - least(sc)) * room, 1)} for sc in keep]


#: صحنهٔ بی‌تصویر بیش از این برابرِ زمانِ خواندنش روی صفحه نمی‌ماند؛ فیلم هم از این سهمِ مدتِ خواسته‌شده کوتاه‌تر نمی‌شود
STILL_FACTOR, STILL_MIN, SHORTEST = 1.7, 4.0, 0.7


def no_dead_time(scenes: list, seconds: int, *, lang: str = "fa") -> list:
    """صحنهٔ کم‌متن و بی‌تصویر را کوتاه می‌کند تا بیننده به قابِ ساکن خیره نماند. ورودی: صحنه‌ها، مدتِ خواسته‌شده؛ خروجی: صحنه‌ها.

    موشنِ «خبرِ ورزشیِ روز» یک تیترِ خوانده‌شده را ۷٫۵ ثانیه نگه می‌داشت تا فیلم ۲۴ ثانیه شود. فیلمِ ۱۷ ثانیه‌ایِ پرضرب از ۲۴ ثانیهٔ نیمه‌ساکن بهتر
    دیده می‌شود. صحنه‌ای که عکس، ویدیو یا گفتار دارد دست نمی‌خورد."""
    from . import qa

    def most(sc: dict) -> float:
        """بیشترین مدتِ مناسبِ صحنه."""
        if sc.get("narration") or sc.get("cues") or any(v and re.search("image|video|screen|photo", k) for k, v in sc.items()):
            return _seconds(sc)
        return min(_seconds(sc), max(STILL_MIN, qa.reading_needed(sc, lang) * STILL_FACTOR))

    now, best = sum(map(_seconds, scenes)), sum(map(most, scenes))
    if best >= now:
        return scenes
    floor = min(now, max(best, seconds * SHORTEST))
    share = (now - floor) / (now - best)
    return [{**sc, "duration": round(_seconds(sc) - (_seconds(sc) - most(sc)) * share, 1)} for sc in scenes]


# ── توصیهٔ درست ────────────────────────────────────────────────────────────────
#: صحنه‌هایی که به بیننده می‌گویند چه کند
_ADVICE_SCENES = ("checklist", "steps", "list", "feature_cards")
_ADVICE_SCHEMA = {"type": "object", "required": ["tips"], "properties": {"tips": {"type": "array", "items": {
    "type": "object", "required": ["n", "correct", "why", "better"],
    "properties": {"n": {"type": "integer"}, "why": {"type": "string"}, "correct": {"type": "boolean"}, "better": {"type": "string"}}}}}}


#: واژه‌هایی که به «ید» ختم می‌شوند ولی فعلِ دستوری نیستند
_NOT_DO = {"دارید", "هستید", "باشید", "شمایید", "خورشید", "امید", "ناامید", "سفید", "جدید", "تولید", "خرید", "کلید", "مفید", "شدید", "بعید", "اسید", "تردید",
           "تقلید", "تأیید", "تایید", "بازدید", "رسید", "سپید", "مروارید", "دید", "نوید", "تهدید", "تمدید", "تجدید", "تشدید", "اسپرید"}
#: بازبین به‌جای جملهٔ درست گاهی نظرش را دربارهٔ جمله می‌نویسد («این یک شعارِ تبلیغاتی است»)؛ آن هرگز روی فیلم نمی‌رود
_REMARK = re.compile(r"اطلاعات|شعار|مربوط\s+به|نامربوط|بی[‌ ]?ربط|تبلیغاتی|توصیه|جمله|موضوع|نکته")


def _orders(text: str) -> list:
    """فعل‌های امر و نهیِ «شما» در جمله («ببندید»، «نکنید»). ورودی: متن؛ خروجی: فهرستِ واژه."""
    words = re.findall(r"[آ-یأئؤ‌]+", re.sub(r"[ً-ْٔ]", "", str(text or "")))
    return [w for before, w in zip(["", *words], words) if len(w) >= 4 and w.endswith("ید") and not w.startswith("می‌")
            and (w not in _NOT_DO or (w == "دارید" and before in ("نگه", "بر", "باز")))]          # «نگه دارید» دستور است، «نیاز دارید» نه


def _instructs(text: str) -> bool:
    """آیا جمله به بیننده می‌گوید کاری بکند (یا نکند)؟ ورودی: متن؛ خروجی: bool."""
    return bool(_orders(text))


def _stems(text: str) -> set:
    """ریشهٔ تقریبیِ واژه‌های معنادار (بی حرف‌های ربط، فعلِ کمکی و پسوندِ جمع)."""
    words = re.findall(r"[آ-ی‌]{3,}", re.sub(r"[ً-ْٔ]", "", str(text or "")))
    return {re.sub(r"(?:‌?(?:ها|های|هایی|هایتان|تان))$", "", w).replace("‌", "")[:5] for w in words if w not in {"کنید", "نکنید", "برای", "این", "است", "های", "آن‌ها", "خود"}}


def _advice_slots(scenes: list) -> list:
    """جای هر توصیهٔ کامل (دستِ‌کم سه واژه): (صحنه، فیلد، ردیف، کلید یا None، متن).

    ردیفِ چک‌لیست و گام همیشه توصیه است؛ کارت فقط وقتی جمله‌اش دستوری است («۳۱ خانواده، ۶۵ کالا» معرفیِ فروشگاه است، نه توصیه)."""
    out = []
    for i, sc in enumerate(scenes):
        if sc.get("type") not in _ADVICE_SCENES:
            continue
        for f in _POINT_FIELDS:
            for r, row in enumerate(sc.get(f) if isinstance(sc.get(f), list) else []):
                cells = [(None, row)] if isinstance(row, str) else [(k, row.get(k)) for k in ("text", "title", "label", "body")] if isinstance(row, dict) else []
                cells = [(k, v) for k, v in cells if isinstance(v, str) and len(v.split()) >= _POINT_MIN_WORDS]
                if sc["type"] == "feature_cards":
                    cells = [(k, v) for k, v in cells if _instructs(v)]
                if cells:
                    k, v = max(cells, key=lambda c: len(c[1]))
                    out.append((i, f, r, k, v))
    return out


def true_advice(prov, idea: str, scenes: list) -> list:
    """هر توصیهٔ روی فیلم یک بار از نگاهِ متخصصِ همان کار سنجیده می‌شود و توصیهٔ نادرست با جملهٔ درست عوض می‌شود.

    ورودی: ارائه‌دهندهٔ متن، ایده، صحنه‌ها؛ خروجی: صحنه‌ها (هر خطا ⇒ همان ورودی). چرا: موشنِ «پیش از یخبندان» به باغدار می‌گفت «یخ‌زدایی را شروع
    کنید»؛ توصیهٔ غلط آبروی فروشگاه را می‌برد. فقط متنِ همان ردیف عوض می‌شود، نه ساختارِ صحنه."""
    slots = _advice_slots(scenes)
    if not slots:
        return scenes
    listed = "\n".join(f"{n}. {s[4]}" for n, s in enumerate(slots, 1))
    ask = (f"Topic of the film: {idea}\nAdvice shown to the viewer:\n{listed}\n\n"
           "Judge each line as a practitioner with 20 years in this very field. In \"why\" first say in a few words what happens if a reader does exactly this in the situation of the topic. "
           "correct=false when the action is wrong, harmful, belongs to another moment (for example thawing pipes when the topic is preparing BEFORE frost), contradicts another line, or is too vague to act on. "
           "\"better\": the corrected advice as ONE natural Persian sentence of 4 to 11 words that starts from the same subject; when correct=true repeat the line. No brand names, no invented numbers. "
           "Never write a remark about the line itself in \"better\"; a line that is not an instruction is correct=true.")
    try:
        data = _call_json(prov, ask, "You check practical advice for accuracy. Answer only with the JSON.", _ADVICE_SCHEMA, temperature=0.1, num_predict=900)
        tips = data.get("tips") if isinstance(data, dict) else None
    except Exception as exc:  # noqa: BLE001 — بازبینی اختیاری است؛ خودِ فیلم نباید بماند
        logger.info("motion ai: advice check skipped (%s)", exc)
        return scenes
    out = [dict(sc) for sc in scenes]
    for tip in tips if isinstance(tips, list) else []:
        n = tip.get("n") if isinstance(tip, dict) else None
        better = tidy(str((tip or {}).get("better") or "")) if isinstance(tip, dict) else ""
        if not isinstance(n, int) or not 1 <= n <= len(slots) or tip.get("correct") is not False:
            continue
        if not _POINT_MIN_WORDS <= len(better.split()) <= 14 or re.search(r"[A-Za-z]{4,}", better):
            continue
        i, f, r, k, old = slots[n - 1]
        if _REMARK.search(better) or (_instructs(old) and not _instructs(better)) or not _stems(better) & _stems(old):
            continue                                        # نظرِ بازبین یا حرفِ دیگر، نه همان توصیه به شکلِ درست
        rows = list(out[i][f])
        rows[r] = better if k is None else {**rows[r], k: better}
        out[i][f] = rows
        logger.info("motion ai: advice fixed «%s» -> «%s» (%s)", old, better, str(tip.get("why"))[:120])
    return out


#: تیتری که قولِ «اشتباه» می‌دهد، و ردیفی که واقعاً اشتباه یا نهی است
_WRONG_HEAD = re.compile(r"اشتباه|خطا|نکنید|نباید")
_WRONG_ROW = re.compile(r"اشتباه|خطا|بدون|بی‌|فراموش|نادیده|بیش\s+از\s+حد|زیاده|نباید|دیر|ن(?:کردن|شستن|بستن|داشتن)")


def true_heading(scenes: list) -> list:
    """تیترِ «این سه اشتباه را نکنید» بالای سه کارِ درست («فیلترها را تمیز کنید») پیام را وارونه می‌کند؛ تیتر راست می‌شود.

    ورودی: صحنه‌ها؛ خروجی: همان با تیترِ درست. ردیف‌ها دست نمی‌خورند."""
    out = []
    for sc in scenes:
        rows = next((sc[f] for f in ("items", "steps") if isinstance(sc.get(f), list) and sc[f]), [])
        said = [r if isinstance(r, str) else str((r or {}).get("title") or (r or {}).get("text") or "") for r in rows]
        if _WRONG_HEAD.search(str(sc.get("title") or "")) and said and all(_instructs(s) and not _WRONG_ROW.search(s) and not any(w.startswith("ن") for w in _orders(s)) for s in said):
            sc = {**sc, "title": "کارِ درست این است"}
        out.append(sc)
    return out


def whole_cards(scenes: list) -> list:
    """کارتِ بی‌عنوان کنارِ کارت‌های عنوان‌دار ناقص دیده می‌شود: متنش عنوان می‌شود. ورودی: صحنه‌ها؛ خروجی: همان."""
    out = []
    for sc in scenes:
        cards = sc.get("cards")
        if isinstance(cards, list) and any(isinstance(c, dict) and not str(c.get("title") or "").strip() and str(c.get("text") or "").strip() for c in cards):
            sc = {**sc, "cards": [({**{k: v for k, v in c.items() if k != "text"}, "title": str(c["text"]).strip(" .")}
                                   if isinstance(c, dict) and not str(c.get("title") or "").strip() and str(c.get("text") or "").strip() else c) for c in cards]}
        out.append(sc)
    return out


def no_echo(spec: dict, name: str) -> dict:
    """تیترِ دعوت و دکمه‌اش یک جمله نباشند («شروع کنید» بالای دکمهٔ «شروع کنید»؛ موشنِ ۱۰۸ اباوان): تیتر نامِ کسب‌وکار می‌شود. ورودی: طرحِ صیقل‌خورده، نام؛ خروجی: طرح."""
    if not name:
        return spec
    same = lambda sc: sc.get("type") in ("cta", "social_cta") and _tokens(str(sc.get("title") or "")) == _tokens(str(sc.get("button") or "")) != set()  # noqa: E731
    return {**spec, "scenes": [{**sc, "title": name} if same(sc) else sc for sc in spec["scenes"]]}


def polish(spec: dict) -> dict:
    """«صیقلِ کارگردان» روی هر طرحی (هوش مصنوعی یا قاعده‌ای): پلتفرم، حرکتِ دوربین، تأکیدِ عددها؛ فقط چیزهایی که کاربر نگذاشته."""
    out = dict(spec)
    if not out.get("platform") and out.get("aspect") in motionlib.DEFAULT_PLATFORM:
        out["platform"] = motionlib.DEFAULT_PLATFORM[out["aspect"]]
    scenes = []
    for i, sc in enumerate(spec["scenes"]):
        # نشانِ بی‌ربط («ترازو» برای بدن‌سازی)، «۱ ۱/۲ اینچ» و دکمهٔ بی‌فعل درست می‌شود
        sc = dict(sense.cta_button(sense.walk(sense.walk(icon_words.fix(dict(sc)), sense.inch_decimals), fatext.half_spaces)))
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


_FRAME_SCENES = ("title", "cta", "social_cta", "logo", "captions")


def hollow_plan(scenes: list, seconds: int) -> str:
    """طرحِ توخالی: بینِ عنوان و دعوت چیزی نیست که بیننده یاد بگیرد یا ببیند. ورودی: صحنه‌ها، طولِ خواسته‌شده؛ خروجی: توضیحِ انگلیسی برای مدل یا «».

    موشنِ ۹۷ چغر «یک عادتِ کوچکِ هرروزه» را وعده می‌داد، ولی هیچ‌جا نمی‌گفت کدام عادت: فقط عنوان و دکمه، ۷ ثانیه به‌جای ۲۰."""
    body = [sc for sc in scenes if isinstance(sc, dict) and sc.get("type") not in _FRAME_SCENES]
    if len(body) >= (2 if seconds >= 15 else 1):
        return ""
    return ("Your plan is hollow: between the opening title and the call to action the viewer gets nothing. Rewrite it with 2 to 4 body scenes that deliver the content itself. "
            "If the idea talks about a habit, tip, exercise or mistake, NAME it as one concrete action (what, how long, how often), then a checklist or steps scene that shows how to do it. "
            "Use only true, general advice or the given facts; no praise of the brand, no invented numbers about it.")


def tidy_lists(scenes: list) -> list:
    """فیلدهای فهرستیِ هر صحنه واقعاً فهرست می‌شوند (`specs.loose_rows`)؛ عدد و چیزِ نامربوط برداشته می‌شود. پیش از هر گامِ دیگر، چون همه روی فهرست راه می‌روند."""
    out = []
    for sc in scenes:
        comp = components.COMPONENTS.get(sc.get("type")) if isinstance(sc, dict) else None
        if comp:
            sc = dict(sc)
            for key, spec in comp["fields"].items():
                if spec["kind"] in ("strs", "objs") and key in sc:
                    rows = specs.loose_rows(sc[key], next(iter(spec["fields"])) if spec["kind"] == "objs" else "")
                    if isinstance(rows, (list, tuple)):
                        sc[key] = list(rows)
                    else:
                        del sc[key]
        out.append(sc)
    return out


def sound_scenes(scenes: list) -> list:
    """صحنه‌هایی که از اعتبارسنجی می‌گذرند؛ آنچه در آخر دور انداخته می‌شود، در سنجشِ «توخالی» هم نباید شمرده شود."""
    out = []
    for i, sc in enumerate(scenes):
        try:
            specs.normalize_scene(sc, i)
            out.append(sc)
        except (specs.SpecError, AttributeError, TypeError, KeyError):
            continue
    return out


_TEACH_SCHEMA = {"type": "object", "required": ["heading", "points"], "properties": {
    "heading": {"type": "string"}, "points": {"type": "array", "minItems": 3, "maxItems": 3, "items": {"type": "string"}}}}


def teach(prov, idea: str, scenes: list, seconds: int, *, facts: str = "", lang: str = "fa") -> list:
    """وقتی دو بار طرحِ کامل خواسته شد و باز بینِ عنوان و دکمه چیزی نبود: یک پرسشِ کوچک، فقط سه جملهٔ به‌دردبخور، و همان یک صحنهٔ فهرست می‌شود.

    مدلِ کوچک طرحِ ده‌کلیدی را گاهی نصفه می‌نویسد، ولی «سه جمله دربارهٔ این» را خوب جواب می‌دهد. درستیِ جمله‌ها را بعد از این `true_advice` می‌سنجد.
    ورودی: ارائه‌دهندهٔ متن، ایده، صحنه‌ها، طول، واقعیت‌های کالا؛ خروجی: صحنه‌ها (طرحِ پُر یا هر خطا ⇒ همان ورودی)."""
    if not hollow_plan(sound_scenes(scenes), seconds):
        return scenes
    tongue = "Persian (Farsi)" if lang == "fa" else "English"
    ask = (f"Topic of a short film: {idea}\n" + (f"Facts you may use, nothing beyond them about the product: {facts}\n" if facts else "")
           + f"Write in {tongue}. \"points\": exactly 3 complete sentences of 5 to 11 words. Each one tells the viewer something concrete they can do or check about this very topic "
             "(what, when, how), in the order they would do it. True, general, safe. No praise of any brand, no invented numbers, no repetition. "
             "\"heading\": 2 to 5 words that say what the three sentences are.")
    try:
        data = _call_json(prov, ask, "You are a practitioner who explains things simply. Answer only with the JSON.", _TEACH_SCHEMA, temperature=0.3, num_predict=500)
    except Exception as exc:  # noqa: BLE001 — این پرسش اضافه است؛ طرحِ کوتاه بهتر از هیچ است
        logger.info("motion ai: the three sentences did not come (%s)", exc)
        return scenes
    data = data if isinstance(data, dict) else {}
    rows = [re.sub(r"^[\s*•\-–\d۰-۹.)]+", "", tidy(str(p))).strip(" .") for p in data.get("points") or [] if isinstance(p, str)]
    rows = [p for p in dict.fromkeys(rows) if _POINT_MIN_WORDS <= len(p.split()) <= 16 and (lang != "fa" or not re.search(r"[A-Za-z]{4,}", p))]
    if len(rows) < 2:
        return scenes
    scene = {"type": LIST_SCENE, "duration": round(min(12.0, max(6.0, 1.5 + 0.34 * sum(len(p.split()) for p in rows))), 1), "title": tidy(str(data.get("heading") or ""))[:60], "items": rows}
    at = len(scenes) - 1 if scenes and scenes[-1].get("type") in ("cta", "social_cta", "logo") else len(scenes)
    return [*scenes[:max(1, at)], scene, *scenes[max(1, at):]]


# ── «اول خودِ نکته‌ها» ─────────────────────────────────────────────────────────
# شمردنِ موردها کافی نبود: موشنِ ۹۲ چغر «سه عادتِ کوچک» را وعده می‌داد و سه کارتِ تعریف از برند داشت. حالا مدل پیش از صحنه‌ها ``points`` را می‌نویسد
# (کلیدِ اولِ شِما) و اگر همان‌ها در هیچ صحنه‌ای ننشسته باشد، این‌جا صحنهٔ فهرست از خودشان ساخته می‌شود.

#: ایده‌ای که فقط یک چیز را وعده می‌دهد؛ همان یک چیز باید نام برده و راهِ انجامش گفته شود
ONE_THING = re.compile(r"(?<!\w)(?:یک|یه|1|۱)\s+(?:عادت|نکته|تمرین|حرکت|اشتباه|ترفند|راه|روش|توصیه|کار(?!\w))")
ONE_POINTS = 3
_BENEFIT = re.compile(r"مزیت|دلیل|ویژگی|benefits?|reasons?|features?", re.I)
_HEAD_STOP = re.compile(r"\s+(?:که|برای|از|در|با|تا|و|تو|توی|به)\s|[،؛:.!؟?\n(«]")
_POINT_MIN_WORDS = 3
LIST_SCENE = "checklist"


def wanted_points(idea: str) -> int:
    """چند نکته پیش از صحنه‌ها از مدل خواسته می‌شود؟ «سه عادت» ⇒ ۳، «یک عادتِ کوچک» ⇒ ۳ (خودِ عادت، شروعش، روزِ جاافتاده)، بی‌وعده ⇒ ۰.

    موشنِ چغر برای «یک عادتِ کوچکِ هرروزه» فهرستِ «تعیین زمان، فقط ۵ دقیقه، هر روز» داشت و هیچ‌جا نمی‌گفت کدام عادت."""
    return min(promised_points(idea), 5) or (ONE_POINTS if ONE_THING.search(str(idea or "")) else 0)


def points_rule(idea: str) -> str:
    """جمله‌ای که از مدل خودِ نکته‌ها را (پیش از صحنه‌ها) می‌خواهد؛ ایدهٔ بی‌وعده ⇒ ''."""
    n = wanted_points(idea)
    if not n:
        return ""
    if not promised_points(idea):
        return (f'\nThe idea is about ONE thing. First write "points": {n} complete Persian sentences of 5 to 11 words. Point 1 NAMES that one thing as a concrete action with its amount and '
                "time (example of the form: «هر شب پیش از خواب پنج دقیقه حرکاتِ کششی انجام دهید»). Point 2 tells how to make the start easy. Point 3 tells what to do on a day it was missed, or the "
                "most common mistake. True, general, safe advice; no praise of the brand, no headings like «هر روز». "
                f"Then write the scenes: the scene right after the title says point 1 itself, and one list scene shows exactly these {n} points.")
    what = ("a true benefit of the product for its buyer, taken only from the product facts above (what it does and what the buyer gains)" if _BENEFIT.search(idea) else
            "something the viewer can do today: what, how much, how often (example of the form: «شبِ قبل لباسِ تمرین را کنارِ در بگذارید»)")
    return (f'\nFirst write "points": the {n} items themselves in Persian, each ONE complete sentence of 4 to 10 words, {what}. '
            f"They are about the topic of the idea, never praise of the brand. Then write the scenes; one list scene shows exactly these {n} points.")


def with_points_key(schema: dict, idea: str) -> dict:
    """شِمای طرح با کلیدِ ``points`` در آغاز (مدل به ترتیبِ کلیدها می‌نویسد). بی‌وعده ⇒ همان شِما."""
    n = wanted_points(idea)
    if not n:
        return schema
    return {**schema, "properties": {"points": {"type": "array", "minItems": n, "maxItems": n, "items": {"type": "string"}}, **schema["properties"]},
            "required": ["points", *schema.get("required", [])]}


def _tokens(text: str) -> set:
    """واژه‌های معنادارِ متن برای سنجیدنِ هم‌پوشانی."""
    return {w for w in re.findall(r"\w{3,}", real_news.plain(str(text)))}


def points_head(idea: str) -> str:
    """تیترِ فهرست از خودِ ایده: «… سه عادتِ کوچک که تمرین را …» ⇒ «سه عادتِ کوچک». پیدا نشد ⇒ ''."""
    m = PROMISE.search(idea) or ONE_THING.search(idea)
    if not m:
        return ""
    return _HEAD_STOP.split(idea[m.start():] + " ", maxsplit=1)[0].strip()[:60]


def place_points(scenes: list, points, idea: str) -> list:
    """نکته‌هایی را که مدل نوشته در طرح می‌نشاند. ورودی: صحنه‌ها، points ِ خام، ایده؛ خروجی: صحنه‌ها.

    اگر صحنه‌ای همان نکته‌ها را دارد چیزی عوض نمی‌شود؛ وگرنه پرجمعیت‌ترین فهرستِ میانی (که معمولاً تعریف از برند است) جایش را به فهرستِ نکته‌ها می‌دهد،
    و اگر فهرستی نبود یک صحنهٔ تازه پیش از دعوتِ آخر می‌آید."""
    promised = wanted_points(idea)
    rows = [re.sub(r"^[\s*•\-–\d۰-۹.)]+", "", re.sub(r"\s+", " ", str(p))).strip(" .") for p in (points or []) if isinstance(p, str)]
    rows = [p[:100] for p in dict.fromkeys(rows) if len(p.split()) >= _POINT_MIN_WORDS and re.search("[\u0600-\u06ff]|[A-Za-z]{3}", p)][:promised or 5]
    if not promised or len(rows) < min(promised, 2):
        return scenes
    middle = range(1, len(scenes))
    texts = {i: _tokens(_on_screen([scenes[i]])) for i in middle if isinstance(scenes[i], dict)}
    shown = [i for i, have in texts.items() if sum(len(_tokens(p) & have) >= 0.6 * max(1, len(_tokens(p))) for p in rows) >= max(2, len(rows) - 1)]
    if shown:
        i = shown[0]                                           # همان نکته‌ها هست ولی فهرست نصفه مانده («یک حرکت انتخاب کنید، هر روز تکرار کنید» از سه تا) ⇒ کامل می‌شود
        field = next((f for f in ("items", "steps", "points") if isinstance(scenes[i].get(f), list) and scenes[i][f] and all(isinstance(x, str) for x in scenes[i][f])), "")
        if field and len(scenes[i][field]) < len(rows):
            scenes = [*scenes[:i], {**scenes[i], field: rows}, *scenes[i + 1:]]
        return scenes
    words = sum(len(p.split()) for p in rows)
    scene = {"type": LIST_SCENE, "duration": round(min(12.0, max(6.0, 1.5 + 0.34 * words)), 1), "title": points_head(idea), "items": rows}
    lists = [i for i in texts if any(isinstance(scenes[i].get(f), list) and scenes[i][f] for f in _POINT_FIELDS)]
    if lists:
        i = max(lists, key=lambda k: max(len(scenes[k].get(f) or []) for f in _POINT_FIELDS if isinstance(scenes[k].get(f), list)))
        return [*scenes[:i], scene, *scenes[i + 1:]]
    at = len(scenes) - 1 if isinstance(scenes[-1], dict) and scenes[-1].get("type") in ("cta", "social_cta", "logo") else len(scenes)
    return [*scenes[:max(1, at)], scene, *scenes[max(1, at):]]


def one_ending(scenes: list) -> list:
    """طرح یک پایان دارد: فقط آخرین صحنهٔ دعوت می‌ماند و آخرِ همه می‌آید. ورودی/خروجی: صحنه‌ها.

    مدل گاهی پس از دعوت از نو شروع می‌کند («با چغر شروع کنید!»، بعد عنوانِ «اطلاعات بیشتر»، سه کارت و یک دعوتِ دیگر؛ در اباوان نامِ برند و نشانی پس از دعوت).
    صحنهٔ محتوایی نگه داشته می‌شود و پیش از دعوت می‌آید؛ عنوانِ دوم و جملهٔ تنهای پس از دعوت می‌رود."""
    ends = [i for i, sc in enumerate(scenes) if isinstance(sc, dict) and sc.get("type") in ("cta", "social_cta")]
    if not ends or (len(ends) == 1 and ends[0] >= len(scenes) - 2 and scenes[-1].get("type") in ("cta", "social_cta", "logo")):
        return scenes
    first, last = ends[0], ends[-1]
    body = [sc for i, sc in enumerate(scenes) if i not in ends and not (i > first and isinstance(sc, dict) and sc.get("type") in ("title", "kinetic_title", "logo"))]
    logo = [sc for i, sc in enumerate(scenes) if i > first and isinstance(sc, dict) and sc.get("type") == "logo"][:1]
    return [*body, scenes[last], *logo]


_REACH = re.compile(r"@|(?:[+＋]?98|[0۰])[0-9۰-۹][0-9۰-۹\-\s]{7,12}[0-9۰-۹]|\b(?:[a-z0-9\-]+\.)+[a-z]{2,}\b", re.I)
_REACH_ASKED = re.compile(r"تماس|تلفن|شماره|ایمیل|آدرس|نشانی|contact|phone|email", re.I)


def no_contact_cards(scenes: list, idea: str) -> list:
    """صحنه‌ای که همهٔ کارت‌هایش شماره، ایمیل یا نشانی است می‌رود، مگر سفارش تماس خواسته باشد. ورودی: صحنه‌ها، ایده؛ خروجی: صحنه‌ها.

    موشنِ «یک عادتِ کوچکِ هرروزه» (چغر، ۱۲/۲۷) پیش از دعوت یک صحنهٔ «اطلاعات تماس» با تلفن و جی‌میل داشت: چهار ثانیه از بیست ثانیه که هیچ نکته‌ای نمی‌گفت؛
    راهِ تماس در خودِ صحنهٔ دعوت هست. دعوتی اگر نباشد، یا همین تنها صحنهٔ محتوا باشد، دست نمی‌خورد."""
    if _REACH_ASKED.search(idea or "") or not any(isinstance(s, dict) and s.get("type") in ("cta", "social_cta") for s in scenes):
        return scenes

    def only_reach(scene) -> bool:
        cards = scene.get("cards") or scene.get("items") if isinstance(scene, dict) and scene.get("type") in ("feature_cards", "checklist", "icon_grid") else None
        return bool(cards) and all(_REACH.search(" ".join(str(v) for v in c.values()) if isinstance(c, dict) else str(c)) for c in cards)

    kept = [s for s in scenes if not only_reach(s)]
    return kept if len(kept) >= 3 else scenes


#: جمله‌ای که فقط خبر می‌دهد نکته‌ای در راه است
_ANNOUNCES = re.compile(r"(?:حواستان|توجه|دقت|گوش|نگاه)\D{0,25}(?:نکته|نکات|موارد|ویدی?و)|(?:نکته|نکات|موارد)\D{0,20}(?:توجه|دقت|حواستان)|همراه (?:ما )?باشید|تا آخر (?:ببینید|همراه)|(?:بیایید|بریم) (?:ببینیم|سراغ)")


def no_announcement(scenes: list) -> list:
    """صحنهٔ تک‌جمله‌ای که فقط می‌گوید «حواستان به این نکات باشد» می‌رود؛ خودِ نکته‌ها صحنهٔ بعد هستند. ورودی/خروجی: صحنه‌ها.

    موشنِ «پیش از یخبندان» اباوان (۱۲/۲۷) سه ثانیه و نیم را با همین جمله پر کرده بود؛ در ویدیوی کوتاه بیننده همان‌جا رد می‌شود."""
    said = lambda s: str(s.get("text") or s.get("title") or "").replace("\u200c", " ")      # noqa: E731
    kept = [s for s in scenes if not (isinstance(s, dict) and s.get("type") == "kinetic_title" and len(said(s).split()) <= 12 and _ANNOUNCES.search(said(s)))]
    return kept if len(kept) >= 3 else scenes


def own_contacts_only(value, store, known: str):
    """همهٔ متن‌های یک صحنه (تودرتو) با `apps.common.contacts.true_contacts`: نشانی و شمارهٔ ساختگی مالِ خودِ فروشگاه می‌شود. ورودی/خروجی: همان ساختار."""
    if isinstance(value, str):
        return true_contacts(value, store, known)
    if isinstance(value, list):
        return [own_contacts_only(v, store, known) for v in value]
    return {k: (v if k in ("type", "image", "screenshot", "before_image", "after_image") else own_contacts_only(v, store, known)) for k, v in value.items()} if isinstance(value, dict) else value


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
    "This is a NEWS video. Choose the ONE item that suits this audience best; prefer an achievement of the audience's own country or a finding about training and health over "
    "foreign transfer rumours. Scene 1 (title) is its headline, shortened to at most 9 words; a question stays a question. Then say in one scene what happened, only from the "
    "item. Then one scene with the facts of the same item (its names, numbers, dates). Only when the item itself is about training, health or a method, add a list of 2 or 3 "
    "practical sentences, each a complete instruction. Never a scene about how to 'use' the news. End with the cta."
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
        known = honest.known_text(store, named, about, idea, *[f"{r.get('title')} {r.get('summary')}" for r in rows or []])
        true_facts = product_facts(named, limit=6) if named is not None else None

        untold: dict[int, int] = {}                          # هر پاسخِ مدل ⇐ چند صحنه‌اش عددی داشت که در متن نیست

        def ready(plan: dict) -> list:
            """صحنه‌های طرح پس از نشاندنِ نکته‌ها و برداشتنِ ادعای بی‌پشتوانه («نصبِ آسان»، «باکیفیت») و سایزِ ناخوانا."""
            placed = no_contact_cards(no_announcement(one_ending(place_points([s for s in own_contacts_only(tidy_lists(plan["scenes"]), store, known) if isinstance(s, dict)], plan.get("points"), idea))), idea)
            told, untold[id(plan)] = said_numbers.true_numbers([s for s in placed if isinstance(s, dict)], known)          # نمودار و شمارنده فقط با عددی که در ایده یا مشخصهٔ کالا هست
            return honest.clean(told, known, product=named, facts=true_facts)

        scenes = ready(data)
        lacking = " ".join(x for x in (missing_points(scenes, idea), hollow_plan(sound_scenes(scenes), seconds)) if x)
        if lacking:                                  # یک بارِ دیگر با گفتنِ دقیقِ کمبود؛ اگر باز هم کم بود همان طرحِ اول می‌ماند
            try:
                again = _call_json(prov, kit["user"] + "\n\n" + lacking, system, kit["schema"], temperature=0.5, num_predict=2400)
                if isinstance(again.get("scenes"), list) and again["scenes"]:
                    better = ready(again)
                    if not missing_points(better, idea) and not hollow_plan(sound_scenes(better), seconds):
                        data, scenes = again, better
            except Exception as exc:  # noqa: BLE001 — تلاشِ دوم اختیاری است
                logger.info("motion ai: second try for the missing content failed (%s)", exc)
        if rows:
            scenes = sense.other_news(sense.news_only(sense.news_first(credit_news(scenes, rows), rows), rows, _instructs), rows)
        else:
            fuller = teach(prov, idea, scenes, seconds, facts="؛ ".join(map(str, true_facts or [])), lang=lang)
            scenes = honest.clean(fuller, known, product=named, facts=true_facts) if fuller is not scenes else scenes
        if not rows and (named is None or not _BENEFIT.search(idea)):       # مزیتِ محصول از دادهٔ خودش و خبر از منبعش می‌آید؛ توصیه را متخصص می‌سنجد
            fixed = true_advice(prov, idea, scenes)
            scenes = honest.clean(fixed, known, product=named, facts=true_facts) if fixed is not scenes else scenes
        scenes = sense.count_fits(sense.no_repeats(whole_cards(true_heading(scenes))))
        scenes = sense.asked_button(scenes if rows else sense.kept_message(scenes, idea, _CTA_KINDS), idea, _CTA_KINDS, lang)
        scenes = with_product_photo(store_address(keep_contacts(scenes, idea), store), store, idea)
        if picture:
            scenes = scene_photo.with_scene_picture(scenes, store, data.get("picture"), aspect=aspect, news=bool(rows))
        spec, notes = salvage_scenes(scenes, base)
        if untold.get(id(data)):
            notes.append("نموداری که عددش در متنِ شما نبود کنار گذاشته شد؛ برای نمودار، عددها را در ایده بنویسید")
        spec["scenes"] = no_dead_time(fit_seconds(spec["scenes"], seconds, lang=lang, promised=bool(wanted_points(idea))), seconds, lang=lang)
        return {"spec": no_echo(polish(spec), _brand_name(store)), "source": "ai", "message": "؛ ".join(notes), "title": str(data.get("title") or "")[:120],
                "components": kit["ids"], "prompt_chars": kit["chars"]}
    except Exception as exc:  # noqa: BLE001 — هر شکستِ مسیر ⇒ پیش‌نویسِ ساده
        logger.info("motion ai: falling back to rules (%s)", exc)
        msg = away(explain(exc)) if not isinstance(exc, (ValueError, specs.SpecError)) else "پاسخِ هوش مصنوعی قابل‌استفاده نبود"
        spec = no_echo(polish(specs.normalize_spec({**base, "scenes": with_product_photo(rules_scenes(idea, lang), store, idea)})), _brand_name(store))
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
