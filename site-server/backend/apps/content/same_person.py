"""همان آدم در همهٔ صحنه‌های یک فیلم.

چرا (۱۴۰۵/۱۰/۰۷): قابِ اولِ هر صحنه جدا ساخته می‌شد و مدل هر بار یک مردِ دیگر می‌کشید؛ در فیلمِ آموزشیِ ۵۴ چغر مردِ صحنهٔ ۲ مردِ صحنهٔ ۱ نبود.
چطور: عکسِ آمادهٔ یک صحنهٔ قبلی و راهنمای صحنهٔ تازه کنارِ هم در یک عکس می‌نشینند؛ ماسک نیمهٔ آماده را نگه می‌دارد و مدل فقط نیمهٔ دیگر را می‌کشد. مدل
همسایه را می‌بیند و همان چهره، مو، لباس و اتاق را تکرار می‌کند. مدلِ تازه‌ای لازم ندارد (گردشِ کارِ ``flux_beside``)؛ حدودِ ۸۰ ثانیه برای هر صحنه.
آن راه لباس و جا را نگه می‌داشت ولی چهره فقط شبیه می‌شد (شباهتِ SFace میانِ صحنه‌ها ۰٫۲۸ تا ۰٫۴۵). ``same_face`` بعد از آن سرِ آدمِ صحنهٔ آماده را به FLUX.2 klein نشان می‌دهد
و فقط سر عوض می‌شود (۰٫۶۸ تا ۰٫۷۵؛ نقطه‌های تن حداکثر ۲ درصدِ تنه تکان خورد). عکسی که بدنش عوض شده باشد پذیرفته نمی‌شود. همتای InstAI: ``production/same_person.py``.
«گوینده در تصویر»ِ دوم به بعد همان عکسِ گویندهٔ اول را می‌گیرد، یک در میان کمی نزدیک‌تر (``same_speaker``).
پیش از صحنهٔ اول یک «چهرهٔ مرجع» کشیده می‌شود (``portrait``): همان آدم، ایستاده و آرام، پس‌زمینهٔ ساده. وقتی صحنهٔ اول مرجع بود، لکهٔ خاکِ لباس، اخم و جای همان صحنه به بقیه می‌رفت
(۱۴۰۵/۱۰/۰۸، ده عکس کنارِ هم)؛ از چهرهٔ مرجع فقط خودِ آدم می‌آید و همهٔ صحنه‌ها با یک مدل کشیده می‌شوند.
که صدا می‌زند: ``tasks._flux_anchor``. ورودی: صحنه، راهنمای تن، پوشهٔ کار؛ خروجی: مسیرِ قابِ اول، یا None (صحنهٔ مرجعی نیست ⇒ راهِ همیشگی).

کدام صحنه مرجع است: صحنهٔ تمام‌شدهٔ همین فیلم که جملهٔ ظاهرِ آدمش یکی است (``scene_state.person_look``). پس «دوباره بسازِ» صحنهٔ ۱ هم همان مردِ صحنه‌های
دیگر را می‌گیرد. «کنارِ هم» فقط با راهنمای تن: بی راهنما FLUX.1 کادر را رها می‌کرد و دوباره آدمِ دیگری می‌کشید (سنجیده شد)؛ صحنهٔ بی‌راهنما راهِ ``in_new_scene`` را می‌رود.
جملهٔ ظاهرِ یکسان را ``services/ai/prompts/cast.py`` هنگامِ نوشتنِ سناریو می‌گذارد.
"""
from __future__ import annotations

import hashlib
import logging
import re
from pathlib import Path

from PIL import Image

from services.ai.prompts import moves
from services.comfyui import style_models
from services.comfyui.client import ComfyUIUnavailable
from services.comfyui.workflows import load_workflow, patch_workflow
from services.imaging.preprocess import fit_guide
from services.video import framing, pose_check, pose_match, scene_state

logger = logging.getLogger(__name__)

