"""جلسه، برداشت (با آپلودِ تکه‌تکه و قابلِ ادامه) و خروجی‌ها."""
# ── نقشهٔ فایل (خودکار؛ با تغییرِ ساختار به‌روز کنید) ──
# اجزای اصلی: ShootError، create_session، run_analysis، deferred_analysis، save_plan، find_shot، delete_session،
# received، receive_chunk و 17 مورد دیگر
# وابسته به: compute، compute.deferred، content.models، content.tasks_editing، jobs.models، jobs.services،
# products.models و 5 مورد دیگر
# توسط: shoot.render، shoot.tasks، shoot.views
# آزمون‌ها: compute.tests_deferred، compute.tests_deferred_e، shoot.tests
from __future__ import annotations

import logging
import os
import re
import shutil
from datetime import timedelta
from pathlib import Path

from django.core.files import File
from django.db.models import Max
from django.utils import timezone
from PIL import Image, ImageOps

from apps.products.pricing import product_is_inquiry
from services.imaging.preprocess import flatten

from . import checks, media
from . import plan as planmod
from .models import ShootOutput, ShootSession, ShootTake

logger = logging.getLogger(__name__)

PHOTO_MAX_BYTES = 40 * 1024 * 1024
VIDEO_MAX_BYTES = 400 * 1024 * 1024
CHUNK_MAX_BYTES = 4 * 1024 * 1024
PHOTO_MAX_SIDE = 3000
THUMB_SIDE = 480
VIDEO_SUFFIXES = (".mp4", ".mov", ".webm", ".m4v", ".3gp", ".mkv")
_UPLOAD_ID = re.compile(r"^[A-Za-z0-9_-]{8,64}$")
STALE_MINUTES = 30


class ShootError(Exception):
    """خطای اختصاصی «فیلم‌برداری»؛ از Exception."""
    def __init__(self, message: str, code: str = "shoot", status: int = 400, **extra):
        """سازندهٔ کلاس: مقداردهیِ اولیهٔ شیء و ویژگی‌های آن. ورودی: message: str، code: str =
        «shoot»، status: int = 400، **extra.
        """
        super().__init__(message)
        self.code, self.status, self.extra = code, status, extra


# ───────────────────────────── جلسه

def create_session(store, product, user, *, purpose: str, analyze: bool) -> ShootSession:
    """جلسهٔ فیلم‌برداری/عکس‌برداریِ تازه برای یک محصول می‌سازد: طرحِ پایه از قالب و (اگر analyze)
    تحلیلِ هوشمندِ طرح.
    ورودی: store، product، user، purpose: str، analyze: bool؛ خروجی: ShootSession.
    اثر: نوشتن در دیتابیس؛ مدل‌ها: ShootSession؛ فراخوانی‌ها: planmod.template_plan،
    objects.create.
    """
    purpose = purpose if purpose in ShootSession.Purpose.values else ShootSession.Purpose.AD
    plan = planmod.template_plan(product, purpose=purpose)
    plan["notes"] = ["الگوی آمادهٔ همین دسته؛ تحلیلِ هوش مصنوعی در راه است."] if analyze else \
        ["الگوی آمادهٔ همین دسته."]
    return ShootSession.objects.create(
        store=store, product=product, created_by=user, purpose=purpose, plan=plan, plan_source="template",
        state=ShootSession.State.ANALYZING if analyze else ShootSession.State.READY,
        message="در حالِ تحلیلِ محصول…" if analyze else "برنامه آماده است.")


def run_analysis(session: ShootSession) -> ShootSession:
    """طرحِ جلسه را با تحلیلِ هوشمندِ محصول می‌سازد (planmod.analyze)؛ خطا جلسه را خراب نمی‌کند؛ اگر
    هوش‌مصنوعی خاموش بود تحلیل برای بعد در صف می‌ماند.
    ورودی: session: ShootSession؛ خروجی: ShootSession.
    اثر: افزودن به صفِ پردازش (compute)؛ فراخوانی‌ها: _apply_analysis، planmod.analyze،
    planmod.last_outage، logger.exception، deferred.defer، logger.info.
    """
    try:
        new_plan, source, notes = planmod.analyze(session.product)
    except Exception as exc:  # noqa: BLE001 — تحلیل هرگز جلسه را خراب نمی‌کند
        logger.exception("shoot: analysis of session %s failed", session.pk)
        new_plan, source, notes = session.plan, session.plan_source or "template", [f"تحلیل نشد: {exc}"]
    if source == "template" and planmod.last_outage():
        # هر دو مسیرِ هوش مصنوعی خاموش بودند: الگوی آماده همین حالا هست و تحلیلِ هوشمند «در صفِ سرورِ پردازش» می‌ماند (compute.deferred)
        try:
            from apps.compute import deferred

            if deferred.defer("shoot.plan", session.store, {"session_id": session.pk}, reason=" ".join(notes)[:300]):
                notes = list(notes) + ["این تحلیل «در صفِ سرورِ پردازش» ماند و برنامهٔ هوشمند خودکار جایگزین می‌شود (اگر کارِ دیگری را شروع نکرده باشید)."]
        except Exception:  # noqa: BLE001
            logger.info("shoot: could not queue the analysis of session %s", session.pk)
    return _apply_analysis(session, new_plan, source, notes)


