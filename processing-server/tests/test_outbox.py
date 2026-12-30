"""agent 2.11: a finished result is never lost to a bad line - outbox, resumable chunks, connectivity state, log spool."""
import json
import os
import shutil
import sys
import tempfile
import time
import unittest
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import outbox as ob  # noqa: E402


class SiteError(Exception):
    """استثناءِ «SiteError»"""
    pass


class JobLost(Exception):
    """استثناءِ «JobLost»"""
    pass


class FakeAgent:
    """کلاسِ «FakeAgent»

    متدها: log, warn.
    """
    SiteError = SiteError
    JobLost = JobLost

    def __init__(self):
        """سازنده: مقداردهیِ اولیهٔ شیء"""
        self.logs, self.warnings = [], []

    def log(self, m, level="INFO"):
        """تابعِ کمکیِ آزمون: لاگ (متدِ «log»)"""
        self.logs.append(m)

    def warn(self, m):
        """تابعِ کمکیِ آزمون: تابعِ «warn»"""
        self.warnings.append(m)


class FakeSite:
    """The site as a flaky line sees it. `down` = how many of the next calls fail with 'site unreachable'; `lost` = a 403 for
    this job; `refuse` = HTTP 4xx; `drop_after_chunks` = break the line after N accepted chunks."""

    def __init__(self):
        """سازنده: مقداردهیِ اولیهٔ شیء"""
        self.down = 0
        self.lost = False
        self.refuse = None
        self.server_error = False
        self.uploaded = {}
        self.finished = []
        self.parts = {}
        self.chunk_calls = 0
        self.drop_after_chunks = None
        self.accepted_chunks = 0
        self.upload_calls = 0

    def _maybe_fail(self):
        """تابعِ کمکیِ آزمون: در صورتِ نیاز «fail»"""
        if self.down > 0:
            self.down -= 1
            raise SiteError("site unreachable (http://x): <urlopen error [WinError 10060] timed out>")
        if self.lost:
            raise JobLost("the site gave this job to another attempt")
        if self.refuse:
            raise SiteError("POST x -> HTTP %d no" % self.refuse)
        if self.server_error:
            raise SiteError("POST x -> HTTP 502 bad gateway")

    def upload(self, path, files, timeout=1800, attempts=8, sleep=None):
        """تابعِ کمکیِ آزمون: آپلود (متدِ «upload»)"""
        self.upload_calls += 1
        self._maybe_fail()
        for k, (name, data) in files.items():
            self.uploaded[name] = data
        return {"ok": True}

    def post(self, path, data=None, timeout=60):
        """تابعِ کمکیِ آزمون: ارسال (متدِ «post»)"""
        self._maybe_fail()
        self.finished.append((path, data))
        return {"ok": True}

    def get_json(self, path, timeout=30):
        """تابعِ کمکیِ آزمون: دریافتِ «json»"""
        self._maybe_fail()
        name = urllib.parse.unquote(path.rstrip("/").rsplit("/", 1)[1])
        return {"size": len(self.parts.get(name, b""))}

    def _req(self, method, path, data=None, headers=None, timeout=60, raw=False):
        """تابعِ کمکیِ آزمون: تابعِ «req»"""
        assert method == "PUT"
        self._maybe_fail()
        self.chunk_calls += 1
        base, qs = path.split("?", 1)
        q = dict(urllib.parse.parse_qsl(qs))
        name = urllib.parse.unquote(base.rstrip("/").rsplit("/", 1)[1])
        have = self.parts.get(name, b"")
        if int(q["offset"]) != len(have):
            raise SiteError("PUT x -> HTTP 409 {\"size\": %d}" % len(have))
        self.parts[name] = have + data
        self.accepted_chunks += 1
        if len(self.parts[name]) == int(q["total"]):
            self.uploaded[name] = self.parts.pop(name)
            return {"size": int(q["total"]), "complete": True}
        if self.drop_after_chunks is not None and self.accepted_chunks >= self.drop_after_chunks:
            self.drop_after_chunks = None
            self.down = 1
        return {"size": len(self.parts[name]), "complete": False}


