"""نماهای HTTP/API اپِ «content» (DRF): CaptionView، VideoScriptView، ImageStudioView،
VoiceGenerateView، VideoGenerateView، ProductReadinessView، VideoCutsView، _owned_product،
_active_script_job، _already_running_response. مسیرها در urls.py به این نماها وصل می‌شوند.

نقشهٔ فایل (خودکار):
اجزای اصلی: CaptionView، VideoScriptView، ImageStudioView، VoiceGenerateView، VideoGenerateView،
ProductReadinessView، VideoCutsView
وابسته به: billing، billing.guards، content.models، content.serializers، content.tasks، jobs،
jobs.models و 15 مورد دیگر
توسط: content.urls، content.views_caption_edit
"""

from django.conf import settings
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.response import Response

from apps.billing import guards
from rest_framework.views import APIView

from apps.jobs import staleness
from apps.jobs.models import Job
from apps.jobs.serializers import JobSerializer
from apps.jobs.services import (
    QUEUE_SETUP_HINT,
    dispatch_job,
    queue_is_available,
    queue_unavailable_response,
)
from apps.products.models import Product

from .models import Caption, GeneratedImage, VideoScript
from .serializers import CaptionSerializer, GeneratedImageSerializer, VideoScriptSerializer
from .tasks import (
    generate_captions_task,
    generate_image_task,
    generate_video_script_task,
    generate_video_task,
    generate_voice_task,
    repurpose_video_task,
)
from apps.stores import access
from services.content import readiness
from services.video import repurpose


def _owned_product(request, pk) -> Product:
    """محصولِ pk را با بررسیِ تعلق به فروشگاهِ کاربر برمی‌گرداند؛ نبود ⇒ ۴۰۴.
    ورودی: request، pk؛ خروجی: Product.
    """
    return get_object_or_404(
        Product.objects.filter(store__in=access.stores_for(request.user)).select_related("store"), pk=pk
    )


def _active_script_job(script, job_type):
    """Live QUEUED/RUNNING job of `job_type` for this script, or None.

    Dead rows are reaped first (apps.jobs.staleness), so a worker that died
    mid-task can never deadlock the next run.
    """
    active = Job.objects.filter(
        store=script.store,
        type=job_type,
        context__script_id=script.id,
    )
    staleness.reap(active)
    return active.filter(state__in=staleness.ACTIVE_STATES).first()


def _already_running_response(job):
    """پاسخِ «کارِ مشابه همین الان در حال اجراست» (با شناسهٔ همان کار) برای جلوگیری از اجرای تکراری.
    ورودی: job؛ خروجی: Response.
    فراخوانی‌ها: Response، JobSerializer.
    """
    return Response(
        {
            "error": {
                "code": "already_running",
                "message": "همین عملیات برای این سناریو در حال اجراست؛ صبر کنید تا تمام شود.",
            },
            "job": JobSerializer(job).data,
        },
        status=status.HTTP_409_CONFLICT,
    )