def deferred_analysis(store, *, session_id: int, _user_id=None) -> dict:
    """اجرای صف‌دار (compute.deferred): تحلیلِ هوشمندِ همان جلسه؛ اگر کاربر کار را شروع کرده، برنامهٔ فعلی می‌ماند و فقط «پیشنهاد» ذخیره می‌شود (مثلِ همیشه)."""
    session = ShootSession.objects.filter(store=store, pk=session_id).select_related("product", "store").first()
    if session is None:
        return {"ai_used": True, "gone": True}
    new_plan, source, notes = planmod.analyze(session.product)
    if source != "ai":
        return {"ai_used": False, "ai": {"reason": notes[0] if notes else ""}}
    _apply_analysis(session, new_plan, source, notes)
    return {"ai_used": True, "session": session.pk, "plan_source": session.plan_source}


def _apply_analysis(session: ShootSession, new_plan: dict, source: str, notes: list) -> ShootSession:
    """طرحِ تحلیل‌شده را در جلسه می‌نشاند، مگر طرح دستی ویرایش شده یا برداشتی گرفته شده باشد.
    ورودی: session: ShootSession، new_plan: dict، source: str، notes: list؛ خروجی: ShootSession.
    اثر: نوشتن در دیتابیس؛ فراخوانی‌ها: session.refresh_from_db، session.save.
    """
    session.refresh_from_db()
    if session.plan_source == "edited" or session.takes.exists():
        # کاربر شروع کرده یا برنامه را دستی عوض کرده: کلیدهای برداشت‌ها نباید زیرِ پایش عوض شوند
        session.plan = dict(session.plan) | {"notes": notes + ["چون کار را شروع کرده بودی، برنامه عوض نشد."],
                                             "suggested": new_plan}
        session.message = "تحلیل آماده شد (برنامهٔ فعلی نگه داشته شد)."
    else:
        new_plan["notes"] = notes
        session.plan, session.plan_source = new_plan, source
        session.message = notes[0] if notes else "برنامه آماده است."
    session.state = ShootSession.State.READY
    session.save(update_fields=["plan", "plan_source", "state", "message", "updated_at"])
    return session


def save_plan(session: ShootSession, raw) -> list[str]:
    """طرحِ ویرایش‌شدهٔ دستی را اعتبارسنجی و ذخیره می‌کند؛ برمی‌گرداند فهرستِ مشکل‌ها.
    ورودی: session: ShootSession، raw؛ خروجی: list[str].
    اثر: نوشتن در دیتابیس؛ فراخوانی‌ها: planmod.validate_plan، session.save.
    """
    plan, problems = planmod.validate_plan(raw, session.product, fallback_category=session.plan.get("category"))
    plan["notes"] = ["برنامه دستی ویرایش شد."] + problems
    session.plan, session.plan_source = plan, "edited"
    session.message = "برنامه ذخیره شد."
    session.save(update_fields=["plan", "plan_source", "message", "updated_at"])
    return problems


def find_shot(plan: dict, key: str) -> dict | None:
    """نمای (shot) با کلیدِ key را در طرح (عکس‌ها و ویدیوها) پیدا می‌کند؛ نبود ⇒ None.
    ورودی: plan: dict، key: str؛ خروجی: dict | None.
    """
    for item in (plan.get("photos") or []) + (plan.get("video") or []):
        if item.get("key") == key:
            return item
    return None


def delete_session(session: ShootSession) -> None:
    """جلسه را با پوشه‌اش پاک می‌کند.
    ورودی: session: ShootSession.
    """
    shutil.rmtree(media.abs_path(session.dir_rel), ignore_errors=True)
    session.delete()


# ───────────────────────────── آپلودِ تکه‌تکه

def _part(session: ShootSession, upload_id: str) -> Path:
    """مسیرِ فایلِ .part ِ آپلودِ upload_id؛ شناسهٔ نامعتبر ⇒ خطا.
    ورودی: session: ShootSession، upload_id: str؛ خروجی: Path.
    """
    if not _UPLOAD_ID.match(upload_id or ""):
        raise ShootError("شناسهٔ آپلود درست نیست.", "bad_upload")
    return media.abs_path(f"{session.dir_rel}/parts/{upload_id}.part")


def received(session: ShootSession, upload_id: str) -> int:
    """تعدادِ بایت‌های دریافت‌شدهٔ آپلودِ upload_id (اندازهٔ .part؛ نبود ⇒ ۰).
    ورودی: session: ShootSession، upload_id: str؛ خروجی: int.
    """
    p = _part(session, upload_id)
    return p.stat().st_size if p.is_file() else 0


