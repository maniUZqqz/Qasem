"""اندازه‌گیری روی فریم‌های واقعی: همان بستهٔ رندر (Remotion) در حالتِ QA، با مرورگرِ بی‌سرِ سایت.

measure = make_measure(store, workdir, media_dir) ⇒ تابعی که طرح را می‌گیرد و «shot»ها را برمی‌گرداند (qa.geometry_findings همین‌ها را می‌سنجد):
  هر shot = {scene, kind(enter|late), frame, W, H, scale, safe, boxes[], _image (PIL)، image_rel (برای نمایش در پنل)}.
دو فریم برای هر صحنه (qa.key_frames)؛ تصویرها نصفِ اندازه (۵۴۰×۹۶۰) تا سبک بمانند. فقط وقتی ابزارِ رندرِ سایت آماده باشد کار می‌کند.
"""
# ── نقشهٔ فایل (خودکار؛ با تغییرِ ساختار به‌روز کنید) ──
# اجزای اصلی: available، media_dir_for، rel_of، make_measure
# وابسته به: motion.qa، motion.runner، motion.services، motion.timeline
# توسط: motion.critique، motion.pipeline، motion.styleaudit، motion.stylecheck
# آزمون‌ها: motion.tests_audit، motion.tests_e2e2، motion.tests_fix، motion.tests_looks_e2e
from __future__ import annotations

import json
import logging
import shutil
from pathlib import Path

from django.conf import settings

from . import qa, runner, timeline

logger = logging.getLogger(__name__)

QA_SCALE = 0.5


def available() -> tuple[bool, str]:
    """آیا بستهٔ رندرِ سایت برای اندازه‌گیریِ QA آماده است؟ برمی‌گرداند (بله/نه، دلیل).
    خروجی: tuple[bool, str].
    فراخوانی‌ها: runner.site_status، runner.tools_dir.
    """
    st = runner.site_status()
    if not st["ready"]:
        return False, "؛ ".join(st["reasons"])
    if not (runner.tools_dir() / "qa.mjs").is_file():
        return False, "ابزارِ کنترلِ کیفیت (qa.mjs) پیدا نشد"
    return True, ""


def media_dir_for(store_pk: int, tag: str) -> Path:
    """پوشهٔ خروجیِ اندازه‌گیری‌های فروشگاه با برچسب tag (زیرِ MEDIA_ROOT/generated/motion).
    ورودی: store_pk: int، tag: str؛ خروجی: Path.
    برمی‌گرداند: Path (settings.MEDIA_ROOT) / 'generated' / 'motion' / str (store_pk) / 'qa' /
    tag
    """
    return Path(settings.MEDIA_ROOT) / "generated" / "motion" / str(store_pk) / "qa" / tag


def rel_of(path: Path) -> str:
    """مسیرِ نسبیِ فایل به MEDIA_ROOT؛ بیرونِ آن ⇒ رشتهٔ مطلق.
    ورودی: path: Path؛ خروجی: str.
    """
    try:
        return str(Path(path).resolve().relative_to(Path(settings.MEDIA_ROOT).resolve())).replace("\\", "/")
    except ValueError:
        return ""


