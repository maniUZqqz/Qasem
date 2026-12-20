# -*- coding: utf-8 -*-
"""«مدل سه‌بعدی از عکس محصول» در سازندهٔ سایت/لندینگ و کاتالوگ: بلوکِ «مدل سه‌بعدی» (model3d)، تبدیلِ پیوند/کدِ iframe/توکن به نشانیِ امنِ نمایشگر،
و QR ِ «سه‌بعدی و AR» در صفحهٔ هیروی کاتالوگِ استودیوی طراحی.

بلوک یک iframeِ تنبل به صفحهٔ عمومیِ /api/v1/p3d/<token>/view/ می‌سازد (همان صفحه‌ای که apps.product3d.public می‌دهد)؛ پیوندِ ناامن یا مسیرِ دیگر پذیرفته نمی‌شود.
"""
# ── نقشهٔ فایل (خودکار؛ با تغییرِ ساختار به‌روز کنید) ──
# کلاس‌های آزمون: EmbedParseTests، BuilderBlockTests، CatalogueQrTests
# وابسته به: projects.builder (catalog، clean، render)، projects.models، design_studio (products، catalog_pages، brand)، product3d.models
import shutil
import tempfile
from pathlib import Path

from django.test import SimpleTestCase, TestCase, override_settings

from apps.projects.builder import clean, render as R
from apps.projects.builder.catalog import BLOCKS, catalog_json
from apps.projects.models import Project


class EmbedParseTests(SimpleTestCase):
    """تبدیلِ ورودیِ کاربر (پیوند، مسیر، کدِ iframe، توکن) به نشانیِ نمایشگر و ردِ ورودیِ ناامن."""

    def test_full_link_and_iframe_code_and_relative_path(self):
        """پیوندِ کامل، کدِ iframeِ کپی‌شده از پنل و مسیرِ نسبی همه به ‎/api/v1/p3d/<token>/view/‎ می‌رسند."""
        self.assertEqual(R.model3d_embed("https://nm.example/api/v1/p3d/AbC_12-xyZ9qwerT/view/"), "https://nm.example/api/v1/p3d/AbC_12-xyZ9qwerT/view/")
        self.assertEqual(R.model3d_embed("https://nm.example/api/v1/p3d/AbC_12-xyZ9qwerT/"), "https://nm.example/api/v1/p3d/AbC_12-xyZ9qwerT/view/")
        code = '<iframe src="https://nm.example/api/v1/p3d/AbC_12-xyZ9qwerT/view/" title="x" loading="lazy" style="width:100%;height:480px"></iframe>'
        self.assertEqual(R.model3d_embed(code), "https://nm.example/api/v1/p3d/AbC_12-xyZ9qwerT/view/")
        self.assertEqual(R.model3d_embed("/api/v1/p3d/AbC_12-xyZ9qwerT/view/"), "/api/v1/p3d/AbC_12-xyZ9qwerT/view/")

    @override_settings(PUBLIC_BASE_URL="https://panel.example/")
    def test_bare_token_uses_public_base(self):
        """خودِ توکن هم پذیرفته می‌شود و با PUBLIC_BASE_URL نشانیِ کامل می‌گیرد."""
        self.assertEqual(R.model3d_embed("AbC_12-xyZ9qwerT"), "https://panel.example/api/v1/p3d/AbC_12-xyZ9qwerT/view/")

    def test_unsafe_or_foreign_input_is_refused(self):
        """جاوااسکریپت، طرحِ غیرِ http(s)، مسیرِ دیگر و توکنِ نامعتبر ⇒ رشتهٔ خالی."""
        for bad in ("", None, "javascript:alert(1)//api/v1/p3d/AbC_12-xyZ9qwerT/view/", "ftp://x.y/api/v1/p3d/AbC_12-xyZ9qwerT/view/",
                    "https://evil.example/other/path/", "https://x.y/api/v1/p3d/../../admin/view/", "short", "<script>alert(1)</script>"):
            self.assertEqual(R.model3d_embed(bad), "", bad)
        # پرس‌وجو و تکه (?…#…) هرگز به iframe نمی‌رسد: فقط مسیرِ پاکِ نمایشگر ساخته می‌شود
        self.assertEqual(R.model3d_embed("https://x.y/api/v1/p3d/AbC_12-xyZ9qwerT/view/?a=<b>#x"), "https://x.y/api/v1/p3d/AbC_12-xyZ9qwerT/view/")


