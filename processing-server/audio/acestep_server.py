"""موسیقیِ پس‌زمینه با ACE-Step 1.5 از راهِ REST API خودش.

Background music: ACE-Step 1.5 (MIT; its output may be used commercially) through its own REST API.

Run by agent.py inside venvs\\acestep (Download-Models.bat makes it):

    venvs\\acestep\\Scripts\\python.exe audio\\acestep_server.py --port 5642

This only prepares ACE-Step's own API server (acestep/api_server.py, as its start_api_server.bat does) for this
node: the checkpoints downloaded into models\\acestep\\checkpoints, no 5Hz language model (instrumental beds do
not need it and it would take 4 GB more of VRAM), no flash-attention (no Windows wheel for Python 3.12), no
automatic downloads, and the models load at start-up so an open port means "ready". The agent then speaks the
documented API: POST /release_task, POST /query_result, GET /v1/audio?path=..., GET /health.
The process exits with the agent (--parent-pid), like the other GPU workers.

agent 2.46 (production hardening, 1405/09/29):
  * the models and vendor\\ code are looked up in the node's DATA folder (--home, else NM_DATA set by the agent), with the code
    folder only as the old fallback - no junction <code>\\vendor -> <data>\\vendor is needed any more (an old junction still works);
  * nothing is downloaded inside a customer job: ACE-Step's own "main model" check also wants the 5 Hz language model (4 GB) that
    instrumental beds never load (ACESTEP_INIT_LLM=false), so it started a multi-GB download on the first job. The check is narrowed
    to the three parts we load, and any download ACE-Step would still start is refused: the server exits with code 3 and the line
    "NM_MODELS_INCOMPLETE ..." - the agent then hands the job back without charging an attempt and the node downloads the models as
    a node-level task (in its download window). NM_ACESTEP_ALLOW_DOWNLOAD=1 restores ACE-Step's own downloads (manual use only).
"""
import argparse
import os
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import parent_alive  # noqa: E402

CODE_HOME = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
#: the checkpoint folders this server really loads (no 5 Hz LM: ACESTEP_INIT_LLM=false)
NEEDED_PARTS = ("acestep-v15-turbo", "vae", "Qwen3-Embedding-0.6B")
#: exit code «models incomplete - download them outside the job» (the agent reads it, and the NM_MODELS_INCOMPLETE line)
EXIT_MODELS_INCOMPLETE = 3
WEIGHT_FILES = ("model.safetensors", "model.safetensors.index.json", "pytorch_model.bin", "pytorch_model.bin.index.json",
                "diffusion_pytorch_model.safetensors")


def resolve_home(explicit=None, env=None, code_home=CODE_HOME):
    """پوشه‌ای که vendor\\ACE-Step-1.5 و models\\acestep در آن است را پیدا می‌کند: اول --home، بعد NM_DATA (پوشهٔ داده‌ی گره)،
    آخر پوشهٔ کد (رفتارِ قدیمی). اولین نامزدی که کدِ ACE-Step را دارد برنده است؛ هیچ‌کدام ⇒ اولین نامزد (تا پیامِ «missing»
    مسیرِ درست را بگوید).

    ورودی: explicit (مقدارِ --home یا None)، env (دیکشنریِ محیط؛ پیش‌فرض os.environ)، code_home؛ خروجی: str.
    """
    env = os.environ if env is None else env
    cands = []
    for c in (explicit, env.get("NM_DATA"), code_home):
        c = (c or "").strip().strip('"')
        if c and c not in cands:
            cands.append(c)
    for c in cands:
        if os.path.isfile(os.path.join(c, "vendor", "ACE-Step-1.5", "acestep", "api_server.py")):
            return c
    return cands[0] if cands else code_home


def has_weights(folder):
    """آیا این پوشهٔ چک‌پوینت دست‌کم یک فایلِ وزن دارد (همان قاعدهٔ خودِ ACE-Step)؟ ورودی: مسیر؛ خروجی: bool."""
    return any(os.path.isfile(os.path.join(folder, f)) for f in WEIGHT_FILES)


def missing_parts(checkpoints):
    """کدام بخش‌های لازم (NEEDED_PARTS) وزن ندارند. ورودی: پوشهٔ checkpoints؛ خروجی: list[str]."""
    return [p for p in NEEDED_PARTS if not has_weights(os.path.join(checkpoints, p))]


def _link_dir(link, target):
    """پوشهٔ link را پیوندی به target می‌سازد (ویندوز: junction بی‌نیاز به مدیر؛ جاهای دیگر symlink). خروجی: bool موفقیت."""
    try:
        if sys.platform.startswith("win"):
            import subprocess

            r = subprocess.run(["cmd", "/d", "/c", "mklink", "/J", link, target], capture_output=True, timeout=30)
            return r.returncode == 0 and os.path.isdir(link)
        os.symlink(target, link, target_is_directory=True)
        return True
    except Exception:  # noqa: BLE001
        return False


