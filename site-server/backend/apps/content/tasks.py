"""Celery tasks for the content domain.

Caption/script tasks run on the `ai` queue; video generation runs on the `gpu`
queue with concurrency 1 (see settings.CELERY_TASK_ROUTES).
"""
# ── نقشهٔ فایل (خودکار؛ با تغییرِ ساختار به‌روز کنید) ──
# اجزای اصلی: generate_captions_task، generate_video_script_task، generate_image_task، generate_voice_task،
# generate_video_task، repurpose_video_task
# وابسته به: ai.models، ai.services، billing، billing.credits، billing.models، billing.services، brandchar.inject و 43
# مورد دیگر
# توسط: ai.views_trends، api_platform.views، content.views، jobs.management.commands.selftest، jobs.resume
# آزمون‌ها: content.tests، content.tests_caption_rules، content.tests_finishing، content.tests_incremental و 1 مورد دیگر
import contextlib
import logging
import shutil
from functools import partial
from pathlib import Path

from celery import shared_task
from django.conf import settings

from apps.ai.models import AIRequest, ProductIntelligence
from apps.ai.services import recorded_json_call
from apps.brandchar.inject import with_persona
from apps.jobs.models import Job
from apps.products.models import Product
from services import gpu
from apps.billing import credits
from apps.billing import services as billing
from apps.billing.models import Usage
from services.research import news as real_news
from services.ai import modest, modest_check, providers
from services.ai.gateway import text_provider
from services.ai.prompts import captions as caption_prompts
from services.ai.prompts import cast, moves, on_camera
from services.ai.prompts.tips import with_tips
from services.ai.prompts import image_studio as image_prompts
from services.ai.prompts import video_script as script_prompts
from services.ai.router import TASK_REASONING, models_for
from services.audio import narration, soundscape
from services.audio.tts import get_tts_provider
from services.comfyui import steady, style_models
from services.comfyui.client import ComfyUIClient, ComfyUIUnavailable
from services.comfyui.workflows import both_ends, load_workflow, patch_workflow
from services.imaging.preprocess import fit_guide, prepare_source_image
from services.media import files as media
from apps.jobs import metrics
from apps.jobs.metrics import RenderMetric
from services.video import anchor as video_anchor
from services.video import framing
from services.video import enhance as video_enhance
from services.audio import profile as voice_profile
from services.video import autofix, pose_check, presenter_look, product_lock, qc, repair, repurpose, scene_state
from services.video.ffmpeg import (
    concat_audio,
    make_silence,
    concat_videos,
    extract_last_frame,
    mix_audio,
    probe_duration,
)

from . import poster_copy
from .models import (
    Caption,
    GeneratedImage,
    VideoCut,
    VideoScene,
    VideoScript,
    VideoSegment,
)

logger = logging.getLogger(__name__)

NEGATIVE_PROMPT = (
    "blurry, low quality, distorted, deformed, text, letters, words, writing, "
    "typography, captions, arabic script, gibberish letters, watermark, logo overlay"
)
WAN_FPS = 16


def _media_rel(path: Path) -> str:
    """مسیرِ زیرِ MEDIA_ROOT را به نامِ نسبیِ قابلِ استفاده در FileField تبدیل می‌کند؛ ورودی: path؛ خروجی: str.

    Path under MEDIA_ROOT → relative name usable in a FileField."""
    return media.media_rel(path)


def _caption_subject(product, image_id, video_script_id):
    """محتوایی (تصویر/فیلم‌نامه/محصول) که این کپشن درباره‌اش است را پیدا می‌کند؛ ورودی: product، image_id، video_script_id.

    Resolve the content item this caption is about (beter.md #11)."""
    about_image = about_video = None
    subject = None
    if image_id:
        about_image = GeneratedImage.objects.filter(product=product, id=image_id).first()
        if about_image:
            subject = {
                "type": "image",
                "kind": about_image.kind,
                "concept": about_image.concept,
                "style": about_image.style,
                "instructions": about_image.instructions,
            }
    elif video_script_id:
        about_video = (
            VideoScript.objects.filter(product=product, id=video_script_id)
            .prefetch_related("scenes")
            .first()
        )
        if about_video:
            subject = {
                "type": "video",
                "concept": about_video.concept,
                "cta": about_video.cta,
                "duration": about_video.total_duration,
                "narrations": [
                    s.narration for s in about_video.scenes.all() if s.narration.strip()
                ],
            }
    return about_image, about_video, subject


def _recent_ctas(store, limit=8):
    """فراخوان‌هایی (CTA) که این فروشگاه اخیراً به‌کار برده، تازه‌ترین اول و بی‌تکرار؛ تا کپشنِ تازه با همان جمله تمام نشود؛ خروجی: فهرستِ متن.

    The calls to action this shop already used, newest first and distinct.
    The prompt shows them so a new caption does not end with the same sentence
    (11 of the 33 stored captions of one shop did)."""
    seen = []
    rows = Caption.objects.filter(store=store).exclude(cta="").order_by("-id")
    for cta in rows.values_list("cta", flat=True)[: limit * 6]:
        cta = (cta or "").strip()
        if cta and cta not in seen:
            seen.append(cta)
        if len(seen) >= limit:
            break
    return seen


def _caption_attempt_budget(provider, models) -> int:
    """چند مدل برای یک درخواستِ کپشن امتحان می‌شود (همان حسابِ recorded_json_call) تا آخرین تلاش پیش‌نویسِ دارای هشدار را بپذیرد؛ خروجی: int.

    How many models `recorded_json_call` will try for one request — the same
    arithmetic as there — so the last one can accept a draft with warnings
    instead of failing the whole job."""
    conf = settings.UPMARKET_AI
    cap = 1 if not conf.get("MODEL_FALLBACK_ENABLED", True) else conf.get("MODEL_MAX_ATTEMPTS", 2)
    try:
        from apps.ai.services import _models_for_provider

        count = len(_models_for_provider(provider, [m for m in models if m]))
    except Exception:  # noqa: BLE001
        count = len([m for m in models if m])
    return max(1, min(count, int(cap)))


def _guard_warnings(captions, store) -> dict:
    """نگهبانِ کپشن (caption_guard) را روی کپشن‌های تازه‌نوشته‌شده اجرا می‌کند؛ ورودی: captions، store؛ خروجی: {شناسهٔ کپشن: [پیام‌ها]}؛ هرگز استثنا نمی‌دهد (خطای نگهبان نباید کپشن‌ها را از دست بدهد).

    `caption_guard` over freshly written captions: {caption id: [message, ...]}.

    The guard used to run only when a caption was displayed, so a caption with
    a wrong price was stored and logged as a success. Run at generation, the
    result is kept in the job (and the panel shows the same warnings beside the
    text). Never raises: a guard failure must not lose the captions."""
    try:
        from . import caption_guard

        from collections import Counter

        banned = caption_guard.banned_for(store)
        from apps.stores import brand_packs

        brand = brand_packs.pack_info(store)
        # the same inputs as the panel's serializer, so the stored warnings are the ones the owner will see:
        # how many drafts of the SAME product open with the same line
        hooks = {}
        for caption in captions:
            if caption.product_id not in hooks:
                hooks[caption.product_id] = Counter(
                    caption_guard.hook_key(text)
                    for text in Caption.objects.filter(product_id=caption.product_id).values_list("short_text", flat=True)
                )
        found = {}
        for caption in captions:
            warnings = caption_guard.check(caption, banned, hooks[caption.product_id], brand)
            if warnings:
                found[caption.id] = [w["message"] for w in warnings]
        return found
    except Exception:  # noqa: BLE001
        logger.exception("caption_guard failed for store %s", getattr(store, "id", None))
        return {}


def _subject_of(product) -> str:
    """رشته‌ای که نکته باید از آن باشد: نام و توضیحِ خودِ محصول. توضیحِ فروشگاه فقط وقتی محصول توضیحی ندارد (با آن، نکتهٔ «عادتِ تمرین» دربارهٔ کار با برنامهٔ چغر می‌شد)."""
    about = str(getattr(product, "description", "") or getattr(product, "short_description", "") or "")
    return f"{getattr(product, 'name', '')}: {about}" if about else f"{getattr(product, 'name', '')}. {product.store.description or product.store.name}"


def _real_tips(job, product, provider, models, objective, max_words: int = 20) -> list:
    """نکته‌های مشخصِ یک پستِ آموزشی («یک عادتِ کوچک…»)، با یک درخواستِ کوچکِ جدا پیش از متنِ اصلی (`services.ai.prompts.tips`).
    ورودی: کار، محصول، ارائه‌دهنده، مدل‌ها، هدف؛ خروجی: list[str]؛ هدفِ غیرِآموزشی یا خطا ⇒ []."""
    from apps.content.caption_rules import wants_tips
    from services.ai.prompts import moves, tips as tips_prompts

    if not wants_tips(objective):
        return []
    store = product.store
    known = moves.for_objective(objective, tips_prompts.wanted(objective), _subject_of(product), seed=getattr(job, "id", 0) or 0)
    if known:                                                      # «سه حرکتِ کششی»: دستورِ بدنی را مدل حدس نمی‌زند
        return known
    brand = str(getattr(store, "display_name", "") or store.name or "")
    try:
        from apps.content import caption_rules, poster_copy

        facts = poster_copy.facts(product)                        # «فشار را روی ۲٫۵ بار تنظیم کنید» برای کالایی که فشارش نوشته نشده، نکته نیست؛ مشخصهٔ ساختگی است
        tips, prompt = [], tips_prompts.build_tips_prompt(objective, _subject_of(product), max_words)
        for _turn in range(2):
            parsed, _row = recorded_json_call(
                job=job, store=store, task_type=AIRequest.TaskType.REASONING, prompt_id=tips_prompts.TIPS_PROMPT_ID, prompt_version=tips_prompts.TIPS_PROMPT_VERSION,
                provider=provider, models=models, prompt=prompt, system=tips_prompts.TIPS_SYSTEM,
                validate=lambda p: tips_prompts.validate_tips(p, brand), validation_message="نکته‌ها ناقص بود",
            )
            made_up = {t: said for t in parsed["tips"] if (said := caption_rules.claim_problem(t, facts))}
            tips += [t for t in parsed["tips"] if t not in made_up and t not in tips]
            if not made_up or len(tips) >= min(2, tips_prompts.wanted(objective)):
                break                                             # نکتهٔ ساختگی هرگز برنمی‌گردد؛ کم آمد، یک بارِ دیگر می‌پرسیم
            prompt += "\nRejected, because the product data does not say it: " + "; ".join(f"«{v}»" for v in made_up.values()) + ". Give tips that need no figure or claim about the product."
        if len(tips) > tips_prompts.wanted(objective):
            # پرسشِ دوم: از میانِ نامزدها فقط آن‌ها که به همین هدف می‌رسانند («روزی یک وعده سبزی» جوابِ «پیوسته ماندنِ تمرین» نیست)
            try:
                best, _row = recorded_json_call(
                    job=job, store=store, task_type=AIRequest.TaskType.REASONING, prompt_id="content_tips_pick", prompt_version=tips_prompts.TIPS_PROMPT_VERSION,
                    provider=provider, models=models, prompt=tips_prompts.build_pick_prompt(objective, tips), system=tips_prompts.TIPS_SYSTEM,
                    validate=lambda p: (isinstance(p, dict) and isinstance(p.get("scores"), list), ["scores"]), validation_message="انتخابِ نکته‌ها ناقص بود",
                )
                return tips_prompts.picked(best, tips, objective)
            except Exception as exc:  # noqa: BLE001 — انتخاب کمک است؛ بی آن همان ترتیبِ اول
                logger.info("tips: pick skipped (%s)", exc)
        return tips[:tips_prompts.wanted(objective)]
    except Exception as exc:  # noqa: BLE001 — نکتهٔ آماده کمک است؛ بی آن هم متن مثلِ قبل ساخته می‌شود
        logger.info("tips: skipped (%s)", exc)
        return []


def _one_tip(job, product, provider, models, objective, tips: list) -> list:
    """وقتی سفارش «یک عادت» یا «یک نکته» است: بهترین نکته با متنِ کاملش (`services.ai.prompts.one_tip`).
    ورودی: کار، محصول، ارائه‌دهنده، مدل‌ها، هدف، نکته‌های سنجیده؛ خروجی: [همان یک نکته با story]؛ سفارشِ دیگر ⇒ همان نکته‌ها.
    جوابِ ناجور هم سه نکته برنمی‌گرداند: پاره‌های درستِ دو جواب کنارِ همان یک نکته می‌نشینند."""
    from services.ai.promise import promises_one
    from services.ai.prompts import one_tip
    from services.ai.prompts.moves import Tip

    if not tips or getattr(tips[0], "exact", False) or not promises_one(objective):
        return tips
    from apps.content import poster_copy

    best, said, refused, facts = Tip(str(tips[0]), getattr(tips[0], "picture", "")), {}, [], poster_copy.facts(product)
    for _turn in range(2):
        try:
            answer, _row = recorded_json_call(
                job=job, store=product.store, task_type=AIRequest.TaskType.REASONING, prompt_id=one_tip.PROMPT_ID, prompt_version=one_tip.PROMPT_VERSION,
                provider=provider, models=models, prompt=one_tip.build(objective, tips[0], refused), system=one_tip.SYSTEM,
                validate=lambda p: (isinstance(p, dict) and bool(p.get("how")), ["how"]), validation_message="متنِ نکته ناقص بود",
            )
        except Exception as exc:  # noqa: BLE001 — کمک است؛ بی آن هم کپشن با نکته‌ها ساخته می‌شود
            logger.info("one tip: skipped (%s)", exc)
            break
        good, refused = one_tip.parts(answer, tips[0], facts)
        said = {**said, **good}
        if not refused or {"hook", "how", "change"} <= set(said):
            break
    if refused:
        logger.info("one tip: kept %s, refused (%s)", sorted(said), "; ".join(refused))
    if said.get("hook") or said.get("how") or said.get("whole"):      # هیچ پاره‌ای درست نبود ⇒ همان یک نکته، بی متنِ آماده؛ نویسندهٔ کپشن فقط همان را می‌بیند
        best.story = one_tip.text(said, best)
    return [best]