#: چه مقدار از راهنما عوض شود: حالتِ بدن بماند / صورت و لباسِ آدمک کامل عوض شود
MOVE_DENOISE = 0.58
SPEAKER_DENOISE = 0.8
#: بعد از یکی‌کردنِ چهره، نقطه‌ای از تن بیشتر از این سهمِ تنه جابه‌جا شده باشد عکسِ قبلی می‌ماند (سنجیده: درست‌ها تا ۰٫۰۲۳، حالتِ دیگر از ۰٫۶)
SAME_BODY = 0.12
FACE = ("Edit image 1: keep the picture exactly as it is, the same body position, the same arms and legs, the same clothes, the same place, the same camera. "
        "Change only the head: the person is the person of image 2, with exactly the same face, the same hair or head covering, and the same beard if there is one.")
#: متنِ چهرهٔ مرجع: حالتی که به هیچ صحنه‌ای تحمیل نشود (همان متنِ InstAI) / زیر و زبرِ عکس
PLAIN = "Waist-up shot. The person stands facing the camera, calm friendly face with a slight smile, relaxed eyebrows, arms down. Plain light background."
PHOTO = "Candid DSLR photo, natural light, sharp natural skin, fully clothed, modest"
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
    look = scene_state.speaker_visual(scene.visual_prompt, scene)
    done = set(scene.script.segments.filter(status="DONE").values_list("index", flat=True))
    before = [s for s in scene.script.scenes.order_by("index") if s.index < scene.index and s.index in done and scene_state.speaks_on_camera(s)
              and scene_state.speaker_visual(s.visual_prompt, s) == look and (Path(out_dir) / f"person_{s.index}.png").is_file()]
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


def large(width: int, height: int) -> tuple[int, int]:
    """اندازهٔ ساختِ عکس با FLUX.2 klein: همان قاب، حدودِ یک مگاپیکسل، ضریبِ ۱۶. چهرهٔ کوچک در عکسِ ۴۸۰ پیکسلی محو می‌شد؛ عکس بزرگ ساخته و بعد کوچک می‌شود."""
    k = (1_032_192 / (width * height)) ** 0.5
    return tuple(max(256, round(x * k / 16) * 16) for x in (width, height))


def same_face(client, kept, drawn, *, seed: int, store=None, before=lambda: None) -> bool:
    """چهرهٔ آدمِ صحنهٔ آماده (kept) را روی قابِ تازه می‌گذارد (روی همان فایلِ drawn). True یعنی انجام شد؛ False یعنی عکس دست نخورد: مدل نصب نیست، سر دیده نشد یا بدن عوض شد."""
    from apps.thumbs import aibg

    if not style_models.installed(style_models.FACE, aibg.node_caps()):
        return False
    seen = pose_check.people([kept, drawn], store=store)
    if not seen or len(seen[0]) != 1 or len(seen[1]) != 1:                    # چهرهٔ چه کسی؟ فقط وقتی هر دو عکس یک نفر دارند
        return False
    drawn = Path(drawn)
    with Image.open(kept) as raw:
        picture = raw.convert("RGB")
    box = pose_match.head_box(seen[0][0], *picture.size)
    if box is None:
        return False
    head, new = drawn.with_name(f"{drawn.stem}_head.png"), drawn.with_name(f"{drawn.stem}_face.png")
    picture.crop(box).resize((768, 768), Image.LANCZOS).save(head)
    with Image.open(drawn) as im:
        size = im.size
    before()
    width, height = large(*size)
    graph = style_models.FACE.patch(positive=FACE, image=client.upload_image(drawn), face=client.upload_image(head), seed=seed, width=width, height=height)
    made = client.generate(graph, drawn.parent, filename=f"{drawn.stem}_face_big.png")
    with Image.open(made) as im:
        im.convert("RGB").resize(size, Image.LANCZOS).save(new)
    after = pose_check.people([drawn, new], store=store)
    moved = pose_match.drift(after[0][0], after[1][0]) if after and after[0] and len(after[1]) == 1 else None
    logger.info("same face on %s: body moved %s", drawn.name, moved)
    if moved is None or moved > SAME_BODY:
        return False
    new.replace(drawn)
    return True