def receive_chunk(session: ShootSession, *, upload_id: str, offset: int, total: int, kind: str, chunk) -> int:
    """یک تکه را به آخرِ فایل می‌چسباند و اندازهٔ تازه را برمی‌گرداند.

    تکهٔ تکراری یا جاافتاده ⇐ ۴۰۹ با «چقدر رسیده» تا گوشی از همان‌جا ادامه دهد (اینترنتِ قطع‌ووصل)."""
    limit = VIDEO_MAX_BYTES if kind == ShootTake.Kind.VIDEO else PHOTO_MAX_BYTES
    if total <= 0 or total > limit:
        raise ShootError(f"حجمِ فایل مجاز نیست (حداکثر {limit // (1024 * 1024)} مگابایت).", "too_big")
    if chunk is None or chunk.size <= 0 or chunk.size > CHUNK_MAX_BYTES:
        raise ShootError("تکهٔ آپلود خالی یا بزرگ است.", "bad_chunk")
    p = _part(session, upload_id)
    have = p.stat().st_size if p.is_file() else 0
    if offset != have:
        raise ShootError("این تکه با چیزی که رسیده جور نیست.", "offset", 409, received=have)
    if offset + chunk.size > total:
        raise ShootError("تکه از اندازهٔ کلِ فایل بیرون می‌زند.", "bad_chunk")
    if offset == 0:
        if kind == ShootTake.Kind.VIDEO and media.disk_free() < media.MIN_FREE_BYTES + total:
            raise ShootError("جای خالیِ سرور برای ویدیو کم است؛ جلسه‌های قدیمی را پاک کنید یا ویدیوی کوتاه‌تر بگیرید.",
                             "disk_full", 507)
        if media.dir_size(media.abs_path(session.dir_rel)) + total > media.SESSION_MAX_BYTES:
            raise ShootError("فضای این جلسه پر شده (۱٫۵ گیگ)؛ برداشت‌های ردشده را پاک کنید.", "session_full", 507)
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "ab") as fh:
        for piece in chunk.chunks():
            fh.write(piece)
    return p.stat().st_size


def _next_name(session: ShootSession, shot: str, suffix: str) -> str:
    """نامِ فایلِ برداشتِ بعدی برای یک نما (شمارهٔ ترتیبی + پسوند).
    ورودی: session: ShootSession، shot: str، suffix: str؛ خروجی: str.
    فراخوانی‌ها: media.abs_path.
    """
    n = session.takes.filter(shot=shot).count() + 1
    base = f"{session.dir_rel}/takes/{shot}_{n}"
    while media.abs_path(base + suffix).exists():
        n += 1
        base = f"{session.dir_rel}/takes/{shot}_{n}"
    return base


def finalize(session: ShootSession, *, upload_id: str, shot_key: str, kind: str, name: str, mode: str,
             vision: bool = True) -> ShootTake:
    """آپلودِ کامل‌شده را به «برداشت» تبدیل می‌کند: عکس یا ویدیو (بر پایهٔ kind) و ردیفِ ShootTake را می‌سازد.
    ورودی: session: ShootSession، upload_id: str، shot_key: str، kind: str، name: str، mode:
    str، vision: bool = True؛ خروجی: ShootTake.
    اثر: نوشتن/حذفِ فایل یا پوشه؛ خطا: ShootError؛ فراخوانی‌ها: find_shot، _part، ShootError،
    _finalize_video، part.unlink، _finalize_photo.
    """
    shot = find_shot(session.plan, shot_key)
    if shot is None or shot.get("kind") != kind:
        raise ShootError("این زاویه/نما در برنامه نیست؛ صفحه را تازه کنید.", "no_shot")
    part = _part(session, upload_id)
    if not part.is_file():
        raise ShootError("فایلِ آپلود پیدا نشد.", "no_upload")
    try:
        if kind == ShootTake.Kind.PHOTO:
            return _finalize_photo(session, part, shot, mode, vision)
        return _finalize_video(session, part, shot, mode, name)
    finally:
        part.unlink(missing_ok=True)


def cutout_rel(session, take) -> str:
    """نشانیِ نسبیِ نسخهٔ بی‌پس‌زمینهٔ یک برداشت (PNG). ورودی: جلسه، برداشت؛ خروجی: str."""
    return f"{session.dir_rel}/takes/{take.shot}_cut_{take.pk}.png"


