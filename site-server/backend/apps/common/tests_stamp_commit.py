"""آزمونِ `bump-version.sh --stamp-commit` و رفتارِ `git-autopush.sh` برای هشِ کامیت در `/api/v1/version/` (بازبینیِ دورِ ششم: «یک کامیت عقب»).

مشکل: `build.json` پیش از کامیتِ آینه نوشته می‌شد و هشِ کامیتِ قبلی را می‌گرفت؛ پس `/api/v1/version/` پس از هر استقرار یکی از HEAD گیت‌هاب عقب بود.
راه‌حل: بعد از push موفق، `--stamp-commit <HEAD>` فقط فیلدِ commit ِ build.json ِ سرور را عوض می‌کند (نسخه و تاریخ دست‌نخورده)، و نسخهٔ build.json در آینهٔ عمومی
همیشه commit ِ خالی دارد (وگرنه هر push یک کامیتِ تازهٔ بی‌پایان می‌ساخت).
اسکریپت‌های bash فقط روی لینوکس اجرا می‌شوند؛ همه‌چیز در پوشهٔ موقتِ آزمون است و به سرور، گیت یا شبکه دست نمی‌زند.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from django.test import SimpleTestCase

DEPLOY = Path(__file__).resolve().parents[3] / "deploy" / "nm"
BUMP, AUTOPUSH = DEPLOY / "bump-version.sh", DEPLOY / "git-autopush.sh"
POSIX = sys.platform != "win32" and shutil.which("bash") is not None and shutil.which("sed") is not None


@unittest.skipUnless(POSIX, "bash و sed لازم است (لینوکس)")
class StampCommitTests(SimpleTestCase):
    """`--stamp-commit` روی یک ریشهٔ موقتِ دارای VERSION و build.json."""

    def setUp(self):
        """ریشهٔ موقت با نسخهٔ 4.02 و build.json ِ دارای کامیتِ قدیمی."""
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        (self.root / "VERSION").write_text("4.02\n", encoding="utf-8")
        self.build = self.root / "build.json"
        self.build.write_text('{"version": "4.02", "built_at": "2026-12-06T08:53:52Z", "commit": "6fd0b0f"}\n', encoding="utf-8")

    def run_bump(self, *args: str) -> subprocess.CompletedProcess:
        """bump-version.sh را روی ریشهٔ موقت اجرا می‌کند (خروجیِ هر دو کانال برای پیام‌ها)."""
        env = {**os.environ, "NM_ROOT": str(self.root), "NM_VERSION_REPO": str(self.root / "no-repo"), "NM_VERSION_STATE": str(self.root / "state")}
        return subprocess.run(["bash", str(BUMP), *args], capture_output=True, text=True, timeout=60, env=env)

    def test_stamp_changes_only_commit(self):
        """هشِ تازه نوشته می‌شود؛ نسخه، تاریخِ ساخت و فایلِ VERSION دست‌نخورده‌اند و JSON معتبر می‌ماند."""
        r = self.run_bump("--stamp-commit", "08aff06", "--quiet")
        self.assertEqual(r.returncode, 0, r.stderr)
        data = json.loads(self.build.read_text(encoding="utf-8"))
        self.assertEqual(data, {"version": "4.02", "built_at": "2026-12-06T08:53:52Z", "commit": "08aff06"})
        self.assertEqual((self.root / "VERSION").read_text(encoding="utf-8").strip(), "4.02")

    def test_stamp_ignores_junk_and_other_versions(self):
        """هشِ غیرِ هگز یا خالی، build.json ِ نسخهٔ دیگر و نبودِ build.json ⇒ بی‌اثر و با کدِ ۰."""
        before = self.build.read_text(encoding="utf-8")
        for junk in ("zzz", "", "abc", "not-a-hash!"):  # کوتاه‌تر از ۷ رقمِ هگز یا بی‌رقمِ هگز ⇒ بی‌اثر؛ هشِ خالی هرگز نباید نسخه را بالا ببرد
            r = self.run_bump("--stamp-commit", junk)
            self.assertEqual(r.returncode, 0, junk)
            self.assertEqual(self.build.read_text(encoding="utf-8"), before, junk)
        self.assertEqual(json.loads(self.build.read_text(encoding="utf-8"))["version"], "4.02")
        (self.root / "VERSION").write_text("4.03\n", encoding="utf-8")  # build.json مالِ 4.02 است
        r = self.run_bump("--stamp-commit", "abc1234")
        self.assertEqual(r.returncode, 0)
        self.assertEqual(self.build.read_text(encoding="utf-8"), before)
        self.build.unlink()
        self.assertEqual(self.run_bump("--stamp-commit", "abc1234").returncode, 0)
        self.assertFalse(self.build.exists())

    def test_stamp_does_not_bump_version(self):
        """هرگز نسخه را بالا نمی‌برد (برخلافِ --if-changed)."""
        self.run_bump("--stamp-commit", "abc1234", "--quiet")
        self.assertEqual(self.run_bump("--show").stdout.strip(), "4.02")

    def test_syntax_of_both_scripts(self):
        """هر دو اسکریپت نحوِ درستِ bash و بدونِ CRLF دارند."""
        for script in (BUMP, AUTOPUSH):
            self.assertNotIn("\r", script.read_text(encoding="utf-8"))
            self.assertEqual(subprocess.run(["bash", "-n", str(script)], capture_output=True, text=True).returncode, 0, script.name)

    def test_autopush_blanks_commit_in_mirror_and_stamps_after_push(self):
        """متنِ `git-autopush.sh`: build.json ِ آینه commit ِ خالی می‌گیرد (عبارتِ sed همان‌جا اجرا می‌شود) و `--stamp-commit` بعد از push می‌آید، نه پیش از آن."""
        text = AUTOPUSH.read_text(encoding="utf-8")
        m = re.search(r"sed -i -E '([^']+)' \"\$REPO/site-server/build\.json\"", text)
        self.assertIsNotNone(m, "عبارتِ sed برای خالی‌کردنِ commit در آینه نیست")
        mirror = self.root / "mirror.json"
        mirror.write_text(self.build.read_text(encoding="utf-8"), encoding="utf-8")
        subprocess.run(["sed", "-i", "-E", m.group(1), str(mirror)], check=True)
        self.assertEqual(json.loads(mirror.read_text(encoding="utf-8"))["commit"], "")
        self.assertEqual(json.loads(mirror.read_text(encoding="utf-8"))["version"], "4.02")
        self.assertIn("--stamp-commit", text)
        self.assertGreater(text.index('--stamp-commit "$(git rev-parse'), text.index("if git push -q"), "مُهرِ کامیت باید بعد از push بیاید")
