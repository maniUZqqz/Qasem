"""نگهبانِ هم‌خوانی: هر محتوای تازه را با هویتِ کانال می‌سنجد و سه امتیاز می‌دهد — انحرافِ موضوع، انحرافِ سبک، انحرافِ لحن —
به‌همراهِ هشدارِ فارسی و (برای هر هشدارِ قابلِ‌اصلاح) یک «اصلاحِ یک‌کلیکی» (`check`، `Subject`، `score_recent`).

The guard is deliberately **not a model**: it is a transparent rule set the owner can read and argue with.

* **topic**   — do the words of the text belong to the channel's vocabulary (niche topic, allowed topics, keywords, pillar
  keywords, store/product names)? Forbidden topics and «هرگز نکن» words are hard violations.
* **style**   — the caption policy of the identity: length band, emoji ceiling, hashtag range, the branded hashtag, the call to
  action, and (when a visual is given) the distance of the colours used from the brand palette.
* **tone**    — the item's voice tone against the identity's tone (distance in the same six-axis space the voice layer uses, so
  «گرم» and «قصه‌گو» are neighbours while «جدی» and «هیجان‌زده» are far apart) plus the written register
  (formal / friendly / casual) and shouting («!!!») for calm tones.

Each axis is 0-100; the overall score is 0.45·topic + 0.30·style + 0.25·tone. ≥ 80 ok, ≥ 62 warn, below that drift; a broken
«هرگز نکن» rule is never better than «drift». An axis with nothing to judge (no vocabulary, no text) scores 100 and says so —
the guard never invents a problem.
"""
from __future__ import annotations

import hashlib
import math
from dataclasses import dataclass, field

from . import textutil

WEIGHTS = {"topic": 0.45, "style": 0.30, "tone": 0.25}
OK_AT, WARN_AT = 80, 62
#: قالب‌هایی که کپشن/متنِ شبکهٔ اجتماعی دارند (قاعده‌های هشتگ/شکلک/طول فقط برای آن‌هاست)
CAPTION_KINDS = {"post", "carousel", "story", "reel", "line_post", "line_reel", "caption", "profile", "line_poster"}
#: قالب‌هایی که «بازنویسی در حوزهٔ کانال» (اصلاحِ یک‌کلیکیِ انحرافِ موضوع) برایشان هست: همان قالب‌هایی که پولیشِ هوش مصنوعیِ برنامه
#: بازنویسی‌شان می‌کند (`apps.mktplan.runner._POLISHABLE`) به‌اضافهٔ کپشن
REFOCUS_KINDS = {"post", "carousel", "story", "reel", "profile", "email", "sms", "dm", "line_post", "caption"}
#: قالب‌هایی که صدا دارند (لحن برایشان معنا دارد)
VOICE_KINDS = {"voiceover", "reel", "line_reel", "story", "motion", "video_edit", "up3d"}


@dataclass
class Subject:
    """آنچه سنجیده می‌شود: نوعِ محتوا، متن (کپشن/متنِ گوینده)، هشتگ‌های جدا، لحنِ صدا، ستون، رنگ‌ها و مدت."""

    kind: str = "post"
    text: str = ""
    hashtags: list[str] | None = None
    tone: str = ""
    pillar: str = ""
    colors: list[str] = field(default_factory=list)
    duration_s: float | None = None
    extra_vocab: set[str] = field(default_factory=set)

    def fingerprint(self, version: int) -> str:
        """اثرِ کوتاه از همهٔ ورودی‌ها و نسخهٔ هویت (برای ننوشتنِ دوبارهٔ همان نتیجه)."""
        raw = "|".join([str(version), self.kind, self.text, ",".join(self.hashtags or []), self.tone, self.pillar, ",".join(self.colors)])
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:12]


