"""پولیشِ متنِ پیش‌نویس‌ها با هوش مصنوعی — به ترتیبِ تنظیمِ مالک: اول گرهٔ پردازش (Ollama روی GPU)، بعد متیس.

همان مسیریابِ بانکِ ایده (``apps.ideabank.ai``): هر شکستی (متیسِ بی‌اعتبار ۴۰۲، گرهٔ خاموش، سیاستِ داده) یک جملهٔ فارسی می‌شود و پیش‌نویسِ قاعده‌محور
همان‌طور می‌ماند؛ کار «منتظرِ هوش مصنوعی» (``ai_wait``) علامت می‌خورد و تیکِ پس‌زمینه بعداً، وقتی گره یا متیس برگشت، دوباره امتحان می‌کند.
زیرِ آزمون هیچ‌وقت شبکه صدا زده نمی‌شود.

۱۲/۰۵ (بازآرایی): پولیش یک کارِ **پس‌زمینه** است (``services.ai.background``): در صفِ گره می‌ماند (نه شکست در ۴۵ ثانیه)، با اولویتِ کمتر از درخواست‌های
تعاملی، همان درخواست دوباره صف نمی‌شود، و مدلِ سریعِ واقعاً-موجود (متنِ روزمره، نه استدلالِ کند) با سقفِ خروجی استفاده می‌شود. جوابِ ``polish_outcome``
یکی از ``ok | unchanged | busy | failed`` است تا فراخوان تصمیم بگیرد (پیش‌بردن، انتظار، یا عقب‌نشینیِ پلکانی) — نه این‌که هر ۱۰ دقیقه دوباره بکوبد.
"""
from __future__ import annotations

import hashlib
import json
import logging
import re
from typing import NamedTuple

from apps.ideabank import ai as idea_ai

from apps.common import fa_register

from . import drafts, slots as slots_mod

logger = logging.getLogger(__name__)

PROMPT_ID = "mktplan_polish"
#: خروجیِ پولیش کوتاه است؛ سقفِ توکن تا مدلِ «فکرکننده» ده دقیقه ننویسد
NUM_PREDICT = 1400
SYSTEM = (
    "You are a senior Persian marketing copywriter. Rewrite the given DRAFT in natural, warm, concise Persian (fa) in the brand voice described. "
    "Write the brand ONLY by its Persian display name given in the facts (field `brand`) — never the Latin name inside a Persian sentence. "
    "A [bracket slot] must be replaced by the exact fact when the given facts (faq, steps, objections, contact, about) answer it; "
    "if the facts do NOT contain the answer, keep that slot EXACTLY as is — never invent it. "
    "NEVER invent prices, discounts, percentages, statistics, results, guarantees, awards or customer quotes; "
    "use only the facts given. Keep the same structure and the same line labels, keep phone numbers and links with Latin digits. "
    "Never reverse the meaning of a fact and never add a benefit the draft does not state. "
    "Do not return the draft unchanged: improve wording, hook and flow while keeping every fact. Reply with ONLY this JSON: {\"draft\": \"...\"}"
)


class Outcome(NamedTuple):
    """نتیجهٔ یک پولیش: ``text`` (متنِ تازه یا None)، ``reason`` (جملهٔ فارسی)، ``kind`` (ok | unchanged | busy | failed | skipped)."""

    text: str | None
    reason: str
    kind: str


def available(store) -> tuple[bool, str]:
    """هوش مصنوعی الان قابلِ استفاده است؟ (از پایگاه‌داده تصمیم می‌گیرد؛ ۶۰ ثانیه کَش)"""
    return idea_ai.status(store)


def _prompt(f: dict, draft: str, kind: str) -> str:
    """پرومپتِ پولیشِ پیش‌نویس را از واقعیت‌های فروشگاه، پیش‌نویس و نوعِ آن می‌سازد (نامِ فارسیِ برند، پرسش‌وپاسخ، قدم‌ها، راهِ تماس).

    ورودی: f, draft, kind؛ خروجی: str.
    """
    facts = {k: f[k] for k in ("brand", "business", "about", "audience", "tone", "tagline", "values", "do_words", "dont_words", "site", "phone", "whatsapp") if f.get(k)}
    facts["products"] = [p["name"] for p in f.get("products", [])][:6]
    if f.get("faq"):
        facts["faq"] = [{"q": x["q"], "a": x["a"]} for x in f["faq"][:8]]
    if f.get("steps"):
        facts["steps"] = [{"title": x["title"], "text": x["text"]} for x in f["steps"][:8]]
    if f.get("objections"):
        facts["objections"] = [{"q": x["q"], "a": x["a"]} for x in f["objections"][:5]]
    return (f"Content kind: {kind}\nBrand facts (use ONLY these): {json.dumps(facts, ensure_ascii=False)}\n"
            f"Words the brand never says: {', '.join(f.get('dont_words') or []) or '-'}\n\nDRAFT:\n{draft}")