class CaptionView(APIView):
    """GET = captions of a product; POST = generate new ones (202 + job).

    beter.md #11: a caption is written for a specific CONTENT item — pass
    `image_id` (a GeneratedImage of this product) or `video_script_id`
    (a VideoScript of this product); neither = product-level caption.
    """

    def get(self, request, pk):
        """پاسخ به درخواستِ GET — /api/v1/products/<int:pk>/captions/.
        خروجی: Response.
        مدل‌ها: Caption؛ فراخوانی‌ها: _owned_product، Response، CaptionSerializer.
        """
        product = _owned_product(request, pk)
        # 100, not 30: a shop that keeps its hand-written plan captions next to
        # test runs must still be able to reach the oldest ones (the plan refers
        # to them by number)
        captions = Caption.objects.filter(product=product).select_related(
            "about_image", "about_video", "store"
        )[:100]
        return Response(
            CaptionSerializer(captions, many=True, context={"request": request}).data
        )

    def post(self, request, pk):
        """پاسخ به درخواستِ POST — /api/v1/products/<int:pk>/captions/.
        خروجی: Response | مقدارِ denied | مقدارِ error.
        اثر: نوشتن در دیتابیس؛ مدل‌ها: Job، GeneratedImage، VideoScript؛ فراخوانی‌ها:
        _owned_product، guards.check، objects.create، dispatch_job، job.refresh_from_db،
        Response.
        """
        product = _owned_product(request, pk)
        platforms = request.data.get("platforms") or ["INSTAGRAM", "TELEGRAM", "LINKEDIN"]
        if not isinstance(platforms, list):
            platforms = [str(platforms)]
        platforms = [str(p).upper() for p in platforms]
        tone = str(request.data.get("tone", "") or "")
        objective = str(request.data.get("objective", "") or "")[:2000]

        image_id = request.data.get("image_id")
        video_script_id = request.data.get("video_script_id")
        if image_id and not GeneratedImage.objects.filter(
            product=product, id=image_id
        ).exists():
            return Response(
                {
                    "error": {
                        "code": "invalid_subject",
                        "message": "تصویر انتخاب‌شده متعلق به این محصول نیست.",
                    }
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        if video_script_id and not VideoScript.objects.filter(
            product=product, id=video_script_id
        ).exists():
            return Response(
                {
                    "error": {
                        "code": "invalid_subject",
                        "message": "ویدیوی انتخاب‌شده متعلق به این محصول نیست.",
                    }
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        denied = guards.check(product.store, guards.CAPTIONS, len(platforms))
        if denied is not None:
            return denied

        job = Job.objects.create(
            store=product.store,
            type=Job.Type.CAPTION_GENERATION,
            context={
                "product_id": product.id,
                "platforms": platforms,
                "image_id": image_id,
                "video_script_id": video_script_id,
            },
        )
        error = dispatch_job(
            job,
            generate_captions_task,
            job.id,
            product.id,
            platforms,
            tone,
            objective,
            image_id,
            video_script_id,
        )
        if error is not None:
            return error
        job.refresh_from_db()
        return Response(
            {"job_id": job.id, "job": JobSerializer(job).data}, status=status.HTTP_202_ACCEPTED
        )


class VideoScriptView(APIView):
    """GET = latest script (scenes + segments + final video); POST = generate script."""

    def get(self, request, pk):
        """پاسخ به درخواستِ GET — /api/v1/products/<int:pk>/video-script/.
        خروجی: Response.
        مدل‌ها: VideoScript؛ فراخوانی‌ها: _owned_product، Response، VideoScriptSerializer.
        """
        product = _owned_product(request, pk)
        script = (
            VideoScript.objects.filter(product=product)
            .prefetch_related("scenes", "segments")
            .first()
        )
        if script is None:
            # 200 + null: "no script yet" is a normal state, not an error —
            # a 404 here spammed the browser console on every product page load
            return Response(None)
        return Response(VideoScriptSerializer(script, context={"request": request}).data)

    def post(self, request, pk):
        """پاسخ به درخواستِ POST — /api/v1/products/<int:pk>/video-script/.
        خروجی: مقدارِ error | Response.
        اثر: نوشتن در دیتابیس؛ مدل‌ها: Job؛ فراخوانی‌ها: _owned_product، objects.create،
        dispatch_job، job.refresh_from_db، Response، JobSerializer.
        """
        product = _owned_product(request, pk)
        try:
            total_duration = int(request.data.get("duration") or 30)
        except (TypeError, ValueError):
            total_duration = 30
        total_duration = max(5, min(60, total_duration))
        objective = str(request.data.get("objective", "") or "")[:2000]
        language = str(request.data.get("language", "") or "fa").lower()
        if language not in {"fa", "en"}:
            language = "fa"
        aspect = VideoScript.clean_aspect(request.data.get("aspect"))
        job = Job.objects.create(
            store=product.store,
            type=Job.Type.VIDEO_SCRIPT,
            context={"product_id": product.id, "duration": total_duration, "language": language, "aspect": aspect},
        )
        error = dispatch_job(
            job, generate_video_script_task, job.id, product.id, total_duration, objective, language, aspect
        )
        if error is not None:
            return error
        job.refresh_from_db()
        return Response(
            {"job_id": job.id, "job": JobSerializer(job).data}, status=status.HTTP_202_ACCEPTED
        )


class ImageStudioView(APIView):
    """GET = generated images of a product; POST = generate a new one (202 + job)."""

    def get(self, request, pk):
        """پاسخ به درخواستِ GET — /api/v1/products/<int:pk>/image-studio/.
        خروجی: Response.
        مدل‌ها: GeneratedImage؛ فراخوانی‌ها: _owned_product، Response، GeneratedImageSerializer.
        """
        product = _owned_product(request, pk)
        images = GeneratedImage.objects.filter(product=product)[:30]
        return Response(
            GeneratedImageSerializer(images, many=True, context={"request": request}).data
        )

    def post(self, request, pk):
        """پاسخ به درخواستِ POST — /api/v1/products/<int:pk>/image-studio/.
        خروجی: Response | مقدارِ denied | مقدارِ error.
        اثر: نوشتن در دیتابیس؛ مدل‌ها: Job؛ فراخوانی‌ها: _owned_product، guards.check،
        objects.create، dispatch_job، job.refresh_from_db، Response.
        """
        product = _owned_product(request, pk)
        kind = str(request.data.get("kind", "") or "").upper()
        if kind not in GeneratedImage.Kind.values:
            return Response(
                {
                    "error": {
                        "code": "invalid_kind",
                        "message": f"kind must be one of {list(GeneratedImage.Kind.values)}",
                    }
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        if kind == GeneratedImage.Kind.ENHANCED and not product.images.exists():
            return Response(
                {
                    "error": {
                        "code": "no_product_image",
                        "message": "برای بهبود عکس، اول یک عکس محصول آپلود کنید.",
                    }
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        style = str(request.data.get("style", "") or "")
        instructions = str(request.data.get("instructions", "") or "")
        source_image_id = request.data.get("source_image_id")
        # «سبک تصویر» (apps.looks): سبکِ تصویرسازی‌شده روی «عکس محصول»/«بهبود عکس» که محصولِ واقعی باید عیناً بماند مجاز نیست ⇒ ۴۰۰ با توضیحِ فارسی
        look = str(request.data.get("look", "") or "")
        look_theme = str(request.data.get("look_theme", "") or "")
        if look:
            from apps.looks import compose as looks_compose

            try:
                looks_compose.compose(look, kind, product.store, theme_key=look_theme)
            except looks_compose.LookError as exc:
                return Response(
                    {"error": {"code": exc.code, "message": exc.message_fa}}, status=status.HTTP_400_BAD_REQUEST
                )
        denied = guards.check(product.store, guards.IMAGES, 1)
        if denied is not None:
            return denied

        job = Job.objects.create(
            store=product.store,
            type=Job.Type.IMAGE_GENERATION,
            context={"product_id": product.id, "kind": kind, **({"look": look, "look_theme": look_theme} if look else {})},
        )
        task_args = [job.id, product.id, kind, style, instructions, source_image_id]
        if look:
            task_args += [look, look_theme]
        error = dispatch_job(job, generate_image_task, *task_args)
        if error is not None:
            return error
        job.refresh_from_db()
        return Response(
            {"job_id": job.id, "job": JobSerializer(job).data}, status=status.HTTP_202_ACCEPTED
        )


def _narration_tone(data):
    """لحنِ همین صداگذاری از بدنهٔ درخواست (`tone` + `tone_intensity`/`tone_rate`/`tone_pitch`) ⇒ (dict یا None، پاسخِ خطا یا None).

    ورودی: request.data. خروجی: (ToneSpec.as_dict() وقتی لحنی انتخاب شده، None)؛ بی‌لحن ⇒ (None، None) یعنی پیش‌فرضِ فروشگاه/هویت؛
    لحن یا عددِ نامعتبر ⇒ (None، Response ۴۰۰ با پیامِ فارسی). اثرِ جانبی ندارد (۱۲/۲۰).
    """
    from services.audio import tone as tone_mod

    from .views_audio import _tone_from

    raw = _tone_from(data)
    if raw is None:
        return None, None
    try:
        spec = tone_mod.ToneSpec.from_dict(raw)
    except tone_mod.ToneError as exc:
        return None, Response({"error": {"code": "bad_tone", "message": str(exc)}}, status=status.HTTP_400_BAD_REQUEST)
    return (spec.as_dict() if spec.tone else None), None


class VoiceGenerateView(APIView):
    """صداگذاریِ ویدیوی آماده (گفتار + میکسِ هم‌زمان) با لحنِ اختیاری؛ بدنهٔ غیرِشیء ⇒ ۴۰۰.
    POST /api/v1/video-scripts/{id}/voice/ — TTS + timing-aware mix."""

    def post(self, request, pk):
        """پاسخ به درخواستِ POST — /api/v1/video-scripts/<int:pk>/voice/.
        خروجی: Response | نتیجهٔ _already_running_response | مقدارِ error.
        اثر: نوشتن در دیتابیس؛ مدل‌ها: Job، VideoScript؛ فراخوانی‌ها: get_object_or_404،
        _active_script_job، objects.create، dispatch_job، job.refresh_from_db، Response.
        """
        script = get_object_or_404(
            VideoScript.objects.filter(store__in=access.stores_for(request.user)), pk=pk
        )
        if not isinstance(request.data, dict):          # ۱۲/۲۰ (voicech2): بدنهٔ آرایه/رشته ⇒ ۴۰۰ (پیش‌تر request.data.get ⇒ ۵۰۰)
            return Response({"error": {"code": "bad_body", "message": "بدنهٔ درخواست باید یک شیءِ JSON باشد."}}, status=status.HTTP_400_BAD_REQUEST)
        if not script.final_video:
            return Response(
                {
                    "error": {
                        "code": "no_final_video",
                        "message": "اول باید ویدیوی نهایی تولید شود.",
                    }
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        active = _active_script_job(script, Job.Type.VOICE_GENERATION)
        if active is not None:
            return _already_running_response(active)

        def flag(name: str) -> bool:
            """فیلدِ بولیِ name را از بدنه می‌خواند (پیش‌فرض True؛ رشته‌هایی مثل «false/0/no» ⇒ False).
            ورودی: name: str؛ خروجی: bool.
            """
            value = request.data.get(name, True)
            if isinstance(value, str):
                return value.strip().lower() not in {"0", "false", "no", "off"}
            return bool(value)

        tone, tone_error = _narration_tone(request.data)
        if tone_error is not None:
            return tone_error
        job = Job.objects.create(
            store=script.store,
            type=Job.Type.VOICE_GENERATION,
            # Ambience and effects can be switched off per video; the admin's
            # mix settings decide whether they are available at all.
            context={
                "script_id": script.id,
                "ambience": flag("ambience"),
                "effects": flag("effects"),
                **({"tone": tone} if tone else {}),
            },
        )
        error = dispatch_job(job, generate_voice_task, job.id, script.id)
        if error is not None:
            return error
        job.refresh_from_db()
        return Response(
            {"job_id": job.id, "job": JobSerializer(job).data}, status=status.HTTP_202_ACCEPTED
        )


class VideoGenerateView(APIView):
    """ساختِ ویدیو (خطِ بخش‌های Wan 2.2) با لحنِ اختیاریِ صداگذاری؛ بدنهٔ غیرِشیء ⇒ ۴۰۰.
    POST /api/v1/video-scripts/{id}/generate/ — run the Wan 2.2 segment pipeline."""

    def post(self, request, pk):
        """پاسخ به درخواستِ POST — /api/v1/video-scripts/<int:pk>/generate/.
        خروجی: Response | نتیجهٔ queue_unavailable_response | نتیجهٔ _already_running_response |
        ….
        اثر: نوشتن در دیتابیس؛ مدل‌ها: Job، VideoScript؛ فراخوانی‌ها: get_object_or_404،
        _active_script_job، guards.check، objects.create، dispatch_job، job.refresh_from_db.
        """
        script = get_object_or_404(
            VideoScript.objects.filter(store__in=access.stores_for(request.user)).select_related("product", "store"),
            pk=pk,
        )
        if not isinstance(request.data, dict):          # ۱۲/۲۰ (voicech2): بدنهٔ آرایه/رشته ⇒ ۴۰۰ (پیش‌تر request.data.get ⇒ ۵۰۰)
            return Response({"error": {"code": "bad_body", "message": "بدنهٔ درخواست باید یک شیءِ JSON باشد."}}, status=status.HTTP_400_BAD_REQUEST)
        from apps.shoot.plan import is_service

        if not script.product.images.exists() and not is_service(script.product):      # خدمات و آموزش: صحنه از خودِ سناریو ساخته می‌شود
            return Response(
                {
                    "error": {
                        "code": "no_product_image",
                        "message": "برای تولید ویدیو حداقل یک عکس محصول لازم است.",
                    }
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        # A real Wan 2.2 run takes many minutes — inside a synchronous HTTP
        # request it would time out; require the queue (except in tests).
        # The mode is detected at runtime (Redis up = queue mode), so nothing
        # here has to be switched by hand in .env (beter.md v2 #5).
        if not queue_is_available() and not settings.IS_TEST:
            return queue_unavailable_response(
                message="تولید ویدیو حتماً به صف پردازش نیاز دارد (هر کلیپ چند دقیقه طول "
                "می‌کشد و داخل یک درخواست وب جا نمی‌شود). Redis روشن نیست. "
                + QUEUE_SETUP_HINT
            )
        active = _active_script_job(script, Job.Type.VIDEO_GENERATION)
        if active is not None:
            return _already_running_response(active)
        seconds = sum(scene.duration for scene in script.scenes.all()) or script.total_duration
        denied = guards.check(script.store, guards.VIDEO_SECONDS, int(seconds))
        if denied is not None:
            return denied
        tone, tone_error = _narration_tone(request.data)      # لحنِ صداگذاریِ خودکارِ پس از ساخت (۱۲/۲۰)
        if tone_error is not None:
            return tone_error

        job = Job.objects.create(
            store=script.store,
            type=Job.Type.VIDEO_GENERATION,
            context={"script_id": script.id, "product_id": script.product_id, **({"tone": tone} if tone else {}),
                     # کارتِ پایانی با عکسِ واقعیِ کالا (services/video/endcard.py)؛ فقط «نه»ِ صریح خاموشش می‌کند
                     "end_card": str(request.data.get("end_card", True)).strip().lower() not in {"0", "false", "no", "off"}},
        )
        error = dispatch_job(job, generate_video_task, job.id, script.id)
        if error is not None:
            return error
        job.refresh_from_db()
        return Response(
            {"job_id": job.id, "job": JobSerializer(job).data}, status=status.HTTP_202_ACCEPTED
        )


class ProductReadinessView(APIView):
    """GET what is missing before a good version of this can be made. §25.

    Advanced mode's whole value is in *what* it asks. A form that demands eight
    fields before it will do anything is a form nobody fills in; one that says
    "this needs a photo of the sole, because the scene shows the shoe from
    below" gets answered.
    """

    def get(self, request, pk):
        """پاسخ به درخواستِ GET — /api/v1/products/<int:pk>/readiness/.
        خروجی: Response.
        مدل‌ها: Product؛ فراخوانی‌ها: get_object_or_404، Response، readiness.summary،
        access.stores_for.
        """
        product = get_object_or_404(
            Product.objects.filter(store__in=access.stores_for(request.user))
            .select_related("store"),
            pk=pk,
        )
        kind = request.query_params.get("kind", readiness.VIDEO).upper()
        if kind not in (readiness.VIDEO, readiness.POSTER,
                        readiness.PRODUCT_SHOT, readiness.CAPTION):
            return Response(
                {"error": {"code": "bad_kind", "message": "نوع خروجی نامعتبر است."}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(readiness.summary(product, kind))


class VideoCutsView(APIView):
    """The platform-shaped cuts of one finished video. §10 of `ایده‌ها.md`."""

    def get(self, request, pk):
        """پاسخ به درخواستِ GET — /api/v1/video-scripts/<int:pk>/cuts/.
        خروجی: Response.
        مدل‌ها: VideoScript؛ فراخوانی‌ها: get_object_or_404، Response،
        repurpose.available_formats، access.stores_for، media.reading، probe_duration.
        """
        script = get_object_or_404(
            VideoScript.objects.filter(store__in=access.stores_for(request.user)),
            pk=pk,
        )
        source = script.final_video_voiced or script.final_video
        duration = None
        if source:
            try:
                from services.media import files as media
                from services.video.ffmpeg import probe_duration

                with media.reading(source) as path:
                    duration = probe_duration(path)
            except Exception:  # noqa: BLE001 — the list still works without it
                duration = None

        return Response({
            "available": repurpose.available_formats(duration),
            "cuts": [
                {
                    "format": cut.format,
                    "url": cut.video.url,
                    "trimmed": cut.trimmed,
                    "has_audio": cut.has_audio,
                }
                for cut in script.cuts.all()
            ],
            "ready": bool(source),
        })

    def post(self, request, pk):
        """پاسخ به درخواستِ POST — /api/v1/video-scripts/<int:pk>/cuts/.
        خروجی: Response | مقدارِ failed.
        اثر: نوشتن در دیتابیس؛ مدل‌ها: Job، VideoScript؛ فراخوانی‌ها: get_object_or_404،
        objects.create، dispatch_job، Response، JobSerializer، access.stores_for.
        """
        script = get_object_or_404(
            VideoScript.objects.filter(store__in=access.stores_for(request.user))
            .select_related("store"),
            pk=pk,
        )
        if not (script.final_video_voiced or script.final_video):
            return Response(
                {"error": {
                    "code": "no_video",
                    "message": "اول ویدیوی نهایی را بسازید، بعد برش بگیرید.",
                }},
                status=status.HTTP_400_BAD_REQUEST,
            )

        formats = request.data.get("formats") or None
        job = Job.objects.create(
            store=script.store, type=Job.Type.VIDEO_CONCAT,
            context={"script_id": script.id, "repurpose": True},
        )
        failed = dispatch_job(job, repurpose_video_task, job.id, script.id, formats)
        if failed is not None:
            return failed
        return Response({"job_id": job.id, "job": JobSerializer(job).data})
