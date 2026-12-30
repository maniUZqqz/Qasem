"""The caption prompt's own rules are enforced on the model's answer.

Every string below is a real caption of the Chagher store (33 Instagram
captions were stored when this was written): 12 broke the hashtag cap, 9 the
emoji rule, one printed the prompt's example word in a PRICE, two ended
«… ساخته شود.», one had a medium text that was the long text, and 11 used the
same call to action.
"""
# ── نقشهٔ فایل (خودکار؛ با تغییرِ ساختار به‌روز کنید) ──
# کلاس‌های آزمون: EmojiRuleTests، HashtagRuleTests، InstructionWordTests، PriceRuleTests، CallToActionRuleTests،
# SimilarityRuleTests، ValidateCaptionsTests، ValidateWithProductTests و 1 مورد دیگر
# وابسته به: content.caption_rules، content.models، content.tasks، jobs.models، products.models، stores.models،
# services.ai.prompts و 1 مورد دیگر
from unittest.mock import MagicMock, patch

from django.contrib.auth.models import User
from django.test import SimpleTestCase, TestCase

from apps.jobs.models import Job
from apps.products.models import Product
from apps.stores.models import Store
from services.ai.prompts import captions as prompts
from services.ai.prompts.captions import validate_captions

from . import caption_rules as rules
from .models import Caption
from .tasks import _recent_ctas, generate_captions_task

# ── the real strings ─────────────────────────────────────────────────────────
S19 = "یک برنامه، ۲۵ توکن، ۳۰۰ هزار تومان. 🏋️‍♂️🥗"
M19 = (
    "برنامه ورزشی یا غذایی فقط با هوش مصنوعی — ۲۵ توکن. مربیان، فقط ورزشکار را در کمتر از "
    "یک دقیقه پیش‌نویس می‌کنند. 🧠"
)
L19 = (
    "چغر، دستیار هوش مصنوعی مربیان است. با وارد کردن اطلاعات ورزشکار، یک برنامه ورزشی یا غذایی "
    "در کمتر از یک دقیقه تهیه می‌شود. اگر فقط یکی از برنامه‌ها را نیاز دارید، فقط آن را "
    "ساخته می‌شود. هزینه ۲۵ توکن یا ۳۰۰ هزار تومان است. 🧠🏋️‍♂️🥗"
)
CTA19 = "برنامه خود را با ۲۵ توکن ساخته شود. 📲"
TAGS19 = ["#چغر", "#برنامهورزشی", "#برنامهغذایی", "#هوشمصنوعی", "#مربی", "#ورزشکار"]

S25 = "یک برنامه، ۲۵ توکن، ۳۰۰ هزار تومان. 🏋️‍♂️🥗"
M25 = (
    "چغر، مربیِ شما را از کار تکراری رها می‌کند. فقط یک برنامه ورزشی یا غذایی ساخته "
    "می‌شود. ۲۵ توکن = ۳۰۰ هزار تومان. 🚀"
)
L25_BAD = (
    "مربیان، وقت خود را بازگردانید! چغر، با هوش مصنوعی، برنامه ورزشی یا غذایی را در کمتر از یک "
    "دقیقه پیش‌نویس می‌کند. فقط یکی از دو برنامه را انتخاب کنید، "
    "۲۵ توکن = ۳۰ نیم‌فاصله تومان. 🧠💪"
)
TAGS25 = [
    "چغر", "برنامه ورزشی", "برنامه غذایی", "هوش مصنوعی", "مربی", "چغر", "فروشگاه چغر",
    "توکن", "کمک مربی",
]

M20 = (
    "مربی، وقتت رو صرف مربیگری کن. با چغر، برنامهٔ ورزشی و غذایی ورزشکارت رو در کمتر از یک "
    "دقیقه پیش‌نویس می‌کند. PDFِ حرفه‌ای و قابل‌چاپ، آمادهٔ دادن به "
    "ورزشکار است. 📄"
)
L20 = (
    "مربی، وقتت رو صرف مربیگری کن. با چغر، برنامهٔ ورزشی و غذایی ورزشکارت رو در کمتر از یک "
    "دقیقه پیش‌نویس می‌کند. خروجی یک PDFِ برندشده و قابل‌چاپ است که "
    "می‌تواند به ورزشکارت داده شود. با چغر، چغرتر شو. 📱✨"
)


def item(platform="INSTAGRAM", **over):
    """یک آیتمِ کپشنِ نمونه با بازنویسی‌ها می‌سازد.
    ورودی: platform = «INSTAGRAM»، **over؛ خروجی: مقدارِ base.
    """
    base = {
        "platform": platform, "short": "کوتاه و روشن", "medium": M19, "long": L19,
        "hashtags": ["چغر"], "cta": "همین حالا برنامه‌ات را بساز",
    }
    base.update(over)
    return base


class EmojiRuleTests(SimpleTestCase):
    """گروهِ آزمون‌های «قاعدهٔ ایموجی» — 8 آزمون."""
    def test_a_stacked_run_keeps_only_its_first_emoji(self):
        """آزمون: رشتهٔ پشت‌سرهمِ ایموجی فقط اولین را نگه می‌دارد."""
        out = rules.limit_emoji(S19, 4)
        self.assertEqual(rules.count_emoji(out), 1)
        self.assertTrue(out.startswith("یک برنامه، ۲۵ توکن، ۳۰۰ هزار تومان."))

    def test_a_zwj_sequence_is_one_emoji(self):
        """آزمون: رشتهٔ zwj یک ایموجی است."""
        self.assertEqual(rules.count_emoji("🏋️‍♂️"), 1)
        self.assertEqual(rules.count_emoji("🇮🇷"), 1)

    def test_the_cap_per_platform(self):
        """آزمون: سقفِ هر پلتفرم."""
        text = "الف 🧠 ب 💪 ج 🚀 د ✨ ه 📲 و 🔥"
        self.assertEqual(rules.count_emoji(rules.limit_emoji(text, 4)), 4)
        self.assertEqual(rules.count_emoji(rules.limit_emoji(text, 2)), 2)
        self.assertEqual(rules.count_emoji(rules.limit_emoji(text, 0)), 0)

    def test_the_hook_keeps_its_emoji_and_the_tail_loses_them(self):
        """آزمون: قلاب ایموجی‌اش را نگه می‌دارد و دنباله آن را از دست می‌دهد."""
        out = rules.limit_emoji("چرا وقتت را تلف می‌کنی؟ 🧠 برنامه بساز 💪 و برو 🚀", 1)
        self.assertIn("🧠", out)
        self.assertNotIn("🚀", out)

    def test_one_budget_is_shared_by_the_texts_of_a_caption(self):
        """آزمون: سقفِ «۲ تا ۴ برای اینستاگرام» برای کلِ کپشن است، نه برای هر متن.

        «Instagram 2-4 per caption» means the whole caption, not each text."""
        texts = {
            "short": "الف 🧠 ب 💪", "medium": "ج 🚀", "long": "د ✨ ه 📲", "cta": "همین حالا 🔥",
        }
        counts = lambda out: {k: rules.count_emoji(v) for k, v in out.items()}  # noqa: E731
        # every text keeps its first emoji before any text gets a second one
        self.assertEqual(
            counts(rules.limit_emoji_budget(texts, 4)),
            {"short": 1, "medium": 1, "long": 1, "cta": 1},
        )
        self.assertEqual(
            counts(rules.limit_emoji_budget(texts, 6)),
            {"short": 2, "medium": 1, "long": 2, "cta": 1},
        )
        self.assertEqual(sum(counts(rules.limit_emoji_budget(texts, 2)).values()), 2)
        self.assertEqual(sum(counts(rules.limit_emoji_budget(texts, 0)).values()), 0)

    def test_the_budget_never_adds_emoji_and_never_stacks_them(self):
        """آزمون: بودجه هرگز ایموجی نمی‌افزاید و روی هم نمی‌چیند."""
        out = rules.limit_emoji_budget({"short": S19, "medium": "بدون ایموجی"}, 4)
        self.assertEqual(rules.count_emoji(out["short"]), 1)
        self.assertEqual(out["medium"], "بدون ایموجی")

    def test_text_without_extra_emoji_is_returned_unchanged(self):
        """آزمون: متنِ بدونِ ایموجیِ اضافه بی‌تغییر برمی‌گردد."""
        self.assertEqual(rules.limit_emoji(M19, 4), M19)

    def test_removal_leaves_no_double_space_or_orphan_space(self):
        """آزمون: حذف فاصلهٔ دوبل یا یتیم باقی نمی‌گذارد."""
        out = rules.limit_emoji("سلام 🧠 🚀 دنیا 🔥 .", 1)
        self.assertNotIn("  ", out)
        self.assertNotIn(" .", out)


