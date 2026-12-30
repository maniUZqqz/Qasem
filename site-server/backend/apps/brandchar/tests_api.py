"""API ِ شخصیتِ برند: نمای کلی، شخصیتِ گفتار، شخصیتِ دیداری (ساخت، ویرایش، لایه‌ها، قفل و نسخه)، پیش‌نمایش، رندرِ کَش‌دار (۴ اندازه × ۳ سبک)، استیکر، برگه (PNG/PDF)، SVG،
بسته‌یِ خروجی، بررسیِ ثبات، خلقِ هوشمند، قالب‌های پست/استوری، کاربردها (موشن، تامنیل، سایت، کارگردان، صندوق پیام)، تصویرِ هوش مصنوعی (صفِ ماندگار)، دسترسی."""
# ── نقشهٔ فایل (خودکار؛ با تغییرِ ساختار به‌روز کنید) ──
# کلاس‌های آزمون: Base، OverviewTests، PersonaApiTests، CharacterCrudTests، RenderTests، ConceptTests،
# TemplateAndUsageTests، AIRenderTests و 1 مورد دیگر
# وابسته به: brandchar.ai_render، brandchar.concepts، brandchar.engine، brandchar.engine.doc، brandchar.engine.render،
# brandchar.models، brandchar.persona و 26 مورد دیگر
import io
import shutil
import tempfile
import zipfile
from pathlib import Path

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.utils import timezone
import numpy as np
from PIL import Image, ImageDraw
from rest_framework.test import APIClient

from apps.common import friendly_errors
from apps.compute import services as C
from apps.compute.models import ComputeJob, ComputeNode
from apps.photoedit.models import PhotoAsset
from apps.stores.models import Membership, Store

from . import persona as P
from . import ai_render, templates
from .engine import doc as D
from .models import BrandCharacter, CharacterAIJob, SiteBinding, UsageEvent

User = get_user_model()


