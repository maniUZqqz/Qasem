# -*- coding: utf-8 -*-
"""آزمونِ انتقال بینِ دو سیستم، با دو پوشهٔ ساختگی روی همین کامپیوتر (بی شبکهٔ بیرونی، بی ویندوز لازم).
Run: python -m unittest tests.test_pair   (from processing/pair)"""
import hashlib, json, os, random, shutil, subprocess, sys, tempfile, threading, time, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pair as P


HOME = None


def setUpModule():
    """گواهیِ واقعی در مخزن نیست (راز است)؛ برای آزمون یک گواهیِ یک‌روزه در پوشهٔ موقت ساخته می‌شود."""
    global HOME
    if os.path.isfile(os.path.join(P.HERE, "cert.pem")) and os.path.isfile(os.path.join(P.HERE, "key.pem")):
        return
    exe = shutil.which("openssl")
    if not exe:
        raise unittest.SkipTest("openssl is not installed, so no certificate for the test")
    HOME = tempfile.mkdtemp(prefix="nmpair-cert-")
    subprocess.run([exe, "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "2", "-subj", "/CN=nm-pair", "-addext", "subjectAltName=IP:127.0.0.1,DNS:nm-pair",
                    "-keyout", os.path.join(HOME, "key.pem"), "-out", os.path.join(HOME, "cert.pem")], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    P.HERE = HOME


def tearDownModule():
    if HOME:
        shutil.rmtree(HOME, ignore_errors=True)


def put(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(data)


def rd(p):
    with open(p, "rb") as f:
        return f.read()


def tree(d, skip=(".pair-old",)):
    out = {}
    for dp, dn, fs in os.walk(d, followlinks=True):
        dn[:] = [x for x in dn if x not in skip]
        for f in fs:
            p = os.path.join(dp, f)
            out[os.path.relpath(p, d).replace("\\", "/")] = rd(p)
    return out


class Base(unittest.TestCase):
    port = 18797

    def setUp(self):
        self.t = tempfile.mkdtemp(prefix="nmpair-")
        j = self.j = lambda *a: os.path.join(self.t, *a)
        rnd = random.Random(1)
        self.big = rnd.randbytes(20 * 1024 * 1024 + 123)
        self.R = {"NM": j("a", "NM"), "DATA": j("a", "NM", "node-data"), "COMFY": j("a", "Comfy"), "OLLAMA": j("a", "NM", "ollama-models"),
                  "OLLAPP": j("a", "Oll"), "PF": j("a", "PF")}
        a = self.R
        put(j("a", "PF", "Python312", "python.exe"), b"py")
        put(a["NM"] + "/HANDBOOK-fa.md", "راهنما".encode())
        put(a["NM"] + "/node/agent.py", b"agent")
        put(a["NM"] + "/node/START-local.bat", b"set SECRET=1")
        put(a["DATA"] + "/node.json", b'{"token":"TOP"}')
        put(a["DATA"] + "/venvs/asr/pyvenv.cfg", b"home=x")
        put(a["DATA"] + "/venvs/asr/Lib/torch.dll", self.big)
        for i in range(120):
            put(a["DATA"] + "/venvs/asr/Lib/p/m%d.py" % i, b"x=%d\n" % i * (i % 40))
        put(a["DATA"] + "/venvs/asr/Lib/__pycache__/a.pyc", b"no")
        put(a["DATA"] + "/models/moss-tts/w.safetensors", self.big[::-1])
        put(a["DATA"] + "/models/moss-tts/پیکربندی.json", "{}".encode())
        blob = self.big[5:] + b"!"
        h = hashlib.sha256(blob).hexdigest()
        put(a["OLLAMA"] + "/blobs/sha256-" + h, blob)
        put(a["OLLAMA"] + "/manifests/registry.ollama.ai/library/gemma3/12b", json.dumps({"layers": [{"digest": "sha256:" + h}]}).encode())
        put(a["COMFY"] + "/ComfyUI/main.py", b"m")
        put(a["COMFY"] + "/ComfyUI/models/vae/v.safetensors", self.big[:9 << 20])
        put(a["COMFY"] + "/ComfyUI/output/mine.png", b"private")
        self.cfg = {"name": "FIRST", "token": "tok", "port": self.port, "roots": self.R, "hosts": ["127.0.0.1"]}
        self.B = {k: v.replace(j("a"), j("b")) for k, v in self.R.items()}
        os.makedirs(j("sa")); os.makedirs(j("sb"))
        self.share = None

    def start(self):
        self.share = P.Share(self.cfg, self.j("sa"))
        threading.Thread(target=self.share.serve, args=(self.port, "127.0.0.1"), daemon=True).start()
        for _ in range(100):
            time.sleep(0.05)
            if hasattr(self.share, "httpd"):
                return

    def stop(self):
        if self.share:
            self.share.httpd.shutdown(); self.share.httpd.server_close(); self.share.db.c.close(); self.share = None

    def tearDown(self):
        self.stop()
        for c in getattr(self, "cl", []):
            c.db.c.close()
        shutil.rmtree(self.t, ignore_errors=True)

    def net(self):
        return P.try_hosts(["127.0.0.1"], self.cfg, os.path.join(P.HERE, "cert.pem"))

    def clone(self, find=None, **kw):
        kw.setdefault("stores", []); kw.setdefault("keep_free", 0)
        c = P.Clone(dict(self.cfg), self.B, self.j("sb"), find or self.net, **kw)
        c.wait = 0.3
        self.cl = getattr(self, "cl", []) + [c]
        return c

    def check(self):
        b = self.B
        self.assertEqual(rd(b["DATA"] + "/venvs/asr/Lib/torch.dll"), self.big)
        x, y = tree(self.R["DATA"] + "/venvs/asr", (".pair-old", "__pycache__")), tree(b["DATA"] + "/venvs/asr")
        self.assertEqual(x, y)
        self.assertEqual(tree(self.R["DATA"] + "/models"), tree(b["DATA"] + "/models"))
        self.assertEqual(tree(self.R["OLLAMA"]), tree(b["OLLAMA"]))
        self.assertTrue(os.path.isfile(b["NM"] + "/node/agent.py"))
        self.assertEqual(rd(b["COMFY"] + "/ComfyUI/models/vae/v.safetensors"), self.big[:9 << 20])


class Net(Base):
    def test_a_new_computer_gets_everything_and_no_identity(self):
        self.start(); c = self.clone(); c.fetch_all(); c.exchange(); self.check()
        all_b = tree(self.j("b"))
        self.assertFalse([k for k in all_b if k.endswith(("node.json", "START-local.bat", ".pyc", "mine.png", ".pair-part", ".pair-map"))], "secrets and leftovers stay out")
        self.assertEqual(c.done, c.total)
        c2 = self.clone(); c2.fetch_all()
        self.assertEqual(c2.total, 0, "a second run has nothing to do")

    def test_what_the_second_pc_already_has_is_kept_and_not_sent_again(self):
        b = self.B
        put(b["DATA"] + "/venvs/asr/Lib/torch.dll", self.big)                       # same
        put(b["DATA"] + "/venvs/asr/Lib/old.py", b"old version")                    # only in the old version
        put(b["DATA"] + "/models/moss-tts/w.safetensors", b"broken download")       # different
        put(b["DATA"] + "/models/moss-tts/my-voice.wav", b"mine")
        put(b["NM"] + "/HANDBOOK-fa.md", b"my notes")
        put(b["COMFY"] + "/ComfyUI/main.py", b"m")
        put(b["COMFY"] + "/ComfyUI/models/checkpoints/other-name.safetensors", self.big[:9 << 20])   # same content, other name
        self.start(); c = self.clone(); sent = []
        real = P.NetSource.block
        P.NetSource.block = lambda s, k, r, o, n: (sent.append(r[0]), real(s, k, r, o, n))[1]
        try:
            c.fetch_all()
        finally:
            P.NetSource.block = real
        self.assertEqual(rd(b["DATA"] + "/venvs/asr/Lib/old.py"), b"old version", "nothing is exchanged while the node runs")
        self.assertNotIn("Lib/torch.dll", sent); self.assertNotIn("vae/v.safetensors", sent)
        c.exchange(); self.check_have(c)

    def check_have(self, c):
        b = self.B
        self.assertFalse(os.path.exists(b["DATA"] + "/venvs/asr/Lib/old.py"))
        olds = [os.path.join(d, f) for d, _, fs in os.walk(self.j("b")) for f in fs if ".pair-old" in d]
        self.assertTrue([f for f in olds if f.endswith("old.py")], "the old version is set aside, not deleted")
        self.assertTrue([f for f in olds if "w.safetensors" in f])
        self.assertEqual(rd(b["DATA"] + "/models/moss-tts/my-voice.wav"), b"mine")
        self.assertEqual(rd(b["DATA"] + "/models/moss-tts/w.safetensors"), self.big[::-1])
        self.assertEqual(rd(b["NM"] + "/HANDBOOK-fa.md"), b"my notes")
        self.assertFalse(c.errors)

    def test_a_cut_in_the_middle_goes_on_from_there(self):
        self.start(); c = self.clone(workers=2); n = [0]; real = P.NetSource.block

        def cut(s, k, r, o, ln):
            n[0] += 1
            if n[0] == 4:
                threading.Thread(target=lambda: (self.stop(), time.sleep(1.5), self.start())).start()
                time.sleep(0.7)
            return real(s, k, r, o, ln)
        P.NetSource.block = cut
        try:
            c.fetch_all()
        finally:
            P.NetSource.block = real
        c.exchange(); self.check(); self.assertLess(n[0], 20)

    def test_a_stopped_run_is_continued_by_the_next_one(self):
        self.start(); c = self.clone(workers=1); n = [0]; real = P.NetSource.block

        def die(s, k, r, o, ln):
            n[0] += 1
            if n[0] == 5:
                raise KeyboardInterrupt
            return real(s, k, r, o, ln)
        P.NetSource.block = die
        try:
            with self.assertRaises(KeyboardInterrupt):
                c.fetch_all()
        finally:
            P.NetSource.block = real
        c2 = self.clone(); c2.fetch_all(); c2.exchange(); self.check()

    def test_a_wrong_block_is_noticed_and_taken_again(self):
        self.start(); c = self.clone(); n = [0]; real = P.NetSource.block

        def bad(s, k, r, o, ln):
            d = real(s, k, r, o, ln); n[0] += 1
            return b"\0" * len(d) if n[0] == 2 else d
        P.NetSource.block = bad
        try:
            c.fetch_all()
        finally:
            P.NetSource.block = real
        c.exchange(); self.check()

    def test_only_the_holder_of_the_secret_and_only_listed_files(self):
        self.start(); time.sleep(1.5); s = self.net()
        self.assertEqual(s.req("GET", "/file?k=node-code&f=..%2Fnode-data%2Fnode.json&o=0&n=10")[0], 404)
        self.assertEqual(s.req("GET", "/file?k=node-code&f=START-local.bat&o=0&n=10")[0], 404)
        x = P.NetSource("127.0.0.1", self.port, "wrong", os.path.join(P.HERE, "cert.pem"))
        self.assertEqual(x.req("GET", "/hello")[0], 403)
        self.assertIsNone(P.try_hosts(["127.0.0.1"], dict(self.cfg, token="wrong"), os.path.join(P.HERE, "cert.pem")))

    def test_no_room_on_the_main_drive_goes_to_the_store_with_a_link(self):
        self.start(); c = self.clone(stores=[self.j("store")]); r0 = c.room
        c.room = lambda p, need: "store" in p.replace(self.t, "") or need < 1000
        c.fetch_all(); c.exchange(); self.check()
        self.assertTrue(os.path.isdir(self.j("store", "venvs", "asr")) and P.is_link(self.B["DATA"] + "/venvs/asr"))

    def test_no_room_at_all_is_said_in_words(self):
        self.start(); c = self.clone(); c.room = lambda p, need: need < 9_500_000
        c.fetch_all(); self.assertTrue(any("جا نیست" in e for e in c.errors)); self.assertEqual(c.comps["venvs/asr"]["state"], "noroom")


class Disk(Base):
    def test_external_disk(self):
        os.makedirs(self.j("usb")); P.CHUNK = 16 << 20
        done, left = P.fill(self.cfg, self.j("usb"), lambda d: None, share=type("X", (), {"db": P.HashDB(self.j("sa", "i.db"))}))
        self.assertFalse(left)
        ds = P.find_disk([self.j("usb")]); c = self.clone(lambda: ds); c.fetch_all(); c.exchange(); self.check()
        t = {f: os.path.getmtime(self.j("usb", "NM-Pair-Data", "objects", f)) for f in os.listdir(self.j("usb", "NM-Pair-Data", "objects"))}
        db = P.HashDB(self.j("sa", "i2.db")); P.fill(self.cfg, self.j("usb"), lambda d: None, share=type("X", (), {"db": db})); db.c.close()
        self.assertEqual(t, {f: os.path.getmtime(self.j("usb", "NM-Pair-Data", "objects", f)) for f in t}, "a second fill writes no large file again")


if __name__ == "__main__":
    unittest.main()