def _ready_cutout(img: Image.Image) -> Image.Image | None:
    """عکسی که خودش بی‌پس‌زمینه است (PNG/WebP ِ شفافِ آمادهٔ محصول) ⇒ همان عکس با شفافیتش؛ وگرنه None.

    آزمونِ دو فروشگاه (۱۴۰۵/۱۰/۰۵): شفافیتِ عکسِ محصولِ اباوان دور ریخته می‌شد؛ محصول روی مربعِ سیاه با لبهٔ شطرنجی نشست، «تاریک است» گرفت و پوستر برای
    برداشتنِ پس‌زمینه‌ای که نبود منتظرِ سرورِ پردازش می‌ماند. ورودی: عکسِ بازشده؛ خروجی: RGBA یا None (سوژه باید ۳ تا ۹۵٪ِ قاب باشد)."""
    if img.mode not in ("RGBA", "LA", "PA") and "transparency" not in img.info:
        return None
    rgba = img.convert("RGBA")
    hist = rgba.getchannel("A").histogram()
    solid = sum(hist[200:]) / max(1, rgba.width * rgba.height)
    return rgba if 0.03 <= solid <= 0.95 and sum(hist[:16]) else None


def _finalize_photo(session, part: Path, shot: dict, mode: str, vision: bool) -> ShootTake:
    """عکسِ برداشت را پردازش می‌کند: کوچک‌کردن تا PHOTO_MAX_SIDE، تامنیل، امتیازدهی (و اختیاری بینایشِ هوش‌مصنوعی).
    ورودی: session، part: Path، shot: dict، mode: str، vision: bool؛ خروجی: ShootTake.
    اثر: نوشتن در دیتابیس؛ نوشتن/حذفِ فایل یا پوشه؛ مدل‌ها: ShootTake؛ خطا: ShootError؛
    فراخوانی‌ها: _next_name، media.abs_path، parent.mkdir، img.save، thumb.thumbnail،
    thumb.save.
    """
    try:
        img = Image.open(part)
        img.load()
        img = ImageOps.exif_transpose(img)
        ready = _ready_cutout(img)
        img = flatten(img, (255, 255, 255))
    except Exception as exc:  # noqa: BLE001
        raise ShootError("این عکس خوانده نشد؛ در تنظیماتِ دوربین قالبِ JPEG («سازگارترین») را انتخاب کنید.",
                         "bad_image") from exc
    if max(img.size) > PHOTO_MAX_SIDE:
        img.thumbnail((PHOTO_MAX_SIDE, PHOTO_MAX_SIDE), Image.Resampling.LANCZOS)
    base = _next_name(session, shot["key"], ".jpg")
    out = media.abs_path(base + ".jpg")
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out, "JPEG", quality=92, optimize=True)      # بی EXIF (مکانِ عکس نشت نمی‌کند)
    thumb = img.copy()
    thumb.thumbnail((THUMB_SIDE, THUMB_SIDE))
    thumb.save(media.abs_path(base + "_t.jpg"), "JPEG", quality=82)
    metrics = checks.photo_metrics(img)
    result = checks.judge_photo(metrics, shot.get("check"))
    vis, outage = None, False
    if vision and result["ok"]:
        vis, outage = checks.vision_probe(session.store, img, product_name=session.product.name, shot=shot)
        result = checks.merge_vision(result, vis)
    take = ShootTake.objects.create(
        session=session, shot=shot["key"], kind=ShootTake.Kind.PHOTO, file=base + ".jpg", thumb=base + "_t.jpg",
        mime="image/jpeg", size=out.stat().st_size, width=img.width, height=img.height, mode=mode[:12],
        checks={"problems": checks.clean_problems(result["problems"]), "metrics": metrics, "vision": vis,
                "summary": checks.summary(result), "where": "سرورِ سایت" + (" + هوش مصنوعیِ بینایی" if vis else "")},
        ok=result["ok"], accepted=result["ok"], score=result["score"])
    if ready is not None:
        rel = cutout_rel(session, take)
        ready.thumbnail((PHOTO_MAX_SIDE, PHOTO_MAX_SIDE), Image.Resampling.LANCZOS)
        ready.save(media.abs_path(rel))
        take.checks = dict(take.checks) | {"cutout": rel, "cutout_by": "upload"}
        take.save(update_fields=["checks", "updated_at"])
    if vision and result["ok"] and vis is None and outage:
        _queue_vision(session, take)
    return take


VISION_QUEUED_TEXT = "بررسیِ «محصول پیداست؟» با هوش مصنوعی «در صفِ سرورِ پردازش» ماند؛ نتیجه خودکار به همین برداشت اضافه می‌شود."


def _queue_vision(session, take) -> None:
    """مدلِ بینایی نیست ولی «با صبر درست می‌شود» ⇒ برداشت همین الان با وارسیِ اندازه‌ها ثبت شده؛ بررسیِ «محصول پیداست؟» در صفِ ماندگار."""
    try:
        from apps.compute import deferred

        ticket = deferred.defer("shoot.vision", session.store, {"take_id": take.pk}, user=session.created_by, reason=VISION_QUEUED_TEXT)
    except Exception as exc:  # noqa: BLE001 — صف نباید ثبتِ برداشت را بخواباند
        logger.warning("shoot: could not queue the vision check of take %s: %s", take.pk, exc)
        return
    if not ticket:
        return
    c = dict(take.checks or {})
    c.update(vision_pending=True, summary_base=c.get("summary", ""), queued={"uid": ticket["uid"], "message": ticket["message"]})
    c["summary"] = (str(c.get("summary") or "") + " " + VISION_QUEUED_TEXT).strip()
    c["where"] = "سرورِ سایت؛ بررسیِ هوش مصنوعی در صفِ سرورِ پردازش"
    take.checks = c
    take.save(update_fields=["checks", "updated_at"])


