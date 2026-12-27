"""مجریِ سه‌بعدی: نور از بدنش رد نشود، لباسش برای فروشگاه مناسب باشد و دستش محصول را درست بگیرد (بازبینیِ ۱۴۰۵/۱۰/۰۶ با رندرِ واقعی).

ایرادهایی که دیده شد: لبهٔ نورِ پس‌زمینه یک نوارِ سوخته روی شانه می‌انداخت، لباسِ مجری نشانِ یک برندِ دیگر داشت یا کوتاه بود، انگشت‌ها به پشتِ دست خم
می‌شدند و قابِ «برداشتن» دست و میز را نشان نمی‌داد. بلندر در آزمون نیست؛ هندسه از روی خودِ manifest ها حساب می‌شود.
"""
# ── نقشهٔ فایل ──
# کلاس‌های آزمون: LightTests (نورِ سطحی و بدن)، ClothesTests (لباس)، HandsShotTests (قابِ دست)، HonestTemplateTests (بی تجربهٔ ساختگی)، HoldTests (گرفتن از لبه و از تنهٔ باریک، انگشت‌ها)، BodyAndTableTests (قد، میز، ژستِ قالب‌ها)، FaceTests (لبخندِ پایه)
import json
import math
from pathlib import Path
from types import SimpleNamespace

from django.conf import settings
from django.test import SimpleTestCase

from .tests_real_product import engine, pure

ROOTS = [Path(settings.UP3D_ROOT), Path(settings.BASE_DIR).parent / "processing"]
AIM = {"face": 1.5, "chest": 1.25, "waist": 1.0, "product": 0.95, "backdrop": 1.2, "floor": 0.0, "stage": 0.16, "stage_top": 0.32}
PRODUCT_ONLY = {"studio_softbox"}               # نورِ صحنهٔ محصول؛ مجری در آن نمی‌ایستد
# لباس‌هایی که نشان یا نوشتهٔ یک برندِ دیگر دارند یا برای تبلیغِ فروشگاهِ ایرانی مناسب نیستند
NEVER = ("male_casualsuit02", "male_casualsuit04", "male_casualsuit06", "female_casualsuit01", "female_casualsuit02", "sportsuit01")


def manifests(kind):
    """همهٔ manifest های یک نوعِ دارایی در هر دو رونوشت؛ خروجی: list از (مسیر، dict)."""
    return [(f, json.loads(f.read_text(encoding="utf-8"))) for r in ROOTS for f in sorted((r / "assets" / kind).glob("*/manifest.json"))]


def unit(v):
    """بردارِ یکه."""
    size = math.sqrt(sum(a * a for a in v))
    return [a / size for a in v]


def cross(a, b):
    """ضربِ خارجی."""
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


def cuts_presenter(lamp):
    """آیا صفحهٔ این نورِ سطحی از جایی که مجری ایستاده رد می‌شود؟ (همان جای‌گذاریِ lighting.build)؛ خروجی: bool."""
    turn, rise, far = math.radians(lamp.get("azimuth", 0)), math.radians(lamp.get("elevation", 30)), lamp.get("distance", 2.0)
    aim = [0, 2.0, 1.2] if lamp.get("target") == "backdrop" else [0, 0, AIM.get(lamp.get("target", "face"), 1.4)]
    at = lamp.get("position") or [aim[0] + math.sin(turn) * math.cos(rise) * far, aim[1] - math.cos(turn) * math.cos(rise) * far, aim[2] + math.sin(rise) * far]
    n = unit([a - b for a, b in zip(aim, at)])
    x = unit(cross(n, [0, 0, 1])) if abs(n[2]) < 0.999 else [1, 0, 0]
    y = cross(x, n)
    wide = lamp.get("size", 1.0)
    tall = lamp.get("size_y", wide * 1.3)
    for i in range(-20, 21):
        for j in range(-20, 21):
            q = [at[k] + x[k] * wide / 2 * i / 20 + y[k] * tall / 2 * j / 20 for k in range(3)]
            if abs(q[0]) < 0.75 and abs(q[1]) < 0.3 and 0 <= q[2] <= 1.95:
                return True
    return False