def _news_story(job, product, provider, models, objective, news: list, tips: list) -> list:
    """متنِ سنجیدهٔ کپشنِ خبری: یک خبر برگزیده و درسِ همان خبر نوشته می‌شود (`services.ai.prompts.news_story`).
    ورودی: کار، محصول، ارائه‌دهنده، مدل‌ها، هدف، ردیف‌های خبر، نکته‌های آماده؛ خروجی: [همان یک ردیف با کلیدِ story]؛ نشد ⇒ همان ردیف‌ها."""
    from services.ai.prompts import news_story

    if not news:
        return news
    refused = []
    for _turn in range(2):
        try:
            answer, _row = recorded_json_call(
                job=job, store=product.store, task_type=AIRequest.TaskType.REASONING, prompt_id=news_story.PROMPT_ID, prompt_version=news_story.PROMPT_VERSION,
                provider=provider, models=models, prompt=news_story.build(objective, _subject_of(product), news, refused), system=news_story.SYSTEM,
                validate=lambda p: (isinstance(p, dict) and bool(p.get("what")), ["what"]), validation_message="متنِ خبر ناقص بود",
            )
        except Exception as exc:  # noqa: BLE001 — کمک است؛ بی آن هم کپشن با تیتر و منبعِ واقعی ساخته می‌شود
            logger.info("news story: skipped (%s)", exc)
            return news
        story, refused = news_story.read(answer, news, last=_turn == 1)
        if story:
            if tips:                                               # «خبرِ روز و یک نکتهٔ تمرینی»: کارِ امروز همان نکتهٔ سنجیده است
                story["today"] = str(tips[0])
            return [dict(story["row"], story=news_story.text(story, story["row"]))]
    logger.info("news story: refused (%s)", "; ".join(refused))
    return news


@shared_task(bind=True)
def generate_captions_task(
    self, job_id, product_id, platforms, tone="", objective="", image_id=None, video_script_id=None
):
    """تسکِ Celery: کپشن‌های محصول را با هوش‌مصنوعی می‌سازد (خروجی اعتبارسنجی می‌شود) و نتیجه را در Job ثبت می‌کند.
    ورودی: job_id، product_id، platforms، tone = «»، objective = «»، image_id = None،
    video_script_id = None؛ خروجی: dict با کلیدهای caption_ids/warnings | dict با کلیدهای error.
    اثر: نوشتن در دیتابیس؛ مدل‌ها: Job، Caption، ProductIntelligence، Product؛ فراخوانی‌ها:
    shared_task، _caption_subject، job.mark_running، models_for، gpu.before_ollama_work،
    text_provider.
    """
    job = Job.objects.get(id=job_id)
    try:
        product = (
            Product.objects.select_related("store").prefetch_related("attributes").get(id=product_id)
        )
        intelligence = ProductIntelligence.objects.filter(product=product).first()
        requested = [p for p in (platforms or []) if p in caption_prompts.PLATFORMS] or [
            "INSTAGRAM",
            "TELEGRAM",
            "LINKEDIN",
        ]
        about_image, about_video, subject = _caption_subject(product, image_id, video_script_id)
        job.total_steps = 1
        job.mark_running("در حال نوشتن کپشن‌ها")
        reasoning_models = models_for(TASK_REASONING)
        gpu.before_ollama_work(reasoning_models[0])

        provider = text_provider(product.store)

        # The prompt's own rules are enforced on the answer (hashtag and emoji
        # caps are fixed in place; a pasted instruction word, a foreign price, a
        # CTA that is not a command and a medium text that equals the long one
        # send the call to the next model). On the LAST model the same findings
        # are kept as warnings instead, so the owner gets a draft, not an error.
        calls = {"n": 0}
        budget = _caption_attempt_budget(provider, reasoning_models)
        news = real_news.rows_for(objective, product.store.description or "")       # «خبرِ ورزشیِ روز» ⇒ تیترهای واقعیِ خبرگزاری‌ها
        tips = _real_tips(job, product, provider, reasoning_models, objective)      # «یک عادتِ کوچک» ⇒ خودِ عادت، پیش از کپشن
        tips = tips if news else _one_tip(job, product, provider, reasoning_models, objective, tips)      # سفارشِ «یک عادت» ⇒ یک عادت، کامل
        news = _news_story(job, product, provider, reasoning_models, objective, news, tips)      # «درسی که از آن می‌گیریم» ⇒ درسِ همین خبر، نه حرفِ کلی

        def _validate(parsed):
            """خروجیِ هوش‌مصنوعی را برای کپشن‌ها اعتبارسنجی می‌کند و شمارندهٔ تلاش را یکی زیاد می‌کند.
            ورودی: parsed؛ خروجی: نتیجهٔ validate_captions.
            فراخوانی‌ها: validate_captions.
            """
            calls["n"] += 1
            return caption_prompts.validate_captions(
                parsed, set(requested), product=product, strict=calls["n"] < budget, said=objective, news=news, tips=tips,
            )

        prompt = caption_prompts.build_captions_prompt(
            product, intelligence, requested, tone, with_tips(real_news.brief(objective, rows=news), tips), subject,
            avoid_ctas=_recent_ctas(product.store),
        )
        parsed, request_row = recorded_json_call(
            job=job,
            store=product.store,
            task_type=AIRequest.TaskType.REASONING,
            prompt_id=caption_prompts.CAPTIONS_PROMPT_ID,
            prompt_version=caption_prompts.CAPTIONS_PROMPT_VERSION,
            provider=provider,
            models=reasoning_models,
            prompt=prompt,
            system=with_persona(product.store, caption_prompts.CAPTIONS_SYSTEM, "caption"),
            # validated inside the call: an incomplete answer moves on to the
            # next installed model instead of failing the job
            validate=_validate,
            validation_message="خروجی کپشن ناقص بود",
        )

        # یک مدل بیشتر نصب نیست که «مدلِ بعدی» جوابِ بهتری بدهد؛ پس اگر جواب ایراد داشت یک بار با گفتنِ همان ایرادها دوباره پرسیده می‌شود
        weak = parsed.get("weak") or []
        if weak:
            try:
                again, again_row = recorded_json_call(
                    job=job, store=product.store, task_type=AIRequest.TaskType.REASONING,
                    prompt_id=caption_prompts.CAPTIONS_PROMPT_ID, prompt_version=caption_prompts.CAPTIONS_PROMPT_VERSION,
                    provider=provider, models=reasoning_models, prompt=prompt + caption_prompts.retry_note(weak),
                    system=with_persona(product.store, caption_prompts.CAPTIONS_SYSTEM, "caption"),
                    validate=lambda p: caption_prompts.validate_captions(p, set(requested), product=product, strict=False, said=objective, news=news, tips=tips),
                    validation_message="خروجی کپشن ناقص بود",
                )
                if len(again.get("weak") or []) < len(weak):
                    parsed, request_row = again, again_row
            except Exception as exc:  # noqa: BLE001 — تلاشِ دوم اختیاری است؛ جوابِ اول (پاک‌شده) می‌ماند
                logger.info("captions: second try failed (%s)", exc)

        created_ids = []
        created = []
        for item in parsed["captions"]:
            caption = Caption.objects.create(
                store=product.store,
                product=product,
                platform=item["platform"],
                tone=tone,
                objective=objective,
                short_text=item["short"],
                medium_text=item["medium"],
                long_text=item["long"],
                hashtags=item["hashtags"],
                cta=item["cta"],
                about_image=about_image,
                about_video=about_video,
                source_request=request_row,
            )
            created_ids.append(caption.id)
            created.append(caption)

        if created_ids:
            billing.commit(
                billing.reserve(
                    product.store, Usage.Metric.CAPTIONS, len(created_ids), job=job,
                    detail=f"product {product.id}",
                    external=not providers.uses_own_gpu(providers.TEXT),
                )
            )

        warnings = _guard_warnings(created, product.store)
        job.mark_progress(1, "")
        job.mark_completed({"caption_ids": created_ids, "warnings": warnings})
        return {"caption_ids": created_ids, "warnings": warnings}
    except Exception as exc:  # noqa: BLE001
        logger.exception("Caption job %s failed", job_id)
        job.mark_failed(exc)
        return {"error": str(exc)}


@shared_task(bind=True)
def generate_video_script_task(self, job_id, product_id, total_duration=30, objective="", language="fa", aspect="9:16"):
    """تسکِ Celery: فیلم‌نامهٔ ویدیو را برای محصول (مدت، هدف، ...) با هوش‌مصنوعی می‌سازد و در Job ثبت می‌کند.
    ورودی: job_id، product_id، total_duration = 30، objective = «»، language = «fa»، aspect = «9:16»؛ خروجی: dict
    با کلیدهای script_id | dict با کلیدهای error.
    اثر: نوشتن در دیتابیس؛ مدل‌ها: Job، VideoScript، VideoScene، ProductIntelligence، Product؛
    فراخوانی‌ها: shared_task، job.mark_running، models_for، gpu.before_ollama_work،
    text_provider، recorded_json_call.
    """
    job = Job.objects.get(id=job_id)
    try:
        product = (
            Product.objects.select_related("store").prefetch_related("attributes").get(id=product_id)
        )
        intelligence = ProductIntelligence.objects.filter(product=product).first()
        segment_duration = settings.UPMARKET_AI["VIDEO_SEGMENT_DURATION"]
        aspect = VideoScript.clean_aspect(aspect)
        job.total_steps = 1
        job.mark_running("در حال نوشتن سناریوی ویدیو")
        reasoning_models = models_for(TASK_REASONING)
        gpu.before_ollama_work(reasoning_models[0])

        provider = text_provider(product.store)
        news = real_news.rows_for(objective, product.store.description or "")       # فیلمِ خبری فقط از تیترهای واقعیِ خبرگزاری‌ها می‌گوید
        tips = _real_tips(job, product, provider, reasoning_models, objective, max_words=max(9, int(segment_duration * 2.2))) if language == "fa" else []
        prompt = script_prompts.build_video_script_prompt(
            product, intelligence, int(total_duration), segment_duration,
            with_tips(real_news.brief(objective, rows=news) + (real_news.PICTURE_NOTE if news else ""), tips), language, aspect)

        def _write(note: str = ""):
            """یک بار نوشتنِ فیلم‌نامه با مدل. ورودی: یادداشتِ ایرادِ جوابِ قبل؛ خروجی: (جواب، ردیفِ درخواست)."""
            return recorded_json_call(
                job=job,
                store=product.store,
                task_type=AIRequest.TaskType.REASONING,
                prompt_id=script_prompts.VIDEO_SCRIPT_PROMPT_ID,
                prompt_version=script_prompts.VIDEO_SCRIPT_PROMPT_VERSION,
                provider=provider,
                models=reasoning_models,
                prompt=prompt + note,
                system=script_prompts.VIDEO_SCRIPT_SYSTEM,
                validate=lambda parsed: script_prompts.validate_video_script(
                    parsed, segment_duration, product=product, language=language, objective=objective, news=news, tips=tips,
                ),
                validation_message="سناریوی ویدیو ناقص بود",
            )

        parsed, request_row = _write()
        if parsed.get("weak"):                                  # «یک نکته» خواسته شده و فیلم نکته‌ای نمی‌گوید ⇐ یک بارِ دیگر، با گفتنِ همان ایراد
            try:
                again, again_row = _write(script_prompts.retry_note(parsed["weak"]))
                faults = lambda p: (len(p.get("weak") or []), p.get("stand_ins") or 0)      # noqa: E731 — «یک ادعا» بهتر از «سه ادعا» است، هر دو یک ایرادند
                if faults(again) < faults(parsed):              # ایرادِ کمتر، جوابِ بهتر
                    parsed, request_row = again, again_row
            except Exception as exc:  # noqa: BLE001 — تلاشِ دوم اختیاری است؛ جوابِ اول می‌ماند
                logger.info("video script: second try failed (%s)", exc)

        # همان آدم در همهٔ صحنه‌ها: ظاهرِ کسی که دوباره می‌آید یک بار تعیین و در هر صحنه‌اش همان نوشته می‌شود
        cast.fix(parsed["scenes"], lambda text: recorded_json_call(
            job=job, store=product.store, task_type=AIRequest.TaskType.REASONING, prompt_id=cast.PROMPT_ID, prompt_version=cast.PROMPT_VERSION, provider=provider,
            models=reasoning_models, prompt=text, system=cast.SYSTEM, validate=cast.valid, validation_message="فهرستِ آدم‌های فیلم ناقص بود")[0])

        # «در پایان همان مربی رو به دوربین دعوت می‌کند»: گویندهٔ در تصویر از خودِ سفارش روشن می‌شود
        speaking = on_camera.mark(parsed["scenes"], objective, product)
        if speaking:
            parsed["repairs"] = [*(parsed.get("repairs") or []), *speaking]

        # گفتاری که از صحنه‌اش بلندتر است همین جا کوتاه می‌شود، تا متنِ پنل همان باشد که گوینده می‌خواند و آخرش بریده نشود
        shortened = narration.fit_script(parsed["scenes"], store=product.store, job=job)
        if shortened:
            parsed["repairs"] = [*(parsed.get("repairs") or []), *shortened]
        script = VideoScript.objects.create(
            store=product.store,
            product=product,
            concept=str(parsed.get("concept", "")),
            objective=objective,
            cta=str(parsed.get("cta", "")),
            total_duration=sum(s["duration"] for s in parsed["scenes"]),
            aspect=aspect,
            narration_language=language if language in {"fa", "en"} else "fa",
            raw=parsed,
            source_request=request_row,
        )
        for scene in parsed["scenes"]:
            VideoScene.objects.create(script=script, **scene)

        job.mark_progress(1, "")
        job.mark_completed({"script_id": script.id, "scene_count": len(parsed["scenes"])})
        return {"script_id": script.id}
    except Exception as exc:  # noqa: BLE001
        logger.exception("Video script job %s failed", job_id)
        job.mark_failed(exc)
        return {"error": str(exc)}


