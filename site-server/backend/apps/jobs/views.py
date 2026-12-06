"""نماهای HTTP/API اپِ «jobs» (DRF): JobDetailView، JobListView، JobCancelView، JobRetryView.
مسیرها در urls.py به این نماها وصل می‌شوند.

نقشهٔ فایل (خودکار):
اجزای اصلی: JobDetailView، JobListView، JobCancelView، JobRetryView
وابسته به: jobs.cancellation، jobs.models، jobs.retry، jobs.serializers، jobs.staleness، stores،
stores.access
توسط: jobs.urls
"""

from rest_framework import generics, status
from rest_framework.response import Response
from rest_framework.views import APIView

from . import cancellation, staleness
from .models import Job
from .serializers import JobSerializer
from apps.stores import access


class JobDetailView(generics.RetrieveAPIView):
    """One job. Dead rows are reaped on read so a poller always terminates."""

    serializer_class = JobSerializer

    def get_queryset(self):
        """پرس‌وجوی پایهٔ این نما (چه ردیف‌هایی دیده شوند).
        مدل‌ها: Job؛ فراخوانی‌ها: staleness.reap، access.stores_for.
        """
        qs = Job.objects.filter(store__in=access.stores_for(self.request.user))
        staleness.reap(qs)
        return qs


class JobListView(generics.ListAPIView):
    """نمای API «کار (فهرست)»؛ مسیر: /api/v1/jobs/."""
    serializer_class = JobSerializer

    def get_queryset(self):
        """پرس‌وجوی پایهٔ این نما (چه ردیف‌هایی دیده شوند).
        مدل‌ها: Job؛ فراخوانی‌ها: staleness.reap، access.stores_for، qs.none.
        """
        qs = Job.objects.filter(store__in=access.stores_for(self.request.user))
        # every listing reaps first: a panel that re-attaches on mount must
        # never latch onto a job that can no longer finish (beter.md v2 #1/#2)
        staleness.reap(qs)
        params = self.request.query_params
        state = params.get("state")
        if state:
            qs = qs.filter(state=state)
        # active=true → only jobs that are still in flight; lets the frontend
        # re-attach its progress polling after a page refresh (beter.md #2)
        if params.get("active") in ("true", "1"):
            qs = qs.filter(state__in=staleness.ACTIVE_STATES)
        job_type = params.get("type")
        if job_type:
            qs = qs.filter(type=job_type)
        # ?store=<id>: فقط کارهای همان فروشگاه (پیش‌تر نادیده گرفته می‌شد و «صفِ تولید» ِ هر فروشگاه کارهای همهٔ فروشگاه‌های کاربر را نشان می‌داد)؛
        # فروشگاهِ نامعتبر یا غیرِ عددی ⇒ فهرستِ خالی، نه خطا و نه نشتِ فروشگاهِ دیگر (qs از پیش به فروشگاه‌های قابلِ‌دسترسِ کاربر محدود است)
        raw_store = params.get("store")
        if raw_store:
            try:
                qs = qs.filter(store_id=int(raw_store))
            except (TypeError, ValueError):
                qs = qs.none()
        for param, field in (("product_id", "context__product_id"), ("script_id", "context__script_id")):
            raw = params.get(param)
            if raw:
                try:
                    qs = qs.filter(**{field: int(raw)})
                except (TypeError, ValueError):
                    qs = qs.none()
        return qs


class JobCancelView(APIView):
    """POST /api/v1/jobs/{id}/cancel/ — stop the job and undo what can be undone.

    This used to flip the row to CANCELLED and nothing else, which looks the
    same from the panel and is not the same for the shop: the credit stayed
    spent. `apps.jobs.cancellation` now also hands the credit back, removes the
    half-written files, and releases the GPU. See that module for why the
    ordering is what it is.
    """

    def post(self, request, pk):
        """پاسخ به درخواستِ POST — /api/v1/jobs/<int:pk>/cancel/.
        خروجی: Response.
        مدل‌ها: Job؛ فراخوانی‌ها: cancellation.cancel، job.refresh_from_db، Response،
        JobSerializer، access.stores_for.
        """
        job = Job.objects.filter(store__in=access.stores_for(request.user), pk=pk).first()
        if job is None:
            return Response(
                {"error": {"code": "not_found", "message": "این Job وجود ندارد."}},
                status=status.HTTP_404_NOT_FOUND,
            )
        outcome = cancellation.cancel(job, actor=request.user)
        job.refresh_from_db()
        return Response({**JobSerializer(job).data, "cancellation": outcome})


class JobRetryView(APIView):
    """POST /api/v1/jobs/{id}/retry/ — «پردازشِ دوباره» برای کارِ ناموفق یا لغوشده (apps.jobs.retry).

    همان تسک با همان ورودی‌ها روی همان ردیف دوباره فرستاده می‌شود؛ اعتبار را خودِ تسک مثلِ بارِ اول رزرو می‌کند.
    """

    def post(self, request, pk):
        """پاسخ به درخواستِ POST — /api/v1/jobs/<int:pk>/retry/.
        خروجی: Response.
        مدل‌ها: Job؛ فراخوانی‌ها: Response، retry.retry، JobSerializer، access.stores_for.
        """
        from . import retry

        job = Job.objects.filter(store__in=access.stores_for(request.user), pk=pk).first()
        if job is None:
            return Response(
                {"error": {"code": "not_found", "message": "این Job وجود ندارد."}},
                status=status.HTTP_404_NOT_FOUND,
            )
        try:
            job = retry.retry(job, actor=request.user)
        except retry.RetryError as exc:
            return Response({"error": {"code": "retry_refused", "message": exc.message}}, status=exc.status)
        return Response({**JobSerializer(job).data, "notice": "کار دوباره در صف گذاشته شد."})


class StoreQueueOverviewView(APIView):
    """GET /api/v1/stores/<id>/queue-overview/ — کارهای منتظرِ سرورِ پردازش و در حالِ ساختِ فروشگاه از همهٔ بخش‌ها (موشن، پوستر، صدا، شخصیت، طراحی، صفِ پردازش).

    «صفِ تولید» تا پیش از این فقط ``jobs.Job`` را می‌شمرد و برای ۲۴ کارِ منتظر «صف خالی است» می‌نوشت؛ این نما همان کارها را با شمارش و وضعِ گره می‌دهد.
    دسترسی: خواندنِ فروشگاه (``access.CONTENT``)؛ هیچ‌چیز نمی‌نویسد."""

    def get(self, request, store_id):
        """⇒ {rows، counts، node، at}. فروشگاهِ ناموجود/بی‌دسترسی ⇒ همان ۴۰۴/۴۰۳ ِ ``access.get_store``."""
        from . import queue_overview

        store = access.get_store(request.user, store_id, access.CONTENT, write=False)
        return Response(queue_overview.overview(store))