def deferred_vision(store, *, take_id: int, _user_id=None) -> dict:
    """اجرای صف‌دار (compute.deferred): همان «محصول پیداست؟» با مدلِ بینایی؛ نتیجه با وارسیِ اندازه‌ها یکی می‌شود. مدل هنوز نیست ⇒ در صف می‌ماند."""
    take = ShootTake.objects.select_related("session", "session__product", "session__store").filter(pk=take_id).first()
    if take is None or not (take.checks or {}).get("vision_pending"):
        return {"done": True, "skipped": True}
    session = take.session
    shot = find_shot(session.plan, take.shot)
    path = media.abs_path(take.file)
    if shot is None or not path.is_file():
        _end_vision(take, None)
        return {"done": True, "skipped": True}
    try:
        img = Image.open(path)
        img.load()
        img = img.convert("RGB")
    except Exception:  # noqa: BLE001
        _end_vision(take, None)
        return {"done": True, "skipped": True}
    vis, outage = checks.vision_probe(session.store, img, product_name=session.product.name, shot=shot, use_flag=False)
    if vis is None and outage:
        from apps.compute import deferred

        raise deferred.StillDown("مدلِ بینایی هنوز در دسترس نیست.")
    _end_vision(take, vis)
    return {"done": True, "vision": bool(vis), "ok": take.ok}


def _end_vision(take: ShootTake, vis: dict | None, *, note: str = "") -> None:
    """نتیجهٔ دیرهنگامِ مدلِ بینایی را روی برداشت می‌نشاند (یا فقط نشانهٔ «در صف» را برمی‌دارد)."""
    c = dict(take.checks or {})
    base_summary = c.pop("summary_base", None)
    c.pop("queued", None)
    c["vision_pending"] = False
    result = {"ok": bool(take.ok), "score": float(take.score or 0),
              "problems": [{"code": p.get("code", ""), "message": p.get("message", ""), "weight": 0} for p in (c.get("problems") or [])]}
    merged = checks.merge_vision(result, vis)
    c["problems"] = checks.clean_problems(merged["problems"])
    c["vision"] = vis
    c["summary"] = checks.summary(merged) if vis else (base_summary or c.get("summary", ""))
    c["where"] = "سرورِ سایت" + (" + هوش مصنوعیِ بینایی (دیرهنگام، پس از روشن شدنِ سرور)" if vis else "") + (("؛ " + note) if note else "")
    take.checks = c
    take.ok, take.score = merged["ok"], merged["score"]
    if take.saved_image_id is None:                      # عکسی که همین الان در محصول ذخیره نشده؛ ذخیره‌شده را دست نمی‌زنیم
        take.accepted = bool(take.accepted and merged["ok"])
    take.save(update_fields=["checks", "ok", "score", "accepted", "updated_at"])


def on_vision_end(store, *, state: str = "", message: str = "", take_id=None, **_params) -> None:
    """برگهٔ صف لغو/منقضی/ناموفق شد ⇒ برداشت با «در صف…» بی‌پایان نماند (وارسیِ اندازه‌ها سرجایش است)."""
    take = ShootTake.objects.filter(pk=take_id).first() if take_id else None
    if take is None or not (take.checks or {}).get("vision_pending"):
        return
    _end_vision(take, None, note="بررسیِ هوش مصنوعی انجام نشد")


