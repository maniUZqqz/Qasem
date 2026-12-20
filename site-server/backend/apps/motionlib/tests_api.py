"""API ِ «کتابخانهٔ حرکت و مدل»: جست‌وجو و فیلتر، جزئیات و مجوزِ هر کلیپ، دادهٔ کلیپ/BVH/ژستِ دوبعدی، مدل‌ها، بارگذاریِ حرکت و مدل
(BVH، GLB، VRM، خراب/ناامن)، دیدپذیری و دسترسی، سازندهٔ شخصیت، حرکت‌ساز (پختن، مجوزِ ارثی)، compose، قلابِ لب، منابع و راهنما."""
# ── نقشهٔ فایل (خودکار؛ با تغییرِ ساختار به‌روز کنید) ──
# کلاس‌های آزمون: LibraryReadTests، ClipFilesTests، ModelReadTests، UploadMotionTests، UploadModelTests، VisibilityTests، BuilderTests، TimelineTests، MiscTests
# وابسته به: motionlib.catalog، motionlib.core، motionlib.ingest، motionlib.models، motionlib.tests_support
from __future__ import annotations

import io
import json

import numpy as np
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase

from apps.api_platform.models import APIKey, generate_key
from rest_framework.test import APIClient

from . import core, ingest
from .core import fixtures
from .models import AssetJob, CharacterModel, MotionClip, MotionTimeline
from .tests_support import CLIP_IDS, Base


def up(name: str, data: bytes) -> SimpleUploadedFile:
    """فایلِ آپلودی برای multipart."""
    return SimpleUploadedFile(name, data, content_type="application/octet-stream")


class LibraryReadTests(Base):
    """فهرست، جست‌وجو، فیلتر، جزئیات و مجوز."""

    def test_overview_counts_and_limits(self):
        """نمای کلی: شمارِ کلیپ/مدل، دسته‌ها، سقف‌ها، اسکلتِ NM-H22 و وضعیتِ گره."""
        r = self.api.get(self.base + "/")
        self.assertEqual(r.status_code, 200, r.content)
        b = r.json()
        self.assertEqual((b["library_clips"], b["models"]), (6, 2))
        self.assertEqual(len(b["skeleton"]["bones"]), 22)
        self.assertIn("motion_bytes", b["limits"])
        self.assertTrue({c["key"] for c in b["categories"]} >= {"gesture", "talk", "walk"})
        self.assertIn("node", b)

    def test_requires_login(self):
        """بدونِ ورود ۴۰۱."""
        self.assertEqual(APIClient().get(self.base + "/clips/").status_code, 401)

    def test_search_filters(self):
        """جست‌وجوی متن، دسته، حلقه‌شدنی، منبع، مجوز، مدت و برچسب."""
        g = lambda q: self.api.get(self.base + "/clips/?" + q).json()  # noqa: E731
        self.assertEqual(g("category=talk")["count"], 1)
        self.assertEqual(g("q=سلام")["count"], 1)
        self.assertEqual(g("q=Wave")["count"], 1)
        self.assertEqual(g("source=100style")["count"], 1)
        self.assertEqual(g("licence=CC-BY-4.0")["count"], 1)
        self.assertGreaterEqual(g("loop=1")["count"], 2)
        self.assertEqual(g("loop=1")["count"] + g("loop=0")["count"], 6)
        want = sum(1 for cid in CLIP_IDS if "مجری" in core.author.make(cid)[2]["tags"])      # از خودِ دادهٔ دست‌کلیدی (نه عددِ ثابت)
        self.assertGreaterEqual(want, 1)
        self.assertEqual(g("tag=مجری")["count"], want)                                        # برچسبِ فارسی در JSONField (catalog._tag_q)
        self.assertEqual(g("min_dur=100")["count"], 0)
        self.assertEqual(g("scope=mine")["count"], 0)
        self.assertEqual(g("scope=library")["count"], 6)
        names = [c["slug"] for c in g("sort=duration")["results"]]
        durs = [c["duration"] for c in g("sort=duration")["results"]]
        self.assertEqual(durs, sorted(durs), names)

    def test_pagination(self):
        """limit/offset."""
        a = self.api.get(self.base + "/clips/?limit=2&offset=0").json()
        b = self.api.get(self.base + "/clips/?limit=2&offset=2").json()
        self.assertEqual((a["count"], len(a["results"]), len(b["results"])), (6, 2, 2))
        self.assertFalse({c["slug"] for c in a["results"]} & {c["slug"] for c in b["results"]})

    def test_detail_shows_licence_and_attribution(self):
        """جزئیاتِ کلیپ مجوز و ذکرِ منبع را (برای نمایش در UI) دارد."""
        c = self.api.get(self.base + "/clips/style_proud_fw/").json()
        self.assertEqual(c["licence"], "CC-BY-4.0")
        self.assertIn("CC BY", c["licence_label"])
        self.assertIn("Ian Mason", c["attribution"])
        self.assertEqual(c["source_name"], "100STYLE (Mason, Starke, Komura)")
        self.assertEqual(self.api.get(self.base + "/clips/nope/").status_code, 404)

    def test_sources_and_howto(self):
        """منابع (با آنچه نیامده) و راهنمای Blender/رُبلاکس."""
        s = self.api.get(self.base + "/sources/").json()
        ids = {x["id"] for x in s["sources"]}
        self.assertTrue({"cmu", "100style", "quaternius_ual"} <= ids)
        txt = json.dumps(s["not_included"], ensure_ascii=False)
        for word in ("AMASS", "Bandai", "Mixamo", "HumanML3D"):
            self.assertIn(word, txt)
        h = self.api.get(self.base + "/howto/").json()
        self.assertIn("blender", h["howto"])
        self.assertIn("roblox", h["howto"])
        self.assertEqual(h["roblox_limits"]["mesh_triangles"], 21844)

    def test_load_pack_is_idempotent(self):
        """بارگذاریِ دوبارهٔ بسته ردیفِ تکراری نمی‌سازد."""
        from . import catalog
        catalog.load_pack(self.pack, log=lambda *_: None)
        self.assertEqual(MotionClip.objects.filter(visibility="global").count(), 6)


