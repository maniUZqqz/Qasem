"""رفعِ ایرادهای دورِ دومِ بازبینی (۱۱/۱۷) برای «شخصیتِ برند»:

* نشانیِ دانلودِ هر خروجی (urls.download) از همان مسیری برمی‌آید که کلاینتِ پنل با پیشوندِ /api/v1 صدا می‌زند؛ سرور نشانیِ کامل می‌دهد و پنل پیشوند را می‌بُرد
  (بدونِ برش «/api/v1/api/v1/...» و ۴۰۴ می‌شد) ⇒ این‌جا نشانیِ بُریده‌شده باید با خودِ APIClient (که پیشوند را خودش نمی‌گذارد) دانلود شود؛
* کارتِ ایده وقتی وسیله دارد با ژستی نشان داده می‌شود که وسیله را در دست دارد (ژستِ «سلام» دستِ خالی است)؛
* «کارت»ِ هر شخصیت نیم‌تنهٔ شفافِ پایدار است و با پست/قالب/برگه عوض نمی‌شود؛ با ویرایش کهنه می‌شود و دوباره ساخته می‌شود.
"""
# ── نقشهٔ فایل (خودکار؛ با تغییرِ ساختار به‌روز کنید) ──
# کلاس‌های آزمون: DownloadUrls، ConceptPreviewShowsTheProp، StableCover
# وابسته به: brandchar.concepts، brandchar.engine، brandchar.engine.doc، brandchar.engine.render، brandchar.tests_api
import re

from . import concepts
from .engine import doc as D
from .engine import render as R
from .tests_api import Base


def pay_path(url: str) -> str:
    """همان کاری که apiPath در پنل می‌کند، تا دقیقاً همان مسیری آزموده شود که مرورگر می‌زند."""
    return re.sub(r"^(?:https?://[^/]+)?/api/v1(?=/)", "", url)


class DownloadUrls(Base):
    """کلاسِ «نشانی‌های دانلود» (زیرکلاسِ Base)؛ متدهای عمومی:
    test_every_render_kind_downloads_through_its_urls_download،
    test_doubled_prefix_is_a_404_so_the_strip_is_needed.
    """
    def test_every_render_kind_downloads_through_its_urls_download(self):
        """آزمون: هر نوعِ رندر از نشانیِ دانلودِ خودش دانلود می‌شود."""
        c = self.make()
        cid = c["id"]
        outs = {
            "sticker": self.api.post(f"{self.base}/characters/{cid}/sticker/", {"pose": "wave", "crop": "bust"}, format="json"),
            "sheet": self.api.post(f"{self.base}/characters/{cid}/sheet/", {}, format="json"),
            "pdf": self.api.post(f"{self.base}/characters/{cid}/sheet-pdf/", {}, format="json"),
            "svg": self.api.post(f"{self.base}/characters/{cid}/svg-file/", {"pose": "stand"}, format="json"),
            "shot": self.api.post(f"{self.base}/characters/{cid}/render/", {"pose": "wave", "size": "ig_square"}, format="json"),
        }
        for kind, r in outs.items():
            with self.subTest(kind=kind):
                self.assertIn(r.status_code, (200, 201), r.content)
                url = r.json()["urls"]["download"]
                self.assertTrue(url.startswith("/api/v1/stores/"), url)
                # مرورگر: baseURL=/api/v1 + مسیرِ بُریده‌شده ⇒ دوباره همان نشانی؛ نه /api/v1/api/v1
                self.assertEqual("/api/v1" + pay_path(url), url)
                self.assertNotIn("/api/v1/api/v1", "/api/v1" + pay_path(url))
                dl = self.api.get(url)
                self.assertEqual(dl.status_code, 200, (kind, url))
                body = b"".join(dl.streaming_content) if getattr(dl, "streaming", False) else dl.content
                self.assertGreater(len(body), 200)

    def test_doubled_prefix_is_a_404_so_the_strip_is_needed(self):
        """آزمون: پیشوندِ دوبار ۴۰۴ می‌دهد، پس حذفِ آن لازم است."""
        c = self.make()
        r = self.api.post(f"{self.base}/characters/{c['id']}/sticker/", {"pose": "wave"}, format="json")
        url = r.json()["urls"]["download"]
        self.assertEqual(self.api.get("/api/v1" + url).status_code, 404)


