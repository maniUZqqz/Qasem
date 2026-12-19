"""قلاب‌هایی که مولدها و برنامهٔ بازاریابی برای خواندنِ «هویتِ کانال» صدا می‌زنند (`prompt_block`، `image_suffix`،
`hashtag_policy`، `identity_tone`، `annotate_plan`، `guard_plan_item`).

Contract for every caller: **call it inside a normal flow and ignore the result when it is empty / None.** A store without an active
identity gets `""` / `None` and nothing changes; any error is swallowed and logged (a generator must never stop because of the
identity layer). Nothing here ever writes the identity itself.
"""
from __future__ import annotations

import logging

from django.utils import timezone

from . import guard, service

logger = logging.getLogger(__name__)

#: قالب‌هایی که صدا دارند و برایشان لحنِ پیشنهادی ثبت می‌شود
TONE_KINDS = ("voiceover", "reel", "line_reel", "story", "motion", "video_edit", "up3d")


def prompt_block(store, kind: str = "") -> str:
    """بلوکِ هویت برای افزودن به پرامپتِ مولدِ متن (`kind`: caption|script|ideas|plan|image)؛ بدونِ هویت ⇒ ''."""
    try:
        ctx = service.context_for(store)
        return ctx.prompt_block(kind) if ctx is not None else ""
    except Exception as exc:  # noqa: BLE001
        logger.info("identity prompt block skipped: %s", exc)
        return ""


def image_suffix(store) -> str:
    """جملهٔ انگلیسیِ «look» هویت برای انتهای پرامپتِ تصویر/پوستر؛ بدونِ هویت یا بدونِ سبکِ دیداری ⇒ ''."""
    try:
        ctx = service.context_for(store)
        text = ctx.visual_prompt() if ctx is not None else ""
        return f"\nBrand visual identity to respect: {text}." if text else ""
    except Exception:  # noqa: BLE001
        return ""


def hashtag_policy(store) -> dict | None:
    """{min، max، branded} از هویت یا None (آن‌وقت مولدِ هشتگ مثلِ پیش رفتار می‌کند)."""
    try:
        ctx = service.context_for(store)
        return ctx.hashtag_policy() if ctx is not None else None
    except Exception:  # noqa: BLE001
        return None


def identity_tone(store):
    """لحنِ صدای هویت (`ToneSpec`) یا None؛ `services.audio.tts` وقتی فروشگاه لحنِ پیش‌فرضِ خودش را ندارد از این می‌خواند."""
    try:
        ctx = service.context_for(store)
        return ctx.tone_spec() if ctx is not None else None
    except Exception:  # noqa: BLE001
        return None


def annotate_plan(plan) -> int:
    """برای کارهای صدادارِ برنامه، لحنِ پیشنهادی را در `meta["tone"]` می‌گذارد (اگر کاربر یا برنامه‌ریز پیش‌تر نگذاشته).

    پیشنهاد از `services.audio.tone.suggest` (ستونِ محتوایی ⇒ لحنِ ثبت‌شدهٔ ستون در هویت، واژه‌های ستون، قالب، هدفِ کانال).
    کاربر می‌تواند هر کار را عوض کند (`tone_source="user"`)؛ این تابع هرگز انتخابِ کاربر را بازنویسی نمی‌کند. ⇒ تعدادِ کارهای تازه‌علامت‌خورده.
    """
    from services.audio import tone as tone_mod

    ctx = service.context_for(plan.store)
    goal = ctx.goal if ctx is not None else ""
    changed = 0
    for it in plan.items.filter(kind__in=TONE_KINDS):
        meta = dict(it.meta or {})
        if meta.get("tone_source") in ("user", "identity_fix") or (isinstance(meta.get("tone"), dict) and meta["tone"].get("tone") and meta.get("tone_source") != "planner"):
            continue
        pillar_text = f"{it.title} {meta.get('pillar') or ''}"
        key, why = tone_mod.suggest(it.kind, pillar_text, goal, ctx.pillar_tone(pillar_text) if ctx is not None else "")
        intensity = ctx.data["voice"]["intensity"] if ctx is not None and ctx.data["voice"]["tone"] == key else "medium"
        new = {"tone": key, "intensity": intensity}
        if meta.get("tone") == new and meta.get("tone_source") == "planner":
            continue
        meta.update({"tone": new, "tone_source": "planner", "tone_reason": why})
        it.meta = meta
        it.save(update_fields=["meta", "updated_at"])
        changed += 1
    return changed


def guard_plan_item(item) -> dict | None:
    """نگهبانِ هم‌خوانی برای یک کارِ برنامه که «پیش‌نویس/آماده» شده؛ نتیجه در `item.meta["identity"]` می‌ماند.

    ⇒ گزارش یا None (بدونِ هویت، یا کارِ بی‌متن). نتیجه با اثرِ انگشت (متن + لحن + نسخهٔ هویت) کش می‌شود؛ فقط وقتی چیزی
    عوض شده دوباره سنجیده و در `ConsistencyReport` ثبت می‌شود. ذخیرهٔ `item` با فراخوان‌کننده است (`runner.sync_item`).
    """
    try:
        ctx = service.context_for(item.plan.store)
        if ctx is None:
            if (item.meta or {}).get("identity"):
                meta = dict(item.meta)
                meta.pop("identity", None)
                item.meta = meta
            return None
        subject = guard.subject_from_item(item)
        if not subject.text.strip() and not subject.tone:
            return None
        fp = subject.fingerprint(ctx.version)
        meta = dict(item.meta or {})
        old = meta.get("identity") or {}
        if old.get("fp") == fp:
            return old                                   # بدونِ تغییر: نه پرس‌وجوی محصول، نه سنجشِ دوباره
        subject.extra_vocab = guard.store_vocab(item.plan.store)
        report = guard.check(ctx, subject)
        meta["identity"] = {"score": report["score"], "verdict": report["verdict"], "fp": fp, "version": ctx.version, "topic": report["topic"],
                            "style": report["style"], "tone": report["tone"], "pillar": report["pillar"],
                            "warnings": [{k: w[k] for k in ("code", "axis", "severity", "text", "fix")} for w in report["warnings"][:6]],
                            "checked_at": timezone.now().isoformat()}
        item.meta = meta
        try:
            from .models import ConsistencyReport

            ConsistencyReport.objects.create(store=item.plan.store, identity_version=ctx.version, subject_type="plan_item", subject_id=str(item.pk), score=report["score"],
                                             topic=report["topic"], style=report["style"], tone=report["tone"], verdict=report["verdict"],
                                             warnings=meta["identity"]["warnings"], sample=(subject.text or "")[:200])
        except Exception as exc:  # noqa: BLE001 — ثبتِ تاریخچه نباید سنجش را بشکند
            logger.info("consistency report not saved: %s", exc)
        return meta["identity"]
    except Exception as exc:  # noqa: BLE001
        logger.info("identity guard skipped for item %s: %s", getattr(item, "pk", "?"), exc)
        return None
