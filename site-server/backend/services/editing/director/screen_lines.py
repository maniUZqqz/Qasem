"""نوشته‌های کوتاهِ روی فیلمِ بی‌گفتار: وقتی مالک «چند زیرنویسِ کوتاه دربارهٔ …» می‌خواهد ولی در فیلم کسی حرف نمی‌زند، متن را از روی خودِ نماها می‌نویسیم.

چرا: زیرنویسِ تدوینِ خودکار فقط از گفتار ساخته می‌شد؛ فیلمِ بی‌صدای چغر (کارِ ۳۵۷، ۱۴۰۵/۱۰/۰۶) بی هیچ نوشته‌ای بیرون آمد و کاربر خبر هم نشد.

روند: `asked` (خواسته؟) ← `slots` (هر نما چه وقت چه خطی) ← `stills` (یک عکس از هر نما) ← `write` (مدلِ بینا خط‌ها را می‌نویسد، `clean` می‌سنجد).
استفاده: `director.loop.run` خط‌ها را در `brief["lines"]` می‌گذارد و `recipes` آن را با ابزارِ `add_captions` روی تایم‌لاین می‌نشاند.
آزمون: `services/tests_screen_lines.py`.
"""
from __future__ import annotations

import base64
import logging
import re
import subprocess

logger = logging.getLogger(__name__)

PROMPT_ID = "video_screen_lines"
#: هر خط تقریباً این‌قدر روی تصویر می‌ماند؛ کوتاه‌تر خوانده نمی‌شود، بلندتر ریلز را بی‌جان می‌کند
SECONDS_PER_LINE = 3.4
MAX_LINES = 8
MIN_SHOT = 1.2                       # نمای کوتاه‌تر از این خطِ جدا نمی‌گیرد
_ASK = re.compile(r"زیر[ ‌]?نویس|نوشته|متن[ِ‌ ]*(?:های?)?[ ‌]*(?:کوتاه|روی)|کپشن[ ‌]?روی|captions?|subtitles?|on.?screen text", re.I)
_REFUSE = re.compile(r"(?:بدون|بی)[ ‌]?(?:زیر[ ‌]?نویس|نوشته|متن)|زیر[ ‌]?نویس نه|no (?:captions?|subtitles?|text)", re.I)
#: فعلِ امرِ پایانِ خط: «شروع کن» خودمانی، «شروع کنید» محترمانه؛ در یک فیلم فقط یکی
_CASUAL = re.compile(r"(?:^|[\s‌])(?:ن|ب)?(?:کن|شو|باش|بگیر|بده|بزن|بخور|ببین|بمون|بمان|بساز|برو|بیا|بردار|بذار|بگذار|نگه ?دار|ادامه بده)[.!؟]*$")
_POLITE = re.compile(r"(?:کنید|شوید|باشید|بگیرید|بدهید|بزنید|بخورید|ببینید|بمانید|بسازید|بروید|بیایید|بردارید|بگذارید|دارید)[.!؟]*$")
_WEAK = {"و", "با", "برای", "در", "از", "به", "را", "رو", "که", "هم", "یک", "این", "آن", "همین", "حالا", "الان", "امروز", "کن", "کنید", "شو", "شوید", "است", "بیشتر", "هر"}
_LATIN = re.compile(r"[A-Za-z]{2,}")
_DIGIT = re.compile(r"[0-9۰-۹٠-٩]+")


def asked(request: str) -> bool:
    """آیا مالک در دستورش نوشتهٔ روی تصویر خواسته است؟"""
    text = request or ""
    return bool(_ASK.search(text)) and not _REFUSE.search(text)


