"""تدوینِ «فیلم‌برداری با راهنما» با موتورِ تبلیغِ کارگردان: برداشت‌های جلسه ⇐ پروژهٔ ادیتور ⇐ فیلمِ نهایی.

تا ۴٫۶۱ این صفحه تدوینگرِ جداگانهٔ خودش را داشت: از هر برداشت چند ثانیهٔ اول را برمی‌داشت، متن را در کادرِ سیاه می‌نوشت، میانِ همهٔ نماها
محو می‌گذاشت و صدای خودِ فیلم را دور می‌ریخت (حتی وقتی فروشنده جلوی دوربین حرف می‌زد). حالا همان موتوری کار می‌کند که تدوینِ خودکارِ
ادیتور دارد (`services.editing.director.adcut`):

* بهترین ثانیه‌های هر برداشت پیدا می‌شود (واضح، بی‌لرزش، پرنور)، نه ثانیه‌های اولش؛ اگر دست لرزیده باشد همان نما صاف می‌شود؛
* برش‌ها روی ضربِ آهنگ می‌افتد و قاب دنبالِ خودِ کالا می‌رود؛
* هر ویژگی روی همان نمایی نوشته می‌شود که در برنامه برایش آمده؛
* برداشتی که در آن حرف می‌زنند یک‌تکه و با صدای خودش می‌آید و موسیقی زیرش کم می‌شود؛
* فیلم روی خودِ کالا تمام می‌شود، با لوگو، نام، قیمت، دکمه و نشانیِ فروشگاه.

ورودیِ اصلی `make` است. هر خطایی بیرون می‌آید تا `render` با راهِ ساده‌ترِ خودش فیلم را بسازد: مشتری هیچ‌وقت بی‌فیلم نمی‌ماند.
"""
# ── نقشهٔ فایل (خودکار؛ با تغییرِ ساختار به‌روز کنید) ──
# اجزای اصلی: item_of، upright، brief_for، make
# وابسته به: shoot.media، shoot.poster، services.editing (director، export، timeline، sourcecolour)
# توسط: shoot.render
# آزمون‌ها: shoot.tests_cut
from __future__ import annotations

import logging
from pathlib import Path

from . import media, poster

logger = logging.getLogger(__name__)

#: گذارِ فرم ⇐ نامِ گذارِ ادیتور؛ "none" یعنی برشِ ساده روی ضرب
KINDS = {"fade": "crossfade", "dissolve": "dissolve", "slide": "slideleft", "zoom": "zoomin", "none": ""}
PLATFORM = {"9:16": "reels", "1:1": "square", "4:5": "feed"}
CARD_GUESS = 3.0            # جای کارتِ پایانی در طولِ درخواستی، ثانیه
VOICE_AT = 0.7
PHOTO = (".jpg", ".jpeg", ".png", ".webp", ".heic")


def item_of(ref: str, path: Path, title: str = "") -> dict:
    """مشخصاتِ یک فایل به همان شکلی که کارگردان از کتابخانه می‌گیرد: {ref, path, title, kind, duration, has_audio, width, height, fps}."""
    if path.suffix.lower() in PHOTO:
        from PIL import Image

        with Image.open(path) as im:
            w, h = im.size
        return {"ref": ref, "path": str(path), "title": title, "kind": "image", "duration": 0.0, "has_audio": False, "width": w, "height": h, "fps": 0.0}
    from apps.content import editor_project

    got = editor_project._probe(Path(path))
    return {"ref": ref, "path": str(path), "title": title, "kind": "video" if got.get("width") else "audio", "duration": float(got.get("duration") or 0),
            "has_audio": bool(got.get("has_audio")), "width": int(got.get("width") or 0), "height": int(got.get("height") or 0), "fps": float(got.get("fps") or 0)}


def upright(src: Path, out: Path) -> Path:
    """عکسِ گوشی را ایستاده (چرخشِ EXIF اعمال‌شده) و در اندازهٔ معقول می‌نویسد."""
    from PIL import Image, ImageOps

    with Image.open(src) as im:
        img = ImageOps.exif_transpose(im).convert("RGB")
    img.thumbnail((2400, 2400))
    img.save(out, "JPEG", quality=94)
    return out


def brief_for(session, *, aspect: str, texts: dict, headline: str, seconds: float, lines: list[dict], voice: dict | None, music_db, card_ref: str, logo: str, stabilize: bool = True) -> dict:
    """خواستهٔ کارگردان از روی فرم و برنامهٔ جلسه: همان کلیدهایی که `adcut.plan` می‌خواند."""
    ad = (session.plan or {}).get("ad") or {}
    rgb = poster.brand_color(session.store)
    return {"platform": PLATFORM.get(aspect, "reels"), "recipe": "product_showcase", "pace": "normal", "duration": seconds, "title": headline, "lines": lines, "points": [],
            "cta": texts.get("cta") or ad.get("cta") or "همین حالا سفارش بده", "name": headline, "price": texts.get("price", ad.get("price", "")) or "", "brand": session.store.name,
            "note": texts.get("contact", poster.contact_line(session.store)) or "", "accent": "" if rgb == poster.DEFAULT_BRAND else "#%02x%02x%02x" % rgb,
            "voice": voice or {}, "music_db": music_db, "steady": stabilize, "card_ref": card_ref, "logo": logo}