def _finalize_video(session, part: Path, shot: dict, mode: str, name: str) -> ShootTake:
    """ویدیوی برداشت را با ffmpeg پردازش می‌کند: بررسی، پیش‌نمایش و تامنیل؛ خطا ⇒ پیامِ فارسی.
    ورودی: session، part: Path، shot: dict، mode: str، name: str؛ خروجی: ShootTake.
    اثر: نوشتن در دیتابیس؛ نوشتن/حذفِ فایل یا پوشه؛ مدل‌ها: ShootTake؛ خطا: ShootError؛
    فراخوانی‌ها: _next_name، media.abs_path، parent.mkdir، shutil.move، checks.judge_video،
    objects.create.
    """
    from services.video.ffmpeg import VideoProcessingError

    suffix = Path(name or "").suffix.lower()
    if suffix not in VIDEO_SUFFIXES:
        suffix = ".mp4"
    base = _next_name(session, shot["key"], suffix)
    out = media.abs_path(base + suffix)
    out.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(part), out)
    work = media.abs_path(f"{session.dir_rel}/work/check")
    try:
        metrics = checks.video_metrics(out, work)
        mid = max(0.0, min(float(metrics["duration"] or 0) / 2, 3.0))
        media.run_ff(["-y", "-ss", f"{mid:.2f}", "-i", out, "-frames:v", "1", "-vf", "scale=480:-2",
                      media.abs_path(base + "_t.jpg")], timeout=120)
        media.run_ff(["-y", "-i", out, "-t", "20", "-vf", "scale=-2:480,format=yuv420p", "-c:v", "libx264",
                      "-preset", "ultrafast", "-crf", "30", "-an", "-movflags", "+faststart",
                      media.abs_path(base + "_p.mp4")], timeout=300)
    except VideoProcessingError as exc:
        out.unlink(missing_ok=True)
        raise ShootError("این ویدیو خوانده نشد: " + str(exc)[:200], "bad_video") from exc
    result = checks.judge_video(metrics, shot.get("check"))
    return ShootTake.objects.create(
        session=session, shot=shot["key"], kind=ShootTake.Kind.VIDEO, file=base + suffix, thumb=base + "_t.jpg",
        preview=base + "_p.mp4", mime={".webm": "video/webm", ".mov": "video/quicktime"}.get(suffix, "video/mp4"),
        size=out.stat().st_size, width=metrics.get("width") or 0, height=metrics.get("height") or 0,
        duration=float(metrics.get("duration") or 0), mode=mode[:12],
        checks={"problems": checks.clean_problems(result["problems"]), "metrics": metrics,
                "summary": checks.summary(result), "where": "سرورِ سایت (ffmpeg)"},
        ok=result["ok"], accepted=result["ok"], score=result["score"])


def delete_take(take: ShootTake) -> None:
    """برداشت را با فایل‌ها، تامنیل و پیش‌نمایشش پاک می‌کند.
    ورودی: take: ShootTake.
    اثر: نوشتن/حذفِ فایل یا پوشه؛ فراخوانی‌ها: take.delete، unlink، media.abs_path.
    """
    for rel in (take.file, take.thumb, take.preview, (take.checks or {}).get("cutout")):
        if rel:
            media.abs_path(rel).unlink(missing_ok=True)
    take.delete()


def best_take(session: ShootSession, shot_key: str) -> ShootTake | None:
    """بهترین برداشتِ پذیرفته‌شدهٔ یک نما (بیشترین امتیاز، سپس تازه‌ترین)؛ نبود ⇒ None.
    ورودی: session: ShootSession، shot_key: str؛ خروجی: ShootTake | None.
    برمی‌گرداند: session.takes.filter (shot=shot_key, accepted=True).order_by ('-score',
    '-created_at').first ()
    """
    return session.takes.filter(shot=shot_key, accepted=True).order_by("-score", "-created_at").first()


# ───────────────────────────── ذخیره در محصول

def save_photos_to_product(session: ShootSession) -> list[int]:
    """بهترین عکسِ پذیرفتهٔ هر زاویه، به ترتیبِ برنامه ⇐ عکس‌های محصول. دوباره زدن تکراری نمی‌سازد."""
    from apps.products.models import ProductImage

    product = session.product
    order = (product.images.aggregate(m=Max("order"))["m"] or 0) + 1
    has_main = product.images.filter(is_main=True).exists()
    made = []
    for shot in session.plan.get("photos") or []:
        take = best_take(session, shot["key"])
        if take is None:
            continue
        if take.saved_image_id and ProductImage.objects.filter(pk=take.saved_image_id, product=product).exists():
            continue
        path = media.abs_path(take.file)
        if not path.is_file():
            continue
        with open(path, "rb") as fh:
            image = product.images.create(
                image=File(fh, name=f"shoot_{session.pk}_{shot.get('angle', shot['key'])}.jpg"),
                is_main=not has_main and not made, alt_text=f"{product.name} — {shot.get('title', '')}"[:200],
                order=order)
        order += 1
        take.saved_image_id = image.pk
        take.save(update_fields=["saved_image_id", "updated_at"])
        made.append(image.pk)
    return made


# ───────────────────────────── خروجی‌ها

def new_output(session: ShootSession, *, kind: str, aspect: str, template: str, options: dict) -> ShootOutput:
    """ردیفِ خروجیِ تازه (ShootOutput) با شمارهٔ نسخهٔ بعدی برای جلسه می‌سازد.
    ورودی: session: ShootSession، kind: str، aspect: str، template: str، options: dict؛ خروجی:
    ShootOutput.
    """
    version = (session.outputs.filter(kind=kind).aggregate(m=Max("version"))["m"] or 0) + 1
    return ShootOutput.objects.create(session=session, kind=kind, aspect=aspect, template=template[:20],
                                      options=options, version=version, message="در صف")


def set_output(output: ShootOutput, **fields) -> None:
    """فیلدها را روی خروجی می‌گذارد و همراه updated_at ذخیره می‌کند.
    ورودی: output: ShootOutput، **fields.
    """
    for k, v in fields.items():
        setattr(output, k, v)
    output.save(update_fields=list(fields) + ["updated_at"])


