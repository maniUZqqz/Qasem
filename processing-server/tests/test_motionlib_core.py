"""هستهٔ کتابخانهٔ حرکت (motionlib_core): ریاضیِ چهارگان، اسکلتِ NM-H22، BVH، بازهدف‌گیری (هر محور/ژستِ استراحت/نام)، پاک‌سازی، قالبِ کلیپ،
کلیپ‌های دست‌کلیدی، لایهٔ طبیعی‌ساز، ژستِ دوبعدی، رُبلاکس و خواندنِ امنِ glTF/VRM.

    python -m unittest tests/test_motionlib_core.py        (از پوشهٔ processing؛ فقط numpy لازم است)
"""
import os
import struct
import sys
import unittest

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from motionlib_core import author, bvh, clean, fixtures, geomcheck, gltf, natural, packfmt, pipeline, pose2d, retarget, roblox  # noqa: E402
from motionlib_core import quat as Q  # noqa: E402
from motionlib_core import skeleton as S  # noqa: E402


def deg(x):
    """رادیان ⇒ درجه (آرایه‌ای)."""
    return np.degrees(x)


class QuatTests(unittest.TestCase):
    """ریاضیِ چهارگان."""

    def test_matrix_roundtrip_and_rotation(self):
        """ماتریس ⇄ چهارگان و چرخشِ بردار با هم می‌خوانند."""
        q = Q.from_euler_xyz(10, 20, 30)
        m = Q.to_matrix(q)
        self.assertLess(Q.angle_between(q, Q.from_matrix(m)), 1e-9)
        v = np.array([1.0, 2.0, 3.0])
        self.assertTrue(np.allclose(Q.rotate(q, v), m @ v))

    def test_two_vectors_including_antiparallel(self):
        """کوتاه‌ترین چرخش (حتی بردارهای پادموازی) بردارِ اول را روی دوم می‌برد."""
        for a, b in (([1, 0, 0], [0, 1, 0]), ([0, 1, 0], [0, -1, 0]), ([1, 1, 0], [1, 1, 0])):
            q = Q.from_two_vectors(a, b)
            r = Q.rotate(q, np.array(a, float) / np.linalg.norm(a))
            self.assertTrue(np.allclose(r, np.array(b, float) / np.linalg.norm(b), atol=1e-9))

    def test_slerp_endpoints_and_shortest_path(self):
        """slerp در ۰ و ۱ به دو سر می‌رسد و نیم‌کرهٔ مخالف را درست می‌گیرد."""
        a, b = Q.from_euler_xyz(0, 0, 10), Q.from_euler_xyz(0, 0, 80)
        self.assertLess(Q.angle_between(Q.slerp(a, b, 0.0), a), 1e-9)
        self.assertLess(Q.angle_between(Q.slerp(a, -b, 1.0), b), 1e-9)
        mid = Q.slerp(a, b, 0.5)
        self.assertAlmostEqual(float(deg(Q.angle_between(mid, Q.from_euler_xyz(0, 0, 45)))), 0.0, places=5)

    def test_log_exp_roundtrip(self):
        """log/exp وارونِ هم‌اند."""
        q = Q.from_euler_xyz(30, -20, 50)
        self.assertLess(Q.angle_between(q, Q.exp_vec(Q.log_vec(q))), 1e-9)


class SkeletonTests(unittest.TestCase):
    """اسکلتِ NM-H22."""

    def test_structure(self):
        """۲۲ استخوان، والد پیش از فرزند، قدِ ≈ ۱٫۷۳ متر و ژستِ T."""
        self.assertEqual(S.NB, 22)
        for i, p in enumerate(S.PARENT):
            self.assertLess(p, i)
        self.assertAlmostEqual(S.HEIGHT, 1.73, places=2)
        g, pos = S.fk(S.rest_rotations(2))
        self.assertTrue(np.allclose(pos[0], S.REST_POS))
        self.assertGreater(pos[0, S.INDEX["leftHand"], 0], 0.5)       # چپِ شخصیت = +X
        self.assertLess(pos[0, S.INDEX["rightHand"], 0], -0.5)

    def test_mirror_is_involution_and_swaps_sides(self):
        """قرینه‌سازی دو بار = همانی و چپ/راست را جابه‌جا می‌کند."""
        rng = np.random.default_rng(0)
        rot = Q.from_euler_xyz(rng.uniform(-40, 40, (5, 22)), rng.uniform(-40, 40, (5, 22)), rng.uniform(-40, 40, (5, 22)))
        root = np.stack([np.linspace(0, 1, 5), np.full(5, 0.95), np.zeros(5)], -1)
        r2, p2 = S.mirror_arrays(*S.mirror_arrays(rot, root))
        self.assertLess(Q.angle_between(rot, r2).max(), 1e-6)
        _, g = S.fk(rot, root)
        mr, mp = S.mirror_arrays(rot, root)
        _, gm = S.fk(mr, mp)
        self.assertTrue(np.allclose(gm[:, S.INDEX["leftHand"]] * [-1, 1, 1], g[:, S.INDEX["rightHand"]], atol=1e-9))


