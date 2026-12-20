"""پل به «ویدیوی سه‌بعدی» (up3d): کلیپ‌های کتابخانه ⇒ بستهٔ دارایی (BVH + manifest) که دفترِ دارایی‌های موتور می‌پذیرد؛
مجوز در manifest؛ پاک‌سازیِ کلیپ‌های حذف‌شده؛ نقشهٔ استخوانِ nmh22 برای موتور؛ تنها کارکنان می‌توانند همگام کنند."""
# ── نقشهٔ فایل (خودکار؛ با تغییرِ ساختار به‌روز کنید) ──
# کلاس‌های آزمون: Up3dBridgeTests
# وابسته به: motionlib.up3d_bridge، motionlib.tests_support، up3d.assets، up3d.packs
from __future__ import annotations

import json
import os
import shutil
import tempfile
from pathlib import Path
from unittest import mock

from up3d import assets as up3d_assets
from up3d import packs as up3d_packs
from up3d import paths as up3d_paths

from . import core, up3d_bridge
from .models import MotionClip
from .tests_support import Base


class Up3dBridgeTests(Base):
    """بستهٔ up3d از کتابخانه."""

    def setUp(self):
        """پوشهٔ داده‌ی up3d موقت."""
        super().setUp()
        self.up3d = tempfile.mkdtemp(prefix="nmml-up3d-")
        self.patch = mock.patch.object(up3d_paths, "DATA", self.up3d)
        self.patch.start()

    def tearDown(self):
        """پاک‌سازی."""
        self.patch.stop()
        shutil.rmtree(self.up3d, ignore_errors=True)
        super().tearDown()

    def test_sync_writes_valid_pack_the_engine_registry_accepts(self):
        """هر کلیپ: BVHِ خواندنی + manifestِ معتبر (بر پایهٔ اعتبارسنجِ خودِ up3d) + مجوز؛ دفترِ موتور آن‌ها را به‌عنوانِ «motion» می‌بیند."""
        r = up3d_bridge.sync_pack(log=lambda *_: None)
        self.assertGreaterEqual(r["written"], 4)
        root = Path(r["pack_dir"])
        mdir = root / "motions"
        ids = sorted(os.listdir(mdir))
        self.assertIn("nm_wave_hello", ids)
        for cid in ids:
            mf = json.loads((mdir / cid / "manifest.json").read_text(encoding="utf-8"))
            data, errors, _warn = up3d_packs.validate_manifest(mf, "motion", folder=str(mdir / cid), folder_name=cid)
            self.assertEqual(errors, [], (cid, errors))
            self.assertTrue(mf["license"].startswith(MotionClip.objects.get(slug=cid).licence), cid)           # مجوز در manifest
            src = core.bvh.parse((mdir / cid / (cid + ".bvh")).read_text(encoding="utf-8"))
            self.assertEqual(len(src.names), 22)
        self.assertTrue(json.loads((root / "pack.json").read_text(encoding="utf-8"))["enabled"])
        reg = up3d_assets.Registry(roots=[str(root)])
        self.assertIn("nm_wave_hello", reg.items["motion"])
        self.assertEqual(reg.problems, [])

    def test_attribution_travels_with_cc_by_clips(self):
        """ذکرِ منبعِ CC BY در manifest می‌ماند."""
        MotionClip.objects.filter(slug="style_proud_fw").update(category="gesture", duration=3.0)
        up3d_bridge.sync_pack(log=lambda *_: None)
        mf = json.loads((Path(up3d_paths.DATA) / "asset-packs" / "motionlib" / "motions" / "style_proud_fw" / "manifest.json").read_text(encoding="utf-8"))
        self.assertIn("CC-BY-4.0", mf["license"])
        self.assertIn("Ian Mason", mf["license"])

    def test_stale_clips_removed_and_pack_removal(self):
        """کلیپِ پاک‌شده از بسته می‌رود؛ remove_pack همه را برمی‌دارد."""
        up3d_bridge.sync_pack(log=lambda *_: None)
        MotionClip.objects.filter(slug="nm_wave_hello").delete()
        r = up3d_bridge.sync_pack(log=lambda *_: None)
        self.assertEqual(r["removed"], 1)
        self.assertNotIn("nm_wave_hello", os.listdir(Path(r["pack_dir"]) / "motions"))
        self.assertTrue(up3d_bridge.remove_pack())
        self.assertFalse(up3d_bridge.remove_pack())

    def test_engine_rig_map_names_match_nmh22(self):
        """نقشهٔ استخوانِ engine/rigs/nmh22.json همهٔ نقش‌های لازم را به نامِ NM-H22 می‌دهد (و برای موتور و گره یکی است)."""
        base = Path(__file__).resolve().parents[3]
        for rel in ("up3d-engine/engine/rigs/nmh22.json", "processing/engine/rigs/nmh22.json"):
            m = json.loads((base / rel).read_text(encoding="utf-8"))
            roles = m["roles"]
            self.assertEqual(roles["hips"], "hips")
            self.assertEqual(roles["arm.L"]["upper"], "leftUpperArm")
            self.assertEqual(roles["leg.R"]["foot"], "rightFoot")
            names = set(core.skeleton.BONES)
            flat = [roles["hips"], roles["head"]] + roles["spine"] + roles["neck"] + [v for k in ("arm.L", "arm.R", "leg.L", "leg.R") for v in roles[k].values()]
            self.assertTrue(set(flat) <= names)

    def test_sync_endpoint_staff_only(self):
        """فقط کارکنان می‌توانند همگام کنند."""
        self.assertEqual(self.api.post(self.base + "/up3d/sync/").status_code, 403)
        from rest_framework.test import APIClient
        c = APIClient()
        c.force_authenticate(self.staff)
        r = c.post(self.base + "/up3d/sync/")
        self.assertEqual(r.status_code, 200, r.content)
        self.assertGreaterEqual(r.json()["written"], 4)
