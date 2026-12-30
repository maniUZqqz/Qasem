"""انتقالِ فایل‌های بزرگ برای کارهای گره (رندرِ نهایی): دانلودِ ازسرگیرِ ورودی‌ها و آپلودِ ازسرگیرِ خروجی.

  GET /api/v1/compute/jobs/<uid>/files/<fid>/                 فایلِ ورودیِ کار (Range، سرآیند X-NM-SHA256)
  GET /api/v1/compute/jobs/<uid>/chunks/<name>/               وضعیتِ آپلودِ خروجی: {"size": بایتِ دریافت‌شده, "complete": bool}
  PUT /api/v1/compute/jobs/<uid>/chunks/<name>/?offset=&total=&sha256=   یک تکه (بدنهٔ خام)؛ offset باید همان size باشد، وگرنه 409

چرا جدا از package/upload: بستهٔ کار همه‌چیز را در یک zip می‌ریزد و upload کلِ فایل را در یک multipart می‌فرستد؛ برای فیلمِ چندصد
مگابایتی روی خطِ ناپایدار هر قطع‌شدن یعنی از اول. این‌جا هر دو سو از همان‌جا که ماندند ادامه می‌دهند و آخرش sha256 سنجیده می‌شود.
فایل‌های ورودی را سرور در `<پوشهٔ کار>/assets.json` ثبت می‌کند ({fid: {path, size, sha256, name}}) — مسیرِ سرور هرگز به گره نمی‌رود.
"""
# ── نقشهٔ فایل (خودکار؛ با تغییرِ ساختار به‌روز کنید) ──
# اجزای اصلی: free_bytes، upload_refusal، assets_file، register_assets، load_assets، file_sha256، job_file،
# output_chunks
# وابسته به: compute.api، compute.services
# توسط: compute.urls، services.editing.noderender
# آزمون‌ها: compute.selftests.autoedit، compute.tests_retention، compute.tests_selftest_autoedit، compute.tests_transfer
# و 1 مورد دیگر
from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import shutil
from pathlib import Path

from django.conf import settings
from django.http import StreamingHttpResponse
from django.utils import timezone
from rest_framework.response import Response

from apps.common import pieces

from . import packing, services as SV
from .api import _job_of, node_api

ASSETS = "assets.json"
READ_CHUNK = 1 << 20
MAX_CHUNK = 16 << 20
MAX_TOTAL = 8 << 30
#: همهٔ خروجی‌های یک کار روی هم از این بیشتر نمی‌شود (رندرِ نهایی چند صد مگابایت است، نه چند گیگ)
MAX_JOB_BYTES = 2 << 30
#: پیش از اولین تکه: اگر پس از ذخیره‌شدنِ این فایل کمتر از این‌قدر جای خالی روی دیسکِ سایت بماند رد می‌شود (SQLite هم روی همین دیسک است؛
#: پر شدنِ آن سایتِ زنده را می‌خواباند). ۱۴۰۵/۰۹/۳۰: از settings.NM_COMPUTE_UPLOAD_RESERVE_MB (پیش‌فرض ۲۰۴۸ = همان ذخیرهٔ
#: model_packages.MANUAL_RESERVE_MB؛ پیش از این ۳ گیگ بود و روی دیسکِ ۴۰ گیگیِ ۹۵٪پر هر نتیجهٔ ۱۱ مگابایتی را رد می‌کرد؛
#: نگهبانِ اضطراریِ /root/nm-disk-emergency.sh زیرِ ۱۵۰۰ مگابایت پاک‌سازی می‌کند، پس ۲ گیگ هنوز بالای آن است).
DISK_RESERVE = int(getattr(settings, "NM_COMPUTE_UPLOAD_RESERVE_MB", 2048)) << 20
_RANGE = re.compile(r"^bytes=(\d*)-(\d*)$")
logger = logging.getLogger(__name__)


def free_bytes() -> int:
    """جای خالیِ دیسکی که پوشهٔ داده روی آن است (در آزمون‌ها با mock عوض می‌شود)."""
    return shutil.disk_usage(SV.data_root()).free