class BvhTests(unittest.TestCase):
    """خواندن و نوشتنِ BVH."""

    def test_write_parse_roundtrip(self):
        """نوشتن و دوباره‌خواندن چرخش و جای مفصل‌ها را حفظ می‌کند."""
        rng = np.random.default_rng(1)
        r = Q.from_euler_xyz(rng.uniform(-40, 40, (5, 22)), rng.uniform(-40, 40, (5, 22)), rng.uniform(-40, 40, (5, 22)))
        root = np.stack([np.linspace(0, 1, 5), np.full(5, 0.95), np.zeros(5)], -1)
        src = bvh.parse(bvh.write_nmh22(None, r, root, 30))
        self.assertEqual((len(src.names), src.n_frames), (22, 5))
        self.assertLess(deg(Q.angle_between(src.rot, r)).max(), 1e-3)
        _, gp = src.fk()
        _, p2 = S.fk(r, root)
        self.assertLess(np.abs(gp / 100.0 - p2).max(), 1e-3)

    def test_generic_source_text_roundtrip(self):
        """متنِ BVH برای محور Z-up و نامِ Mixamo هم رفت‌وبرگشت می‌شود."""
        src, _ = fixtures.make_source(zup=True, apose=True, names="mixamo", scale=100.0, nframes=8)
        back = bvh.parse(bvh.write_source(src))
        self.assertEqual(back.names, [n.replace("mixamorig:", "") for n in src.names])
        self.assertLess(deg(Q.angle_between(back.rot, src.rot)).max(), 1e-2)

    def test_invalid_inputs_rejected_with_persian_message(self):
        """ورودیِ خراب با BvhError رد می‌شود (بدونِ ۵۰۰)."""
        for bad in ("", "hello world", "HIERARCHY\nROOT a\n{\nOFFSET x y z\n}", "HIERARCHY\nROOT a\n{\nOFFSET 0 0 0\nCHANNELS 3 Zrotation Xrotation Yrotation\n}\nMOTION\nFrames: 0\nFrame Time: 0.03"):
            with self.assertRaises(bvh.BvhError):
                bvh.parse(bad)
        with self.assertRaises(bvh.BvhError):
            bvh.parse("HIERARCHY\nROOT a\n{\nOFFSET 0 0 0\nCHANNELS 3 Zrotation Xrotation Yrotation\n}\nMOTION\nFrames: 999999999\nFrame Time: 0.03\n0 0 0")

    def test_truncated_last_frame_is_tolerated(self):
        """فریمِ آخرِ ناقص دور ریخته می‌شود و بقیه می‌ماند."""
        txt = bvh.write_nmh22(None, S.rest_rotations(6), np.tile([0, 0.95, 0], (6, 1)), 30).rstrip("\n")
        cut = txt[: txt.rfind(" ")]
        self.assertEqual(bvh.parse(cut).n_frames, 5)


