"""منطقِ ذخیره‌ی هویتِ کانال: خواندنِ نسخهٔ فعال، ثبتِ نسخهٔ تازه با یادداشت، تاریخچه، تفاوتِ دو نسخه و بازگشت
(`get`، `save_version`، `history`، `diff`، `rollback`، `context_for`).

Versioning rules (the owner asked that «changes are deliberate, with history»):

* the first save is version 1; every later *effective* change makes the next number — saving identical data is a no-op
  (no empty versions, so the history only shows real decisions);
* a version is never edited or deleted; «rollback» copies an old version into a NEW one (so the history stays linear and
  the rollback itself is auditable);
* `context_for(store)` is the single read door for generators: it returns an `IdentityContext` (or None when the store has no
  active identity, which makes every hook a no-op — stores that never opted in see no change at all).
"""
from __future__ import annotations

import logging

from django.db import transaction
from django.utils import timezone

from . import schema
from .models import ChannelIdentity, ChannelIdentityVersion

logger = logging.getLogger(__name__)

#: برچسبِ فارسیِ مسیرها در تفاوتِ نسخه‌ها
PATH_LABELS = {
    "goal.primary": "هدفِ اصلی", "goal.secondary": "هدف‌های فرعی", "goal.note": "یادداشتِ هدف", "niche.topic": "موضوعِ اصلی", "niche.summary": "خلاصهٔ حوزه",
    "niche.include": "موضوع‌های مجاز", "niche.exclude": "موضوع‌های ممنوع", "niche.keywords": "واژه‌های کلیدی", "audience.summary": "مخاطب",
    "audience.age_min": "کمترین سن", "audience.age_max": "بیشترین سن", "audience.gender": "جنسیتِ مخاطب", "audience.regions": "منطقه‌ها",
    "audience.interests": "علاقه‌ها", "audience.pain_points": "دغدغه‌های مخاطب", "pillars": "ستون‌های محتوا", "visual.colors": "رنگ‌ها",
    "visual.fonts": "فونت‌ها", "visual.look": "حال‌وهوای تصویر", "visual.filter": "فیلتر", "visual.framing": "قاب‌بندی",
    "visual.caption.length": "طولِ کپشن", "visual.caption.emoji": "سیاستِ شکلک", "visual.caption.hashtag_min": "کمترین هشتگ",
    "visual.caption.hashtag_max": "بیشترین هشتگ", "visual.caption.branded_hashtag": "هشتگِ برند", "visual.caption.cta": "فراخوانِ پیش‌فرض",
    "voice.tone": "لحنِ صدا", "voice.intensity": "شدتِ لحن", "voice.formality": "سطحِ زبان", "rhythm.posts_per_week": "پست در هفته",
    "rhythm.reels_per_week": "ریلز در هفته", "rhythm.stories_per_week": "استوری در هفته", "rhythm.days": "روزهای انتشار",
    "rhythm.hours": "ساعت‌های انتشار", "never": "قاعده‌های «هرگز نکن»",
}


class IdentityError(Exception):
    """خطای فارسی برای کاربر (دادهٔ نامعتبر، نسخهٔ ناموجود…)؛ `code` برای رابط."""

    def __init__(self, message: str, code: str = "bad_request", errors: list | None = None):
        """پیام فارسی، کدِ خطا و (اختیاری) فهرستِ خطاهای فیلدها."""
        super().__init__(message)
        self.code = code
        self.errors = errors or []


def get(store, channel: str = "instagram") -> ChannelIdentity | None:
    """هویتِ فعالِ این فروشگاه و کانال یا None (هنوز ساخته نشده)."""
    return ChannelIdentity.objects.filter(store=store, channel=channel).first()


def active_data(store, channel: str = "instagram") -> dict | None:
    """دادهٔ هویتِ فعال (استاندارد) یا None اگر نسخه‌ای ثبت نشده."""
    row = get(store, channel)
    if row is None or not row.current_version:
        return None
    data, _e, _n = schema.clean(row.data)
    return data


def _walk(a, b, path: str, out: list) -> None:
    """تفاوتِ دو پروفایلِ تودرتو را به‌صورتِ فهرستِ {path، label، before، after} جمع می‌کند (فهرست‌ها یک‌جا مقایسه می‌شوند)."""
    if isinstance(a, dict) and isinstance(b, dict):
        for key in list(a) + [k for k in b if k not in a]:
            _walk(a.get(key), b.get(key), f"{path}.{key}" if path else key, out)
        return
    if a != b:
        out.append({"path": path, "label": PATH_LABELS.get(path, path), "before": a, "after": b})