class ClipFilesTests(Base):
    """دادهٔ کلیپ، BVH، ژستِ دوبعدی و فایل‌های عمومی."""

    def test_clip_data_is_valid_nmclip(self):
        """data/ یک NM-Clip معتبر با ۲۲ استخوان است."""
        r = self.api.get(self.base + "/clips/nm_wave_hello/data/")
        self.assertEqual(r.status_code, 200)
        d = json.loads(r.content)
        rot, root, fps, meta = core.packfmt.unpack_dict(d)
        self.assertEqual(rot.shape[1], 22)
        self.assertEqual(d["bones"], core.skeleton.BONES)

    def test_bvh_export_roundtrips(self):
        """BVH خروجی دوباره خوانده می‌شود و همان حرکت را دارد."""
        r = self.api.get(self.base + "/clips/nm_idle_neutral/bvh/")
        self.assertEqual(r.status_code, 200)
        src = core.bvh.parse(r.content.decode("utf-8"))
        self.assertEqual(len(src.names), 22)
        out = core.retarget.to_nmh22(src)
        orig, _, _, _ = core.packfmt.from_bytes_gz(open(self.data / "motionlib" / "clips" / "nm_idle_neutral.nmclip", "rb").read())
        self.assertLess(np.degrees(core.quat.angle_between(out["rot"], orig)).max(), 0.2)

    def test_pose2d_for_puppets(self):
        """ژستِ دوبعدی با قراردادِ ماسکوت: همهٔ اجزا و زاویه‌های منطقی؛ سلام بازو را بالا می‌برد."""
        r = self.api.get(self.base + "/clips/nm_wave_hello/pose2d/?fps=12")
        self.assertEqual(r.status_code, 200)
        b = r.json()
        self.assertEqual(set(b["parts"]), set(core.pose2d.PART_NAMES))
        self.assertGreater(len(b["keyframes"]), 20)
        self.assertLess(min(k["pose"]["arm_r"]["rot"] for k in b["keyframes"]), -100)
        self.assertIn("ساعت‌گرد", b["convention"])
        self.assertEqual(self.api.get(self.base + "/clips/nm_wave_hello/pose2d/?fps=abc").status_code, 400)

    def test_compose_blends_clips(self):
        """compose: دو کلیپ را با هم‌آمیزی می‌چسباند و کلیپِ معتبر برمی‌گرداند."""
        r = self.api.post(self.base + "/compose/", {"items": [{"clip": "nm_idle_neutral"}, {"clip": "nm_wave_hello", "blend": 0.3}],
                                                    "layers": {"breathing": True, "micro": 0.4}}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        rot, root, fps, meta = core.packfmt.unpack_dict(r.json())
        self.assertGreater(rot.shape[0], 200)
        self.assertEqual(self.api.post(self.base + "/compose/", {"items": []}, format="json").status_code, 400)
        self.assertEqual(self.api.post(self.base + "/compose/", {"items": [{"clip": "zzz"}]}, format="json").status_code, 400)

    def test_visemes_hook(self):
        """قلابِ لب‌خوانی منحنیِ دهان می‌دهد و ورودیِ بد را رد می‌کند."""
        r = self.api.post(self.base + "/visemes/", {"cues": [[0.0, 0.2, "D"], [0.2, 0.5, "F"]], "fps": 30}, format="json")
        self.assertEqual(r.status_code, 200)
        m = r.json()["morphs"]
        self.assertEqual(set(m), {"aa", "ih", "ou", "ee", "oh"})
        self.assertGreater(max(m["aa"]), 0.5)
        self.assertEqual(self.api.post(self.base + "/visemes/", {"cues": [["x"]], "fps": 30}, format="json").status_code, 400)
        self.assertEqual(self.api.post(self.base + "/visemes/", {"cues": [], "fps": 30, "frames": 10 ** 7}, format="json").status_code, 400)

    def test_public_thumb_file_and_404(self):
        """بندانگشتی عمومی است؛ نبود ⇒ ۴۰۴؛ مسیرِ پیمایشی ممکن نیست."""
        c = MotionClip.objects.get(slug="nm_wave_hello")
        from . import storage
        c.thumb = "thumbs/nm_wave_hello.jpg"
        c.save()
        storage.write_bytes(c.thumb, b"\xff\xd8\xff\xe0fakejpeg")
        r = APIClient().get(self.base + "/files/thumb/nm_wave_hello/thumb.jpg")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(APIClient().get(self.base + "/files/thumb/nm_idle_neutral/x").status_code, 404)
        self.assertEqual(APIClient().get(self.base + "/files/zzz/nm_wave_hello/x").status_code, 404)
        c.thumb = "../../etc/passwd"
        c.save()
        with self.assertRaises(Exception):
            APIClient().get(self.base + "/files/thumb/nm_wave_hello/x")

    def test_api_key_access_with_scope(self):
        """کلیدِ API (برای InstAI): با دامنهٔ motionlib یا بی‌دامنه کار می‌کند؛ با دامنهٔ دیگر ۴۰۳."""
        raw, prefix, h = generate_key()
        APIKey.objects.create(store=self.store, name="instai", prefix=prefix, key_hash=h, scopes=["motionlib"])
        c = APIClient()
        r = c.get(self.base + "/clips/?category=talk", HTTP_X_API_KEY=raw)
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(r.json()["count"], 1)
        raw2, p2, h2 = generate_key()
        APIKey.objects.create(store=self.store, name="other", prefix=p2, key_hash=h2, scopes=["captions"])
        self.assertEqual(c.get(self.base + "/clips/", HTTP_X_API_KEY=raw2).status_code, 403)
        self.assertEqual(c.get(self.base + "/clips/", HTTP_X_API_KEY="up_live_bogus").status_code, 401)


class ModelReadTests(Base):
    """مدل‌ها."""

    def test_models_list_and_glb(self):
        """فهرستِ مدل‌ها، جزئیات با نگاشتِ استخوان‌ها و دریافتِ GLB."""
        r = self.api.get(self.base + "/models/").json()
        self.assertEqual({m["slug"] for m in r["results"]}, {"man", "woman_casual"})
        d = self.api.get(self.base + "/models/man/").json()
        self.assertEqual(d["rig_status"], "humanoid_ok")
        self.assertEqual(len(d["bone_map"]), 22)
        self.assertIn("CC0", d["licence_label"])
        g = self.api.get(self.base + "/models/man/glb/")
        self.assertEqual(g.status_code, 200)
        self.assertEqual(b"".join(g.streaming_content)[:4], b"glTF")
        self.assertEqual(self.api.get(self.base + "/models/zzz/glb/").status_code, 404)

    def test_builder_info(self):
        """اطلاعاتِ سازنده: بدنه‌ها، پیش‌تنظیم‌ها، پارامترهای ژست."""
        b = self.api.get(self.base + "/builder/").json()
        self.assertEqual({m["slug"] for m in b["bases"]}, {"man", "woman_casual"})
        self.assertIn("casual_blue", b["presets"])
        self.assertTrue(any(p["key"] == "arm_elev_L" for p in b["pose_params"]))


class UploadMotionTests(Base):
    """بارگذاریِ حرکت."""

    def _post(self, fname, data, **extra):
        """ارسالِ multipart: fname نامِ فایل، data بایت‌ها، extra فیلدهای فرم (مثلِ name و category)."""
        return self.api.post(self.sbase + "/clips/", dict({"file": up(fname, data)}, **extra), format="multipart")

    def test_upload_bvh_creates_private_clip(self):
        """BVH ⇒ کلیپِ خصوصیِ NM-H22 (بازهدف‌گیری، پاک‌سازی، بندانگشتی)، با مجوزِ «بارگذاریِ کاربر»."""
        txt = fixtures.make_bvh(zup=True, apose=True, names="mixamo", scale=100.0, nframes=40, amp=10.0)
        r = self._post("my wave.bvh", txt.encode(), name="سلامِ من", category="gesture")
        self.assertEqual(r.status_code, 201, r.content)
        c = r.json()["clips"][0]
        self.assertEqual((c["visibility"], c["licence"], c["kind"], c["category"]), ("private", "user-upload", "user", "gesture"))
        self.assertEqual(c["name_fa"], "سلامِ من")
        self.assertTrue(c["thumb"])
        self.assertEqual(self.api.get(c["data"]).status_code, 200)
        self.assertEqual(self.stranger_api.get(c["data"]).status_code, 404)

    def test_upload_glb_animation_becomes_clip(self):
        """GLBِ دارای انیمیشن ⇒ هر انیمیشن یک کلیپ."""
        r = self._post("anim.glb", fixtures.make_glb(animated=True), name="تست")
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual(len(r.json()["clips"]), 1)

    def test_bad_files_rejected_in_persian(self):
        """فایلِ خراب/ناامن/نوعِ ناشناخته ⇒ ۴۰۰ با پیامِ فارسی (نه ۵۰۰)."""
        for name, data in (("x.bvh", b"garbage"), ("x.glb", b"not a glb"), ("x.txt", b"hello"), ("x.glb", fixtures.make_glb(uri="../../etc/passwd")),
                           ("x.glb", fixtures.make_glb())):
            r = self._post(name, data)
            self.assertEqual(r.status_code, 400, (name, r.content))
            self.assertRegex(r.json()["error"]["message"], r"[؀-ۿ]")

    def test_size_limit(self):
        """سقفِ حجم."""
        old = ingest.LIMITS["motion_bytes"]
        ingest.LIMITS["motion_bytes"] = 1000
        try:
            self.assertEqual(self._post("x.bvh", b"x" * 2000).status_code, 400)
        finally:
            ingest.LIMITS["motion_bytes"] = old

    def test_quota(self):
        """سقفِ تعدادِ کلیپ در هر فروشگاه."""
        old = ingest.LIMITS["clips_per_store"]
        ingest.LIMITS["clips_per_store"] = 1
        try:
            txt = fixtures.make_bvh(nframes=30)
            self.assertEqual(self._post("a.bvh", txt.encode()).status_code, 201)
            self.assertEqual(self._post("b.bvh", txt.encode()).status_code, 400)
        finally:
            ingest.LIMITS["clips_per_store"] = old

    def test_fbx_goes_to_node_queue_durably(self):
        """FBX/blend به صفِ ماندگارِ گره می‌رود (کارِ compute با نوعِ motionlib.ingest_motion)؛ پاسخ ۲۰۲."""
        from apps.compute.models import ComputeJob
        r = self._post("x.fbx", b"Kaydara FBX Binary  \x00" + b"0" * 64, name="اف‌بی‌ایکس")
        self.assertEqual(r.status_code, 202, r.content)
        j = r.json()["job"]
        self.assertEqual(j["kind"], "ingest_motion")
        cj = ComputeJob.objects.get(uid=AssetJob.objects.get(pk=j["id"]).uid)
        self.assertEqual(cj.kind, "motionlib.ingest_motion")
        self.assertEqual(cj.origin, "motionlib")

    def test_viewer_cannot_upload_but_can_read(self):
        """بیننده نمی‌تواند بارگذاری کند (۴۰۳)؛ خواندن آزاد."""
        r = self.viewer_api.post(self.sbase + "/clips/", {"file": up("a.bvh", fixtures.make_bvh().encode())}, format="multipart")
        self.assertEqual(r.status_code, 403, r.content)
        self.assertEqual(self.viewer_api.get(self.sbase + "/clips/").status_code, 200)
        self.assertEqual(self.stranger_api.get(self.sbase + "/clips/").status_code, 404)


class UploadModelTests(Base):
    """بارگذاریِ مدل."""

    def _post(self, fname, data, **extra):
        """ارسالِ multipart: fname نامِ فایل، data بایت‌ها، extra فیلدهای فرم (مثلِ name)."""
        return self.api.post(self.sbase + "/models/", dict({"file": up(fname, data)}, **extra), format="multipart")

    def test_small_humanoid_glb_is_ready_immediately(self):
        """GLBِ کوچکِ انسان‌نما بدونِ گره آماده می‌شود: اسکلت وارسی، نگاشت و پیش‌نمایش."""
        r = self._post("hero.glb", fixtures.make_glb(), name="قهرمان")
        self.assertEqual(r.status_code, 201, r.content)
        m = r.json()["model"]
        self.assertEqual((m["status"], m["rig_status"], m["kind"], m["licence"]), ("ready", "humanoid_ok", "uploaded", "user-upload"))
        self.assertEqual(m["bones"], 22)
        self.assertTrue(m["glb"])
        self.assertIsNone(r.json()["job"])
        self.assertEqual(self.api.get(m["glb"]).status_code, 200)

    def test_vrm_license_warning(self):
        """مجوزِ VRM خوانده می‌شود؛ محدودیتِ تجاری هشدارِ فارسی می‌دهد."""
        r = self._post("avatar.vrm", fixtures.make_vrm_glb(commercial="Disallow"), name="آواتار")
        self.assertEqual(r.status_code, 201, r.content)
        m = r.json()["model"]
        self.assertTrue(any("تجاری" in w for w in m["warnings"]), m["warnings"])
        self.assertIn("Fixture VRM", m["attribution"])

    def test_unrigged_model_is_queued_for_autorig(self):
        """مدلِ بی‌اسکلت ⇒ وضعیتِ «processing» و کارِ ingest_model روی گره (اسکلت‌گذاریِ خودکار)."""
        r = self._post("static.glb", fixtures.make_glb(skin=False), name="بی‌اسکلت")
        self.assertEqual(r.status_code, 201, r.content)
        b = r.json()
        self.assertEqual((b["model"]["status"], b["model"]["rig_status"]), ("processing", "needs_rig"))
        self.assertEqual(b["job"]["kind"], "ingest_model")

    def test_limits_and_bad_models(self):
        """سقفِ مثلث/استخوان، فایلِ خراب و قالبِ ناشناخته."""
        for name, data in (("x.glb", b"junk"), ("x.zip", b"PK"), ("x.glb", fixtures.make_glb(uri="http://evil/x.bin"))):
            self.assertEqual(self._post(name, data).status_code, 400, name)
        old = ingest.LIMITS["triangles"]
        ingest.LIMITS["triangles"] = 0
        try:
            self.assertEqual(self._post("x.glb", fixtures.make_glb()).status_code, 400)
        finally:
            ingest.LIMITS["triangles"] = old

    def test_brand_character_designation(self):
        """«شخصیتِ برندِ فروشگاه»: فقط مدلِ آماده با اسکلت؛ یکی در هر فروشگاه؛ در فهرست اول می‌آید؛ مدلِ بی‌اسکلت رد می‌شود."""
        a = self._post("a.glb", fixtures.make_glb(), name="الف").json()["model"]
        b = self._post("b.glb", fixtures.make_glb(), name="ب").json()["model"]
        self.assertFalse(a["is_brand"])
        r = self.api.patch(self.sbase + "/models/%s/" % a["slug"], {"is_brand": True}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        self.assertTrue(r.json()["is_brand"])
        self.assertTrue(self.api.patch(self.sbase + "/models/%s/" % b["slug"], {"is_brand": True}, format="json").json()["is_brand"])
        self.assertFalse(CharacterModel.objects.get(slug=a["slug"]).is_brand)          # فقط یکی
        rows = self.api.get(self.sbase + "/models/").json()["results"]
        self.assertEqual(rows[0]["slug"], b["slug"])
        self.assertFalse(self.api.patch(self.sbase + "/models/%s/" % b["slug"], {"is_brand": False}, format="json").json()["is_brand"])
        u = self._post("u.glb", fixtures.make_glb(skin=False), name="بی‌اسکلت").json()["model"]
        r = self.api.patch(self.sbase + "/models/%s/" % u["slug"], {"is_brand": True}, format="json")
        self.assertEqual(r.status_code, 400)

    def test_delete_and_edit_permissions(self):
        """سازنده و مدیر ویرایش/حذف می‌کنند؛ عضوِ معمولیِ دیگر نه؛ فایل پاک می‌شود."""
        m = self._post("hero.glb", fixtures.make_glb(), name="الف").json()["model"]
        url = "%s/models/%s/" % (self.sbase, m["slug"])
        self.assertEqual(self.member_api.patch(url, {"name_fa": "هک"}, format="json").status_code, 403)
        self.assertEqual(self.api.patch(url, {"name_fa": "ب", "visibility": "store"}, format="json").json()["visibility"], "store")
        self.assertEqual(self.member_api.get(url).status_code, 200)
        from . import storage
        self.assertIsNotNone(storage.read_bytes("models/%s/model.glb" % m["slug"]))
        self.assertEqual(self.api.delete(url).status_code, 204)
        self.assertIsNone(storage.read_bytes("models/%s/model.glb" % m["slug"]))


class VisibilityTests(Base):
    """private / store / global."""

    def test_private_store_visibility_and_sharing(self):
        """خصوصی فقط برای سازنده؛ با «تیم» برای اعضا؛ بیگانه هرگز."""
        c = self.api.post(self.sbase + "/clips/", {"file": up("a.bvh", fixtures.make_bvh(nframes=30).encode()), "name": "خصوصی"}, format="multipart").json()["clips"][0]
        listing = lambda cl: [x["slug"] for x in cl.get(self.base + "/clips/?scope=mine").json()["results"]]  # noqa: E731
        self.assertIn(c["slug"], listing(self.api))
        self.assertNotIn(c["slug"], listing(self.member_api))
        self.assertEqual(self.member_api.get(self.base + "/clips/%s/" % c["slug"]).status_code, 404)
        self.assertEqual(self.api.patch("%s/clips/%s/" % (self.sbase, c["slug"]), {"visibility": "store"}, format="json").status_code, 200)
        self.assertIn(c["slug"], listing(self.member_api))
        self.assertNotIn(c["slug"], listing(self.stranger_api))
        self.assertEqual(self.stranger_api.get(self.base + "/clips/%s/" % c["slug"]).status_code, 404)
        self.assertEqual(self.api.patch("%s/clips/%s/" % (self.sbase, c["slug"]), {"visibility": "global"}, format="json").json()["visibility"], "store")
        self.assertEqual(self.api.delete("%s/clips/%s/" % (self.sbase, c["slug"])).status_code, 204)


class BuilderTests(Base):
    """سازندهٔ شخصیت."""

    def _build(self, **params):
        """ساختِ شخصیت."""
        return self.api.post(self.sbase + "/models/build/", {"name": "برندِ من", "params": dict({"base": "man"}, **params)}, format="json")

    def test_build_character_with_preset_and_colors(self):
        """رنگ‌ها و پیش‌تنظیم و قد پاک‌سازی و ذخیره می‌شود؛ مدلِ ساخته‌شده فایلِ جدا ندارد و رتبهٔ «ساخته‌شده» دارد."""
        r = self._build(preset="casual_blue", colors={"hair": "#112233", "top": "#FF0000"}, height_scale=1.3)
        self.assertEqual(r.status_code, 201, r.content)
        m = r.json()
        bp = m["build_params"]
        self.assertEqual((m["kind"], m["status"], m["rig_status"]), ("built", "ready", "humanoid_ok"))
        self.assertEqual(bp["height_scale"], 1.15)
        self.assertEqual(bp["colors"]["hair"], "#112233")
        self.assertEqual(bp["colors"]["top"], "#ff0000")
        self.assertEqual(bp["colors"]["bottom"], "#2b2f3a")
        self.assertEqual(self.api.get(m["glb"]).status_code, 200)
        # حذفِ مدلِ ساخته‌شده فایلِ بدنه را پاک نمی‌کند
        self.assertEqual(self.api.delete("%s/models/%s/" % (self.sbase, m["slug"])).status_code, 204)
        self.assertEqual(self.api.get(self.base + "/models/man/glb/").status_code, 200)

    def test_build_validation(self):
        """بدنه/رنگ/پیش‌تنظیمِ نامعتبر ⇒ ۴۰۰ فارسی."""
        for kw in (dict(base="zzz"), dict(colors={"hair": "red"}), dict(colors={"wings": "#ffffff"}), dict(preset="nope")):
            r = self._build(**kw)
            self.assertEqual(r.status_code, 400, kw)
            self.assertRegex(r.json()["error"]["message"], r"[؀-ۿ]")

    def test_patch_build_params_keeps_base(self):
        """ویرایشِ پارامترها بدنه را عوض نمی‌کند و قد را به‌روز می‌کند."""
        m = self._build().json()
        r = self.api.patch("%s/models/%s/" % (self.sbase, m["slug"]), {"build_params": {"base": "woman_casual", "height_scale": 1.1, "colors": {"eyes": "#00ff00"}}}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(r.json()["build_params"]["base"], "man")
        self.assertAlmostEqual(r.json()["height_m"], 1.7 * 1.1, places=2)


class TimelineTests(Base):
    """حرکت‌ساز."""

    DOC = {"items": [{"clip": "nm_idle_neutral"}, {"clip": "nm_wave_hello", "trim": [0.0, 2.0], "speed": 1.5, "mirror": True, "blend": 0.3},
                     {"type": "keys", "duration": 2.0, "keys": [[0.0, {}], [1.0, {"arm_elev_R": 40, "head_yaw": 20}]]}],
           "layers": {"breathing": True, "micro": 0.3}, "loop": False}

    def test_bake_creates_clip_and_keeps_licence(self):
        """پختن: کلیپِ تازه؛ مجوز = سخت‌گیرانه‌ترین مجوزِ کلیپ‌های استفاده‌شده و ذکرِ منبع حفظ می‌شود."""
        doc = json.loads(json.dumps(self.DOC))
        doc["items"].append({"clip": "style_proud_fw"})
        r = self.api.post(self.sbase + "/bake/", {"doc": doc, "name": "ترکیبی", "category": "gesture"}, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        c = r.json()
        self.assertEqual((c["kind"], c["source"], c["licence"]), ("built", "builder", "CC-BY-4.0"))
        self.assertIn("Ian Mason", c["attribution"])
        rot, root, fps, meta = core.packfmt.unpack_dict(json.loads(self.api.get(c["data"]).content))
        self.assertGreater(rot.shape[0], 150)
        self.assertTrue(np.isfinite(rot).all())

    def test_timeline_crud_and_bake(self):
        """ساخت/ذخیره/پختنِ نوارِ زمانی؛ خصوصی بودن؛ حلقه."""
        r = self.api.post(self.sbase + "/timelines/", {"name": "نوار", "doc": dict(self.DOC, loop=True)}, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        pk = r.json()["id"]
        self.assertEqual(self.member_api.get("%s/timelines/%d/" % (self.sbase, pk)).status_code, 404)
        self.assertEqual(self.member_api.get(self.sbase + "/timelines/").json()["results"], [])
        b = self.api.post("%s/timelines/%d/" % (self.sbase, pk), {"name": "خروجی"}, format="json")
        self.assertEqual(b.status_code, 201, b.content)
        self.assertTrue(b.json()["clip"]["loopable"])
        self.assertEqual(MotionTimeline.objects.get(pk=pk).baked_clip.slug, b.json()["clip"]["slug"])
        self.assertEqual(self.api.put("%s/timelines/%d/" % (self.sbase, pk), {"visibility": "store"}, format="json").json()["visibility"], "store")
        self.assertEqual(len(self.member_api.get(self.sbase + "/timelines/").json()["results"]), 1)
        self.assertEqual(self.api.delete("%s/timelines/%d/" % (self.sbase, pk)).status_code, 204)

    def test_invalid_documents(self):
        """سندِ نامعتبر ⇒ ۴۰۰ فارسی (کلیپِ ناموجود، بازهٔ برش، پارامترِ ناشناخته، تعدادِ زیاد)."""
        bad = [{"items": []}, {"items": [{"clip": "zzz"}]}, {"items": [{"clip": "nm_wave_hello", "trim": [2, 1]}]},
               {"items": [{"type": "keys", "duration": 2, "keys": [[0, {"nope": 1}]]}]}, {"items": [{"clip": "nm_wave_hello"}] * 60},
               {"items": [{"type": "keys", "duration": 2, "keys": [[5, {}]]}]}]
        for d in bad:
            r = self.api.post(self.sbase + "/bake/", {"doc": d}, format="json")
            self.assertEqual(r.status_code, 400, d)
            self.assertRegex(r.json()["error"]["message"], r"[؀-ۿ]")

    def test_cannot_use_invisible_clip(self):
        """کلیپِ خصوصیِ دیگران در نوار قابلِ استفاده نیست."""
        c = self.api.post(self.sbase + "/clips/", {"file": up("a.bvh", fixtures.make_bvh(nframes=30).encode())}, format="multipart").json()["clips"][0]
        r = self.member_api.post(self.sbase + "/bake/", {"doc": {"items": [{"clip": c["slug"]}]}}, format="json")
        self.assertEqual(r.status_code, 400)


class ModelListBoneMapTests(Base):
    """فهرستِ مدل‌ها برای نمایشگرِ سه‌بعدی bone_map و build_params را دارد (نه فقط جزئیات)."""

    def test_list_rows_carry_bone_map_and_build_params(self):
        """هر ردیفِ GET motionlib/models/ کلیدهای bone_map و build_params دارد؛ مدلِ آماده ۲۲ نگاشت."""
        rows = self.api.get(self.base + "/models/").json()["results"]
        self.assertTrue(rows)
        for r in rows:
            self.assertIn("bone_map", r)
            self.assertIn("build_params", r)
        self.assertTrue(any(len(r["bone_map"]) == 22 for r in rows))


class PublicFilesThrottleTests(SimpleTestCase):
    """بندانگشتی‌های عمومی سقفِ جدای سخاوتمندانه دارند (نه سقفِ anon ِ ۳۰ در دقیقه)."""

    def test_public_files_use_their_own_generous_throttle(self):
        """PublicFileView فقط PublicFilesThrottle دارد و سقفش دست‌کم ۶۰۰ در دقیقه است."""
        from apps.motionlib.views import PublicFileView, PublicFilesThrottle
        self.assertEqual(PublicFileView.throttle_classes, [PublicFilesThrottle])
        n, per = PublicFilesThrottle().parse_rate(PublicFilesThrottle.rate)
        self.assertGreaterEqual(n * 60 / per, 600)
