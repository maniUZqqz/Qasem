"""صحنهٔ «آدمِ گوینده» را خودِ سفارش روشن می‌کند: «در پایان همان مربی رو به دوربین دعوت می‌کند» ⇐ صحنهٔ آخر گویندهٔ رو به دوربین با لب‌خوانی.

چرا (۱۴۰۵/۱۰/۱۰): این کلید فقط دستی روشن می‌شد. در سناریوی ۶۰ (چغر) مربیِ آخرِ فیلم به‌جای دعوت، یک کششِ دیگر انجام می‌داد؛ در سناریوی ۶۱ (اباوان)
باغداری که سفارش خواسته بود حذف شد، چون آبپاش پوشیدنی نیست، و از صحنه‌اش «looking directly at the camera» مانده بود.
چطور: ``presenter_look.seats`` می‌گوید کدام صحنه‌ها؛ ``mark`` متنِ همان صحنه‌ها را به «همین آدم، همین جا، رو به دوربین» برمی‌گرداند.
فیلمِ کالا: ظاهرِ گوینده در متن نوشته نمی‌شود تا موقعِ ساخت از نقشِ سفارش و جنسِ صدای فروشگاه بیاید (``scene_state.speaker_look``).
که صدا می‌زند: ``build_video_script_prompt`` (``rule``) و ``tasks.generate_video_script_task`` (``mark``)."""
from __future__ import annotations

import re

from . import moves

MOTION = "the person talks to the viewer in a calm friendly way, small natural nods, blinks and breathes, the camera stays still"
_TALKS_TO = "Talks straight to the camera"
#: «رو به دوربین می‌گوید برای قیمت تماس بگیرید» ⇐ حرفِ خودِ گوینده؛ «می‌گوید چرا راضی است» حرف نیست، موضوع است
_SAYS = re.compile(r"(?:می[\u200c ]?گوید|بگوید|می[\u200c ]?گه)(?: که)?\s*[:،]?\s*[«\"]?([^»\".؛]+)")
_IN = re.compile(r"^(?:in|at|inside|on) (?:an?|the) (?!front\b|floor\b|mat\b|gym mat\b|hand\b|chair\b|stool\b|\w+ stool\b|\w+ chair\b)", re.I)


def wanted(objective: str, product, count: int) -> set[int]:
    """گوینده در کدام صحنه‌ها؟ ورودی: سفارش، محصول، تعدادِ صحنه‌ها؛ خروجی: شماره‌ها از صفر.

    سفارشِ کالایی که آدمی را نام برده («باغداری که …») ولی نگفته رو به دوربین: همان آدم صحنهٔ آخر را می‌گوید؛ جای دیگری در فیلمِ کالا دیده نمی‌شود."""
    from services.video import presenter_look, scene_state

    found = presenter_look.seats(objective, count)
    if not found and count > 1 and product is not None and not scene_state.people_fit(product) and presenter_look.names_someone(objective):
        found = {count - 1}
    return found


def rule(objective: str, product, count: int) -> str:
    """قاعدهٔ پرامپت برای همین سفارش؛ بی گوینده ⇒ ''."""
    chosen = sorted(n + 1 for n in wanted(objective, product, count))
    if not chosen:
        return ""
    many = len(chosen) > 1
    return (
        f"- PERSON TALKING TO THE CAMERA: scene{'s' if many else ''} {' and '.join(map(str, chosen))} show{'' if many else 's'} the person named in the objective, from the chest up, "
        'looking into the lens and saying the narration. There "people" is true, also when the other rules say product only. Nothing else happens in that scene: no exercise, no product in the hand. '
        "The place is the same as in the scene next to it. The narration is what this person says to the viewer, short and plain, as the objective asks. "
        "Never let them claim an experience, a result or a satisfaction that the product data does not give.\n"
    )


