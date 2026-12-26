"""کتابخانهٔ حرکت روی گره (processing/motionlib_jobs.py + motionlib_node/runner.py + blender_ops.py).

دو لایه: (۱) آزمون‌های سبک با «Blenderِ ساختگی» (یک اسکریپتِ کوچک که قراردادِ job.json ⇒ report.json را می‌خواند): ثبتِ کارگردان‌ها،
caps، توزیعِ هر نوعِ کار، خطا، پاک‌سازیِ پوشهٔ کار؛ (۲) آزمونِ واقعی با Blenderِ ۴٫۵ (اگر پیدا شود: UP3D_BLENDER یا <data>/vendor/blender):
آدمکِ ساختگی ⇒ اسکلت‌گذاریِ خودکار ⇒ خروجیِ blend/glb/fbx/roblox با بازخوانیِ اعتبارسنج و خطای ژستِ ≈ ۰ ⇒ پیش‌نمایشِ mp4.

    python -m unittest tests/test_motionlib_jobs.py        (از پوشهٔ processing؛ آزمونِ واقعی چند ده ثانیه)
"""
import json
import os
import shutil
import stat
import sys
import tempfile
import types
import unittest

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
PROC = os.path.dirname(HERE)
sys.path.insert(0, PROC)

import motionlib_jobs  # noqa: E402
from motionlib_core import author, fixtures, packfmt, quat, skeleton  # noqa: E402
from motionlib_node import runner  # noqa: E402

WIN = sys.platform.startswith("win")

STUB = r'''#!/usr/bin/env python3
# Blenderِ ساختگی: قراردادِ «blender --python blender_ops.py -- job.json» را شبیه‌سازی می‌کند
import json, os, sys
job = json.load(open(sys.argv[sys.argv.index("--") + 1], encoding="utf-8"))
out, op = job["out"], job["op"]
os.makedirs(out, exist_ok=True)
rep = {}
if op == "ingest_model":
    open(os.path.join(out, "preview.glb"), "wb").write(b"glTF-stub")
    open(os.path.join(out, "thumb.jpg"), "wb").write(b"jpg")
    rep = {"rig_status": "humanoid_ok", "node_ref": os.path.join(job["node_dir"] or out, "model.glb"), "summary": {"triangles": 1}}
elif op in ("ingest_motion", "import_blend"):
    open(os.path.join(out, "clips.json"), "w").write(json.dumps({"clips": [], "skipped": []}))
    rep = {"clips": 0, "models": 0}
elif op == "export":
    open(os.path.join(out, "x.glb"), "wb").write(b"glTF-stub")
    rep = {"ok": True, "formats": {"glb": "x.glb"}, "checks": []}
elif op == "preview":
    open(os.path.join(out, "preview.mp4"), "wb").write(b"mp4-stub")
    rep = {"done": ["preview"], "failed": []}
if job["payload"].get("fail"):
    rep = {"error": "boom"}
json.dump(rep, open(os.path.join(out, "report.json"), "w"))
'''


class FakeJob:
    """کارِ عاملِ گره: kind، payload، پوشه‌های ورودی/خروجی، progress."""

    def __init__(self, base, kind, payload, inputs=None):
        """پوشه‌های ورودی/خروجیِ موقت و بارِ کار را نگه می‌دارد."""
        self.kind, self.payload, self.uid = kind, payload, "abcdef123456"
        self.inputs = os.path.join(base, "inputs")
        self.outputs = os.path.join(base, "outputs")
        os.makedirs(self.inputs)
        os.makedirs(self.outputs)
        for n, data in (inputs or {}).items():
            with open(os.path.join(self.inputs, n), "wb") as fh:
                fh.write(data)
        self.log = []

    def progress(self, f, m="", meta=None):
        """پیشرفت را ثبت می‌کند."""
        self.log.append((f, m))


class FakeAgent:
    """عاملِ ساختگی با DATA، blender_path و کلاسِ Capabilities."""

    def __init__(self, data, blender):
        """مسیرِ داده و Blender را برای عاملِ ساختگی نگه می‌دارد."""
        self.DATA = data
        self._b = blender
        self.gpu = None
        outer = self

        class Capabilities:
            """caps پایه."""

            def probe(self):
                """سنجشِ پایه."""
                return {"base": True}

        self.Capabilities = Capabilities
        self.outer = outer

    def blender_path(self):
        """مسیرِ Blender."""
        return self._b


