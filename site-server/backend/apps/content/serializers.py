"""سریالایزرهای DRF اپِ «content»: تبدیلِ مدل‌ها به JSON و اعتبارسنجیِ ورودیِ API
(GeneratedImageSerializer، CaptionSerializer، VideoSceneSerializer، VideoSegmentSerializer،
VideoScriptSerializer).

نقشهٔ فایل (خودکار):
اجزای اصلی: GeneratedImageSerializer، CaptionSerializer، VideoSceneSerializer،
VideoSegmentSerializer، VideoScriptSerializer
وابسته به: common.fatext، content.caption_guard، content.hashtags، content.models،
services.audio، services.audio.soundscape
توسط: campaigns.serializers، content.views، content.views_caption_edit، content.views_sound
"""

import re

from rest_framework import serializers

from apps.common.fatext import fa_digits

from .models import Caption, GeneratedImage, VideoScene, VideoScript, VideoSegment


class GeneratedImageSerializer(serializers.ModelSerializer):
    """سریالایزرِ DRF «تصویرِ تولیدشده» — تبدیلِ داده بین API و پایتون؛ مدل: GeneratedImage؛
    فیلدها: id، product، kind، concept، prompt_en، style، instructions، source_image، image،
    workflow_version، metadata، created_at.
    """
    class Meta:
        """تنظیماتِ Django برای «GeneratedImageSerializer»: model، fields."""
        model = GeneratedImage
        fields = [
            "id",
            "product",
            "kind",
            "concept",
            "prompt_en",
            "style",
            "instructions",
            "source_image",
            "image",
            "workflow_version",
            # the poster's Persian headline/price live here, and so does
            # `text_overlay_error` — without it a poster whose text overlay
            # failed looks exactly like one that worked
            "metadata",
            "created_at",
        ]


class CaptionSerializer(serializers.ModelSerializer):
    """سریالایزرِ DRF «زیرنویس» — تبدیلِ داده بین API و پایتون؛ مدل: Caption؛ فیلدها: id، product،
    platform، tone، objective، short_text، medium_text، long_text، hashtags، cta، about_image،
    about_video، about_image_url، abo….
    """
    about_image_url = serializers.SerializerMethodField()
    about_label = serializers.SerializerMethodField()
    warnings = serializers.SerializerMethodField()

    class Meta:
        """تنظیماتِ Django برای «CaptionSerializer»: model، fields."""
        model = Caption
        fields = [
            "id",
            "product",
            "platform",
            "tone",
            "objective",
            "short_text",
            "medium_text",
            "long_text",
            "hashtags",
            "cta",
            "about_image",
            "about_video",
            "about_image_url",
            "about_label",
            "warnings",
            "created_at",
        ]

    def to_representation(self, instance):
        """تبدیلِ شیء به دادهٔ خروجیِ API.
        ورودی: instance؛ خروجی: مقدارِ data.
        فراخوانی‌ها: to_representation، hashtags.repair_all.
        """
        data = super().to_representation(instance)
        # Hashtags whose words were glued together («#برنامهورزشی») are shown repaired
        # («#برنامه_ورزشی»); what is stored stays as it was until an edit is saved.
        from . import hashtags

        data["hashtags"] = hashtags.repair_all(data.get("hashtags") or [])
        return data

    def get_warnings(self, obj):
        """هشدارهای کیفیتِ کپشن (caption_guard) را برای نمایش در پنل می‌سازد؛ عبارت‌های ممنوعِ فروشگاه، بستهٔ برند و تکرارِ جملهٔ آغاز در هر درخواست فقط یک بار خوانده می‌شود؛ ورودی: obj (Caption)؛ خروجی: فهرستِ هشدار.

        Quality warnings (see caption_guard). The shop's banned phrases are
        looked up once per request, not once per caption."""
        from . import caption_guard

        cache = self.context.setdefault("_banned_by_store", {})
        if obj.store_id not in cache:
            cache[obj.store_id] = caption_guard.banned_for(obj.store)
        brands = self.context.setdefault("_brand_by_store", {})
        if obj.store_id not in brands:                        # بستهٔ برندِ فروشگاه (شعارِ تأییدشده) یک‌بار برای هر فروشگاه خوانده می‌شود
            from apps.stores import brand_packs

            brands[obj.store_id] = brand_packs.pack_info(obj.store)
        hooks = self.context.setdefault("_hooks_by_product", {})
        if obj.product_id not in hooks:                       # one query per product per request: the same opening line used by several drafts
            from collections import Counter

            hooks[obj.product_id] = Counter(
                caption_guard.hook_key(t) for t in Caption.objects.filter(product_id=obj.product_id).values_list("short_text", flat=True)
            )
        return caption_guard.check(obj, cache[obj.store_id], hooks[obj.product_id], brands[obj.store_id])

    def get_about_image_url(self, obj):
        """نشانیِ تصویرِ محصولی که کپشن دربارهٔ آن است؛ بدونِ تصویر ⇒ None.
        ورودی: obj.
        فراخوانی‌ها: request.build_absolute_uri.
        """
        if obj.about_image and obj.about_image.image:
            request = self.context.get("request")
            url = obj.about_image.image.url
            return request.build_absolute_uri(url) if request else url
        return None

    def get_about_label(self, obj):
        """برچسبِ «کپشن دربارهٔ چیست؟» (تصویر یا ویدیو) برای نمایش.
        ورودی: obj؛ خروجی: نتیجهٔ fa_digits | str.
        فراخوانی‌ها: fa_digits.
        """
        if obj.about_image:
            kind = {
                "POSTER": "پوستر",
                "PRODUCT_SHOT": "عکس اینستاگرامی",
                "ENHANCED": "عکس بهبودیافته",
            }.get(obj.about_image.kind, "تصویر")
            return fa_digits(f"برای {kind} #{obj.about_image_id}")
        if obj.about_video:
            return fa_digits(f"برای ویدیو #{obj.about_video_id}")
        return "برای خود محصول"


