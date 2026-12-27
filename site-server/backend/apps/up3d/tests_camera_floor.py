"""The 3D engine's camera never goes below the floor (review of 2026-11-13: «آشکارسازیِ قهرمان» had ~3 s of empty dark frames).

`stage_low` looks up from −9° and `reveal_pull` lowers it by up to 9° more; at the product distance of that shot this put the camera UNDER the stage floor,
so the film showed the back of the floor instead of the product.  Blender itself is not available to the unit tests, so this checks the contract of
the code (the real render of the fix was judged on frames of the template on the server) and that the node's copy of the engine is the same file.
"""
# ── نقشهٔ فایل (خودکار؛ با تغییرِ ساختار به‌روز کنید) ──
# کلاس‌های آزمون: CameraFloorContractTests، NodeCopyTests، DeleteProjectFilesTests
# وابسته به: up3d.models، up3d.services
import ast
import re
from pathlib import Path
from unittest import mock

from django.conf import settings
from django.test import SimpleTestCase, TestCase

ENGINE = Path(settings.UP3D_ROOT) / "engine" / "up3d_engine"
NODE = Path(settings.BASE_DIR).parent / "processing" / "engine" / "up3d_engine"


def src(path: Path) -> str:
    """متنِ منبعِ فایل.
    ورودی: path: Path؛ خروجی: str.
    """
    return path.read_text(encoding="utf-8")


def code(path: Path) -> str:
    """کدِ فایل بی توضیح‌ها (توضیحِ دو رونوشت ممکن است فرق کند، رفتارشان نه).
    ورودی: path: Path؛ خروجی: str.
    """
    tree = ast.parse(src(path))
    for node in ast.walk(tree):
        body = getattr(node, "body", None)
        if isinstance(body, list) and body and isinstance(body[0], ast.Expr) and isinstance(getattr(body[0], "value", None), ast.Constant):
            node.body = body[1:] or [ast.Pass()]
    return ast.dump(tree)


class CameraFloorContractTests(SimpleTestCase):
    """گروهِ آزمون‌های «contract کفِ camera» — 3 آزمون."""
    def test_the_camera_height_is_clamped_to_the_floor_plus_a_clearance(self):
        """آزمون: ارتفاع دوربین به کف به‌اضافهٔ فاصله گیره می‌شود."""
        text = src(ENGINE / "camera.py")
        self.assertRegex(text, r"CAM_FLOOR_CLEARANCE\s*=\s*0\.0\d+")
        self.assertIn("floor_min = float(getattr(ctx, 'floor_z', 0.0) or 0.0) + CAM_FLOOR_CLEARANCE", text)
        # the clamp is applied to the final position (after the handheld offsets), just before the keys are stored
        # (cam_min starts at the floor and is only ever raised, for a product on its plinth)
        self.assertIn("cam_min = floor_min\n", text)
        self.assertIn("cam_min = max(floor_min, ", text)
        clamp = text.index("if pos.z < cam_min:")
        self.assertLess(text.index("pos += dp", 0), clamp)
        self.assertLess(clamp, text.index("locs.append(pos[:])"))

    def test_the_floor_of_the_environment_reaches_the_camera(self):
        """آزمون: کفِ محیط به دوربین می‌رسد."""
        main = src(ENGINE / "main.py")
        self.assertRegex(main, r"ctx\.floor_z\s*=\s*float\(\(environments\.build\(ctx\) or \{\}\)\.get\('floor_z'\) or 0\.0\)")
        envs = src(ENGINE / "environments.py")
        self.assertGreaterEqual(len(re.findall(r"return \{'floor_z': 0\.0", envs)), 5)       # every environment reports its floor

    def test_the_clearance_is_a_few_centimetres_not_a_metre(self):
        """آزمون: فاصله چند سانتی‌متر است نه یک متر."""
        m = re.search(r"CAM_FLOOR_CLEARANCE\s*=\s*(0\.\d+)", src(ENGINE / "camera.py"))
        self.assertTrue(0.02 <= float(m.group(1)) <= 0.12, m.group(1))                  # below the platform top (0.06 m) is fine, a metre is not


class NodeCopyTests(SimpleTestCase):
    """گروهِ آزمون‌های «کپیِ گره» — 1 آزمون."""
    def test_the_nodes_copy_of_the_engine_is_the_same_code(self):
        """The processing node runs the copy in processing/engine: a fix that is only in up3d-engine never reaches the GPU."""
        if not NODE.is_dir():
            self.skipTest("no node copy of the engine in this tree")
        names = sorted(p.name for p in ENGINE.glob("*.py"))
        self.assertGreater(len(names), 8)
        for name in names:
            self.assertEqual(code(ENGINE / name), code(NODE / name), name)


class DeleteProjectFilesTests(TestCase):
    """Deleting a 3D project also removes the folders of its jobs (review of 2026-11-13: 29 folders / ~33 MB stayed behind)."""

    def test_the_job_folders_go_with_the_project(self):
        """آزمون: پوشه‌های کار با پروژه می‌روند."""
        import os
        import shutil
        import tempfile

        from . import services as SV
        from .models import Job, Project

        data = tempfile.mkdtemp(prefix="up3d-del-")
        self.addCleanup(shutil.rmtree, data, True)
        project = Project.objects.create(title="حذف", brief={})
        other = Project.objects.create(title="ماندنی", brief={})
        jobs = [Job.objects.create(project=project, kind="render", profile="preview", owner="worker", state="DONE") for _ in range(2)]
        keep = Job.objects.create(project=other, kind="render", profile="preview", owner="worker", state="DONE")
        with mock.patch.object(SV, "DATA", data):
            for j in jobs + [keep]:
                d = SV.job_dir(j)
                with open(os.path.join(d, "final.mp4"), "wb") as fh:
                    fh.write(b"x" * 10)
            self.assertEqual(SV.delete_project(project), 2)
            self.assertFalse(Project.objects.filter(pk=project.pk).exists())
            for j in jobs:
                self.assertFalse(os.path.exists(SV.data_abs(j.dir_rel())), "a job folder stayed on disk")
            self.assertTrue(os.path.isfile(os.path.join(SV.data_abs(keep.dir_rel()), "final.mp4")), "another project's files must stay")