def _warn(code: str, axis: str, severity: str, text: str, fix: dict | None = None) -> dict:
    """یک هشدار: کد، محور، شدت (low|mid|high)، متنِ فارسی و (اختیاری) اصلاحِ یک‌کلیکی {action, label, params}.

    رقم‌های متن و برچسبِ اصلاح برای نمایش فارسی می‌شوند (`textutil.fa_text`)؛ `params` دست نمی‌خورد.
    """
    if fix and fix.get("label"):
        fix = {**fix, "label": textutil.fa_text(fix["label"])}
    return {"code": code, "axis": axis, "severity": severity, "text": textutil.fa_text(text), "fix": fix}


def _hex_rgb(value: str):
    """رنگِ هگز را به سه‌تاییِ عددی تبدیل می‌کند.

    ورودی: رشتهٔ «#RRGGBB» (با یا بی #). خروجی: (r, g, b) هر کدام ۰..۲۵۵. رشتهٔ بد ⇒ ValueError/IndexError
    (فراخوان‌کننده آن رنگ را نادیده می‌گیرد). اثرِ جانبی ندارد.
    """
    v = value.lstrip("#")
    return int(v[0:2], 16), int(v[2:4], 16), int(v[4:6], 16)


def tone_distance(a: str, b: str) -> float:
    """فاصلهٔ دو لحن در فضای شش‌محوریِ لایهٔ صدا (۰ = یکی؛ ≈۰٫۵ همسایه؛ >۰٫۷ دور)."""
    from services.audio import tone as tone_mod

    ta, tb = tone_mod.TONES.get(a), tone_mod.TONES.get(b)
    if ta is None or tb is None:
        return 0.0
    x, y = ta.axes, tb.axes
    parts = [((x.rate - y.rate) / 20.0) ** 2, ((x.pitch - y.pitch) / 3.0) ** 2, ((x.bright - y.bright) / 5.0) ** 2, ((x.variation - y.variation) / 0.5) ** 2]
    return math.sqrt(sum(parts) / len(parts))


# ---------------------------------------------------------------------------------------------- topic


def _topic(ctx, s: Subject, body: str, tags: list[str] | None = None) -> tuple[float, list[dict], dict]:
    """امتیازِ موضوع ⇒ (۰..۱۰۰، هشدارها، جزئیات: واژه‌های هم‌خوان، ستون).

    واژه‌های هشتگ‌ها (`tags`، «_» ⇒ فاصله) هم جزوِ متن شمرده می‌شوند: هشتگِ بی‌ربط متنِ کوتاه را از «کم‌داده» بیرون می‌آورد و هشتگِ
    هم‌حوزه به هم‌خوانی کمک می‌کند (۱۲/۲۰). متنِ بی‌هیچ واژهٔ حوزه: ≥۸ واژه ⇒ ۳۵، کوتاه‌تر ⇒ ۴۵ (پیش‌تر ۶۰ بود و متنِ کوتاهِ بی‌ربط
    با شکلک/هشتگِ زیاد از نگهبان رد می‌شد). هشدارِ topic_off برای قالب‌های `REFOCUS_KINDS` اصلاحِ یک‌کلیکیِ «بازنویسی در حوزهٔ کانال» دارد.
    """
    warns: list[dict] = []
    toks = textutil.tokens(body) + [t for tag in (tags or []) for t in textutil.tokens(str(tag).replace("_", " "))]
    vocab = ctx.vocab() | set(s.extra_vocab)
    detail = {"matched": [], "pillar": ""}
    score = 100.0
    pillar = ctx.pillar_for_text(body) if body else None
    if pillar:
        detail["pillar"] = pillar["key"]
    if vocab and len(toks) >= 4:
        hits = textutil.overlap(toks, vocab)
        detail["matched"] = hits[:8]
        if len(hits) == 0:
            score = 35.0 if len(toks) >= 8 else 45.0
            fix = ({"action": "refocus_niche", "label": "بازنویسی در حوزهٔ کانال (با هوش مصنوعی)", "params": {"needs": "item"}}
                   if s.kind in REFOCUS_KINDS else None)
            warns.append(_warn("topic_off", "topic", "high" if len(toks) >= 6 else "mid",
                               "این متن هیچ واژه‌ای از حوزهٔ کانال ندارد؛ به نظر می‌رسد از موضوعِ کانال بیرون رفته است.", fix))
        elif len(hits) == 1:
            score = 78.0
    bad = [t for t in toks if textutil.matches(t, ctx.excluded())] if ctx.excluded() else []
    if bad:
        score -= min(60.0, 35.0 * len(set(bad)))
        words = sorted(set(bad))
        warns.append(_warn("topic_excluded", "topic", "high", f"موضوعِ ممنوعِ کانال در متن آمده: {'، '.join(words)}.",
                           {"action": "remove_words", "label": "حذفِ این واژه‌ها از متن", "params": {"words": words}}))
    all_toks = textutil.words(body)
    for word, rule in ctx.never_words():
        if textutil.phrase_in(word, all_toks):                 # ۱۲/۲۰: واژهٔ کامل/صرفی، نه زیررشته (جنگ ≠ جنگل)
            score -= 40.0
            warns.append(_warn("never_rule", "topic", "high", f"قاعدهٔ «هرگز نکن» شکسته شده: «{rule}».",
                               {"action": "remove_words", "label": "حذفِ جمله‌ای که این را دارد", "params": {"words": [word], "sentence": True}}))
            break
    return max(0.0, min(100.0, score)), warns, detail