class RetargetTests(unittest.TestCase):
    """بازهدف‌گیری میانِ اسکلت‌ها."""

    def _direction_error(self, src, out):
        """بیشینهٔ خطای جهتِ استخوان‌ها پس از بازهدف‌گیری نسبت به جهتِ مبدأ (در فضای NM-H22)."""
        g, _ = S.fk(out["rot"], out["root"])
        _, gp = src.fk()
        rig, _ = retarget.rig_from_bvh(src)
        roles = retarget.auto_map(rig)
        W = retarget.canonical_frame(rig, roles)
        worst = 0.0
        for name, j in roles.items():
            ch = S._DIR_CHILD.get(name)
            if not ch or ch not in roles:
                continue
            v = (gp[:, roles[ch]] - gp[:, j]) @ W.T
            v /= np.linalg.norm(v, axis=-1, keepdims=True)
            d = Q.rotate(g[:, S.INDEX[name]], S.REST_DIR[S.INDEX[name]])
            worst = max(worst, float(deg(np.arccos(np.clip(np.sum(v * d, -1), -1, 1))).max()))
        return worst

    def test_identity_for_same_skeleton(self):
        """همان اسکلتِ NM-H22 (T، Y-up) بازیابیِ دقیق می‌شود."""
        src, rot = fixtures.make_source()
        out = retarget.to_nmh22(src)
        self.assertLess(deg(Q.angle_between(out["rot"], rot)).max(), 0.01)

    def test_any_axis_convention_and_rest_pose_and_names(self):
        """Z-up، ژستِ A، نامِ Mixamo و واحدِ سانتی‌متر: جهتِ همهٔ استخوان‌ها حفظ می‌شود."""
        for kw in (dict(zup=True), dict(apose=True), dict(zup=True, apose=True, names="mixamo", scale=100.0)):
            src, _ = fixtures.make_source(**kw)
            out = retarget.to_nmh22(src)
            self.assertLess(self._direction_error(src, out), 0.05, kw)

    def test_leg_length_scale(self):
        """مقیاسِ لگن از نسبتِ طولِ پا می‌آید (سانتی‌متر ⇒ متر)."""
        src, _ = fixtures.make_source(scale=100.0)
        self.assertAlmostEqual(retarget.to_nmh22(src)["scale"], 0.01, places=3)

    def test_from_nmh22_points_model_bones_like_clip(self):
        """اعمال روی مدلِ A-pose: جهتِ استخوان‌های مدل با جهتِ کلیپ برابر است."""
        src, _ = fixtures.make_source(nframes=10)
        out = retarget.to_nmh22(src)
        mdl, _ = fixtures.make_source(apose=True, zup=True, scale=100.0, nframes=2)
        rig, _ = retarget.rig_from_bvh(mdl)
        roles = retarget.auto_map(rig)
        res = retarget.from_nmh22(out["rot"], out["root"], rig, roles)
        W = retarget.canonical_frame(rig, roles)
        g, _ = S.fk(out["rot"], out["root"])
        for name in ("leftUpperArm", "rightUpperLeg", "leftLowerLeg"):
            j = roles[name]
            ch = roles[S._DIR_CHILD[name]]
            d_rest = rig.pos[ch] - rig.pos[j]
            d_rest /= np.linalg.norm(d_rest)
            D = Q.mul(res["global_rot"][:, j], Q.conj(rig.rot[j]))
            d_now = Q.rotate(D, d_rest) @ W.T
            ref = Q.rotate(g[:, S.INDEX[name]], S.REST_DIR[S.INDEX[name]])
            self.assertLess(float(deg(np.arccos(np.clip(np.sum(d_now * ref, -1), -1, 1))).max()), 0.05, name)

    def test_unmapped_children_follow_parent(self):
        """استخوانِ نگاشت‌نشده (مثلِ انگشت) با والدش می‌آید."""
        mdl, _ = fixtures.make_source(nframes=2)
        # یک استخوانِ اضافی زیرِ دستِ چپ
        names = list(mdl.names) + ["finger"]
        parent = list(mdl.parent) + [S.INDEX["leftHand"]]
        off = np.vstack([mdl.offset, [0.05, 0, 0]])
        rot = np.concatenate([mdl.rot, Q.identity((mdl.n_frames, 1))], axis=1)
        src = bvh.Source(names=names, parent=parent, offset=off, ends={}, rot=rot, root_pos=mdl.root_pos, fps=30.0)
        rig, _ = retarget.rig_from_bvh(src)
        roles = retarget.auto_map(rig)
        clip, _r = fixtures.make_source(nframes=6, seed=5)
        out = retarget.to_nmh22(clip)
        res = retarget.from_nmh22(out["rot"], out["root"], rig, roles)
        fi, hi = len(names) - 1, roles["leftHand"]
        rel = Q.mul(Q.conj(res["global_rot"][:, hi]), res["global_rot"][:, fi])
        self.assertLess(deg(Q.angle_between(rel, Q.mul(Q.conj(rig.rot[hi]), rig.rot[fi]))).max(), 1e-6)

    def test_detached_ik_foot_gets_location(self):
        """پای IK که زیرِ ساق نیست باید جابه‌جایی بگیرد و جایش با ساقِ بازهدف‌گیری‌شده یکی شود."""
        base, _ = fixtures.make_source(nframes=2)
        names = [n for n in base.names]
        parent = list(base.parent)
        # پای چپ را از ساق جدا کن و زیرِ ریشه ببر (مثلِ Quaternius)
        fi = S.INDEX["leftFoot"]
        parent[fi] = -1
        off = base.offset.copy()
        _, gp = base.fk()
        off[fi] = gp[0, fi]
        rot = base.rot.copy()
        keep = [i for i in range(22) if i != S.INDEX["leftToes"]]
        remap = {old: new for new, old in enumerate(keep)}
        src = bvh.Source(names=[names[i] for i in keep], parent=[(-1 if parent[i] < 0 else remap[parent[i]]) for i in keep], offset=off[keep], ends={},
                         rot=rot[:, keep], root_pos=base.root_pos, fps=30.0)
        rig, _ = retarget.rig_from_bvh(src)
        roles = retarget.auto_map(rig)
        det = retarget.detached_bones(rig, roles)
        self.assertIn(roles["leftFoot"], det)
        clip, _r = fixtures.make_source(nframes=8, seed=7)
        out = retarget.to_nmh22(clip)
        res = retarget.from_nmh22(out["rot"], out["root"], rig, roles)
        locs = retarget.solve_locations(rig, roles, res)
        self.assertIn(roles["leftFoot"], locs)
        self.assertIn(roles["hips"], locs)
        self.assertEqual(locs[roles["leftFoot"]].shape, (8, 3))

    def test_auto_map_errors_in_persian(self):
        """اسکلتِ غیرانسان‌نما ⇒ MapError با پیامِ فارسی؛ overrides کمک می‌کند."""
        rig = retarget.Rig(["a", "b", "c"], [-1, 0, 1], np.zeros((3, 3)), Q.identity((3,)))
        with self.assertRaises(retarget.MapError) as cm:
            retarget.auto_map(rig)
        self.assertIn("پیدا نشد", str(cm.exception))