class OutboxTests(unittest.TestCase):
    """مجموعه آزمون‌های «OutboxTests» (12 تست)"""
    def setUp(self):
        """آماده‌سازیِ دادهٔ آزمون پیش از هر تست"""
        self.tmp = tempfile.mkdtemp()
        self.agent = FakeAgent()
        self.box = ob.Outbox(os.path.join(self.tmp, "outbox"), self.agent)
        self.site = FakeSite()
        self.old = (ob.SMALL_FILE, ob.CHUNK)
        self.box.sleep = lambda s: None

    def tearDown(self):
        """پاک‌سازی پس از هر تست"""
        ob.SMALL_FILE, ob.CHUNK = self.old
        shutil.rmtree(self.tmp, ignore_errors=True)

    def make_outputs(self, **files):
        """تابعِ کمکیِ آزمون: ساختنِ «outputs»"""
        d = os.path.join(self.tmp, "job-outputs")
        shutil.rmtree(d, ignore_errors=True)
        os.makedirs(d)
        for name, data in files.items():
            with open(os.path.join(d, name), "wb") as fh:
                fh.write(data)
        return d

    def test_a_result_is_delivered_and_the_entry_is_removed(self):
        """آزمون: «a result is delivered and the entry is removed»"""
        self.box.stash("u1", "comfy.graph", True, "", {"device": "cuda"}, self.make_outputs(**{"a.png": b"PNG", "b.json": b"{}"}))
        self.assertEqual(self.box.count(), 1)
        self.assertEqual(self.box.deliver(self.site, "u1"), "done")
        self.assertEqual(self.site.uploaded, {"a.png": b"PNG", "b.json": b"{}"})
        path, body = self.site.finished[0]
        self.assertTrue(path.endswith("/jobs/u1/finish/"))
        self.assertEqual(body["ok"], True)
        self.assertEqual(body["meta"], {"device": "cuda"})
        self.assertEqual(self.box.count(), 0)

    def test_a_dead_line_keeps_the_result_and_it_arrives_later(self):
        """آزمون: «a dead line keeps the result and it arrives later»"""
        self.box.stash("u2", "voice.tts", True, "", {"x": 1}, self.make_outputs(**{"speech.wav": b"RIFF"}))
        self.site.down = 3
        self.assertEqual(self.box.deliver(self.site, "u2"), "retry")
        self.assertEqual(self.box.count(), 1)                       # still here, not lost
        self.assertEqual(self.box.deliver(self.site, "u2"), "retry")
        self.assertEqual(self.box.deliver(self.site, "u2"), "retry")
        self.assertEqual(self.box.deliver(self.site, "u2"), "done")
        self.assertEqual(self.site.uploaded["speech.wav"], b"RIFF")
        self.assertEqual(self.box.count(), 0)

    def test_what_already_reached_the_site_is_not_sent_again(self):
        """آزمون: «what already reached the site is not sent again»"""
        ob.SMALL_FILE = 1000
        outs = self.make_outputs(**{"a.bin": b"A" * 10, "b.bin": b"B" * 10, "c.bin": b"C" * 10, "d.bin": b"D" * 10, "e.bin": b"E" * 10})
        self.box.stash("u3", "x", True, "", {}, outs)
        calls = {"n": 0}
        real = self.site.upload

        def upload(path, files, timeout=1800, attempts=8, sleep=None):
            """تابعِ کمکیِ آزمون: آپلود (متدِ «upload»)"""
            calls["n"] += 1
            if calls["n"] == 2:                                       # the second batch (e.bin) hits a dead line
                raise SiteError("site unreachable")
            return real(path, files, timeout, attempts, sleep)
        self.site.upload = upload
        self.assertEqual(self.box.deliver(self.site, "u3"), "retry")
        self.assertEqual(sorted(self.site.uploaded), ["a.bin", "b.bin", "c.bin", "d.bin"])
        manifest = json.load(open(os.path.join(self.box.entry_dir("u3"), "manifest.json")))
        self.assertEqual(manifest["uploaded"], ["a.bin", "b.bin", "c.bin", "d.bin"])
        self.assertEqual(self.box.deliver(self.site, "u3"), "done")
        self.assertEqual((calls["n"], self.site.chunk_calls), (2, 1))   # only e.bin went again, now in pieces
        self.assertEqual(len(self.site.uploaded), 5)

    def test_a_big_file_resumes_from_where_the_site_has_it(self):
        """آزمون: «a big file resumes from where the site has it»"""
        ob.SMALL_FILE, ob.CHUNK = 10, 8
        self.box.pace = ob.Pace()
        data = bytes(range(60))
        self.box.stash("u4", "edit.render", True, "", {}, self.make_outputs(**{"big.mp4": data}))
        self.site.drop_after_chunks = 3                               # the line breaks after 24 bytes arrived
        self.assertEqual(self.box.deliver(self.site, "u4"), "retry")
        self.assertEqual(len(self.site.parts["big.mp4"]), 24)
        calls_before = self.site.chunk_calls
        self.assertEqual(self.box.deliver(self.site, "u4"), "done")
        self.assertEqual(self.site.uploaded["big.mp4"], data)
        self.assertEqual(self.site.chunk_calls - calls_before, 5)    # only the missing 36 bytes: 5 chunks of 8 (the last is 4)
        self.assertEqual(self.site.finished[-1][1]["ok"], True)

    def test_a_line_that_breaks_every_big_piece_still_delivers(self):
        """آزمون: خطی که هیچ درخواستِ بزرگ‌تر از ۷۰ کیلوبایت از آن رد نمی‌شود صدای ۳۰۰ کیلوبایتی را در دورِ دوم می‌رساند، بی فرستادنِ
        دوبارهٔ تکه‌ای که رسیده؛ خطِ سالم بعد از آن دوباره یک‌جا می‌فرستد (۱۴۰۵/۱۰/۰۹)."""
        data, naps, real, up = os.urandom(300_000), [], self.site._req, self.site.upload
        self.box.sleep = naps.append

        def weak(method, path, body=None, headers=None, timeout=60, raw=False):
            """خطی که هر بدنهٔ بزرگ‌تر از ۷۰ کیلوبایت را می‌بُرد."""
            self.assertLess(timeout, 95, "a dead line is noticed soon")
            if len(body) > 70_000:
                raise SiteError("site unreachable (http://x): [WinError 10054] reset")
            return real(method, path, body, headers, timeout, raw)
        self.site._req = weak

        def refuse(path, files, timeout=1800, attempts=8, sleep=None):
            """فرستادنِ یک‌جا همیشه قطع می‌شود."""
            self.site.upload_calls += 1
            raise SiteError("site unreachable (http://x): [WinError 10054] reset")
        self.site.upload = refuse
        self.box.stash("w1", "voice.tts", True, "", {}, self.make_outputs(**{"say.wav": data}))
        self.assertEqual(self.box.deliver(self.site, "w1"), "retry")
        self.assertEqual(self.box.deliver(self.site, "w1"), "done")
        self.assertEqual(self.site.uploaded["say.wav"], data)
        self.assertEqual((self.site.upload_calls, self.site.accepted_chunks), (1, 5))
        self.assertTrue(self.box.pace.weak and naps)
        self.site._req, self.site.upload = real, up
        self.box.stash("w2", "edit.render", True, "", {}, self.make_outputs(**{"film.mp4": os.urandom(9 << 20)}))
        self.assertEqual(self.box.deliver(self.site, "w2"), "done")
        self.assertFalse(self.box.pace.weak)

    def test_a_lost_answer_of_the_last_piece_is_not_sent_again(self):
        """آزمون: همهٔ فایل رسیده و فقط جوابِ آخر گم شده ⇒ چیزی دوباره نمی‌رود."""
        self.box.stash("w3", "x", True, "", {}, self.make_outputs(**{"a.bin": b"12345"}))
        self.site.get_json = lambda path, timeout=30: {"size": 0, "complete": True, "final_size": 5}
        self.box.pace.bad()
        self.assertEqual(self.box.deliver(self.site, "w3"), "done")
        self.assertEqual((self.site.chunk_calls, self.site.upload_calls), (0, 0))

    def picture(self, name="shot.png", size=700):
        """عکسِ رنگیِ شبیهِ خروجیِ مدل (با دانهٔ ریز، پس PNG ِ آن بزرگ است). خروجی: پوشهٔ نتیجه، بایت‌های عکس."""
        from PIL import Image

        d = os.path.join(self.tmp, "job-outputs")
        shutil.rmtree(d, ignore_errors=True)
        os.makedirs(d)
        im = Image.effect_mandelbrot((size, size), (-2, -1.5, 1, 1.5), 60).convert("RGB")
        im = Image.blend(im, Image.effect_noise((size, size), 30).convert("RGB"), 0.25)
        im.save(os.path.join(d, name))
        with open(os.path.join(d, name), "rb") as fh:
            return d, fh.read()

    def test_a_picture_travels_small_over_a_slow_line_and_whole_over_a_healthy_one(self):
        """آزمون: روی خطِ کند عکس به‌صورتِ WebP می‌رود (سایت دوباره PNG می‌کندش) و نسخه‌اش با چکیدهٔ سایت این‌جا می‌ماند؛ خطِ سالم و سایتِ قدیمی ⇒ خودِ PNG."""
        asked, real = [], self.site._req

        def put(method, path, data=None, headers=None, timeout=60, raw=False):
            """سایتی که بستهٔ کوچک را می‌شناسد."""
            asked.append(dict(urllib.parse.parse_qsl(path.split("?", 1)[1])))
            r = real(method, path, data, headers, timeout, raw)
            return dict(r, sha256="ab" * 32) if r.get("complete") and asked[-1].get("pack") else r
        self.site._req = put
        self.site.get_json = lambda path, timeout=30: {"size": len(self.site.parts.get("shot.png", b"")), "packs": ["webp"]}
        self.box.pace.good(100_000, 6.0)                              # 16 KB/s
        self.assertTrue(self.box.pace.slow and not self.box.pace.weak)
        d, png = self.picture()
        self.box.stash("p1", "comfy.graph", True, "", {}, d)
        self.assertEqual(self.box.deliver(self.site, "p1"), "done")
        self.assertEqual(self.site.uploaded["shot.png"][8:12], b"WEBP")
        self.assertLess(len(self.site.uploaded["shot.png"]), 0.6 * len(png))
        self.assertEqual({a["pack"] for a in asked}, {"webp"})
        back = os.path.join(self.tmp, "again.png")
        self.assertTrue(self.box.known.take("ab" * 32, back), "the site knows this picture by its own checksum")
        with open(back, "rb") as fh:
            self.assertEqual(fh.read(), png)

        self.site.get_json = lambda path, timeout=30: {"size": 0}     # a site older than 4.65
        d, png = self.picture()
        self.box.stash("p2", "comfy.graph", True, "", {}, d)
        self.assertEqual(self.box.deliver(self.site, "p2"), "done")
        self.assertEqual(self.site.uploaded["shot.png"], png)
        self.site._req, self.box.pace = real, ob.Pace()               # a healthy line: one request with the picture itself
        d, png = self.picture()
        self.box.stash("p3", "comfy.graph", True, "", {}, d)
        n = self.site.upload_calls
        self.assertEqual(self.box.deliver(self.site, "p3"), "done")
        self.assertEqual((self.site.uploaded["shot.png"], self.site.upload_calls), (png, n + 1))
        self.assertTrue(self.box.known.take(ob.hashlib.sha256(png).hexdigest(), back))

    def test_masks_depth_and_small_pictures_are_never_packed(self):
        """آزمون: نقاب و نقشهٔ عمق (که عددِ هر نقطه‌اش معنی دارد)، عکسِ کوچک و فایلِ خراب بسته‌بندی نمی‌شوند."""
        from PIL import Image

        d, _ = self.picture("a.png")
        a, out = os.path.join(d, "a.png"), os.path.join(self.tmp, "x.webp")
        for mode in ("L", "I;16"):
            Image.frombytes(mode, (700, 700), os.urandom(700 * 700 * (2 if mode != "L" else 1))).save(a)
            self.assertIsNone(ob.packing.pack(a, out), mode)
        Image.new("RGB", (64, 64)).save(a)
        self.assertIsNone(ob.packing.pack(a, out))
        with open(a, "wb") as fh:
            fh.write(os.urandom(300_000))
        self.assertIsNone(ob.packing.pack(a, out))
        with self.assertRaises(ValueError):
            ob.packing.unpack(a, out)
        self.assertFalse([n for n in os.listdir(self.tmp) if n.startswith("x.webp")])

    def test_the_kept_files_stay_under_their_limit(self):
        """آزمون: انبارِ فایل‌های آشنا از سقفش که گذشت کهنه‌ترها را پاک می‌کند."""
        k = ob.packing.Known(os.path.join(self.tmp, "known"), limit=2500)
        shas = []
        for i in range(4):
            p = os.path.join(self.tmp, "f%d" % i)
            with open(p, "wb") as fh:
                fh.write(bytes([i]) * 1000)
            k.keep(p)
            shas.append(ob.packing.digest(p))
            os.utime(os.path.join(k.root, shas[-1]), (time.time() - 100 + i,) * 2) if i < 3 and os.path.exists(os.path.join(k.root, shas[-1])) else None
        self.assertEqual([k.take(s, os.path.join(self.tmp, "o")) for s in shas], [False, False, True, True])
        self.assertEqual(k.short().split(","), [shas[3][:12], shas[2][:12]])
        self.assertFalse(k.take("../x", os.path.join(self.tmp, "o")) or k.take(None, os.path.join(self.tmp, "o")))

    def test_a_409_makes_it_continue_from_the_sites_size(self):
        """آزمون: «a 409 makes it continue from the sites size»"""
        ob.SMALL_FILE, ob.CHUNK = 10, 8
        self.box.pace = ob.Pace()
        data = bytes(range(40))
        self.box.stash("u5", "x", True, "", {}, self.make_outputs(**{"f.bin": data}))
        self.site.parts["f.bin"] = data[:16]                          # an earlier try left 16 bytes there
        self.assertEqual(self.box.deliver(self.site, "u5"), "done")
        self.assertEqual(self.site.uploaded["f.bin"], data)

    def test_a_job_that_belongs_to_somebody_else_is_dropped_not_retried_forever(self):
        """آزمون: «a job that belongs to somebody else is dropped not retried forever»"""
        self.box.stash("u6", "x", True, "", {}, self.make_outputs(**{"a": b"1"}))
        self.site.lost = True
        self.assertEqual(self.box.deliver(self.site, "u6"), "dropped")
        self.assertEqual(self.box.count(), 0)
        self.assertTrue(any("another attempt" in w for w in self.agent.warnings))

    def test_a_refusal_is_dropped_but_a_server_error_is_retried(self):
        """آزمون: «a refusal is dropped but a server error is retried»"""
        self.box.stash("u7", "x", False, "boom", {}, None)
        self.site.refuse = 400
        self.assertEqual(self.box.deliver(self.site, "u7"), "dropped")
        self.box.stash("u8", "x", False, "boom", {}, None)
        self.site.refuse, self.site.server_error = None, True
        self.assertEqual(self.box.deliver(self.site, "u8"), "retry")
        self.assertEqual(self.box.count(), 1)

    def test_a_failure_report_is_delivered_too(self):
        """آزمون: «a failure report is delivered too»"""
        self.box.stash("u9", "ollama.generate", False, "RuntimeError: x", {"retryable": False}, None)
        self.assertEqual(self.box.deliver(self.site, "u9"), "done")
        body = self.site.finished[0][1]
        self.assertEqual((body["ok"], body["error"], body["meta"]), (False, "RuntimeError: x", {"retryable": False}))

    def test_an_entry_older_than_three_days_is_dropped(self):
        """آزمون: «an entry older than three days is dropped»"""
        self.box.stash("old", "x", True, "", {}, self.make_outputs(**{"a": b"1"}))
        m = os.path.join(self.box.entry_dir("old"), "manifest.json")
        d = json.load(open(m))
        d["created"] = time.time() - 4 * 86400
        json.dump(d, open(m, "w"))
        self.assertEqual(self.box.deliver(self.site, "old"), "dropped")

    def test_a_silent_line_is_given_up_after_a_time_that_fits_the_file(self):
        """۱۴۰۵/۱۰/۰۶: وای‌فای پس از ارسالِ یک عکسِ ۳۵۵ کیلوبایتی بی‌صدا قطع شد و عامل با مهلتِ ۳۰ دقیقه‌ای منتظرِ جوابی ماند که نمی‌آمد."""
        self.assertLess(ob.send_timeout(355_000), 90)
        self.assertGreater(ob.send_timeout(16 << 20), 300)                 # خطِ کند ولی سالم فرصت دارد
        asked, real = [], self.site.upload

        def upload(path, files, timeout=1800, attempts=8, sleep=None):
            asked.append(timeout)
            return real(path, files, timeout, attempts, sleep)
        self.site.upload = upload
        self.box.stash("u1", "x", True, "", {}, self.make_outputs(**{"a": b"1"}))
        self.assertEqual(self.box.deliver(self.site, "u1"), "done")
        self.assertTrue(asked and max(asked) < 90, asked)

    def test_a_result_another_thread_is_sending_does_not_slow_the_others(self):
        self.box.stash("a1", "x", True, "", {}, self.make_outputs(**{"a": b"1"}))
        self.box.stash("b2", "x", True, "", {}, self.make_outputs(**{"a": b"1"}))
        self.box.busy.add("a1")
        self.assertEqual(self.box.deliver(self.site, "a1"), "busy")
        self.assertEqual(self.box.flush(self.site), (1, 1))                     # b2 رفت و a1 پیشِ نخِ خودش است
        fl = ob.Flusher(self.box, self.site)
        self.assertEqual([fl.once(), fl.once(), fl.step], [ob.FLUSH_WAITS[0]] * 2 + [0])

    def test_flush_stops_at_the_first_dead_line_and_delivers_the_rest_later(self):
        """آزمون: «flush stops at the first dead line and delivers the rest later»"""
        for i in range(3):
            self.box.stash("f%d" % i, "x", True, "", {}, self.make_outputs(**{"a%d" % i: b"1"}))
        self.site.down = 1
        done, left = self.box.flush(self.site)
        self.assertEqual((done, left), (0, 3))
        done, left = self.box.flush(self.site)
        self.assertEqual((done, left), (3, 0))

    def test_a_made_result_is_known_here_and_the_small_one_goes_first(self):
        """آزمون: نتیجهٔ ساخته‌شده شناخته می‌شود (دوباره ساخته نشود) و نتیجهٔ کوچک پشتِ فیلمِ بزرگ نمی‌ماند"""
        for uid, size in (("a-film", 900_000), ("b-text", 40)):
            out = os.path.join(self.tmp, uid)
            os.makedirs(out)
            with open(os.path.join(out, "x.bin"), "wb") as f:
                f.write(b"x" * size)
            self.box.stash(uid, "k", True, "", {}, out)
        self.box.stash("c-failed", "k", False, "boom", {})
        self.assertTrue(self.box.has("a-film") and self.box.has("b-text"))
        self.assertFalse(self.box.has("c-failed") or self.box.has("never") or self.box.has(""))
        order = []
        self.box.deliver = lambda site, uid, say=None: order.append(uid) or "done"
        self.box.flush(self.site)
        self.assertEqual(order, ["c-failed", "b-text", "a-film"])

    def test_the_flusher_backs_off_and_then_empties_the_outbox(self):
        """آزمون: «the flusher backs off and then empties the outbox»"""
        self.box.stash("g1", "x", True, "", {}, self.make_outputs(**{"a": b"1"}))
        fl = ob.Flusher(self.box, self.site)
        self.site.down = 2
        waits = []
        for _ in range(2):
            waits.append(fl.once())
        self.assertEqual(waits, [30, 60])
        self.assertGreater(waits[1], waits[0])
        fl.once()
        self.assertEqual(self.box.count(), 0)
        self.assertEqual(fl.step, 0)

    def test_the_flusher_ships_spooled_log_lines_when_the_line_is_back(self):
        """آزمون: «the flusher ships spooled log lines when the line is back»"""
        spool = ob.LogSpool(os.path.join(self.tmp, "unsent.jsonl"))
        spool.add([{"level": "ERROR", "message": "a"}, {"level": "WARNING", "message": "b"}])
        sent = []
        fl = ob.Flusher(self.box, self.site, spool=spool, ship_logs=lambda lines: sent.extend(lines))
        fl.once()
        self.assertEqual([x["message"] for x in sent], ["a", "b"])
        self.assertEqual(spool.read_all(), [])


