"""چرخشِ رمزِ مدیر (۱۲/۰۵، P1-14): رمزِ تازه فقط در فایلِ ۶۰۰ بیرون از درختِ پروژه نوشته می‌شود و چاپ نمی‌شود؛ فایلِ قدیمیِ داخلِ پوشهٔ داده پاک می‌شود."""
import io
import os
import stat
import tempfile
from pathlib import Path

from django.contrib.auth.models import User
from django.core.management import CommandError, call_command
from django.test import TestCase, override_settings


class RotateAdminPasswordTests(TestCase):
    """رمز عوض می‌شود، فایل ۶۰۰ است، چیزی چاپ نمی‌شود، مسیرِ داخلِ درخت رد می‌شود."""

    def test_rotate_writes_a_private_file_and_never_prints_the_password(self):
        """رمزِ تازه کار می‌کند؛ فایل دسترسیِ ۶۰۰؛ خروجی فقط مسیر؛ --remove-legacy فایلِ قدیمیِ پوشهٔ داده را پاک می‌کند."""
        User.objects.create_superuser("admin", "a@example.test", "old-password")
        with tempfile.TemporaryDirectory() as secrets_dir, tempfile.TemporaryDirectory() as data_dir:
            legacy = Path(data_dir) / "admin-password.txt"
            legacy.write_text("old-plaintext\n")
            out_file = Path(secrets_dir) / "sub" / "admin-password.txt"
            buf = io.StringIO()
            with override_settings(NM_DATA_DIR=data_dir):
                os.environ["NM_DATA_DIR"] = data_dir
                try:
                    call_command("nm_rotate_admin_password", "--out", str(out_file), "--remove-legacy", stdout=buf)
                finally:
                    os.environ.pop("NM_DATA_DIR", None)
            pw = out_file.read_text().strip()
            self.assertGreaterEqual(len(pw), 16)
            self.assertNotIn(pw, buf.getvalue())
            self.assertIn(str(out_file), buf.getvalue())
            self.assertTrue(User.objects.get(username="admin").check_password(pw))
            self.assertFalse(User.objects.get(username="admin").check_password("old-password"))
            if os.name != "nt":
                self.assertEqual(stat.S_IMODE(out_file.stat().st_mode), 0o600)
            self.assertFalse(legacy.exists())

    def test_refuses_a_path_inside_the_project_and_a_missing_user(self):
        """فایلِ رمز داخلِ درختِ پروژه ⇒ CommandError؛ کاربرِ ناموجود ⇒ CommandError (ساخته نمی‌شود)."""
        from django.conf import settings

        with self.assertRaises(CommandError):
            call_command("nm_rotate_admin_password", "--out", str(Path(settings.BASE_DIR) / "x" / "pw.txt"))
        with tempfile.TemporaryDirectory() as d, self.assertRaises(CommandError):
            call_command("nm_rotate_admin_password", "--user", "nobody", "--out", str(Path(d) / "pw.txt"))
        self.assertFalse(User.objects.filter(username="nobody").exists())
