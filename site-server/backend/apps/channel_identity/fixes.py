"""«اصلاحِ یک‌کلیکی»: تبدیل‌های قطعی و قابل‌پیش‌بینیِ متن و لحن که هشدارهای نگهبان پیشنهاد می‌دهند (`fix_text`، `apply_to_item`).

Every fix is a pure, deterministic text transform — no model, no randomness — so the owner sees exactly what will change, the
same click gives the same result, and it can be tested. The one fix that needs judgement — rewriting an off-topic draft
(`refocus_niche`) — is NOT done here: on a plan item it queues the item for the planner's AI polish with the channel identity as a
hard instruction (`runner.polish_item`), and the guard re-checks the new text; on free text (`fix_text`) it is refused with a
Persian reason, because nothing is saved there.

`fix_text(text, action, params, ctx)` ⇒ `(new_text, note)`; `apply_to_item(item, action, params, ctx)` writes the result back to a
plan item's draft/meta, re-runs the guard and returns the new report.
"""
from __future__ import annotations

import re

from . import guard, textutil

ACTIONS = ("remove_words", "trim_emoji", "shorten", "trim_hashtags", "add_hashtags", "add_branded", "append_cta", "soften_exclaims", "set_tone",
           "refocus_niche")
#: پیامِ «بازنویسی در حوزه» برای متنِ آزاد (ابزارِ «یک متن را بسنج»): آنجا چیزی ذخیره نمی‌شود که در صفِ هوش مصنوعی برود
REFOCUS_TEXT_ONLY = "بازنویسی در حوزهٔ کانال با هوش مصنوعی فقط برای کارهای برنامهٔ بازاریابی است؛ این متن را دستی بازنویسی کنید."


class FixError(Exception):
    """اصلاحِ ناشناخته یا نامعتبر؛ پیام فارسی."""


def _split_tags(text: str) -> tuple[str, list[str]]:
    """متن را به (بدنه، فهرستِ هشتگ‌ها) می‌شکند؛ هشتگ‌ها در پایانِ متن دوباره چیده می‌شوند."""
    tags = textutil.hashtags_in(text)
    return textutil.body_without_hashtags(text), tags


def _join(body: str, tags: list[str]) -> str:
    """بدنه + هشتگ‌ها (هر کدام با # و با یک خطِ خالی فاصله)."""
    body = body.strip()
    if not tags:
        return body
    return (body + "\n\n" if body else "") + " ".join("#" + t for t in tags)


def _has_word(text: str, words: list[str]) -> bool:
    """آیا یکی از `words` (با قاعدهٔ واژهٔ کاملِ نگهبان، `textutil.spans`) در `text` هست؟"""
    return any(textutil.spans(text, w) for w in words)


def _remove_words(text: str, words: list[str], sentence: bool) -> str:
    """واژه‌ها (یا با `sentence` کلِ جمله‌ای که آن‌ها را دارد) و هشتگ‌های همان واژه‌ها را حذف می‌کند.

    ۱۲/۲۲: تطبیق دقیقاً همان قاعدهٔ نگهبان است (`textutil.spans`: واژهٔ کامل + پسوندِ صرفی)؛ پیش‌تر پیشوند/زیررشته بود و حذفِ «جنگ»
    «جنگل»، «#جنگل» یا کلِ جمله‌اش را هم می‌بُرد. ورودی: متن، واژه‌ها، حالتِ جمله؛ خروجی: متنِ تازه. اثرِ جانبی ندارد."""
    words = [w for w in words if str(w or "").strip()]
    body, tags = _split_tags(text)
    if sentence:
        # مرزِ جمله: پس از علامتِ پایان یا خطِ تازه؛ «...» یک علامت است و ممیزِ عدد (۲.۵) مرز نیست
        parts = re.split(r"(?<=[.!؟?۔\n])(?![.!؟?۔\d])", body)
        body = "".join(p for p in parts if not _has_word(p, words))
    else:
        cut = sorted({s for w in words for s in textutil.spans(body, w)}, reverse=True)
        for start, end in cut:
            body = body[:start] + body[end:]
        if cut:
            body = re.sub(r"[ \t]+(?=[،؛.؟!])", "", re.sub(r"[ \t]{2,}", " ", body))
    tags = [t for t in tags if not _has_word(t.replace("_", " "), words)]
    return _join(body.strip(" ،"), tags)


