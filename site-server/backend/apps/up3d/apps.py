"""پیکربندیِ اپِ «ویدیوی سه‌بعدی» (up3d).

ready (): گویندگیِ موتورِ سه‌بعدی را از همان لایهٔ تلفظِ فارسیِ بقیهٔ صداها
(services.audio.pronounce: عدد، تاریخ، واژهٔ لاتین) رد می‌کند؛ خودِ موتور مستقل از NM می‌ماند و
فقط یک قلابِ اختیاریِ متن (TEXT_FILTER) دارد.

نقشهٔ فایل (خودکار):
اجزای اصلی: Up3dConfig
وابسته به: services.audio، services.audio.pronounce
"""

import re

from django.apps import AppConfig

_PERSIAN = re.compile("[\u0600-\u06ff]")


class Up3dConfig(AppConfig):
    """پیکربندیِ اپِ Django «up3d»؛ متدِ ready هنگامِ بالا آمدنِ اپ اجرا می‌شود."""
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.up3d"
    label = "up3d"
    verbose_name = "ویدیوی سه‌بعدی"

    def ready(self):
        """اجرا هنگامِ آماده شدنِ اپ: ثبتِ سیگنال‌ها و راه‌اندازیِ اولیه.
        فراخوانی‌ها: pronounce.text_for.
        یادداشتِ کد: the 3D engine's voice-over goes through the same Persian pronunciation
        layer as every other voice (numbers, dates, Latin words as words; the engine itself
        stays independent of NM: it only has an optional text hook)
        """
        # the 3D engine's voice-over goes through the same Persian pronunciation layer as every other voice (numbers, dates,
        # Latin words as words; the engine itself stays independent of NM: it only has an optional text hook)
        try:
            from services.audio import pronounce
            from up3d import tts as up3d_tts
        except Exception:  # noqa: BLE001
            return

        def _persian_text(text, provider, voice):
            """متنی را اگر فارسی نبود همان‌طور برمی‌گرداند؛ و گرنه با تأمین‌کنندهٔ گفتار برای صدا
            آماده می‌کند.
            ورودی: text، provider، voice؛ خروجی: مقدارِ text | نتیجهٔ text_for.
            """
            if not _PERSIAN.search(text or ""):
                return text
            return pronounce.text_for(text, "plain")

        def _own_voice(text, voice, wav_path):
            """جملهٔ فارسی با صدای خودیِ NM (``own_voice``)؛ متنِ غیرفارسی ⇒ None (همان سرویسِ آنلاین)."""
            if not _PERSIAN.search(text or ""):
                return None
            from . import own_voice

            return own_voice.speak(text, voice, wav_path)

        up3d_tts.TEXT_FILTER = _persian_text
        up3d_tts.OWN_VOICE = _own_voice