def fast_models(models: list[str]) -> list[str]:
    """مدل‌های نامزد را برای متنِ روزمره مرتب می‌کند: مدلی که در کارتِ گره جا می‌شود (سریع) جلوتر از مدلِ بزرگِ نیمه‌روی‌CPU؛ مدلی که خودِ گره تازه گفته «نصب نیست»
    (شبح) آخرِ فهرست. ترتیبِ دیگرِ فهرست حفظ می‌شود؛ هیچ نامی ساخته یا حذف نمی‌شود."""
    try:
        from django.conf import settings
        from services.ai import model_catalog, priority

        vram = int(getattr(settings, "AI_NODE_VRAM_MB", 11000))
        gone = priority.blocked_models(models)

        def key(item):
            """(شبح؟، بزرگ‌تر از کارت؟، ترتیبِ اصلی)."""
            i, m = item
            size = int((model_catalog.info(m) or {}).get("size_mb") or 0)
            return (m in gone, size > vram, i)

        return [m for _i, m in sorted(enumerate(models), key=key)]
    except Exception:  # noqa: BLE001 — فقط ترتیب است
        return list(models)


def _ask(store, prompt: str):
    """⇒ JSON. از همان مسیریابِ ایده‌ها می‌گذرد (حالتِ پس‌زمینه: در صفِ گره می‌ماند)؛ فقط اعتبارسنجیِ جواب فرق دارد."""
    from apps.ai.models import AIRequest
    from apps.ai.services import recorded_json_call
    from apps.brandchar.inject import with_persona
    from services.ai import background, gateway
    from services.ai.priority import TEXT
    from services.ai.router import TASK_REASONING, models_for

    provider = gateway.text_provider(store, kind=TEXT)
    with background.background():
        parsed, _row = recorded_json_call(
            store=store, task_type=AIRequest.TaskType.REASONING, prompt_id=PROMPT_ID, prompt_version="2", provider=provider,
            models=fast_models(models_for(TASK_REASONING)), prompt=prompt, system=with_persona(store, SYSTEM, "caption"),
            options={"num_predict": NUM_PREDICT, "temperature": 0.4},
            validate=lambda d: (isinstance(d, dict) and isinstance(d.get("draft"), str) and len(d["draft"].strip()) > 20, ["draft خالی است"]),
            validation_message="پولیش ناقص بود")
    return parsed


def _norm(text: str) -> str:
    """شکلِ مقایسه‌ایِ متن (بدونِ فاصله و علامت و اعراب): «همان متن» بودنِ دو پیش‌نویس را می‌سنجد."""
    from apps.common.fatext import normalize

    return re.sub(r"[\s\W_]+", "", normalize(text))


def _is_busy(reason: str) -> bool:
    """دلیلِ ناکامی «سرگرم/در صف» است (با صبر درست می‌شود)، نه خرابیِ واقعی؟"""
    return any(w in str(reason) for w in ("در صفِ سرورِ پردازش", "کار را برنداشت", "در ۴۵ ثانیه", "جواب نداد", "سرگرمِ کارِ دیگری", "در صف"))


def prompt_hash(store, f: dict, draft: str, kind: str) -> str:
    """اثرانگشتِ کوتاهِ درخواست (فروشگاه + نوع + متن) برای «همین درخواست قبلاً امتحان شد»."""
    return hashlib.sha1(f"{getattr(store, 'pk', 0)}|{kind}|{draft}".encode("utf-8")).hexdigest()[:16]