def make(session, shots: list[dict], out: Path, *, aspect: str, size: tuple[int, int], work: Path, texts: dict, headline: str, transition: str = "none", stabilize: bool = True,
         voice: tuple[Path, float] | None = None, music: tuple[Path, str] | None = None, music_db: float | None = None, logo=None, card: Path | None = None,
         progress=lambda f, m: None) -> dict:
    """فیلم را می‌سازد و گزارشش را برمی‌گرداند: {seconds, segments, notes, stabilized}.

    `shots` به ترتیبِ برنامه: [{"key", "path", "caption", "seconds", "take", "score"}]؛ فیلم یا عکس از روی پسوند. `voice` = (فایل، ثانیه)،
    `music` = (فایل، نام)، `logo` = عکسِ Pillow یا None، `card` = کارتِ پایانیِ آمادهٔ یک طرح (None ⇒ کارت روی خودِ فیلم)."""
    from apps.content import editor_project
    from services.editing import export, timeline as tl
    from services.editing.director import adcut, analyze, projectops as ops, recipes, runner
    from services.editing.director.ctx import store_ctx

    notes: list[str] = []
    files: dict[str, dict] = {}
    clips, stills = [], []
    for i, shot in enumerate(shots):
        ref, path = f"take:{i}", Path(shot["path"])
        if path.suffix.lower() in PHOTO:
            path = upright(path, work / f"photo{i:02d}.jpg")
        item = item_of(ref, path, shot.get("title") or "")
        files[ref] = item
        (clips if item["kind"] == "video" else stills).append(ref)
    if music:
        files["music:0"] = item_of("music:0", music[0], music[1])
    if voice:
        files["voice:0"] = item_of("voice:0", voice[0], "گوینده")
    if card is not None:
        files["card:0"] = item_of("card:0", card, "کارتِ پایانی")
    if logo is not None:
        mark = work / "logo.png"
        logo.convert("RGBA").save(mark)
        files["logo:0"] = item_of("logo:0", mark, "لوگو")

    progress(0.12, "پیدا کردنِ بهترین ثانیه‌های هر برداشت")
    ctx = store_ctx(session.store, asr=False, files=files)
    refs = [*clips, *stills]
    an = analyze.analyze([files[r] for r in [*refs, *(["music:0"] if music else [])]], ctx)
    wanted = sum(max(2.0, min(float(s.get("seconds") or 4), files[f"take:{i}"]["duration"] or 4)) for i, s in enumerate(shots) if f"take:{i}" in clips)
    seconds = wanted + adcut.STILL * len(stills) + CARD_GUESS
    lines = [{"text": s.get("caption") or "", "ref": f"take:{i}"} for i, s in enumerate(shots) if i]
    brief = brief_for(session, aspect=aspect, texts=texts, headline=headline, seconds=seconds, lines=lines, music_db=music_db, card_ref="card:0" if card is not None else "",
                      voice={"ref": "voice:0", "seconds": voice[1], "at": VOICE_AT} if voice else None, logo="logo:0" if logo is not None else "", stabilize=stabilize)
    laid: list[dict] = []
    kind = KINDS.get(transition, "")
    plan = adcut.plan({"brief": brief, "an": an, "assets": [files[r] for r in clips], "music": "music:0" if music else "", "pace": "normal",
                       "v": {"transition": kind, "every": True}}, recipes.step, chronological=True, stills=stills, laid=laid)
    if not plan:
        raise ValueError("از این برداشت‌ها نمایی درنیامد.")
    base = ops.new_project({"9:16": "reel", "1:1": "square", "4:5": "feed"}.get(aspect, "reel"))
    base["format"].update({"width": size[0], "height": size[1]})
    progress(0.35, "چیدنِ نماها، متن و صدا")
    project, results = runner.apply_steps(base, plan, ctx, platform=brief["platform"])
    for r in results:
        if not r["ok"] and not r["skipped"]:
            logger.info("shoot cut: step %s refused: %s", r["tool"], r["message"])
            notes.append(f"«{r['title']}» انجام نشد: {r['message']}")

    with editor_project.sources(session.store) as library:       # shapes, fonts and the rest of the editor's own material
        line = tl.from_project(project, lambda ref: files.get(ref) or library(ref))
        export.render(line, out, quality="final", progress=lambda f, *_a: progress(0.42 + 0.53 * float(f), "ساختنِ فیلم"), notes=notes)
    used = []
    for s in laid:
        shot = shots[int(s["ref"].split(":")[1])]
        used.append({"shot": shot.get("key"), "take": shot.get("take"), "start": s["start"], "seconds": round(s["seconds"], 2), "score": shot.get("score"),
                     **({"still": True} if s.get("still") else {}), **({"talk": True} if s.get("talk") else {})})
    return {"seconds": round(line.length, 2), "segments": used, "notes": notes, "stabilized": any(r["ok"] and r["tool"] == "steady" for r in results), "project": project}
