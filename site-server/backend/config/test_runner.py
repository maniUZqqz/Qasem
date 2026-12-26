"""آزمون‌ها در /tmp هیچ ردپایی نگذارند.

مشکل (۱۴۰۵/۰۸/۲۳): حدود ۶۰ ماژولِ آزمون در لحظهٔ import (بالای فایل) `tempfile.mkdtemp()` می‌زدند و هیچ‌کدام پاک‌اش نمی‌کردند؛
هر اجرا — حتی فقط «پیدا کردنِ آزمون‌ها» — پوشه‌ای به‌جا می‌گذاشت. نتیجه: ۳۰۲۴ پوشه و ۳ گیگابایت در /tmp روی دیسکی که ۵ گیگ جا داشت
(نمونه‌اش ۵۴۶ پوشهٔ `nm-test-data-*` که هر کدام ۱۱۳ مگابایت از پوشهٔ motion را برمی‌داشتند).

راهِ درست‌تر از دست‌زدن به ۶۰ فایل (که بقیهٔ تیم‌ها هم هم‌زمان ویرایششان می‌کنند): این رانر یک پوشهٔ مخصوصِ هر اجرا می‌سازد
(`<tmp>/nm-testrun-<pid>-<تصادفی>`)، `tempfile.tempdir` و `TMPDIR` را روی آن می‌گذارد — پیش از آنکه آزمون‌ها import شوند —
و آخرِ اجرا (و با atexit اگر اجرا وسط بمیرد) همه‌اش را پاک می‌کند. هر `mkdtemp()` در هر آزمونی، حتی در زمانِ import، همان‌جا می‌افتد.
اجراهایی که با kill -9 مردند را اجرای بعدی (و `nm-tmp-sweep` شبانه) پاک می‌کند.

ماندنِ پوشه برای عیب‌یابی:  NM_KEEP_TEST_TMP=1 python manage.py test ...
"""
from __future__ import annotations

import atexit
import os
import shutil
import stat
import tempfile
from pathlib import Path

from django.test.runner import DiscoverRunner

RUN_PREFIX = "nm-testrun-"


def _pid_alive(pid: int) -> bool:
    """می‌گوید پردازشی با شناسهٔ `pid` هنوز زنده است یا نه (با os.kill(pid, 0)). True برای زنده (حتی
    اگر مالِ کاربرِ دیگر باشد)، False برای مرده یا pid نامعتبر.
    """
    if pid <= 0:
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True  # پروسه هست ولی مالِ کسِ دیگر است
    except OSError:
        return False
    return True


def _rmtree(path: str | Path) -> None:
    """حذفِ پوشه حتی اگر فایل‌های فقط‌خواندنی دارد (npm/git)."""

    def onerror(func, p, _exc):
        """کنترل‌کنندهٔ خطای حذفِ پوشه: دسترسیِ فایل را باز می‌کند و دوباره حذف می‌کند؛ اگر باز هم نشد
        بی‌صدا رد می‌شود (فقط برای پاک‌سازیِ موقتی).
        """
        try:
            os.chmod(p, stat.S_IWRITE | stat.S_IREAD | stat.S_IEXEC)
            func(p)
        except OSError:
            pass

    shutil.rmtree(path, onerror=onerror)


def sweep_stale(base: str | Path | None = None) -> int:
    """پوشه‌های اجراهای مرده (pid دیگر نیست) را پاک می‌کند؛ شمارِ پاک‌شده را برمی‌گرداند."""
    base = Path(base or tempfile.gettempdir())
    removed = 0
    try:
        entries = list(base.iterdir())
    except OSError:
        return 0
    for entry in entries:
        name = entry.name
        if not name.startswith(RUN_PREFIX) or entry.is_symlink() or not entry.is_dir():
            continue
        pid_text = name[len(RUN_PREFIX):].split("-", 1)[0]
        if pid_text.isdigit() and _pid_alive(int(pid_text)):
            continue
        _rmtree(entry)
        removed += 1
    return removed


# آزمون‌های خودکارِ سمتِ سایت که به گره، تنظیمات و دیتابیس کاری ندارند و هر بار یک حکم می‌دهند (فقط پردازنده می‌خواهند؛ با هم ۳۰ تا ۶۰ ثانیه)
SITE_ENGINES = ("img2code_engine", "brandchar_engine", "mascot_render", "design_offline", "site_styles_render")


