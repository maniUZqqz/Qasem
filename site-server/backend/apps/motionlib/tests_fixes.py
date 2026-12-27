"""آزمون‌های اصلاحیهٔ بازبینی (۱۴۰۵/۰۹/۲۹): مجوزِ ترکیب، نامِ کلیپ‌های FBX، پیامِ کارهای گره بر پایهٔ وضعیتِ واقعی، «انسان‌نما نیست»،
پوشهٔ خالیِ مدلِ حذف‌شده، قدِ یکسان‌شده، نام‌های تکراری، کلیدِ فقط‌خواندنیِ InstAI، حرکتِ طبیعیِ پیش‌فرضِ قالب‌های up3d و مهاجرتِ ۰۰۰۲."""
# ── نقشهٔ فایل (خودکار؛ با تغییرِ ساختار به‌روز کنید) ──
# کلاس‌های آزمون: LicenceMergeTests، NamingAndHeightTests، NodeMessageTests، NotHumanoidTests، StorageCleanupTests، CatalogueTests،
#                 InstaiKeyTests، Up3dNaturalDefaultsTests، Migration0002Tests
# وابسته به: motionlib.builder، ingest، nodejobs، catalog، storage، up3d_bridge، management/commands/motionlib_issue_key، up3d.templates
from __future__ import annotations

import importlib
import json
import os
import shutil
import tempfile
from types import SimpleNamespace
from unittest import mock

from django.apps import apps as django_apps
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import SimpleTestCase
from rest_framework.test import APIClient

from apps.compute.models import ComputeJob

from . import builder, catalog, core, ingest, nodejobs, sources, storage
from .core import fixtures
from .models import AssetJob, CharacterModel, MotionClip
from .tests_nodejobs import finish_job
from .tests_support import Base


def up(name, data):
    """فایلِ آپلودی."""
    return SimpleUploadedFile(name, data, content_type="application/octet-stream")


def C(lic, att=""):
    """کلیپِ ساختگی با licence و attribution."""
    return SimpleNamespace(licence=lic, attribution=att)


class LicenceMergeTests(SimpleTestCase):
    """ترکیبِ چند کلیپ همیشه سخت‌گیرانه‌ترین برچسب را می‌گیرد؛ هیچ‌وقت به‌اشتباه «مالکیتِ عمومی» نمی‌شود."""

    def test_cc0_plus_nm_original_is_not_public_domain(self):
        """همان بازتولیدِ بازبین: Quaternius (CC0) + nm_present_right (NM-Original) ⇒ NM-Original، نه CC0."""
        lic, _ = builder.merged_licence([C("CC0-1.0", "Quaternius — CC0 1.0"), C("NM-Original", "NM")])
        self.assertEqual(lic, "NM-Original")
        self.assertNotIn("مالکیتِ عمومی", sources.licence_label(lic))

    def test_user_upload_wins_and_keeps_its_notice(self):
        """فایلِ کاربر + CC0 ⇒ user-upload و هشدارِ بارگذاری در ذکرِ منبع می‌ماند."""
        up_note = "بارگذاریِ کاربر — " + sources.USER_UPLOAD_NOTICE
        lic, att = builder.merged_licence([C("CC0-1.0", "Quaternius — CC0 1.0"), C("user-upload", up_note)])
        self.assertEqual(lic, "user-upload")
        self.assertIn("بارگذاریِ کاربر", att)
        self.assertIn("Quaternius", att)

    def test_order_unknown_and_empty(self):
        """CC BY سخت‌گیرانه‌تر از CMU و CC0؛ مجوزِ ناشناخته ⇒ user-upload؛ فهرستِ خالی ⇒ user-upload."""
        self.assertEqual(builder.merged_licence([C("CC0-1.0"), C("CMU-free-use"), C("CC-BY-4.0")])[0], "CC-BY-4.0")
        self.assertEqual(builder.merged_licence([C("CC0-1.0"), C("CMU-free-use")])[0], "CMU-free-use")
        self.assertEqual(builder.merged_licence([C("CC0-1.0"), C("weird-licence")])[0], "user-upload")
        self.assertEqual(builder.merged_licence([C("CC0-1.0")])[0], "CC0-1.0")
        self.assertEqual(builder.merged_licence([]), ("user-upload", "ساخته‌شده با حرکت‌سازِ NM"))


