"""آزمونِ پذیرشِ «مدل سه‌بعدی از عکس محصول» در اجرای خودکارِ سرورِ پردازش (دو آزمون).

  product3d        کارِ `product3d.selftest`: بطریِ ساختگی بی‌مدلِ هوش مصنوعی از همهٔ لوله می‌گذرد (Blender روی کارت: پاک‌سازی، مقیاس، پختِ بافت،
                   خروجی‌های GLB/USDZ/FBX/OBJ/Blend و ورودِ دوباره‌شان، رندر و ویدیوی چرخان، QC). خروجی `selftest.json` = {ok، checks}.
  product3d_build  کارِ واقعیِ `product3d.build` با موتورِ پیش‌فرض (TripoSR) روی یک «عکسِ» بطریِ کشیده‌شده با Pillow (همین‌جا روی سایت ساخته
                   می‌شود؛ هیچ عکسِ واقعیِ فروشگاهی فرستاده نمی‌شود). قبول = result.json با QC و حکمِ فارسی، اعتبارسنجیِ خروجی‌ها درست، web.glb
                   رسیده و شباهتِ سیلوئت با عکس دست‌کم ۰٫۵. داراییِ آن روی گره زیرِ کلیدِ ثابتِ «selftest» می‌ماند (هر بار بازنویسی می‌شود).

اگر عاملِ گره این نوع‌ها را اعلام نکرده باشد «اجرا نشد» ثبت می‌شود؛ تا نصبِ خودکارِ `requirements.d/product3d.json` تمام نشده «منتظرِ نصب».
"""
# ── نقشهٔ فایل (خودکار؛ با تغییرِ ساختار به‌روز کنید) ──
# وابسته به: compute.selftests (SelfTest، Spec، Verdict، register)
from __future__ import annotations

import io
import json

from . import SelfTest, Spec, Verdict, register

KIND_SELF = "product3d.selftest"
KIND_BUILD = "product3d.build"
WEB_NAMES = ["web.glb", "web.usdz", "poster.jpg", "angle_front.jpg", "result.json"]


def _available(kind):
    """سازندهٔ تابعِ «آیا گره این نوع را بلد است؟». ورودی: نوعِ کار. خروجی: تابع(node) ⇐ (bool، دلیلِ فارسی)."""
    def check(node):
        """آیا عاملِ گره نوعِ کار را اعلام کرده است؟ ورودی: node. خروجی: tuple (2 مقدار)."""
        kinds = (node.capabilities or {}).get("kinds")
        if isinstance(kinds, list) and kind in kinds:
            return True, ""
        return False, "«مدل سه‌بعدی از عکس» روی این سرور نیست (عاملِ گره نوعِ «%s» را اعلام نکرده)" % kind
    return check


def bottle_png(size: int = 512) -> bytes:
    """«عکسِ» یک بطریِ سایه‌دار روی زمینهٔ روشن با Pillow (ورودیِ آزمونِ ساخت؛ هیچ دادهٔ واقعی‌ای نیست). ورودی: اندازه. خروجی: bytes (PNG)."""
    from PIL import Image, ImageDraw

    im = Image.new("RGB", (size, size), (238, 236, 232))
    d = ImageDraw.Draw(im)
    cx = size // 2
    body_w, neck_w = int(size * 0.17), int(size * 0.06)
    top, shoulder, bottom = int(size * 0.12), int(size * 0.38), int(size * 0.9)
    for i in range(body_w, 0, -1):                     # سایه‌زنیِ استوانه‌ای: میانه روشن‌تر
        shade = int(70 + 110 * (i / body_w) ** 0.5)
        col = (20, min(255, shade + 40), min(255, shade + 10))
        d.rectangle((cx - i, shoulder, cx + i, bottom), fill=col)
    d.polygon([(cx - neck_w, top + 30), (cx + neck_w, top + 30), (cx + body_w, shoulder), (cx - body_w, shoulder)], fill=(30, 150, 120))
    d.rectangle((cx - neck_w, top, cx + neck_w, top + 32), fill=(40, 170, 140))
    d.rectangle((cx - neck_w - 4, top - 18, cx + neck_w + 4, top + 2), fill=(200, 60, 40))
    b = io.BytesIO()
    im.save(b, "PNG")
    return b.getvalue()


def build_self(ctx):
    """مشخصاتِ کارِ «product3d.selftest» (بی‌ورودی). ورودی: ctx. خروجی: Spec."""
    return Spec(KIND_SELF, {"selftest": True}, timeout_s=2400)