IMAGE_DIMENSIONS = {
    "POSTER": (832, 1216),  # portrait 2:3-ish for feed/poster
    "PRODUCT_SHOT": (1024, 1024),
    "ENHANCED": (1024, 1024),
}
# All kinds edit the REAL product photo when one exists (beter.md #4: the
# generated product must be OUR product, not an invented one). POSTER keeps a
# higher denoise for creative composition while the product stays anchored.
EDIT_DENOISE = {"ENHANCED": 0.45, "PRODUCT_SHOT": 0.7, "POSTER": 0.75}
#: پهنای فایلِ نهاییِ پوستر: تصویر ۱٫۵ برابر می‌شود تا نوشته و لوگو در چاپ و استوری تیز بماند
POSTER_WIDTH = 1248
#: پوستری که از روی متن ساخته می‌شود: سر و دستِ آدم زیرِ تیتر نماند
POSTER_ROOM = (". Vertical poster composition: the head and the main action are in the upper half of the frame, the lower 45 percent is a calm, "
               "darker, uncluttered area with nothing important in it")


def _poster_lines(job, product, parsed, provider, models, instructions: str, news: dict | None = None) -> tuple[str, str]:
    """تیتر و زیرخطِ پوستر با پرسشی جدا از مدلِ متن (`poster_copy.lines`؛ پوسترِ خبری: `news_lines`).
    ورودی: کار، محصول، جوابِ کارگردان، سرویس و مدل‌های متن، دستورِ کاربر، ردیفِ خبر (اختیاری)؛ خروجی: (تیتر، زیرخط)."""
    def ask(prompt: str) -> dict:
        """یک تماسِ ثبت‌شده با مدلِ متن."""
        return recorded_json_call(
            job=job, store=product.store, task_type=AIRequest.TaskType.REASONING, prompt_id=poster_copy.PROMPT_ID,
            prompt_version=poster_copy.PROMPT_VERSION, provider=provider, models=models, prompt=prompt, system=poster_copy.SYSTEM,
            validate=poster_copy.valid, validation_message="تیترِ پوستر ناقص بود")[0]

    if news:                                                       # «خبرِ ورزشیِ روز»: تیترِ واقعی با نامِ منبع، نه شعارِ محصول
        return poster_copy.news_lines(news, ask)
    return poster_copy.lines(product, ask, idea=parsed["concept_fa"] or instructions, headline=parsed.get("headline_fa", ""), subline=parsed.get("subline_fa", ""),
                             order=instructions)


def edits_photo(product, kind: str) -> bool:
    """آیا این نوعِ تصویر از روی عکسِ خودِ محصول ساخته می‌شود؟ ورودی: محصول، نوعِ تصویر؛ خروجی: bool.

    خدمات عکسِ «کالا» ندارد و تصویرِ ثبت‌شده‌اش معمولاً یک طرحِ گرافیکی است؛ تصویرِ ۴۵ چغر همان نوارهای صورتیِ طرح را روی مربی کشید (۱۴۰۵/۱۰/۰۵).
    پس برای خدمات صحنه از نو ساخته می‌شود و فقط «بهتر کردنِ عکس» با عکسِ خودش کار می‌کند."""
    if kind not in EDIT_DENOISE:
        return False
    from apps.shoot.plan import is_service

    return kind == GeneratedImage.Kind.ENHANCED or not is_service(product)


@shared_task(bind=True)
def generate_image_task(self, job_id, product_id, kind, style="", instructions="", source_image_id=None, look="", look_theme=""):
    """تسکِ Celery ِ «استودیوی تصویر»: کارگردانیِ خلاقانه با مدلِ متنی و ساختِ تصویر با FLUX از راهِ ComfyUI؛ نتیجه در ردیفِ Job و تصویرهای محصول ذخیره می‌شود.

    Image Studio (Phase 9): QwQ creative direction → FLUX via ComfyUI."""
    job = Job.objects.get(id=job_id)
    from apps.compute import park as node_park
    if node_park.gate_comfy(job):       # صفِ ماندگار: سرورِ پردازش خاموش ⇒ کار در صف می‌ماند، ناموفق نمی‌شود
        return {"waiting": "node"}
    try:
        product = (
            Product.objects.select_related("store")
            .prefetch_related("attributes", "images")
            .get(id=product_id)
        )
        if kind not in GeneratedImage.Kind.values:
            raise RuntimeError(f"نوع تصویر نامعتبر: {kind}")
        intelligence = ProductIntelligence.objects.filter(product=product).first()
        look_ctx = None
        if look:
            # «سبک تصویر» (apps.looks): LookError (فارسی) اگر برای این نوعِ تصویر مجاز نیست ⇒ همین متن در کار می‌آید
            from apps.looks import compose as looks_compose

            look_ctx = looks_compose.compose(look, kind, product.store, theme_key=look_theme)
        # پوسترِ «خبرِ ورزشیِ روز»: یک خبرِ واقعی برگزیده می‌شود تا تصویر و تیتر هر دو از همان بگویند
        news = poster_copy.news_row(product.store, instructions) if kind == GeneratedImage.Kind.POSTER else None
        scene_order = instructions
        if news:
            from services.research import news as real_news

            scene_order = f"{instructions}\nموضوعِ تصویر همین خبر است (بی هیچ نوشته‌ای در تصویر و بی چهرهٔ آدمِ شناخته‌شده): {real_news.headline(news)}"
        job.total_steps = 2
        job.mark_running("در حال طراحی کانسپت تصویر")
        reasoning_models = models_for(TASK_REASONING)
        gpu.before_ollama_work(reasoning_models[0])

        provider = text_provider(product.store)
        parsed, request_row = recorded_json_call(
            job=job,
            store=product.store,
            task_type=AIRequest.TaskType.REASONING,
            prompt_id=image_prompts.IMAGE_PROMPT_ID,
            prompt_version=image_prompts.IMAGE_PROMPT_VERSION,
            provider=provider,
            models=reasoning_models,
            prompt=image_prompts.build_image_prompt(product, intelligence, kind, style, scene_order, look=look_ctx,
                                                     has_photo=(bool(source_image_id) or edits_photo(product, kind)) and kind in EDIT_DENOISE and product.images.exists()),
            system=image_prompts.IMAGE_SYSTEM,
            validate=partial(image_prompts.validate_image, product=product),
            validation_message="طراحی کانسپت تصویر ناقص بود",
        )
        look_kw = {}
        if look_ctx:
            # هر چه کارگردانِ هوش مصنوعی نوشته، سبکِ انتخاب‌شده (و محافظِ «همان محصول») حتماً به مدل می‌رسد؛ راهنمای گام/هدایتِ سبک هم اعمال می‌شود
            parsed["prompt_en"] = looks_compose.ensure_in_prompt(parsed["prompt_en"], look_ctx)
            parsed["negative_en"] = looks_compose.merge_negative(parsed["negative_en"], look_ctx)
            hints = look_ctx["hints"]
            look_kw = {"steps": max(20, min(32, int(hints["steps"]))), "guidance": max(2.5, min(5.0, float(hints["guidance"] or 3.5)))}

        source_image = None
        if source_image_id:
            source_image = product.images.filter(id=source_image_id).first()
        if source_image is None and edits_photo(product, kind):
            source_image = product.images.first()
        use_edit = kind in EDIT_DENOISE and source_image is not None            # عکسی که خودِ کاربر برگزیده همیشه به کار می‌رود
        if use_edit:
            from . import product_scene

            with media.reading(source_image.image) as source_path:
                problem = product_scene.photo_problem(source_path)
            if problem:
                raise RuntimeError(problem)
        if not use_edit:
            parsed["prompt_en"] = image_prompts.plain_objects(parsed["prompt_en"])   # عکسِ واقعی نداریم: وسایلِ بی‌نام و بی‌نوشته
            if kind == GeneratedImage.Kind.POSTER:
                parsed["prompt_en"] += POSTER_ROOM
        poster_text = ("", "")
        if kind == GeneratedImage.Kind.POSTER:             # تیتر و زیرخط در پرسشی جدا (همان مدل هنوز در حافظه است)؛ `poster_copy` هر ادعا را با داده می‌سنجد
            poster_text = _poster_lines(job, product, parsed, provider, reasoning_models, instructions, news)

        job.mark_progress(1, "در حال تولید تصویر با FLUX")
        # reserved now, committed only if a file actually lands on disk
        quota = billing.reserve(
            product.store, Usage.Metric.IMAGES, 1, job=job,
            detail=f"{kind} · product {product.id}",
            external=not providers.uses_own_gpu(providers.IMAGE),
        )
        gpu.before_comfyui_work()  # evict Ollama models so FLUX has the VRAM
        client = ComfyUIClient()
        out_dir = Path(settings.MEDIA_ROOT) / "generated" / "images"
        width, height = IMAGE_DIMENSIONS[kind]
        # the model's negatives PLUS our hard text ban (Persian text is drawn by code)
        negative = ", ".join(
            part for part in [parsed["negative_en"], NEGATIVE_PROMPT] if part
        )
        seed = steady.seed("image", kind)
        prefix = f"upmarket/images/product_{product.id}"
        image_path, drawing_note = None, ""
        if use_edit:
            # خودِ محصول دست نمی‌خورد: فقط صحنهٔ دورش ساخته می‌شود (product_scene). برش ممکن نبود ⇒ همان ویرایشِ کلِ عکس، پایین‌تر
            with media.reading(source_image.image) as source_path:
                cut = product_scene.cutout(source_path, store=product.store)
            if cut is not None:
                image_path = product_scene.render(
                    client, cut, parsed.get("scene_en") or "", kind, (width, height), out_dir, seed, f"product_{product.id}_{seed}")
                workflow_version = product_scene.WORKFLOW
                if cut.info.get("drawing"):
                    drawing_note = product_scene.DRAWING_NOTE

        if image_path is not None:
            patched = None
        elif use_edit:
            graph, manifest = load_workflow("flux_img_edit", "v1")
            # img2img inherits the input's quality, so the owner's phone photo
            # is upscaled/normalised first instead of being blown up by the
            # sampler (beter.md v2 #4)
            # `media.reading` rather than `.path`: on S3 the latter raises,
            # and this is the line a shop would hit first after the switch.
            with media.reading(source_image.image) as source_path:
                prepared = prepare_source_image(
                    source_path,
                    Path(settings.MEDIA_ROOT) / "generated" / "sources"
                    / f"product_{product.id}_src_{source_image.id}_{width}x{height}.png",
                    width,
                    height,
                )
            uploaded = client.upload_image(prepared)
            patched = partial(
                patch_workflow,
                graph,
                manifest,
                image=uploaded,
                negative=negative,
                denoise=EDIT_DENOISE[kind],
                width=width,
                height=height,
                filename_prefix=prefix,
                **look_kw,
            )
            workflow_version = "flux_img_edit@v1"
        elif (own := style_models.pick(look_ctx["hints"]) if look_ctx else None) is not None:      # سبکی که مدلِ خودش را دارد (انیمه)
            patched = partial(own.patch, negative=negative, width=width, height=height, filename_prefix=prefix)
            workflow_version = own.version
        else:
            graph, manifest = load_workflow("flux_txt2img", "v1")
            patched = partial(
                patch_workflow,
                graph,
                manifest,
                negative=negative,
                width=width,
                height=height,
                filename_prefix=prefix,
                **look_kw,
            )
            workflow_version = "flux_txt2img@v1"

        cover_meta = {}
        if patched is not None:
            def shoot(prompt, n):
                """یک بار ساختِ عکس با همین گراف. ورودی: پرامپت، شمارهٔ بار (دانهٔ تازه)؛ خروجی: مسیرِ فایل."""
                if n:
                    job.mark_progress(1, "پوششِ آدمِ تصویر مناسبِ انتشار نبود؛ یک بار دیگر ساخته می‌شود")
                    gpu.before_comfyui_work()
                return client.generate(patched(positive=prompt, seed=seed + n), out_dir)

            # مدلِ تصویر همیشه به پرامپت گوش نمی‌دهد (شکمِ برهنه در پوسترِ ۵۲ چغر): خودِ عکس هم دیده و در صورتِ نیاز یک بار دیگر ساخته می‌شود
            image_path, left, shots = modest_check.covered_image(
                shoot, product.store, parsed["prompt_en"], loosen=image_prompts.loosens(product), job=job,
                man_ok=not modest.asked_for_woman(instructions, product.name))
            if shots > 1 or left:
                cover_meta = {"cover_check": {"shots": shots, "left": left}}

        # beter.md #4b: Persian text is NEVER left to the diffusion model —
        # for posters the real headline/price is drawn by code (Pillow + RTL).
        overlay_meta = {}
        if kind == GeneratedImage.Kind.POSTER:
            headline, subline = poster_text
            try:
                from services.imaging.text_overlay import add_poster_text, format_price_fa

                badge = poster_copy.badge(format_price_fa(product.price, product.currency), instructions)

                overlaid = Path(image_path).with_name(Path(image_path).stem + "_text.jpg")
                add_poster_text(image_path, overlaid, headline, subline, badge, min_width=POSTER_WIDTH, **poster_copy.signature(product.store))
                image_path = overlaid
                overlay_meta = {
                    "text_overlay": {"headline": headline, "subline": subline, "badge": badge}
                }
            except Exception as exc:  # the poster is still usable without text
                logger.warning("Poster text overlay failed: %s", exc)
                overlay_meta = {"text_overlay_error": str(exc)[:300]}

        generated = GeneratedImage.objects.create(
            store=product.store,
            product=product,
            kind=kind,
            concept=parsed["concept_fa"],
            prompt_en=parsed["prompt_en"],
            negative_en=negative,
            style=style or (look_ctx["name_fa"] if look_ctx else ""),
            instructions=instructions,
            source_image=source_image if use_edit else None,
            workflow_version=workflow_version,
            source_request=request_row,
            metadata={"seed": seed, "width": width, "height": height, **overlay_meta, **cover_meta,
                      **({"look": {"key": look_ctx["look"], "name_fa": look_ctx["name_fa"], "theme": look_ctx["theme"],
                                   "scene_only": look_ctx["scene_only"]}} if look_ctx else {})},
        )
        media.store(generated.image, image_path)
        generated.save()

        billing.commit(quota)  # a real file exists — now it counts
        job.mark_progress(2, "")
        warning = {"warning": f"پیش از انتشار نگاهش کنید: {'، '.join(cover_meta['cover_check']['left'])}"} if (cover_meta.get("cover_check") or {}).get("left") else {}
        if drawing_note and not warning:
            warning = {"warning": drawing_note}
        job.mark_completed({"image_id": generated.id, "image_url": generated.image.url, **warning})
        return {"image_id": generated.id}
    except Exception as exc:  # noqa: BLE001
        logger.exception("Image generation job %s failed", job_id)
        billing.release(locals().get("quota"), reason=type(exc).__name__)
        job.mark_failed(exc)
        return {"error": str(exc)}