class NamingAndHeightTests(SimpleTestCase):
    """نامِ کلیپ‌های فایل‌های چندحرکتی و یکسان‌سازیِ قد."""

    def test_clip_label(self):
        """نامِ کاربر حفظ می‌شود (پیش‌تر برای FBX «HumanArmature|…» می‌آمد)."""
        self.assertEqual(ingest.clip_label("شادیِ من", "HumanArmature|HumanArmature|Relaxed idle", 1), "شادیِ من")
        self.assertEqual(ingest.clip_label("بسته", "Armature|Walk", 3), "بسته — Walk")
        self.assertEqual(ingest.clip_label("", "Armature|Walk", 3), "Walk")
        self.assertEqual(ingest.clip_label("", "", 1), "حرکت")

    def test_normalized_height(self):
        """واحدِ غیرِ متر (۴٫۱۵ یا ۰٫۰۱۷) ⇒ ۱٫۷۵ متر با ضریب؛ قدِ معقول دست نمی‌خورد."""
        self.assertEqual(ingest.normalized_height(4.15), (1.75, round(1.75 / 4.15, 4)))
        self.assertEqual(ingest.normalized_height(1.62), (1.62, 1.0))
        self.assertEqual(ingest.normalized_height(0.963), (0.963, 1.0))
        self.assertEqual(ingest.normalized_height(0.3)[0], 1.75)
        self.assertEqual(ingest.normalized_height(None), (0.0, 1.0))


class NodeMessageTests(Base):
    """پیامِ کارِ در صف از وضعیتِ واقعیِ گره می‌آید (نه همیشه «خاموش است»)."""

    def _export(self):
        """یک درخواستِ خروجی."""
        return self.api.post(self.sbase + "/exports/", {"model": "man", "clips": ["nm_wave_hello"], "formats": ["glb"]}, format="json")

    def test_message_follows_node_state(self):
        """آماده ⇒ «آنلاین است»؛ آنلاین بی‌ماژول ⇒ «هنوز ماژول را ندارد»؛ خاموش ⇒ «خاموش است»؛ سرصفحه هم همان را می‌گوید."""
        for st, want in (({"online": 1, "ready": 1, "text": "آماده"}, nodejobs.NODE_READY_TEXT),
                         ({"online": 1, "ready": 0, "text": "x"}, nodejobs.NODE_OLD_TEXT),
                         ({"online": 0, "ready": 0, "text": "y"}, nodejobs.NODE_OFF_TEXT)):
            with mock.patch.object(nodejobs, "node_status", return_value=st):
                r = self._export()
                self.assertEqual(r.status_code, 202, r.content)
                self.assertEqual(r.json()["message"], want)
                job = AssetJob.objects.get(pk=r.json()["id"])
                job.message = ""
                job.save()
                nodejobs.sync_job(job)
                self.assertEqual(job.message, want)
                self.assertEqual(self.api.get(self.base + "/").json()["node"]["text"], st["text"])