def _mb(n: int) -> str:
    """حجم (بایت) را به «N مگابایت» با رقمِ فارسی تبدیل می‌کند.
    ورودی: n: int؛ خروجی: str.
    برمی‌گرداند: ('%d' % max (0, round (n / (1 << 20)))).translate (str.maketrans ('0123456789',
    '۰۱۲۳۴۵۶۷۸۹'))
    """
    return ("%d" % max(0, round(n / (1 << 20)))).translate(str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹"))


def upload_refusal(job, final: Path, part: Path, total: int):
    """(وضعیتِ HTTP, پیامِ فارسی) اگر این فایل نباید پذیرفته شود، وگرنه None. فقط پیش از اولین تکه صدا زده می‌شود."""
    used = 0
    try:
        for p in final.parent.iterdir():
            if p.is_file() and p.name not in (final.name, part.name):
                used += p.stat().st_size
    except OSError:
        pass
    if used + total > MAX_JOB_BYTES:
        return 413, ("خروجی‌های این کار روی هم %s مگابایت می‌شود و از سقفِ %s مگابایتِ هر کار بیشتر است؛ ذخیره نشد. "
                     "خروجی را کوتاه‌تر یا کم‌حجم‌تر بسازید." % (_mb(used + total), _mb(MAX_JOB_BYTES)))
    free = free_bytes()
    if total + DISK_RESERVE > free:
        return 507, ("جای خالیِ دیسکِ سایت کم است (%s مگابایت خالی؛ این فایل %s مگابایت است و %s مگابایت باید برای سایت بماند)؛ نتیجه ذخیره نشد. "
                     "پس از آزاد شدنِ فضا «پردازشِ دوباره» را بزنید." % (_mb(free), _mb(total), _mb(DISK_RESERVE)))
    return None


def disk_wait_text(free: int, total: int, node_name: str) -> str:
    """پیامِ انتظارِ فارسی برای کاری که نتیجه‌اش به‌خاطرِ دیسکِ پرِ سایت ذخیره نشد ولی نسوخت (۱۴۰۵/۰۹/۳۰).
    ورودی: free (بایتِ خالی)، total (بایتِ فایل)، node_name؛ خروجی: str.
    """
    return ("جای خالیِ دیسکِ سایت کم است (%s مگابایت خالی؛ این فایل %s مگابایت است و %s مگابایت باید برای سایت بماند)؛ "
            "نتیجه روی سرورِ پردازشِ «%s» نگه داشته شد و کار بی‌شمارشِ تلاش در صف ماند — با آزاد شدنِ فضا خودکار ادامه پیدا می‌کند."
            % (_mb(free), _mb(total), _mb(DISK_RESERVE), node_name))


def disk_hold(uid):
    """کاری که به‌خاطرِ دیسکِ پرِ سایت در صف مانده و هنوز جا نیست ⇒ پاسخِ ۵۰۷ (بی آن‌که به گره سپرده شود)، وگرنه None.

    چرا: صندوقِ خروجیِ عامل نتیجه را نگه می‌دارد و مرتب دوباره می‌فرستد؛ بی این بررسی هر بار adopt_orphan کار را به گره
    برمی‌گرداند و دوباره رد می‌شد. ورودی: uid؛ خروجی: Response | None.
    """
    from . import node_guard
    from .models import ComputeJob

    try:
        job = ComputeJob.objects.filter(uid=uid, state=ComputeJob.State.QUEUED, node__isnull=True).first()
    except Exception:  # noqa: BLE001 — شناسهٔ نامعتبر را _job_of با ۴۰۴ جواب می‌دهد
        return None
    if job is None or not node_guard.site_disk_waiting(job):
        return None
    return Response({"size": 0, "error": job.message or "جای خالیِ دیسکِ سایت کم است؛ کار در صف منتظرِ آزاد شدنِ فضاست."},
                    status=507)


def assets_file(job) -> Path:
    """مسیرِ فایلِ assets.json ِ کار (فهرستِ فایل‌های قابلِ دانلودِ گره).
    ورودی: job؛ خروجی: Path.
    برمی‌گرداند: SV.job_root (job) / ASSETS
    """
    return SV.job_root(job) / ASSETS


def register_assets(job, assets: dict) -> None:
    """{fid: {"path", "size", "sha256", "name"}} — the files the node may download for this job."""
    tmp = assets_file(job).with_suffix(".tmp")
    tmp.write_text(json.dumps(assets, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, assets_file(job))


def load_assets(job) -> dict:
    """assets.json ِ کار را می‌خواند؛ نبود یا خراب ⇒ {}.
    ورودی: job؛ خروجی: dict.
    فراخوانی‌ها: read_text، assets_file.
    """
    try:
        return json.loads(assets_file(job).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def file_sha256(path) -> str:
    """SHA-256 ِ فایل را تکه‌تکه حساب می‌کند.
    ورودی: path؛ خروجی: str.
    فراخوانی‌ها: hashlib.sha256، h.hexdigest.
    """
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(READ_CHUNK), b""):
            h.update(chunk)
    return h.hexdigest()


def _iter_file(path: Path, start: int, end: int):
    """بایت‌های فایل را از start تا end (شاملِ هر دو) تکه‌تکه می‌خواند — برای پاسخِ Range.
    ورودی: path: Path، start: int، end: int؛ خروجی: generator.
    فراخوانی‌ها: fh.seek.
    """
    remaining = end - start + 1
    with open(path, "rb") as fh:
        fh.seek(start)
        while remaining > 0:
            data = fh.read(min(READ_CHUNK, remaining))
            if not data:
                break
            remaining -= len(data)
            yield data


@node_api("GET")
def job_file(request, uid, fid):
    """نمای گره: فایلِ ورودیِ fid از کار را (با Range برای ازسرگیری) برای دانلود می‌فرستد.
    ورودی: request، uid، fid؛ خروجی: Response | مقدارِ resp.
    اثر: نوشتن در دیتابیس؛ فراخوانی‌ها: node_api، _job_of، job.save، StreamingHttpResponse،
    Response، path.stat.
    """
    node, job = _job_of(request, uid)
    entry = load_assets(job).get(str(fid))
    path = Path(entry["path"]) if entry else None
    if not path or not path.is_file():
        return Response({"error": "فایل پیدا نشد"}, status=404)
    size = path.stat().st_size
    start, end, status = 0, size - 1, 200
    header = request.META.get("HTTP_RANGE", "")
    if header:
        m = _RANGE.match(header.strip())
        if not m or (not m.group(1) and not m.group(2)):
            return Response({"error": "Range نامعتبر"}, status=416)
        if m.group(1):
            start = int(m.group(1))
            end = min(size - 1, int(m.group(2))) if m.group(2) else size - 1
        else:                                            # bytes=-N : the last N bytes
            start, end = max(0, size - int(m.group(2))), size - 1
        if start >= size or start > end:
            resp = Response({"error": "خارج از فایل"}, status=416)
            resp["Content-Range"] = f"bytes */{size}"
            return resp
        status = 206
    job.heartbeat_at = timezone.now()
    job.save(update_fields=["heartbeat_at"])
    resp = StreamingHttpResponse(_iter_file(path, start, end), status=status, content_type="application/octet-stream")
    resp["Content-Length"] = str(end - start + 1)
    resp["Accept-Ranges"] = "bytes"
    resp["X-NM-SHA256"] = entry.get("sha256", "")
    if status == 206:
        resp["Content-Range"] = f"bytes {start}-{end}/{size}"
    return resp


def _part(job, name) -> tuple[Path, Path]:
    """مسیرِ فایلِ نهایی و فایلِ .part ِ خروجیِ name از کار را می‌دهد.
    ورودی: job، name؛ خروجی: tuple[Path, Path].
    """
    final = SV.output_path(job, name)
    return final, final.with_name(final.name + ".part")


@node_api("GET", "PUT")
def output_chunks(request, uid, name):
    """نمای گره: تکه‌های خروجیِ بزرگ را (با Content-Range و بررسی) دریافت و به فایلِ .part اضافه می‌کند.
    ۱۴۰۵/۰۹/۳۰: دیسکِ پرِ سایت (۵۰۷) کار را دیگر نمی‌سوزاند: کار بی‌شمارشِ تلاش با پیامِ انتظارِ فارسی به صف برمی‌گردد
    (node_guard.requeue_for_site_disk) و تا جا باز نشده به هیچ گره‌ای داده نمی‌شود؛ صندوقِ خروجیِ عامل بعداً همان نتیجه را می‌فرستد.
    ورودی: request، uid، name؛ خروجی: Response.
    اثر: نوشتن در دیتابیس؛ نوشتن/حذفِ فایل یا پوشه؛ فراخوانی‌ها: node_api، _job_of، _part،
    job.save، Response، upload_refusal.
    """
    held = disk_hold(uid)                              # ۱۴۰۵/۰۹/۳۰: هنوز جا نیست ⇒ ۵۰۷، کار در صف می‌ماند
    if held is not None:
        return held
    node, job = _job_of(request, uid)
    final, part = _part(job, name)
    have = part.stat().st_size if part.is_file() else 0
    if request.method == "GET":
        return Response({"size": have, "complete": final.is_file() and not part.is_file(),
                         "final_size": final.stat().st_size if final.is_file() else 0, "packs": [packing.KIND]})
    pack = request.query_params.get("pack") or ""
    if pack and pack != packing.KIND:
        return Response({"error": "بسته‌بندیِ ناشناخته"}, status=400)
    try:
        offset = int(request.query_params.get("offset", ""))
        total = int(request.query_params.get("total", ""))
    except ValueError:
        return Response({"error": "offset و total لازم است"}, status=400)
    sha = (request.query_params.get("sha256") or "").lower()
    body = request.body
    if not (0 <= total <= MAX_TOTAL) or len(body) > MAX_CHUNK or offset < 0:
        return Response({"error": "اندازهٔ نامعتبر"}, status=400)
    if offset == 0 and not have and sha and final.is_file() and final.stat().st_size == total and file_sha256(final) == sha:
        return Response({"size": total, "complete": True})      # همین فایل پیش‌تر کامل رسیده؛ فقط جوابِ سایت در راه گم شده بود
    if offset != have:
        if offset == 0 and have and not pieces.late_first(part, body, total):        # a fresh start of the same file
            part.unlink(missing_ok=True)
            have = 0
        else:
            return Response({"size": have, "error": "offset"}, status=409)
    if offset == 0:
        refusal = upload_refusal(job, final, part, total)
        if refusal:
            status, why = refusal
            logger.warning("compute: upload of %s/%s refused (%s): %s", job.uid, name, status, why)
            if status == 507:                           # ۱۴۰۵/۰۹/۳۰: دیسکِ پرِ سایت تقصیرِ کار نیست ⇒ بی‌شمارشِ تلاش در صف
                from . import node_guard

                wait = disk_wait_text(free_bytes(), total, node.name)
                if node_guard.requeue_for_site_disk(job.pk, node, total + DISK_RESERVE, wait):
                    return Response({"size": 0, "error": wait}, status=507)
            try:                                        # کار با دلیلِ روشن ناموفق می‌شود، نه اینکه تا پایانِ مهلت بی‌خبر بماند
                SV.finish(job, node, False, why, {"retryable": False}, [])
            except Exception:  # noqa: BLE001 — رد کردنِ آپلود مهم‌تر از ثبتِ خطا
                logger.warning("compute: could not record the refused upload on %s", job.uid, exc_info=True)
            return Response({"size": 0, "error": why}, status=status)
    if have + len(body) > total:
        part.unlink(missing_ok=True)
        return Response({"size": 0, "error": "بیشتر از اندازهٔ اعلام‌شده"}, status=400)
    put, size = pieces.add(part, offset, body)          # اندازه و نوشتن زیرِ یک قفل: تکه‌ای که دوبار فرستاده شده یک بار نوشته می‌شود
    if not put:
        return Response({"size": size, "error": "offset"}, status=409)
    job.heartbeat_at = timezone.now()
    job.save(update_fields=["heartbeat_at"])
    if size == total:
        if sha and file_sha256(part) != sha:
            part.unlink(missing_ok=True)
            return Response({"size": 0, "error": "sha256"}, status=422)
        if pack:                                        # عکس برای خطِ تنگ کوچک شده بود؛ همین‌جا دوباره PNG می‌شود
            try:
                packing.unpack(part, final)
            except ValueError as exc:
                logger.warning("compute: packed output %s/%s: %s", job.uid, name, exc)
                part.unlink(missing_ok=True)
                return Response({"size": 0, "error": "pack"}, status=422)
            part.unlink(missing_ok=True)
            return Response({"size": size, "complete": True, "sha256": file_sha256(final)})      # گره همین عکس را با این نام نگه می‌دارد
        os.replace(part, final)
        return Response({"size": size, "complete": True})
    return Response({"size": size, "complete": False})