def make_measure(store, *, workdir: Path, media_dir: Path | None = None, prefix: str = "r", per_scene: int = 2, scale: float = QA_SCALE,
                 cancelled=None, frames_fn=None, progress=None):
    """⇒ measure(spec). هر بار فراخوانی = یک دورِ سنجش (نامِ فایل‌ها prefix+شمارهٔ دور). `frames_fn(spec)` اگر داده شود فریم‌ها را خودش انتخاب می‌کند.

    سنجشِ افزایشی: فریمی که امضایش (qa.frame_signature) با فریمِ دورِ قبل یکی است دوباره رندر نمی‌شود؛ دورِ بعد از اصلاح فقط صحنه‌های عوض‌شده را می‌سنجد
    (روی سرورِ شلوغ هر فریم ده‌ها ثانیه طول می‌کشد). `progress(dict)` شمارِ فریم‌های تازه/ازقبل‌موجود را خبر می‌دهد."""
    from . import services            # بعداً وارد می‌شود تا وابستگیِ چرخه‌ای نباشد

    calls = {"n": 0}
    cache: dict = {}

    def measure(spec: dict) -> list:
        """اندازه‌گیریِ فریم‌های واقعیِ طرح (جعبه‌ها) را با بسته‌ی QA انجام می‌دهد؛ آماده نبود ⇒ فهرستِ خالی.
        ورودی: spec: dict؛ خروجی: list.
        اثر: نوشتن/حذفِ فایل یا پوشه؛ خطا: runner.RenderError؛ فراخوانی‌ها: available،
        timeline.compute، runner.RenderError، qa.frame_signature، shutil.rmtree، mkdir.
        """
        ok, why = available()
        if not ok:
            raise runner.RenderError("کنترلِ هندسیِ کادر ممکن نیست: " + why, "setup")
        calls["n"] += 1
        n = calls["n"]
        frames = (frames_fn or (lambda s: qa.key_frames(s, per_scene)))(spec)
        tl = timeline.compute(spec)
        sigs = [qa.frame_signature(spec, tl, f) for f in frames]
        todo = [k for k, sg in enumerate(sigs) if sg not in cache]
        if progress:
            try:
                progress({"frames": len(frames), "fresh": len(todo), "cached": len(frames) - len(todo), "n": n})
            except Exception:  # noqa: BLE001
                pass
        fresh: dict = {}
        if todo:
            work = Path(workdir) / f"qa{n}"
            shutil.rmtree(work, ignore_errors=True)
            (work / "assets").mkdir(parents=True)
            job_spec, files = services.materialize(store, spec)
            for key, (data, ext) in files.items():
                (work / "assets" / f"{key}{ext}").write_bytes(data)
            names = {k: f"{prefix}{n}-s{frames[k]['scene']}-{frames[k]['kind']}" for k in todo}
            job = {"props": {"spec": job_spec}, "assets_dir": str(work / "assets"), "out_dir": str(work / "out"), "scale": scale,
                   "frames": [{"name": names[k], "frame": frames[k]["frame"]} for k in todo], "timeout_ms": 90000}
            done = runner.run_render(job, workdir=work, cancelled=cancelled, timeout=600, script="qa.mjs")
            data = json.loads(Path(done["results"]).read_text(encoding="utf-8"))
            by_name = {s["name"]: s for s in data["shots"]}
            for k in todo:
                f, nm = frames[k], names[k]
                s = by_name.get(nm)
                g = (s or {}).get("geometry") or {}
                if not s or not g or g.get("error"):
                    raise runner.RenderError(f"از فریمِ {f['frame']} هندسه‌ای نرسید ({(g or {}).get('error', 'خالی')}).", "qa")
                img = qa.open_image(s["image"])
                rel = ""
                if media_dir is not None:
                    media_dir.mkdir(parents=True, exist_ok=True)
                    dest = media_dir / f"{nm}.jpg"
                    shutil.copyfile(s["image"], dest)
                    rel = rel_of(dest)
                fresh[k] = {"scene": f["scene"], "kind": f["kind"], "frame": f["frame"], "W": g["W"], "H": g["H"], "scale": scale, "safe": g.get("safe") or {},
                            "platform": g.get("platform", ""), "boxes": g.get("boxes") or [], "_image": img, "image_rel": rel}
            shutil.rmtree(work, ignore_errors=True)
        shots = []
        for k, (f, sg) in enumerate(zip(frames, sigs)):
            if k in fresh:
                cache[sg] = fresh[k]
                shots.append(fresh[k])
            else:
                shots.append({**cache[sg], "scene": f["scene"], "kind": f["kind"], "frame": f["frame"], "reused": True})
        return shots

    return measure
