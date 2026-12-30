"""پرامپتِ نسخه‌دار برای کپشنِ ویژهٔ هر پلتفرم (فاز ۱۰): `build_captions_prompt` و `validate_captions`.

Versioned prompt for platform-specific caption generation (Phase 10).
"""
import json
import re

from ..promise import promised_points
from .product_analysis import brand_context, product_context

CAPTIONS_PROMPT_ID = "captions"
#: 9: a caption about tips must CONTAIN the tips, not advertise that the shop has some.
#: 10: the points are their own JSON key, written first; `caption_rules.with_points` puts them in the long text if the model forgot them.
#: 11: ادعای بی‌پشتوانه از جواب برداشته می‌شود و یک بار دوباره پرسیده می‌شود (`_drop_claims`, `retry_note`)
#: 12: کپشنِ خبری خودِ خبر و منبعش را دارد (`_tell_news`)
CAPTIONS_PROMPT_VERSION = "12"

CAPTIONS_SYSTEM = (
    "You are an expert Persian social-media copywriter for e-commerce. "
    "You always answer with a single valid JSON object and nothing else. "
    "All caption texts are written in Persian (Farsi). JSON keys stay in English. "
    "You never invent prices, discounts, or product claims not present in the data. "
    "You never write a testimonial or quote words of a customer, coach or user: no «مشتریان می‌گویند», no quoted opinion of a person."
)

PLATFORMS = {"INSTAGRAM", "TELEGRAM", "LINKEDIN"}

REQUIRED_CAPTION_KEYS = ["platform", "short", "medium", "long", "hashtags", "cta"]