def diff(before: dict | None, after: dict) -> list[dict]:
    """تغییرهای میانِ دو پروفایل؛ `before=None` (نسخهٔ اول) ⇒ فهرستِ خالی (همه‌چیز تازه است)."""
    if not before:
        return []
    out: list[dict] = []
    _walk(before, after, "", out)
    return out


@transaction.atomic
def save_version(store, raw: dict, *, user=None, note: str = "", source: str = "manual", channel: str = "instagram") -> tuple[ChannelIdentity, ChannelIdentityVersion | None, list[str]]:
    """پروفایل را اعتبارسنجی و (اگر واقعاً فرق دارد) به‌عنوانِ نسخهٔ تازه ثبت و فعال می‌کند.

    ⇒ (هویت، نسخهٔ تازه یا None اگر چیزی عوض نشده، یادداشت‌های نرم). خطای اعتبارسنجی ⇒ `IdentityError` با فهرستِ خطاها.
    """
    data, errors, notes = schema.clean(raw)
    if errors:
        raise IdentityError("پروفایلِ هویتِ کانال نامعتبر است: " + " ".join(errors), "invalid", errors)
    if channel not in schema.CHANNELS:
        raise IdentityError("کانالِ ناشناخته است.", "bad_channel")
    row, _created = ChannelIdentity.objects.select_for_update().get_or_create(store=store, channel=channel, defaults={"data": {}})
    previous = schema.clean(row.data)[0] if row.current_version else None
    if previous is not None and previous == data:
        return row, None, notes
    version = row.current_version + 1
    ver = ChannelIdentityVersion.objects.create(
        identity=row, version=version, data=data, note=str(note or "")[:300], source=source if source in ("manual", "wizard", "rollback") else "manual",
        changes=diff(previous, data), changed_by=user if getattr(user, "is_authenticated", False) else None)
    row.data, row.current_version, row.confirmed_at = data, version, timezone.now()
    row.confirmed_by = ver.changed_by
    row.save(update_fields=["data", "current_version", "confirmed_at", "confirmed_by", "updated_at"])
    return row, ver, notes


def history(store, channel: str = "instagram", limit: int = 50) -> list[dict]:
    """تاریخچهٔ نسخه‌ها (تازه‌ترین اول): شماره، زمان، چه‌کسی، یادداشت، منبع و فهرستِ تغییرها."""
    row = get(store, channel)
    if row is None:
        return []
    out = []
    for v in row.versions.select_related("changed_by")[:limit]:
        out.append({"version": v.version, "created_at": v.created_at, "by": getattr(v.changed_by, "username", "") if v.changed_by else "",
                    "note": v.note, "source": v.source, "changes": v.changes, "active": v.version == row.current_version})
    return out


def version_data(store, version: int, channel: str = "instagram") -> dict:
    """دادهٔ یک نسخهٔ مشخص؛ نبودن ⇒ `IdentityError` (۴۰۴)."""
    row = get(store, channel)
    ver = row.versions.filter(version=version).first() if row else None
    if ver is None:
        raise IdentityError("این نسخه پیدا نشد.", "not_found")
    return ver.data


def rollback(store, version: int, *, user=None, channel: str = "instagram") -> tuple[ChannelIdentity, ChannelIdentityVersion | None]:
    """محتوای نسخهٔ `version` را به‌عنوانِ نسخهٔ تازه ثبت می‌کند (تاریخچه خطی می‌ماند)."""
    data = version_data(store, version, channel)
    row, ver, _notes = save_version(store, data, user=user, note=f"بازگشت به نسخهٔ {version}", source="rollback", channel=channel)
    return row, ver


def context_for(store, channel: str = "instagram"):
    """`IdentityContext` برای مولدها یا None اگر فروشگاه هویتِ فعال ندارد (آن‌وقت همهٔ قلاب‌ها بی‌اثرند). هرگز خطا نمی‌دهد.

    فروشگاهِ ساختگی (بی‌شناسهٔ عددیِ مثبت، مثلِ `ideabank.demo.stand_in` با pk=0) بی‌پرس‌وجو و بی‌ثبتِ لاگ None می‌گیرد (۱۲/۲۰).
    """
    pk = getattr(store, "pk", None)
    if not isinstance(pk, int) or isinstance(pk, bool) or pk <= 0:
        return None
    try:
        data = active_data(store, channel)
        if data is None:
            return None
        from .context import IdentityContext

        row = get(store, channel)
        return IdentityContext(data, version=row.current_version if row else 0, store=store)
    except Exception as exc:  # noqa: BLE001 — یک مولد هرگز به خاطرِ هویتِ خراب نمی‌ایستد
        logger.info("channel identity unavailable for store %s: %s", getattr(store, "pk", "?"), exc)
        return None
