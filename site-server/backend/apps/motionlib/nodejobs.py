"""کارهای سنگین روی سرورِ پردازش (Blender بی‌سر) از راهِ صفِ ماندگارِ compute.

نوعِ کارها (پیشوندِ motionlib. — عاملِ گره باید processing/motionlib_jobs.py را داشته باشد):
  * motionlib.ingest_model   مدلِ بارگذاری‌شده ⇒ وارسی، (در صورتِ لزوم) اسکلت‌گذاریِ خودکار، GLBِ نرمال + پیش‌نمایشِ سبک + بندانگشتی.
  * motionlib.ingest_motion  FBX/blend ⇒ کلیپ‌های NM-H22 (همان زنجیرهٔ پاک‌سازیِ سایت).
  * motionlib.import_blend   فایلِ .blend ⇒ مدل‌ها + حرکت‌ها (هر action یک کلیپ).
  * motionlib.export         مدل + حرکت‌ها ⇒ .blend / .glb / .fbx / بستهٔ رُبلاکس (+ بازخوانیِ اعتبارسنج در Blender).
  * motionlib.preview        پیش‌نمایشِ ویدیوییِ یک کلیپ روی مانکنِ کتابخانه.
اگر گره خاموش باشد کار «ماندگار» صف می‌ماند (هیچ‌چیز منتظرش نمی‌شود)؛ ``sync_pending`` (Celery هر دقیقه + هنگامِ خواندنِ API)
نتیجه را وارد دیتابیس می‌کند. فایل‌های سنگین فقط روی گره می‌مانند؛ به سایت فقط فراداده، GLBِ سبک و بندانگشتی برمی‌گردد.

نمادهای اصلی: KINDS، node_status، queued_text، submit_model، submit_motion، submit_blend، submit_export، submit_preview، sync_job، sync_pending.
"""
from __future__ import annotations

import json
import logging
import os
import tempfile

from django.utils import timezone

from . import storage
from .models import AssetJob, CharacterModel, MotionClip

logger = logging.getLogger(__name__)

#: کمترین مثلثِ معقول برای یک انسان‌نما (پشتیبانِ سمتِ سایت وقتی گزارشِ گره «shape_check» ندارد)
MIN_HUMANOID_TRIS = 200
NOT_HUMANOID_TEXT = "شکلِ این مدل انسان‌نما نیست؛ اسکلتِ انسان رویش گذاشته نشد. برای حرکت‌دادن یک مدلِ انسان‌نما (ایستاده، ژستِ T یا A) بارگذاری کنید."

KINDS = ("motionlib.ingest_model", "motionlib.ingest_motion", "motionlib.import_blend", "motionlib.export", "motionlib.preview")
NODE_OFF_TEXT = "سرورِ پردازش خاموش است؛ کار در صفِ ماندگار می‌ماند و با روشن‌شدنِ آن خودکار انجام می‌شود."
NODE_READY_TEXT = "در صفِ سرورِ پردازش (آنلاین است)؛ به‌زودی شروع می‌شود."
NODE_OLD_TEXT = "سرورِ پردازش آنلاین است ولی هنوز نسخهٔ تازهٔ کتابخانهٔ حرکت را ندارد (خودش به‌روز می‌شود)؛ کار در صف می‌ماند."
#: فایل‌هایی که عاملِ قدیمی ساخته و هندسه‌شان سنجیده نشده
OLD_ROBLOX_TEXT = "این بستهٔ رُبلاکس با نسخهٔ قدیمی ساخته شده و شکلش خراب است؛ دیگر دانلود نمی‌شود. همین خروجی را دوباره بسازید."
OLD_FILES_TEXT = "این فایل‌ها با نسخهٔ قدیمی ساخته شده‌اند و سالم‌بودنشان هنگامِ حرکت سنجیده نشده است؛ اگر پوستِ مدل موقعِ راه‌رفتن کش می‌آید، دوباره بسازید."
CLAIMED_TEXT = "سرورِ پردازش کار را برداشت؛ به‌زودی شروع می‌شود."


