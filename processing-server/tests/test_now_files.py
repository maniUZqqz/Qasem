"""agent 2.51: now_files (folder map, sizes, big files), now_open (opens once, only when the page answers), autostart.ensure_now_open, /api/files.

    python tests/test_now_files.py
"""
import http.client
import json
import os
import sys
import tempfile
import threading
import time
import types
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from unittest import mock

PROC = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROC)
os.environ.setdefault("NM_DATA", tempfile.mkdtemp(prefix="nm-test-data-"))
os.environ.setdefault("NM_NO_MIGRATE", "1")

import autostart  # noqa: E402
import now_files as NF  # noqa: E402
import now_open  # noqa: E402
import now_page as NP  # noqa: E402


def put(path, size=10, text=None):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as fh:
        if text is not None:
            fh.write(text.encode("utf-8"))
        else:
            fh.truncate(size)
    return path


class FilesTest(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.addCleanup(self.t.cleanup)
        self.data, self.code, self.srv = (os.path.join(self.t.name, x) for x in ("data", "code", "srv"))
        put(os.path.join(self.code, "agent.py"))
        put(os.path.join(self.data, "models", "acestep", "x.safetensors"), NF.BIG + 5)
        put(os.path.join(self.data, "logs", "a.log"), 7)
        put(os.path.join(self.data, "unknown", "z"), 3)

    def test_folders_known_only_and_no_duplicates(self):
        got = NF.folders(self.data, self.code, self.srv, {"OLLAMA_MODELS": os.path.join(self.data, "models")})
        self.assertEqual([os.path.basename(f["path"]) for f in got], ["code", "logs", "models"])
        self.assertTrue(all(f["title"] and f["why"] for f in got))

    def test_extra_folders_file(self):
        put(os.path.join(self.t.name, "mine", "q"))
        put(os.path.join(self.data, "now-folders.json"), text=json.dumps([{"path": os.path.join(self.t.name, "mine"), "title": "عکس‌ها"}, {"path": "/no/such"}, 5]))
        self.assertEqual(NF.folders(self.data, self.code, self.srv, {})[-1]["title"], "عکس‌ها")

    def test_scan_sizes_and_meaning(self):
        r = NF.scan(NF.folders(self.data, self.code, self.srv, {}), sleep=lambda s: None)
        by = {os.path.basename(f["path"]): f for f in r["folders"]}
        self.assertEqual((by["models"]["size"], by["logs"]["size"], by["logs"]["count"]), (NF.BIG + 5, 7, 1))
        self.assertEqual([f["what"] for f in r["files"]], ["مدلِ موسیقیِ ACE-Step"])

    def test_nested_row_is_not_counted_twice(self):
        items = [{"path": self.data, "title": "a", "why": ""}, {"path": os.path.join(self.data, "models"), "title": "b", "why": ""}]
        r = NF.scan(items, sleep=lambda s: None)
        self.assertEqual(sorted(f["size"] for f in r["folders"]), [10, NF.BIG + 5])

    def test_ollama_names_come_from_the_manifests(self):
        o = os.path.join(self.srv, "ollama-models")
        put(os.path.join(o, "blobs", "sha256-abc"), NF.BIG + 1)
        put(os.path.join(o, "manifests", "registry.ollama.ai", "library", "qwen3", "8b"), text=json.dumps({"layers": [{"size": 5}, {"size": 6}]}))
        r = NF.scan(NF.folders(self.data, self.code, self.srv, {}), sleep=lambda s: None)
        self.assertIn(("مدلِ متنیِ qwen3:8b", 11), [(f["what"], f["size"]) for f in r["files"]])
        self.assertFalse([f for f in r["files"] if "sha256" in f["path"]])

    def wait(self, f):
        for _ in range(200):
            if not f.busy:
                return
            time.sleep(0.02)
        self.fail("scan did not end")

    def test_cache_and_error(self):
        f = NF.Files(self.data, self.code, server_root=self.srv, env={})
        first = f.get()
        self.assertTrue(first["folders"])
        self.wait(f)
        self.assertFalse(f.get()["scanning"])
        self.assertGreater(NF.Files(self.data, self.code).res["at"], 0)
        bad = NF.Files(os.path.join(self.t.name, "code"), self.code, scanner=mock.Mock(side_effect=OSError("disk")), server_root=self.srv, env={})
        bad.get()
        self.wait(bad)
        r = bad.get()
        self.assertTrue(r["error"] and r["folders"] and not r["scanning"])

    def test_http_endpoint(self):
        agent = types.SimpleNamespace(DATA=self.data, CONFIG={}, VERSION="t")
        with mock.patch.object(NP, "NOW", NP.Now(agent, NP.Control(self.data), snap_provider=dict), create=True):
            NP.NOW.files_map = NF.Files(self.data, self.code, server_root=self.srv, env={})
            srv = NP.ThreadingHTTPServer(("127.0.0.1", 0), NP.Handler)
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            try:
                port = srv.server_address[1]
                for host, code in (("127.0.0.1:%d" % port, 200), ("evil.example", 403)):
                    c = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
                    c.request("GET", "/api/files", headers={"Host": host})
                    r = c.getresponse()
                    body = r.read()
                    self.assertEqual(r.status, code)
                    if code == 200:
                        self.assertTrue(json.loads(body)["folders"])
            finally:
                srv.shutdown()
                srv.server_close()
            self.wait(NP.NOW.files_map)


class OpenTest(unittest.TestCase):
    def test_opens_once_when_the_page_answers(self):
        class H(BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200)
                self.end_headers()

            def log_message(self, *a):
                pass
        srv = HTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        op = mock.Mock()
        self.assertTrue(now_open.wait_and_open(srv.server_address[1], opener=op))
        op.assert_called_once()
        srv.shutdown()
        srv.server_close()

    def test_nothing_opens_when_the_page_never_answers(self):
        op, clock = mock.Mock(), iter(range(0, 10000, 100))
        self.assertFalse(now_open.wait_and_open(1, opener=op, sleep=lambda s: None, clock=lambda: next(clock)))
        op.assert_not_called()

    def test_startup_shortcut(self):
        with tempfile.TemporaryDirectory() as t:
            env = {"ProgramData": os.path.join(t, "pd"), "APPDATA": os.path.join(t, "ad")}
            tail = os.path.join("Microsoft", "Windows", "Start Menu", "Programs", "Startup")
            for b in env.values():
                os.makedirs(os.path.join(b, tail))
            py = put(os.path.join(t, "pythonw.exe"))
            calls, deny = [], []

            def run(cmd, **kw):
                calls.append(cmd[-1])
                folder = env["APPDATA"] if "ad" in deny else env["ProgramData"]
                if not (deny and os.path.join(t, "pd") in cmd[-1]):
                    put(os.path.join(folder, tail, autostart.OPEN_NAME))

            def go(port=8799, **e):
                return autostart.ensure_now_open(t, port, "/code", env=dict(env, **e), run=run, plat_windows=True, python=py)
            self.assertEqual(go(NM_NOW_OPEN="0")["state"], "disabled")
            r = go()
            self.assertEqual((r["state"], r["path"].startswith(env["ProgramData"])), ("made", True))
            self.assertIn("now_open.py", calls[-1])
            self.assertIn("8799", calls[-1])
            self.assertEqual(go()["state"], "unchanged")
            self.assertEqual(go(port=9000)["state"], "made")
            os.remove(r["path"])
            self.assertEqual(go()["state"], "removed")               # the owner removed it: never again
            os.remove(os.path.join(t, "now-open.json"))
            deny.append("ad")                                        # not an administrator: this user's own Startup folder
            self.assertTrue(go()["path"].startswith(env["APPDATA"]))
        self.assertEqual(autostart.ensure_now_open("x", 1, "y", plat_windows=False)["state"], "unsupported")


if __name__ == "__main__":
    unittest.main()