def check_self(ctx, job):
    """گزارشِ selftest.json را می‌سنجد. ورودی: ctx، job. خروجی: Verdict."""
    rep = ctx.read_json(job, "selftest.json")
    if not isinstance(rep, dict):
        return Verdict.failed("selftest.json از گره نرسید")
    checks = [c for c in rep.get("checks") or [] if isinstance(c, dict)]
    bad = [c for c in checks if not c.get("ok") and not str(c.get("name", "")).startswith("engine_")]
    if rep.get("ok") and not bad:
        return Verdict.passed("%d بررسی گذشت (%s)" % (len(checks), "، ".join(str(c.get("name")) for c in checks)[:160]))
    return Verdict.failed("رد شد: " + "؛ ".join("%s (%s)" % (c.get("name"), str(c.get("detail") or "")[:80]) for c in bad)[:600])


def build_real(ctx):
    """مشخصاتِ کارِ واقعیِ «product3d.build» با TripoSR روی بطریِ کشیده‌شده (کیفیتِ پیش‌نویس، بلندای ۲۰ سانتی‌متر). ورودی: ctx. خروجی: Spec."""
    payload = {"run": 0, "key": "selftest", "title": "آزمونِ خودکار", "engine": "triposr", "quality": "draft", "photos": ["selftest.png"],
               "dims_cm": {"height": 20.0}, "material": "plastic", "formats": ["glb", "fbx", "usdz", "obj", "blend"], "accept_territory": False,
               "seed": 0, "site_budget_mb": 6, "web_names": WEB_NAMES}
    return Spec(KIND_BUILD, payload, files={"selftest.png": bottle_png()}, timeout_s=2400)


def check_real(ctx, job):
    """result.json ِ ساختِ واقعی را می‌سنجد: QC و حکم، اعتبارسنجیِ خروجی‌ها، رسیدنِ web.glb، شباهتِ سیلوئت. ورودی: ctx، job. خروجی: Verdict."""
    rep = ctx.read_json(job, "result.json")
    if not isinstance(rep, dict):
        return Verdict.failed("result.json از گره نرسید")
    qc = rep.get("qc") or {}
    metrics = qc.get("metrics") or {}
    problems = []
    if not qc.get("verdict_fa"):
        problems.append("حکمِ فارسیِ کیفیت نیامد")
    if (rep.get("validation") or {}).get("ok") is not True:
        problems.append("اعتبارسنجیِ خروجی‌ها (ورودِ دوباره در Blender) رد شد")
    glb = ctx.read_output(job, "web.glb")
    if not glb or not glb[:4] == b"glTF":
        problems.append("web.glb به سایت نرسید")
    iou = float(metrics.get("silhouette_iou") or 0.0)
    if iou < 0.5:
        problems.append("شباهتِ سیلوئت با عکس کم است (%.2f)" % iou)
    if problems:
        return Verdict.failed("؛ ".join(problems))
    infer = rep.get("infer") or {}
    return Verdict.passed("TripoSR روی %s · %s ثانیه · امتیاز %s (%s) · سیلوئت %.2f · %s" % (
        infer.get("device") or "?", (rep.get("timings") or {}).get("total"), qc.get("score"), qc.get("verdict_fa"), iou,
        json.dumps(metrics.get("size_cm"), ensure_ascii=False)), device=str(infer.get("device") or ""))


register(SelfTest(key="product3d", label="مدل سه‌بعدی از عکس: لوله و Blender (بطریِ ساختگی)", group="image", kind=KIND_SELF, build=build_self,
                  check=check_self, available=_available(KIND_SELF), optional=True, gpu_required=False, order=86, needs_features=("product3d",),
                  requeue={"kinds": (KIND_SELF,)}, files=("product3d_jobs.py", "product3d/*"),
                  describe="بطریِ ساختگی بی‌هوش مصنوعی از پاک‌سازی، خروجی‌ها، رندر و کنترلِ کیفیت می‌گذرد"))
register(SelfTest(key="product3d_build", label="مدل سه‌بعدی از عکس: ساختِ واقعی با TripoSR", group="image", kind=KIND_BUILD, build=build_real,
                  check=check_real, available=_available(KIND_BUILD), optional=True, deep=True, gpu_required=True, heavy=True, order=87,
                  needs_features=("product3d",), requeue={"kinds": (KIND_BUILD,)}, files=("product3d_jobs.py", "product3d/*"),
                  describe="عکسِ کشیده‌شدهٔ یک بطری ⇐ مدلِ سه‌بعدی با موتورِ پیش‌فرض؛ حکمِ کیفیت و خروجی‌ها سنجیده می‌شود"))
