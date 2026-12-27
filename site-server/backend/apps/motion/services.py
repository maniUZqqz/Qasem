"""منطقِ «استودیوی موشن»: ساختنِ رندر، فرستادن به گرهٔ پردازش یا رندرِ سایت، پیگیری و ثبتِ ویدیو در رسانهٔ فروشگاه."""
# ── نقشهٔ فایل (خودکار؛ با تغییرِ ساختار به‌روز کنید) ──
# اجزای اصلی: MotionError، node_status، choose_target، attach_style، materialize، preview_payload، build_job، create،
# brand_with_defaults و 12 مورد دیگر
# وابسته به: compute، compute.models، compute.services، content.models، motion.assets، motion.catalog، motion.custom و
# 10 مورد دیگر
# توسط: mktplan.producers، mktplan.runner، motion.director_bridge، motion.pipeline، motion.plans، motion.qa_browser،
# motion.tasks و 3 مورد دیگر
# آزمون‌ها: motion.tests_api، motion.tests_custom، motion.tests_director_motion، motion.tests_e2e2 و 3 مورد دیگر
from __future__ import annotations

import json
import logging
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from django.conf import settings
from django.utils import timezone

from apps.compute import services as CS
from apps.compute.models import ComputeJob, ComputeNode

from . import assets, catalog, custom, pipeline, runner, safety, sound, specs
from .models import MotionRender

logger = logging.getLogger(__name__)

KIND = "motion.render"
CAPABILITY = "motion_render"
NODE_PRIORITY = 80
NODE_TIMEOUT_S = 3600


class MotionError(ValueError):
    """خطای قابلِ‌نمایش به کاربر (فارسی)."""


# ───────────────────────────────────────────── node / site status

def node_status() -> dict:
    """وضعِ گره‌های توانای رندرِ موشن: چند گره فعال و چند گره آنلاین است.
    خروجی: dict.
    مدل‌ها: ComputeNode؛ فراخوانی‌ها: n.has.
    """
    nodes = list(ComputeNode.objects.filter(enabled=True))
    capable = [n for n in nodes if n.has(CAPABILITY)]
    online_capable = [n for n in capable if n.online]
    info: dict = {}
    for n in online_capable or capable:
        m = (n.capabilities or {}).get("motion")
        if isinstance(m, dict):
            info = m
            break
    if not nodes:
        state, message = "none", "هیچ سرورِ پردازشی ثبت نشده؛ رندر روی سایت انجام می‌شود (محدود)."
    elif online_capable:
        st = info.get("state")
        if st == "ready":
            state, message = "ready", "سرورِ پردازش آماده است."
        elif st == "installing":
            state, message = "installing", info.get("message") or "سرورِ پردازش در حالِ نصبِ ابزارِ موشن است…"
        elif st == "failed":
            state, message = "failed", "نصبِ ابزارِ موشن روی سرورِ پردازش ناموفق بود: " + str(info.get("message") or "")[:200]
        else:
            state, message = "checking", "سرورِ پردازش آنلاین است؛ ابزارِ موشن در حالِ بررسی است…"
    elif capable:
        state, message = "offline", "سرورِ پردازش خاموش است؛ رندر در صف می‌ماند تا روشن شود."
    else:
        state, message = "outdated", "سرورِ پردازش ثبت است ولی نسخه‌اش هنوز موشن را نمی‌شناسد؛ با روشن شدن و به‌روزرسانی، رندر در صف انجام می‌شود."
    # does an online node's installed pack draw the user's own styles («سبکِ تازه»)? Without nodes the site renders with its own (always current) bundle.
    style_def = (not nodes) or any("style_def" in ((n.capabilities or {}).get("motion") or {}).get("features", []) for n in online_capable)
    return {
        "registered": len(nodes), "capable": len(capable), "online": len([n for n in nodes if n.online]),
        "capable_online": len(online_capable), "state": state, "message": message, "detail": info,
        "names": [n.name for n in nodes][:5], "style_def": bool(style_def),
    }


def choose_target(requested: str | None) -> str:
    """رندرِ نهایی منتظرِ گره می‌ماند؛ فقط اگر هیچ گره‌ای ثبت نیست (یا کاربر «رندر روی سایت» را زد) روی سایت می‌رود."""
    if requested == "site":
        return MotionRender.Target.SITE
    if not ComputeNode.objects.filter(enabled=True).exists():
        return MotionRender.Target.SITE
    return MotionRender.Target.NODE