# ---------------------------------------------------------------------------------------------- style


def _style(ctx, s: Subject, body: str, tags: list[str]) -> tuple[float, list[dict]]:
    """امتیازِ سبک ⇒ (۰..۱۰۰، هشدارها) بر پایهٔ سیاستِ کپشن و رنگ‌ها."""
    warns: list[dict] = []
    score = 100.0
    pol = ctx.caption_policy()
    caption_like = s.kind in CAPTION_KINDS and bool(body.strip())
    if caption_like:
        n = len(body)
        if n > pol["max_chars"]:
            over = (n - pol["max_chars"]) / max(1, pol["max_chars"])
            score -= min(30.0, 15.0 + 40.0 * over)
            warns.append(_warn("too_long", "style", "mid", f"کپشن {n} نویسه است و از سقفِ سبکِ کانال ({pol['max_chars']}) بلندتر است.",
                               {"action": "shorten", "label": "کوتاه‌کردن در مرزِ جمله", "params": {"max_chars": pol["max_chars"]}}))
        elif n < pol["min_chars"] and s.kind in ("post", "carousel", "line_post"):
            score -= 8.0
            warns.append(_warn("too_short", "style", "low", f"کپشن {n} نویسه است و کوتاه‌تر از سبکِ کانال ({pol['length_label']}، دست‌کم {pol['min_chars']}) است.", None))
        emo = textutil.count_emoji(body)
        if emo > pol["emoji_max"]:
            score -= min(30.0, 8.0 * (emo - pol["emoji_max"]) + (10 if pol["emoji_max"] == 0 else 0))
            warns.append(_warn("emoji_over", "style", "mid", f"{emo} شکلک دارد؛ سیاستِ کانال حداکثر {pol['emoji_max']} است.",
                               {"action": "trim_emoji", "label": "حذفِ شکلک‌های اضافه", "params": {"keep": pol["emoji_max"]}}))
        if s.kind in ("post", "carousel", "line_post", "reel", "line_reel", "caption"):
            have = len(tags)
            if have > pol["hashtag_max"]:
                score -= min(25.0, 6.0 * (have - pol["hashtag_max"]) + 8)
                warns.append(_warn("hashtag_over", "style", "mid", f"{have} هشتگ دارد؛ سیاستِ کانال حداکثر {pol['hashtag_max']} است.",
                                   {"action": "trim_hashtags", "label": f"نگه‌داشتنِ {pol['hashtag_max']} هشتگِ اول", "params": {"max": pol["hashtag_max"]}}))
            elif have < pol["hashtag_min"]:
                score -= 12.0
                warns.append(_warn("hashtag_under", "style", "low", f"{have} هشتگ دارد؛ سیاستِ کانال دست‌کم {pol['hashtag_min']} است.",
                                   {"action": "add_hashtags", "label": "افزودنِ هشتگ از واژه‌های کلیدیِ کانال", "params": {"min": pol["hashtag_min"], "max": pol["hashtag_max"]}}))
            branded = pol["branded_hashtag"]
            if branded and branded.lower() not in [t.lower() for t in tags]:
                score -= 8.0
                warns.append(_warn("branded_missing", "style", "low", f"هشتگِ برند (#{branded}) در کپشن نیست.",
                                   {"action": "add_branded", "label": f"افزودنِ #{branded}", "params": {"tag": branded}}))
        if pol["cta"] and s.kind in ("post", "carousel", "line_post", "reel", "line_reel"):
            cta_tokens = textutil.tokens(pol["cta"])
            if cta_tokens and not textutil.overlap(textutil.tokens(body), set(cta_tokens)):
                score -= 6.0
                warns.append(_warn("cta_missing", "style", "low", "فراخوانِ پیش‌فرضِ کانال در پایانِ متن نیست.",
                                   {"action": "append_cta", "label": "افزودنِ فراخوانِ کانال", "params": {"cta": pol["cta"]}}))
    palette = ctx.data["visual"]["colors"]
    if s.colors and palette:
        pal = [_hex_rgb(c) for c in palette]
        worst = 0.0
        for c in s.colors:
            try:
                r = _hex_rgb(c)
            except (ValueError, IndexError):
                continue
            worst = max(worst, min(math.dist(r, p) for p in pal))
        if worst > 120:
            score -= 12.0
            warns.append(_warn("color_off", "style", "mid", "رنگ‌های این تصویر از پالتِ برند فاصله دارد.", None))
    return max(0.0, min(100.0, score)), warns


