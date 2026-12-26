"""agent 2.11: streamed ollama.generate / ollama.chat against a fake Ollama that streams slowly, loads slowly, stalls or is down."""
import json
import os
import shutil
import socket
import sys
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import ollama_jobs as oj  # noqa: E402


class FakeOllama:
    """Behaviour is set per test: load_delay (silence before the first byte), tokens, token_gap, stall_after (go silent after N
    tokens), status (HTTP error), ps (answer of /api/ps)."""

    def __init__(self, **kw):
        """سازنده: مقداردهیِ اولیهٔ شیء"""
        self.cfg = dict(load_delay=0.0, tokens=["سلام", " دنیا", "!"], token_gap=0.0, stall_after=None, status=200, body="",
                        ps={"models": [{"name": "qwen3:8b", "size": 6000000000, "size_vram": 6000000000}]},
                        tags={"models": [{"name": "qwen3:8b", "size": 5200000000}]}, thinking=None)
        self.cfg.update(kw)
        self.requests = []
        outer = self

        class H(BaseHTTPRequestHandler):
            """کلاسِ «H»

            متدها: log_message, _json, do_GET, do_POST.
            """
            protocol_version = "HTTP/1.1"

            def log_message(self, *a):
                """تابعِ کمکیِ آزمون: لاگِ «message»"""
                pass

            def _json(self, obj):
                """تابعِ کمکیِ آزمون: تابعِ «json»"""
                data = json.dumps(obj).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def do_GET(self):
                """تابعِ کمکیِ آزمون: انجامِ «get»"""
                if self.path == "/api/tags":
                    return self._json(outer.cfg["tags"])
                if self.path == "/api/ps":
                    return self._json(outer.cfg["ps"])
                self.send_error(404)

            def do_POST(self):
                """تابعِ کمکیِ آزمون: انجامِ «post»"""
                n = int(self.headers.get("Content-Length") or 0)
                body = json.loads(self.rfile.read(n) or b"{}")
                outer.requests.append((self.path, body))
                c = outer.cfg
                time.sleep(c["load_delay"])
                if c["status"] != 200:
                    data = c["body"].encode()
                    self.send_response(c["status"])
                    self.send_header("Content-Length", str(len(data)))
                    self.end_headers()
                    self.wfile.write(data)
                    return
                chat = self.path.endswith("/chat")
                self.send_response(200)
                self.send_header("Content-Type", "application/x-ndjson")
                self.send_header("Transfer-Encoding", "chunked")
                self.end_headers()

                def chunk(obj):
                    """تابعِ کمکیِ آزمون: تکه‌کردن (متدِ «chunk»)"""
                    line = (json.dumps(obj, ensure_ascii=False) + "\n").encode()
                    self.wfile.write(b"%x\r\n%s\r\n" % (len(line), line))
                    self.wfile.flush()
                try:
                    for i, tok in enumerate(c["tokens"]):
                        if c["stall_after"] is not None and i >= c["stall_after"]:
                            time.sleep(30)
                            return
                        o = {"model": body.get("model"), "done": False}
                        if chat:
                            o["message"] = {"role": "assistant", "content": tok}
                        else:
                            o["response"] = tok
                        chunk(o)
                        time.sleep(c["token_gap"])
                    final = {"model": body.get("model"), "done": True, "done_reason": "stop", "total_duration": 5, "load_duration": 3000000000,
                             "prompt_eval_count": 7, "eval_count": len(c["tokens"])}
                    final["message" if chat else "response"] = {"role": "assistant", "content": ""} if chat else ""
                    chunk(final)
                    self.wfile.write(b"0\r\n\r\n")
                except (BrokenPipeError, ConnectionResetError):
                    pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.server.daemon_threads = True
        self.url = "http://127.0.0.1:%d" % self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self):
        """تابعِ کمکیِ آزمون: بستن (متدِ «close»)"""
        self.server.shutdown()
        self.server.server_close()


def free_port():
    """تابعِ کمکیِ آزمون: تابعِ «free port»"""
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


