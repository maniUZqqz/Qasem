"""ظاهرِ ثابتِ آدم‌های یک فیلم: سناریو که نوشته شد، یک پرسشِ کوچک از مدلِ متن می‌پرسد «چه کسی در بیش از یک صحنه هست و دقیقاً چه شکلی است» و همان یک جمله را سرِ همهٔ صحنه‌های او می‌گذارد.

چرا (۱۴۰۵/۱۰/۰۷): سناریونویس در هر صحنه از نو می‌نوشت «An athlete wearing a sports t-shirt …»؛ مدلِ عکس هر بار آدمِ دیگری می‌کشید و فیلمِ «سه عادتِ ورزشکار» چهار ورزشکار داشت.
چطور: جمله با «Candid photo of …» شروع می‌شود؛ ``scene_state.person_look`` همان را می‌خواند و ``apps/content/same_person.py`` از روی آن می‌فهمد دو صحنه یک نفر دارند و عکسِ آمادهٔ او را به مدل نشان می‌دهد.
صحنه‌ای که عمداً آدمِ دیگری دارد (مربی و خانمِ آشپز) دست نمی‌خورد؛ حرکت‌های ورزشیِ فهرست ظاهرِ خودشان را دارند (``moves``). پرسش نشد ⇒ سناریو همان که بود می‌ماند.
که صدا می‌زند: ``tasks.generate_video_script_task``. همتای InstAI: ``instai/agents/cast.py``."""
from __future__ import annotations

import logging
import re

from . import moves

logger = logging.getLogger(__name__)

PROMPT_ID = "video_cast"
PROMPT_VERSION = "1"
_PERSIAN = re.compile("[\u0600-\u06ff]")
#: جملهٔ ظاهر در متنِ صحنه؛ همان شکلی که ``moves`` برای حرکت‌های ورزشی می‌نویسد
MARK = "Candid photo of "
#: جمله‌ای که ``modest`` ته متن می‌گذارد؛ برای خانم‌ها (روسری) می‌ماند
_SAID_AGAIN = re.compile(r", the (?:person|man) is wearing [^.,]*(?=[.,])", re.I)

SYSTEM = (
    "You keep the people of a short filmed ad looking the same in every scene. You get the numbered scene descriptions of one film.\n"
    "List every individual person who is meant to be the SAME person in TWO or more scenes: the hero of the story who appears again, also when the text only repeats the same role and clothes "
    "(\"An athlete wearing ...\" in scenes 1, 2 and 3 is one athlete). Two different roles, ages or genders are two people. Answer with JSON only:\n"
    '{"people": [{"short": "the man", "look": "a 30-year-old Iranian man with ...", "phrases": ["An athlete wearing a plain t-shirt and plain long trousers"], "scenes": [1, 2, 3]}]}\n'
    "- short: \"the man\", \"the woman\", \"the old man\" ...;\n"
    "- look: ONE English phrase that starts with \"a\" or \"an\" and fixes this person for the whole film: age, Iranian, hair colour and length, beard or moustache or clean-shaven, then EVERY piece of "
    "clothing with its colour, down to the trousers and the shoes. Keep everything the descriptions already say and decide the rest yourself. Ordinary modern modest clothes; a woman wears a neat headscarf "
    "and a long loose tunic. No name, no action, no place, no feelings;\n"
    "- phrases: the exact words each scene uses for this person INCLUDING the clothes, copied letter by letter from the descriptions;\n"
    "- scenes: the numbers of all scenes in which this person is visible.\n"
    "Leave out crowds, single hands, products and everybody who is seen only once. When nobody comes back the list is empty.")


def _open(scene: dict) -> bool:
    """صحنه‌ای که ظاهرِ آدمش آزاد است: آدم دارد و حرکتِ ورزشیِ فهرست نیست."""
    from services.video import scene_state

    text = scene.get("visual_prompt") or ""
    return moves.guide_for(text) is None and bool(scene_state._PEOPLE.search(scene_state.people_only(text)))