# ---------------------------------------------------------------------------------------------- tone

_CALM = {"calm_assured", "serious_formal", "empathetic_sad", "warm_friendly"}


def _tone(ctx, s: Subject, body: str) -> tuple[float, list[dict]]:
    """امتیازِ لحن ⇒ (۰..۱۰۰، هشدارها): فاصلهٔ لحنِ صدا از لحنِ هویت + سطحِ زبان + داد زدن."""
    warns: list[dict] = []
    score = 100.0
    target = ctx.data["voice"]["tone"]
    allowed = {target} | {p["tone"] for p in ctx.pillars if p.get("tone")}
    if s.tone and target:
        dist = min(tone_distance(s.tone, t) for t in allowed if t)
        if dist > 0.3:
            score -= min(55.0, (dist - 0.3) / 0.6 * 55.0)
        if dist > 0.55:
            from services.audio import tone as tone_mod

            tl = tone_mod.TONES[s.tone].label if s.tone in tone_mod.TONES else s.tone
            wl = tone_mod.TONES[target].label if target in tone_mod.TONES else target
            warns.append(_warn("tone_far", "tone", "high" if dist > 0.8 else "mid", f"لحنِ صدا «{tl}» است ولی لحنِ کانال «{wl}» است.",
                               {"action": "set_tone", "label": f"تغییرِ لحنِ این کار به «{wl}»", "params": {"tone": target, "intensity": ctx.data["voice"]["intensity"]}}))
    if body.strip():
        reg = textutil.register(body)
        form = ctx.data["voice"]["formality"]
        if form == "formal" and reg["colloquial"] >= 2:
            score -= 20.0
            warns.append(_warn("register_casual", "tone", "mid", "متن محاوره‌ای است ولی لحنِ کانال رسمی است.", None))
        elif form == "casual" and reg["formal"] >= 2:
            score -= 15.0
            warns.append(_warn("register_formal", "tone", "low", "متن رسمی و اداری است ولی لحنِ کانال خودمانی است.", None))
        elif form == "friendly" and (reg["colloquial"] >= 4 or reg["formal"] >= 3):
            score -= 10.0
            warns.append(_warn("register_off", "tone", "low", "سطحِ زبانِ متن از لحنِ دوستانهٔ کانال دور است.", None))
        if (s.tone in _CALM or target in _CALM) and reg["exclaim_per_100"] > 4.0 and reg["words"] >= 12:
            score -= 15.0
            warns.append(_warn("shouting", "tone", "low", "علامتِ تعجبِ زیادی دارد؛ با لحنِ آرامِ کانال نمی‌خواند.", {"action": "soften_exclaims", "label": "کم‌کردنِ علامت‌های تعجب", "params": {}}))
    return max(0.0, min(100.0, score)), warns