@shared_task(bind=True)
def generate_voice_task(self, job_id, script_id):
    """تسکِ Celery ِ گویندگی: گفتارِ هر صحنه، هم‌ترازی با زمان‌بندی و میکس روی ویدیو؛ نتیجه در Job و فایل‌های رسانه.

    Voice-over (Phase 13): per-scene TTS → timing-aware alignment → mix onto video."""
    job = Job.objects.get(id=job_id)
    try:
        script = VideoScript.objects.select_related("product", "store").get(id=script_id)
        if not script.final_video:
            raise RuntimeError("اول باید ویدیوی نهایی تولید شده باشد.")
        scenes = list(script.scenes.all())
        if not any(scene.narration.strip() for scene in scenes):
            raise RuntimeError("هیچ‌کدام از صحنه‌ها نریشن ندارند.")
        # align narration to the ACTUAL generated segment durations (Wan produces
        # duration + 1/16s per segment), so audio never drifts or truncates video
        done_segments = {
            s.index: s for s in script.segments.filter(status=VideoSegment.Status.DONE)
        }

        # the voice must match the language the narration was written in, and
        # the store must allow the narration text to reach an external voice
        # لحنِ همین صداگذاری (انتخابِ استودیوی ویدیو، ۱۲/۲۰)؛ نبودش ⇒ لحنِ پروفایل/فروشگاه/هویت (`_choose_tone`)
        # گوینده در تصویر است ⇒ صدا باید با او جور باشد (خانم/آقا)
        seen = next((s for s in scenes if s.speaker_on_camera), None)
        matching, voice_note = voice_profile.for_speaker(script.store, script.narration_language or "fa",
                                                         presenter_look.gender_in(scene_state.person_look(seen)) if seen else "")
        tts = get_tts_provider(
            language=script.narration_language or "fa", store=script.store,
            **({"profile": matching} if matching else {}),
            **({"tone": (job.context or {})["tone"]} if (job.context or {}).get("tone") else {}),
        )
        out_dir = Path(settings.MEDIA_ROOT) / "generated" / "audio" / f"script_{script.id}"
        out_dir.mkdir(parents=True, exist_ok=True)
        job.total_steps = len(scenes) + 2
        job.mark_running("در حال تولید صدا")

        scene_clips = []
        takes = []
        durations = []
        card_seconds = float(((script.finishing or {}).get("end_card") or {}).get("seconds") or 0)
        for step, scene in enumerate(scenes, start=1):
            job.mark_progress(step, f"صداگذاری صحنه {scene.index} از {len(scenes)}")
            fitted = out_dir / f"scene_{scene.index}.m4a"
            segment = done_segments.get(scene.index)
            target_duration = scene.duration
            if segment is not None and segment.video:
                try:
                    with media.reading(segment.video) as segment_path:
                        target_duration = probe_duration(segment_path)
                except Exception:  # fall back to the planned duration
                    target_duration = scene.duration
            durations.append(float(target_duration))
            # §7 in one call: spoken-form rewrite, length fitted to the real
            # segment, scored, and resynthesised if it came out badly.
            takes.append(narration.narrate_scene(
                tts=tts,
                text=scene.narration,
                target_duration=target_duration,
                out_path=fitted,
                work_dir=out_dir / "takes",
                store=script.store,
                job=job,
                scene_label=f"صحنه {scene.index}",
            ))
            scene_clips.append(fitted)
            said = takes[-1].written_text
            if takes[-1].tightened and said and said != scene.narration:
                # زیرنویس از روی همین متن ساخته می‌شود؛ باید با صدا یکی باشد
                scene.narration = said
                scene.save(update_fields=["narration"])

        audio_quality = narration.summarize(takes)
        warnings = list(audio_quality["warnings"])
        speaker = tts.describe()
        warnings += list(speaker.get("notes") or []) + ([voice_note] if voice_note else [])

        # Say the product's name when the product is on screen: each scene's
        # narration is moved later inside its own scene (same length, silence
        # moved from the end to the start) so that the first mention lands
        # just after the product appears. Before lip-sync, so lips follow the
        # moved words; the subtitles are timed from these same files.
        timing_rows: list[dict] = []
        if settings.UPMARKET_AI.get("NARRATION_FOLLOWS_PRODUCT", True):
            from services.audio import timing

            job.mark_progress(len(scenes) + 1, "در حال هماهنگ‌کردن نریشن با تصویر محصول")
            names = [script.product.name, scene_state.english_name(script.product) or ""]
            product_image = script.product.images.first()
            with contextlib.ExitStack() as stack:
                photo = (
                    stack.enter_context(media.reading(product_image.image))
                    if product_image is not None and product_image.image else None
                )
                for scene, take, clip, length in zip(scenes, takes, scene_clips, durations):
                    segment = done_segments.get(scene.index)
                    if take.silent or not take.spoken_text or segment is None or not segment.video:
                        continue
                    try:
                        video = stack.enter_context(media.reading(segment.video))
                        plan = timing.plan(
                            video, photo, clip, take.spoken_text, names, length,
                            script.narration_language or "fa",
                        )
                        if plan.shift:
                            timing.shift_clip(clip, plan.shift, length)
                        timing_rows.append({"scene": scene.index, **plan.as_dict()})
                    except Exception as exc:  # noqa: BLE001 — timing is an improvement
                        logger.info("Narration timing skipped for scene %s: %s", scene.index, exc)

        # Scenes where the person SPEAKS the narration: their mouth is redrawn
        # to it (LatentSync on ComfyUI) and the picture is re-assembled from
        # the synced segments. A scene that cannot be synced keeps its
        # original picture; the result says which and why.
        picture_path = None
        lipsync_rows: list[dict] = []
        if any(scene.speaker_on_camera for scene in scenes):
            from services.video import lipsync

            job.mark_progress(len(scenes) + 1, "در حال هماهنگ‌کردن لب‌ها با نریشن")
            with contextlib.ExitStack() as stack:
                segment_paths = {}
                for scene in scenes:
                    segment = done_segments.get(scene.index)
                    if segment is not None and segment.video:
                        segment_paths[scene.index] = stack.enter_context(media.reading(segment.video))
                narration_paths = {scene.index: clip for scene, clip in zip(scenes, scene_clips)}
                synced, lipsync_rows = lipsync.apply(
                    scenes, segment_paths, narration_paths, out_dir / "lipsync", store=script.store,
                )
                if synced:
                    parts = [synced.get(scene.index) or segment_paths.get(scene.index) for scene in scenes]
                    if all(parts):
                        picture_path = concat_videos(parts, out_dir / "picture_lipsynced.mp4")
                        # Re-assembled from the raw segments, so it needs the
                        # same finishing pass the published video had.
                        picture_path, _ = _finish_picture(
                            picture_path, out_dir / "picture_lipsynced_hd.mp4",
                        )
                        if card_seconds:                     # تصویر از صحنه‌های خام چیده شد؛ کارتِ پایانی هم دوباره
                            picture_path, card = _end_card(script, picture_path, out_dir / "picture_lipsynced_card.mp4")
                            card_seconds = float((card or {}).get("seconds") or 0)
                    else:
                        warnings.append("همه‌ی تکه‌های ویدیو در دسترس نبود؛ لب‌خوانی روی ویدیو اعمال نشد")
            warnings += [row["note"] for row in lipsync_rows if row["status"] not in ("done",)]

        job.mark_progress(len(scenes) + 1, "در حال ساخت صدای محیط و افکت‌ها")
        # سکوتِ زیرِ کارتِ پایانی؛ بی آن میکس (-shortest) کارت را از ته می‌بُرید
        tail = [make_silence(card_seconds, out_dir / "end_card.m4a")] if card_seconds else []
        voice_path = concat_audio([*scene_clips, *tail], out_dir / "voice.m4a")

        # Everything that is not the voice: ambience per scene and effects on
        # the moments that call for one, mixed under the narration and ducked
        # while it speaks. A failure here costs the ambience, never the video.
        context = job.context or {}
        mixed_path = voice_path
        design = {"voice": speaker, "soundscape": None}
        try:
            # The rendered video goes in too: each effect is moved onto the
            # frame where its action happens, not the time the script guessed.
            with (contextlib.nullcontext(picture_path) if picture_path
                  else media.reading(script.final_video)) as rendered:
                scape = soundscape.build(
                    scenes, durations, out_dir / "soundscape.wav", out_dir / "sound_work",
                    store=script.store, seed=f"script-{script.id}",
                    ambience=bool(context.get("ambience", True)),
                    effects=bool(context.get("effects", True)),
                    video=rendered,
                )
            design["soundscape"] = scape.as_dict()
            if scape.missing:
                warnings.append(
                    "برای این صداها فایلی پیدا نشد و جایشان خالی ماند: "
                    + "، ".join(dict.fromkeys(scape.missing))
                )
            if scape.path is not None:
                mixed_path = soundscape.under_voice(voice_path, scape.path, out_dir / "voice_mix.wav")
        except Exception as exc:  # noqa: BLE001
            logger.warning("Soundscape for script %s failed: %s", script.id, exc)
            warnings.append(f"صدای محیط ساخته نشد و ویدیو فقط با صدای گوینده است: {exc}"[:300])

        job.mark_progress(len(scenes) + 1, "در حال ترکیب صدا با ویدیو")
        with (contextlib.nullcontext(picture_path) if picture_path
              else media.reading(script.final_video)) as final_path:
            voiced_path = mix_audio(
                final_path, mixed_path, out_dir.parent.parent / "videos" /
                f"script_{script.id}" / "final_voiced.mp4"
            )

        media.store(script.voice_audio, voice_path)
        media.store(script.final_video_voiced, voiced_path)
        saved = ["voice_audio", "final_video_voiced", "sound_design", "updated_at"]

        # The shop's own music, when it chose a track: laid under the voiced
        # mix and ducked while the narrator speaks, in the same job, so the
        # finished video comes out with everything without another click.
        # (We never pick music for the shop — see services/audio/music.py.)
        if script.music:
            job.mark_progress(len(scenes) + 2, "در حال گذاشتن موسیقی زیر صدا")
            try:
                from services.audio import music as music_engine

                music_out = voiced_path.with_name("final_music.mp4")
                with media.reading(script.music) as music_path:
                    track = music_engine.Track(path=music_path, level_db=script.music_level_db)
                    music_engine.under_narration(voiced_path, track, music_out, duck=True)
                media.store(script.final_video_music, music_out)
                saved.append("final_video_music")
                design["music"] = {"level_db": track.safe_level(), "ducked": True}
            except Exception as exc:  # noqa: BLE001 — the voiced cut still stands
                logger.warning("Music for script %s failed: %s", script.id, exc)
                warnings.append(f"موسیقی روی ویدیو ننشست و نسخه‌ی بدون موسیقی ماند: {exc}"[:300])

        # Saved with the video, not only in the job result: the score and the
        # warnings (a brand name read letter by letter, a scene squeezed to
        # fit) are what the shop needs next to the player, on any later visit.
        design["quality"] = {k: v for k, v in audio_quality.items() if k != "warnings"}
        design["lipsync"] = lipsync_rows
        design["timing"] = timing_rows
        design["warnings"] = list(dict.fromkeys(warnings))[:20]
        script.sound_design = design
        script.finishing = {
            **(script.finishing or {}),
            "voice": {
                "done": True, "job_id": job.id, "auto": bool((job.context or {}).get("auto")),
                "music": "final_video_music" in saved,
            },
        }
        saved.append("finishing")
        script.save(update_fields=saved)

        job.mark_progress(len(scenes) + 2, "")
        job.mark_completed(
            {
                "script_id": script.id,
                "voiced_video": script.final_video_voiced.url,
                "warnings": warnings,
                # The score travels with the result so the panel can show it
                # next to the video QC number instead of the shop discovering
                # the narration is unlistenable by pressing play.
                "audio_quality": audio_quality,
                "sound_design": design,
            }
        )
        return {
            "script_id": script.id,
            "warnings": warnings,
            "audio_quality": audio_quality,
            "sound_design": design,
        }
    except Exception as exc:  # noqa: BLE001
        logger.exception("Voice job %s failed", job_id)
        job.mark_failed(exc)
        return {"error": str(exc)}


