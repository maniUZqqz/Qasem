"""کارهای سرورِ پردازش برای کتابخانهٔ حرکت: صفِ ماندگار، قراردادِ ورودی/خروجی، همگام‌سازیِ نتیجه (مدل، حرکت، خروجی، پیش‌نمایش)،
خطا، دانلودِ خروجی با دسترسی، و قاعدهٔ «Blender نیست ⇒ کار در صف می‌ماند».
گره با ``apps.compute.services.finish`` شبیه‌سازی می‌شود (خروجی‌ها را در پوشهٔ کار می‌نویسیم)."""
# ── نقشهٔ فایل (خودکار؛ با تغییرِ ساختار به‌روز کنید) ──
# کلاس‌های آزمون: ExportRequestTests، NodeResultTests، BlockingRulesTests
# وابسته به: compute.models، compute.services، motionlib.nodejobs، motionlib.tests_support
from __future__ import annotations

import json

from django.core.files.uploadedfile import SimpleUploadedFile

from apps.compute import services as SV
from apps.compute.models import ComputeJob, ComputeNode

from . import core, nodejobs
from .core import fixtures
from .models import AssetJob, CharacterModel, MotionClip
from .tests_support import Base


def up(name, data):
    """فایلِ آپلودی."""
    return SimpleUploadedFile(name, data, content_type="application/octet-stream")


def finish_job(cj: ComputeJob, files: dict, meta: dict | None = None, ok: bool = True, error: str = ""):
    """شبیه‌سازیِ گره: فایل‌ها را در پوشهٔ خروجیِ کار می‌نویسد و کار را تمام می‌کند."""
    node = ComputeNode.objects.get_or_create(name="test-node")[0]
    for name, data in files.items():
        p = SV.output_path(cj, name)
        p.write_bytes(data if isinstance(data, bytes) else json.dumps(data, ensure_ascii=False).encode("utf-8"))
    SV.finish(cj, node, ok, error=error, meta=meta or {})