class FaceTests(SimpleTestCase):
    """چهرهٔ مجری در تبلیغ دوستانه است (فیلمِ آبپاش، ۱۴۰۵/۱۰/۰۶: چهرهٔ خام اخمو و نگران بود)."""

    def test_the_resting_face_smiles_even_while_speaking(self):
        """لبخندِ پایه هنگامِ حرف‌زدن هم دیده می‌شود و ابروی میانی (حالتِ نگران) در آن نیست؛ در هر دو رونوشتِ موتور."""
        import re

        for root in ROOTS:
            warm = json.loads((root / "engine/rigs/mpfb_default.json").read_text(encoding="utf-8"))["face"]["expressions"]["warm"]
            code = (root / "engine/up3d_engine/face.py").read_text(encoding="utf-8")
            base, speaking = map(float, re.search(r"BASE_SMILE, SPEAKING = ([\d.]+), ([\d.]+)", code).groups())
            self.assertGreater(warm["mouthSmileLeft"] * base * speaking, 0.4, root)
            self.assertNotIn("browInnerUp", warm)


class LightTests(SimpleTestCase):
    """لبهٔ هیچ نوری روی شانه یا سینهٔ مجری نمی‌افتد."""

    def test_no_area_light_cuts_through_the_presenter(self):
        bad = ["%s/%s" % (m["id"], lamp.get("name")) for _f, m in manifests("lighting") if m["id"] not in PRODUCT_ONLY
               for lamp in m.get("rig", []) if lamp.get("type", "AREA") == "AREA" and cuts_presenter(lamp)]
        self.assertEqual(bad, [])

    def test_the_check_really_sees_a_light_inside_the_body(self):
        self.assertTrue(cuts_presenter({"position": [0, 0.2, 1.0], "size": 2.0, "target": "backdrop"}))


class ClothesTests(SimpleTestCase):
    """لباسِ مجری نشانِ برندِ دیگری ندارد و پوشیده است."""

    def test_presenters_never_wear_another_brand_or_a_crop_top(self):
        found = [(f.parent.name, n) for f, m in manifests("characters") for n in NEVER if n in json.dumps(m)]
        self.assertEqual(found, [])

    def test_every_presenter_is_fully_dressed(self):
        for f, m in manifests("characters"):
            for name, wear in [("clothes", m.get("clothes"))] + list((m.get("outfits") or {}).items()):
                wear = wear.get("clothes", []) if isinstance(wear, dict) else wear
                with self.subTest(file=str(f), outfit=name):
                    self.assertTrue(any("suit" in c for c in wear or []), wear)
                    self.assertTrue(any("shoes" in c for c in wear or []), wear)


class HandsShotTests(SimpleTestCase):
    """قابی که چهره، دست‌ها و میز را با هم دارد، در هر دو رونوشت هست و قالبِ معرفی از آن استفاده می‌کند."""

    def test_the_shot_exists_in_both_copies(self):
        same = [m for _f, m in manifests("shots") if m["id"] == "hands"]
        self.assertEqual(len(same), 2)
        self.assertEqual(same[0], same[1])
        self.assertEqual(same[0]["subject"], "actor")

    def test_every_template_picks_the_product_up_in_this_shot(self):
        for r in ROOTS:
            line = [x for x in (r / "up3d" / "templates.py").read_text(encoding="utf-8").splitlines() if "'pick_up'" in x and "bt.beat" in x]
            self.assertTrue(line and all("'hands'" in x for x in line), line)


class HonestTemplateTests(SimpleTestCase):
    """مجریِ ساختگی از زبانِ مشتری حرف نمی‌زند."""

    def test_the_presenter_never_claims_to_have_used_the_product(self):
        for r in ROOTS:
            code = (r / "up3d" / "templates.py").read_text(encoding="utf-8")
            for lie in ("امتحان کردم", "راضی‌ام", "استفاده کردم"):
                self.assertNotIn(lie, code)


