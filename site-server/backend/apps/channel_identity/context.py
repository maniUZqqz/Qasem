"""`IdentityContext`: نمای فقط‌خواندنیِ هویتِ فعال برای مولدها (پرامپتِ متنی، سیاستِ کپشن و هشتگ، سبکِ تصویر، لحنِ صدا،
ستونِ محتوایی و فهرستِ «هرگز نکن»).

Every generator (plans, ideas, captions, scripts, images/posters, reels, voice, hashtags) reads the identity through this one
object, so «what the channel is» has exactly one definition. Methods are pure and cheap; nothing here writes.
"""
from __future__ import annotations

from . import schema, textutil


class IdentityContext:
    """نمای هویتِ فعال: `data` همان پروفایلِ استاندارد است و `version` شمارهٔ نسخه."""

    def __init__(self, data: dict, version: int = 0, store=None):
        """دادهٔ استانداردِ هویت، شمارهٔ نسخه و (اختیاری) فروشگاه."""
        self.data = data
        self.version = version
        self.store = store

    # ------------------------------------------------------------ simple reads
    @property
    def goal(self) -> str:
        """کلیدِ هدفِ اصلی (خالی اگر ثبت نشده)."""
        return self.data["goal"]["primary"]

    @property
    def goal_label(self) -> str:
        """برچسبِ فارسیِ هدفِ اصلی."""
        return schema.GOALS.get(self.goal, "")

    @property
    def pillars(self) -> list[dict]:
        """ستون‌های محتوا (فهرستِ dict: key، label، share، keywords، tone، kinds)."""
        return self.data["pillars"]

    def vocab(self) -> set[str]:
        """واژگانِ حوزهٔ کانال (موضوع، مجازها، واژه‌های کلیدی، کلیدواژهٔ ستون‌ها، نامِ فروشگاه) به‌صورتِ واژه‌های یکسان‌شده."""
        n = self.data["niche"]
        words = [n["topic"], n["summary"], *n["include"], *n["keywords"]]
        for p in self.pillars:
            words += [p["label"], *p["keywords"]]
        words += self.data["audience"]["interests"]
        if self.store is not None:
            words += [getattr(self.store, "name", ""), getattr(self.store, "brand_name_fa", ""), getattr(self.store, "business_type", "")]
        out: set[str] = set()
        for w in words:
            out.update(textutil.tokens(w))
        return out

    def excluded(self) -> set[str]:
        """واژه‌های موضوع‌های ممنوع (یکسان‌شده)."""
        out: set[str] = set()
        for w in self.data["niche"]["exclude"]:
            out.update(textutil.tokens(w))
        return out

    def never_words(self) -> list[tuple[str, str]]:
        """جفت‌های (واژهٔ یکسان‌شده، متنِ قاعده) برای «هرگز نکن»."""
        out = []
        for rule in self.data["never"]:
            for w in rule["words"]:
                n = " ".join(textutil.tokens(w, drop_stop=False))
                if n:
                    out.append((n, rule["text"]))
        return out

    # ------------------------------------------------------------ pillars
    def pillar_for_text(self, text: str) -> dict | None:
        """ستونی که متن بیشترین هم‌پوشانی را با کلیدواژه/برچسبش دارد (یا None)."""
        toks = textutil.tokens(text)
        best, best_hits = None, 0
        for p in self.pillars:
            vocab: set[str] = set(textutil.tokens(p["label"]))
            for k in p["keywords"]:
                vocab.update(textutil.tokens(k))
            hits = len(textutil.overlap(toks, vocab))
            if hits > best_hits:
                best, best_hits = p, hits
        return best

    def pillar_tone(self, pillar_text: str) -> str:
        """لحنِ ثبت‌شده برای ستونی که با `pillar_text` می‌خواند (خالی اگر نیست)."""
        p = self.pillar_for_text(pillar_text) if pillar_text else None
        return (p or {}).get("tone", "") if p else ""

    def pillar_targets(self) -> dict[str, float]:
        """سهمِ هدفِ هر ستون (کلید ⇒ درصدِ نرمال‌شده؛ مجموع ۱۰۰)."""
        total = sum(p["share"] for p in self.pillars) or 0
        if not total:
            n = len(self.pillars) or 1
            return {p["key"]: 100.0 / n for p in self.pillars}
        return {p["key"]: 100.0 * p["share"] / total for p in self.pillars}

    # ------------------------------------------------------------ policies
    def caption_policy(self) -> dict:
        """سیاستِ کپشن: طول (حداقل/حداکثر نویسه)، سقفِ شکلک، بازهٔ هشتگ، هشتگِ برند، فراخوان."""
        c = self.data["visual"]["caption"]
        label, lo, hi = schema.CAPTION_LENGTHS[c["length"]]
        return {"length": c["length"], "length_label": label, "min_chars": lo, "max_chars": hi, "emoji": c["emoji"],
                "emoji_max": schema.EMOJI_POLICY[c["emoji"]][1], "hashtag_min": c["hashtag_min"], "hashtag_max": c["hashtag_max"],
                "branded_hashtag": c["branded_hashtag"], "cta": c["cta"]}

    def hashtag_policy(self) -> dict:
        """بخشی از `caption_policy` که فقط به هشتگ مربوط است."""
        p = self.caption_policy()
        return {"min": p["hashtag_min"], "max": p["hashtag_max"], "branded": p["branded_hashtag"]}

    def tone_spec(self):
        """لحنِ صدای هویت به‌صورتِ `ToneSpec` یا None اگر ثبت نشده."""
        from services.audio import tone as tone_mod

        v = self.data["voice"]
        if not v["tone"] or v["tone"] == tone_mod.NEUTRAL:
            return None
        return tone_mod.ToneSpec(v["tone"], v["intensity"])

    def visual_prompt(self) -> str:
        """جملهٔ انگلیسیِ «look» برای پرامپتِ تصویر/پوستر: رنگ‌ها، حال‌وهوا، قاب‌بندی، فیلتر (خالی اگر چیزی ثبت نشده)."""
        v = self.data["visual"]
        parts = []
        if v["colors"]:
            parts.append("brand color palette " + ", ".join(v["colors"][:4]))
        look = {"clean": "clean minimal look", "warm": "warm friendly look", "bold": "bold high-contrast look", "luxury": "calm luxury look",
                "playful": "playful colourful look", "natural": "natural unfiltered look", "dark": "dark cinematic look"}.get(v["look"])
        if look:
            parts.append(look)
        framing = {"closeup": "close-up detail framing", "product": "product-focused framing", "lifestyle": "lifestyle framing",
                   "people": "people-centred framing", "flatlay": "flat-lay top-down framing"}.get(v["framing"])
        if framing:
            parts.append(framing)
        if v["filter"]:
            parts.append(f"filter: {v['filter']}")
        return ", ".join(parts)

    # ------------------------------------------------------------ prompt text
    def prompt_block(self, kind: str = "") -> str:
        """بلوکِ متنیِ هویتِ کانال برای افزودن به پرامپتِ هر مولدِ متن (انگلیسی با مقدارهای فارسی؛ خالی اگر هویت چیزی نمی‌گوید).

        `kind`: نوعِ محتوا (caption|script|ideas|plan|image) تا بخش‌های بی‌ربط کوتاه شوند. این متن هویت را «دستور» می‌کند:
        مولد باید در حوزهٔ کانال بماند و «هرگز نکن»ها را رعایت کند.
        """
        d = self.data
        lines = []
        if self.goal:
            lines.append(f"Channel goal: {self.goal_label}")
        n = d["niche"]
        if n["topic"] or n["summary"]:
            lines.append(f"Niche (stay inside it): {n['topic']} {n['summary']}".strip())
        if n["include"]:
            lines.append("Allowed topics: " + "، ".join(n["include"][:12]))
        if n["exclude"]:
            lines.append("Forbidden topics (never write about them): " + "، ".join(n["exclude"][:12]))
        a = d["audience"]
        if a["summary"] or a["interests"]:
            lines.append(f"Audience: {a['summary']} {('interests: ' + '، '.join(a['interests'][:8])) if a['interests'] else ''}".strip())
        if self.pillars and kind in ("", "plan", "ideas"):
            lines.append("Content pillars with target share: " + "; ".join(f"{p['label']} {p['share']}%" for p in self.pillars))
        v = d["voice"]
        form = schema.FORMALITY.get(v["formality"], "")
        if v["tone"] or form:
            from services.audio import tone as tone_mod

            lbl = tone_mod.TONES[v["tone"]].label if v["tone"] in tone_mod.TONES else ""
            lines.append(f"Voice: {lbl} {('— ' + form + ' register') if form else ''}".strip())
        if kind in ("caption", "script", ""):
            pol = self.caption_policy()
            lines.append(f"Caption policy: {pol['length_label']} length ({pol['min_chars']}–{pol['max_chars']} characters), at most {pol['emoji_max']} emoji, "
                         f"{pol['hashtag_min']}–{pol['hashtag_max']} hashtags" + (f", always include #{pol['branded_hashtag']}" if pol["branded_hashtag"] else "")
                         + (f", end with the call to action: {pol['cta']}" if pol["cta"] else ""))
        if kind == "image" and self.visual_prompt():
            lines.append("Visual identity: " + self.visual_prompt())
        if d["never"]:
            lines.append("NEVER: " + " | ".join(r["text"] for r in d["never"][:10]))
        if not lines:
            return ""
        return "\n\nThe channel's fixed identity (set by the owner, version %d — it outranks any default style of yours; content must not drift from it):\n%s" % (
            self.version, "\n".join(lines))