class ConnectivityTests(unittest.TestCase):
    """مجموعه آزمون‌های «ConnectivityTests» (2 تست)"""
    def test_one_message_when_it_drops_a_reminder_each_minute_and_the_downtime_when_back(self):
        """آزمون: «one message when it drops a reminder each minute and the downtime when back»"""
        now = [1000.0]
        c = ob.Connectivity(now=lambda: now[0], rnd=lambda: 0.5)
        wait, msg = c.fail("WinError 10060")
        self.assertTrue(msg and "unreachable" in msg and "WinError 10060" in msg)
        self.assertEqual(wait, 5.0)
        self.assertTrue(c.offline)
        silent = 0
        for _ in range(5):
            now[0] += 10
            wait, msg = c.fail("WinError 10060")
            silent += msg is None
        self.assertGreaterEqual(silent, 4)                              # no message flood
        self.assertEqual(wait, 60.0)                                    # 5 -> 10 -> 20 -> 40 -> 60 (cap)
        now[0] += 30
        _w, msg = c.fail("again")
        self.assertIn("still unreachable", msg)
        now[0] += 100
        self.assertAlmostEqual(c.ok(), now[0] - 1000.0)
        self.assertFalse(c.offline)
        self.assertIsNone(c.ok())
        wait, msg = c.fail("new drop")
        self.assertEqual(wait, 5.0)
        self.assertTrue(msg)

    def test_waits_have_jitter(self):
        """آزمون: «waits have jitter»"""
        a = ob.Connectivity(rnd=lambda: 0.0).fail("x")[0]
        b = ob.Connectivity(rnd=lambda: 1.0).fail("x")[0]
        self.assertLess(a, b)