class HashtagRuleTests(SimpleTestCase):
    """گروهِ آزمون‌های «قاعدهٔ hashtag» — 4 آزمون."""
    def test_glued_tags_are_split_and_the_hash_dropped(self):
        """آزمون: تگ‌های چسبیده شکسته و # حذف می‌شود."""
        self.assertEqual(
            rules.clean_hashtags(TAGS19, 8),
            ["چغر", "برنامه_ورزشی", "برنامه_غذایی", "هوش_مصنوعی", "مربی", "ورزشکار"],
        )

    def test_a_tag_repeated_in_any_spelling_is_kept_once(self):
        """#25 repeated «چغر»; Instagram also reads «Fitness» and «fitness» as one."""
        out = rules.clean_hashtags(TAGS25 + ["Fitness", "fitness", "#چغر", "برنامه_ورزشی"], 20)
        self.assertEqual(out.count("چغر"), 1)
        self.assertEqual([t.lower() for t in out].count("fitness"), 1)
        self.assertEqual(sum(t.replace("_", " ") == "برنامه ورزشی" for t in out), 1)

    def test_the_cap_is_eight_and_three_for_linkedin(self):
        """آزمون: سقف هشت است و برای لینکدین سه."""
        tags = [f"تگ{i}" for i in range(12)]
        self.assertEqual(len(rules.clean_hashtags(tags, rules.LIMITS["INSTAGRAM"]["hashtags"])), 8)
        self.assertEqual(len(rules.clean_hashtags(tags, rules.LIMITS["LINKEDIN"]["hashtags"])), 3)

    def test_the_models_own_order_survives(self):
        """آزمون: ترتیبِ خودِ مدل می‌ماند."""
        self.assertEqual(rules.clean_hashtags(["الف", "ب", "الف", "ج"], 8), ["الف", "ب", "ج"])


class PlatformLinkTests(SimpleTestCase):
    """لینکِ کپشن در هر شبکه همان‌طور که آن‌جا کار می‌کند."""

    URL = "https://abaone.net/products/sprinklers/f05d3b51321"

    def test_instagram_says_link_in_bio_once(self):
        """آزمون: «لینک در بیو» همراهِ خودِ لینک (کپشنِ ۵۳ اباوان) فقط «لینک در بیو» می‌ماند."""
        out = rules.platform_links(f"برای استعلام قیمت، همین حالا از طریق لینک در بیو اقدام کنید: {self.URL}", "INSTAGRAM")
        self.assertEqual(out, "برای استعلام قیمت، همین حالا از طریق لینک در بیو اقدام کنید")
        self.assertEqual(rules.platform_links(f"از طریقِ وبسایت سفارش بدهید: {self.URL}", "INSTAGRAM"), "از طریقِ وبسایت سفارش بدهید (لینک در بیو)")

    def test_instagram_gets_a_number_instead_of_a_dead_whatsapp_link(self):
        """آزمون: لینکِ واتساپ در کپشنِ اینستاگرام کلیک نمی‌شود ⇒ شماره."""
        self.assertEqual(rules.platform_links("در واتساپ پیام بدهید: https://wa.me/989121234567", "INSTAGRAM"), "در واتساپ پیام بدهید: ۰۹۱۲۱۲۳۴۵۶۷")

    def test_telegram_has_no_bio(self):
        """آزمون: تلگرام «بیو» ندارد و لینکش کلیک می‌شود."""
        self.assertEqual(rules.platform_links(f"همین حالا از طریق لینک در بیو اقدام کنید: {self.URL}", "TELEGRAM"), f"همین حالا از این لینک اقدام کنید: {self.URL}")
        self.assertEqual(rules.platform_links("در واتساپ: https://wa.me/989121234567", "TELEGRAM"), "در واتساپ: https://wa.me/989121234567")

    def test_life_and_rust_promises_need_the_product_data(self):
        """گفتارِ فیلم‌نامهٔ ۳۳ اباوان: «نازل‌های برنجی، عمر را افزایش داده و زنگ‌زدگی را می‌شکنند»؛ هیچ‌کدام در دادهٔ کالا نیست."""
        known = rules.normalize("آبپاش ضربه ای پلاستیکی سایز 3/4 اینچ دو نازل برنجی")
        for text in ("نازل‌های برنجی آبپاش، عمر را افزایش داده و زنگ‌زدگی را می‌شکنند.", "عمرِ آبپاش بیشتر می‌شود.", "این شیر زنگ نمی‌زند."):
            self.assertTrue(rules.claim_problem(text, known), text)
        for text in ("آبپاشِ عمران", "این آبپاش دو نازلِ برنجی دارد.", "با هم تماس بگیرید."):
            self.assertEqual(rules.claim_problem(text, known), "", text)
        self.assertEqual(rules.claim_problem("بدنه از زنگ‌زدگی در امان است.", known + " رنگ ضد زنگ زدگی"), "")

    def test_a_made_up_working_pressure_is_a_claim(self):
        known = rules.normalize("آبپاش ضربه ای پلاستیکی سایز 3/4 اینچ دو نازل برنجی")
        self.assertTrue(rules.claim_problem("فشار آب را دقیقاً روی ۲٫۵ تا ۳ بار تنظیم کنید.", known))
        self.assertEqual(rules.claim_problem("هر هفته سه بار صافی را بشویید.", known), "")
        self.assertEqual(rules.claim_problem("فشار آب را روی ۳ بار تنظیم کنید.", known + " فشار کار 2 تا 4 بار"), "")

    def test_sending_to_a_colleague_is_a_share_order_too(self):
        order = "سه نکته برای جلوگیری از گرفتگیِ آبپاش؛ دعوت به فرستادن برای همکار"
        self.assertIn("بفرستید", rules.asked_cta("برای استعلام قیمت پیام بدهید", order))

    def test_marks_and_half_spaces_do_not_cut_a_hashtag(self):
        """آزمون: نیم‌فاصله و خط‌تیره در هشتگ «_» می‌شود."""
        self.assertEqual(rules.clean_hashtags(["Gear_-_drive_sprinkler", "بدن\u200cسازی", "توسعهٔ فردی"], 8), ["Gear_drive_sprinkler", "بدن_سازی", "توسعه_فردی"])


