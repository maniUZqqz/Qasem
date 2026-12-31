"""سمتِ سایتِ «گوش»: به سیستمِ پردازش می‌گوید چه باید شنیده شود، و آنچه شنیده شد را به هشدارِ فارسی و فهرستِ «واژه‌های مشکل‌دار» تبدیل می‌کند.

چرا (۱۴۰۵/۱۰/۰۷): تا نسخهٔ ۴.۵۶ صدا فقط از نظرِ بلندی و مکث سنجیده می‌شد (`qc.py`) و واژهٔ غلط هیچ‌وقت گرفته نمی‌شد. حالا سیستمِ پردازش هر جمله را
بعد از گفتن با تشخیصِ گفتار می‌شنود، با `want` مقایسه می‌کند و اگر واژه‌ای درست گفته نشده بود دوباره می‌گوید (`processing/hear.py`).

روند:
    check_for(متن)  ⇒ payload["check"]   پیش از صف (node_audio.NodeMossProvider، voice_clone.enqueue_tts، studio.generate_speech)
    heard_of(job)   ⇒ {"takes","score","wrong","heard"}   بعد از کار؛ عاملِ پیش از ۲٫۶۰ یا نبودِ مدلِ شنیدن ⇒ None و همه‌چیز مثلِ پیش
    clock_of(job)   ⇒ [{"w","s","e"}]   زمانِ هر واژه برای زیرنویسِ موشن (عاملِ پیش از ۲٫۶۹ ⇒ [])
    warning(heard)  ⇒ جملهٔ هشدار برای پنل          remember(store, heard) ⇒ فهرستِ «مشکل‌دار» (منبعِ ASR)

همتای InstAI: `instai/voicetone/hear.py`. هیچ تابعی اینجا خطا بیرون نمی‌دهد: شنیدن هرگز گفتار را متوقف نمی‌کند.
"""
from __future__ import annotations

import logging
import re

logger = logging.getLogger(__name__)

#: اعرابِ فارسی/عربی؛ متنی که باید شنیده شود بی اعراب است (تشخیصِ گفتار اعراب نمی‌نویسد)
_MARKS = re.compile("[\u064b-\u0652\u0670]")
#: متنِ کوتاه تا سه بار، متنِ میانه دو بار گفته می‌شود؛ متنِ بلند فقط شنیده و گزارش می‌شود (دوباره گفتنِ چند دقیقه صدا کارت را نگه می‌دارد)
TAKES = ((240, 3), (700, 2))


def takes_for(text: str) -> int:
    """بیشترین برداشت برای متنی به این بلندی."""
    n = len(text or "")
    return next((takes for limit, takes in TAKES if n <= limit), 1)


def check_for(text: str, spoken: str, *, store=None, language: str = "fa") -> dict | None:
    """بخشِ `check`ِ کارِ گفتار: متنی که باید شنیده شود، نوشته‌های دیگرِ همین متن برای برداشتِ دوباره، و سقفِ برداشت.

    text: متنِ اصلی. spoken: متنی که برداشتِ اول می‌خواند (خروجیِ لایهٔ تلفظ). زبانِ غیرِ فارسی یا متنِ خالی ⇒ None."""
    if language != "fa" or not (text or "").strip():
        return None
    from . import pronounce

    plain = marked = ""
    try:
        for depth in ("normalize", "lexicon"):
            rendered = pronounce.prepare(text, "moss", store=store, depth=depth, record=False)
            if rendered is not None and rendered.text.strip():
                if depth == "normalize":
                    plain = rendered.text
                else:
                    marked = rendered.text
    except Exception as exc:  # noqa: BLE001 — لایهٔ تلفظ هرگز گفتار را متوقف نمی‌کند
        logger.debug("no spelling variants for the ear: %s", exc)
    want = _MARKS.sub("", plain or spoken or text).strip()
    alts = [t for t in dict.fromkeys((marked, plain)) if t and t != spoken]
    return {"want": want, "alts": alts, "takes": takes_for(want)} if want else None


def heard_of(job) -> dict | None:
    """آنچه سیستمِ پردازش شنید، یا None (عاملِ قدیمی، نبودِ مدلِ شنیدن، کارِ دیگر)."""
    result = getattr(job, "result", None) or {}
    row = (result.get("meta") or {}).get("heard") if isinstance(result, dict) else None
    if not isinstance(row, dict) or row.get("score") is None:
        return None
    try:
        return {"takes": int(row.get("takes") or 1), "score": round(float(row["score"]), 3),
                "wrong": [str(w)[:80] for w in (row.get("wrong") or [])][:12], "heard": str(row.get("heard") or "")[:600]}
    except (TypeError, ValueError):
        return None


