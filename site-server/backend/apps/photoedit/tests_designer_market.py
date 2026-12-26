"""طراحِ تبلیغ با کالای تنها (عکسِ شفاف یا زمینهٔ ساده) و عکسِ معمولی: چیزی که مشتری می‌بیند، نه فقط «خطا نداد».

پیش از ۱۴۰۵/۱۰/۰۵ بیشترِ الگوها با عکسِ شفاف (همهٔ عکس‌های یک فروشگاهِ واقعی) زمینهٔ شطرنجی چاپ می‌کردند، نوشته و برچسب روی خودِ کالا می‌افتاد و کالای
مشکی زمینهٔ قرمزِ تصادفی می‌گرفت، در حالی که نمره ۹۶ تا ۱۰۰ بود. این آزمون‌ها همان نتیجهٔ دیدنی را می‌سنجند.
"""
import numpy as np
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image, ImageDraw

from . import services
from .designer import analyze, build, colorx, engine, grid, matte, recipes, render
from .tests import jpeg_file
from .tests_designer import DesignerBase

COPY = {"headline": "آبپاشِ گیربکسی", "subline": "مستقیم از تولیدکننده", "cta": "سفارش در سایت", "price": "", "old_price": "", "discount": "", "badge": ""}
TEXT_KINDS = ("text",)


def lone_item(w=760, h=620, color=(28, 28, 30)) -> Image.Image:
    """کالای بی‌زمینهٔ نامتقارن: بدنه پایینِ چپ، بازوی مایل تا بالای راست (مثلِ آبپاش)."""
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rectangle([w * 0.12, h * 0.40, w * 0.42, h * 0.92], fill=(*color, 255))
    d.line([w * 0.36, h * 0.48, w * 0.90, h * 0.12], fill=(*color, 255), width=int(h * 0.09))
    return im


class MarketBase(DesignerBase):
    """عکسِ شفاف در کتابخانه و ساختِ یک الگو با همان مسیرِ واقعی (engine.create ⇒ engine.run)."""

    def png(self, img):
        """عکسِ شفاف را مثلِ آپلودِ کاربر به کتابخانه می‌برد."""
        return services.add_upload(self.store, self.owner, SimpleUploadedFile("item.png", jpeg_file(img, "item.png", "PNG").getvalue(), content_type="image/png"), "آبپاش")

    def run_recipe(self, asset, recipe, fmt="", **copy):
        """یک طرح بی هوش مصنوعی؛ ⇐ (نتیجهٔ ساخت، تصویرِ نهایی)."""
        d = engine.create(self.store, self.owner, asset, {"recipe": recipe, "copy": {**COPY, **copy}, "use_ai": False, "variants": 1, "quality": "fast", "format": fmt})
        engine.run(d.pk)
        d.refresh_from_db()
        self.assertEqual(d.state, "READY", d.error)
        v = d.variants[0]
        b = build.build(asset, v["plan"], user=self.owner)
        with Image.open(self.media / v["preview_rel"]) as im:
            return b, im.convert("RGB")

    def ink_under(self, b, rect):
        """چه سهمی از مستطیل را خودِ کالا گرفته است."""
        layer = next(x for x in b["state"]["layers"] if b["meta"].get(x["id"], {}).get("kind") == "product")
        x0, y0, x1, y1 = b["product_box"]
        with Image.open(services.abs_path(services.PhotoAsset.objects.get(pk=layer["src"]["asset"]).original)) as im:
            a = np.asarray(im.convert("RGBA").getchannel("A"), np.float32) / 255
        h, w = a.shape
        ys = (np.linspace(rect[1], rect[3], 40) - y0) / (y1 - y0) * h
        xs = (np.linspace(rect[0], rect[2], 40) - x0) / (x1 - x0) * w
        hit = [a[int(y), int(x)] for y in ys for x in xs if 0 <= y < h and 0 <= x < w]
        return sum(hit) / 1600


