"""آزمونِ `deploy/nm/post-r6-cleanup.sh` (پاک‌سازیِ پس‌ماندهٔ دورِ ششم): اصلاحِ املای «آباوان»، حذفِ دقیقِ `dist.prev-abaone*` فقط وقتی پنلِ جاری سالم است.

اسکریپتِ bash فقط روی لینوکس اجرا می‌شود (روی ویندوزِ توسعه رد می‌شود). همه‌چیز در پوشهٔ موقتِ خودِ آزمون است؛ به داده یا پنلِ زنده دست نمی‌زند
(NM_ROOT به پوشهٔ موقت اشاره می‌کند و گامِ آمارِ بازدید با NM_SKIP_INSIGHT=1 رد می‌شود؛ آزمونِ آن گام در `apps.insight_hooks.tests_clean_review` است).
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from django.test import SimpleTestCase

SCRIPT = Path(__file__).resolve().parents[3] / "deploy" / "nm" / "post-r6-cleanup.sh"
POSIX = sys.platform != "win32" and shutil.which("bash") is not None and shutil.which("python3") is not None


@unittest.skipUnless(POSIX, "bash و python3 لازم است (لینوکس)")
class PostR6CleanupTests(SimpleTestCase):
    """اسکریپت روی یک ریشهٔ ساختگی: بریف، پنلِ سالم/خراب و پوشه‌های dist.prev-*."""

    def setUp(self):
        """ریشهٔ موقت: data/abaone-brief.json با املای قدیمی، frontend/dist سالم (index + js + css) و سه پوشهٔ dist.prev-*."""
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        (self.root / "data").mkdir()
        self.brief = self.root / "data" / "abaone-brief.json"
        self.brief.write_text(json.dumps({"name": "ABAone", "pronunciations": {"ABAone": "آباوان"}, "rule": "تلفظ «آباوان» است"}, ensure_ascii=False), encoding="utf-8")
        dist = self.root / "frontend" / "dist"
        (dist / "assets").mkdir(parents=True)
        (dist / "index.html").write_text('<link href="/panel/favicon.svg"><script src="/panel/assets/app.js"></script><link href="/panel/assets/app.css">', encoding="utf-8")
        for name, body in (("favicon.svg", "<svg/>"), ("assets/app.js", "x"), ("assets/app.css", "y")):
            (dist / name).write_text(body, encoding="utf-8")
        for d in ("dist.prev-abaone", "dist.prev-abaone-fix", "dist.prev-abfix"):
            (self.root / "frontend" / d).mkdir()
            (self.root / "frontend" / d / "index.html").write_text("old", encoding="utf-8")

    def run_script(self, *args: str) -> subprocess.CompletedProcess:
        """اسکریپت را با ریشهٔ موقت و بدونِ گامِ آمارِ بازدید اجرا می‌کند."""
        env = {**os.environ, "NM_ROOT": str(self.root), "NM_SKIP_INSIGHT": "1"}
        env.pop("NM_HEALTH_URL", None)
        return subprocess.run(["bash", str(SCRIPT), *args], capture_output=True, text=True, timeout=60, env=env)

    def test_syntax_and_shebang(self):
        """شبانگ و نحوِ bash درست و بدونِ CRLF."""
        text = SCRIPT.read_text(encoding="utf-8")
        self.assertTrue(text.startswith("#!/bin/bash"))
        self.assertNotIn("\r", text)
        self.assertEqual(subprocess.run(["bash", "-n", str(SCRIPT)], capture_output=True, text=True).returncode, 0)

    def test_dry_run_changes_nothing(self):
        """بدونِ --apply هیچ‌چیز عوض نمی‌شود ولی گزارش می‌دهد چه می‌کرد."""
        before = self.brief.read_text(encoding="utf-8")
        r = self.run_script()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("dry-run", r.stdout)
        self.assertEqual(self.brief.read_text(encoding="utf-8"), before)
        self.assertTrue((self.root / "frontend" / "dist.prev-abaone").is_dir())

    def test_apply_fixes_brief_and_removes_only_abaone_prev_dirs(self):
        """--apply: املا اصلاح و پشتیبان ساخته می‌شود؛ فقط dist.prev-abaone و dist.prev-abaone-fix می‌روند؛ dist.prev-abfix و dist جاری می‌مانند."""
        r = self.run_script("--apply")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        fixed = json.loads(self.brief.read_text(encoding="utf-8"))
        self.assertEqual(fixed["pronunciations"]["ABAone"], "اباوان")
        self.assertIn("«اباوان»", fixed["rule"])
        self.assertNotIn("آباوان", self.brief.read_text(encoding="utf-8"))
        self.assertIn("آباوان", (self.root / "data" / "abaone-brief.json.bak-r6").read_text(encoding="utf-8"))
        self.assertFalse((self.root / "frontend" / "dist.prev-abaone").exists())
        self.assertFalse((self.root / "frontend" / "dist.prev-abaone-fix").exists())
        self.assertTrue((self.root / "frontend" / "dist.prev-abfix").is_dir())
        self.assertTrue((self.root / "frontend" / "dist" / "index.html").is_file())

    def test_unhealthy_dist_keeps_rollbacks(self):
        """اگر فایلی که index.html به آن ارجاع می‌دهد نباشد، بازگرداندنی‌ها نگه داشته می‌شوند و کد ۳ برمی‌گردد."""
        (self.root / "frontend" / "dist" / "assets" / "app.js").unlink()
        r = self.run_script("--apply")
        self.assertEqual(r.returncode, 3, r.stdout)
        self.assertIn("سالم نیست", r.stdout)
        self.assertTrue((self.root / "frontend" / "dist.prev-abaone").is_dir())
        self.assertTrue((self.root / "frontend" / "dist.prev-abaone-fix").is_dir())

    def test_empty_asset_counts_as_unhealthy(self):
        """فایلِ خالی (ساختِ نیمه‌کاره) هم «ناسالم» است."""
        (self.root / "frontend" / "dist" / "assets" / "app.css").write_text("", encoding="utf-8")
        self.assertEqual(self.run_script("--apply").returncode, 3)

    def test_idempotent(self):
        """بار دوم چیزی برای انجام ندارد و با ۰ تمام می‌شود."""
        self.assertEqual(self.run_script("--apply").returncode, 0)
        r = self.run_script("--apply")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("چیزی برای اصلاح نیست", r.stdout)
        self.assertIn("dist.prev-abaone* نیست", r.stdout)

    def test_refuses_dangerous_root(self):
        """ریشهٔ خطرناک (/ یا /root) رد می‌شود."""
        for bad in ("/", "/root", "/var"):
            r = subprocess.run(["bash", str(SCRIPT)], capture_output=True, text=True, timeout=30, env={**os.environ, "NM_ROOT": bad, "NM_SKIP_INSIGHT": "1"})
            self.assertEqual(r.returncode, 2, bad)