class WantedTipTests(SimpleTestCase):
    """هدفِ «یک عادتِ کوچک» کپشنِ «چغر کمک می‌کند» را نمی‌پذیرد (کپشنِ ۶۸)."""

    HOLLOW = ["چغر به شما کمک می‌کند عادتِ تمرین را بسازید", "با چغر برنامهٔ خود را بسازید و پیشرفت کنید تا کمک می‌کند", "محتوای آموزشی چغر را ببینید و یاد می‌گیرید"]

    def test_only_a_tip_objective_asks_for_the_tip(self):
        self.assertTrue(rules.wants_tips("یک عادتِ کوچک برای پیوسته ماندنِ تمرین"))
        self.assertFalse(rules.wants_tips("آبیاریِ یکنواختِ مزرعه؛ دعوت به استعلام"))

    def test_counted_moves_are_tips_too(self):
        self.assertTrue(rules.wants_tips("سه حرکتِ کششیِ ساده بعد از تمرین"))
        self.assertFalse(rules.wants_tips("سه خبرِ ورزشیِ امروز"))

    def test_the_invitation_the_owner_asked_for_is_the_one_printed(self):
        """«دعوت به ذخیرهٔ پست» خواسته شد و کپشنِ ۸۱ نوشت «همین حالا ثبت‌نام کنید»."""
        order = "یک عادتِ کوچک برای پیوسته ماندنِ تمرین؛ دعوت به ذخیرهٔ پست"
        self.assertIn("ذخیره کنید", rules.asked_cta("همین حالا ثبت‌نام کنید!", order))
        self.assertEqual(rules.asked_cta("پست را ذخیره کنید و فردا امتحانش کنید.", order), "پست را ذخیره کنید و فردا امتحانش کنید.")
        self.assertEqual(rules.asked_cta("برای استعلام پیام بدهید.", "آبیاریِ مزرعه؛ دعوت به استعلام"), "برای استعلام پیام بدهید.")
        answer = {"points": ["هر شب ساعتِ تمرینِ فردا را روی کاغذ بنویسید", "کیفِ باشگاه را از شبِ قبل کنارِ در بگذارید"], "captions": [item()]}
        prompts.validate_captions(answer, {"INSTAGRAM"}, strict=False, said=order)
        self.assertIn("ذخیره", answer["captions"][0]["cta"])

    def test_shop_talk_instead_of_the_tip_is_sent_back(self):
        answer = {"points": self.HOLLOW, "captions": [item()]}
        prompts.validate_captions(answer, {"INSTAGRAM"}, strict=False, said="یک عادتِ کوچک برای تمرین")
        self.assertTrue([w for w in answer["weak"] if w.startswith("points")])
        good = {"points": ["هر شب ساعتِ تمرینِ فردا را روی کاغذ بنویسید", "کیفِ باشگاه را از شبِ قبل کنارِ در بگذارید"], "captions": [item()]}
        prompts.validate_captions(good, {"INSTAGRAM"}, strict=False, said="یک عادتِ کوچک برای تمرین")
        self.assertFalse([w for w in good["weak"] if w.startswith("points")])


class StockCodeTests(SimpleTestCase):
    """کدِ انبار و نتیجه‌گیری از وزن در کپشن نمی‌ماند (کپشنِ ۶۷ اباوان)."""

    def test_a_sentence_with_a_stock_code_goes_and_the_rest_stays(self):
        text = "سایزهای ۱۶ و ۲۰ میلی‌متر موجود است.\n• کدِ ۲۰ میلی‌متر: 0981157-83532-2020001 است.\n• دبیِ هر ردیف جدا تنظیم می‌شود."
        self.assertEqual(rules.without_codes(text), "سایزهای ۱۶ و ۲۰ میلی‌متر موجود است.\n• دبیِ هر ردیف جدا تنظیم می‌شود.")
        self.assertEqual(rules.without_codes("شیرِ ۲۰ میلی‌متر (کد 0981157-83532-2020001) موجود است."), "شیرِ ۲۰ میلی‌متر موجود است.")

    def test_phones_and_years_are_not_codes(self):
        for text in ("تماس: ۰۲۱-۸۸۷۷۶۶۵۵", "واتساپ ۰۹۱۹۹۱۲۲۵۱۷", "۱۴۰۵-۱۰-۰۶", "https://abaone.net/p/12345-678"):
            self.assertEqual(rules.without_codes(text), text)

    def test_quality_is_not_concluded_from_weight(self):
        self.assertTrue(rules.claim_problem("وزنِ ۱ کیلوگرم نشان‌دهندهٔ استحکام آن است", "وزن 1 کیلوگرم"))
        self.assertTrue(rules.claim_problem("از اصالت و کیفیت آن اطمینان خواهید داشت", "شیر انشعاب"))


