"""کارهای نیمه‌کاره پس از خاموش‌شدنِ کارگرِ صف: هر تسکِ امن یک برگه دارد و کارگر که برگشت، همان تسک دوباره فرستاده می‌شود.

چرا (۱۴۰۵/۱۰/۰۵، موشنِ ۹۳ چغر): نصبِ نسخهٔ تازه وسطِ «کنترلِ کیفیت» سرویس را از نو بالا آورد؛ رندر برای همیشه روی «در حالِ آماده‌سازی» ماند.
`apps.jobs.retry.resume_orphans` فقط کارهایی را می‌شناسد که ردیفِ Job دارند؛ موشن، آتلیه، ادیتورِ عکس و خروجیِ اسناد ردیفِ خودشان را دارند.

راه: پیش از هر تسکِ فهرستِ `SAFE` یک فایلِ JSON در `NM_DATA_DIR/inflight/<کارگر>/` نوشته و پس از پایان پاک می‌شود. فایلی که با بالا آمدنِ همان کارگر
هنوز هست یعنی کار وسطش قطع شده ⇒ دوباره در صف (بیشینه `MAX_AGAIN` بار، تا کاری که خودش کارگر را می‌اندازد دور نزند).
وابسته: `apps.jobs.retry` (سیگنال‌ها را وصل می‌کند). آزمون‌ها: `apps.jobs.tests_inflight`.
"""
from __future__ import annotations

import hashlib
import json
import logging
import re
from pathlib import Path

from django.conf import settings

logger = logging.getLogger(__name__)

#: تسک‌هایی که ورودی‌شان فقط شناسهٔ ردیف است و اجرای دوباره‌شان ضرری ندارد (وضعِ ردیف را خودشان می‌سنجند یا همان خروجی را از نو می‌سازند)
SAFE = frozenset({
    "apps.motion.tasks.prepare_render_task", "apps.motion.tasks.qa_task", "apps.motion.tasks.critique_task", "apps.motion.tasks.style_check_task",
    "apps.motion.tasks.site_render_task", "apps.design_studio.tasks.run_export_task", "apps.shoot.tasks.analyze_task", "apps.shoot.tasks.voice_task",
    "apps.shoot.tasks.render_video_task", "apps.shoot.tasks.render_poster_task", "apps.photoedit.tasks.finish_edit_task",
    "apps.photoedit.tasks.run_design_task", "apps.photoedit.tasks.run_batch_task", "apps.regen.tasks.prepare_session_task", "apps.regen.tasks.stitch_version_task",
})
MAX_AGAIN = 2


def _folder(worker: str) -> Path:
    """پوشهٔ برگه‌های یک کارگر."""
    return Path(settings.NM_DATA_DIR) / "inflight" / (re.sub(r"[^\w.@-]+", "_", worker) or "worker")


def _sheet(worker: str, name: str, args, kwargs) -> Path:
    """مسیرِ برگهٔ یک تسک با همین ورودی‌ها (اجرای دوبارهٔ همان کار همان برگه را دارد)."""
    key = json.dumps([name, list(args or []), dict(kwargs or {})], ensure_ascii=False, sort_keys=True, default=str)
    return _folder(worker) / f"{hashlib.sha1(key.encode()).hexdigest()[:20]}.json"


def note(worker: str, name: str, args, kwargs) -> None:
    """پیش از شروعِ تسک برگه می‌نویسد. ورودی: کارگر، نامِ تسک، ورودی‌هایش. تسکِ بیرون از `SAFE` ⇒ هیچ."""
    if not worker or name not in SAFE:
        return
    path = _sheet(worker, name, args, kwargs)
    again = _read(path).get("again", 0)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"task": name, "args": list(args or []), "kwargs": dict(kwargs or {}), "again": again}, ensure_ascii=False), encoding="utf8")


def done(worker: str, name: str, args, kwargs) -> None:
    """پس از پایانِ تسک (موفق یا با خطا) برگه را برمی‌دارد."""
    if worker and name in SAFE:
        _sheet(worker, name, args, kwargs).unlink(missing_ok=True)


def _read(path: Path) -> dict:
    """محتوای برگه؛ نبود یا نیمه‌نوشته ⇒ {}."""
    try:
        return json.loads(path.read_text(encoding="utf8"))
    except (OSError, ValueError):
        return {}


def resume(worker: str, send=None) -> int:
    """برگه‌های مانده از زندگیِ پیشِ همین کارگر را دوباره در صف می‌گذارد. ورودی: نامِ کارگر، `send(name, args, kwargs)` (برای آزمون)؛ خروجی: شمارِ کارهای برگشته.

    باید پیش از گرفتنِ تسکِ تازه خوانده شود؛ `apps.jobs.retry.on_worker_ready` همان لحظهٔ بالا آمدن فهرست را برمی‌دارد."""
    if send is None:
        from celery import current_app

        send = lambda name, args, kwargs: current_app.tasks[name].apply_async(args, kwargs)  # noqa: E731 — از خودِ تسک تا صفِ درستش رعایت شود
    count = 0
    for path in sorted(_folder(worker).glob("*.json")) if worker else []:
        row = _read(path)
        if row.get("task") not in SAFE or row.get("again", 0) >= MAX_AGAIN:
            path.unlink(missing_ok=True)
            logger.warning("inflight: %s %s given up", row.get("task"), row.get("args"))
            continue
        row["again"] = row.get("again", 0) + 1
        path.write_text(json.dumps(row, ensure_ascii=False), encoding="utf8")
        try:
            send(row["task"], row.get("args") or [], row.get("kwargs") or {})
            count += 1
        except Exception as exc:  # noqa: BLE001 — صف در دسترس نیست؛ برگه می‌ماند برای بارِ بعد
            logger.warning("inflight: could not resend %s: %s", row["task"], exc)
    if count:
        logger.info("inflight: worker %s came back; %d unfinished task(s) sent again", worker, count)
    return count