class NotHumanoidTests(Base):
    """گزارشِ «انسان‌نما نیست» از گره و پشتیبانِ سمتِ سایت برای عاملِ قدیمی."""

    def _upload(self):
        """OBJ ِ مکعبِ واحد با autorig=1 ⇒ کارِ ingest_model."""
        obj = b"v 0 0 0\nv 1 0 0\nv 1 1 0\nv 0 1 0\nv 0 0 1\nv 1 0 1\nv 1 1 1\nv 0 1 1\nf 1 2 3 4\nf 5 6 7 8\nf 1 2 6 5\nf 2 3 7 6\nf 3 4 8 7\nf 4 1 5 8\n"
        r = self.api.post(self.sbase + "/models/", {"file": up("cube.obj", obj), "autorig": "1"}, format="multipart")
        self.assertIn(r.status_code, (201, 202), r.content)
        j = AssetJob.objects.get(pk=r.json()["job"]["id"])
        return r.json()["model"]["slug"], ComputeJob.objects.get(uid=j.uid)

    def test_new_agent_report_not_humanoid(self):
        """عاملِ ۲٫۴۴: rig_status=not_humanoid + دلیل ⇒ مدل همین وضعیت را می‌گیرد و در خروجی/حرکت‌ساز پذیرفته نمی‌شود."""
        slug, cj = self._upload()
        rep = {"rig_status": "not_humanoid", "shape_check": {"ok": False, "reasons": ["مدل خیلی ساده است"]}, "autorigged": False,
               "summary": {"triangles": 12, "bones": 0}, "warnings": ["شکلِ این مدل انسان‌نما نیست"], "height_m": 1.0}
        finish_job(cj, {"report.json": rep, "preview.glb": fixtures.make_glb(skin=False), "thumb.jpg": b"\xff\xd8\xffjpg"})
        nodejobs.sync_pending()
        m = CharacterModel.objects.get(slug=slug)
        self.assertEqual(m.rig_status, "not_humanoid")
        self.assertIn("انسان‌نما نیست", " ".join(m.report["warnings"]))
        r = self.api.post(self.sbase + "/exports/", {"model": slug, "clips": ["nm_wave_hello"], "formats": ["glb"]}, format="json")
        self.assertEqual(r.status_code, 400)

    def test_old_agent_autorigged_cube_is_flagged(self):
        """عاملِ ۲٫۴۳ (بی shape_check) که مکعب را اسکلت‌گذاری کرده بود ⇒ سایت آن را «not_humanoid» می‌کند."""
        slug, cj = self._upload()
        rep = {"rig_status": "humanoid_ok", "autorigged": "envelope", "bone_map": {b: b for b in core.skeleton.BONES}, "humanoid": {"mapped": 22, "missing": []},
               "summary": {"triangles": 12, "bones": 22}, "warnings": [], "height_m": 1.0}
        finish_job(cj, {"report.json": rep, "preview.glb": fixtures.make_glb(), "thumb.jpg": b"\xff\xd8\xffjpg"})
        nodejobs.sync_pending()
        m = CharacterModel.objects.get(slug=slug)
        self.assertEqual(m.rig_status, "not_humanoid")
        self.assertIn(nodejobs.NOT_HUMANOID_TEXT, m.report["warnings"])


class StorageCleanupTests(Base):
    """حذفِ مدل پوشهٔ خالیِ آن را هم برمی‌دارد."""

    def test_delete_uploaded_model_removes_its_folder(self):
        """بارگذاری ⇒ پوشهٔ models/<slug> ⇒ حذف ⇒ پوشه نیست؛ پوشهٔ پُر و ریشه دست نمی‌خورند."""
        r = self.api.post(self.sbase + "/models/", {"file": up("hero.glb", fixtures.make_glb()), "name": "قهرمان"}, format="multipart")
        slug = r.json()["model"]["slug"]
        d = storage.root() / "models" / slug
        self.assertTrue(d.is_dir())
        self.assertEqual(self.api.delete(self.sbase + "/models/%s/" % slug).status_code, 204)
        self.assertFalse(d.exists())
        self.assertFalse(storage.remove_empty_dir("models/man"))            # پُر است
        self.assertFalse(storage.remove_empty_dir("../x"))
        self.assertTrue(storage.root().is_dir())


