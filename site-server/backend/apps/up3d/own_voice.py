"""صدای خودمان برای ویدیوی سه‌بعدی: همان زنجیرهٔ گویندهٔ فیلم‌نامه‌ها (MOSS روی کارتِ گرافیک ⇐ بقیهٔ موتورهای ادمین).

موتورِ سه‌بعدی فقط سرویسِ آنلاینِ سازگار با OpenAI را می‌شناخت؛ کلیدِ نبوده یا ردشده ⇒ رندرِ گوینده‌دار شکست می‌خورد (۴٫۵۶: خطای ۴۰۱ِ متیس)،
در حالی که همان سرور صدای فارسیِ خودی دارد. ``apps.Up3dConfig.ready`` تابعِ ``speak`` را به ``up3d.tts.OWN_VOICE`` می‌دهد:
اول صدای خودی، نشد ⇒ سرویسِ آنلاین (اگر کلید دارد)، نشد ⇒ همان رفتارِ قبلی.
"""
from __future__ import annotations

import logging
import shutil
from pathlib import Path

logger = logging.getLogger(__name__)

#: گویندهٔ هر جنسیت برای کارِ جاری؛ زنجیره بعد از اولین جمله روی همان موتور می‌ماند تا صدا وسطِ فیلم عوض نشود
_speakers: dict[str, object] = {}


def begin() -> None:
    """شروعِ یک کارِ تازه: گوینده‌ها از نو انتخاب می‌شوند (موتوری که در کارِ قبل خاموش بود شاید حالا روشن باشد)."""
    _speakers.clear()


def speak(text: str, voice: dict, wav_path: str) -> str | None:
    """یک جملهٔ فارسی را با صدای خودی در ``wav_path`` می‌نویسد. ورودی: متن، داراییِ صدا (``gender``)، مسیرِ خروجی؛ خروجی: نامِ موتور یا None (نشد ⇒ موتورِ بعدی)."""
    from services.audio import tts
    from services.audio.profile import VoiceProfile

    gender = "female" if (voice or {}).get("gender") == "female" else "male"
    try:
        speaker = _speakers.get(gender)
        if speaker is None:
            speaker = _speakers[gender] = tts.get_tts_provider("fa", None, profile=VoiceProfile(gender=gender))
        made = speaker.synthesize(text, wav_path)
    except Exception as exc:  # noqa: BLE001 — صدای خودی نشد ⇒ سرویسِ آنلاین؛ کار نباید از این‌جا بشکند
        logger.warning("up3d: own voice failed, trying the online service: %s", exc)
        return None
    if Path(made) != Path(wav_path):
        shutil.move(str(made), wav_path)
    used = getattr(speaker, "used", None) or speaker
    return getattr(used, "name", "") or "own"
