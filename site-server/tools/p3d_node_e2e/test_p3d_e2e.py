# -*- coding: utf-8 -*-
"""آزمونِ واحدِ p3d_e2e.py (بی GPU و بی Blender): یافتنِ موتورهای آماده و حالتِ «منتظر» وقتی سرورِ پردازش آماده نیست."""
import importlib.util
import io
import json
import os
import shutil
import tempfile
import unittest
from contextlib import redirect_stdout

HERE = os.path.dirname(os.path.abspath(__file__))


def load():
    """ماژولِ p3d_e2e را از همین پوشه بار می‌کند. خروجی: ماژول."""
    spec = importlib.util.spec_from_file_location("p3d_e2e", os.path.join(HERE, "p3d_e2e.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class E2ETests(unittest.TestCase):
    """موتورها و حالتِ انتظار."""

    def setUp(self):
        """پوشهٔ دادهٔ ساختگی می‌سازد."""
        self.d = tempfile.mkdtemp(prefix="p3de2e-")
        self.addCleanup(shutil.rmtree, self.d, True)
        self.m = load()

    def touch(self, *parts):
        """یک فایلِ خالی در پوشهٔ داده می‌سازد. ورودی: اجزای مسیر."""
        p = os.path.join(self.d, *parts)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, "wb").close()

    def test_engines_follow_installed_weights(self):
        """بی وزن ⇒ هیچ؛ وزنِ TripoSR ⇒ triposr؛ کد و وزنِ Hunyuan ⇒ هر دو."""
        self.assertEqual(self.m.engines(self.d), [])
        self.touch("models", "product3d", "triposr", "model.ckpt")
        self.assertEqual(self.m.engines(self.d), ["triposr"])
        os.makedirs(os.path.join(self.d, "vendor", "hunyuan3d"))
        self.assertEqual(self.m.engines(self.d), ["triposr"])
        self.touch("models", "product3d", "hunyuan", "x", "model.fp16.safetensors")
        self.assertEqual(self.m.engines(self.d), ["triposr", "hunyuan"])

    def test_waits_without_node_data_and_writes_no_done_flag(self):
        """بی node-data (مثلاً روی VPS) ⇒ کد ۰، پیامِ «waiting» و بی e2e.done."""
        self.m.KIT = self.d
        old = os.environ.get("NM_DATA_DIR")
        os.environ["NM_DATA_DIR"] = os.path.join(self.d, "nope")
        try:
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = self.m.main()
        finally:
            if old is None:
                os.environ.pop("NM_DATA_DIR", None)
            else:
                os.environ["NM_DATA_DIR"] = old
        self.assertEqual(rc, 0)
        self.assertFalse(os.path.exists(os.path.join(self.d, "e2e.done")))
        if not os.path.isdir(r"C:\NM-Server"):
            self.assertIn("waiting", buf.getvalue())

    def test_waits_until_triposr_weights_exist(self):
        """venv هست ولی وزنِ TripoSR نه ⇒ منتظر، بی e2e.done."""
        os.makedirs(os.path.join(self.d, "venvs", "product3d"))
        self.m.KIT = self.d
        os.environ["NM_DATA_DIR"] = self.d
        try:
            buf = io.StringIO()
            with redirect_stdout(buf):
                self.assertEqual(self.m.main(), 0)
        finally:
            os.environ.pop("NM_DATA_DIR", None)
        self.assertIn("TripoSR weights not installed", buf.getvalue())
        self.assertFalse(os.path.exists(os.path.join(self.d, "e2e.done")))

    def test_rounds_pick_their_engines(self):
        """دور با e2e.json: موتورهای خواسته‌شده تا نصبِ همه منتظرند؛ بی e2e.json همهٔ آماده‌ها با TripoSR ِ اجباری."""
        self.assertEqual(self.m.pick_engines(["triposr"], []), (["triposr"], []))
        self.assertEqual(self.m.pick_engines([], []), ([], ["triposr"]))
        self.assertEqual(self.m.pick_engines(["triposr"], ["hunyuan"]), ([], ["hunyuan"]))
        self.assertEqual(self.m.pick_engines(["triposr", "hunyuan"], ["hunyuan"]), (["hunyuan"], []))
        self.m.KIT = self.d
        self.assertEqual(self.m.wanted_engines(), [])
        with open(os.path.join(self.d, "e2e.json"), "w") as fh:
            json.dump({"engines": ["hunyuan"]}, fh)
        self.assertEqual(self.m.wanted_engines(), ["hunyuan"])

    def test_hunyuan_round_waits_for_its_weights(self):
        """دورِ hy با وزنِ TripoSR ولی بی Hunyuan ⇒ «engines not installed yet: hunyuan» و بی e2e.done."""
        os.makedirs(os.path.join(self.d, "venvs", "product3d"))
        self.touch("models", "product3d", "triposr", "model.ckpt")
        with open(os.path.join(self.d, "e2e.json"), "w") as fh:
            json.dump({"engines": ["hunyuan"]}, fh)
        self.m.KIT = self.d
        os.environ["NM_DATA_DIR"] = self.d
        try:
            buf = io.StringIO()
            with redirect_stdout(buf):
                self.assertEqual(self.m.main(), 0)
        finally:
            os.environ.pop("NM_DATA_DIR", None)
        self.assertIn("engines not installed yet: hunyuan", buf.getvalue())
        self.assertFalse(os.path.exists(os.path.join(self.d, "e2e.done")))


if __name__ == "__main__":
    unittest.main()