# ───────────────────────────────────────────── building the job

def _slug(s: str) -> str:
    """نامِ امن برای فایل از روی عنوان (نویسه‌های غیرمجاز ⇒ «-»، حداکثر ۴۰ نویسه؛ پیش‌فرض motion).
    ورودی: s: str؛ خروجی: str.
    """
    s = re.sub(r"[^\w؀-ۿ-]+", "-", s or "").strip("-")
    return (s or "motion")[:40]


def attach_style(store, spec: dict) -> dict:
    """سبکِ شخصی («سبکِ تازه») را همراهِ خودِ طرح می‌برد (`spec.style_def`): بستهٔ رندرِ گره و پخش‌کننده نیازی به دانستنِ آن در کاتالوگِ خودشان ندارند.
    سبکِ فروشگاهِ دیگر یا حذف‌شده ⇒ MotionError. سبکِ کاتالوگ بی‌تغییر می‌ماند."""
    sid = str(spec.get("style") or "")
    spec.pop("style_def", None)
    if not custom.parse_id(sid):
        return spec
    if not custom.usable_by(sid, store.pk):
        raise MotionError("این سبک مالِ فروشگاهِ دیگری است و برای این فروشگاه در دسترس نیست.")
    st = catalog.get(sid)
    if not st:
        raise MotionError("سبکِ شخصیِ انتخاب‌شده پیدا نشد (شاید حذف شده است). سبکِ دیگری انتخاب کنید.")
    spec["style_def"] = custom.render_def(st)
    return spec


def materialize(store, spec: dict) -> tuple[dict, dict[str, tuple[bytes, str]]]:
    """spec (با ref ها) ⇒ (spec با «asset:aN» و assets={aN: "@file:aN.ext"}, {aN: (بایت, پسوند)})."""
    refs = specs.asset_refs(spec)
    out = _deepcopy(spec)
    files: dict[str, tuple[bytes, str]] = {}
    names: dict[str, str] = {}
    for i, ref in enumerate(refs, 1):
        try:
            data, ext = assets.load(store, ref)
        except assets.AssetError as exc:
            raise MotionError(str(exc)) from exc
        key = f"a{i}"
        names[ref] = key
        files[key] = (data, ext)

    # هر «جای تصویر» از روی شمای قطعه‌ها (image، before_image، screenshot، image_a، image_b … و overlay ها) به asset:aN می‌رود؛
    # فهرستِ ثابتِ کلیدها نه: قطعهٔ تازه با فیلدِ تصویر (مثلِ «شخصیتِ برند») قبلاً photo:<id> می‌ماند و Remotion آن را نمی‌خواند.
    specs.map_refs(out, lambda v: f"asset:{names[v]}" if v in names else v)
    out["assets"] = {k: f"@file:{k}{files[k][1]}" for k in files}
    out.pop("total_s", None)
    attach_style(store, out)
    return out, files


def _deepcopy(o):
    """کپیِ عمیق از ساختارِ JSON (با رفت‌وبرگشتِ JSON).
    ورودی: o؛ خروجی: نتیجهٔ loads.
    """
    import json

    return json.loads(json.dumps(o))


def preview_payload(store, spec: dict) -> dict:
    """برای پیش‌نمایشِ زندهٔ پنل: spec با data: URI ِ تصویرها."""
    out = _deepcopy(spec)
    out["assets"] = {}
    mapping: dict[str, str] = {}
    for i, ref in enumerate(specs.asset_refs(spec), 1):
        try:
            mapping[ref] = f"a{i}"
            out["assets"][f"a{i}"] = assets.data_uri(store, ref)
        except assets.AssetError as exc:
            raise MotionError(str(exc)) from exc
    specs.map_refs(out, lambda v: f"asset:{mapping[v]}" if v in mapping else v)
    out.pop("total_s", None)
    attach_style(store, out)
    return out


