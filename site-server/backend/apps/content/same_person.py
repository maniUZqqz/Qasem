"""همان آدم در همهٔ صحنه‌های یک فیلم.

چرا (۱۴۰۵/۱۰/۰۷): قابِ اولِ هر صحنه جدا ساخته می‌شد و مدل هر بار یک مردِ دیگر می‌کشید؛ در فیلمِ آموزشیِ ۵۴ چغر مردِ صحنهٔ ۲ مردِ صحنهٔ ۱ نبود.
چطور: عکسِ آمادهٔ یک صحنهٔ قبلی و راهنمای صحنهٔ تازه کنارِ هم در یک عکس می‌نشینند؛ ماسک نیمهٔ آماده را نگه می‌دارد و مدل فقط نیمهٔ دیگر را می‌کشد. مدل
همسایه را می‌بیند و همان چهره، مو، لباس و اتاق را تکرار می‌کند. مدلِ تازه‌ای لازم ندارد (گردشِ کارِ ``flux_beside``)؛ حدودِ ۸۰ ثانیه برای هر صحنه.
«گوینده در تصویر»ِ دوم به بعد همان عکسِ گویندهٔ اول را می‌گیرد، یک در میان کمی نزدیک‌تر (``same_speaker``).
که صدا می‌زند: ``tasks._flux_anchor``. ورودی: صحنه، راهنمای تن، پوشهٔ کار؛ خروجی: مسیرِ قابِ اول، یا None (صحنهٔ مرجعی نیست ⇒ راهِ همیشگی).

کدام صحنه مرجع است: صحنهٔ تمام‌شدهٔ همین فیلم که جملهٔ ظاهرِ آدمش یکی است (``scene_state.person_look``). پس «دوباره بسازِ» صحنهٔ ۱ هم همان مردِ صحنه‌های
دیگر را می‌گیرد. فقط با راهنمای تن: بی راهنما مدل کادر را رها می‌کرد و دوباره آدمِ دیگری می‌کشید (سنجیده شد).
"""
from __future__ import annotations

import logging
import re
from pathlib import Path

from PIL import Image

from services.ai.prompts import moves
from services.comfyui.workflows import load_workflow, patch_workflow
from services.imaging.preprocess import fit_guide
from services.video import scene_state

logger = logging.getLogger(__name__)

#: چه مقدار از راهنما عوض شود: حالتِ بدن بماند / صورت و لباسِ آدمک کامل عوض شود
MOVE_DENOISE = 0.66
SPEAKER_DENOISE = 0.8
#: راهنمای «گوینده» یک مرد است؛ برای خانم یا آدمِ نامشخص نمی‌آید
SPEAKER_GUIDE = moves.GUIDES / "speaker.jpg"
_MAN = re.compile(r"\b(?:man|men|boy|guy|male|he|his)\b", re.IGNORECASE)
_WOMAN = re.compile(r"\b(?:woman|women|girl|lady|female|she|her)\b", re.IGNORECASE)
_SPEAKS = "a waist-up portrait photo taken from the front; he looks straight into the camera with a calm friendly face, mouth closed, arms relaxed at his sides"


def keep(out_dir, scene, path) -> None:
    """قابِ اولِ ساخته‌شدهٔ یک صحنهٔ آدم‌دار را برای صحنه‌های بعد نگه می‌دارد."""
    try:
        if scene_state.person_look(scene) and Path(path).is_file():
            with Image.open(path) as raw:
                raw.convert("RGB").save(Path(out_dir) / f"person_{scene.index}.png")
    except (OSError, TypeError) as exc:                    # نگه نداشتنِ عکس ساختِ ویدیو را نمی‌اندازد
        logger.warning("the picture of scene %s was not kept: %s", scene.index, exc)


def reference(scene, out_dir):
    """صحنهٔ تمام‌شدهٔ همین فیلم با همین آدم. خروجی: (صحنه، مسیرِ عکسش) یا None."""
    look = scene_state.person_look(scene)
    if not look:
        return None
    done = set(scene.script.segments.filter(status="DONE").values_list("index", flat=True))
    for other in scene.script.scenes.order_by("index"):
        kept = Path(out_dir) / f"person_{other.index}.png"
        if other.index != scene.index and other.index in done and scene_state.person_look(other) == look and kept.is_file():
            with Image.open(kept) as im:
                if im.size == tuple(scene.script.frame):
                    return other, kept
    return None


#: نمای دومِ همان گوینده کمی نزدیک‌تر است (برشِ رایجِ ویدیوهای گفت‌وگو)؛ نمای سوم دوباره بازتر
PUNCH_IN = 1.14


