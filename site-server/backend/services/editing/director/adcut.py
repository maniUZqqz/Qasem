"""«برشِ تبلیغ»: از چند برداشتِ واقعیِ مشتری یک تبلیغِ کوتاه می‌سازد که چیدمانش کارِ تدوینگر است، نه پشتِ هم گذاشتنِ فیلم‌ها.
`shot_list` فهرستِ نماها را می‌نویسد و `plan` آن را به گام‌های کارگردان تبدیل می‌کند (همه‌اش در ادیتور قابلِ تغییر می‌ماند).

An advert out of REAL footage.  The picture is real, so nobody can say «a machine made this» — unless the cutting gives it away.
What an editor does by habit, written down:

* **the prettiest take opens** (`footage.beauty`, an absolute number) and a clearly worse take is left out when there are others;
* **every cut is on the beat**, in a rhythm (long, short, short, long…), and the lengths are decided BEFORE any clip is laid down, so the
  film is exactly as long as asked, never cut again afterwards;
* **a take comes back only as another framing**: first the whole picture, later a close view of its subject from another second.  With too
  little footage the shots get longer; the same shot never plays twice;
* **real slow motion** where the phone recorded 50-60 frames a second (every frame of it is real), on the long shots;
* **one bed of real sound** (the water, the street, the shop) runs under the whole film instead of a different noise at every cut;
* **words sit where the picture is calm**, two or three short lines, never over the subject;
* **the film ends on the product itself**, blurred and dimmed behind the name, the price and the button, not on a flat colour;
* **a shaky hand is steadied**, only in the shots where the shake was measured (`steady`), never on a tripod shot: it costs a little of the picture's edge;
* **somebody who talks is not cut**: such a take plays once, from the first word to the last, with its own sound, and the music goes down;
* **photographs** (when there are any) come after the film, each with a slow camera move, never in place of real footage.
"""
from __future__ import annotations

import numpy as np

from ..steady import WORTH
from . import footage
from .brief import PLATFORMS

CARD_BEATS = {"fast": 6, "normal": 6, "slow": 5}
#: how long each shot is, in beats; the pattern repeats until the film is full
RHYTHM = {"fast": (4, 2, 2, 4, 2, 2, 4, 3), "normal": (4, 4, 2, 2, 4, 4), "slow": (6, 5, 6, 5)}
BEAT = {"fast": 0.48, "normal": 0.56, "slow": 0.66}         # seconds, when there is no music to follow
MIN_SHOT, MAX_SHOT = 0.85, 4.6
MAX_BLOW_UP = 2.45           # a source pixel is never drawn bigger than this (soft picture)
CLOSER = 1.38                # how much nearer the second view of a take is
WEAK = 0.62                  # a take below this share of the best one is left out (when at least three others remain)
TALK_MOST = 14.0             # the longest a talking take may run, seconds
CARD_MOST = 10.0             # the longest an end card may be stretched for the narrator, seconds
STILL = 2.4                  # how long one photograph stays, seconds (rounded to the beat)


def beat_grid(row: dict | None, need: float, pace: str) -> dict:
    """{"beat": seconds, "start": second of the track to begin on, "music": bool}. The track starts ON a beat, at the liveliest passage
    that still leaves `need` seconds, so cut number k is simply k·beat."""
    pulse, hits = list((row or {}).get("grid") or []), list((row or {}).get("beats") or [])
    if len(pulse) < 8:
        return {"beat": BEAT.get(pace, 0.56), "start": 0.0, "music": False}
    total = float((row or {}).get("duration") or pulse[-1])
    lively = lambda s: sum(1 for b in hits if s <= b < s + min(need, 12.0)) - 0.04 * s            # noqa: E731 — more hits is better, later costs a little
    start = max([t for i, t in enumerate(pulse) if i % 4 == 0 and t + need <= total] or pulse[:1], key=lively)
    used = [t for t in pulse if start - 0.01 <= t <= start + need + 0.5]
    if len(used) < 6:
        used = pulse
    slope, first = np.polyfit(np.arange(len(used)), used, 1)      # the best straight line through the beats of THIS passage: no drift over the film
    beat = float(slope)
    while beat < 0.36:
        beat *= 2
    while beat > 0.95:
        beat /= 2
    return {"beat": round(beat, 4), "start": round(max(0.0, float(first)), 3), "music": True}