def build_job(render: MotionRender) -> tuple[dict, dict[str, tuple[bytes, str]]]:
    """(job.json بدونِ مسیرها, فایل‌های ورودی). render.mjs همین را می‌خواند."""
    opts = render.options or {}
    quality = str(opts.get("quality") or specs.DEFAULT_QUALITY)
    site = render.target == MotionRender.Target.SITE
    if render.mode == MotionRender.Mode.CODE:
        res = runner.compile_code(render.code)
        if not res.get("ok"):
            raise MotionError("کد کامپایل نشد: " + str(res.get("error")))
        wh = (int(opts.get("width") or 1080), int(opts.get("height") or 1920))
        job = {"composition": "User", "props": {}, "user_js": res["js"], "scale": runner.scale_for(wh, quality, site=site),
               "max_seconds": runner.SITE_MAX_SECONDS if site else specs.MAX_TOTAL_S_NODE}
        return job, {}
    spec = render.spec
    spec, files = materialize(render.store, spec)
    wh = specs.ASPECTS[spec["aspect"]]
    job = {"composition": "Template", "props": {"spec": spec}, "scale": runner.scale_for(wh, quality, site=site),
           "max_seconds": runner.SITE_MAX_SECONDS if site else specs.MAX_TOTAL_S_NODE}
    mix = pipeline.mix_path(render)
    if mix:                      # صدای آماده (گوینده + موسیقی + افکت، -۱۴ LUFS) به‌صورتِ فایلِ ورودیِ «mix.m4a»: گرهٔ جدید آن را زیرِ تصویر می‌گذارد؛
        files["mix"] = (mix.read_bytes(), ".m4a")        # گرهٔ قدیمی فایلِ اضافی را نمی‌بیند (کلیدِ تازه‌ای در payload نیست که ردش کند) و سایت صدا را خودش می‌نشاند
    return job, files


# ───────────────────────────────────────────── creating / starting

def create(store, user, *, mode: str, title: str = "", spec: dict | None = None, code: str = "", quality: str = "",
           target: str | None = None, fps: int | None = None, size: tuple[int, int] | None = None, plan=None, qa: bool = True,
           critique: bool = False, prepare: bool = True, music: bool = True) -> MotionRender:
    """رندرِ موشنِ تازه می‌سازد: هدف (گره یا سایت)، سقفِ زمان، کیفیت و دادهٔ سبک/صحنه را می‌سنجد و
    ردیف را ذخیره می‌کند.
    ورودی: store، user، mode: str، title: str = «»، spec: dict | None = None، code: str = «»،
    quality: str = «»، …؛ خروجی: MotionRender.
    اثر: نوشتن در دیتابیس؛ خطا: MotionError؛ فراخوانی‌ها: choose_target، row.save، MotionRender،
    attach_style، brand_with_defaults، safety.scan.
    """
    target = choose_target(target)
    max_total = specs.MAX_TOTAL_S_SITE if target == MotionRender.Target.SITE else specs.MAX_TOTAL_S_NODE
    quality = quality if quality in specs.QUALITY else specs.DEFAULT_QUALITY
    opts = {"quality": quality, "qa": bool(qa), "critique": bool(critique), "prepare": bool(prepare), "music": bool(music)}
    if mode == MotionRender.Mode.CODE:
        try:
            safety.scan(code)
        except safety.UnsafeCode as exc:
            raise MotionError(str(exc)) from exc
        row = MotionRender(store=store, user=user, mode=mode, title=(title or "ویدیوی کد")[:200], code=code, style="", aspect="", options=opts, target=target)
        if size:
            opts["width"], opts["height"] = size
    else:
        try:
            clean = specs.normalize_spec(spec or {}, max_total=max_total)
        except specs.SpecError as exc:
            raise MotionError(str(exc)) from exc
        attach_style(store, dict(clean))                      # a style of another store (or a deleted one) stops here, with a clear message
        clean["brand"] = brand_with_defaults(store, clean.get("brand"))
        row = MotionRender(store=store, user=user, mode=mode, title=(title or _default_title(clean))[:200], spec=clean,
                           style=clean["style"], aspect=clean["aspect"], options=opts, target=target, plan=plan)
    row.message = "در صف"
    row.save()
    return row