#: How much a NEW_SCENE anchor may depart from the product photo it is built
#: from. High enough for a new setting and framing, low enough that the object
#: in the middle is still the customer's object.
ANCHOR_DENOISE = 0.7


def _product_anchor(client, scene, out_dir, product_image_path, state, product=None):
    """فریمِ آغازِ یک صحنه با پیکسل‌های خودِ محصول در صحنهٔ خواسته‌شده (به اندازهٔ شکلِ ویدیو)، یا None وقتی عکس بریده‌شدنی نیست.

    پیش از ۴٫۴۹ صحنهٔ اول خودِ عکسِ محصول بود: عکسِ بی‌پس‌زمینه با زمینهٔ سیاه و لبهٔ دندانه‌دار شروع می‌شد و Wan همان را ادامه می‌داد."""
    from . import product_scene

    if not product_image_path or not Path(product_image_path).exists():
        return None
    cut = product_scene.cutout(product_image_path, store=getattr(product, "store", None))
    if cut is None:
        return None
    return product_scene.render(client, cut, product_scene.stage_in_film(scene, state, product), "VIDEO", scene.script.frame, out_dir,
                                steady.of_scene(scene, "product"), f"anchor_{scene.index}")


def _product_lock(client, scene, out_dir, product_image_path, state, product, *, allow_people, cuts: dict):
    """صحنهٔ بی‌آدمِ کالا: کالا به مدلِ ویدیو داده نمی‌شود تا شکلش عوض نشود؛ فقط صحنهٔ خالی زنده می‌شود و کالای واقعی قاب‌به‌قاب رویش می‌نشیند.

    ورودی: کلاینت، صحنه، پوشه، عکسِ کالا، حالتِ صحنه، کالا، آدم مجاز است؟، حافظهٔ برشِ همین کار؛ خروجی: ``product_lock.Lock`` یا None (راهِ قبلی: خودِ عکس قابِ اول).
    صحنه‌ای که ادامهٔ قبلی است همان صحنهٔ خالی را با نمای نزدیک‌تر می‌گیرد؛ اگر عکس برای نمای نزدیک کوچک است، صحنهٔ ۲ نتیجهٔ کارِ کالا را نشان می‌دهد
    (``Lock.result``؛ آب روی برگ، بی خودِ کالا) و برای کالایی که چنین نمایی نداریم گوشهٔ دیگری از همان جا را می‌گیرد
    (نماهای یکسانِ پشتِ هم فیلم را یکنواخت می‌کرد، سناریوی ۲۶ و ۵۷ اباوان). دلیل و شرحِ کامل: ``services/video/product_lock.py``."""
    from PIL import Image

    from . import product_scene

    if allow_people or getattr(scene, "speaker_on_camera", False) or not product_image_path or not Path(product_image_path).exists():
        return None
    key = str(product_image_path)
    if key not in cuts:
        cuts[key] = product_scene.cutout(product_image_path, store=getattr(product, "store", None))
    cut = cuts[key]
    if cut is None:
        return None
    place = product_scene.stage_in_film(scene, state, product)
    stage = product_scene.at_work(place, product)
    wide, tall = scene.script.frame
    kind = "TALL_VIDEO" if tall > wide * 1.3 else "VIDEO"
    name = f"plate_{scene.index}"
    here = Path(out_dir) / f"{name}_scene.png"
    try:
        layer, shade, box = product_scene.lock_parts(cut, scene.script.frame, kind, detail=product_lock.DETAIL)
        view = None
        if scene.index == 2 and scene.script.scenes.count() >= 3:           # صحنهٔ آخر دعوت است و کلِ کالا را می‌خواهد
            view = product_lock.detail_view(layer, box, cut.width)
            if view:
                layer, shade, box = product_scene.lock_parts(cut, scene.script.frame, kind, detail=product_lock.DETAIL + 1)
            elif shown := product_scene.result_view(place, product):
                picture = product_scene.result_plate(client, shown[0], scene.script.frame, out_dir, steady.of_scene(scene, "result"), f"result_{scene.index}")
                return product_lock.Lock(picture, layer, shade, box, stage, result=shown[1])
        # نماها یکی در میان: صحنهٔ ۳ به جای صحنهٔ ۱ برمی‌گردد، صحنهٔ ۴ به جای صحنهٔ ۲
        # … مگر جایش فرق کند: مزرعه و کارگاه یک صحنهٔ خالی ندارند
        places = {s.index: product_scene.stage_in_film(s, None, product) for s in product_scene.film_scenes(scene) if s.index < scene.index}
        before = next((p for i, p in ((i, Path(out_dir) / f"plate_{i}_scene.png") for i in (scene.index - 2, scene.index - 1) if i > 0)
                       if p.exists() and product_scene.same_place(places.get(i, ""), place)), None)
        other_corner = scene.index == 2 and view is None
        if scene.index > 1 and scene.transition != VideoScene.Transition.NEW_SCENE and before is not None and not other_corner:
            shutil.copyfile(before, here)
        else:
            here, prep = product_scene.plate(client, cut, stage, kind, scene.script.frame, out_dir, steady.of_scene(scene, "plate"), name)
            if kind == "TALL_VIDEO" and not prep.flat:       # مدل سطح را گاهی پایین‌تر می‌کشد؛ کالا نباید روی هوا باشد
                with Image.open(here) as raw:
                    lifted = product_scene.raise_surface(raw.convert("RGB"), prep.box[1] + prep.box[3])
                lifted.save(here, "PNG")
    except ComfyUIUnavailable:
        raise
    except Exception as exc:  # noqa: BLE001 — راهِ قبلی هنوز ویدیو می‌سازد
        logger.warning("product lock for scene %s not possible, falling back to the photo as first frame: %s", scene.index, exc)
        return None
    return product_lock.Lock(here, layer, shade, box, stage, view=view)


def _flux_anchor(client, scene, out_dir, *, product_image_path=None, state=None,
                 product_name: str = "", allow_people=None, product=None):
    """تصویرِ لنگرِ تازهٔ FLUX برای برشِ «صحنهٔ جدید» در وضوحِ ویدیو، تا جای ممکن با عکسِ خودِ محصول به‌عنوانِ شرط (تا شکل/رنگ/لوگوی محصول در هر برش عوض نشود).

    A fresh FLUX anchor image for a NEW_SCENE cut, at video resolution.

    Image-conditioned on the PRODUCT PHOTO whenever there is one. A text-only
    render re-invents the product from words at every hard cut — a different
    shape, a different colour, a different logo — and the continuity chain
    then faithfully carries that new object through every following segment.
    Editing the real photo keeps the object and changes the scene around it,
    which is what a "new scene" means.
    """
    positive, negative = scene_state.compile_prompt(
        scene, state, still=True, product_name=product_name, base_negative=NEGATIVE_PROMPT,
        allow_people=allow_people, product=product,
    )
    seed = steady.of_scene(scene, "anchor")
    wide, tall = scene.script.frame
    speaker = scene_state.speaks_on_camera(scene)           # گوینده: نمای نزدیکِ خودش؛ نه راهنمای حرکت، نه عکسِ کالا
    guide = None if speaker else moves.guide_for(scene.visual_prompt)            # حرکتِ ورزشی: تن از راهنمای همان حرکت، نه از روی واژه و نه از عکسِ کالا
    real = None if guide or speaker else _product_anchor(client, scene, out_dir, product_image_path, state, product)
    if real is not None:
        return real
    if guide:
        graph, manifest = load_workflow("flux_img_edit", "v1")
        patched = partial(
            patch_workflow,
            graph,
            manifest,
            image=client.upload_image(fit_guide(guide, Path(out_dir) / f"anchor_{scene.index}_guide.png", wide, tall)),
            negative=negative,
            denoise=moves.GUIDE_DENOISE,
            width=wide,
            height=tall,
            filename_prefix=f"upmarket/anchors/scene_{scene.index}",
        )
    elif not speaker and product_image_path and Path(product_image_path).exists():
        graph, manifest = load_workflow("flux_img_edit", "v1")
        prepared = prepare_source_image(
            product_image_path, Path(out_dir) / f"anchor_{scene.index}_src.png", wide, tall,
        )
        uploaded = client.upload_image(prepared)
        patched = partial(
            patch_workflow,
            graph,
            manifest,
            image=uploaded,
            negative=negative,
            denoise=ANCHOR_DENOISE,
            width=wide,
            height=tall,
            filename_prefix=f"upmarket/anchors/scene_{scene.index}",
        )
    else:
        graph, manifest = load_workflow("flux_txt2img", "v1")
        patched = partial(
            patch_workflow,
            graph,
            manifest,
            negative=negative,
            width=wide,
            height=tall,
            filename_prefix=f"upmarket/anchors/scene_{scene.index}",
        )

    from . import same_person

    try:                                                    # همان آدمِ صحنه‌های قبل؛ نشد ⇒ راهِ همیشگی
        again = same_person.same_speaker(scene, out_dir) if speaker else None
        if again is not None:
            return again
        beside = same_person.shooter(client, scene, out_dir, negative=negative, seed=seed, before=gpu.before_comfyui_work) if guide or speaker else None
        if beside is not None:
            made = modest_check.covered_image(beside[0], scene.script.store, beside[1], loosen=image_prompts.loosens(product))[0]
            same_person.keep(out_dir, scene, made)
            return made
        known = None if guide or product_image_path else same_person.in_new_scene(client, scene, out_dir, positive, seed=seed, before=gpu.before_comfyui_work)
        if known is not None:
            made = modest_check.covered_image(known[0], scene.script.store, known[1], loosen=image_prompts.loosens(product))[0]
            same_person.keep(out_dir, scene, made)
            return made
    except ComfyUIUnavailable:
        raise
    except Exception as exc:  # noqa: BLE001
        logger.warning("scene %s could not be drawn next to an earlier one: %s", scene.index, exc)

    def shoot(prompt, n, less=0.0):
        """یک بار ساختِ فریمِ آغاز. ورودی: پرامپت، شمارهٔ بار (دانهٔ تازه)، چقدر کمتر از راهنما دور شود؛ خروجی: مسیرِ فایل."""
        if n:
            gpu.before_comfyui_work()
        closer = {"denoise": round(moves.GUIDE_DENOISE - less, 2)} if less else {}
        return client.generate(patched(positive=prompt, seed=seed + n, **closer), out_dir, filename=f"anchor_{scene.index}{f'_{n + 1}' if n else ''}.png")

    if guide:                                               # حرکتِ ورزشی: دست و پا باید همان جای راهنما باشند
        shoot = pose_check.matched(shoot, Path(out_dir) / f"anchor_{scene.index}_guide.png", store=scene.script.store)
    elif allow_people and (speaker or scene_state.person_look(scene)):      # آدمِ بی‌راهنما: دستِ سوم پذیرفته نمی‌شود
        shoot = pose_check.natural(shoot, store=scene.script.store)

    # همهٔ این کلیپ از روی همین فریم ساخته می‌شود: پوششِ آدمش پیش از ده دقیقه کارِ Wan وارسی می‌شود
    drawn = positive if guide or speaker or product_image_path else framing.bed(framing.touching(positive))              # آدمِ خوابیده: سر روی بالش و پتو تا سینه
    made = modest_check.covered_image(shoot, scene.script.store, drawn, loosen=image_prompts.loosens(product))[0]
    if guide or speaker or not product_image_path:
        same_person.keep(out_dir, scene, made)
    return made