def lengths(target: float, beat: float, pace: str, most: int) -> list[float]:
    """طولِ نماها (ثانیه)، هر کدام مضربِ درستی از ضرب و جمعشان نزدیک‌ترین مضرب به `target`؛ حداکثر `most` نما."""
    total = max(4, int(round(target / beat)))
    unit = [max(1, k) for k in RHYTHM.get(pace, RHYTHM["normal"])]
    out: list[int] = []
    while sum(out) < total:
        out.append(unit[len(out) % len(unit)])
    out[-1] -= sum(out) - total
    if len(out) > 1 and out[-1] < 2:
        tail = out.pop()
        out[-1] += tail
    while len(out) > max(1, most):                             # not enough footage for this many views: join the two shortest neighbours
        i = min(range(len(out) - 1), key=lambda j: out[j] + out[j + 1])
        out[i:i + 2] = [out[i] + out[i + 1]]
    k = 0
    while k < len(out):                                        # one beat of a slow song can still be too quick to see
        if out[k] * beat < MIN_SHOT and len(out) > 1:
            j = k + 1 if k + 1 < len(out) else k - 1
            out[j] += out[k]
            out.pop(k)
            continue
        k += 1
    return [round(n * beat, 4) for n in out]


def closest(row: dict, out_w: int, out_h: int) -> float:
    """بیشترین نزدیک‌شدنی که این برداشت بی تار شدن می‌کشد (۱ = همان قابِ کامل)."""
    w, h = float(row.get("width") or 0), float(row.get("height") or 0)
    if not w or not h:
        return 1.0
    grown = max(out_w / w, out_h / h)                          # already enlarged this much just to fill the frame
    return max(1.0, min(1.7, MAX_BLOW_UP / max(0.2, grown)))