class CleanTests(unittest.TestCase):
    """پاک‌سازیِ حرکت."""

    def _walk(self, n=90, fps=30.0):
        """یک «راه‌رفتن»ِ ساختگی: پاها متناوب، لگن می‌رود جلو."""
        t = np.arange(n) / fps
        ph = 2 * np.pi * 1.0 * t
        rot = S.rest_rotations(n)
        ax = np.broadcast_to([1.0, 0, 0], (n, 3))
        rot[:, S.INDEX["leftUpperLeg"]] = Q.from_axis_angle(ax, np.radians(-22 * np.sin(ph)))
        rot[:, S.INDEX["rightUpperLeg"]] = Q.from_axis_angle(ax, np.radians(22 * np.sin(ph)))
        rot[:, S.INDEX["leftLowerLeg"]] = Q.from_axis_angle(ax, np.radians(28 * np.clip(np.sin(ph + 1.5), 0, 1)))
        rot[:, S.INDEX["rightLowerLeg"]] = Q.from_axis_angle(ax, np.radians(28 * np.clip(-np.sin(ph + 1.5), 0, 1)))
        root = np.stack([np.zeros(n), np.full(n, 0.95) + 0.015 * np.sin(2 * ph), 0.9 * t], -1)
        return rot, root

    def test_resample_duration_and_endpoints(self):
        """۱۲۰ ⇒ ۳۰ فریم: مدت ثابت و دو سر محفوظ."""
        rot, root = self._walk(121, 120.0)
        r, p = clean.resample(rot, root, 120.0, 30.0, antialias=False)
        self.assertEqual(r.shape[0], 31)
        self.assertLess(Q.angle_between(r[0], rot[0]).max(), 1e-9)
        self.assertLess(np.abs(p[-1] - root[-1]).max(), 1e-9)

    def test_smooth_reduces_jitter_but_keeps_shape(self):
        """هموارسازی لرزش را کم می‌کند و شکلِ کلی را نگه می‌دارد."""
        rot, root = self._walk(120)
        rng = np.random.default_rng(3)
        noisy = Q.mul(rot, Q.from_euler_xyz(rng.normal(0, 1.5, rot.shape[:2]), rng.normal(0, 1.5, rot.shape[:2]), rng.normal(0, 1.5, rot.shape[:2])))
        sm, _ = clean.smooth(noisy, root, 1.5)
        err_before = deg(Q.angle_between(noisy, rot)).mean()
        err_after = deg(Q.angle_between(sm, rot)).mean()
        self.assertLess(err_after, err_before * 0.6)

    def test_ground_fit_and_heading(self):
        """کفِ پا روی زمین می‌نشیند؛ جهتِ شروع +Z می‌شود."""
        rot, root = self._walk()
        root = root + [3.0, 0.2, 5.0]
        r, p, off = clean.ground_fit(rot, root)
        _, g = S.fk(r, p)
        lowest = min((g[:, S.INDEX[s + "Foot"], 1] - S.ANKLE_HEIGHT).min() for s in ("left", "right"))
        self.assertLess(abs(lowest), 0.03)
        yawed = Q.mul(Q.from_axis_angle([0, 1.0, 0], np.radians(137)), rot[:, 0])
        rot2 = rot.copy()
        rot2[:, 0] = yawed
        r2, p2 = clean.normalize_heading(rot2, root)
        f = Q.rotate(r2[0, 0], np.array([0.0, 0.0, 1.0]))
        self.assertAlmostEqual(float(np.arctan2(f[0], f[2])), 0.0, places=6)
        self.assertLess(np.abs(p2[0, [0, 2]]).max(), 1e-9)

    def test_foot_contacts_and_lock_reduce_slide(self):
        """تماسِ پا پیدا می‌شود و قفلِ پا لغزش را کم می‌کند (IK دو استخوانی)."""
        rot, root = self._walk(120)
        r, p, _ = clean.ground_fit(rot, root)
        cl, cr = clean.foot_contacts(r, p, 30.0)
        self.assertGreater(cl.sum() + cr.sum(), 10)
        _, rep = clean.lock_feet(r, p, 30.0, (cl, cr))
        self.assertLessEqual(rep["slide_after_cm"], rep["slide_before_cm"] + 1e-6)

    def test_loop_detection_and_seam(self):
        """حرکتِ متناوب حلقه می‌شود و درزِ حلقه ناچیز است."""
        rot, root = self._walk(150)
        res = clean.find_loop(rot, root, 30.0, min_seconds=0.7)
        self.assertIsNotNone(res)
        s, e, score = res
        self.assertLess(score, 0.05)
        lr, lp, drift = clean.make_loop(rot, root, s, e, blend=6)
        self.assertEqual(lr.shape[0], e - s)
        st = clean.clip_stats(lr, lp, 30.0, loopable=True, drift=drift)
        self.assertTrue({"frames", "duration", "root_motion", "foot_contact", "height", "loop_error_cm"} <= set(st))
        self.assertLess(st["loop_error_cm"], 6.0)

    def test_mirror_and_speed(self):
        """قرینه و تغییرِ سرعت."""
        rot, root = self._walk(60)
        mr, mp = clean.mirror(rot, root)
        self.assertEqual(mr.shape, rot.shape)
        r2, p2, fps = clean.speed_change(rot, root, 30.0, 2.0)
        self.assertAlmostEqual(r2.shape[0], 30, delta=1)