def link_checkpoints(repo, root):
    """API ِ ACE-Step چک‌پوینت‌ها را همیشه از <repo>\\checkpoints می‌خواند (project_root ِ ثابتِ خودش)، ولی دانلودِ NM آن‌ها را در
    models\\acestep\\checkpoints می‌گذارد. این‌جا بخش‌های لازمی که در repo وزن ندارد ولی در models کامل است با پیوند در دسترس
    می‌شوند (نبودِ کلِ پوشه ⇒ یک پیوند به کلِ پوشه). پوشهٔ بی‌وزن (دانلودِ نیمه‌کارهٔ خودِ ACE-Step) هرگز پاک نمی‌شود: با پسوندِ
    «.nm-incomplete-<زمان>» کنار می‌رود؛ پیوندِ شکسته فقط خودِ پیوند برداشته می‌شود.

    ورودی: repo (vendor\\ACE-Step-1.5)، root (models\\acestep)؛ خروجی: مسیرِ checkpoints ِ مؤثر (همان که ACE-Step می‌خواند).
    """
    eff = os.path.join(repo, "checkpoints")
    ours = os.path.join(root, "checkpoints")
    if not os.path.isdir(ours) or os.path.normcase(os.path.abspath(eff)) == os.path.normcase(os.path.abspath(ours)):
        return eff
    if not os.path.exists(eff):
        if _link_dir(eff, ours):
            print("[acestep] linked %s -> %s" % (eff, ours), flush=True)
        return eff
    for part in missing_parts(eff):
        src = os.path.join(ours, part)
        dst = os.path.join(eff, part)
        if not has_weights(src):
            continue
        if os.path.lexists(dst) and not os.path.exists(dst):
            try:                                  # a broken link/junction: only the link itself goes (rmdir = junction on Windows)
                os.rmdir(dst)
            except OSError:
                try:
                    os.unlink(dst)
                except OSError:
                    continue
        elif os.path.exists(dst):
            # a folder without weights = ACE-Step's own interrupted download (12/20 on node 5: it re-fetched the whole main model
            # inside a customer job). It is moved aside, never deleted, and the complete NM copy is linked in its place.
            aside = "%s.nm-incomplete-%s" % (dst, time.strftime("%Y%m%d%H%M%S"))
            try:
                os.rename(dst, aside)
                print("[acestep] %s had no weights - moved aside to %s" % (dst, aside), flush=True)
            except OSError as e:
                print("[acestep] could not move %s aside (%s)" % (dst, e), flush=True)
                continue
        if _link_dir(dst, src):
            print("[acestep] linked %s -> %s" % (dst, src), flush=True)
    return eff


def refuse_download(what):
    """دانلود داخلِ کارِ مشتری ممنوع: خطِ NM_MODELS_INCOMPLETE را چاپ و فرایند را با کدِ ۳ می‌بندد (عامل کار را بی‌شمارشِ
    تلاش برمی‌گرداند و دانلود را کارِ خودِ گره می‌کند). ورودی: what (نامِ مدل)؛ اثر: os._exit."""
    print("NM_MODELS_INCOMPLETE: ACE-Step wanted to download '%s' inside a job - refused; the node downloads its models "
          "outside jobs (Download-Models.bat --only acestep, or the panel's model download)" % what, flush=True)
    os._exit(EXIT_MODELS_INCOMPLETE)


def narrow_model_checks(checkpoints):
    """بررسیِ «مدلِ اصلی» ِ ACE-Step را به سه بخشی که واقعاً بار می‌شوند محدود و هر دانلودِ خودکارش را ممنوع می‌کند
    (NM_ACESTEP_ALLOW_DOWNLOAD=1 ⇒ دست نمی‌زند). باید پیش از import ِ acestep.api_server صدا زده شود.

    ورودی: checkpoints؛ خروجی: list نامِ تابع‌هایی که وصله شدند (برای لاگ/آزمون). نسخهٔ دیگری از ACE-Step ⇒ بی‌صدا هیچ.
    """
    if os.environ.get("NM_ACESTEP_ALLOW_DOWNLOAD") == "1":
        return []
    patched = []
    try:
        import acestep.model_downloader as md
    except Exception as e:  # noqa: BLE001 - another ACE-Step layout: leave it alone
        print("[acestep] note: model checks not narrowed (%s)" % e, flush=True)
        return patched

    def main_ok(checkpoints_dir=None, *a, **k):
        """«مدلِ اصلی هست؟» فقط برای سه بخشِ لازم (نه LM ِ ۴ گیگابایتی)."""
        return not missing_parts(str(checkpoints_dir or checkpoints))

    md.check_main_model_exists = main_ok
    patched.append("check_main_model_exists")
    for name in ("download_main_model", "download_submodel", "download_model", "ensure_lm_model"):
        if hasattr(md, name):
            setattr(md, name, lambda *a, _n=name, **k: refuse_download(_n))
            patched.append(name)
    try:
        import acestep.api.model_download as amd

        real = amd.ensure_model_downloaded

        def ensure_present(model_name, checkpoint_dir, *a, **k):
            """مدل باید از پیش باشد؛ نبود ⇒ refuse_download (هیچ دانلودی داخلِ کار)."""
            if has_weights(os.path.join(str(checkpoint_dir), str(model_name))):
                return real(model_name, checkpoint_dir, *a, **k)
            refuse_download(model_name)

        amd.ensure_model_downloaded = ensure_present
        patched.append("ensure_model_downloaded")
    except Exception:  # noqa: BLE001 - older layouts have no acestep.api.model_download
        pass
    return patched