class LoneProductTests(MarketBase):
    """عکسِ شفاف: صحنهٔ تازه، کالای کامل، هیچ نوشته‌ای روی کالا."""

    def test_nothing_covers_the_product_in_any_recipe(self):
        """در همهٔ الگوهای نوشته‌دار، نوشته، نوار و برچسب کنارِ کالا می‌نشینند و خودِ کالا کامل و درشت می‌ماند."""
        a = self.png(lone_item())
        for recipe, extra in (("product_ad", {}), ("sale_banner", {"discount": "20"}), ("new_arrival", {}), ("price_tag", {"price": "۲۵۰۰۰۰۰ تومان", "discount": "10"}), ("caption", {})):
            for fmt in ("square", "wide"):
                with self.subTest(recipe=recipe, fmt=fmt):
                    b, _im = self.run_recipe(a, recipe, fmt, **extra)
                    x0, y0, x1, y1 = b["product_box"]
                    self.assertGreaterEqual(min(x0, y0), -0.001)
                    self.assertLessEqual(max(x1, y1), 1.001)
                    self.assertGreater(max(x1 - x0, y1 - y0), 0.36)
                    for m in b["meta"].values():
                        r = m.get("bbox") if m.get("kind") == "text" else m.get("rect") if m.get("kind") in ("badge", "shape") else None
                        if r:
                            self.assertLess(self.ink_under(b, r), 0.13, (m["kind"], r))

    def test_background_is_a_real_scene_not_a_checkerboard(self):
        """گوشه‌های تصویر یک‌دست و رنگی‌اند (نه خانهٔ شطرنجیِ خاکستری و سفید)."""
        a = self.png(lone_item())
        for recipe in ("sale_banner", "new_arrival", "price_tag", "caption", "before_after"):
            _b, im = self.run_recipe(a, recipe, "square", price="۱۰۰۰ تومان" if recipe == "price_tag" else "")
            px = np.asarray(im)[-60:, -60:].astype(int)
            self.assertLess(px.std(axis=(0, 1)).max(), 6, recipe)

    def test_before_and_after_sit_on_the_same_white(self):
        """«قبل» سیاه نمی‌شود: هر دو نیمه روی سفیدند و برچسبشان روی کالا نیست."""
        b, im = self.run_recipe(self.png(lone_item()), "before_after", "square")
        px = np.asarray(im)
        self.assertGreater(px[-40:, 20:60].mean(), 244)
        self.assertGreater(px[-40:, -60:-20].mean(), 244)
        for m in b["meta"].values():
            if m.get("kind") == "text":
                self.assertLess(self.ink_under(b, m["bbox"]), 0.05)

    def test_band_wraps_its_own_text(self):
        """نوارِ حراج از نوشته‌هایش بزرگ‌تر است و هر دو خط داخلِ آن‌اند."""
        b, _im = self.run_recipe(self.png(lone_item()), "sale_banner", "square", discount="20")
        band = next(m["rect"] for m in b["meta"].values() if m.get("kind") == "shape")
        texts = [m["bbox"] for m in b["meta"].values() if m.get("kind") == "text" and m.get("role") in ("display", "sub")]
        self.assertEqual(len(texts), 2)
        for t in texts:
            self.assertTrue(band[0] <= t[0] and band[1] < t[1] and t[2] <= band[2] and t[3] < band[3], (band, t))

    def test_wide_frame_keeps_text_and_product_side_by_side(self):
        """قابِ افقی: ستونِ متن در راست، کالا در چپ."""
        b, _im = self.run_recipe(self.png(lone_item()), "sale_banner", "wide", discount="20")
        left = min(m["bbox"][0] for m in b["meta"].values() if m.get("kind") == "text")
        self.assertLessEqual(b["product_box"][2], left + 0.001)

    def test_white_catalogue_stays_white(self):
        """زمینهٔ «سفیدِ کاتالوگ» با تنظیمِ نور خاکستری نمی‌شود."""
        _b, im = self.run_recipe(self.png(lone_item()), "catalog_white", "square")
        self.assertGreater(np.asarray(im)[5:40, 5:40].mean(), 247)


class LineArtTests(MarketBase):
    """نقشهٔ خطیِ کالا روی زمینهٔ رنگی دیده می‌شود؛ عکس و حلقهٔ واقعی دست نمی‌خورد."""

    def test_only_line_drawings_are_filled(self):
        """خط‌کشیِ توخالی داخلش سفید می‌شود، بیرونش شفاف می‌ماند؛ واشرِ مشکی و کالای توپر همان‌اند."""
        art = Image.new("RGBA", (600, 500), (0, 0, 0, 0))
        d = ImageDraw.Draw(art)
        for x in (60, 180, 300, 420):
            d.rectangle([x, 120, x + 120, 380], outline=(0, 0, 0, 255), width=5)
        out = matte.fill_line_art(art)
        self.assertEqual(out.getpixel((120, 250)), (255, 255, 255, 255))
        self.assertEqual(out.getpixel((20, 20))[3], 0)
        ring = Image.new("RGBA", (500, 500), (0, 0, 0, 0))
        ImageDraw.Draw(ring).ellipse([40, 40, 460, 460], outline=(20, 20, 20, 255), width=16)
        for same in (ring, lone_item()):
            self.assertIs(matte.fill_line_art(same), same)