def polish_outcome(store, f: dict, draft: str, kind: str, *, ask=None, extra: str = "", key: str = "") -> Outcome:
    """پولیشِ یک پیش‌نویس ⇒ ``Outcome`` (ok | unchanged | busy | failed | skipped). هیچ‌وقت استثنا نمی‌دهد.

    ``unchanged``: هوش مصنوعی همان قالب را برگرداند (پس ``ai_wait`` پاک نمی‌شود). ``busy``: گره سرگرم است یا درخواستِ پیشین هنوز در صف است
    (شکست نیست؛ بی‌افزودنِ شمارندهٔ خطا بعداً دوباره می‌آید). جای‌گیرِ «[…]»ی که واقعیتِ فروشگاه جوابش را دارد می‌تواند پر شود؛ جای‌گیرِ مالک نمی‌تواند حذف شود.
    `key`: کلیدِ نوعِ کار (``sms``، ``dm``) برای سقفِ طولِ پیام (``drafts.LIMITS``)؛ جوابِ بلندتر از سقف کنار می‌رود و همان قالبِ کوتاه می‌ماند.
    `extra`: دستورِ اضافه که به انتهای پرامپت می‌چسبد (مثلاً هویتِ کانال برای «بازنویسی در حوزهٔ کانال»؛ ۱۲/۲۰). خالی ⇒ مثلِ پیش.
    """
    from django.conf import settings

    if getattr(settings, "IS_TEST", False) and ask is None:
        return Outcome(None, "زیرِ آزمون هوشِ مصنوعیِ واقعی صدا زده نمی‌شود.", "skipped")
    limit = drafts.LIMITS.get(key, 0)
    short = (f"\n\nHARD LIMIT: this is one short phone message. At most {limit} characters in total, no list, no steps, one call to action, "
             "and keep the opt-out line.") if limit else ""
    prompt = _prompt(f, draft, kind) + short + (str(extra) if extra else "")
    try:
        parsed = (ask or (lambda s, p: idea_ai.run_bounded(("mktplan", getattr(s, "pk", 0)), lambda: _ask(s, p), timeout=_WAIT_S)))(store, prompt)
    except idea_ai.AIUnavailable as exc:
        return Outcome(None, str(exc), "busy" if (getattr(exc, "parkable", None) and _is_busy(str(exc))) else "failed")
    except Exception as exc:  # noqa: BLE001 — متیسِ بی‌اعتبار، گرهٔ خاموش، سیاستِ داده…
        why = idea_ai.reason_text(exc)
        return Outcome(None, why, "busy" if _is_busy(why) and "اعتبار" not in why else "failed")
    new = re.sub(r"\n{3,}", "\n\n", str(parsed.get("draft") or "")).strip()
    if len(new) < 20:
        return Outcome(None, "هوش مصنوعی جوابِ قابل‌استفاده نداد.", "failed")
    new = fa_register.unify({"draft": new})["draft"]           # «می‌تونم» کنارِ «می‌شود»: یک پیام یک لحن دارد
    if drafts.too_long(key, new):
        return Outcome(None, f"متنِ هوش مصنوعی از {limit} نویسه بلندتر بود؛ متنِ کوتاهِ قبلی ماند.", "unchanged")
    if drafts.lost_structure(draft, new):
        return Outcome(None, "هوش مصنوعی شماره‌بندیِ اسلاید یا زمانِ صحنه‌ها را برداشت؛ متنِ قبلی ماند.", "unchanged")
    if limit and drafts.OPT_OUT_WORD in draft and drafts.OPT_OUT_WORD not in new:
        return Outcome(None, "هوش مصنوعی جملهٔ «لغو» را برداشت؛ متنِ قبلی ماند.", "unchanged")
    # جای‌گیرِ مالک نباید حذف شود؛ جای‌گیری که پر شد (واقعیتِ فروشگاه) مجاز است
    lost = [s for s in set(slots_mod.open_slots(draft)) - set(slots_mod.open_slots(new)) if any(o in s for o in slots_mod.OWNER_ONLY)]
    if lost:
        return Outcome(None, "هوش مصنوعی جای‌گیرِ مخصوصِ مالک را برداشت؛ متنِ قبلی ماند.", "failed")
    # جای‌گیرِ تازه‌ای که در متنِ قبلی نبود («[a]»، «[نام]») یعنی مدل جای خالی ساخته است؛ متنِ آماده نباید جای خالیِ تازه بگیرد
    added = [s for s in slots_mod.open_slots(new) if s not in set(slots_mod.open_slots(draft))]
    if added:
        return Outcome(None, "هوش مصنوعی جای خالیِ تازه در متن گذاشت (" + added[0][:40] + ")؛ متنِ قبلی ماند.", "failed")
    problems = drafts.check(new, f)
    old_problems = set(drafts.check(draft, f))
    fresh = [p for p in problems if p not in old_problems]
    if fresh:
        return Outcome(None, "متنِ هوش مصنوعی ادعای تازه داشت (" + fresh[0] + ")؛ متنِ قبلی ماند.", "failed")
    if _norm(new) == _norm(draft):
        return Outcome(None, "هوش مصنوعی همان قالب را برگرداند؛ تغییری نکرد.", "unchanged")
    return Outcome(new, "", "ok")


#: «تعاملی نیست»: هر تیک بیش از این منتظرِ جواب نمی‌ماند؛ کارِ در صف با همان درخواست در تیکِ بعد تمام‌شده تحویل می‌شود
_WAIT_S = 120


def polish(store, f: dict, draft: str, kind: str, *, ask=None) -> tuple[str | None, str]:
    """⇒ (متنِ تازه یا None، دلیلِ فارسی). نسخهٔ ساده‌شدهٔ ``polish_outcome``؛ هیچ‌وقت استثنا نمی‌دهد."""
    out = polish_outcome(store, f, draft, kind, ask=ask)
    return out.text, out.reason