class PersianBrandTests(SimpleTestCase):
    """نامِ لاتینِ برند در کپشنِ فارسی («ABAone» ⇒ «اباوان») و هشتگِ چسبیده به تهِ متن."""

    def setUp(self):
        """فروشگاهی با نامِ لاتین و نامِ فارسیِ ثبت‌شده."""
        from types import SimpleNamespace

        self.shop = SimpleNamespace(name="ABAone", brand_name_fa="اباوان")

    def test_the_name_is_persian_but_addresses_and_handles_stay(self):
        """نام در جمله فارسی می‌شود؛ دامنه و شناسه همان می‌ماند."""
        text = "آبپاش‌های ABAone را در abaone.ir و @abaone ببینید. abaone کنار شماست."
        self.assertEqual(rules.persian_brand(text, self.shop), "آبپاش‌های اباوان را در abaone.ir و @abaone ببینید. اباوان کنار شماست.")
        self.assertEqual(rules.persian_brand("ABAone sprinklers", self.shop), "ABAone sprinklers")
        self.assertEqual(rules.persian_brand("سلام ABAone", None), "سلام ABAone")

    def test_the_brand_hashtag_is_persian_and_not_repeated(self):
        """«#ABAone» به «#اباوان» برمی‌گردد و با هشتگِ فارسیِ موجود یکی می‌شود."""
        tags = rules.clean_hashtags(rules.persian_brand_tags(["#ABAone", "آبیاری", "اباوان"], self.shop), 8)
        self.assertEqual(tags, ["اباوان", "آبیاری"])

    def test_hashtags_glued_to_the_text_move_to_the_list(self):
        """هشتگِ پایانِ متن از متن برداشته می‌شود؛ هشتگِ وسطِ جمله و متنِ تمام‌هشتگ دست نمی‌خورد."""
        self.assertEqual(rules.split_tail_hashtags("متنِ پست\n\n#آبیاری #اباوان"), ("متنِ پست", ["آبیاری", "اباوان"]))
        self.assertEqual(rules.split_tail_hashtags("با #آبیاری شروع کنید"), ("با #آبیاری شروع کنید", []))
        self.assertEqual(rules.split_tail_hashtags("#فقط_هشتگ"), ("#فقط_هشتگ", []))


class InstructionWordTests(SimpleTestCase):
    """گروهِ آزمون‌های «کلمهٔ دستورالعمل» — 3 آزمون."""
    def test_the_typing_character_name_inside_a_price_is_found(self):
        """آزمون: نامِ نویسهٔ تایپی داخلِ قیمت پیدا می‌شود."""
        self.assertTrue(rules.instruction_leaks(L25_BAD))

    def test_ordinary_persian_is_clean(self):
        """آزمون: فارسیِ معمولی تمیز است."""
        for text in (S19, M19, L19, M25, M20, L20):
            self.assertEqual(rules.instruction_leaks(text), [], text)

    def test_other_instruction_words_are_found(self):
        """آزمون: واژه‌های دستوریِ دیگر پیدا می‌شوند."""
        for text in ("برنامه ZWNJ دارد", "این یک prompt است", "خروجی JSON", "half-space درست"):
            self.assertTrue(rules.instruction_leaks(text), text)


class PriceRuleTests(SimpleTestCase):
    """گروهِ آزمون‌های «قاعدهٔ قیمت» — 3 آزمون."""
    def test_amounts_are_read_in_toman(self):
        """آزمون: مبلغ‌ها به تومان خوانده می‌شوند."""
        self.assertEqual(rules.amounts_in("۳۰۰ هزار تومان"), [300000])
        self.assertEqual(rules.amounts_in("600,000 تومان"), [600000])
        self.assertEqual(rules.amounts_in("۱٫۵ میلیون"), [])  # no unit word: not a price
        self.assertEqual(rules.amounts_in("۱.۵ میلیون تومان"), [1500000])
        self.assertEqual(rules.amounts_in("۳٬۰۰۰٬۰۰۰ ریال"), [300000])
        self.assertEqual(rules.amounts_in(L25_BAD), [])

    def test_a_price_that_is_not_the_shops_is_found(self):
        """آزمون: قیمتی که مالِ فروشگاه نیست پیدا می‌شود."""
        self.assertEqual(rules.price_problems(M25, {300000, 600000}), [])
        self.assertEqual(rules.price_problems("فقط ۳۵۰ هزار تومان", {300000, 600000}), [350000])

    def test_a_price_when_the_shop_has_none_is_found(self):
        """آزمون: قیمت وقتی فروشگاه ندارد پیدا می‌شود."""
        self.assertEqual(rules.price_problems(M25, set()), [300000])


class CallToActionRuleTests(SimpleTestCase):
    """گروهِ آزمون‌های «تماس به قاعدهٔ کنش» — 2 آزمون."""
    def test_the_real_passive_ctas_are_found(self):
        """آزمون: CTA های منفعلِ واقعی پیدا می‌شوند."""
        self.assertIsNotNone(rules.cta_problem(CTA19))
        self.assertIsNotNone(rules.cta_problem("برنامه خود را با ۲۵ توکن ساخته شود. 🔗"))
        self.assertIsNotNone(rules.cta_problem("لینک در بایو است."))

    def test_commands_pass(self):
        """آزمون: فرمان‌ها رد نمی‌شوند."""
        for cta in (
            "با چغر، چغرتر شو", "همین حالا برنامه‌ات را بساز 🚀", "برای سفارش پیام بدهید.",
            "روی لینک بایو بزنید", "", "کلیک کنید!",
        ):
            self.assertIsNone(rules.cta_problem(cta), cta)


class SimilarityRuleTests(SimpleTestCase):
    """گروهِ آزمون‌های «قاعدهٔ شباهت» — 3 آزمون."""
    def test_the_real_medium_and_long_that_were_one_paragraph(self):
        """آزمون: «متوسط» و «بلند»ِ واقعی که یک بند بودند."""
        self.assertTrue(rules.too_similar(M20, L20))

    def test_texts_that_say_different_things_pass(self):
        """آزمون: متن‌هایی که چیزِ متفاوت می‌گویند رد نمی‌شوند."""
        self.assertFalse(rules.too_similar(M19, L19))
        self.assertFalse(rules.too_similar(M25, L25_BAD))

    def test_short_texts_are_never_compared(self):
        """آزمون: متن‌های کوتاه هرگز مقایسه نمی‌شوند."""
        self.assertFalse(rules.too_similar("برنامه بساز", "برنامه بساز"))