def portrait(client, scene, out_dir, *, seed: int, before=lambda: None):
    """چهرهٔ مرجعِ آدمِ این صحنه: عکسِ آرام و سادهٔ خودش، یک بار برای هر فیلم (حدودِ ۲۰ ثانیه). خروجی: مسیر، یا None.

    کشیده می‌شود فقط وقتی همین آدم در چند صحنه هست، هیچ‌کدام حرکتِ ورزشیِ راهنمادار نیست (آن‌ها کنارِ هم کشیده می‌شوند: ``shooter``) و هنوز صحنهٔ آماده‌ای ندارد؛
    وگرنه «دوباره بسازِ» یک صحنهٔ فیلمِ قدیمی آدمِ دیگری می‌آورد."""
    from apps.thumbs import aibg
    from services.ai import modest_check

    look = scene_state.person_look(scene)
    if not look or not style_models.installed(style_models.PORTRAIT, aibg.node_caps()):
        return None
    out = Path(out_dir) / f"portrait_{hashlib.sha256(look.encode()).hexdigest()[:12]}.png"
    if out.is_file():
        return out
    his = [s for s in scene.script.scenes.order_by("index") if scene_state.person_look(s) == look]
    if len(his) < 2 or any(moves.guide_for(s.visual_prompt) for s in his if not scene_state.speaks_on_camera(s)) or reference(scene, out_dir) is not None:
        return None
    width, height = large(*scene.script.frame)
    who = re.sub(r"^(?:candid )?photo of ", "", look, flags=re.IGNORECASE)

    def shoot(prompt, n):
        """یک بار ساخت با دانهٔ تازه."""
        if n:
            before()
        graph = style_models.PORTRAIT.patch(positive=prompt, seed=seed + 500 + n, width=width, height=height)
        return client.generate(graph, Path(out_dir), filename=f"portrait_try_{n}.png")

    before()
    made = modest_check.covered_image(pose_check.natural(shoot, store=scene.script.store), scene.script.store, f"Photo of {who}. {PLAIN} {PHOTO}.")[0]
    with Image.open(made) as im:
        im.convert("RGB").save(out)
    return out