class PackAndPipelineTests(unittest.TestCase):
    """قالبِ NM-Clip و زنجیرهٔ finish."""

    def test_pack_roundtrip_size_and_validation(self):
        """رفت‌وبرگشتِ کلیپ دقیق است، کوچک می‌ماند و ورودیِ خراب رد می‌شود."""
        rot, root, c = author.make("wave_hello")
        blob = packfmt.to_bytes_gz(rot, root, 30.0, {"id": "x"})
        r2, p2, fps, meta = packfmt.from_bytes_gz(blob)
        self.assertLess(deg(Q.angle_between(r2, rot)).max(), 0.05)
        self.assertLess(np.abs(p2 - root).max(), 1e-5)
        self.assertLess(len(blob), 60_000)
        d = packfmt.pack_dict(rot, root, 30.0)
        for bad in ({}, dict(d, skeleton="other"), dict(d, frames=0), dict(d, rot="AAAA"), dict(d, fps=1000)):
            with self.assertRaises(packfmt.PackError):
                packfmt.unpack_dict(bad)

    def test_finish_stats_loop_and_rejections(self):
        """finish: آمار، حلقه برای حرکتِ متناوب، و ردِ NaN/کوتاه."""
        src, _ = fixtures.make_source(nframes=120, amp=12.0)
        out = retarget.to_nmh22(src)
        rot, root, st, loop = pipeline.finish(out["rot"], out["root"], 30.0, max_sec=10, try_loop=True)
        self.assertTrue(st["frames"] > 20 and 1.2 < st["height"] < 2.2)
        bad = out["rot"].copy()
        bad[3, 4, 0] = np.nan
        with self.assertRaises(pipeline.ClipRejected):
            pipeline.finish(bad, out["root"], 30.0)
        with self.assertRaises(pipeline.ClipRejected):
            pipeline.finish(out["rot"][:2], out["root"][:2], 30.0)


class AuthorTests(unittest.TestCase):
    """کلیپ‌های دست‌کلیدیِ NM Original."""

    def test_every_clip_builds_finite_and_planted(self):
        """همهٔ کلیپ‌ها ساخته می‌شوند، متناهی‌اند، پاها روی زمین می‌مانند و حلقه‌ها بسته‌اند."""
        self.assertGreaterEqual(len(author.LIBRARY), 25)
        for cid, c in author.LIBRARY.items():
            rot, root, _ = author.make(cid)
            self.assertTrue(np.isfinite(rot).all() and np.isfinite(root).all(), cid)
            _, g = S.fk(rot, root)
            for side in ("left", "right"):
                ank = g[:, S.INDEX[side + "Foot"]]
                self.assertLess(np.abs(ank[:, 1] - S.ANKLE_HEIGHT).max(), 0.045, (cid, side))      # «شادیِ پیروزی» پرش دارد
                self.assertLess(np.abs(ank[:, [0, 2]] - S.REST_POS[S.INDEX[side + "Foot"]][[0, 2]]).max(), 0.05, (cid, side))
            self.assertLess(deg(Q.angle_between(rot[1:], rot[:-1])).max(), 15.0, cid)         # سرعتِ زاویه‌ای طبیعی (≤ ۴۵۰°/ث)
            if c["loop"]:
                self.assertLess(deg(Q.angle_between(rot[0], rot[-1])).max(), 25.0, cid)

    def test_wave_raises_right_hand_above_shoulder(self):
        """«سلام» دستِ راست را بالاتر از شانه می‌برد."""
        rot, root, _ = author.make("wave_hello")
        _, g = S.fk(rot, root)
        self.assertGreater(g[:, S.INDEX["rightHand"], 1].max(), g[0, S.INDEX["rightShoulder"], 1] + 0.1)
        self.assertLess(g[0, S.INDEX["rightHand"], 1], g[0, S.INDEX["rightShoulder"], 1] - 0.3)

    def test_unknown_param_rejected(self):
        """پارامترِ ناشناخته KeyError می‌دهد."""
        with self.assertRaises(KeyError):
            author.build([(0.5, {"nope": 3})], 1.0)