def build_captions_prompt(
    product, intelligence, platforms, tone, objective, subject=None, avoid_ctas=None,
) -> str:
    """متنِ پرامپت را می‌سازد: اطلاعاتِ محصول و هوشِ محصول، پلتفرم‌ها، لحن، هدف، موضوعِ پستِ مشخص و
    CTAهایی که نباید تکرار شوند. خروجیِ مورد انتظار: JSON.
    """
    intelligence_part = ""
    if intelligence is not None:
        intelligence_part = "\n\nAI product intelligence:\n" + json.dumps(
            {
                "summary": intelligence.summary,
                "selling_points": intelligence.selling_points,
                "target_audience": intelligence.target_audience,
                "recommended_tone": intelligence.recommended_tone,
                "marketing_angles": intelligence.marketing_angles,
            },
            ensure_ascii=False,
            separators=(",", ":"),
        )
    subject_part = ""
    task_line = "Write social-media captions for the following product.\n\n"
    if subject is not None:
        # beter.md #11: the caption accompanies a SPECIFIC post (image/video)
        task_line = (
            "Write social-media captions for a SPECIFIC piece of content that "
            "will be posted (described below) — the captions must talk about "
            "what the viewer actually sees in that content, not generically "
            "about the product.\n\n"
        )
        subject_part = "\n\nThe content being posted:\n" + json.dumps(
            subject, ensure_ascii=False, separators=(",", ":")
        )
    avoid_part = ""
    used = [str(c).strip() for c in (avoid_ctas or []) if str(c or "").strip()]
    if used:
        # 11 of the 33 stored captions of one shop ended with the same sentence
        avoid_part = (
            "\n\nCalls to action this shop already used — write a DIFFERENT one "
            "(other verb, other next step):\n"
            + json.dumps(used[:8], ensure_ascii=False, separators=(",", ":"))
        )
    return (
        task_line
        + f"{product_context(product)}"
        f"{brand_context(product.store)}"
        f"{intelligence_part}"
        f"{subject_part}"
        f"{avoid_part}\n\n"
        f"Requested platforms: {', '.join(platforms)}\n"
        f"Requested tone: {tone or 'برند خود فروشگاه'}\n"
        f"Campaign objective: {objective or 'فروش محصول'}\n\n"
        "Produce a single JSON object:\n"
        '{"points": ["...", "...", "..."], "captions": [{"platform": "INSTAGRAM|TELEGRAM|LINKEDIN", "short": "...", '
        '"medium": "...", "long": "...", "hashtags": ["..."], "cta": "..."}]}\n\n'
        "Rules:\n"
        "- points FIRST: three full Persian sentences the reader can use without opening anything else. For tips, habits, training or news: what to do, "
        "when or how, common and safe knowledge. For a product: three facts from the data and what each one means for the buyer. "
        "Never a label («هدف‌گذاری دقیق») and never «our content teaches you».\n"
        "- The long text lists these points, each on its own line starting with «• »; the medium text says one of them in its own words.\n"
        "- Exactly one caption object per requested platform.\n"
        "- short = story/one-liner (max ~80 chars). medium = normal post (max ~300 chars). "
        "long = detailed storytelling post (max ~600 chars).\n"
        "- Adapt writing style per platform (Instagram: energetic, Telegram: "
        "direct + informative, LinkedIn: professional).\n"
        "- Every caption must OPEN with a hook in its first line — a question, a "
        "number, or the problem the product solves. Never open with the product "
        "name or with «معرفی محصول».\n"
        "- The three lengths must say DIFFERENT things (a different angle each), "
        "not the same sentence stretched or trimmed.\n"
        "- USEFUL FIRST: when the objective or the content is about tips, habits, steps, training or news, the medium "
        "and long texts must CONTAIN at least two concrete, usable points (what to do, how long, how often) that are "
        "common knowledge and safe. Telling the reader that the shop «has useful content» is not a caption. "
        "No health, weight-loss or income promise, and no invented statistic.\n"
        "- Never open two captions the same way, and never open with «آیا می‌دانید».\n"
        "- Write like a person, not a brochure. Banned unless the data actually "
        "backs them: «بهترین», «بی‌نظیر», «فوق‌العاده», «کیفیت تضمینی», "
        "«با ما همراه باشید», «کلید موفقیت», «سفر» for a habit, «به شما کمک می‌کنیم».\n"
        "- cta = one concrete action with the next step spelled out (order, direct "
        "message, tap the link) — never a vague «همین حالا اقدام کنید». It is a "
        "command addressed to the reader («… بسازید», «… پیام بدهید»), never a passive "
        "or a statement («ساخته شود», «… است»).\n"
        "- Emojis: Instagram 2-4 per caption, Telegram at most 2, LinkedIn none. "
        "Never two emojis in a row.\n"
        "- Persian typography: write the real half-space character inside words like "
        "«می‌شود» and «پیش‌نویس», and use Persian digits in running text. Never type the "
        "NAME of a character or format (half-space, ZWNJ, JSON, prompt) or any other "
        "instruction wording inside a caption: every field must read exactly as it "
        "will be posted.\n"
        "- hashtags: Persian + English mix relevant to the product (max 8; LinkedIn max 3), "
        "each tag once. No hashtag inside the caption body.\n"
        "- Base claims only on the provided data. Mention the price only if a price "
        "is given, and write it exactly as given. If the Price line says NOT PUBLISHED "
        "(sold by inquiry), write no amount, no «0» and no «free»: say «استعلام قیمت» "
        "and send the reader to the inquiry channel given in the data.\n"
        "- Inside JSON strings use \\n for line breaks — never raw newlines.\n"
        "- Never print stock or item codes (0981157-83532-…), and never conclude strength or quality from a weight or a size.\n"
        "- Do not exceed the length caps; the full JSON must stay complete and parseable.\n"
        "- Output JSON only, no extra text."
    )


def _known_facts(product) -> str:
    """دانسته‌های کالا برای سنجیدنِ ادعا؛ محصولِ آزمایشیِ بی‌دیتابیس ⇒ '' (بی سنجش). خروجی: str."""
    from apps.content import poster_copy

    try:
        return poster_copy.facts(product) if product is not None else ""
    except Exception:  # noqa: BLE001
        return ""


def _drop_claims(item: dict, known: str, platform: str) -> list[str]:
    """ادعای بی‌پشتوانه را از سه متن و دعوتِ یک کپشن بیرون می‌آورد (درجا). ورودی: کپشن، دانسته‌ها، پلتفرم؛ خروجی: فهرستِ یافته‌ها برای درخواستِ دوباره از مدل.

    متنی که همه‌اش ادعا بود («آب‌رسانیِ دقیق، باغِ پربار!») با نخستین جملهٔ سالمِ متنِ دیگر پر می‌شود، تا کپشن خالی نماند."""
    from apps.common import sizes
    from apps.content import caption_rules as rules

    weak = []
    for key in ("short", "medium", "long", "cta"):
        if known and isinstance(item.get(key), str):
            item[key] = sizes.true_sizes(item[key], known)          # «۱/۲ اینچ»ِ کالای ۱ ۱/۲ اینچی کامل می‌شود، جمله حذف نمی‌شود
        claim = rules.claim_problem(item.get(key) or "", known)
        if claim:
            weak.append(f"{platform}: «{claim}» in {key} is not in the product data")
            item[key] = rules.without_claims(item[key], known)
    for key, others in (("short", ("medium", "long")), ("medium", ("long", "short")), ("long", ("medium", "short"))):
        if not item.get(key):
            first = next((s for o in others for s in re.split(r"(?<=[.!؟?])\s+|\n", item.get(o) or "") if len(s.split()) >= 4), "")
            item[key] = re.sub(r"^[•\s]+", "", first)
    return weak