def slots(cuts: list[float], total: float) -> list[tuple[float, float]]:
    """جای خط‌ها: هر نما یک خط، نمای بلند چند خط. ورودی: زمانِ عوض شدنِ نماها و طولِ فیلم (ثانیه)؛ خروجی: [(شروع، پایان)] بی هم‌پوشانی."""
    total = float(total or 0)
    if total < 1.0:
        return []
    edges = [0.0]
    for c in sorted(float(x) for x in cuts or []):
        if c - edges[-1] >= MIN_SHOT and total - c >= MIN_SHOT:
            edges.append(c)
    edges.append(total)
    shots = list(zip(edges, edges[1:]))
    share = [max(1, int((b - a) / SECONDS_PER_LINE + 0.5)) for a, b in shots]
    while sum(share) > MAX_LINES and max(share) > 1:
        share[share.index(max(share))] -= 1
    out = []
    for (a, b), n in list(zip(shots, share))[:MAX_LINES]:
        step = (b - a) / n
        out += [(round(a + k * step + 0.12, 2), round(a + (k + 1) * step - 0.08, 2)) for k in range(n)]
    return out


def still(path: str, t: float, side: int = 512) -> str:
    """یک عکسِ کوچک (base64 JPEG) از ثانیهٔ `t` فیلم؛ رشتهٔ خالی اگر نشد."""
    from services.video.ffmpeg import FFMPEG

    cmd = [FFMPEG, "-nostdin", "-v", "error", "-ss", f"{max(0.0, t):.2f}", "-i", str(path), "-frames:v", "1", "-vf",
           f"scale={side}:{side}:force_original_aspect_ratio=decrease", "-q:v", "5", "-f", "image2pipe", "-vcodec", "mjpeg", "-"]
    try:
        raw = subprocess.run(cmd, capture_output=True, timeout=60, stdin=subprocess.DEVNULL, check=False).stdout
    except (OSError, subprocess.SubprocessError) as exc:
        logger.info("no still of %s at %.1f: %s", path, t, exc)
        return ""
    return base64.b64encode(raw).decode("ascii") if raw else ""


def build_prompt(request: str, n: int, shop: str = "") -> str:
    """پرامپتِ خط‌ها. ورودی: دستورِ مالک، تعدادِ خط (= تعدادِ عکس)، معرفیِ کوتاهِ صفحه."""
    return "\n".join([
        "You write the on-screen text of a short social-media video that has no voice. The pictures are its moments in order: line k is on the screen while picture k is.",
        f"What the owner asked for (Persian): {request[:500]}",
        f"The page: {shop[:300]}" if shop else "",
        "",
        f"Write exactly {n} Persian lines, one for each picture.",
        "- First read what the text should be ABOUT in the owner's request (the words about colour, music and editing are not the subject).",
        "- Line 1 makes the viewer stop: a short question or a plain truth about that subject. Each middle line says ONE concrete thing to do or to know. The last line closes: what the viewer does next.",
        "- A line fits its picture but never describes it: the viewer already sees the picture. If somebody ties a shoe, the line is about starting, not about the shoe.",
        "- 3 to 7 words each, natural correct Persian, a full thought. Speak to the viewer politely in EVERY line («کنید», «بگیرید»), never «کن» in one and «کنید» in another.",
        "- The lines read as one message from top to bottom. No two say the same thing: «شروع کنید» may stand in one line only.",
        "- Example of the wanted kind, for a page about sleep (never copy it): «شب‌ها دیر خوابتان می‌برد؟» / «یک ساعت پیش از خواب، گوشی را کنار بگذارید» / «امشب امتحان کنید و خبرش را بدهید».",
        "- No number, price, medical or result promise, name of a person, app or product that the owner did not write. No hashtag, emoji, Latin letters or quotation marks.",
        f'JSON: {{"lines": [{", ".join(chr(34) + "..." + chr(34) for _ in range(n))}]}}',
    ])


def _core(text: str) -> set[str]:
    """واژه‌های اصلیِ یک خط (بی حرفِ ربط و بی «همین حالا … کن»)؛ برای شناختنِ دو خطِ هم‌معنی."""
    from apps.common.fatext import normalize

    return {w for w in re.findall(r"[^\W_]+", normalize(text)) if w not in _WEAK}


def same_message(a: str, b: str) -> bool:
    """آیا دو خط یک حرف را می‌زنند؟ «شروع کن!» و «همین حالا شروع کنید» بله. ورودی: دو خط؛ خروجی: bool."""
    x, y = _core(a), _core(b)
    return bool(x and y) and len(x & y) >= max(1, 0.6 * min(len(x), len(y)))