class PaletteTests(MarketBase):
    """رنگِ زمینه از برند، نه از فامِ تصادفی."""

    def hue(self, c):
        """فامِ رنگ (درجه)."""
        return colorx.to_hsl(c)[0]

    def test_black_item_takes_the_brand_hue(self):
        """کالای مشکی با برندِ سبز ⇒ زمینهٔ سبز در هر سه حال‌وهوا؛ بی برند ⇒ آبیِ خنثی، نه قرمز."""
        for mood in ("light", "dark", "vibrant"):
            p = colorx.make_palette("#1c1a1a", "#1c1a1a", mood=mood, brand=["#54b948", "#1fb5d6"])
            self.assertTrue(85 < self.hue(p["bg_a"]) < 150, (mood, p["bg_a"]))
        self.assertTrue(190 < self.hue(colorx.make_palette("#1c1a1a", "#1c1a1a", mood="vibrant")["bg_a"]) < 240)

    def test_yellow_item_does_not_sit_on_yellow(self):
        """کالای زرد در حال‌وهوای پرانرژی روی رنگِ برند می‌نشیند؛ برندِ هم‌فامِ کالا چیزی را عوض نمی‌کند."""
        self.assertTrue(85 < self.hue(colorx.make_palette("#f5e61e", "#f5e61e", mood="vibrant", brand=["#54b948"])["bg_a"]) < 150)
        same = colorx.make_palette("#f5e61e", "#f5e61e", mood="vibrant")
        self.assertEqual(colorx.make_palette("#f5e61e", "#f5e61e", mood="vibrant", brand=["#e8dc20"])["bg_a"], same["bg_a"])

    def test_accent_is_a_brand_colour_that_shows(self):
        """رنگِ تأکید اولین رنگِ برند است که روی زمینه پیدا باشد."""
        p = colorx.make_palette("#1c1a1a", "#1c1a1a", mood="light", brand=["#f4f6f4", "#0a7a3c"])
        self.assertEqual(p["accent"], "#0a7a3c")


class OrdinaryPhotoTests(MarketBase):
    """عکسی که زمینه‌اش جدا نمی‌شود: سایه هم‌سو با متن، برچسب دور از سوژه، سوژه وسطِ قاب."""

    def scene(self, wall):
        """عکسِ معمولیِ شلوغ‌تر از «زمینهٔ ساده»: دیوارِ شیب‌دار و کالا در وسط."""
        w, h = 1080, 1080
        g = np.linspace(wall, wall - 55, h)[:, None] + 14 * np.sin(np.arange(w) / 60)[None]
        im = Image.fromarray(np.clip(np.stack([g] * 3, 2), 0, 255).astype(np.uint8))
        ImageDraw.Draw(im).rectangle([410, 330, 670, 830], fill=(170, 40, 40))
        return im

    def test_shade_goes_with_the_text_colour(self):
        """عکسِ روشن ⇒ نوشتهٔ تیره روی هالهٔ سفید؛ عکسِ تیره ⇒ نوشتهٔ سفید روی سایهٔ تیره."""
        for wall, dark_text in ((235, True), (80, False)):
            plan = self.make(self.asset(self.scene(wall)), "product_ad", copy=COPY, can_cutout=False)
            b = build.build(services.PhotoAsset.objects.latest("pk"), plan, user=self.owner)
            scrim = next(x for x in b["state"]["layers"] if b["meta"].get(x["id"], {}).get("kind") == "scrim")
            head = next(x for x in b["state"]["layers"] if b["meta"].get(x["id"], {}).get("role") in ("title", "hero", "display"))
            self.assertEqual(colorx.luminance(colorx.hex_to_rgb(scrim["fill"]["color"])) > 0.5, dark_text, wall)
            self.assertEqual(colorx.luminance(colorx.hex_to_rgb(head["color"])) < 0.2, dark_text, wall)

    def test_badge_moves_away_from_the_subject(self):
        """برچسبِ تخفیف روی کالای وسطِ عکس نمی‌افتد."""
        a = self.asset(self.scene(225))
        an = analyze.analyze(render.source_image(a), fmt="orig")
        plan = self.make(a, "sale_banner", copy={**COPY, "discount": "20"}, can_cutout=False)
        b = build.build(a, plan, user=self.owner)
        badge = next(m["rect"] for m in b["meta"].values() if m.get("kind") == "badge")
        self.assertNotEqual(an["subject"]["method"], "center")
        self.assertLess(grid.overlap_area(badge, (410 / 1080, 330 / 1080, 670 / 1080, 830 / 1080)) / grid.area(badge), 0.1)

    def test_subject_is_centred_when_it_fits(self):
        """سوژه‌ای که در برشِ وسط جا می‌شود همان وسط می‌ماند؛ سوژهٔ کناری از همان سمت بریده می‌شود."""
        an = {"size": [1080, 1080], "subject": {"box": [0.35, 0.3, 0.65, 0.8], "method": "saliency"}}
        self.assertEqual(recipes._focus(an, "story"), "center")
        an["subject"]["box"] = [0.03, 0.3, 0.3, 0.8]
        self.assertEqual(recipes._focus(an, "story"), "left")
        an["subject"]["box"] = [0.05, 0.3, 0.95, 0.8]
        self.assertEqual(recipes._focus(an, "story"), "smart")