class ValidateCaptionsTests(SimpleTestCase):
    """گروهِ آزمون‌های «زیرنویس‌های اعتبارسنجی» — 11 آزمون."""
    def run_validate(self, caption, **kwargs):
        """اعتبارسنجیِ کپشن را اجرا می‌کند.
        ورودی: caption، **kwargs؛ خروجی: tuple (3 مقدار).
        """
        parsed = {"captions": [caption]}
        ok, problems = validate_captions(parsed, {caption["platform"]}, **kwargs)
        return ok, problems, parsed["captions"][0]

    def test_hashtags_and_emoji_are_fixed_in_place_and_the_answer_stays_valid(self):
        """آزمون: هشتگ و ایموجی در جا درست می‌شوند و پاسخ معتبر می‌ماند."""
        ok, problems, fixed = self.run_validate(
            item(short=S19, long=L19, hashtags=TAGS19 + TAGS25 + ["x1", "x2", "x3"]),
        )
        self.assertTrue(ok, problems)
        self.assertLessEqual(len(fixed["hashtags"]), 8)
        self.assertEqual(fixed["hashtags"].count("چغر"), 1)
        total = sum(rules.count_emoji(fixed[key]) for key in ("short", "medium", "long", "cta"))
        self.assertLessEqual(total, 4)
        self.assertEqual(rules.count_emoji(fixed["long"]), 1)  # 🧠🏋️‍♂️🥗 stacked -> one

    def test_hashtags_sent_as_one_string_are_split_into_tags(self):
        """آزمون: هشتگِ فرستاده‌شده به‌صورتِ یک رشته به تگ‌ها شکسته می‌شود."""
        _ok, _p, fixed = self.run_validate(item(hashtags="#چغر #برنامه_ورزشی #چغر"))
        self.assertEqual(fixed["hashtags"], ["چغر", "برنامه_ورزشی"])
        _ok, _p, fixed = self.run_validate(item(hashtags="مربی، ورزشکار"))
        self.assertEqual(fixed["hashtags"], ["مربی", "ورزشکار"])
        _ok, _p, fixed = self.run_validate(item(hashtags=None))
        self.assertEqual(fixed["hashtags"], [])

    def test_linkedin_gets_three_tags_and_no_emoji(self):
        """آزمون: لینکدین سه تگ و بدونِ ایموجی می‌گیرد."""
        ok, _problems, fixed = self.run_validate(
            item("LINKEDIN", short="خط کوتاه 🚀", hashtags=[f"تگ{i}" for i in range(9)]),
        )
        self.assertTrue(ok)
        self.assertEqual(len(fixed["hashtags"]), 3)
        for key in ("short", "medium", "long", "cta"):
            self.assertEqual(rules.count_emoji(fixed[key]), 0, key)

    def test_telegram_gets_two_emoji_in_all(self):
        """آزمون: تلگرام در کل دو ایموجی می‌گیرد."""
        _ok, _p, fixed = self.run_validate(item("TELEGRAM", short="الف 🧠 ب 💪 ج 🚀 د ✨"))
        total = sum(rules.count_emoji(fixed[key]) for key in ("short", "medium", "long", "cta"))
        self.assertEqual(total, 2)

    def test_an_instruction_word_in_a_price_sends_the_call_to_the_next_model(self):
        """آزمون: واژهٔ دستوری در قیمت فراخوانی را به مدلِ بعد می‌فرستد."""
        ok, problems, _ = self.run_validate(item(long=L25_BAD))
        self.assertFalse(ok)
        self.assertTrue(any("نیمفاصله" in p and "long" in p for p in problems), problems)

    def test_on_the_last_attempt_the_draft_is_kept(self):
        """آزمون: در آخرین تلاش پیش‌نویس نگه داشته می‌شود."""
        ok, problems, fixed = self.run_validate(item(long=L25_BAD), strict=False)
        self.assertTrue(ok)
        self.assertEqual(problems, [])
        self.assertIn("نیم‌فاصله", fixed["long"])  # the guard will name it beside the text

    def test_a_passive_cta_is_rejected_strictly(self):
        """آزمون: CTA ِ منفعل سخت‌گیرانه رد می‌شود."""
        ok, problems, _ = self.run_validate(item(cta=CTA19))
        self.assertFalse(ok)
        self.assertTrue(any("cta" in p for p in problems))

    def test_medium_equal_to_long_is_rejected_strictly(self):
        """آزمون: «متوسط» برابرِ «بلند» سخت‌گیرانه رد می‌شود."""
        ok, problems, _ = self.run_validate(item(medium=M20, long=L20))
        self.assertFalse(ok)
        self.assertTrue(any("same paragraph" in p for p in problems))

    def test_a_length_that_was_missing_is_not_blamed_for_being_a_copy(self):
        """آزمون: طولی که خالی بود و جایگزین آن را از بهترین متن پر کرد، «تکراری» شمرده نمی‌شود.

        The fallback copies the best text into an empty length by design."""
        ok, problems, fixed = self.run_validate(item(medium=M20, long=""))
        self.assertTrue(ok, problems)
        self.assertEqual(fixed["long"], fixed["medium"])

    def test_without_a_product_the_price_is_not_checked(self):
        """آزمون: بدونِ محصول قیمت بررسی نمی‌شود."""
        ok, _p, _f = self.run_validate(item(short="فقط ۹۹ هزار تومان"))
        self.assertTrue(ok)

    def test_a_clean_answer_is_untouched(self):
        """آزمون: پاسخِ تمیز دست‌نخورده می‌ماند."""
        ok, problems, fixed = self.run_validate(item())
        self.assertTrue(ok, problems)
        self.assertEqual(fixed["medium"], M19)
        self.assertEqual(fixed["hashtags"], ["چغر"])