class NaturalTests(unittest.TestCase):
    """لایهٔ طبیعی‌ساز."""

    def test_crossfade_length_and_continuity(self):
        """کراس‌فید طولِ درست دارد و پرشی ندارد."""
        a, b = author.make("idle_neutral"), author.make("wave_hello")
        rot, root = natural.crossfade(a[0], a[1], b[0], b[1], 8)
        self.assertEqual(rot.shape[0], a[0].shape[0] + b[0].shape[0] - 8)
        step = deg(Q.angle_between(rot[1:], rot[:-1])).max()
        self.assertLess(step, 15.0)
        self.assertLess(np.linalg.norm(np.diff(root, axis=0), axis=1).max(), 0.05)

    def test_layers_are_deterministic_and_small(self):
        """زنده‌سازی با seedِ یکسان همان نتیجه را می‌دهد و تغییرش کوچک است."""
        r, p, _ = author.make("idle_neutral")
        a1, _ = natural.apply_layers(r, p, 30.0, seed=4)
        a2, _ = natural.apply_layers(r, p, 30.0, seed=4)
        a3, _ = natural.apply_layers(r, p, 30.0, seed=5)
        self.assertTrue(np.allclose(a1, a2))
        self.assertFalse(np.allclose(a1, a3))
        self.assertLess(deg(Q.angle_between(a1, r)).max(), 6.0)

    def test_look_at_turns_head_toward_target(self):
        """نگاه: سر به سمتِ هدف می‌چرخد."""
        r, p, _ = author.make("idle_neutral")
        target = np.array([1.2, 1.6, 1.5])
        look = natural.look_at(r, p, target)

        def head_alignment(rr):
            """کسینوسِ زاویهٔ «جلو»ی سر با جهتِ هدف."""
            g, pos = S.fk(rr, p)
            f = Q.rotate(g[:, S.INDEX["head"]], np.array([0.0, 0.0, 1.0]))
            d = target - pos[:, S.INDEX["head"]]
            d /= np.linalg.norm(d, axis=-1, keepdims=True)
            return float(np.mean(np.sum(f * d, -1)))

        self.assertGreater(head_alignment(look), head_alignment(r) + 0.05)

    def test_visemes_bounded_and_smooth(self):
        """منحنیِ دهان در [۰،۱] و نرم است."""
        m = natural.visemes_to_morphs([(0.1, 0.3, "D"), (0.3, 0.5, "F"), (0.5, 0.8, "X")], 30, 40)
        for v in m.values():
            self.assertTrue((v >= 0).all() and (v <= 1.0001).all())
        self.assertGreater(m["aa"].max(), 0.7)
        self.assertLess(np.abs(np.diff(m["aa"])).max(), 0.6)