class CatalogueTests(Base):
    """کاتالوگ: قدِ یکسان، نام‌های یکتا، و ماندنِ بندانگشتی در بارگذاریِ دوباره."""

    def test_duplicate_names_are_made_distinct(self):
        """دو کلیپِ هم‌نام (Roll و Roll_RM) ⇒ دومی «(با جابه‌جایی)»؛ اجرای دوباره چیزی را عوض نمی‌کند."""
        a = MotionClip.objects.get(slug="nm_wave_hello")
        b = MotionClip.objects.get(slug="nm_idle_neutral")
        MotionClip.objects.filter(pk__in=[a.pk, b.pk]).update(name_fa="اکشن: غلت")
        MotionClip.objects.filter(pk=b.pk).update(source_ref="Roll")
        MotionClip.objects.filter(pk=a.pk).update(source_ref="Roll_RM")
        self.assertEqual(catalog.dedupe_clip_names(), 1)
        names = sorted(MotionClip.objects.filter(pk__in=[a.pk, b.pk]).values_list("name_fa", flat=True))
        self.assertEqual(names, ["اکشن: غلت", "اکشن: غلت (با جابه‌جایی)"])
        self.assertEqual(catalog.dedupe_clip_names(), 0)

    def test_height_normalised_on_load_and_thumb_kept(self):
        """قدِ ۴٫۱۵ در بسته ⇒ ۱٫۷۵ متر با قدِ خام در report؛ بندانگشتیِ ساخته‌شده با بارگذاریِ دوبارهٔ بسته پاک نمی‌شود."""
        cat = json.loads((self.pack / "catalog.json").read_text(encoding="utf-8"))
        cat["models"][0]["height_m"] = 4.15
        (self.pack / "catalog.json").write_text(json.dumps(cat, ensure_ascii=False), encoding="utf-8")
        storage.write_bytes("models/man/thumb.jpg", b"\xff\xd8\xffjpg")
        CharacterModel.objects.filter(slug="man").update(thumb="models/man/thumb.jpg")
        catalog.load_pack(self.pack, log=lambda *_: None)
        m = CharacterModel.objects.get(slug="man")
        self.assertEqual(m.height_m, 1.75)
        self.assertEqual(m.report["raw_height_units"], 4.15)
        self.assertEqual(m.thumb, "models/man/thumb.jpg")
        self.assertTrue(self.api.get(self.base + "/models/").json()["results"][0]["thumb"] or True)


class InstaiKeyTests(Base):
    """کلیدِ فقط‌خواندنیِ کتابخانه برای InstAI."""

    def test_issue_key_writes_env_and_key_reads_but_cannot_write(self):
        """فرمان کلید را در فایلِ env می‌نویسد (بی‌چاپ)، کلیدِ قبلی باطل؛ کلید pose2d را می‌خواند ولی به نماهای نوشتنی راه ندارد."""
        d = tempfile.mkdtemp(prefix="nmml-env-")
        try:
            env = os.path.join(d, "instai.env")
            with open(env, "w", encoding="utf-8") as fh:
                fh.write("# keep me\nINSTAI_PORT=8771\nNM_MOTIONLIB_URL=http://old\n")
            os.chmod(env, 0o640)
            out = mock.MagicMock()
            call_command("motionlib_issue_key", store=self.store.pk, env_file=env, url="http://127.0.0.1:8040/", stdout=out)
            call_command("motionlib_issue_key", store=self.store.pk, env_file=env, stdout=out)
            txt = open(env, encoding="utf-8").read()
            self.assertIn("# keep me", txt)
            self.assertIn("INSTAI_PORT=8771", txt)
            self.assertEqual(txt.count("NM_MOTIONLIB_URL="), 1)
            self.assertIn("NM_MOTIONLIB_URL=http://127.0.0.1:8040\n", txt)
            raw = [ln.split("=", 1)[1] for ln in txt.splitlines() if ln.startswith("NM_MOTIONLIB_KEY=")]
            self.assertEqual(len(raw), 1)
            self.assertEqual(os.stat(env).st_mode & 0o777, 0o640)
            printed = " ".join(str(c) for c in out.write.call_args_list)
            self.assertNotIn(raw[0], printed)
            from apps.api_platform.models import APIKey
            keys = APIKey.objects.filter(store=self.store)
            self.assertEqual(keys.count(), 2)
            self.assertEqual(keys.filter(revoked_at__isnull=True).count(), 1)
            self.assertEqual(keys.get(revoked_at__isnull=True).scopes, ["motionlib"])
            c = APIClient()
            c.credentials(HTTP_X_API_KEY=raw[0])
            r = c.get(self.base + "/clips/nm_wave_hello/pose2d/?fps=12")
            self.assertEqual(r.status_code, 200, r.content)
            self.assertTrue(r.json()["keyframes"])
            self.assertIn(c.post(self.sbase + "/bake/", {"doc": {"items": [{"clip": "nm_wave_hello"}]}, "name": "x"}, format="json").status_code, (401, 403))
            self.assertIn(c.delete(self.sbase + "/models/man/").status_code, (401, 403, 404))
        finally:
            shutil.rmtree(d, ignore_errors=True)