@unittest.skipIf(WIN, "Blenderِ ساختگی یک اسکریپتِ لینوکسی است")
class StubTests(unittest.TestCase):
    """لایهٔ سبک با Blenderِ ساختگی."""

    def setUp(self):
        """پوشهٔ موقت و Blenderِ ساختگی."""
        self.tmp = tempfile.mkdtemp(prefix="nm-ml-jobs-")
        self.stub = os.path.join(self.tmp, "blender")
        with open(self.stub, "w") as fh:
            fh.write(STUB.replace("#!/usr/bin/env python3", "#!" + sys.executable))
        os.chmod(self.stub, os.stat(self.stub).st_mode | stat.S_IXUSR)
        self.agent = FakeAgent(self.tmp, self.stub)
        os.makedirs(os.path.join(self.tmp, "work"))

    def tearDown(self):
        """پاک‌سازی."""
        shutil.rmtree(self.tmp, ignore_errors=True)

    def job(self, kind, payload=None, inputs=None):
        """یک کارِ ساختگی."""
        return FakeJob(os.path.join(self.tmp, kind.replace(".", "_")), kind, payload or {}, inputs)

    def test_register_adds_all_kinds_and_caps(self):
        """register: پنج نوع، caps.motionlib.ready و idempotent."""
        handlers = {}
        motionlib_jobs.register(self.agent, handlers)
        self.assertEqual(set(handlers), set(motionlib_jobs.KINDS))
        caps = self.agent.Capabilities().probe()
        self.assertTrue(caps["base"])
        self.assertTrue(caps["motionlib"]["ready"])
        self.assertEqual(caps["motionlib"]["version"], motionlib_jobs.VERSION)
        probe = self.agent.Capabilities.probe
        motionlib_jobs.register(self.agent, handlers)
        self.assertIs(self.agent.Capabilities.probe, probe)         # دوباره‌پوشانی نمی‌شود

    def test_caps_not_ready_without_blender(self):
        """بدونِ Blender: ready=False (سایت کار را در صف نگه می‌دارد) و اجرا خطای روشن می‌دهد."""
        agent = FakeAgent(self.tmp, None)
        os.environ.pop("UP3D_BLENDER", None)
        c = motionlib_jobs.caps(agent)["motionlib"]
        if not c["ready"]:
            self.assertFalse(c["blender"])
            with self.assertRaises(RuntimeError) as cm:
                motionlib_jobs.run(self.job("motionlib.export"), agent)
            self.assertIn("Blender", str(cm.exception))

    def test_ingest_model_copies_outputs_and_node_ref(self):
        """ingest_model: ورودی به Blender می‌رسد، preview/thumb/report در خروجی می‌ماند و node_ref برمی‌گردد."""
        j = self.job("motionlib.ingest_model", {"ext": ".glb", "model": "m1", "store": 7, "autorig": True}, {"model.glb": b"glTFx"})
        r = motionlib_jobs.run(j, self.agent)
        self.assertEqual(r["primary"], "report.json")
        self.assertEqual(sorted(os.listdir(j.outputs)), ["preview.glb", "report.json", "thumb.jpg"])
        self.assertIn(os.path.join("motionlib", "store", "7", "models", "m1"), r["node_ref"])
        self.assertEqual(r["rig_status"], "humanoid_ok")

    def test_other_kinds_dispatch(self):
        """export/preview/ingest_motion/import_blend هر کدام خروجیِ درست می‌دهند."""
        r = motionlib_jobs.run(self.job("motionlib.export", {"formats": ["glb"]}, {"model.glb": b"x"}), self.agent)
        self.assertTrue(r["ok"])
        j = self.job("motionlib.preview", {}, {"model.glb": b"x", "clip.nmclip": b"y"})
        self.assertEqual(motionlib_jobs.run(j, self.agent)["primary"], "preview.mp4")
        self.assertIn("preview.mp4", os.listdir(j.outputs))
        for kind in ("motionlib.ingest_motion", "motionlib.import_blend"):
            j = self.job(kind, {}, {"file.blend": b"BLENDER"})
            self.assertEqual(motionlib_jobs.run(j, self.agent)["primary"], "clips.json")

    def test_blender_error_becomes_runtime_error_and_workdir_is_cleaned(self):
        """گزارشِ error ⇒ RuntimeError؛ پوشهٔ کارِ موقت پاک می‌شود."""
        before = set(os.listdir(os.path.join(self.tmp, "work")))
        with self.assertRaises(RuntimeError) as cm:
            motionlib_jobs.run(self.job("motionlib.export", {"fail": 1}, {"model.glb": b"x"}), self.agent)
        self.assertIn("boom", str(cm.exception))
        self.assertEqual(set(os.listdir(os.path.join(self.tmp, "work"))), before)

    def test_export_with_only_broken_files_fails_the_job(self):
        """اگر همهٔ خروجی‌ها در بازخوانی خراب بودند (failed پر و formats خالی) کار با متنِ فارسی شکست می‌خورد؛ بخشی سالم ⇒ کار تمام است."""
        orig, job = runner.run_op, self.job("motionlib.export", {}, {"model.glb": b"x"})
        try:
            for formats, bad in (({}, True), ({"glb": "x.glb"}, False)):
                rep = {"ok": False, "failed": ["x_roblox.fbx"], "formats": formats, "warnings": ["خروجیِ «x_roblox.fbx» خراب بود"]}
                runner.run_op = lambda *a, _r=rep, **k: (_r, "")
                if bad:
                    with self.assertRaises(RuntimeError) as cm:
                        motionlib_jobs.run(job, self.agent)
                    self.assertIn("خراب", str(cm.exception))
                else:
                    self.assertFalse(motionlib_jobs.run(job, self.agent)["ok"])
        finally:
            runner.run_op = orig

    def test_unknown_kind_and_missing_input(self):
        """نوعِ ناشناخته و بسته‌یِ بی‌فایل خطای روشن می‌دهند."""
        with self.assertRaises(RuntimeError):
            motionlib_jobs.run(self.job("motionlib.nope"), self.agent)
        with self.assertRaises(RuntimeError):
            motionlib_jobs.run(self.job("motionlib.ingest_model", {"ext": ".glb"}), self.agent)

    def test_runner_report_missing_is_an_error(self):
        """Blenderی که گزارش ننویسد ⇒ RuntimeError با متنِ خروجی."""
        bad = os.path.join(self.tmp, "bad-blender")
        with open(bad, "w") as fh:
            fh.write("#!/bin/sh\necho crashed\nexit 3\n")
        os.chmod(bad, 0o755)
        with self.assertRaises(RuntimeError) as cm:
            runner.run_op(bad, "selftest", os.path.join(self.tmp, "w"), os.path.join(self.tmp, "o"))
        self.assertIn("crashed", str(cm.exception))


