"""آزمونِ «ساخت‌های سایت و پنل هرگز در آینهٔ عمومی نمی‌مانند» (`deploy/nm/git-autopush.sh`) و مسیرِ `/favicon.ico` در سایتِ عمومی (دورِ دومِ لفت‌اوور).

ماجرا: autopush فقط `website/.next/` را کنار می‌گذاشت، پس هر پوشهٔ برادر مثلِ `.next.prev-lofix-nm` یا `.next.failed-lofix-nm` (صدها مگابایتِ خروجیِ ساخت، از جمله پاسخ‌های
fetch-cache) با کامیتِ بعدی به GitHubِ عمومی می‌رفت. اصلاح: استثنای `website/.next*` و `frontend/dist.*`، و پاک‌سازیِ صریحِ آینه (چون rsync بدونِ `--delete-excluded`
چیزِ مستثنی را از مقصد پاک نمی‌کند).
همه‌چیز در پوشهٔ موقتِ آزمون است: ریشهٔ ساختگی، آینهٔ ساختگی و مخزنِ راه‌دورِ محلی (bare)؛ به گیتِ واقعی، شبکه، سرور یا GitHub دست نمی‌زند.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from django.test import SimpleTestCase

ROOT = Path(__file__).resolve().parents[3]
AUTOPUSH = ROOT / "deploy" / "nm" / "git-autopush.sh"
FAVICON_ROUTE = ROOT / "website" / "app" / "favicon.ico" / "route.ts"
TOOLS = all(shutil.which(t) for t in ("bash", "git", "rsync", "sed", "find"))
POSIX = sys.platform != "win32" and TOOLS


def _write(path: Path, text: str = "x\n") -> None:
    """فایل (و پوشه‌های والدش) را می‌سازد؛ برای ساختنِ درختِ ساختگی."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


class AutopushTextTests(SimpleTestCase):
    """بررسیِ متنِ اسکریپت و مسیرِ favicon؛ روی هر سیستمی اجرا می‌شود."""

    def test_exclude_patterns_cover_every_build_folder(self):
        """فهرستِ استثناها `website/.next*` و `frontend/dist.*` را دارد و استثنای تنگِ قدیمیِ `website/.next/` تنها نیست."""
        text = AUTOPUSH.read_text(encoding="utf-8")
        self.assertIn("--exclude='website/.next*'", text)
        self.assertIn("--exclude='frontend/dist.*'", text)
        self.assertNotIn("--exclude='website/.next/'", text)
        self.assertNotIn("\r", text)

    def test_mirror_cleanup_lines_exist(self):
        """پاک‌سازیِ صریحِ آینه (find روی فرزندانِ مستقیمِ website و frontend در REPO) هست و پیش از `git add` می‌آید."""
        text = AUTOPUSH.read_text(encoding="utf-8")
        self.assertRegex(text, r'find "\$REPO/site-server/website" -maxdepth 1 -name \'\.next\*\' -exec rm -rf')
        self.assertRegex(text, r'find "\$REPO/site-server/frontend" -maxdepth 1 -name \'dist\.\*\' -exec rm -rf')
        self.assertLess(text.index("-name '.next*'"), text.index("git add -A"), "پاک‌سازی باید پیش از git add باشد")

    def test_favicon_route_is_force_dynamic(self):
        """مسیرِ `/favicon.ico` پویا اعلام شده تا Next.js برایش «Failed to update prerender cache» ننویسد؛ و هنوز به /icon ریدایرکت می‌کند."""
        text = FAVICON_ROUTE.read_text(encoding="utf-8")
        self.assertRegex(text, r'export const dynamic = "force-dynamic"\s*;')
        self.assertIn('Location: "/icon"', text)
        self.assertIn("308", text)