class ExportRequestTests(Base):
    """درخواستِ خروجی (Blender/رُبلاکس)."""

    def _post(self, **kw):
        """درخواستِ خروجی با مقادیرِ پیش‌فرض."""
        body = dict({"model": "man", "clips": ["nm_wave_hello", "nm_idle_neutral"], "formats": ["blend", "glb", "roblox"], "options": {"fps": 30}}, **kw)
        return self.api.post(self.sbase + "/exports/", body, format="json")

    def test_export_queues_durable_job_with_inputs(self):
        """کارِ motionlib.export ماندگار صف می‌شود؛ کلیپ‌های NM-Clip و GLBِ مدل ورودی‌اند؛ bone_map و گزینه‌ها در payload."""
        r = self._post()
        self.assertEqual(r.status_code, 202, r.content)
        j = AssetJob.objects.get(pk=r.json()["id"])
        cj = ComputeJob.objects.get(uid=j.uid)
        self.assertEqual((cj.kind, cj.origin, cj.category, cj.state), ("motionlib.export", "motionlib", "motionlib", "QUEUED"))
        self.assertEqual(set(cj.inputs), {"clip00.nmclip", "clip01.nmclip", "model.glb"})
        self.assertEqual(cj.payload["formats"], ["blend", "glb", "roblox"])
        self.assertEqual(len(cj.payload["bone_map"]), 22)
        self.assertEqual([c["slug"] for c in cj.payload["clips"]], ["nm_wave_hello", "nm_idle_neutral"])
        self.assertEqual(cj.payload["options"]["height_studs"], 5.5)
        rot, root, fps, _ = core.packfmt.load_gz(str(SV.job_root(cj) / "inputs" / "clip00.nmclip"))
        self.assertEqual(rot.shape[1], 22)
        self.assertTrue((SV.job_root(cj) / "inputs" / "model.glb").read_bytes().startswith(b"glTF"))

    def test_validation_errors_are_persian(self):
        """قالب/fps/قد/تعدادِ حرکت/کلیپِ ناموجود/مدلِ ناآماده."""
        for kw in (dict(formats=[]), dict(formats=["exe"]), dict(options={"fps": 17}), dict(options={"height_studs": 99}), dict(clips=["zzz"]), dict(model="zzz"),
                   dict(clips=["nm_wave_hello"] * 13)):
            r = self._post(**kw)
            self.assertEqual(r.status_code, 400, kw)
            self.assertRegex(r.json()["error"]["message"], r"[\u0600-\u06FF]")
        CharacterModel.objects.filter(slug="man").update(rig_status="needs_rig")
        self.assertEqual(self._post().status_code, 400)
        CharacterModel.objects.filter(slug="man").update(rig_status="humanoid_ok", status="processing")
        self.assertEqual(self._post().status_code, 400)

    def test_viewer_cannot_export(self):
        """بیننده نمی‌تواند خروجی بسازد."""
        r = self.viewer_api.post(self.sbase + "/exports/", {"model": "man", "clips": ["nm_wave_hello"], "formats": ["glb"]}, format="json")
        self.assertEqual(r.status_code, 403)

    def test_export_result_download_and_access(self):
        """پایانِ کار: فایل‌ها فهرست می‌شوند؛ دانلود فقط برای اعضا؛ نامِ ناموجود ۴۰۴."""
        j = AssetJob.objects.get(pk=self._post().json()["id"])
        cj = ComputeJob.objects.get(uid=j.uid)
        finish_job(cj, {"man.blend": b"BLENDER-v405", "man.glb": b"glTF....", "report.json": {"ok": True, "checks": [{"format": "blend", "ok": True}]}}, meta={"ok": True})
        r = self.api.get("%s/jobs/%d/" % (self.sbase, j.pk))
        b = r.json()
        self.assertEqual(b["status"], "done")
        self.assertEqual(set(b["result"]["files"]), {"man.blend", "man.glb"})
        self.assertTrue(b["result"]["report"]["ok"])
        url = "%s/jobs/%d/download/man.blend/" % (self.base, j.pk)
        d = self.member_api.get(url)
        self.assertEqual(d.status_code, 200)
        self.assertEqual(b"".join(d.streaming_content), b"BLENDER-v405")
        self.assertEqual(self.stranger_api.get(url).status_code, 404)
        self.assertEqual(self.api.get("%s/jobs/%d/download/report.json/" % (self.base, j.pk)).status_code, 404)
        self.assertEqual(self.api.get("%s/jobs/%d/download/../../x/" % (self.base, j.pk)).status_code, 404)

    def test_broken_files_are_reported_not_hidden(self):
        """فایلِ کنارگذاشته (report.failed): بخشی سالم ⇒ done با پیامِ روشن؛ هیچ سالم ⇒ failed با دلیلِ فارسی."""
        for files, status in (({"man.glb": b"glTF...."}, "done"), ({}, "failed")):
            j = AssetJob.objects.get(pk=self._post().json()["id"])
            rep = {"ok": False, "failed": ["man_roblox.fbx"], "warnings": ["خروجیِ «man_roblox.fbx» خراب بود و تحویل داده نشد."], "checks": []}
            finish_job(ComputeJob.objects.get(uid=j.uid), dict(files, **{"report.json": rep}), meta={"ok": False})
            b = self.api.get("%s/jobs/%d/" % (self.sbase, j.pk)).json()
            self.assertEqual(b["status"], status, b)
            self.assertIn("خراب", b["message"] if status == "done" else b["error"])

    def test_exports_of_old_agents_are_marked_and_broken_roblox_is_withdrawn(self):
        """گزارشِ بی‌هندسه (عاملِ قدیمی): بستهٔ رُبلاکس از فهرست و دانلود بیرون می‌رود، بقیه «قدیمی» نشان داده می‌شود؛ خروجیِ تازه دست نمی‌خورد."""
        j = AssetJob.objects.get(pk=self._post().json()["id"])
        cks = [{"format": "glb", "ok": True, "file": n, "detail": {"bones": 15}} for n in ("man.glb", "man_roblox.glb")]
        finish_job(ComputeJob.objects.get(uid=j.uid), {"man.glb": b"glTF....", "man_roblox.glb": b"glTF....", "report.json": {"ok": True, "checks": cks, "roblox": {"height_studs": 5.5}}}, meta={"ok": True})
        b = self.api.get("%s/jobs/%d/" % (self.sbase, j.pk)).json()["result"]
        self.assertEqual(b["files"], ["man.glb"])
        self.assertEqual((b["outdated"]["removed"], b["outdated"]["files"]), (["man_roblox.glb"], ["man.glb"]))
        self.assertEqual([(c["ok"], c["outdated"]) for c in b["report"]["checks"]], [(True, True), (False, True)])
        self.assertNotIn("roblox", b["report"])
        self.assertIn("دوباره بسازید", " ".join(b["outdated"]["texts"]))
        self.assertEqual(self.api.get("%s/jobs/%d/download/man_roblox.glb/" % (self.base, j.pk)).status_code, 404)
        self.assertEqual(self.api.get("%s/jobs/%d/download/man.glb/" % (self.base, j.pk)).status_code, 200)
        self.assertIn("man_roblox.glb", AssetJob.objects.get(pk=j.pk).result["files"])          # دیتابیس دست نمی‌خورد
        k = AssetJob.objects.get(pk=self._post().json()["id"])
        for c in cks:
            c["detail"] = {"geometry": {"ok": True, "torn": {"edges": 0}}}
        finish_job(ComputeJob.objects.get(uid=k.uid), {"man.glb": b"glTF....", "man_roblox.glb": b"glTF....", "report.json": {"ok": True, "checks": cks}}, meta={"ok": True})
        b = self.api.get("%s/jobs/%d/" % (self.sbase, k.pk)).json()["result"]
        self.assertNotIn("outdated", b)
        self.assertEqual(set(b["files"]), {"man.glb", "man_roblox.glb"})

    def test_failed_export_reports_error(self):
        """شکستِ کار ⇒ وضعیتِ failed با پیامِ خطا."""
        j = AssetJob.objects.get(pk=self._post().json()["id"])
        cj = ComputeJob.objects.get(uid=j.uid)
        cj.max_attempts = 1
        cj.attempts = 1
        cj.save()
        finish_job(cj, {}, ok=False, error="Blender crashed")
        self.assertEqual(self.api.get("%s/jobs/%d/" % (self.sbase, j.pk)).json()["status"], "failed")

    def test_jobs_list_includes_node_status(self):
        """فهرستِ کارها وضعیتِ سرورِ پردازش را هم می‌دهد (خاموش ⇒ متنِ روشن)."""
        self._post()
        r = self.api.get(self.sbase + "/jobs/").json()
        self.assertEqual(len(r["results"]), 1)
        self.assertEqual(r["results"][0]["status"], "queued")
        self.assertIn("خاموش", r["node"]["text"])