def brand_with_defaults(store, brand: dict | None) -> dict:
    """رندری که از API (یا هر مسیری) بدونِ رنگ و لوگوی برند فرستاده شود، همان رنگ‌ها و لوگوی فروشگاه را می‌گیرد؛ پنل همیشه خودش پر می‌کند ولی
    یک فراخوانِ مستقیم، ویدیوی بی‌لوگو با رنگ‌های پیش‌فرضِ سبک می‌ساخت. چیزی که کاربر صریح گذاشته بماند."""
    b = dict(brand or {})
    d = assets.store_defaults(store)
    if b.get("use_brand_colors", True) and not b.get("colors") and d["colors"]:
        b["colors"] = d["colors"]
    if b.get("show_logo", True) and not b.get("logo") and d["logo"]:
        b["logo"] = d["logo"]
    if not b.get("name"):
        b["name"] = d["name"]
    return b


def _default_title(spec: dict) -> str:
    """عنوانِ پیش‌فرضِ رندر از روی عنوانِ اولین صحنه یا نامِ سبک.
    ورودی: spec: dict؛ خروجی: str.
    """
    st = catalog.get(spec["style"]) or {}
    first = spec["scenes"][0]
    base = first.get("title") or first.get("name") or first.get("text") or st.get("name_fa", "")
    return f"{base} — {st.get('name_fa', '')}".strip(" —")[:120]


def start(render: MotionRender) -> MotionRender:
    """رندر را شروع می‌کند: روی صفِ پردازش (گره) یا Celery ِ سایت."""
    if render.target == MotionRender.Target.SITE:
        render.state = MotionRender.State.QUEUED
        render.message = "در صفِ رندرِ سایت"
        render.save(update_fields=["state", "message", "updated_at"])
        return render
    try:
        job_spec, files = build_job(render)
    except MotionError as exc:
        return fail(render, str(exc))
    tmp = Path(tempfile.mkdtemp(prefix="nm-motion-job-"))
    try:
        paths = {}
        for key, (data, ext) in files.items():
            p = tmp / f"{key}{ext}"
            p.write_bytes(data)
            paths[f"{key}{ext}"] = str(p)
        payload = {**job_spec, "title": render.title, "style": render.style, "mode": render.mode, "render_id": render.pk}
        job = CS.enqueue(KIND, payload, paths, store=render.store, origin="motion", priority=NODE_PRIORITY, timeout_s=NODE_TIMEOUT_S,
                         dedupe=False, require_online=False, lease_s=900, max_attempts=2, category="render")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    render.job_uid = str(job.uid)
    render.state = MotionRender.State.WAITING_NODE if not CS.online_nodes(CAPABILITY) else MotionRender.State.QUEUED
    render.message = job.message or "در صفِ سرورِ پردازش"
    render.save(update_fields=["job_uid", "state", "message", "updated_at"])
    return render


def switch_to_site(render: MotionRender) -> MotionRender:
    """«رندر روی سایت»: کارِ منتظرِ گره لغو و همان رندر روی سایت (با سقفِ سایت) انجام می‌شود."""
    if render.state not in MotionRender.ACTIVE:
        raise MotionError("این رندر دیگر فعال نیست.")
    if render.mode != MotionRender.Mode.CODE:
        try:
            specs.normalize_spec(render.spec, max_total=specs.MAX_TOTAL_S_SITE)
        except specs.SpecError as exc:
            raise MotionError("رندرِ سایت محدود است: " + str(exc)) from exc
    if render.job_uid:
        job = ComputeJob.objects.filter(uid=render.job_uid).first()
        if job and not job.final:
            CS.cancel(job, "به رندرِ سایت منتقل شد")
    render.target = MotionRender.Target.SITE
    render.job_uid = ""
    render.save(update_fields=["target", "job_uid", "updated_at"])         # start() below saves only state/message
    return start(render)


# ───────────────────────────────────────────── following a render

def fail(render: MotionRender, message: str) -> MotionRender:
    """رندر را ناموفق ثبت می‌کند (خطا تا ۲۰۰۰ نویسه) و برمی‌گرداند.
    ورودی: render: MotionRender، message: str؛ خروجی: MotionRender.
    اثر: نوشتن در دیتابیس؛ فراخوانی‌ها: render.save.
    """
    render.state = MotionRender.State.FAILED
    render.error = message[:2000]
    render.message = "ناموفق"
    render.finished_at = timezone.now()
    render.save()
    return render