def same_speaker(scene, out_dir):
    """گویندهٔ همین فیلم که یک بار ساخته شده: همان عکس، یک در میان کمی نزدیک‌تر؛ برای خانم و آقا، بی کارتِ گرافیک. خروجی: مسیرِ قابِ اول یا None."""
    if not scene_state.speaks_on_camera(scene):
        return None
    look = scene_state.speaker_visual(scene.visual_prompt)
    done = set(scene.script.segments.filter(status="DONE").values_list("index", flat=True))
    before = [s for s in scene.script.scenes.order_by("index") if s.index < scene.index and s.index in done and scene_state.speaks_on_camera(s)
              and scene_state.speaker_visual(s.visual_prompt) == look and (Path(out_dir) / f"person_{s.index}.png").is_file()]
    if not before:
        return None
    out = Path(out_dir) / f"anchor_{scene.index}.png"
    with Image.open(Path(out_dir) / f"person_{before[0].index}.png") as raw:
        picture = raw.convert("RGB")
    if picture.size != tuple(scene.script.frame):
        return None
    if len(before) % 2:
        w, h = picture.size
        cw, ch = round(w / PUNCH_IN), round(h / PUNCH_IN)
        left, top = (w - cw) // 2, round((h - ch) * 0.15)          # سر بالای قاب می‌ماند
        picture = picture.crop((left, top, left + cw, top + ch)).resize((w, h), Image.LANCZOS)
    picture.save(out)
    return out


def guide_of(scene):
    """راهنمای تنِ این صحنه و مقدارِ تغییرش: (مسیر، denoise)، یا None وقتی راهنمایی نیست."""
    look = scene_state.person_look(scene)
    if scene_state.speaks_on_camera(scene):
        return (SPEAKER_GUIDE, SPEAKER_DENOISE) if _MAN.search(look) and not _WOMAN.search(look) and SPEAKER_GUIDE.is_file() else None
    found = moves.guide_for(scene.visual_prompt)
    return (found, MOVE_DENOISE) if found else None


def _doing(scene) -> str:
    """آنچه آدمِ صحنه می‌کند، بی جملهٔ ظاهرش."""
    if scene_state.speaks_on_camera(scene):
        return _SPEAKS
    return (scene.visual_prompt or "").replace(scene_state.person_look(scene), "", 1).strip(" .") or "the same person"


def prompt_for(scene, other, stacked: bool) -> str:
    """متنِ انگلیسیِ عکسِ دوتایی: یک نفر، دو عکس."""
    look = re.sub(r"^(?:candid )?photo of ", "", scene_state.person_look(scene), flags=re.IGNORECASE)
    first, second = ("Top photo", "Bottom photo") if stacked else ("Left photo", "Right photo")
    return (f"Two candid photos {'one above the other' if stacked else 'side by side'} of the same person: {look}. The same face, the same hair and the same clothes in both photos. "
            f"{first}: {_doing(other)}. {second}: {_doing(scene)}. Soft daylight, DSLR photo, sharp natural skin, fully clothed, modest.")


def shooter(client, scene, out_dir, *, negative: str, seed: int, before=lambda: None):
    """سازندهٔ قابِ اول کنارِ عکسِ آماده. خروجی: (shoot(prompt, n) ⇒ مسیر، پرامپت)، یا None وقتی مرجع یا راهنما نیست."""
    guided = guide_of(scene)
    found = reference(scene, out_dir) if guided else None
    if found is None:
        return None
    other, kept = found
    out_dir = Path(out_dir)
    wide, tall = scene.script.frame
    stacked = wide > tall                                  # فیلمِ افقی: روی هم؛ وگرنه نوارِ بسیار پهن می‌شد
    size, spot = ((wide, tall * 2), (0, tall)) if stacked else ((wide * 2, tall), (wide, 0))
    guide = fit_guide(guided[0], out_dir / f"anchor_{scene.index}_guide.png", wide, tall)
    pair, mask = Image.new("RGB", size), Image.new("RGB", size)
    for path, at in ((kept, (0, 0)), (guide, spot)):
        with Image.open(path) as im:
            pair.paste(im.convert("RGB"), at)
    mask.paste((255, 255, 255), (*spot, spot[0] + wide, spot[1] + tall))
    pair.save(out_dir / f"anchor_{scene.index}_pair.png")
    mask.save(out_dir / f"anchor_{scene.index}_mask.png")
    graph, manifest = load_workflow("flux_beside", "v1")
    names = [client.upload_image(out_dir / f"anchor_{scene.index}_{x}.png") for x in ("pair", "mask")]

    def shoot(prompt, n):
        """یک بار ساخت و بریدنِ نیمهٔ تازه. ورودی: پرامپت، شمارهٔ بار؛ خروجی: مسیرِ قابِ اول."""
        if n:
            before()
        made = client.generate(
            patch_workflow(graph, manifest, image=names[0], mask=names[1], positive=prompt, negative=negative, denoise=guided[1], seed=seed + n,
                           width=size[0], height=size[1], filename_prefix=f"upmarket/anchors/scene_{scene.index}"),
            out_dir, filename=f"anchor_{scene.index}_both.png")
        out = out_dir / f"anchor_{scene.index}{f'_{n + 1}' if n else ''}.png"
        with Image.open(made) as im:
            im.convert("RGB").crop((*spot, spot[0] + wide, spot[1] + tall)).save(out)
        return out

    return shoot, prompt_for(scene, other, stacked)
