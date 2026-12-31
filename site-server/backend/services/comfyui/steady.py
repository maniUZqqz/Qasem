"""عددِ تصادفیِ ثابت: همان کار بعد از قطع و وصل همان گراف را می‌فرستد، پس تکهٔ ساخته‌شده دوباره ساخته نمی‌شود.

چرا (۱۴۰۵/۱۰/۱۰): وسطِ فیلمِ باغدار نسخهٔ تازه نصب شد؛ Celery کار را از نو اجرا کرد و صحنهٔ خالی با عددِ تازه دوباره سفارش داده شد،
در حالی که کلیپِ همان نما روی کارتِ گرافیک در حالِ ساخت بود. قطعِ اینترنتِ سیستمِ پردازش هم همین می‌کرد.
چطور: عدد از «شمارهٔ کار + چند بار آدم «دوباره» زده + نامِ نما» درمی‌آید؛ از سر گرفتنِ خودکارِ بعد از نصب یا قطعی شمرده نمی‌شود. گرافِ یکسان را ``apps.compute.services.enqueue`` می‌شناسد:
خروجیِ آماده را برمی‌گرداند، یا به کارِ در حالِ اجرای همین سفارش وصل می‌شود (``RemoteTransport.submit``).
کاربر «دوباره بساز» بزند، دفعه یا شمارهٔ تلاش عوض می‌شود و تصویر تازه است. بیرون از یک کارِ فروشگاه عدد مثلِ قبل تصادفی است.
آزمون: ``services/tests_steady_seed.py``."""
from __future__ import annotations

import hashlib
import random

TOP = 2**31 - 1


def job() -> int | None:
    """شمارهٔ کارِ فروشگاهی که همین حالا اجرا می‌شود، یا None."""
    from apps.jobs.retry import current_job_id

    return current_job_id()


def seed(*what) -> int:
    """عددِ ثابتِ این تکه از کارِ جاری. ورودی: هر چه تکه را یکتا می‌کند (نامِ مرحله، نما، شمارهٔ تلاش)؛ خروجی: ۱ تا ۲^۳۱−۱."""
    from apps.jobs.models import Job
    from apps.jobs.retry import ASKED_KEY

    mine = job()
    if not mine:
        return random.randint(1, TOP)
    again = (Job.objects.filter(pk=mine).values_list("context", flat=True).first() or {}).get(ASKED_KEY) or 0
    text = "|".join(str(x) for x in (mine, again, *what))
    return int(hashlib.sha256(text.encode("utf-8")).hexdigest()[:12], 16) % TOP + 1


def of_scene(scene, what: str, n: int = 0) -> int:
    """همان برای یک نمای فیلم: «این قطعه را دوباره بساز» هم عدد را عوض می‌کند. ورودی: صحنه، نامِ مرحله، شمارهٔ تلاش."""
    again = ""
    try:
        row = scene.script.segments.filter(index=scene.index).values_list("retry_count", "metadata").first()
        if row:
            again = f"{row[0]}.{len((row[1] or {}).get('attempts') or [])}"
    except AttributeError:                                   # صحنهٔ بی‌دیتابیس (آزمون و سنجش)
        pass
    return seed("film", getattr(getattr(scene, "script", None), "id", 0), getattr(scene, "index", 0), what, n, again)