class LogSpoolTests(unittest.TestCase):
    """مجموعه آزمون‌های «LogSpoolTests» (3 تست)"""
    def setUp(self):
        """آماده‌سازیِ دادهٔ آزمون پیش از هر تست"""
        self.tmp = tempfile.mkdtemp()
        self.spool = ob.LogSpool(os.path.join(self.tmp, "logs", "unsent.jsonl"), max_lines=5)

    def tearDown(self):
        """پاک‌سازی پس از هر تست"""
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_lines_survive_and_the_spool_is_capped(self):
        """آزمون: «lines survive and the spool is capped»"""
        self.spool.add([{"message": str(i)} for i in range(8)])
        self.assertEqual([x["message"] for x in self.spool.read_all()], ["3", "4", "5", "6", "7"])

    def test_drain_sends_in_batches_and_clears(self):
        """آزمون: «drain sends in batches and clears»"""
        self.spool.add([{"message": str(i)} for i in range(5)])
        batches = []
        self.assertEqual(self.spool.drain(batches.append, batch=2), 5)
        self.assertEqual([len(b) for b in batches], [2, 2, 1])
        self.assertEqual(self.spool.read_all(), [])

    def test_a_failing_drain_keeps_everything(self):
        """آزمون: «a failing drain keeps everything»"""
        self.spool.add([{"message": "a"}])

        def boom(lines):
            """تابعِ کمکیِ آزمون: تابعِ «boom»"""
            raise OSError("down")
        with self.assertRaises(OSError):
            self.spool.drain(boom)
        self.assertEqual(len(self.spool.read_all()), 1)


if __name__ == "__main__":
    unittest.main()