def _autofix_segment(job, script, scene, chosen, report, *, out_dir, client, graph_template, manifest, uploaded_name,
                     anchor_path, lock, allow_people, product_image_path, scene_note, watch_mouth, state, product_name, result=""):
    """تعمیرِ خودکارِ یک قطعه پس از QC (services/video/autofix.py) ⇒ (مسیرِ نهایی، گزارشِ QC ِ همان فایل، سابقه | None).

    ورودی: قطعهٔ برگزیده (chosen) و زمینهٔ ساختش؛ «ساختِ دوبارهٔ کلِ نما» همان گرافِ Wan با seed تازه است و هزینهٔ
    تازه‌ای از مشتری نمی‌گیرد (ایرادِ سیستم است). صدا زننده: generate_video_task. بی سرورِ توانا هیچ تغییری نمی‌دهد.
    """
    frames = scene.duration * WAN_FPS + 1
    hold = not scene_state.speaks_on_camera(scene) and moves.held(getattr(scene, "visual_prompt", "") or "")
    again_graph = both_ends(graph_template) if hold and lock is None else graph_template       # حرکتِ رهاشده: قابِ آخر هم قفل می‌شود

    def rerender(number: int):
        """کلِ نما از نو با seed تازه؛ صحنهٔ «کالای واقعی» دوباره کالا را روی قاب می‌نشاند."""
        gpu.before_comfyui_work()
        name = f"segment_{scene.index}_auto_re{number}.mp4"
        # همان سازندهٔ دستورِ خطِ تولید (با شمارهٔ تلاشِ بعدی، پس صحنهٔ آدم‌دار حرکتِ ساده‌تر می‌گیرد)
        attempt_no = chosen["attempt"] + number
        positive, negative = scene_state.compile_prompt(
            scene, state, product_name=product_name, hints=list(chosen["decision"].causes), attempt=attempt_no,
            base_negative=NEGATIVE_PROMPT, allow_people=allow_people, product=script.product,
        )
        if lock is not None:
            positive = product_lock.plate_prompt(lock.stage, attempt_no)
        positive = result or positive                           # نمای نتیجهٔ کارِ کالا متنِ خودش را دارد
        patched = patch_workflow(
            again_graph, manifest, image=uploaded_name, positive=positive, negative=negative,
            length=frames if lock is None else product_lock.plate_frames(frames), width=script.frame[0],
            height=script.frame[1], seed=steady.of_scene(scene, "again", attempt_no),
            filename_prefix=f"upmarket/script_{script.id}/segment_{scene.index}",
        )
        path = client.generate(patched, out_dir, filename=name if lock is None else f"plate_{name}")
        if lock is not None:
            product_lock.compose(path, lock, Path(out_dir) / name, index=scene.index, frames_wanted=frames)
            path = Path(out_dir) / name
        return path

    source = chosen["video_path"]
    fixed, record = autofix.run(
        source, work_dir=out_dir, job=job, store=script.store, allow_people=allow_people,
        need_seconds=narration.estimate_seconds(scene.narration) if (scene.narration or "").strip() else 0.0,
        anchor_path=anchor_path, prompt=chosen["positive"], rerender=rerender, lock=lock, tag=f"segment_{scene.index}",
        hold=hold, own=product_image_path,
    )
    if not record or not record.get("changed"):
        return source, report, record
    fresh = any(s["kept"] and s["action"] == autofix.core.REGENERATE for s in record["steps"])
    checked = qc.check_segment(
        fixed, out_dir, store=script.store, product_image_path=product_image_path, scene_note=scene_note, job=job,
        use_vision=fresh, reuse_vision=None if fresh else report, mouth_check=watch_mouth,
    )
    _flag_unwanted_people(checked, allow_people, observed=None if fresh else report.observed)
    return fixed, checked, record


def _should_pause(job, segment) -> bool:
    """آیا این تکهٔ تمام‌شدهٔ ویدیو باید پیش از ادامه به تأییدِ یک نفر برسد؟ (حالتِ «ایمن» پیش‌فرض است)؛ ورودی: job، segment؛ خروجی: bool.

    Does this finished segment need a person to look at it?

    This is the whole difference between the two modes, and the reason the
    default is Safe: a shop owner rendering their first video should find out
    the result is wrong after five seconds of GPU, not after forty.

    Auto does not mean "never stop". It means "stop only when the output looks
    bad", and "bad" is the QC **verdict** — REVIEW or REGENERATE — not a
    separate fraction that could disagree with it (0.6 used to let a segment
    labelled REGENERATE at 65 sail through).

    Two more rules. A report that could not be produced at all (no frames,
    ffmpeg missing) is a system problem, not a verdict, and does not park the
    job on every segment. And a report the vision model never saw — no local
    model, LOCAL_ONLY policy, a timeout — is *half* a verdict: the code axes
    are ~100 on almost every render, so Auto would run to the end with the
    product never checked. That case parks once per job, on its first such
    segment, and says why.
    """
    if job.mode == Job.Mode.SAFE:
        return True

    report = (segment.metadata or {}).get("qc") or {}
    if not report or report.get("error") or not report.get("axes"):
        # No judge. Not "it passed" — "nobody looked", and not the shop's problem.
        return False

    if report.get("verdict") in ("REVIEW", "REGENERATE"):
        return True

    score = (segment.metadata or {}).get("quality_score")
    threshold = float(settings.UPMARKET_AI.get("QUALITY_PAUSE_THRESHOLD", 0.7))
    if score is not None and float(score) < threshold:
        return True

    if not report.get("vision_checked"):
        context = dict(job.context or {})
        if not context.get("code_only_checkpoint_done"):
            context["code_only_checkpoint_done"] = True
            job.context = context
            job.save(update_fields=["context", "updated_at"])
            return True
    return False


def _quality_preview(segment) -> dict:
    """خلاصهٔ کنترلِ کیفیت که کارتِ تأیید کنارِ کلیپ نشان می‌دهد؛ ورودی: segment؛ خروجی: dict.

    The QC summary the approval card shows next to the clip."""
    meta = segment.metadata or {}
    report = meta.get("qc") or {}
    return {
        "overall": report.get("overall"),
        "verdict": report.get("verdict"),
        "vision_checked": report.get("vision_checked", False),
        "vision_reason": report.get("vision_reason", ""),
        "problems": [
            axis for axis in report.get("axes", [])
            if axis.get("note") or (axis.get("score") or 100) < 80
        ],
        "repaired": (meta.get("code_repair") or {}).get("applied") or [],
        "plan": meta.get("repair_plan"),
        "attempts": len(meta.get("attempts") or []),
        "original_video": meta.get("original_video"),
    }


#: The QC cause for a person in a scene that was rendered product-only.
UNWANTED_PERSON = "UNWANTED_PERSON"


def _flag_unwanted_people(report, allow_people, *, observed=None):
    """«مدلِ بینایی آدم شمرد» را در صحنه‌ای که فقط محصول باید باشد به علتِ ساختِ دوباره تبدیل می‌کند (فقط وقتی گزارشِ بینایی واقعاً هست).

    Turn "the vision model counted a person" into a regeneration cause when
    the scene was meant to show only the product.

    Only on a report the vision model actually produced: a code-only report
    has no head count, and "nobody looked" must not read as "nobody there".
    """
    if allow_people or report is None:
        return report
    seen = observed if observed is not None else (report.observed or {})
    if not (report.vision_checked or observed is not None):
        return report
    try:
        people = int((seen or {}).get("people") or 0)
    except (TypeError, ValueError):
        people = 0
    if people > 0 and UNWANTED_PERSON not in (report.needs_regeneration or []):
        report.needs_regeneration = [*(report.needs_regeneration or []), UNWANTED_PERSON]
    return report


def _candidate_rank(report) -> tuple:
    """رتبهٔ هر تلاش برای انتخابِ بهترین: اول بی‌آدمِ ناخواسته، بعد امتیاز؛ خروجی: tuple برای مرتب‌سازی.

    Which of several attempts to keep: no stranger first, then the score."""
    return (UNWANTED_PERSON not in (report.needs_regeneration or []), report.overall)


def _finish_picture(raw_path, out_path, job=None) -> tuple[Path, dict]:
    """پرداختِ نهایی (services/video/enhance.py) روی ویدیوی دوخته‌شده؛ خروجی: (فایلِ انتشار، آنچه انجام شد)؛ شکست ⇒ همان فایلِ خام؛ فایلِ خام همیشه می‌ماند.

    The finishing pass (services/video/enhance.py) on a stitched video.

    Returns (the file to publish, what was done). Skip-safe: when it is off
    or fails, the raw file is returned and the dict says why. The raw file is
    kept either way — it is the original, and the enhanced one is derived.
    """
    from services.video import enhance

    raw_path = Path(raw_path)
    cfg = enhance.config()
    if not cfg["enabled"]:
        return raw_path, {"ok": False, "note": "بهبود کیفیت خاموش است",
                          "source": media.media_rel(raw_path)}
    if job is not None:
        job.mark_progress(job.total_steps or 1, "در حال بهتر کردن کیفیت ویدیو (نرم‌تر، واضح‌تر، ۷۲۰p)")
    result = enhance.enhance(raw_path, out_path, cfg=cfg)
    info = result.as_dict()
    info["source"] = media.media_rel(raw_path)
    info["source_url"] = _original_url(raw_path)
    if result.ok and result.path is not None:
        return result.path, info
    return raw_path, info


def _end_card(script, picture, out_path, context=None) -> tuple[Path, dict | None]:
    """کارتِ پایانی با عکسِ واقعیِ کالا (services/video/endcard.py). خروجی: (ویدیو، گزارش)؛ خاموش ⇒ (همان ویدیو، None)."""
    from services.video import endcard

    if not endcard.wanted(context):
        return Path(picture), None
    image = script.product.images.first()
    with (media.reading(image.image) if image is not None and image.image else contextlib.nullcontext(None)) as photo:
        return endcard.append(picture, script.product, script.store, cta=script.cta, photo_path=photo, out_path=out_path)


def _start_auto_voice(script, video_job) -> dict:
    """Voice the finished video without anyone having to press «صداگذاری».

    A product video without sound is not finished: the owner of script 1
    (1405/07/29) watched a silent video and reported "it has no sound",
    because the voice was a separate button. Now the video job hands over to
    the voice job — narration from the scenes, ambience and effects from the
    sound library ducked under it, and the shop's own music when it set one —
    as a job of its own, so a voice failure never fails the video.
    """
    if not settings.UPMARKET_AI.get("VIDEO_AUTO_VOICE", True):
        return {"started": False, "note": "صداگذاری خودکار خاموش است"}
    if not any((scene.narration or "").strip() for scene in script.scenes.all()):
        return {"started": False, "note": "هیچ صحنه‌ای نریشن ندارد"}
    from apps.jobs import staleness
    from apps.jobs.services import dispatch_job

    active = Job.objects.filter(
        store=script.store, type=Job.Type.VOICE_GENERATION, context__script_id=script.id,
    )
    staleness.reap(active)
    running = active.filter(state__in=staleness.ACTIVE_STATES).first()
    if running is not None:
        return {"started": False, "job_id": running.id, "note": "صداگذاری از قبل در جریان است"}
    context = (video_job.context or {}) if video_job is not None else {}
    voice_job = Job.objects.create(
        store=script.store,
        type=Job.Type.VOICE_GENERATION,
        context={
            "script_id": script.id,
            "ambience": bool(context.get("ambience", True)),
            "effects": bool(context.get("effects", True)),
            "auto": True,
            "after_job": getattr(video_job, "id", None),
            **({"tone": context["tone"]} if isinstance(context.get("tone"), dict) else {}),
        },
    )
    error = dispatch_job(voice_job, generate_voice_task, voice_job.id, script.id)
    if error is not None:
        voice_job.refresh_from_db()
        return {"started": False, "job_id": voice_job.id, "note": (voice_job.error or "")[:300]}
    return {"started": True, "job_id": voice_job.id}


def _original_url(path) -> str | None:
    """نشانیِ رسانه برای فایلِ پیش از ترمیم، اگر ذخیره‌سازِ محلی بتواند آن را بدهد؛ وگرنه None.

    A media URL for a pre-repair file, when local storage can serve it."""
    if path is None or media.is_shared():
        return None
    try:
        return f"{settings.MEDIA_URL}{media.media_rel(Path(path))}"
    except Exception:  # noqa: BLE001 — a missing URL is not worth a failed job
        return None


def _anchor_for_segment(scene, previous_frame_path, product_image_path, segment, client, out_dir,
                        *, state=None, product_name: str = "", allow_people=None, product=None):
    """تصویرِ لنگرِ واقعیِ یک تکهٔ ویدیو را انتخاب و منشأش را ثبت می‌کند (فریمِ آخرِ تکهٔ قبل، عکسِ محصول یا لنگرِ تازهٔ FLUX).

    Choose the real anchor image for a segment, recording its origin."""
    if scene_state.speaks_on_camera(scene):
        # «آدمِ گوینده»: همیشه برشِ تازه با نمای نزدیکِ خودش؛ ادامهٔ فریمِ قبل یا عکسِ کالا صورتی برای لب‌خوانی ندارد
        try:
            anchor = _flux_anchor(client, scene, out_dir, state=state, product_name=product_name, allow_people=allow_people, product=product)
            segment.anchor_source = "flux_speaker"
            return anchor
        except ComfyUIUnavailable:
            raise
        except Exception as exc:  # noqa: BLE001 — نشد ⇒ راهِ همیشگی
            logger.warning("speaker anchor failed, using the usual one: %s", exc)
            segment.metadata = {**segment.metadata, "speaker_anchor_failed": str(exc)[:300]}
    if product_image_path is None and (scene.index == 1 or previous_frame_path is None):
        # خدمات و آموزش عکسِ کالا ندارند (چغر، «توسعهٔ فردی»): آغاز از صحنهٔ خودِ سناریو
        segment.anchor_source = "flux_scene (no product photo)"
        return _flux_anchor(client, scene, out_dir, state=state, product_name=product_name, allow_people=allow_people, product=product)
    if scene.index == 1 or previous_frame_path is None:
        try:
            real = _product_anchor(client, scene, out_dir, product_image_path, state, product)
        except ComfyUIUnavailable:
            raise
        except Exception as exc:  # noqa: BLE001 — صحنهٔ آغاز نشد ⇒ مثلِ قبل از خودِ عکس شروع کن
            logger.warning("first anchor from the product scene failed: %s", exc)
            real = None
        segment.anchor_source = "product_scene" if real is not None else "product_image"
        return real if real is not None else product_image_path
    if scene.transition == VideoScene.Transition.NEW_SCENE:
        try:
            anchor = _flux_anchor(
                client, scene, out_dir, product_image_path=product_image_path,
                state=state, product_name=product_name,
                allow_people=allow_people, product=product,
            )
            segment.anchor_source = (
                "flux_new_scene (from product photo)" if product_image_path else "flux_new_scene"
            )
            return anchor
        except Exception as exc:  # degrade honestly, keep the pipeline going
            logger.warning("NEW_SCENE FLUX anchor failed, using previous frame: %s", exc)
            segment.anchor_source = "previous_frame (NEW_SCENE degraded)"
            segment.metadata = {**segment.metadata, "new_scene_degraded": str(exc)[:300]}
            return previous_frame_path
    segment.anchor_source = "previous_frame"
    return previous_frame_path