class StreamTests(unittest.TestCase):
    """مجموعه آزمون‌های «StreamTests» (9 تست)"""
    def test_a_slowly_streamed_generation_is_folded_into_the_plain_answer(self):
        """آزمون: «a slowly streamed generation is folded into the plain answer»"""
        srv = FakeOllama(token_gap=0.15)
        try:
            lines = []
            objs = oj.stream_request(srv.url, "/api/generate", {"model": "m", "prompt": "hi"}, on_line=lines.append)
            self.assertEqual(srv.requests[0][1]["stream"], True)            # always asks for a stream
            out = oj.fold(objs, False)
            self.assertEqual(out["response"], "سلام دنیا!")
            self.assertTrue(out["done"])
            self.assertEqual(out["eval_count"], 3)
            self.assertEqual(len(lines), 4)
        finally:
            srv.close()

    def test_chat_is_folded_into_one_message(self):
        """آزمون: «chat is folded into one message»"""
        srv = FakeOllama()
        try:
            objs = oj.stream_request(srv.url, "/api/chat", {"model": "m", "messages": [{"role": "user", "content": "x"}]})
            out = oj.fold(objs, True)
            self.assertEqual(out["message"], {"role": "assistant", "content": "سلام دنیا!"})
        finally:
            srv.close()

    def test_a_long_load_before_the_first_byte_is_not_a_failure(self):
        """آزمون: «a long load before the first byte is not a failure»"""
        srv = FakeOllama(load_delay=2.5)                    # the model is being read from disk: nothing for 2.5 s
        try:
            ticks = []
            objs = oj.stream_request(srv.url, "/api/generate", {"model": "m"}, first_byte_s=30, idle_s=5, tick=ticks.append)
            self.assertEqual(oj.fold(objs, False)["response"], "سلام دنیا!")
            self.assertTrue(ticks)                          # the caller was told it is still loading (keeps the lease alive)
        finally:
            srv.close()

    def test_silence_before_the_first_byte_longer_than_the_budget_is_a_read_timeout_not_unreachable(self):
        """آزمون: «silence before the first byte longer than the budget is a read timeout not unreachable»"""
        srv = FakeOllama(load_delay=6)
        try:
            with self.assertRaises(oj.OllamaReadTimeout) as cm:
                oj.stream_request(srv.url, "/api/generate", {"model": "m"}, first_byte_s=2, idle_s=2)
            self.assertEqual(cm.exception.phase, "first-byte")
            self.assertIn("still loading", str(cm.exception))
        finally:
            srv.close()

    def test_a_stall_in_the_middle_is_an_idle_timeout(self):
        """آزمون: «a stall in the middle is an idle timeout»"""
        srv = FakeOllama(stall_after=2)
        try:
            with self.assertRaises(oj.OllamaReadTimeout) as cm:
                oj.stream_request(srv.url, "/api/generate", {"model": "m"}, first_byte_s=5, idle_s=2)
            self.assertEqual(cm.exception.phase, "idle")
        finally:
            srv.close()

    def test_nothing_listening_is_a_connect_error(self):
        """آزمون: «nothing listening is a connect error»"""
        with self.assertRaises(oj.OllamaConnectError):
            oj.stream_request("http://127.0.0.1:%d" % free_port(), "/api/generate", {"model": "m"})

    def test_http_errors_are_typed(self):
        """آزمون: «http errors are typed»"""
        srv = FakeOllama(status=404, body='{"error":"model \'zz\' not found"}')
        try:
            with self.assertRaises(oj.OllamaHTTPError) as cm:
                oj.stream_request(srv.url, "/api/generate", {"model": "zz"})
            self.assertEqual(cm.exception.status, 404)
            self.assertIn("not installed", oj.friendly_http(404, cm.exception.body, "zz"))
        finally:
            srv.close()

    def test_cancel_stops_the_stream(self):
        """آزمون: «cancel stops the stream»"""
        srv = FakeOllama(token_gap=0.3, tokens=["a"] * 50)
        try:
            t0 = time.time()
            n = [0]

            def cancelled():
                """تابعِ کمکیِ آزمون: تابعِ «cancelled»"""
                return n[0] >= 2
            with self.assertRaises(InterruptedError):
                oj.stream_request(srv.url, "/api/generate", {"model": "m"}, cancelled=cancelled, on_line=lambda o: n.__setitem__(0, n[0] + 1))
            self.assertLess(time.time() - t0, 5)
        finally:
            srv.close()

    def test_the_job_time_limit_ends_a_never_ending_answer(self):
        """آزمون: «the job time limit ends a never ending answer»"""
        srv = FakeOllama(token_gap=0.2, tokens=["a"] * 500)
        try:
            with self.assertRaises(oj.OllamaReadTimeout) as cm:
                oj.stream_request(srv.url, "/api/generate", {"model": "m"}, total_s=1.5)
            self.assertEqual(cm.exception.phase, "limit")
        finally:
            srv.close()