def mixed_tone(lines: list[str]) -> bool:
    """«کن» و «کنید» در یک فیلم؟ ورودی: خط‌ها؛ خروجی: bool."""
    return any(_CASUAL.search(t) for t in lines) and any(_POLITE.search(t) for t in lines)


def clean(raw, request: str = "") -> list[str]:
    """خط‌های قابلِ استفاده از جوابِ مدل (غلط‌گیری‌شده، بی تکرار، بی عددِ من‌درآوردی). ورودی: فهرستِ خام و دستورِ مالک؛ خروجی: list[str]."""
    from apps.common import spelling
    from apps.common.fatext import en_digits, fa_text_digits, half_spaces
    from apps.content.caption_rules import claim_problem

    known = set(_DIGIT.findall(en_digits(request or "")))
    out: list[str] = []
    for row in raw if isinstance(raw, list) else []:
        text = re.sub(r"\s+", " ", str((row or {}).get("text") if isinstance(row, dict) else row or "")).strip(" «»\"'*•-–")
        text = spelling.fix(half_spaces(fa_text_digits(text))).rstrip(".،؛ ")
        if not 3 <= len(text.split()) <= 9 or len(text) > 60 or _LATIN.search(text) or "#" in text or re.search(r"[\U0001F300-\U0001FAFF☀-➿]", text):
            continue
        if set(_DIGIT.findall(en_digits(text))) - known or claim_problem(text, request) or any(same_message(text, x) for x in out):
            continue
        out.append(text)
    return out


def write(store, request: str, assets: list[dict], ctx, *, call, job=None) -> tuple[list[dict], str]:
    """خط‌های زمان‌دار برای فیلمِ بی‌گفتار: `([{text, start, end}], دلیلِ فارسی اگر نشد)`.

    زمان‌ها ثانیهٔ همان فیلم است (دستورِ «تدوینِ حرفه‌ای» چیزی از فیلمِ بی‌گفتار نمی‌بُرد)."""
    from .. import scenes

    video = next((a for a in assets if a.get("kind") == "video"), None)
    path = ctx.path_of(video["ref"]) if video else None
    if not path:
        return [], "فیلمی برای نوشتن پیدا نشد."
    total = float(video.get("duration") or 0)
    try:
        cuts = scenes.detect_cuts(path, 0.0, total).get("cuts") or []
    except Exception as exc:  # noqa: BLE001 — بی مرزِ نما هم می‌شود نوشت
        logger.info("shots of %s not found: %s", path, exc)
        cuts = []
    places = slots(cuts, total)
    pictures = [(p, still(path, (p[0] + p[1]) / 2)) for p in places]
    pictures = [(p, img) for p, img in pictures if img]
    if not pictures:
        return [], "عکسی از فیلم گرفته نشد."
    shop = " — ".join(x for x in (str(getattr(store, "name", "") or ""), str(getattr(store, "description", "") or "")) if x)

    def validate(parsed) -> tuple[bool, list[str]]:
        """همهٔ خط‌ها باید پس از پاک‌سازی بمانند؛ وگرنه مدل دوباره می‌نویسد."""
        lines = clean((parsed or {}).get("lines") if isinstance(parsed, dict) else None, request)
        if isinstance(parsed, dict):
            parsed["lines"] = lines
        if len(lines) < len(pictures):
            return False, [f"{len(pictures)} different usable lines are needed, got {len(lines)}"]
        return (False, ["use «کنید» in every line, not «کن»"]) if mixed_tone(lines) else (True, [])

    parsed, info = call(store, prompt=build_prompt(request, len(pictures), shop), prompt_id=PROMPT_ID, validate=validate, images=[img for _p, img in pictures],
                        vision=True, job=job)
    lines = clean((parsed or {}).get("lines"), request)
    if len(lines) < len(pictures):
        return [], info.get("error") or "متنِ مناسبی نوشته نشد."
    return [{"text": t, "start": p[0], "end": p[1]} for t, (p, _img) in zip(lines, pictures)], ""