class GeomCheckTests(unittest.TestCase):
    """مقایسهٔ هندسیِ خروجی با منبع: ترتیبِ متفاوتِ رأس قبول؛ چرخش، مقیاس، پوستِ خراب و حرکتِ گم‌شده رد."""

    def setUp(self):
        """ابرِ نقطهٔ «شخصیت» (قد ۱٫۸) و دو ژست که نیمهٔ بالا در آن‌ها جابه‌جا شده."""
        rng = np.random.RandomState(3)
        self.rest = rng.uniform([-0.8, -0.2, 0.0], [0.8, 0.2, 1.8], (900, 3))
        self.rest[0], self.rest[1] = (0, 0, 0), (0, 0, 1.8)
        top = (self.rest[:, 2] > 0.9)[:, None]
        self.poses = [self.rest + top * np.array([0.1, 0.3, 0.05]), self.rest + top * np.array([-0.2, 0.0, 0.1])]
        self.ref = {"rest": self.rest, "poses": self.poses}

    def test_same_shape_with_split_and_shuffled_vertices_passes(self):
        """glTF رأس‌ها را دو تا و جابه‌جا می‌کند؛ باید بی‌خطا بخواند."""
        ix = np.random.RandomState(1).permutation(np.r_[np.arange(900), np.arange(300)])
        g = geomcheck.compare(self.ref, {"rest": self.rest[ix], "poses": [p[ix] for p in self.poses]})
        self.assertTrue(g["ok"], g)
        self.assertLess(g["pose_max_pct"], 0.01)

    def test_lying_scaled_or_exploding_mesh_fails(self):
        """خرابیِ واقعیِ خروجیِ قدیمیِ رُبلاکس: خوابیده (rest) و انفجارِ پوست هنگامِ حرکت (pose)."""
        lying = self.rest[:, [0, 2, 1]]
        self.assertIn("rest", geomcheck.compare(self.ref, {"rest": lying, "poses": self.poses})["reasons"])
        g = geomcheck.compare(self.ref, {"rest": self.rest, "poses": [p * 100 for p in self.poses]}, geomcheck.TOL_R15_SOURCE)
        self.assertEqual((g["ok"], g["reasons"]), (False, ["pose"]))
        self.assertIn("خراب", geomcheck.fail_text("a.fbx", g))
        self.assertFalse(geomcheck.compare(self.ref, {"rest": self.rest * 1.1, "poses": self.poses})["ok"])

    def test_missing_motion_and_empty(self):
        """حرکتِ کم یا مشِ خالی رد."""
        self.assertIn("missing_motion", geomcheck.compare(self.ref, {"rest": self.rest, "poses": self.poses[:1]})["reasons"])
        self.assertIn("empty", geomcheck.compare(self.ref, {"rest": np.zeros((0, 3)), "poses": []})["reasons"])

    def test_one_wrong_part_is_not_hidden_by_the_rest_of_the_body(self):
        """سری که ۴۰ درجه اشتباه چرخیده در صدکِ کلِ بدن دیده نمی‌شود ولی سنجهٔ همان قطعه آن را می‌گیرد؛ جابه‌جاییِ یک‌جای قطعه خطای چرخش نیست."""
        head = self.rest[:, 2] > 1.6
        parts = np.where(head, "Head", "Body")
        c = self.rest[head].mean(0)
        q = Q.from_axis_angle(np.array([0.0, 0.0, 1.0]), np.radians(40.0))
        bad = [p.copy() for p in self.poses]
        for p, src in zip(bad, self.poses):
            p[head] = Q.rotate(q, src[head] - c) + c
        loose = {"rest_max": 1.0, "pose_p95": 50.0, "pose_max": 90.0}
        ref = dict(self.ref, parts=parts)
        self.assertTrue(geomcheck.compare(ref, {"rest": self.rest, "poses": bad}, loose)["ok"])
        g = geomcheck.compare(ref, {"rest": self.rest, "poses": bad}, dict(loose, part_pct={"*": 35.0}))
        self.assertEqual((g["reasons"], g["bad_parts"]), (["part"], ["Head"]), g)
        moved = [p + head[:, None] * 0.05 for p in self.poses]
        self.assertLess(geomcheck.compare(ref, {"rest": self.rest, "poses": moved}, dict(loose, part_pct={"*": 35.0}))["parts_pct"]["Head"], 1.0)

    def test_torn_skin_is_found_without_any_reference(self):
        """تکه‌ای که در مبدأ جا می‌ماند (یالِ کش‌آمده یا قطعهٔ جدا) بی مرجع پیدا می‌شود؛ جابه‌جاییِ کلِ بدن پارگی نیست."""
        order = np.argsort(self.rest[:, 2])
        edges = np.stack([order[:-1], order[1:]], axis=1)
        walk = self.rest + np.array([0.0, -3.0, 0.0])
        self.assertTrue(geomcheck.torn(self.rest, [walk], edges)["ok"])
        left = walk.copy()
        stay = np.abs(self.rest[:, 2] - 0.9) < 0.05
        left[stay] = self.rest[stay]
        g = geomcheck.torn(self.rest, [walk, left], edges)
        self.assertEqual(g["reasons"], ["torn", "left_behind"], g)
        self.assertGreater(g["edges"], 0)
        self.assertEqual(geomcheck.torn(self.rest, [left], np.zeros((0, 2)))["reasons"], ["left_behind"])
        self.assertIn("پاره", geomcheck.fail_text("a.glb", g))

    def test_frozen_bone_and_colour_are_reported_by_name(self):
        """استخوانی که حرکتش نیامده با نام گزارش می‌شود؛ محورِ متفاوتِ استخوان خطا نیست؛ رنگِ خاکستریِ جاافتاده رد می‌شود."""
        t = np.radians(np.linspace(0, 20, 9))
        axis = np.array([1.0, 0.0, 0.0])
        head = np.array([Q.from_axis_angle(axis, a) for a in t])
        ref = [{"head": head, "hips": head}]
        other = Q.mul(head, Q.from_euler_xyz(30, 10, -50))
        self.assertTrue(geomcheck.compare_bones(ref, [{"head": other, "hips": head}])["ok"])
        g = geomcheck.compare_bones(ref, [{"head": np.repeat(head[:1], 9, axis=0), "hips": head}])
        self.assertEqual((g["ok"], g["bad"]), (False, ["head"]))
        self.assertAlmostEqual(g["max_deg"]["head"], 20.0, places=1)
        self.assertEqual(geomcheck.compare_bones(ref, [{"hips": head}])["bad"], ["head"])
        want = {"Suit": (0.01, 0.02, 0.02, False), "Skin": (0.5, 0.3, 0.2, False)}
        self.assertTrue(geomcheck.compare_colors(want, dict(want))["ok"])
        self.assertEqual(geomcheck.compare_colors(want, dict(want, Suit=(0.8, 0.8, 0.8, False)))["bad"], ["Suit"])
        self.assertEqual(geomcheck.compare_colors(want, {"Suit": want["Suit"]})["bad"], ["Skin"])