class PrepareTests(unittest.TestCase):
    """مجموعه آزمون‌های «PrepareTests» (4 تست)"""
    def test_num_ctx_is_chosen_from_the_model_size_and_keep_alive_is_set(self):
        """آزمون: «num ctx is chosen from the model size and keep alive is set»"""
        get = lambda url: {"models": [{"name": "qwen3:8b", "size": 5.2e9}]}                 # noqa: E731
        path, body, info = oj.prepare_body({"model": "qwen3:8b", "prompt": "hi"}, "http://x", 12288, get)
        self.assertEqual(path, "/api/generate")
        self.assertGreaterEqual(body["options"]["num_ctx"], 16384)
        self.assertEqual(body["keep_alive"], oj.DEFAULT_KEEP_ALIVE)
        self.assertEqual(info["num_ctx"], body["options"]["num_ctx"])

    def test_the_jobs_own_settings_win(self):
        """آزمون: «the jobs own settings win»"""
        get = lambda url: {"models": [{"name": "m", "size": 5.2e9}]}                         # noqa: E731
        path, body, _ = oj.prepare_body({"model": "m", "messages": [], "options": {"num_ctx": 2048, "temperature": 0.2}, "keep_alive": 0},
                                        "http://x", 12288, get)
        self.assertEqual(path, "/api/chat")
        self.assertEqual(body["options"]["num_ctx"], 2048)
        self.assertEqual(body["keep_alive"], 0)

    def test_a_model_larger_than_the_card_is_flagged(self):
        """آزمون: «a model larger than the card is flagged»"""
        get = lambda url: {"models": [{"name": "qwq:32b", "size": 19.9e9}]}                  # noqa: E731
        _p, body, info = oj.prepare_body({"model": "qwq:32b", "prompt": "x"}, "http://x", 12288, get)
        self.assertTrue(info["too_big"])
        self.assertEqual(body["options"]["num_ctx"], 4096)

    def test_a_missing_tags_answer_does_not_block_the_job(self):
        """آزمون: «a missing tags answer does not block the job»"""
        def boom(url):
            """تابعِ کمکیِ آزمون: تابعِ «boom»"""
            raise OSError("down")
        _p, body, info = oj.prepare_body({"model": "m", "prompt": "x"}, "http://x", 12288, boom)
        self.assertNotIn("options", body)
        self.assertEqual(info, {})


class FakeJob:
    """کلاسِ «FakeJob»

    متدها: out, input_path, input_bytes, progress.
    """
    def __init__(self, tmp, payload, timeout_s=120):
        """سازنده: مقداردهیِ اولیهٔ شیء"""
        self.payload, self.timeout_s, self.cancelled = payload, timeout_s, False
        self.dir = tmp
        self.outputs = os.path.join(tmp, "outputs")
        os.makedirs(self.outputs, exist_ok=True)
        self.said = []

    def out(self, name):
        """تابعِ کمکیِ آزمون: تابعِ «out»"""
        return os.path.join(self.outputs, name)

    def input_path(self, name):
        """تابعِ کمکیِ آزمون: مسیرِ «input»"""
        return None

    def input_bytes(self, name):
        """تابعِ کمکیِ آزمون: تابعِ «input bytes»"""
        raise RuntimeError("no inputs")

    def progress(self, frac, msg="", meta=None):
        """تابعِ کمکیِ آزمون: تابعِ «progress»"""
        self.said.append((frac, msg))


class FakeAgent:
    """کلاسِ «FakeAgent»

    متدها: service_url, vram_mb, http, warn.
    """
    class JobError(RuntimeError):
        """استثناءِ «JobError»"""
        def __init__(self, message, retryable=True):
            """سازنده: مقداردهیِ اولیهٔ شیء"""
            super().__init__(message)
            self.retryable = retryable

    class Cancelled(Exception):
        """استثناءِ «Cancelled»"""
        pass

    def __init__(self, url, tmp):
        """سازنده: مقداردهیِ اولیهٔ شیء"""
        self._url, self.warnings = url, []

    def service_url(self, key):
        """تابعِ کمکیِ آزمون: نشانیِ «service»"""
        return self._url

    def vram_mb(self):
        """تابعِ کمکیِ آزمون: تابعِ «vram mb»"""
        return 2000, 12288

    def http(self, method, url, data=None, headers=None, timeout=60, raw=False):
        """تابعِ کمکیِ آزمون: تابعِ «http»"""
        import urllib.request
        with urllib.request.urlopen(url, timeout=timeout) as r:
            return json.loads(r.read().decode())

    def warn(self, msg):
        """تابعِ کمکیِ آزمون: تابعِ «warn»"""
        self.warnings.append(msg)