def _same_person(scenes: list[dict], at: int) -> str:
    """جملهٔ ظاهرِ گوینده از صحنه‌های دیگر: اول کسی که حرکت را نشان می‌دهد («همان مربی»)، بعد کسی که بیشتر دیده می‌شود، بعد نزدیک‌ترین؛ نبود ⇒ ''."""
    from services.video import scene_state

    others = sorted((n for n in range(len(scenes)) if n != at), key=lambda n: (abs(n - at), n))
    looks = {n: scene_state.person_look(_Text(scenes[n])) for n in (*others, at)}
    seen = [n for n in others if looks[n]] or [n for n in (at,) if looks[n]]
    if not seen:
        return ""
    shows = [n for n in seen if moves.guide_for(scenes[n].get("visual_prompt") or "")]
    many = list(looks.values())
    return looks[shows[0]] if shows else looks[max(seen, key=lambda n: (many.count(looks[n]), looks[n].startswith("Candid photo of")))]


def _room(scenes: list[dict], at: int) -> str:
    """جای نزدیک‌ترین صحنهٔ کناری از متنِ تصویرش («in a bright room with large windows»)؛ نبود ⇒ ''."""
    order = sorted((n for n in range(len(scenes)) if n != at), key=lambda n: (abs(n - at), n))
    for n in [*order, at]:
        for clause in reversed(re.split(r"[.,;]\s*", str(scenes[n].get("visual_prompt") or ""))):
            if _IN.match(clause.strip()) and len(clause.split()) <= 10:
                return clause.strip()
    return ""


def _line(objective: str, scene: dict) -> str:
    """جمله‌ای که سفارش در دهانِ گوینده گذاشته، اگر دستوری و به‌اندازهٔ صحنه است؛ وگرنه ''."""
    from apps.motion.ai import _orders
    from services.audio import narration

    for said in _SAYS.findall(str(objective or "")):
        said = said.strip(" ،:«»")
        if 3 <= len(said.split()) <= 14 and _orders(said.split()[-1]) and narration.fits(said, float(scene["duration"])):
            return said + "."
    return ""


def mark(scenes: list[dict], objective: str, product=None) -> list[dict]:
    """صحنه‌های گوینده را آماده می‌کند (درجا): کلیدِ «گوینده در تصویر»، متنِ تصویر، حرکت، جا و در صورتِ لزوم حرفش. خروجی: شرحِ کارها برای ``repairs``.

    صحنه‌ای که خودِ حرکتِ ورزشی را یاد می‌دهد گوینده نمی‌شود: بیننده باید حرکت را ببیند."""
    from services.video import scene_state

    done = []
    product_film = product is not None and not scene_state.people_fit(product)
    for n in sorted(wanted(objective, product, len(scenes))):
        scene = scenes[n]
        library = moves.guide_for(scene.get("visual_prompt") or "") is not None
        if library and any(scene.get("narration", "").startswith(row[2].rstrip(".")) for row in moves.MOVES):
            continue
        state = dict(scene.get("state") or {})
        near = next((dict(s.get("state") or {}) for s in sorted(scenes, key=lambda s: abs(scenes.index(s) - n)) if s is not scene and (s.get("state") or {}).get("location")), {})
        kept = {k: state.get(k) or near.get(k) for k in ("location", "lighting") if state.get(k) or near.get(k)}
        if product_film:
            scene["visual_prompt"] = f"{_TALKS_TO}. No text, no letters, no logos."                  # ظاهر از نقشِ سفارش، جا از state
        else:
            look = _same_person(scenes, n)
            room = _room(scenes, n)
            scene["visual_prompt"] = ". ".join(p for p in (look.strip(" ."), room[:1].upper() + room[1:], _TALKS_TO, "No text, no letters, no logos") if p) + "."
        scene.update(motion_prompt=MOTION, state=kept, transition="NEW_SCENE", speaker_on_camera=True)
        said = _line(objective, scene)
        if said and said.strip(".") not in scene.get("narration", ""):
            scene["narration"] = said
        done.append({"scene": n + 1, "fix": "سفارش گویندهٔ رو به دوربین خواسته بود؛ «گوینده در تصویر» برای این صحنه روشن شد"})
    return done


class _Text:
    """پوستهٔ کوچکِ یک صحنهٔ هنوز ذخیره‌نشده برای ``scene_state.person_look``."""

    speaker_on_camera = False

    def __init__(self, scene: dict):
        self.visual_prompt = scene.get("visual_prompt") or ""