def clock_of(job) -> list[dict]:
    """زمانِ هر واژهٔ گفتار، همان‌طور که سیستمِ پردازش شنید: [{"w", "s", "e"}] به ثانیه از سرِ فایل؛ نبود ⇒ []."""
    result = getattr(job, "result", None) or {}
    out = []
    for row in ((result.get("meta") or {}).get("words") or [] if isinstance(result, dict) else [])[:2000]:
        try:
            s, e, w = float(row["s"]), float(row["e"]), str(row["w"]).strip()[:80]
        except (TypeError, ValueError, KeyError):
            continue
        if w and 0 <= s <= e < 3600:
            out.append({"w": w, "s": round(s, 2), "e": round(e, 2)})
    return out


def word_error(heard, text: str) -> float | None:
    """سهمِ واژه‌هایی که درست شنیده نشد (۰ = همه درست)؛ None ⇒ این گفتار شنیده نشده است."""
    if not heard:
        return None
    count = len(re.findall(r"[^\W_]+", _MARKS.sub("", str(text or "").replace("\u200c", ""))))
    return round(min(1.0, len(heard.get("wrong") or []) / max(1, count)), 3)


#: سایت همان درخواست را تا ۷۲ ساعت از انبار پس می‌دهد؛ این سقفِ گشتن میانِ نسخه‌های انبار است، نه شمارِ ساخت (اولین ساختِ تازه کار را تمام می‌کند)
STALE_TRIES = 12


def without_stale_mistakes(make, seed=None, *, length: int = 0):
    """«دوباره بگو» نباید همان غلطِ قبلی را پس بدهد: صدای انبارشده‌ای که واژهٔ غلط دارد یک بارِ تازه گفته می‌شود و بهترینِ همه برمی‌گردد.

    make(seed) ⇒ کارِ تمام‌شدهٔ گفتار؛ seed: دانهٔ برداشتِ اول (None = پیش‌فرضِ گره). خروجی: همان کار یا کارِ بهتر.
    صدای بی‌غلط از انبار همان می‌ماند (رایگان و فوری)؛ پیش از این تا سه روز هر بار همان صدای غلط برمی‌گشت (۱۴۰۵/۱۰/۰۷)."""
    from django.utils import timezone

    def flaws(job):
        """کمتر بهتر: (شمارِ واژهٔ غلط، منفیِ نمره)؛ نشنیده ⇒ بی‌طرف."""
        heard = heard_of(job)
        return (len(heard["wrong"]), -heard["score"]) if heard else (0, 0.0)

    began = timezone.now()
    best = last = make(seed)
    for n in range(1, STALE_TRIES + 1):
        made = getattr(last, "created_at", None)
        if made is None or made >= began or not flaws(best)[0]:
            break
        try:
            last = make(104729 * n + (seed or 0) + length)
        except Exception as exc:  # noqa: BLE001 — صدای قبلی هست؛ نشدنِ برداشتِ تازه آن را از بین نمی‌برد
            logger.warning("no fresh take, the stored one stays: %s", exc)
            break
        if flaws(last) < flaws(best):
            best = last
    return best


def warning(heard, label: str = "") -> str:
    """هشدارِ فارسیِ واژه‌هایی که بعد از همهٔ برداشت‌ها هنوز درست شنیده نشدند؛ همه درست ⇒ رشتهٔ خالی."""
    words = (heard or {}).get("wrong") or []
    if not words:
        return ""
    many = len(words) > 1
    return ((f"{label}: " if label else "") + "، ".join(f"«{w}»" for w in words[:5])
            + (" شاید درست گفته نشده باشند" if many else " شاید درست گفته نشده باشد")
            + "؛ گوش بدهید و اگر غلط بود، تلفظ را در «تلفظ‌های فروشگاه» بنویسید.")


def remember(store, heard, *, engine: str = "moss", context: str = "") -> int:
    """واژه‌های درست‌نشنیده را در فهرستِ «مشکل‌دار»ِ فروشگاه می‌نویسد (منبع: تشخیصِ گفتار)؛ شمارِ ثبت‌شده."""
    words = (heard or {}).get("wrong") or []
    if store is None or not words:
        return 0
    try:
        from apps.pronunciation import services as svc

        return svc.record_problems(store, words, source="asr", engine=engine, context=context, detail=str(heard.get("heard") or ""))
    except Exception as exc:  # noqa: BLE001
        logger.debug("could not record the misheard words: %s", exc)
        return 0
