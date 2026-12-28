"""آزمونِ «درازتر کردنِ ویدیو» (services/video/regen/extend.py و mode="extend" در apps/regen): از API تا ویدیوی آماده، با گرهٔ شبیه‌سازی‌شده."""
import tempfile
from pathlib import Path

import numpy as np
from django.contrib.auth.models import User
from django.core.files import File
from django.test import TestCase, override_settings
from django.utils import timezone

from apps.compute import services as compute
from apps.compute.models import ComputeNode
from apps.content.models import UploadedVideo
from apps.stores.models import Store
from services.video.regen import extend, media, plan as planmod, stitch
from services.video.regen.selftest import make_clip

from . import services
from .models import RegenVersion


class ExtendTests(TestCase):
    """یک کلیپِ ۴ ثانیه‌ای که ۲ ثانیه درازتر می‌شود."""

    def setUp(self):
        """فروشگاه، کلیپِ واقعی و یک گرهٔ آنلاین."""
        self.tmp = tempfile.TemporaryDirectory(prefix="nmextend-")
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        ov = override_settings(MEDIA_ROOT=str(root / "m"), NM_DATA_DIR=root / "d")
        ov.enable()
        self.addCleanup(ov.disable)
        make_clip(root / "clip.mp4", fps="16", seconds=4, size="320x192")
        owner = User.objects.create_user("extend-owner", password="x")
        self.store = Store.objects.create(owner=owner, name="فروشگاه")
        self.client.force_login(owner)
        up = UploadedVideo(store=self.store, title="کلیپ")
        with open(root / "clip.mp4", "rb") as fh:
            up.video.save("clip.mp4", File(fh), save=True)
        self.node = ComputeNode.objects.create(name="gpu-ext", last_seen=timezone.now(), capabilities={
            "comfyui": True, "comfy_nodes": ["WanFirstLastFrameToVideo"],
            "comfy_models": {"unet": [planmod.WAN22["high"], planmod.WAN22["low"]], "loras": [planmod.WAN22["lora_high"], planmod.WAN22["lora_low"]]}})
        self.base = f"/api/v1/stores/{self.store.pk}/regen"
        self.session = self.client.post(f"{self.base}/sessions/", {"source": f"upload:{up.pk}"}, content_type="application/json").json()["session"]

    def _node_does(self, v):
        """گره: فریم‌های تازه همان آخرین فریم‌اند که آرام به راست می‌روند."""
        job = compute.claim(self.node)
        graph = job.payload["graph"]
        flf = [n["inputs"] for n in graph.values() if n["class_type"] == "WanFirstLastFrameToVideo"]
        self.assertTrue(all("end_image" not in i for i in flf) and "start_image" in flf[0])
        path, info = services.base_of(v.session, v)
        plan = services.make_plan(info, "extend", v.start_frame, v.end_frame, engine=v.engine, quality=v.quality, context=v.context)
        last = stitch.to_model(media.read_frame(path, info, info["n_frames"] - 1), plan)
        for ch in plan["chunks"]:
            for k in range(ch["length"]):
                f = Path(self.tmp.name) / f"{ch['index']}_{k}.png"
                media.png(np.roll(last, max(0, ch["first_gen_index"] + k), axis=1), f)
                with open(f, "rb") as fh:
                    compute.save_output(job, f"c{ch['index']}_{k + 1:05d}_.png", fh)
        compute.finish(job, self.node, True, meta={"engine": "comfyui"})

    def test_extend_from_api_then_accept_and_extend_again(self):
        """۲ ثانیه درازتر: تعدادِ فریم، طول، درزِ نامحسوس، پیش‌نمایش؛ بعد از قبول، پایهٔ تازه همان ویدیوی درازتر است."""
        url = f"{self.base}/sessions/{self.session['id']}"
        est = self.client.get(f"{url}/estimate/", {"mode": "extend", "seconds": 2})
        self.assertEqual(est.status_code, 200, est.content)
        self.assertEqual(est.json()["plan"]["count"], 32)
        r = self.client.post(f"{url}/versions/", {"mode": "extend", "seconds": 2, "context": 5}, content_type="application/json")
        self.assertEqual(r.status_code, 201, r.content)
        v = RegenVersion.objects.get(pk=r.json()["version"]["id"])
        self.assertEqual((v.mode, v.start_frame, v.end_frame, v.state), ("extend", 64, 95, "GENERATING"), v.error)
        self._node_does(v)
        self.assertTrue(services.refresh(v))
        services.stitch_version(v)
        v.refresh_from_db()
        self.assertEqual(v.state, "READY", v.error)
        self.assertEqual(v.stats["result_info"]["n_frames"], 96)
        self.assertAlmostEqual(v.stats["result_info"]["duration"], 6.0, delta=0.15)
        self.assertTrue(all(c["ok"] for c in v.stats["assemble"]["checks"].values()), v.stats["assemble"])
        self.assertEqual(set(v.seams["seams"]), {"start"})
        self.assertNotEqual(v.seams["verdict"], "visible")
        for k in ("result", "before", "after", "piece"):
            self.assertTrue(services.abs_path(v.files[k]).is_file(), k)
        services.accept(v)
        _cur, _path, info = services.current_base(v.session)
        self.assertEqual(info["n_frames"], 96)
        self.assertEqual(services.make_plan(info, "extend", 96, 127)["before"], 95)

    def test_limits(self):
        """طول در بازهٔ مجاز می‌ماند و عددِ خراب پیامِ روشن می‌دهد."""
        info = {"fps": 25.0}
        self.assertEqual(services.extend_count(info, {"seconds": 99}), int(extend.MAX_SECONDS * 25))
        self.assertEqual(services.extend_count(info, {}), 125)
        with self.assertRaises(services.RegenError):
            services.extend_count(info, {"seconds": "زیاد"})