@shared_task(bind=True)
def generate_video_task(self, job_id, script_id):
    """تسکِ Celery ِ ساختِ ویدیو: تکه‌به‌تکه با Wan 2.2 و پیوستگیِ فریمِ آخر؛ نتیجه در Job و فایل‌های رسانه.

    Segment-by-segment Wan 2.2 generation with last-frame continuity (Phase 12)."""
    job = Job.objects.get(id=job_id)
    from apps.compute import park as node_park
    from apps.shoot.plan import is_service
    if node_park.gate_comfy(job):       # صفِ ماندگار: سرورِ پردازش خاموش ⇒ کار در صف می‌ماند، ناموفق نمی‌شود
        return {"waiting": "node"}
    script = None
    # Holds the product photo open for the whole render. On local storage that
    # is the file itself; on S3 it is one download reused by every segment,
    # rather than one per segment.
    open_media = contextlib.ExitStack()
    try:
        script = VideoScript.objects.select_related("product", "store").get(id=script_id)
        scenes = list(script.scenes.all())
        if not scenes:
            raise RuntimeError("سناریو هیچ صحنه‌ای ندارد.")
        product_image = script.product.images.first()
        if product_image is None and not is_service(script.product):
            raise RuntimeError("برای تولید ویدیو حداقل یک عکس محصول لازم است.")
        product_image_path = open_media.enter_context(
            media.reading(product_image.image)
        ) if product_image is not None else None

        # one segment row per scene; completed segments are never regenerated
        for scene in scenes:
            VideoSegment.objects.get_or_create(script=script, index=scene.index)
        segments = {s.index: s for s in script.segments.all()}

        script.status = VideoScript.Status.GENERATING
        script.save(update_fields=["status", "updated_at"])
        job.total_steps = len(scenes) + 1
        job.advance(Job.State.PROCESSING, label="آماده‌سازی تولید ویدیو")

        # Billed per segment, not per script.
        #
        # A single up-front reservation for the whole video would sit on the
        # store's allowance for as long as the job is parked waiting for
        # approval — possibly overnight. Worse, a shop that looks at the first
        # five seconds and walks away would have reserved forty. Reserving one
        # segment at a time means an abandoned job has paid for exactly what
        # the owner actually saw.
        external_render = not providers.uses_own_gpu(providers.VIDEO)

        out_dir = Path(settings.MEDIA_ROOT) / "generated" / "videos" / f"script_{script.id}"
        out_dir.mkdir(parents=True, exist_ok=True)
        gpu.before_comfyui_work()  # evict Ollama models so Wan 2.2 has the VRAM
        client = ComfyUIClient()
        graph_template, manifest = load_workflow("wan22_i2v", "v1")

        # What every segment of THIS product must keep, before the script says
        # anything: the product and its colour. Without it a script that
        # returns no per-scene state — the common case with small local
        # models — leaves the continuity clause empty and "the same handbag"
        # becomes "a handbag" between segments one and two.
        product_state = scene_state.base_state(script.product)
        product_name = scene_state.english_name(script.product) or "product"
        auto_attempts = max(1, int(settings.UPMARKET_AI.get("SEGMENT_AUTO_ATTEMPTS", 2)))

        previous_frame_path = None
        previous_state = None
        cuts: dict = {}                                    # برشِ کالا یک بار برای کلِ کار
        for step, scene in enumerate(scenes, start=1):
            segment = segments[scene.index]
            if segment.status == VideoSegment.Status.DONE and segment.last_frame:
                previous_frame_path = Path(segment.last_frame.path)
                # Continue from the state this segment RENDERED with, not from
                # what the script planned: a resumed job should continue the
                # video that exists.
                previous_state = scene_state.SceneState.from_dict(segment.scene_state)
                job.mark_progress(step, f"قطعه {scene.index} از قبل آماده است")
                continue

            # Checkpoint before spending GPU on the next five seconds. A
            # Celery task cannot be killed reliably, so it has to ask.
            if job.cancel_pending():
                logger.info("Job %s stopping before segment %s (cancelled)", job.id, scene.index)
                return {"script_id": script.id, "cancelled_at_segment": scene.index}

            job.mark_progress(step, f"در حال تولید قطعه {scene.index} از {len(scenes)}")

            # A segment the owner sent back ("دوباره بساز") carries what QC or
            # the owner said was wrong, and the usage row of the render that
            # was refunded. The prompt is compiled around those causes and the
            # new reservation is linked to the old one, so the quality
            # guarantee counts the attempts as one chain.
            history = list((segment.metadata or {}).get("attempts") or [])
            regen = dict((segment.metadata or {}).get("regen") or {})
            hints = [str(c).upper() for c in (regen.get("causes") or []) if c]
            quota = None
            previous_usage = None
            if regen.get("usage_id"):
                previous_usage = Usage.objects.filter(pk=regen["usage_id"]).first()
            if previous_usage is not None:
                quota, chain = credits.reserve_retry(
                    previous_usage, job=job,
                    detail=f"script {script.id} · قطعه {scene.index} · تلاش {len(history) + 1}",
                )
                if chain.get("free"):
                    job.mark_progress(step, chain.get("message") or "این تلاش رایگان است")
            else:
                quota = billing.reserve(
                    script.store, Usage.Metric.VIDEO_SECONDS, int(scene.duration), job=job,
                    detail=f"script {script.id} · قطعه {scene.index}",
                    external=external_render,
                )
            segment.status = VideoSegment.Status.GENERATING
            segment.error = ""
            state = scene_state.from_scene(scene, previous_state or product_state)
            # Product-only unless the shop asked for a person in this scene or
            # the product is worn on the body. A product-only scene carries
            # nobody forward either: "the same smiling person" in the next
            # prompt is how a person stays once one slipped in.
            allow_people = scene_state.people_allowed(scene, script.product, state)
            if not allow_people:
                state = scene_state.without_people(state)
            lock = _product_lock(client, scene, out_dir, product_image_path, state, script.product, allow_people=allow_people, cuts=cuts)
            if lock is not None:
                anchor_path, segment.anchor_source = lock.plate, "product_result" if lock.result else "product_lock"
            else:
                anchor_path = _anchor_for_segment(
                    scene, previous_frame_path, product_image_path, segment, client, out_dir,
                    state=state, product_name=product_name,
                    allow_people=allow_people, product=script.product,
                )
            result = lock.result if lock is not None else ""        # نتیجهٔ کارِ کالا: از این‌جا به بعد یک ویدیوی معمولیِ بی‌کالاست
            if result:
                lock = None
            shown_photo = None if result else product_image_path     # کالایی در این نما نیست که با عکسش مقایسه شود
            # آدمی که تنها خوابیده: دوربینِ عمقی داخلِ عکس حرکت می‌کند، نه مدلِ ویدیو (که صورتِ خواب را به حرف و خمیازه می‌انداخت)
            rests = (lock is None and not result and allow_people and not scene_state.speaks_on_camera(scene)
                     and framing.sleeps_alone(scene.visual_prompt or ""))
            segment.save()
            # Safe mode renders once and asks; Auto mode may re-roll a segment
            # QC rejects, a bounded number of times, and keeps the best.
            attempt_limit = auto_attempts if job.mode == Job.Mode.AUTO and not rests else 1      # دوربینِ عمقی هر بار همان را می‌سازد
            best = None
            try:
                uploaded_name = client.upload_image(anchor_path)
                for attempt in range(1, attempt_limit + 1):
                    attempt_no = len(history) + attempt
                    # The last frame carries what one instant looked like; the
                    # state carries what the scene IS; the anchors carry what
                    # every clip needs; the hints carry what went wrong last
                    # time. All four, or the jacket changes colour halfway.
                    positive, negative = scene_state.compile_prompt(
                        scene, state, product_name=product_name, hints=hints,
                        attempt=attempt_no, base_negative=NEGATIVE_PROMPT,
                        allow_people=allow_people, product=script.product,
                    )
                    if lock is not None:
                        positive = product_lock.plate_prompt(lock.stage, attempt_no)
                    positive = result or positive
                    seed = steady.of_scene(scene, "clip", attempt_no)
                    patched = patch_workflow(
                        graph_template,
                        manifest,
                        image=uploaded_name,
                        positive=positive,
                        negative=negative,
                        length=scene.duration * WAN_FPS + 1 if lock is None else product_lock.plate_frames(scene.duration * WAN_FPS + 1),
                        width=script.frame[0],
                        height=script.frame[1],
                        seed=seed,
                        filename_prefix=f"upmarket/script_{script.id}/segment_{scene.index}",
                    )
                    rendered_name = (
                        f"segment_{scene.index}.mp4" if attempt_no == 1
                        else f"segment_{scene.index}_a{attempt_no}.mp4"
                    )
                    # Measure every render, each attempt on its own row. Phase
                    # 0.5 needs real numbers, and a benchmark that only exists
                    # when someone remembers to run it is a benchmark that
                    # stays unrun.
                    measurement = metrics.measured(
                        RenderMetric.Kind.VIDEO_SEGMENT,
                        "depth_camera@v1" if rests else "wan22_i2v@v1",
                        output_units=scene.duration,
                        job=job,
                        store=script.store,
                        context={
                            "segment_index": scene.index, "script_id": script.id,
                            "attempt": attempt_no,
                        },
                    )
                    with measurement:
                        if rests:
                            video_path = autofix.photo_move(anchor_path, Path(out_dir) / rendered_name, width=script.frame[0], height=script.frame[1], fps=WAN_FPS,
                                                            seconds=scene.duration, store=script.store, job=job, breath=framing.BREATH, queue_s=1800)
                        else:
                            video_path = client.generate(patched, out_dir, filename=rendered_name if lock is None else f"plate_{rendered_name}")
                    lock_report = None
                    if lock is not None:                   # کالای واقعی روی هر قاب
                        lock_report = product_lock.compose(video_path, lock, Path(out_dir) / rendered_name, index=scene.index, frames_wanted=scene.duration * WAN_FPS + 1)
                        video_path = Path(out_dir) / rendered_name

                    # Look at what came out, before the customer does. Everything
                    # the code layer can fix gets fixed here — a colour curve costs
                    # two seconds of CPU, a re-render costs minutes of the one GPU.
                    # Lips: a voice-over scene with a person in it must not
                    # show them talking. A lip-sync scene is exempt — its
                    # mouth is redrawn to the narration afterwards.
                    watch_mouth = allow_people and scene_state.has_people(scene, state) and not getattr(
                        scene, "speaker_on_camera", False,
                    )
                    # The judge is told what was ASKED for — the compiled
                    # positive, "product only, no people" included — not the
                    # script's raw words, which may still name the person the
                    # compiler cut out.
                    scene_note = positive[:600] if lock is None else (
                        (f"Product only, no people. The product stands still on a surface: {lock.stage}. The background is alive and the camera moves slowly towards the product."
                        + (" This shot is an intentional close-up: the camera glides to one detail and the rest of the product leaves the frame." if lock.view else ""))[:600]
                    )
                    report = qc.check_segment(
                        video_path,
                        out_dir,
                        store=script.store,
                        product_image_path=shown_photo,
                        scene_note=scene_note,
                        job=job,
                        mouth_check=watch_mouth,
                    )
                    _flag_unwanted_people(report, allow_people)
                    decision = repair.decide(report)
                    original_path = None
                    report_before = None
                    code_repair = None
                    if decision.action == repair.CODE_REPAIR:
                        fixed = repair.repair_with_code(
                            video_path, decision,
                            Path(video_path).with_name(f"{Path(video_path).stem}_fixed.mp4"),
                        )
                        code_repair = fixed.as_dict()
                        if fixed.repaired:
                            # Re-check the corrected file with the vision verdicts
                            # carried over: a colour curve cannot change whose
                            # face it is, and dropping those axes used to turn a
                            # 77 into a 100.
                            after = qc.check_segment(
                                fixed.path, out_dir, store=script.store,
                                product_image_path=shown_photo,
                                scene_note=scene_note, job=job,
                                use_vision=False, reuse_vision=report,
                                mouth_check=watch_mouth,
                            )
                            _flag_unwanted_people(after, allow_people, observed=report.observed)
                            kept, why = repair.kept_the_repair(report, after, decision.causes)
                            if kept:
                                original_path = video_path
                                report_before = report
                                video_path = fixed.path
                                report = after
                            else:
                                code_repair = {**code_repair, "repaired": False, "note": why}
                        decision = repair.decide(report)

                    candidate = {
                        "attempt": attempt_no,
                        "seed": seed,
                        "positive": positive,
                        "negative": negative,
                        "video_path": video_path,
                        "original_path": original_path,
                        "report": report,
                        "report_before": report_before,
                        "code_repair": code_repair,
                        "decision": decision,
                        "lock": lock_report,
                    }
                    history.append({
                        "attempt": attempt_no,
                        "seed": seed,
                        "file": media.media_rel(Path(video_path)),
                        "overall": report.as_dict()["overall"],
                        "verdict": report.verdict,
                        "causes": list(decision.causes),
                        "hints": list(hints),
                        "positive": positive,
                    })
                    # A clean product shot beats a higher-scoring one with a
                    # stranger in it: the person is the defect the shop sees.
                    if best is None or _candidate_rank(report) > _candidate_rank(best["report"]):
                        best = candidate

                    if decision.action != repair.REGENERATE:
                        break
                    # QC says only a re-render can fix this. Re-roll if this run
                    # may, with the prompt compiled around the causes; otherwise
                    # keep the best so far and let a person decide.
                    if attempt >= attempt_limit or job.cancel_pending():
                        break
                    hints = list(dict.fromkeys([*hints, *decision.causes]))
                    if quota is not None:
                        # The GPU really ran, so the row is committed — and
                        # because the output is unusable, refunded on the spot
                        # (§9.9: QC FAIL → credit returned). The next attempt is
                        # reserved through the chain, which makes it free once
                        # the guarantee's attempt count is used up.
                        billing.commit(quota)
                        try:
                            credits.refund(quota, reason=decision.reason, source=credits.AUTO)
                        except credits.NotRefundable:
                            pass
                        try:
                            quota, chain = credits.reserve_retry(
                                quota, job=job,
                                detail=f"script {script.id} · قطعه {scene.index} · تلاش {attempt_no + 1}",
                            )
                        except billing.QuotaExceeded:
                            logger.info(
                                "Job %s: quota exhausted, keeping best attempt of segment %s",
                                job.id, scene.index,
                            )
                            quota = None
                            break
                    job.mark_progress(
                        step, f"قطعه {scene.index}: {decision.reason} — تلاش دوباره",
                    )

                chosen = best
                report = chosen["report"]
                video_path = chosen["video_path"]
                # نگهبانِ همهٔ فریم‌ها: بازهٔ خراب پیدا و تعمیر می‌شود؛ پیش از انتخابِ فریمِ لنگر، تا صحنهٔ بعد از فایلِ سالم شروع کند
                video_path, report, auto_record = (video_path, report, None) if rests else _autofix_segment(
                    job, script, scene, chosen, report, out_dir=out_dir, client=client, graph_template=graph_template,
                    manifest=manifest, uploaded_name=uploaded_name, anchor_path=anchor_path, lock=lock,
                    allow_people=allow_people, product_image_path=shown_photo, scene_note=scene_note,
                    watch_mouth=watch_mouth, state=state, product_name=product_name, result=result,
                )
                if auto_record and auto_record.get("changed") and chosen["original_path"] is None:
                    chosen["original_path"] = chosen["video_path"]
                # The anchor comes from the FINAL file, after any repair. Taking
                # it from the dark original would hand the next segment the
                # lighting we just corrected, and the correction would undo
                # itself one clip later.
                # When the next scene CONTINUES from this one, its first frame
                # is this one's last — so the last frame is chosen, not taken:
                # a blurred final frame is trimmed back to the sharpest of the
                # last few, and the segment ends exactly on it (services/video/
                # anchor.py). A NEW_SCENE gets its own FLUX anchor instead.
                anchor_note = None
                following = next((s for s in scenes if s.index > scene.index), None)
                if following is not None and following.transition != "NEW_SCENE":
                    video_path, frame_path, choice = video_anchor.apply(
                        video_path, out_dir, label=f"segment_{scene.index}",
                    )
                    if choice.trimmed:
                        anchor_note = {
                            "frames_trimmed": choice.frames_back,
                            "sharpness": [round(choice.sharpness_last), round(choice.sharpness_chosen)],
                            "note": choice.note,
                        }
                else:
                    frame_path = extract_last_frame(
                        video_path, out_dir / f"segment_{scene.index}_last.png"
                    )
                media.store(segment.video, video_path)
                media.store(segment.last_frame, frame_path)
                # What the model actually rendered (colours, clothing, set) fills
                # whatever the script left empty — only when the product and the
                # person were judged GOOD or better, so a hallucinated colour
                # cannot seed the rest of the video.
                good = float(settings.UPMARKET_AI.get("QC_GOOD", 80))
                identity_axes = [
                    report.axis(name) for name in ("ثبات محصول", "ثبات شخصیت")
                ]
                if (not result and report.vision_checked and not report.needs_regeneration
                        and all(a is None or a.score >= good for a in identity_axes)):
                    state = scene_state.absorb_observed(state, report.observed)
                if not allow_people:
                    state = scene_state.without_people(state)
                segment.status = VideoSegment.Status.DONE
                segment.scene_state = state.as_dict()
                metadata = {
                    k: v for k, v in (segment.metadata or {}).items() if k != "regen"
                }
                segment.metadata = {
                    **metadata,
                    "workflow": "depth_camera@v1" if rests else "wan22_i2v@v1" + ("+product_lock" if chosen["lock"] else ""),
                    "product_lock": chosen["lock"],
                    "positive": chosen["positive"],
                    "negative": chosen["negative"],
                    "seed": chosen["seed"],
                    "attempt": chosen["attempt"],
                    "attempts": history,
                    "duration": scene.duration,
                    "qc": autofix.attach(report.as_dict(), auto_record),
                    "autofix": auto_record,
                    "qc_before_repair": (
                        chosen["report_before"].as_dict() if chosen["report_before"] else None
                    ),
                    "code_repair": chosen["code_repair"],
                    # The un-repaired render, kept so the panel can show the
                    # shop what the filter changed — and so a botched repair is
                    # recoverable.
                    "original_video": _original_url(chosen["original_path"]),
                    # The number `_should_pause` has been reading all along.
                    "quality_score": report.score_fraction,
                    "repair_plan": repair.plan(report),
                    "usage_id": quota.pk if quota is not None else None,
                    # A blurred tail trimmed so the next scene starts sharp.
                    "anchor": anchor_note,
                }
                segment.save()
                previous_frame_path = frame_path
                previous_state = state
            except Exception as exc:
                segment.status = VideoSegment.Status.FAILED
                segment.retry_count += 1
                segment.error = str(exc)[:2000]
                segment.metadata = {**(segment.metadata or {}), "attempts": history}
                segment.save()
                billing.release(quota, reason=type(exc).__name__)
                raise

            if job.cancel_pending():
                # لغو وسطِ ساختِ همین تکه رسیده: اعتبار همان‌جا برگشته، پس نه حساب می‌شود و نه تأیید می‌خواهد؛ خودِ تکه برای بارِ بعد می‌ماند
                logger.info("Job %s was cancelled while segment %s was rendering", job.id, scene.index)
                return {"script_id": script.id, "cancelled_after_segment": scene.index}

            # This segment exists and is watchable — now it counts.
            billing.commit(quota)

            # A watchable preview now exists. Announce that first, then decide
            # whether it blocks: PREVIEW is the moment the piece is available
            # and is being judged, WAITING_APPROVAL is the moment a person has
            # to answer. In Auto mode the first happens without the second.
            if scene.index != scenes[-1].index:
                job.advance(
                    Job.State.PREVIEW,
                    label=f"قطعه {scene.index} آماده شد",
                    preview={
                        "segment_index": scene.index,
                        "segments_done": step,
                        "segments_total": len(scenes),
                        "video": segment.video.url if segment.video else None,
                        "mode": job.mode,
                        "quality": _quality_preview(segment),
                    },
                )
                if _should_pause(job, segment):
                    verdict = (segment.metadata.get("qc") or {}).get("verdict")
                    tries = len(history)
                    if verdict == "REGENERATE" and tries > 1:
                        label = (
                            f"قطعه {scene.index} بعد از {tries} تلاش به کیفیت لازم نرسید — "
                            "بهترین نسخه نگه داشته شد؛ نگاهی بینداز"
                        )
                    elif verdict in ("REVIEW", "REGENERATE"):
                        label = f"قطعه {scene.index} آماده است — کیفیتش را ببین"
                    elif not (segment.metadata.get("qc") or {}).get("vision_checked"):
                        label = (
                            f"قطعه {scene.index} آماده است — مدل بینایی در دسترس نبود و فقط "
                            "بررسی کد انجام شد؛ یک بار نگاه کن"
                        )
                    else:
                        label = f"قطعه {scene.index} آماده است — نگاهی بینداز"
                    job.advance(Job.State.WAITING_APPROVAL, label=label)
                    logger.info(
                        "Job %s parked after segment %s (mode=%s)",
                        job.id, scene.index, job.mode,
                    )
                    return {"script_id": script.id, "paused_after_segment": scene.index}
                job.advance(Job.State.PROCESSING, label="ادامه‌ی تولید")

        job.advance(Job.State.RENDERING, label="در حال اتصال قطعات ویدیو")
        job.mark_progress(len(scenes) + 1, "در حال اتصال قطعات ویدیو")
        done_segments = [segments[s.index] for s in scenes]
        with media.reading_all([seg.video for seg in done_segments]) as parts:
            final_path = concat_videos(video_enhance.even_rate(parts, out_dir), out_dir / "final.mp4")
        # 16 → 32 fps, 480p → 720p, denoise and sharpen, on the site's CPU.
        # final.mp4 stays the raw original; the published file is final_hd.mp4.
        final_path, enhanced = _finish_picture(final_path, out_dir / "final_hd.mp4", job=job)
        final_path, card = _end_card(script, final_path, out_dir / "final_card.mp4", job.context)
        media.store(script.final_video, final_path)
        script.status = VideoScript.Status.READY
        script.finishing = {**(script.finishing or {}), "enhance": enhanced, "end_card": card}
        script.save()

        # Sound by default: hand the finished picture to the voice job.
        try:
            voice = _start_auto_voice(script, job)
        except Exception as exc:  # noqa: BLE001 — the video is done whatever happens here
            logger.warning("Auto voice for script %s not started: %s", script.id, exc)
            voice = {"started": False, "note": str(exc)[:300]}
        script.finishing = {**(script.finishing or {}), "voice": voice}
        script.save(update_fields=["finishing", "updated_at"])

        # Nothing to commit here: every segment was billed and committed as it
        # finished. Stitching costs no GPU seconds.
        job.mark_completed(
            {
                "script_id": script.id,
                "final_video": script.final_video.url,
                "enhance": enhanced,
                "voice_job_id": voice.get("job_id"),
            }
        )
        return {"script_id": script.id}
    except Exception as exc:  # noqa: BLE001
        logger.exception("Video generation job %s failed", job_id)
        billing.release(locals().get("quota"), reason=type(exc).__name__)
        job.mark_failed(exc)  # job reaches a terminal state no matter what
        if script is not None:
            try:
                script.status = VideoScript.Status.FAILED
                script.save(update_fields=["status", "updated_at"])
            except Exception:  # script row may be gone — job is already FAILED
                logger.warning("Could not mark script %s FAILED", script_id)
        return {"error": str(exc)}
    finally:
        open_media.close()