class HoldTests(SimpleTestCase):
    """چیزِ تخت (گوشی، کارت) از لبه گرفته می‌شود تا رویش دیده شود؛ بقیه با کفِ دست."""

    def test_flat_things_are_held_by_the_edge(self):
        for path in engine("products.py"):
            held = pure(path, "held_by_edge").held_by_edge
            for dims, edge in (((0.0715, 0.0078, 0.147), True), ((0.085, 0.001, 0.054), True), ((0.066, 0.066, 0.122), False),
                               ((0.12, 0.06, 0.16), False), ((0.2, 0.01, 0.3), False)):
                with self.subTest(file=str(path), dims=dims):
                    self.assertIs(bool(held(SimpleNamespace(dims=dims))), edge)

    def test_a_wide_product_is_held_by_its_narrow_body(self):
        """آبپاشِ دوبازو از نوکِ بازو گرفته می‌شد چون شعاع از پهنای کل می‌آمد."""
        stem = [(i * 0.005 + 0.002, 0.0, 0.03, -0.016, 0.016) for i in range(15)]             # تنهٔ رزوه‌دار تا ۷٫۵ سانت
        stem += [(0.08 + i * 0.005, -0.03, 0.05, -0.01, 0.008) for i in range(3)]              # شانهٔ پهن‌تر، هنوز کمتر از یک مشت
        arms = [(0.095 + i * 0.005, -0.1, 0.1, -0.014, 0.015) for i in range(12)]
        for path in engine("products.py"):
            part = pure(path, "GRIP_MAX", "narrow_part").narrow_part
            x, y, z, half = part(stem + arms, 0.155)
            self.assertAlmostEqual(x, 0.015)
            self.assertLess(half, 0.02)
            self.assertTrue(0.045 <= z < 0.075, z)                          # روی تنه، و آن‌قدر بالا که دست در میز نرود
            self.assertIsNone(part([(i * 0.01, -0.1, 0.1, -0.05, 0.05) for i in range(15)], 0.15))        # جعبهٔ پهن جای باریک ندارد
            self.assertIsNone(part(arms[:1] + stem[:3] + arms, 0.155))               # گردنِ کوتاه‌تر از سه انگشت به کار نمی‌آید

    def test_fingers_are_curled_by_geometry_and_the_eyes_are_limited(self):
        """انگشت‌ها برعکس خم می‌شدند چون جهت با آزمون‌وخطا پیدا می‌شد؛ چشم هم زیرِ پلک می‌رفت."""
        for path in engine("rig.py"):
            code = path.read_text(encoding="utf-8")
            for name in ("def _curl_axes", "def _limit_eye", "def lean_for", "def finger_quats"):
                self.assertIn(name, code)
            preset = pure(path, "FINGER_PRESETS").FINGER_PRESETS["edge"]
            self.assertGreater(min(preset[f] for f in ("index", "middle", "ring", "pinky")), 0.5)
            self.assertLess(preset["thumb"], 0.3)


class BodyAndTableTests(SimpleTestCase):
    """قدِ مجری‌ها طبیعی است و میز تا کمرشان می‌رسد؛ ژستِ قالب‌ها همان ژستِ خودِ موتور است."""

    def test_natural_heights(self):
        """مقدارِ height ِ MakeHuman خطی نیست؛ بازه‌ها با بلندر اندازه گرفته شده (زن ۱٫۶۵–۱٫۷۲، مرد ۱٫۷۷–۱٫۸۳ متر)."""
        fine = {"presenter_f_01": (0.59, 0.63), "presenter_f_02": (0.645, 0.695), "presenter_m_01": (0.525, 0.57)}
        for path, m in manifests("characters"):
            if m["id"] in fine:
                with self.subTest(file=str(path)):
                    lo, hi = fine[m["id"]]
                    self.assertTrue(lo <= m["macro"]["height"] <= hi, m["macro"]["height"])

    def test_the_product_stands_at_waist_height(self):
        """کالا جلوی کمر دیده می‌شود، نه پایین‌تر از کمربند."""
        for path, m in manifests("environments"):
            for name, furn in (m.get("furniture") or {}).items():
                if name in ("table", "counter"):
                    with self.subTest(file=str(path)):
                        self.assertTrue(0.95 <= furn["height"] <= 1.05, furn["height"])
                        self.assertEqual({v["pos"][2] for v in m["surfaces"].values()}, {furn["height"]})

    def test_templates_keep_the_gestures_that_have_fingers(self):
        from up3d.templates import NATURAL_FOR
        self.assertFalse({"thumbs_up", "hand_on_chest", "wave_hello"} & set(NATURAL_FOR))