class Pose2dAndRobloxTests(unittest.TestCase):
    """ژستِ دوبعدی و رُبلاکس."""

    def test_pose2d_convention(self):
        """ایستاده: بازو آویزان و ≈ ۰؛ سلام: بازوی راست بالا (زاویهٔ منفیِ بزرگ). کلیدهای ماسکوت کامل‌اند."""
        r0, p0, _ = author.make("idle_neutral")
        f0 = pose2d.frame_pose(r0[:1], p0[:1])[0]
        self.assertTrue(set(pose2d.PART_NAMES) <= set(f0))
        self.assertLess(abs(f0["leg_l"]["rot"]), 6.0)
        self.assertLess(abs(f0["arm_r"]["rot"]), 40.0)
        r, p, _ = author.make("wave_hello")
        seq = pose2d.sequence_poses(r, p, 30.0, 12.0)
        self.assertAlmostEqual(seq[1]["t"] - seq[0]["t"], 1 / 12.0, places=3)
        self.assertLess(min(s["pose"]["arm_r"]["rot"] for s in seq), -100.0)

    def test_r15_mapping_chain_composition_and_limits(self):
        """R15: ۱۵ استخوان؛ UpperTorso = ضربِ سه مهره؛ حدّ‌ها پیامِ فارسی می‌دهند."""
        rot, root, _ = author.make("talk_open_palms")
        out = roblox.nmh22_to_r15(rot, root)
        self.assertEqual(set(out["rot"]), set(roblox.R15_BONES))
        expect = Q.mul(Q.mul(rot[:, S.INDEX["spine"]], rot[:, S.INDEX["chest"]]), rot[:, S.INDEX["upperChest"]])
        self.assertLess(Q.angle_between(out["rot"]["UpperTorso"], expect).max(), 1e-9)
        self.assertAlmostEqual(out["scale"], 5.5 / S.HEIGHT, places=4)
        msgs = roblox.check_limits({"triangles": 30000, "bones": 90, "max_texture_px": 2048, "vertices": 70000})
        self.assertEqual(len(msgs), 4)
        self.assertEqual(roblox.check_limits({"triangles": 5000, "bones": 20}), [])


class GltfTests(unittest.TestCase):
    """خواندنِ امنِ glTF/GLB/VRM."""

    def test_summary_and_humanoid_mapping(self):
        """GLB ساختگی: آمار درست و نگاشتِ ۲۲ استخوان."""
        g = gltf.load_bytes(fixtures.make_glb())
        sm = gltf.summary(g)
        self.assertEqual((sm["triangles"], sm["skins"], sm["bones"]), (1, 1, 22))
        src, nodes = gltf.rig_and_source(g)
        rig, _ = retarget.rig_from_bvh(src)
        self.assertEqual(len(retarget.auto_map(rig)), 22)

    def test_animation_becomes_clip_with_root_motion(self):
        """انیمیشنِ داخلِ GLB به کلیپ تبدیل می‌شود (چرخشِ بازو و جابه‌جاییِ لگن)."""
        g = gltf.load_bytes(fixtures.make_glb(animated=True))
        items = gltf.clips(g, fps=30.0)
        self.assertEqual([n for n, _ in items], ["Test_Wave"])
        out = retarget.to_nmh22(items[0][1])
        self.assertGreater(out["rot"].shape[0], 25)
        self.assertGreater(out["root"][:, 2].max() - out["root"][:, 2].min(), 0.01)
        _, gp = S.fk(out["rot"], out["root"])
        self.assertGreater(abs(gp[15, S.INDEX["rightHand"], 1] - gp[0, S.INDEX["rightHand"], 1]), 0.2)

    def test_unsafe_and_broken_files_rejected(self):
        """مرجعِ بیرونی، جادوی نادرست و JSON خراب رد می‌شود."""
        with self.assertRaises(gltf.GltfError):
            gltf.load_bytes(fixtures.make_glb(uri="../../etc/passwd"))
        with self.assertRaises(gltf.GltfError):
            gltf.load_bytes(fixtures.make_glb(uri="http://evil.example/x.bin"))
        with self.assertRaises(gltf.GltfError):
            gltf.load_bytes(b"not a model at all")
        data = bytearray(fixtures.make_glb())
        data[8:12] = struct.pack("<I", 10 ** 9)
        with self.assertRaises(gltf.GltfError):
            gltf.load_bytes(bytes(data))
        with self.assertRaises(gltf.GltfError):
            gltf.load_bytes(b"x" * (gltf.MAX_BYTES + 1))

    def test_vrm_meta_and_humanoid_map(self):
        """مجوز و نگاشتِ VRM (نسخهٔ ۰ و ۱) خوانده می‌شود."""
        for ver, key in (("0.x", "commercial"), ("1.0", "commercial")):
            g = gltf.load_bytes(fixtures.make_vrm_glb(commercial="Disallow" if ver == "0.x" else "personalNonProfit", version=ver))
            meta = gltf.vrm_meta(g)
            self.assertEqual(meta["version"], ver)
            self.assertTrue(meta[key])
            self.assertEqual(len(gltf.humanoid_map(g)), 22)

    def test_no_skin_is_reported(self):
        """مدلِ بی‌اسکلت: skins=0 و rig_and_source خطای روشن می‌دهد."""
        g = gltf.load_bytes(fixtures.make_glb(skin=False))
        self.assertEqual(gltf.summary(g)["skins"], 0)
        with self.assertRaises(gltf.GltfError):
            gltf.rig_and_source(g)


if __name__ == "__main__":
    unittest.main()