def node_status() -> dict:
    """وضعیتِ سرورِ پردازش برای کارهای motionlib. خروجی: {online: تعدادِ گره‌های آنلاین، ready: تعدادِ گره‌های دارای ماژول، text: متنِ فارسی}.

    گره «آماده» است اگر آنلاین باشد، kind ِ motionlib.export را در capabilities اعلام کرده باشد و ماژولش قدیمی نباشد (services.MOTIONLIB_EXPORT_MIN). خطای پایگاه‌داده ⇒ «نامعلوم» (بی‌استثنا)."""
    try:
        SV = _sv()
        nodes = SV.online_nodes()
        ok = [n for n in nodes if "motionlib.export" in ((n.capabilities or {}).get("kinds") or [])
              and not SV._older_than((SV.caps_of(n).get("motionlib") or {}).get("version"), SV.MOTIONLIB_EXPORT_MIN)]
        text = "آماده" if ok else ("آنلاین ولی بدونِ نسخهٔ تازهٔ کتابخانهٔ حرکت" if nodes else "خاموش — کارها در صف می‌مانند")
        return {"online": len(nodes), "ready": len(ok), "text": text}
    except Exception:  # noqa: BLE001
        return {"online": 0, "ready": 0, "text": "نامعلوم"}


def queued_text(st: dict | None = None) -> str:
    """پیامِ کارِ در صف بر پایهٔ وضعیتِ واقعیِ گره (نه همیشه «خاموش است»). ورودی: خروجیِ node_status (اختیاری). خروجی: متنِ فارسی."""
    st = st if st is not None else node_status()
    if st.get("ready"):
        return NODE_READY_TEXT
    if st.get("online"):
        return NODE_OLD_TEXT
    return NODE_OFF_TEXT


def _sv():
    """ماژولِ سرویسِ compute (واردسازیِ تنبل تا بارِ اولیه سبک بماند)."""
    from apps.compute import services as SV
    return SV


def _enqueue(kind: str, payload: dict, files: dict, store, **kw):
    """کار را ماندگار در صفِ compute می‌گذارد (enqueue_durable). خروجی: ComputeJob. خطا: ComputeUnavailable."""
    SV = _sv()
    return SV.enqueue_durable(kind, payload, files, store=store, origin="motionlib", category="motionlib", priority=kw.pop("priority", 120),
                              timeout_s=kw.pop("timeout_s", 1800), dedupe=False, **kw)


def _with_tempfile(data: bytes, suffix: str):
    """فایلِ موقت برای کپی به ورودیِ کار؛ مسیر را برمی‌گرداند (پس از enqueue حذف کنید)."""
    fd, p = tempfile.mkstemp(suffix=suffix, prefix="motionlib-")
    with os.fdopen(fd, "wb") as fh:
        fh.write(data)
    return p


def _record(kind, store, user, payload, cj, model=None, clip=None, message="") -> AssetJob:
    """ردیفِ AssetJob را برای یک کارِ compute می‌سازد."""
    return AssetJob.objects.create(uid=str(cj.uid), kind=kind, store=store, user=user, model=model, clip=clip, payload=payload, status="queued",
                                   message=message or (cj.message or queued_text()))


def _fail_submit(kind, store, user, payload, exc, model=None, clip=None) -> AssetJob:
    """وقتی صف‌گذاری ممکن نیست (هیچ گره‌ای ثبت نشده) کار «ناموفق» ثبت می‌شود با پیامِ روشن."""
    return AssetJob.objects.create(kind=kind, store=store, user=user, model=model, clip=clip, payload=payload, status="failed", message=str(exc)[:300],
                                   error=str(exc), finished_at=timezone.now())


def submit_model(m: CharacterModel, store, user, data: bytes, filename: str, autorig: bool = True) -> AssetJob:
    """وارسی/اسکلت‌گذاریِ مدلِ بارگذاری‌شده روی گره."""
    ext = os.path.splitext(filename)[1].lower() or ".glb"
    payload = {"model": m.slug, "model_id": m.pk, "store": store.pk, "ext": ext, "autorig": bool(autorig)}
    p = _with_tempfile(data, ext)
    try:
        cj = _enqueue("motionlib.ingest_model", payload, {"model" + ext: p}, store)
        return _record("ingest_model", store, user, payload, cj, model=m)
    except Exception as e:  # noqa: BLE001
        job = _fail_submit("ingest_model", store, user, payload, e, model=m)
        if m.status != "ready":
            m.status, m.error = "failed", str(e)[:300]
            m.save(update_fields=["status", "error"])
        return job
    finally:
        os.unlink(p)


def submit_motion(store, user, data: bytes, filename: str, *, name: str, category: str, visibility: str, loop: bool) -> AssetJob:
    """FBX/blendِ حرکت ⇒ گره."""
    ext = os.path.splitext(filename)[1].lower()
    payload = {"name": name, "category": category, "visibility": visibility, "loop": bool(loop), "ext": ext, "store": store.pk}
    p = _with_tempfile(data, ext)
    try:
        cj = _enqueue("motionlib.ingest_motion", payload, {"motion" + ext: p}, store)
        return _record("ingest_motion", store, user, payload, cj)
    except Exception as e:  # noqa: BLE001
        return _fail_submit("ingest_motion", store, user, payload, e)
    finally:
        os.unlink(p)