def _tell_news(item: dict, news: list, platform: str) -> list[str]:
    """کپشنِ «خبرِ روز» باید خودِ خبر و منبعش را داشته باشد (درجا). ورودی: کپشن، خبرهای واقعی، پلتفرم؛ خروجی: یافته‌ها برای درخواستِ دوباره.

    چرا: مدل با این‌که خبرها را گرفته بود دو کپشنِ معمولیِ «نظم داشته باشید» نوشت. اگر بارِ دوم هم ننویسد، تیترِ واقعی با منبع بالای متن می‌آید."""
    from services.research import news as real_news

    row = next((r for r in news if r.get("story")), None)
    if row:                                                          # متنِ سنجیدهٔ همین خبر آماده است (`prompts.news_story`)؛ حرفِ کلیِ مدل جایش را نمی‌گیرد
        item["medium"] = row["story"]
        item["long"] = row["story"] if not real_news.related(item["long"], row) else real_news.with_source(real_news.not_urgent(item["long"]), row)
        item["short"] = real_news.headline(row) if len(real_news.headline(row)) <= 90 else real_news.not_urgent(item["short"])
        return []
    row = real_news.told(item["medium"], news) or real_news.told(item["long"], news)
    weak = [] if row else [f"{platform}: the text tells none of the real news items above; start with what happened and name its source"]
    row = row or news[0]
    for key in ("short", "medium", "long"):
        item[key] = real_news.not_urgent(item[key])
    for key in ("medium", "long"):
        item[key] = real_news.with_source(item[key], row) if real_news.related(item[key], row) else f"{real_news.lead(row)}\n\n{item[key]}"
    if not real_news.related(item["short"], row) and len(real_news.headline(row)) <= 80:
        item["short"] = real_news.headline(row)
    return weak


def retry_note(weak: list[str]) -> str:
    """متنی که درخواستِ دوم به پرامپت می‌افزاید: چه چیزی در جوابِ اول پذیرفتنی نبود. ورودی: یافته‌ها؛ خروجی: str."""
    return ("\n\nYour last answer was refused because: " + "; ".join(weak[:6]) + ". Write the captions again without these. "
            "Say only what the data says; replace each refused claim with a concrete fact from the data or a practical use of the product.") if weak else ""


