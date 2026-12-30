"""متنِ خطا برای مشتری (یک نگاشتِ مرکزی): جملهٔ فارسیِ ساده بر اساسِ نوعِ خطا، با کاری که باید بکند.

متنِ خام در پایگاه‌داده و گزارش‌ها دست‌نخورده می‌ماند و فقط کارمندان (staff) آن را می‌بینند؛ چون نگاشت
هنگامِ نمایش است، ردیف‌های قدیمی هم پوشش داده می‌شوند. از `apps.common.renderers` (همهٔ پاسخ‌های API)،
جریانِ زندهٔ کارها (`apps.jobs.stream`) و اعلان‌ها صدا زده می‌شود. آزمون‌ها: `apps.common.tests_friendly_errors`.
"""
from __future__ import annotations

import re

GENERIC = "کار انجام نشد. دوباره امتحان کنید؛ اگر باز هم نشد، از صفحهٔ «تماس» به پشتیبانی خبر دهید."
QUEUE = "سرویسِ ساخت موقتاً در دسترس نیست و درخواست شما اجرا نشد. چند دقیقهٔ دیگر دوباره امتحان کنید."
WAITING = "دستگاه پردازش هنوز آماده نیست؛ کار شما در صف می‌ماند و بعد از آماده‌شدنِ دستگاه ساخته می‌شود."
NOT_READY = "این ابزار روی سرویس هنوز آماده نیست. اگر لازمش دارید، از صفحهٔ «تماس» به پشتیبانی خبر دهید."
UNREACHABLE = "دستگاه پردازش الان در دسترس نیست یا پاسخ نداد. کمی بعد دوباره امتحان کنید."
TOO_HEAVY = "این کار برای دستگاه پردازش سنگین بود. دوباره امتحان کنید؛ اگر نشد، اندازه یا مدتِ کوتاه‌تری انتخاب کنید."
NO_SPACE = "سرویس موقتاً جای خالی ندارد. کمی بعد دوباره امتحان کنید."
BAD_IMAGE = "عکس خوانده نشد. عکسِ دیگری (JPG یا PNG) بفرستید و دوباره امتحان کنید."
BAD_MEDIA = "فایلِ ویدیو یا صدا پردازش نشد. فایلِ دیگری (مثلاً ویدیوی معمولیِ MP4) بفرستید و دوباره امتحان کنید."
BAD_ANSWER = "هوش مصنوعی پاسخِ درستی نداد. یک بارِ دیگر امتحان کنید."
AI_DOWN = "سرویسِ هوش مصنوعی الان در دسترس نیست. کمی بعد دوباره امتحان کنید؛ اگر باز هم نشد، از صفحهٔ «تماس» به پشتیبانی خبر دهید."
PUBLISH = "انتشار انجام نشد. توکن و حساب را در «اتصال شبکه‌ها» بررسی کنید یا فایل را دانلود و خودتان منتشر کنید."

#: (نوع، جمله) — ترتیب مهم است؛ اولین تطبیق برنده است
_KINDS: tuple[tuple[re.Pattern, str], ...] = tuple((re.compile(p, re.I), text) for p, text in (
    (r"redis|celery|کارگر صف|صف پردازش|broker|start\.bat و|doctor\.bat", QUEUE),
    (r"اعتبار.{0,60}تمام شده|۴۰۲|payment required|insufficient.quota", AI_DOWN),
    (r"no space left|disk full|insufficient storage", NO_SPACE),
    (r"out of memory|\bcuda\b|\boom\b|\bvram\b|حافظهٔ کارتِ گرافیک", TOO_HEAVY),
    (r"novinhub|نوین‌هاب|n8n|webhook", PUBLISH),
    (r"cannot identify image|unidentifiedimage|image file is truncated", BAD_IMAGE),
    (r"ثبت نیست|ثبت.?شده.?ای با قابلیت|نصب نیست|آماده ندارد|value not in list", NOT_READY),
    (r"در صف می.?مان|همان‌جا ادامه", WAITING),
    (r"_api_key|_api_base_url|api\).{0,20}تنظیم نشده", AI_DOWN),
    (r"not reachable|connection ?(refused|error|reset)|timed? ?out|timeout|urlopen|max retries|remote end closed"
     r"|bad gateway|\b50[234]\b|آنلاین نیست|روشن نیست|خاموش است", UNREACHABLE),
    (r"update\.bat|start\.bat|setup[-\w]*\.bat|\brvm\b|licen[cs]e|checkpoint|safetensors|value not in list|not installed"
     r"|no module named|pip install|manage\.py|\.env|در ادمین", NOT_READY),
    (r"ffmpeg|ffprobe|moov atom|invalid data found|codec", BAD_MEDIA),
    (r"json|malformed|ollama|missing/invalid keys", BAD_ANSWER),
))