def fix_text(text: str, action: str, params: dict | None = None, ctx=None) -> tuple[str, str]:
    """اصلاحِ `action` را روی `text` اعمال می‌کند ⇒ (متنِ تازه، یادداشتِ فارسی). ناشناخته ⇒ `FixError`."""
    params = params or {}
    text = str(text or "")
    if action == "remove_words":
        out = _remove_words(text, [str(w) for w in params.get("words") or []], bool(params.get("sentence")))
        return out, "واژه‌های ناهم‌خوان حذف شد."
    if action == "trim_emoji":
        return textutil.strip_emoji(text, int(params.get("keep") or 0)), "شکلک‌های اضافه حذف شد."
    if action == "shorten":
        body, tags = _split_tags(text)
        return _join(textutil.shorten(body, int(params.get("max_chars") or 700)), tags), "متن در مرزِ جمله کوتاه شد."
    if action == "trim_hashtags":
        body, tags = _split_tags(text)
        return _join(body, tags[: int(params.get("max") or 5)]), "هشتگ‌های اضافه حذف شد."
    if action == "add_branded":
        tag = str(params.get("tag") or "").lstrip("#")
        body, tags = _split_tags(text)
        if tag and tag.lower() not in [t.lower() for t in tags]:
            tags = [tag] + tags
        return _join(body, tags), f"هشتگِ برند (#{tag}) اضافه شد."
    if action == "add_hashtags":
        body, tags = _split_tags(text)
        need = max(0, int(params.get("min") or 0) - len(tags))
        room = max(0, int(params.get("max") or 5) - len(tags))
        picks: list[str] = []
        if ctx is not None and need:
            pol = ctx.hashtag_policy()
            pool = [pol["branded"]] if pol["branded"] else []
            pool += list(ctx.data["niche"]["keywords"]) + [w for p in ctx.pillars for w in p["keywords"]] + [ctx.data["niche"]["topic"]]
            for cand in pool:
                tag = re.sub(r"\s+", "_", str(cand or "").strip()).lstrip("#")
                if tag and tag.lower() not in [t.lower() for t in tags + picks] and 2 <= len(tag) <= 40:
                    picks.append(tag)
                if len(picks) >= min(need, room):
                    break
        return _join(body, tags + picks), (f"{len(picks)} هشتگ از واژه‌های کلیدیِ کانال اضافه شد." if picks else "واژهٔ کلیدی‌ای برای هشتگ در هویتِ کانال نیست.")
    if action == "append_cta":
        cta = str(params.get("cta") or "").strip()
        body, tags = _split_tags(text)
        if cta and cta not in body:
            body = f"{body}\n{cta}".strip()
        return _join(body, tags), "فراخوانِ کانال به پایانِ متن اضافه شد."
    if action == "soften_exclaims":
        out = re.sub(r"[!！]{2,}", "!", text)
        keep = {"n": 0}

        def one(m):
            """فقط اولین علامتِ تعجبِ هر متن می‌ماند؛ بقیه نقطه می‌شود."""
            keep["n"] += 1
            return "!" if keep["n"] <= 1 else "."

        return re.sub(r"[!！]", one, out), "علامت‌های تعجب کم شد."
    if action == "refocus_niche":
        raise FixError(REFOCUS_TEXT_ONLY)
    raise FixError("اصلاحِ ناشناخته: " + str(action))


def _queue_refocus(item, meta: dict, ctx) -> str:
    """«بازنویسی در حوزهٔ کانال»: کار را برای پولیشِ هوش مصنوعیِ برنامه با هویت به‌عنوانِ دستور در صف می‌گذارد.

    ورودی: item (PlanItem)، meta (کپیِ meta که تغییر می‌کند)، ctx (IdentityContext). خروجی: یادداشتِ فارسی.
    اثرِ جانبی: `meta["identity_refocus"]`، پاک‌شدنِ شمارندهٔ پولیشِ قبلی (`meta["polish"]`) و `item.ai_wait=True`؛ ذخیره با فراخوان‌کننده.
    تیکِ پس‌زمینهٔ برنامه (`runner.tick` ⇒ `polish_item`) متن را بازنویسی و نگهبان دوباره می‌سنجد. قالبِ بی‌پولیش یا بی‌متن ⇒ FixError.
    """
    from django.utils import timezone

    if item.kind not in guard.REFOCUS_KINDS or not (item.draft or "").strip():
        raise FixError("این نوع کار متنی برای بازنویسی ندارد؛ آن را دستی اصلاح کنید.")
    meta["identity_refocus"] = {"at": timezone.now().isoformat(), "version": ctx.version}
    meta.pop("polish", None)
    item.ai_wait = True
    return "برای بازنویسی در حوزهٔ کانال در صفِ هوش مصنوعی گذاشته شد؛ متنِ تازه که آمد دوباره با هویت سنجیده می‌شود."


def apply_to_item(item, action: str, params: dict | None, ctx) -> dict:
    """اصلاح را روی کارِ برنامه (`PlanItem`) اعمال و ذخیره می‌کند، نگهبان را دوباره می‌زند ⇒ {item_changed، note، report}.

    `set_tone` فقط `meta["tone"]` را عوض می‌کند (لحنِ صدا)؛ `refocus_niche` کار را برای بازنویسیِ هوش مصنوعی در صف می‌گذارد
    (`_queue_refocus`)؛ بقیه `draft` را. کارِ تأییدشده/منتشرشده اصلاح نمی‌شود (`FixError`).
    """
    params = params or {}
    if item.decision in ("approved", "done"):
        raise FixError("این کار تأیید یا منتشر شده؛ اول تصمیم را بردارید.")
    meta = dict(item.meta or {})
    if action == "set_tone":
        from services.audio import tone as tone_mod

        key = str(params.get("tone") or "")
        if key not in tone_mod.TONES:
            raise FixError("لحنِ نامعتبر است.")
        meta["tone"] = {"tone": key, "intensity": str(params.get("intensity") or "medium")}
        meta["tone_source"] = "identity_fix"
        note = f"لحنِ صدا به «{tone_mod.TONES[key].label}» عوض شد."
        item.meta = meta
        fields = ["meta", "updated_at"]
    elif action == "refocus_niche":
        note = _queue_refocus(item, meta, ctx)
        item.meta = meta
        fields = ["ai_wait", "meta", "updated_at"]
    else:
        new, note = fix_text(item.draft or "", action, params, ctx)
        item.draft = new
        item.ai_wait = False
        meta["edited"] = True
        item.meta = meta
        fields = ["draft", "ai_wait", "meta", "updated_at"]
    report = guard.check(ctx, guard.subject_from_item(item))
    meta = dict(item.meta or {})
    meta["identity"] = {"score": report["score"], "verdict": report["verdict"], "fp": report["fp"], "version": report["version"],
                        "warnings": [{k: w[k] for k in ("code", "axis", "severity", "text", "fix")} for w in report["warnings"][:6]]}
    meta.pop("identity_ignored", None)
    item.meta = meta
    item.save(update_fields=fields)
    return {"note": note, "report": report}