class VideoSceneSerializer(serializers.ModelSerializer):
    """سریالایزرِ DRF «صحنهٔ ویدیو» — تبدیلِ داده بین API و پایتون؛ مدل: VideoScene؛ فیلدها: index،
    duration، visual_prompt، motion_prompt، narration، transition، sound، sound_plan،
    speaker_on_camera.
    """
    #: What will actually play under this scene: the shop's or the script
    #: model's choice where one was made, the planner's reading of the scene's
    #: words otherwise. The panel shows it so "خودکار" is never a mystery.
    sound_plan = serializers.SerializerMethodField()

    class Meta:
        """تنظیماتِ Django برای «VideoSceneSerializer»: model، fields."""
        model = VideoScene
        fields = [
            "index",
            "duration",
            "visual_prompt",
            "motion_prompt",
            "narration",
            "transition",
            "sound",
            "sound_plan",
            "speaker_on_camera",
        ]

    def get_sound_plan(self, obj) -> dict:
        """طرحِ صدای صحنه (soundscape) را برای نمایش در پنل می‌سازد؛ خطا ⇒ None.
        ورودی: obj؛ خروجی: dict.
        فراخوانی‌ها: soundscape.plan_scene.
        """
        from services.audio import soundscape

        try:
            plan = soundscape.plan_scene(obj)
        except Exception:  # noqa: BLE001 — a display aid must never break the script view
            return {"ambience": None, "ambience_label": None, "effects": []}
        ambience = plan.get("ambience")
        return {
            "ambience": ambience,
            "ambience_label": soundscape.CATALOGUE[ambience].label if ambience in soundscape.CATALOGUE else None,
            "effects": [
                {**e, "label": soundscape.CATALOGUE[e["key"]].label}
                for e in plan.get("effects", []) if e.get("key") in soundscape.CATALOGUE
            ],
        }


