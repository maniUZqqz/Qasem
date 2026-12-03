"""API «ورودِ فروشگاه از روی سایت»: شروعِ یک ورود، فهرست و وضعیتِ ورودهای کاربر.

* ``POST /api/v1/site-import/`` {url, store_id?, languages?, name?, brief?, max_pages?, download_images?, max_products?, full?} ⇒ ۲۰۲ و رکوردِ ورود (کارِ Celery در پس‌زمینه)
  (پیش‌فرض «سبک»: مهم‌ترین محصول‌ها؛ ``max_products`` بین ۱۰ تا ۲۰۰؛ ``full`` = ورودِ کامل و سنگین، فقط کارکنان)
* ``GET  /api/v1/site-import/`` ⇒ ورودهای قابلِ‌دیدنِ کاربر (تازه‌ترین اول؛ اعضای فروشگاه هم ورودهای فروشگاهِ خود را می‌بینند)
* ``GET  /api/v1/site-import/<id>/`` ⇒ وضعیت، شمارنده‌ها و گزارشِ «چه نبود»

ایمنی: فقط کاربرِ واردشده؛ نشانیِ داخلی (ضدِ SSRF) رد می‌شود؛ هر کاربر هم‌زمان یک ورودِ فعال؛ سقفِ صفحه ۴۰۰ (کارکنان بیشتر)؛ robots.txt رعایت می‌شود؛
ورود برای فروشگاهِ موجود فقط با دسترسیِ «تنظیمات» آن فروشگاه.
"""
from __future__ import annotations

from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.stores import access

from . import services
from .crawler import CrawlError
from .lean import ImportOptions
from .models import SiteImport

ACTIVE = (SiteImport.State.PENDING, SiteImport.State.CRAWLING, SiteImport.State.BUILDING)


def _as_int(raw) -> int | None:
    """عددِ صحیحِ ورودیِ API یا None (رشتهٔ غیرعددی، بولی، فهرست، …). «۳۹» و «39» هر دو درست است؛ هیچ‌وقت استثنا نمی‌دهد."""
    if isinstance(raw, bool):
        return None
    try:
        return int(str(raw).translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789")).strip())
    except (TypeError, ValueError):
        return None


def public(rec: SiteImport) -> dict:
    """نمایشِ عمومیِ یک ورود برای پنل."""
    return {"id": rec.pk, "url": rec.url, "host": rec.host, "state": rec.state, "state_label": rec.get_state_display(), "message": rec.message,
            "store_id": rec.store_id, "languages": rec.languages, "stats": rec.stats, "missing": (rec.report or {}).get("missing", []),
            "warnings": (rec.report or {}).get("warnings", []), "created_at": rec.created_at, "updated_at": rec.updated_at}


class ImportListView(APIView):
    """فهرست و شروعِ ورودِ فروشگاه از سایت."""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        """ورودهای قابلِ‌دیدنِ کاربرِ جاری: فروشگاه‌هایی که مالک/عضوِ آن‌هاست + ورودهای بی‌فروشگاهِ خودش (حداکثر ۳۰). ورودِ نیمه‌کارِ کهنه اول بسته می‌شود."""
        SiteImport.objects.expire_stale()
        rows = SiteImport.objects.visible_to(request.user).select_related("store")[:30]
        return Response([public(r) for r in rows])

    def post(self, request):
        """ورودِ تازه را می‌سازد و کارِ پس‌زمینه را شروع می‌کند. خطای ورودی (نشانیِ نامعتبر، ``store_id`` غیرعددی، …) ⇒ ۴۰۰ با پیامِ فارسی.
        ورودِ نیمه‌کارِ کهنه (``expire_stale``) پیش از سنجشِ ۴۰۹ بسته می‌شود تا کاربر برای همیشه گیر نماند."""
        from .tasks import run_import_task

        d = request.data
        try:
            url = services.check_url(str(d.get("url") or ""), guard=True)
        except CrawlError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        store_id = None
        if d.get("store_id") not in (None, "", 0, "0"):
            store_id = _as_int(d.get("store_id"))
            if store_id is None:
                return Response({"detail": "شناسهٔ فروشگاه باید یک عدد باشد."}, status=status.HTTP_400_BAD_REQUEST)
        SiteImport.objects.expire_stale()
        if SiteImport.objects.started_by(request.user).filter(state__in=ACTIVE).exists():
            return Response({"detail": "یک ورودِ دیگرِ شما هنوز در جریان است؛ بعد از پایانش دوباره امتحان کنید."}, status=status.HTTP_409_CONFLICT)
        store = access.get_store(request.user, store_id, access.SETTINGS) if store_id is not None else None
        raw_langs = d.get("languages") if isinstance(d.get("languages"), (list, tuple)) else []
        langs = [str(x)[:5] for x in raw_langs if str(x).strip()][:3]
        cap = 1500 if request.user.is_staff else services.API_MAX_PAGES
        try:
            pages = max(10, min(int(d.get("max_pages") or services.API_MAX_PAGES), cap))
        except (TypeError, ValueError):
            pages = services.API_MAX_PAGES
        brief = d.get("brief") if isinstance(d.get("brief"), dict) else {}
        lean_raw: dict = {}
        if request.user.is_staff and d.get("full") is True:                 # ورودِ کامل (همهٔ محصول‌ها و عکس‌های بزرگ) روی سرورِ کم‌جا فقط با کارکنان
            lean_raw["full"] = True
        elif d.get("max_products") not in (None, ""):
            try:
                lean_raw["max_products"] = max(10, min(int(d["max_products"]), 200))
            except (TypeError, ValueError):
                pass
        opts = ImportOptions.from_dict(lean_raw)
        rec = SiteImport.objects.start(request.user, store=store, url=url, host=services.host_key(url), languages=langs,
                                        options={"max_pages": pages, "delay": 1.0, "name": str(d.get("name") or "")[:200], "brief": brief,
                                                 "download_images": bool(d.get("download_images", True)), "lean": opts.to_dict()})
        run_import_task.delay(rec.pk)
        return Response(public(rec), status=status.HTTP_202_ACCEPTED)


class ImportDetailView(APIView):
    """وضعیتِ یک ورود."""
    permission_classes = [IsAuthenticated]

    def get(self, request, pk: int):
        """وضعیت و گزارشِ ورودِ pk (برای مالک/عضوِ فروشگاهِ همان ورود؛ ورودِ بی‌فروشگاه فقط برای شروع‌کننده؛ در غیرِ این صورت ۴۰۴)."""
        SiteImport.objects.expire_stale()
        rec = SiteImport.objects.visible_to(request.user).filter(pk=pk).first()
        if rec is None:
            return Response({"detail": "پیدا نشد."}, status=status.HTTP_404_NOT_FOUND)
        return Response(public(rec))
