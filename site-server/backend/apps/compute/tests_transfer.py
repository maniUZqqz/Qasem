"""Large-file transfer for node jobs (transfer.py): ranged downloads of a job's registered files, resumable chunked upload of the
result - offsets, checksums, who may touch what."""
# ── نقشهٔ فایل (خودکار؛ با تغییرِ ساختار به‌روز کنید) ──
# کلاس‌های آزمون: TransferTests
# وابسته به: compute.models، compute.services، compute.transfer
import hashlib
import tempfile
from pathlib import Path
from unittest import mock

from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from . import services as SV
from . import transfer
from .models import ComputeJob, ComputeNode

TMP = tempfile.mkdtemp(prefix="nm-transfer-test-")


@override_settings(NM_DATA_DIR=Path(TMP), IS_TEST=True)
class TransferTests(TestCase):
    """گروهِ آزمون‌های «انتقال» — 7 آزمون."""
    def setUp(self):
        """آماده‌سازیِ هر آزمون (دادهٔ نمونه، کلاینت API، تنظیمات)."""
        # جای خالیِ دیسکِ سایت را فرضِ سالم می‌گیریم؛ آزمونِ سقف/دیسکِ پر در tests_retention.UploadGuardTests است
        patcher = mock.patch.object(transfer, "free_bytes", return_value=50 << 30)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.node = ComputeNode.objects.create(name="gpu-t", token="t-tok", capabilities={"ffmpeg": True, "edit": {"render": True}}, last_seen=timezone.now())
        self.other = ComputeNode.objects.create(name="gpu-o", token="o-tok", capabilities={"ffmpeg": True}, last_seen=timezone.now())
        self.job = SV.enqueue("edit.render", {"graph": "x"}, dedupe=False)
        self.assertEqual(self.job.required_capability, "ffmpeg", "the edit.* kinds are routed by the ffmpeg capability")
        self.src = Path(TMP) / "big.bin"
        self.data = bytes(range(256)) * 4096          # 1 MiB
        self.src.write_bytes(self.data)
        transfer.register_assets(self.job, {"f0": {"path": str(self.src), "size": len(self.data), "sha256": hashlib.sha256(self.data).hexdigest(), "name": "big.bin"}})
        claimed = SV.claim(self.node)
        self.assertEqual(claimed.pk, self.job.pk)
        self.c = APIClient()
        self.base = f"/api/v1/compute/jobs/{self.job.uid}"

    def get(self, path, token="t-tok", **extra):
        """درخواستِ GET با توکنِ گره.
        ورودی: path، token = «t-tok»، **extra؛ خروجی: نتیجهٔ get.
        """
        return self.c.get(self.base + path, HTTP_AUTHORIZATION=f"Node {token}", **extra)

    def put(self, path, body, token="t-tok"):
        """درخواستِ PUT با توکنِ گره.
        ورودی: path، body، token = «t-tok»؛ خروجی: نتیجهٔ generic.
        """
        return self.c.generic("PUT", self.base + path, body, content_type="application/octet-stream", HTTP_AUTHORIZATION=f"Node {token}")

    def body(self, r):
        """بدنهٔ پاسخِ استریمی را به بایت می‌رساند.
        ورودی: r؛ خروجی: نتیجهٔ join.
        """
        return b"".join(r.streaming_content)

    # ------------------------------------------------------------ download
    def test_whole_file_and_ranges_come_back_exactly(self):
        """آزمون: کلِ فایل و بازه‌ها دقیقاً برمی‌گردند."""
        r = self.get("/files/f0/")
        self.assertEqual((r.status_code, r["Accept-Ranges"], r["X-NM-SHA256"]), (200, "bytes", hashlib.sha256(self.data).hexdigest()))
        self.assertEqual(self.body(r), self.data)
        r = self.get("/files/f0/", HTTP_RANGE="bytes=1000-")
        self.assertEqual(r.status_code, 206)
        self.assertEqual(r["Content-Range"], f"bytes 1000-{len(self.data) - 1}/{len(self.data)}")
        self.assertEqual(self.body(r), self.data[1000:])
        r = self.get("/files/f0/", HTTP_RANGE="bytes=10-19")
        self.assertEqual((self.body(r), r["Content-Length"]), (self.data[10:20], "10"))
        r = self.get("/files/f0/", HTTP_RANGE="bytes=-5")
        self.assertEqual(self.body(r), self.data[-5:])
        self.assertEqual(self.get("/files/f0/", HTTP_RANGE=f"bytes={len(self.data)}-").status_code, 416)
        self.assertEqual(self.get("/files/f0/", HTTP_RANGE="bytes=oops").status_code, 416)
        self.assertEqual(self.get("/files/nope/").status_code, 404)

    def test_only_the_node_that_holds_the_job_may_read_or_write(self):
        """آزمون: فقط گره‌ای که کار را دارد می‌تواند بخواند یا بنویسد."""
        self.assertEqual(self.get("/files/f0/", token="o-tok").status_code, 403)
        self.assertEqual(self.put("/chunks/render.mp4/?offset=0&total=3", b"abc", token="o-tok").status_code, 403)
        self.assertEqual(self.get("/files/f0/", token="wrong").status_code, 401)
        self.assertEqual(self.c.get(self.base + "/files/f0/").status_code, 401, "no token, no file")

    def test_the_server_path_never_reaches_the_node(self):
        """آزمون: مسیرِ سرور هرگز به گره نمی‌رسد."""
        payload = SV.package(self.job)
        import zipfile

        with zipfile.ZipFile(payload) as z:
            self.assertNotIn(str(self.src), z.read("payload.json").decode())

    # ------------------------------------------------------------ upload
    def test_a_resumable_upload_in_chunks_with_a_checksum(self):
        """آزمون: آپلودِ ازسرگرفتنی در تکه‌ها با checksum."""
        total, sha = len(self.data), hashlib.sha256(self.data).hexdigest()
        q = lambda off: f"?offset={off}&total={total}&sha256={sha}"  # noqa: E731
        self.assertEqual(self.get("/chunks/render.mp4/").json(), {"size": 0, "complete": False, "final_size": 0, "packs": ["webp"]})
        r = self.put("/chunks/render.mp4/" + q(0), self.data[:300_000])
        self.assertEqual((r.status_code, r.json()), (200, {"size": 300_000, "complete": False}))
        self.assertEqual(self.get("/chunks/render.mp4/").json()["size"], 300_000, "a node that lost its connection asks and continues")
        r = self.put("/chunks/render.mp4/" + q(0 + 100), self.data[100:200])
        self.assertEqual((r.status_code, r.json()["size"]), (409, 300_000), "an out-of-order chunk says where the file really is")
        r = self.put("/chunks/render.mp4/" + q(300_000), self.data[300_000:700_000])
        self.assertEqual(r.json()["size"], 700_000)
        r = self.put("/chunks/render.mp4/" + q(700_000), self.data[700_000:])
        self.assertEqual((r.status_code, r.json()), (200, {"size": total, "complete": True}))
        final = SV.output_path(self.job, "render.mp4")
        self.assertEqual(final.read_bytes(), self.data)
        self.assertFalse(final.with_name("render.mp4.part").exists())
        self.assertTrue(self.get("/chunks/render.mp4/").json()["complete"])

    def test_a_late_copy_of_the_first_piece_wipes_nothing(self):
        """آزمون (۱۴۰۵/۱۰/۱۰): نسخهٔ دیررسیدهٔ تکهٔ اول پیشرفت را پاک نمی‌کند و بعد از پایان هم «کامل است» می‌گیرد؛ شروعِ تازهٔ یک فایلِ دیگر مثلِ قبل از صفر است."""
        total, sha = len(self.data), hashlib.sha256(self.data).hexdigest()
        q = lambda off: f"?offset={off}&total={total}&sha256={sha}"  # noqa: E731
        self.put("/chunks/render.mp4/" + q(0), self.data[:300_000])
        self.put("/chunks/render.mp4/" + q(300_000), self.data[300_000:700_000])
        r = self.put("/chunks/render.mp4/" + q(0), self.data[:300_000])
        self.assertEqual((r.status_code, r.json()["size"]), (409, 700_000))
        r = self.put("/chunks/render.mp4/" + q(300_000), self.data[300_000:700_000])
        self.assertEqual((r.status_code, r.json()["size"]), (409, 700_000), "a piece that was sent twice is written once")
        self.assertTrue(self.put("/chunks/render.mp4/" + q(700_000), self.data[700_000:]).json()["complete"])
        r = self.put("/chunks/render.mp4/" + q(0), self.data[:300_000])
        self.assertEqual((r.status_code, r.json()), (200, {"size": total, "complete": True}))
        self.assertEqual(SV.output_path(self.job, "render.mp4").read_bytes(), self.data)
        new = b"another film " * 9000                       # همین نام، ولی فایلِ دیگری: از صفر
        n = lambda off: f"?offset={off}&total={len(new)}&sha256={hashlib.sha256(new).hexdigest()}"  # noqa: E731
        self.put("/chunks/b.mp4/" + q(0), self.data[:90_000])
        r = self.put("/chunks/b.mp4/" + n(0), new[:50_000])
        self.assertEqual((r.status_code, r.json()), (200, {"size": 50_000, "complete": False}))

    def test_two_copies_at_the_same_moment_are_written_once(self):
        """آزمون: چند نسخهٔ یک تکه که درست با هم می‌رسند فقط یک بار نوشته می‌شوند."""
        from concurrent.futures import ThreadPoolExecutor

        from apps.common import pieces

        part = Path(TMP) / "same.part"
        part.unlink(missing_ok=True)
        with ThreadPoolExecutor(8) as pool:
            for step in range(20):
                got = list(pool.map(lambda _: pieces.add(part, step * 5000, bytes([step]) * 5000)[0], range(8)))
                self.assertEqual(got.count(True), 1)
        self.assertEqual(part.read_bytes(), b"".join(bytes([s]) * 5000 for s in range(20)))
        part.unlink()
        self.assertEqual((pieces.add(part, 100, b"late"), part.exists()), ((False, 0), False))

    def test_a_packed_picture_becomes_a_png_again(self):
        """آزمون: عکسی که برای خطِ تنگ WebP شده در سایت PNG ذخیره می‌شود و چکیدهٔ همان PNG برمی‌گردد؛ بستهٔ خراب یا ناشناخته رد می‌شود."""
        import io

        from PIL import Image

        im = Image.effect_mandelbrot((320, 200), (-2, -1, 1, 1), 50).convert("RGB")
        buf = io.BytesIO()
        im.save(buf, "WEBP", quality=96)
        raw = buf.getvalue()
        q = lambda b, off=0, kind="webp": f"?offset={off}&total={len(b)}&sha256={hashlib.sha256(b).hexdigest()}&pack={kind}"  # noqa: E731
        self.assertEqual(self.put("/chunks/a.png/" + q(raw), raw[:900]).json(), {"size": 900, "complete": False})
        r = self.put("/chunks/a.png/" + q(raw, 900), raw[900:]).json()
        final = SV.output_path(self.job, "a.png")
        self.assertEqual(r, {"size": len(raw), "complete": True, "sha256": hashlib.sha256(final.read_bytes()).hexdigest()})
        with Image.open(final) as back:
            self.assertEqual((back.format, back.mode, back.size), ("PNG", "RGB", (320, 200)))
        self.assertEqual([p.name for p in final.parent.iterdir()], ["a.png"])
        junk = b"not a picture" * 40
        r = self.put("/chunks/b.png/" + q(junk), junk)
        self.assertEqual((r.status_code, r.json()["error"], SV.output_path(self.job, "b.png").exists()), (422, "pack", False))
        self.assertEqual(self.put("/chunks/b.png/" + q(raw, kind="zip"), raw).status_code, 400)

    def test_a_wrong_checksum_throws_the_file_away_and_oversize_is_refused(self):
        """آزمون: checksum ِ غلط فایل را دور می‌اندازد و حجمِ بیش‌ازحد رد می‌شود."""
        total = len(self.data)
        r = self.put(f"/chunks/bad.mp4/?offset=0&total={total}&sha256={'0' * 64}", self.data)
        self.assertEqual((r.status_code, r.json()["error"]), (422, "sha256"))
        self.assertFalse(SV.output_path(self.job, "bad.mp4").exists())
        self.assertEqual(self.get("/chunks/bad.mp4/").json()["size"], 0)
        r = self.put("/chunks/big.mp4/?offset=0&total=10", b"x" * 20)
        self.assertEqual(r.status_code, 400)
        self.assertEqual(self.put("/chunks/x.mp4/?offset=zero&total=1", b"x").status_code, 400)

    def test_a_restart_from_zero_replaces_a_half_file(self):
        """آزمون: شروع از صفر فایلِ نیمه را جایگزین می‌کند."""
        total = 6
        self.put(f"/chunks/r.bin/?offset=0&total={total}", b"abc")
        r = self.put(f"/chunks/r.bin/?offset=0&total={total}", b"abcdef")
        self.assertEqual((r.status_code, r.json()["complete"]), (200, True))
        self.assertEqual(SV.output_path(self.job, "r.bin").read_bytes(), b"abcdef")

    def test_the_finished_job_lists_the_uploaded_file_as_its_output(self):
        """آزمون: کارِ تمام‌شده فایلِ آپلودشده را خروجی فهرست می‌کند."""
        self.put("/chunks/render.mp4/?offset=0&total=3", b"abc")
        node = ComputeNode.objects.get(pk=self.node.pk)
        job = ComputeJob.objects.get(pk=self.job.pk)
        SV.finish(job, node, True, meta={"bytes": 3})
        job.refresh_from_db()
        self.assertEqual(job.state, "COMPLETED")
        self.assertEqual([o["name"] for o in job.outputs()], ["render.mp4"])