class ValidateWithProductTests(TestCase):
    """گروهِ آزمون‌های «اعتبارسنجی با محصول» — 7 آزمون."""
    def setUp(self):
        """آماده‌سازیِ هر آزمون (دادهٔ نمونه، کلاینت API، تنظیمات)."""
        self.owner = User.objects.create_user("cap-owner", password="x")
        self.store = Store.objects.create(owner=self.owner, name="چغر آزمون")
        self.single = Product.objects.create(
            store=self.store, name="برنامهٔ تکی", price=300000, currency="IRT",
        )
        Product.objects.create(store=self.store, name="هر دو برنامه", price=600000, currency="IRT")

    def validate(self, caption, **kwargs):
        """اعتبارسنجیِ کپشن را با محصول اجرا می‌کند.
        ورودی: caption، **kwargs؛ خروجی: tuple (2 مقدار).
        """
        parsed = {"captions": [caption]}
        ok, problems = validate_captions(parsed, {"INSTAGRAM"}, product=self.single, **kwargs)
        return ok, problems

    def test_the_shops_own_prices_pass(self):
        """آزمون: قیمت‌های خودِ فروشگاه رد نمی‌شوند."""
        ok, problems = self.validate(item(short=S19, medium=M25, long="یک برنامه ۳۰۰ هزار تومان، هر دو ۶۰۰ هزار تومان است. "
                                          "برای شروع کافی است اطلاعات ورزشکار را وارد کنید و چند لحظه صبر کنید."))
        self.assertTrue(ok, problems)

    def test_a_price_nobody_set_is_rejected_strictly_and_kept_leniently(self):
        """آزمون: قیمتی که کسی نگذاشته سخت‌گیرانه رد و آسان‌گیرانه نگه داشته می‌شود."""
        caption = item(short="فقط ۳۵۰ هزار تومان")
        ok, problems = self.validate(caption)
        self.assertFalse(ok)
        self.assertTrue(any("350000" in p for p in problems), problems)
        ok, problems = self.validate(item(short="فقط ۳۵۰ هزار تومان"), strict=False)
        self.assertTrue(ok)

    def test_a_price_quoted_by_the_product_description_is_allowed(self):
        """آزمون: قیمتی که توضیحِ محصول آورده مجاز است."""
        self.single.description = "پکیج ویژه ۴۵۰ هزار تومان برای هفتهٔ اول"
        self.single.save()
        ok, problems = self.validate(item(short="پکیج ویژه ۴۵۰ هزار تومان"))
        self.assertTrue(ok, problems)

    def test_the_price_before_a_discount_and_a_threshold_in_the_store_text_are_real(self):
        """آزمون: قیمتِ پیش از تخفیف و آستانهٔ متنِ فروشگاه واقعی‌اند."""
        self.single.compare_at_price = 400000
        self.single.save()
        self.store.description = "ارسال رایگان برای خرید بالای ۵۰۰ هزار تومان"
        self.store.save()
        ok, problems = self.validate(item(short="قبلاً ۴۰۰ هزار تومان، حالا ۳۰۰ هزار تومان"))
        self.assertTrue(ok, problems)
        ok, problems = self.validate(item(short="ارسال رایگان بالای ۵۰۰ هزار تومان"))
        self.assertTrue(ok, problems)

    def test_an_instruction_word_the_shop_really_uses_is_not_a_leak(self):
        """آزمون: واژهٔ دستوری که فروشگاه واقعاً دارد نشت نیست."""
        text = "کتابخانهٔ پرامپت برای مربی‌ها"
        ok, _problems = self.validate(item(short=text))
        self.assertFalse(ok)  # this shop sells fitness plans: the word is a slip
        self.single.name = "کتابخانهٔ پرامپت"
        self.single.save()
        ok, problems = self.validate(item(short=text))
        self.assertTrue(ok, problems)

    def test_recent_ctas_are_shown_to_the_prompt_once_each(self):
        """آزمون: CTA های اخیر یک بار به پرامپت نشان داده می‌شوند."""
        for cta in ("همین حالا بساز", "همین حالا بساز", "پیام بدهید", ""):
            Caption.objects.create(
                store=self.store, product=self.single, platform="INSTAGRAM",
                short_text="x", cta=cta,
            )
        self.assertEqual(_recent_ctas(self.store), ["پیام بدهید", "همین حالا بساز"])
        text = prompts.build_captions_prompt(
            self.single, None, ["INSTAGRAM"], "", "", avoid_ctas=["همین حالا بساز"],
        )
        self.assertIn("already used", text)
        self.assertIn("همین حالا بساز", text)
        self.assertNotIn("already used", prompts.build_captions_prompt(
            self.single, None, ["INSTAGRAM"], "", "",
        ))

    def test_the_prompt_no_longer_contains_the_word_that_leaked(self):
        """آزمون: پرامپت دیگر واژه‌ای را که نشت کرده نمی‌دارد."""
        text = prompts.build_captions_prompt(self.single, None, ["INSTAGRAM"], "", "")
        self.assertNotIn("«نیم‌فاصله»", text)
        self.assertNotIn("«نیم‌فاصله»", text)
        self.assertEqual(prompts.CAPTIONS_PROMPT_VERSION, "12")

    def test_a_news_caption_tells_the_news_and_names_its_source(self):
        """مدل خبر را گرفت و کپشنِ «نظم داشته باشید» نوشت ⇒ یافته ثبت و تیترِ واقعی با منبع بالای متن می‌آید؛ متنِ درست فقط منبع می‌گیرد."""
        row = {"title": "نخستین طلای والیبال ایران در جهان", "publisher": "مهر", "published": "2026-12-26T08:00:00+00:00", "summary": ""}
        plain = {"captions": [item(medium="هر روز سرِ یک ساعتِ مشخص تمرین کنید تا عادت شود.")]}
        prompts.validate_captions(plain, {"INSTAGRAM"}, strict=False, news=[row])
        got = plain["captions"][0]
        self.assertTrue(got["medium"].startswith("نخستین طلای والیبال ایران در جهان\n(منبع: مهر، ۵ دی)"), got["medium"])
        self.assertTrue([w for w in plain["weak"] if "news" in w])
        told = {"captions": [item(medium="والیبالِ ایران نخستین طلای جهان را گرفت؛ پشتِ آن تمرینِ پیوسته بود.")]}
        prompts.validate_captions(told, {"INSTAGRAM"}, strict=False, news=[row])
        self.assertIn("(منبع: مهر، ۵ دی)", told["captions"][0]["medium"])
        self.assertFalse([w for w in told["weak"] if "news" in w])


def _answer(**over):
    """پاسخِ نمونه‌ای از مدل با یک کپشن.
    ورودی: **over؛ خروجی: dict با کلیدهای captions.
    """
    return {"captions": [item(**over)]}