def main():
    """سرورِ API محلیِ ACE-Step برای ساختِ موسیقی روی این نود؛ نبودِ مدل ⇒ پیامِ NM_MODELS_INCOMPLETE و کدِ خروجِ ۳
    (عامل کار را بی‌شمارشِ تلاش به صف برمی‌گرداند و دانلود را بیرون از کار انجام می‌دهد).

    اثر جانبی: نوشتن/تغییرِ فایل یا پوشه، انتظار (sleep).
    """
    ap = argparse.ArgumentParser(description="UpMarket: ACE-Step 1.5 API server for this node")
    ap.add_argument("--port", type=int, default=5642)
    ap.add_argument("--home", default=None,
                    help="the node's data folder (vendor\\ and models\\); default: NM_DATA, then the code folder")
    ap.add_argument("--parent-pid", type=int, default=0)
    args = ap.parse_args()
    home = resolve_home(args.home)
    repo = os.path.join(home, "vendor", "ACE-Step-1.5")
    root = os.path.join(home, "models", "acestep")
    print("[acestep] home: %s" % home, flush=True)
    if not os.path.exists(os.path.join(repo, "acestep", "api_server.py")):
        print("missing %s - run Download-Models.bat" % os.path.join(repo, "acestep", "api_server.py"), flush=True)
        print("NM_MODELS_INCOMPLETE: ACE-Step code is not in %s" % repo, flush=True)
        sys.exit(EXIT_MODELS_INCOMPLETE)
    checkpoints = link_checkpoints(repo, root)
    gone = missing_parts(checkpoints)
    if gone:
        print("missing %s - run Download-Models.bat" % ", ".join(os.path.join(checkpoints, g) for g in gone), flush=True)
        print("NM_MODELS_INCOMPLETE: %s" % ", ".join(gone), flush=True)
        sys.exit(EXIT_MODELS_INCOMPLETE)
    os.environ.setdefault("ACESTEP_CHECKPOINTS_DIR", checkpoints)   # the same folder for ACE-Step's orchestrator
    env = {
        "ACESTEP_PROJECT_ROOT": root,            # checkpoints\ lives here
        "ACESTEP_CONFIG_PATH": "acestep-v15-turbo",
        "ACESTEP_INIT_LLM": "false",
        "ACESTEP_USE_FLASH_ATTENTION": "false",
        "ACESTEP_NO_INIT": "false",              # load at start-up: an open port means ready
        "ACESTEP_DOWNLOAD_SOURCE": "huggingface",
        "ACESTEP_TMPDIR": os.path.join(root, "tmp"),
        "TRITON_CACHE_DIR": os.path.join(root, "cache", "triton"),
        "TORCHINDUCTOR_CACHE_DIR": os.path.join(root, "cache", "inductor"),
        "TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD": "1",
    }
    for k, v in env.items():
        os.environ.setdefault(k, v)
    os.makedirs(os.environ["ACESTEP_TMPDIR"], exist_ok=True)
    os.chdir(root)
    sys.path.insert(0, repo)
    if args.parent_pid:
        def watchdog():
            """نگهبانِ والد: اگر فرایندِ والد مرد، سرور را می‌بندد.

            اثر جانبی: انتظار (sleep).
            """
            while True:
                time.sleep(5)
                if not parent_alive(args.parent_pid):
                    print("[acestep] the agent is gone - exiting to free the GPU", flush=True)
                    os._exit(0)
        threading.Thread(target=watchdog, daemon=True).start()
    patched = narrow_model_checks(checkpoints)
    if patched:
        print("[acestep] no downloads inside jobs (%s)" % ", ".join(patched), flush=True)
    from acestep.api_server import main as api_main

    sys.argv = ["acestep-api", "--host", "127.0.0.1", "--port", str(args.port)]
    api_main()


if __name__ == "__main__":
    main()