# ---------------------------------------------------------------------------------------------- entry


def check(ctx, s: Subject) -> dict:
    """محتوا را با هویت می‌سنجد ⇒ {score، topic، style، tone، verdict، warnings، pillar، matched، version، fp}.

    `verdict`: ok | warn | drift. ctx = `IdentityContext`. هرگز خطا نمی‌دهد (ورودیِ خالی ⇒ همه ۱۰۰).
    """
    text = str(s.text or "")
    tags = list(s.hashtags) if s.hashtags is not None else textutil.hashtags_in(text)
    body = textutil.body_without_hashtags(text)
    topic, w1, detail = _topic(ctx, s, body, tags)
    style, w2 = _style(ctx, s, body, tags)
    tone, w3 = _tone(ctx, s, body)
    warnings = sorted(w1 + w2 + w3, key=lambda w: {"high": 0, "mid": 1, "low": 2}[w["severity"]])
    score = WEIGHTS["topic"] * topic + WEIGHTS["style"] * style + WEIGHTS["tone"] * tone
    verdict = "ok" if score >= OK_AT else "warn" if score >= WARN_AT else "drift"
    if any(w["code"] in ("never_rule", "topic_excluded") for w in warnings) and verdict == "ok":
        verdict = "warn"
    if any(w["code"] == "never_rule" for w in warnings):
        verdict = "drift"
    return {"score": round(score, 1), "topic": round(topic, 1), "style": round(style, 1), "tone": round(tone, 1), "verdict": verdict,
            "warnings": warnings, "pillar": detail["pillar"], "matched": detail["matched"], "version": ctx.version, "fp": s.fingerprint(ctx.version)}


# ---------------------------------------------------------------------------------------------- subjects


def subject_from_item(item) -> Subject:
    """`PlanItem` ⇒ `Subject` (متنِ پیش‌نویس، لحنِ ثبت‌شده در meta، ستون)."""
    meta = item.meta or {}
    tone_meta = meta.get("tone") if isinstance(meta.get("tone"), dict) else {}
    return Subject(kind=item.kind, text=item.draft or "", tone=str(tone_meta.get("tone") or ""), pillar=str(meta.get("pillar") or ""))


def subject_from_caption(caption, kind: str = "post") -> Subject:
    """`Caption` (کپشنِ تولیدشده) ⇒ `Subject`: بلندترین متنِ موجود + فراخوان + هشتگ‌ها."""
    text = caption.medium_text or caption.long_text or caption.short_text or ""
    if caption.cta and caption.cta not in text:
        text = f"{text}\n{caption.cta}"
    tags = [str(t).lstrip("#") for t in (caption.hashtags or []) if str(t).strip()]
    return Subject(kind=kind, text=text, hashtags=tags)