#: نشانه‌های قطعیِ «برای برنامه‌نویس نوشته شده»
_DEV = re.compile(
    r"\.bat\b|\.env\b|\.py\b|redis|celery|traceback|manage\.py|pip install|\brvm\b|comfyui|ollama|errno|winerror"
    r"|\b\w+(Error|Exception)\b|(?-i:\b[A-Z][A-Z0-9]*_[A-Z0-9_]+\b)|/(root|var|opt|home)/|\b[A-Z]:\\", re.I)
#: جمله‌ای که به صاحبِ برنامه می‌گوید با رایانهٔ خودش چه کند («آن کامپیوتر را روشن کنید»). مشتریِ سایت چنین رایانه‌ای ندارد.
#: (۱۴۰۵/۱۰/۰۹: صفحهٔ «صدا» و «بانکِ ایده» همین را به مشتریِ تازه نشان می‌دادند)
_OWNER = re.compile(r"کامپیوترِ? ?گرافیک|کامپیوتر را (?:دوباره )?روشن|هیچ سروری? ثبت نشده|سرورِ? پردازشی ثبت نشده|\bgit pull\b")
#: نشانیِ سایت و دامنه در پیام (مثلِ «مثل https://example.ir بنویسید») واژهٔ فنی حساب نمی‌شود
_ADDRESS = re.compile(r"https?://\S*|\b[a-z0-9-]+(?:\.[a-z0-9-]+)*\.(?:ir|com|net|org|app|io)\b", re.I)
#: نامِ فیلدِ برنامه در آغازِ پیام: «public_base_url»: …
_FIELD = re.compile(r"^\s*«?[a-z]+(?:_[a-z0-9]+)+»?\s*:\s*")
#: واژه‌های لاتینی که برای مشتری آشنا هستند
_KNOWN_WORDS = {"mp4", "mov", "webm", "mp3", "wav", "png", "jpg", "jpeg", "webp", "svg", "gif", "pdf", "zip", "srt",
                "nmarketing", "instagram", "telegram", "linkedin", "whatsapp", "qr", "sms", "glb", "usdz", "fbx", "obj", "blender"}
_PY_PREFIX = re.compile(r"^\s*(?:[A-Za-z_]\w*\.)*[A-Za-z_]\w*(?:Error|Exception|Exit|Timeout)\s*:\s*")
_FA = re.compile(r"[\u0600-\u06ff]")


def has_developer_words(text: str) -> bool:
    """آیا متن نشانهٔ قطعیِ پیامِ برنامه‌نویس یا صاحبِ برنامه دارد (فایلِ اجرایی، نامِ متغیر، مسیر، نامِ خطا، «کامپیوتر را روشن کنید»)؟"""
    return bool(_DEV.search(text or "") or _OWNER.search(text or ""))


def is_technical(text: str) -> bool:
    """آیا این متنِ خطا برای مشتری نامناسب است: بی‌فارسی، پر از واژهٔ لاتین، یا دارای نشانهٔ برنامه‌نویس."""
    if not _FA.search(text) or has_developer_words(text):
        return True
    foreign = [w for w in re.findall(r"[A-Za-z]{2,}", _ADDRESS.sub(" ", text)) if w.lower() not in _KNOWN_WORDS]
    return len(foreign) >= 3


def friendly(raw) -> str:
    """متنِ خطا را برای مشتری آماده می‌کند: فارسیِ تمیز همان می‌ماند، وگرنه جملهٔ مناسبِ نوعِ خطا."""
    text = str(raw or "").strip()
    if not text or re.fullmatch(r"[a-z0-9_]+", text):      # خالی یا کدِ ماشینی که پنل می‌خواند
        return text
    body = _PY_PREFIX.sub("", text).strip()
    if body and not is_technical(body):
        return body
    for pattern, sentence in _KINDS:
        if pattern.search(text):
            return sentence
    return GENERIC


def scrub(data):
    """رونوشتی از پاسخِ API که در آن متن‌های فنیِ خطا برای مشتری به فارسیِ ساده برگشته‌اند.

    کلیدهای «error/last_error» همیشه نگاشت می‌شوند؛ «message/note/reason/detail/why» فقط وقتی نشانهٔ قطعیِ
    برنامه‌نویس دارند (از پیام‌های معمولِ اعتبارسنجی فقط نامِ فیلدِ برنامه در آغازِ جمله برداشته می‌شود). ردیفِ دارای «line» خطای کدِ خودِ کاربر است.
    """
    if isinstance(data, dict):
        out = {}
        for key, value in data.items():
            if isinstance(value, str) and "line" not in data:
                if key in ("error", "last_error", "ai_error"):
                    value = friendly(value)
                elif key in ("message", "note", "reason", "detail", "why"):
                    value = friendly(value) if has_developer_words(value) else _FIELD.sub("", value)
            else:
                value = scrub(value)
            out[key] = value
        return out
    if isinstance(data, (list, tuple)):
        return [scrub(item) for item in data]
    return data


def is_customer(request) -> bool:
    """True برای کاربرِ واردشده‌ای که کارمند نیست؛ عامل‌های پردازش (بی‌کاربر) دست نمی‌خورند."""
    user = getattr(request, "user", None)
    return bool(user and user.is_authenticated and not user.is_staff)