def cancel(render: MotionRender) -> MotionRender:
    """رندرِ فعال را لغو می‌کند و کارِ پردازشِ وابسته‌اش (اگر هست) را هم لغو می‌کند.
    ورودی: render: MotionRender؛ خروجی: MotionRender.
    اثر: نوشتن در دیتابیس؛ مدل‌ها: ComputeJob؛ فراخوانی‌ها: render.save، CS.cancel.
    """
    if render.state not in MotionRender.ACTIVE:
        return render
    if render.job_uid:
        job = ComputeJob.objects.filter(uid=render.job_uid).first()
        if job and not job.final:
            CS.cancel(job, "لغو توسطِ کاربر")
    render.state = MotionRender.State.CANCELLED
    render.message = "لغو شد"
    render.finished_at = timezone.now()
    render.save()
    return render


def refresh(render: MotionRender) -> bool:
    """وضعیتِ کارِ گره را به رندر می‌آورد. True = کار تمام شد (موفق یا ناموفق) و دیگر poll لازم نیست."""
    if render.state not in MotionRender.ACTIVE or render.target != MotionRender.Target.NODE or not render.job_uid:
        return render.state not in MotionRender.ACTIVE
    job = ComputeJob.objects.filter(uid=render.job_uid).first()
    if job is None:
        fail(render, "کارِ پردازش در صف پیدا نشد.")
        return True
    S = ComputeJob.State
    if job.state == S.COMPLETED:
        return finalize_from_job(render, job)
    if job.state in (S.FAILED, S.CANCELLED):
        if job.state == S.CANCELLED or render.state == MotionRender.State.CANCELLED:
            render.state = MotionRender.State.CANCELLED
            render.message = "لغو شد"
            render.finished_at = timezone.now()
            render.save()
        else:
            fail(render, job.error or "رندر روی سرورِ پردازش ناموفق بود.")
        return True
    if job.state == S.QUEUED:
        render.state = MotionRender.State.WAITING_NODE if not CS.online_nodes(CAPABILITY) else MotionRender.State.QUEUED
        render.message = _queue_reason(job) or job.message or "در صفِ سرورِ پردازش"
        render.progress = 0.0
    else:
        render.state = MotionRender.State.RENDERING
        render.message = job.message or "در حال رندر روی سرورِ پردازش"
        render.progress = max(render.progress, float(job.progress or 0))
    render.save(update_fields=["state", "message", "progress", "updated_at"])
    return False


def _queue_reason(job: ComputeJob) -> str:
    """دلیلِ زندهٔ فارسیِ «چرا این رندر هنوز در صف است» — همان متنِ صفِ پردازش (`compute.queue._wait_reason`)، نه متنِ لحظهٔ ساختِ کار.

    sweep4: پیش‌تر صفحهٔ موشن همان `job.message` ِ لحظهٔ ساخت («منتظرِ روشن شدنِ سرورِ پردازش») را تا ابد نشان می‌داد، حتی وقتی گره روشن بود ولی
    آزمونِ رندرِ موشنِ آن ناموفق بود. ورودی: job (ComputeJob ِ QUEUED)؛ خروجی: str (حداکثر ۳۰۰ نویسه؛ خطا ⇒ «»). فقط می‌خواند.
    """
    try:
        from apps.compute import queue as QV
        from apps.compute.models import ComputeNode

        _reason, text = QV._wait_reason(job, timezone.now(), list(ComputeNode.objects.all()), 0)
        return str(text or "")[:300]
    except Exception:  # noqa: BLE001 — متنِ انتظار نباید دنبال‌کردنِ رندر را بشکند
        logger.debug("motion: live wait reason unavailable", exc_info=True)
        return ""


def finalize_from_job(render: MotionRender, job: ComputeJob) -> bool:
    """خروجیِ کارِ تمام‌شدهٔ گره (out.mp4) را به رندر وصل و ویدیو را در رسانهٔ فروشگاه ثبت می‌کند؛ True اگر شد.
    ورودی: render: MotionRender، job: ComputeJob؛ خروجی: bool.
    فراخوانی‌ها: CS.output_path، fail، finalize، logger.exception، out.stat.
    """
    out = CS.output_path(job, "out.mp4")
    if not out.is_file() or out.stat().st_size < 1000:
        fail(render, "سرورِ پردازش کار را تمام‌شده گزارش کرد ولی ویدیو نرسید.")
        return True
    meta = (job.result or {}).get("meta") or {}
    try:
        finalize(render, out, render_s=float(job.run_s or meta.get("seconds") or 0))
    except Exception as exc:  # noqa: BLE001
        logger.exception("motion: finalize of render %s failed", render.pk)
        fail(render, f"ثبتِ ویدیو ناموفق بود: {exc}")
    return True