def store_vocab(store) -> set[str]:
    """واژه‌های محصول‌های فروشگاه (نام، برند، برچسب) برای جلوگیری از «بیرونِ حوزه» دیدنِ متنِ دربارهٔ خودِ کالاها؛ خطا ⇒ خالی."""
    out: set[str] = set()
    try:
        for row in store.products.values_list("name", "brand")[:120]:
            for part in row:
                out.update(textutil.tokens(part or ""))
    except Exception:  # noqa: BLE001 — فروشگاهِ بی‌محصول یا آزمونِ بی‌دیتابیس
        pass
    return out


def score_recent(store, ctx, n: int = 20) -> dict:
    """امتیازِ هم‌خوانیِ کانال روی N محتوای اخیرِ تأییدشده/منتشرشده ⇒ {n، score، axes، trend، pillar_balance، top_warnings، rows}.

    منبع: کارهای برنامهٔ بازاریابی با تصمیمِ «تأیید/انجام» و کپشنِ کمپین‌های تأییدشده/منتشرشده؛ هیچ‌چیز نوشته نمی‌شود.
    trend = میانگینِ نیمهٔ تازه‌تر منهای نیمهٔ قدیمی‌تر (مثبت یعنی بهتر شده). بدونِ محتوا ⇒ n=0 و score=None.
    """
    rows: list[tuple] = []
    extra = store_vocab(store)
    try:
        from apps.mktplan.models import PlanItem

        qs = PlanItem.objects.filter(plan__store=store, decision__in=("approved", "done")).exclude(draft="").order_by("-updated_at")[:n]
        for it in qs:
            subj = subject_from_item(it)
            subj.extra_vocab = extra
            rows.append((it.updated_at, f"plan:{it.pk}", it.title[:80], subj))
    except Exception:  # noqa: BLE001
        pass
    try:
        from apps.campaigns.models import Campaign

        for c in Campaign.objects.filter(store=store, approval_state__in=("APPROVED", "PUBLISHED")).select_related("caption").order_by("-updated_at")[:n]:
            if c.caption_id:
                subj = subject_from_caption(c.caption)
                subj.extra_vocab = extra
                rows.append((c.updated_at, f"campaign:{c.pk}", c.name[:80], subj))
    except Exception:  # noqa: BLE001
        pass
    rows.sort(key=lambda r: r[0], reverse=True)
    rows = rows[:n]
    if not rows:
        return {"n": 0, "score": None, "axes": {}, "trend": None, "pillar_balance": [], "top_warnings": [], "rows": []}
    results = [(key, title, check(ctx, subj)) for _t, key, title, subj in rows]
    avg = lambda f: round(sum(f(r) for _k, _t, r in results) / len(results), 1)  # noqa: E731
    half = len(results) // 2
    trend = None
    if half >= 2:
        newer, older = results[:half], results[-half:]
        trend = round(sum(r["score"] for _k, _t, r in newer) / len(newer) - sum(r["score"] for _k, _t, r in older) / len(older), 1)
    counts: dict[str, int] = {}
    for _k, _t, r in results:
        counts[r["pillar"] or ""] = counts.get(r["pillar"] or "", 0) + 1
    targets = ctx.pillar_targets()
    balance = [{"key": p["key"], "label": p["label"], "target": round(targets.get(p["key"], 0), 1),
                "actual": round(100.0 * counts.get(p["key"], 0) / len(results), 1)} for p in ctx.pillars]
    seen: dict[str, dict] = {}
    for _k, _t, r in results:
        for w in r["warnings"]:
            row = seen.setdefault(w["code"], {"code": w["code"], "axis": w["axis"], "text": w["text"], "count": 0})
            row["count"] += 1
    return {"n": len(results), "score": avg(lambda r: r["score"]),
            "axes": {"topic": avg(lambda r: r["topic"]), "style": avg(lambda r: r["style"]), "tone": avg(lambda r: r["tone"])},
            "trend": trend, "pillar_balance": balance, "top_warnings": sorted(seen.values(), key=lambda w: -w["count"])[:5],
            "rows": [{"key": k, "title": t, "score": r["score"], "verdict": r["verdict"], "pillar": r["pillar"]} for k, t, r in results]}