@shared_task(bind=True)
def repurpose_video_task(self, job_id, script_id, formats=None):
    """Cut a finished video into every platform shape. `ایده‌ها.md` §10.

    No GPU and no model: this is ffmpeg cropping a file that already exists.
    Re-rendering a 9:16 version of a clip we already have would spend minutes
    of the one card to produce something a few seconds of CPU can.

    Not billed. The shop already paid for these seconds of video once, and
    charging again for showing the same footage in a different frame is the
    kind of line item that loses a customer.
    """
    job = Job.objects.get(id=job_id)
    try:
        script = VideoScript.objects.select_related("store").get(id=script_id)
        source = script.final_video_voiced or script.final_video
        if not source:
            raise RuntimeError("اول باید ویدیوی نهایی ساخته شده باشد.")

        source_path = Path(source.path)
        out_dir = Path(settings.MEDIA_ROOT) / "generated" / "cuts" / f"script_{script.id}"
        job.total_steps = len(formats or repurpose.FORMATS_BY_KEY)
        job.advance(Job.State.PROCESSING, label="در حال ساخت برش‌ها")

        results = repurpose.make_all(source_path, out_dir, formats)

        made = []
        for index, result in enumerate(results, start=1):
            job.mark_progress(index, f"برش {result['title']}")
            if not result.get("ok"):
                continue
            cut, _ = VideoCut.objects.update_or_create(
                script=script,
                format=result["key"],
                defaults={
                    "video": _media_rel(Path(result["path"])),
                    "trimmed": result.get("trimmed", False),
                    "has_audio": bool(script.final_video_voiced),
                },
            )
            made.append({"format": cut.format, "url": cut.video.url})

        failed = [r for r in results if not r.get("ok")]
        job.mark_completed({
            "script_id": script.id,
            "cuts": made,
            # Named rather than swallowed: four publishable cuts plus a clear
            # message about the fifth beats an exception that loses all five.
            "failed": [{"format": r["key"], "error": r.get("error", "")} for r in failed],
        })
        return {"script_id": script.id, "cuts": len(made)}
    except Exception as exc:  # noqa: BLE001
        logger.exception("Repurpose job %s failed", job_id)
        job.mark_failed(exc)
        return {"error": str(exc)}