class BuilderBlockTests(TestCase):
    """بلوکِ «مدل سه‌بعدی» در کاتالوگ، رندرِ نهایی و بوم."""

    databases = {"default", "studio"}

    def setUp(self):
        """پوشهٔ کارِ موقت برای پروژهٔ آزمونی (WORKSPACES_ROOT) می‌سازد."""
        self.tmp = tempfile.mkdtemp(prefix="nmp3d-builder-")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        ov = override_settings(WORKSPACES_ROOT=Path(self.tmp), AI_RUN_SYNC=True)
        ov.enable()
        self.addCleanup(ov.disable)
        self.project = Project.objects.create(name="نمونه", slug="p3d-block")

    def render(self, canvas=False, **props):
        """یک بلوکِ model3d با props را رندر می‌کند. خروجی: (html، css، هشدارها)."""
        b = clean.new_block("model3d", **props)
        doc = clean.clean_doc({"v": 1, "blocks": [b]})
        out = R.render_doc(doc, R.build_ctx(self.project, canvas=canvas))
        return out, b

    def test_catalog_has_the_block_with_persian_labels(self):
        """بلوک در کاتالوگِ پنل با برچسبِ فارسی، نمادِ cube و فیلدهای پیوند/توضیح/بلندی می‌آید."""
        spec = BLOCKS["model3d"]
        self.assertEqual(spec["label"], "مدل سه‌بعدی")
        cat = {b["type"]: b for b in catalog_json()["blocks"]}
        self.assertIn("model3d", cat)
        self.assertEqual([f["key"] for f in cat["model3d"]["fields"]], ["link", "title", "height"])
        self.assertIn("cube", catalog_json()["icons"])

    def test_link_renders_a_lazy_iframe_with_height(self):
        """پیوندِ معتبر ⇒ iframeِ تنبل با اجازهٔ AR و بلندیِ انتخاب‌شده در CSS."""
        out, b = self.render(link="https://nm.example/api/v1/p3d/AbC_12-xyZ9qwerT/view/", title="بطری <آب>", height=520)
        html = out.html
        self.assertIn('src="https://nm.example/api/v1/p3d/AbC_12-xyZ9qwerT/view/"', html)
        self.assertIn('loading="lazy"', html)
        self.assertIn("xr-spatial-tracking", html)
        self.assertIn("بطری &lt;آب&gt;", html)
        self.assertIn("b-" + b["id"], html)
        self.assertIn("height:520px", out.css)

    def test_missing_link_is_empty_on_the_site_and_a_placeholder_on_the_canvas(self):
        """بی‌پیوند: در سایتِ منتشرشده چیزی نیست (جعبهٔ خالی نه)؛ در بوم جای‌نگهدارِ فارسی."""
        out, _ = self.render(link="javascript:alert(1)")
        self.assertNotIn("<iframe", out.html)
        self.assertNotIn("javascript:", out.html)
        out, _ = self.render(canvas=True, link="")
        self.assertIn("nb-model3d-ph", out.html)
        self.assertIn("پیوندِ نمایشِ مدل", out.html)


class CatalogueQrTests(TestCase):
    """کاتالوگِ استودیوی طراحی: محصولِ دارای مدلِ سه‌بعدیِ عمومی در snapshot نشانیِ نمایشگر می‌گیرد و صفحهٔ «هیرو» QR ِ «سه‌بعدی و AR» دارد."""

    def setUp(self):
        """فروشگاه، محصول و یک مدلِ آماده‌ی عمومی (دادهٔ ساختگی)."""
        from django.contrib.auth.models import User

        from apps.products.models import Product
        from apps.stores.models import Store

        from .models import Product3D

        self.owner = User.objects.create_user("p3d-cat-owner", password="x")
        self.store = Store.objects.create(owner=self.owner, name="فروشگاهِ کاتالوگ")
        self.product = Product.objects.create(store=self.store, name="شیرِ نمونه", slug="p3d-cat-valve", price=1000)
        self.run = Product3D.objects.create(store=self.store, product=self.product, title="شیرِ نمونه", state=Product3D.State.READY, is_public=True,
                                            files={"web.glb": {"rel": "generated/product3d/x/web.glb", "where": "site"}})

    @override_settings(PUBLIC_BASE_URL="https://nm.example")
    def test_snapshot_carries_the_public_viewer_url_only_for_public_ready_models(self):
        """فقط مدلِ «آماده + عمومی + GLB» نشانی می‌دهد؛ خاموش‌کردنِ نمایشِ عمومی آن را برمی‌دارد."""
        from apps.design_studio import products as DP

        row = DP.snapshot(self.store)[0]
        self.assertEqual(row["model3d_url"], "https://nm.example/api/v1/p3d/%s/view/" % self.run.token)
        self.run.is_public = False
        self.run.save(update_fields=["is_public"])
        self.assertNotIn("model3d_url", DP.snapshot(self.store)[0])

    @override_settings(PUBLIC_BASE_URL="", UPMARKET_PUBLISHING={"PUBLIC_BASE_URL": ""})
    def test_no_absolute_base_means_no_qr(self):
        """بی‌PUBLIC_BASE_URL ِ کامل QR ِ اسکن‌شدنی ممکن نیست ⇒ نشانی داده نمی‌شود."""
        from apps.design_studio import products as DP

        self.assertNotIn("model3d_url", DP.snapshot(self.store)[0])

    @override_settings(PUBLIC_BASE_URL="https://nm.example")
    def test_hero_page_draws_the_qr_and_its_persian_label(self):
        """صفحهٔ هیرو: عنصرهای QR (نقشِ qr) و برچسبِ «سه‌بعدی و AR» با پیوندِ نمایشگر؛ بی‌مدل هیچ‌کدام نیست."""
        try:
            import segno  # noqa: F401
        except ImportError:
            self.skipTest("segno نصب نیست (QR اختیاری است)")
        from apps.design_studio import brand, catalog_pages as cp
        from apps.design_studio import products as DP

        row = DP.snapshot(self.store)[0]
        ctx = cp.Ctx({}, brand.kit(None, {}), {row["id"]: row}, "فروشگاه", [])
        page = cp.hero({"product": row["id"]}, ctx)
        ids = {e.get("id"): e for e in page["elements"]}
        label = ids.get("p%d-qr3d-label" % row["id"])
        self.assertIsNotNone(label)
        self.assertEqual((label.get("link") or {}).get("url"), row["model3d_url"])
        self.assertGreater(sum(1 for e in page["elements"] if e.get("role") == "qr"), 20)
        row.pop("model3d_url")
        page = cp.hero({"product": row["id"]}, cp.Ctx({}, brand.kit(None, {}), {row["id"]: row}, "فروشگاه", []))
        self.assertFalse(any(str(e.get("id", "")).endswith("-qr3d-label") for e in page["elements"]))