def share_site_engines() -> None:
    """هر موتورِ SITE_ENGINES در کلِ این اجرا فقط یک بار واقعاً اجرا می‌شود و حکمِ «قبول»اش به آزمون‌های بعدی داده می‌شود.

    مشکل (۱۴۰۵/۱۰/۰۵): ده‌ها آزمونِ صف و گره «آزمونِ خودکارِ کامل» را راه می‌اندازند و هر کدام این موتورها را از نو اجرا می‌کرد؛
    فقط همان بیش از نیم ساعت از زمانِ آزمون‌های compute بود. حکمِ «رد» نگه داشته نمی‌شود، و صدا زدنِ مستقیمِ `test.virtual(ctx)`
    (آزمون‌های خودِ موتورها) یا جایگزینِ ساختگی (mock) همیشه همان را اجرا می‌کند.
    """
    import copy
    import dataclasses

    from apps.compute.selftests import runner

    real, memo = runner._step_virtual, {}

    def shared(t, r, ctx):
        """همان `_step_virtual` با حافظهٔ حکم برای موتورهای سمتِ سایت."""
        if t.key not in SITE_ENGINES:
            return real(t, r, ctx)
        key = (t.key, id(t.virtual))

        def once(c):
            """حکمِ نگه‌داشته‌شده، یا یک بار اجرای واقعی."""
            if key in memo:
                return copy.deepcopy(memo[key])
            v = t.virtual(c)
            if v.ok:
                memo[key] = copy.deepcopy(v)
            return v

        return real(dataclasses.replace(t, virtual=once), r, ctx)

    runner._step_virtual = shared


class NMTestRunner(DiscoverRunner):
    """DiscoverRunner + پوشهٔ موقتِ اختصاصیِ هر اجرا که آخرش پاک می‌شود."""

    _run_dir: str | None = None
    _saved_tempdir = None
    _saved_tmpdir_env: str | None = None
    _atexit_registered = False

    def _enter_tmp(self) -> str:
        """پیش از آزمون‌ها: پوشهٔ موقتِ اختصاصیِ این اجرا (nm-testrun-<pid>-…) را می‌سازد، بقایای
        اجراهای قدیمیِ مرده را جارو می‌کند، `tempfile.tempdir` و `TMPDIR` را به آن می‌برد.
        مسیرِ پوشه را برمی‌گرداند؛ اگر قبلاً ساخته شده باشد همان را.
        """
        if self._run_dir:
            return self._run_dir
        base = tempfile.gettempdir()
        sweep_stale(base)
        self._saved_tempdir = tempfile.tempdir
        self._saved_tmpdir_env = os.environ.get("TMPDIR")
        self._run_dir = tempfile.mkdtemp(prefix=f"{RUN_PREFIX}{os.getpid()}-", dir=base)
        tempfile.tempdir = self._run_dir
        os.environ["TMPDIR"] = self._run_dir  # زیرپروسه‌ها (ffmpeg، node، agent) هم همین‌جا بنویسند
        if not self._atexit_registered:
            atexit.register(self._leave_tmp)
            self._atexit_registered = True
        return self._run_dir

    def _leave_tmp(self) -> None:
        """پس از آزمون‌ها: `tempfile.tempdir`/`TMPDIR` را به حالتِ اول برمی‌گرداند و پوشهٔ موقتِ این
        اجرا را پاک می‌کند (مگر `NM_KEEP_TEST_TMP=1`).
        """
        run_dir, self._run_dir = self._run_dir, None
        if not run_dir:
            return
        tempfile.tempdir = self._saved_tempdir
        if self._saved_tmpdir_env is None:
            os.environ.pop("TMPDIR", None)
        else:
            os.environ["TMPDIR"] = self._saved_tmpdir_env
        if os.environ.get("NM_KEEP_TEST_TMP") == "1":
            print(f"\n[nm-test-runner] پوشهٔ موقت نگه داشته شد: {run_dir}")
            return
        _rmtree(run_dir)
        # ریشهٔ دادهٔ آزمون (settings: NM_DATA_DIR/MEDIA_ROOT/NM_LOG_DIR وقتی صادر نشده‌اند) کنارِ پوشهٔ اجرا می‌افتد
        root = Path(os.path.dirname(run_dir)) / f"{RUN_PREFIX}{os.getpid()}-root"
        if root.is_dir() and not root.is_symlink():
            _rmtree(root)

    def run_tests(self, test_labels, **kwargs):
        """اجرای آزمون‌ها با پوشهٔ موقتِ ایزوله: اول `_enter_tmp`، بعد اجرای معمولِ DiscoverRunner، و
        در پایان (حتی با خطا) پاک‌سازیِ فایل‌های جانبیِ دیتابیسِ آزمون و `_leave_tmp`.
        """
        share_site_engines()
        self._enter_tmp()  # پیش از کشفِ آزمون‌ها: کدِ سطحِ ماژول (mkdtemp در import) همین‌جا می‌افتد
        try:
            return super().run_tests(test_labels, **kwargs)
        finally:
            self._cleanup_test_db_sidecars()
            self._leave_tmp()

    @staticmethod
    def _cleanup_test_db_sidecars() -> None:
        """فایلِ آزمونِ SQLite را Django پاک می‌کند ولی -wal/-shm ِ بازمانده را نه."""
        try:
            from django.conf import settings

            name = settings.DATABASES["default"].get("TEST", {}).get("NAME")
        except Exception:  # noqa: BLE001
            return
        if not name:
            return
        if os.environ.get("NM_TEST_DB"):    # پایگاهِ آماده‌ای که سازنده‌اش خودش نگه می‌دارد یا پاک می‌کند (settings: NM_TEST_DB)
            return
        for suffix in ("", "-wal", "-shm", "-journal"):
            try:
                os.remove(f"{name}{suffix}")
            except OSError:
                pass