@unittest.skipUnless(POSIX, "bash/git/rsync/sed/find لازم است (لینوکس)")
class AutopushMirrorRunTests(SimpleTestCase):
    """اجرای واقعیِ یک نسخهٔ کپی‌شدهٔ اسکریپت روی ریشه/آینه/راه‌دورِ ساختگی."""

    def setUp(self):
        """ریشهٔ ساختگی با ساخت‌های سایت و پنل، آینه‌ای که پیش‌تر زباله در آن کامیت شده، و یک مخزنِ راه‌دورِ محلی؛ اسکریپت با sed به این مسیرها بسته می‌شود."""
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        t = Path(self.tmp.name)
        self.src, self.mirror, self.remote = t / "src", t / "mirror", t / "remote.git"
        # ریشهٔ ساختگی: کدِ واقعی + ساخت‌هایی که نباید بروند
        for rel in ("website/app/page.tsx", "website/app/keep-me.tsx", "frontend/src/main.tsx", "backend/app.py", "processing/agent.py", "deploy/nm/note.txt"):
            _write(self.src / rel)
        for rel in ("website/.next/BUILD_ID", "website/.next.prev-lofix-nm/server/app.js", "website/.next.failed-lofix-nm/cache/fetch-cache/x",
                    "website/.next.prev-other/a", "frontend/dist/index.html", "frontend/dist.prev-abc/a.js", "frontend/dist.weird/b.js", "frontend/dist.new2/c.js",
                    "backend/.env"):
            _write(self.src / rel)
        # آینه: مثلِ وضعِ واقعی، زباله از اجراهای پیشین در آن کامیت شده است
        self.mirror.mkdir()
        self.git("init", "-q", "-b", "main", cwd=self.mirror)
        self.git("init", "-q", "--bare", "-b", "main", str(self.remote), cwd=t)
        self.git("remote", "add", "origin", str(self.remote), cwd=self.mirror)
        for rel in ("site-server/website/.next.prev-lofix-nm/old.js", "site-server/website/.next.failed-lofix-nm/old.js", "site-server/website/.next.prev-nmtw/old.js",
                    "site-server/frontend/dist.weird/old.js", "site-server/website/app/keep-me.tsx"):
            _write(self.mirror / rel)
        self.git("add", "-A", cwd=self.mirror)
        self.git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "junk already pushed", cwd=self.mirror)
        self.git("push", "-q", "-u", "origin", "main", cwd=self.mirror)
        # نسخهٔ اسکریپت با مسیرهای آزمون؛ خطِ push به chagher (مخزنِ واقعیِ دیگر) حذف می‌شود
        text = AUTOPUSH.read_text(encoding="utf-8")
        text = re.sub(r"(?m)^SRC=.*$", f"SRC={self.src}", text, count=1)
        text = re.sub(r"(?m)^REPO=.*$", f"REPO={self.mirror}", text, count=1)
        text = re.sub(r"(?m)^REMOTE=.*$", f"REMOTE={self.remote}", text, count=1)
        text = "\n".join(line for line in text.splitlines() if "chagher-git-autopush.sh" not in line) + "\n"
        self.script = t / "autopush-test.sh"
        self.script.write_text(text, encoding="utf-8")

    def git(self, *args: str, cwd: Path) -> str:
        """یک فرمانِ git را در cwd اجرا می‌کند و خروجی را برمی‌گرداند (خطا ⇒ استثنا)."""
        return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=True, timeout=120).stdout

    def run_script(self, msg: str = "test push") -> subprocess.CompletedProcess:
        """اسکریپتِ آزمایشی را اجرا می‌کند (HOME موقت تا به تنظیماتِ گیتِ سرور وابسته نباشد)."""
        env = {**os.environ, "HOME": self.tmp.name}
        return subprocess.run(["bash", str(self.script), msg], capture_output=True, text=True, timeout=180, env=env)

    def tracked(self) -> list[str]:
        """فهرستِ فایل‌های ردیابی‌شدهٔ آینه (HEAD)."""
        return self.git("ls-tree", "-r", "--name-only", "HEAD", cwd=self.mirror).splitlines()

    def test_build_folders_are_removed_from_the_mirror_and_not_pushed(self):
        """زبالهٔ قدیمی از آینه (و از راه‌دور) می‌رود، ساخت‌های تازه نمی‌روند و کدِ واقعی می‌ماند."""
        r = self.run_script()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("pushed to origin/main", r.stdout)
        files = self.tracked()
        junk = [f for f in files if re.search(r"(^|/)(\.next[^/]*|dist\.[^/]+)/", f)]
        self.assertEqual(junk, [], f"زباله در آینه ماند: {junk}")
        for keep in ("site-server/website/app/page.tsx", "site-server/website/app/keep-me.tsx", "site-server/frontend/src/main.tsx",
                     "site-server/backend/app.py", "processing-server/agent.py", "site-server/deploy/nm/note.txt", "README.md"):
            self.assertIn(keep, files, keep)
        self.assertNotIn("site-server/backend/.env", files)
        self.assertEqual(self.git("rev-parse", "HEAD", cwd=self.mirror), self.git("--git-dir", str(self.remote), "rev-parse", "main", cwd=self.mirror),
                         "راه‌دور باید با HEAD یکی باشد")
        remote_files = self.git("--git-dir", str(self.remote), "ls-tree", "-r", "--name-only", "main", cwd=self.mirror).splitlines()
        self.assertEqual([f for f in remote_files if ".next" in f or "/dist." in f], [])
        self.assertTrue((self.src / "website/.next.prev-lofix-nm/server/app.js").exists(), "ریشهٔ اجرا نباید دست بخورد")

    def test_second_run_has_nothing_to_commit(self):
        """اجرای دوباره بی‌تغییر است (idempotent) و هیچ زباله‌ای برنمی‌گردد."""
        self.assertEqual(self.run_script().returncode, 0)
        r2 = self.run_script("again")
        self.assertEqual(r2.returncode, 0, r2.stdout + r2.stderr)
        self.assertIn("nothing to commit", r2.stdout)
        self.assertEqual([f for f in self.tracked() if ".next" in f or "/dist." in f], [])