class LogoPlateTests(MarketBase):
    """لوگو: خوانا، بی حلقهٔ اضافه، دور از نوشته و کالا."""

    def plate(self, logo, bg):
        """رنگِ پلاکِ پیشنهادی برای این لوگو روی این زمینه."""
        from unittest import mock
        p = self.media / "logo.png"
        logo.save(p)
        c = mock.Mock(has_backdrop=True, pal={"bg_a": bg, "bg_b": bg}, plan={"steps": []}, kit=None)
        with mock.patch.object(build, "_logo_path", return_value=p):
            return build._logo_plate(c, (0, 0, 0.2, 0.1))

    def test_the_corner_the_shop_chose_is_kept_free(self):
        """لوگوی خواسته‌شده در گوشهٔ بالا همان‌جا می‌نشیند و تیتر زیرِ آن می‌رود؛ بی این خواسته، چیدمان دست نمی‌خورد."""
        a = self.asset(self.scene_logo(), title="لوگوی برند")
        shoe = self.asset()
        for recipe in ("product_ad", "sale_banner", "price_tag"):
            for where in ("tr", "tl"):
                kit = {"colors": ["#0a7a3c"], "logo": {"mode": "asset", "asset": a.pk, "position": where, "size": 0.16}}
                plan = self.make(shoe, recipe, copy={**COPY, "discount": "20"}, has_logo=True)
                b = build.build(shoe, plan, user=self.owner, kit=kit)
                logo = next(m["bbox"] for m in b["meta"].values() if m.get("kind") == "logo")
                self.assertLess(logo[3], 0.25, (recipe, where))
                self.assertEqual(logo[0] > 0.5, where == "tr", (recipe, where))
                for m in b["meta"].values():
                    r = m.get("bbox") if m.get("kind") == "text" else m.get("rect") if m.get("kind") == "shape" else None
                    if r:
                        self.assertLess(grid.overlap_area(r, logo), 0.0005, (recipe, where, m.get("kind")))

    def scene_logo(self):
        """لوگوی پهنِ سادهٔ آزمون (۴ به ۱)."""
        im = Image.new("RGB", (400, 100), (255, 255, 255))
        ImageDraw.Draw(im).rectangle([20, 30, 380, 70], fill=(10, 122, 60))
        return im

    def test_only_a_logo_that_disappears_gets_a_plate(self):
        """نشانِ سفیدِ بی‌زمینه روی سفید پلاکِ تیره می‌گیرد؛ روی تیره نه؛ لوگویی که خودش قابِ پُر دارد هیچ‌وقت."""
        word = Image.new("RGBA", (200, 80), (0, 0, 0, 0))
        ImageDraw.Draw(word).rectangle([20, 30, 180, 50], fill=(255, 255, 255, 255))
        self.assertEqual(self.plate(word, "#ffffff"), "#111827")
        self.assertEqual(self.plate(word, "#102010"), "")
        framed = Image.new("RGBA", (120, 120), (255, 255, 255, 255))
        ImageDraw.Draw(framed).rectangle([40, 40, 80, 80], fill=(10, 90, 120, 255))
        self.assertEqual(self.plate(framed, "#ffffff"), "")
