# -*- coding: utf-8 -*-
"""حالتِ «پس‌زمینه» برای درخواست‌های هوش مصنوعی که کسی پشتِ دکمه منتظرشان نیست (پولیشِ خودکارِ برنامهٔ بازاریابی، تیکِ زمان‌بندی‌شده).

مشکلِ ۱۲/۰۵: پولیشِ هر ۱۰ دقیقه، با همان قاعدهٔ «۴۵ ثانیه منتظرِ گره بمان وگرنه شکست»ِ درخواستِ تعاملی، روی گرهٔ تک‌خطی (که هر کار ۱ تا ۱۵ دقیقه طول می‌کشد)
هر بار ۴۶ ثانیه می‌ماند و شکست می‌خورد؛ ۳۶ تا ۵۰ شکست در ساعت (۱۶۱۰ ردیفِ ``AIRequest``) و مسیرِ متیسِ بی‌اعتبار هم هر بار امتحان می‌شد.

قاعده‌ها در حالتِ پس‌زمینه:

* **صف، نه شکست:** تا ``claim_timeout()`` ثانیه (پیش‌فرض ۱۸۰۰) در صفِ گره می‌ماند (به‌جای ۴۵ ثانیه)؛ و کارِ در صفِ همان درخواست دوباره صف نمی‌شود
  (``compute.enqueue(reuse_inflight=True)`` + جوابِ کاملِ اخیر دوباره استفاده می‌شود).
* **اولویتِ کمتر:** کارِ گره با اولویتِ ``JOB_PRIORITY_BACKGROUND`` (۸۰) می‌نشیند؛ درخواستِ تعاملی ۵۰ دارد و جلوتر می‌رود.
* **بدونِ پناه به متیس:** وقتی گره روشن است و فقط سرش شلوغ، پولیش به‌جای پول‌دادن به سرویسِ ابری منتظر می‌ماند.

``background()`` یک context manager است؛ رشته‌های ساخته‌شده با ``contextvars.copy_context`` آن را می‌بینند (ideabank.ai.run_bounded).
"""
from __future__ import annotations

import contextlib
import contextvars

from django.conf import settings

#: اولویتِ کارِ گره (کمتر = زودتر): درخواستِ تعاملی (چت، کپشن، «ایده بساز») ۵۰، پس‌زمینه ۸۰، رندرِ معمولی ۱۰۰
JOB_PRIORITY_PERSON = 20             # مشتری همین حالا در گفتگو منتظرِ جواب است (``person_waiting``)
JOB_PRIORITY_INTERACTIVE = 50
JOB_PRIORITY_BACKGROUND = 80

_BG = contextvars.ContextVar("nm_ai_background", default=False)
_PERSON = contextvars.ContextVar("nm_ai_person_waiting", default=False)


def is_background() -> bool:
    """آیا کدِ جاری داخلِ ``background()`` است؟ خروجی: bool."""
    return bool(_BG.get())


@contextlib.contextmanager
def background():
    """درخواست‌های هوش مصنوعیِ داخلِ این بلوک «پس‌زمینه»اند (صبر در صف، اولویتِ کمتر، بی‌پناه به متیس)."""
    token = _BG.set(True)
    try:
        yield
    finally:
        _BG.reset(token)


@contextlib.contextmanager
def person_waiting():
    """مشتری پشتِ گفتگو منتظر است: کارِ متنِ داخلِ این بلوک با اولویتِ ۲۰، جلوتر از کپشن و رندر، به گره داده می‌شود."""
    token = _PERSON.set(True)
    try:
        yield
    finally:
        _PERSON.reset(token)


def job_priority() -> int:
    """اولویتِ کارِ ``ollama.generate`` در صفِ گره: ۲۰ برای مشتریِ منتظر، ۸۰ در پس‌زمینه، ۵۰ در حالتِ تعاملی."""
    if _PERSON.get():
        return JOB_PRIORITY_PERSON
    return JOB_PRIORITY_BACKGROUND if is_background() else JOB_PRIORITY_INTERACTIVE


def claim_timeout() -> int:
    """مهلتِ برداشته‌شدنِ کار توسطِ گره در حالتِ پس‌زمینه (ثانیه؛ ``AI_NODE_CLAIM_TIMEOUT_BACKGROUND``، پیش‌فرض ۱۸۰۰)."""
    return int(getattr(settings, "AI_NODE_CLAIM_TIMEOUT_BACKGROUND", 1800))
