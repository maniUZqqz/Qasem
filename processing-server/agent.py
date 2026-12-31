#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""عاملِ نودِ پردازشِ UpMarket (کامپیوترِ GPU): از سرور کار می‌گیرد، اجرا می‌کند و نتیجه را
برمی‌گرداند.

UpMarket processing node (GPU machine agent).

Runs on the GPU computer. It needs NO public IP and opens NO port: it connects out to the site
with its own token, claims jobs, runs them on local services (ComfyUI, Ollama, PersianAiKit photo/
video/voice servers) and uploads the results. Two nodes never take the same job; identical requests
are not processed twice (the site de-duplicates them).

Python 3.10+ standard library only. Configuration: node.json next to this file (written automatically after
the first run), environment variables NM_SITE / NM_TOKEN / NM_NODE / NM_ENROLL_KEY, and site.json (site URL).
First run: START.bat asks for the site-wide enrollment key (panel > Processing servers > Register a new server);
the computer registers itself under its own name and receives its own token. ONE START.bat for every machine.

    python agent.py            run the node
    python agent.py --check    print a diagnostic report (site, ComfyUI, profiles, services, Blender) and exit

Protocol (every request carries "Authorization: Node <token>"):
  POST {site}/api/v1/compute/heartbeat/            presence + capabilities
  POST {site}/api/v1/compute/claim/                take one job (or none)
  GET  {site}/api/v1/compute/jobs/<uid>/package/   payload.json + input files (zip)
  POST {site}/api/v1/compute/jobs/<uid>/progress/  progress; the answer may say cancel=true
  POST {site}/api/v1/compute/jobs/<uid>/upload/    output files (multipart)
  POST {site}/api/v1/compute/jobs/<uid>/finish/    done {ok, error, meta}
  POST {site}/api/v1/compute/log/                  this node's warnings/errors (shown in the panel)

Job kinds:
  echo            connectivity test
  comfy.graph     raw ComfyUI API graph (payload.graph) + input files referenced by name
  comfy.profile   ready profile (upmarket_comfyui_flask/profiles.json): prompt, profile, controls, image
  photo.edit      photo recipe (PersianAiKit.Photo :5670)        photo.analyze   photo analysis
                  {auto: true} the kit's automatic edit; {goal: "..."} smart edit by the vision model (Ollama)
  video.edit      video recipe/export (PersianAiKit.Video :5680)
  voice.tts       text to speech (PersianAiKit.Voice :5600)      voice.asr       speech to text
                  natural / cloned voice: {voice, clone|strict: true} -> /api/voice/tts, never a Piper fallback;
                  {restore: {...}} + clips: rebuild the voice first when this node does not have it (VOICE_MISSING)
  voice.clone     build a cloned voice from read sentences + the owner's consent (/api/voice/clone + /clone/clip);
                  the Python voice service (Setup-Voice.bat) is installed automatically the first time
                  (NM_VOICE_AUTOSETUP=0 turns that off)
                  engine "moss-fa": MOSS-TTS-Realtime + Persian LoRA on the GPU (commercial use allowed); the voice comes
                  from a reference clip: {voice: "mana"|"arash"|... (kit voices) | reference: <input wav>}; strict, no fallback
  voice.sfx       ambience / sound effect from an English description (MOSS-SoundEffect v2.0): {prompt, seconds<=30}
  voice.music     instrumental background music (ACE-Step 1.5): {prompt, seconds, bpm?, format?: "m4a" (2.59: compressed before the upload)}
  node.bench      benchmark one voice model: {model: speech|clone|sfx|music} -> load / generation time, real-time
                  factor, peak VRAM / RAM, GPU use and the audio (bench.json + bench.wav)
  node.models     {action: "download", packages: [...]} -> runs Download-Models in the background (progress in the panel)

Start-up (agent 1.8): a checklist (Python, git, site, ffmpeg, .NET 8 + NuGet or the prebuilt kit, ComfyUI, GPU,
models) is printed and sent to the panel; editors that are not built and models that are missing are prepared in the
background while the node already takes jobs. Each voice model can be switched off from the panel
(desired["audio"] = {speech, clone, sfx, music: bool, idle_min}).
                  The three GPU audio engines run in their own venvs (Download-Models.bat installs them) and are started
                  on demand; with auto-switch ComfyUI / Ollama memory is freed first, and an idle engine stops after
                  NM_AUDIO_IDLE_S seconds (default 900) so the GPU is free for video again.
  ollama.chat     text/vision with Ollama (:11434) — payload is the /api/chat or /api/generate body
  ollama.pull     {tag, expected_bytes}: download one Ollama model (the panel's «دانلود مدل»). Only tags on the site's
                  allow-list (GET /api/v1/compute/ollama/pullable/, asked every time, fail closed); runs POST /api/pull
                  (the code path of `ollama pull`) and streams percent / MB / speed back with progress(meta=...).
                  Ollama resumes by itself (<blob>-partial files + Range requests, 16 parts, stalls retried); on a broken
                  stream the agent asks again (up to NM_PULL_TRIES, default 30, backing off to 60 s) so the download goes
                  on from the bytes already on disk. Runs in the background: it does not take a job slot.
  *.http          generic relay to that service: {method, path, json|form, files:{field: input name}}
  node.update     update this folder's code from the site (update.py) and restart when idle

Agent 2.0 - code and data apart: this folder is only code. Models, Python environments, the editors (with your cloned
voices), node.json, services.json and the logs live in ONE data folder that every new copy of the code finds again
(nm_data.py: %USERPROFILE%\\NMarketing-data unless chosen otherwise). The first start moves the downloads of older
copies there instead of downloading them again. Update.bat (update.py) refreshes the code in place from the site;
a running node notices new code and restarts by itself when idle.
    python agent.py --prepare   data folder + moving older copies' downloads + registration (START.bat does this)
Agent 2.1 - every big download (editors, Blender, the update package) goes through nm_fetch.py: it resumes after every
break, waits and retries for up to 30 minutes without a single new byte, and checks size + sha256 at the end.
Video editor jobs (edit_render.py / edit_jobs.py / edit_track.py): edit.render = the editor's FINAL render on this computer
(downloads the originals resumably, NVENC when the card can, uploads the result resumably), edit.track = motion tracking
(OpenCV, when cv2 is present), edit.matte = background removal of a clip (see 2.5).
Agent 2.5 - edit.matte runs Robust Video Matting (edit_rvm.py: a 14 MB ONNX model made for video, recurrent state carried
across frames, onnxruntime on the GPU when it can else the CPU; steadier and much faster than the per-frame BiRefNet-lite
path, which stays as the fallback). Model: package 'video-matting' (downloads/matting.json, mirrored on the site) - fetched
by Download-Models.bat / the start-up download / Update.bat, or by the first video job that finds it missing. Needs numpy +
onnxruntime in some Python of this computer (nothing is installed by the node). The heartbeat's edit caps also name the
originals this node already caches (caps.edit.cache), so the site can send it a quick draft render without an upload.
Agent 2.6 - downloads on a schedule. The site's «زمان‌بندیِ دانلود» (panel > Processing servers) says whether downloads run
"now" or only inside a night window (default 02:00-07:00, Tehran time = UTC+3:30, a fixed offset: no tzdata). The answer to
every heartbeat / claim carries it (downloads, site_version, server_time); it is also kept in <data>\\download_window.json so a
restart while the site is unreachable still knows it. What obeys the window: the background model download (default set at
start-up, the panel's «دانلود» of voice models - paused cleanly when the window closes, partial files resume, NOT a failure),
ollama.pull (waits inside the job keeping its lease alive; a window closing mid-pull stops the stream and waits for the next one;
Ollama keeps the partial layers), and editor builds / kit packs started in the background. What never waits: the node's own
code update, and a download that is part of a job the user is waiting for right now (edit_rvm inside edit.matte,
setup_voice_service inside voice.clone, an editor a running job needs). A job payload may carry its own "window" ("" = no
limit; the panel's «الان» / «در ساعتِ ...» choices). Also: finish() and the output upload keep retrying (up to ~5 min) when the
site is briefly unreachable, WORK\\<job> folders older than a day are removed at start, and the heartbeat reports disk_free_gb /
disk_total_gb / gpu_util_pct / gpu_temp_c. `python agent.py --version` prints the banner.
Agent 2.7 - photo.matting: cut the subject out of a photo with u2netp, IS-Net general or BiRefNet-lite (photo_matting.py;
ONNX, onnxruntime in some Python of this computer - GPU when it can - else the CPU; the models run ONLY here, never on the
site). The job {"image", "model", "feather", "keep_size"} answers cutout.png (RGBA), mask.png and photo-matting.json. The
heartbeat reports caps.photo_matting, caps.matting_models {model: {state: installed|downloading|queued|missing|failed,
size_mb, progress}} and caps.matting_runtime {ok, providers}; the site holds a job in its queue until its model is installed.
Models: packages matting-u2netp / matting-isnet (downloads/matting.json, mirrored on the site) and photo-background
(BiRefNet-lite, shared with the photo kit); the runtime package matting-runtime is only needed when no Python here has
onnxruntime. `python photo_matting.py test` / Test-Matting.bat times every installed model.
Agent add-on - Design studio (design_jobs.py): the new job kind `edit.slides_mp4` turns a deck's slide pictures into one MP4 with cross-fades (ffmpeg, h264_nvenc on the card, libx264 only as a fallback; the answer says
which one ran). Nothing to install: it uses the ffmpeg of the video editor. The kind is listed in caps['kinds']; older agents never see it (the job waits in the durable queue).
Agent add-on (2.26) - Motion studio v2 (motion_jobs.py): `motion.render` also takes payload.audio = {file} (the voice/music mix the site built, -14 LUFS) and muxes it under the video with the ffmpeg
inside the Remotion pack; the heartbeat lists caps.motion.features = [audio_mux ...] (older agents are treated as 'cannot' and the site muxes the audio itself). No new job kinds.
Agent add-on (2.25) - InstAI as a neighbour (instai_jobs.py): the owner's InstAI folder on this PC is found, an old one (a Download-ZIP whose START.bat cannot update itself,
or a GitHub main that is newer) is updated with InstAI's own updater while InstAI is NOT running, started once when the node starts, and its own self-test report
rides on the heartbeat (caps.instai); the site's self-test entry «instai» judges it. NM_INSTAI_SYNC=0 reports only, NM_INSTAI_START=0 never starts it. No job kinds.
Agent add-on (2.12) - «چندزاویه» (multiangle_jobs.py + multiangle_engine.py + multiangle_core.py): one camera -> several virtual cameras with a natural
camera operator (wide / medium / close / two-shot / over-the-shoulder, synced clips + an auto-switched multicam edit), and 2.5D camera moves
(dolly / truck / crane / orbit) from one picture or clip with Depth-Anything-V2-Small. Kinds multiangle.virtual / multiangle.move /
multiangle.selftest. The heartbeat reports caps.multiangle, caps.multiangle_runtime {ok, providers, gpu}, caps.multiangle_models and
caps.multiangle_ready; the site holds a job in its queue until the node can run it. Nothing is installed by hand: downloads/multiangle.json
(numpy + OpenCV + onnxruntime-directml in <data>\venvs\multiangle, three small ONNX models) is part of the default download set, and the
module itself asks for whatever is missing right away and every 15 minutes (NM_MULTIANGLE_AUTOINSTALL=0 / window changes that, NM_MULTIANGLE=0
switches the feature off). Needs no change anywhere else in this file: the module adds its handlers and its heartbeat keys by itself.
Agent 2.11 - GPU-first, robust, self-installing (gpu.py, ollama_jobs.py, outbox.py, bootstrap.py + requirements.d/, autostart.py,
selftest_jobs.py, asr_jobs.py). Every finished job records the device it really used (cuda / directml / nvenc / cpu + why) and
nvidia-smi samples (meta.device, meta.gpu); a CPU fallback of a GPU job is a visible warning. Ollama answers are streamed
(stream=true: a long generation never meets a read timeout; connect failures and read timeouts are reported as what they are);
Ollama is started with flash attention + q8 KV cache + one model; ffmpeg prefers a build with working NVENC (and NVDEC decoding).
A finished result is never lost to a bad line: it waits in <data>/outbox and is delivered (resumable chunks) when the site answers;
log lines are spooled to disk. requirements.d/*.json files list what each feature needs (pinned pip packages, ffmpeg with NVENC,
portable Node.js, models): the agent installs them in the background, idempotently, and reports progress/errors to the panel; jobs of
a kind that needs a feature wait until it is ready. The agent advertises caps["kinds"] (the site hands it only kinds it knows), puts a
shortcut in the user's Startup folder (no admin; panel setting «شروعِ خودکار») and takes a second, GPU-neutral "light" job lane.
"""
import glob
import functools
import hashlib
import http.client as http_client       # (not `import http.client`: this file has its own http() function)
import json
import mimetypes
import os
import platform
import re
import shutil
import socket
import subprocess
import sys
import threading
import time
import traceback
import urllib.error
import urllib.parse
import urllib.request
import uuid
import zipfile
from datetime import datetime, timezone

VERSION = "2.70"  # 2.70: پوشهٔ InstAI از یادداشتِ instai-node.json خوانده می‌شود، پس بعد از خاموش و روشن شدن کارگرِ سایتِ اصلی بالا می‌آید نه نسخهٔ آزمایشی؛ 2.69: زمانِ هر واژهٔ گفتار با جواب می‌آید تا زیرنویس دقیق روی صدا بنشیند (hear.Ear.clock)؛ 2.68: دانلود هرچه رسید همان لحظه روی دیسک می‌نویسد و بعد از قطعی از همان‌جا ادامه می‌دهد (nm_fetch.some)؛ 2.67: کاری که ساخته شده و فایلش در نوبتِ فرستادن است «بی‌خبر» حساب نمی‌شود و هرگز دوباره ساخته نمی‌شود (outbox.uids)؛ نتیجهٔ کوچک جلوتر از فیلمِ بزرگ می‌رود؛ 2.66: افکتِ صدای پیوسته‌ای که بیشترش سکوت است دوباره ساخته و بلندی‌اش یکدست می‌شود (sound_fill.py)؛ دانلودِ قطع‌شده واقعاً از وسط ادامه پیدا می‌کند (X-Resume-Range)؛ وب‌سرورِ سایت Range را دور می‌ریخت و هر بار از صفر شروع می‌شد؛ 2.65: روی خطِ تنگ عکس با WebP می‌رود و سایت دوباره PNG می‌کندش، فایلی که همین رایانه دارد دوباره فرستاده نمی‌شود (packing.py) و به‌روزرسانی فقط فایل‌های عوض‌شده را می‌گیرد؛ 2.64: به‌روزرسانیِ پنل با اینترنتِ ضعیف شش بار می‌پرسد و اگر نشد «نشد» می‌گوید؛ 2.63: نشانِ برندی که مدل روی لباس کشیده از کلیپ پاک می‌شود (brandmark.py)؛ ضبط سرِ مکث‌ها بریده و هر تکه جدا شنیده می‌شود تا جملهٔ آرام جا نیفتد (asr_pieces.py)؛ 2.62: نوبتِ کارت با InstAI ِ همین رایانه یکی‌درمیان است (gpu_turn.py)؛ نگهبانِ ویدیو دست‌ها را می‌شمارد تا آدمِ سه‌دست پذیرفته نشود (بستهٔ vguard-hands)؛ 2.61: لب‌خوانی ffmpeg ِ خودِ بستهٔ ویدیو را پیدا می‌کند (پیش از این همیشه بی‌خروجی می‌ماند)؛ نامِ کارها در صفحهٔ «الان» می‌گوید عکس برای چیست (قابِ اولِ ویدیو یا عکسِ تبلیغاتی)؛ 2.60: هر جملهٔ گویندگی بعد از گفتن شنیده می‌شود و اگر واژه‌ای غلط بود دوباره گفته می‌شود (hear.py، payload.check)؛ 2.59: مدلی که از قبل روی کارت است دیگر ۱۴ ثانیه منتظرِ خالی‌شدنِ کارت نمی‌ماند (`card_is_ready`)؛ موسیقی فشرده (m4a) فرستاده می‌شود تا کارت پشتِ ارسال نماند؛ 2.58: هنگامِ ارسالِ تکه‌تکهٔ ویدیو کارت برای کارِ بعدی آزاد است؛ سنجشِ تلفظ با MOSS موتورش را روشن می‌کند و موتورِ خاموش زود گفته می‌شود؛ 2.57: نام‌های خودِ فروشگاه به مدلِ شنیدن گفته می‌شود (payload.hint)؛ 2.56: رنگِ پهلو و پشتِ مدلِ سه‌بعدی از خودِ عکس، بی عبورِ عکس از سطحِ جلو؛ ریلزِ چندزاویه با ضلعِ کوتاهِ ۷۲۰ تا ۱۰۸۰
# 2.54: ساختِ شخصیتِ برند خودش ComfyUI را روشن می‌کند؛ ComfyUI بعد از ده دقیقه بی‌کاری رم و حافظهٔ کارت را پس می‌دهد
START_TIME = time.time()                                          # this process started now (the panel checks the agent really restarted)
HERE = os.path.dirname(os.path.abspath(__file__))                 # the code (replaced by every update)
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import nm_data  # noqa: E402
import nm_fetch  # noqa: E402

# agent 2.11 modules: each one is optional - a broken file never stops the agent (the old behaviour is used instead)
def _optional(name):
    """ماژولِ اختیاری name را import می‌کند؛ نبود ⇒ None (عاملِ بدونِ آن هم کار می‌کند).
    stops the agent (the old behaviour is used instead)

    ورودی: name؛ خروجی: None | __import__(…).
    """
    try:
        return __import__(name)
    except Exception as _e:  # noqa: BLE001
        print("note: optional module %s is not available (%s)" % (name, _e), flush=True)
        return None


gpu = _optional("gpu")
outbox_mod = _optional("outbox")
bootstrap_mod = _optional("bootstrap")
autostart_mod = _optional("autostart")
instance_lock_mod = _optional("instance_lock")
gpu_turn = _optional("gpu_turn")
node_ready = _optional("node_ready")                               # 2.46: «گره برای این نوع آماده نیست» بی‌شمارشِ تلاش + فضای درایوِ سیستم
ollama_guard = _optional("ollama_guard")                           # 2.46: Ollama ِ برنامهٔ سینیِ مالک (تشخیص/هشدار/تنظیمِ ماندگار)
ENV_BLOCKS = node_ready.EnvBlocks() if node_ready is not None else None
INSTANCE_LOCK = None                                               # held for the whole life of the process

DATA = nm_data.data_root(HERE)                                     # models, venvs, node.json ... (survives updates)
WORK = os.path.join(DATA, "work")
LOGS = os.path.join(DATA, "logs")
BRIDGE_DIR = os.path.join(HERE, "upmarket_comfyui_flask")


def kit_dir(*parts):
    """The PersianAiKit editors run from the data folder: their builds, models, Python env and recordings stay there."""
    return os.path.join(DATA, "tools", "PersianAiKit", *parts)


def resolve_here(rel):
    """A relative path of services.json: the data folder first (venvs, the kit), then the code folder."""
    for base in (DATA, HERE):
        cand = os.path.join(base, rel)
        if os.path.exists(cand):
            return cand
    return None

SERVICES = {
    "comfyui": ("NM_COMFYUI_URL", "http://127.0.0.1:8188"),
    "comfy_bridge": ("NM_BRIDGE_URL", "http://127.0.0.1:5000"),
    "photo": ("NM_PHOTO_URL", "http://127.0.0.1:5670"),
    "video": ("NM_VIDEO_URL", "http://127.0.0.1:5680"),
    "voice": ("NM_VOICE_URL", "http://127.0.0.1:5600"),
    "ollama": ("NM_OLLAMA_URL", "http://127.0.0.1:11434"),
    "moss": ("NM_MOSS_URL", "http://127.0.0.1:5640"),
    "sfx": ("NM_SFX_URL", "http://127.0.0.1:5641"),
    "music": ("NM_MUSIC_URL", "http://127.0.0.1:5642"),
}

#: how to start each service on THIS machine (services.json in the data folder; created with these defaults).
#: "${NM_COMFY_BAT}" / "${NM_DATA}" expand from the environment; a relative program path is looked up in the data
#: folder first (venvs\, tools\PersianAiKit\), then in this code folder (worker-3d.bat); the working folder is the code
#: folder (audio\*.py). The audio workers find models\ and vendor\ through NM_DATA.
DEFAULT_SERVICES = {
    "ollama": {"start": "ollama serve", "url": "ollama", "ready_timeout": 60, "note": "Ollama server (models load on demand)"},
    "comfyui": {"start": "${NM_COMFY_BAT}", "url": "comfyui", "ready_timeout": 240, "note": "set NM_COMFY_BAT or put the path of run_nvidia_gpu.bat here"},
    "voice": {"start": "tools\\PersianAiKit\\Voice\\Run-Server.bat", "url": "voice", "ready_timeout": 900, "note": "PersianAiKit voice server (.NET 8; run Setup-Services.bat once)"},
    "photo": {"start": "tools\\PersianAiKit\\Photo\\Run-Server.bat --Photo:OpenBrowser=false", "url": "photo", "ready_timeout": 900, "note": "PersianAiKit photo editor (.NET 8; run Setup-Services.bat once)"},
    "video": {"start": "tools\\PersianAiKit\\Video\\Run-Server.bat --Video:OpenBrowser=false", "url": "video", "ready_timeout": 900, "note": "PersianAiKit video editor (.NET 8 + ffmpeg; run Setup-Services.bat once)"},
    "worker3d": {"start": "worker-3d.bat", "url": None, "ready_timeout": 10, "note": "Blender render worker for the 3D section"},
    "moss": {"start": "venvs\\moss-tts\\Scripts\\python.exe audio\\moss_tts_server.py --port 5640 --parent-pid ${NM_AGENT_PID}",
             "url": "moss", "ready_timeout": 120, "note": "MOSS-TTS Persian speech + cloning (GPU; Download-Models.bat)"},
    "sfx": {"start": "venvs\\moss-sfx\\Scripts\\python.exe audio\\moss_sfx_server.py --port 5641 --parent-pid ${NM_AGENT_PID}",
            "url": "sfx", "ready_timeout": 120, "note": "MOSS-SoundEffect ambience / effects (GPU; Download-Models.bat)"},
    # 2.46: --home = the node's DATA folder (vendor\ACE-Step-1.5, models\acestep live there since nm_data moved them)
    "music": {"start": "venvs\\acestep\\Scripts\\python.exe audio\\acestep_server.py --port 5642 --home \"${NM_DATA}\" --parent-pid ${NM_AGENT_PID}",
              "url": "music", "ready_timeout": 1200, "note": "ACE-Step 1.5 background music (GPU; Download-Models.bat)"},
}
SERVICE_KEYS = tuple(DEFAULT_SERVICES)
#: start commands that older agents wrote into services.json as defaults; they are replaced by today's default on load (a start
#: command the owner edited himself is never touched)
OLD_DEFAULT_STARTS = {
    "music": ("venvs\\acestep\\Scripts\\python.exe audio\\acestep_server.py --port 5642 --parent-pid ${NM_AGENT_PID}",),
}


def migrate_old_starts(cfg):
    """فرمانِ شروعِ پیش‌فرضِ کهنه‌ای که عاملِ قدیمی در services.json نوشته بود را با پیش‌فرضِ امروز عوض می‌کند (۲٫۴۶: موسیقی بی
    --home پوشهٔ کد را می‌گشت). فرمانی که مالک خودش نوشته دست نمی‌خورد.

    ورودی: cfg (دیکشنریِ services)؛ خروجی: list کلیدهای عوض‌شده. اثر: cfg را درجا تغییر می‌دهد.
    """
    changed = []
    for key, olds in OLD_DEFAULT_STARTS.items():
        cur = ((cfg.get(key) or {}).get("start") or "").strip()
        if cur and cur in olds:
            cfg[key]["start"] = DEFAULT_SERVICES[key]["start"]
            changed.append(key)
    return changed


COMFY_PLACEHOLDER = "${NM_COMFY_BAT}"
START_RETRY_S = 600                                # a service that failed to start twice in a row is offered again after this
_COMFY_FOUND = {}


def find_comfy_start():
    """Where ComfyUI lives on this machine: NM_COMFY_BAT, else run_nvidia_gpu.bat / the desktop app in the usual folders."""
    if "cmd" in _COMFY_FOUND:
        return _COMFY_FOUND["cmd"]
    env = os.environ.get("NM_COMFY_BAT", "").strip().strip('"')
    found = env if env and os.path.isfile(env) else None
    if not found and sys.platform.startswith("win"):
        home = os.path.expanduser("~")
        deep = [home, os.path.join(home, "Desktop"), os.path.join(home, "Downloads"), os.path.join(home, "Documents"),
                os.path.dirname(HERE), os.path.dirname(os.path.dirname(HERE))]
        shallow = ["C:\\", "D:\\", "E:\\", "F:\\", "C:\\AI", "D:\\AI"]
        hits = []
        for root in deep:
            for depth in ("*", "*/*", "*/*/*"):
                hits += glob.glob(os.path.join(root, depth, "run_nvidia_gpu.bat"))
        for root in shallow:
            for depth in ("*", "*/*"):
                hits += glob.glob(os.path.join(root, depth, "run_nvidia_gpu.bat"))
        app = os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", "@comfyorgcomfyui-electron", "ComfyUI.exe")
        if os.path.isfile(app):
            hits.append(app)
        hits = sorted(set(os.path.normpath(h) for h in hits), key=lambda h: (0 if "comfy" in h.lower() else 1, len(h)))
        found = hits[0] if hits else None
    _COMFY_FOUND["cmd"] = ('"%s"' % found) if found else None
    return _COMFY_FOUND["cmd"]


def start_program(cmd):
    """مسیرِ برنامه از یک فرمانِ شروع: «"D:\\Ai\\x\\run.bat" --a» ⇒ «D:\\Ai\\x\\run.bat»؛ خالی ⇒ «»."""
    cmd = (cmd or "").strip()
    if cmd.startswith('"'):
        return cmd[1:].split('"', 1)[0]
    return cmd.split(" ", 1)[0]


def comfy_start_gone(cmd):
    """آیا فرمانِ ذخیره‌شدهٔ ComfyUI به فایلی اشاره می‌کند که دیگر نیست؟ (۲٫۵۳: پوشه جابه‌جا شد و نود همان نشانیِ کهنه را می‌زد).

    فقط مسیرِ کامل داوری می‌شود؛ فرمانِ بی‌مسیر («comfyui») و نشانیِ درایوی که الان وصل نیست (دیسکِ بیرونی) دست نمی‌خورد."""
    prog = os.path.expandvars(start_program(cmd))
    if not os.path.isabs(prog) or os.path.isfile(prog):
        return False
    drive = os.path.splitdrive(prog)[0]
    return not drive or os.path.isdir(drive + os.sep)


def comfy_without_browser(cmd):
    """همان فرمانِ ComfyUI، بی باز کردنِ مرورگر: از `run_nvidia_gpu.bat` یک رونوشت در پوشهٔ داده می‌سازد که `--disable-auto-launch` دارد.

    چرا (۱۴۰۵/۱۰/۰۶، ایرادِ واقعیِ هر دو سیستم): نسخهٔ قابل‌حملِ ComfyUI هنگامِ روشن شدن خودش مرورگر باز می‌کند. عامل پیش از ورودِ کاربر و پشتِ
    دسکتاپ (session 0) کار می‌کند؛ آن مرورگر دیده نمی‌شود ولی پروفایلِ کاربر را می‌گیرد، و از آن به بعد هر صفحه‌ای که کاربر روی دسکتاپ باز کند
    (از جمله میان‌بُرِ «الان چه کاری انجام می‌شود») داخلِ همان مرورگرِ نامرئی می‌رود و هیچ پنجره‌ای نمی‌آید. فایلِ خودِ کاربر دست نمی‌خورد: اگر
    خودش رویش دوبارکلیک کند، مثلِ همیشه مرورگر هم باز می‌شود.

    A portable ComfyUI opens the browser by itself; started from session 0 that browser is invisible, holds the user's profile and swallows
    every page the user opens later. The user's own .bat stays as it is. ورودی: cmd؛ خروجی: cmd (هر چیزِ ناشناخته ⇒ همان فرمانِ اول)."""
    prog = start_program(cmd)
    if not prog.lower().endswith((".bat", ".cmd")) or not os.path.isfile(prog):
        return cmd
    folder = os.path.dirname(os.path.abspath(prog))
    try:
        with open(prog, "rb") as fh:
            text = fh.read().decode("latin-1")            # byte for byte: a .bat may be in any code page
        if "--disable-auto-launch" in text:
            return cmd
        lines, hit = [], False
        for line in text.splitlines(True):
            if not hit and not line.lstrip().lower().startswith(("rem ", "::", "@rem ", "echo ")):
                line, n = re.subn(r'(main\.py"?)(?=\s|$)', r"\1 --disable-auto-launch", line, count=1)
                hit = hit or bool(n)
            lines.append(line)
        text = "".join(lines)
        if not hit:
            return cmd
        if "%~dp0" in text.lower():
            text = re.sub(r"%~dp0", lambda m: folder.encode("ascii").decode("latin-1") + "\\", text, flags=re.I)      # the copy lives elsewhere
        copy = os.path.join(DATA, "comfyui-no-browser.bat")
        with open(copy, "wb") as fh:
            fh.write(text.encode("latin-1"))
    except (OSError, ValueError):                         # ValueError: a folder name that is not plain ASCII next to %~dp0
        return cmd
    return '"%s"%s' % (copy, cmd[len(prog) + (2 if cmd.startswith('"') else 0):])


def comfy_env_follow(cmd):
    """NM_COMFY_DIR / NM_COMFYUI_DIR ای که به پوشهٔ ناموجود اشاره می‌کنند را به جای تازهٔ ComfyUI می‌برد (فقط در همین اجرا، نه در فایل)."""
    root = os.path.dirname(start_program(cmd))
    inner = os.path.join(root, "ComfyUI")
    if not root or not os.path.isdir(inner):
        return []
    moved = []
    for key, val in (("NM_COMFY_DIR", inner), ("NM_COMFYUI_DIR", root)):
        cur = os.environ.get(key, "").strip().strip('"')
        if cur and not os.path.isdir(cur):
            os.environ[key] = val
            moved.append(key)
    return moved


def load_services_cfg():
    """تنظیمِ سرویس‌های محلیِ نود (ComfyUI، Ollama، …) را می‌خواند و در صورتِ نبودن می‌سازد (مسیرِ
    ComfyUI خودکار پیدا می‌شود).

    خروجی: cfg.
    اثر جانبی: نوشتن/تغییرِ فایل یا پوشه.
    فراخوانی می‌کند: find_comfy_start.
    """
    path = os.path.join(DATA, "services.json")
    cfg = {k: dict(v) for k, v in DEFAULT_SERVICES.items()}
    existed = os.path.isfile(path)
    if existed:
        try:
            user = json.load(open(path, encoding="utf-8"))
            for k, v in (user or {}).items():
                if k in cfg and isinstance(v, dict):
                    cfg[k].update(v)
        except (OSError, ValueError) as e:
            print("services.json could not be read (%s); using defaults" % e, flush=True)
    changed = not existed
    moved = migrate_old_starts(cfg)               # 2.46: پیش‌فرضِ کهنهٔ موسیقی ⇒ با --home ِ پوشهٔ داده
    if moved:
        changed = True
        print("services.json: start command of %s updated to today's default" % ", ".join(moved), flush=True)
    saved = (cfg["comfyui"].get("start") or "").strip()
    gone = saved not in ("", COMFY_PLACEHOLDER) and comfy_start_gone(saved)
    if gone:
        print("ComfyUI is no longer at %s - looking for it again" % start_program(saved), flush=True)
    if saved in ("", COMFY_PLACEHOLDER) or gone:
        found = find_comfy_start()
        if found:
            cfg["comfyui"]["start"] = found
            cfg["comfyui"]["note"] = "found automatically; change it here if ComfyUI lives elsewhere"
            changed = True
            print("ComfyUI found: %s (saved in services.json)" % found, flush=True)
    for key in comfy_env_follow(cfg["comfyui"].get("start") or ""):
        print("%s pointed to a folder that is gone; using ComfyUI's present folder" % key, flush=True)
    if changed:
        try:
            os.makedirs(DATA, exist_ok=True)
            json.dump(cfg, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
        except OSError:
            pass
    return cfg


def editor_published(key):
    """The PersianAiKit editor has a published build (starts in seconds); otherwise the first start builds from source."""
    kit = {"voice": "Voice", "photo": "Photo", "video": "Video"}.get(key)
    return bool(kit) and os.path.isfile(kit_dir(kit, "app", "PersianAiKit.%s.Server.exe" % kit))


KIT_DIRS = {"voice": "Voice", "photo": "Photo", "video": "Video"}
#: small per-editor packages on the site ({site}/3d/files/downloads/...), built by deploy/nm/build-kit-packages.sh
KIT_APP_PACK = {"voice": "kit-app-voice.zip", "photo": "kit-app-photo.zip", "video": "kit-app-video.zip"}


def site_base():
    """نشانیِ سایتِ NM را از node.json/تنظیمات برمی‌گرداند.

    خروجی: get…(…) | v.rstrip(…).
    """
    for path in (os.path.join(DATA, "node.json"), os.path.join(HERE, "site.json")):
        try:
            v = json.load(open(path, encoding="utf-8")).get("site")
            if v:
                return v.rstrip("/")
        except (OSError, ValueError):
            pass
    return (os.environ.get("NM_SITE") or CONFIG.get("site") or "").rstrip("/")


def find_dotnet():
    """A .NET SDK >= 8, also when it is not on PATH (installed after this window was opened, or per-user)."""
    cands = [shutil.which("dotnet")]
    for base in (os.environ.get("ProgramFiles"), os.environ.get("ProgramW6432"), r"C:\Program Files",
                 os.path.join(os.environ.get("LOCALAPPDATA", ""), "Microsoft"), os.path.expanduser("~")):
        if base:
            cands.append(os.path.join(base, "dotnet", "dotnet.exe" if sys.platform.startswith("win") else "dotnet"))
    cands += ["/usr/share/dotnet/dotnet", "/usr/lib/dotnet/dotnet", "/usr/bin/dotnet"]
    seen = set()
    for c in cands:
        if not c or c in seen or not os.path.isfile(c):
            continue
        seen.add(c)
        try:
            out = subprocess.run([c, "--list-sdks"], capture_output=True, text=True, timeout=30).stdout
            for line in out.splitlines():
                head = line.strip().split(".")[0]
                if head.isdigit() and int(head) >= 8:
                    return c
        except (OSError, subprocess.SubprocessError):
            pass
    return None


def ffmpeg_ok():
    """آیا ffmpeg روی این ماشین هست؟

    خروجی: bool(…) | os.path.isfile(…).
    اثر جانبی: نوشتن/تغییرِ فایل یا پوشه.
    فراخوانی می‌کند: kit_dir.
    فراخوانی‌شده از: همین فایل: ensure_editor, _editor_needs_work, preflight.
    """
    return bool(shutil.which("ffmpeg")) or os.path.isfile(kit_dir("Video", "tools", "ffmpeg", "bin", "ffmpeg.exe"))


def voice_models_ok():
    """آیا مدل‌های صدا (Voice) دانلود شده‌اند؟

    خروجی: os.path.isfile(…) | os.path.isdir(…) | any(…).
    فراخوانی می‌کند: kit_dir.
    فراخوانی‌شده از: همین فایل: ensure_editor, _editor_needs_work.
    """
    m = kit_dir("Voice", "models")
    v = os.path.join(m, "piper", "voices")
    return (os.path.isfile(os.path.join(m, "piper", "piper", "piper.exe")) and os.path.isdir(os.path.join(m, "vosk"))
            and os.path.isdir(v) and any(f.endswith(".onnx") for f in os.listdir(v)))


DOWNLOAD_STALL_S = int(os.environ.get("NM_STALL_S") or nm_fetch.STALL_DEFAULT)


def download_resumable(url, dest, tick=None, attempts=None):
    """Download with HTTP Range resume (nm_fetch.py): a flaky line that stops half-way continues from where it
    stopped, a site that is unreachable for a while is asked again with growing waits (up to 30 minutes without a single
    new byte), and the size + sha256 the site states for its own downloads are checked at the end. `attempts` is kept for
    old callers; the limit is time without progress now."""
    base = site_base()
    size = sha = None
    headers = {}
    if base and url.startswith(base + "/3d/files/downloads/"):
        token = (CONFIG or {}).get("token") or os.environ.get("NM_TOKEN") or ""
        size, sha = nm_fetch.site_file_info(base, token, url.rsplit("/", 1)[1])

    def say(msg):
        """پیامِ پیشرفتِ دانلود را (به‌ندرت) چاپ می‌کند.

        ورودی: msg.
        فراخوانی می‌کند: warn.
        """
        if tick:
            tick(msg.strip())
        if "problem" in msg or "again" in msg or "checksum" in msg:
            warn("download %s: %s" % (os.path.basename(dest), msg.strip()))
    try:
        nm_fetch.fetch_with_progress(url, dest, out=say, every=30.0, headers=headers, size=size, sha256=sha,
                                     stall=DOWNLOAD_STALL_S, sleep=lambda s: time.sleep(s))
    except nm_fetch.FetchError as e:
        raise RuntimeError("download %s failed: %s" % (url, e))
    return dest


def fetch_pack(name, tick=None):
    """Download one package from the site and unpack only missing files into <data>/tools/PersianAiKit."""
    base = site_base()
    if not base:
        raise RuntimeError("site URL unknown (site.json)")
    kit = kit_dir()
    tmp = os.path.join(WORK, name)
    os.makedirs(os.path.dirname(tmp), exist_ok=True)
    log("fetching %s from the site" % name)
    download_resumable("%s/3d/files/downloads/%s" % (base, name), tmp, tick)
    added = 0
    with zipfile.ZipFile(tmp) as z:
        for member in z.namelist():
            if member.endswith("/") or not member.startswith("PersianAiKit/"):
                continue
            target = os.path.join(kit, *member.split("/")[1:])
            if os.path.isfile(target):
                continue
            os.makedirs(os.path.dirname(target), exist_ok=True)
            with z.open(member) as src, open(target, "wb") as dst:
                shutil.copyfileobj(src, dst, 1024 * 1024)
            added += 1
    try:
        os.remove(tmp)
    except OSError:
        pass
    log("%s: %d file(s) unpacked" % (name, added))
    return added


#: speech-to-text on Windows: the voice editor published on a Linux server came with libvosk.so only (Vosk's package copies
#: the files of the machine that builds, not of the machine that runs) -> every voice.asr job failed with HTTP 503
VOSK_WIN_PACK = "kit-vosk-win-x64.zip"
VOSK_WIN_FILES = ("libvosk.dll", "libstdc++-6.dll", "libgcc_s_seh-1.dll", "libwinpthread-1.dll")


def ensure_vosk_native(tick=None):
    """کتابخانه‌های ویندوزیِ Vosk را کنارِ ویرایشگرِ صدا می‌گذارد، اگر نباشند.

    خروجی: True وقتی فایلی تازه آمد؛ روی سیستمِ غیرِ ویندوزی یا نصبِ کامل کاری نمی‌کند.
    اثر جانبی: دانلودِ یک بستهٔ ۱۲ مگابایتی از سایت.
    فراخوانی‌شده از: همین فایل: h_voice_asr.
    """
    if not sys.platform.startswith("win"):
        return False
    app = kit_dir("Voice", "app")
    if not os.path.isfile(os.path.join(app, "Vosk.dll")):
        return False
    if all(os.path.isfile(os.path.join(app, f)) for f in VOSK_WIN_FILES):
        return False
    log("voice: the Windows files of speech-to-text are missing; fetching them")
    return fetch_pack(VOSK_WIN_PACK, tick) > 0


def run_logged(cmd, logf, tick=None, timeout=2400, label="", env=None):
    """Run a long command, write its output to logf, keep the job alive with tick(); True on exit code 0."""
    os.makedirs(os.path.dirname(logf), exist_ok=True)
    with open(logf, "w", encoding="utf-8", errors="replace") as fh:
        p = subprocess.Popen(cmd, cwd=HERE, stdout=fh, stderr=subprocess.STDOUT, env=env)
        t0 = time.time()
        while p.poll() is None:
            if time.time() - t0 > timeout:
                p.kill()
                return False
            if tick:
                tick("%s ... %ds" % (label, int(time.time() - t0)))
            for _ in range(15):
                if p.poll() is not None:
                    break
                time.sleep(2)
    return p.returncode == 0


_NUGET = {}


def nuget_reachable():
    """Can `dotnet publish` download its NuGet packages? Asked once per run (a blocked nuget.org would otherwise
    make every build wait for minutes before failing)."""
    if "ok" not in _NUGET:
        try:
            with urllib.request.urlopen(urllib.request.Request("https://api.nuget.org/v3/index.json",
                                                               headers={"User-Agent": "UpMarket-node"}), timeout=8) as r:
                _NUGET["ok"] = r.status == 200
        except Exception:  # noqa: BLE001
            _NUGET["ok"] = False
    return _NUGET["ok"]


def ensure_editor(key, tick=None, background=False):
    """Make a PersianAiKit editor runnable without any manual setup: build it with the local .NET SDK
    (the owner has one), else take the ready build from the site; then fetch what it needs (ffmpeg, voice models).

    background=True (agent 2.6: started by the panel's desired state or by the start-up setup, nobody is waiting for it):
    outside the site's download window it raises DownloadDeferred instead of downloading. A job that needs the editor
    right now calls it with background=False and is never delayed."""
    kit = KIT_DIRS[key]
    root = kit_dir(kit)

    def gate(what):
        """دروازهٔ دانلودِ ویرایشگر: در پس‌زمینه فقط وقتی مجاز است که دانلود اجازه داشته باشد.

        ورودی: what.
        خطا: DownloadDeferred.
        فراخوانی می‌کند: download_allowed.
        """
        if background and not download_allowed():
            raise DownloadDeferred("%s editor: %s waits for the download window" % (key, what))

    if not os.path.isdir(os.path.join(root, "src")):
        try:                                       # the kit's source comes from the code folder (first start, or new code)
            nm_data.sync_kit(DATA, HERE)
        except Exception as e:  # noqa: BLE001
            warn("could not copy the editors' source into the data folder: %s" % e)
    if not editor_published(key):
        gate("the build / package")
        dn = find_dotnet()
        if dn and not nuget_reachable():
            log("%s: nuget.org is not reachable - taking the ready build from the site instead of building" % key)
            dn = None
        if dn:
            proj = os.path.join(root, "src", "PersianAiKit.%s.Server" % kit, "PersianAiKit.%s.Server.csproj" % kit)
            logf = os.path.join(LOGS, "build-%s.log" % key)
            log("%s: building the editor with %s (first time only; NuGet packages are downloaded) - log: logs\\build-%s.log" % (key, dn, key))
            ok = run_logged([dn, "publish", proj, "-c", "Release", "-o", os.path.join(root, "app"), "--nologo"],
                            logf, tick, label="building the %s editor" % key)
            if ok and editor_published(key):
                log("%s editor built" % key)
            else:
                warn("%s: dotnet publish failed (last lines of logs\\build-%s.log below) - taking the ready build from the site\n%s"
                     % (key, key, "\n".join(tail_lines(logf, 8))))
        if not editor_published(key):
            fetch_pack(KIT_APP_PACK[key], tick)
        if not editor_published(key):
            raise RuntimeError("the %s editor could not be prepared (no .NET build and no site package)" % key)
    if key == "video" and not ffmpeg_ok():
        gate("ffmpeg")
        fetch_pack("kit-ffmpeg.zip", tick)
    if key == "voice" and not voice_models_ok():
        gate("the voice models")
        fetch_pack("kit-models-voice-min.zip", tick)
    if key == "photo" and not os.path.isfile(os.path.join(root, "models", "upscale", "realesr-general-x4v3.onnx")):
        if background and not download_allowed():
            pass                       # optional model: the editor starts without it now; the next start inside the window fetches it
        else:
            try:
                fetch_pack("kit-models-photo.zip", tick)
            except Exception as e:  # noqa: BLE001 - optional model
                warn("photo upscaler model not fetched (%s); the editor works without it" % e)
    return True


def decode_log(raw):
    """A service log as text. Before 2.8 PowerShell 5.1's Tee-Object wrote it as UTF-16, which read as UTF-8 came out as
    "F u l l y Q u a l i f i e d ..." on the site; PowerShell's NativeCommandError frame lines are dropped too."""
    utf16 = raw[:2] in (b"\xff\xfe", b"\xfe\xff")
    if not utf16 and len(raw) > 16 and raw.count(b"\x00") > len(raw) // 4:
        utf16 = True
    if utf16:
        enc = "utf-16-be" if raw[:2] == b"\xfe\xff" else "utf-16-le"
        body = raw[2:] if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else raw
        # a seek may land mid-character: for mostly-ASCII UTF-16LE the zero bytes sit at odd offsets
        if enc == "utf-16-le" and body[0::2].count(b"\x00") > body[1::2].count(b"\x00"):
            body = body[1:]
        if len(body) % 2:
            body = body[:-1]
        text = body.decode(enc, "replace")
    else:
        text = raw.decode("utf-8", "replace")
    keep = []
    for ln in text.splitlines():
        s = ln.strip()
        if s == "+" or s.startswith(("+ CategoryInfo", "+ FullyQualifiedErrorId", "At line:", "+ ~", "+ &")):
            continue
        keep.append(ln.replace("\x00", ""))
    return "\n".join(keep)


def tail_lines(path, n=15):
    """n خطِ آخرِ فایلِ path را برمی‌گرداند؛ خطا ⇒ فهرستِ خالی.

    ورودی: path, n=15؛ خروجی: list | مقدار.
    فراخوانی می‌کند: decode_log.
    فراخوانی‌شده از: همین فایل: ensure_editor, setup_voice_service, ensure_voice_service, cmd_logs؛
    آزمون‌ها.
    """
    try:
        with open(path, "rb") as fh:
            fh.seek(0, 2)
            size = fh.tell()
            fh.seek(max(0, size - 16000))
            raw = fh.read()
        text = decode_log(raw)
        lines = [ln.rstrip() for ln in text.splitlines() if ln.strip()]
        return lines[-n:]
    except OSError:
        return []


# ───────────────────────────────────────────── logging (console + file + site)

class SiteLog:
    """Buffers WARNING/ERROR lines and ships them to the site so problems are visible in the panel."""

    def __init__(self):
        """سازنده: مقداردهیِ اولیهٔ شیء"""
        self.site = None
        self.buf = []
        self.lock = threading.Lock()
        self.last_flush = 0.0

    def add(self, level, message):
        """افزودن (متدِ «add»)

        ورودی: level, message.
        """
        with self.lock:
            self.buf.append({"level": level, "message": message[:3000],
                             "ts": datetime.now(timezone.utc).isoformat()})
            if len(self.buf) > 300:
                del self.buf[:-300]

    spool = None                      # outbox.LogSpool (agent 2.11): lines that could not be shipped wait in a file
    last_note = 0.0
    failures = 0

    def ship(self, lines):
        """خط‌های لاگ را به سایت (POST /api/v1/compute/log/) می‌فرستد.

        ورودی: lines.
        """
        self.site.post("/api/v1/compute/log/", {"lines": lines}, timeout=30)

    def flush(self, force=False):
        """لاگ‌های انباشته را (در صورتِ force یا گذشتنِ زمان) به سایت می‌فرستد.

        ورودی: force=False.
        فراخوانی می‌کند: self.ship.
        """
        if self.site is None:
            return
        with self.lock:
            if not self.buf or (not force and len(self.buf) < 20 and time.time() - self.last_flush < 30):
                return
            lines, self.buf = self.buf[:], []
            self.last_flush = time.time()
        try:
            if self.spool is not None:
                self.spool.drain(self.ship)            # older lines first
            self.ship(lines)
            self.failures = 0
        except Exception as e:  # noqa: BLE001 — never let log shipping break the loop
            if self.spool is not None:
                self.spool.add(lines)                  # survives a restart; shipped first when the site answers again
            else:
                with self.lock:
                    self.buf = lines + self.buf
            self.failures += 1
            if time.time() - self.last_note >= 300:    # one console note per five minutes, not one per attempt
                self.last_note = time.time()
                print("%s  [log shipping failed %d time(s), the lines wait on disk and are sent when the site answers: %s]" % (
                    time.strftime("%H:%M:%S"), self.failures, str(e)[:120]), flush=True)


SITE_LOG = SiteLog()


def log(msg, level="INFO"):
    """لاگ (متدِ «log»)

    ورودی: msg, level='INFO'.
    اثر جانبی: نوشتن/تغییرِ فایل یا پوشه.
    """
    line = "%s  %s%s" % (time.strftime("%H:%M:%S"), ("" if level == "INFO" else level + ": "), msg)
    print(line, flush=True)
    try:
        os.makedirs(LOGS, exist_ok=True)
        with open(os.path.join(LOGS, "agent.log"), "a", encoding="utf-8") as fh:
            fh.write(line + "\n")
    except OSError:
        pass
    if level in ("WARNING", "ERROR", "CRITICAL"):
        SITE_LOG.add(level, msg)


def warn(msg):
    """پیامِ هشدار (WARNING) را لاگ می‌کند.

    ورودی: msg.
    فراخوانی می‌کند: log.
    """
    log(msg, "WARNING")


def error(msg):
    """پیامِ خطا (ERROR) را لاگ می‌کند.

    ورودی: msg.
    فراخوانی می‌کند: log.
    """
    log(msg, "ERROR")


# ───────────────────────────────────────────── config & helpers

def save_node_json(cfg):
    """ذخیرهٔ «node json»

    ورودی: cfg.
    اثر جانبی: نوشتن/تغییرِ فایل یا پوشه.
    فراخوانی می‌کند: log, warn.
    فراخوانی‌شده از: همین فایل: enroll, load_config.
    """
    path = os.path.join(DATA, "node.json")
    try:
        os.makedirs(DATA, exist_ok=True)
        json.dump({"site": cfg["site"], "token": cfg["token"], "name": cfg["name"]},
                  open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
        log("Saved node.json (site, token, name) in the data folder %s" % DATA)
    except OSError as e:
        warn("could not write node.json: %s" % e)


def enroll(cfg, key):
    """Register this computer on the site with the site-wide enrollment key -> own token (same name = same node)."""
    name = cfg.get("name") or socket.gethostname()
    try:
        r = http("POST", cfg["site"] + "/api/v1/compute/enroll/", {"key": key, "name": name, "hostname": socket.gethostname()},
                 timeout=30)
    except urllib.error.HTTPError as e:
        detail = e.read()[:300].decode("utf-8", "replace")
        raise SiteError("enrollment refused (HTTP %s): %s" % (e.code, detail)) from e
    except (urllib.error.URLError, OSError) as e:
        raise SiteError("site unreachable (%s): %s" % (cfg["site"], e)) from e
    cfg["token"], cfg["name"] = r["token"], r["name"]
    log("enrolled as node '%s' (%s)" % (cfg["name"], "new" if r.get("created") else "existing"))
    save_node_json(cfg)
    return cfg


def load_config(interactive=False):
    """node.json in the data folder (saved after the first run; an older layout kept it next to agent.py) >
    environment variables > site.json next to agent.py (site URL only)."""
    cfg = {}
    path = os.path.join(DATA, "node.json")
    if not os.path.isfile(path) and os.path.isfile(os.path.join(HERE, "node.json")):
        path = os.path.join(HERE, "node.json")
    if os.path.isfile(path):
        try:
            cfg = json.load(open(path, encoding="utf-8"))
        except (OSError, ValueError) as e:
            warn("node.json could not be read (%s); ignoring it" % e)
            cfg = {}
    for key, env in (("site", "NM_SITE"), ("token", "NM_TOKEN"), ("name", "NM_NODE"), ("slots", "NM_SLOTS"),
                     ("enroll_key", "NM_ENROLL_KEY")):
        if os.environ.get(env):
            cfg[key] = os.environ[env]
    if not cfg.get("site"):
        try:
            cfg["site"] = json.load(open(os.path.join(HERE, "site.json"), encoding="utf-8")).get("site", "")
        except (OSError, ValueError):
            pass
    cfg["site"] = (cfg.get("site") or "").strip().rstrip("/")
    cfg["token"] = (cfg.get("token") or "").strip()
    cfg["name"] = (cfg.get("name") or socket.gethostname()).strip()
    try:
        cfg["slots"] = max(1, int(cfg.get("slots") or 1))
    except ValueError:
        cfg["slots"] = 1
    def ask(question):
        """پرسیدن (متدِ «ask»)

        ورودی: question؛ خروجی: str | input(question).strip(…).
        """
        try:
            return input(question).strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return ""
    if interactive and sys.stdin and sys.stdin.isatty():
        if not cfg["site"]:
            cfg["site"] = ask("Site URL (e.g. http://87.107.160.17:8040): ").rstrip("/")
        if cfg["site"] and not cfg["token"] and not cfg.get("enroll_key"):
            print("This computer is not registered yet.", flush=True)
            cfg["enroll_key"] = ask("Enrollment key (panel > Processing servers > Register a new server): ")
    if cfg["site"] and not cfg["token"] and cfg.get("enroll_key"):
        try:
            enroll(cfg, cfg["enroll_key"])
        except SiteError as e:
            error(str(e))
    elif cfg["site"] and cfg["token"] and not os.path.isfile(os.path.join(DATA, "node.json")):
        save_node_json(cfg)                       # NM_TOKEN given, or node.json of an older layout: keep it in the data folder
    return cfg


def service_url(key):
    """نشانیِ «service»

    ورودی: key؛ خروجی: rstrip(…).
    """
    env, default = SERVICES[key]
    return os.environ.get(env, default).rstrip("/")


def listening(url, timeout=1.0):
    """آیا چیزی روی نشانیِ url گوش می‌دهد؟ (اتصالِ TCP با مهلت)

    ورودی: url, timeout=1.0؛ خروجی: bool.
    اثر جانبی: درخواستِ شبکه (HTTP).
    """
    p = urllib.parse.urlparse(url)
    try:
        with socket.create_connection((p.hostname or "127.0.0.1", p.port or 80), timeout=timeout):
            return True
    except OSError:
        return False


def http(method, url, data=None, headers=None, timeout=60, raw=False):
    """Plain HTTP request. data: dict/list => JSON; bytes => as is; None => no body. Returns dict (JSON) or bytes."""
    h = {"Accept": "application/json, */*"}
    body = None
    if isinstance(data, (dict, list)):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        h["Content-Type"] = "application/json; charset=utf-8"
    elif data is not None:
        body = data
    h.update(headers or {})
    req = urllib.request.Request(url, data=body, headers=h, method=method)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        payload = r.read()
        ctype = r.headers.get("Content-Type", "")
        if raw:
            return payload, dict(r.headers)
        if "json" in ctype:
            return json.loads(payload.decode("utf-8")) if payload else {}
        return payload


def multipart(fields, files):
    """multipart/form-data body. files: {field: (filename, bytes)}"""
    boundary = uuid.uuid4().hex
    parts = []
    for k, v in (fields or {}).items():
        parts.append(("--%s\r\nContent-Disposition: form-data; name=\"%s\"\r\n\r\n%s\r\n" % (boundary, k, v)).encode("utf-8"))
    for k, (name, content) in (files or {}).items():
        ctype = mimetypes.guess_type(name)[0] or "application/octet-stream"
        parts.append(("--%s\r\nContent-Disposition: form-data; name=\"%s\"; filename=\"%s\"\r\nContent-Type: %s\r\n\r\n" % (
            boundary, k, name, ctype)).encode("utf-8") + content + b"\r\n")
    parts.append(("--%s--\r\n" % boundary).encode("utf-8"))
    return b"".join(parts), "multipart/form-data; boundary=%s" % boundary


class SiteError(Exception):
    """استثناءِ «SiteError»"""
    pass


class Site:
    """The main site (static IP)."""

    def __init__(self, base, token):
        """سازنده: مقداردهیِ اولیهٔ شیء

        ورودی: base, token.
        """
        self.base = base
        self.token = token

    def _req(self, method, path, data=None, headers=None, timeout=60, raw=False):
        """درخواستِ HTTP به سایت را با توکنِ نود می‌فرستد و پاسخ را برمی‌گرداند.

        ورودی: method, path, data=None, headers=None, timeout=60, raw=False؛ خروجی: http(…).
        خطا: SiteError، JobLost.
        فراخوانی می‌کند: http.
        فراخوانی‌شده از: متدهای همین کلاس: post, get_json, upload.
        """
        h = {"Authorization": "Node " + self.token}
        h.update(headers or {})
        try:
            return http(method, self.base + path, data, h, timeout=timeout, raw=raw)
        except urllib.error.HTTPError as e:
            detail = e.read()[:300].decode("utf-8", "replace")
            if e.code == 403 and "/jobs/" in path:
                raise JobLost("the site gave this job to another attempt: %s" % detail) from e
            if e.code in (401, 403):
                raise SiteError("site rejected the node token (HTTP %s). The token was rotated or the node was deleted: "
                                "delete node.json in the data folder (%s) and run START.bat again with the enrollment "
                                "key. %s" % (e.code, DATA, detail)) from e
            raise SiteError("%s %s -> HTTP %s %s" % (method, path, e.code, detail)) from e
        except (urllib.error.URLError, socket.timeout, OSError) as e:
            raise SiteError("site unreachable (%s): %s" % (self.base, e)) from e

    def post(self, path, data=None, timeout=60):
        """ارسال (متدِ «post»)

        ورودی: path, data=None, timeout=60؛ خروجی: self._req(…).
        فراخوانی می‌کند: self._req.
        """
        return self._req("POST", path, data if data is not None else {}, timeout=timeout)

    def get_json(self, path, timeout=30):
        """دریافتِ «json»

        ورودی: path, timeout=30؛ خروجی: self._req(…).
        فراخوانی می‌کند: self._req.
        """
        return self._req("GET", path, timeout=timeout)

    def download(self, path, dest, timeout=600, attempts=5, extra=None):
        """Streamed download with a short read timeout and a size check, retried: on a flaky line a body can stop
        half-way (seen 1405/07/27: 45 KB of 873 KB, then silence) and a single long read would hang the job.
        Agent 2.11: what already arrived (<dest>.part) is kept and asked for again with `Range: bytes=N-` (a site that answers 200
        instead of 206 simply sends the whole file again), so a big job package survives a line that drops several times.
        `extra`: more request headers. The attempts are counted from the last byte that arrived (2.65: a weak line)."""
        last = None
        tmp = dest + ".part"
        attempt = done = tried = 0
        while attempt < attempts:
            attempt, tried = attempt + 1, tried + 1
            try:
                have = os.path.getsize(tmp) if os.path.isfile(tmp) else 0
                headers = dict(extra or {}, Authorization="Node " + self.token)
                if have:
                    headers["Range"] = headers["X-Resume-Range"] = "bytes=%d-" % have      # دومی: nginx ِ سایت اولی را دور می‌ریزد
                req = urllib.request.Request(self.base + path, headers=headers)
                with urllib.request.urlopen(req, timeout=45) as r:
                    length = int(r.headers.get("Content-Length") or 0)
                    resumed = bool(have) and getattr(r, "status", 200) == 206
                    got = have if resumed else 0
                    expected = (have + length) if (resumed and length) else length
                    with open(tmp, "ab" if resumed else "wb") as fh:
                        while True:
                            chunk = nm_fetch.some(r, 256 * 1024)      # هرچه رسید همان لحظه روی دیسک
                            if not chunk:
                                break
                            fh.write(chunk)
                            got += len(chunk)
                if expected and got != expected:
                    raise OSError("truncated download: %d of %d bytes" % (got, expected))
                os.replace(tmp, dest)
                if tried > 1:
                    log("download ok on attempt %d (%d bytes%s)" % (tried, got, ", resumed" if resumed else ""))
                return
            except urllib.error.HTTPError as e:
                if e.code == 416:                      # the kept part does not fit the file any more: start again
                    try:
                        os.remove(tmp)
                    except OSError:
                        pass
                    last = e
                    continue
                if e.code in (401, 403, 404):
                    raise SiteError("GET %s -> HTTP %s" % (path, e.code)) from e
                last = e
            except (urllib.error.URLError, socket.timeout, OSError) as e:
                last = e
            have = os.path.getsize(tmp) if os.path.isfile(tmp) else 0
            if have > done:                            # something arrived: a weak line, not a dead one
                attempt, done = 1, have
            warn("download %s failed (attempt %d/%d): %s" % (path, attempt, attempts, last))
            time.sleep(min(30, 3 * attempt))
        raise SiteError("download failed after %d attempts: %s" % (attempts, last))

    def upload(self, path, files, timeout=1800, attempts=8, sleep=None):
        """Upload output files; a site that is briefly unreachable is asked again (8 tries, the waits grow 5 -> 60 s: about
        4 minutes in all). A rejected upload (HTTP 4xx) is not repeated."""
        body, ctype = multipart({}, files)
        last = None
        for attempt in range(1, attempts + 1):
            try:
                return self._req("POST", path, body, {"Content-Type": ctype}, timeout=timeout)
            except SiteError as e:
                if "HTTP 4" in str(e):
                    raise
                last = e
                warn("upload %s failed (attempt %d/%d): %s" % (path, attempt, attempts, e))
                if attempt < attempts:
                    (sleep or time.sleep)(min(60, 5 * 2 ** (attempt - 1)))
        raise last


# ───────────────────────────────────────────── capabilities

def gpu_names():
    """نامِ GPUهای نصب‌شده را از nvidia-smi برمی‌گرداند؛ نبود ⇒ فهرستِ خالی.

    خروجی: list.
    اثر جانبی: نوشتن/تغییرِ فایل یا پوشه، اجرای فرایندِ خارجی.
    فراخوانی‌شده از: همین فایل: check, preflight, h_node_bench.
    """
    exe = shutil.which("nvidia-smi")
    if not exe:
        return []
    try:
        out = subprocess.run([exe, "--query-gpu=name,memory.total", "--format=csv,noheader"], capture_output=True,
                             text=True, timeout=15).stdout
        return [line.strip() for line in out.splitlines() if line.strip()]
    except (OSError, subprocess.SubprocessError):
        return []


def blender_path():
    """مسیرِ «blender»

    خروجی: None | c.
    اثر جانبی: نوشتن/تغییرِ فایل یا پوشه.
    فراخوانی‌شده از: همین فایل: check؛ فایل‌های دیگر: processing/up3d_jobs.py.
    """
    cands = [os.environ.get("UP3D_BLENDER", ""), os.path.join(DATA, "vendor", "blender", "blender.exe"),
             os.path.join(DATA, "vendor", "blender", "blender")]
    pf = os.environ.get("ProgramFiles", r"C:\Program Files")
    base = os.path.join(pf, "Blender Foundation")
    if os.path.isdir(base):
        cands += sorted(glob.glob(os.path.join(base, "*", "blender.exe")), reverse=True)
    cands.append(shutil.which("blender") or "")
    for c in cands:
        if c and os.path.isfile(c):
            return c
    return None


def load_profiles():
    """بارگذاریِ «profiles»

    خروجی: list | json.load(…).
    """
    path = os.path.join(BRIDGE_DIR, "profiles.json")
    try:
        return json.load(open(path, encoding="utf-8"))
    except (OSError, ValueError):
        return []


def memory_mb():
    """(total_mb, free_mb) of system RAM — Windows via GlobalMemoryStatusEx, Linux via /proc/meminfo."""
    try:
        if sys.platform.startswith("win"):
            import ctypes

            class MS(ctypes.Structure):
                """کلاسِ «MS»"""
                _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong), ("ullTotalPhys", ctypes.c_ulonglong),
                            ("ullAvailPhys", ctypes.c_ulonglong), ("ullTotalPageFile", ctypes.c_ulonglong),
                            ("ullAvailPageFile", ctypes.c_ulonglong), ("ullTotalVirtual", ctypes.c_ulonglong),
                            ("ullAvailVirtual", ctypes.c_ulonglong), ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
            m = MS()
            m.dwLength = ctypes.sizeof(MS)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
            return m.ullTotalPhys // 2 ** 20, m.ullAvailPhys // 2 ** 20
        info = {}
        for line in open("/proc/meminfo"):
            k, v = line.split(":", 1)
            info[k] = int(v.strip().split()[0])
        return info["MemTotal"] // 1024, info.get("MemAvailable", info.get("MemFree", 0)) // 1024
    except Exception:  # noqa: BLE001
        return None, None


def vram_mb():
    """(used_mb, total_mb) of the first NVIDIA GPU, via nvidia-smi."""
    exe = shutil.which("nvidia-smi")
    if not exe:
        return None, None
    try:
        out = subprocess.run([exe, "--query-gpu=memory.used,memory.total", "--format=csv,noheader,nounits"],
                             capture_output=True, text=True, timeout=15).stdout.strip().splitlines()
        used, total = [int(float(x)) for x in out[0].split(",")[:2]]
        return used, total
    except Exception:  # noqa: BLE001
        return None, None


class ServiceManager:
    """Starts/stops local services on the panel's request and frees GPU memory when switching engines.

    Services the agent started itself can be stopped; a service someone else started is "external":
    for Ollama we can still unload its models, for ComfyUI we can free its VRAM, others are left alone."""

    def __init__(self):
        """سازنده: مقداردهیِ اولیهٔ شیء

        فراخوانی می‌کند: load_services_cfg.
        """
        self.cfg = load_services_cfg()
        self.procs = {}          # key -> Popen we started
        self.warned = set()
        self.start_fails = {}    # key -> [how many starts failed in a row, when the last one did]
        self.deferred = {}       # editor key -> when we last said it waits for the download window
        self.applied = None
        self.lock = threading.Lock()

    # ---- state
    def running(self, key):
        """آیا سرویسِ key (روی نشانیِ تنظیم‌شده) بالاست؟

        ورودی: key؛ خروجی: bool(…) | listening(…).
        فراخوانی می‌کند: listening, service_url.
        """
        url_key = self.cfg.get(key, {}).get("url")
        if url_key:
            return listening(service_url(url_key), 0.8)
        p = self.procs.get(key)
        return bool(p and p.poll() is None)

    def startable(self, key):
        """آیا می‌شود سرویسِ key را (از راهِ فرمانِ شروع) راه انداخت؟

        ورودی: key؛ خروجی: bool | audio_installed(…).
        فراخوانی می‌کند: audio_installed.
        """
        if key in AUDIO_ENGINES:
            return audio_installed(key)
        cmd = (self.cfg.get(key, {}).get("start") or "").strip()
        if not cmd:
            return False
        if "${NM_COMFY_BAT}" in cmd and not os.environ.get("NM_COMFY_BAT"):
            return False
        # 2.53: the panel said "ready" for an hour while ComfyUI's folder had moved away. A program that is not there, or that
        # failed twice in a row just now, is not offered; ten minutes later it may be tried again.
        if key == "comfyui" and comfy_start_gone(cmd):
            return False
        fails, last = self.start_fails.get(key) or (0, 0.0)
        return not (fails >= 2 and time.time() - last < START_RETRY_S)

    def _start_failed(self, key):
        """یک شروعِ ناموفقِ سرویسِ key را می‌شمارد (startable دو بارِ پشتِ هم را «فعلاً نه» می‌خواند)؛ خروجی: False."""
        self.start_fails[key] = [(self.start_fails.get(key) or [0])[0] + 1, time.time()]
        return False

    def startable_map(self):
        """نگاشتِ «startable»

        خروجی: dict.
        فراخوانی می‌کند: self.startable.
        """
        return {key: self.startable(key) for key in SERVICE_KEYS}

    def managed_map(self):
        """نگاشتِ «managed»

        خروجی: out.
        فراخوانی می‌کند: self.running.
        """
        out = {}
        for key in SERVICE_KEYS:
            p = self.procs.get(key)
            if p and p.poll() is None:
                out[key] = "agent"
            elif self.running(key):
                out[key] = "external"
            else:
                out[key] = "off"
        return out

    # ---- commands
    def _command(self, key):
        """فرمانِ شروعِ سرویسِ key را برمی‌گرداند؛ تنظیم‌نشده ⇒ رشتهٔ خالی.

        ورودی: key؛ خروجی: cmd | None.
        فراخوانی می‌کند: resolve_here.
        فراخوانی‌شده از: متدهای همین کلاس: start.
        """
        cmd = (self.cfg.get(key, {}).get("start") or "").strip()
        for var in ("NM_COMFY_BAT",):
            cmd = cmd.replace("${%s}" % var, os.environ.get(var, ""))
        # 2.46: no trailing backslash ("C:\data\" + quote would escape the quote on the Windows command line)
        cmd = cmd.replace("${NM_AGENT_PID}", str(os.getpid())).replace("${NM_DATA}", DATA.rstrip("\\/") or DATA)
        cmd = cmd.strip()
        if not cmd:
            return None
        first = cmd.split('"')[1] if cmd.startswith('"') else cmd.split(" ")[0]
        if first.lower().endswith((".bat", ".cmd", ".exe")) and not os.path.isabs(first):
            cand = resolve_here(first)                    # venvs\..\python.exe, tools\PersianAiKit\..: data folder
            if cand and os.path.isfile(cand):
                if cmd.startswith('"'):
                    cmd = '"%s"%s' % (cand, cmd[len(first) + 2:])
                else:
                    cmd = '"%s"%s' % (cand, cmd[len(first):])
        return cmd

    def log_path(self, key):
        """لاگِ «path»

        ورودی: key؛ خروجی: os.path.join(…).
        """
        return os.path.join(LOGS, "service-%s.log" % key)

    @staticmethod
    def _ps_command(cmd):
        """'"C:\\x\\Run-Server.bat" args' / 'ollama serve' -> PowerShell call operator form."""
        if cmd.startswith('"'):
            first, rest = cmd[1:].split('"', 1)
        else:
            parts = cmd.split(" ", 1)
            first, rest = parts[0], (parts[1] if len(parts) > 1 else "")
        return "& '%s' %s" % (first.replace("'", "''"), rest.strip())

    @staticmethod
    def _program_of(cmd):
        """نامِ برنامهٔ فرمان را (بدونِ آرگومان) برمی‌گرداند.

        ورودی: cmd؛ خروجی: مقدار.
        فراخوانی‌شده از: متدهای همین کلاس: _start_windows.
        """
        if cmd.startswith('"'):
            return cmd[1:].split('"', 1)[0]
        return cmd.split(" ", 1)[0]

    def _start_windows(self, key, cmd, logf, env):
        """2.8: cmd.exe straight into a UTF-8 log, no PowerShell. PowerShell 5.1 turned every stderr line into a
        NativeCommandError, wrote the log as UTF-16 (unreadable on the site) and ran a .bat from the agent's folder -
        ComfyUI's run_nvidia_gpu.bat calls .\\python_embeded\\python.exe relative to its own folder, so it stopped at once
        ("comfyui exited right after start (code 1)", 2026-11-08). A .bat/.cmd now runs in its own folder, the way a double-click
        runs it; anything else (python.exe audio\\x.py, ollama serve) keeps the code folder. The previous log is kept as *.prev.log."""
        prog = self._program_of(cmd)
        cwd = HERE
        if prog.lower().endswith((".bat", ".cmd")) and os.path.isabs(prog) and os.path.isfile(prog):
            cwd = os.path.dirname(prog)
        if key == "comfyui":
            cmd = comfy_without_browser(cmd)              # still runs in ComfyUI's own folder (cwd above)
        env = dict(env)
        env.setdefault("PYTHONUNBUFFERED", "1")
        env.setdefault("PYTHONIOENCODING", "utf-8")
        try:
            if os.path.isfile(logf):
                os.replace(logf, logf[:-4] + ".prev.log")
        except OSError:
            pass
        fh = open(logf, "wb")
        try:
            fh.write(("===== %s  start %s: %s  (folder: %s) =====\r\n" % (
                time.strftime("%Y-%m-%d %H:%M:%S"), key, cmd, cwd)).encode("utf-8"))
            fh.flush()
            flags = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
            return subprocess.Popen('cmd.exe /d /s /c "%s"' % cmd, cwd=cwd, env=env, stdout=fh, stderr=subprocess.STDOUT,
                                    stdin=subprocess.DEVNULL, creationflags=flags)
        finally:
            fh.close()            # the child has its own handle

    def start(self, key, wait=True, tick=None, background=False):
        """background=True: the panel's desired state started it (nobody is waiting): an editor that still has to be built /
        downloaded waits for the download window instead of blocking the main loop; jobs (tick given) never wait."""
        if self.running(key):
            return True
        cmd = self._command(key)
        if not cmd or (key == "comfyui" and COMFY_PLACEHOLDER in (self.cfg["comfyui"].get("start") or "")):
            if key not in self.warned:
                self.warned.add(key)
                warn("cannot start %s: no start command (edit services.json%s)" % (
                    key, ' -> "comfyui" -> "start" = path of run_nvidia_gpu.bat, or set NM_COMFY_BAT' if key == "comfyui" else ""))
            return False
        if key in KIT_DIRS:
            try:
                ensure_editor(key, tick, background=background)
            except DownloadDeferred as e:
                if time.time() - self.deferred.get(key, 0.0) > 1800:      # said once per half hour, not on every heartbeat
                    self.deferred[key] = time.time()
                    log("%s (%s)" % (e, window_hint()))
                return False
            except Exception as e:  # noqa: BLE001
                error("cannot prepare the %s editor: %s" % (key, e))
                return False
        os.makedirs(LOGS, exist_ok=True)
        env = dict(os.environ, NM_DATA=DATA)              # the audio workers / worker-3d.bat find models\ vendor\ there
        if key == "ollama" and gpu is not None:
            env = gpu.ollama_env(env)                     # flash attention, q8 KV cache, one model, no parallel: the GPU gets it all
            log("ollama: started with OLLAMA_FLASH_ATTENTION=%s OLLAMA_KV_CACHE_TYPE=%s OLLAMA_MAX_LOADED_MODELS=%s OLLAMA_NUM_PARALLEL=%s" % (
                env.get("OLLAMA_FLASH_ATTENTION"), env.get("OLLAMA_KV_CACHE_TYPE"), env.get("OLLAMA_MAX_LOADED_MODELS"),
                env.get("OLLAMA_NUM_PARALLEL")))
        if key == "photo":
            env.update(photo_ai_env(env))   # «smart edit» of the photo kit -> this node's Ollama vision model
        dn = find_dotnet() if key in KIT_DIRS else None
        if dn and not shutil.which("dotnet"):
            env["PATH"] = os.path.dirname(dn) + os.pathsep + env.get("PATH", "")
        logf = self.log_path(key)
        log("starting %s: %s  (output: logs\\%s)" % (key, cmd, os.path.basename(logf)))
        try:
            if sys.platform.startswith("win"):
                self.procs[key] = self._start_windows(key, cmd, logf, env)
            else:
                self.procs[key] = subprocess.Popen("%s >> '%s' 2>&1" % (cmd, logf), cwd=HERE, shell=True, env=env,
                                                   start_new_session=True)
        except OSError as e:
            error("could not start %s: %s" % (key, e))
            return self._start_failed(key)
        if not wait:
            return True
        deadline = time.time() + int(self.cfg.get(key, {}).get("ready_timeout") or 60)
        next_note = time.time() + 60
        while time.time() < deadline:
            if self.running(key):
                log("%s is up" % key)
                self.start_fails.pop(key, None)
                return True
            p = self.procs.get(key)
            if p and p.poll() is not None and self.cfg.get(key, {}).get("url"):
                error("%s exited right after start (code %s). Last lines of logs\\%s:\n%s" % (
                    key, p.returncode, os.path.basename(logf), "\n".join(tail_lines(logf, 40)) or "(empty)"))
                return self._start_failed(key)
            if time.time() > next_note:
                next_note = time.time() + 30
                last = tail_lines(logf, 1)
                log("still waiting for %s ... %s" % (key, (last[0][:120] if last else "")))
                if tick:
                    tick("starting %s ..." % key)
            time.sleep(2)
        warn("%s did not come up within %ss. Last lines of logs\\%s:\n%s" % (
            key, int(self.cfg.get(key, {}).get("ready_timeout") or 60), os.path.basename(logf), "\n".join(tail_lines(logf, 40)) or "(empty)"))
        return self._start_failed(key)

    def stop(self, key):
        """یک سرویسِ محلی (ComfyUI/Ollama/…) را متوقف و حافظهٔ GPU را آزاد می‌کند؛ موفق‌بودن را
        برمی‌گرداند.

        ورودی: key؛ خروجی: bool | self.free_comfy(…) | self.unload_ollama(…).
        اثر جانبی: اجرای فرایندِ خارجی.
        فراخوانی می‌کند: self.running, log, self.unload_ollama, self.free_comfy, warn.
        """
        p = self.procs.get(key)
        if p and p.poll() is None:
            log("stopping %s (pid %s)" % (key, p.pid))
            try:
                if sys.platform.startswith("win"):
                    subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], capture_output=True, timeout=30)
                else:
                    import signal
                    os.killpg(os.getpgid(p.pid), signal.SIGTERM)
            except Exception as e:  # noqa: BLE001
                warn("stop %s failed: %s" % (key, e))
            self.procs.pop(key, None)
            return True
        if self.running(key):
            if key == "ollama":
                return self.unload_ollama()
            if key == "comfyui":
                return self.free_comfy()
            if key not in self.warned:
                self.warned.add(key)
                warn("%s was started outside the agent; it cannot be stopped from the panel (only services the agent started can)" % key)
            return False
        return True

    def unload_ollama(self):
        """Free VRAM held by Ollama models (keeps the server running)."""
        if not self.running("ollama"):
            return True
        base = service_url("ollama")
        try:
            ps = http("GET", base + "/api/ps", timeout=10)
            names = [m.get("name") for m in (ps.get("models") or []) if m.get("name")] if isinstance(ps, dict) else []
            for name in names:
                http("POST", base + "/api/generate", {"model": name, "keep_alive": 0}, timeout=60)
            if names:
                log("ollama: unloaded %s" % ", ".join(names))
            return True
        except Exception as e:  # noqa: BLE001
            warn("ollama unload failed: %s" % e)
            return False

    def free_comfy(self):
        """Ask ComfyUI to drop its models and cached memory (server keeps running)."""
        if not self.running("comfyui"):
            return True
        try:
            http("POST", service_url("comfyui") + "/free", {"unload_models": True, "free_memory": True}, timeout=60, raw=True)
            log("comfyui: models unloaded / memory freed")
            return True
        except Exception as e:  # noqa: BLE001
            warn("comfyui free failed: %s" % e)
            return False

    def wait_for_comfy(self, tick=None, max_s=1800):
        """پیش از مدلِ متن یا صدا: تا وقتی ComfyUI چیزی می‌سازد صبر می‌کند. خروجی: ثانیه‌های انتظار.

        کارهای خودِ عامل نوبتی‌اند، پس این کلیپِ برنامهٔ دیگری است یا آدمی که خودش با ComfyUI کار می‌کند. مدلِ متن کنارِ کلیپِ نیمه‌کاره
        روی یک کارتِ ۱۲ گیگی قفل می‌شد: ۲۵ دقیقه نه متن جلو رفت نه کلیپ (۱۴۰۵/۱۰/۰۹). بی‌پاسخ یا خاموش ⇐ انتظار ندارد؛ سقف نیم ساعت.
        همتا: InstAI gpu/arbiter.py (comfy_at_work). فراخوانی‌شده از: prepare_for, prepare_audio.
        """
        t0 = time.time()
        while self.running("comfyui"):
            try:
                q = http("GET", service_url("comfyui") + "/queue", timeout=10)
            except Exception:  # noqa: BLE001 - it cannot be told: behave as before
                break
            if not isinstance(q, dict) or not (q.get("queue_running") or q.get("queue_pending")):
                break
            waited = time.time() - t0
            if waited >= max_s:
                warn("ComfyUI has been busy for %d minutes - this job goes ahead next to it" % (max_s // 60))
                break
            if tick:
                tick("کارتِ گرافیک دارد عکس یا کلیپِ برنامهٔ دیگری را می‌سازد؛ بعد از آن نوبتِ این کار است")
            time.sleep(3)
        return time.time() - t0

    # ---- panel desired state
    def apply(self, desired):
        """Bring services to the panel's desired state; missing key = leave as is (node default)."""
        if not isinstance(desired, dict):
            return
        with self.lock:
            prev = self.applied or {}
            for key, want in desired.items():
                if key not in SERVICE_KEYS:
                    continue
                if want and not self.running(key):
                    self.start(key, background=True)      # "on": keep it alive (a download it needs waits for the window)
                elif want is False and prev.get(key) != want and self.running(key):
                    self.stop(key)                        # "off": stop it when the panel switches it off
            for key in AUDIO_ENGINES:                     # a voice model switched off in the panel: free its VRAM now
                if not audio_allowed(key) and key in self.procs and self.procs[key].poll() is None:
                    log("audio: %s was switched off in the panel - stopping it" % AUDIO_ENGINES[key]["label"])
                    self.stop(key)
            self.applied = dict(desired)

    def default_boot(self, desired):
        """Node default when the panel has not decided: the 3D worker starts if Blender and the up3d folder exist."""
        if "worker3d" not in (desired or {}) and blender_path() and os.path.isdir(os.path.join(HERE, "up3d")):
            self.start("worker3d", wait=False)

    def reap_comfy(self, idle_s=None):
        """حافظهٔ ComfyUI را بعد از مدتی بی‌کاری پس می‌گیرد (مدل‌ها از کارت و رم بیرون می‌آیند؛ خودِ برنامه روشن می‌ماند).

        ComfyUI keeps the last models in system RAM after a job (~8 GB of the 16 GB node): Windows then had no memory left and even
        the SSH login of the PC was refused. One POST /free, NM_COMFY_IDLE_S seconds (default 600) after the last ComfyUI job;
        nothing happens while a job runs or when the memory was already given back.
        فراخوانی‌شده از: حلقهٔ اصلی، کنارِ reap_audio.
        """
        last = COMFY_USE.get("last")
        if not last or COMFY_USE.get("busy"):
            return False
        idle_s = float(idle_s if idle_s is not None else (os.environ.get("NM_COMFY_IDLE_S") or 600))
        if time.time() - last < idle_s:
            return False
        COMFY_USE["last"] = None                      # once per idle spell, also when ComfyUI is already off
        if not self.running("comfyui"):
            return False
        log("comfyui: idle for %d min - giving its memory back" % (idle_s // 60))
        return self.free_comfy()

    def prepare_for(self, kind, auto_switch, tick=None, payload=None):
        """Before a job: make sure its engine is up; with auto-switch also free the other engine's memory."""
        if kind == "ollama.pull":
            return        # a download loads no model: nothing to free, and h_ollama_pull starts / waits for the server itself
        if kind == "photo.matting":
            return        # runs in its own Python (photo_matting.py): no service to start (not even the photo kit's)
        audio = audio_engine_for(kind, payload)
        if audio:
            return self.prepare_audio(audio, auto_switch, tick, purpose=audio_purpose(kind, payload))
        family = kind.split(".", 1)[0]
        need = NEEDS_SERVICE.get(family)
        if not need:
            return
        if need == "ollama":
            self.wait_for_comfy(tick)
        if auto_switch:
            voice_was_on = any(p.poll() is None for k, p in (getattr(self, "procs", None) or {}).items() if k in AUDIO_ENGINES)
            if need in ("comfyui", "ollama"):
                self.stop_audio()                 # a GPU audio engine left loaded would starve ComfyUI / Ollama
            if voice_was_on or not self.card_is_ready(need, payload):
                self.hand_over_vram(need, kind)
            if not self.running(need):
                log("auto-switch: %s job needs %s — starting it" % (kind, need))
                if not self.start(need, tick=tick) and not self.running(need):
                    # 2.46: the engine did not come up = the node is not ready, not the job's fault: back to the queue, no attempt
                    raise NodeNotReady(
                        "SERVICE_DOWN: %s did not start on this node; last lines of logs\\service-%s.log:\n%s" % (
                            need, need, "\n".join(tail_lines(self.log_path(need), 6)) or "(empty)"),
                        why_fa="سرویسِ «%s» روی سرورِ پردازشِ «%s» بالا نیامد؛ کار بی‌آن‌که تلاشی حساب شود به صف برگشت" % (
                            need, CONFIG.get("name") or "?"),
                        wait_s=900)
        elif not self.running(need):
            raise RuntimeError("%s is not running on this node and auto-switch is off (turn it on in the panel or start the service)" % need)
        else:
            # auto-switch off: nothing is started or stopped, but the other engine's MODELS are still let go of (they reload on their
            # next use) - otherwise Ollama / ComfyUI would be pushed to the weak CPU by the memory the other one still holds
            self.hand_over_vram(need, kind)

    def card_is_ready(self, need, payload=None):
        """آیا کارتِ گرافیک همین حالا دستِ همان موتوری است که کار لازم دارد (پس تحویل و انتظار لازم نیست)؟

        The hand-over waits until nvidia-smi shows freed memory. When the engine of the last job is also the engine of this job, there is
        nothing to free: every text job of a series waited 14 s in front of a model that was already loaded (12/27: 35-50 s for a 20 s answer).
          * ollama: /api/ps lists the model of this job, (almost) completely in VRAM;
          * comfyui: ComfyUI had the last GPU job, Ollama holds no model and no other program is listed in gpu-peers.json.
        ورودی: need («ollama» یا «comfyui»)، payload ِ کار؛ خروجی: bool (در هر تردیدی False = راهِ همیشگی). فراخوانی‌شده از: prepare_for.
        """
        try:
            if gpu is None or need not in ("ollama", "comfyui") or not self.running(need):
                return False
            models = []
            if self.running("ollama"):
                ps = http("GET", service_url("ollama") + "/api/ps", timeout=10)
                models = [m for m in ((ps or {}).get("models") or []) if isinstance(m, dict)]
            if need == "comfyui":
                return not models and COMFY_USE.get("last") is not None and not gpu.peers(DATA)
            full = lambda n: n if ":" in n else n + ":latest"  # noqa: E731
            want = full(str((payload or {}).get("model") or "?"))
            return any(full(str(m.get("name") or m.get("model") or "")) == want and (m.get("size_vram") or 0) >= 0.9 * (m.get("size") or 1) for m in models)
        except Exception:  # noqa: BLE001 - no answer: do it the safe way
            return False

    def hand_over_vram(self, need, kind):
        """VRAM coordination between Ollama, ComfyUI and the other programs on this PC (InstAI ... <data>/gpu-peers.json): before a
        ComfyUI job Ollama's models are unloaded (keep_alive 0), before an Ollama job ComfyUI frees its models (POST /free); then
        nvidia-smi is watched until the memory is really back, so neither engine is pushed to the CPU."""
        if need not in ("comfyui", "ollama"):
            return
        before = vram_mb()[0] if gpu is not None else None
        if need == "comfyui":
            self.unload_ollama()
        elif need == "ollama":
            self.free_comfy()
        if gpu is not None:
            try:
                gpu.free_peers(DATA, lambda url: http("POST", url, b"", timeout=15, raw=True))   # InstAI & co (gpu-peers.json)
                freed = gpu.settle_vram(before)
                if freed:
                    log("VRAM hand-over: %d MB freed for the %s job" % (freed, kind))
                used, total = vram_mb()
                if total and used is not None and used > 0.6 * total:
                    apps = gpu.compute_apps()
                    names = ", ".join("%s%s" % (a["name"], " (%d MB)" % a["vram_mb"] if a.get("vram_mb") else "") for a in apps[:6])
                    warn("VRAM hand-over: %d of %d MB are still in use after the other engine let go%s - this job may spill onto the CPU. "
                         "Programs that hold the card can be listed in <data>/gpu-peers.json so they let go too" % (
                             used, total, (" (GPU programs: %s)" % names) if names else ""))
            except Exception as e:  # noqa: BLE001
                warn("VRAM hand-over check failed: %s" % e)

    # ---- GPU audio engines (moss / sfx / music): on demand, one at a time, stopped when idle
    def prepare_audio(self, key, auto_switch, tick=None, purpose=None):
        """خدمتِ صوتیِ مناسب را آماده می‌کند (با سوییچِ خودکارِ مدل)؛ خطا ⇒ JobError.

        ورودی: key, auto_switch, tick=None, purpose=None.
        خطا: JobError.
        فراخوانی می‌کند: self.running, log, audio_allowed, audio_installed, self.unload_ollama,
        self.free_comfy….
        """
        if not audio_allowed(key, purpose):
            raise JobError(audio_disabled_message(key, purpose), retryable=False)
        if not audio_installed(key):
            # 2.46: never inside the job and never at the job's cost: the download is a node-level task (download window / manual
            # setting respected), the job goes back to the queue without an attempt and the site routes it to a node that has the model
            pkg = AUDIO_ENGINES[key]["package"]
            label = AUDIO_ENGINES[key]["label"]
            if DOWNLOADS.downloading(pkg) or DOWNLOADS.waiting_for(pkg):
                raise NodeNotReady("DOWNLOADING: the models of %s are still being downloaded (%s) - the job waits in the queue | "
                                   "مدل‌های «%s» هنوز در حالِ دانلود است" % (label, DOWNLOADS.percent_text(), label),
                                   why_fa="مدل‌های «%s» روی این سرورِ پردازش هنوز در حالِ دانلود است؛ کار منتظر می‌ماند" % label,
                                   wait_s=1800)
            started = prepare_models_on_node(pkg, "a %s job needs it" % label)
            raise NodeNotReady(audio_missing_message(key) + " [node download: %s]" % started,
                               why_fa="مدل‌های «%s» روی این سرورِ پردازش کامل نیست؛ دانلودش به‌عنوانِ کارِ خودِ سرور (در بازهٔ "
                                      "دانلود) شروع/صف شد و کار بی‌شمارشِ تلاش منتظر می‌ماند" % label,
                               wait_s=3600)
        AUDIO_USE[key] = time.time()
        if self.running(key):
            return
        others = [k for k in AUDIO_ENGINES if k != key and self.running(k)]
        self.wait_for_comfy(tick)
        if auto_switch:
            self.unload_ollama()
            self.free_comfy()
            for k in others:
                self.stop(k)
        else:
            used, total = vram_mb()
            need = AUDIO_ENGINES[key]["vram_mb"]
            if total and total - (used or 0) < need:
                raise JobError(
                    "auto-switch is off and the GPU has only %d MB free; %s needs about %d MB. Turn auto-switch on in the "
                    "panel (services of this node) or stop ComfyUI / Ollama | سوئیچِ خودکار خاموش است و حافظهٔ کارتِ "
                    "گرافیک کافی نیست؛ سوئیچِ خودکار را در پنل روشن کنید" % (total - (used or 0), AUDIO_ENGINES[key]["label"], need))
        log("audio: starting %s for this job" % AUDIO_ENGINES[key]["label"])
        if not self.start(key, tick=tick):
            label = AUDIO_ENGINES[key]["label"]
            lines = tail_lines(self.log_path(key), 40)
            text = "%s did not start; last lines of logs\\service-%s.log:\n%s" % (label, key, "\n".join(lines[-8:]) or "(empty)")
            if node_ready is not None and node_ready.models_incomplete(lines):
                # the server found its weights incomplete (exit 3): fetch them as a node task, never inside this job
                started = prepare_models_on_node(AUDIO_ENGINES[key]["package"], "%s reported incomplete models" % label)
                raise NodeNotReady(text + " [node download: %s]" % started,
                                   why_fa="مدل‌های «%s» کامل نبود؛ دانلودش کارِ خودِ سرورِ پردازش شد و کار بی‌شمارشِ تلاش منتظر می‌ماند"
                                          % label, wait_s=3600)
            # 2.46: a service that cannot start is the node's problem, not the job's: back to the queue without an attempt
            raise NodeNotReady(text, why_fa="سرویسِ «%s» روی سرورِ پردازشِ «%s» بالا نیامد؛ کار بی‌آن‌که تلاشی حساب شود به صف برگشت"
                                            % (label, CONFIG.get("name") or "?"), wait_s=900)

    def stop_audio(self, keep=None):
        """توقفِ «audio»

        ورودی: keep=None.
        فراخوانی می‌کند: self.stop.
        """
        if keep != "moss" and EAR is not None:
            EAR.stop()                         # مدلِ شنیدن هم حافظهٔ کارت را پس می‌دهد
        for k in AUDIO_ENGINES:
            if k != keep and k in self.procs and self.procs[k].poll() is None and not AUDIO_BUSY.get(k):
                self.stop(k)

    def reap_audio(self, idle_s=None):
        """Stop a GPU audio engine nobody used for a while, so ComfyUI / Ollama get the VRAM back."""
        if idle_s is None:
            idle_s = os.environ.get("NM_AUDIO_IDLE_S") or 60 * float(audio_settings()["idle_min"])
        idle_s = float(idle_s)
        for k in AUDIO_ENGINES:
            p = self.procs.get(k)
            if p and p.poll() is None and not AUDIO_BUSY.get(k) and time.time() - AUDIO_USE.get(k, 0) > idle_s:
                log("audio: %s idle for %d min - stopping it to free the GPU" % (AUDIO_ENGINES[k]["label"], idle_s // 60))
                self.stop(k)


MANAGER = None
STATE = {"auto_switch": True, "desired": {}, "ai": {}}


# ───────────────────────────────────────────── download window (agent 2.6)
# The site's «زمان‌بندیِ دانلود»: downloads run now, or only inside a night window (Tehran time). Console text stays English
# (a Persian console breaks on Windows); text that goes to the SITE (job message, live progress, site log) is Persian.

TZ_OFFSET_S = 210 * 60              # Tehran = UTC+3:30, no daylight saving: a fixed offset, so no tzdata is ever needed
WINDOW_FILE = "download_window.json"
DEFAULT_WINDOW = "02:00-07:00"
MANUAL_RECHECK_S = 3600.0         # «فقط دستی»: هیچ بازه‌ای خودکار باز نمی‌شود؛ منتظرها فقط هر ساعت دوباره می‌پرسند (agent 2.39)
FIRST_CONTROL = threading.Event()   # set once an answer of the site (heartbeat / claim) was read
SETUP_WAIT_S = float(os.environ.get("NM_SETUP_WAIT_S") or 90)
_FA_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")


class DownloadDeferred(Exception):
    """A download started in the background has to wait for the download window (a job the user is waiting for never
    raises this: it is exempt)."""


def _now():
    """Seconds since the epoch on the SITE's clock: this computer's clock plus the skew the site told us about."""
    return time.time() + float(STATE.get("clock_skew_s") or 0.0)


def parse_window(text):
    """«02:00-07:00» -> (start minute, end minute) of the Tehran day, or None when empty / invalid."""
    try:
        a, b = (text or "").strip().split("-")
        ah, am = (int(x) for x in a.split(":"))
        bh, bm = (int(x) for x in b.split(":"))
        start, end = ah * 60 + am, bh * 60 + bm
        if 0 <= am < 60 and 0 <= bm < 60 and 0 <= start < 1440 and 0 <= end < 1440 and start != end:
            return start, end
    except (ValueError, AttributeError):
        pass
    return None


def in_window(window, now=None):
    """Is `now` (epoch seconds; default the site's clock) inside the window? Empty / invalid window = always. A window
    that crosses midnight (22:00-04:00) works."""
    parsed = parse_window(window)
    if not parsed:
        return True
    start, end = parsed
    minute = int(((_now() if now is None else now) + TZ_OFFSET_S) // 60) % 1440
    return (start <= minute < end) if start < end else (minute >= start or minute < end)


def seconds_to_window(window, now=None):
    """Seconds until the window opens (0.0 when it is open now, or there is no window)."""
    parsed = parse_window(window)
    if not parsed or in_window(window, now):
        return 0.0
    t = (_now() if now is None else now) + TZ_OFFSET_S
    delta = parsed[0] * 60 - (t % 86400)
    return delta if delta > 0 else delta + 86400


def effective_window(window=None):
    """The window that limits a download now: an explicit one (a job payload; "" = no limit), else the site's global
    one - which applies only when the site's mode is "window"."""
    if window is not None:
        return str(window).strip()
    d = STATE.get("downloads") or {}
    return str(d.get("window") or "").strip() if d.get("mode") == "window" else ""


def download_manual():
    """«فقط دستی» (agent 2.39): سایت گفته هیچ دانلودِ خودکاری شروع نشود. پیش‌تر برای همین، بازهٔ یک‌دقیقه‌ایِ ۰۴:۰۰-۰۴:۰۱ گذاشته می‌شد
    (که روزی یک دقیقه باز بود)؛ حالا سایت `manual`/`allowed=false` می‌فرستد و عامل واقعاً هیچ دانلودِ خودکاری شروع نمی‌کند.
    خروجی: bool."""
    return bool((STATE.get("downloads") or {}).get("manual"))


def download_allowed(now=None, window=None):
    """May a download that nobody is waiting for start (or go on) right now?

    «فقط دستی»: دانلودی که کسی منتظرش نیست هرگز خودکار شروع نمی‌شود؛ ولی دانلودی که خودِ کاربر زده بازهٔ خودش را دارد
    (`window` صریح؛ «» = همین الان) و از این قاعده معاف است."""
    if window is None and download_manual():
        return False
    return in_window(effective_window(window), now)


def window_hint(window=None):
    """متنِ کوتاهِ «کِی اجازه می‌دهد» برای لاگ: «opens in 40 min, 02:00 Tehran time» یا (فقط دستی) «manual downloads only».
    ورودی: window=None (بازهٔ صریحِ یک کار)؛ خروجی: str."""
    if window is None and download_manual():
        return "manual downloads only - nothing starts by itself"
    secs = seconds_until_window(window=window)
    return "opens in %d min, %s Tehran time" % (secs // 60, hhmm_tehran(_now() + secs))


def seconds_until_window(now=None, window=None):
    """چند ثانیه تا شروعِ پنجرهٔ مجازِ اجرا مانده است (۰ اگر درونِ پنجره باشیم).

    ورودی: now=None, window=None؛ خروجی: seconds_to_window(…).
    فراخوانی می‌کند: seconds_to_window, effective_window.
    «فقط دستی»: بازه‌ای در کار نیست؛ MANUAL_RECHECK_S (یک ساعت) برمی‌گردد تا منتظرها هر ساعت دوباره بپرسند.
    """
    if window is None and download_manual():
        return MANUAL_RECHECK_S
    return seconds_to_window(effective_window(window), now)


def hhmm_tehran(epoch):
    """زمانِ epoch را به «HH:MM» وقتِ تهران تبدیل می‌کند.

    ورودی: epoch؛ خروجی: مقدار.
    فراخوانی‌شده از: همین فایل: fa_clock, preflight, _pull_wait_window؛ آزمون‌ها.
    """
    t = int(epoch + TZ_OFFSET_S)
    return "%02d:%02d" % (t % 86400 // 3600, t % 3600 // 60)


def fa_clock(epoch, now=None):
    """«امروز ۰۲:۰۰» / «فردا ۰۲:۰۰» / «۳ روزِ دیگر، ۰۲:۰۰» (Tehran time): the text the panel shows."""
    now = _now() if now is None else now
    day = int((epoch + TZ_OFFSET_S) // 86400) - int((now + TZ_OFFSET_S) // 86400)
    hhmm = hhmm_tehran(epoch).translate(_FA_DIGITS)
    if day <= 0:
        return "امروز " + hhmm
    if day == 1:
        return "فردا " + hhmm
    return "%s روزِ دیگر، %s" % (str(day).translate(_FA_DIGITS), hhmm)


def _iso_epoch(text):
    """ISO-8601 text -> epoch seconds (naive = UTC), or None."""
    try:
        dt = datetime.fromisoformat(str(text).strip().replace("Z", "+00:00"))
    except (ValueError, TypeError):
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.timestamp()


def _iso_utc(epoch):
    """زمانِ epoch را به رشتهٔ ISO (UTC) تبدیل می‌کند.

    ورودی: epoch؛ خروجی: u…(…).
    """
    return datetime.fromtimestamp(epoch, timezone.utc).isoformat()


def window_file():
    """مسیرِ فایلِ تنظیمِ پنجرهٔ زمانیِ کار را برمی‌گرداند.

    خروجی: os.path.join(…).
    فراخوانی‌شده از: همین فایل: set_download_settings, load_download_settings؛ آزمون‌ها.
    """
    return os.path.join(DATA, WINDOW_FILE)


def set_download_settings(d, save=True):
    """The site's global download settings ({"mode": "now"|"window", "window": "02:00-07:00"}, agent 2.39 also "manual": true
    / "allowed": false = manual only) -> STATE, and into the data folder so a restart while the site is unreachable still
    knows them. Returns True when something changed. An older site sends no `manual`: its sentinel window (04:00-04:01) still
    works as a one-minute window; a newer site's `manual` makes the agent start nothing by itself at all."""
    if not isinstance(d, dict):
        return False
    window = str(d.get("window") or "").strip()
    new = {"mode": "window" if str(d.get("mode")) == "window" else "now",
           "window": window if parse_window(window) else DEFAULT_WINDOW}
    if d.get("manual") is True or d.get("allowed") is False:
        new["manual"] = True
    if new == STATE.get("downloads"):
        return False
    STATE["downloads"] = new
    log("download schedule: %s" % ("manual only (nothing starts by itself)" if new.get("manual") else
                                   "only %s (Tehran time)" % new["window"] if new["mode"] == "window" else "any time"))
    if save:
        try:
            os.makedirs(DATA, exist_ok=True)
            tmp = window_file() + ".tmp"
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump(dict(new, saved=datetime.now(timezone.utc).isoformat()), fh)
            os.replace(tmp, window_file())
        except OSError as e:
            warn("could not save the download window: %s" % e)
    return True


def load_download_settings():
    """The window saved by the last run -> STATE (None when there is none or it is unreadable)."""
    try:
        with open(window_file(), encoding="utf-8") as fh:
            d = json.load(fh)
    except (OSError, ValueError):
        return None
    if isinstance(d, dict):
        set_download_settings(d, save=False)
        return STATE.get("downloads")
    return None


def banner_text():
    """متنِ «banner»

    خروجی: مقدار.
    فراخوانی‌شده از: همین فایل: absorb_control, preflight, main؛ آزمون‌ها.
    """
    sv = STATE.get("site_version")
    return "NMarketing processing node v%s%s" % (VERSION, (" (site v%s)" % sv) if sv else "")


def set_console_title(text):
    """The Windows console title; nothing anywhere else (and never an error)."""
    if not sys.platform.startswith("win"):
        return False
    try:
        import ctypes

        ctypes.windll.kernel32.SetConsoleTitleW(text)
        return True
    except Exception:  # noqa: BLE001
        return False


def absorb_control(r):
    """What every heartbeat / claim answer carries besides the job: the download settings, the site's clock and its
    version (agent 2.6). An older site sends none of it: the saved / default settings stay."""
    if not isinstance(r, dict):
        return
    d = r.get("downloads")
    server_time = None
    if isinstance(d, dict):
        set_download_settings(d)
        server_time = _iso_epoch(d.get("server_time"))
    if server_time is None:
        server_time = _iso_epoch(r.get("server_time"))
    if server_time is not None:
        skew = server_time - time.time()
        STATE["clock_skew_s"] = skew if abs(skew) < 3 * 86400 else 0.0     # a PC clock a few hours off still lands in the right window
    if MODEL_AUTO is not None:
        MODEL_AUTO.absorb(r)                # the packages the enabled features need (never raises)
    sv = r.get("site_version")
    if isinstance(sv, str) and sv.strip() and sv.strip()[:20] != STATE.get("site_version"):
        STATE["site_version"] = sv.strip()[:20]
        set_console_title(banner_text())
        log(banner_text())
    FIRST_CONTROL.set()


def wait_first_control(timeout=None):
    """background_setup waits for the first answer of the site (it carries the download window) before deciding what to
    download now; after SETUP_WAIT_S without one the saved copy of the settings decides."""
    return FIRST_CONTROL.wait(SETUP_WAIT_S if timeout is None else timeout)


def _editor_needs_work(key):
    """آیا ویرایشگرِ key هنوز نیاز به نصب/به‌روزرسانی دارد؟

    ورودی: key؛ خروجی: bool.
    فراخوانی می‌کند: editor_published, ffmpeg_ok, voice_models_ok.
    فراخوانی‌شده از: همین فایل: background_setup.
    """
    return (not editor_published(key) or (key == "video" and not ffmpeg_ok()) or (key == "voice" and not voice_models_ok()))


# ---- the numbers the panel's report page reads (heartbeat capabilities)

_GPU = {"at": 0.0, "util": None, "temp": None}


def _number(text):
    """متن را به عدد (float) تبدیل می‌کند؛ نامعتبر ⇒ None.

    ورودی: text؛ خروجی: None | int(…).
    """
    try:
        return int(round(float(str(text).strip())))
    except (ValueError, OverflowError):
        return None


def gpu_stats(now=None, run=None, which=None):
    """(utilisation %, temperature C) of the first NVIDIA GPU; one nvidia-smi call per 60 s at most (the answer, or its
    absence, is cached); (None, None) when there is no NVIDIA driver."""
    now = time.time() if now is None else now
    if _GPU["at"] and 0 <= now - _GPU["at"] < 60:
        return _GPU["util"], _GPU["temp"]
    _GPU["at"] = now
    util = temp = None
    exe = (which or shutil.which)("nvidia-smi")
    if exe:
        try:
            out = (run or subprocess.run)([exe, "--query-gpu=utilization.gpu,temperature.gpu", "--format=csv,noheader,nounits"],
                                          capture_output=True, text=True, timeout=10).stdout.strip().splitlines()
            if out:
                parts = out[0].split(",")
                util = _number(parts[0])
                temp = _number(parts[1]) if len(parts) > 1 else None
        except (OSError, subprocess.SubprocessError):
            pass
    _GPU.update(util=util, temp=temp)
    return util, temp


def disk_numbers():
    """(free GB, total GB) of the drive the data folder lives on (decimal GB), or (None, None)."""
    try:
        du = shutil.disk_usage(DATA if os.path.isdir(DATA) else HERE)
        return round(du.free / 1e9, 1), round(du.total / 1e9, 1)
    except OSError:
        return None, None


def sweep_work(max_age_s=24 * 3600, now=None, root=None):
    """Remove the folders of finished or abandoned jobs (WORK/<job uid>) that nothing touched for a day; returns how many.
    Only folders named like a job uid are touched (the editors keep other things in WORK)."""
    root = root or WORK
    now = time.time() if now is None else now
    removed = 0
    try:
        names = os.listdir(root)
    except OSError:
        return 0
    for name in names:
        path = os.path.join(root, name)
        try:
            uuid.UUID(name)
            if not os.path.isdir(path):
                continue
            newest = os.stat(path).st_mtime
            for child in os.listdir(path):
                newest = max(newest, os.stat(os.path.join(path, child)).st_mtime)
        except (ValueError, OSError):
            continue
        if now - newest > max_age_s:
            shutil.rmtree(path, ignore_errors=True)
            removed += 1
    return removed


# ───────────────────────────────────────────── agent 2.11: GPU info, outbox, bootstrap, lanes

#: kinds that need no exclusive GPU: a second job lane runs them while a long render holds the main slot (the site hands this
#: lane only these kinds - claim {"lane": "light"})
LIGHT_KINDS = ("echo", "selftest.gpu", "edit.track")
LIGHT_SLOTS = 1
OUTBOX = None            # outbox.Outbox: finished results waiting to reach the site
CONNECT = None           # outbox.Connectivity: the state of the line to the site
BOOTSTRAP = None         # bootstrap.Bootstrap: what each feature needs, installed in the background
_GPU_INFO = {"at": 0.0, "val": {}, "busy": False}


def gpu_info_cached(max_age=300):
    """The GPU path of this computer (card, driver, the ffmpeg that would be used, NVENC / NVDEC) - computed in a background
    thread, never inside the heartbeat; the last answer is reported until a fresh one is ready."""
    if gpu is None:
        return {}
    if not _GPU_INFO["busy"] and time.time() - _GPU_INFO["at"] > max_age:
        _GPU_INFO["busy"] = True

        def work():
            """اطلاعاتِ GPU را در پس‌زمینه می‌خواند و کش می‌کند."""
            try:
                _GPU_INFO["val"] = gpu.node_gpu_report(DATA)
                _GPU_INFO["at"] = time.time()
            except Exception as e:  # noqa: BLE001
                _GPU_INFO["val"] = {"error": str(e)[:200]}
                _GPU_INFO["at"] = time.time() - max_age + 60
            finally:
                _GPU_INFO["busy"] = False

        threading.Thread(target=work, daemon=True, name="gpu-info").start()
    return _GPU_INFO["val"]


def use_portable_node():
    """The portable Node.js that bootstrap.py unpacked (requirements.d/node-js.json -> <data>/vendor/node) goes to the front of PATH of this
    process and of every child it starts (the motion renderer, npm tools ...). Returns the folder or ''. Nothing is installed system-wide."""
    d = os.path.join(DATA, "vendor", "node")
    exe = os.path.join(d, "node.exe" if os.name == "nt" else "bin" + os.sep + "node")
    if not os.path.isfile(exe):
        return ""
    folder = os.path.dirname(exe)
    parts = os.environ.get("PATH", "").split(os.pathsep)
    if folder not in parts:
        os.environ["PATH"] = folder + os.pathsep + os.environ.get("PATH", "")
    return folder


def autostart_status():
    """وضعیتِ «autostart»

    خروجی: dict(supported, error) | autostart_mod.status(…) | dict(supported).
    """
    if autostart_mod is None:
        return {"supported": False}
    try:
        return autostart_mod.status(HERE, DATA)
    except Exception as e:  # noqa: BLE001
        return {"supported": False, "error": str(e)[:100]}


def apply_autostart(desired):
    """First run: register the Startup shortcut (no admin). The panel's setting desired["autostart"] = False removes it."""
    if autostart_mod is None or not isinstance(desired, dict):
        return
    want = desired.get("autostart", True) is not False
    force = desired.get("autostart") is True                  # an explicit «on» from the panel beats the autostart.off marker
    key = ("on" if want else "off") + ("!" if force else "")
    if STATE.get("autostart_applied") == key:
        return
    STATE["autostart_applied"] = key
    try:
        res = autostart_mod.ensure(HERE, DATA, enabled=want, force=force)
    except Exception as e:  # noqa: BLE001
        warn("autostart: %s" % e)
        return
    STATE["autostart"] = res
    if res.get("state") in ("registered", "removed"):
        log("autostart: %s (%s)" % (res["state"], res.get("path") or res.get("detail") or ""))
    elif res.get("state") == "failed":
        warn("autostart: %s" % res.get("detail"))


def start_bootstrap():
    """Read requirements.d/*.json and install what is missing in the background (idempotent; progress goes to the panel)."""
    global BOOTSTRAP
    if bootstrap_mod is None or BOOTSTRAP is not None:
        return BOOTSTRAP
    try:
        ctx = bootstrap_mod.Ctx(DATA, agent=sys.modules[__name__], site=site_base(), token=(CONFIG or {}).get("token") or "",
                                download_allowed=lambda: download_allowed())
        BOOTSTRAP = bootstrap_mod.Bootstrap(ctx, os.path.join(HERE, "requirements.d"))
        BOOTSTRAP.start()
        log("bootstrap: %d requirement file(s) found - installing what is missing in the background" % len(BOOTSTRAP.specs))
    except Exception as e:  # noqa: BLE001 - never keep the node down
        warn("bootstrap could not start: %s" % e)
    return BOOTSTRAP


class Capabilities:
    """توانمندی‌های این نود (GPU، حافظه، دیسک، موتورهای نصب‌شده) که به سرور NM گزارش می‌شود.

    متدها: probe, changed.
    """
    def __init__(self, name, slots):
        """سازنده: مقداردهیِ اولیهٔ شیء

        ورودی: name, slots.
        """
        self.name = name
        self.slots = slots
        self.cache = {}
        self.comfy_nodes = None
        self.comfy_nodes_at = 0
        self.last_hash = ""

    def probe(self):
        """سخت‌افزار و نرم‌افزارِ نود را می‌سنجد (GPU، VRAM، RAM، دیسک، ابزارها) و دیکشنریِ توانمندی‌ها را
        برمی‌گرداند.

        خروجی: caps.
        فراخوانی می‌کند: gpu_names, voice_clone_installed, memory_mb, vram_mb, disk_numbers, gpu_stats….
        """
        caps = {"agent": VERSION, "commands": list(COMMANDS), "hostname": socket.gethostname(), "platform": platform.platform(), "slots": self.slots,
                "data_dir": DATA}
        ctl = _now_ctl()
        if ctl is not None:                        # 2.45: صفحهٔ «الان» (پورت، دستیار) و مکثِ کلی برای کارتِ پنل و دلیلِ انتظارِ صف
            caps["now_page"] = {"port": now_page.PORT, "on": now_page.ENABLED, "helper": now_page.NOW.helper_alive()}
            p = ctl.paused()
            if p:
                caps["paused"] = {"until": p.get("until") or 0, "by": now_page.NI.mask(p.get("by"), 60), "at": p.get("at")}
        try:                       # which package of the code this folder has (Update.bat writes it); none = a zip copy
            ver = json.load(open(os.path.join(HERE, ".nm-version.json"), encoding="utf-8"))
            caps["code"] = {"version": ver.get("version"), "id": str(ver.get("id") or "")[:16]}
        except (OSError, ValueError):
            pass
        # closed ports on Windows can each take up to a second => probe them in parallel
        threads = {key: threading.Thread(target=lambda k=key: caps.__setitem__(k, listening(service_url(k), 0.8)))
                   for key in SERVICES}
        for t in threads.values():
            t.start()
        for t in threads.values():
            t.join()
        gpus = gpu_names()
        if gpus:
            caps["gpu"] = ", ".join(gpus)
        caps["blender"] = bool(blender_path()) and os.path.isdir(os.path.join(HERE, "up3d"))
        caps["voice_clone"] = voice_clone_installed()     # natural voices + cloning (else installed on first use)
        caps["audio"] = {k: audio_installed(k) for k in AUDIO_ENGINES}   # MOSS speech / effects / music (Download-Models.bat)
        caps["audio_jobs_ready"] = {k: audio_jobs_ready(k) for k in AUDIO_ENGINES}   # 2.47: proactive routing (see the function)
        caps["models"] = DOWNLOADS.caps()                                 # per package installed / downloading (progress)
        if STATE.get("preflight"):
            caps["preflight"] = STATE["preflight"]
        total, free = memory_mb()
        if total:
            caps["ram_total_mb"], caps["ram_free_mb"] = total, free
        used, vtotal = vram_mb()
        if vtotal:
            caps["vram_used_mb"], caps["vram_total_mb"] = used, vtotal
        free_gb, total_gb = disk_numbers()           # the drive of the data folder (the report page reads these)
        if total_gb:
            caps["disk_free_gb"], caps["disk_total_gb"] = free_gb, total_gb
        util, temp = gpu_stats()
        if util is not None:
            caps["gpu_util_pct"] = util
        if temp is not None:
            caps["gpu_temp_c"] = temp
        if MANAGER is not None:
            caps["managed"] = MANAGER.managed_map()
            caps["startable"] = MANAGER.startable_map()   # the site may route jobs here when auto-switch can start the engine
            caps["worker3d"] = MANAGER.running("worker3d")
        caps["auto_switch"] = STATE["auto_switch"]
        if caps["comfyui"]:
            if self.comfy_nodes is None or time.time() - self.comfy_nodes_at > 600:
                try:
                    info = http("GET", service_url("comfyui") + "/object_info", timeout=60)
                    self.comfy_nodes = sorted(info.keys()) if isinstance(info, dict) else []
                    self.comfy_nodes_at = time.time()
                    models = {}
                    for node_name, label in (("UpscaleModelLoader", "upscale"), ("FrameInterpolationModelLoader", "frame_interpolation"),
                                             ("CheckpointLoaderSimple", "checkpoints"), ("UNETLoader", "unet"), ("LoraLoader", "loras"),
                                             ("DualCLIPLoader", "clip"), ("VAELoader", "vae")):
                        req = (((info.get(node_name) or {}).get("input") or {}).get("required") or {}) if isinstance(info, dict) else {}
                        for spec in req.values():
                            if isinstance(spec, list) and spec and isinstance(spec[0], list):
                                models[label] = [str(x) for x in spec[0]][:60]
                                break
                    self.comfy_models = models
                except Exception as e:  # noqa: BLE001
                    warn("could not read ComfyUI node list (/object_info): %s" % e)
                    self.comfy_nodes = self.comfy_nodes or []
            caps["comfy_nodes"] = self.comfy_nodes
            caps["comfy_models"] = getattr(self, "comfy_models", {})
            caps["lipsync"] = "LatentSyncNode" in (self.comfy_nodes or [])
            caps["comfy_profiles"] = [p["id"] for p in load_profiles()]
        if caps["ollama"]:
            try:
                tags = http("GET", service_url("ollama") + "/api/tags", timeout=10)
                caps["ollama_models"] = [m.get("name") for m in tags.get("models", []) if m.get("name")]
            except Exception:  # noqa: BLE001
                pass
        if "ollama_models" not in caps:
            # Ollama is off (or did not answer): the models are still on disk — read them from the manifests so the
            # panel knows what is installed (and what «دانلود مدل» has to fetch) even while the server is stopped
            names = ollama_models_on_disk()
            if names:
                caps["ollama_models"] = names
                caps["ollama_models_source"] = "disk"
        caps["ollama_pull"] = True              # this agent can run ollama.pull (the panel checks this flag, not the version)
        caps["ollama_model_choice"] = True      # 2.46: payload.model_alternatives is understood (the node runs the first one it has)
        guard = ollama_guard_status(caps.get("ollama"), (caps.get("managed") or {}).get("ollama"))
        if guard:
            caps["ollama_guard"] = guard
        if node_ready is not None:              # 2.46: system drive (C:) next to the data drive - a full C: stops Windows too
            sys_free = node_ready.system_disk_free_gb()
            if sys_free is not None:
                caps["disk_sys_free_gb"] = sys_free
                caps["disk_sys_name"] = node_ready.system_drive_name()
        if ENV_BLOCKS is not None:              # 2.46: kinds this node cannot take right now (service down / models missing)
            caps["env_blocked"] = ENV_BLOCKS.caps()
        try:                       # video editor: is ffmpeg here, and what can this node do for it (probed once, in the background)
            import edit_render

            caps["ffmpeg"] = bool(edit_render.ffmpeg_exe(sys.modules[__name__]))
            caps["edit"] = edit_render.caps(sys.modules[__name__])
        except Exception as e:  # noqa: BLE001 - never let this keep the heartbeat from going out
            caps["ffmpeg"] = False
            warn("video editor capabilities could not be read: %s" % e)
        try:                       # photo matting: which models are here, and can this computer run them (probed in the background)
            import photo_matting

            caps.update(photo_matting.caps(sys.modules[__name__]))
        except Exception as e:  # noqa: BLE001 - never let this keep the heartbeat from going out
            caps["photo_matting"] = False
            warn("photo matting capabilities could not be read: %s" % e)
        # agent 2.11: what the site needs to route work correctly and to show the GPU / install state
        caps["started_at"] = int(START_TIME)
        caps["kinds"] = sorted(HANDLERS)
        try:                       # which Whisper models are really on this node, best first: the site asks for "auto" only from nodes that say so
            import asr_jobs

            caps["asr_models"] = asr_jobs.installed_models(DATA)
            caps["asr_languages"] = list(asr_jobs.LANGUAGES)            # agent 2.24: "auto" (language detection) is understood
            caps["asr_hint"] = True                                     # agent 2.57: payload.hint = names that may be said
        except Exception as e:  # noqa: BLE001 - an optional key must never keep the heartbeat from going out
            warn("asr models could not be listed: %s" % e)
        caps["http_relays"] = ["comfy" if k == "comfyui" else k for k in SERVICES]       # <prefix>.http relays (h_relay) this agent can do
        caps["lanes"] = {"main": self.slots, "light": LIGHT_SLOTS, "light_kinds": list(LIGHT_KINDS)}
        info = gpu_info_cached()
        if info:
            caps["gpu_info"] = info
        if BOOTSTRAP is not None:
            try:
                caps["bootstrap"] = BOOTSTRAP.status()
            except Exception as e:  # noqa: BLE001
                caps["bootstrap"] = {"error": str(e)[:200]}
        caps["autostart"] = {**autostart_status(), **{"state": (STATE.get("autostart") or {}).get("state", "")}}
        node_dir = use_portable_node()
        if node_dir:
            caps["portable_node"] = node_dir          # features that need Node.js (motion renderer ...) can require this flag
        if OUTBOX is not None:
            mine = OUTBOX.pending()                   # 2.67: the site keeps these jobs ours: finished here, only the line is slow
            caps["outbox"] = {"pending": len(mine), "uids": mine[:60]}
        if CONNECT is not None:
            caps["net"] = {"offline_s": int(time.time() - CONNECT.down_since) if CONNECT.down_since else 0, "last_error": CONNECT.last_error}
        self.cache = caps
        return caps

    def changed(self):
        """Send the full capability set only when something changed (or every 5 minutes)."""
        h = hashlib.sha1(json.dumps(self.cache, sort_keys=True, default=str).encode()).hexdigest()
        if h != self.last_hash:
            self.last_hash = h
            return True
        return False


_OLLAMA_GUARD = {"at": 0.0, "warned": 0.0, "last": None}


def ollama_guard_status(listening_now, managed_state, every_s=600, warn_every_s=6 * 3600):
    """۲٫۴۶: Ollama ای که عامل روشنش نکرده (برنامهٔ سینیِ مالک) را هر every_s ثانیه می‌سنجد (ollama_guard.check): تنظیم‌های
    جاافتاده را ماندگار می‌کند و هر warn_every_s یک هشدارِ فارسی در لاگ می‌نویسد. برنامهٔ مالک بسته نمی‌شود.

    ورودی: listening_now (Ollama گوش می‌دهد؟)، managed_state («agent»/«external»/«off»)؛ خروجی: dict برای caps یا None.
    """
    if ollama_guard is None or not listening_now:
        return None
    now = time.time()
    if _OLLAMA_GUARD["last"] is not None and now - _OLLAMA_GUARD["at"] < every_s:
        return _OLLAMA_GUARD["last"]
    _OLLAMA_GUARD["at"] = now
    foreign = managed_state == "external"
    loaded = []
    if foreign:
        try:
            ps = http("GET", service_url("ollama") + "/api/ps", timeout=6)
            loaded = [m.get("name") for m in (ps.get("models") or []) if m.get("name")] if isinstance(ps, dict) else []
        except Exception:  # noqa: BLE001
            loaded = []
    try:
        res = ollama_guard.check(foreign, loaded, gpu_mod=gpu)
    except Exception as e:  # noqa: BLE001 - never let it stop the heartbeat
        res = {"foreign": foreign, "error": str(e)[:200]}
    if res.get("warn_fa") and now - _OLLAMA_GUARD["warned"] > warn_every_s:
        _OLLAMA_GUARD["warned"] = now
        warn("OLLAMA_EXTERNAL: %s" % res["warn_fa"])
    if res.get("applied"):
        log("ollama: wrote %s into the user's environment (picked up when the Ollama app restarts)" % ", ".join(res["applied"]))
    _OLLAMA_GUARD["last"] = res
    return res


# ───────────────────────────────────────────── diagnostics (--check)

def check(cfg):
    """خودآزماییِ نود (پیکربندی، پروفایل‌ها، GPU، حافظه، سرویس‌ها) و چاپِ گزارش؛ کدِ خروج.

    ورودی: cfg؛ خروجی: int.
    اثر جانبی: نوشتن/تغییرِ فایل یا پوشه، اجرای فرایندِ خارجی.
    فراخوانی می‌کند: listening, load_profiles, gpu_names, vram_mb, memory_mb, load_services_cfg….
    """
    ok_all = True

    def row(ok, label, detail=""):
        """یک ردیفِ نتیجهٔ بررسیِ سلامت را (وضع، برچسب، جزئیات) ثبت می‌کند؛ ناموفق ⇒ کلِ بررسی ناموفق.

        ورودی: ok, label, detail=''.
        """
        nonlocal ok_all
        ok_all = ok_all and (ok is not False)
        mark = "OK " if ok else ("-- " if ok is None else "!! ")
        print("  %s %-28s %s" % (mark, label, detail))

    print("UpMarket processing node %s - diagnostic" % VERSION)
    print("  code folder: %s" % HERE)
    print("  data folder: %s (%s)" % (DATA, nm_data.configured(HERE)[1] or "default"))
    row(sys.version_info >= (3, 10), "Python", sys.version.split()[0] + (" (3.10+ required)" if sys.version_info < (3, 10) else ""))
    row(bool(cfg["site"]), "site URL", cfg["site"] or "missing (site.json / NM_SITE / node.json)")
    row(bool(cfg["token"]), "node token", (cfg["token"][:6] + "...") if cfg["token"]
        else "not enrolled yet: run START.bat and paste the enrollment key from the panel")
    row(True, "node name", cfg["name"])
    if cfg["site"] and cfg["token"]:
        try:
            code = None
            try:
                http("GET", cfg["site"] + "/healthz", timeout=15, raw=True)
                code = 200
            except urllib.error.HTTPError as e:
                code = e.code
            row(code == 200, "site reachable", "%s/healthz -> %s" % (cfg["site"], code))
            site = Site(cfg["site"], cfg["token"])
            r = site.post("/api/v1/compute/heartbeat/", {})
            row(True, "token accepted", "registered as '%s'" % r.get("name"))
        except Exception as e:  # noqa: BLE001
            row(False, "site / token", str(e)[:200])
    for key in SERVICES:
        up = listening(service_url(key), 1.0)
        if key == "comfy_bridge" and not up:
            row(None, key, "not needed (the agent applies the profiles to ComfyUI itself)")
            continue
        if key in AUDIO_ENGINES and not up:
            row(None, key, service_url(key) + " (started by the agent when a job needs it)")
            continue
        row(up if key == "comfyui" else (True if up else None), key, service_url(key) + (" (listening)" if up else " (not running; the panel can start it)"))
    if listening(service_url("comfyui"), 1.0):
        try:
            info = http("GET", service_url("comfyui") + "/object_info", timeout=60)
            row(True, "ComfyUI nodes", "%d node classes; LatentSync: %s" % (len(info), "LatentSyncNode" in info))
        except Exception as e:  # noqa: BLE001
            row(False, "ComfyUI nodes", str(e)[:120])
    profiles = load_profiles()
    row(bool(profiles), "profiles.json", "%d profiles in %s" % (len(profiles), BRIDGE_DIR) if profiles else "missing: " + os.path.join(BRIDGE_DIR, "profiles.json"))
    for p in profiles:
        wf = os.path.join(BRIDGE_DIR, "workflows", p.get("file", ""))
        row(os.path.isfile(wf), "  workflow " + p.get("id", "?"), p.get("file", ""))
    gpus = gpu_names()
    row(True if gpus else None, "GPU (nvidia-smi)", ", ".join(gpus) if gpus else "nvidia-smi not found")
    used, vtotal = vram_mb()
    if vtotal:
        row(True, "VRAM", "%d / %d MB used" % (used, vtotal))
    total, free = memory_mb()
    if total:
        row(True, "RAM", "%d MB free of %d MB" % (free, total))
    svc = load_services_cfg()
    for key in SERVICE_KEYS:
        cmd = (svc.get(key, {}).get("start") or "")
        has = bool(cmd.strip()) and COMFY_PLACEHOLDER not in cmd
        hint = "none - the panel cannot start it (services.json)"
        if key == "comfyui" and not has:
            hint = "ComfyUI not found: write the path of run_nvidia_gpu.bat in services.json -> comfyui -> start"
        row(True if has else None, "start cmd: " + key, cmd if has else hint)
    # ---- the PersianAiKit editors: .NET, published builds, ffmpeg, models (Setup-Services.bat does all of it)
    sdk = None
    try:
        out = subprocess.run(["dotnet", "--list-sdks"], capture_output=True, text=True, timeout=20).stdout
        vers = [ln.split()[0] for ln in out.splitlines() if ln.strip() and ln[0].isdigit()]
        sdk = max((v for v in vers if int(v.split(".")[0]) >= 8), default=None)
    except (OSError, ValueError, subprocess.TimeoutExpired):
        pass
    row(True, ".NET SDK (optional)", sdk or "not needed - Setup-Services.bat downloads the ready editors from the site")
    for key, kit in (("photo", "Photo"), ("video", "Video"), ("voice", "Voice")):
        pub = editor_published(key)
        row(True if pub else None, "  %s editor build" % key,
            "published (starts in seconds)" if pub else "not prepared - run Setup-Services.bat once (downloads it from the site)")
    kit_ff = kit_dir("Video", "tools", "ffmpeg", "bin", "ffmpeg.exe")
    ff = shutil.which("ffmpeg") or (kit_ff if os.path.isfile(kit_ff) else None)
    row(True if ff else None, "  ffmpeg (video editor)", ff or "not found - Setup-Services.bat brings it from the site")
    vm = kit_dir("Voice", "models")
    have_voice = os.path.isfile(os.path.join(vm, "piper", "piper", "piper.exe")) and os.path.isdir(os.path.join(vm, "vosk"))
    row(True if have_voice else None, "  voice models", vm if have_voice else "Piper/Vosk missing - Setup-Services.bat brings them from the site (text-to-speech needs them)")
    vc_ok = voice_clone_installed()
    for key, eng in AUDIO_ENGINES.items():
        miss = audio_missing(key)
        row(True if not miss else None, "  %s" % eng["label"][:26],
            "installed (venvs\\%s)" % eng["venv"] if not miss else
            "not installed - Download-Models.bat --only %s (about %s GB)" % (eng["package"], eng["gb"]))
    row(True if vc_ok else None, "  voice cloning service",
        "installed (voice\\.venv + Pocket-TTS)" if vc_ok else
        "not installed - the first voice.clone job installs it (~0.7 GB), or run Setup-Voice.bat in %s" % kit_dir("Voice"))
    pm = kit_dir("Photo", "models", "upscale", "realesr-general-x4v3.onnx")
    row(True if os.path.isfile(pm) else None, "  photo models", pm if os.path.isfile(pm) else "upscaler missing (optional) - Setup-Services.bat downloads it")
    try:                      # video background removal: Robust Video Matting (needs numpy + onnxruntime in some Python here)
        import edit_rvm

        rv = edit_rvm.status(sys.modules[__name__])
        row(True if rv["runtime"] and rv["model"] else None, "  video matting (RVM)",
            ("ready (%s, onnxruntime %s)" % (rv["provider"], rv["ort"])) if rv["runtime"] and rv["model"] else
            ("model missing - fetched by Download-Models.bat / Update.bat / the first video job" if rv["runtime"] else
             "no Python here has numpy + onnxruntime - the older per-frame BiRefNet path is used (pip install numpy onnxruntime)"))
    except Exception as e:  # noqa: BLE001
        row(None, "  video matting (RVM)", "could not be checked: %s" % e)
    bl = blender_path()
    row(True if bl else None, "Blender (3D worker)", bl or "not found: install Blender 4.5 or let worker-3d.bat download it")
    for d in ("up3d", "engine", "assets"):
        row(os.path.isdir(os.path.join(HERE, d)), "  3D folder " + d, os.path.join(HERE, d))
    try:
        free = shutil.disk_usage(DATA if os.path.isdir(DATA) else HERE).free // (1024 ** 3)
        row(free > 5, "free disk (data folder)", "%d GB" % free)
    except OSError:
        pass
    print("RESULT: %s" % ("all good" if ok_all else "some items need attention (see !! lines)"))
    return 0 if ok_all else 1


# ───────────────────────────────────────────── ComfyUI

def comfy_upload(name, content):
    """آپلودِ «comfy»

    ورودی: name, content؛ خروجی: r.get(…).
    خطا: service_error.
    فراخوانی می‌کند: multipart, http, service_error, service_url.
    فراخوانی‌شده از: همین فایل: h_comfy_graph, h_comfy_profile؛ فایل‌های دیگر:
    processing/brandchar_jobs.py؛ آزمون‌ها.
    """
    body, ctype = multipart({"overwrite": "true"}, {"image": (name, content)})
    try:
        r = http("POST", service_url("comfyui") + "/upload/image", body, {"Content-Type": ctype}, timeout=120)
    except urllib.error.HTTPError:
        raise
    except (urllib.error.URLError, OSError) as e:
        raise service_error("ComfyUI", service_url("comfyui"), e, 120, error_cls=RuntimeError)
    return r.get("name", name) if isinstance(r, dict) else name


def _comfy_in_use(fn):
    """دورِ هر کارِ ComfyUI «مشغول» و «آخرین استفاده» را می‌نویسد تا ServiceManager.reap_comfy بداند کی حافظه را پس بگیرد."""
    @functools.wraps(fn)
    def run(*a, **k):
        COMFY_USE["busy"] += 1
        try:
            return fn(*a, **k)
        finally:
            COMFY_USE["busy"] -= 1
            COMFY_USE["last"] = time.time()
    return run


@_comfy_in_use
def comfy_speed(graph, job, base):
    """2.60: ویدیوی Wan 2.2 روی گره‌ای که شتاب‌دهندهٔ درستِ ۲٫۲ را دارد با همان اجرا می‌شود (wan_speed.py). هر خطا ⇒ همان گراف."""
    try:
        import wan_speed

        if wan_speed.OLD not in json.dumps(graph):
            return graph
        info = http("GET", base + "/object_info/LoraLoaderModelOnly", timeout=60)
        graph, note = wan_speed.upgrade(graph, wan_speed.installed(info), str((getattr(job, "payload", None) or {}).get("speed") or ""))
        if note:
            job.speed_note = note
            log("comfy: video accelerator %s" % note)
    except Exception as e:  # noqa: BLE001 - a newer accelerator must never cost the video
        warn("video accelerator unchanged: %s" % e)
    return graph


def comfy_run(graph, job):
    """queue -> wait -> download outputs. Returns (saved files, primary output name)."""
    base = service_url("comfyui")
    client_id = "nm-" + uuid.uuid4().hex[:12]
    graph = comfy_speed(graph, job, base)
    try:
        r = http("POST", base + "/prompt", {"prompt": graph, "client_id": client_id}, timeout=120)
    except urllib.error.HTTPError as e:
        raise RuntimeError("ComfyUI rejected the graph (HTTP %s): %s" % (e.code, e.read()[:600].decode("utf-8", "replace")))
    except (urllib.error.URLError, OSError) as e:
        raise service_error("ComfyUI", base, e, 120, error_cls=RuntimeError)
    if not isinstance(r, dict) or "prompt_id" not in r:
        raise RuntimeError("ComfyUI did not accept the graph: %s" % str(r)[:400])
    pid = r["prompt_id"]
    job.progress(0.05, "queued in ComfyUI")
    deadline = time.time() + job.timeout_s
    last_report = 0
    while time.time() < deadline:
        if job.cancelled:
            try:
                http("POST", base + "/interrupt", b"", timeout=10)
            except Exception:  # noqa: BLE001
                pass
            raise Cancelled()
        try:
            hist = http("GET", base + "/history/" + pid, timeout=60)
        except Exception as e:  # noqa: BLE001
            warn("ComfyUI history poll failed: %s" % e)
            hist = {}
        entry = hist.get(pid) if isinstance(hist, dict) else None
        if entry:
            status = entry.get("status", {}) or {}
            if status.get("status_str") == "error":
                msgs = [m for m in status.get("messages", []) if m and m[0] == "execution_error"]
                detail = json.dumps(msgs[-1][1], ensure_ascii=False)[:600] if msgs else str(status)[:600]
                raise RuntimeError("ComfyUI execution error: " + detail)
            outputs = entry.get("outputs", {}) or {}
            files = []
            for node_id, out in outputs.items():
                for key in ("videos", "gifs", "images", "audio"):
                    for item in out.get(key, []) or []:
                        if item.get("filename"):
                            files.append((key, item))
            if files or status.get("completed"):
                if not files:
                    raise RuntimeError("ComfyUI finished but produced no image/video output")
                saved = []
                primary = None
                for key, item in files:
                    if item.get("type") == "temp" and key == "images" and any(k in ("videos", "gifs") for k, _ in files):
                        continue  # temporary frame previews next to a video
                    q = urllib.parse.urlencode({"filename": item["filename"], "subfolder": item.get("subfolder", ""),
                                                "type": item.get("type", "output")})
                    try:
                        data, _ = http("GET", base + "/view?" + q, timeout=600, raw=True)
                    except urllib.error.HTTPError:
                        raise
                    except (urllib.error.URLError, OSError) as e:
                        raise service_error("ComfyUI", base, e, 600, error_cls=RuntimeError)
                    name = os.path.basename(item["filename"])
                    dest = job.out(name)
                    with open(dest, "wb") as fh:
                        fh.write(data)
                    saved.append(dest)
                    ext = os.path.splitext(name)[1].lower()
                    if primary is None and (key in ("videos", "gifs") or ext in (".mp4", ".webm", ".mov")):
                        primary = name
                if primary is None:
                    primary = os.path.basename(saved[0])
                return saved, primary
        if time.time() - last_report > 8:
            last_report = time.time()
            job.progress(0.5, "ComfyUI rendering")
        time.sleep(2)
    raise RuntimeError("ComfyUI did not finish within %s seconds" % job.timeout_s)


def set_node_input(graph, node_id, input_name, value):
    """تنظیمِ «node input»

    ورودی: graph, node_id, input_name, value؛ خروجی: bool.
    """
    node = graph.get(str(node_id))
    if not node:
        return False
    node.setdefault("inputs", {})[input_name] = value
    return True


def apply_profile(profile, prompt, negative, image_name, values):
    """Same logic as the Flask bridge (queue_job): profile + prompt + controls -> ready ComfyUI graph."""
    wf_path = os.path.join(BRIDGE_DIR, "workflows", profile["file"])
    if not os.path.isfile(wf_path):
        raise RuntimeError("workflow file missing: %s" % wf_path)
    graph = json.load(open(wf_path, encoding="utf-8"))
    node_map = {"image": {"prompt": ("4", "text"), "negative": ("3", "text"), "image": None},
                "edit": {"prompt": ("4", "text"), "negative": ("3", "text"), "image": ("16", "image")},
                "video": {"prompt": ("10", "text"), "negative": ("11", "text"), "image": ("1", "image")}}[profile["kind"]]
    cfg = {}
    try:
        cfg = json.load(open(os.path.join(BRIDGE_DIR, "config.json"), encoding="utf-8")).get("workflows", {}).get(profile["kind"], {})
    except (OSError, ValueError):
        pass
    set_node_input(graph, cfg.get("prompt_node_id") or node_map["prompt"][0], cfg.get("prompt_input") or node_map["prompt"][1], prompt)
    if negative is not None:
        set_node_input(graph, cfg.get("negative_prompt_node_id") or node_map["negative"][0],
                       cfg.get("negative_prompt_input") or node_map["negative"][1], negative)
    img = cfg.get("image_node_id") or (node_map["image"][0] if node_map["image"] else "")
    img_in = cfg.get("image_input") or (node_map["image"][1] if node_map["image"] else "image")
    if img and image_name:
        set_node_input(graph, img, img_in, image_name)
    defaults = profile.get("defaults", {})
    for control in profile.get("controls", []):
        name = control["name"]
        raw = values.get(name, control.get("default", defaults.get(name)))
        if raw is None:
            continue
        default = control.get("default")
        try:
            if name == "seed" or (isinstance(default, int) and not isinstance(default, bool)):
                value = int(float(raw))
            elif isinstance(default, float):
                value = float(raw)
            else:
                value = raw
        except (TypeError, ValueError):
            value = raw
        if name == "seed" and isinstance(value, int) and value < 0:
            value = int.from_bytes(os.urandom(6), "big")
        for node_id, input_name in control.get("targets", []):
            set_node_input(graph, node_id, input_name, value)
    return graph


# ───────────────────────────────────────────── job

class JobLost(Exception):
    """The site re-queued this job (lease expired) - our result for it is no longer wanted."""


class Cancelled(Exception):
    """استثناءِ «Cancelled»"""
    pass


try:                       # agent 2.45: «الان چه کاری انجام می‌شود» (now_page.py) — صفحهٔ محلیِ 127.0.0.1 + کنترل‌های مالک و پنل
    import now_page
    Requeued = now_page.Requeued
except Exception as _e:  # noqa: BLE001 - a broken optional module must never stop the agent
    now_page = None
    print("note: the local «now» page (now_page.py) is not available: %s" % _e, flush=True)

    class Requeued(Exception):
        """کار به خواستِ مالک به صف برمی‌گردد (جایگزین وقتی now_page نیست)."""


def _now_ctl():
    """کنترل‌های صفحهٔ «الان» (now_page.Control) یا None وقتی صفحه نیست/هنوز ثبت نشده.

    خروجی: Control | None.
    """
    try:
        return now_page.NOW.ctl if now_page is not None and now_page.NOW is not None else None
    except Exception:  # noqa: BLE001
        return None


def _now_paused():
    """کلِ سرورِ پردازش از صفحهٔ «الان» یا پنل مکث شده (حالتِ بازی)؟ — کارِ تازه برداشته نمی‌شود و سرویس‌ها روشن نمی‌شوند.

    خروجی: bool.
    """
    ctl = _now_ctl()
    try:
        return bool(ctl is not None and ctl.paused())
    except Exception:  # noqa: BLE001
        return False


def _now_requeue(site, job):
    """کار را بی آن‌که یک «تلاش» حساب شود به صفِ سایت برمی‌گرداند (POST /api/v1/compute/node/jobs/<uid>/requeue/)؛
    سایتِ قدیمی (۴۰۴) ⇒ پایانِ ناموفقِ «تکرارپذیر» تا کار گم نشود.

    ورودی: site، job؛ اثر جانبی: درخواستِ شبکه.
    """
    try:
        site.post("/api/v1/compute/node/jobs/%s/requeue/" % job.uid, {"delay_s": 120, "why": "owner of the processing node"}, timeout=60)
    except JobLost:
        return
    except SiteError as e:
        if "HTTP 404" in str(e) or "HTTP 405" in str(e):
            finish_result(job, False, "returned to the queue by the owner of the processing node", {"retryable": True})
        else:
            warn("job %s: could not hand it back to the queue (%s); the site re-queues it by itself when its lease runs out" % (job.uid[:8], e))


class Job:
    """یک کارِ دریافتی از سرور: ورودی/خروجی، پیشرفت و دانلودِ فایل‌های لازم.

    متدها: out, input_path, input_bytes, progress, fetch, upload_outputs, finish.
    """
    last_progress_warn = 0.0

    def __init__(self, site, data):
        """سازنده: مقداردهیِ اولیهٔ شیء

        ورودی: site, data.
        """
        self.site = site
        self.uid = data["uid"]
        self.kind = data["kind"]
        self.payload = data.get("payload") or {}
        self.timeout_s = int(data.get("timeout_s") or 1800)
        self.dir = os.path.join(WORK, self.uid)
        self.inputs = os.path.join(self.dir, "inputs")
        self.outputs = os.path.join(self.dir, "outputs")
        self.cancelled = False

    def out(self, name):
        """مسیرِ فایلِ خروجیِ name را (با ساختنِ پوشه) برمی‌گرداند.

        ورودی: name؛ خروجی: os.path.join(…).
        اثر جانبی: نوشتن/تغییرِ فایل یا پوشه.
        """
        os.makedirs(self.outputs, exist_ok=True)
        return os.path.join(self.outputs, os.path.basename(name))

    def input_path(self, name):
        """مسیرِ «input»

        ورودی: name؛ خروجی: p | None.
        """
        if not name:
            return None
        p = os.path.join(self.inputs, os.path.basename(name))
        return p if os.path.isfile(p) else None

    def input_bytes(self, name):
        """بایت‌های فایلِ ورودیِ name را برمی‌گرداند.

        ورودی: name؛ خروجی: open(p, 'rb').read(…).
        خطا: RuntimeError.
        فراخوانی می‌کند: self.input_path.
        """
        p = self.input_path(name)
        if not p:
            raise RuntimeError("input file '%s' is not in the job package" % name)
        return open(p, "rb").read()

    def progress(self, fraction, message="", meta=None):
        """پیشرفتِ کار (کسر، پیام، فراداده) را به سایت گزارش می‌کند؛ خطا نادیده گرفته می‌شود.

        ورودی: fraction, message='', meta=None.
        خطا: Cancelled.
        فراخوانی می‌کند: warn.
        """
        try:
            data = {"progress": fraction, "message": message}
            if meta:
                data["meta"] = meta          # live numbers for the panel (ollama.pull: bytes done / total, speed, phase)
            r = self.site.post("/api/v1/compute/jobs/%s/progress/" % self.uid, data)
            if isinstance(r, dict) and r.get("cancel"):
                self.cancelled = True
        except SiteError as e:
            if time.time() - Job.last_progress_warn >= 60:        # a long answer over a dead line must not flood the log
                Job.last_progress_warn = time.time()
                warn("progress report failed (the job goes on; this is said once a minute): %s" % e)
        ctl = _now_ctl()
        if ctl is not None:
            ctl.on_progress(self, fraction, message, meta)     # 2.45: ETA + مکث/لغو/برگرداندن به خواستِ مالک (ممکن است Requeued بدهد)
        if self.cancelled:
            raise Cancelled()

    def fetch(self):
        """دریافت (متدِ «fetch»)

        اثر جانبی: نوشتن/تغییرِ فایل یا پوشه.
        فراخوانی می‌کند: self.progress.
        """
        shutil.rmtree(self.dir, ignore_errors=True)
        os.makedirs(self.inputs, exist_ok=True)
        os.makedirs(self.outputs, exist_ok=True)
        pkg = os.path.join(self.dir, "package.zip")
        self.progress(0.01, "downloading inputs")
        known = getattr(OUTBOX, "known", None)
        self._package(pkg, known)
        if self._unpack(pkg, known):
            return
        self._package(pkg, None)                       # a file the site counted on is gone from here: take the whole package
        self._unpack(pkg, None)

    def _package(self, pkg, known):
        """بستهٔ کار را می‌گیرد و به سایت می‌گوید کدام فایل‌ها همین‌جا هست تا دوباره نفرستد (packing.Known؛ ۱۴۰۵/۱۰/۰۹ خطِ ۱۶ کیلوبایتی)."""
        have = known.short() if known else ""
        path = "/api/v1/compute/jobs/%s/package/" % self.uid
        if have:
            self.site.download(path, pkg, extra={"X-NM-Known": have})
        else:
            self.site.download(path, pkg)

    def _unpack(self, pkg, known):
        """بسته را باز می‌کند و فایل‌های آشنا را از انبارِ خودِ رایانه می‌گذارد. خروجی: False اگر یکی از آن‌ها دیگر این‌جا نیست."""
        with zipfile.ZipFile(pkg) as z:
            fresh = []
            for member in z.namelist():
                if member.startswith("inputs/") and not member.endswith("/"):
                    fresh.append(os.path.join(self.inputs, os.path.basename(member)))
                    with z.open(member) as src, open(fresh[-1], "wb") as dst:
                        shutil.copyfileobj(src, dst)
            try:
                meta = json.loads(z.read("payload.json").decode("utf-8"))
                for name, sha in (meta.get("here") or {}).items():
                    if not (known and known.take(sha, os.path.join(self.inputs, os.path.basename(name)))):
                        return False
                self.payload = meta.get("payload") or self.payload
                self.timeout_s = int(meta.get("timeout_s") or self.timeout_s)
            except (KeyError, ValueError):
                pass
        for p in fresh if known else ():
            if os.path.getsize(p) >= outbox_mod.packing.MIN_BYTES:
                known.keep(p)
        return True

    def upload_outputs(self):
        """آپلودِ «outputs»

        خروجی: names.
        """
        names = sorted(os.listdir(self.outputs)) if os.path.isdir(self.outputs) else []
        for i in range(0, len(names), 4):
            files = {}
            for name in names[i:i + 4]:
                files["file_" + name] = (name, open(os.path.join(self.outputs, name), "rb").read())
            self.site.upload("/api/v1/compute/jobs/%s/upload/" % self.uid, files)
        return names

    def finish(self, ok, err="", meta=None, patience_s=300, sleep=None):
        """Report the end of the job. The result of hours of work must not be lost to a few minutes of bad internet: while
        the site is unreachable (or answers 5xx) this asks again with growing waits for up to `patience_s` (~5 min). A job the
        site gave to someone else (JobLost, 403) or a refusal (HTTP 4xx, a rejected token) is raised at once."""
        body = {"ok": ok, "error": err[:4000], "meta": meta or {}}
        waited, delay = 0.0, 2.0
        while True:
            try:
                self.site.post("/api/v1/compute/jobs/%s/finish/" % self.uid, body, timeout=120)
                return
            except SiteError as e:
                if "HTTP 4" in str(e) or "rejected the node token" in str(e) or waited >= patience_s:
                    raise
                step = min(delay, 30.0, patience_s - waited)
                warn("could not report the end of job %s (%s) - asking again in %ds" % (self.uid[:8], str(e)[:120], step))
                (sleep or time.sleep)(step)
                waited += step
                delay *= 2


# ───────────────────────────────────────────── voice service (natural voices, cloning)

class JobError(RuntimeError):
    """A failure meant for the panel. retryable=False: the site should not hand the same job out again."""

    def __init__(self, message, retryable=True):
        """سازنده: مقداردهیِ اولیهٔ شیء

        ورودی: message, retryable=True.
        """
        super().__init__(message)
        self.retryable = retryable


def prepare_models_on_node(package, reason):
    """۲٫۴۶: مدل‌های یک بسته را به‌عنوانِ «کارِ خودِ گره» آماده می‌کند، هرگز داخلِ زمانِ کارِ مشتری: DOWNLOADS.start بازهٔ دانلود،
    «فقط دستی» و مکثِ مالک را رعایت می‌کند (شروع / صف / منتظرِ بازه). NM_NODE_AUTO_PREPARE=0 ⇒ هیچ (فقط پیام).

    ورودی: package (نامِ بستهٔ download_models)، reason (برای لاگ)؛ خروجی: متنِ نتیجه («started»/«queued»/«waiting»/…).
    """
    if os.environ.get("NM_NODE_AUTO_PREPARE", "1") == "0":
        return "off (NM_NODE_AUTO_PREPARE=0)"
    try:
        return DOWNLOADS.start([package], reason)
    except Exception as e:  # noqa: BLE001 - the job is handed back either way
        return "failed: %s" % e


class NodeNotReady(JobError):
    """۲٫۴۶: «این سرورِ پردازش الان برای این نوعِ کار آماده نیست» (سرویس بالا نمی‌آید، مدل نیست یا در حالِ دانلود است) — تقصیرِ
    کار نیست. run_job کار را با meta ِ node_not_ready به سایت پس می‌دهد (سایتِ ۲٫۴۶ تلاش را حساب نمی‌کند و why_fa را پیامِ
    انتظار می‌کند) و همین نوع را wait_s ثانیه روی این گره می‌بندد (caps.env_blocked) تا گرهٔ توانای دیگری آن را بگیرد.

    ورودی: message (متنِ فنی)، why_fa (دلیلِ فارسی برای پنل)، wait_s (ثانیهٔ بسته‌بودن).
    """

    def __init__(self, message, why_fa="", wait_s=600, block=True):
        """سازنده: پیام، دلیلِ فارسی، مدتِ انتظار و این‌که نوعِ کار روی این گره بسته شود یا نه (block) را نگه می‌دارد.
        ورودی: message، why_fa، wait_s، block."""
        super().__init__(message, retryable=True)
        self.why_fa = why_fa or "سرورِ پردازش برای این کار آماده نبود؛ کار بی‌شمارشِ تلاش به صف برگشت"
        self.wait_s = int(wait_s or 600)
        self.block = bool(block)


class VoiceMissing(JobError):
    """The kit does not have the voice the job names (built on another node, or its folder was wiped)."""

    def __init__(self, message):
        """سازنده: مقداردهیِ اولیهٔ شیء

        ورودی: message.
        """
        super().__init__(message, retryable=False)


class ServiceTimeout(JobError):
    """A local service of this node IS running (we connected) but stayed silent past the read timeout: it is busy or stuck. Never
    reported as «not reachable» (that is only for refused / unreachable / connect timeouts)."""


def is_read_timeout(e):
    """True when we were connected to a local service and it then stayed silent past the timeout. urllib wraps the errors of the
    connect/send phase in URLError (so a connect timeout is URLError(timeout) = not reachable) and lets the read timeout
    (socket.timeout, TimeoutError on 3.10+) through unwrapped; an HTTPError (a URLError too) is an answer, not a timeout."""
    if isinstance(e, urllib.error.URLError):
        return False
    return isinstance(e, (socket.timeout, TimeoutError))


def service_failure(label, url, e, timeout=None):
    """The words for a failed request to one of this node's own services: «... is running but did not answer within N s» for a read
    timeout (the site files it as a slow service, not a dead one), «... is not reachable at <url>» only when we could not connect."""
    if is_read_timeout(e):
        return ("%s is running but did not answer within %s (a read timeout - it is busy or stuck; this is not a connection failure)"
                % (label, ("%d s" % int(timeout)) if timeout else "the time limit"))
    return "%s is not reachable at %s: %s" % (label, url, e)


def service_error(label, url, e, timeout=None, error_cls=None):
    """The exception to raise for `service_failure` (ServiceTimeout, a JobError, for a read timeout; else error_cls, default JobError)."""
    msg = service_failure(label, url, e, timeout)
    if is_read_timeout(e):
        return ServiceTimeout(msg)
    return (error_cls or JobError)(msg)


VOICE_ROOT = kit_dir("Voice")
VOICE_GATEWAY_PORT = int(os.environ.get("NM_VOICE_GATEWAY_PORT") or 5620)
VOICE_SETUP_HINT = (
    "VOICE_SETUP: the natural-voice / voice-cloning service of PersianAiKit is not installed on this node. "
    "Run Setup-Voice.bat once (in the data folder: %s; Python 3.10-3.13 x64), then restart START.bat. | "
    "سرویسِ صدای طبیعی و کلونِ صدا روی این سرورِ پردازش نصب نیست: یک بار "
    "Setup-Voice.bat را در %s اجرا کنید (پایتونِ ۳٫۱۰ تا ۳٫۱۳) و START.bat را دوباره باز کنید." % (VOICE_ROOT, VOICE_ROOT)
)
_VOICE_LOCK = threading.Lock()
_VOICE_GATEWAY = {}


def voice_venv_python():
    """مسیرِ پایتونِ محیطِ مجازیِ صدا را (ویندوز/لینوکس) برمی‌گرداند.

    خروجی: os.path.join(…).
    فراخوانی‌شده از: همین فایل: voice_clone_installed, setup_voice_service, start_voice_gateway؛
    فایل‌های دیگر: processing/edit_rvm.py؛ آزمون‌ها.
    """
    sub = ("Scripts", "python.exe") if sys.platform.startswith("win") else ("bin", "python")
    return os.path.join(VOICE_ROOT, "voice", ".venv", *sub)


def pocket_model_ok():
    """آیا مدلِ Pocket-TTS (گفتارِ کلون) دانلود شده است؟

    خروجی: os.path.isfile(…).
    فراخوانی‌شده از: همین فایل: voice_clone_installed, setup_voice_service.
    """
    return os.path.isfile(os.path.join(VOICE_ROOT, "models", "tts", "pocket-fa", "flow_lm_step.onnx.data"))


def voice_clone_installed():
    """آیا کلونِ صدا کامل نصب است؟ (پایتونِ محیط + مدل)

    خروجی: os.path.isfile(…) | pocket_model_ok(…).
    فراخوانی می‌کند: pocket_model_ok, voice_venv_python.
    فراخوانی‌شده از: همین فایل: check, ensure_voice_service؛ آزمون‌ها.
    """
    return os.path.isfile(voice_venv_python()) and pocket_model_ok()


def kit_request(method, path, data=None, headers=None, timeout=600):
    """Request to the local voice kit -> (status, body, headers). HTTP errors are returned, not raised."""
    h = {"Accept": "application/json, */*"}
    body = None
    if isinstance(data, (dict, list)):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        h["Content-Type"] = "application/json; charset=utf-8"
    elif data is not None:
        body = data
    h.update(headers or {})
    req = urllib.request.Request(service_url("voice") + path, data=body, headers=h, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read(), {k.lower(): v for k, v in r.headers.items()}
    except urllib.error.HTTPError as e:
        return e.code, e.read(), {k.lower(): v for k, v in (e.headers.items() if e.headers else [])}
    except (urllib.error.URLError, socket.timeout, OSError) as e:
        raise service_error("voice service", service_url("voice"), e, timeout)


def kit_error(status, body):
    """The kit's {"error": "..."} (Persian) with the status."""
    try:
        msg = json.loads(body.decode("utf-8")).get("error")
    except (ValueError, UnicodeDecodeError, AttributeError):
        msg = None
    return "%s (HTTP %s)" % (msg or (body or b"")[:300].decode("utf-8", "replace").strip() or "no message", status)


def voice_engines():
    """(voice service up?, Pocket-TTS ready?, error) as the kit sees it."""
    try:
        status, body, _h = kit_request("GET", "/api/voice/engines", timeout=20)
    except ServiceTimeout as e:                   # it answered the connection but is busy: it IS running (do not start a second one)
        return True, False, str(e)
    except JobError as e:
        return False, False, str(e)
    if status != 200:
        return False, False, kit_error(status, body)
    try:
        r = json.loads(body.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return False, False, "unreadable answer from /api/voice/engines"
    pocket = any(isinstance(e, dict) and e.get("id") == "pocket" and e.get("available") for e in r.get("engines") or [])
    return bool(r.get("gateway")), pocket, r.get("error") or ""


def setup_voice_service(tick=None):
    """First use on a node: what Setup-Voice.bat does, limited to what speech and cloning need (the voice venv, the
    Python packages, the Pocket-TTS model ~490 MB). NM_VOICE_AUTOSETUP=0 turns it off. JobError says what to do
    by hand when it cannot. Interrupted downloads resume on the next try."""
    if os.environ.get("NM_VOICE_AUTOSETUP", "1").strip() == "0":
        raise JobError(VOICE_SETUP_HINT + " (automatic setup is off: NM_VOICE_AUTOSETUP=0)", retryable=False)
    if not ((3, 10) <= sys.version_info[:2] <= (3, 13)):
        raise JobError(VOICE_SETUP_HINT + " (this agent runs on Python %d.%d; the voice service needs 3.10-3.13)"
                       % sys.version_info[:2], retryable=False)
    req = os.path.join(VOICE_ROOT, "voice", "requirements.txt")
    dl = os.path.join(VOICE_ROOT, "tools", "download_voice_models.py")
    if not (os.path.isfile(req) and os.path.isfile(dl) and os.path.isfile(os.path.join(VOICE_ROOT, "voice", "gateway.py"))):
        raise JobError(VOICE_SETUP_HINT + " (voice kit files are missing: update the processing folder with Update.bat "
                       "or git pull)", retryable=False)
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1", PYTHONUNBUFFERED="1")
    log("voice: installing the natural-voice / cloning service on this node (first time only, about 0.7 GB) "
        "- logs\\setup-voice-*.log")
    py = voice_venv_python()
    if not os.path.isfile(py):
        logf = os.path.join(LOGS, "setup-voice-venv.log")
        ok = run_logged([sys.executable, "-m", "venv", os.path.join(VOICE_ROOT, "voice", ".venv")], logf, tick,
                        timeout=900, label="voice: creating the Python environment", env=env)
        if not ok or not os.path.isfile(py):
            raise JobError(VOICE_SETUP_HINT + " (python -m venv failed:\n%s)" % "\n".join(tail_lines(logf, 6)))
    pip = [py, "-m", "pip", "install", "--disable-pip-version-check", "--retries", "10", "--timeout", "60"]
    logf = os.path.join(LOGS, "setup-voice-packages.log")
    if not run_logged(pip + ["-r", req], logf, tick, timeout=3600, label="voice: installing Python packages", env=env):
        warn("voice: voice\\requirements.txt did not fully install (last lines below); installing only what speech and "
             "cloning need - sound effects stay off until Setup-Voice.bat\n%s" % "\n".join(tail_lines(logf, 6)))
        logf = os.path.join(LOGS, "setup-voice-packages-core.log")
        if not run_logged(pip + ["numpy>=1.24", "onnxruntime>=1.18", "sentencepiece>=0.2"], logf, tick, timeout=3600,
                          label="voice: installing core packages", env=env):
            raise JobError(VOICE_SETUP_HINT + " (pip failed:\n%s)" % "\n".join(tail_lines(logf, 6)))
    if not pocket_model_ok():
        logf = os.path.join(LOGS, "setup-voice-models.log")
        ok = run_logged([py, dl, "--only", "pocket-fa"], logf, tick, timeout=5400,
                        label="voice: downloading Pocket-TTS (490 MB)", env=env)
        if not ok or not pocket_model_ok():
            raise JobError(VOICE_SETUP_HINT + " (model download stopped; it resumes on the next try:\n%s)"
                           % "\n".join(tail_lines(logf, 6)))
    log("voice: natural-voice / cloning service installed")


def start_voice_gateway(tick=None):
    """The kit starts its Python voice service only when the kit itself starts. If this agent started the kit,
    restart it; otherwise run the service directly on the kit's address (it stops together with this agent)."""
    if MANAGER is not None:
        p = MANAGER.procs.get("voice")
        if p is not None and p.poll() is None:
            log("voice: restarting the voice editor so it starts the newly installed voice service")
            MANAGER.stop("voice")
            time.sleep(3)
            if MANAGER.start("voice", tick=tick):
                return
    p = _VOICE_GATEWAY.get("proc")
    if p is not None and p.poll() is None:
        return
    gw = os.path.join(VOICE_ROOT, "voice", "gateway.py")
    cmd = [voice_venv_python(), gw, "--port", str(VOICE_GATEWAY_PORT), "--data", os.path.join(VOICE_ROOT, "data"),
           "--models", os.path.join(VOICE_ROOT, "models"), "--parent-pid", str(os.getpid())]
    os.makedirs(LOGS, exist_ok=True)
    logf = os.path.join(LOGS, "voice-gateway.log")
    log("voice: starting the voice service on port %d (output: logs\\voice-gateway.log)" % VOICE_GATEWAY_PORT)
    try:
        fh = open(logf, "a", encoding="utf-8", errors="replace")
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if sys.platform.startswith("win") else 0
        _VOICE_GATEWAY["proc"] = subprocess.Popen(
            cmd, cwd=os.path.dirname(gw), stdout=fh, stderr=subprocess.STDOUT, creationflags=flags,
            env=dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUNBUFFERED="1"))
    except OSError as e:
        raise JobError(VOICE_SETUP_HINT + " (could not start the voice service: %s)" % e)


def ensure_voice_service(tick=None):
    """Natural voices and cloning need the kit's Python voice service with Pocket-TTS. Installs it the first time,
    starts it when it is down; JobError (with the manual fix) when that is not possible."""
    up, pocket, err = voice_engines()
    if up and pocket:
        return True
    with _VOICE_LOCK:
        up, pocket, err = voice_engines()
        if up and pocket:
            return True
        if "not reachable" in (err or ""):
            raise JobError("the PersianAiKit voice editor is not running on this node (%s); start it from the panel "
                           "(services of this node) or turn auto-switch on | ویرایشگرِ صدا روی این سرورِ پردازش روشن نیست" % err)
        if not voice_clone_installed():
            setup_voice_service(tick)
        if not up:
            start_voice_gateway(tick)
        deadline = time.time() + 240             # first start loads Pocket-TTS (10-20 s)
        while time.time() < deadline:
            up, pocket, err = voice_engines()
            if up and pocket:
                log("voice: natural voices / cloning ready")
                return True
            if tick:
                tick("voice: waiting for the voice service ...")
            time.sleep(3)
        extra = "\n".join(tail_lines(os.path.join(LOGS, "voice-gateway.log"), 8)) if _VOICE_GATEWAY.get("proc") else ""
        raise JobError(VOICE_SETUP_HINT + " (%s)%s" % (
            err or ("the voice service is up but the Pocket-TTS model is missing" if up else "the voice service did not come up"),
            ("\n" + extra) if extra else ""))


def _job_tick(job, fraction):
    """Keeps the site's lease on the job alive during long preparations (one progress call per 25 s)."""
    last = [0.0]

    def tick(msg):
        """یک گامِ زمان‌بندی (متدِ «tick»)

        ورودی: msg.
        """
        if time.time() - last[0] >= 25:
            last[0] = time.time()
            job.progress(fraction, str(msg)[:120])
    return tick


def _header(headers, name):
    """مقدارِ سرآیندِ name را (با حروفِ کوچک) از headers برمی‌گرداند.

    ورودی: headers, name؛ خروجی: (headers or {}).get(…).
    """
    return (headers or {}).get(name.lower())


def _kit_clone(job, name, person, purpose, clips, lo=0.15, hi=0.8, replace=""):
    """Create voice `name` in the kit from read sentences [{file, index, text}] -> (voice id, per-clip verdicts).
    An existing voice with the same id (an earlier build) is deleted first: a rebuild, not a second voice."""
    for old in [x for x in dict.fromkeys((replace, name)) if x]:
        status, body, _h = kit_request("DELETE", "/api/voice/voices/" + urllib.parse.quote(old, safe=""), timeout=60)
        if status not in (200, 404):
            warn("voice: could not delete the old voice %s: %s" % (old, kit_error(status, body)))
    status, body, _h = kit_request("POST", "/api/voice/clone",
                                   {"name": name, "person": person or "", "purpose": purpose or "", "consent": True},
                                   timeout=60)
    if status != 200:
        raise JobError("voice clone: the kit refused to create the voice: %s" % kit_error(status, body))
    vid = (json.loads(body.decode("utf-8")) or {}).get("id")
    if not vid:
        raise JobError("voice clone: the kit returned no voice id")
    results = []
    for i, c in enumerate(clips):
        q = urllib.parse.urlencode({"voice": vid, "index": int(c["index"]), "text": c.get("text") or ""})
        status, body, _h = kit_request("POST", "/api/voice/clone/clip?" + q, job.input_bytes(c["file"]),
                                       {"Content-Type": "audio/wav"}, timeout=300)
        try:
            r = json.loads(body.decode("utf-8")) if body else {}
        except (ValueError, UnicodeDecodeError):
            r = {}
        if status != 200 or not isinstance(r, dict):
            r = {"ok": False, "message": (r.get("error") if isinstance(r, dict) else None) or kit_error(status, body)}
        r["index"] = int(c["index"])
        results.append(r)
        job.progress(lo + (hi - lo) * (i + 1) / max(1, len(clips)), "voice clone: clip %d/%d checked" % (i + 1, len(clips)))
    return vid, results


def _save_consent(vid, consent):
    """The owner's consent next to the recordings on this node too (VOICE-SETUP.md 6.1: consent.json)."""
    d = os.path.join(VOICE_ROOT, "data", "voices", vid)
    if os.path.isdir(d) and isinstance(consent, dict):
        try:
            with open(os.path.join(d, "consent.json"), "w", encoding="utf-8") as fh:
                json.dump(consent, fh, ensure_ascii=False, indent=2)
        except OSError:
            pass


def h_voice_clone(job):
    """Build a cloned voice: consent + read sentences -> kit voice id, per-clip verdicts, reference and a test sentence."""
    p = job.payload
    if str(p.get("engine") or "").lower() in MOSS_ENGINES:
        return h_moss_clone(job)
    consent = p.get("consent") or {}
    if consent.get("given") is not True or not consent.get("text"):
        raise JobError("voice clone refused: the owner's consent is missing from the job", retryable=False)
    clips = [c for c in (p.get("clips") or []) if isinstance(c, dict) and job.input_path(c.get("file"))]
    if not clips:
        raise JobError("voice clone: no recordings in the job package", retryable=False)
    name = str(p.get("name") or "").strip()
    if not name:
        raise JobError("voice clone: the voice name is missing", retryable=False)
    t0 = time.time()
    job.progress(0.05, "voice clone: preparing the voice service")
    ensure_voice_service(_job_tick(job, 0.05))
    vid, results = _kit_clone(job, name, p.get("person"), p.get("purpose"), clips, replace=str(p.get("replace") or ""))
    accepted = [r for r in results if r.get("ok")]
    out = {"ready": False, "voice_id": None, "engine": "pocket", "clips": results, "accepted": len(accepted),
           "minutes": max([float(r.get("minutes") or 0) for r in accepted] or [0]), "node": CONFIG.get("name")}
    if not accepted:
        kit_request("DELETE", "/api/voice/voices/" + urllib.parse.quote(vid, safe=""), timeout=60)
        with open(job.out("clone.json"), "w", encoding="utf-8") as fh:
            json.dump(out, fh, ensure_ascii=False, indent=2)
        return {"primary": "clone.json", "engine": "voice:clone", "ready": False}
    _save_consent(vid, consent)
    status, body, _h = kit_request("GET", "/api/voice/voices/%s/sample" % urllib.parse.quote(vid, safe=""), timeout=60)
    if status == 200 and body:
        with open(job.out("ref.wav"), "wb") as fh:
            fh.write(body)
    job.progress(0.85, "voice clone: speaking a test sentence in the new voice")
    sample_text = str(p.get("sample_text") or "سلام! این صدای ساخته شده من است.")
    status, body, headers = kit_request("POST", "/api/voice/tts", {"text": sample_text, "voice": vid}, timeout=900)
    if status != 200:
        raise JobError("voice clone: the voice was made but speaking with it failed: %s" % kit_error(status, body))
    with open(job.out("sample.wav"), "wb") as fh:
        fh.write(body)
    try:
        check = float(_header(headers, "X-Voice-Check"))
    except (TypeError, ValueError):
        check = None
    out.update(ready=True, voice_id=vid, check=check, sample_text=sample_text, took=round(time.time() - t0, 1))
    with open(job.out("clone.json"), "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=2)
    log("voice clone: %s ready (%d of %d clips accepted, check %s)" % (vid, len(accepted), len(results), check))
    return {"primary": "clone.json", "engine": "voice:clone", "voice_id": vid, "ready": True}


def _natural_tts(job, p, text, out, setup=True):
    """Speech in a natural or cloned voice (/api/voice/tts). Rebuilds a missing cloned voice when the job carries it."""
    if setup:
        job.progress(0.05, "preparing the voice service")
        ensure_voice_service(_job_tick(job, 0.05))
    body = {"text": text}
    for k in ("voice", "engine", "seed"):
        if p.get(k) not in (None, ""):
            body[k] = str(p[k])
    restored = None
    for attempt in (1, 2):
        status, data, headers = kit_request("POST", "/api/voice/tts", body, timeout=max(600, int(job.timeout_s or 600)))
        if status == 200:
            break
        msg = kit_error(status, data)
        if status in (404, 409) and attempt == 1 and body.get("voice"):
            restore = p.get("restore")
            if not (isinstance(restore, dict) and restore.get("clips") and (restore.get("consent") or {}).get("given")):
                raise VoiceMissing("VOICE_MISSING: voice '%s' is not on this node: %s" % (body["voice"], msg))
            job.progress(0.1, "rebuilding the voice on this node from its recordings")
            clips = [c for c in restore["clips"] if isinstance(c, dict) and job.input_path(c.get("file"))]
            vid, results = _kit_clone(job, str(restore.get("name") or body["voice"]), restore.get("person"),
                                      restore.get("purpose"), clips, lo=0.1, hi=0.5)
            if not any(r.get("ok") for r in results):
                kit_request("DELETE", "/api/voice/voices/" + urllib.parse.quote(vid, safe=""), timeout=60)
                raise JobError("could not rebuild voice '%s' on this node: %s" % (
                    body["voice"], "; ".join(str(r.get("message")) for r in results)[:600]), retryable=False)
            _save_consent(vid, restore.get("consent"))
            restored = body["voice"] = vid
            continue
        if status == 503:
            raise JobError(VOICE_SETUP_HINT + " (" + msg + ")")
        raise JobError("voice: speech failed: %s" % msg, retryable=status >= 500)
    with open(job.out(out), "wb") as fh:
        fh.write(data)
    meta = {"primary": out, "engine": "voice:" + (_header(headers, "X-Voice-Engine") or "pocket")}
    try:
        meta["check"] = float(_header(headers, "X-Voice-Check"))
    except (TypeError, ValueError):
        pass
    if restored:
        meta.update(voice_id=restored, restored=True)
    return meta


# ───────────────────────────────────────────── GPU audio engines (MOSS-TTS, MOSS-SoundEffect, ACE-Step)

MOSS_ENGINES = ("moss-fa", "moss", "moss-tts")
AUDIO_ENGINES = {
    "moss": {"label": "MOSS-TTS Persian speech", "venv": "moss-tts", "package": "moss-tts", "gb": 15, "vram_mb": 9500,
             "files": ["models/moss-tts/MOSS-TTS-Realtime/model.safetensors",
                       "models/moss-tts/MOSS-Audio-Tokenizer/model-00001-of-00002.safetensors",
                       "models/moss-tts/MOSS-Audio-Tokenizer/model-00002-of-00002.safetensors",
                       "models/moss-tts/persian-lora/adapter_model.safetensors",
                       "models/moss-tts/persian-lora/fa_normalize.py",
                       "models/moss-tts/persian-lora/ref.wav",
                       "vendor/MOSS-TTS/moss_tts_realtime/inferencer.py"]},
    "sfx": {"label": "MOSS-SoundEffect ambience/effects", "venv": "moss-sfx", "package": "moss-sfx", "gb": 12, "vram_mb": 8000,
            "files": ["models/moss-sfx/MOSS-SoundEffect-v2.0/transformer/diffusion_pytorch_model.safetensors",
                      "models/moss-sfx/MOSS-SoundEffect-v2.0/text_encoder/model-00001-of-00002.safetensors",
                      "models/moss-sfx/MOSS-SoundEffect-v2.0/text_encoder/model-00002-of-00002.safetensors",
                      "models/moss-sfx/MOSS-SoundEffect-v2.0/vae/vae_128d_48k.pth",
                      "vendor/MOSS-TTS/moss_soundeffect_v2/pipeline_moss_soundeffect.py"]},
    "music": {"label": "ACE-Step background music", "venv": "acestep", "package": "acestep", "gb": 12, "vram_mb": 7000,
              "files": ["models/acestep/checkpoints/acestep-v15-turbo/model.safetensors",
                        "models/acestep/checkpoints/vae/diffusion_pytorch_model.safetensors",
                        "models/acestep/checkpoints/Qwen3-Embedding-0.6B/model.safetensors",
                        "vendor/ACE-Step-1.5/acestep/api_server.py"]},
}
AUDIO_USE = {}          # engine -> last time a job needed it (idle reaping)
EAR = None              # گوشِ گوینده (hear.Ear)؛ pron_jobs.install می‌سازدش
AUDIO_BUSY = {}         # engine -> jobs running on it right now
COMFY_USE = {"last": None, "busy": 0}   # when the last ComfyUI job ended (None = its memory was given back) and how many run now
# خانوادهٔ کار (بخشِ پیش از نقطه) ⇒ سرویسی که پیش از شروع باید بالا باشد. کارِ تازه‌ای که از comfy_run استفاده می‌کند این‌جا نوشته شود؛
# «brandchar» جا افتاده بود و ساختِ شخصیتِ برند با «ComfyUI is not reachable» می‌ماند.
NEEDS_SERVICE = {"comfy": "comfyui", "brandchar": "comfyui", "ollama": "ollama", "voice": "voice", "photo": "photo", "video": "video"}


AUDIO_ROWS = {"speech": "moss", "clone": "moss", "sfx": "sfx", "music": "music"}
ROW_LABEL = {"speech": "Persian speech (MOSS-TTS)", "clone": "voice cloning", "sfx": "ambience / effects (MOSS-SoundEffect)",
             "music": "background music (ACE-Step)"}
ROW_FA = {"speech": "گفتار", "clone": "کلونِ صدا", "sfx": "صدای محیط", "music": "موسیقی"}


def audio_settings():
    """The panel's switches for the voice models (desired["audio"]); missing = on, idle 15 minutes."""
    d = (STATE.get("desired") or {}).get("audio") or {}
    out = {k: d.get(k) is not False for k in AUDIO_ROWS}
    try:
        out["idle_min"] = max(1, min(240, int(d.get("idle_min") or 15)))
    except (TypeError, ValueError):
        out["idle_min"] = 15
    return out


def audio_allowed(key, purpose=None):
    """آیا موتورِ صوتیِ key برای هدفِ purpose در تنظیمات مجاز است؟

    ورودی: key, purpose=None؛ خروجی: any(…) | مقدار.
    فراخوانی می‌کند: audio_settings.
    فراخوانی‌شده از: همین فایل: h_node_bench؛ آزمون‌ها.
    """
    s = audio_settings()
    if purpose in AUDIO_ROWS:
        return s[purpose]
    return any(s[row] for row, k in AUDIO_ROWS.items() if k == key)


def audio_purpose(kind, payload=None):
    """هدفِ کارِ صوتی (گفتار، موسیقی، جلوه…) را از نوعِ کار و payload تعیین می‌کند.

    ورودی: kind, payload=None؛ خروجی: str.
    فراخوانی‌شده از: آزمون‌ها.
    """
    p = payload or {}
    if kind == "voice.sfx":
        return "sfx"
    if kind == "voice.music":
        return "music"
    if kind == "voice.clone" or p.get("clone") or p.get("reference"):
        return "clone"
    return "speech"


def audio_disabled_message(key, purpose=None):
    """پیامِ «این موتورِ صوتی خاموش است» را برای هدفِ داده‌شده می‌سازد.

    ورودی: key, purpose=None؛ خروجی: مقدار.
    فراخوانی‌شده از: همین فایل: h_node_bench.
    """
    row = purpose if purpose in AUDIO_ROWS else next((r for r, k in AUDIO_ROWS.items() if k == key), "speech")
    return ("DISABLED: %s is switched off for this node in the panel (Processing servers > voice models) | «%s» برای "
            "این سرورِ پردازش در پنل خاموش است (سرورهای پردازش › مدل‌های صدا)" % (ROW_LABEL[row], ROW_FA[row]))


def audio_engine_for(kind, payload=None):
    """موتورِ مناسبِ کارِ صوتی را (بر پایهٔ نوع و payload) انتخاب می‌کند.

    ورودی: kind, payload=None؛ خروجی: None | str.
    فراخوانی‌شده از: همین فایل: device_extras؛ آزمون‌ها.
    """
    if kind == "voice.sfx":
        return "sfx"
    if kind == "voice.music":
        return "music"
    # agent 2.58: the pronunciation check speaks with MOSS too; without this its engine was never started and the card waited 25 minutes for it
    if kind in ("voice.tts", "voice.clone", "voice.pron_eval") and str((payload or {}).get("engine") or "").lower() in MOSS_ENGINES:
        return "moss"
    return None


def audio_venv_python(key):
    """مسیرِ پایتونِ محیطِ مجازیِ موتورِ صوتیِ key را برمی‌گرداند.

    ورودی: key؛ خروجی: os.path.join(…).
    فراخوانی‌شده از: همین فایل: audio_missing؛ آزمون‌ها.
    """
    venv = os.path.join(DATA, "venvs", AUDIO_ENGINES[key]["venv"])
    return os.path.join(venv, "Scripts", "python.exe") if sys.platform.startswith("win") else os.path.join(venv, "bin", "python")


def audio_missing(key):
    """What Download-Models.bat still has to bring for this engine (relative paths); [] = installed."""
    eng = AUDIO_ENGINES[key]
    miss = [f for f in eng["files"] if not os.path.isfile(os.path.join(DATA, *f.split("/")))]
    py = audio_venv_python(key)
    venv = os.path.dirname(os.path.dirname(py))
    if not os.path.isfile(py) or not glob.glob(os.path.join(venv, ".nm-pip-venv-%s*.json" % eng["venv"])):
        miss.append("venvs/%s (Python packages)" % eng["venv"])
    return miss


def audio_installed(key):
    """آیا موتورِ صوتیِ key کامل نصب است؟

    ورودی: key؛ خروجی: bool.
    فراخوانی می‌کند: audio_missing.
    فراخوانی‌شده از: همین فایل: h_node_bench؛ آزمون‌ها.
    """
    return not audio_missing(key)


def audio_jobs_ready(key):
    """۲٫۴۷ — مسیریابیِ پیش‌دستانه: آیا این گره همین الان می‌تواند کارِ موتورِ صوتیِ key را بگیرد؟ (caps.audio_jobs_ready)

    True فقط وقتی نصب کامل است، بستهٔ مدلش همین حالا در حالِ دانلود/به‌روزرسانی نیست و هیچ وزنی ناقص نیست
    (node_ready.weights_complete: کوچک‌تر از ۱ مگابایت یا با «.part» کنارش). سایت (services.audio_blocked) با False کار را اصلاً
    به این گره نمی‌دهد، به‌جای آن‌که اول بدهد و بعد NodeNotReady بگیرد. ورودی: key؛ خروجی: bool. خطا ⇒ همان audio_installed.
    """
    if not audio_installed(key):
        return False
    eng = AUDIO_ENGINES[key]
    try:
        if DOWNLOADS.downloading(eng["package"]):
            return False
    except Exception:  # noqa: BLE001 - the download manager may not be up yet at the first heartbeat
        pass
    if node_ready is None:
        return True
    return node_ready.weights_complete([os.path.join(DATA, *f.split("/")) for f in eng["files"]])


def audio_missing_message(key):
    """پیامِ فارسیِ «چه چیزی از موتورِ صوتی کم است» را می‌سازد.

    ورودی: key؛ خروجی: مقدار.
    فراخوانی می‌کند: audio_missing.
    فراخوانی‌شده از: همین فایل: h_node_bench.
    """
    eng = AUDIO_ENGINES[key]
    miss = audio_missing(key)
    return ("MODELS_MISSING: %s is not installed on this node (missing: %s). In the processing folder run "
            "Download-Models.bat (or only this engine: Download-Models.bat --only %s, about %s GB), then restart START.bat. | "
            "مدل‌های «%s» روی این سرورِ پردازش نصب نیست. در پوشهٔ پردازش Download-Models.bat را اجرا کنید (فقط همین: "
            "Download-Models.bat --only %s، حدود %s گیگابایت) و بعد START.bat را دوباره باز کنید."
            % (eng["label"], ", ".join(miss[:3]) + (" ..." if len(miss) > 3 else ""), eng["package"], eng["gb"],
               eng["label"], eng["package"], eng["gb"]))


def audio_ready(key, job, limit=1500):
    """Wait until the engine answers /health as ready (the first load reads 5-12 GB from disk). Returns its URL."""
    url = service_url(key)
    deadline = time.time() + limit
    silent = time.time() + 180                # 2.58: nobody listens on the port for 3 minutes = the engine is not running, waiting longer only idles the card
    tick = _job_tick(job, 0.05)
    last = ""
    while time.time() < deadline:
        try:
            h = http("GET", url + "/health", timeout=15)
        except Exception as e:  # noqa: BLE001 - not listening yet
            h, last = None, str(e)[:120]
            if time.time() > silent:
                raise JobError("SERVICE_DOWN: %s is not running on this node (%s); see logs\\service-%s.log" % (AUDIO_ENGINES[key]["label"], last, key))
        else:
            silent = time.time() + 180
        if isinstance(h, dict):
            status = h.get("status") or ((h.get("data") or {}).get("status") if isinstance(h.get("data"), dict) else None)
            if status in ("ready", "ok"):
                return url
            if status == "error":
                raise JobError("%s could not load its model: %s (logs\\service-%s.log)" % (
                    AUDIO_ENGINES[key]["label"], h.get("error") or "?", key), retryable=False)
            last = "loading"
        tick("loading %s ..." % AUDIO_ENGINES[key]["label"])
        time.sleep(3)
    raise JobError("%s did not become ready in %d s (%s); see logs\\service-%s.log" % (
        AUDIO_ENGINES[key]["label"], limit, last, key))


#: هر چند ثانیه هنگامِ ساختِ صدا به سایت خبر داده می‌شود (پیشرفت + دیدنِ لغو)
AUDIO_BEAT_S = 10.0


def audio_run(key, url, body, timeout, job=None, start=0.2, message=""):
    """ساختِ یک صدا با موتورِ محلی؛ با job هر چند ثانیه پیشرفت گزارش می‌شود و لغو همان‌جا کار را می‌برد.

    ورودی: key (moss/sfx)، url، body، timeout، job (اختیاری)، start (پیشرفتِ آغاز)، message؛ خروجی: پاسخِ موتور.
    خطا: JobError از موتور؛ Cancelled/Requeued از job.progress.
    چرا: درخواستِ موتور تا پایانِ ساخت پاسخ نمی‌دهد؛ پیش‌تر «لغو» دیده نمی‌شد و کارت تا آخرِ کار (گاهی ۲۰ دقیقه) گرفتار می‌ماند.
    موتور وسطِ ساخت شنونده نیست، پس با لغو خودش بسته می‌شود و برای کارِ بعدی دوباره بالا می‌آید."""
    if job is None:
        return _audio_post(key, url, body, timeout)
    import math

    box = {}

    def target():
        """درخواست در رشتهٔ جدا؛ نتیجه یا خطا در box می‌ماند."""
        try:
            box["result"] = _audio_post(key, url, body, timeout)
        except BaseException as e:  # noqa: BLE001 - پایین دوباره پرتاب می‌شود
            box["error"] = e

    th = threading.Thread(target=target, name="audio-%s" % key, daemon=True)
    th.start()
    t0 = beat = time.time()
    while True:
        th.join(min(1.0, AUDIO_BEAT_S))
        if not th.is_alive():
            break
        now = time.time()
        if now - beat < AUDIO_BEAT_S:
            continue
        beat = now
        try:
            job.progress(round(start + (0.9 - start) * (1 - math.exp(-(now - t0) / 60.0)), 3), message)
        except BaseException:
            log("audio: %s was cancelled while generating - restarting its engine to free the GPU" % key)
            if MANAGER is not None:
                MANAGER.stop(key)
            th.join(20)
            raise
    if "error" in box:
        raise box["error"]
    return box.get("result")


def _audio_post(key, url, body, timeout):
    """POST /run on one of our workers; their errors come back as JobError with the worker's words."""
    AUDIO_BUSY[key] = AUDIO_BUSY.get(key, 0) + 1
    AUDIO_USE[key] = time.time()
    try:
        return http("POST", url + "/run", body, timeout=timeout)
    except urllib.error.HTTPError as e:
        try:
            msg = json.loads(e.read().decode("utf-8")).get("error")
        except Exception:  # noqa: BLE001
            msg = None
        if e.code == 507:
            raise JobError("%s ran out of GPU memory (%s). Close other GPU programs or turn auto-switch on | حافظهٔ "
                           "کارتِ گرافیک تمام شد" % (AUDIO_ENGINES[key]["label"], msg or "out of memory"))
        raise JobError("%s: %s" % (AUDIO_ENGINES[key]["label"], msg or "HTTP %s" % e.code), retryable=e.code >= 500)
    except (urllib.error.URLError, OSError) as e:
        raise service_error(AUDIO_ENGINES[key]["label"], url, e, timeout)
    finally:
        AUDIO_BUSY[key] -= 1
        AUDIO_USE[key] = time.time()


def kit_reference_voices():
    """The Persian reference voices shipped with the kit (voices.json: id, name, gender, file, licence)."""
    folder = os.path.join(VOICE_ROOT, "voice", "voices")
    try:
        rows = json.load(open(os.path.join(folder, "voices.json"), encoding="utf-8"))
    except (OSError, ValueError):
        rows = []
    out = {r["id"]: os.path.join(folder, r["file"]) for r in rows if isinstance(r, dict) and r.get("id") and r.get("file")}
    out["lora"] = os.path.join(DATA, "models", "moss-tts", "persian-lora", "ref.wav")
    return out


#: صدایی که لایهٔ فارسیِ MOSS با خودش آموزش دیده؛ فقط این یکی با قدرتِ کامل هم خودش می‌ماند
MOSS_OWN_VOICES = ("mana", "lora")


def moss_strength(p, take=None):
    """قدرتِ لایهٔ فارسی برای این گفتار در برداشتِ چندم (hear.person_strength)؛ None = صدای خودِ لایه است و سرور خودش انتخاب می‌کند.

    ورودی: payloadِ کار، شمارهٔ برداشت از ۰ (None = بی گوش دادن). فراخوانی‌شده از: h_moss_tts و h_moss_clone."""
    import hear

    if p.get("strength") not in (None, ""):
        return float(p["strength"])
    voice = str(p.get("voice") or "mana").replace("preset:", "").replace("kit:", "")
    return None if not p.get("reference") and voice in MOSS_OWN_VOICES else hear.person_strength(take)


def moss_reference(job, p):
    """The clip whose voice MOSS speaks in: an attached reference (a shop's cloned voice) or a named kit voice."""
    ref = p.get("reference")
    if ref:
        path = job.input_path(ref)
        if not path:
            raise JobError("reference '%s' is not in the job package" % ref, retryable=False)
        return path
    voice = str(p.get("voice") or "mana").replace("preset:", "").replace("kit:", "")
    path = kit_reference_voices().get(voice)
    if not path or not os.path.isfile(path):
        raise JobError("reference voice '%s' is not on this node (tools\\PersianAiKit\\Voice\\voice\\voices); update the "
                       "processing folder with Update.bat (or git pull)" % voice, retryable=False)
    return path


#: فیلترهای مجازِ ساختِ «مرجعِ هم‌لحن» (لیستِ سفید؛ همان فهرستِ services/audio/tone_dsp.REFERENCE_FILTERS در سایت)
TONE_REF_FILTERS = ("atempo", "highshelf", "lowshelf", "volume", "acompressor")
#: پارامترهای نمونه‌برداریِ MOSS که سایت (لایهٔ لحن) می‌فرستد و سرور /run می‌پذیرد
MOSS_SAMPLING_KEYS = ("top_p", "top_k", "repetition_penalty", "gap")


def safe_tone_filter(flt):
    """فیلترِ ffmpegِ مرجعِ هم‌لحن را فقط اگر از نام‌های لیستِ سفید و نویسه‌های بی‌خطر باشد برمی‌گرداند؛ وگرنه ''."""
    import re

    flt = str(flt or "").strip()
    if not flt or not re.match(r"^[A-Za-z0-9=:.,\-+_ ]{1,400}$", flt):
        return ""
    for part in flt.split(","):
        if part.split("=", 1)[0].strip() not in TONE_REF_FILTERS:
            return ""
    return flt


def tone_reference(job, ref, tone):
    """مرجعِ صدا را با لحن هماهنگ می‌کند: از مرجعِ خنثی یک نسخهٔ تندتر/روشن‌تر/آرام‌تر می‌سازد (هرگز زیروبمی را جابه‌جا نمی‌کند).

    tone: dict ({key, intensity, ref_filter}) از payloadِ کار یا None. هر مشکلی (نبودِ ffmpeg، فیلترِ نامجاز، خطای اجرا) ⇒
    همان مرجعِ اصلی؛ لحن هرگز یک گفتار را نمی‌شکند. خروجی: مسیرِ فایلِ مرجع.
    """
    if not isinstance(tone, dict):
        return ref
    flt = safe_tone_filter(tone.get("ref_filter"))
    if not flt:
        return ref
    try:
        import edit_render

        ff = edit_render.ffmpeg_exe(sys.modules[__name__])
        if not ff:
            return ref
        dest = job.out("ref-tone.wav")
        r = subprocess.run([ff, "-nostdin", "-y", "-v", "error", "-i", ref, "-af", flt, "-ar", "24000", "-ac", "1", dest],
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL, timeout=120)
        if r.returncode == 0 and os.path.isfile(dest) and os.path.getsize(dest) > 1000:
            return dest
    except Exception as e:  # noqa: BLE001 - the tone must never break a narration
        warn("tone reference skipped: %s" % e)
    return ref


def h_moss_tts(job):
    """کارِ «moss.tts»: گفتارِ فارسی/کلونِ صدا با MOSS-TTS می‌سازد.

    لحن (۱۲/۱۲): اگر payload `tone` و پارامترهای نمونه‌برداری (`temperature`، `top_p`، `top_k`، `repetition_penalty`، `gap`)
    داشته باشد، مرجعِ هم‌لحن ساخته و پارامترها به کارگرِ MOSS داده می‌شود؛ بدونِ آن‌ها رفتار دقیقاً مثلِ پیش است.

    ورودی: job؛ خروجی: dict(primary, engine, seconds, voice, license).
    خطا: JobError.
    فراخوانی می‌کند: moss_reference, tone_reference, audio_ready, audio_run.
    فراخوانی‌شده از: همین فایل: h_voice_tts.
    """
    p = job.payload
    text = str(p.get("text", "")).strip()
    if not text:
        raise JobError("text is empty", retryable=False)
    out = os.path.basename(str(p.get("out") or "speech.wav"))
    ref = tone_reference(job, moss_reference(job, p), p.get("tone"))
    url = audio_ready("moss", job)
    job.progress(0.2, "MOSS-TTS: speaking")
    body = {"text": text, "reference": ref, "out": job.out(out), "seed": p.get("seed"), "temperature": p.get("temperature", 0.8)}
    for key in MOSS_SAMPLING_KEYS:
        if p.get(key) not in (None, ""):
            body[key] = p[key]
    seconds, heard = {}, {}
    check = p.get("check") if isinstance(p.get("check"), dict) else None
    listening = bool(check and str(check.get("want") or "").strip() and EAR is not None and EAR.available())

    def say(said, seed, path):
        """یک برداشت؛ صدای یک شخص اول با لایهٔ فارسیِ کم گفته می‌شود تا شبیهِ خودش بماند (moss_strength)."""
        strength = moss_strength(p, len(seconds) if listening else None)
        extra = {} if strength is None else {"strength": strength}
        r = audio_run("moss", url, dict(body, text=said, seed=seed, out=path, **extra), timeout=max(600, int(job.timeout_s or 600)))
        if not os.path.isfile(path):
            raise JobError("MOSS-TTS returned no audio")
        seconds[path] = (r or {}).get("seconds")

    if listening:
        import hear

        # گفتن، شنیدن، و اگر واژه‌ای غلط بود دوباره گفتن (hear.py)
        heard = hear.speak_checked(say, EAR.hear, str(check["want"]), job.out(out), texts=[text] + [str(t) for t in (check.get("alts") or [])[:3]],
                                   seed=p.get("seed"), takes=check.get("takes") or 3,
                                   progress=lambda n, s: job.progress(min(0.9, 0.3 + 0.2 * n), "MOSS-TTS: take %d heard %d%%" % (n, round(100 * s))),
                                   clock=getattr(EAR, "clock", None))
    else:
        say(text, p.get("seed"), job.out(out))
    return {"primary": out, "engine": "voice:moss-fa", "seconds": seconds.get(job.out(out)) if heard.get("takes", 1) == 1 else None,
            "voice": p.get("voice") or ("clone" if p.get("reference") else "mana"), "license": "Apache-2.0",
            **({"words": heard["words"]} if heard.get("words") else {}),      # زمانِ واژه‌ها برای زیرنویس
            **({"heard": {k: heard[k] for k in ("takes", "score", "wrong", "heard")}} if heard.get("score") is not None else {})}


def h_moss_clone(job):
    """A cloned voice for MOSS: nothing to train - the voice is the reference the site made from the accepted clips.
    The node checks it really speaks: a test sentence in the new voice, plus the reference itself."""
    p = job.payload
    consent = p.get("consent") or {}
    if consent.get("given") is not True or not consent.get("text"):
        raise JobError("voice clone refused: the owner's consent is missing from the job", retryable=False)
    ref = p.get("reference")
    ref_path = job.input_path(ref) if ref else None
    if not ref_path:
        raise JobError("voice clone (MOSS): the reference recording is missing from the job package", retryable=False)
    clips = [c for c in (p.get("clips") or []) if isinstance(c, dict)]
    url = audio_ready("moss", job)
    job.progress(0.5, "MOSS-TTS: speaking a test sentence in the new voice")
    sample_text = str(p.get("sample_text") or "سلام! این صدای ساخته شده من است.")
    t0, said_paths = time.time(), []
    listening = EAR is not None and EAR.available()

    def say(said, seed, path):
        """یک برداشت از جملهٔ آزمون با همان صدای مرجع؛ همان قدرت‌هایی که گفتارهای بعدیِ این صدا می‌گیرند."""
        strength = moss_strength(p, len(said_paths) if listening else None)
        said_paths.append(path)
        audio_run("moss", url, {"text": said, "reference": ref_path, "out": path, "strength": strength, **({} if seed is None else {"seed": seed})},
                  timeout=max(600, int(job.timeout_s or 600)))
        if not os.path.isfile(path):
            raise JobError("MOSS-TTS returned no audio")

    check, wrong = None, []
    if listening:
        import hear

        # جملهٔ آزمونِ صدای تازه هم مثلِ هر گفتارِ دیگر شنیده می‌شود: اگر واژه‌ای غلط بود دوباره گفته می‌شود
        heard = hear.speak_checked(say, EAR.hear, sample_text, job.out("sample.wav"), texts=[sample_text], takes=3,
                                   progress=lambda n, s: job.progress(min(0.9, 0.5 + 0.12 * n), "MOSS-TTS: take %d heard %d%%" % (n, round(100 * s))))
        check, wrong = hear.word_error(heard, sample_text), list(heard.get("wrong") or [])
    else:
        say(sample_text, None, job.out("sample.wav"))
    shutil.copyfile(ref_path, job.out("ref.wav"))
    out = {"ready": True, "voice_id": str(p.get("name") or "moss-voice"), "engine": "moss-fa", "check": check, "wrong": wrong,
           "sample_text": sample_text, "took": round(time.time() - t0, 1), "node": CONFIG.get("name"),
           "clips": [{"index": c.get("index"), "ok": True, "message": "در مرجعِ صدای MOSS به کار رفت" if c.get("in_reference")
                      else "پذیرفته (وارسیِ سایت)", "seconds": c.get("seconds")} for c in clips],
           "accepted": len(clips)}
    with open(job.out("clone.json"), "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=2)
    return {"primary": "clone.json", "engine": "voice:moss-fa", "voice_id": out["voice_id"], "ready": True}


def h_voice_sfx(job):
    """کارِ «voice.sfx»: جلوهٔ صوتی/فضاسازی می‌سازد.

    ورودی: job؛ خروجی: dict(primary, engine, seconds, license).
    خطا: JobError.
    فراخوانی می‌کند: audio_ready, audio_run.
    فراخوانی‌شده از: آزمون‌ها.
    """
    p = job.payload
    prompt = str(p.get("prompt") or "").strip()
    if not prompt:
        raise JobError("prompt (an English description of the sound) is empty", retryable=False)
    try:
        seconds = min(30.0, max(0.5, float(p.get("seconds") or 10)))
    except (TypeError, ValueError):
        raise JobError("seconds must be a number", retryable=False)
    out = os.path.basename(str(p.get("out") or "sfx.wav"))
    url = audio_ready("sfx", job)
    note = "MOSS-SoundEffect: generating %.1f s" % seconds
    job.progress(0.2, note)
    import sound_fill

    def make(seed):
        """یک برداشت از همین صدا با این عددِ تصادفی."""
        return audio_run("sfx", url, {"prompt": sound_fill.caption(prompt), "seconds": seconds, "out": job.out(out), "steps": p.get("steps"),
                                      "cfg_scale": p.get("cfg_scale"), "seed": seed,
                                      "negative_prompt": p.get("negative_prompt") or ""}, timeout=max(600, int(job.timeout_s or 600)),
                         job=job, start=0.2, message=note)

    # 2.66: صدای پیوسته‌ای که بیشترش سکوت است دوباره ساخته می‌شود و بلندی یکدست می‌شود
    took = sound_fill.best_take(make, job.out(out), prompt, seed=int(p.get("seed") or 0),
                                note=lambda n, share: job.progress(0.2, "MOSS-SoundEffect: take %d is mostly silent (%d%% sound), again" % (n, round(100 * share))))
    return {"primary": out, "engine": "audio:moss-sfx", "seconds": (took["result"] or {}).get("seconds", seconds), "license": "Apache-2.0",
            "takes": took["takes"], "filled": took["filled"], "gain_db": took["gain_db"]}


def _ace(url, method, path, body=None, timeout=120):
    """درخواستِ HTTP به سرویسِ ACE-Step (روی url) می‌فرستد و پاسخ را می‌دهد.

    ورودی: url, method, path, body=None, timeout=120؛ خروجی: r | r.get(…).
    خطا: JobError.
    فراخوانی می‌کند: http.
    فراخوانی‌شده از: همین فایل: h_voice_music.
    """
    r = http(method, url + path, body, timeout=timeout)
    if isinstance(r, dict) and "data" in r and ("code" in r or "error" in r):
        if r.get("code") not in (None, 200) or r.get("error"):
            raise JobError("ACE-Step: %s" % (r.get("error") or "code %s" % r.get("code")))
        return r.get("data")
    return r


def compact_audio(job, name, kbps=192):
    """2.59: a finished WAV becomes an AAC file (.m4a) before the upload. ورودی: job، نامِ فایلِ WAV در پوشهٔ خروجی، نرخ؛ خروجی: نامِ فایلی که می‌ماند.

    یک دقیقه موسیقیِ WAV حدودِ ۱۰ مگابایت است و با خطِ ۱۰۰ کیلوبایتی دو دقیقه ارسال می‌خواهد؛ سه تای آن کارتِ گرافیک را بی‌کار نگه می‌داشت.
    نبودِ ffmpeg یا هر خطا ⇒ همان WAV؛ فشردن هرگز موسیقیِ ساخته‌شده را از دست نمی‌دهد.
    """
    src, new = job.out(name), os.path.splitext(name)[0] + ".m4a"
    dest = job.out(new)
    try:
        import edit_render

        ff = edit_render.ffmpeg_exe(sys.modules[__name__])
        if not ff:
            return name
        r = subprocess.run([ff, "-nostdin", "-y", "-v", "error", "-i", src, "-vn", "-c:a", "aac", "-b:a", "%dk" % kbps, "-movflags", "+faststart", dest],
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL, timeout=300)
        if r.returncode == 0 and os.path.isfile(dest) and os.path.getsize(dest) > 1000:
            os.remove(src)
            return new
    except Exception as e:  # noqa: BLE001 - the WAV is still there
        warn("music was not compressed: %s" % e)
    try:
        if os.path.isfile(dest) and os.path.isfile(src):
            os.remove(dest)               # a half written file must not be sent
    except OSError:
        pass
    return name


def h_voice_music(job):
    """کارگزارِ کارِ «موسیقی/صدا»: با ACE-Step موسیقی می‌سازد و مشخصات (مدت، bpm، مجوز) را برمی‌گرداند؛
    خطا ⇒ JobError.

    ورودی: job؛ خروجی: dict(primary, engine, seconds, bpm, license).
    اثر جانبی: انتظار (sleep)، نوشتن/تغییرِ فایل یا پوشه.
    خطا: JobError.
    فراخوانی می‌کند: audio_ready, _ace, _job_tick, http, compact_audio (وقتی payload.format=m4a).
    فراخوانی‌شده از: آزمون‌ها.
    """
    p = job.payload
    prompt = str(p.get("prompt") or "").strip()
    if not prompt:
        raise JobError("prompt (style of the music, in English) is empty", retryable=False)
    try:
        seconds = min(240.0, max(10.0, float(p.get("seconds") or 30)))
    except (TypeError, ValueError):
        raise JobError("seconds must be a number", retryable=False)
    out = os.path.basename(str(p.get("out") or "music.wav"))
    url = audio_ready("music", job)
    seed = p.get("seed")
    body = {"prompt": prompt, "lyrics": "[Instrumental]", "instrumental": True, "thinking": False,
            "use_cot_caption": False, "use_cot_language": False, "audio_duration": seconds,
            "inference_steps": int(p.get("steps") or 8), "batch_size": 1, "audio_format": "wav",
            "use_random_seed": seed in (None, ""), "seed": int(seed) if seed not in (None, "") else -1}
    if p.get("bpm"):
        body["bpm"] = int(p["bpm"])
    if p.get("key"):
        body["key_scale"] = str(p["key"])
    AUDIO_BUSY["music"] = AUDIO_BUSY.get("music", 0) + 1
    try:
        task = _ace(url, "POST", "/release_task", body)
        task_id = (task or {}).get("task_id") if isinstance(task, dict) else None
        if not task_id:
            raise JobError("ACE-Step did not accept the task: %s" % str(task)[:300])
        deadline = time.time() + max(600, int(job.timeout_s or 600))
        tick = _job_tick(job, 0.3)
        while time.time() < deadline:
            rows = _ace(url, "POST", "/query_result", {"task_id_list": [task_id]}) or []
            row = rows[0] if isinstance(rows, list) and rows else {}
            status = row.get("status") if isinstance(row, dict) else None
            if status == 1:
                items = row.get("result")
                items = json.loads(items) if isinstance(items, str) else (items or [])
                file_url = (items[0] or {}).get("file") if items else None
                if not file_url:
                    raise JobError("ACE-Step finished without a file: %s" % str(row)[:300])
                data = http("GET", url + file_url if file_url.startswith("/") else file_url, timeout=600)
                if not isinstance(data, (bytes, bytearray)) or len(data) < 64:
                    raise JobError("ACE-Step returned no audio file: %s" % str(data)[:300])
                with open(job.out(out), "wb") as fh:
                    fh.write(data)
                metas = (items[0] or {}).get("metas") or {}
                if str(p.get("format") or "").lower() == "m4a":
                    out = compact_audio(job, out)
                return {"primary": out, "engine": "audio:acestep", "seconds": metas.get("duration") or seconds,
                        "bpm": metas.get("bpm"), "license": "MIT"}
            if status == 2:
                raise JobError("ACE-Step failed: %s" % str(row.get("result") or row)[:400])
            tick("ACE-Step: composing %d s of music" % seconds)
            AUDIO_USE["music"] = time.time()
            time.sleep(2)
        raise JobError("ACE-Step did not finish in time")
    finally:
        AUDIO_BUSY["music"] -= 1
        AUDIO_USE["music"] = time.time()


# ───────────────────────────────────────────── models: the downloader in the background

DOWNLOADER = os.path.join(HERE, "download_models.py")

try:    # model catalog (no version gate): packages the enabled features need download by themselves - optional module
    import model_auto as MODEL_AUTO
except Exception:  # noqa: BLE001
    MODEL_AUTO = None


class DownloadManager:
    """Runs download_models.py in the background (one run at a time; more packages queue up) and tells the panel
    what is installed per package and how far a download is (logs\\download-status.json).

    Agent 2.6: it obeys the site's download window. Outside it a request WAITS (state "waiting", reported to the panel as
    caps.models.waiting) and starts by itself when the window opens; a run that is going when the window closes is stopped
    cleanly (partial files resume) and goes on by itself at the next opening - neither is a failure, nothing is retried
    after an hour. `window` of start() is the job payload's own window ("" = no limit, None = the site's global one)."""

    def __init__(self):
        """سازنده: مقداردهیِ اولیهٔ شیء"""
        self.proc = None
        self.packages = None            # None = the default set
        self.queue = []
        self.status = None
        self.status_at = 0.0
        self.lock = threading.Lock()
        self.status_file = os.path.join(LOGS, "download-status.json")
        self.last_error = ""
        self.retry_at = 0.0             # a failed default download is tried again by itself (pip source down, ...)
        self.retry_s = float(os.environ.get("NM_DOWNLOAD_RETRY_S") or 3600)
        self.run_window = None          # the window the running download was started under
        self.wait_pkgs = set()          # explicit packages waiting for the window
        self.wait_default = False       # the default set waits for the window
        self.wait_window = None
        self.wait_since = 0.0
        self.held = ""                  # 2.45: «مکثِ دانلود» ِ مالک (صفحهٔ الان / پنل): چیزی شروع نمی‌شود تا release()

    def available(self):
        """آیا اسکریپتِ دانلودگر موجود است؟

        خروجی: os.path.isfile(…).
        """
        return os.path.isfile(DOWNLOADER)

    def refresh(self, force=False):
        """Per package installed / missing (download_models.py --status: offline, a second or two)."""
        if not self.available():
            return None
        if not force and self.status is not None and time.time() - self.status_at < 120:
            return self.status
        try:
            out = subprocess.run([sys.executable, DOWNLOADER, "--status"], capture_output=True, text=True, timeout=180,
                                 cwd=HERE, env=dict(os.environ, PYTHONIOENCODING="utf-8"))
            self.status = json.loads(out.stdout.strip().splitlines()[-1]) if out.stdout.strip() else None
        except Exception as e:  # noqa: BLE001
            self.last_error = "status: %s" % e
        self.status_at = time.time()
        return self.status

    def running(self):
        """آیا دانلودگر در حالِ اجراست؟ (فرایندِ زنده)

        خروجی: bool(…) | _pid_alive(…) | bool.
        فراخوانی می‌کند: _pid_alive.
        """
        if self.proc is not None and self.proc.poll() is None:
            return True
        try:   # a Download-Models.bat the owner started by hand holds the same lock
            pid = json.load(open(os.path.join(LOGS, "download.lock"), encoding="utf-8")).get("pid")
        except (OSError, ValueError):
            return False
        return bool(pid) and _pid_alive(pid)

    def progress(self):
        """پیشرفتِ دانلود را از فایلِ وضعیت می‌خواند؛ خطا ⇒ None.

        خروجی: None | json.load(…).
        """
        try:
            return json.load(open(self.status_file, encoding="utf-8"))
        except (OSError, ValueError):
            return None

    def percent_text(self):
        """متنِ «percent»

        خروجی: مقدار | str.
        فراخوانی می‌کند: self.waiting, self.progress, self.running.
        """
        if self.waiting() and not self.running():
            return "waiting for the download window"
        pr = self.progress() or {}
        total = pr.get("bytes_total") or 0
        return "%d%%" % (100 * (pr.get("bytes_done") or 0) / total) if total else "starting"

    def downloading(self, package):
        """آیا بسته‌ای که پرسیده شده در حالِ دانلود است؟

        ورودی: package؛ خروجی: bool.
        فراخوانی می‌کند: self.running, self.progress.
        """
        if not self.running():
            return False
        pr = self.progress() or {}
        return self.packages is None or package in (pr.get("packages") or self.packages or [])

    def waiting(self):
        """آیا دانلودی در صف انتظار است؟

        خروجی: bool(…).
        """
        return bool(self.wait_pkgs or self.wait_default)

    def waiting_for(self, package):
        """Is this package part of a download that waits for the window?"""
        return self.wait_default or package in self.wait_pkgs

    def missing_default(self):
        """مقدارِ پیش‌فرضِ «missing»

        خروجی: list.
        فراخوانی می‌کند: self.refresh.
        """
        st = self.refresh() or {}
        return [p for p, row in (st.get("packages") or {}).items() if not row.get("optional") and not row.get("installed")]

    # ---- waiting for the window
    def _wait(self, packages, window, why):
        """Remember a download that has to wait (called with the lock held)."""
        if not self.waiting():
            self.wait_since = time.time()
        if packages:
            self.wait_pkgs |= set(packages)
        else:
            self.wait_default = True
        self.wait_window = window
        if window is None and download_manual():
            log("models: %s - manual downloads only: nothing starts by itself (press download in the panel)" % why)
            SITE_LOG.add("INFO", "دانلودِ خودکار خاموش است («فقط دستی»)؛ هر دانلودی را خودتان از پنل بزنید.")
            return
        secs = seconds_until_window(window=window)
        log("models: %s - waiting for the download window (%s)" % (why, window_hint(window)))
        SITE_LOG.add("INFO", "دانلودِ مدل‌ها تا ساعتِ %s منتظر می‌ماند (بازهٔ دانلود)؛ آنچه گرفته شده می‌ماند و خودکار ادامه می‌یابد." % (
            hhmm_tehran(_now() + secs).translate(_FA_DIGITS)))

    def waiting_info(self):
        """For the panel (caps.models.waiting): what waits and when the window opens (UTC ISO)."""
        if not self.waiting():
            return None
        secs = seconds_until_window(window=self.wait_window)
        return {"until": _iso_utc(_now() + secs), "packages": sorted(self.wait_pkgs), "default": self.wait_default,
                "reason": "window", "since": _iso_utc(self.wait_since) if self.wait_since else None}

    def start(self, packages=None, reason="", window=None):
        """Start (or queue) a background download. packages=None: the default set (everything not optional)."""
        with self.lock:
            if not self.available():
                return "missing downloader"
            if self.running():
                if packages:
                    self.queue = sorted(set(self.queue) | set(packages))
                return "queued"
            if self.held:                   # the owner paused downloads: remember it, start nothing
                if not self.waiting():
                    self.wait_since = time.time()
                if packages:
                    self.wait_pkgs |= set(packages)
                else:
                    self.wait_default = True
                self.wait_window = window
                return "waiting"
            if not download_allowed(window=window):
                self._wait(packages, window, reason or "download requested")
                return "waiting"
            os.makedirs(LOGS, exist_ok=True)
            cmd = [sys.executable, DOWNLOADER, "--yes", "--status-file", self.status_file]
            if packages:
                cmd += ["--only", ",".join(sorted(packages))]
            logf = open(os.path.join(LOGS, "download-models-agent.log"), "a", encoding="utf-8", errors="replace")
            flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if sys.platform.startswith("win") else 0
            try:
                self.proc = subprocess.Popen(cmd, cwd=HERE, stdout=logf, stderr=subprocess.STDOUT, creationflags=flags,
                                             env=dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUNBUFFERED="1"))
            except OSError as e:
                self.last_error = str(e)
                return "failed: %s" % e
            self.packages = list(packages) if packages else None
            self.run_window = window
            # what was waiting for this very run is no longer waiting
            if packages:
                self.wait_pkgs -= set(packages)
            else:
                self.wait_default = False
            log("models: downloading %s in the background%s (progress in the panel; log: logs\\download-models-agent.log)"
                % (", ".join(packages) if packages else "the default set", (" - " + reason) if reason else ""))
            return "started"

    def _stop_proc(self):
        """Stop the running download without hurting its partial files (they resume): the whole process tree on Windows
        (pip / git children included), a plain terminate elsewhere."""
        proc = self.proc
        if proc is None:
            return
        try:
            if sys.platform.startswith("win"):
                subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], capture_output=True, timeout=30)
            else:
                proc.terminate()
            proc.wait(timeout=20)
        except Exception:  # noqa: BLE001
            try:
                proc.kill()
            except Exception:  # noqa: BLE001
                pass

    def _pause(self):
        """The download window closed while a download was running: stop it cleanly and remember to go on."""
        with self.lock:
            if self.proc is None or self.proc.poll() is not None:
                return
            packages, window = self.packages, self.run_window
            self._stop_proc()
            self.proc = None
            self.last_error = ""
            self.retry_at = 0.0
            self._wait(packages, window, "paused - the download window closed (partial files are kept)")

    def hold(self, why="paused by the owner"):
        """مکثِ دانلودها به خواستِ مالک (agent 2.45): دانلودِ در جریان تمیز می‌ایستد (فایل‌های نیمه‌کاره می‌مانند) و چیزی شروع نمی‌شود.

        ورودی: why؛ اثر جانبی: بستنِ فرایندِ دانلود.
        """
        self.held = why or "paused by the owner"
        with self.lock:
            if self.proc is not None and self.proc.poll() is None:
                packages, window = self.packages, self.run_window
                self._stop_proc()
                self.proc = None
                if not self.waiting():
                    self.wait_since = time.time()
                if packages:
                    self.wait_pkgs |= set(packages)
                else:
                    self.wait_default = True
                self.wait_window = window
        log("models: downloads paused (%s); partial files are kept and go on after «resume»" % self.held)

    def release(self):
        """پایانِ مکثِ مالک: آنچه منتظر بود (اگر بازهٔ دانلود باز است) ادامه پیدا می‌کند."""
        if self.held:
            self.held = ""
            log("models: downloads resumed by the owner")
        self._resume()

    def _resume(self):
        """The window is open and something waits: explicit packages first, then the default set."""
        if self.held or not self.waiting() or self.running() or not download_allowed(window=self.wait_window):
            return
        window = self.wait_window
        if self.wait_pkgs:
            self.start(sorted(self.wait_pkgs), "the download window is open", window=window)
        elif self.wait_default:
            self.start(None, "the download window is open", window=window)

    def poll(self):
        """Called by the main loop: a finished run refreshes the status and starts what was queued; a run whose window
        closed is paused, and what waited for the window starts when it opens."""
        if self.proc is not None and self.proc.poll() is None:
            if self.held:
                self.hold(self.held)
            elif not download_allowed(window=self.run_window):
                self._pause()
            return
        if self.proc is not None and self.proc.poll() is not None:
            code = self.proc.returncode
            self.proc = None
            self.refresh(force=True)
            if code not in (0, 4):
                pr = self.progress() or {}
                self.last_error = "download ended with code %s: %s" % (code, "; ".join(
                    "%s: %s" % (f.get("id"), f.get("reason")) for f in (pr.get("failed") or [])[:3]))
                self.retry_at = time.time() + self.retry_s
                warn("models: %s - tried again in %d min (and on every START.bat)" % (self.last_error, self.retry_s // 60))
            else:
                self.retry_at = 0.0
                log("models: download finished")
            if self.queue:
                nxt, self.queue = self.queue, []
                self.start(nxt, "queued from the panel", window=self.run_window)
        elif self.proc is None and self.retry_at and time.time() > self.retry_at:
            self.retry_at = 0.0
            if self.missing_default() and not self.running():
                self.start(None, "retrying the download that failed earlier")
        self._resume()

    def caps(self):
        """وضعیتِ بسته‌ها و دانلودها (نصب‌شده، در انتظار، پیشرفت) را برای گزارش به سرور می‌سازد.

        خروجی: out.
        فراخوانی می‌کند: self.waiting_info, self.running, self.progress.
        """
        st = self.status or {}
        pkgs = {p: {"installed": bool(r.get("installed")), "optional": bool(r.get("optional")), "title": r.get("title", ""),
                    "missing_mb": int((r.get("bytes_missing") or 0) // 2 ** 20), "total_mb": int((r.get("bytes_total") or 0) // 2 ** 20),
                    "in_comfyui": r.get("have_in_comfyui", 0)}
                for p, r in (st.get("packages") or {}).items()}
        out = {"packages": pkgs, "running": self.running(), "error": self.last_error[:300]}
        pr = self.progress() if out["running"] else None
        if pr:
            cur = pr.get("current") or {}
            out["progress"] = {"packages": pr.get("packages"), "bytes_done": pr.get("bytes_done"),
                               "bytes_total": pr.get("bytes_total"), "items_done": pr.get("items_done"),
                               "items_total": pr.get("items_total"), "current": cur.get("id"),
                               "current_done": cur.get("done"), "current_total": cur.get("total")}
        waiting = self.waiting_info()
        if waiting and not out["running"]:
            out["waiting"] = waiting
        if isinstance(st.get("disk"), dict):
            out["disk_mb"] = {k: int(v // 2 ** 20) for k, v in st["disk"].items() if isinstance(v, (int, float))}
        if MODEL_AUTO is not None:
            auto = MODEL_AUTO.report(self)
            if auto:
                out["auto"] = auto
        return out


def _pid_alive(pid):
    """بررسیِ زنده‌بودنِ یک پردازه با شناسه.

    ورودی: pid؛ خروجی: bool | bool(…) | bool.
    اثر جانبی: نوشتن/تغییرِ فایل یا پوشه.
    """
    try:
        pid = int(pid)
    except (TypeError, ValueError):
        return False
    if sys.platform.startswith("win"):
        import ctypes

        k32 = ctypes.windll.kernel32
        handle = k32.OpenProcess(0x1000, False, pid)
        if not handle:
            return False
        code = ctypes.c_ulong()
        ok = k32.GetExitCodeProcess(handle, ctypes.byref(code))
        k32.CloseHandle(handle)
        return bool(ok) and code.value == 259
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


DOWNLOADS = DownloadManager()


# ───────────────────────────────────────────── start-up checklist (START.bat) + background repair

def _mark(ok):
    """علامت‌گذاری (متدِ «mark»)

    ورودی: ok؛ خروجی: str.
    """
    fancy = bool(os.environ.get("WT_SESSION")) or not sys.platform.startswith("win")
    if ok is True:
        return "[✓]" if fancy else "[OK]"
    if ok is False:
        return "[✗]" if fancy else "[X ]"
    return "[..]"


def nvidia_driver():
    """نسخهٔ درایورِ NVIDIA را از nvidia-smi برمی‌گرداند؛ نبود ⇒ None.

    خروجی: None | out[0].strip(…).
    اثر جانبی: نوشتن/تغییرِ فایل یا پوشه، اجرای فرایندِ خارجی.
    فراخوانی‌شده از: همین فایل: preflight.
    """
    exe = shutil.which("nvidia-smi")
    if not exe:
        return None
    try:
        out = subprocess.run([exe, "--query-gpu=driver_version", "--format=csv,noheader"], capture_output=True, text=True,
                             timeout=15).stdout.strip().splitlines()
        return out[0].strip() if out else None
    except (OSError, subprocess.SubprocessError):
        return None


def preflight(cfg, site=None, out=print):
    """Everything this node needs, checked in a few seconds; what is missing is said in one line with what happens
    next. Re-running it when all is in place changes nothing. The same rows go to the panel."""
    rows = []

    def row(key, ok, label, detail):
        """یک ردیفِ نتیجهٔ پیش‌بررسی را (کلید، وضع، برچسب، جزئیات) ثبت می‌کند.

        ورودی: key, ok, label, detail.
        فراخوانی می‌کند: _mark.
        """
        rows.append({"key": key, "ok": ok, "label": label, "detail": detail})
        try:
            out("  %s %-22s %s" % (_mark(ok), label, detail))
        except UnicodeEncodeError:
            out("  %s %-22s %s" % ("[OK]" if ok else "[X ]" if ok is False else "[..]", label, detail))

    out("%s - start-up checklist" % banner_text())
    row("python", sys.version_info >= (3, 10), "Python", sys.version.split()[0])
    row("data", os.path.isdir(DATA), "data folder", "%s (models, environments, node.json; kept across updates)" % DATA)
    git = shutil.which("git")
    row("git", True if git else None, "git", "installed" if git else "not installed (not needed: Update.bat updates the "
        "code from the site, models come as zip files)")
    if site is not None:
        try:
            r = site.post("/api/v1/compute/heartbeat/", {}, timeout=15)
            absorb_control(r)                    # the download window comes with the very first answer
            row("site", True, "site + registration", "%s, node '%s'" % (cfg["site"], (r or {}).get("name") or cfg["name"]))
        except SiteError as e:
            row("site", False, "site + registration", "%s (check the internet connection; a rejected token: delete "
                "node.json in the data folder and run START.bat again)" % str(e)[:150])
    row("ffmpeg", True if ffmpeg_ok() else None, "ffmpeg", "found" if ffmpeg_ok() else "missing - fetched in the background "
        "with the video editor")
    dn = find_dotnet()
    unbuilt = [k for k in KIT_DIRS if not editor_published(k)]
    row("dotnet", True if dn else None, ".NET 8 SDK", dn or "not installed - the editors come ready-built from the site")
    if dn and unbuilt:
        ok = nuget_reachable()
        row("nuget", ok, "NuGet", "reachable" if ok else "nuget.org not reachable - the ready-built editors come from the site")
    row("editors", True if not unbuilt else None, "photo/video/voice editors",
        "built" if not unbuilt else "%s: preparing in the background (build, or the ready build from the site)" % ", ".join(unbuilt))
    comfy = find_comfy_start()
    row("comfyui", True if comfy else False, "ComfyUI", comfy.strip('"') if comfy else
        "run_nvidia_gpu.bat not found - set NM_COMFY_BAT or services.json -> comfyui -> start")
    gpus = gpu_names()
    drv = nvidia_driver()
    drv_ok = None
    try:
        drv_ok = float((drv or "0").split(".")[0]) >= 527
    except ValueError:
        pass
    row("gpu", bool(gpus) and drv_ok is not False, "GPU", ("%s, driver %s%s" % (gpus[0], drv or "?", "" if drv_ok is not False
        else " (CUDA 12 needs 527+; update the NVIDIA driver)")) if gpus else "no NVIDIA GPU found (nvidia-smi)")
    st = DOWNLOADS.refresh(force=True) if DOWNLOADS.available() else None
    if st is None:
        row("models", None, "models", "download_models.py not found (update the folder with Update.bat)")
    else:
        pk = st.get("packages") or {}
        missing = {p: r for p, r in pk.items() if not r.get("optional") and not r.get("installed")}
        optional = [p for p, r in pk.items() if r.get("optional") and not r.get("installed")]
        if missing:
            gb = sum(r.get("bytes_missing") or 0 for r in missing.values()) / 1e9
            row("models", None, "models", "%s missing (%.1f GB) - %s%s" % (
                ", ".join(sorted(missing)), gb,
                "downloading in the background" if download_allowed() else
                ("manual downloads only (press download in the panel)" if download_manual() else
                 "waiting for the download window (%s Tehran time)" % hhmm_tehran(_now() + seconds_until_window())),
                " (already running)" if st.get("running") else ""))
        else:
            row("models", True, "models", "all present%s" % (" (optional, from the panel: %s)" % ", ".join(sorted(optional))
                                                             if optional else ""))
        free = shutil.disk_usage(DATA if os.path.isdir(DATA) else HERE).free / 1e9
        need = sum(r.get("bytes_missing") or 0 for r in missing.values()) / 1e9
        row("disk", free > need + 2, "disk", "%.0f GB free%s" % (free, (", %.0f GB needed" % need) if need else ""))
    STATE["preflight"] = [{"key": r["key"], "ok": r["ok"], "detail": r["detail"][:200]} for r in rows]
    return rows


def background_setup(sleep=None):
    """After the checklist: build or fetch what is missing, then download the default models - while jobs run.

    Agent 2.6: nobody is waiting for this, so it obeys the site's download window. It first waits for the first answer of
    the site (that is where the window comes from; after SETUP_WAIT_S the saved copy decides). Outside the window the
    default-model download is parked in DOWNLOADS (it starts by itself when the window opens) and the editors that still
    need a build / package are retried here when it opens."""
    sleep = sleep or time.sleep
    try:
        if not wait_first_control():
            warn("background setup: no answer from the site yet - using the saved download window (%s)" % (
                json.dumps(STATE.get("downloads")) if STATE.get("downloads") else "none: any time"))
        deferred = []
        for key in KIT_DIRS:
            if _editor_needs_work(key):
                try:
                    ensure_editor(key, background=True)
                except DownloadDeferred as e:
                    deferred.append(key)
                    log("%s - will be done in the window (%s)" % (e, window_hint()))
                except Exception as e:  # noqa: BLE001
                    warn("could not prepare the %s editor in the background: %s" % (key, e))
        if DOWNLOADS.available() and DOWNLOADS.missing_default() and not DOWNLOADS.running():
            DOWNLOADS.start(None, "found missing at start-up")        # outside the window it waits (see DownloadManager)
        while deferred:
            if not download_allowed():
                sleep(min(60.0, max(1.0, seconds_until_window())))
                continue
            for key in list(deferred):
                try:
                    ensure_editor(key, background=True)
                    deferred.remove(key)
                except DownloadDeferred:
                    break                                            # the window closed again meanwhile
                except Exception as e:  # noqa: BLE001
                    deferred.remove(key)
                    warn("could not prepare the %s editor in the background: %s" % (key, e))
    except Exception as e:  # noqa: BLE001
        warn("background setup: %s" % e)


# ───────────────────────────────────────────── benchmark («تست» in the panel)

class Sampler:
    """Peak VRAM, GPU use and system RAM while a test runs (nvidia-smi every half second)."""

    def __init__(self):
        """سازنده: مقداردهیِ اولیهٔ شیء"""
        self.vram, self.util, self.ram_used = [], [], []
        self.stop_flag = threading.Event()
        self.thread = None

    def _gpu(self):
        """وضعیتِ GPU (مصرف، حافظه، دما) را از nvidia-smi می‌خواند.

        خروجی: tuple(2).
        اثر جانبی: نوشتن/تغییرِ فایل یا پوشه، اجرای فرایندِ خارجی.
        فراخوانی‌شده از: متدهای همین کلاس: _loop.
        """
        exe = shutil.which("nvidia-smi")
        if not exe:
            return None, None
        try:
            line = subprocess.run([exe, "--query-gpu=memory.used,utilization.gpu", "--format=csv,noheader,nounits"],
                                  capture_output=True, text=True, timeout=10).stdout.strip().splitlines()[0]
            used, util = [float(x) for x in line.split(",")[:2]]
            return used, util
        except Exception:  # noqa: BLE001
            return None, None

    def _loop(self):
        """حلقهٔ نمونه‌برداریِ دوره‌ای از وضعیتِ ماشین تا توقف.

        فراخوانی می‌کند: self._gpu, memory_mb.
        """
        while not self.stop_flag.is_set():
            used, util = self._gpu()
            if used is not None:
                self.vram.append(used)
                self.util.append(util)
            total, free = memory_mb()
            if total:
                self.ram_used.append(total - free)
            self.stop_flag.wait(0.5)

    def start(self):
        """شروع (متدِ «start»)"""
        self.thread = threading.Thread(target=self._loop, daemon=True)
        self.thread.start()

    def stop(self):
        """توقف (متدِ «stop»)

        خروجی: dict(vram_peak_mb, gpu_util_peak, gpu_util_avg, ram_peak_used_mb).
        """
        self.stop_flag.set()
        if self.thread:
            self.thread.join(timeout=15)
        return {"vram_peak_mb": max(self.vram) if self.vram else None,
                "gpu_util_peak": max(self.util) if self.util else None,
                "gpu_util_avg": round(sum(self.util) / len(self.util), 1) if self.util else None,
                "ram_peak_used_mb": max(self.ram_used) if self.ram_used else None}


BENCH = {
    "speech": {"key": "moss", "payload": {"engine": "moss-fa", "voice": "mana", "out": "bench.wav",
                                         "text": "سلام! این یک آزمایشِ کوتاه از گفتارِ فارسی است. محصولِ تازهٔ ما امروز با ارسالِ رایگان به دستِ شما می‌رسد."}},
    "clone": {"key": "moss", "payload": {"engine": "moss-fa", "voice": "lora", "clone": True, "out": "bench.wav",
                                        "text": "این صدای ساخته‌شده از روی چند جمله است و هر متنی را با همان صدا می‌خواند."}},
    "sfx": {"key": "sfx", "payload": {"prompt": "light rain on a window, distant thunder", "seconds": 5, "out": "bench.wav"}},
    "music": {"key": "music", "payload": {"prompt": "calm acoustic guitar and soft piano, warm, instrumental", "seconds": 15,
                                          "out": "bench.wav", "seed": 42}},
}


def wav_seconds(path):
    """مدتِ فایلِ WAV را به ثانیه برمی‌گرداند.

    ورودی: path؛ خروجی: None | مقدار.
    """
    import wave

    try:
        with wave.open(path, "rb") as w:
            return w.getnframes() / float(w.getframerate())
    except Exception:  # noqa: BLE001
        return None


def h_node_bench(job):
    """«تست»: a standard short job on one voice model, measured: cold model load, generation time, real-time factor,
    peak VRAM / RAM and GPU use. The engine is stopped first (when the agent runs it and it is idle) so the load is real."""
    model = str(job.payload.get("model") or "speech")
    if model not in BENCH:
        raise JobError("unknown model '%s' (speech, clone, sfx, music)" % model, retryable=False)
    key = BENCH[model]["key"]
    if not audio_allowed(key, model):
        raise JobError(audio_disabled_message(key, model), retryable=False)
    if not audio_installed(key):
        raise JobError(audio_missing_message(key), retryable=False)
    base_used, vram_total = vram_mb()
    ram_total, _free = memory_mb()
    cold = True
    if MANAGER is not None and MANAGER.running(key):
        if key in MANAGER.procs and not AUDIO_BUSY.get(key):
            MANAGER.stop(key)
            time.sleep(2)
            base_used, vram_total = vram_mb()
        else:
            cold = False                      # started outside the agent or busy: measured warm
    sampler = Sampler()
    sampler.start()
    t0 = time.time()
    try:
        if MANAGER is not None:
            MANAGER.prepare_audio(key, STATE["auto_switch"], _job_tick(job, 0.05), purpose=model)
        audio_ready(key, job)
        load_s = time.time() - t0
        job.payload = dict(BENCH[model]["payload"])
        t1 = time.time()
        handler = {"moss": h_moss_tts, "sfx": h_voice_sfx, "music": h_voice_music}[key]
        meta = handler(job) or {}
        gen_s = time.time() - t1
    finally:
        peaks = sampler.stop()
    audio_s = wav_seconds(job.out("bench.wav")) or float(meta.get("seconds") or 0) or None
    rtf = round(gen_s / audio_s, 3) if audio_s else None
    result = {"model": model, "engine": AUDIO_ENGINES[key]["label"], "cold": cold, "load_s": round(load_s, 1),
              "gen_s": round(gen_s, 1), "audio_s": round(audio_s, 1) if audio_s else None, "rtf": rtf,
              "vram_base_mb": base_used, "vram_total_mb": vram_total, "ram_total_mb": ram_total,
              "node": CONFIG.get("name"), "gpu": ", ".join(gpu_names()) or None, "agent": VERSION, **peaks}
    with open(job.out("bench.json"), "w", encoding="utf-8") as fh:
        json.dump(result, fh, ensure_ascii=False, indent=2)
    log("bench %s: load %.1fs, generate %.1fs for %ss of audio (RTF %s), peak VRAM %s MB" % (
        model, load_s, gen_s, result["audio_s"], rtf, peaks.get("vram_peak_mb")))
    return {"primary": "bench.wav", "engine": "bench:" + key, "bench": result}


def h_node_models(job):
    """The panel's «دانلود»: run Download-Models in the background for these packages (or the default set)."""
    p = job.payload
    pkgs = [str(x) for x in (p.get("packages") or []) if str(x).strip()]
    if p.get("action") == "refresh":
        st = DOWNLOADS.refresh(force=True)
        res = {"refreshed": bool(st)}
    else:
        # the job's own window ("" = the owner said «now» / a clock time: no limit) beats the site's global one
        window = p.get("window") if isinstance(p.get("window"), str) else None
        res = {"result": DOWNLOADS.start(pkgs or None, "asked from the panel", window=window), "packages": pkgs or "default"}
    with open(job.out("models.json"), "w", encoding="utf-8") as fh:
        json.dump({**res, "status": DOWNLOADS.caps()}, fh, ensure_ascii=False, indent=2)
    return {"primary": "models.json", "engine": "node", **res}


# ───────────────────────────────────────────── code updates (update.py / Update.bat / the panel)

CODE_FILES = ("agent.py", "nm_data.py", "nm_fetch.py", "update.py", "download_models.py", ".nm-version.json", "gpu.py", "ollama_jobs.py",
              "outbox.py", "packing.py", "bootstrap.py", "autostart.py", "selftest_jobs.py", "asr_jobs.py", "abagram_jobs.py", "instance_lock.py", "gpu_turn.py", "model_auto.py", "up3d_jobs.py", "instai_jobs.py", "motionlib_jobs.py",
              "now_page.py", "now_info.py", "now_page.html")     # 2.45: «الان چه کاری انجام می‌شود» (node_helper.py restarts itself)
CODE_FILES += ("asr_worker.py", "asr_pieces.py")  # 2.63: شنیدنِ تکه‌به‌تکه
CODE_FILES += ("sound_fill.py",)                   # 2.66: افکتِ صدا سنجیده می‌شود
CODE_FILES += ("node_ready.py", "ollama_guard.py")              # 2.46: سخت‌سازیِ تولید (فایل‌های تازهٔ گره هم با به‌روزرسانیِ خودکار می‌روند)


def code_stamp():
    """Size + time of the code files: when Update.bat (or git pull) changes them, the node restarts on the new code."""
    out = []
    for name in CODE_FILES:
        try:
            st = os.stat(os.path.join(HERE, name))
            out.append((name, st.st_size, int(st.st_mtime)))
        except OSError:
            out.append((name, None, None))
    return tuple(out)


#: The stamp of the code files AS THEY WERE WHEN THIS PROCESS LOADED THEM. It must be taken before anything can wait: a second START.bat
#: window waits as a standby in take_instance_lock() with the old code already in memory, and when the first agent stops for an update the
#: standby wins the lock while the files on disk are new. With a baseline taken after the wait it would run the OLD code, think it is
#: current, and the site would think so too (heartbeat code.id comes from the new .nm-version.json) - found by the 11/13 review.
STARTUP_STAMP = code_stamp()


def code_changed_since_start():
    """The files of this folder are not the ones this process loaded: restart on them (when the running jobs end)."""
    return code_stamp() != STARTUP_STAMP


def _updater():
    """ماژولِ به‌روزرسانیِ عامل را (با import تنبل) برمی‌گرداند.

    خروجی: importlib.reload(…).
    فراخوانی‌شده از: همین فایل: h_node_update, _confirm_update, main.
    """
    import importlib
    import update as upd                                 # update.py next to this file
    return importlib.reload(upd)


def h_node_update(job):
    """The panel's «به‌روزرسانی»: update this folder's code from the site; the node restarts on it when idle."""
    lines = []
    try:
        rc = _updater().run(auto=False, check_only=bool(job.payload.get("check")), out=lines.append)
    except Exception as e:  # noqa: BLE001
        raise JobError("update failed: %s" % e, retryable=False)
    for ln in lines:
        log("update: %s" % ln)
    with open(job.out("update.json"), "w", encoding="utf-8") as fh:
        json.dump({"rc": rc, "lines": lines, "from": VERSION}, fh, ensure_ascii=False, indent=2)
    if rc != 0:
        raise JobError("update failed: %s" % (lines[-1] if lines else "?"), retryable=False)
    return {"primary": "update.json", "engine": "node", "lines": lines[-5:], "from": VERSION}


# ───────────────────────────────────────────── handlers

def h_echo(job):
    """کارِ «echo»: پس از sleep ثانیه خوابیدن payload را برمی‌گرداند (آزمونِ لوله).

    ورودی: job؛ خروجی: dict(primary).
    اثر جانبی: انتظار (sleep)، نوشتن/تغییرِ فایل یا پوشه.
    """
    time.sleep(min(30, float(job.payload.get("sleep", 1) or 0)))
    with open(job.out("echo.json"), "w", encoding="utf-8") as fh:
        json.dump({"node": CONFIG["name"], "payload": job.payload, "inputs": sorted(os.listdir(job.inputs))}, fh,
                  ensure_ascii=False, indent=2)
    return {"primary": "echo.json"}


def h_comfy_graph(job):
    """کارِ «comfy.graph»: گرافِ ComfyUI را اجرا و خروجی‌ها را برمی‌گرداند.

    ورودی: job؛ خروجی: dict(primary, engine).
    خطا: RuntimeError.
    فراخوانی می‌کند: comfy_run, comfy_upload.
    فراخوانی‌شده از: آزمون‌ها.
    """
    graph = job.payload.get("graph")
    if not isinstance(graph, dict):
        raise RuntimeError("payload.graph is missing")
    for name in job.payload.get("uploads") or sorted(os.listdir(job.inputs)):
        comfy_upload(name, job.input_bytes(name))
    job.progress(0.03, "inputs uploaded to ComfyUI")
    _saved, primary = comfy_run(graph, job)
    note = getattr(job, "speed_note", "")
    return {"primary": primary, "engine": "comfyui", **({"speed": note} if note else {})}


def h_comfy_profile(job):
    """کارِ ComfyUI با یک پروفایلِ از پیش‌تعریف‌شده: ورودی‌ها را آپلود می‌کند، گردش‌کار را اجرا و خروجی
    را برمی‌گرداند.

    ورودی: job؛ خروجی: dict(primary, engine, profile).
    خطا: RuntimeError.
    فراخوانی می‌کند: load_profiles, apply_profile, comfy_run, comfy_upload.
    """
    p = job.payload
    pid = p.get("profile") or p.get("profile_id") or ""
    profiles = load_profiles()
    profile = next((x for x in profiles if x["id"] == pid), None)
    if not profile:
        kind = p.get("kind", "image")
        profile = next((x for x in profiles if x["kind"] == kind), None)
    if not profile:
        raise RuntimeError("profile '%s' not found in %s" % (pid, os.path.join(BRIDGE_DIR, "profiles.json")))
    prompt = str(p.get("prompt", "")).strip()
    if not prompt:
        raise RuntimeError("prompt is empty")
    image_name = None
    img = p.get("image") or (p.get("files") or {}).get("image")
    if profile["kind"] in ("edit", "video") and not (img and job.input_path(img)):
        raise RuntimeError("image editing and video need a reference image")
    if img and job.input_path(img):
        image_name = comfy_upload("nm_%s_%s" % (job.uid[:8], os.path.basename(img)), job.input_bytes(img))
    graph = apply_profile(profile, prompt, p.get("negative_prompt"), image_name, dict(p.get("controls") or {}))
    job.progress(0.03, "profile %s" % profile["id"])
    _saved, primary = comfy_run(graph, job)
    return {"primary": primary, "engine": "comfyui", "profile": profile["id"]}


def _relay(job, service, method, path, body=None, files=None, headers=None, out_name=None, timeout=1800,
           resp_headers=None):
    """Request to a local service; JSON answer -> .json output file, binary answer -> file named out_name.
    resp_headers (a dict) receives the response headers."""
    url = service_url(service) + path
    data = body
    h = dict(headers or {})
    if files:
        fs = {field: (os.path.basename(name), job.input_bytes(name)) for field, name in files.items()}
        fields = {k: (json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else str(v)) for k, v in (body or {}).items()}
        data, ctype = multipart(fields, fs)
        h["Content-Type"] = ctype
    try:
        payload, rh = http(method, url, data, h, timeout=timeout, raw=True)
        if resp_headers is not None:
            resp_headers.update(rh or {})
    except urllib.error.HTTPError as e:
        raise RuntimeError("%s -> HTTP %s %s" % (path, e.code, e.read()[:400].decode("utf-8", "replace")))
    except (urllib.error.URLError, OSError) as e:
        raise service_error("%s service" % service, service_url(service), e, timeout, error_cls=RuntimeError)
    ctype = (rh.get("Content-Type") or "").lower()
    if "json" in ctype:
        obj = json.loads(payload.decode("utf-8")) if payload else {}
        name = out_name or "result.json"
        with open(job.out(name), "w", encoding="utf-8") as fh:
            json.dump(obj, fh, ensure_ascii=False, indent=2)
        return obj, name
    ext = mimetypes.guess_extension(ctype.split(";")[0].strip()) or ".bin"
    ext = {".jpe": ".jpg", ".x-wav": ".wav"}.get(ext, ext)
    name = out_name or ("result" + ext)
    with open(job.out(name), "wb") as fh:
        fh.write(payload)
    return None, name


def photo_ai_env(env):
    """Environment for the photo editor's «smart edit» (POST /api/docs/{id}/ai-edit = an OpenAI-compatible vision model).
    Default: this node's own Ollama (no key, no internet) with the vision models it has. NM_PHOTO_AI=off keeps the kit's
    appsettings.json; Photo__Ai__BaseUrl already in the environment wins. Without a vision model the kit falls back to
    its free automatic edit and says so (usedAi=false)."""
    if str(env.get("NM_PHOTO_AI", "")).strip().lower() in ("0", "off", "false", "no") or env.get("Photo__Ai__BaseUrl"):
        return {}
    preferred = str((STATE.get("ai") or {}).get("vision_model") or "").strip()
    models = (env.get("NM_PHOTO_AI_MODELS") or "").strip() or ",".join(prefer_vision(ollama_vision_models(), preferred)) or \
        "qwen3-vl:30b,qwen2.5vl:7b,llava:7b"
    return {"Photo__Ai__BaseUrl": service_url("ollama") + "/v1", "Photo__Ai__Models": models,
            "Photo__Ai__TimeoutSeconds": str(env.get("NM_PHOTO_AI_TIMEOUT") or 900)}


VISION_HINTS = ("-vl", "vl:", "vl-", "vision", "llava", "minicpm-v", "moondream", "gemma3", "llama4", "mistral-small3")


def prefer_vision(names, preferred=""):
    """The kit tries the models in order and the first one that answers wins, so order matters: the vision model chosen
    on the site (Tools > AI priority > local vision model) first, then qwen3-vl, then the rest in Ollama's own order."""
    def rank(n):
        """رتبه‌بندی (متدِ «rank»)

        ورودی: n؛ خروجی: int.
        """
        if preferred and n == preferred:
            return 0
        return 1 if n.lower().startswith("qwen3-vl") else 2
    return sorted(names, key=rank)


def ollama_vision_models():
    """Ollama models on this node that can see images (by their names)."""
    try:
        tags = http("GET", service_url("ollama") + "/api/tags", timeout=5)
    except Exception:  # noqa: BLE001 - Ollama is not running: the kit falls back to its free automatic edit
        return []
    names = [str(m.get("name") or "") for m in (tags or {}).get("models") or [] if isinstance(m, dict)]
    return [n for n in names if any(h in n.lower() for h in VISION_HINTS)]


def _header(rh, name):
    """تابعِ «header»

    ورودی: rh, name؛ خروجی: None | v.
    """
    for k, v in (rh or {}).items():
        if k.lower() == name.lower():
            return v
    return None


PHOTO_EXT = {"image/png": ".png", "image/webp": ".webp", "image/jpeg": ".jpg"}


def _photo_sidecar(job, info):
    """photo-edit.json next to the photo: the recipe the kit really used (auto / smart edit), notes, whether AI ran."""
    with open(job.out("photo-edit.json"), "w", encoding="utf-8") as fh:
        json.dump(info, fh, ensure_ascii=False, indent=2)


def h_photo_edit(job):
    """photo.edit: one photo + the kit's recipe (sliders, preset, curve, crop, spots, background, output) -> edited photo.
    auto: the kit's free automatic edit under the recipe. goal: «smart edit» - the vision model behind the kit's
    /api/docs/{id}/ai-edit sets the sliders; the site's frame/background/crop/spots stay as asked."""
    p = job.payload
    img = p.get("image") or (p.get("files") or {}).get("image")
    if not img or not job.input_path(img):
        raise RuntimeError("input image (image) is required")
    recipe = p.get("recipe") or {}
    stem = os.path.splitext(os.path.basename(img))[0]
    goal = str(p.get("goal") or "").strip()
    if goal:
        return _photo_smart_edit(job, img, recipe, goal, stem)
    fields = {}
    if recipe:
        fields["recipe"] = recipe
    q = "?auto=1" if p.get("auto") else ""
    fmt = (recipe.get("output") or {}).get("format") or "jpeg"
    ext = {"jpeg": ".jpg", "jpg": ".jpg", "png": ".png", "webp": ".webp"}.get(str(fmt).lower(), ".jpg")
    rh = {}
    _obj, name = _relay(job, "photo", "POST", "/api/edit" + q, fields, {"file": img}, out_name=stem + "-edited" + ext,
                        resp_headers=rh)
    real = PHOTO_EXT.get((_header(rh, "Content-Type") or "").split(";")[0].strip().lower())
    if real and not name.endswith(real):   # a transparent photo asked as JPEG comes back as PNG
        fixed = stem + "-edited" + real
        os.replace(job.out(name), job.out(fixed))
        name = fixed
    info = {"auto": bool(p.get("auto"))}
    used = _header(rh, "X-Recipe")
    if used:
        try:
            info["recipe"] = json.loads(urllib.parse.unquote(used))
        except ValueError:
            pass
    _photo_sidecar(job, info)
    return {"primary": name, "engine": "photo"}


def _photo_smart_edit(job, img, recipe, goal, stem):
    """ویرایشِ هوشمندِ عکس: با هوش مصنوعیِ محلی دستورِ ویرایش را می‌سازد و روی عکس اعمال می‌کند.

    ورودی: job, img, recipe, goal, stem؛ خروجی: dict(primary, engine, smart) | http(…).
    اثر جانبی: درخواستِ شبکه (HTTP)، نوشتن/تغییرِ فایل یا پوشه.
    خطا: RuntimeError، service_error.
    فراخوانی می‌کند: service_url, multipart, _photo_sidecar, http, service_error, _header.
    فراخوانی‌شده از: همین فایل: h_photo_edit؛ آزمون‌ها.
    """
    base = service_url("photo")

    def call(method, path, data=None, headers=None, timeout=1800):
        """فراخوانی (متدِ «call»)

        ورودی: method, path, data=None, headers=None, timeout=1800؛ خروجی: http(…).
        خطا: RuntimeError، service_error.
        فراخوانی می‌کند: http, service_error.
        """
        try:
            return http(method, base + path, data, headers, timeout=timeout, raw=True)
        except urllib.error.HTTPError as e:
            raise RuntimeError("%s -> HTTP %s %s" % (path, e.code, e.read()[:400].decode("utf-8", "replace")))
        except (urllib.error.URLError, OSError) as e:
            raise service_error("photo service", base, e, timeout, error_cls=RuntimeError)

    body, ctype = multipart({}, {"file": (os.path.basename(img), job.input_bytes(img))})
    raw, _h = call("POST", "/api/docs?name=" + urllib.parse.quote("nm-" + job.uid[:8]), body,
                   {"Content-Type": ctype}, timeout=300)
    doc_id = (json.loads(raw.decode("utf-8") or "{}") or {}).get("id")
    if not doc_id:
        raise RuntimeError("the photo service did not return a document id")
    try:
        job.progress(0.15, "smart edit: the vision model looks at the photo")
        raw, _h = call("POST", "/api/docs/%s/ai-edit" % doc_id, {"goal": goal, "recipe": recipe})
        res = json.loads(raw.decode("utf-8") or "{}") or {}
        final = dict(res.get("recipe") or {})
        for key in ("output", "background", "crop", "spots"):   # the frame and the background are the site's choice
            if recipe.get(key) is not None:
                final[key] = recipe[key]
            else:
                final.pop(key, None)
        job.progress(0.7, "smart edit: rendering the full-size photo")
        data, rh = call("POST", "/api/docs/%s/export" % doc_id, final)
        ext = PHOTO_EXT.get((_header(rh, "Content-Type") or "").split(";")[0].strip().lower(), ".jpg")
        name = stem + "-edited" + ext
        with open(job.out(name), "wb") as fh:
            fh.write(data)
        _photo_sidecar(job, {"goal": goal, "recipe": final, "notes": res.get("notes"), "usedAi": res.get("usedAi"),
                             "error": res.get("error"), "steps": res.get("steps")})
    finally:
        try:
            http("DELETE", base + "/api/docs/%s" % doc_id, timeout=30)
        except Exception:  # noqa: BLE001 - a leftover document only costs disk on the node
            pass
    return {"primary": name, "engine": "photo", "smart": True}


def h_photo_analyze(job):
    """تحلیلِ «h photo»

    ورودی: job؛ خروجی: dict(primary, engine).
    خطا: RuntimeError.
    فراخوانی می‌کند: _relay.
    فراخوانی‌شده از: آزمون‌ها.
    """
    img = job.payload.get("image") or (job.payload.get("files") or {}).get("image")
    if not img:
        raise RuntimeError("input image (image) is required")
    _obj, name = _relay(job, "photo", "POST", "/api/analyze", {}, {"file": img}, out_name="analyze.json")
    return {"primary": name, "engine": "photo"}


def _video_http(base, method, path, body=None, headers=None, timeout=60, raw=False):
    """One request to the node's video-editor service: a read timeout is «is running but did not answer», only a refused / unreachable
    connection is «not reachable» (the same words as every other local service)."""
    try:
        return http(method, base + path, body, headers, timeout=timeout, raw=raw)
    except urllib.error.HTTPError:
        raise
    except (urllib.error.URLError, OSError) as e:
        raise service_error("video editor service", base, e, timeout, error_cls=RuntimeError)


def h_video_edit(job):
    """کارگزارِ «ویرایشِ ویدئو»: با FFmpeg و ابزارها تایم‌لاین را رندر می‌کند؛ لغو ⇒ Cancelled.

    ورودی: job؛ خروجی: dict(primary, engine).
    اثر جانبی: انتظار (sleep)، درخواستِ شبکه (HTTP)، نوشتن/تغییرِ فایل یا پوشه.
    خطا: RuntimeError، Cancelled.
    فراخوانی می‌کند: service_url, multipart, _video_http, http.
    فراخوانی‌شده از: آزمون‌ها.
    """
    p = job.payload
    vid = p.get("video") or (p.get("files") or {}).get("video")
    if not vid or not job.input_path(vid):
        raise RuntimeError("input video (video) is required")
    base = service_url("video")
    body, ctype = multipart({}, {"file": (os.path.basename(vid), job.input_bytes(vid))})
    created = _video_http(base, "POST", "/api/videos?" + urllib.parse.urlencode({"name": os.path.basename(vid)}), body,
                          {"Content-Type": ctype}, timeout=600)
    vid_id = created.get("id") if isinstance(created, dict) else None
    if not vid_id:
        raise RuntimeError("video editor did not accept the file: %s" % str(created)[:300])
    job.progress(0.1, "file handed to the video editor")
    if p.get("auto"):
        auto = _video_http(base, "POST", "/api/videos/%s/auto" % vid_id, {}, timeout=600)
        recipe = (auto or {}).get("recipe") if isinstance(auto, dict) else None
    else:
        recipe = p.get("recipe")
    exp = _video_http(base, "POST", "/api/videos/%s/export" % vid_id,
                      json.dumps(recipe or {}, ensure_ascii=False).encode("utf-8"), {"Content-Type": "application/json"}, timeout=120)
    job_id = ((exp or {}).get("id") or (exp or {}).get("jobId")) if isinstance(exp, dict) else None
    if not job_id:
        raise RuntimeError("export did not start: %s" % str(exp)[:300])
    deadline = time.time() + job.timeout_s
    while time.time() < deadline:
        if job.cancelled:
            try:
                http("DELETE", base + "/api/jobs/%s" % job_id, timeout=10)
            except Exception:  # noqa: BLE001
                pass
            raise Cancelled()
        j = _video_http(base, "GET", "/api/jobs/%s" % job_id, timeout=30)
        state = (j or {}).get("state") if isinstance(j, dict) else None
        if state == "done":
            data, _rh = _video_http(base, "GET", "/api/jobs/%s/file" % job_id, timeout=1800, raw=True)
            fname = j.get("fileName") or j.get("file_name") or "output.mp4"
            with open(job.out(fname), "wb") as fh:
                fh.write(data)
            with open(job.out("recipe.json"), "w", encoding="utf-8") as fh:
                json.dump(recipe or {}, fh, ensure_ascii=False, indent=2)
            return {"primary": os.path.basename(fname), "engine": "video"}
        if state in ("failed", "error", "cancelled"):
            raise RuntimeError("video editor: %s" % (j.get("error") or state))
        prog = j.get("progress") if isinstance(j, dict) else None
        try:
            job.progress(0.1 + 0.85 * float(prog or 0), "video export")
        except (TypeError, ValueError):
            job.progress(0.5, "video export")
        time.sleep(3)
    raise RuntimeError("video editor did not finish in time")


def h_voice_tts(job):
    """کارگزارِ «تبدیل متن به گفتار»: موتورِ مناسب (MOSS/طبیعی/رله) را انتخاب و صدا تولید می‌کند.

    ورودی: job؛ خروجی: dict(primary, engine) | _natural_tts(…) | h_moss_tts(…).
    خطا: JobError.
    فراخوانی می‌کند: _relay, h_moss_tts, _natural_tts, warn.
    فراخوانی‌شده از: آزمون‌ها.
    """
    p = job.payload
    if str(p.get("engine") or "").lower() in MOSS_ENGINES:
        return h_moss_tts(job)              # never falls back to Piper: the site chose MOSS on purpose
    text = str(p.get("text", "")).strip()
    if not text:
        raise JobError("text is empty", retryable=False)
    out = os.path.basename(str(p.get("out") or "speech.wav"))
    engine = str(p.get("engine") or "").lower()
    voice = str(p.get("voice") or "")
    # natural voices / cloning (/api/voice/tts) need the kit's Python voice service; Piper (/api/tts) is always there.
    # A cloned (or strict) request never falls back: a shop that chose its own voice must not get somebody else's.
    strict = bool(p.get("clone") or p.get("strict"))
    natural = strict or (engine and engine != "piper") or bool(voice and not voice.startswith(("fa_IR-", "piper:")))
    if natural:
        if strict:
            return _natural_tts(job, p, text, out)
        try:
            return _natural_tts(job, p, text, out, setup=False)
        except JobError as e:
            warn("natural voice '%s' unavailable (%s) - using Piper (send strict=true to fail instead)"
                 % (voice or engine, str(e)[:160]))
    piper = {"text": text}
    if p.get("speed") not in (None, ""):
        piper["speed"] = str(p["speed"])
    if voice.startswith("piper:"):
        voice = voice[len("piper:"):]
    if voice.startswith("fa_IR-"):
        piper["voice"] = voice
    _obj, name = _relay(job, "voice", "POST", "/api/tts", piper, out_name=out, timeout=600)
    return {"primary": name, "engine": "voice:piper"}


def h_voice_asr(job):
    """کارِ «voice.asr»: صدا را به متن تبدیل می‌کند.

    ورودی: job؛ خروجی: dict(primary, engine).
    اثر جانبی: درخواستِ شبکه (HTTP).
    خطا: RuntimeError.
    فراخوانی می‌کند: _relay.
    """
    p = job.payload
    aud = p.get("audio") or (p.get("files") or {}).get("audio")
    if not aud or not job.input_path(aud):
        raise RuntimeError("audio file (audio) is required")
    q = {}
    for k in ("phrases", "strict"):
        if p.get(k):
            q[k] = "|".join(p[k]) if isinstance(p[k], list) else str(p[k])
    ensure_vosk_native(_job_tick(job, 0.05))
    path = "/api/asr" + ("?" + urllib.parse.urlencode(q) if q else "")
    _obj, name = _relay(job, "voice", "POST", path, {}, {"file": aud}, out_name="asr.json", timeout=600)
    return {"primary": name, "engine": "voice"}


# ───────────────────────────────────────────── the panel's commands (agent 2.10)
#: Processing servers > «دستورها» in the panel: they come with the heartbeat / claim answer, are acknowledged at once
#: and answered when done. update / restart end this process; START.bat starts it again (on the new code).
COMMANDS = ("status", "update", "restart", "build", "logs", "bootstrap")
CMD = {"seen": set(), "restart": None}


def _last_command_path():
    """مسیرِ «last command»

    خروجی: os.path.join(…).
    فراخوانی‌شده از: همین فایل: run_command.
    """
    return os.path.join(DATA, "last-command.txt")


def command_report(site, cid, state, ok=None, output=""):
    """گزارشِ «command»

    ورودی: site, cid, state, ok=None, output=''.
    فراخوانی می‌کند: warn.
    """
    try:
        site.post("/api/v1/compute/commands/%s/" % cid, {"state": state, "ok": ok, "output": str(output or "")[-30000:]},
                  timeout=30)
    except Exception as e:  # noqa: BLE001 - the site may be briefly unreachable; the panel then says «no answer»
        warn("panel command %s: could not report to the site: %s" % (cid, e))


def cmd_status():
    """وضعیتِ «cmd»

    خروجی: tuple(2).
    اثر جانبی: اجرای فرایندِ خارجی، نوشتن/تغییرِ فایل یا پوشه.
    فراخوانی می‌کند: listening, service_url.
    """
    lines = ["agent v%s on %s (%s)" % (VERSION, socket.gethostname(), platform.platform()),
             "code folder: %s" % HERE, "data folder: %s" % DATA,
             "services: " + ", ".join("%s %s" % (k, "up" if listening(service_url(k), 0.5) else "-") for k in SERVICES),
             "panel wants: %s (auto-switch %s)" % (json.dumps(STATE.get("desired") or {}),
                                                   "on" if STATE.get("auto_switch") else "off")]
    try:
        out = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.used,memory.total,utilization.gpu,temperature.gpu",
                              "--format=csv,noheader"], capture_output=True, text=True, timeout=20).stdout.strip()
        lines.append("gpu: %s" % (out.replace("\n", " | ") or "-"))
    except Exception:  # noqa: BLE001
        lines.append("gpu: nvidia-smi not available")
    try:
        lines.append("disk free (data drive): %.1f GB" % (shutil.disk_usage(DATA).free / 1e9))
    except OSError:
        pass
    return True, "\n".join(lines)


def cmd_logs(n=60):
    """n خطِ آخرِ لاگِ عامل را برمی‌گرداند.

    ورودی: n=60؛ خروجی: tuple(2).
    فراخوانی می‌کند: tail_lines.
    فراخوانی‌شده از: آزمون‌ها.
    """
    out = []
    names = ["agent.log"] + sorted(f for f in (os.listdir(LOGS) if os.path.isdir(LOGS) else [])
                                   if f.startswith("service-") and f.endswith(".log") and not f.endswith(".prev.log"))
    for name in names:
        lines = tail_lines(os.path.join(LOGS, name), n if name == "agent.log" else 25)
        if lines:
            out.append("===== %s =====" % name)
            out.extend(lines)
    return True, "\n".join(out) or "(no logs yet)"


def cmd_build():
    """ساختنِ «cmd»

    خروجی: tuple(2).
    اثر جانبی: اجرای فرایندِ خارجی.
    """
    if not sys.platform.startswith("win"):
        return False, "Build-Editors.bat runs on Windows only"
    p = subprocess.run(["cmd.exe", "/d", "/c", os.path.join(HERE, "Build-Editors.bat")], cwd=HERE, stdin=subprocess.DEVNULL,
                       capture_output=True, timeout=3600)
    out = (p.stdout + p.stderr).decode("utf-8", "replace").strip()
    return p.returncode == 0, out[-20000:] or "(no output)"


def cmd_bootstrap():
    """The panel's retry button of the install list: failed / waiting steps get a fresh try now."""
    if BOOTSTRAP is None:
        return False, "the install engine (bootstrap.py) is not running on this node"
    n = BOOTSTRAP.retry()
    st = BOOTSTRAP.status()
    lines = ["retry asked for %d step(s)" % n, "features: %s" % json.dumps(st.get("summary") or {})]
    for name, f in (st.get("features") or {}).items():
        lines.append("  %-14s %s" % (name, f.get("state")))
        for it in f.get("items") or []:
            if it.get("state") in ("failed", "installing"):
                lines.append("      %s: %s %s" % (it["id"], it["state"], it.get("error") or it.get("detail") or ""))
    return True, "\n".join(lines)


def run_update_now():
    """The panel's «update»: what Update.bat does (update.py --auto, in place); the agent restarts right after.

    NM_UPDATE_ASKED=1 ⇒ update.py asks a slow or broken line six times and says «failed» when it failed. Until 2.63 one lost
    packet was reported as «done», the site saw the old version and gave this PC no work for twenty minutes (1405/10/09)."""
    try:
        p = subprocess.run([sys.executable, os.path.join(HERE, "update.py"), "--auto"], cwd=HERE, stdin=subprocess.DEVNULL,
                           capture_output=True, timeout=1800, env=dict(os.environ, NM_UPDATE_ASKED="1"))
    except Exception as e:  # noqa: BLE001
        return False, "update.py: %s" % e
    out = (p.stdout + p.stderr).decode("utf-8", "replace").strip()
    return p.returncode == 0, out[-12000:] or "(no output)"


def run_command(site, cmd):
    """One panel command (from the heartbeat / claim answer): acknowledged at once, never run twice."""
    if not isinstance(cmd, dict):
        return
    cid, action = str(cmd.get("id") or ""), str(cmd.get("action") or "")
    if not cid or cid in CMD["seen"]:
        return
    CMD["seen"].add(cid)
    try:
        with open(_last_command_path(), encoding="utf-8") as fh:
            if fh.read().strip() == cid:          # done just before a restart
                command_report(site, cid, "done", True, "(done before the agent restarted)")
                return
    except OSError:
        pass
    try:
        with open(_last_command_path(), "w", encoding="utf-8") as fh:
            fh.write(cid)
    except OSError:
        pass
    log("panel command: %s" % action)
    command_report(site, cid, "running")
    if action in ("update", "restart"):
        CMD["restart"] = {"id": cid, "action": action}       # the main loop does it: it has to end this process
        return
    fn = {"status": cmd_status, "logs": cmd_logs, "build": cmd_build, "bootstrap": cmd_bootstrap}.get(action)

    def work():
        """فرمانِ دریافتی را در رشتهٔ جدا اجرا می‌کند و نتیجه را گزارش می‌دهد.

        فراخوانی می‌کند: command_report.
        """
        try:
            ok, out = fn() if fn else (False, "unknown command '%s'" % action)
        except Exception as e:  # noqa: BLE001
            ok, out = False, "%s: %s" % (type(e).__name__, e)
        command_report(site, cid, "done", ok, out)

    threading.Thread(target=work, daemon=True, name="command-%s" % action).start()


def h_ollama(job):
    """کارِ ollama.chat/generate (غیرجریانی) از راهِ رلهٔ HTTP.

    ورودی: job؛ خروجی: dict(primary, engine).
    فراخوانی می‌کند: _relay.
    فراخوانی‌شده از: همین فایل: h_ollama_stream.
    """
    import base64

    p = dict(job.payload)
    p.pop("model_alternatives", None)          # 2.46: only the streamed path (ollama_jobs.choose_model) substitutes
    path = p.pop("path", None) or ("/api/chat" if "messages" in p else "/api/generate")
    p.setdefault("stream", False)

    def fix_images(obj):  # images may be input file names -> base64
        """نامِ فایل‌های تصویر در ورودیِ Ollama را به base64 تبدیل می‌کند (بازگشتی).

        ورودی: obj.
        """
        if isinstance(obj, dict):
            if isinstance(obj.get("images"), list):
                obj["images"] = [base64.b64encode(job.input_bytes(x)).decode() if job.input_path(x) else x for x in obj["images"]]
            for v in obj.values():
                fix_images(v)
        elif isinstance(obj, list):
            for v in obj:
                fix_images(v)

    fix_images(p)
    _obj, name = _relay(job, "ollama", "POST", path, p, out_name="ollama.json", timeout=job.timeout_s)
    return {"primary": name, "engine": "ollama"}


# ───────────────────────────────────────────── Ollama model downloads (ollama.pull)

#: kinds that run in the background: a long download must not take the node's only job slot (chat / render keep working)
BACKGROUND_KINDS = ("ollama.pull",)
PULL_LOCK = threading.Lock()                    # one download at a time: two would only share the same line
_PULL_CHARS = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789._-/:")


def valid_pull_tag(tag):
    """name[:tag] of an Ollama model, nothing else (no spaces, no '..', no leading '-', at most one namespace)."""
    if not tag or not isinstance(tag, str) or len(tag) > 140 or any(c not in _PULL_CHARS for c in tag):
        return False
    if tag.count(":") != 1 or ".." in tag or "//" in tag or tag[0] in "-./:" or tag[-1] in "-./:":
        return False
    name, _, ver = tag.partition(":")
    return bool(name) and bool(ver) and name.count("/") <= 1 and ver[0] not in "-."


def ollama_models_dir():
    """پوشهٔ مدل‌های Ollama را از محیط (OLLAMA_MODELS) برمی‌گرداند.

    خروجی: …(…) | os.path.join(…).
    فراخوانی‌شده از: همین فایل: ollama_models_on_disk.
    """
    return (os.environ.get("OLLAMA_MODELS") or "").strip() or os.path.join(os.path.expanduser("~"), ".ollama", "models")


def ollama_models_on_disk(root=None):
    """Names of the models installed in Ollama's folder, read from its manifests (models/manifests/<host>/<namespace>/
    <model>/<tag>) — works while the server is stopped. «registry.ollama.ai/library/qwen3/14b» is «qwen3:14b»."""
    base = os.path.join(root or ollama_models_dir(), "manifests")
    names = []
    try:
        for host in sorted(os.listdir(base)):
            hdir = os.path.join(base, host)
            for ns in sorted(os.listdir(hdir)) if os.path.isdir(hdir) else []:
                ndir = os.path.join(hdir, ns)
                for model in sorted(os.listdir(ndir)) if os.path.isdir(ndir) else []:
                    mdir = os.path.join(ndir, model)
                    for tag in sorted(os.listdir(mdir)) if os.path.isdir(mdir) else []:
                        if os.path.isfile(os.path.join(mdir, tag)):
                            name = model if ns == "library" else "%s/%s" % (ns, model)
                            if host != "registry.ollama.ai":
                                name = "%s/%s" % (host, name)
                            names.append("%s:%s" % (name, tag))
    except OSError:
        return []
    return names


def ollama_model_names():
    """Installed Ollama models: the server's own list when it runs, else the disk."""
    try:
        tags = http("GET", service_url("ollama") + "/api/tags", timeout=10)
        names = [m.get("name") for m in tags.get("models", []) if m.get("name")]
        if names:
            return names
    except Exception:  # noqa: BLE001
        pass
    return ollama_models_on_disk()


class PullBroken(Exception):
    """One /api/pull stream broke (network, stall, server restart): ask again — Ollama continues from the partial files."""


def pull_error(text):
    """A fatal reason for this error line / HTTP body ('CODE: english | فارسی'), or None when it may pass by retrying."""
    low = (text or "").lower()
    if "no space left" in low or "not enough space" in low or "disk full" in low or "insufficient disk" in low:
        return ("DISK_FULL: the disk of this computer is full (%s) | دیسکِ این کامپیوتر پر شده است؛ جا باز کنید و دوباره دانلود را بزنید "
                "(آنچه گرفته شده می‌ماند)" % (text or "")[:120])
    if ("file does not exist" in low or "manifest unknown" in low or "not found" in low or "invalid model name" in low
            or "unauthorized" in low or "pull model manifest: 4" in low):
        return ("NOT_FOUND: Ollama's registry has no such model (%s) | این مدل در Ollama پیدا نشد؛ نامِ مدل را بررسی کنید" % (text or "")[:120])
    return None


def pull_allowed(site, tag):
    """The site's allow-list decides — asked on every job, fail closed (an unreachable site pulls nothing)."""
    try:
        reply = site.get_json("/api/v1/compute/ollama/pullable/", timeout=30)
    except Exception as e:  # noqa: BLE001
        raise JobError("NOT_ALLOWED: could not read the site's list of allowed models (%s) | فهرستِ مدل‌های مجاز از سایت خوانده نشد؛ "
                       "اینترنت را بررسی کنید و دوباره بزنید" % e)
    tags = (reply or {}).get("tags") if isinstance(reply, dict) else None
    if not isinstance(tags, (dict, list)) or tag not in tags:
        raise JobError("NOT_ALLOWED: '%s' is not on the site's allow-list | «%s» در فهرستِ مجازِ دانلودِ سایت نیست" % (tag, tag),
                       retryable=False)


class PullTracker:
    """Per-layer bytes of one download + what the panel shows: percent / MB / speed / phase (progress(meta=...))."""

    def __init__(self, job, tag, expected=0, max_attempts=1, interval=None):
        """سازنده: مقداردهیِ اولیهٔ شیء

        ورودی: job, tag, expected=0, max_attempts=1, interval=None.
        """
        if interval is None:                    # one report to the site every ~4 s (NM_PULL_REPORT_S; the tests use 0)
            try:
                interval = float(os.environ.get("NM_PULL_REPORT_S") or 4.0)
            except ValueError:
                interval = 4.0
        self.job, self.tag, self.expected, self.max_attempts, self.interval = job, tag, int(expected or 0), max_attempts, interval
        self.layers = {}                       # digest -> [completed, total]
        self.waiting_until = None              # epoch seconds the download window opens (phase "window")
        self.phase, self.attempt = "manifest", 1
        self.speed = 0.0                       # bytes / second (smoothed)
        self._last_at, self._last_done, self._reported = time.time(), 0, 0.0

    def feed(self, obj):
        """یک خطِ پیشرفتِ دانلودِ مدل (وضعیت، لایه‌ها) را در ردیاب ثبت می‌کند.

        ورودی: obj.
        """
        status = str(obj.get("status") or "")
        digest = obj.get("digest")
        if digest and obj.get("total"):
            row = self.layers.setdefault(digest, [0, 0])
            row[1] = int(obj["total"])
            row[0] = max(row[0], int(obj.get("completed") or 0))
            self.phase = "downloading"
        elif status.startswith("verifying"):
            self.phase = "verifying"
        elif status.startswith("writing") or status.startswith("removing"):
            self.phase = "writing"
        elif status == "pulling manifest":
            self.phase = "manifest"
        elif status == "success":
            self.phase = "done"

    def done(self):
        """مجموعِ بایت‌های دانلودشدهٔ لایه‌ها.

        خروجی: sum(…).
        """
        return sum(c for c, _t in self.layers.values())

    def total(self):
        """مجموعِ بایت‌های کلِ لایه‌ها.

        خروجی: max(…).
        """
        return max(sum(t for _c, t in self.layers.values()), self.expected)

    def report(self, force=False):
        """پیشرفتِ دانلودِ مدلِ Ollama را (مگابایت) در بازه‌های زمانی گزارش می‌کند.

        ورودی: force=False.
        فراخوانی می‌کند: self.done, self.total, _iso_utc, fa_clock.
        """
        now = time.time()
        if not force and now - self._reported < self.interval:
            return
        done, total = self.done(), self.total()
        if now - self._last_at >= 1.0:
            rate = max(0.0, (done - self._last_done) / (now - self._last_at))
            self.speed = rate if not self.speed else 0.5 * self.speed + 0.5 * rate
            self._last_at, self._last_done = now, done
        self._reported = now
        frac = min(0.98, max(0.02, done / total)) if total else 0.02
        msg = "pull %s: %d / %d MB%s" % (self.tag, done // 1000000, total // 1000000,
                                         (" (%.1f MB/s)" % (self.speed / 1e6)) if self.speed else "")
        meta = {"kind": "pull", "tag": self.tag, "done": done, "total": total,
                "speed_mbs": round(self.speed / 1e6, 1), "phase": self.phase,
                "attempt": self.attempt, "max_attempts": self.max_attempts}
        if self.phase == "window" and self.waiting_until:
            # outside the download window: the panel says so (Persian) and when it goes on
            meta["resume_at"] = _iso_utc(self.waiting_until)
            meta["resume_text"] = "ادامه " + fa_clock(self.waiting_until)
            msg = "منتظرِ بازهٔ دانلود — " + meta["resume_text"] + " (وقتِ تهران)"
        self.job.progress(frac, msg[:200], meta)


def _ollama_up_for_pull():
    """آیا Ollama برای دانلودِ مدل بالا است؟ (و در صورتِ لزوم راهش می‌اندازد)

    خطا: PullBroken.
    فراخوانی می‌کند: service_url, listening.
    فراخوانی‌شده از: همین فایل: h_ollama_pull.
    """
    base = service_url("ollama")
    if listening(base, 1.0):
        return
    if MANAGER is not None and MANAGER.startable("ollama") and (STATE.get("desired") or {}).get("ollama") is not False:
        if MANAGER.start("ollama"):
            return
    raise PullBroken("Ollama is not running at %s" % base)


class PullWindowClosed(Exception):
    """The download window closed while the stream ran: stop it (Ollama keeps the partial layers) and wait for the next one."""


def pull_window(job):
    """The window an ollama.pull stays inside: the job's own (payload "window"; "" = no limit), else the site's global one."""
    p = job.payload if isinstance(job.payload, dict) else {}
    return effective_window(p["window"] if isinstance(p.get("window"), str) else None)


def _window_sleep(seconds):
    """برای ثانیه‌ای می‌خوابد (تنها نقطه‌ای که آزمون زمان را جعل می‌کند).

    ورودی: seconds.
    اثر جانبی: انتظار (sleep).
    """
    time.sleep(seconds)                 # one place the tests replace to move a fake clock


def _pull_wait_window(job, tracker, window, sleep=None):
    """Hold the download until its window is open, telling the site every ~25 s that we are alive (its lease on the job)
    and honouring «cancel» (job.progress raises Cancelled)."""
    first = True
    while not in_window(window):
        wait = seconds_to_window(window)
        tracker.phase, tracker.waiting_until = "window", _now() + wait
        if first:
            first = False
            log("ollama.pull: %s waits for the download window (opens in %d min, %s Tehran time)" % (
                tracker.tag, wait // 60, hhmm_tehran(tracker.waiting_until)))
        tracker.report(force=True)
        (sleep or _window_sleep)(min(25.0, max(1.0, wait)))
    if tracker.phase == "window":
        tracker.phase, tracker.waiting_until = "manifest", None


def _take_pull_lock(tracker):
    """قفل‌کردنِ «take pull»

    ورودی: tracker؛ خروجی: bool.
    فراخوانی‌شده از: همین فایل: h_ollama_pull.
    """
    while not PULL_LOCK.acquire(timeout=5):         # another download is running: wait (and keep the lease alive)
        tracker.phase = "waiting"
        tracker.report(force=True)
    return True


def _pull_once(job, tag, tracker, window=""):
    """One POST /api/pull stream until «success». Raises PullBroken (try again), JobError (fatal), PullWindowClosed
    (the download window closed) or Cancelled."""
    body = json.dumps({"model": tag, "name": tag, "stream": True}).encode("utf-8")
    req = urllib.request.Request(service_url("ollama") + "/api/pull", data=body, method="POST",
                                 headers={"Content-Type": "application/json", "Accept": "application/x-ndjson"})
    try:
        resp = urllib.request.urlopen(req, timeout=60)           # 60 s without a byte = a stalled stream
    except urllib.error.HTTPError as e:
        detail = e.read()[:400].decode("utf-8", "replace")
        fatal = pull_error(detail) or (pull_error("not found") if e.code in (400, 404) else None)
        if fatal:
            raise JobError(fatal, retryable=False)
        raise PullBroken("HTTP %s from Ollama: %s" % (e.code, detail[:160]))
    with resp:
        for raw in resp:
            line = raw.strip()
            if not line:
                continue
            try:
                obj = json.loads(line.decode("utf-8"))
            except ValueError:
                continue
            if not isinstance(obj, dict):
                continue
            if obj.get("error"):
                fatal = pull_error(str(obj["error"]))
                if fatal:
                    raise JobError(fatal, retryable=False)
                raise PullBroken(str(obj["error"])[:300])
            tracker.feed(obj)
            tracker.report(force=obj.get("status") == "success")
            if obj.get("status") == "success":
                return
            if window and not in_window(window):
                raise PullWindowClosed()
    raise PullBroken("the download stream ended before 'success'")


def _pull_pause(tracker, seconds):
    """Wait between attempts but keep telling the site we are alive (so the lease never runs out) and honour «cancel»."""
    end = time.time() + seconds
    while time.time() < end:
        tracker.report(force=True)
        time.sleep(max(0.0, min(5.0, end - time.time())))


def h_ollama_pull(job):
    """The panel's «دانلود مدل»: pull one allow-listed Ollama model, with progress, retries and resume."""
    tag = str(job.payload.get("tag") or "").strip()
    if not valid_pull_tag(tag):
        raise JobError("BAD_TAG: '%s' is not a model name | نامِ مدل درست نیست" % tag[:60], retryable=False)
    pull_allowed(job.site, tag)
    if not listening(service_url("ollama"), 1.0) and not (
            MANAGER is not None and MANAGER.startable("ollama") and (STATE.get("desired") or {}).get("ollama") is not False):
        raise JobError("OLLAMA_DOWN: Ollama is not running on this computer and the agent cannot start it | Ollama روی این کامپیوتر روشن نیست "
                       "و عامل هم نمی‌تواند روشنش کند؛ برنامهٔ Ollama را باز کنید و دوباره دانلود را بزنید", retryable=False)
    tries = max(1, int(os.environ.get("NM_PULL_TRIES") or 30))
    tracker = PullTracker(job, tag, int(job.payload.get("expected_bytes") or 0), tries)
    window = pull_window(job)
    t0 = time.time()
    _pull_wait_window(job, tracker, window)         # a download meant for the night waits for it BEFORE it takes the lock
    held = _take_pull_lock(tracker)
    try:
        if any(str(n).lower() == tag.lower() for n in ollama_model_names()):
            log("ollama.pull: %s is already installed" % tag)
            tracker.phase = "done"
            attempt = 0
        else:
            log("ollama.pull: downloading %s (about %d MB)" % (tag, tracker.expected // 1000000))
            stalled, attempt = 0, 0
            while attempt < tries:
                attempt += 1
                tracker.attempt = attempt
                before = tracker.done()
                try:
                    _ollama_up_for_pull()
                    _pull_once(job, tag, tracker, window)
                    break
                except PullWindowClosed:
                    attempt -= 1                    # a closed window is not a failed try
                    log("ollama.pull: the download window closed - %s paused (the bytes already downloaded stay)" % tag)
                    PULL_LOCK.release()             # other downloads (not bound to this window) may use the line meanwhile
                    held = False
                    _pull_wait_window(job, tracker, window)
                    held = _take_pull_lock(tracker)
                    continue
                except (Cancelled, JobLost, JobError):
                    raise
                except (PullBroken, OSError, http_client.HTTPException) as e:   # URLError / socket.timeout are OSErrors
                    stalled = 0 if tracker.done() > before else stalled + 1
                    warn("ollama.pull %s: attempt %d/%d broke (%s); Ollama keeps the bytes already downloaded" % (
                        tag, attempt, tries, str(e)[:160]))
                    if stalled >= 6 or attempt >= tries:
                        raise JobError("NO_PROGRESS: the download of %s keeps failing (%s) | دانلودِ %s چند بار پشتِ هم قطع شد و جلو نرفت؛ "
                                       "اینترنتِ این کامپیوتر را بررسی کنید و دوباره دانلود را بزنید (از همان‌جا ادامه می‌یابد)"
                                       % (tag, str(e)[:100], tag), retryable=False)
                    tracker.phase = "retry"
                    _pull_pause(tracker, min(60, 5 * 2 ** min(attempt - 1, 4)))
            if not any(str(n).lower() == tag.lower() for n in ollama_model_names()):
                raise JobError("NOT_INSTALLED: Ollama reported success but %s is not in its list | مدل بعد از دانلود در فهرستِ Ollama "
                               "دیده نشد" % tag)
    finally:
        if held:
            PULL_LOCK.release()
    seconds = round(time.time() - t0, 1)
    with open(job.out("pull.json"), "w", encoding="utf-8") as fh:
        json.dump({"tag": tag, "bytes": tracker.done(), "seconds": seconds, "attempts": attempt,
                   "models": ollama_model_names()}, fh, ensure_ascii=False, indent=2)
    log("ollama.pull: %s installed (%d MB in %ss, %d attempt(s))" % (tag, tracker.done() // 1000000, seconds, attempt))
    return {"primary": "pull.json", "engine": "ollama", "tag": tag, "bytes": tracker.done(), "attempts": attempt}


def h_relay(job):
    """کارِ رله: درخواست را به سرویسِ محلیِ نامِ کار (بخشِ پیش از نقطه) می‌رساند.

    ورودی: job؛ خروجی: dict(primary, engine).
    فراخوانی می‌کند: _relay.
    """
    service = job.kind.split(".", 1)[0]
    if service == "comfy":
        service = "comfyui"
    p = job.payload
    body = p.get("json") if p.get("json") is not None else p.get("form")
    _obj, name = _relay(job, service, (p.get("method") or "POST").upper(), p.get("path") or "/", body,
                        p.get("files") or None, out_name=p.get("out"), timeout=job.timeout_s)
    return {"primary": name, "engine": service}


HANDLERS = {
    "echo": h_echo,
    "comfy.graph": h_comfy_graph,
    "comfy.profile": h_comfy_profile,
    "photo.edit": h_photo_edit,
    "photo.analyze": h_photo_analyze,
    "video.edit": h_video_edit,
    "voice.tts": h_voice_tts,
    "voice.asr": h_voice_asr,
    "voice.clone": h_voice_clone,
    "voice.sfx": h_voice_sfx,
    "voice.music": h_voice_music,
    "node.bench": h_node_bench,
    "node.models": h_node_models,
    "node.update": h_node_update,
    "ollama.chat": h_ollama,
    "ollama.generate": h_ollama,
    "ollama.pull": h_ollama_pull,
}

def h_edit_render(job):
    """ساختِ خروجیِ «h edit»

    ورودی: job؛ خروجی: edit_render.run(…).
    """
    import edit_render

    return edit_render.run(job, sys.modules[__name__])


def h_edit_track(job):
    """پیگیریِ «h edit»

    ورودی: job؛ خروجی: edit_jobs.run_track(…).
    """
    import edit_jobs

    return edit_jobs.run_track(job, sys.modules[__name__])


def h_edit_matte(job):
    """کارِ «edit.matte»: ماسکِ ویرایشگرِ ویدیو را از ماژولِ edit_jobs اجرا می‌کند.

    ورودی: job؛ خروجی: edit_jobs.run_matte(…).
    """
    import edit_jobs

    return edit_jobs.run_matte(job, sys.modules[__name__])


HANDLERS.update({"edit.render": h_edit_render, "edit.track": h_edit_track, "edit.matte": h_edit_matte})


def h_photo_matting(job):
    """کارِ «photo.matting»: حذفِ پس‌زمینهٔ عکس را از ماژولِ photo_matting اجرا می‌کند.

    ورودی: job؛ خروجی: photo_matting.run(…).
    """
    import photo_matting

    return photo_matting.run(job, sys.modules[__name__])


HANDLERS["photo.matting"] = h_photo_matting


def h_ollama_stream(job):
    """ollama.chat / ollama.generate, streamed (agent 2.11, ollama_jobs.py); NM_OLLAMA_STREAM=0 or a broken module = the old call."""
    try:
        import ollama_jobs
    except Exception as e:  # noqa: BLE001
        warn("ollama_jobs.py could not be loaded (%s) - using the plain call" % e)
        return h_ollama(job)
    return ollama_jobs.run(job, sys.modules[__name__])


if os.environ.get("NM_OLLAMA_STREAM", "1") != "0":
    HANDLERS["ollama.chat"] = HANDLERS["ollama.generate"] = h_ollama_stream

# agent 2.11: optional feature modules register their kinds here (a broken one is skipped with a note, the agent goes on)
for _mod in ("selftest_jobs", "asr_jobs"):
    try:
        __import__(_mod).install(sys.modules[__name__])
    except Exception as _e:  # noqa: BLE001
        print("note: module %s is not available (%s)" % (_mod, _e), flush=True)

try:  # multi-angle video (multiangle_jobs.py): handlers, heartbeat keys and the automatic install - an optional module never stops the agent
    import multiangle_jobs

    multiangle_jobs.register(sys.modules[__name__], HANDLERS)
except Exception as _e:  # noqa: BLE001
    print("multiangle module not loaded: %s" % _e)


try:  # product photo -> 3D model (product3d_jobs.py): handlers (build / fetch / drop / selftest), heartbeat keys and the automatic install; optional, never fatal
    import product3d_jobs

    product3d_jobs.register(sys.modules[__name__], HANDLERS)
except Exception as _e:  # noqa: BLE001
    print("product3d module not loaded: %s" % _e)


# نگهبانِ فریم‌به‌فریمِ ویدیو: `vguard.scan` / `vguard.selftest` (vguard_jobs.py)؛ ماژولِ اختیاری، هرگز عامل را از کار نمی‌اندازد
try:
    __import__("vguard_jobs").register(sys.modules[__name__], HANDLERS)
except Exception as _e:  # noqa: BLE001
    print("note: module vguard_jobs is not available (%s)" % _e, flush=True)


# لب‌خوانی: `lipsync.video` (lipsync_jobs.py + lipsync_engine.py)؛ ماژولِ اختیاری، هرگز عامل را از کار نمی‌اندازد
try:
    __import__("lipsync_jobs").register(sys.modules[__name__], HANDLERS)
except Exception as _e:  # noqa: BLE001
    print("note: module lipsync_jobs is not available (%s)" % _e, flush=True)


# the Persian pronunciation check: `voice.pron_eval` / `voice.pron_asr` (pron_jobs.py + requirements.d/pron.json); optional, never fatal
try:
    __import__("pron_jobs").install(sys.modules[__name__])
except Exception as _e:  # noqa: BLE001
    print("note: module pron_jobs is not available (%s)" % _e, flush=True)


# agent 2.12: the 3D video engine (Blender 4.5, Cycles on the GPU) is the compute job up3d.render (up3d_jobs.py)
try:
    __import__("up3d_jobs").install(sys.modules[__name__])
except Exception as _e:  # noqa: BLE001
    print("note: module up3d_jobs is not available (%s)" % _e, flush=True)

try:  # the 21st.dev crawler (crawl21_jobs.py): `crawl21.run` with a headless browser + its automatic install (requirements.d/crawl21.json); an optional module never stops the agent
    __import__("crawl21_jobs").install(sys.modules[__name__])
except Exception as _e:  # noqa: BLE001
    print("note: module crawl21_jobs is not available (%s)" % _e, flush=True)


try:                               # the customer finder (crawl_jobs.py): `crawl.run` / `crawl.render` / `crawl.selftest` + its automatic installer; an optional module, never fatal
    import crawl_jobs

    crawl_jobs.register(HANDLERS, sys.modules[__name__])
except Exception as _e:  # noqa: BLE001
    print("[!] crawl module is not available: %s" % _e, flush=True)


try:                               # motion studio: `motion.render` (code-driven video on this GPU) + its automatic installer; an optional module, never fatal
    import motion_jobs

    motion_jobs.register(HANDLERS, sys.modules[__name__])
except Exception as _e:  # noqa: BLE001
    print("[!] motion studio is not available: %s" % _e, flush=True)


try:                               # Design studio: `edit.slides_mp4` (a deck's slide pictures -> MP4 on this GPU); an optional module, never fatal
    import design_jobs

    design_jobs.register(HANDLERS, sys.modules[__name__])
except Exception as _e:  # noqa: BLE001
    print("[!] design studio video is not available: %s" % _e, flush=True)


DELIVER_SLOTS = 2          # 2.54: how many finished jobs may still be SENDING while the main lane already works on the next one


#: the same words are in the site's apps/compute/services.py (SENDING_TEXT): a running job with this message does not occupy the card
DELIVERING_TEXT = "ساخته شد؛ فایل در حالِ ارسال به سایت است"


def _dir_bytes(path):
    """Total size of the files directly in a folder; 0 when it is not there. | حجمِ فایل‌های یک پوشه."""
    try:
        return sum(e.stat().st_size for e in os.scandir(path) if e.is_file())
    except OSError:
        return 0


def mark_delivering(job=None):
    """2.54: this job's work is done and only its files are still going to the site: its thread stops counting as «the main lane is
    busy», so the next job starts on the graphics card at once. Before this, a 25 MB video on a slow Wi-Fi line kept the card idle
    for six minutes. | کار تمام شده و فقط فایلش در راه است؛ کارتِ گرافیک برای کارِ بعدی آزاد می‌شود."""
    t = threading.current_thread()
    t.nm_delivering = True
    give_card_turn(job)
    outputs = getattr(job, "outputs", None)
    if outputs and _dir_bytes(outputs) > 4 * 1024 * 1024:
        try:                                       # the site reads this sentence: the card is free, waiting work may be woken (park._free_slots)
            job.progress(0.99, DELIVERING_TEXT)
        except SiteError:
            pass                                   # a bad line: the outbox keeps trying anyway
    ctl = _now_ctl()
    if ctl is not None and job is not None and hasattr(ctl, "job_delivering"):
        ctl.job_delivering(job)


#: kinds that do no heavy work on the graphics card: they never wait for its turn
NO_CARD_KINDS = ("echo", "node.", "ig.", "crawl", "motionlib.", "ollama.pull", "edit.track", "selftest.gpu", "photo.analyze")
CARD_TURN = gpu_turn.Turn("nm") if gpu_turn is not None else None
_CARD_HELD = {"uid": ""}


def needs_card(kind, payload=None):
    """آیا این کار کارتِ گرافیک را مشغول می‌کند؟ گفتار فقط با موتورِ MOSS. ورودی: نوع و دادهٔ کار؛ خروجی: bool."""
    kind = kind or ""
    if kind == "voice.tts" and gpu is not None:
        return gpu.expects_gpu(kind, payload)
    return not any(kind == k or kind.startswith(k) for k in NO_CARD_KINDS)


def take_card_turn(job):
    """2.62: کارتِ این رایانه بینِ NMarketing و InstAI مشترک است: پیش از کارِ سنگین نوبت گرفته می‌شود (gpu_turn.py). هنگامِ انتظار دلیل در صفحه دیده می‌شود، لغو کار
    می‌کند و اجارهٔ کار روی سایت زنده می‌ماند. نبودِ InstAI ⇒ نوبت همان لحظه می‌رسد. ورودی: job.

    One heavy job at a time between the two programs of this PC, taking turns."""
    if CARD_TURN is None or not needs_card(job.kind, job.payload) or _CARD_HELD["uid"]:
        return
    last = [0.0]

    def waiting(who):
        """هر چند ثانیه هنگامِ انتظار."""
        if time.time() - last[0] >= 20:
            last[0] = time.time()
            job.progress(0.02, "منتظرِ نوبتِ کارت؛ %s دارد کار می‌کند" % ("InstAI" if who in ("instai", "") else who))

    if CARD_TURN.take(waiting):
        _CARD_HELD["uid"] = job.uid


def give_card_turn(job):
    """نوبتِ کارت را پس می‌دهد، اگر همین کار آن را گرفته بود (دو بار صدا زدن بی‌اثر است)."""
    if CARD_TURN is not None and job is not None and _CARD_HELD["uid"] == getattr(job, "uid", None):
        _CARD_HELD["uid"] = ""
        CARD_TURN.give()


def card_room_loop(sleep=time.sleep):
    """2.62: هر دو ثانیه: اگر InstAI نوبتِ کارت را دارد و جا می‌خواهد، موتورِ صدای بی‌کارِ NM از حافظهٔ کارت بیرون می‌رود (موتوری که مشغول است دست نمی‌خورد:
    `ServiceManager.stop_audio`). ورودی: sleep (برای آزمون)؛ خروجی ندارد، تا پایانِ برنامه می‌چرخد."""
    while True:
        sleep(2.0)
        try:
            if CARD_TURN is not None and MANAGER is not None and not _CARD_HELD["uid"] and CARD_TURN.others_need_room():
                MANAGER.stop_audio()
        except Exception as e:  # noqa: BLE001 - housekeeping must not stop the node
            warn("card room: %s" % e)


def main_lane_busy(running):
    """How many main-lane places are taken. Background kinds (model downloads) and the light lane have their own places (2.11); a job that
    is only sending its files does not hold the lane either, up to DELIVER_SLOTS of them - with more, the line is the bottleneck and
    starting more work would only fill the disk (2.54).

    ورودی: running (رشته‌های زنده). خروجی: int.
    """
    main = [t for t in running if not getattr(t, "nm_background", False) and not getattr(t, "nm_light", False)]
    sending = len([t for t in main if getattr(t, "nm_delivering", False)])
    return len(main) - min(sending, DELIVER_SLOTS)


def finish_result(job, ok, err="", meta=None, say=None):
    """Hand the end of a job to the outbox (agent 2.11): the outputs move to <data>/outbox/<uid>, delivery is tried at once and, if the
    site cannot be reached, again and again by the flusher thread - a finished result is never lost to a bad line. Without the
    outbox module the 2.10 path (upload + finish with a few minutes of patience) is used."""
    meta = meta or {}
    if OUTBOX is None:
        if ok:
            job.upload_outputs()
        job.finish(ok, err, meta, patience_s=300 if ok else 120)
        return "done"
    OUTBOX.stash(job.uid, job.kind, ok, err, meta, job.outputs if ok else None)
    r = OUTBOX.deliver(job.site, job.uid, say)
    if r == "retry":
        warn("the result of job %s (%s) is saved on this computer and will be delivered as soon as the site answers (%d waiting)" % (
            job.uid[:8], job.kind, OUTBOX.count()))
    elif r == "wait":
        warn("the site's disk is full: the result of job %s (%s) is kept on this computer and delivered when the site has room "
             "(the job waits in the queue without losing an attempt) | دیسکِ سایت پر است؛ نتیجه نگه داشته شد" % (job.uid[:8], job.kind))
    elif r == "done" and CONNECT is not None:
        CONNECT.ok()
    return r


def device_extras(kind, payload):
    """Facts only the services know (read after the job): which device ComfyUI / the audio engines really run on."""
    extra = {}
    try:
        if kind.startswith("comfy."):
            st = http("GET", service_url("comfyui") + "/system_stats", timeout=8)
            dev = ((st or {}).get("devices") or [{}])[0]
            typ = str(dev.get("type") or "")
            if typ:
                extra["device"] = "cuda" if typ.startswith("cuda") else typ
                extra["device_note"] = "ComfyUI: %s" % (dev.get("name") or typ)
        elif gpu is not None:
            key = audio_engine_for(kind, payload)
            if key:
                h = http("GET", service_url(key) + "/health", timeout=8)
                dev = str((h or {}).get("device") or "")
                if dev:
                    extra["device"] = gpu.norm_device(dev) or "unknown"
                    extra["device_note"] = "%s: %s" % (AUDIO_ENGINES[key]["label"], dev)
    except Exception:  # noqa: BLE001 - the verdict then comes from the nvidia-smi samples
        pass
    return extra


try:                       # the Instagram reader (Abagram) as a local service + job kinds ig.scrape / ig.health (abagram_jobs.py)
    import abagram_jobs; abagram_jobs.register(sys.modules[__name__])
except Exception as e:  # noqa: BLE001 - a broken optional module must never stop the agent
    print("note: the Instagram reader (abagram_jobs.py) is not available: %s" % e, flush=True)


try:                       # InstAI (the owner's studio) as a neighbour: found, kept up to date, started, its own self-test report in the heartbeat (instai_jobs.py)
    import instai_jobs; instai_jobs.register(sys.modules[__name__])
except Exception as e:  # noqa: BLE001 - a broken optional module must never stop the agent
    print("note: the InstAI neighbour (instai_jobs.py) is not available: %s" % e, flush=True)


try:                       # motion + model library (motionlib_jobs.py): motionlib.* = headless-Blender import/export/preview jobs; caps.motionlib.ready says whether Blender is here
    import motionlib_jobs; motionlib_jobs.register(sys.modules[__name__], HANDLERS)
except Exception as e:  # noqa: BLE001 - an optional module never stops the agent
    print("note: the motion library module (motionlib_jobs.py) is not available: %s" % e, flush=True)
try:                       # brand character studio (brandchar_jobs.py): brandchar.render = an AI-illustrated variant of the owner's character on ComfyUI/FLUX
    import brandchar_jobs; brandchar_jobs.register(sys.modules[__name__], HANDLERS)
except Exception as e:  # noqa: BLE001 - a broken optional module must never stop the agent
    print("note: the brand character module (brandchar_jobs.py) is not available: %s" % e, flush=True)


def run_job(site, data):
    """یک کار را از سرور اجرا می‌کند: ثبتِ لاگ، فراخوانیِ کارگزارِ نوعِ آن و تحویلِ نتیجه؛ شکست را
    گزارش می‌دهد.

    ورودی: site, data.
    اثر جانبی: نوشتن/تغییرِ فایل یا پوشه.
    خطا: RuntimeError.
    فراخوانی می‌کند: log, finish_result, device_extras, warn, error.
    """
    if OUTBOX is not None and OUTBOX.has(str(data.get("uid") or "")):
        # 2.67: the site lost sight of it while other files were on the line and queued it again; the result is already here
        log("job %s (%s) is already made here - only its files still have to be sent | قبلاً ساخته شده؛ فقط فرستادنش مانده" % (
            str(data.get("uid"))[:8], data.get("kind")))
        return
    job = Job(site, data)
    t0 = time.time()
    log("job %s (%s) claimed" % (job.uid[:8], job.kind))
    sampler = None
    keep_dir = False
    outcome, outcome_err = "failed", ""            # 2.45: برای «کارهای تمام‌شدهٔ اخیر» ِ صفحهٔ الان
    ctl = _now_ctl()
    if ctl is not None:
        ctl.job_started(job, "light" if job.kind in LIGHT_KINDS else "main")
    try:
        job.fetch()
        job.progress(0.01, "started on " + CONFIG["name"])
        handler = HANDLERS.get(job.kind) or (h_relay if job.kind.endswith(".http") else None)
        if handler is None:
            raise RuntimeError("this node does not know job kind '%s'" % job.kind)
        take_card_turn(job)
        if MANAGER is not None:
            job.progress(0.02, "preparing services")
            last = [0.0]

            def tick(msg):
                """یک گامِ زمان‌بندی (متدِ «tick») — یادداشتِ کد: keep the site's lease on this job alive while
                services are prepared / started (it re-queues after 10 min)

                ورودی: msg.
                """
                # keep the site's lease on this job alive while services are prepared / started (it re-queues after 10 min)
                if time.time() - last[0] >= 25:
                    last[0] = time.time()
                    job.progress(0.02, msg[:120])

            MANAGER.prepare_for(job.kind, STATE["auto_switch"], tick, payload=job.payload)
        if gpu is not None and not job.kind.startswith(("echo", "node.")):
            try:
                sampler = gpu.GpuSampler(interval=3.0).start()           # utilisation / VRAM while the job runs
            except Exception:  # noqa: BLE001
                sampler = None
        meta = handler(job) or {}
        summary = {}
        if sampler is not None:
            summary = sampler.stop()
            sampler = None
        if gpu is not None:
            extra = device_extras(job.kind, job.payload)
            for k, v in extra.items():
                meta.setdefault(k, v)
            meta = gpu.stamp_meta(meta, job.kind, job.payload, summary)
            if meta.get("device_warning"):
                warn("job %s (%s): %s" % (job.uid[:8], job.kind, meta["device_warning"]))
        names = sorted(os.listdir(job.outputs)) if os.path.isdir(job.outputs) else []
        meta.update({"node": CONFIG["name"], "seconds": round(time.time() - t0, 1), "files": names})
        mark_delivering(job)                       # 2.54: the card is free from here on; only the line is busy
        state = finish_result(job, True, "", meta)
        keep_dir = state == "retry" and OUTBOX is None
        log("job %s done (%ss, %d file(s), %s)%s" % (job.uid[:8], meta["seconds"], len(names), meta.get("device", "?"),
                                                    "" if state == "done" else " - delivery pending"))
        outcome = "done"
        if not os.environ.get("NM_KEEP_WORK") and not keep_dir:
            shutil.rmtree(job.dir, ignore_errors=True)
    except Requeued:
        outcome = "requeued"
        log("job %s goes back to the queue (asked on the now page / in the panel)" % job.uid[:8])
        try:
            _now_requeue(site, job)
        except Exception as e:  # noqa: BLE001
            warn("job %s: back to the queue: %s" % (job.uid[:8], e))
    except Cancelled:
        outcome = "cancelled"
        log("job %s cancelled" % job.uid[:8])
        try:
            finish_result(job, False, "cancelled", {"retryable": False})
        except SiteError as e:
            error("could not report the cancelled job: %s" % e)
    except JobLost:
        outcome = "lost"
        warn("job %s: the site had already put it back in the queue (no news from this node for too long); "
             "this attempt is discarded" % job.uid[:8])
    except NodeNotReady as e:
        # 2.46: the node, not the job: hand it back without an attempt and keep this kind off this node for a while
        outcome = "requeued"
        outcome_err = str(e)[:300]
        warn("job %s (%s): this node is not ready for it - back to the queue without an attempt: %s" % (
            job.uid[:8], job.kind, str(e)[:400]))
        if ENV_BLOCKS is not None and e.block:
            ENV_BLOCKS.block(job.kind, e.why_fa, e.wait_s)
        meta = {"node": CONFIG["name"], "retryable": True, "node_not_ready": True, "wait_s": e.wait_s, "why_fa": e.why_fa}
        try:
            finish_result(job, False, "NODE_NOT_READY: %s" % e, meta)
        except JobLost:
            pass
        except SiteError as e2:
            error("could not hand the job back: %s" % e2)
    except Exception as e:  # noqa: BLE001
        err = "%s: %s" % (type(e).__name__, e)
        outcome_err = err
        error("job %s (%s) failed: %s" % (job.uid[:8], job.kind, err))
        log(traceback.format_exc()[-1500:], "DEBUG")
        meta = {"node": CONFIG["name"]}
        if getattr(e, "retryable", True) is False:
            meta["retryable"] = False          # e.g. VOICE_MISSING: the site re-sends it with the recordings instead
        if sampler is not None and gpu is not None:
            try:
                meta["gpu"] = sampler.stop()
                sampler = None
            except Exception:  # noqa: BLE001
                pass
        try:
            finish_result(job, False, err, meta)
        except JobLost:
            warn("job %s: the site had already put it back in the queue (no news from this node for too long); "
                 "this attempt is discarded" % job.uid[:8])
        except SiteError as e2:
            error("could not report the failed job: %s" % e2)
    finally:
        give_card_turn(job)
        if sampler is not None:
            try:
                sampler.stop()
            except Exception:  # noqa: BLE001
                pass
        if ctl is not None:
            try:
                ctl.job_ended(job, outcome, outcome_err)
            except Exception:  # noqa: BLE001
                pass
        SITE_LOG.flush(force=True)


# ───────────────────────────────────────────── main loop

CONFIG = {}
RESTART_CODE = 75            # "restart me on the new code" (START.bat restarts the agent either way)


def set_data_root(root):
    """Point every data path at this folder (the first start chooses it; normally the same as at import)."""
    global DATA, WORK, LOGS, VOICE_ROOT
    DATA = root
    WORK = os.path.join(DATA, "work")
    LOGS = os.path.join(DATA, "logs")
    VOICE_ROOT = kit_dir("Voice")
    DOWNLOADS.status_file = os.path.join(LOGS, "download-status.json")
    os.environ["NM_DATA"] = DATA          # download_models.py, update.py, the audio workers, worker-3d.bat agree


def prepare_data():
    """The data folder, the downloads of older copies moved into it, the editors' source - on every start (fast when
    there is nothing to do)."""
    try:
        root, _summary = nm_data.prepare(HERE, out=lambda m: print(m, flush=True))
    except Exception as e:  # noqa: BLE001 - never keep the node down because of it
        print("note: the data folder could not be prepared fully (%s)" % e, flush=True)
        root = DATA
    set_data_root(root)
    return root


def _confirm_update():
    """به‌روزرسانیِ «confirm»

    خروجی: bool.
    فراخوانی می‌کند: log, warn, _updater.
    فراخوانی‌شده از: همین فایل: main.
    """
    try:
        if _updater().confirm():
            log("update confirmed: agent v%s reached the site" % VERSION)
    except Exception as e:  # noqa: BLE001
        warn("could not record the update as good: %s" % e)
    return True


def take_instance_lock():
    """Only one agent may run on this data folder: the Startup shortcut (agent 2.11) and a double-clicked START.bat must not give two
    agents with one token (two GPU jobs on a one-slot node, two installers writing the same venvs, two outbox flushers). A second window
    does not exit (START.bat would restart it every 10 s and update.py would count the exits against a fresh update): it waits as a
    standby, says so, and takes over when the first agent stops. Never keeps the node down: when the guard itself cannot work (no
    permission on the data folder ...) the agent runs without it."""
    global INSTANCE_LOCK
    if instance_lock_mod is None or os.environ.get("NM_ALLOW_SECOND_AGENT") == "1":
        return
    try:
        INSTANCE_LOCK = instance_lock_mod.InstanceLock(os.path.join(DATA, "agent.lock"))
        instance_lock_mod.wait_for_turn(INSTANCE_LOCK, say=lambda text: log(text, "WARN"))
    except Exception as e:  # noqa: BLE001 - a broken guard must not stop the node
        INSTANCE_LOCK = None
        warn("the single-instance guard is not available (%s) - going on without it" % e)


def main():
    """حلقهٔ اصلیِ نودِ پردازش: پیکربندی، قفلِ تک‌نمونه، ارتباط با سرور، گرفتنِ کار و اجرا؛ کدِ
    راه‌اندازیِ مجدد را برمی‌گرداند.

    خروجی: RESTART_CODE | None | int.
    اثر جانبی: تغییر متغیر سراسری، نوشتن/تغییرِ فایل یا پوشه، انتظار (sleep).
    فراخوانی می‌کند: set_console_title, load_config, take_instance_lock, load_download_settings,
    log, banner_text….
    """
    global CONFIG
    if "--version" in sys.argv:                   # START.bat prints this line
        print(banner_text(), flush=True)
        return 0
    set_console_title(banner_text())
    if "--prepare" in sys.argv:                   # START.bat, before the loop: data folder + registration
        prepare_data()
        CONFIG = load_config(interactive=True)
        if CONFIG["site"] and CONFIG["token"]:
            print("Node '%s' -> %s   (data folder: %s)" % (CONFIG["name"], CONFIG["site"], DATA), flush=True)
            return 0
        print("[!] This computer is not registered: no site URL (site.json) or no enrollment key.", flush=True)
        return 2
    if "--print-config" in sys.argv or "--check" in sys.argv:
        os.environ["NM_DATA"] = DATA
    else:
        prepare_data()
    CONFIG = load_config(interactive="--print-config" not in sys.argv and "--check" not in sys.argv)
    if "--print-config" in sys.argv:
        print("NM_SITE=%s\nNM_TOKEN=%s\nNM_NODE=%s\nNM_DATA=%s" % (CONFIG["site"], CONFIG["token"], CONFIG["name"], DATA))
        return 0
    if "--check" in sys.argv:
        return check(CONFIG)
    if not CONFIG["site"] or not CONFIG["token"]:
        error("this computer is not enrolled yet. Run START.bat and paste the enrollment key shown in the panel "
              "(Tools > Processing servers > Register a new server); the site URL is read from site.json.")
        return 2
    take_instance_lock()
    os.makedirs(WORK, exist_ok=True)
    if not os.environ.get("NM_KEEP_WORK"):
        try:
            removed = sweep_work()
            if removed:
                log("removed %d old job folder(s) from the work folder (older than a day)" % removed)
        except Exception as e:  # noqa: BLE001 - housekeeping must never keep the node down
            warn("work folder cleanup: %s" % e)
    load_download_settings()                      # the window of the last run, in case the site cannot be reached now
    site = Site(CONFIG["site"], CONFIG["token"])
    SITE_LOG.site = site
    caps = Capabilities(CONFIG["name"], CONFIG["slots"])
    global MANAGER, OUTBOX, CONNECT
    MANAGER = ServiceManager()
    flusher = None
    if outbox_mod is not None:
        try:
            OUTBOX = outbox_mod.Outbox(os.path.join(DATA, "outbox"), sys.modules[__name__])
            CONNECT = outbox_mod.Connectivity()
            SITE_LOG.spool = outbox_mod.LogSpool(os.path.join(LOGS, "unsent.jsonl"))
            flusher = outbox_mod.Flusher(OUTBOX, site, CONNECT, SITE_LOG.spool, SITE_LOG.ship)
            flusher.start()
            if OUTBOX.count():
                log("outbox: %d finished result(s) from an earlier run are waiting to be delivered" % OUTBOX.count())
        except Exception as e:  # noqa: BLE001 - the 2.10 path (upload + finish with patience) is used instead
            OUTBOX, CONNECT = None, None
            warn("the outbox could not start (%s) - results are sent directly" % e)

    def site_ok():
        """Any answer of the site: if the line was down, say so once and let the outbox deliver at once."""
        if CONNECT is None:
            return
        down = CONNECT.ok()
        if down is not None and down >= 3:
            waiting = OUTBOX.count() if OUTBOX is not None else 0
            log("the site answers again (it was unreachable for %d s)%s" % (
                down, ("; delivering %d waiting result(s)" % waiting) if waiting else ""))
            if flusher is not None:
                flusher.step = 0
                flusher.wake.set()
    print(banner_text(), flush=True)
    log("processing node '%s' v%s -> %s" % (CONFIG["name"], VERSION, CONFIG["site"]))
    if now_page is not None:                      # 2.45: صفحهٔ «الان چه کاری انجام می‌شود» روی 127.0.0.1 + همگام‌سازیِ کارتِ پنل
        try:
            now_page.register(sys.modules[__name__], site)
        except Exception as e:  # noqa: BLE001 - the page must never keep the node down
            warn("the local now page could not start: %s" % e)
    try:
        preflight(CONFIG, site)
    except Exception as e:  # noqa: BLE001 - a checklist problem must not keep the node down
        warn("start-up checklist failed: %s" % e)
    threading.Thread(target=background_setup, daemon=True).start()
    if CARD_TURN is not None:                     # 2.62: کارتِ مشترک با InstAI: موتورِ صدای بی‌کار جا باز می‌کند
        threading.Thread(target=card_room_loop, daemon=True, name="card-room").start()

    def late_start():
        """شروعِ «late»

        اثر جانبی: انتظار (sleep).
        فراخوانی می‌کند: wait_first_control, start_bootstrap.
        """
        wait_first_control(60)
        time.sleep(8)                                  # let the first jobs claim before the installer starts spawning processes
        start_bootstrap()

    threading.Thread(target=late_start, daemon=True, name="bootstrap-start").start()

    def take_control(r):
        """desired services / auto-switch come back with every heartbeat and claim."""
        if not isinstance(r, dict):
            return
        absorb_control(r)           # download window, the site's clock and version (agent 2.6)
        run_command(site, r.get("command"))   # the panel's commands (agent 2.10)
        if r.get("lanes"):
            STATE["lane_support"] = True          # this site hands the light lane only light kinds (agent 2.11)
        apply_autostart(r.get("desired") if isinstance(r.get("desired"), dict) else {})
        if "auto_switch" in r:
            STATE["auto_switch"] = bool(r["auto_switch"])
        if isinstance(r.get("ai"), dict):
            STATE["ai"] = r["ai"]       # the site's AI settings (local model per kind of work)
        if isinstance(r.get("desired"), dict):
            if r["desired"] != STATE["desired"]:
                log("panel wants: %s (auto-switch %s)" % (json.dumps(r["desired"]), "on" if STATE["auto_switch"] else "off"))
            STATE["desired"] = r["desired"]
            if not _now_paused():                 # 2.45: در مکثِ کلی (حالتِ بازی) سرویسی روشن نمی‌شود
                MANAGER.apply(r["desired"])

    booted = False
    running = []
    last_light = 0.0
    last_hb = 0
    last_full = 0
    backoff = 5
    announced = False
    comfy_state = None
    started = time.time()
    confirmed = False
    draining = False
    while True:
        running = [t for t in running if t.is_alive()]
        if not draining and code_changed_since_start():
            draining = True
            log("the code of this folder was updated - restarting on it %s" % (
                "when the running job(s) end" if running else "now"))
        if draining and not running:
            SITE_LOG.add("INFO", "agent v%s on %s restarts on the updated code" % (VERSION, socket.gethostname()))
            SITE_LOG.flush(force=True)
            try:
                MANAGER.stop_audio()
                _updater().request_restart("code updated while running")
            except Exception as e:  # noqa: BLE001
                warn("restart preparation: %s" % e)
            return RESTART_CODE
        if CMD["restart"] is not None:            # the panel's «update» / «restart» (agent 2.10)
            req, CMD["restart"] = CMD["restart"], None
            ok, out = run_update_now() if req["action"] == "update" else (True, "")
            note = "restarting the agent now%s" % (("; %d running job(s) go back to the queue" % len(running)) if running else "")
            command_report(site, req["id"], "done", ok, (out + "\n" if out else "") + note)
            SITE_LOG.add("INFO", "agent v%s on %s restarts on the panel's command (%s)" % (VERSION, socket.gethostname(), req["action"]))
            SITE_LOG.flush(force=True)
            try:
                MANAGER.stop_audio()
                _updater().request_restart("panel command: %s" % req["action"])
            except Exception as e:  # noqa: BLE001
                warn("restart preparation: %s" % e)
            return RESTART_CODE
        if not confirmed and time.time() - started > 120:
            confirmed = _confirm_update()             # ran two minutes without stopping: the update is good
        if MANAGER is not None:
            try:
                MANAGER.reap_audio()
                MANAGER.reap_comfy()
                DOWNLOADS.poll()
                if MODEL_AUTO is not None and not _now_paused():
                    MODEL_AUTO.tick(DOWNLOADS, night=(STATE.get("downloads") or {}).get("window") or DEFAULT_WINDOW, log=log)
            except Exception as e:  # noqa: BLE001 - housekeeping must not stop the node
                warn("audio idle check failed: %s" % e)
        try:
            now = time.time()
            if now - last_hb > 20:
                c = caps.probe()
                full = caps.changed() or now - last_full > 300
                r = site.post("/api/v1/compute/heartbeat/", c if full else {})
                site_ok()
                take_control(r)
                if not confirmed:
                    confirmed = _confirm_update()     # this version reached the site: an update is good
                if not booted and not _now_paused():
                    booted = True
                    MANAGER.default_boot(STATE["desired"])
                if full:
                    last_full = now
                    on = [k for k in SERVICES if c.get(k)]
                    log("heartbeat ok (%s) - services up: %s - GPU: %s" % (
                        r.get("name", "?"), ", ".join(on) or "none", c.get("gpu", "-")))
                    if not c.get("comfyui"):
                        if not MANAGER.startable("comfyui"):
                            state, text = "down", ("ComfyUI is not running at %s and the agent cannot start it (no start command in "
                                                   "services.json / NM_COMFY_BAT) - image/video jobs cannot be processed on this node"
                                                   % service_url("comfyui"))
                        elif not STATE["auto_switch"]:
                            state, text = "manual", ("ComfyUI is off and auto-switch is off - switch it on from the panel "
                                                     "(services of this node) or enable auto-switch; image/video jobs wait until then")
                        else:
                            state, text = "ondemand", "ComfyUI is off; it will be started on demand (auto-switch) or from the panel"
                        if comfy_state != state:
                            (log if state == "ondemand" else warn)(text)
                            comfy_state = state
                    else:
                        comfy_state = "up"
                    if not announced:
                        SITE_LOG.add("INFO", "agent v%s started on %s (%s); services: %s; GPU: %s" % (
                            VERSION, socket.gethostname(), platform.platform(), ", ".join(on) or "none", c.get("gpu", "-")))
                        announced = True
                last_hb = now
                SITE_LOG.flush()
            # background kinds (a model download) do not take a job slot; the light lane has its own slot (agent 2.11)
            main_busy = main_lane_busy(running)   # 2.54: a job that is only sending its files does not hold the lane
            light_busy = len([t for t in running if getattr(t, "nm_light", False)])
            paused = _now_paused()                # 2.45: مکثِ کلی ⇒ هیچ کاری برداشته نمی‌شود (نه اصلی، نه سبک)
            if main_busy < CONFIG["slots"] and not draining and not paused:
                r = site.post("/api/v1/compute/claim/", {"lane": "main"})
                site_ok()
                take_control(r)
                job = r.get("job") if isinstance(r, dict) else None
                if job:
                    t = threading.Thread(target=run_job, args=(site, job), daemon=True)
                    t.nm_background = job.get("kind") in BACKGROUND_KINDS
                    t.start()
                    running.append(t)
                    last_hb = 0
                    backoff = 5
                    continue
            elif (STATE.get("lane_support") and light_busy < LIGHT_SLOTS and not draining and not paused and now - last_light >= 10):
                last_light = now
                r = site.post("/api/v1/compute/claim/", {"lane": "light"})
                site_ok()
                take_control(r)
                job = r.get("job") if isinstance(r, dict) else None
                if job:
                    log("light lane: job %s (%s) runs next to the long one" % (str(job.get("uid"))[:8], job.get("kind")))
                    t = threading.Thread(target=run_job, args=(site, job), daemon=True)
                    t.nm_light = True
                    t.start()
                    running.append(t)
                    last_hb = 0
                    continue
            backoff = 5
        except SiteError as e:
            if CONNECT is not None:
                wait, msg = CONNECT.fail(e)                 # one line when the line drops, a reminder each minute, one when it is back
                if msg:
                    warn(msg)
                time.sleep(wait)
            else:
                warn("%s - retrying in %ss" % (e, backoff))
                time.sleep(backoff)
                backoff = min(60, backoff * 2)
            continue
        except Exception as e:  # noqa: BLE001
            error("main loop error: %s" % e)
            log(traceback.format_exc()[-800:], "DEBUG")
        time.sleep(3)


if __name__ == "__main__":
    try:
        sys.exit(main() or 0)
    except KeyboardInterrupt:
        print()