def delete_output(output: ShootOutput) -> None:
    """خروجی را با فایل و تامنیلش پاک می‌کند.
    ورودی: output: ShootOutput.
    اثر: نوشتن/حذفِ فایل یا پوشه؛ فراخوانی‌ها: output.delete، unlink، media.abs_path.
    """
    for rel in (output.file, output.thumb):
        if rel:
            media.abs_path(rel).unlink(missing_ok=True)
    output.delete()


def _ready_file(output: ShootOutput) -> Path:
    """مسیرِ فایلِ خروجیِ آماده؛ آماده نبودن یا فایلِ گمشده ⇒ خطا.
    ورودی: output: ShootOutput؛ خروجی: Path.
    خطا: ShootError؛ فراخوانی‌ها: media.abs_path، ShootError.
    """
    if output.state != ShootOutput.State.READY or not output.file:
        raise ShootError("این خروجی هنوز آماده نیست.", "not_ready")
    p = media.abs_path(output.file)
    if not p.is_file():
        raise ShootError("فایلِ خروجی پیدا نشد.", "missing")
    return p


def output_to_product(output: ShootOutput) -> dict:
    """پوستر ⇐ عکسِ محصول؛ ویدیو ⇐ «ویدیوهای آپلودشده»ِ همان محصول (در ادیتورِ ویدیو)."""
    path = _ready_file(output)
    session = output.session
    product = session.product
    saved = dict(output.saved or {})
    if output.kind == ShootOutput.Kind.POSTER:
        with open(path, "rb") as fh:
            image = product.images.create(
                image=File(fh, name=f"poster_{session.pk}_{output.version}_{output.aspect.replace(':', 'x')}.jpg"),
                alt_text=f"پوسترِ {product.name}"[:200],
                order=(product.images.aggregate(m=Max("order"))["m"] or 0) + 1)
        saved["product_images"] = (saved.get("product_images") or []) + [image.pk]
        set_output(output, saved=saved)
        return {"product_image": image.pk}
    return output_to_editor(output)


def output_to_content(output: ShootOutput) -> dict:
    """پوستر ⇐ «تصویرِ ساخته‌شده» (پوسترِ تبلیغاتی: در استودیو، کپشن و کمپین انتخاب‌شدنی)؛ ویدیو ⇐ ادیتورِ ویدیو."""
    if output.kind == ShootOutput.Kind.VIDEO:
        return output_to_editor(output)
    from apps.content.models import GeneratedImage

    path = _ready_file(output)
    session = output.session
    with open(path, "rb") as fh:
        gi = GeneratedImage.objects.create(
            store=session.store, product=session.product, kind=GeneratedImage.Kind.POSTER,
            concept=f"فیلم‌برداریِ هدایت‌شده: پوستر {output.aspect} — نسخهٔ {output.version}"[:500],
            style=output.template, workflow_version="guided-shoot",
            image=File(fh, name=f"shoot_poster_{session.pk}_{output.pk}.jpg"),
            metadata={"source": "guided_shoot", "session": session.pk, "output": output.pk,
                      "aspect": output.aspect, "template": output.template})
    saved = dict(output.saved or {})
    saved["generated_images"] = (saved.get("generated_images") or []) + [gi.pk]
    set_output(output, saved=saved)
    return {"generated_image": gi.pk}


def output_to_editor(output: ShootOutput) -> dict:
    """خروجیِ آماده را به ویرایشگرِ ویدیو می‌فرستد: UploadedVideo می‌سازد و تحلیلش را صف می‌کند.
    ورودی: output: ShootOutput؛ خروجی: dict.
    اثر: نوشتن در دیتابیس؛ مدل‌ها: Job، UploadedVideo؛ فراخوانی‌ها: _ready_file، objects.create،
    dispatch_job، set_output، File.
    """
    from apps.content.models import UploadedVideo
    from apps.content.tasks_editing import analyze_upload_task
    from apps.jobs.models import Job
    from apps.jobs.services import dispatch_job

    path = _ready_file(output)
    session = output.session
    saved = dict(output.saved or {})
    if saved.get("uploaded_videos"):
        return {"uploaded_video": saved["uploaded_videos"][-1], "existing": True}
    with open(path, "rb") as fh:
        upload = UploadedVideo.objects.create(
            store=session.store, product=session.product,
            title=f"تبلیغِ {session.product.name} ({output.aspect}، نسخهٔ {output.version})"[:200],
            video=File(fh, name=f"shoot_{session.pk}_{output.pk}.mp4"))
    job = Job.objects.create(store=session.store, type=Job.Type.VIDEO_ANALYSIS, context={"upload_id": upload.pk})
    dispatch_job(job, analyze_upload_task, job.id, upload.pk)
    saved["uploaded_videos"] = [upload.pk]
    set_output(output, saved=saved)
    return {"uploaded_video": upload.pk}