class ConceptPreviewShowsTheProp(Base):
    """کلاسِ «shows پیش‌نمایشِ مفهوم ویژگی» (زیرکلاسِ Base)؛ متدهای عمومی:
    test_preview_pose_holds_the_prop، test_a_dumbbell_concept_really_draws_the_dumbbell،
    test_concept_items_name_the_prop_in_persian.
    """
    def test_preview_pose_holds_the_prop(self):
        """آزمون: ژستِ پیش‌نمایش وسیله را در دست نگه می‌دارد."""
        self.assertEqual(concepts.preview_pose({"prop": "dumbbell"}), "stand")
        self.assertEqual(concepts.preview_pose({"prop": "none"}), "wave")
        self.assertEqual(concepts.preview_pose({}), "wave")

    def test_a_dumbbell_concept_really_draws_the_dumbbell(self):
        """آزمون: ایدهٔ «دمبل» واقعاً دمبل می‌کشد."""
        doc = D.normalize({"name": "مربی", **D.role_look("coach"), "prop": "dumbbell"})
        _img, info = R.sticker(doc, pose=concepts.preview_pose(doc), expression="happy", height_px=420)
        self.assertEqual(info["prop"], "dumbbell")
        _img, info = R.sticker(doc, pose="wave", expression="happy", height_px=420)
        self.assertEqual(info["prop"], "none", "سلام دستِ خالی است؛ برای همین کارتِ ایده نباید با سلام نشان داده شود")

    def test_concept_items_name_the_prop_in_persian(self):
        """آزمون: آیتم‌های ایده وسیله را به فارسی نام می‌برند."""
        r = self.api.post(f"{self.base}/concepts/", {"description": "مربیِ خندانِ موبلند با هدبندِ فیروزه‌ای و دمبل"}, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        for o in r.json()["options"]:
            self.assertEqual(o["prop"], "dumbbell")
            self.assertEqual(o["prop_fa"], "دمبل")
            self.assertTrue(o["preview"].startswith("data:image/png;base64,"))
        r2 = self.api.post(f"{self.base}/concepts/", {"description": "فروشندهٔ خندان با کلاه"}, format="json")
        for o in r2.json()["options"]:                       # نامِ وسیله فقط وقتی هست که وسیله‌ای در دست باشد
            self.assertEqual(bool(o["prop_fa"]), o["prop"] != "none", o)


class StableCover(Base):
    """کلاسِ «پوششِ stable» (زیرکلاسِ Base)؛ متدهای عمومی: cover،
    test_cover_is_the_clean_bust_not_the_newest_render،
    test_cover_goes_stale_after_an_edit_and_is_rebuilt،
    test_cover_endpoint_is_cached_and_refused_for_strangers،
    test_choosing_a_concept_leaves_a_bust_cover.
    """
    def cover(self, cid):
        """جلدِ شخصیت را از API می‌گیرد.
        ورودی: cid؛ خروجی: نتیجهٔ json.
        """
        return self.api.get(f"{self.base}/characters/{cid}/").json()

    def test_cover_is_the_clean_bust_not_the_newest_render(self):
        """آزمون: جلد نیم‌تنهٔ تمیز است نه تازه‌ترین رندر."""
        cid = self.make()["id"]
        self.assertEqual(self.cover(cid)["cover_kind"], "")
        self.assertIsNone(self.cover(cid)["cover"])
        # فقط یک پستِ پرتزئین ⇒ هنوز «کارتِ پایدار» نیست
        self.assertEqual(self.api.post(f"{self.base}/characters/{cid}/render/", {"pose": "wave", "size": "ig_square", "bubble": {"text": "سلام"}}, format="json").status_code, 201)
        self.assertEqual(self.cover(cid)["cover_kind"], "other")
        r = self.api.post(f"{self.base}/characters/{cid}/cover/", {}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        first = r.json()
        self.assertEqual(first["cover_kind"], "bust")
        self.assertTrue(first["cover"])
        # بعد از رندرِ قالب و پستِ تازه کارت همان می‌ماند
        self.assertEqual(self.api.post(f"{self.base}/characters/{cid}/render/", {"pose": "point_up", "size": "story"}, format="json").status_code, 201)
        self.api.post(f"{self.base}/characters/{cid}/sheet/", {}, format="json")
        again = self.cover(cid)
        self.assertEqual(again["cover_kind"], "bust")
        self.assertEqual(again["cover"], first["cover"])

    def test_cover_goes_stale_after_an_edit_and_is_rebuilt(self):
        """آزمون: جلد بعد از ویرایش کهنه می‌شود و دوباره ساخته می‌شود."""
        cid = self.make()["id"]
        first = self.api.post(f"{self.base}/characters/{cid}/cover/", {}, format="json").json()
        self.assertEqual(first["cover_kind"], "bust")
        r = self.api.patch(f"{self.base}/characters/{cid}/", {"doc": {"top": "#d94a3d"}}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        self.assertNotEqual(self.cover(cid)["cover_kind"], "bust")
        fresh = self.api.post(f"{self.base}/characters/{cid}/cover/", {}, format="json").json()
        self.assertEqual(fresh["cover_kind"], "bust")
        self.assertNotEqual(fresh["cover"], first["cover"])

    def test_cover_endpoint_is_cached_and_refused_for_strangers(self):
        """آزمون: نقطهٔ پایانیِ جلد کَش دارد و برای غریبه‌ها رد می‌شود."""
        cid = self.make()["id"]
        a = self.api.post(f"{self.base}/characters/{cid}/cover/", {}, format="json").json()
        b = self.api.post(f"{self.base}/characters/{cid}/cover/", {}, format="json").json()
        self.assertEqual(a["cover"], b["cover"])
        from django.contrib.auth import get_user_model
        from rest_framework.test import APIClient

        stranger = APIClient()
        stranger.force_authenticate(get_user_model().objects.create_user("bc-stranger", password="x"))
        self.assertIn(stranger.post(f"{self.base}/characters/{cid}/cover/", {}, format="json").status_code, (403, 404))

    def test_choosing_a_concept_leaves_a_bust_cover(self):
        """آزمون: انتخابِ ایده نیم‌تنهٔ جلد را می‌گذارد."""
        cid = self.api.post(f"{self.base}/concepts/", {"description": "فروشندهٔ عینکی با کلاه"}, format="json").json()["id"]
        r = self.api.post(f"{self.base}/concepts/{cid}/choose/", {"index": 0}, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual(r.json()["character"]["cover_kind"], "bust")


class RoleAndWordsFitTheBusiness(Base):
    """گروهِ آزمون‌های «شخصیت به کارِ فروشگاه می‌خورد» — 4 آزمون."""

    def test_a_farmer_is_not_a_gym_coach(self):
        """آزمون: توصیفِ کشاورز ⇒ کلاهِ حصیری، بی‌دمبل در هر چهار ایده."""
        options = concepts.rule_options(self.store, "کشاورزِ باتجربه و خوش‌رو", [], logo=False)
        self.assertEqual({o["role"] for o in options}, {"farmer"})
        self.assertEqual({o["doc"]["hat"] for o in options}, {"straw"})
        self.assertNotIn("dumbbell", {o["doc"]["prop"] for o in options})

    def test_words_are_whole_words(self):
        """آزمون: «گل» در «گلخانه»، «فر» در «فروشنده» و «کت» در «شرکت» دیده نمی‌شود؛ جمع و نسبت دیده می‌شود."""
        from apps.common.fatext import has_word

        from . import persona

        self.assertFalse(has_word("کشاورزان و گلخانه‌دارها", "گل"))
        self.assertTrue(has_word("گل‌های رز", "گل"))
        self.assertNotIn("hair", concepts.parse_traits("فروشندهٔ خوش‌برخورد"))
        self.assertNotIn("outfit", concepts.parse_traits("کارمندِ شرکت"))
        self.assertEqual(persona.pick_archetype("آبپاش و اتصالاتِ آبیاری", "برای کشاورز، باغدار و گلخانه")[0], "everyman")
        self.assertEqual(persona.pick_archetype("گل و هدیه")[0], "lover")

    def test_the_title_says_what_is_drawn(self):
        """آزمون: عنوانِ ایدهٔ هوش مصنوعی از ظاهرِ خودش می‌آید و دلیلِ دوکلمه‌ای جایگزین می‌شود."""
        ask = lambda store, prompt: {"concepts": [{"title": "پروانه", "why": "شادی", "traits": {"hat": "cap", "prop": "tablet"}}]}  # noqa: E731
        got = concepts.generate(self.store, "مربیِ جوان", ask=ask)["options"][0]
        self.assertEqual(got["title"], "مربی با کلاهِ لبه‌دار و تبلت")
        self.assertEqual(got["why"], concepts.WHY_AI)

    def test_the_straw_hat_is_drawn_in_both_engines(self):
        """آزمون: کلاهِ حصیری در شخصیتِ برند و ماسکوت تصویر را عوض می‌کند."""
        from apps.mascot.engine import brand as B, parts

        doc = D.normalize({**D.DEFAULTS, "hat": "straw", "hat_colour": "#e3bf6b"})
        bare = D.normalize({**D.DEFAULTS, "hat": "none"})
        self.assertNotEqual(R.sticker(doc)[0].tobytes(), R.sticker(bare)[0].tobytes())
        spec = B.spec_from_brand("farmer", ["#55b947"])
        self.assertEqual(spec["hat"], "straw")
        self.assertTrue(hasattr(parts, "_eyes"))


class TemplateTextsSaySomething(Base):
    """قالبِ پست و استوری بی‌جملهٔ نمونه هم متنِ قابلِ انتشار دارد: نامِ فروشگاه، خطابِ برند و معرفیِ خودش."""

    def test_a_shop_without_sample_lines_gets_its_own_words(self):
        """آزمون: «این را ببین» و «نگاه کن» چاپ نمی‌شود؛ خطابِ «شما» رعایت می‌شود."""
        from apps.brandchar import templates as T

        self.store.name = "اباوان"
        persona = {"summary": "فروشگاهِ آبپاش و اتصالاتِ آبیاری برای مزرعه. هر کالا با جدولِ سایز.", "address": "shoma", "sample_lines": [], "greeting": ""}
        text = {tid: T.defaults(tid, persona, self.store)["bubble"] for tid in T.BY_ID}
        self.assertEqual(text["tip"], "فروشگاهِ آبپاش و اتصالاتِ آبیاری برای مزرعه")
        self.assertIn("اباوان", text["greet"])
        self.assertIn("دارید", text["question"])
        self.assertIn("داری؟", T.defaults("question", {**persona, "address": "to"}, self.store)["bubble"])
        self.assertFalse({"این را ببین", "نگاه کن", "پاسخ را این‌جا می‌گویم", "یادت نره"} & set(text.values()))

    def test_the_brands_own_lines_still_win(self):
        """آزمون: جملهٔ ثبت‌شدهٔ برند بر متنِ پیش‌فرض مقدم است."""
        from apps.brandchar import templates as T

        persona = {"greeting": "سلام! بگو برنامهٔ چه کسی را بنویسیم؟", "sample_lines": [{"situation": "explain", "text": "پیش‌نویس در یک دقیقه"}], "address": "to"}
        self.assertEqual(T.defaults("greet", persona, self.store)["bubble"], persona["greeting"])
        self.assertEqual(T.defaults("tip", persona, self.store)["bubble"], "پیش‌نویس در یک دقیقه")