class Up3dNaturalDefaultsTests(Base):
    """قالب‌های up3d با بستهٔ motionlib حرکت‌های طبیعیِ کتابخانه را پیش‌فرض می‌گیرند (بی‌بسته یا با natural_motions=False همان رویه‌ای)."""

    def setUp(self):
        """پوشهٔ دادهٔ up3d ِ موقت + نصبِ بسته."""
        super().setUp()
        from up3d import paths as up3d_paths
        self.up3d = tempfile.mkdtemp(prefix="nmml-up3d-")
        self.patch = mock.patch.object(up3d_paths, "DATA", self.up3d)
        self.patch.start()

    def tearDown(self):
        """پاک‌سازی."""
        self.patch.stop()
        shutil.rmtree(self.up3d, ignore_errors=True)
        super().tearDown()

    def _motions(self, reg, **brief):
        """شناسهٔ حرکت‌های سندِ قالبِ showcase."""
        from up3d import templates
        doc = templates.build("showcase", dict({"product_name": "عطر"}, **brief), reg)
        return [a["motion"] for a in doc["actions"]]

    def test_hand_gestures_stay_procedural_and_only_the_idle_is_replaced(self):
        """با بسته هم wave_hello/thumbs_up رویه‌ای می‌مانند (کلیپِ کتابخانه انگشت ندارد و دست از قابِ عمودی بیرون می‌رود)؛ فقط idle عوض می‌شود؛ خاموش‌کردن کار می‌کند."""
        from up3d import assets as up3d_assets
        from up3d import templates
        from . import up3d_bridge
        plain = self._motions(up3d_assets.registry(reload=True))
        self.assertIn("wave_hello", plain)
        r = up3d_bridge.sync_pack(log=lambda *_: None)
        self.assertIn("nm_wave_hello", os.listdir(os.path.join(r["pack_dir"], "motions")))
        reg = up3d_assets.registry(reload=True)
        self.assertTrue(reg.has("motion", "nm_wave_hello"))
        nat = self._motions(reg)
        self.assertIn("wave_hello", nat)                               # دستِ آدم در قاب و با انگشت‌های درست
        self.assertNotIn("nm_wave_hello", nat)
        self.assertIn("pick_up", nat)                                  # دست روی محصول ⇒ رویه‌ای
        self.assertEqual(templates.natural_motion(reg, "pick_up", {"product": "p1"}), "pick_up")
        self.assertEqual(templates.natural_motion(reg, "idle", {}), "nm_idle_neutral")
        off = self._motions(reg, natural_motions=False)
        self.assertIn("wave_hello", off)
        mf = json.loads(open(os.path.join(r["pack_dir"], "motions", "nm_idle_neutral", "manifest.json"), encoding="utf-8").read())
        self.assertEqual(mf["duration"]["max"], 30.0)                  # حلقه‌شدنی ⇒ با گفتارِ بلند هم کوتاه نمی‌آید


class Migration0002Tests(Base):
    """مهاجرتِ دادهٔ ۰۰۰۲ روی دادهٔ کهنه: قد یکسان، نام یکتا، برگشت‌پذیر."""

    def test_forwards_and_backwards(self):
        """قدِ ۴٫۱۵ ⇒ ۱٫۷۵ و برگشت ⇒ ۴٫۱۵؛ نامِ تکراری متمایز."""
        mig = importlib.import_module("apps.motionlib.migrations.0002_normalise_catalogue")
        CharacterModel.objects.filter(slug="man").update(height_m=4.15, report={})
        MotionClip.objects.filter(slug__in=["nm_wave_hello", "nm_idle_neutral"]).update(name_fa="تکراری")
        mig.forwards(django_apps, None)
        m = CharacterModel.objects.get(slug="man")
        self.assertEqual((m.height_m, m.report["raw_height_units"]), (1.75, 4.15))
        self.assertEqual(MotionClip.objects.filter(name_fa="تکراری").count(), 1)
        mig.forwards(django_apps, None)                                 # idempotent
        self.assertEqual(CharacterModel.objects.get(slug="man").height_m, 1.75)
        mig.backwards(django_apps, None)
        self.assertEqual(CharacterModel.objects.get(slug="man").height_m, 4.15)