def validate_captions(parsed, requested_platforms, *, product=None, strict=True, said="", news=None, tips=None):
    """Return (ok, problems). Keeps only captions for requested platforms.
    `said`: what the owner wrote in the request (a phone or address in it is theirs and stays).
    `news`: خبرهای واقعی، وقتی کپشنِ خبری خواسته شده (`_tell_news`).
    `tips`: نکته‌های سنجیدهٔ `prompts.tips`؛ اگر مدل نکتهٔ مشخصی ننوشته باشد همین‌ها می‌نشینند.

    The prompt's own rules are enforced here, because a model follows them most
    of the time and not always (`apps.content.caption_rules` has the reasoning):

    * always fixed in place, they have one right answer: the hashtag list is cut
      to the cap and de-duplicated, emoji are capped and un-stacked per platform;
    * `strict=True`: what only a better answer can fix makes the answer invalid,
      so the caller moves on to the next model — an instruction word printed as
      copy («۳۰ نیم‌فاصله تومان»), a price that is not one of the shop's
      (needs `product`), a CTA that is a statement («… ساخته شود»), a medium
      text that is the long text;
    * `strict=False` (the caller's last attempt): the same findings are kept
      out of `problems`, so the owner still gets a draft — `caption_guard` then
      names each problem beside the text.
    """
    from apps.common import fa_register, spelling
    from apps.common.contacts import true_contacts
    from apps.common.fatext import fa_text_digits
    from apps.content import caption_rules as rules

    if not isinstance(parsed, dict):
        return False, ["output is not a JSON object"]
    problems = []
    captions = parsed.get("captions")
    if not isinstance(captions, list) or not captions:
        return False, ["captions"]
    points = rules.clean_points(parsed.get("points"))
    allowed_prices = rules.allowed_amounts(product) if product is not None else None
    shop_words = rules.own_words(product) if product is not None else ""
    known, weak = _known_facts(product), []
    words = f"{shop_words} {said}"
    brand = str(getattr(getattr(product, "store", None), "display_name", "") or getattr(getattr(product, "store", None), "name", "") or "")
    one = getattr(tips[0], "story", "") if len(tips or []) == 1 else ""
    moves = [t for t in tips or [] if getattr(t, "exact", False)]           # حرکتِ بدنی: فقط از کتابخانهٔ درست، نه از خودِ مدل
    if moves:
        points = moves[:max(3, promised_points(said))]
    elif tips and rules.wants_tips(said):
        points = ([p for p in points if rules.is_tip(p, brand)] + list(tips))[:3] if len([p for p in points if rules.is_tip(p, brand)]) < 2 else [p for p in points if rules.is_tip(p, brand)]
    if rules.wants_tips(said) and not any(rules.is_tip(p, brand) for p in points):
        weak.append("points: the objective asks for the tip itself, but the points only say what the shop offers or that something is important. Name the habit or step: "
                    "what to do, when, for how long («هر شب ساعتِ تمرینِ فردا را روی کاغذ بنویسید»)")
    cleaned, found_all = [], []
    for item in captions:
        if not isinstance(item, dict):
            continue
        platform = str(item.get("platform", "")).upper()
        if platform not in requested_platforms:
            continue
        for key in REQUIRED_CAPTION_KEYS:
            if key not in item:
                item[key] = [] if key == "hashtags" else ""
        if not isinstance(item.get("hashtags"), list):
            # «#a #b» or «a, b» as one string: split it into tags instead of storing one odd tag
            item["hashtags"] = rules.hashtag_tools.parse(item.get("hashtags"))
        item["platform"] = platform

        # A caption box that renders empty looks broken to the store owner. If
        # one length is missing (a cut-off answer usually loses the last one),
        # reuse the best text we do have instead of storing "". Only a caption
        # with no text at all is a real failure worth another model.
        lengths = ["short", "medium", "long"]
        available = [str(item.get(key) or "").strip() for key in lengths]
        if not any(available):
            problems.append(f"{platform}: empty caption")
            continue
        produced = dict(zip(lengths, [bool(text) for text in available]))
        best = max(available, key=len)
        for key, value in zip(lengths, available):
            item[key] = value or best

        # 1) fixes with one right answer
        limits = rules.LIMITS.get(platform) or rules.LIMITS["INSTAGRAM"]
        shop = getattr(product, "store", None)
        for key in (*lengths, "cta"):
            text = true_contacts(str(item.get(key) or ""), shop, f"{known} {said}")          # نشانی یا شماره‌ای که مدل ساخته به مشتری نمی‌رسد
            item[key], tail = rules.split_tail_hashtags(rules.persian_brand(text, shop))
            item["hashtags"] = list(item["hashtags"]) + tail
        item["hashtags"] = rules.persian_brand_tags(item["hashtags"], shop)
        item["hashtags"] = [
            tag for tag in rules.clean_hashtags(item["hashtags"], limits["hashtags"])
            if not rules.instruction_leaks(tag, shop_words)  # a tag made of an instruction word is dropped
        ]
        if product is not None:
            # سیاستِ هشتگِ «هویتِ کانال» (سقف + هشتگِ برند) همین‌جا اعمال می‌شود (۱۲/۲۰)؛ بی‌هویت ⇒ بی‌تغییر
            from apps.channel_identity import hooks as identity_hooks

            item["hashtags"] = identity_hooks.apply_hashtag_policy(shop, item["hashtags"], limits["hashtags"])
        item["cta"] = str(item.get("cta") or "").strip()
        if moves:
            item["short"] = rules.only_checked_moves(item["short"], moves) or item["short"]
            for key in ("medium", "long"):                      # «سه حرکت» یعنی هر سه، با دستورِ کامل
                item[key] = rules.tell_moves(item[key], points)
        if one:                                                  # «یک عادتِ کوچک» یعنی همان یکی، کامل؛ نه سه عادتِ گذرا
            item["medium"], item["short"] = one, one.split("\n")[0]
            item["long"] = item["long"] if rules.says(item["long"], tips[0]) else one
        else:
            item["long"] = rules.with_points(item["long"], points)
        if rules.wants_tips(said) and not one:
            item["long"] = rules.only_tips(item["long"])
            item["medium"] = rules.with_a_tip(item["medium"], points)
        for key in lengths:
            item[key] = rules.ordered_ranges(rules.plain_opening(spelling.fix(rules.tidy_lines(rules.without_codes(item[key])), words)))
        if known:
            weak += _drop_claims(item, known, platform)
        if news:
            weak += _tell_news(item, news, platform)
        item["cta"] = item["cta"] or rules.cta_in(item["medium"]) or rules.cta_in(item["long"])
        everything = f"{known} {words} {allowed_prices or ''}"
        odd = rules.foreign_number(item["cta"], everything) if product is not None else ""
        ask = rules.shop_call(getattr(product, "marketing_notes", "") or "") if product is not None else ""
        if odd:
            weak.append(f"{platform}: the CTA says «{odd}», a number that belongs to another product; invite the reader without it" + (f" and do what the shop asks: «{ask}»" if ask else ""))
            item["cta"] = rules.PLAIN_CTA
        for key in ("medium", "long") if product is not None else ():
            told = rules.without_foreign_call(item[key], everything, item["cta"])       # همان دعوتِ کالای دیگر تهِ متن هم نمی‌ماند
            if told != item[key]:
                item[key] = told
                weak.append(f"{platform}: {key} ends with an offer of another product; end with an invitation for this one" + (f": «{ask}»" if ask else ""))
        item["cta"] = rules.asked_cta(item["cta"], said)         # «دعوت به ذخیرهٔ پست» خواسته شده، «ثبت‌نام کنید» جوابش نیست
        if item["long"].startswith("• "):                       # متنِ بلند با قلاب آغاز می‌شود، نه با نقطه‌فهرست
            item["long"] = f"{item['short']}\n{item['long']}"
        for key in ("medium", "long"):
            item[key] = rules.cta_last(item[key])
        for key in (*lengths, "cta"):
            item[key] = rules.platform_links(item[key], platform)
        fields = (*lengths, "cta")
        item.update(fa_register.unify({key: item[key] for key in fields}))     # «کمک می‌کنه» کنارِ «تبدیل می‌شود» ⇒ همه معیار
        item.update(rules.limit_emoji_budget({key: item[key] for key in fields}, limits["emoji"]))

        # 2) what only a better answer can fix
        found: list[str] = []
        for key in (*lengths, "cta"):
            for word in rules.instruction_leaks(item[key], shop_words):
                found.append(f"{platform}: instruction word «{word}» in {key}")
        if allowed_prices is not None:
            for key in (*lengths, "cta"):
                for amount in rules.price_problems(item[key], allowed_prices):
                    found.append(f"{platform}: price {amount} in {key} is not the shop's price")
        from apps.content import caption_guard

        for key in lengths:
            quoted = caption_guard.testimonial(item[key])
            if quoted:
                found.append(f"{platform}: invented customer quote in {key} («{quoted}»)")
        worn = rules.cliche(" ".join(item[key] for key in lengths))
        if worn:
            weak.append(f"{platform}: worn-out phrase «{worn}»; say the concrete thing instead")
        cta_issue = rules.cta_problem(item["cta"])
        if cta_issue:
            found.append(f"{platform}: cta {cta_issue}")
        ready = bool(one) or any(r.get("story") for r in news or [])      # متنِ آماده و سنجیده ممکن است هر دو جا بیاید؛ ایرادِ مدل نیست
        if not ready and produced["medium"] and produced["long"] and rules.too_similar(
            item["medium"], item["long"]
        ):
            found.append(f"{platform}: medium and long text are the same paragraph")
        item.update({key: fa_text_digits(item[key]) for key in fields})          # «20 و 16 میلی‌متر» ⇒ «۲۰ و ۱۶»؛ نشانی و کد دست نمی‌خورد
        found_all += found
        if strict:
            problems.extend(dict.fromkeys(found))
        cleaned.append(item)
    parsed["captions"] = cleaned
    parsed["weak"] = weak + [f for f in dict.fromkeys(found_all) if f not in weak]
    missing = set(requested_platforms) - {c["platform"] for c in cleaned}
    if missing:
        problems.append(f"missing platforms: {sorted(missing)}")
    return (len(problems) == 0, problems)