def _probe(path: Path) -> dict:
    """مشخصاتِ فایلِ ویدیو را با ffprobe می‌خواند؛ خطا ⇒ {}.
    ورودی: path: Path؛ خروجی: dict.
    فراخوانی‌ها: ff.probe_video.
    """
    from services.video import ffmpeg as ff

    try:
        v = ff.probe_video(path)
        return {"width": int(v.get("width") or 0), "height": int(v.get("height") or 0), "fps": float(v.get("fps") or 0), "duration": float(v.get("duration") or 0)}
    except Exception:  # noqa: BLE001
        return {"width": 0, "height": 0, "fps": 0, "duration": 0.0}


def _poster(src: Path, dest: Path, at: float) -> bool:
    """یک فریمِ پوستر (در ثانیهٔ at) از ویدیو بیرون می‌کشد و در dest می‌نویسد؛ True اگر شد.
    ورودی: src: Path، dest: Path، at: float؛ خروجی: bool.
    اثر: نوشتن/حذفِ فایل یا پوشه؛ اجرای برنامهٔ بیرونی (ffmpeg)؛ فراخوانی‌ها: parent.mkdir،
    subprocess.run، shutil.which.
    """
    try:
        from services.video.ffmpeg import FFMPEG
    except Exception:  # noqa: BLE001
        FFMPEG = shutil.which("ffmpeg") or "ffmpeg"
    dest.parent.mkdir(parents=True, exist_ok=True)
    try:
        subprocess.run([FFMPEG, "-v", "error", "-y", "-ss", f"{max(0.0, at):.2f}", "-i", str(src), "-frames:v", "1", "-vf", "scale=540:-2", str(dest)],
                       check=True, timeout=60, capture_output=True)
        return dest.is_file()
    except (subprocess.SubprocessError, OSError):
        return False


def finalize(render: MotionRender, mp4: Path, *, render_s: float = 0.0) -> MotionRender:
    """ویدیوی تمام‌شده ⇒ رسانهٔ فروشگاه (UploadedVideo) + پوستر؛ رندر READY."""
    from apps.content.models import UploadedVideo
    from services.media import files as media

    store = render.store
    rel_dir = Path("generated") / "motion" / str(store.pk)
    base = f"{render.pk}-{_slug(render.title)}"
    dest = Path(settings.MEDIA_ROOT) / rel_dir / f"{base}.mp4"
    dest.parent.mkdir(parents=True, exist_ok=True)
    if Path(mp4).resolve() != dest.resolve():
        shutil.copyfile(mp4, dest)
    voiced = _ensure_audio(render, dest)
    facts = _probe(dest)
    poster_rel = ""
    poster = dest.with_suffix(".jpg")
    if _poster(dest, poster, min(1.2, max(0.0, facts["duration"] * 0.3))):
        poster_rel = media.media_rel(poster)
    uv = UploadedVideo(store=store, title=f"موشن — {render.title}"[:200], state=UploadedVideo.State.READY,
                       duration=facts["duration"], has_audio=voiced)
    uv.video.name = media.media_rel(dest)
    uv.facts = {"readable": True, "duration": facts["duration"], "has_audio": voiced, "width": facts["width"], "height": facts["height"],
                "fps": facts["fps"], "source": "motion", "motion_render": render.pk}
    uv.save()
    render.video_id = uv.pk
    render.poster = poster_rel
    render.width, render.height, render.fps = facts["width"], facts["height"], int(round(facts["fps"]))
    render.duration_s = facts["duration"]
    render.bytes = dest.stat().st_size
    render.render_s = render_s
    render.state = MotionRender.State.READY
    render.progress = 1.0
    render.message = "آماده"
    render.error = ""
    render.finished_at = timezone.now()
    render.save()
    return render