def submit_blend(store, user, data: bytes, filename: str, *, name: str, visibility: str) -> AssetJob:
    """فایلِ .blend ⇒ گره: مدل‌ها و حرکت‌ها هر دو بیرون می‌آیند."""
    payload = {"name": name, "visibility": visibility, "ext": ".blend", "store": store.pk}
    p = _with_tempfile(data, ".blend")
    try:
        cj = _enqueue("motionlib.import_blend", payload, {"file.blend": p}, store)
        return _record("import_blend", store, user, payload, cj)
    except Exception as e:  # noqa: BLE001
        return _fail_submit("import_blend", store, user, payload, e)
    finally:
        os.unlink(p)


def submit_export(store, user, model: CharacterModel, clips: list, formats: list, options: dict) -> AssetJob:
    """خروجی: مدل + کلیپ‌ها ⇒ blend/glb/fbx/roblox روی گره.

    کلیپ‌های NM-Clip (کوچک) و GLBِ مدل (اگر روی سایت هست) به‌صورتِ ورودیِ کار می‌روند؛ نیازی به باقی‌ماندنِ فایل روی گره نیست.
    """
    files, tmp = {}, []
    try:
        meta_clips = []
        for i, c in enumerate(clips):
            blob = storage.read_bytes(c.file)
            if not blob:
                continue
            nm = "clip%02d.nmclip" % i
            p = _with_tempfile(blob, ".nmclip")
            tmp.append(p)
            files[nm] = p
            meta_clips.append({"file": nm, "slug": c.slug, "name": c.name_en or c.name_fa, "loop": c.loopable})
        if model.glb:
            blob = storage.read_bytes(model.glb)
            if blob:
                p = _with_tempfile(blob, ".glb")
                tmp.append(p)
                files["model.glb"] = p
        payload = {"model": model.slug, "model_ref": model.node_ref, "bone_map": model.bone_map, "build_params": model.build_params, "clips": meta_clips,
                   "formats": formats, "options": options, "store": store.pk, "model_has_file": "model.glb" in files, "kind": model.kind}
        try:
            cj = _enqueue("motionlib.export", payload, files, store, priority=110)
            return _record("export", store, user, payload, cj, model=model)
        except Exception as e:  # noqa: BLE001
            return _fail_submit("export", store, user, payload, e, model=model)
    finally:
        for p in tmp:
            try:
                os.unlink(p)
            except OSError:
                pass


def submit_preview(clip: MotionClip, model: CharacterModel) -> AssetJob:
    """ساختِ پیش‌نمایشِ ویدیوییِ کلیپ روی یک مدل (گره)."""
    blob = storage.read_bytes(clip.file)
    mblob = storage.read_bytes(model.glb) if model.glb else None
    if not blob or not mblob:
        raise ValueError("فایلِ کلیپ یا مدل روی سایت نیست.")
    p1, p2 = _with_tempfile(blob, ".nmclip"), _with_tempfile(mblob, ".glb")
    payload = {"clip": clip.slug, "model": model.slug, "bone_map": model.bone_map}
    try:
        cj = _enqueue("motionlib.preview", payload, {"clip.nmclip": p1, "model.glb": p2}, clip.store, priority=160)
        return _record("preview", clip.store, None, payload, cj, clip=clip, model=model)
    except Exception as e:  # noqa: BLE001
        return _fail_submit("preview", clip.store, None, payload, e, clip=clip, model=model)
    finally:
        os.unlink(p1)
        os.unlink(p2)


# ───────────────────────── همگام‌سازیِ نتیجه