def real_blender():
    """مسیرِ Blenderِ واقعی (UP3D_BLENDER، یا vendor کنارِ گره/سایت) یا None."""
    cands = [os.environ.get("UP3D_BLENDER", ""), os.environ.get("MOTIONLIB_TEST_BLENDER", "")]
    for d in (os.environ.get("NM_DATA", ""), os.path.join(os.path.dirname(PROC), "up3d-engine")):
        if d:
            cands += [os.path.join(d, "vendor", "blender", "blender.exe"), os.path.join(d, "vendor", "blender", "blender")]
    cands.append("/var/www/NM/upmarket/up3d-engine/vendor/blender/blender")
    return next((c for c in cands if c and os.path.isfile(c)), None)


@unittest.skipUnless(real_blender(), "Blenderِ واقعی پیدا نشد")
class RealBlenderTests(unittest.TestCase):
    """زنجیرهٔ واقعی: آدمکِ ساختگی ⇒ اسکلت‌گذاری ⇒ خروجی‌ها ⇒ بازخوانی ⇒ پیش‌نمایش."""

    @classmethod
    def setUpClass(cls):
        """ساختِ آدمکِ ساختگی و اجرای ingest_model (autorig) یک‌بار."""
        cls.exe = real_blender()
        cls.tmp = tempfile.mkdtemp(prefix="nm-ml-real-")
        import subprocess
        subprocess.run([cls.exe, "-b", "--factory-startup", "--disable-autoexec", "--python", os.path.join(PROC, "motionlib_node", "make_fixture.py"), "--", cls.tmp],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=300)
        cls.unrigged = os.path.join(cls.tmp, "fixture_unrigged.glb")
        cls.rigged = os.path.join(cls.tmp, "fixture_rigged.glb")
        cls.scaled = os.path.join(cls.tmp, "fixture_scaled.glb")
        cls.orphan = os.path.join(cls.tmp, "fixture_orphan.glb")
        cls.clips = []
        cls.ins = {"model.glb": cls.rigged}
        for i, cid in enumerate(["wave_hello", "idle_neutral"]):
            rot, root, c = author.make(cid)
            fn = "clip%02d.nmclip" % i
            packfmt.save_gz(os.path.join(cls.tmp, fn), rot, root, 30.0, {"loop": c["loop"]})
            cls.ins[fn] = os.path.join(cls.tmp, fn)
            cls.clips.append({"file": fn, "name": c["name_en"], "slug": cid, "loop": c["loop"]})
        # همان سلام‌کردن، ولی با سه متر راه‌رفتن و سر و ساقِ چرخان (برای پارگیِ پوست و استخوانِ یخ‌زده)
        rot, root, c = author.make("wave_hello")
        n = len(root)
        rot, root = rot.copy(), root.copy()
        root[:, 2] += np.linspace(0.0, 3.0, n)
        for bone in ("head", "leftLowerLeg"):
            i = skeleton.INDEX[bone]
            rot[:, i] = quat.mul(rot[:, i], np.array([quat.from_axis_angle(np.array([1.0, 0.0, 0.0]), a) for a in np.radians(np.linspace(0.0, 25.0, n))]))
        cls.walk = os.path.join(cls.tmp, "walk.nmclip")
        packfmt.save_gz(cls.walk, rot, root, 30.0, {"loop": False})

    def export_walk(self, name, formats, patch=""):
        """مدلِ fixture_orphan را با حرکتِ راه‌رونده خروجی می‌گیرد. patch: خط‌های پایتون که پیش از اجرا روی blender_ops (نامِ B) می‌نشیند تا یک خرابی را شبیه‌سازی کند. خروجی: گزارش."""
        script = os.path.join(self.tmp, name + "_ops.py")
        with open(script, "w", encoding="utf-8") as fh:
            fh.write("import sys\nsys.path.insert(0, %r)\nimport blender_ops as B\n%s\nB.main()\n" % (os.path.join(PROC, "motionlib_node"), patch))
        orig = runner.BLENDER_OPS
        runner.BLENDER_OPS = script
        try:
            rep, _ = runner.run_op(self.exe, "export", os.path.join(self.tmp, name + "_w"), os.path.join(self.tmp, name), {"model.glb": self.orphan, "walk.nmclip": self.walk},
                                   {"model": name, "clips": [{"file": "walk.nmclip", "name": "راه و سلام"}], "formats": formats, "options": {"fps": 30}}, timeout=280)
        finally:
            runner.BLENDER_OPS = orig
        self.assertNotIn("error", rep, rep)
        return rep

    def test_skin_on_a_bone_above_the_hips_travels_with_the_body(self):
        """پوستِ وصل به Body (والدِ لگن) با راه‌رفتن جا نمی‌ماند، حرکتِ همهٔ استخوان‌ها دقیق است و رنگِ «رنگِ رأس × ضریب» در FBX می‌ماند."""
        rep = self.export_walk("orphan_ok", ["blend", "glb", "fbx", "roblox"])
        self.assertTrue(rep["ok"], [c["detail"].get("geometry", c["detail"]) for c in rep["checks"]])
        self.assertEqual(len(rep["checks"]), 5)
        for c in rep["checks"]:
            g = c["detail"]["geometry"]
            self.assertEqual(g["torn"]["edges"], 0, c["file"])
            self.assertLess(max(g["bones"]["max_deg"].values()), 0.5, c["file"])
            self.assertGreaterEqual(len(g["bones"]["max_deg"]), 14, c["file"])

    def test_the_old_torn_export_is_rejected(self):
        """عیبِ قدیمی (پوستِ Body در مبدأ می‌ماند) در مرجع هم هست، پس فقط سنجهٔ پارگی/جاماندن آن را می‌گیرد؛ فایل تحویل نمی‌شود."""
        rep = self.export_walk("orphan_torn", ["glb"], "B.merge_orphan_weights = lambda *a: 0")
        g = rep["checks"][0]["detail"]["geometry"]
        self.assertTrue(g["source"]["ok"], g)
        self.assertTrue({"torn", "left_behind"} & set(g["reasons"]), g)
        self.assertEqual((rep["failed"], rep["formats"]), (["orphan_torn.glb"], {}))

    def test_frozen_head_or_leg_and_grey_colour_are_rejected(self):
        """سر یا ساقی که حرکتش در R15 نیامده، و رنگِ جاافتادهٔ FBX، رد می‌شود (پیش‌تر «درست» اعلام می‌شد)."""
        freeze = """
orig = B.apply_clip
def frozen(arm, *a, **k):
    act = orig(arm, *a, **k)
    if arm.name.startswith("R15Rig"):
        for fc in [f for f in act.fcurves if '"%s"' in f.data_path]:
            act.fcurves.remove(fc)
    return act
B.apply_clip = frozen
"""
        for bone, role in (("Head", "head"), ("LeftLowerLeg", "leftLowerLeg")):
            rep = self.export_walk("frozen_" + bone, ["roblox"], freeze % bone)
            self.assertEqual(len(rep["failed"]), 2, rep["checks"])
            for c in rep["checks"]:
                self.assertIn(role, c["detail"]["geometry"]["bones"]["bad"])
        rep = self.export_walk("grey", ["fbx"], "B.simplify_materials_for_fbx = lambda: []")
        self.assertEqual(rep["checks"][0]["detail"]["geometry"]["reasons"], ["color"])

    @classmethod
    def tearDownClass(cls):
        """پاک‌سازی."""
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_ingest_unrigged_model_autorigs_and_makes_preview(self):
        """مدلِ بی‌اسکلت: اسکلتِ NM-H22 (۲۲ نقش) ساخته می‌شود، GLBِ سبک و بندانگشتی نوشته می‌شود."""
        out = os.path.join(self.tmp, "ingest")
        rep, _ = runner.run_op(self.exe, "ingest_model", os.path.join(self.tmp, "w1"), out, {"model": self.unrigged},
                               {"ext": ".glb", "autorig": True, "model": "fx", "store": 1}, node_dir=os.path.join(self.tmp, "node", "fx"), timeout=280)
        self.assertNotIn("error", rep, rep)
        self.assertEqual(rep["rig_status"], "humanoid_ok")
        self.assertTrue(rep["autorigged"])
        self.assertEqual(rep["humanoid"]["mapped"], 22)
        self.assertGreater(rep["height_m"], 1.4)
        self.assertEqual(sorted(os.listdir(out)), ["preview.glb", "report.json", "thumb.jpg"])
        self.assertTrue(os.path.isfile(rep["node_ref"]))
        with open(os.path.join(out, "preview.glb"), "rb") as fh:
            self.assertTrue(fh.read(4) == b"glTF")

    def test_export_all_formats_validated_by_reimport(self):
        """blend/glb/fbx/roblox: همه ساخته و در Blenderِ تازه بازخوانی می‌شوند؛ اکشن‌ها، استخوان‌های R15، قدِ ۵٫۵ استاد و خطای ژست ≈ ۰."""
        out = os.path.join(self.tmp, "export")
        rep, _ = runner.run_op(self.exe, "export", os.path.join(self.tmp, "w2"), out, self.ins,
                               {"model": "fx", "clips": self.clips, "formats": ["blend", "glb", "fbx", "roblox"], "options": {"fps": 30, "height_studs": 5.5}}, timeout=280)
        self.assertNotIn("error", rep, rep)
        self.assertTrue(rep["ok"], rep["checks"])
        self.assertEqual({c["format"] for c in rep["checks"]}, {"blend", "glb", "fbx"})
        self.assertEqual(len(rep["checks"]), 5)
        for c in rep["checks"]:
            self.assertTrue(c["ok"], c)
            self.assertGreaterEqual(c["detail"]["actions"], 2)
            self.assertEqual(c["detail"]["triangles"], rep["roblox"]["triangles"])
        rb = [c for c in rep["checks"] if c["file"].startswith("fx_roblox")]
        self.assertTrue(all(c["detail"]["bones"] == 15 and not c["detail"]["missing_bones"] and abs(c["detail"]["height"] - 5.5) < 0.05 for c in rb), rb)
        for fmt, pe in rep["pose_check"].items():
            self.assertLess(pe["max_deg"], 1.0, (fmt, pe))
        self.assertTrue(set(rep["formats"].values()) <= set(os.listdir(out)))
        self.assertEqual(rep["roblox"]["height_studs"], 5.5)

    def test_roblox_export_of_a_scaled_rotated_rig_keeps_the_geometry(self):
        """مدل با آرماتورِ ×۱۰۰ و چرخیده (FBX2glTF): خروجیِ رُبلاکس ایستاده، ۵٫۵ استاد و هم‌شکلِ منبع است (پیش‌تر خوابیده و ×۱۰۰ بود)."""
        out = os.path.join(self.tmp, "export_scaled")
        rep, _ = runner.run_op(self.exe, "export", os.path.join(self.tmp, "w6"), out, dict(self.ins, **{"model.glb": self.scaled}),
                               {"model": "sc", "clips": self.clips, "formats": ["blend", "roblox"], "options": {"fps": 24}}, timeout=280)
        self.assertNotIn("error", rep, rep)
        self.assertTrue(rep["ok"], rep["checks"])
        self.assertEqual(rep["failed"], [])
        for c in rep["checks"]:
            g = c["detail"]["geometry"]
            self.assertEqual(g["motions_checked"], 2, c)
            self.assertLess(g["source"]["rest_max_pct"], 0.5, c)
            if "roblox" in c["file"]:
                self.assertLess(g["scene"]["pose_max_pct"], 0.5, c)
                self.assertAlmostEqual(g["source"]["size_got"][2], 5.5, places=1)

    def test_preview_renders_mp4_and_thumbnail(self):
        """پیش‌نمایش: mp4 و بندانگشتیِ هر کلیپ."""
        out = os.path.join(self.tmp, "preview")
        rep, _ = runner.run_op(self.exe, "preview", os.path.join(self.tmp, "w3"), out, self.ins,
                               {"clips": [{"file": c["file"], "id": c["slug"]} for c in self.clips]}, timeout=290)
        self.assertEqual(rep["failed"], [], rep)
        for c in self.clips:
            self.assertGreater(os.path.getsize(os.path.join(out, c["slug"] + ".mp4")), 1000)
            self.assertGreater(os.path.getsize(os.path.join(out, c["slug"] + ".jpg")), 500)

    def test_selftest_and_bad_model(self):
        """selftest نسخه‌ها را می‌گوید؛ فایلِ خراب گزارشِ error می‌دهد (نه خرابیِ Blender)."""
        out = os.path.join(self.tmp, "st")
        rep, _ = runner.run_op(self.exe, "selftest", os.path.join(self.tmp, "w4"), out, {}, {}, timeout=120)
        self.assertTrue(rep["gltf_importer"] and rep["fbx_exporter"])
        bad = os.path.join(self.tmp, "bad.glb")
        with open(bad, "wb") as fh:
            fh.write(b"not a glb")
        rep2, _ = runner.run_op(self.exe, "ingest_model", os.path.join(self.tmp, "w5"), os.path.join(self.tmp, "ing2"), {"model": bad}, {"ext": ".glb"}, timeout=120)
        self.assertIn("error", rep2)


if __name__ == "__main__":
    unittest.main()