class CaptionTaskEnforcementTests(TestCase):
    """آزمون‌های قاعده‌های کپشن داخلِ تسکِ واقعی: تلاشِ دوباره، سپس نگه‌داشتنِ پیش‌نویس با هشدار.

    The rules inside the real task: retry, then keep the draft with warnings."""

    def setUp(self):
        """آماده‌سازیِ هر آزمون (دادهٔ نمونه، کلاینت API، تنظیمات)."""
        self.owner = User.objects.create_user("cap-task", password="x")
        self.store = Store.objects.create(owner=self.owner, name="چغر آزمون ۲")
        self.product = Product.objects.create(
            store=self.store, name="برنامهٔ تکی", price=300000, currency="IRT",
        )

    def run_task(self, answers):
        """تسکِ کپشن را با پاسخ‌های مدل اجرا می‌کند.
        ورودی: answers؛ خروجی: tuple (2 مقدار).
        اثر: نوشتن در دیتابیس؛ مدل‌ها: Job؛ فراخوانی‌ها: objects.create، job.refresh_from_db،
        patch، generate_captions_task.apply.
        """
        job = Job.objects.create(store=self.store, type=Job.Type.CAPTION_GENERATION)
        with patch("apps.content.tasks.text_provider") as provider, \
                patch("apps.content.tasks.models_for", return_value=["model-a", "model-b"]), \
                patch("apps.ai.services.gpu.unload_ollama_models"):
            provider.return_value.generate_json.side_effect = [(a, "{}") for a in answers]
            generate_captions_task.apply(args=(job.id, self.product.id, ["INSTAGRAM"], "", ""))
            calls = provider.return_value.generate_json.call_count
        job.refresh_from_db()
        return job, calls

    def test_a_bad_first_answer_is_replaced_by_the_next_models_good_one(self):
        """آزمون: پاسخِ اولِ بد با پاسخِ خوبِ مدلِ بعد جایگزین می‌شود."""
        job, calls = self.run_task([_answer(long=L25_BAD), _answer(cta="همین حالا برنامه‌ات را بساز")])
        self.assertEqual(job.state, Job.State.COMPLETED, job.error)
        self.assertEqual(calls, 2)
        caption = Caption.objects.get()
        self.assertNotIn("نیم‌فاصله", caption.long_text)

    def test_when_every_model_slips_the_owner_still_gets_a_draft_with_warnings(self):
        """آزمون: وقتی همهٔ مدل‌ها لغزیدند مالک هنوز یک پیش‌نویس با هشدار می‌گیرد."""
        bad = dict(
            short=S19, medium="فقط ۳۰۰ هزار تومان", long=L25_BAD, cta=CTA19, hashtags=TAGS19 + TAGS25,
        )
        job, calls = self.run_task([_answer(**bad), _answer(**bad)])
        self.assertEqual(job.state, Job.State.COMPLETED, job.error)
        self.assertEqual(calls, 3)
        caption = Caption.objects.get()
        # fixed in place whatever the attempt
        self.assertLessEqual(len(caption.hashtags), 8)
        self.assertEqual(rules.count_emoji(caption.short_text), 1)
        # and the guard's findings are stored with the job
        warnings = job.result["warnings"]
        self.assertIn(str(caption.id), {str(k) for k in warnings})
        self.assertTrue(list(warnings.values())[0])

    def test_a_clean_answer_has_no_warnings_entry_for_the_caption(self):
        """آزمون: پاسخِ تمیز برای آن کپشن ردیفِ هشدار ندارد."""
        # no price in the text: `caption_guard` (rightly) asks the owner to check any price it finds
        clean = (
            "برنامهٔ ورزشی یا غذایی ورزشکار را فقط با وارد کردن اطلاعاتش بسازید. "
            "خروجی یک فایل آمادهٔ چاپ است و مربی می‌تواند آن را همان لحظه به ورزشکار بدهد."
        )
        job, calls = self.run_task([_answer(medium="برنامه‌ات را در کمتر از یک دقیقه پیش‌نویس کن.", long=clean)])
        self.assertEqual(job.state, Job.State.COMPLETED, job.error)
        self.assertEqual(calls, 1)
        self.assertEqual(job.result["warnings"], {})

    def test_the_same_opening_line_as_an_earlier_draft_is_warned_at_generation_too(self):
        """آزمون: هشدارِ «جملهٔ آغازِ تکراری» در نتیجهٔ ذخیره‌شدهٔ کار هم می‌آید، نه فقط در پنل.

        The panel's serializer warns about a repeated hook; the stored job result must say the same."""
        Caption.objects.create(
            store=self.store, product=self.product, platform="INSTAGRAM", short_text="کوتاه و روشن!",
        )
        job, _calls = self.run_task([_answer()])
        self.assertEqual(job.state, Job.State.COMPLETED, job.error)
        caption = Caption.objects.order_by("-id").first()
        messages = job.result["warnings"][str(caption.id)] if str(caption.id) in job.result["warnings"]             else job.result["warnings"][caption.id]
        self.assertTrue(any("جملهٔ آغازین" in m for m in messages), messages)


class PointsTests(SimpleTestCase):
    """کپشنِ آموزشی خودِ نکته را دارد و فهرستش در اینستاگرام درست دیده می‌شود (نمونه‌ها: کپشن‌های ۴۵ و ۴۶ چغر، دورِ پنجم)."""

    POINTS = ["شب قبل کفش و لباسِ تمرین را کنارِ در بگذارید.", "روزهای تمرین را از اولِ هفته در تقویم بنویسید.", "بعد از هر جلسه یک خط از حالِ بدنتان یادداشت کنید."]

    def test_markdown_list_becomes_real_bullets(self):
        """«* نکته» و «**مهم**» در شبکهٔ اجتماعی همان‌طور خام دیده می‌شود."""
        self.assertEqual(rules.tidy_lines("چطور:\n* اول\n- دوم\n**مهم** است"), "چطور:\n• اول\n• دوم\nمهم است")

    def test_dropped_list_emoji_leaves_a_bullet(self):
        """سقفِ ایموجی نشانهٔ سطرهای بعدی را برمی‌داشت و سطر با یک فاصلهٔ اضافه می‌ماند."""
        out = rules.limit_emoji("به هدفت برس.\n✅ هدف‌گذاری دقیق\n✅ نظم روزانه\n✅ خوابِ کافی\nثبت‌نام کنید!", 1)
        self.assertEqual(out, "به هدفت برس.\n• هدف‌گذاری دقیق\n• نظم روزانه\n• خوابِ کافی\nثبت‌نام کنید!")

    def test_labels_are_replaced_by_the_points(self):
        """فهرستِ برچسب‌ها جای خودش را به نکته‌ها می‌دهد؛ اول و آخرِ متن می‌ماند."""
        out = rules.with_points("عادت با قدمِ کوچک ساخته می‌شود.\n* نظم روزانه\n* اهمیتِ خواب\nثبت‌نام کنید!", self.POINTS)
        self.assertEqual(out.split("\n"), ["عادت با قدمِ کوچک ساخته می‌شود.", *(f"• {p}" for p in self.POINTS), "ثبت‌نام کنید!"])

    def test_text_that_has_the_points_is_untouched(self):
        """متنی که نکته‌ها را گفته دوباره‌گویی نمی‌شود؛ وعدهٔ «یادتان می‌دهیم» نکته نیست."""
        text = "سه کار: " + " ".join(self.POINTS)
        self.assertEqual(rules.with_points(text, self.POINTS), text)
        self.assertEqual(rules.clean_points(["\n".join(self.POINTS)]), self.POINTS)          # هر سه در یک رشته
        self.assertEqual(rules.clean_points(["چغر یاد می‌دهد چطور هدف‌گذاری کنید", "نظم روزانه", self.POINTS[0]]), [])