def _ensure_audio(render: MotionRender, dest: Path) -> bool:
    """MP4 با صدا: اگر گره صدا را ترکیب کرده بود همان؛ وگرنه سایت mix.m4a را روی ویدیوی بی‌صدا می‌نشاند. ⇒ آیا صدا دارد؟"""
    mix = pipeline.mix_path(render)
    try:
        has = sound.has_audio(dest)
    except Exception:  # noqa: BLE001
        has = False
    info = dict(render.audio_info or {})
    if mix and not has:
        tmp = dest.with_suffix(".av.mp4")
        try:
            sound.mux(dest, mix, tmp)
            tmp.replace(dest)
            has, info["mux"] = True, "site"
        except Exception as exc:  # noqa: BLE001 — صدا نشست؟ ویدیوی بی‌صدا را نگه می‌داریم و می‌گوییم
            logger.warning("motion: muxing the audio of render %s failed: %s", render.pk, exc)
            info["mux_error"] = str(exc)[:200]
            tmp.unlink(missing_ok=True)
    elif mix and has:
        info["mux"] = "node"
    elif not has and not render.plan_id and render.mode != MotionRender.Mode.CODE and (render.options or {}).get("music", True):
        # رندری که استودیوی صدا ندارد (قالبی، از کمپین یا API): بی انتخابِ کاربر هم موسیقیِ زمینه می‌گیرد؛ options.music = false خاموشش می‌کند
        try:
            bed = sound.add_bed(render.store, dest, mood=sound.mood_of(render.spec), turn=render.pk)
            if bed:
                has, info["mux"], info["music"] = True, "bed", bed
        except Exception as exc:  # noqa: BLE001 — موسیقی ننشست ⇒ همان ویدیوی بی‌صدا
            logger.warning("motion: background music of render %s failed: %s", render.pk, exc)
            info["mux_error"] = str(exc)[:200]
    info["has_audio"] = has
    render.audio_info = info
    return has


# ───────────────────────────────────────────── the site render (capped fallback)

def render_on_site(render: MotionRender, on_wait=None) -> MotionRender:
    """اجرای رندرِ سایت (Celery). یک رندر در هر لحظه، ≤۱۰۸۰p، ≤۶۰ ثانیه، هم‌زمانیِ ۱."""
    render.refresh_from_db()
    if render.state not in (MotionRender.State.QUEUED, MotionRender.State.WAITING_NODE) or render.target != MotionRender.Target.SITE:
        return render

    def cancelled() -> bool:
        """آیا کاربر رندر را لغو کرده؟ (از دیتابیس خوانده می‌شود).
        خروجی: bool.
        برمی‌گرداند: MotionRender.objects.filter (pk=render.pk,
        state=MotionRender.State.CANCELLED).exists ()
        """
        return MotionRender.objects.filter(pk=render.pk, state=MotionRender.State.CANCELLED).exists()

    lock = runner.SiteLock()
    work = Path(tempfile.mkdtemp(prefix="nm-motion-site-"))
    try:
        try:
            lock.acquire(on_wait=lambda s: MotionRender.objects.filter(pk=render.pk).update(message=f"منتظرِ نوبت — رندرِ دیگری در حال اجراست ({s} ثانیه)"), cancelled=cancelled)
        except runner.RenderError as exc:
            if exc.code == "cancelled":
                return render
            return fail(render, str(exc))
        render.refresh_from_db()
        if render.state == MotionRender.State.CANCELLED:
            return render
        render.state = MotionRender.State.RENDERING
        render.message = "در حال رندر روی سایت"
        render.progress = 0.0
        render.save(update_fields=["state", "message", "progress", "updated_at"])
        try:
            job, files = build_job(render)
            adir = work / "assets"
            adir.mkdir()
            for key, (data, ext) in files.items():
                (adir / f"{key}{ext}").write_bytes(data)
            job["assets_dir"] = str(adir)
            if render.mode == MotionRender.Mode.CODE:
                (work / "user.js").write_text(job.pop("user_js"), encoding="utf-8")
                job["user_js"] = str(work / "user.js")
            job["out"] = str(work / "out.mp4")

            last = [0.0]

            def on_progress(ev):
                """پیشرفتِ رندرِ روی سایت را (با فاصلهٔ دست‌کم ۲٪) در ردیفِ رندر ذخیره می‌کند.
                ورودی: ev.
                اثر: نوشتن در دیتابیس؛ مدل‌ها: MotionRender.
                """
                p = float(ev.get("progress") or 0)
                if p - last[0] >= 0.02:
                    last[0] = p
                    MotionRender.objects.filter(pk=render.pk).update(progress=round(p, 3), message=("کدگذاری" if ev.get("stage") == "encoding" else "در حال رندر روی سایت"))

            done = runner.run_render(job, workdir=work, on_progress=on_progress, cancelled=cancelled)
            render.refresh_from_db()
            if render.state == MotionRender.State.CANCELLED:
                return render
            finalize(render, Path(done["out"]), render_s=round(done.get("ms", 0) / 1000, 1))
        except runner.RenderError as exc:
            if exc.code == "cancelled":
                return render
            fail(render, str(exc))
        except MotionError as exc:
            fail(render, str(exc))
        except Exception as exc:  # noqa: BLE001
            logger.exception("motion: site render %s crashed", render.pk)
            fail(render, f"خطای پیش‌بینی‌نشده: {exc}")
    finally:
        lock.release()
        shutil.rmtree(work, ignore_errors=True)
    return render


