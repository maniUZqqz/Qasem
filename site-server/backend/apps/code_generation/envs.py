# -*- coding: utf-8 -*-
"""محیطِ پایتونِ جدا برای هر پروژه (idea.md §۸: «نصبِ وابستگی‌ها در محیطِ ایزوله»).

پروژه‌های ساختهٔ استودیو همان venv ِ استودیو را کافی دارند (Django + Pillow).
پروژهٔ واردشده ممکن است بسته‌های دیگری بخواهد ⇒ دکمهٔ «نصبِ وابستگی‌ها» یک
`.venv` داخلِ پوشهٔ همان پروژه می‌سازد و requirements.txt را در آن نصب می‌کند.
از آن به بعد check/migrate/پیش‌نمایشِ آن پروژه با همان .venv اجرا می‌شود.
"""
# ── نقشهٔ فایل (خودکار؛ با تغییرِ ساختار به‌روز کنید) ──
# اجزای اصلی: python_for، has_own_env، status، log_tail، install
# توسط: code_generation.preview_runner، code_generation.services، project_importer.api، projects.api
# آزمون‌ها: projects.tests_builder
import os
import subprocess
import sys
import threading

LOG = '.studio-deps.log'
STATUS = '.studio-deps.status'


def _venv_bin(root, name):
    """مسیرِ پایتون/pip ِ .venv — لینوکس bin/، ویندوز Scripts/*.exe"""
    if os.name == 'nt':
        return os.path.join(root, '.venv', 'Scripts', name + '.exe')
    return os.path.join(root, '.venv', 'bin', name)


def python_for(project):
    """مسیرِ پایتونِ venv ِ اختصاصیِ پروژه (در نبودِ venv، پایتونِ خودِ سایت).
    ورودی: project.
    """
    py = _venv_bin(str(project.path), 'python')
    return py if os.path.exists(py) else sys.executable


def has_own_env(project):
    """آیا پروژه venv ِ اختصاصیِ خودش را دارد؟
    ورودی: project؛ خروجی: نتیجهٔ exists.
    برمی‌گرداند: os.path.exists (_venv_bin (str (project.path), 'python'))
    """
    return os.path.exists(_venv_bin(str(project.path), 'python'))


def status(project):
    """وضعِ نصبِ وابستگی‌های پروژه (فایلِ وضعیت) را می‌خواند؛ خطا ⇒ مقدارِ پیش‌فرض.
    ورودی: project؛ خروجی: نتیجهٔ strip | str.
    """
    try:
        with open(os.path.join(str(project.path), STATUS), encoding='utf-8') as fh:
            return fh.read().strip()
    except OSError:
        return ''


def log_tail(project, n=6000):
    """آخرین n نویسهٔ لاگِ نصبِ وابستگی‌ها؛ نبودِ لاگ ⇒ رشتهٔ خالی.
    ورودی: project، n = 6000؛ خروجی: str.
    """
    try:
        with open(os.path.join(str(project.path), LOG), encoding='utf-8', errors='replace') as fh:
            return fh.read()[-n:]
    except OSError:
        return ''


def _set(project, value):
    """وضعِ نصب را در فایلِ وضعیتِ پروژه می‌نویسد.
    ورودی: project، value.
    """
    with open(os.path.join(str(project.path), STATUS), 'w', encoding='utf-8') as fh:
        fh.write(value)


def install(project, sync=False):
    """ساختِ .venv + نصبِ requirements.txt در پس‌زمینه."""
    root = str(project.path)
    if status(project) == 'running':
        return False
    _set(project, 'running')

    def job():
        """کارِ نصبِ وابستگی‌ها در نخِ پس‌زمینه: venv می‌سازد و بسته‌ها را نصب می‌کند و لاگ را می‌نویسد.
        اثر: نوشتن/حذفِ فایل یا پوشه؛ اجرای برنامهٔ بیرونی (pip، python)؛ فراخوانی‌ها:
        log.flush، subprocess.run، run، _set، _venv_bin.
        """
        with open(os.path.join(root, LOG), 'w', encoding='utf-8') as log:
            def run(cmd, timeout):
                """یک فرمان را با مهلت اجرا می‌کند و خروجی‌اش را در لاگِ نصب می‌نویسد.
                ورودی: cmd، timeout؛ خروجی: bool.
                اثر: اجرای برنامهٔ بیرونی؛ فراخوانی‌ها: log.flush، subprocess.run.
                """
                log.write('$ %s\n' % ' '.join(cmd))
                log.flush()
                r = subprocess.run(cmd, cwd=root, stdout=log, stderr=subprocess.STDOUT, timeout=timeout)
                log.write('\n[خروجی: %d]\n' % r.returncode)
                log.flush()
                return r.returncode == 0
            try:
                ok = run([sys.executable, '-m', 'venv', '.venv'], 300)
                pip = [_venv_bin(root, 'python'), '-m', 'pip']    # ویندوز pip.exe را برای ارتقای خودش نمی‌پذیرد
                ok = ok and run(pip + ['install', '--upgrade', 'pip', 'wheel'], 600)
                if os.path.exists(os.path.join(root, 'requirements.txt')):
                    ok = ok and run(pip + ['install', '-r', 'requirements.txt'], 1800)
                else:
                    log.write('requirements.txt نبود ⇒ فقط Django نصب می‌شود.\n')
                    ok = ok and run(pip + ['install', 'Django>=4.2,<5.1', 'Pillow'], 900)
                _set(project, 'ok' if ok else 'failed')
            except Exception as exc:  # noqa
                log.write('\nخطا: %r\n' % exc)
                _set(project, 'failed')

    if sync:
        job()
    else:
        threading.Thread(target=job, daemon=True, name='deps-%s' % project.slug).start()
    return True