class VisionGuardTests(unittest.TestCase):
    """کارِ عکس‌دار فقط به مدلی می‌رسد که عکس را می‌بیند (رخدادِ ۲۰۲۶-۱۲-۲۶ روی گرهٔ ۴۲)."""
    SIZES = {"qwen3-vl:30b": 19_600_000_000, "gemma3:12b": 7_300_000_000, "qwen3-vl:8b": 6_100_000_000}

    def pick(self, wanted, alts, have, seeing):
        """choose_model روی کارتِ ۱۲ گیگی و رمِ ۱۶ گیگی، با فهرستِ مدل‌های بینا. خروجی: نامِ مدلی که اجرا می‌شود."""
        sizes = {m: self.SIZES[m] for m in have}
        p, _sub = oj.choose_model({"model": wanted, "model_alternatives": alts, "images": ["x"]}, have, sizes, 12288, 16384,
                                           lambda m: m in seeing)
        return p["model"]

    def test_a_too_heavy_vision_model_is_not_replaced_by_a_text_only_one(self):
        """مدلِ بینای سنگین جای خود را به مدلِ فقط‌متن نمی‌دهد؛ به مدلِ بینای سبک می‌دهد."""
        alts = ["qwen3-vl:30b", "gemma3:12b", "qwen3-vl:8b"]
        self.assertEqual(self.pick("qwen3-vl:30b", alts, ["qwen3-vl:30b", "gemma3:12b"], {"qwen3-vl:30b"}), "qwen3-vl:30b")
        self.assertEqual(self.pick("qwen3-vl:30b", alts, list(self.SIZES), {"qwen3-vl:30b", "qwen3-vl:8b"}), "qwen3-vl:8b")

    def test_a_blind_model_that_was_asked_for_gives_way_to_one_that_sees(self):
        """اگر خودِ مدلِ خواسته‌شده بینا نیست، اولین جایگزینِ بینا اجرا می‌شود."""
        self.assertEqual(self.pick("gemma3:12b", ["gemma3:12b", "qwen3-vl:30b"], ["gemma3:12b", "qwen3-vl:30b"], {"qwen3-vl:30b"}), "qwen3-vl:30b")

    def test_unknown_capabilities_and_text_jobs_run_as_before(self):
        """Ollama ی قدیمی (بی capabilities) و کارِ بی‌عکس مثلِ قبل اجرا می‌شوند."""
        self.assertIsNone(oj.model_sees("http://x", "m", lambda *a, **k: {}))
        self.assertTrue(oj.model_sees("http://x", "m", lambda *a, **k: {"capabilities": ["completion", "vision"]}))
        self.assertIs(oj.model_sees("http://x", "m", lambda *a, **k: {"capabilities": ["completion"]}), False)
        self.assertFalse(oj.has_images({"messages": [{"role": "user", "content": "سلام"}]}))
        self.assertTrue(oj.has_images({"messages": [{"role": "user", "content": "سلام", "images": ["a.png"]}]}))

    def test_a_job_with_a_picture_and_no_seeing_model_fails_with_a_clear_message(self):
        """بی هیچ مدلِ بینا: پیامِ روشنِ فارسی و بی تلاشِ دوباره؛ نه خطای ۵۰۰ ِ Ollama."""
        tmp = tempfile.mkdtemp()
        try:
            agent = FakeAgent("http://127.0.0.1:9", tmp)
            agent.http = lambda method, url, data=None, **k: {"capabilities": ["completion"]} if url.endswith("/api/show") else {"models": []}
            with self.assertRaises(FakeAgent.JobError) as e:
                oj.run(FakeJob(tmp, {"model": "gemma3:12b", "prompt": "این چیست؟", "images": ["aGk="]}), agent)
            self.assertIn("عکس را نمی‌بیند", str(e.exception))
            self.assertFalse(e.exception.retryable)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