class VideoSegmentSerializer(serializers.ModelSerializer):
    """سریالایزرِ DRF «قطعهٔ ویدیو» — تبدیلِ داده بین API و پایتون؛ مدل: VideoSegment؛ فیلدها:
    index، status، anchor_source، video، last_frame، retry_count، error، quality، updated_at.
    """
    #: The QC verdict, flattened out of `metadata` so the panel does not have
    #: to know the shape of an internal blob. A score nobody can see changes
    #: nothing about the product.
    quality = serializers.SerializerMethodField()

    class Meta:
        """تنظیماتِ Django برای «VideoSegmentSerializer»: model، fields."""
        model = VideoSegment
        fields = [
            "index",
            "status",
            "anchor_source",
            "video",
            "last_frame",
            "retry_count",
            "error",
            "quality",
            "updated_at",
        ]

    def get_quality(self, obj) -> dict | None:
        """خلاصهٔ کنترلِ کیفیتِ (QC) تکهٔ ویدیو از فراداده؛ نبود ⇒ None.
        ورودی: obj؛ خروجی: dict | None.
        """
        meta = obj.metadata or {}
        report = meta.get("qc")
        if not report:
            return None
        before = meta.get("qc_before_repair") or {}
        code_repair = meta.get("code_repair") or {}
        return {
            "overall": report.get("overall"),
            "verdict": report.get("verdict"),
            # Only the axes worth mentioning: a list of eight perfect scores is
            # noise, and the one that dropped is the whole message.
            "problems": [
                axis for axis in report.get("axes", [])
                if axis.get("note") or (axis.get("score") or 100) < 80
            ],
            "vision_checked": report.get("vision_checked", False),
            "vision_reason": report.get("vision_reason", ""),
            "repaired": code_repair.get("applied") if code_repair.get("repaired") else [],
            "plan": meta.get("repair_plan"),
            # Before/after of a code repair, so the shop (and we) can see what
            # the filter changed rather than wonder why the clip differs from
            # the preview. `original_video` is the un-repaired render.
            "original_video": meta.get("original_video"),
            "overall_before_repair": before.get("overall"),
            "attempts": len(meta.get("attempts") or []),
        }


class VideoScriptSerializer(serializers.ModelSerializer):
    """سریالایزرِ DRF «اسکریپتِ ویدیو» — تبدیلِ داده بین API و پایتون؛ مدل: VideoScript؛ فیلدها:
    id، product، concept، objective، cta، total_duration، narration_language، status،
    final_video، voice_audio، final_video_voiced، final_vid….
    """
    scenes = VideoSceneSerializer(many=True, read_only=True)
    segments = VideoSegmentSerializer(many=True, read_only=True)
    notes = serializers.SerializerMethodField()

    def get_notes(self, script) -> list[str]:
        """آنچه مالک پیش از ساختِ فیلم باید بداند: متنی که کد عوض کرده و یادآوریِ «مربی ببیند». شرح‌های فنی (با واژهٔ لاتین) نشان داده نمی‌شود."""
        from .caption_rules import body_advice

        repairs = (script.raw or {}).get("repairs") if isinstance(script.raw, dict) else None
        out = [body_advice(" \n ".join(s.narration for s in script.scenes.all()))]
        for row in repairs if isinstance(repairs, list) else []:
            fix = str((row or {}).get("fix") or "") if isinstance(row, dict) else ""
            if fix and not re.search(r"[A-Za-z]{3,}", fix):
                scene = row.get("scene")
                out.append(f"صحنهٔ {fa_digits(scene)}: {fix}" if scene else fix)
        return [n for n in dict.fromkeys(out) if n][:6]

    class Meta:
        """تنظیماتِ Django برای «VideoScriptSerializer»: model، fields."""
        model = VideoScript
        fields = [
            "id",
            "product",
            "concept",
            "objective",
            "cta",
            "total_duration",
            "aspect",
            "narration_language",
            "status",
            "final_video",
            "voice_audio",
            "final_video_voiced",
            # The cut with the shop's music under the voice — the most finished
            # version, so the panel plays it first when it exists.
            "final_video_music",
            "sound_design",
            "finishing",
            "notes",
            "scenes",
            "segments",
            "created_at",
            "updated_at",
        ]