class NodeResultTests(Base):
    """ورودیِ نتیجهٔ گره به دیتابیس."""

    def test_model_ingest_result_updates_model(self):
        """مدلِ بی‌اسکلت ⇒ نتیجهٔ گره (autorig، GLBِ سبک، بندانگشتی، نگاشت) ⇒ مدلِ آماده."""
        r = self.api.post(self.sbase + "/models/", {"file": up("static.glb", fixtures.make_glb(skin=False)), "name": "ایستا"}, format="multipart")
        m = r.json()["model"]
        j = AssetJob.objects.get(pk=r.json()["job"]["id"])
        cj = ComputeJob.objects.get(uid=j.uid)
        self.assertEqual(cj.kind, "motionlib.ingest_model")
        self.assertEqual(cj.payload["autorig"], True)
        self.assertIn("model.glb", cj.inputs)
        rep = {"rig_status": "humanoid_ok", "autorigged": "heat", "bone_map": {b: b for b in core.skeleton.BONES}, "humanoid": {"mapped": 22, "missing": []}, "height_m": 1.7,
               "summary": {"triangles": 668, "bones": 22, "materials": 1, "textures": 0}, "warnings": ["اسکلت خودکار"]}
        finish_job(cj, {"report.json": rep, "preview.glb": fixtures.make_glb(), "thumb.jpg": b"\xff\xd8\xff\xe0jpg"}, meta={"node_ref": "C:/NM/store/1/models/x/model.glb"})
        nodejobs.sync_pending()
        mm = CharacterModel.objects.get(slug=m["slug"])
        self.assertEqual((mm.status, mm.rig_status, mm.triangles, mm.bones), ("ready", "humanoid_ok", 668, 22))
        self.assertEqual(mm.node_ref, "C:/NM/store/1/models/x/model.glb")
        self.assertTrue(mm.glb and mm.thumb)
        self.assertTrue(mm.report["autorigged"])
        self.assertEqual(self.api.get(self.base + "/models/%s/glb/" % mm.slug).status_code, 200)

    def test_model_ingest_error_marks_failed(self):
        """گزارشِ خطا یا شکستِ کار ⇒ مدل failed با پیام."""
        r = self.api.post(self.sbase + "/models/", {"file": up("static.glb", fixtures.make_glb(skin=False))}, format="multipart")
        cj = ComputeJob.objects.get(uid=AssetJob.objects.get(pk=r.json()["job"]["id"]).uid)
        finish_job(cj, {"report.json": {"error": "مدل خراب است"}})
        nodejobs.sync_pending()
        m = CharacterModel.objects.get(slug=r.json()["model"]["slug"])
        self.assertEqual((m.status, m.error), ("failed", "مدل خراب است"))

    def test_motion_ingest_result_creates_clips(self):
        """FBX: نتیجهٔ گره (کلیپ‌های NM-Clip) ⇒ MotionClip برای فروشگاه با node_ref."""
        r = self.api.post(self.sbase + "/clips/", {"file": up("x.fbx", b"Kaydara FBX Binary  \x00" + b"0" * 40), "name": "اف‌بی‌ایکس", "category": "dance"}, format="multipart")
        cj = ComputeJob.objects.get(uid=AssetJob.objects.get(pk=r.json()["job"]["id"]).uid)
        rot, root, c = core.author.make("wave_hello")[0], core.author.make("wave_hello")[1], None
        blob = core.packfmt.to_bytes_gz(rot, root, 30.0, {"loop": False, "name": "Act1"})
        finish_job(cj, {"clips.json": {"clips": [{"file": "clip_00.nmclip", "name": "Act1", "stats": {"height": 1.6, "root_motion": {}, "foot_contact": {}}, "node_ref": "C:/x"}], "skipped": []},
                        "clip_00.nmclip": blob})
        nodejobs.sync_pending()
        c = MotionClip.objects.get(store=self.store, kind="user")
        self.assertEqual((c.category, c.visibility, c.status, c.node_ref), ("dance", "private", "ready", "C:/x"))
        self.assertEqual(self.api.get(self.base + "/clips/%s/data/" % c.slug).status_code, 200)

    def test_blend_import_creates_model_and_clips(self):
        """.blend: مدل و حرکت هر دو وارد می‌شوند."""
        r = self.api.post(self.sbase + "/blend/", {"file": up("scene.blend", b"BLENDER-v405" + b"0" * 30), "name": "صحنه"}, format="multipart")
        self.assertEqual(r.status_code, 202, r.content)
        cj = ComputeJob.objects.get(uid=AssetJob.objects.get(pk=r.json()["job"]["id"]).uid)
        self.assertEqual(cj.kind, "motionlib.import_blend")
        rot, root, _ = core.author.make("idle_neutral")
        finish_job(cj, {"clips.json": {"clips": [{"file": "clip_00.nmclip", "name": "Idle", "stats": {"height": 1.7}}], "skipped": []},
                        "clip_00.nmclip": core.packfmt.to_bytes_gz(rot, root, 30.0, {"loop": True}),
                        "models.json": {"models": [{"file": "model_00.glb", "name": "قهرمان", "triangles": 100, "bones": 22, "bone_map": {b: b for b in core.skeleton.BONES},
                                                    "rig_status": "humanoid_ok", "height_m": 1.7}]},
                        "model_00.glb": fixtures.make_glb()})
        nodejobs.sync_pending()
        self.assertEqual(MotionClip.objects.filter(store=self.store).count(), 1)
        m = CharacterModel.objects.get(store=self.store)
        self.assertEqual((m.format, m.status, m.rig_status), ("blend", "ready", "humanoid_ok"))
        self.assertEqual(self.api.post(self.sbase + "/blend/", {"file": up("x.glb", b"x")}, format="multipart").status_code, 400)

    def test_preview_result_sets_preview_url(self):
        """پیش‌نمایش: mp4 به کلیپ می‌چسبد و نشانی عمومی می‌شود."""
        r = self.api.post(self.sbase + "/preview/", {"clip": "nm_wave_hello", "model": "man"}, format="json")
        self.assertEqual(r.status_code, 202, r.content)
        cj = ComputeJob.objects.get(uid=AssetJob.objects.get(pk=r.json()["id"]).uid)
        self.assertEqual(set(cj.inputs), {"clip.nmclip", "model.glb"})
        finish_job(cj, {"preview.mp4": b"\x00\x00\x00\x18ftypmp42" + b"0" * 40})
        nodejobs.sync_pending()
        c = MotionClip.objects.get(slug="nm_wave_hello")
        self.assertTrue(c.preview)
        self.assertEqual(self.api.get(self.base + "/clips/nm_wave_hello/").json()["preview"], "/api/v1/motionlib/files/preview/nm_wave_hello/preview.mp4")
        self.assertEqual(self.client.get("/api/v1/motionlib/files/preview/nm_wave_hello/preview.mp4").status_code, 200)

    def test_sync_pending_survives_missing_compute_job(self):
        """کارِ compute پاک‌شده ⇒ failed (نه استثنا)."""
        j = AssetJob.objects.create(uid="00000000-0000-0000-0000-000000000000", kind="export", store=self.store, status="queued")
        self.assertEqual(nodejobs.sync_pending(), 1)
        j.refresh_from_db()
        self.assertEqual(j.status, "failed")