def in_new_scene(client, scene, out_dir, positive: str, *, seed: int, before=lambda: None):
    """همان آدم در صحنه‌ای که راهنمای تن ندارد: FLUX.2 klein سر و بالاتنهٔ آمادهٔ او را می‌بیند (``pose_match.upper_box``) و صحنهٔ تازه را می‌کشد. positive: متنِ کاملِ همین صحنه.

    مرجع اول «چهرهٔ مرجع» است (``portrait``) و اگر نبود صحنهٔ آمادهٔ او. خروجی: (shoot(prompt, n) ⇒ مسیر، پرامپت)، یا None وقتی هیچ‌کدام نیست یا مدل نصب نیست. سنجیده: پنج صحنهٔ تازه، هر پنج همان شخصیت."""
    from apps.thumbs import aibg

    if not style_models.installed(style_models.FACE, aibg.node_caps()):
        return None
    try:
        calm = portrait(client, scene, out_dir, seed=seed, before=before)
    except ComfyUIUnavailable:
        raise
    except Exception as exc:  # noqa: BLE001 — چهرهٔ مرجع نشد ⇒ مثلِ پیش، صحنهٔ آماده مرجع است
        logger.warning("no reference face for scene %s: %s", scene.index, exc)
        calm = None
    found = None if calm else reference(scene, out_dir)
    if calm is None and found is None:
        return None
    out_dir, kept = Path(out_dir), calm or found[1]
    seen = pose_check.people([kept], store=scene.script.store)
    body, head = kept, kept
    him = pose_match.leading(seen[0]) if seen else None     # آدم‌های پس‌زمینه جلوِ بریدن را نمی‌گیرند
    if him:                          # سرِ او از نزدیک و بالاتنه‌اش (نه پاها: حالتِ بدنِ صحنهٔ قبل نباید بیاید)؛ دیده نشد ⇒ همان عکسِ کامل
        with Image.open(kept) as raw:
            picture = raw.convert("RGB")
        box, upper = pose_match.head_box(him, *picture.size), pose_match.upper_box(him, *picture.size)
        if box:
            head = out_dir / f"anchor_{scene.index}_head.png"
            picture.crop(box).resize((768, 768), Image.LANCZOS).save(head)
        if upper:
            body = out_dir / f"anchor_{scene.index}_upper.png"
            picture.crop(upper).save(body)
    names = [client.upload_image(p) for p in (body, head)]
    look = scene_state.person_look(scene)
    person = framing.look(re.sub(r"^(?:candid )?photo of ", "", look, flags=re.IGNORECASE), positive)      # شلوار و کفش در نمای نزدیک گفته نمی‌شود
    size_of_shot = framing.sentence(positive)
    text = (f"{size_of_shot + ' ' if size_of_shot else ''}The same person as in image 1; image 2 shows the head from nearby: exactly {framing.same(person)}. It is {person}{', one person with two arms and two hands' + (': ' + framing.BOTH_HANDS if framing.both_hands(positive) else '') if framing.arms(positive) else ''}. {framing.ONLY_WHO} "
            f"Now a candid photo of this person in a new scene in another place, in the body position of this scene: {framing.scene(positive.replace(look, '', 1).strip(' .,'), alone=True)}.")
    size = tuple(scene.script.frame)
    width, height = large(*size)

    def shoot(prompt, n):
        """یک بار ساخت. ورودی: پرامپت، شمارهٔ بار (دانهٔ تازه)؛ خروجی: مسیرِ قابِ اول در اندازهٔ فیلم."""
        if n:
            before()
        graph = style_models.FACE.patch(positive=prompt, image=names[0], face=names[1], seed=seed + n, width=width, height=height)
        made = client.generate(graph, out_dir, filename=f"anchor_{scene.index}_big.png")
        out = out_dir / f"anchor_{scene.index}{f'_{n + 1}' if n else ''}.png"
        with Image.open(made) as im:
            im.convert("RGB").resize(size, Image.LANCZOS).save(out)
        return out

    return pose_check.natural(shoot, store=scene.script.store), text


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

    def shoot(prompt, n, less=0.0):
        """یک بار ساخت و بریدنِ نیمهٔ تازه. ورودی: پرامپت، شمارهٔ بار، چقدر کمتر از راهنما دور شود؛ خروجی: مسیرِ قابِ اول."""
        if n:
            before()
        made = client.generate(
            patch_workflow(graph, manifest, image=names[0], mask=names[1], positive=prompt, negative=negative, denoise=round(guided[1] - less, 2), seed=seed + n,
                           width=size[0], height=size[1], filename_prefix=f"upmarket/anchors/scene_{scene.index}"),
            out_dir, filename=f"anchor_{scene.index}_both.png")
        out = out_dir / f"anchor_{scene.index}{f'_{n + 1}' if n else ''}.png"
        with Image.open(made) as im:
            im.convert("RGB").crop((*spot, spot[0] + wide, spot[1] + tall)).save(out)
        return out

    if guided[0] != SPEAKER_GUIDE:                          # حرکتِ ورزشی: حالتِ تن باید همان راهنما باشد
        shoot = pose_check.matched(shoot, guide, store=scene.script.store)
    else:
        shoot = pose_check.natural(shoot, store=scene.script.store)

    def with_face(prompt, n):
        """همان ساخت، بعد چهرهٔ صحنهٔ آماده رویش. نشدنِ مرحلهٔ دوم عکسِ درست را نمی‌اندازد."""
        path = shoot(prompt, n)
        try:
            same_face(client, kept, path, seed=seed + n, store=scene.script.store, before=before)
        except ComfyUIUnavailable:
            raise
        except Exception as exc:  # noqa: BLE001
            logger.warning("the face of scene %s stays as it was drawn: %s", scene.index, exc)
        return path

    return with_face, prompt_for(scene, other, stacked)
