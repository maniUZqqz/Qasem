"""صفحهٔ عمومیِ نمایشِ مدلِ سه‌بعدی (بی‌ورود) برای جاسازی در سایتِ فروشگاه، لندینگ و کاتالوگ.

  GET /api/v1/p3d/<token>/              JSON: عنوان، GLB، USDZ، پوستر، ویدیو، اندازه (فقط اگر مالک «نمایش عمومی» را روشن کرده)
  GET /api/v1/p3d/<token>/view/         صفحهٔ HTMLِ کوچک با <model-viewer> (iframe-پذیر؛ بارِ تنبل؛ دکمهٔ AR روی گوشی)
  GET /api/v1/p3d/model-viewer.min.js   خودِ کتابخانهٔ model-viewer (Apache-2.0) از همین سرور (بدونِ CDN؛ از ایران هم باز می‌شود)

نشانهٔ (token) تصادفی و غیرقابل‌حدس است؛ مدلِ پیش‌نویس/غیرعمومی همیشه ۴۰۴ می‌دهد.
"""
# ── نقشهٔ فایل (خودکار؛ با تغییرِ ساختار به‌روز کنید) ──
# اجزای اصلی: viewer_script، public_json، public_view
# وابسته به: product3d.models، product3d.services
# توسط: product3d.urls
# آزمون‌ها: product3d.tests
from __future__ import annotations

import html
import json
from pathlib import Path

from django.http import FileResponse, Http404, HttpResponse, JsonResponse
from django.views.decorators.cache import cache_control
from django.views.decorators.clickjacking import xframe_options_exempt

from . import services
from .models import Product3D

VENDOR = Path(__file__).resolve().parent / "vendor" / "model-viewer.min.js"


def _public_run(token: str) -> Product3D:
    """مدلِ عمومیِ آماده را با نشانه می‌گیرد؛ وگرنه Http404. ورودی: token. خروجی: Product3D."""
    run = Product3D.objects.filter(token=token, is_public=True, state=Product3D.State.READY).first()
    if run is None or not (run.files or {}).get("web.glb", {}).get("rel"):
        raise Http404("not found")
    return run


@cache_control(public=True, max_age=86400)
def viewer_script(request):
    """کتابخانهٔ model-viewer (Apache-2.0) از همین سرور. خروجی: FileResponse (JavaScript)."""
    if not VENDOR.is_file():
        raise Http404("viewer script is not installed")
    return FileResponse(open(VENDOR, "rb"), content_type="text/javascript; charset=utf-8")


@cache_control(public=True, max_age=120)
def public_json(request, token):
    """JSON ِ عمومیِ مدل. ورودی: token. خروجی: JsonResponse؛ ۴۰۴ اگر عمومی نیست."""
    run = _public_run(token)
    resp = JsonResponse(services.public_dict(run), json_dumps_params={"ensure_ascii": False})
    resp["Access-Control-Allow-Origin"] = "*"
    return resp


@xframe_options_exempt
@cache_control(public=True, max_age=120)
def public_view(request, token):
    """صفحهٔ HTML ِ نمایش‌دهندهٔ مدل؛ در iframe هر سایتی قابلِ جاسازی است. ورودی: token. خروجی: HttpResponse."""
    run = _public_run(token)
    d = services.public_dict(run)
    esc = html.escape
    base = services.public_base()
    title = esc(d["title"] or "مدل سه‌بعدی")
    size = d.get("size_cm")
    size_txt = ""
    if size and len(size) == 3:
        size_txt = "%s × %s × %s سانتی‌متر" % tuple(services.fa_digits(round(float(x), 1)).replace(".", "٫") for x in size)
    ios = (' ios-src="%s%s"' % (base, esc(d["usdz"]))) if d.get("usdz") else ""
    poster = (' poster="%s%s"' % (base, esc(d["poster"]))) if d.get("poster") else ""
    page = """<!doctype html>
<html lang="fa" dir="rtl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>%(title)s</title>
<style>html,body{margin:0;height:100%%;background:#f4f2ee;font-family:Vazirmatn,Tahoma,sans-serif}
model-viewer{width:100%%;height:100%%;--poster-color:#f4f2ee}
.bar{position:fixed;inset:auto 0 0 0;padding:8px 14px;background:rgba(255,255,255,.82);backdrop-filter:blur(6px);font-size:13px;color:#333;display:flex;justify-content:space-between;gap:8px}
.bar b{font-weight:600}</style></head>
<body><model-viewer src="%(base)s%(glb)s"%(ios)s%(poster)s alt="%(title)s" camera-controls auto-rotate auto-rotate-delay="800" interaction-prompt="auto"
 ar ar-modes="webxr scene-viewer quick-look" shadow-intensity="1" exposure="1" loading="lazy" reveal="auto"></model-viewer>
<div class="bar"><b>%(title)s</b><span>%(size)s</span></div>
<script type="module" src="%(base)s/api/v1/p3d/model-viewer.min.js"></script></body></html>""" % {
        "title": title, "base": base, "glb": esc(d["glb"]), "ios": ios, "poster": poster, "size": esc(size_txt)}
    return HttpResponse(page, content_type="text/html; charset=utf-8")