def _read_json(cj, name):
    """فایلِ JSON از خروجیِ کار (یا None)."""
    p = _sv().output_path(cj, name)
    if not p.is_file():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _finish_ingest_model(job: AssetJob, cj) -> None:
    """نتیجهٔ ingest_model را روی CharacterModel می‌نشاند."""
    m = job.model
    rep = _read_json(cj, "report.json") or {}
    if m is None:
        return
    if rep.get("error"):
        m.status, m.error = "failed", str(rep["error"])[:400]
        m.save(update_fields=["status", "error"])
        return
    sm = rep.get("summary", {})
    m.triangles = int(sm.get("triangles", m.triangles) or 0)
    m.bones = int(sm.get("bones", m.bones) or 0)
    m.materials = int(sm.get("materials", m.materials) or 0)
    m.textures = int(sm.get("textures", m.textures) or 0)
    from .ingest import normalized_height
    m.height_m = normalized_height(rep.get("height_m") or m.height_m or 0)[0]       # همان یکسان‌سازیِ واحدِ خروجیِ Blender
    m.bone_map = rep.get("bone_map") or m.bone_map
    m.rig_status = rep.get("rig_status", m.rig_status)
    if rep.get("autorigged") and not rep.get("shape_check") and int(sm.get("triangles") or 0) < MIN_HUMANOID_TRIS:
        # عاملِ قدیمی (پیش از ۲٫۴۴) بی‌بررسیِ شکل اسکلت می‌گذاشت؛ مکعب و شیءِ چندمثلثی انسان‌نما نیست
        m.rig_status = "not_humanoid"
        rep.setdefault("warnings", []).append(NOT_HUMANOID_TEXT)
    m.report = {"humanoid": rep.get("humanoid"), "warnings": rep.get("warnings", []), "autorigged": rep.get("autorigged", False), "summary": sm,
                "vrm": rep.get("vrm") or (m.report or {}).get("vrm")}
    prev = _sv().output_path(cj, "preview.glb")
    if prev.is_file():
        m.glb = "models/%s/model.glb" % m.slug
        m.size_bytes = storage.write_bytes(m.glb, prev.read_bytes())
    th = _sv().output_path(cj, "thumb.jpg")
    if th.is_file():
        m.thumb = "models/%s/thumb.jpg" % m.slug
        storage.write_bytes(m.thumb, th.read_bytes())
    m.node_ref = (((cj.result or {}).get("meta") or {}).get("node_ref")) or rep.get("node_ref") or m.node_ref
    m.status = "ready" if m.glb else "failed"
    if not m.glb:
        m.error = "پیش‌نمایشِ مدل ساخته نشد."
    m.save()


def _finish_ingest_motion(job: AssetJob, cj) -> None:
    """کلیپ‌های برگشتیِ ingest_motion/import_blend را به MotionClip تبدیل می‌کند."""
    from . import ingest
    rep = _read_json(cj, "clips.json") or {}
    made = []
    p = job.payload or {}
    items = rep.get("clips", [])[:ingest.LIMITS["clips_per_file"]]
    for it in items:
        f = _sv().output_path(cj, it.get("file", ""))
        if not f.is_file():
            continue
        try:
            label = ingest.clip_label(p.get("name") or "", it.get("name") or "", len(items))
            c = ingest.store_prepared_clip(f.read_bytes(), dict(it, name=label), store=job.store, user=job.user, name=label,
                                           category=p.get("category") or "other", visibility=p.get("visibility") or "private", node_ref=it.get("node_ref", ""))
            made.append(c.slug)
        except ingest.IngestError as e:
            logger.info("motionlib: clip skipped: %s", e)
    job.result = dict(job.result or {}, clips=made, skipped=rep.get("skipped", []))
    if job.kind == "import_blend":
        models = _read_json(cj, "models.json") or {}
        job.result["models"] = models.get("models", [])
        for it in models.get("models", [])[:5]:
            f = _sv().output_path(cj, it.get("file", ""))
            if not f.is_file():
                continue
            try:
                ingest.store_model_from_node(f.read_bytes(), it, store=job.store, user=job.user, visibility=p.get("visibility") or "private")
            except ingest.IngestError as e:
                logger.info("motionlib: blend model skipped: %s", e)


def _finish_export(job: AssetJob, cj) -> None:
    """خروجی‌های export را در نتیجه ثبت می‌کند (دانلود از راهِ API)."""
    rep = _read_json(cj, "report.json") or {}
    outs = [o.get("name") for o in cj.outputs() if o.get("name") and o.get("name") != "report.json"]
    job.result = dict(job.result or {}, files=outs, report=rep, download_base="/api/v1/motionlib/jobs/%d/download/" % job.pk)
    failed = rep.get("failed") or []
    if failed and not outs:
        raise ValueError("هیچ خروجیِ سالمی ساخته نشد: " + " ".join(rep.get("warnings") or [])[:300])


