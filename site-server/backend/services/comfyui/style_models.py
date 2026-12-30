"""مدلِ مخصوصِ هر سبک: سبکِ انیمه با مدلِ انیمه ساخته می‌شود، نه با همان FLUX ِ عمومی.

چرا (ایدهٔ ۴ِ فهرستِ جامانده، ۱۴۰۵/۱۰/۰۷): کتابخانهٔ سبک برای هر سبک «مدل» می‌نوشت، ولی همهٔ عکس‌ها با FLUX بودند و فقط متنِ سبک اثر داشت.
``pick(hints)`` مدلی را می‌دهد که سبک خواسته **و** روی سیستمِ پردازش نصب است؛ وگرنه None و همه‌چیز مثلِ پیش با FLUX.
که صدا می‌زند: ``apps/content/tasks.generate_image_task`` (فقط عکسی که از صفر ساخته می‌شود؛ عکسِ کالای واقعی دست نمی‌خورد).
گردشِ کارها: ``workflows/sdxl_anime_v1.json``، ``workflows/zimage_turbo_v1.json``. همتای InstAI: ``production/pipeline.style_workflow``.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass

from .workflows import load_workflow, patch_workflow

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class StyleModel:
    """یک مدلِ تصویر: گردشِ کار، فایل‌هایی که باید روی گره باشد، و آنچه به پرامپت اضافه می‌شود."""

    key: str
    label: str
    workflow: str
    files: tuple[tuple[str, str], ...]          # (فهرستِ ComfyUI در caps، نامِ فایل)
    suffix: str = ""
    negative: str = ""
    has_negative: bool = True

    @property
    def version(self) -> str:
        """نامی که کنارِ عکس ثبت می‌شود."""
        return f"{self.workflow}@v1"

    def patch(self, *, positive: str, negative: str = "", **inputs) -> dict:
        """گرافِ آماده؛ همان ورودی‌های گراف‌های FLUX (guidance و steps ِ سبک مالِ FLUX است و کنار می‌رود)."""
        inputs.pop("guidance", None)
        inputs.pop("steps", None)
        graph, manifest = load_workflow(self.workflow, "v1")
        if self.has_negative:
            inputs["negative"] = ", ".join(x for x in (self.negative, negative) if x)
        return patch_workflow(graph, manifest, positive=", ".join(x for x in (positive.rstrip(" .,"), self.suffix) if x), **inputs)


MODELS: dict[str, StyleModel] = {m.key: m for m in (
    StyleModel("sdxl_anime", "Animagine XL 4.0 (انیمه)", "sdxl_anime", (("checkpoints", "animagine-xl-4.0-opt.safetensors"),),
               suffix="masterpiece, high score, great score, absurdres",
               negative="lowres, bad anatomy, bad hands, text, error, missing finger, extra digits, fewer digits, cropped, worst quality, low quality, "
                        "low score, bad score, average score, signature, watermark, username, blurry"),
    StyleModel("zimage", "Z-Image Turbo", "zimage_turbo", (("unet", "z_image_turbo_bf16.safetensors"), ("clip", "qwen_3_4b_fp8_mixed.safetensors")), has_negative=False),
)}

#: مدلِ یکی‌کردنِ چهره (``apps/content/same_person.same_face``)؛ سبک نیست، پس در ``MODELS`` نمی‌آید
FACE = StyleModel("flux2_face", "FLUX.2 klein (همان چهره)", "flux2_face", (("unet", "flux-2-klein-4b-fp8.safetensors"), ("clip", "qwen_3_4b_fp8_mixed.safetensors")), has_negative=False)

#: همان مدل، بی عکس: چهرهٔ مرجعِ یک آدم فقط از روی متن (``same_person.portrait``)
PORTRAIT = StyleModel("flux2_text", "FLUX.2 klein (چهرهٔ مرجع)", "flux2_text", FACE.files, has_negative=False)

#: مدل‌هایی که بی‌پرسش جای FLUX می‌نشینند. خالی است، عمداً: ۱۴۰۵/۱۰/۰۷ Animagine کنارِ FLUX سنجیده شد و بدتر بود (برای «چای و خرما» یک دختر کشید،
#: پوششِ خواسته‌شده را هم رعایت نکرد). مدلِ تازه فقط بعد از دیدنِ خروجیِ کنارِ هم این‌جا بیاید. همتای InstAI: ``production/pipeline.STYLE_WORKFLOWS``
AUTOMATIC: frozenset = frozenset()


def installed(model: StyleModel, caps: dict | None) -> bool:
    """آیا همهٔ فایل‌های این مدل روی گره هست؟ caps: گزارشِ گره (``comfy_models``)."""
    have = (caps or {}).get("comfy_models") or {}
    return all(any(str(x).replace("\\", "/").rsplit("/", 1)[-1] == name for x in have.get(kind) or []) for kind, name in model.files)


def pick(hints: dict | None, caps: dict | None = None) -> StyleModel | None:
    """مدلِ خودِ سبک اگر نصب است؛ None یعنی FLUX. هرگز خطا نمی‌دهد."""
    model = MODELS.get(str((hints or {}).get("model") or ""))
    if model is None or model.key not in AUTOMATIC:
        return None
    try:
        if caps is None:
            from apps.thumbs import aibg

            caps = aibg.node_caps()
        return model if installed(model, caps) else None
    except Exception as exc:  # noqa: BLE001 — ندانستن یعنی همان FLUX
        logger.info("style model not checked: %s", exc)
        return None