# ───────────────────────────── برای پنل

def take_dict(t: ShootTake) -> dict:
    """یک برداشت را برای API به dict تبدیل می‌کند.
    ورودی: t: ShootTake؛ خروجی: dict.
    فراخوانی‌ها: media.url.
    """
    return {
        "id": t.pk, "shot": t.shot, "kind": t.kind, "url": media.url(t.file), "thumb": media.url(t.thumb),
        "preview": media.url(t.preview), "ok": t.ok, "accepted": t.accepted, "score": t.score,
        "duration": t.duration, "width": t.width, "height": t.height, "mode": t.mode, "size": t.size,
        "problems": (t.checks or {}).get("problems") or [], "summary": (t.checks or {}).get("summary") or "",
        "vision": (t.checks or {}).get("vision"), "where": (t.checks or {}).get("where") or "",
        "vision_pending": bool((t.checks or {}).get("vision_pending")),
        "saved_image_id": t.saved_image_id, "created_at": t.created_at,
    }


def _expire_stale(output: ShootOutput) -> None:
    """خروجیِ منتظر/در حالِ اجرا که بیش از مهلت مانده را FAILED می‌کند (تا برای همیشه معلق نماند).
    ورودی: output: ShootOutput.
    فراخوانی‌ها: set_output.
    """
    if output.state in (ShootOutput.State.QUEUED, ShootOutput.State.RUNNING) and \
            timezone.now() - output.updated_at > timedelta(minutes=STALE_MINUTES):
        set_output(output, state=ShootOutput.State.FAILED, message="ناموفق",
                   error="کار بیش از ۳۰ دقیقه بی‌خبر ماند (احتمالاً سرویس بازنشانی شد). دوباره بسازید.")


def output_dict(o: ShootOutput) -> dict:
    """یک خروجی را برای API به dict تبدیل می‌کند (اول خروجیِ کهنه را منقضی می‌کند). (دیکشنری)
    ورودی: o: ShootOutput؛ خروجی: dict.
    فراخوانی‌ها: _expire_stale، media.url.
    """
    _expire_stale(o)
    return {
        "id": o.pk, "kind": o.kind, "aspect": o.aspect, "version": o.version, "template": o.template,
        "options": o.options, "state": o.state, "progress": o.progress, "message": o.message, "error": o.error,
        "url": media.url(o.file), "thumb": media.url(o.thumb), "stats": o.stats, "saved": o.saved,
        "created_at": o.created_at,
    }


def _product_thumb(product) -> str | None:
    """نشانیِ اولین تصویرِ محصول برای نمایش؛ بدونِ تصویر ⇒ None.
    ورودی: product؛ خروجی: str | None.
    """
    first = product.images.first()
    return first.image.url if first else None


def session_dict(s: ShootSession, *, full: bool = True) -> dict:
    """جلسه را برای API به dict تبدیل می‌کند؛ full=False ⇒ نسخهٔ سبکِ فهرست. (دیکشنری)
    ورودی: s: ShootSession، full: bool = True؛ خروجی: dict. قیمتِ محصولِ «استعلام قیمت» `null` است (نه «0.00») و `price_inquiry` پرچمش.
    فراخوانی‌ها: _product_thumb، take_dict، output_dict.
    """
    out = {
        "id": s.pk, "purpose": s.purpose, "state": s.state, "plan_source": s.plan_source, "message": s.message,
        "error": s.error, "created_at": s.created_at, "updated_at": s.updated_at,
        "product": {"id": s.product_id, "name": s.product.name,
                    "price": None if product_is_inquiry(s.product) else str(s.product.price),  # «استعلام قیمت»: null، نه «0.00»
                    "price_inquiry": product_is_inquiry(s.product),
                    "thumb": _product_thumb(s.product)},
    }
    if not full:
        takes = list(s.takes.all())
        out["counts"] = {"takes": len(takes), "accepted_shots": len({t.shot for t in takes if t.accepted}),
                         "shots": len(s.plan.get("photos") or []) + len(s.plan.get("video") or []),
                         "outputs": s.outputs.filter(state=ShootOutput.State.READY).count()}
        return out
    out.update({
        "plan": s.plan, "voice": s.voice or {},
        "takes": [take_dict(t) for t in s.takes.all()],
        "outputs": [output_dict(o) for o in s.outputs.all()],
    })
    return out


def media_free_note() -> str:
    """متنِ فارسیِ «N گیگ جای خالی» از فضای آزادِ دیسکِ رسانه.
    خروجی: str.
    """
    free = media.disk_free()
    return f"{free / 1e9:.1f}".replace(".", "٫") + " گیگ جای خالی"


def safe_remove(path: Path) -> None:
    """فایل را اگر هست پاک می‌کند و هرگز خطا نمی‌دهد.
    ورودی: path: Path.
    اثر: نوشتن/حذفِ فایل یا پوشه.
    """
    try:
        os.remove(path)
    except OSError:
        pass