def public_result(job: AssetJob) -> dict:
    """نتیجهٔ کار برای پنل، با نشانه‌گذاریِ خروجی‌های ساختِ قدیم.

    عاملِ پیش از ۲٫۵۰ هندسه را نمی‌سنجید (detail.geometry نیست) و بستهٔ رُبلاکسش همیشه خراب بود ⇒ آن فایل‌ها از files برداشته و check شان ناموفق
    می‌شود؛ پیش از ۲٫۵۱ هم پارگیِ پوست سنجیده نمی‌شد (geometry.torn نیست) ⇒ فایل می‌ماند ولی «قدیمی» نشان داده می‌شود.
    ورودی: job. خروجی: dict ِ تازه با outdated = {removed، files، texts}؛ دیتابیس دست نمی‌خورد."""
    res = dict(job.result or {})
    rep = res.get("report")
    if job.kind != "export" or not isinstance(rep, dict) or not isinstance(rep.get("checks"), list):
        return res
    removed, old, checks = [], [], []
    for c in rep["checks"]:
        c = dict(c)
        name, geo = str(c.get("file") or ""), (c.get("detail") or {}).get("geometry")
        if c.get("ok") and not geo and "_roblox." in name:
            c.update(ok=False, outdated=True)
            removed.append(name)
        elif c.get("ok") and not (geo or {}).get("torn"):
            c["outdated"] = True
            old.append(name)
        checks.append(c)
    if not removed and not old:
        return res
    rep = dict(rep, checks=checks)
    if removed:
        rep.pop("roblox", None)
    res.update(report=rep, files=[f for f in res.get("files") or [] if f not in removed],
               outdated={"removed": removed, "files": old, "texts": ([OLD_ROBLOX_TEXT] if removed else []) + ([OLD_FILES_TEXT] if old else [])})
    return res


def _done_message(job: AssetJob) -> str:
    """پیامِ پایانِ کار؛ اگر عامل فایلی را به‌خاطرِ خرابی کنار گذاشته باشد (report.failed) همان را می‌گوید. ورودی: job. خروجی: str."""
    failed = ((job.result or {}).get("report") or {}).get("failed") or [] if job.kind == "export" else []
    return ("بخشی انجام شد — خراب بود و تحویل داده نشد: %s" % "، ".join(failed))[:300] if failed else "انجام شد"


def _finish_preview(job: AssetJob, cj) -> None:
    """پیش‌نمایشِ ساخته‌شده را روی کلیپ می‌گذارد."""
    c = job.clip
    if c is None:
        return
    mp4 = _sv().output_path(cj, "preview.mp4")
    if mp4.is_file():
        c.preview = "previews/%s.mp4" % c.slug
        storage.write_bytes(c.preview, mp4.read_bytes())
        c.save(update_fields=["preview"])


_FINISH = {"ingest_model": _finish_ingest_model, "ingest_motion": _finish_ingest_motion, "import_blend": _finish_ingest_motion,
           "export": _finish_export, "preview": _finish_preview}


def sync_job(job: AssetJob) -> AssetJob:
    """وضعیتِ کارِ compute را به AssetJob می‌آورد و در پایانِ موفق نتیجه را وارد می‌کند (idempotent)."""
    if job.status in ("done", "failed") or not job.uid:
        return job
    from apps.compute.models import ComputeJob
    cj = ComputeJob.objects.filter(uid=job.uid).first()
    if cj is None:
        job.status, job.error, job.finished_at = "failed", "کارِ compute پیدا نشد.", timezone.now()
        job.save()
        return job
    S = ComputeJob.State
    if cj.state in (S.QUEUED, S.CLAIMED):
        job.status = "queued"
        job.message = (cj.message or (CLAIMED_TEXT if cj.state == S.CLAIMED else queued_text()))[:300]
    elif cj.state == S.RUNNING:
        job.status, job.message = "running", (cj.message or "در حال پردازش")[:300]
    elif cj.state == S.COMPLETED:
        try:
            _FINISH[job.kind](job, cj)
            job.status, job.message = "done", _done_message(job)
        except Exception as e:  # noqa: BLE001
            logger.exception("motionlib: finishing %s failed", job.kind)
            job.status, job.error = "failed", "ثبتِ نتیجه ناموفق بود: %s" % str(e)[:200]
        job.finished_at = timezone.now()
    else:
        job.status, job.error, job.finished_at = "failed", (cj.error or cj.message or "کار لغو یا ناموفق شد")[:500], timezone.now()
        if job.model is not None and job.kind == "ingest_model" and job.model.status != "ready":
            job.model.status, job.model.error = "failed", job.error[:300]
            job.model.save(update_fields=["status", "error"])
    job.save()
    return job


def sync_pending(limit: int = 40) -> int:
    """همهٔ کارهای در جریان را همگام می‌کند. خروجی: تعدادِ کارهایی که وضعیتشان عوض شد."""
    n = 0
    for job in AssetJob.objects.filter(status__in=("queued", "running")).exclude(uid="").order_by("id")[:limit]:
        before = job.status
        sync_job(job)
        if job.status != before:
            n += 1
    return n