class BlockingRulesTests(Base):
    """قاعدهٔ انتظار در صفِ ماندگار."""

    def _job(self):
        """یک کارِ motionlib.export در صف."""
        j = AssetJob.objects.get(pk=self.api.post(self.sbase + "/exports/", {"model": "man", "clips": ["nm_wave_hello"], "formats": ["glb"]}, format="json").json()["id"])
        return ComputeJob.objects.get(uid=j.uid)

    def test_node_without_blender_keeps_job_queued(self):
        """گره‌ای که caps.motionlib.ready=False اعلام می‌کند کار را نمی‌گیرد؛ گرهٔ آماده می‌گیرد؛ گرهٔ بی‌ماژول (قدیمی) نمی‌گیرد."""
        cj = self._job()
        kinds = ["echo", "motionlib.export", "motionlib.ingest_model"]
        a = ComputeNode.objects.create(name="a", capabilities={"kinds": kinds, "motionlib": {"ready": False}})
        b = ComputeNode.objects.create(name="b", capabilities={"kinds": kinds, "motionlib": {"ready": True, "version": "1.1"}})
        c = ComputeNode.objects.create(name="c", capabilities={"kinds": ["echo"]})
        self.assertTrue(SV.motionlib_blocked(a, cj))
        self.assertFalse(SV.motionlib_blocked(b, cj))
        self.assertTrue(SV.job_blocked(a, cj))
        self.assertFalse(SV.job_blocked(b, cj))
        self.assertTrue(SV.job_blocked(c, cj))
        self.assertTrue(SV.kind_unsupported(c, cj))

    def test_old_exporter_does_not_get_exports(self):
        """عاملی که motionlib قدیمی (۱٫۰) دارد خروجی نمی‌گیرد ولی کارهای دیگرِ کتابخانه را می‌گیرد؛ وضعیتِ گره «نسخهٔ تازه ندارد» می‌شود."""
        from django.utils import timezone
        cj = self._job()
        node = ComputeNode.objects.create(name="old", enabled=True, last_seen=timezone.now(),
                                          capabilities={"kinds": ["motionlib.export", "motionlib.preview"], "motionlib": {"ready": True, "version": "1.0"}})
        self.assertTrue(SV.job_blocked(node, cj))
        self.assertFalse(SV.motionlib_blocked(node, ComputeJob(kind="motionlib.preview")))
        self.assertEqual(nodejobs.node_status()["ready"], 0)
        node.capabilities = dict(node.capabilities, motionlib={"ready": True, "version": "1.1"})
        node.save()
        self.assertFalse(SV.job_blocked(node, cj))
        self.assertEqual(nodejobs.node_status()["ready"], 1)

    def test_old_agent_does_not_get_photo_to_3d_builds(self):
        """ساختِ «عکس به سه‌بعدی» به عاملِ پیش از ۲٫۵۰ (بی پس‌بررسیِ مش) داده نمی‌شود؛ گرهِ بی‌نسخه مسدود نمی‌شود."""
        ready = {"product3d_ready": {"build": True, "engines": {"triposr": True}}}
        job = ComputeJob(kind="product3d.build", payload={"engine": "triposr"})
        for agent, blocked in (("2.49", True), ("2.50", False), ("2.51", False), ("3.0", False), (None, False)):
            self.assertEqual(SV.product3d_blocked(ComputeNode(name="n", capabilities=dict(ready, agent=agent)), job), blocked, agent)
        from django.utils import timezone

        from apps.product3d import services as P3
        n = ComputeNode.objects.create(name="p", enabled=True, last_seen=timezone.now(), capabilities=dict(ready, agent="2.49", product3d=True))
        self.assertEqual(P3.waiting_text(), P3.OLD_AGENT_TEXT)
        n.capabilities = dict(n.capabilities, agent="2.51")
        n.save()
        self.assertEqual(P3.waiting_text(), "")

    def test_motionlib_kinds_are_offered_to_nodes(self):
        """پیشوندِ motionlib. در فهرستِ نوعِ کارهای قابلِ‌عرضه به گره است و ظرفیتِ «any» دارد (گره خودش اعلام می‌کند)."""
        from apps.compute.models import capability_for
        self.assertEqual(capability_for("motionlib.export"), "any")
        cj = self._job()
        node = ComputeNode.objects.create(name="n", capabilities={"kinds": ["motionlib.export"], "motionlib": {"ready": True}})
        self.assertIsNotNone(SV.claim(node))
        cj.refresh_from_db()
        self.assertIn(cj.state, ("CLAIMED", "RUNNING"))
