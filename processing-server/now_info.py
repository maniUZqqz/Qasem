# -*- coding: utf-8 -*-
"""now_info.py — منطقِ خالصِ صفحهٔ «الان چه کاری انجام می‌شود» روی سرورِ پردازش (عاملِ NM ۲٫۴۵).

این فایل هیچ اثرِ جانبی ندارد (نه شبکه، نه فرایند، نه فایل) تا روی لینوکس هم آزموده شود:
  - توضیحِ فارسیِ هر نوع کار (kind) و هر برنامهٔ در حالِ اجرا (خطِ فرمان ⇒ «این چیست و برای چه»)؛
  - شناختنِ اتصال‌های راه‌دور از فهرستِ فرایندها، اتصال‌های TCP و رخدادهای OpenSSH
    (تونلِ پیوندِ NM، نشستِ SSH، RustDesk، Remote Desktop، جریان‌های رله/پراکسی)؛
  - پوشاندنِ رازها (توکن، رمز، کلید) در هر متنی که به صفحه می‌رود؛
  - تخمینِ زمانِ باقی‌مانده از شیبِ پیشرفت؛ عددِ فارسی؛
  - «چرا کند است؟»: تشخیصِ سریع از روی عکسِ لحظه‌ایِ وضعیت.
ورودی/خروجیِ همه dict/list ِ ساده است؛ now_page.py جمع‌آوری می‌کند و این‌جا معنا می‌دهد.
"""
import os
import re
import time

#: الگوی اختیاریِ خطِ فرمانِ تونل‌های برگشتیِ «ابزارِ راه‌دورِ جدا از NM» (متغیرِ محیطی؛ پیش‌فرض خالی = همهٔ تونل‌های -R پیوندِ NM‌اند)
OTHER_TUNNEL_RX = os.environ.get("NM_NOW_OTHER_TUNNEL_RX") or ""

_FA_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")


def fa(value):
    """عدد یا متن را با رقم‌های فارسی برمی‌گرداند.

    ورودی: هر مقدار؛ خروجی: str.
    """
    return str(value).translate(_FA_DIGITS)


def fa_size(n):
    """اندازهٔ بایت را فارسی و خوانا می‌کند (مثلاً «۱٫۲ گیگابایت»).

    ورودی: n (بایت یا None)؛ خروجی: str («؟» برای نامعلوم).
    """
    if n is None:
        return "؟"
    n = float(n)
    for unit, size in (("گیگابایت", 2 ** 30), ("مگابایت", 2 ** 20), ("کیلوبایت", 2 ** 10)):
        if n >= size:
            return fa(("%.1f" % (n / size)).replace(".", "٫").replace("٫0", "")) + " " + unit
    return fa(int(n)) + " بایت"


def tehran_clock(epoch):
    """ساعتِ تهران («۱۱:۵۹») از روی epoch؛ به ساعت و منطقهٔ زمانیِ خودِ کامپیوتر کاری ندارد.

    ورودی: epoch (ثانیه)؛ خروجی: str.
    """
    return fa(time.strftime("%H:%M", time.gmtime(float(epoch) + 12600)))


def link_text(net_ok, since=None, unsent=0, now=None):
    """وقتی راهِ سایت بسته است: عیب از اینترنتِ همین کامپیوتر است یا از سایت، از کِی، و سرِ کارهای تمام‌شده چه می‌آید.

    ورودی: net_ok (True=اینترنت کار می‌کند، False=قطع، None=معلوم نیست)، since (epoch ِ شروعِ قطعی)، unsent (نتیجهٔ منتظرِ ارسال)، now.
    خروجی: str (یک یا دو جمله).
    """
    what = {True: "اینترنت وصل است، ولی سرورِ سایت جواب نمی‌دهد", False: "اینترنتِ این کامپیوتر قطع است"}.get(
        net_ok, "سرورِ سایت جواب نداد (اینترنت یا خاموشیِ سایت)")
    if since:
        gone = max(0, (now or time.time()) - float(since))
        what += "؛ از ساعتِ %s%s" % (tehran_clock(since), (" (%s)" % fa_duration(gone)) if gone >= 60 else "")
    if unsent:
        what += ". %s کارِ تمام‌شده همین‌جا مانده و با وصل شدن خودش فرستاده می‌شود" % fa(unsent)
    return what + "."


