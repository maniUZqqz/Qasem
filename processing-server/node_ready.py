"""آمادگیِ گره برای یک نوعِ کار (عاملِ ۲٫۴۶، سخت‌سازیِ تولید ۱۴۰۵/۰۹/۲۹).

Production hardening of the processing node: «the node is not ready for this kind» is not the job's fault.

* ``EnvBlocks`` — when a service cannot start / its models are missing or still downloading, the agent hands the job back
  WITHOUT charging an attempt (meta ``node_not_ready``) and blocks that job kind on THIS node for a while. The block goes to the
  site in the heartbeat (``caps["env_blocked"] = {kind: {"until", "why"}}``) so the site gives the kind to another capable node (or
  keeps it queued) instead of handing it back here every few seconds. Blocks expire by themselves.
* ``models_incomplete(lines)`` — the audio servers print ``NM_MODELS_INCOMPLETE`` (and exit with code 3) when their weights are
  not complete; the agent then starts the node-level model download (respecting the download window / manual setting).
* ``system_disk_free_gb()`` — free space of the system drive (C: on Windows), next to the data drive the agent already reports:
  Windows updates, the page file and temp folders all live on C:, and a full C: stops the node even when the data drive has room.

Pure helpers (no import of agent.py) so the tests run on any machine.
"""
import os
import shutil
import threading
import time

#: how long a kind stays blocked on this node after «not ready» (seconds); the agent may give its own wait per failure
DEFAULT_BLOCK_S = 600
MAX_BLOCK_S = 6 * 3600
MARKER = "NM_MODELS_INCOMPLETE"


class EnvBlocks:
    """فهرستِ «این نوعِ کار فعلاً روی این گره نه» با زمانِ پایان؛ امن برای چند رشته.

    متدها: block, clear, active, caps.
    """

    def __init__(self, clock=time.time):
        """سازنده: clock (تابعِ زمان، برای آزمون) را نگه می‌دارد. ورودی: clock؛ خروجی: ندارد."""
        self._clock = clock
        self._lock = threading.Lock()
        self._rows = {}

    def block(self, kind, why, wait_s=DEFAULT_BLOCK_S):
        """نوعِ kind را تا wait_s ثانیه روی این گره می‌بندد (بلندتر از قبلی ⇒ تمدید). ورودی: kind، why (متنِ فارسی)، wait_s؛
        خروجی: زمانِ پایان (epoch)."""
        wait_s = max(30, min(int(wait_s or DEFAULT_BLOCK_S), MAX_BLOCK_S))
        until = self._clock() + wait_s
        with self._lock:
            old = self._rows.get(kind)
            if old and old["until"] > until:
                until = old["until"]
            self._rows[kind] = {"until": until, "why": str(why or "")[:240]}
        return until

    def clear(self, kind=None):
        """بستنِ kind (یا همه، با None) را برمی‌دارد؛ مثلاً وقتی مدل‌ها کامل شد. ورودی: kind؛ خروجی: ندارد."""
        with self._lock:
            if kind is None:
                self._rows.clear()
            else:
                self._rows.pop(kind, None)

    def active(self, kind):
        """آیا kind الان بسته است؟ ورودی: kind؛ خروجی: dict ردیف یا None."""
        now = self._clock()
        with self._lock:
            row = self._rows.get(kind)
            if row and row["until"] <= now:
                self._rows.pop(kind, None)
                return None
            return dict(row) if row else None

    def caps(self):
        """برای heartbeat: {kind: {"until": ثانیهٔ epoch (عدد صحیح), "why": متن}} فقط بسته‌های زنده. خروجی: dict."""
        now = self._clock()
        with self._lock:
            for k in [k for k, r in self._rows.items() if r["until"] <= now]:
                self._rows.pop(k, None)
            return {k: {"until": int(r["until"]), "why": r["why"]} for k, r in self._rows.items()}


def models_incomplete(lines):
    """آیا خروجیِ یک سرورِ صوتی می‌گوید «مدل‌ها کامل نیست»؟ ورودی: فهرستِ خط‌های لاگ؛ خروجی: bool."""
    return any(MARKER in (ln or "") for ln in (lines or []))


def system_disk_free_gb(path=None):
    """فضای آزادِ درایوِ سیستم (ویندوز: SystemDrive، معمولاً C:؛ جاهای دیگر /) به گیگابایت با یک رقمِ اعشار؛ خطا ⇒ None.

    ورودی: path (برای آزمون)؛ خروجی: float | None.
    """
    if path is None:
        path = (os.environ.get("SystemDrive") or "C:") + "\\" if os.name == "nt" else "/"
    try:
        return round(shutil.disk_usage(path).free / 1e9, 1)
    except OSError:
        return None


def system_drive_name():
    """نامِ درایوِ سیستم برای نمایش ("C:" یا "/"). خروجی: str."""
    return (os.environ.get("SystemDrive") or "C:") if os.name == "nt" else "/"


#: a weight file smaller than this is a broken / interrupted download, not a model (2.47)
MIN_WEIGHT_BYTES = 1 << 20
WEIGHT_EXTS = (".safetensors", ".bin", ".ckpt", ".pt", ".pth", ".gguf", ".onnx")


def weights_complete(paths, min_bytes=MIN_WEIGHT_BYTES):
    """آیا همهٔ فایل‌های لازمِ یک موتور واقعاً کامل‌اند؟ (۲٫۴۷، مسیریابیِ پیش‌دستانه)

    هر فایل باید باشد؛ فایلِ وزن (WEIGHT_EXTS) باید دست‌کم min_bytes باشد و کنارش «.part» ِ دانلودِ نیمه‌کاره نباشد.
    ورودی: paths (مسیرهای کامل)، min_bytes؛ خروجی: bool.
    """
    for p in paths or []:
        if not os.path.isfile(p):
            return False
        if p.lower().endswith(WEIGHT_EXTS):
            if os.path.isfile(p + ".part"):
                return False
            try:
                if os.path.getsize(p) < min_bytes:
                    return False
            except OSError:
                return False
    return True
