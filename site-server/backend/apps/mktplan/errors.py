"""متنِ خطا برای مالک (۱۲/۱۳): هر خطایی که در صفحهٔ «برنامهٔ بازاریابی» دیده می‌شود فارسی است؛ متنِ خامِ انگلیسیِ پایتون فقط در لاگ می‌ماند.

چرا: یادداشتِ پیوندِ «تصویرِ هوش مصنوعیِ شخصیت» در کارتِ «شخصیتِ برند» متنِ خامِ
``RuntimeError: ComfyUI is not reachable at http://127.0.0.1:8188: <urlopen error [WinError 10061] …>`` را نشان می‌داد؛ ``producers.public_error``
فقط روی ``item.error``/``item.message`` اعمال می‌شد، نه روی ``refs[].note``.

اجزا: ``public_text`` (متنِ خام ⇒ جملهٔ فارسیِ قابلِ‌نمایش)، ``is_technical`` (آیا متن انگلیسیِ فنی است؟) و ``TECH_ERROR_FA``.
فراخوانی‌شده از: ``producers.public_error``، ``refs.state_of``، ``runner.derive``. بدونِ وابستگی به مدل و بدونِ اثرِ جانبی.
"""
from __future__ import annotations

import re

#: «ValueError: …» / «apps.x.MyError: …» در ابتدای متنِ خطا (نامِ کلاسِ پایتون)
PY_ERR_PREFIX = re.compile(r"^\s*(?:[A-Za-z_][\w]*\.)*[A-Za-z_]\w*(?:Error|Exception|Exit|Timeout|Warning|Interrupt)\s*:\s*")
_HAS_FA = re.compile(r"[؀-ۿ]")
TECH_ERROR_FA = "ساختنِ این کار با یک خطای فنی تمام شد؛ در اجرای بعدی دوباره امتحان می‌شود (جزئیاتِ فنی در گزارشِ سرور است)."

#: الگوهای شناخته‌شدهٔ خطای فنیِ انگلیسی ⇒ جملهٔ فارسیِ دقیق‌تر (ترتیب مهم است؛ اولین تطبیق برنده است)
KNOWN: tuple[tuple[re.Pattern, str], ...] = (
    (re.compile(r"comfyui|not reachable|connection refused|actively refused|winerror 10061|urlopen error|failed to establish|max retries|name or service not known"
                r"|connecterror|connectionerror|remote end closed|bad gateway|\b50[234]\b", re.I),
     "سرورِ پردازش (یا سرویسِ تصویرسازیِ آن) در دسترس نبود؛ کار دوباره در صفِ ماندگار می‌رود و با روشن‌شدنِ سرور ساخته می‌شود."),
    (re.compile(r"timed? ?out|timeout|deadline", re.I), "پاسخِ سرورِ پردازش دیر رسید؛ کار دوباره امتحان می‌شود."),
    (re.compile(r"out of memory|\bcuda\b|\boom\b|\bvram\b", re.I), "حافظهٔ کارتِ گرافیکِ سرورِ پردازش کم آمد؛ کار با اولویتِ پایین‌تر دوباره امتحان می‌شود."),
    (re.compile(r"no space left|disk full|insufficient storage|\b507\b", re.I), "فضای دیسکِ سرور پر بود؛ پس از آزاد شدنِ جا دوباره امتحان می‌شود."),
    (re.compile(r"\bcancel", re.I), "این کار لغو شد."),
    (re.compile(r"not found|no such file|does not exist|\b404\b", re.I), "فایل یا ورودیِ لازم پیدا نشد؛ کار دوباره ساخته می‌شود."),
    (re.compile(r"permission denied|forbidden|unauthori[sz]ed|\b40[123]\b", re.I), "سرویسِ بیرونی اجازهٔ این کار را نداد (اعتبار یا دسترسی)؛ جزئیات در گزارشِ سرور است."),
)


def is_technical(text: str) -> bool:
    """آیا متن یک خطای فنیِ غیرفارسی است (با نامِ کلاسِ پایتون، یا بی‌هیچ حرفِ فارسی)؟ ورودی: text؛ خروجی: bool. متنِ تهی ⇒ False."""
    raw = str(text or "").strip()
    if not raw:
        return False
    return bool(PY_ERR_PREFIX.match(raw)) or not _HAS_FA.search(raw)


def public_text(text: str, default: str = TECH_ERROR_FA) -> str:
    """متنِ خطا/یادداشت را برای نمایش به مالک پاک می‌کند. ورودی: text، default (جملهٔ ثابتِ خطای ناشناخته). خروجی: str (فارسی یا تهی).

    * تهی ⇒ ''؛ فارسیِ بی‌پیشوند ⇒ همان؛ فارسی با «ValueError: » ⇒ بی‌پیشوند.
    * انگلیسیِ فنی ⇒ جملهٔ فارسیِ الگوی شناخته‌شده (``KNOWN``: سرورِ پردازش در دسترس نبود، دیر رسید، حافظه، دیسک، لغو…) وگرنه ``default``.
    متنِ خام هرگز برنمی‌گردد (باید در لاگ/``last_error`` بماند). بدونِ اثرِ جانبی."""
    raw = str(text or "").strip()
    if not raw:
        return ""
    body = PY_ERR_PREFIX.sub("", raw).strip()
    if body and _HAS_FA.search(body):
        return body
    for pat, fa in KNOWN:
        if pat.search(raw):
            return fa
    return default