class RunTests(unittest.TestCase):
    """مجموعه آزمون‌های «RunTests» (5 تست)"""
    def setUp(self):
        """آماده‌سازیِ دادهٔ آزمون پیش از هر تست"""
        self.tmp = tempfile.mkdtemp()

    def tearDown(self):
        """پاک‌سازی پس از هر تست"""
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_a_long_generation_writes_ollama_json_like_a_plain_call_and_reports_the_device(self):
        """آزمون: «a long generation writes ollama json like a plain call and reports the device»"""
        srv = FakeOllama(token_gap=0.2, tokens=["x"] * 12)
        try:
            job = FakeJob(self.tmp, {"model": "qwen3:8b", "prompt": "hello", "stream": False})
            agent = FakeAgent(srv.url, self.tmp)
            oj.PROGRESS_EVERY_S = 0.3
            meta = oj.run(job, agent)
            with open(job.out("ollama.json"), encoding="utf-8") as fh:
                data = json.load(fh)
            self.assertEqual(data["response"], "x" * 12)
            self.assertEqual(data["done"], True)
            self.assertEqual(meta["primary"], "ollama.json")
            self.assertEqual(meta["device"], "cuda")
            self.assertTrue(meta["streamed"])
            self.assertGreaterEqual(len([m for _f, m in job.said if "tokens" in m]), 2)       # the site is told while it generates
            self.assertEqual(meta["load_s"], 3.0)
        finally:
            oj.PROGRESS_EVERY_S = 8.0
            srv.close()

    def test_a_partly_offloaded_model_is_reported_as_mixed(self):
        """آزمون: «a partly offloaded model is reported as mixed»"""
        srv = FakeOllama(ps={"models": [{"name": "qwq:32b", "size": 20000, "size_vram": 8000}]})
        try:
            meta = oj.run(FakeJob(self.tmp, {"model": "qwq:32b", "prompt": "x"}), FakeAgent(srv.url, self.tmp))
            self.assertEqual(meta["device"], "mixed")
            self.assertIn("40%", meta["device_note"])
        finally:
            srv.close()

    def test_down_service_says_not_reachable_and_slow_service_does_not(self):
        """آزمون: «down service says not reachable and slow service does not»"""
        agent = FakeAgent("http://127.0.0.1:%d" % free_port(), self.tmp)
        with self.assertRaises(FakeAgent.JobError) as cm:
            oj.run(FakeJob(self.tmp, {"model": "m", "prompt": "x"}), agent)
        self.assertIn("not reachable", str(cm.exception))
        srv = FakeOllama(load_delay=8)
        try:
            old = (oj.FIRST_BYTE_S, oj.IDLE_S)
            oj.FIRST_BYTE_S, oj.IDLE_S = 2, 2
            try:
                with self.assertRaises(FakeAgent.JobError) as cm2:
                    oj.run(FakeJob(self.tmp, {"model": "m", "prompt": "x"}), FakeAgent(srv.url, self.tmp))
            finally:
                oj.FIRST_BYTE_S, oj.IDLE_S = old
            self.assertNotIn("not reachable", str(cm2.exception))
            self.assertIn("did not finish in time", str(cm2.exception))
        finally:
            srv.close()

    def test_model_not_found_is_a_clear_message(self):
        """آزمون: «model not found is a clear message»"""
        srv = FakeOllama(status=404, body='{"error":"model not found"}')
        try:
            with self.assertRaises(FakeAgent.JobError) as cm:
                oj.run(FakeJob(self.tmp, {"model": "zz", "prompt": "x"}), FakeAgent(srv.url, self.tmp))
            self.assertIn("not installed on this node", str(cm.exception))
            self.assertIs(cm.exception.retryable, False)          # asking again will not install the model
        finally:
            srv.close()

    def test_a_cancelled_job_stops(self):
        """آزمون: «a cancelled job stops»"""
        srv = FakeOllama(token_gap=0.2, tokens=["a"] * 60)
        try:
            job = FakeJob(self.tmp, {"model": "m", "prompt": "x"})
            threading.Timer(0.8, lambda: setattr(job, "cancelled", True)).start()
            with self.assertRaises(FakeAgent.Cancelled):
                oj.run(job, FakeAgent(srv.url, self.tmp))
        finally:
            srv.close()


if __name__ == "__main__":
    unittest.main()
