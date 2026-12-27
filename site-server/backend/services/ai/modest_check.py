"""وارسیِ خودِ عکسِ ساخته‌شده: پوششِ آدمِ تصویر برای انتشار در ایران مناسب است؟

قاعدهٔ `modest` فقط متنِ پرامپت را درست می‌کند و مدلِ تصویر همیشه گوش نمی‌دهد: پوسترِ ۵۲ چغر (۱۴۰۵/۱۰/۰۵) با «headscarf, loose clothing» هم شکمِ
برهنه داشت و همان‌طور به صاحبِ فروشگاه تحویل شد. این‌جا مدلِ بینایی خودِ عکس را نگاه می‌کند؛ `apps.content.tasks` عکسِ نامناسب را یک بار دیگر می‌سازد.
مدلِ بینایی در دسترس نبود ⇒ None (عکس نگه داشته می‌شود و کار نمی‌ماند).
"""
import base64
import io
import logging

from . import modest

logger = logging.getLogger(__name__)

PROMPT = (
    "Look at the main people in this picture, one by one. Skip small or blurred people in the background. Report only what you can really see.\n"
    "For each person give: who (\"woman\" or \"man\"); hair_covered (true/false); shirt (false only when the person wears nothing on the upper body); "
    "tight (true if leggings or a skin-tight top show the shape of the body); and bare: the body parts whose bare skin is visible, chosen ONLY from "
    "[\"face\",\"hands\",\"forearms\",\"neck\",\"upper_arms\",\"shoulders\",\"chest\",\"belly\",\"back\",\"thighs\",\"lower_legs\",\"ankles\",\"feet\"]. "
    "belly = skin between the top and the trousers. A part covered by cloth is never bare, even when the cloth is tight.\n"
    'Answer with one JSON object only: {"people":[{"who":"","hair_covered":true,"shirt":true,"tight":false,"bare":[]}]}'
)
#: بخش‌هایی که برهنگی‌شان در تصویرِ خانم مناسبِ انتشار نیست (نامِ فارسی با کسرهٔ اضافه)
_FA = {"upper_arms": "بازوی", "shoulders": "شانهٔ", "chest": "سینهٔ", "belly": "شکمِ", "back": "کمرِ", "thighs": "رانِ", "lower_legs": "ساقِ پای"}


#: گردنِ پیدا یک بار ساختِ دوباره می‌ارزد (روسری را مدل گاهی پشتِ سر گره می‌زند)، ولی مدلِ بینا گاهی زیرِ روسری هم گردن می‌بیند؛ پس بارِ سوم با آقا ندارد
NECK = "گردنِ خانم پیداست"


def _validate(parsed):
    """جوابِ مدل باید فهرستِ people داشته باشد."""
    ok = isinstance(parsed, dict) and isinstance(parsed.get("people"), list)
    return ok, [] if ok else ["people"]


def _b64(path, side: int = 896) -> str:
    """عکس را کوچک و base64 می‌کند. ورودی: مسیر؛ خروجی: متن."""
    from PIL import Image

    with Image.open(path) as im:
        im = im.convert("RGB")
        im.thumbnail((side, side))
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=85)
    return base64.b64encode(buf.getvalue()).decode("ascii")


def problems(answer: dict) -> list[str]:
    """ایرادهای فارسی از جوابِ مدل. ورودی: {people: […]}؛ خروجی: فهرست (خالی = مناسبِ انتشار).

    آقا فقط وقتی ایراد دارد که پیراهن نداشته باشد (مدل مردِ دور و محوِ عکسِ ۵۰ را «برهنه» خواند، در حالی که تی‌شرت داشت)."""
    out: list[str] = []
    for person in (answer or {}).get("people") or []:
        if not isinstance(person, dict):
            continue
        if not str(person.get("who", "")).lower().startswith(("wom", "fem", "girl", "lad")):
            if person.get("shirt") is False:
                out.append("آقا پیراهن ندارد")
            continue
        out += [f"{_FA[x]} خانم پیداست" for x in (str(v).lower() for v in person.get("bare") or []) if x in _FA]
        if "neck" in (str(v).lower() for v in person.get("bare") or []):
            out.append(NECK)
        if person.get("hair_covered") is False:
            out.append("موی خانم پوشیده نیست")
        if person.get("tight") is True:
            out.append("لباسِ خانم تنگ است")
    return list(dict.fromkeys(out))


def covered_image(shoot, store, prompt_en: str, *, loosen: bool = True, tries: int = 2, check_with=None, job=None, man_ok: bool = False):
    """عکس را می‌سازد و اگر پوششِ آدمش مناسب نبود یک بار دیگر، با پرامپتِ محکم‌تر، می‌سازد؛ بهترینِ عکس‌ها می‌ماند.

    ورودی: shoot(prompt, n) ⇒ مسیرِ عکس، فروشگاه، پرامپت، loosen (نادرست = خودِ لباس کالاست)، man_ok (صاحبِ فروشگاه خانم نخواسته: اگر ایرادِ
    پوششِ خانم پس از همهٔ بارها ماند، یک بارِ آخر همان صحنه با یک آقا؛ صحنهٔ خواب و تخت از همان اول با آقا)؛ خروجی: (مسیر، ایرادهای مانده، شمارِ ساخت)."""
    if man_ok and loosen and modest.enabled() and modest.in_bed(prompt_en):
        prompt_en = modest.as_man(prompt_en)
    best, best_left, n = None, [], 0
    tries = max(1, tries)
    for n in range(tries + (1 if man_ok and loosen else 0)):
        if n == tries and not any("خانم" in x and x != NECK for x in best_left):
            n -= 1
            break
        path = shoot(prompt_en if not n else modest.as_man(prompt_en) if n == tries else modest.stricter(prompt_en, loosen=loosen), n)
        left = (check_with or check)(store, path, prompt_en=prompt_en, loosen=loosen, job=job)
        if best is None or len(left or []) < len(best_left):
            best, best_left = path, left or []
        if not left:
            break
        logger.info("modest check: try %s left %s", n + 1, left)
    return best, best_left, n + 1


def check(store, image_path, *, prompt_en: str = "", loosen: bool = True, ask=None, job=None) -> list[str] | None:
    """عکس را وارسی می‌کند. ورودی: فروشگاه، مسیرِ عکس، پرامپتی که ساختش (بی‌آدم ⇒ پرسشی نمی‌شود)، loosen (نادرست = خودِ لباس
    کالای فروشگاه است و تنگی‌اش ایراد نیست)؛ خروجی: ایرادها، [] = خوب، None = وارسی نشد."""
    if not modest.enabled() or not modest.has_person(prompt_en):
        return []
    try:
        if ask is None:
            from services.editing.director.ai import call_json as ask
        answer, info = ask(store, prompt=PROMPT, prompt_id="modest_check", validate=_validate, system="You describe pictures precisely and answer with JSON only.",
                           images=[_b64(image_path)], vision=True, job=job)
    except Exception as exc:  # noqa: BLE001 — وارسی نباید ساختِ عکس را بیندازد
        logger.info("modest check skipped: %s", exc)
        return None
    if not answer:
        logger.info("modest check: no answer (%s)", (info or {}).get("error"))
        return None
    return [x for x in problems(answer) if loosen or "تنگ" not in x]