class Base(TestCase):
    """گروهِ آزمونِ «پایه»."""
    def setUp(self):
        """آماده‌سازیِ هر آزمون (دادهٔ نمونه، کلاینت API، تنظیمات)."""
        self.media = Path(tempfile.mkdtemp(prefix="nmbc-media-"))
        self.data = Path(tempfile.mkdtemp(prefix="nmbc-data-"))
        self.override = override_settings(MEDIA_ROOT=str(self.media), NM_DATA_DIR=self.data)
        self.override.enable()
        self.owner = User.objects.create_user("bc-api-owner", password="x")
        self.store = Store.objects.create(owner=self.owner, name="چغر", brand_pack="chagher", target_audience="مربی‌های باشگاه", colors={"primary": "#126F85", "secondary": "#163F75"})
        self.api = APIClient()
        self.api.force_authenticate(self.owner)
        self.base = f"/api/v1/stores/{self.store.pk}/brand-character"

    def tearDown(self):
        """پاک‌سازی پس از هر آزمون."""
        self.override.disable()
        shutil.rmtree(self.media, ignore_errors=True)
        shutil.rmtree(self.data, ignore_errors=True)

    def make(self, **kw):
        """کمکیِ آزمون: یک شخصیت از راهِ API با پارامترهای دلخواه می‌سازد.
        ورودی: **kw؛ خروجی: نتیجهٔ json.
        """
        r = self.api.post(f"{self.base}/characters/", {"role": "coach", "use_logo": False, **kw}, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        return r.json()

    def put_persona(self, data=None):
        """کمکیِ آزمون: پرسونا را از راهِ API ذخیره می‌کند.
        ورودی: data = None؛ خروجی: نتیجهٔ json.
        """
        r = self.api.put(f"{self.base}/persona/", {"data": data or P.CHAGHER, "source": "facts"}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        return r.json()


class OverviewTests(Base):
    """گروهِ آزمون‌های «نمای کلی» — 2 آزمون."""
    def test_overview_has_everything_the_pages_need(self):
        """آزمون: نمای کلی هر چیزی را که صفحه‌ها لازم دارند می‌دهد."""
        r = self.api.get(f"{self.base}/")
        self.assertEqual(r.status_code, 200, r.content)
        b = r.json()
        self.assertEqual(b["characters"], [])
        self.assertEqual(len(b["options"]["styles"]), 4)
        self.assertEqual(len(b["options"]["poses"]), 29)
        self.assertEqual(len(b["options"]["expressions"]), 8)
        self.assertEqual(len(b["options"]["sizes"]), 4)
        self.assertEqual(len(b["options"]["backgrounds"]), 17)
        self.assertEqual(len(b["options"]["choices"]["hair"]), 10)
        self.assertEqual({o["key"] for o in b["options"]["choices"]["outfit"]}, set(D.OUTFITS))
        self.assertEqual(b["store"]["colors"], ["#126f85", "#163f75"])
        self.assertTrue(b["has_facts"])
        self.assertFalse(b["persona"]["exists"])
        self.assertEqual({s["key"] for s in b["usage"]["surfaces"]}, {"motion", "thumbnail", "post_template", "inbox", "site_hero", "director", "ai_render", "export"})
        self.assertEqual(len(b["usage"]["injection"]), 7)

    def test_roles_and_access(self):
        """آزمون: نقش‌ها و دسترسی‌ها درست رعایت می‌شوند."""
        c = self.make()
        viewer = User.objects.create_user("bc-v", password="x")
        Membership.objects.create(store=self.store, user=viewer, role="VIEWER")
        marketer = User.objects.create_user("bc-m", password="x")
        Membership.objects.create(store=self.store, user=marketer, role="MARKETING")
        support = User.objects.create_user("bc-s", password="x")
        Membership.objects.create(store=self.store, user=support, role="SUPPORT")
        stranger = User.objects.create_user("bc-x", password="x")
        cl = APIClient()
        cl.force_authenticate(viewer)
        self.assertEqual(cl.get(f"{self.base}/").status_code, 200)
        self.assertEqual(cl.post(f"{self.base}/characters/", {"role": "cook"}, format="json").status_code, 403)
        self.assertEqual(cl.put(f"{self.base}/persona/", {"data": {"name": "x"}}, format="json").status_code, 403)
        self.assertEqual(cl.post(f"{self.base}/characters/{c['id']}/lock/").status_code, 403)
        cl.force_authenticate(marketer)
        self.assertEqual(cl.post(f"{self.base}/characters/", {"role": "cook", "use_logo": False}, format="json").status_code, 201)
        cl.force_authenticate(support)
        self.assertEqual(cl.get(f"{self.base}/").status_code, 403)
        self.assertEqual(cl.get(f"{self.base}/use/inbox/").status_code, 200)              # پشتیبانی آواتارِ صندوق را می‌بیند
        cl.force_authenticate(stranger)
        self.assertIn(cl.get(f"{self.base}/").status_code, (403, 404))
        self.assertEqual(self.api.get(f"/api/v1/stores/{self.store.pk}/brand-character/characters/99999/").status_code, 404)


class PersonaApiTests(Base):
    """گروهِ آزمون‌های «API شخصیتِ برند» — 4 آزمون."""
    def test_get_empty_then_put_lock_versions_restore(self):
        """آزمون: خواندنِ خالی، سپس ذخیره، قفل، نسخه‌ها و بازگردانی."""
        r = self.api.get(f"{self.base}/persona/").json()
        self.assertFalse(r["exists"])
        self.assertEqual(len(r["archetypes"]), 12)
        self.assertEqual(len(r["sliders"]), 5)
        self.assertEqual(len(r["emoji_policies"]), 4)
        pub = self.put_persona()
        self.assertTrue(pub["exists"])
        self.assertEqual(pub["data"]["archetype"], "sage")
        self.assertEqual(self.api.post(f"{self.base}/persona/lock/", {}, format="json").json()["version"], 1)
        r = self.api.put(f"{self.base}/persona/", {"data": {"name": "x"}}, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertIn("قفل", r.json()["error"]["message"])
        self.api.post(f"{self.base}/persona/unlock/", {}, format="json")
        self.api.put(f"{self.base}/persona/", {"data": {"name": "نامِ دوم", "archetype": "hero"}}, format="json")
        self.api.post(f"{self.base}/persona/lock/", {}, format="json")
        self.assertEqual([v["version"] for v in self.api.get(f"{self.base}/persona/versions/").json()["items"]], [2, 1])
        self.api.post(f"{self.base}/persona/unlock/", {}, format="json")
        r = self.api.post(f"{self.base}/persona/restore/", {"version": 1}, format="json").json()
        self.assertEqual(r["data"]["name"], "مربیِ چغر")
        self.assertEqual(self.api.post(f"{self.base}/persona/restore/", {"version": "x"}, format="json").status_code, 400)

    def test_voice_choices_come_from_the_audio_studio_and_a_voice_can_be_saved(self):
        """آزمون: گزینه‌های صدا از استودیوی صدا می‌آیند و صدا ذخیره می‌شود."""
        r = self.api.get(f"{self.base}/persona/").json()
        ids = {v["id"] for v in r["voices"]}
        self.assertIn("fa-IR-FaridNeural", ids)
        self.assertIn("fa-IR-DilaraNeural", ids)
        self.assertTrue(all(v["name"] for v in r["voices"]))
        data = {**P.CHAGHER, "voice": {"voice_id": "fa-IR-DilaraNeural", "speed": 1.2, "gender": "female"}}
        pub = self.api.put(f"{self.base}/persona/", {"data": data}, format="json").json()
        self.assertEqual(pub["data"]["voice"], {"voice_id": "fa-IR-DilaraNeural", "speed": 1.2, "gender": "female"})

    def test_draft_wizard_returns_sources_and_works_without_ai(self):
        """آزمون: جادوگرِ پیش‌نویس منبع‌ها را می‌دهد و بدونِ هوش‌مصنوعی هم کار می‌کند."""
        r = self.api.post(f"{self.base}/persona/draft/", {"use_ai": True}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        b = r.json()
        self.assertEqual(b["origin"], "facts")
        self.assertFalse(b["ai"]["used"])
        self.assertTrue(b["ai"]["reason"])
        self.assertGreaterEqual(len(b["sources"]), 5)
        self.assertEqual(b["persona"]["tagline"], "با چغر چغر تر شو")
        self.assertEqual(b["score"]["missing"], [])
        self.assertIsNone(BrandPersona_row(self.store))                 # پیش‌نویس ذخیره نمی‌شود

    def test_prompt_preview_and_switch(self):
        """آزمون: پیش‌نمایشِ پرامپت و سوییچِ روشن/خاموش."""
        self.put_persona()
        r = self.api.get(f"{self.base}/persona/prompt/?kind=sales").json()
        self.assertIn("BRAND PERSONA", r["text"])
        self.assertLessEqual(r["chars"], r["limit"])
        self.api.post(f"{self.base}/persona/active/", {"active": False}, format="json")
        self.assertFalse(self.api.get(f"{self.base}/persona/").json()["active"])
        self.assertFalse(self.api.get(f"{self.base}/usage/").json()["persona_active"])


def BrandPersona_row(store):
    """کمکیِ آزمون: ردیفِ BrandPersona ِ فروشگاه را برمی‌گرداند.
    ورودی: store؛ خروجی: نتیجهٔ first.
    """
    from .models import BrandPersona

    return BrandPersona.objects.filter(store=store).first()


class CharacterCrudTests(Base):
    """گروهِ آزمون‌های «crud شخصیت» — 6 آزمون."""
    def test_create_each_role_and_style_with_brand_colours(self):
        """آزمون: ساختِ هر نقش و سبک با رنگ‌های برند."""
        c = self.make(role="coach", style="chibi", name="مربی")
        self.assertEqual(c["style"], "chibi")
        self.assertEqual(c["doc"]["top"], "#126f85")
        self.assertEqual(c["doc"]["bottom"].lower(), c["doc"]["bottom"])
        self.assertTrue(c["is_primary"])
        for role in ("shopkeeper", "cook", "courier", "advisor"):
            d = self.make(role=role, style="sticker")
            self.assertEqual(d["role"], role)
            self.assertFalse(d["is_primary"])

    def test_limit_of_characters(self):
        """آزمون: سقفِ تعدادِ شخصیت‌ها رعایت می‌شود."""
        for _ in range(8):
            self.make()
        r = self.api.post(f"{self.base}/characters/", {"role": "coach", "use_logo": False}, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertIn("حداکثر", r.json()["error"]["message"])

    def test_patch_doc_merges_and_layers_are_cleaned(self):
        """آزمون: patch روی سند ادغام می‌شود و لایه‌ها پاک‌سازی می‌شوند."""
        c = self.make()
        layer = {"id": "a", "shape": "ellipse", "anchor": "head", "box": {"cx": 0, "cy": -40, "w": 30, "h": 30}, "fill": "#ff00ff", "link": "b"}
        r = self.api.patch(f"{self.base}/characters/{c['id']}/", {"doc": {"hair": "curly", "outfit": "hoodie", "layers": [layer, {"shape": "zzz"}], "top": "#112233"}}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        d = r.json()["doc"]
        self.assertEqual((d["hair"], d["outfit"], d["top"]), ("curly", "hoodie", "#112233"))
        self.assertEqual(len(d["layers"]), 1)
        self.assertEqual(d["layers"][0]["anchor"], "head")
        self.assertEqual(d["skin"], c["doc"]["skin"])                    # ادغام، نه جایگزینی

    def test_lock_blocks_edits_versions_restore_and_primary(self):
        """آزمون: قفل ویرایش را می‌بندد؛ نسخه‌ها، بازگردانی و شخصیتِ اصلی کار می‌کنند."""
        a = self.make(name="الف")
        b = self.make(name="ب")
        self.api.patch(f"{self.base}/characters/{a['id']}/", {"doc": {"hair": "long"}}, format="json")
        r = self.api.post(f"{self.base}/characters/{a['id']}/lock/", {}, format="json").json()
        self.assertEqual((r["version"], r["locked"]), (1, True))
        r = self.api.patch(f"{self.base}/characters/{a['id']}/", {"doc": {"hair": "none"}}, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertIn("قفل", r.json()["error"]["message"])
        self.api.post(f"{self.base}/characters/{a['id']}/unlock/", {}, format="json")
        self.api.patch(f"{self.base}/characters/{a['id']}/", {"doc": {"hair": "none"}}, format="json")
        self.api.post(f"{self.base}/characters/{a['id']}/lock/", {}, format="json")
        self.assertEqual([v["version"] for v in self.api.get(f"{self.base}/characters/{a['id']}/versions/").json()["items"]], [2, 1])
        self.api.post(f"{self.base}/characters/{a['id']}/unlock/", {}, format="json")
        r = self.api.post(f"{self.base}/characters/{a['id']}/restore/", {"version": 1}, format="json").json()
        self.assertEqual(r["doc"]["hair"], "long")
        self.api.post(f"{self.base}/characters/{b['id']}/primary/", {}, format="json")
        got = {c["id"]: c["is_primary"] for c in self.api.get(f"{self.base}/characters/").json()["items"]}
        self.assertEqual(got, {a["id"]: False, b["id"]: True})
        self.api.delete(f"{self.base}/characters/{b['id']}/")
        self.assertTrue(self.api.get(f"{self.base}/characters/{a['id']}/").json()["is_primary"])

    def test_role_change_rebuilds_the_look_and_from_mascot_imports(self):
        """آزمون: تغییرِ نقش ظاهر را دوباره می‌سازد و درون‌ریزی از ماسکوت کار می‌کند."""
        c = self.make(role="coach")
        r = self.api.patch(f"{self.base}/characters/{c['id']}/", {"role": "cook"}, format="json").json()
        self.assertEqual(r["doc"]["extra"], "apron")
        from apps.mascot.models import Mascot
        from apps.mascot.engine import brand as B

        m = Mascot.objects.create(store=self.store, name="ماسکوتِ قدیمی", role="advisor", spec=B.spec_from_brand("advisor", ["#126f85", "#163f75"], "x"))
        r = self.api.post(f"{self.base}/characters/", {"from_mascot": m.pk}, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual(r.json()["doc"]["extra"], "glasses")
        self.assertEqual(r.json()["mascot"], m.pk)

    def test_publish_to_the_old_mascot_page(self):
        """آزمون: انتشار روی صفحهٔ ماسکوتِ قدیمی."""
        c = self.make()
        mid = self.api.post(f"{self.base}/characters/{c['id']}/publish-mascot/", {}, format="json").json()["mascot"]
        from apps.mascot.models import Mascot

        self.assertEqual(Mascot.objects.get(pk=mid).spec["hat"], c["doc"]["hat"])
        self.assertEqual(self.api.post(f"{self.base}/characters/{c['id']}/publish-mascot/", {}, format="json").json()["mascot"], mid)


class RenderTests(Base):
    """گروهِ آزمون‌های «رندر» — 8 آزمون."""
    def test_preview_with_unsaved_doc_has_qa_and_claims(self):
        """آزمون: پیش‌نمایشِ سندِ ذخیره‌نشده کنترلِ کیفیت و ادعاها را دارد."""
        c = self.make(style="flat")
        r = self.api.post(f"{self.base}/characters/{c['id']}/preview/", {"pose": "wave", "doc": {"hair": "bun", "outfit": "hoodie"}, "bubble": {"text": "فقط ۹۹ هزار تومان", "kind": "say"}}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        b = r.json()
        self.assertTrue(b["image"].startswith("data:image/jpeg;base64,"))
        self.assertTrue(b["qa"]["ok"], b["qa"])
        self.assertEqual(b["claims"][0]["code"], "price")
        self.assertEqual(self.api.get(f"{self.base}/characters/{c['id']}/").json()["doc"]["hair"], c["doc"]["hair"])    # ذخیره نشد

    def test_render_every_size_for_every_style_is_cached_and_registered(self):
        """آزمون: رندرِ هر اندازه برای هر سبک کَش و ثبت می‌شود."""
        for style in ("flat", "chibi", "sticker", "stick"):
            c = self.make(style=style)
            for size, (w, h) in {"ig_portrait": (1080, 1350), "ig_square": (1080, 1080), "story": (1080, 1920), "wide": (1920, 1080)}.items():
                body = {"pose": "thumbs_up", "expression": "happy", "background": "brand", "size": size, "bubble": {"text": "سلام!", "kind": "say"}}
                r = self.api.post(f"{self.base}/characters/{c['id']}/render/", body, format="json")
                self.assertEqual(r.status_code, 201, (style, size, r.content))
                self.assertEqual((r.json()["width"], r.json()["height"]), (w, h))
                self.assertTrue(r.json()["qa"]["ok"], (style, size, r.json()["qa"]))
            again = self.api.post(f"{self.base}/characters/{c['id']}/render/", body, format="json")
            self.assertEqual(again.status_code, 200)
            self.assertTrue(again.json()["cached"])
        self.assertEqual(PhotoAsset.objects.filter(store=self.store, source_ref__startswith="brandchar:").count(), 16)

    def test_claims_block_the_render_unless_confirmed(self):
        """آزمون: ادعاها رندر را می‌بندند مگر تأیید شوند."""
        c = self.make()
        body = {"pose": "stand", "caption": {"text": "۵۰٪ تخفیف", "position": "top"}}
        r = self.api.post(f"{self.base}/characters/{c['id']}/render/", body, format="json")
        self.assertEqual(r.status_code, 422)
        self.assertEqual(r.json()["error"]["code"], "claims")
        ok = self.api.post(f"{self.base}/characters/{c['id']}/render/", {**body, "allow_claims": True}, format="json")
        self.assertEqual(ok.status_code, 201)
        self.assertTrue(ok.json()["params"]["claims_confirmed"])

    def test_sticker_is_transparent_in_full_and_bust(self):
        """آزمون: استیکر شفاف است، هم تمام‌قد هم نیم‌تنه."""
        c = self.make(style="chibi")
        for crop in ("full", "bust"):
            r = self.api.post(f"{self.base}/characters/{c['id']}/sticker/", {"pose": "wave", "crop": crop}, format="json")
            self.assertEqual(r.status_code, 201, r.content)
            a = PhotoAsset.objects.get(pk=r.json()["asset"]["id"])
            self.assertTrue(a.has_alpha)
        self.assertEqual(self.api.post(f"{self.base}/characters/{c['id']}/sticker/", {"pose": "nope"}, format="json").status_code, 400)

    def test_sheet_pdf_svg_and_downloads(self):
        """آزمون: برگهٔ مدل، PDF، SVG و دانلودها."""
        self.put_persona()
        c = self.make(style="flat")
        r = self.api.post(f"{self.base}/characters/{c['id']}/sheet/", {}, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual((r.json()["width"], r.json()["height"]), (2000, 1500))
        dl = self.api.get(r.json()["urls"]["download"])
        self.assertEqual(dl.status_code, 200)
        self.assertTrue(b"".join(dl.streaming_content).startswith(b"\x89PNG"))
        p = self.api.post(f"{self.base}/characters/{c['id']}/sheet-pdf/", {}, format="json")
        self.assertEqual(p.status_code, 201, p.content)
        pdf = self.api.get(p.json()["urls"]["download"])
        self.assertEqual(pdf["Content-Type"], "application/pdf")
        self.assertTrue(pdf.content.startswith(b"%PDF"))
        s = self.api.post(f"{self.base}/characters/{c['id']}/svg-file/", {"pose": "wave", "background": "#ffffff"}, format="json")
        self.assertEqual(s.status_code, 201, s.content)
        svg = self.api.get(s.json()["urls"]["download"])
        self.assertEqual(svg["Content-Type"], "image/svg+xml")
        self.assertIn(b"<svg", svg.content)
        self.assertFalse(s.json()["params"]["embedded"])
        live = self.api.post(f"{self.base}/characters/{c['id']}/svg/", {"pose": "stand", "doc": {"hat": "cap"}}, format="json").json()
        self.assertIn("<svg", live["svg"])
        self.assertEqual(set(live["anchors"]), {"world", "head", "body", "hand"})
        items = self.api.get(f"{self.base}/characters/{c['id']}/renders/?kind=pdf").json()["items"]
        self.assertEqual(len(items), 1)

    def test_export_zip_has_every_deliverable(self):
        """آزمون: بستهٔ zip همهٔ خروجی‌ها را دارد."""
        self.put_persona()
        c = self.make(style="sticker")
        r = self.api.post(f"{self.base}/characters/{c['id']}/export/", {}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        z = zipfile.ZipFile(io.BytesIO(r.content))
        names = set(z.namelist())
        for need in ("model-sheet.png", "model-sheet.pdf", "character.json", "palette.json", "persona.json", "README-fa.txt"):
            self.assertIn(need, names)
        self.assertEqual(len([n for n in names if n.startswith("svg/")]), 8)
        self.assertEqual(len([n for n in names if n.startswith("sticker-png/")]), 8)
        im = Image.open(io.BytesIO(z.read("sticker-png/wave.png")))
        self.assertEqual(im.mode, "RGBA")
        self.assertIn("export", {e.surface for e in UsageEvent.objects.filter(store=self.store)})

    def test_check_runs_all_poses_and_sizes(self):
        """آزمون: بررسی همهٔ ژست‌ها و اندازه‌ها را اجرا می‌کند."""
        c = self.make(style="chibi")
        r = self.api.post(f"{self.base}/characters/{c['id']}/check/", {}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        b = r.json()
        self.assertTrue(b["ok"], b["failed"])
        self.assertEqual(b["total"], 29 * 4 + 5)
        self.assertEqual(self.api.get(f"{self.base}/characters/{c['id']}/").json()["check"]["ok"], True)

    def test_works_with_no_network_no_node_no_ai(self):
        """آزمون: بدونِ شبکه، گره و هوش‌مصنوعی هم کار می‌کند."""
        import socket
        from unittest import mock

        def deny(*a, **k):
            """جایگزینی که اگر شبکه به‌کار رود آزمون را می‌شکند.
            ورودی: *a، **k.
            """
            raise AssertionError("network used")

        c = self.make()
        with mock.patch.object(socket.socket, "connect", deny), mock.patch.object(C, "enqueue", deny), mock.patch.object(C, "enqueue_durable", deny):
            self.assertEqual(self.api.post(f"{self.base}/characters/{c['id']}/render/", {"pose": "stand"}, format="json").status_code, 201)
            self.assertEqual(self.api.post(f"{self.base}/characters/{c['id']}/sheet/", {}, format="json").status_code, 201)
        self.assertEqual(ComputeJob.objects.count(), 0)


class ConceptTests(Base):
    """گروهِ آزمون‌های «مفهوم» — 5 آزمون."""
    def test_persian_description_becomes_four_concepts_with_previews(self):
        """آزمون: توضیحِ فارسی به چهار ایده با پیش‌نمایش تبدیل می‌شود."""
        r = self.api.post(f"{self.base}/concepts/", {"description": "مربیِ خندانِ موبلند با هدبندِ فیروزه‌ای و دمبل، لباس قرمز"}, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        b = r.json()
        self.assertEqual(b["source"], "rule")
        self.assertIn("هوش مصنوعی", b["note"])
        self.assertEqual(len(b["options"]), 4)
        self.assertEqual([o["doc"]["style"] for o in b["options"]][:2], ["flat", "chibi"])
        for o in b["options"]:
            self.assertEqual(o["doc"]["hair"], "long")
            self.assertEqual(o["doc"]["hat"], "headband")
            self.assertEqual(o["doc"]["prop"], "dumbbell")
            self.assertEqual(o["doc"]["top"], "#d94a3d")
            self.assertTrue(o["preview"].startswith("data:image/png;base64,"))
        self.assertGreaterEqual(len({o["doc"]["style"] for o in b["options"]}), 3)

    def test_too_short_description_is_refused_in_persian(self):
        """آزمون: توضیحِ خیلی کوتاه به فارسی رد می‌شود."""
        r = self.api.post(f"{self.base}/concepts/", {"description": "ab"}, format="json")
        self.assertEqual(r.status_code, 400)

    def test_choose_makes_a_character_and_its_model_sheet(self):
        """آزمون: انتخابِ ایده شخصیت و برگهٔ مدلش را می‌سازد."""
        cid = self.api.post(f"{self.base}/concepts/", {"description": "فروشندهٔ عینکی با کلاه"}, format="json").json()["id"]
        r = self.api.post(f"{self.base}/concepts/{cid}/choose/", {"index": 1, "name": "فروشندهٔ ما"}, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        b = r.json()
        self.assertEqual(b["character"]["name"], "فروشندهٔ ما")
        self.assertEqual(b["character"]["style"], "chibi")
        self.assertEqual(b["character"]["doc"]["extra"], "glasses")
        self.assertEqual(b["sheet"]["kind"], "sheet")
        self.assertEqual(b["character"]["concept"]["description"], "فروشندهٔ عینکی با کلاه")
        self.assertEqual(self.api.get(f"{self.base}/concepts/").json()["items"][0]["chosen"], 1)

    def test_prop_and_outfit_belong_to_the_trade(self):
        """«کشاورز با هالتر» برای فروشندهٔ آبپاش: وسیله و لباسِ بی‌ربط عوض می‌شود، گفتهٔ خودِ کاربر و مربی نه."""
        from . import concepts

        gym = {"concepts": [{"title": "الف", "why": "با استایلِ ورزشی و نگاهِ مصمم حسِ دوام می‌دهد.", "traits": {"prop": "barbell", "outfit": "tank"}},
                            {"title": "ب", "why": "با نقشهٔ مزرعه در دست حسِ برنامه‌ریزی و اعتماد می‌دهد.", "traits": {"prop": "map", "outfit": "hoodie"}}]}
        out = concepts.generate(self.store, "کشاورزِ خوش‌رو", ask=lambda _s, _p: gym, n=2)["options"]
        self.assertEqual((out[0]["doc"]["prop"], out[0]["doc"]["outfit"], out[0]["why"]), ("clipboard", "tshirt", concepts.WHY_AI))
        self.assertEqual((out[1]["doc"]["prop"], out[1]["doc"]["outfit"]), ("map", "hoodie"))
        said = concepts.generate(self.store, "کشاورز با هالتر", ask=lambda _s, _p: gym, n=1)["options"][0]
        self.assertEqual(said["doc"]["prop"], "barbell")
        coach = concepts.generate(self.store, "مربیِ باشگاه", ask=lambda _s, _p: gym, n=1)["options"][0]
        self.assertEqual((coach["doc"]["prop"], coach["doc"]["outfit"]), ("barbell", "tank"))

    def test_ai_answer_is_clamped_to_the_library(self):
        """آزمون: پاسخِ هوش‌مصنوعی در محدودهٔ کتابخانه نگه داشته می‌شود."""
        from . import concepts

        def ask(store, prompt):
            """جایگزینِ پرسشِ مدل: پرامپت را می‌سنجد و پاسخِ از-پیش‌تعیین‌شده می‌دهد.
            ورودی: store، prompt؛ خروجی: dict با کلیدهای concepts.
            """
            self.assertIn("Persian description", prompt)
            return {"concepts": [{"title": "الف", "why": "چون", "traits": {"hair": "dragon", "outfit": "suit", "style": "chibi", "top": "#abcdef", "skin": "nonsense", "layers": [1]}}] * 2}

        out = concepts.generate(self.store, "مشاور", ask=ask, n=4)
        self.assertEqual(out["source"], "ai")
        self.assertEqual(len(out["options"]), 4)                              # با قاعده‌محور کامل شد
        d = out["options"][0]["doc"]
        self.assertEqual((d["outfit"], d["style"], d["top"]), ("suit", "chibi", "#abcdef"))
        self.assertNotEqual(d["hair"], "dragon")
        self.assertEqual(d["skin"], D.DEFAULTS["skin"])
        self.assertEqual(d["layers"], [])

    def test_ai_402_falls_back_with_a_reason(self):
        """آزمون: خطای ۴۰۲ به حالتِ جایگزین با ذکرِ دلیل برمی‌گردد."""
        from . import concepts

        def boom(store, prompt):
            """جایگزینی که خطای HTTP 402 می‌اندازد.
            ورودی: store، prompt.
            """
            raise RuntimeError("HTTP 402")

        out = concepts.generate(self.store, "مربی", ask=boom)
        self.assertEqual(out["source"], "rule")
        self.assertIn("اعتبارِ هوش مصنوعیِ ابری تمام شده است", out["note"])
        self.assertEqual(len(out["options"]), 4)


class TemplateAndUsageTests(Base):
    """گروهِ آزمون‌های «قالب و مصرف» — 13 آزمون."""
    databases = {"default", "studio"}

    def test_ten_templates_each_render_with_persona_text(self):
        """آزمون: ده قالب هر کدام با متنِ پرسونا رندر می‌شوند."""
        self.put_persona()
        c = self.make(style="flat")
        lst = self.api.get(f"{self.base}/templates/").json()
        self.assertEqual(len(lst["items"]), 10)
        by = {t["id"]: t for t in lst["items"]}
        self.assertEqual(by["slogan"]["caption"], "با چغر چغر تر شو")
        self.assertEqual(by["greet"]["bubble"], P.CHAGHER["greeting"])
        sizes = {t["size"] for t in lst["items"]}
        self.assertEqual(sizes, {"ig_portrait", "ig_square", "story", "wide"})
        for tid, t in by.items():
            r = self.api.post(f"{self.base}/templates/{tid}/render/", {}, format="json")
            self.assertEqual(r.status_code, 201, (tid, r.content))
            self.assertEqual((r.json()["width"], r.json()["height"]), (t["w"], t["h"]))
            self.assertEqual(r.json()["kind"], "template")
        self.assertEqual(self.api.post(f"{self.base}/templates/nope/render/", {}, format="json").status_code, 404)
        self.assertEqual(UsageEvent.objects.filter(store=self.store, surface="post_template").count(), 10)
        self.assertEqual(c["id"], lst["character"])

    def test_template_without_a_persona_uses_clean_generic_lines_and_hides_the_slogan(self):
        """آزمون: قالب بدونِ پرسونا از جمله‌های عمومیِ تمیز استفاده می‌کند و شعار را پنهان می‌کند."""
        self.make()
        lst = self.api.get(f"{self.base}/templates/").json()["items"]
        self.assertEqual(len(lst), 8)
        self.assertFalse({"slogan", "wide_cover"} & {t["id"] for t in lst})
        from apps.mascot.engine import copy_guard

        for t in lst:
            self.assertEqual(copy_guard.check_text(t["bubble"] + " " + t["caption"]), [])

    def test_user_text_with_a_claim_is_refused_in_a_template(self):
        """آزمون: متنِ کاربر که ادعا دارد در قالب رد می‌شود."""
        self.make()
        r = self.api.post(f"{self.base}/templates/tip/render/", {"bubble_text": "فقط ۱۰۰ هزار تومان"}, format="json")
        self.assertEqual(r.status_code, 422)

    def test_motion_scene_has_poses_text_and_valid_refs(self):
        """آزمون: صحنهٔ موشن ژست، متن و مرجع‌های معتبر دارد."""
        self.put_persona()
        c = self.make()
        r = self.api.post(f"{self.base}/use/motion/", {"action": "point", "text": "این را ببین", "enter": "left", "side": "right"}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        s = r.json()
        self.assertEqual(s["type"], "brand_character")
        self.assertEqual((s["action"], s["text"], s["bubble"]), ("point", "این را ببین", True))
        for key in ("image_a", "image_b"):
            self.assertRegex(s[key], r"^photo:\d+$")
            self.assertTrue(PhotoAsset.objects.get(pk=int(s[key].split(":")[1])).has_alpha)
        self.assertEqual(s["name"], "مربیِ چغر")
        self.assertEqual(c["id"], BrandCharacter.objects.get(store=self.store).pk)

    def test_motion_component_is_registered_and_its_sample_validates(self):
        """آزمون: قطعهٔ موشن ثبت است و نمونه‌اش معتبر است."""
        from apps.motion import components, specs

        comp = components.COMPONENTS["brand_character"]
        self.assertTrue(comp["overlay"])
        spec = specs.normalize_spec({"style": "flat-vector", "aspect": "9:16", "lang": "fa", "fps": 30, "scenes": [comp["sample"]]})
        self.assertEqual(spec["scenes"][0]["type"], "brand_character")

    def test_thumbnail_subject_is_a_transparent_bust_and_links_the_maker(self):
        """آزمون: سوژهٔ تامنیل نیم‌تنهٔ شفاف است و به سازنده وصل می‌شود."""
        self.put_persona()
        self.make()
        r = self.api.post(f"{self.base}/use/thumbnail/", {"pose": "thumbs_up"}, format="json").json()
        self.assertTrue(PhotoAsset.objects.get(pk=r["asset"]).has_alpha)
        self.assertIn(f"/stores/{self.store.pk}/thumbnails?subject={r['asset']}", r["open"])
        self.assertEqual(r["title"], "با چغر چغر تر شو")

    def test_site_hero_binds_the_project_and_returns_block_props(self):
        """آزمون: قهرمانِ سایت به پروژه وصل می‌شود و props ِ بلوک را می‌دهد."""
        self.put_persona()
        self.make()
        r = self.api.post(f"{self.base}/use/site-hero/", {"project_slug": "chagher-site"}, format="json").json()
        self.assertIn(".png", r["image"])
        self.assertEqual(r["title"], "با چغر چغر تر شو")
        self.assertFalse(r["bound"])                                         # سایت‌ساز ابزارِ کارکنان است
        self.assertFalse(SiteBinding.objects.filter(project_slug="chagher-site").exists())
        User.objects.filter(pk=self.owner.pk).update(is_staff=True)
        self.owner.refresh_from_db()
        self.api.force_authenticate(self.owner)
        r = self.api.post(f"{self.base}/use/site-hero/", {"project_slug": "chagher-site"}, format="json").json()
        self.assertTrue(r["bound"])
        self.assertEqual(SiteBinding.objects.get(project_slug="chagher-site").store, self.store)

    def test_site_hero_imports_the_picture_into_the_project_media_and_the_block_renders_it(self):
        """آزمون: قهرمانِ سایت تصویر را به رسانهٔ پروژه می‌آورد و بلوک آن را نشان می‌دهد."""
        from apps.projects.models import Project

        self.put_persona()
        self.make()
        User.objects.filter(pk=self.owner.pk).update(is_staff=True)
        self.owner.refresh_from_db()
        self.api.force_authenticate(self.owner)
        (self.media / "ws").mkdir(exist_ok=True)
        with override_settings(WORKSPACES_ROOT=self.media / "ws"):
            project = Project.objects.create(name="سایتِ چغر", slug="chagher-site2")
            r = self.api.post(f"{self.base}/use/site-hero/", {"project_slug": project.slug}, format="json").json()
        self.assertRegex(r["image"], r"^m:\d+$")
        from apps.projects.builder import catalog as BC

        self.assertIn("brand_hero", BC.BLOCKS)

    def test_site_builder_brand_hero_block_exists_and_renders_the_character(self):
        """آزمون: بلوکِ قهرمانِ برندِ سایت‌ساز هست و شخصیت را رندر می‌کند."""
        from apps.projects.builder import catalog

        self.assertIn("brand_hero", catalog.BLOCKS)
        keys = {f["key"] for f in catalog.BLOCKS["brand_hero"]["fields"]}
        self.assertTrue({"title", "subtitle", "image", "bubble", "btn1"} <= keys)
        from apps.projects.builder import clean, render as BR

        b = clean.new_block("brand_hero")
        b["props"].update({"image": "/media/brand-character.png", "title": "تیترِ آزمون", "bubble": "سلام از شخصیتِ برند!", "side": "start"})
        html = BR.render_doc(clean.clean_doc({"version": 1, "blocks": [b]}), BR.Ctx(canvas=False)).html
        self.assertIn('class="nb-bubble">سلام از شخصیتِ برند!', html)
        self.assertIn('<img src="/media/brand-character.png"', html)
        self.assertIn("nb-hero-split is-start", html)
        self.assertIn("تیترِ آزمون", html)

    def test_director_overlay_has_five_transparent_stickers(self):
        """آزمون: روکشِ کارگردان پنج استیکرِ شفاف دارد."""
        self.make()
        r = self.api.post(f"{self.base}/use/director/", {}, format="json").json()
        self.assertEqual([i["key"] for i in r["items"]], ["intro", "point", "explain", "ok", "outro"])
        for i in r["items"]:
            self.assertTrue(PhotoAsset.objects.get(pk=i["asset"]).has_alpha)

    def test_inbox_card_has_avatar_and_the_persona_greeting(self):
        """آزمون: کارتِ صندوق آواتار و سلامِ پرسونا را دارد."""
        self.assertFalse(self.api.get(f"{self.base}/use/inbox/").json()["enabled"])
        self.put_persona()
        self.make()
        r = self.api.get(f"{self.base}/use/inbox/").json()
        self.assertTrue(r["enabled"])
        self.assertEqual(r["greeting"], P.CHAGHER["greeting"])
        self.assertEqual(r["signoff"], P.CHAGHER["signoff"])
        self.assertTrue(r["avatar"])

    def test_every_usage_surface_is_counted_and_listed(self):
        """آزمون: هر سطحِ استفاده شمرده و فهرست می‌شود."""
        self.put_persona()
        self.make()
        self.api.post(f"{self.base}/use/motion/", {}, format="json")
        self.api.post(f"{self.base}/use/thumbnail/", {}, format="json")
        self.api.post(f"{self.base}/use/director/", {}, format="json")
        self.api.post(f"{self.base}/templates/tip/render/", {}, format="json")
        u = self.api.get(f"{self.base}/usage/").json()
        counts = {s["key"]: s["count"] for s in u["surfaces"]}
        for k in ("motion", "thumbnail", "director", "post_template"):
            self.assertGreaterEqual(counts[k], 1, k)
        self.assertGreaterEqual(len(u["recent"]), 4)
        self.assertTrue(all(i["active"] for i in u["injection"]))

    def test_use_without_a_character_is_a_clear_persian_error(self):
        """آزمون: استفاده بدونِ شخصیت خطای فارسیِ روشن می‌دهد."""
        r = self.api.post(f"{self.base}/use/motion/", {}, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertIn("شخصیتِ دیداری", r.json()["error"]["message"])


class AIRenderTests(Base):
    """گروهِ آزمون‌های «رندرِ هوش مصنوعی» — 9 آزمون."""
    def _node(self, online=False, ready=True):
        """کمکیِ آزمون: گرهٔ ComfyUIِ ساختگی (آنلاین/آفلاین، آماده یا ناآماده) می‌سازد.
        ورودی: online = False، ready = True؛ خروجی: مقدارِ n.
        اثر: نوشتن در دیتابیس؛ مدل‌ها: ComputeNode؛ فراخوانی‌ها: objects.create.
        """
        caps = {"comfyui": True, "kinds": ["brandchar.render", "comfy.profile"], "agent": "2.27", "comfy_profiles": ["flux-edit-balanced", "flux-product-balanced"],
                "comfy_nodes": ["KSampler", "ApplyPulidFlux"], "brandchar": {"ready": ready}}
        n = ComputeNode.objects.create(name="gpu-bc", capabilities=caps, last_seen=timezone.now() if online else None)
        return n

    def test_no_registered_node_is_a_clear_persian_error_and_nothing_is_queued(self):
        """آزمون: نبودِ گرهٔ ثبت‌شده خطای فارسیِ روشن است و چیزی در صف نمی‌رود."""
        c = self.make()
        r = self.api.post(f"{self.base}/characters/{c['id']}/ai-render/", {"mode": "illustrated"}, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertEqual(r.json()["error"]["message"], friendly_errors.NOT_READY)   # مشتری جملهٔ ساده می‌بیند
        self.assertEqual(ComputeJob.objects.count(), 0)

    def test_node_off_job_waits_in_the_durable_queue_with_a_persian_status(self):
        """آزمون: کارِ گرهٔ خاموش در صفِ ماندگار با وضعِ فارسی منتظر می‌ماند."""
        self._node(online=False)
        c = self.make()
        r = self.api.post(f"{self.base}/characters/{c['id']}/ai-render/", {"mode": "3d", "pose": "wave", "extra": "پس‌زمینهٔ ساده"}, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        b = r.json()
        self.assertEqual(b["state"], "queued")
        self.assertIn("خاموش", b["message"])
        job = ComputeJob.objects.get(uid=b["compute_uid"])
        self.assertEqual(job.kind, "brandchar.render")
        self.assertEqual(job.state, ComputeJob.State.QUEUED)
        self.assertEqual(job.payload["mode"], "3d")
        self.assertIn("3D", job.payload["prompt"])
        self.assertIn("reference.png", job.inputs)
        self.assertEqual(job.payload["denoise"], ai_render.MODES["3d"]["denoise"])
        jobs = self.api.get(f"{self.base}/characters/{c['id']}/ai-jobs/").json()
        self.assertEqual(jobs["items"][0]["state"], "queued")
        self.assertFalse(jobs["node"]["online"])
        self.assertTrue(jobs["node"]["known"])
        self.assertEqual(jobs["node"]["identity_tools"], ["pulid"])
        self.assertEqual(jobs["node"]["profiles"], ["flux-edit-balanced", "flux-product-balanced"])

    def test_the_kind_is_routed_only_to_nodes_that_advertise_it_and_waits_when_not_ready(self):
        """آزمون: نوعِ کار فقط به گره‌هایی که آن را اعلام کرده‌اند می‌رود و در نبودشان منتظر می‌ماند."""
        old = ComputeNode.objects.create(name="old", capabilities={"comfyui": True, "kinds": ["comfy.profile"], "agent": "2.26"}, last_seen=timezone.now())
        job = ComputeJob(kind="brandchar.render", payload={})
        self.assertTrue(C.kind_unsupported(old, job))
        self.assertTrue(C.job_blocked(old, job))
        ok = self._node(online=True, ready=True)
        self.assertFalse(C.job_blocked(ok, job))
        waiting = ComputeNode.objects.create(name="noflux", capabilities={"comfyui": True, "kinds": ["brandchar.render"], "agent": "2.27", "brandchar": {"ready": False}}, last_seen=timezone.now())
        self.assertTrue(C.job_blocked(waiting, job))
        self.assertEqual(C.capability_for("brandchar.render"), "comfyui")

    def test_finished_job_becomes_an_asset_a_sticker_and_a_consistency_check(self):
        """آزمون: کارِ تمام‌شده دارایی، استیکر و سنجشِ ثبات می‌شود."""
        self._node(online=True)
        c = self.make(style="flat")
        row = self.api.post(f"{self.base}/characters/{c['id']}/ai-render/", {"mode": "illustrated"}, format="json").json()
        job = ComputeJob.objects.get(uid=row["compute_uid"])
        # گره «آزاد کرد»: یک تصویرِ نقاشی‌شده با رنگ‌های شخصیت روی زمینهٔ ساده
        from .engine import render as R
        from . import selftest

        doc = selftest.chagher_doc("flat")
        fake, _ = R.sticker(doc, pose="stand", expression="happy", height_px=900)
        bg = Image.new("RGB", (1024, 1024), (236, 238, 242))
        fake.thumbnail((900, 940))
        bg.paste(fake, ((1024 - fake.width) // 2, 40), fake)
        path = C.output_path(job, "image_00001_.png")
        bg.save(path)
        job.state = ComputeJob.State.COMPLETED
        job.result = {"outputs": [{"name": "image_00001_.png", "path": "outputs/image_00001_.png", "size": path.stat().st_size, "media": "image"}], "meta": {}}
        job.save()
        jobs = self.api.get(f"{self.base}/characters/{c['id']}/ai-jobs/").json()["items"]
        self.assertEqual(jobs[0]["state"], "done", jobs[0])
        self.assertTrue(jobs[0]["asset"]["url"])
        self.assertTrue(PhotoAsset.objects.get(pk=jobs[0]["sticker"]["id"]).has_alpha)
        chk = jobs[0]["check"]
        self.assertIsNotNone(chk["palette_score"])
        self.assertGreaterEqual(chk["silhouette"], 0.4)
        self.assertTrue(chk["ok"], chk)
        again = self.api.get(f"{self.base}/characters/{c['id']}/ai-jobs/").json()["items"]
        self.assertEqual(again[0]["state"], "done")
        self.assertEqual(PhotoAsset.objects.filter(source_ref__startswith="brandchar:").count(), 2)

    def test_the_real_logo_replaces_what_the_model_drew_on_the_chest(self):
        """آزمون: مدل به‌جای لوگو نوشتهٔ ساختگی می‌کشد؛ لوگوی واقعی روی همان برچسب می‌نشیند و نوارِ سفیدِ لباس دست نمی‌خورد."""
        from PIL import ImageDraw

        box = (480, 430, 550, 500)
        ai = Image.new("RGB", (1024, 1024), (20, 110, 135))
        d = ImageDraw.Draw(ai)
        d.rectangle((400, 480, 620, 492), fill=(255, 255, 255))                                                   # نوارِ سفیدِ لباس
        d.rounded_rectangle((478, 428, 554, 504), 9, fill=(255, 255, 255), outline=(15, 80, 100), width=4)
        d.text((490, 460), "bantie", fill=(200, 0, 0))
        logo = Image.new("RGBA", (200, 80), (0, 0, 0, 0))
        ImageDraw.Draw(logo).rectangle((10, 10, 190, 70), fill=(0, 60, 220, 255))
        out, ok = ai_render.put_logo(ai, logo, box)
        self.assertTrue(ok)
        px = np.asarray(out).astype(int)
        inside = px[434:498, 484:548].reshape(-1, 3)
        self.assertFalse(((inside[:, 0] > 150) & (inside[:, 1] < 90)).any(), "نوشتهٔ ساختگی مانده است")
        self.assertGreater(((inside[:, 2] > 180) & (inside[:, 0] < 60)).mean(), 0.15)
        self.assertTrue((px[486, 410:470] == 255).all() and (px[470, 410:470] == [20, 110, 135]).all())            # بیرونِ برچسب دست‌نخورده
        self.assertTrue((px[440:490, 479] < 120).all())                                                            # قابِ برچسب سالم است
        plain = Image.new("RGB", (1024, 1024), (20, 110, 135))
        same, ok = ai_render.put_logo(plain, logo, box)                                                            # برچسبی نیست ⇒ دست نمی‌زند
        self.assertFalse(ok)
        self.assertEqual(same.tobytes(), plain.tobytes())

    def test_the_model_never_sees_the_logo(self):
        """آزمون: مرجعِ فرستاده‌شده به مدل برچسبِ سفیدِ خالی دارد و جای آن پیدا می‌شود."""
        from . import selftest

        doc = selftest.chagher_doc("flat")
        box = ai_render.badge_box(doc, "stand", "happy")
        self.assertTrue(box and 40 < box[2] - box[0] < 120, box)
        ref = Image.open(io.BytesIO(ai_render.reference_png(doc, "stand", "happy", ai_render.blank_logo()))).convert("RGB")
        cx, cy = (box[0] + box[2]) // 2, (box[1] + box[3]) // 2
        self.assertTrue((np.asarray(ref)[cy - 12:cy + 12, cx - 12:cx + 12] == 255).all())

    def test_a_drifting_ai_image_is_flagged(self):
        """آزمون: تصویرِ هوش‌مصنوعیِ منحرف علامت می‌خورد."""
        from . import selftest

        doc = selftest.chagher_doc("flat")
        wrong = Image.new("RGBA", (400, 500), (0, 0, 0, 0))
        from PIL import ImageDraw

        ImageDraw.Draw(wrong).ellipse((40, 40, 360, 460), fill=(240, 30, 120, 255))
        res = ai_render.consistency(doc, wrong, None)
        self.assertFalse(res["ok"])
        self.assertTrue(res["notes"])

    def test_failed_job_shows_the_error(self):
        """آزمون: کارِ ناموفق خطا را نشان می‌دهد."""
        self._node(online=True)
        c = self.make()
        row = self.api.post(f"{self.base}/characters/{c['id']}/ai-render/", {"mode": "illustrated"}, format="json").json()
        ComputeJob.objects.filter(uid=row["compute_uid"]).update(state=ComputeJob.State.FAILED, error="ComfyUI execution error: out of memory")
        jobs = self.api.get(f"{self.base}/characters/{c['id']}/ai-jobs/").json()["items"]
        self.assertEqual(jobs[0]["state"], "failed")
        self.assertEqual(jobs[0]["error"], friendly_errors.TOO_HEAVY)   # مشتری جملهٔ ساده می‌بیند

    def test_look_mode_uses_the_looks_library_and_refuses_unknown_looks(self):
        """آزمون: حالتِ «سبک» از کتابخانهٔ سبک‌ها استفاده می‌کند و سبکِ ناشناخته را رد می‌کند."""
        self._node(online=False)
        c = self.make()
        from apps.looks import library

        key = next(iter(library.STYLES))
        r = self.api.post(f"{self.base}/characters/{c['id']}/ai-render/", {"mode": "look", "look": key}, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual(r.json()["look"], key)
        self.assertTrue(r.json()["look_fa"])
        self.assertEqual(self.api.post(f"{self.base}/characters/{c['id']}/ai-render/", {"mode": "look", "look": "nope"}, format="json").status_code, 400)
        self.assertEqual(self.api.post(f"{self.base}/characters/{c['id']}/ai-render/", {"mode": "look"}, format="json").status_code, 400)

    def test_the_prompt_carries_the_identity_of_the_locked_character_only(self):
        """آزمون: پرامپت فقط هویتِ شخصیتِ قفل‌شده را می‌آورد."""
        c = self.make()
        p = ai_render.build_prompt(c["doc"], "illustrated")
        self.assertIn("cartoon", p["positive"])
        self.assertIn(c["doc"]["hair"], p["positive"])
        self.assertIn("real person", p["negative"])

    def test_white_shoes_on_a_light_background_stay_on_the_sticker(self):
        """کفشِ سفید روی زمینهٔ روشن با ماسکِ مرجع می‌ماند (حتی اگر مدل کمی جابه‌جا کشیده باشد)؛ زمینه، سایهٔ جدا و بیرونِ بدن پاک می‌شود."""
        im = Image.new("RGB", (400, 400), (235, 237, 240))
        d = ImageDraw.Draw(im)
        d.rectangle([160, 80, 240, 320], fill=(30, 120, 60))
        d.rectangle([160, 321, 262, 350], fill=(251, 251, 249))
        d.rectangle([150, 362, 270, 364], fill=(205, 207, 210))
        ref = Image.new("L", (400, 400), 0)
        ImageDraw.Draw(ref).rectangle([160, 80, 240, 350], fill=255)
        d.rectangle([90, 120, 159, 200], fill=(240, 200, 170))            # دست که با بدن یک حلقه می‌سازد؛ وسطش زمینه پیداست
        d.rectangle([110, 140, 159, 180], fill=(235, 237, 240))
        d.rectangle([190, 200, 215, 225], fill=(235, 237, 240))           # جیبِ هم‌رنگِ زمینه روی خودِ لباس
        r = ImageDraw.Draw(ref)
        r.rectangle([90, 120, 159, 200], fill=255)
        r.rectangle([112, 142, 157, 178], fill=0)
        plain, out = ai_render.key_background(im), ai_render.key_background(im, keep=ref)
        self.assertEqual(out.getpixel((134, 160))[3], 0)                 # زمینهٔ گیرافتاده میانِ دست و بدن
        self.assertEqual(out.getpixel((202, 212))[3], 255)               # جیب می‌ماند
        self.assertEqual(plain.getpixel((200, 338))[3], 0)               # همان ایراد: بی مرجع کفش پاک می‌شد
        self.assertEqual(out.getpixel((200, 338))[3], 255)
        self.assertEqual(out.getpixel((254, 338))[3], 255)
        for xy in ((20, 20), (320, 200), (200, 363), (300, 340)):
            self.assertEqual(out.getpixel(xy)[3], 0, xy)

    def test_key_background_makes_the_plain_background_transparent_but_keeps_the_body(self):
        """آزمون: پس‌زمینهٔ کلید زمینهٔ ساده را شفاف می‌کند ولی بدن را نگه می‌دارد."""
        from PIL import ImageDraw

        im = Image.new("RGB", (200, 200), (236, 238, 242))
        ImageDraw.Draw(im).ellipse((50, 30, 150, 190), fill=(236, 238, 242))        # بدنِ هم‌رنگِ زمینه، ولی بسته به لبه‌ها وصل نیست
        ImageDraw.Draw(im).rectangle((60, 40, 140, 180), fill=(18, 111, 133))
        out = ai_render.key_background(im)
        self.assertEqual(out.getpixel((5, 5))[3], 0)
        self.assertEqual(out.getpixel((100, 100))[3], 255)


class DirectorToolTests(Base):
    """ابزارِ «شخصیتِ برند» در کارگردانِ ویدیو: ثبت شده، با شخصیتِ اصلی کار می‌کند، بدونِ شخصیت پیامِ فارسیِ روشن می‌دهد."""

    def _ctx(self):
        """کمکیِ آزمون: زمینهٔ ابزارِ کارگردان را می‌سازد.
        خروجی: نتیجهٔ Ctx.
        مدل‌ها: PhotoAsset؛ فراخوانی‌ها: Ctx.
        """
        from services.editing.director.spec import Ctx

        def describe(ref):
            """توصیفِ مرجعِ دارایی در زمینهٔ ابزارِ کارگردان (ساختگی).
            ورودی: ref؛ خروجی: dict با کلیدهای ref/title/kind/width/height/has_audio.
            """
            a = PhotoAsset.objects.filter(pk=int(ref.split(":")[1]), store=self.store).first()
            return {"ref": ref, "title": a.title, "kind": "image", "width": a.width, "height": a.height, "has_audio": False, "duration": 0.0, "source": "photo"}

        return Ctx(describe=describe, store=self.store)

    def test_tool_is_registered_with_persian_title_and_params(self):
        """آزمون: ابزار با عنوان و پارامترِ فارسی ثبت است."""
        from services.editing.director import tools

        t = tools.TOOLS["brand_character"]
        self.assertEqual(t.title, "شخصیتِ برند")
        self.assertEqual({p.name for p in t.params}, {"action", "corner", "size", "at", "duration"})
        self.assertIn("brand_character", {x["tool"] for x in tools.catalogue_for_ui()})

    def test_the_tool_pins_a_transparent_sticker_of_the_primary_character(self):
        """آزمون: ابزار یک استیکرِ شفافِ شخصیتِ اصلی را می‌چسباند."""
        from services.editing.director import projectops as ops
        from services.editing.director.runner import apply_steps

        self.make()
        p = ops.new_project("reel")
        new, res = apply_steps(p, [{"tool": "brand_character", "params": {"action": "ok", "corner": "bl", "size": 0.3, "at": 0, "duration": "3"}}], self._ctx(), platform="reels")
        self.assertTrue(res[0]["ok"], res[0])
        clips = [c for t in new["tracks"] for c in t["clips"] if str(c.get("ref", "")).startswith("photo:")]
        self.assertEqual(len(clips), 1)
        a = PhotoAsset.objects.get(pk=int(clips[0]["ref"].split(":")[1]))
        self.assertTrue(a.has_alpha)
        self.assertAlmostEqual(clips[0]["width"], 0.3, places=2)
        self.assertEqual(UsageEvent.objects.filter(store=self.store, surface="director").count(), 1)

    def test_without_a_character_the_step_fails_with_a_clear_message(self):
        """آزمون: بدونِ شخصیت گام با پیامِ روشن شکست می‌خورد."""
        from services.editing.director import projectops as ops
        from services.editing.director.runner import apply_steps

        new, res = apply_steps(ops.new_project("reel"), [{"tool": "brand_character", "params": {}}], self._ctx(), platform="reels")
        self.assertFalse(res[0]["ok"])
        self.assertIn("شخصیتِ برندی ساخته نشده", res[0]["message"])