class TipsNotShopTalkTests(SimpleTestCase):
    """کپشنِ آموزشی خودِ نکته را می‌دهد، نه «چغر به شما کمک می‌کند»."""

    POINTS = ["هر روز یک زمانِ ثابت برای تمرین بگذارید و به آن پایبند باشید.", "پیش از خواب، وسایلِ تمرینِ فردا را کنارِ در بگذارید."]

    def test_saying_it_matters_is_not_a_tip(self):
        """کپشنِ ۷۵ چغر: «داشتن یک برنامهٔ منظم بسیار مهم است» جای نکته نشسته بود."""
        hollow = "برای پیشرفت در ورزش، داشتن یک برنامهٔ منظم و مشخص بسیار مهم است."
        real = "هر شب ساعتِ تمرینِ فردا را روی کاغذ بنویسید."
        self.assertFalse(rules.is_tip(hollow))
        self.assertTrue(rules.is_tip(real))
        self.assertFalse(rules.is_tip("همین حالا در چغر برنامهٔ خودتان را بسازید.", "چغر"))
        self.assertIn(real, rules.with_a_tip(f"امروز تمرین دارید؟ {hollow}", [hollow, real]))
        self.assertNotIn("مهم است", rules.with_a_tip(f"امروز تمرین دارید؟ {hollow}", [hollow, real]))
        self.assertNotIn("مهم است", rules.only_tips(f"• {hollow}\n• {real}\n• بعد از تمرین دو دقیقه آرام راه بروید."))

    def test_shop_talk_leaves_the_list_when_two_tips_stay(self):
        long = "تیترِ خبر\n• چغر با ارائهٔ محتوا به مربیان کمک می‌کند تا پیش بروند.\n• " + "\n• ".join(self.POINTS)
        self.assertNotIn("چغر", rules.only_tips(long))
        self.assertIn(self.POINTS[1], rules.only_tips(long))
        short = "• چغر به شما کمک می‌کند.\n• " + self.POINTS[0]
        self.assertEqual(rules.only_tips(short), short)

    def test_the_medium_text_gets_a_real_tip(self):
        text = "والیبالِ نوجوانان قهرمانِ جهان شد. چغر به شما کمک می‌کند تا به نتیجه برسید. منبع: مهر"
        out = rules.with_a_tip(text, self.POINTS)
        self.assertNotIn("کمک می‌کند", out)
        self.assertIn("منبع: مهر", out)
        self.assertTrue(out.endswith("• " + self.POINTS[1]))
        self.assertEqual(rules.with_a_tip(out, self.POINTS), out)

    def test_worn_out_phrase_is_found(self):
        self.assertTrue(rules.cliche("تمرین منظم، کلید موفقیت است."))
        self.assertEqual(rules.cliche("کلیدِ برق را خاموش کنید."), "")

    def test_the_call_to_action_inside_the_text_fills_the_empty_box(self):
        text = "پاشش یکنواخت در فشارِ پایین. برای استعلام قیمت، همین حالا از طریق واتساپ پیام بدهید: ۰۹۱۹۹۱۲۲۵۱۷"
        self.assertEqual(rules.cta_in(text), "برای استعلام قیمت، همین حالا از طریق واتساپ پیام بدهید: ۰۹۱۹۹۱۲۲۵۱۷")
        self.assertEqual(rules.cta_in("ورودیِ آن ۱٫۵ اینچ است."), "")

    def test_a_glued_shop_word_is_cut(self):
        from apps.content import hashtags

        self.assertEqual([hashtags.repair(t) for t in ("صرفهجویی", "شیرآلات", "آبیاری", "بهرهوری")], ["صرفه_جویی", "شیرآلات", "آبیاری", "بهره_وری"])

    def test_an_invented_technical_difference_is_a_claim(self):
        """«BBL برای فشارِ کم» در دادهٔ شیرِ انشعاب نیست؛ در آبپاش «فشارهای پایین» هست و می‌ماند."""
        valve = rules.normalize("شیر انشعاب لی فلت. سایز (mm): 20، 16. مدل: BBL، RB")
        sprinkler = rules.normalize("آبپاش. سایز (in) 1 1/2. عملکرد حرفه‌ای در فشارهای پایین، کاهش هزینه برق موتور")
        self.assertTrue(rules.claim_problem("مدل BBL برای سیستم‌های آبیاری با فشار کم مناسب است.", valve))
        self.assertTrue(rules.claim_problem("وزن سبک این شیر نصبش را آسان می‌کند.", valve))
        self.assertEqual(rules.claim_problem("در فشارهای پایین هم خوب کار می‌کند.", sprinkler), "")
        self.assertEqual(rules.claim_problem("تمرین با فشار کم شروع شود.", rules.normalize("برنامهٔ تمرینی آنلاین")), "")

    def test_the_call_to_action_goes_after_the_list(self):
        text = "شیر انشعاب در دو سایز. برای استعلام قیمت پیام بدهید.\n• سایز ۱۶\n• سایز ۲۰"
        self.assertEqual(rules.cta_last(text), "شیر انشعاب در دو سایز.\n• سایز ۱۶\n• سایز ۲۰\nبرای استعلام قیمت پیام بدهید.")
        self.assertEqual(rules.cta_last(rules.cta_last(text)), rules.cta_last(text))


class ForeignNumberTests(SimpleTestCase):
    """عددِ کالای دیگر در دعوتِ پایانی نمی‌آید (کپشنِ ۹۹ چغر)."""

    def test_an_offer_of_another_product_does_not_stay_at_the_end_of_the_text(self):
        """«۵۰ توکن را تهیه کنید» از دعوت برداشته می‌شد ولی تهِ متنِ بلند می‌ماند (کپشنِ واقعیِ چغر، ۱۴۰۵/۱۰/۰۹)."""
        long = "تمرین، هدف، ریکاوری\n• هدف‌گذاری مسیر را روشن می‌کند.\nبرای ساختن برنامه‌ی تمرینی اختصاصی خود، همین حالا ۵۰ توکن را تهیه کنید!"
        out = rules.without_foreign_call(long, "محتوای آموزشی", rules.PLAIN_CTA)
        self.assertNotIn("توکن", out)
        self.assertTrue(out.endswith(rules.PLAIN_CTA))
        self.assertEqual(rules.without_foreign_call(long, "بستهٔ ۵۰ توکن", rules.PLAIN_CTA), long)                # کالای خودش است
        tip = "هر شب ۱۰ دقیقه راه بروید."
        self.assertEqual(rules.without_foreign_call(tip, "", rules.PLAIN_CTA), tip)                                # نکته است، نه فروش
        self.assertEqual(rules.shop_call("قیمتِ جدا ندارد؛ دعوت به ثبت‌نامِ رایگان در panel.chagher.ir. ادعای پزشکی ممنوع."), "دعوت به ثبت‌نامِ رایگان در panel.chagher.ir")
        self.assertEqual(rules.shop_call("ادعای پزشکی ممنوع."), "")

    def test_only_the_products_own_numbers(self):
        cta = "برای ساختن برنامهٔ ورزشکارانتان، همین حالا ۵۰ توکن را تهیه کنید!"
        self.assertEqual(rules.foreign_number(cta, "محتوای آموزشیِ توسعهٔ فردی"), "50")
        self.assertEqual(rules.foreign_number(cta, "بستهٔ ۵۰ توکن، ۶۰۰٬۰۰۰ تومان"), "")
        self.assertEqual(rules.foreign_number("با ۶۰۰ هزار تومان شروع کنید", "{600000} قیمت ۶۰۰ هزار تومان"), "")
        self.assertEqual(rules.foreign_number("به 09121234567 پیام بدهید", ""), "")
        self.assertIsNone(rules.cta_problem(rules.PLAIN_CTA))