def talk_shot(row: dict, beat: float) -> dict | None:
    """نمایی که در آن کسی حرف می‌زند: از پیش از اولین کلمه تا بعد از آخرین کلمه، یک‌تکه و با صدای خودش. طولش تا ضربِ بعدیِ آهنگ کشیده می‌شود
    (اگر فیلم جا داشته باشد) تا برشِ بعدی باز روی ضرب بیفتد. حرفی نیست ⇒ None."""
    spans, dur = row.get("spans") or [], float(row.get("duration") or 0)
    if not spans:
        return None
    a = max(0.0, float(spans[0][0]) - 0.2)
    ends = [float(e) for _s, e in spans if float(e) - a <= TALK_MOST] or [a + TALK_MOST]      # too long: stop at the end of a sentence, not in a word
    z = min(dur, ends[-1] + 0.3)
    full = a + max(1, -(-(z - a) // beat)) * beat
    z = full if full <= dur else z
    look = footage.best_window(row.get("look") or [], z - a, dur, edge=0.0) or {}
    return {"start": round(a, 3), "end": round(z, 3), "seconds": round(z - a, 4), "speed": 1.0, "zoom": 1.0, "talk": True,
            "top": look.get("top", 0.0), "low": look.get("low", 0.0), "cy": look.get("cy", 0.5), "shake": look.get("shake", 0.0)}


def shot_list(an: dict, refs: list[str], target: float, *, pace: str = "normal", grid: dict | None = None, size: tuple[int, int] = (1080, 1920),
              chronological: bool = False) -> list[dict]:
    """[{"ref","start","end","seconds","speed","zoom","top","low"}] in play order; `seconds` = time on screen, `start/end` = seconds of the source.
    With `chronological` the takes keep the order of `refs`, and a take in which somebody talks is played whole (`talk_shot`)."""
    grid = grid or beat_grid(None, target, pace)
    if chronological:
        said = {r: talk_shot(an["by_ref"][r], grid["beat"]) for r in refs if (an["by_ref"].get(r) or {}).get("kind") == "video"}
        said = {r: {"ref": r, **s} for r, s in said.items() if s}
        if said:
            rest = [r for r in refs if r not in said]
            left = max(2.2 * len(rest), target - sum(s["seconds"] for s in said.values()))
            quiet = shot_list(an, rest, left, pace=pace, grid=grid, size=size, chronological=True) if rest else []
            return [s for r in refs for s in ([said[r]] if r in said else [q for q in quiet if q["ref"] == r])]
    rows = {r: an["by_ref"][r] for r in refs if (an["by_ref"].get(r) or {}).get("look") and an["by_ref"][r].get("kind") == "video"}
    if not rows:
        return []
    probe = {r: footage.best_window(row["look"], min(2.0, max(0.6, row["duration"] - 0.1)), row["duration"]) for r, row in rows.items()}
    ranked = sorted((r for r in rows if probe[r]), key=lambda r: -probe[r]["score"])
    top = probe[ranked[0]]["score"] if ranked else 0
    good = [r for r in ranked if probe[r]["score"] >= WEAK * top]
    usable = ranked if chronological else good if len(good) >= 3 else ranked[:3]
    views = {r: 1 + int(rows[r]["duration"] >= 3.2) + int(rows[r]["duration"] >= 14 and len(usable) < 4) for r in usable}
    plan = lengths(target, grid["beat"], pace, sum(views.values()))
    if chronological:
        order = [r for r in refs if r in usable]
        seq = [order[min(len(order) - 1, i * len(order) // len(plan))] for i in range(len(plan))]
    else:
        seq = []
    used: dict[str, list] = {r: [] for r in usable}
    shots: list[dict] = []
    for i, secs in enumerate(plan):
        best = None
        for r in ([seq[i]] if seq else usable):
            row, times = rows[r], len(used[r])
            if not seq and (times >= views[r] or (shots and shots[-1]["ref"] == r and len(usable) > 1)):
                continue
            slow = 0.5 if float(row.get("fps") or 0) >= 48 and secs >= 1.7 else 1.0
            for speed in dict.fromkeys((slow, 1.0)):
                got = footage.best_window(row["look"], secs * speed, row["duration"], taken=[(a, b) for a, b in used[r]])
                if got:
                    break
            if not got:
                continue
            worth = got["score"] - 0.16 * times - (0.05 * (len(usable) - 1 - usable.index(r)) if i == len(plan) - 1 else 0)
            if best is None or worth > best[0]:
                best = (worth, r, got, speed, times)
        if best is None:                                       # nothing unseen is long enough: let the previous shot run on, if its take has more
            if shots:
                prev, row = shots[-1], rows[shots[-1]["ref"]]
                if prev["end"] + secs * prev["speed"] <= row["duration"] + 0.02 and prev["seconds"] + secs <= MAX_SHOT * 1.5:
                    prev["end"] = round(prev["end"] + secs * prev["speed"], 3)
                    prev["seconds"] = round(prev["seconds"] + secs, 4)
                    used[prev["ref"]][-1] = (prev["start"], prev["end"])
            continue
        _w, r, got, speed, times = best
        used[r].append((got["s"], got["e"]))
        near = min(CLOSER, closest(rows[r], *size)) if times % 2 == 1 else 1.0
        shots.append({"ref": r, "start": got["s"], "end": got["e"], "seconds": secs, "speed": speed, "zoom": round(near, 3), "top": got["top"], "low": got["low"], "cy": got["cy"], "shake": got["shake"]})
    return shots


def still_shots(ctx: dict, refs: list[str], beat: float) -> list[dict]:
    """عکس‌ها به شکلِ نما: هر کدام حدودِ `STILL` ثانیه (مضربِ ضرب) با حرکتِ آرامِ دوربین."""
    secs = round(max(1, round(STILL / beat)) * beat, 4)
    return [{"ref": r, "start": 0.0, "end": secs, "seconds": secs, "speed": 1.0, "zoom": 1.0, "still": True, "top": 0.0, "low": 0.0, "cy": 0.5} for r in refs]


def words_y(shots: list[dict], safe: dict | None = None, tall: bool = True) -> float:
    """جای متن در کلِ فیلم (کسری از بلندیِ قاب). یک جا برای همهٔ خط‌ها، تا چشم دنبالش نگردد: بالای قاب، چون محصول روی زمین و میز می‌نشیند؛
    فقط اگر بالای بیشترِ نماها خیلی شلوغ‌تر از پایین باشد یا سوژه بالاست، پایین می‌آید. قابِ مربع و افقی (`tall=False`) بلندی ندارد: سرِ محصول همان‌جایی
    است که در قابِ ایستاده نوشته می‌نشیند، پس خط به لبه نزدیک‌تر می‌شود."""
    up, down = (0.21, 0.70) if tall else (0.13, 0.86)
    if safe:
        up, down = max(up, safe.get("top", 0) + 0.09), min(down, 1 - safe.get("bottom", 0) - 0.10)
    low_wins = sum(s["seconds"] for s in shots if s["cy"] < 0.30 or s["top"] > 1.8 * s["low"] + 0.08)
    return round(down if low_wins > 0.6 * sum(s["seconds"] for s in shots) else up, 3)


def bed(an: dict, refs: list[str]) -> str:
    """کدام برداشت صدای محیطِ یکدست و بلندترین طول را دارد (زیرِ همهٔ فیلم می‌نشیند)؛ «» یعنی هیچ‌کدام صدا ندارد یا در آن حرف می‌زنند."""
    rows = [(float(an["by_ref"][r].get("duration") or 0), r) for r in refs if an["by_ref"][r].get("has_audio") and not an["by_ref"][r].get("spans")]
    return max(rows)[1] if rows else ""


def plan(ctx: dict, step, *, chronological: bool = False, stills: list[str] | None = None, laid: list | None = None) -> list[dict]:
    """گام‌های کارگردان برای یک تبلیغ از فیلمِ واقعی؛ `[]` یعنی فیلمی نیست که سنجیده شده باشد (دستورِ معمولی اجرا می‌شود).
    `stills` = عکس‌هایی که بعد از فیلم‌ها می‌آیند. `laid` اگر داده شود فهرستِ نماها در آن نوشته می‌شود (برای گزارش).
    در `ctx["brief"]` این‌ها هم خوانده می‌شود: `lines` = [{"text","ref"}] خطی که باید روی همان برداشت بیاید؛ `voice` = {"ref","seconds","at"} گوینده
    (فیلم تا پایانِ حرفش ادامه پیدا می‌کند)؛ `music_db` = بلندیِ موسیقی؛ `logo`، `note`، `card_ref` برای کارتِ پایانی."""
    an, b, v = ctx["an"], ctx["brief"], ctx["v"]
    refs = [a["ref"] for a in ctx["assets"] if a.get("kind") == "video"]
    pace = ctx["pace"] if ctx["pace"] in RHYTHM else "normal"
    music = an["by_ref"].get(ctx["music"]) if ctx["music"] and b.get("music") is not False else None
    total = float(b["duration"])
    grid = beat_grid(music, total, pace)
    card = round(max(2.2, min(3.6, CARD_BEATS[pace] * grid["beat"])) / grid["beat"]) * grid["beat"]
    plat = PLATFORMS[b["platform"]]
    size = {"reel": (1080, 1920), "feed": (1080, 1350), "square": (1080, 1080), "wide": (1920, 1080)}.get(plat["preset"], (1080, 1920))
    photos = still_shots(ctx, list(stills or []), grid["beat"])
    shots = shot_list(an, refs, max(3.0, total - card - sum(s["seconds"] for s in photos)), pace=pace, grid=grid, size=size, chronological=chronological) + photos
    if not shots:
        return []
    voice = b.get("voice") or {}
    if voice.get("ref"):                                       # the film never ends before the narrator does
        card = min(CARD_MOST, max(card, float(voice.get("at") or 0) + float(voice.get("seconds") or 0) + 0.6 - sum(s["seconds"] for s in shots)))
    talking = any(s.get("talk") for s in shots)
    if laid is not None:
        laid[:] = shots
    from .. import safezones

    safe = safezones.margins(plat["zone"], plat["preset"])
    out = []
    for i, s in enumerate(shots):
        first = "بهترین ثانیه‌های هر برداشت، به ترتیبِ برنامه؛ نماها با ضربِ آهنگ عوض می‌شوند" if chronological else "زیباترین لحظهٔ فیلم‌ها اول آمد؛ نماها با ضربِ آهنگ عوض می‌شوند"
        why = "این‌جا حرف می‌زنند؛ یک‌تکه و با صدای خودش آمد" if s.get("talk") else first if i == 0 else "همان برداشت، این بار از نزدیک" if s["zoom"] > 1 else ""
        span = {"duration": s["seconds"]} if s.get("still") else {"start": s["start"], "end": s["end"]}
        out.append(step("add_clip", {"ref": s["ref"], "track": "main", "at": "end", **span, "id": f"n{i + 1}"}, why, f"add{i + 1}"))
        if s["speed"] != 1.0:
            out.append(step("set_speed", {"clip": f"n{i + 1}", "speed": s["speed"]}, "حرکتِ آهستهٔ واقعی (گوشی ۶۰ قاب در ثانیه گرفته)"))
    shaky = [i for i, s in enumerate(shots) if s.get("shake", 0) >= WORTH and b.get("steady") is not False]
    for i in shaky:
        out.append(step("steady", {"clip": f"n{i + 1}"}, "دستِ فیلم‌بردار می‌لرزید؛ در خروجی گرفته می‌شود" if i == shaky[0] else ""))
    aspect = {"reel": "9:16", "feed": "4:5", "square": "1:1", "wide": "16:9"}.get(plat["preset"], "9:16")
    for i, s in enumerate(shots):
        out.append(step("reframe", {"clip": f"n{i + 1}", "aspect": aspect, "follow": "auto", "zoom": s["zoom"]}, "قاب روی خودِ سوژه" if i == 0 else ""))
    for i, s in enumerate(shots):                              # a breath of camera move: in, then out; the eye reads it as a hand, not as an effect
        grow = 1.0 + (0.085 if s.get("still") else 0.03 if s.get("talk") else min(0.07, 0.022 * s["seconds"]))
        a, z = (1.0, grow) if i % 2 == 0 else (grow, 1.0)
        out.append(step("zoom", {"clip": f"n{i + 1}", "from_scale": round(a, 3), "to_scale": round(z, 3), "easing": "linear"}, "حرکتِ خیلی آرامِ دوربین" if i == 0 else ""))
    out.append(step("auto_look", {"clip": "all"}, "نور و رنگِ هر نما از روی اندازه‌گیری درست شد"))
    if b.get("look"):
        out.append(step("color_look", {"clip": "all", "look": b["look"], "amount": 45}, "حال‌وهوای رنگیِ یکدست"))
    if v["transition"] == "crossfade" or (v["transition"] and v.get("every")):
        out.append(step("transition", {"clip": "all", "kind": v["transition"], "duration": 0.3}, "گذارِ نرم میانِ نماها" if v["transition"] == "crossfade" else "همان گذاری که خواستی، میانِ همهٔ نماها"))
    elif v["transition"] and len(shots) >= 3:
        out.append(step("transition", {"clip": "n2", "kind": v["transition"], "duration": 0.3}, "یک گذارِ پرانرژی بعد از شروع؛ بقیه برشِ ساده روی ضرب"))
    out += _words(b, shots, safe, step, tall=size[1] > 1.1 * size[0])
    best = next((s for s in shots if not s.get("talk")), shots[0])
    if b.get("card_ref"):
        out.append(step("add_clip", {"ref": b["card_ref"], "track": "main", "at": "end", "duration": round(card, 3), "id": "card"}, "کارتِ پایانی با طرحی که انتخاب شد"))
    else:
        out.append(step("end_card", {"text": b["cta"], "text2": b.get("note") or "", "duration": round(card, 3), "style": "footage", "ref": best["ref"], "start": best["start"], "name": b.get("name") or "",
                                     "price": b.get("price") or (f"{b['discount']}٪ تخفیف" if b.get("discount") else ""), "brand": b.get("brand") or "", "logo": b.get("logo") or "",
                                     "accent": b.get("accent") or "#ffd400"}, "پایان روی خودِ محصول، با دعوت به خرید"))
    spoken = bool(voice.get("ref")) or talking
    room = bed(an, refs)
    if room:
        keep = " ".join(f"n{i + 1}" for i, s in enumerate(shots) if s.get("talk"))
        out.append(step("ambience", {"ref": room, "volume_db": -26 if spoken else -21 if ctx["music"] else -9, "keep": keep}, "صدای واقعیِ همان‌جا، یکدست زیرِ همهٔ فیلم"))
    if voice.get("ref"):
        out.append(step("add_voiceover", {"ref": voice["ref"], "at": float(voice.get("at") or 0)}, "گوینده"))
    if music is not None:
        out.append(step("add_music", {"ref": ctx["music"], "volume_db": b.get("music_db") or (-18 if spoken else -9), "duck": spoken, "fade_out": 1.4, "start": grid["start"] if grid["music"] else 0}, "موسیقی از پرشورترین جای آهنگ شروع می‌شود"))
    out.append(step("auto_mix", {}, "بلندیِ صداها متعادل شد"))
    out.append(step("set_loudness", {"on": True, "target": -14, "tp": -1}, "بلندیِ نهایی برای اینستاگرام/تیک‌تاک"))
    return out


def _words(b: dict, shots: list[dict], safe: dict, step, tall: bool = True) -> list[dict]:
    """تیترِ شروع و خط‌های کوتاهِ وسط: هر خط با شروعِ یک نما می‌آید و دست‌کم ۱٫۵ ثانیه می‌ماند."""
    starts, t, y = [], 0.0, words_y(shots, safe, tall)
    for s in shots:
        starts.append(t)
        t += s["seconds"]
    out, busy = [], 0.0
    title = str(b.get("title") or "").strip()
    if title:
        end = next((x for x in starts[1:] + [t] if x >= 2.0), t)
        busy = min(end, 3.4)
        params = {"text": title, "at": 0.12, "duration": round(busy - 0.2, 2), "template": "ad_hook", "y": y}
        if b.get("subtitle"):
            params["text2"] = b["subtitle"]
        out.append(step("add_title", params, "تیتر روی ثانیه‌های اول، جایی که تصویر آرام است"))
    if b.get("lines"):
        return out + _pinned(b["lines"], shots, starts, busy, y, step)
    lines = [str(x).strip() for x in (b.get("points") or []) if str(x).strip()][:4]
    slots = [i for i, s in enumerate(starts) if s >= busy - 0.01]
    room = t - busy
    if not lines or not slots or room < 1.6:
        return out
    # every line begins on a cut and stays until the next one begins; when there are fewer cuts than lines, the last lines are left out (none is rushed)
    count = min(len(lines), max(1, int(room / 1.5)))
    marks: list[int] = []
    for k in range(count):
        want = busy + k * room / count
        free = [j for j in slots if not marks or starts[j] >= starts[marks[-1]] + 1.3]
        if free:
            marks.append(min(free, key=lambda j: abs(starts[j] - want)))
    marks = [j for j in marks if t - starts[j] >= 1.2]
    for k, j in enumerate(marks):
        until = starts[marks[k + 1]] if k + 1 < len(marks) else t
        out.append(step("add_title", {"text": lines[k], "at": round(starts[j] + 0.08, 2), "duration": round(until - starts[j] - 0.16, 2), "template": "ad_line", "y": y},
                        "ویژگیِ واقعیِ محصول، یکی‌یکی" if k == 0 else ""))
    return out


def _pinned(lines: list[dict], shots: list[dict], starts: list[float], busy: float, y: float, step) -> list[dict]:
    """خط‌هایی که هر کدام مالِ یک برداشت است («دستهٔ چوبی» وقتی دسته دیده می‌شود): با شروعِ همان برداشت می‌آید و تا پایانش می‌ماند.
    برداشتی که زیرِ تیترِ شروع پنهان مانده یا کمتر از ۱٫۲ ثانیه جا دارد، خطش نوشته نمی‌شود."""
    out: list[dict] = []
    for line in lines:
        text = str(line.get("text") or "").strip()
        mine = [i for i, s in enumerate(shots) if s["ref"] == line.get("ref")]
        if not text or not mine:
            continue
        begin = max(starts[mine[0]], busy)
        end = starts[mine[-1]] + shots[mine[-1]]["seconds"]
        if end - begin < 1.2:
            continue
        out.append(step("add_title", {"text": text, "at": round(begin + 0.08, 2), "duration": round(min(end - begin, 5.0) - 0.16, 2), "template": "ad_line", "y": y},
                        "هر ویژگی روی نمایی که همان را نشان می‌دهد" if not out else ""))
    return out