class ToneTests(TestCase):
    """رنگِ فریم‌های تازه: مدل تصویر را پرکنتراست می‌کند و نباید بعد از چسب دیده شود."""

    def setUp(self):
        """یک تصویرِ مرجع و مدلی که از فریمِ ۱ به بعد کنتراستِ آن را بیشتر می‌کند."""
        rng = np.random.default_rng(3)
        ramp = np.linspace(60, 180, 96)[None, :, None] + rng.normal(0, 6, (64, 96, 1))
        self.ref = np.clip(ramp + np.array([12, 0, -14]), 0, 255).astype(np.uint8)
        hard = np.clip((self.ref.astype(float) - 118) * 1.35 + 110, 0, 255).astype(np.uint8)
        self.gen = [self.ref] + [hard] * 48

    def test_contrast_comes_back_to_the_last_frame(self):
        """فریم‌های تازه همان میانگین و کنتراستِ آخرین فریم را می‌گیرند و فریمِ ۰ دست نمی‌خورد."""
        track = extend.tone_track({"G": 48}, self.gen, self.ref)
        self.assertEqual(track.shape, (49, 2, 3))
        self.assertTrue(np.allclose(track[0, 0], 1, atol=0.02) and np.allclose(track[0, 1], 0, atol=0.5))
        aim = stitch.lab_stats(self.ref)
        for k in (1, 8, 48):
            got = stitch.lab_stats(stitch.apply_color(self.gen[k], *track[k]))
            self.assertLess(abs(got[0][0] - aim[0][0]), 1.5)
            self.assertLess(abs(got[1][0] / aim[1][0] - 1), 0.06)

    def test_a_real_light_change_later_is_kept(self):
        """اگر بعداً صحنه واقعاً روشن‌تر شود، اصلاح آن را کامل خنثی نمی‌کند."""
        bright = np.clip(self.ref.astype(int) + 40, 0, 255).astype(np.uint8)
        gen = [self.ref] * 25 + [bright] * 24
        track = extend.tone_track({"G": 48}, gen, self.ref)
        got = stitch.lab_stats(stitch.apply_color(gen[48], *track[48]))[0][0]
        self.assertGreater(got - stitch.lab_stats(self.ref)[0][0], 4)