# ───────────────────────────────────────────── JSON for the panel

def video_url(render: MotionRender) -> str | None:
    """نشانیِ ویدیوی ثبت‌شدهٔ رندر؛ بدونِ ویدیو ⇒ None.
    ورودی: render: MotionRender؛ خروجی: str | None.
    مدل‌ها: UploadedVideo.
    """
    if not render.video_id:
        return None
    from apps.content.models import UploadedVideo

    uv = UploadedVideo.objects.filter(pk=render.video_id).first()
    if uv is None or not uv.video:
        return None
    return settings.MEDIA_URL.rstrip("/") + "/" + uv.video.name


def render_dict(r: MotionRender) -> dict:
    """رندرِ موشن را برای API به dict تبدیل می‌کند (سبک، وضع، پیشرفت، نشانی‌ها).
    ورودی: r: MotionRender؛ خروجی: dict.
    فراخوانی‌ها: r.get_mode_display، r.get_state_display، r.get_target_display، video_url،
    qa_public، assets.media_url.
    """
    st = catalog.get(r.style) if r.style else None
    return {
        "id": r.pk, "mode": r.mode, "mode_label": r.get_mode_display(), "title": r.title, "style": r.style,
        "style_name": (st or {}).get("name_fa", ""), "aspect": r.aspect, "state": r.state, "state_label": r.get_state_display(),
        "active": r.state in MotionRender.ACTIVE, "progress": round(r.progress, 3), "message": r.message, "error": r.error,
        "target": r.target, "target_label": r.get_target_display(), "quality": (r.options or {}).get("quality"),
        "duration_s": round(r.duration_s, 2), "width": r.width, "height": r.height, "bytes": r.bytes, "render_s": round(r.render_s, 1),
        "video_id": r.video_id, "video_ref": f"video:{r.video_id}" if r.video_id else None, "video_url": video_url(r),
        "plan_id": r.plan_id, "qa": qa_public(r.qa), "audio": r.audio_info or {}, "has_audio": bool((r.audio_info or {}).get("has_audio")),
        "poster_url": assets.media_url(r.poster) if r.poster else None,
        "created_at": r.created_at.isoformat(), "finished_at": r.finished_at.isoformat() if r.finished_at else None,
        "job_uid": r.job_uid,
    }


def qa_public(report: dict) -> dict:
    """گزارشِ QA برای پنل: مسیرِ فریم‌ها به نشانیِ قابل‌نمایش تبدیل می‌شود."""
    if not report:
        return {}
    out = json.loads(json.dumps(report, default=str))
    for rnd in out.get("rounds") or []:
        for shot in rnd.get("shots") or []:
            if shot.get("image_rel"):
                shot["image_url"] = assets.media_url(shot["image_rel"])
    return out


def critique_public(state: dict) -> dict:
    """نقدِ بصری برای پنل: فریم‌های «قبل/بعد» با نشانیِ قابل‌نمایش."""
    if not state:
        return {}
    out = json.loads(json.dumps(state, default=str))
    for rnd in out.get("rounds") or []:
        for key in ("before", "after"):
            for shot in rnd.get(key) or []:
                if shot.get("image_rel"):
                    shot["image_url"] = assets.media_url(shot["image_rel"])
    return out