def fa_duration(seconds):
    """مدت را فارسی می‌کند («۳ ساعت و ۱۲ دقیقه»، «۴۵ ثانیه»).

    ورودی: seconds (عدد یا None)؛ خروجی: str («» برای نامعلوم).
    """
    if seconds is None or seconds < 0:
        return ""
    s = int(seconds)
    if s < 60:
        return fa(s) + " ثانیه"
    m = s // 60
    if m < 60:
        return fa(m) + " دقیقه"
    h, m = divmod(m, 60)
    if h < 48:
        return fa(h) + " ساعت" + ((" و " + fa(m) + " دقیقه") if m else "")
    return fa(h // 24) + " روز"


# ───────────────────────────── پوشاندنِ رازها

_SECRET_PATTERNS = [
    (re.compile(r"(?i)(authorization:\s*(?:node|bearer|basic|token)\s+)\S+"), r"\1***"),
    (re.compile(r"(?i)((?:token|password|passwd|pwd|secret|api[_-]?key|key|pass)[\"']?\s*[=:]\s*[\"']?)[^\s\"'&,;]+"), r"\1***"),
    (re.compile(r"(?i)(--(?:token|password|secret|api-key|key)[ =])\S+"), r"\1***"),
    (re.compile(r"(https?://)[^/\s:@]+:[^/\s@]+@"), r"\1***:***@"),
    (re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?(-----END [A-Z ]*PRIVATE KEY-----|$)", re.S), "[کلیدِ خصوصی پنهان شد]"),
    (re.compile(r"(?i)(-EncodedCommand\s+)\S+"), r"\1[دستورِ رمزگذاری‌شده]"),
    (re.compile(r"\b[A-Za-z0-9_\-]{40,}\b"), "***"),
]


def mask(text, limit=240):
    """رازها (توکن، رمز، کلیدِ خصوصی، رمزِ درونِ نشانی، رشته‌های بلندِ شبیهِ توکن) را با *** می‌پوشاند و متن را کوتاه می‌کند.

    ورودی: text (هر مقدار)، limit (حداکثر نویسه)؛ خروجی: str.
    """
    if text is None:
        return ""
    s = str(text)
    for rx, repl in _SECRET_PATTERNS:
        s = rx.sub(repl, s)
    s = re.sub(r"\s+", " ", s).strip()
    return s if len(s) <= limit else s[:limit - 1] + "…"


def short_fp(fp):
    """اثرِ انگشتِ کلید (SHA256:xxxx) را کوتاه نشان می‌دهد تا قابلِ شناختن باشد ولی کامل پخش نشود.

    ورودی: fp؛ خروجی: str.
    """
    fp = str(fp or "")
    if fp.startswith("SHA256:") and len(fp) > 17:
        return fp[:17] + "…"
    return fp[:20]


# ───────────────────────────── نوعِ کار ⇒ معنا

KIND_FA = {
    "motion.render": "رندرِ ویدیوی موشن", "photo.edit": "ویرایشِ عکس", "photo.analyze": "تحلیلِ عکس", "video.edit": "تدوینِ ویدیو",
    "edit.render": "رندرِ نهاییِ ویدیو", "edit.track": "ردیابی در ویدیو", "edit.matte": "حذفِ پس‌زمینهٔ ویدیو",
    "voice.tts": "ساختِ گفتار", "voice.asr": "تبدیلِ گفتار به متن", "voice.clone": "ساختِ صدای کلون‌شده",
    "voice.sfx": "صدای محیط و افکت", "voice.music": "موسیقیِ زمینه", "comfy.graph": "تولیدِ تصویر یا ویدیو (ComfyUI)",
    "comfy.profile": "تولیدِ تصویر یا ویدیو (پروفایل)", "ollama.chat": "گفتگوی هوشمند", "ollama.generate": "نوشتنِ متنِ هوشمند",
    "ollama.vision": "تحلیلِ تصویرِ هوشمند", "photo.matting": "جداسازیِ پس‌زمینهٔ عکس", "ollama.pull": "دانلودِ مدلِ هوشِ مصنوعی",
    "node.models": "دانلودِ مدل‌ها", "node.update": "به‌روزرسانیِ برنامهٔ سرورِ پردازش", "node.bench": "آزمونِ سرعتِ مدل",
    "echo": "آزمونِ اتصال", "ig.scrape": "خواندنِ اینستاگرام (ترندها)", "ig.health": "بررسیِ ابزارِ اینستاگرام",
    "crawl.run": "مشتری‌یاب: خواندنِ سایت‌ها", "crawl.render": "مشتری‌یاب: رندرِ سایت", "brandchar.render": "تصویرِ شخصیتِ برند",
    "up3d.render": "ویدیوی سه‌بعدی", "selftest.gpu": "آزمونِ خودکار: کارتِ گرافیک", "selftest.ffmpeg": "آزمونِ خودکار: تدوینِ ویدیو",
    "multiangle.virtual": "چندزاویه: زاویه‌های مجازی", "multiangle.move": "چندزاویه: حرکتِ دوربین",
}
KIND_PREFIX_FA = {
    "comfy": "تولیدِ تصویر یا ویدیو", "photo": "ویرایشِ عکس", "video": "تدوینِ ویدیو", "voice": "کارِ صدا", "ollama": "هوشِ مصنوعیِ متن",
    "edit": "ویرایشگرِ ویدیو", "node": "کارِ خودِ سرورِ پردازش", "up3d": "ویدیوی سه‌بعدی", "ig": "اینستاگرام", "crawl": "مشتری‌یاب",
    "motion": "ویدیوی موشن", "multiangle": "چندزاویه", "selftest": "آزمونِ خودکار", "asr": "تبدیلِ گفتار به متن",
    "music": "موسیقیِ زمینه", "sfx": "صدای محیط", "brandchar": "تصویرِ شخصیتِ برند",
}
#: کدام سرویسِ محلی کارِ این نوع را انجام می‌دهد (برای «کدام برنامه VRAM را گرفته»)
KIND_SERVICE = {"comfy": "comfyui", "ollama": "ollama", "voice": "voice", "photo": "photo", "video": "video", "edit": "video",
                "brandchar": "comfyui", "motion": "blender", "up3d": "blender"}


def kind_fa(kind):
    """نامِ فارسیِ نوعِ کار؛ نوعِ ناشناخته هرگز انگلیسیِ خام نمی‌شود.

    ورودی: kind؛ خروجی: str.
    """
    kind = str(kind or "")
    if kind in KIND_FA:
        return KIND_FA[kind]
    return KIND_PREFIX_FA.get(kind.split(".", 1)[0], "کارِ سرورِ پردازش")


def comfy_fa(payload):
    """کارِ ComfyUI دقیقاً چه می‌سازد؟ «قابِ اولِ ویدیو» عکس است ولی کارِ ویدیوست؛ «تولیدِ تصویر» نوشتنش مالک را گمراه کرد (۱۴۰۵/۱۰/۰۷).

    ورودی: payload ِ کار (graph)؛ خروجی: نامِ فارسی، یا «» وقتی گراف خوانده نشد. همین تابع در backend/apps/compute/queue.py هم هست؛ هر دو را با هم عوض کن."""
    graph = (payload or {}).get("graph") if isinstance(payload, dict) else None
    nodes = [n for n in graph.values() if isinstance(n, dict)] if isinstance(graph, dict) else []
    if not nodes:
        return ""
    names = [str((n.get("inputs") or {}).get("filename_prefix") or "") for n in nodes]
    prefix = next((x for x in names if x), "")
    number = re.search(r"(?:scene|segment|plate)_(\d+)", prefix)
    scene = " صحنهٔ " + number.group(1).translate(str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")) if number else ""
    if any("Wan" in str(n.get("class_type") or "") for n in nodes):
        return "ساختِ ویدیو:" + scene if scene else "ساختِ ویدیو"
    if "/anchors/" in prefix or "/plate_" in prefix:
        return "ساختِ ویدیو: قابِ اولِ" + (scene or " صحنه")
    return "ساختِ عکس"


def job_fa(kind, payload=None):
    """نامِ فارسیِ یک کارِ مشخص: مثلِ kind_fa، ولی کارِ ComfyUI می‌گوید ویدیو می‌سازد یا عکس."""
    return (comfy_fa(payload) if str(kind or "").startswith("comfy.") else "") or kind_fa(kind)


def kind_service(kind):
    """کلیدِ سرویسی که این نوع کار رویش اجرا می‌شود (comfyui، ollama، …) یا «».

    ورودی: kind؛ خروجی: str.
    """
    return KIND_SERVICE.get(str(kind or "").split(".", 1)[0], "")


def local_purpose(kind, payload):
    """وقتی سایت در دسترس نیست، از روی خودِ کار یک «برای چه» ی کوتاه می‌سازد (عنوان، مدل، اولِ متن)؛ هرگز کلِ ورودی را نشان نمی‌دهد.

    ورودی: kind، payload (dict)؛ خروجی: str.
    """
    p = payload if isinstance(payload, dict) else {}
    bits = []
    for key, label in (("title", "عنوان"), ("model", "مدل"), ("tag", "مدل"), ("engine", "موتور"), ("profile", "پروفایل")):
        v = p.get(key)
        if isinstance(v, (str, int)) and not isinstance(v, bool) and str(v).strip():
            bits.append("%s: %s" % (label, mask(v, 60)))
    if isinstance(p.get("text"), str) and str(kind).startswith("voice."):
        bits.append("متن: «%s»" % mask(p["text"], 60))
    if isinstance(p.get("prompt"), str) and p["prompt"].strip():
        bits.append("درخواست: «%s»" % mask(p["prompt"].strip().splitlines()[0], 60))
    return " — ".join(bits[:3])


def eta_seconds(history, now=None):
    """زمانِ باقی‌مانده از شیبِ پیشرفت (فقط نمونه‌های ۱۰ دقیقهٔ آخر). کمتر از دو نمونه یا شیبِ صفر ⇒ None.

    ورودی: history = [(زمان، کسرِ ۰..۱)، …]، now؛ خروجی: ثانیه یا None.
    """
    now = now or time.time()
    pts = [(t, f) for t, f in (history or []) if f is not None and now - t <= 600]
    if len(pts) < 2:
        return None
    (t0, f0), (t1, f1) = pts[0], pts[-1]
    if f1 <= f0 or t1 <= t0 or f1 >= 1:
        return None
    rate = (f1 - f0) / (t1 - t0)
    return max(0.0, (1.0 - f1) / rate)


# ───────────────────────────── برنامه‌ها ⇒ معنا

#: (الگو روی خطِ فرمان، عنوان، چرا). اولی که بخورد برنده است. None یعنی توضیح از خودِ خطِ فرمان ساخته می‌شود.
PROC_RULES = [
    (r"[\\/]agent\.py", "برنامهٔ سرورِ پردازشِ NM", "کارهای سایت (تصویر، ویدیو، صدا، متن) را از صف می‌گیرد و همین‌جا انجام می‌دهد؛ همین صفحه را هم او نشان می‌دهد"),
    (r"node_helper\.py", "دستیارِ مدیریتیِ NM", "با دسترسیِ سیستم اتصال‌های راه‌دور را می‌خواند و کنترل‌های این صفحه را (با تأیید) اجرا می‌کند"),
    (r"ComfyUI.*main\.py|main\.py.*--windows-standalone|comfyui", "ComfyUI (تولیدِ تصویر و ویدیو)", "کارهای تصویر/ویدیوی سایت را می‌سازد؛ وقتی کاری نیست بیکار می‌ماند"),
    (r"ollama(\.exe)?\"?\s+(serve|runner)|ollama_llama_server|ollama\.exe|ollama app", "Ollama (هوشِ مصنوعیِ متن)", "برای نوشتنِ متن، کپشن، پاسخ به مشتری و تحلیلِ تصویر"),
    (r"download_models\.py.*--only\s+(\S+)", None, "download_models"),
    (r"download_models\.py", "دانلودِ مدل‌های NM", "مدل‌هایی که قابلیت‌های روشنِ پنل لازم دارند؛ نیمه‌کاره‌ها ادامه پیدا می‌کنند"),
    (r"pget\.py", None, "pget"),
    (r"pip(\.exe)?\"?\s+install|-m\s+pip\s+install", None, "pip"),
    (r"moss|MOSS", "موتورِ گفتارِ MOSS", "خواندنِ متن با صدای طبیعی (استودیوی صدا)"),
    (r"acestep|ACE-Step", "موتورِ موسیقیِ ACE-Step", "ساختِ موسیقیِ زمینه"),
    (r"voice[_-]?gateway|PersianAiKit.*Voice", "سرویسِ صدای NM", "گفتار، کلونِ صدا و تبدیلِ گفتار به متن"),
    (r"asr_worker\.py|faster[-_]whisper", "تبدیلِ گفتار به متن", "زیرنویس و تشخیصِ گفتار"),
    (r"blender\.exe|blender\s", "Blender (رندرِ سه‌بعدی)", "ویدیوی موشن و سه‌بعدیِ محصول"),
    (r"ffmpeg(\.exe)?", "ffmpeg (ساختنِ ویدیو)", "سرهم کردن و فشرده‌سازیِ ویدیو و صدا"),
    (r"chrome-headless-shell|headless", "مرورگرِ بی‌سر", "رندرِ ویدیوی موشن یا خواندنِ سایت‌ها"),
    (r"abagram.*app\.py|app\.py.*abagram", "ابزارِ اینستاگرامِ NM", "خواندنِ ترندهای اینستاگرام برای ایده‌دادن"),
    (r"instai", "InstAI (استودیوی مالک)", "برنامهٔ جدای استودیو کنارِ NM"),
    (r"ssh(\.exe)?\"?\s.*\s-R\s|ssh(\.exe)?\"?\s.*\s-R\d", "تونلِ پیوندِ مدیریت (SSH معکوس)", "راهِ امنِ دسترسیِ پشتیبانیِ NM به این کامپیوتر از سرورِ سایت"),
    (r"sshd(\.exe)?\"?\s+-z|sshd(\.exe)?\"?\s+-R", "نشستِ SSH", "یک نفر (یا ابزارِ پشتیبانی) با SSH وصل است"),
    (r"sshd(\.exe)?\"?$|OpenSSH[\\/]sshd", "سرورِ SSH ویندوز", "پذیرشِ اتصالِ SSH (معمولاً فقط از راهِ تونلِ پیوند)"),
    (r"rustdesk(\.exe)?\"?\s+--cm", "RustDesk: نشستِ فعال", "یک نفر الان با RustDesk صفحهٔ این کامپیوتر را می‌بیند/کنترل می‌کند"),
    (r"rustdesk", "RustDesk (کنترلِ راه‌دور)", "آماده برای اتصالِ کنترلِ راه‌دور"),
    (r"gitea\.exe", "Gitea (گیتِ محلی)", "پشتیبانِ کدِ پروژه‌ها"),
    (r"pull-vps-backups\.ps1|backup-pull\.ps1|bigpull\.py", "پشتیبان‌گیری از سرورِ سایت", "کپی و وارسیِ پشتیبان‌ها روی این کامپیوتر"),
    (r"autopilot\.ps1", "خودگردانِ کارهای طولانی (Autopilot)", "کارهای طولانیِ این کامپیوتر را بعد از قطعِ برق/ری‌استارت ادامه می‌دهد"),
    (r"vmmemWSL|vmmem|wslhost\.exe", "لینوکسِ درونِ ویندوز (WSL)", "سرورِ جایگزینِ سایت یا ابزارهای لینوکسی"),
]


def _first_url(cmd):
    """اولین نشانیِ http در خطِ فرمان.

    ورودی: cmd؛ خروجی: str.
    """
    m = re.search(r"https?://\S+", cmd or "")
    return m.group(0).strip("\"'") if m else ""


FILE_FA = [(r"gemma", "مدلِ متنیِ gemma"), (r"qwen", "مدلِ متنیِ qwen"), (r"llama", "مدلِ متنیِ llama"), (r"TripoSR", "مدلِ سه‌بعدیِ TripoSR"),
           (r"Hunyuan3D", "مدلِ سه‌بعدیِ Hunyuan3D"), (r"isnet|birefnet|rmbg", "مدلِ جداسازیِ پس‌زمینه"), (r"moss", "مدلِ گفتارِ MOSS"),
           (r"acestep|ace-step", "مدلِ موسیقیِ ACE-Step"), (r"torch", "کتابخانهٔ PyTorch"), (r"nomic", "مدلِ جست‌وجوی متن"),
           (r"flux", "مدلِ تصویرِ FLUX"), (r"sdxl|stable-diffusion", "مدلِ تصویرِ Stable Diffusion"), (r"wan", "مدلِ ویدیوی Wan"),
           (r"whisper", "مدلِ تبدیلِ گفتار به متن (Whisper)"), (r"blender", "نرم‌افزارِ Blender")]


def what_file(name):
    """از نامِ فایل/نشانی حدس می‌زند چه مدلی است (فارسی) یا «».

    ورودی: name؛ خروجی: str.
    """
    for rx, label in FILE_FA:
        if re.search(rx, name or "", re.I):
            return label
    return ""


def explain_process(cmd, name=""):
    """یک فرایند را معنا می‌کند: (عنوان، چرا) یا None اگر چیزِ شناخته‌شده‌ای نیست.

    ورودی: cmd (خطِ فرمان؛ ممکن است خالی باشد وقتی دسترسی نیست)، name (نامِ exe)؛ خروجی: tuple | None.
    """
    text = (cmd or "") or (name or "")
    for rx, title, why in PROC_RULES:
        m = re.search(rx, text, re.I)
        if not m:
            continue
        if title is None and why == "download_models":
            return ("دانلود/نصبِ بستهٔ «%s» (ابزارِ NM)" % mask(m.group(1), 40), "پیش‌نیازِ کارهای سایت؛ نیمه‌کاره‌ها ادامه پیدا می‌کنند")
        if title is None and why == "pget":
            url = _first_url(cmd)
            fn = url.rstrip("/").split("/")[-1].split("?")[0]
            return ("دانلودِ " + (what_file(url) or mask(fn, 60) or "فایل"), "فایل: " + mask(fn, 80))
        if title is None and why == "pip":
            v = re.search(r"venvs[\\/]([\w.-]+)", cmd or "", re.I) or re.search(r"([\w.-]+)[\\/]venv[\\/]", cmd or "", re.I)
            pk = re.findall(r"\s([A-Za-z][\w.-]*==[\w.+-]+)", cmd or "")
            return ("نصبِ کتابخانه‌های پایتون" + (" برای «%s»" % v.group(1) if v else ""), "، ".join(pk[:4]) or "پیش‌نیازِ یک ابزار")
        return (title, why)
    return None


def classify_processes(procs, gpu_apps=None, started_by_node=None):
    """فهرستِ فرایندها را به «برنامه‌های شناخته‌شده با توضیح» تبدیل می‌کند (تکراری‌های پدر/فرزند یکی می‌شوند).

    ورودی: procs = [{pid, ppid, name, cmd, start, mem, user}]، gpu_apps = [{pid, mem}]، started_by_node = مجموعهٔ pid ها؛
    خروجی: [{pid, title, why, exe, start, mem, gpu_mem, by_node, user}].
    """
    gmem = {a.get("pid"): a.get("mem") for a in (gpu_apps or [])}
    mine = set(started_by_node or ())
    rows, seen = [], set()
    for p in procs or []:
        got = explain_process(p.get("cmd") or "", p.get("name") or "")
        if not got:
            if p.get("pid") in gmem:          # هر چیزی که حافظهٔ کارتِ گرافیک گرفته دیده شود، حتی ناشناخته
                got = ("برنامهٔ دیگر: %s" % mask(p.get("name") or "?", 40), "از کارتِ گرافیک استفاده می‌کند؛ NM آن را اجرا نکرده")
            else:
                continue
        title, why = got
        key = (title, why, p.get("pid") in mine)
        if key in seen and p.get("pid") not in gmem:
            continue
        seen.add(key)
        rows.append({"pid": p.get("pid"), "title": title, "why": why, "exe": mask(p.get("name") or "", 40), "start": p.get("start"),
                     "mem": p.get("mem"), "gpu_mem": gmem.get(p.get("pid")), "by_node": p.get("pid") in mine,
                     "user": mask(p.get("user") or "", 40), "cmd": mask(p.get("cmd") or "", 160)})
    return rows


def descendants(procs, root_pid):
    """همهٔ نوادگانِ یک فرایند (برنامه‌هایی که عاملِ NM اجرا کرده) از روی ppid.

    ورودی: procs، root_pid؛ خروجی: set ِ pid.
    """
    kids = {}
    for p in procs or []:
        kids.setdefault(p.get("ppid"), []).append(p.get("pid"))
    out, stack = set(), [root_pid]
    while stack:
        for c in kids.get(stack.pop(), []):
            if c not in out and c != root_pid:
                out.add(c)
                stack.append(c)
    return out


# ───────────────────────────── اتصال‌های راه‌دور

#: درگاه‌های ورودیِ شناخته‌شده ⇒ (نوع، عنوان)
INBOUND_PORTS = {22: ("ssh", "SSH"), 3389: ("rdp", "Remote Desktop ویندوز"), 5900: ("vnc", "VNC"), 5938: ("teamviewer", "TeamViewer"),
                 21115: ("rustdesk", "RustDesk"), 21116: ("rustdesk", "RustDesk"), 21118: ("rustdesk", "RustDesk"), 8799: ("page", "همین صفحه")}
#: درگاه‌هایی که «بستنِ موقتِ دسترسی» در دیوارِ آتش می‌بندد (تونلِ پیوند از راهِ 127.0.0.1 است و بسته نمی‌شود)
BLOCK_PORTS = (22, 3389, 5900, 5938, 21115, 21116, 21117, 21118, 21119)
LOOPBACK = ("127.0.0.1", "::1", "0:0:0:0:0:0:0:1")


def _ssh_args(cmd):
    """از خطِ فرمانِ ssh: مقصد، پورت‌های -R/-L/-D، کلید و کاربر را بیرون می‌کشد.

    ورودی: cmd؛ خروجی: dict.
    """
    toks = re.findall(r'"[^"]*"|\S+', cmd or "")
    toks = [t.strip('"') for t in toks]
    out = {"R": [], "L": [], "D": [], "key": "", "dest": "", "port": ""}
    i = 1
    while i < len(toks):
        t = toks[i]
        if t in ("-R", "-L", "-D", "-i", "-p", "-o", "-l", "-F", "-J", "-b", "-c", "-m", "-E", "-S", "-W", "-w", "-e", "-Q", "-O"):
            val = toks[i + 1] if i + 1 < len(toks) else ""
            if t in ("-R", "-L", "-D"):
                out[t[1]].append(val)
            elif t == "-i":
                out["key"] = val.replace("\\", "/").split("/")[-1]
            elif t == "-p":
                out["port"] = val
            i += 2
            continue
        m = re.match(r"-([RLD])(\S+)$", t)
        if m:
            out[m.group(1)].append(m.group(2))
        elif not t.startswith("-") and not out["dest"]:
            out["dest"] = t
        i += 1
    if "@" in out["dest"]:
        user, host = out["dest"].rsplit("@", 1)
        out["user"], out["host"] = user, host
    else:
        out["user"], out["host"] = "", out["dest"]
    return out


def _forward_ports(specs):
    """از مشخصهٔ -R (مثلاً 22302:127.0.0.1:22) پورتِ سمتِ سرور و مقصدِ محلی را می‌سازد.

    ورودی: specs (list)؛ خروجی: [str].
    """
    out = []
    for s in specs:
        parts = s.split(":")
        if len(parts) >= 3:
            out.append("%s ⇐ %s" % (fa(parts[-3]), fa(parts[-1])))
        elif parts:
            out.append(fa(parts[0]))
    return out


def remote_items(snap, site_host="", relay_hosts=(), link_tasks=None):
    """همهٔ اتصال‌های راه‌دورِ همین حالا را با معنیِ فارسی می‌سازد.

    ورودی: snap = {procs, conns, ssh_events, keys}؛ site_host = میزبانِ سایتِ NM (برای شناختنِ جریانِ رله/پراکسی)؛
           relay_hosts = میزبان‌های دیگرِ رله؛ link_tasks = وضعِ کارهای زمان‌بندی‌شدهٔ تونل.
    خروجی: [{id, kind, title, meaning, from, user, key, since, command, active, can_disconnect, pid}].
    """
    procs = snap.get("procs") or []
    conns = snap.get("conns") or []
    byid = {p.get("pid"): p for p in procs}
    items = []
    local_tunnel_ports = set()          # پورت‌های محلیِ اتصال‌هایی که تونل به sshd ِ همین کامپیوتر زده
    tunnel_pids = set()
    for p in procs:
        cmd = p.get("cmd") or ""
        nm = (p.get("name") or "").lower()
        if nm.startswith("ssh") and not nm.startswith("sshd") and re.search(r"\s-R\s?\S", cmd):
            a = _ssh_args(cmd)
            tunnel_pids.add(p.get("pid"))
            # تونلِ ابزارِ راه‌دورِ جدا از NM (اگر مالک الگویش را در NM_NOW_OTHER_TUNNEL_RX داده باشد)؛ NM نامِ آن ابزار را در کد نمی‌آورد
            remote_d = bool(OTHER_TUNNEL_RX and re.search(OTHER_TUNNEL_RX, cmd, re.I))
            items.append({
                "id": "tunnel:%s" % p.get("pid"), "kind": "tunnel", "pid": p.get("pid"),
                "title": "تونلِ دسترسیِ راه‌دورِ جدا از NM (ابزارِ مدیر)" if remote_d else "تونلِ پیوندِ NM با سرورِ سایت",
                "meaning": ("این کامپیوتر خودش به %s وصل شده و راهی برگشتی باز کرده تا پشتیبانیِ NM بدونِ آی‌پیِ ثابت بتواند "
                            "با SSH به همین کامپیوتر برسد (پورت‌ها: %s). اگر قطع شود، پشتیبانی تا وصلِ دوباره به این کامپیوتر دسترسی ندارد."
                            % (mask(a["host"] or "?", 60), "، ".join(_forward_ports(a["R"])) or "؟")),
                "from": mask(a["host"], 60), "user": mask(a["user"], 40), "key": mask(a["key"], 60), "since": p.get("start"),
                "command": "", "active": True, "can_disconnect": True, "link": True})
    for c in conns:
        if c.get("pid") in tunnel_pids and c.get("ra") in LOOPBACK and str(c.get("rp")) == "22":
            local_tunnel_ports.add(int(c.get("lp") or 0))
    # نشست‌های SSH از روی رخدادهای OpenSSH: «پذیرفته شد» بدونِ «قطع شد» و هنوز اتصالش برقرار
    events = sorted(snap.get("ssh_events") or [], key=lambda e: e.get("t") or "")
    sessions = {}
    for e in events:
        k = (e.get("ip"), str(e.get("port")))
        if e.get("kind") == "accepted":
            sessions[k] = dict(e)
        elif e.get("kind") == "disconnected" and k in sessions:
            sessions[k]["ended"] = e.get("t")
    est22 = {(c.get("ra"), str(c.get("rp"))) for c in conns if str(c.get("lp")) == "22" and (c.get("state") or "").lower() == "established"}
    keys = snap.get("keys") or {}
    sess_procs = [p for p in procs if re.search(r"sshd(\.exe)?\"?\s+-R\b", p.get("cmd") or "", re.I)]
    shell_of = {}
    for p in procs:                      # فرمانِ هر نشست: فرزندانِ «sshd -z»
        par = byid.get(p.get("ppid")) or {}
        if re.search(r"sshd(\.exe)?\"?\s+-z\b", par.get("cmd") or "", re.I):
            shell_of.setdefault(par.get("ppid"), []).append(p)
    for (ip, port), s in sessions.items():
        active = (ip, port) in est22 and not s.get("ended")
        if not active:
            continue
        # از 127.0.0.1 = از راهِ تونل (پورتش در local_tunnel_ports هم هست، وقتی خطِ فرمانِ تونل دیده شود)
        via_link = ip in LOOPBACK
        frm = "از راهِ تونلِ پیوند (سرورِ سایت / پشتیبانیِ NM)" if ip in LOOPBACK else "مستقیم از %s" % mask(ip, 60)
        comment = keys.get(s.get("fp") or "", "")
        pid = None
        cmds = []
        st = s.get("t") or ""
        best = None
        for sp in sess_procs:            # نزدیک‌ترین «sshd -R» به زمانِ پذیرش = فرایندِ همین نشست (برای قطع کردن)
            if sp.get("start") and st:
                d = abs(_iso_s(sp.get("start")) - _iso_s(st))
                if d <= 8 and (best is None or d < best[0]):
                    best = (d, sp)
        if best:
            pid = best[1].get("pid")
            cmds = [mask(c.get("cmd") or c.get("name") or "", 120) for c in shell_of.get(pid, [])]
        items.append({
            "id": "ssh:%s:%s" % (ip, port), "kind": "ssh", "pid": pid,
            "title": "نشستِ SSH (کاربر «%s»)" % mask(s.get("user") or "?", 40),
            "meaning": "یک نفر یا یک ابزار با کلید به خطِ فرمانِ این کامپیوتر وصل است%s." % (
                "؛ چون از 127.0.0.1 آمده، از راهِ تونلِ پیوند رسیده" if via_link else ""),
            "from": frm, "user": mask(s.get("user") or "", 40),
            "key": ("کلیدِ «%s» " % mask(comment, 40) if comment else "") + short_fp(s.get("fp")),
            "since": s.get("t"), "command": " | ".join(cmds)[:240], "active": True, "can_disconnect": pid is not None})
    # RustDesk / Remote Desktop / ورودی‌های دیگر
    rd_cm = [p for p in procs if re.search(r"rustdesk(\.exe)?\"?\s+--cm", p.get("cmd") or "", re.I)]
    rd_pids = {p.get("pid") for p in procs if "rustdesk" in (p.get("name") or "").lower()}
    rd_peer = [c for c in conns if c.get("pid") in rd_pids and (c.get("state") or "").lower() == "established" and c.get("ra") not in LOOPBACK]
    if rd_cm:
        p = rd_cm[0]
        items.append({"id": "rustdesk:%s" % p.get("pid"), "kind": "rustdesk", "pid": p.get("pid"), "title": "RustDesk: یک نفر الان وصل است",
                      "meaning": "صفحهٔ این کامپیوتر از راهِ دور دیده/کنترل می‌شود. اگر نمی‌شناسید، «قطع» بزنید و دسترسی را موقتاً ببندید.",
                      "from": "، ".join(sorted({mask(c.get("ra"), 40) for c in rd_peer}))[:120] or "از راهِ سرورِ واسطهٔ RustDesk",
                      "user": "", "key": "", "since": p.get("start"), "command": "", "active": True, "can_disconnect": True})
    for c in conns:
        lp = int(c.get("lp") or 0)
        if (c.get("state") or "").lower() != "established" or c.get("ra") in LOOPBACK or lp not in INBOUND_PORTS:
            continue
        kind, label = INBOUND_PORTS[lp]
        if kind in ("ssh", "rustdesk", "page"):
            continue                       # SSH بالا با رخدادها آمد؛ RustDesk هم
        items.append({"id": "in:%s:%s:%s" % (lp, c.get("ra"), c.get("rp")), "kind": kind, "pid": c.get("pid"),
                      "title": "%s: اتصالِ ورودی" % label,
                      "meaning": "کامپیوترِ %s همین حالا با %s به این کامپیوتر وصل است." % (mask(c.get("ra"), 60), label),
                      "from": mask(c.get("ra"), 60), "user": "", "key": "", "since": "", "command": "", "active": True,
                      "can_disconnect": False})
    # نشانیِ همین کامپیوتر «سرورِ سایت» نیست: وقتی سایت از راهِ تونلِ محلی دیده می‌شد، MySQL و Abaqus و مرورگرِ خودِ کاربر هم «ارتباط با سرورِ سایت»
    # نوشته می‌شد (سیستمِ دوم، ۱۴۰۵/۱۰/۰۶). خودِ تونل بالاتر با نامِ درستش آمده است.
    hosts = {h for h in ([site_host] + list(relay_hosts or ())) if h and h not in LOOPBACK}
    streams = {}
    for c in conns:
        if (c.get("state") or "").lower() != "established" or c.get("pid") in tunnel_pids:
            continue
        ra = c.get("ra") or ""
        if ra not in hosts:
            continue
        p = byid.get(c.get("pid")) or {}
        who = (explain_process(p.get("cmd") or "", p.get("name") or "") or (mask(p.get("name") or "برنامه", 40), ""))[0]
        k = (ra, who)
        streams.setdefault(k, 0)
        streams[k] += 1
    for (ra, who), n in sorted(streams.items()):
        items.append({"id": "stream:%s:%s" % (ra, who), "kind": "stream", "pid": None,
                      "title": "ارتباطِ «%s» با سرورِ سایت" % who,
                      "meaning": "%s اتصالِ باز با سرورِ سایت (%s): گرفتنِ کار، فرستادنِ نتیجه، دانلود از رله/پراکسیِ سایت. این راهِ عادیِ کارِ NM است."
                                 % (fa(n), mask(ra, 60)),
                      "from": mask(ra, 60), "user": "", "key": "", "since": "", "command": "", "active": True, "can_disconnect": False})
    return items


def recent_remote(snap, limit=20):
    """نشست‌های SSH ِ اخیر (۲۴ ساعت) با نتیجه: وصل شد/قطع شد/ردِ ورود.

    ورودی: snap؛ خروجی: [{t, text}] (تازه‌ترین اول).
    """
    keys = snap.get("keys") or {}
    out = []
    for e in sorted(snap.get("ssh_events") or [], key=lambda e: e.get("t") or "", reverse=True)[:limit]:
        frm = "تونلِ پیوند" if e.get("ip") in LOOPBACK else mask(e.get("ip"), 60)
        if e.get("kind") == "accepted":
            comment = keys.get(e.get("fp") or "", "")
            text = "ورودِ SSH ِ «%s» از %s با %s" % (mask(e.get("user"), 40), frm,
                                                  ("کلیدِ «%s»" % mask(comment, 40)) if comment else short_fp(e.get("fp")) or "کلید")
        elif e.get("kind") == "failed":
            text = "تلاشِ ناموفقِ ورودِ SSH از %s (کاربر «%s»)" % (frm, mask(e.get("user"), 40))
        else:
            text = "پایانِ یک نشستِ SSH از %s" % frm
        out.append({"t": e.get("t"), "kind": e.get("kind"), "text": text})
    return out


def _iso_s(text):
    """زمانِ ISO (بی منطقه، وقتِ محلی) ⇒ ثانیه برای مقایسهٔ نسبی؛ نامعتبر ⇒ ۰.

    ورودی: text؛ خروجی: float.
    """
    m = re.match(r"(\d{4})-(\d\d)-(\d\d)[T ](\d\d):(\d\d):(\d\d)", str(text or ""))
    if not m:
        return 0.0
    y, mo, d, h, mi, s = (int(x) for x in m.groups())
    return float(((((y * 12 + mo) * 31 + d) * 24 + h) * 60 + mi) * 60 + s)


# ───────────────────────────── «چرا کند است؟»

def diagnose(st):
    """از روی عکسِ لحظه‌ایِ صفحه (همان JSON ِ /api/now) دلیل‌های محتملِ کندی را به فارسی می‌گوید، مهم‌ترین اول.

    ورودی: st (dict)؛ خروجی: [{level: bad|warn|ok, text, hint}].
    """
    out = []
    sysm = st.get("system") or {}
    gpu = sysm.get("gpu") or {}
    node = st.get("node") or {}
    jobs = st.get("jobs") or {}
    running = jobs.get("running") or []
    if node.get("paused"):
        why = node["paused"].get("why") if isinstance(node["paused"], dict) else ""
        # مکثی که دلیل دارد (مثلاً آزمایشِ یک مدل) خرابی نیست: همان دلیل نوشته می‌شود
        out.append({"level": "warn" if why else "bad", "text": ("سرورِ پردازش مکث شده، چون: %s. کارِ تازه تا پایانِ آن برداشته نمی‌شود." % why) if why
                    else "کلِ سرورِ پردازش مکث شده (حالتِ بازی/استراحت)؛ کارِ تازه برداشته نمی‌شود.",
                    "hint": "خودش باز می‌شود؛ اگر عجله دارید «ادامهٔ کارِ سرور» را بزنید." if why else "از کادرِ «کنترلِ کلی» ادامه بدهید."})
    for j in running:
        if j.get("paused"):
            out.append({"level": "warn", "text": "کارِ «%s» به خواستِ شما مکث شده است." % j.get("kind_fa", ""), "hint": "از کارتِ همان کار «ادامه» بزنید."})
    cpu = sysm.get("cpu")
    if isinstance(cpu, (int, float)) and cpu >= 90:
        out.append({"level": "bad", "text": "پردازندهٔ کامپیوتر %s٪ مشغول است." % fa(int(cpu)),
                    "hint": "برنامه‌هایی که الان اجرا می‌شوند را در «برنامه‌ها» ببینید؛ نصبِ کتابخانه و فشرده‌سازیِ ویدیو پردازنده‌برند."})
    mt, mf = sysm.get("mem_total") or 0, sysm.get("mem_free") or 0
    if mt and mf / mt < 0.1:
        out.append({"level": "bad", "text": "حافظهٔ رم تقریباً پر است (%s آزاد)." % fa_size(mf),
                    "hint": "ویندوز از دیسک به‌جای رم استفاده می‌کند و همه‌چیز کند می‌شود؛ یک برنامهٔ سنگین را ببندید یا مدلی را از حافظه بیرون کنید."})
    vt, vu = gpu.get("mem_total") or 0, gpu.get("mem_used") or 0
    if vt and vu / vt > 0.92:
        out.append({"level": "warn", "text": "حافظهٔ کارتِ گرافیک تقریباً پر است (%s از %s مگابایت)." % (fa(int(vu)), fa(int(vt))),
                    "hint": "کارِ تازه باید صبر کند تا مدلِ قبلی بیرون برود؛ در «مدل‌های بارشده» می‌توانید مدلی را که کار ندارد خالی کنید."})
    if isinstance(gpu.get("temp"), (int, float)) and gpu["temp"] >= 83:
        out.append({"level": "warn", "text": "کارتِ گرافیک داغ است (%s درجه) و خودش را کند می‌کند." % fa(int(gpu["temp"])),
                    "hint": "هوای اطرافِ کیس و فن‌ها را بررسی کنید."})
    models = st.get("models") or {}
    busy_services = {j.get("service") for j in running}
    loaded = (models.get("ollama") or {}).get("loaded") or []
    if loaded and "ollama" not in busy_services and running:
        out.append({"level": "warn", "text": "مدلِ متنیِ «%s» در حافظهٔ کارتِ گرافیک مانده ولی کارِ فعلی به آن نیاز ندارد." % mask(loaded[0].get("name"), 40),
                    "hint": "«خالی کردنِ حافظه» در کادرِ مدل‌ها جا را برای کارِ فعلی باز می‌کند."})
    for d in sysm.get("disks") or []:
        if d.get("total") and d.get("free") is not None and d["free"] < 5 * 2 ** 30:
            out.append({"level": "bad" if d["free"] < 2 * 2 ** 30 else "warn",
                        "text": "دیسکِ %s فقط %s جا دارد." % (d.get("drive"), fa_size(d["free"])),
                        "hint": "دانلودِ مدل‌ها و فایل‌های موقتِ کار ممکن است شکست بخورند."})
    dls = [d for d in st.get("downloads") or [] if not d.get("held")]
    line = sysm.get("line") or {}
    if len(dls) >= 2 or (line.get("down") or 0) > 0 and dls:
        out.append({"level": "warn", "text": "%s دانلود هم‌زمان خطِ اینترنت را گرفته‌اند (دریافت: %s در ثانیه)." % (fa(len(dls)), fa_size(line.get("down") or 0)),
                    "hint": "دانلودی را که عجله ندارد مکث کنید؛ نیمه‌کاره‌ها بعداً ادامه پیدا می‌کنند."})
    pips = [p for p in st.get("programs") or [] if "نصبِ کتابخانه" in (p.get("title") or "")]
    if pips:
        out.append({"level": "warn", "text": "نصبِ کتابخانهٔ پایتون در جریان است (پردازنده، دیسک و اینترنت را می‌گیرد).",
                    "hint": "معمولاً چند دقیقه طول می‌کشد و خودش تمام می‌شود."})
    server = st.get("server") or {}
    if server.get("err"):
        out.append({"level": "bad" if server.get("net") is False else "warn", "text": server.get("err"),
                    "hint": "مودم و کابلِ شبکه را ببینید؛ کارِ تمام‌شده روی همین کامپیوتر می‌ماند و با وصل شدن خودش تحویل می‌شود."
                    if server.get("net") is False else
                    "کارِ تمام‌شده روی همین کامپیوتر می‌ماند و با وصل شدن خودش تحویل می‌شود؛ لازم نیست کاری بکنید."})
    waiting = jobs.get("waiting") or []
    if len(waiting) >= 10:
        out.append({"level": "warn", "text": "%s کار در صفِ این سرور منتظرند." % fa(len(waiting)),
                    "hint": "سرور یکی‌یکی انجام می‌دهد؛ دلیلِ انتظارِ هر کار در «صفِ انتظار» نوشته شده."})
    if not out:
        out.append({"level": "ok", "text": "نشانه‌ای از کندی دیده نشد: پردازنده، رم، کارتِ گرافیک، دیسک و اینترنت عادی‌اند.",
                    "hint": "اگر کاری کند است، احتمالاً خودِ آن کار سنگین است (ویدیوی بلند، مدلِ بزرگ)."})
    order = {"bad": 0, "warn": 1, "ok": 2}
    return sorted(out, key=lambda r: order.get(r["level"], 3))


# ───────────────────────────── کنترل‌ها: فهرستِ مجاز + متنِ اثر

#: هر کنترل: (عنوان، اثرِ فارسی که پیش از تأیید نشان داده می‌شود). فقط همین‌ها پذیرفته می‌شوند (صفحهٔ محلی و پنل).
ACTIONS = {
    "node.pause": ("مکثِ کلِ سرورِ پردازش (حالتِ بازی)",
                   "کارِ تازه برداشته نمی‌شود، مدل‌ها از کارتِ گرافیک بیرون می‌روند و دانلودها مکث می‌کنند. کارهای در حالِ اجرا به صف برمی‌گردند "
                   "تا سرورِ دیگری (یا همین سرور بعداً) انجامشان دهد. با «ادامه» یا پایانِ زمان، همه‌چیز خودکار برمی‌گردد."),
    "node.resume": ("ادامهٔ کارِ سرورِ پردازش", "سرور دوباره کار از صف برمی‌دارد و دانلودها ادامه پیدا می‌کنند."),
    "job.pause": ("مکثِ این کار", "کار در گامِ بعدیِ گزارشِ پیشرفت می‌ایستد (کاری که درونِ ComfyUI/مدل در جریان است تا پایانِ همان گام ادامه دارد). "
                                  "حداکثر ۳۰ دقیقه؛ بعد خودش ادامه می‌دهد تا مهلتِ کار در سایت تمام نشود."),
    "job.resume": ("ادامهٔ این کار", "کار از همان‌جا ادامه پیدا می‌کند."),
    "job.cancel": ("لغوِ این کار", "کار متوقف و در سایت «لغوشده» ثبت می‌شود؛ صاحبِ کار باید دوباره درخواست بدهد."),
    "job.requeue": ("برگرداندن به صف", "کار این‌جا رها می‌شود و بی آن‌که یک «تلاش» حساب شود به صف برمی‌گردد؛ دو دقیقهٔ بعد سرورِ دیگری یا همین سرور دوباره آن را می‌گیرد."),
    "instai.pause": ("مکثِ InstAI", "برنامهٔ InstAI روی این کامپیوتر کارِ تازه برنمی‌دارد و کارِ فعلی‌اش به صفِ سایتِ InstAI برمی‌گردد. کارهای NMarketing ادامه دارند."),
    "instai.resume": ("ادامهٔ InstAI", "InstAI دوباره از صفِ سایتش کار برمی‌دارد."),
    "download.pause": ("مکثِ دانلودِ مدل‌ها", "دانلود تمیز متوقف می‌شود؛ فایل‌های نیمه‌کاره می‌مانند و با «ادامه» از همان‌جا ادامه می‌یابد."),
    "download.resume": ("ادامهٔ دانلودِ مدل‌ها", "دانلودِ مکث‌شده از همان‌جا ادامه پیدا می‌کند (اگر بازهٔ دانلودِ سایت باز باشد)."),
    "autopilot.pause": ("مکثِ این کارِ پس‌زمینه", "این کارِ خودگردان متوقف می‌شود و تا «ادامه» دوباره شروع نمی‌شود؛ کارهای خودگردان از جای قبلی ادامه می‌دهند."),
    "autopilot.resume": ("ادامهٔ این کارِ پس‌زمینه", "خودگردان در نوبتِ بعدی (حداکثر ۱۰ دقیقه) آن را دوباره شروع می‌کند."),
    "program.stop": ("بستنِ این برنامه", "برنامه‌ای که NM اجرا کرده بسته می‌شود. اگر کاری به آن نیاز داشته باشد، NM دوباره بازش می‌کند."),
    "model.unload": ("خالی کردنِ حافظهٔ کارتِ گرافیک", "مدل از حافظهٔ کارتِ گرافیک بیرون می‌رود؛ کارِ بعدیِ همان نوع چند ثانیه دیرتر شروع می‌شود (بارگذاریِ دوباره)."),
    "remote.disconnect": ("قطعِ این اتصال", "این نشستِ راه‌دور همین حالا قطع می‌شود. اگر دسترسی همچنان باز باشد، ممکن است دوباره وصل شوند؛ برای جلوگیری «بستنِ موقتِ دسترسی» را هم بزنید."),
    "remote.block": ("بستنِ موقتِ دسترسیِ راه‌دور", "اتصالِ مستقیم از شبکه (SSH، Remote Desktop، RustDesk، VNC) موقتاً بسته و نشست‌های مستقیمِ فعلی قطع می‌شوند. "
                                                     "پس از زمانِ انتخابی (پیش‌فرض ۱ ساعت) خودکار باز می‌شود تا دسترسی برای همیشه قفل نماند. تونلِ پیوندِ NM جداست."),
    "remote.allow": ("بازکردنِ دوبارهٔ دسترسی", "قاعدهٔ بستن برداشته و RustDesk (اگر روشن بود) دوباره روشن می‌شود."),
    "link.pause": ("مکثِ تونلِ پیوندِ NM", "هشدار: تا پایانِ زمان، پشتیبانیِ NM و مدیرِ سایت به این کامپیوتر راهی ندارند و اگر مشکلی پیش بیاید از راهِ دور حل نمی‌شود. "
                                         "کارهای سایت (صف و نتیجه‌ها) از اینترنتِ عادی ادامه دارند. پس از زمانِ انتخابی (حداکثر ۴ ساعت) خودکار وصل می‌شود."),
    "link.resume": ("وصلِ دوبارهٔ تونلِ پیوند", "تونل همین حالا دوباره روشن می‌شود."),
    "diagnose": ("چرا کند است؟", "فقط بررسی است و چیزی را تغییر نمی‌دهد."),
}
#: کنترل‌هایی که دستیارِ سیستمی (node_helper.py) لازم دارند
HELPER_ACTIONS = ("remote.disconnect", "remote.block", "remote.allow", "link.pause", "link.resume", "autopilot.pause", "autopilot.resume")
#: سقفِ دقیقه‌ها (بستنِ دسترسی تا ۲۴ ساعت؛ تونل تا ۴ ساعت؛ مکثِ کلی تا ۱۲ ساعت، ۰ = تا ادامهٔ دستی)
MAX_MINUTES = {"remote.block": 24 * 60, "link.pause": 4 * 60, "node.pause": 12 * 60, "instai.pause": 12 * 60, "job.pause": 30}
DEFAULT_MINUTES = {"remote.block": 60, "link.pause": 60, "node.pause": 0, "instai.pause": 0, "job.pause": 30}


def check_action(action, args):
    """درخواستِ کنترل را می‌سنجد و پاک‌سازی می‌کند (همان قاعده برای صفحهٔ محلی و پنل).

    ورودی: action (str)، args (dict)؛ خروجی: (ok, args_پاک‌شده یا متنِ خطا).
    """
    if action not in ACTIONS:
        return False, "این کنترل شناخته نیست."
    a = args if isinstance(args, dict) else {}
    clean = {}
    for k in ("uid", "id", "key", "name", "service", "model"):
        if k in a and a[k] is not None:
            v = str(a[k])[:120]
            if not re.fullmatch(r"[\w.:\-/@ ]*", v):
                return False, "شناسهٔ نامعتبر."
            clean[k] = v
    if "pid" in a:
        try:
            clean["pid"] = int(a["pid"])
        except (TypeError, ValueError):
            return False, "شمارهٔ برنامه نامعتبر است."
    if action in MAX_MINUTES:
        try:
            m = int(a.get("minutes", DEFAULT_MINUTES[action]))
        except (TypeError, ValueError):
            return False, "زمان نامعتبر است."
        if m < 0 or (m == 0 and action not in ("node.pause", "instai.pause")):
            m = DEFAULT_MINUTES[action] or 60
        clean["minutes"] = min(m, MAX_MINUTES[action])
    if action == "link.pause" and a.get("i_understand") is not True:
        return False, "برای مکثِ تونلِ پیوند باید هشدار را بخوانید و تیکِ «می‌دانم» را بزنید."
    if action in ("node.pause", "instai.pause"):
        clean["requeue"] = bool(a.get("requeue", True))
    if action.startswith("job.") and not clean.get("uid"):
        return False, "کدام کار؟"
    if action == "remote.disconnect" and not clean.get("id"):
        return False, "کدام اتصال؟"
    if action == "program.stop" and not (clean.get("key") or clean.get("pid")):
        return False, "کدام برنامه؟"
    if action.startswith("autopilot.") and not clean.get("name"):
        return False, "کدام کارِ پس‌زمینه؟"
    return True, clean


# ───────────────────────────── خودگردان (Autopilot) ِ اختیاری

#: عنوانِ فارسیِ کارهای شناخته‌شدهٔ خودگردان (در jobs.json می‌شود title_fa / why_fa هم گذاشت)
AP_FA = {
    "gitea": ("سرورِ گیتِ محلی", "نسخهٔ پشتیبانِ کدِ پروژه‌ها"),
    "nm-node": ("برنامهٔ سرورِ پردازشِ NM", "کارهای سایت را از صف برمی‌دارد"),
    "vps-root-backups": ("کپیِ پشتیبان‌های سرورِ سایت", "کپی و وارسی تا سرورِ سایت جا آزاد کند"),
    "full-backup": ("پشتیبانِ کاملِ هفتگی", "کد و دادهٔ همهٔ پروژه‌ها"),
    "standby-seed": ("دریافتِ تکه‌های سرورِ جایگزین", "برای روزی که سرورِ سایت از دست برود"),
    "standby-up": ("راه‌اندازیِ سرورِ جایگزین (WSL)", "نسخهٔ پیش‌نمایشِ سایت"),
    "bigdata": ("پشتیبانِ داده‌های بزرگِ سایت", "مدل‌ها و فایل‌های سه‌بعدی"),
    "moss-codec": ("دانلودِ مدلِ صدا: رمزگذارِ MOSS", "برای ساختِ گفتار"),
    "moss-tts": ("نصبِ مدلِ گفتارِ MOSS-TTS", "برای ساختِ گفتار در استودیوی صدا"),
    "ollama-models": ("دانلودِ مدل‌های متنی", "نوشتنِ کپشن، پست و پاسخ به مشتری"),
    "acestep": ("نصبِ مدلِ موسیقیِ ACE-Step", "موسیقیِ زمینه"),
    "motionlib-blender": ("نصبِ Blender", "ویدیوی موشن و سه‌بعدی"),
}
AP_STATE_FA = {"done": "تمام شده", "running": "در حالِ اجرا", "started": "در حالِ اجرا", "disabled": "مکث (دستی)",
               "idle (recurring)": "بینِ دو اجرا", "queued:line-busy": "منتظر: خطِ اینترنت پر است",
               "paused:files-priority": "مکث: اول پشتیبان‌ها", "start-failed": "شروع نشد"}


def autopilot_rows(reg, state, paused_all=False):
    """کارهای خودگردان را با عنوان و وضعِ فارسی می‌سازد.

    ورودی: reg (محتوای jobs.json)، state (state.json)، paused_all (فایلِ paused.txt هست)؛ خروجی: [dict].
    """
    rows = []
    for j in (reg or {}).get("jobs") or []:
        name = str(j.get("name") or "")
        if not name:
            continue
        s = str((state or {}).get(name) or "")
        title, why = AP_FA.get(name, (j.get("title_fa") or name, j.get("why_fa") or mask(j.get("note") or "", 120)))
        enabled = j.get("enabled", True) is not False
        if not enabled:
            sfa = "مکث (دستی)"
        elif s.startswith("waiting:"):
            sfa = "منتظرِ «%s»" % "، ".join(AP_FA.get(x, (x,))[0] for x in s[8:].split("+"))
        else:
            sfa = AP_STATE_FA.get(s, s or "—")
        rows.append({"name": name, "title": title, "why": why, "state": s, "state_fa": sfa, "enabled": enabled,
                     "running": s in ("running", "started") and enabled, "done": s == "done",
                     "can_pause": enabled and s != "done" and name != "nm-node", "can_resume": not enabled})
    return {"jobs": rows, "paused_all": bool(paused_all)}