def valid(parsed) -> tuple[bool, list]:
    """شکلِ جواب: فهرستِ آدم‌ها (خالی هم درست است)."""
    people = parsed.get("people") if isinstance(parsed, dict) else None
    ok = isinstance(people, list) and all(isinstance(p, dict) for p in people)
    return ok, [] if ok else ["people"]


def clean_look(look: str) -> str:
    """جملهٔ ظاهر، یک‌دست: بی نقطهٔ میانی (نقطه مرزِ جملهٔ بعد است)، حداکثر ۵۵ واژه؛ ناقابل ⇐ خالی."""
    text = re.sub(r"\s+", " ", str(look or "").replace(".", ",")).strip(" ,;:")
    if len(text.split()) < 6 or _PERSIAN.search(text) or not re.match(r"an? ", text, re.I):
        return ""
    return " ".join(text.split()[:55]).strip(" ,;:")


def _short_name(text: str, phrases: list, short: str) -> str:
    """شرحِ دوبارهٔ همان آدم را به «the man» کوتاه می‌کند. مدل گاهی کارِ آدم را هم جزوِ شرح می‌نویسد؛ آن وقت متن دست نمی‌خورد تا کارش گم نشود."""
    for phrase in sorted({str(x).strip(" .,") for x in phrases}, key=len, reverse=True):
        if len(phrase.split()) < 2 or re.search(r" (?:is|are) wearing ", phrase):
            continue
        new = re.sub(rf"(?<!\w){re.escape(phrase)}(?!\w),?", short, text, count=1, flags=re.I)
        if new != text and len(re.split(r"[.,]", new, maxsplit=1)[0].split()) >= len(short.split()) + 3:
            return new
    return text


def apply(scenes: list[dict], people: list[dict]) -> int:
    """جملهٔ ظاهر را سرِ متنِ صحنه‌های هر آدم می‌نویسد (درجا). خروجی: تعدادِ صحنه‌هایی که یکی شدند. هر صحنه یک آدمِ ثابت می‌گیرد."""
    taken: set[int] = set()
    for p in people:
        look = clean_look(p.get("look"))
        short = re.sub(r"[^a-z ]", "", str(p.get("short") or "").lower()).strip().removeprefix("the ").strip() or "person"
        seen = sorted({int(n) for n in p.get("scenes") or [] if isinstance(n, (int, float)) and 1 <= int(n) <= len(scenes)} - taken)
        seen = [n for n in seen if _open(scenes[n - 1])]
        if not look or len(seen) < 2:
            continue
        for n in seen:
            text = scenes[n - 1]["visual_prompt"].strip()
            text = _short_name(_SAID_AGAIN.sub("", text), p.get("phrases") or [], f"the {short}")      # لباسِ کلیِ قاعدهٔ پوشش با لباسِ دقیقِ جملهٔ ظاهر دعوا نکند
            text = re.sub(rf"^{MARK}the {re.escape(short)}\.\s+(?=\S)", "", text, flags=re.I)      # از جملهٔ ظاهرِ قبلی فقط «Candid photo of the man.» مانده: چیزی نمی‌گوید
            text = re.sub(r"^([a-z])", lambda m: m.group(1).upper(), text)
            scenes[n - 1]["visual_prompt"] = f"{MARK}{look}. {text}"
        taken.update(seen)
    return len(taken)


def fix(scenes: list[dict], ask) -> int:
    """آدم‌های تکراریِ سناریو را پیدا و ظاهرشان را یکی می‌کند. ask(prompt) ⇒ جوابِ JSON. هرگز کارِ سناریو را خراب نمی‌کند."""
    if sum(1 for s in scenes if _open(s)) < 2:
        return 0
    try:
        return apply(scenes, ask("Scenes:\n" + "\n".join(f"{n}. {s.get('visual_prompt') or ''}" for n, s in enumerate(scenes, 1))).get("people") or [])
    except Exception as exc:  # noqa: BLE001 — یکی نشدنِ ظاهر بهتر از نداشتنِ سناریو است
        logger.warning("the looks of the people could not be fixed: %s", exc)
        return 0
