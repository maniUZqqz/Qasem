"""سه موتورِ صدای GPU روی سرورهای پردازش آن‌طور که سایت می‌بیند: گویندگی و شبیه‌سازیِ صدا (MOSS)،
جلوه/فضا (SFX) و …؛ پیدا کردنِ گره (`pick_node`)، صف‌کردنِ کار (`enqueue`)، خواندنِ خروجی
(`output_file`)، `NodeMossProvider` برای گویندگی.

The three GPU audio engines of the processing nodes, as the site sees them.

    moss   MOSS-TTS-Realtime + Persian LoRA   speech and voice cloning   Apache-2.0      voice.tts / voice.clone (engine moss-fa)
    sfx    MOSS-SoundEffect v2.0              ambience and effects       Apache-2.0      voice.sfx
    music  ACE-Step 1.5                       instrumental music beds    MIT             voice.music

All three are commercially usable, unlike Pocket (CC-BY-NC) and the unofficial Edge voices. They run only on
a processing node (agent 1.7+, after Download-Models.bat): each node reports `capabilities.audio` =
{"moss": bool, "sfx": bool, "music": bool}, and jobs go to a node that has the engine (node_wanted). A node
without the models would only fail the job, so the site says why before queueing anything.

MOSS speaks in the voice of a reference clip. The default voices are the reference clips shipped with the
voice kit (processing/tools/PersianAiKit/Voice/voice/voices) whose licence allows commercial use, plus the
Persian LoRA's own reference; a shop's cloned voice brings its own reference (services.audio.voice_clone).
"""
from __future__ import annotations

import json
import logging
import shutil
from pathlib import Path

from django.conf import settings

from . import listen
from .tts import BaseTTSProvider, TTSError, _require_output

logger = logging.getLogger(__name__)

ENGINES = {
    "moss": {"label": "MOSS-TTS فارسی", "what": "گفتار و کلونِ صدا", "license": "Apache-2.0", "commercial": True,
             "package": "moss-tts", "gb": 15, "kinds": ("voice.tts", "voice.clone")},
    "sfx": {"label": "MOSS-SoundEffect", "what": "صدای محیط و افکت", "license": "Apache-2.0", "commercial": True,
            "package": "moss-sfx", "gb": 12, "kinds": ("voice.sfx",)},
    "music": {"label": "ACE-Step 1.5", "what": "موسیقیِ زمینه", "license": "MIT", "commercial": True,
              "package": "acestep", "gb": 12, "kinds": ("voice.music",)},
}

KIT_VOICES = (Path(settings.BASE_DIR).parent / "processing" / "tools" / "PersianAiKit" / "Voice" / "voice" / "voices"
              / "voices.json")
#: licences of a reference clip that keep MOSS's output commercially usable
COMMERCIAL_REF_LICENSES = {"CC0", "MIT", "Apache-2.0", "CC-BY-4.0"}
#: the LoRA repository's own reference (Apache-2.0); not in the kit, the node has it in models\moss-tts\persian-lora
LORA_PRESET = {"id": "lora", "name": "نسیم", "gender": "female", "note": "صدای پیش‌فرضِ مدل؛ زن، طبیعی",
               "source": "MOSS-TTS-Realtime-Persian-lora", "license": "Apache-2.0"}
GENDER = {"زن": "female", "مرد": "male", "female": "female", "male": "male"}


class NodeAudioError(Exception):
    """Said in Persian; `code` is one of offline | missing | old_agent."""

    def __init__(self, message, code="offline"):
        """خطای موتورِ صدای گره؛ `code` پیش‌فرض `offline`."""
        super().__init__(message)
        self.code = code


# ───────────────────────────── default MOSS voices

def presets() -> list[dict]:
    """The reference voices MOSS can speak in without any recording from the shop."""
    rows = []
    try:
        data = json.loads(KIT_VOICES.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = []
    for row in data:
        if not isinstance(row, dict) or row.get("license") not in COMMERCIAL_REF_LICENSES:
            continue          # Pocket's sample voices are CC-BY-NC: never a reference for commercial speech
        rows.append({"id": row["id"], "name": row.get("name") or row["id"], "gender": GENDER.get(row.get("gender"), "male"),
                     "note": row.get("note") or "", "license": row.get("license"), "source": row.get("source") or ""})
    rows.append(dict(LORA_PRESET))
    order = {"mana": 0, "lora": 1}
    return sorted(rows, key=lambda r: (r["gender"] != "female", order.get(r["id"], 9), r["name"]))


def preset(voice_id: str) -> dict | None:
    """اطلاعاتِ یک صدای از پیش‌ساخته با شناسه (بدونِ پیشوندِ `preset:`/`moss:`) یا None."""
    voice_id = (voice_id or "").replace("preset:", "").replace("moss:", "")
    return next((p for p in presets() if p["id"] == voice_id), None)


def default_preset(gender: str = "male") -> str:
    """شناسهٔ صدای پیش‌فرض بر اساسِ جنسیت: «mana» برای زن، «arash» برای مرد."""
    return "mana" if gender == "female" else "arash"


# ───────────────────────────── which node has which engine

#: the four switches of «سرورهای پردازش › مدل‌های صدا» and the engine each one uses
ROWS = {"speech": "moss", "clone": "moss", "sfx": "sfx", "music": "music"}
OFF_MESSAGE = {
    "speech": "گفتارِ MOSS برای سرورِ پردازش خاموش است (سرورهای پردازش › مدل‌های صدا)؛ گویندهٔ بعدیِ فهرست می‌خواند.",
    "clone": "کلونِ صدا خاموش است (سرورهای پردازش › مدل‌های صدا).",
    "sfx": "صدای محیطِ ساختهٔ ماشین خاموش است (سرورهای پردازش › مدل‌های صدا)؛ صداهای کتابخانه و صدای ساخته‌شده با کد به "
           "کار می‌روند.",
    "music": "موسیقیِ ساختهٔ ماشین خاموش است (سرورهای پردازش › مدل‌های صدا)؛ از کتابخانهٔ صداها یا موسیقیِ خودتان "
             "استفاده کنید.",
}


def node_settings(desired) -> dict:
    """The panel's switches for one node (ComputeNode.desired["audio"]); missing = on, unload after 15 minutes."""
    d = (desired or {}).get("audio") or {}
    out = {k: d.get(k) is not False for k in ROWS}
    try:
        out["idle_min"] = max(1, min(240, int(d.get("idle_min") or 15)))
    except (TypeError, ValueError):
        out["idle_min"] = 15
    return out


def _purpose_for(key: str, purpose) -> str:
    """هدفِ کار (`purpose`) را اگر معتبر است برمی‌گرداند، وگرنه از روی کلیدِ موتور."""
    return purpose if purpose in ROWS else next(r for r, k in ROWS.items() if k == key)


def node_rows() -> list[dict]:
    """وضعیتِ هر گرهٔ پردازش برای موتورهای صدا (آنلاین؟ مدل‌ها؟ در حال دانلود؟) به‌صورت فهرستِ dict."""
    from apps.compute.models import ComputeNode

    rows = []
    for node in ComputeNode.objects.filter(enabled=True).order_by("name"):
        caps = node.capabilities or {}
        audio = caps.get("audio") if isinstance(caps.get("audio"), dict) else None
        rows.append({"name": node.name, "online": node.online, "agent": caps.get("agent") or "", "audio": audio,
                     "gpu": caps.get("gpu") or "", "last_seen": node.last_seen,
                     "running": {k: bool(caps.get(k)) for k in ENGINES},
                     "settings": node_settings(node.desired), "models": caps.get("models") or {}})
    return rows


def downloading(row: dict, key: str):
    """None, or how far this node's background download of the engine's models is (0-100)."""
    models = row.get("models") or {}
    if not models.get("running"):
        return None
    pkg = ENGINES[key]["package"]
    pr = models.get("progress") or {}
    in_run = pkg in (pr.get("packages") or []) or not ((models.get("packages") or {}).get(pkg) or {}).get("installed", True)
    if not in_run:
        return None
    total = pr.get("bytes_total") or 0
    return round(100.0 * (pr.get("bytes_done") or 0) / total, 1) if total else 0.0


def status() -> dict:
    """For the panel: per engine, is it usable right now, and if not, what exactly to do."""
    rows = node_rows()
    out = {}
    for key, eng in ENGINES.items():
        installed = [r["name"] for r in rows if (r["audio"] or {}).get(key)]
        purpose = _purpose_for(key, None)
        online = [r["name"] for r in rows if r["online"] and (r["audio"] or {}).get(key) and r["settings"][purpose]]
        code = ""
        try:
            pick_node(key, rows=rows, purpose=purpose)
            message = ""
        except NodeAudioError as exc:
            message, code = str(exc), exc.code
        pct = next((d for d in (downloading(r, key) for r in rows if r["online"]) if d is not None), None)
        out[key] = {**{k: v for k, v in eng.items() if k != "kinds"}, "ready": bool(online), "installed_on": installed,
                    "online_on": online, "message": message, "code": code, "downloading": pct,
                    "enabled": any(r["settings"][purpose] for r in rows) if rows else True}
    return {"engines": out, "nodes": [{k: v for k, v in r.items() if k != "last_seen"} | {
        "last_seen": r["last_seen"].isoformat() if r["last_seen"] else None} for r in rows]}


def _gb(key):
    """حجمِ مدلِ موتور به گیگابایت."""
    return ENGINES[key]["gb"]


def pick_node(key: str, prefer: str = "", rows=None, purpose=None, allow_pending: bool = False,
              allow_offline: bool = False) -> str:
    """A node that is online, has this engine installed and switched on (for this purpose). Raises NodeAudioError
    saying what to do. allow_pending: a node still downloading the models is good enough (the job waits in the queue
    until the model is there - compute.claim keeps it back). allow_offline (صفِ ماندگار): no node is on right now but a
    registered node has the engine installed and switched on - return "" (= any such node) and let the job wait in the
    queue until one connects."""
    rows = rows if rows is not None else node_rows()
    eng = ENGINES[key]
    purpose = _purpose_for(key, purpose)
    ready = [r for r in rows if r["online"] and (r["audio"] or {}).get(key) and r["settings"][purpose]]
    if ready:
        names = [r["name"] for r in ready]
        return prefer if prefer in names else names[0]
    online = [r for r in rows if r["online"]]
    if online and not any(r["settings"][purpose] for r in online):
        raise NodeAudioError(OFF_MESSAGE[purpose], "disabled")
    pending = [r for r in online if r["settings"][purpose] and downloading(r, key) is not None]
    if pending:
        if allow_pending:
            return pending[0]["name"]
        raise NodeAudioError(
            f"مدل‌های {eng['label']} روی سرورِ پردازش ({pending[0]['name']}) در حالِ دانلود است "
            f"({downloading(pending[0], key):.0f}٪) و بعد از پایانِ دانلود آماده می‌شود.", "downloading")
    if not online:
        if allow_offline and any((r["audio"] or {}).get(key) and r["settings"][purpose] for r in rows):
            return ""
        seen = "، ".join(f"«{r['name']}»" for r in rows[:2]) or "هیچ سروری ثبت نشده"
        raise NodeAudioError(
            f"{eng['label']} ({eng['what']}) فقط روی سرورِ پردازش (کامپیوترِ گرافیکی) اجرا می‌شود و الان هیچ سرورِ "
            f"پردازشی روشن نیست ({seen}). آن کامپیوتر را روشن کنید؛ سرورِ پردازش خودش بالا می‌آید و کار همان‌جا ادامه پیدا می‌کند.", "offline")
    old = [r for r in online if r["audio"] is None]
    if old and len(old) == len(online):
        raise NodeAudioError(
            f"نسخهٔ عاملِ سرورِ پردازش ({old[0]['agent'] or '?'}) هنوز {eng['label']} را نمی‌شناسد. روی آن کامپیوتر پوشهٔ "
            "پردازش با روشن‌شدنِ دوباره خودش به‌روز می‌شود؛ یا در «سرورهای پردازش» دکمهٔ «به‌روزرسانی» را بزنید.", "old_agent")
    raise NodeAudioError(
        f"مدل‌های {eng['label']} ({eng['what']}) روی سرورِ پردازش ({online[0]['name']}) نصب نیست. در «سرورهای پردازش › "
        f"مدل‌های صدا» دکمهٔ «دانلود» را بزنید، یا بگذارید خودِ سرورِ پردازش دانلودِ خودکار را تمام کند "
        f"(حدود {_gb(key)} گیگابایت).", "missing")


def friendly(error: str) -> str:
    """خطای خامِ گره را به جملهٔ فارسیِ قابل‌فهم تبدیل می‌کند (مثلاً `MODELS_MISSING`)."""
    text = (error or "").strip()
    if "MODELS_MISSING" in text:
        return text.split("|", 1)[1].strip() if "|" in text else text
    from .voice_clone import friendly as clone_friendly

    return clone_friendly(text)


# ───────────────────────────── jobs

def enqueue(key: str, kind: str, payload: dict, files: dict | None = None, *, store=None, origin: str = "audio",
            timeout_s: int = 1200, prefer: str = "", dedupe: bool = True, priority: int = 60, purpose=None,
            allow_pending: bool = False, durable: bool = False):
    """durable=True (صفِ ماندگار): اگر هیچ سرورِ پردازشی روشن نیست کار در صف می‌ماند و با روشن شدنِ یکی اجرا می‌شود،
    به‌جای خطای «سرور روشن نیست». برای فراخوان‌هایی که خودشان وضعیتِ کار را دنبال می‌کنند (استودیوی صدا)."""
    from apps.compute import services as compute

    node = pick_node(key, prefer, purpose=purpose, allow_pending=allow_pending, allow_offline=durable)
    try:
        return compute.enqueue(kind, payload, files or {}, store=store, origin=origin, priority=priority,
                               timeout_s=timeout_s, node=node, dedupe=dedupe, require_online=not durable)
    except compute.ComputeUnavailable as exc:
        raise NodeAudioError(str(exc), "offline") from exc


#: شکل‌های صدایی که گره می‌فرستد؛ عاملِ ۲٫۵۹ موسیقی را فشرده (m4a) می‌فرستد، گفتار و نمونهٔ لحن WAV می‌مانند
AUDIO_SUFFIXES = (".wav", ".m4a", ".mp3", ".flac")


def output_file(job, suffix=AUDIO_SUFFIXES) -> Path | None:
    """فایلِ صوتیِ خروجیِ یک کارِ گره (با پسوندِ `suffix`: یک رشته یا چندتایی از رشته‌ها) یا None.
    اول فایلی که خودِ گره «primary» نامیده، بعد نامِ خواسته‌شده در payload، بعد بقیه؛ چون کارِ لحن‌دار نمونهٔ لحن (ref-tone.wav) را هم
    می‌فرستد و الفبایی اول است: پیش‌تر به‌جای متن همان نمونهٔ چندثانیه‌ای پخش می‌شد.
    """
    from apps.compute import services as compute

    wanted = [str(((job.result or {}).get("meta") or {}).get("primary") or ""), str((job.payload or {}).get("out") or "")]
    outs = sorted(job.outputs(), key=lambda o: (wanted.index(str(o.get("name"))) if str(o.get("name")) in wanted else
                                                9 if str(o.get("name", "")).lower().startswith("ref") else 5))
    for out in outs:
        if str(out.get("name", "")).lower().endswith(suffix):
            path = compute.output_path(job, out["name"])
            if path.is_file():
                return path
    return None


def run_and_wait(key: str, kind: str, payload: dict, files: dict | None = None, *, store=None, origin="audio",
                 wait_s: int = 1200, prefer: str = "", purpose=None, info: dict | None = None) -> Path:
    """Enqueue on a node with the engine and wait (Celery tasks, short web requests). Raises NodeAudioError.
    info: اگر داده شود، `info["job"]` کارِ تمام‌شده است (برای خواندنِ آنچه شنیده شد: listen.heard_of)."""
    from apps.compute import services as compute

    job = enqueue(key, kind, payload, files, store=store, origin=origin, timeout_s=wait_s, prefer=prefer, purpose=purpose)
    try:
        job = compute.wait(job, wait_s)
    except compute.ComputeError as exc:
        job.refresh_from_db()
        raise NodeAudioError(friendly(job.error or str(exc)), "failed") from exc
    if info is not None:
        info["job"] = job
    path = output_file(job)
    if path is None:
        raise NodeAudioError("سرورِ پردازش فایلِ صوتی برنگرداند.", "failed")
    return path


# ───────────────────────────── narration: MOSS as a voice engine (AudioEngine kind NODE_MOSS)

class NodeMossProvider(BaseTTSProvider):
    """Persian narration with MOSS-TTS on a processing node, in one of the default reference voices.
    A failure raises TTSError, so the admin's next engine (Edge, Piper) takes over - unlike a cloned voice."""

    name = "moss"
    is_local = True            # our own processing server: the text stays inside the company
    wait_s = 900
    tone_engine = "moss"

    def __init__(self, voice_id: str):
        """صدا را از شناسه (preset/moss) می‌گیرد و تنظیمات پیش‌فرضِ آن را می‌خواند."""
        self.voice = (voice_id or "arash").replace("preset:", "").replace("moss:", "")
        row = preset(self.voice) or {}
        self.processor = f"MOSS-TTS فارسی روی سرورِ پردازش — صدای «{row.get('name') or self.voice}» (Apache-2.0)"
        self._takes: dict[str, int] = {}

    def synthesize(self, text: str, out_path) -> Path:
        """متن را با MOSS روی گره به صدا تبدیل می‌کند و در `out_path` (`.wav`) می‌گذارد؛ ناموفق ⇒
        `NodeAudioError`.
        """
        out = Path(out_path).with_suffix(".wav")
        out.parent.mkdir(parents=True, exist_ok=True)
        takes = self._takes.get(text, 0)
        self._takes[text] = takes + 1
        rendered = self._pron(text, "moss")
        spoken = rendered.text if (rendered is not None and rendered.text.strip()) else text
        payload = {"text": spoken, "engine": "moss-fa", "voice": self.voice, "out": "speech.wav", "strict": True}
        check = listen.check_for(text, spoken, store=self.store, language=self.language)
        if check:
            payload["check"] = check                     # گوش: بگو، بشنو، اگر واژه‌ای غلط بود دوباره بگو
        payload.update(tone_payload(self.tone))          # لحن: پارامترهای نمونه‌برداری + مرجعِ هم‌لحن (گره اجرا می‌کند)
        if takes:
            payload["seed"] = 7919 * takes + len(text)      # a retake must be a different take
        files: dict = {}

        def make(seed):
            """یک گفتار با این دانه؛ خروجی: کارِ تمام‌شده (فایلش در `files`)."""
            info: dict = {}
            path = run_and_wait("moss", "voice.tts", {**payload, **({"seed": seed} if seed is not None else {})}, origin="narration",
                                wait_s=self.wait_s, purpose="speech", info=info)
            files[id(info.get("job"))] = (path, info.get("job"))
            return info.get("job")

        try:
            job = listen.without_stale_mistakes(make, payload.pop("seed", None), length=len(text))
        except NodeAudioError as exc:
            raise TTSError(str(exc)) from exc
        path = files[id(job)][0]
        self.last_heard = listen.heard_of(job)
        listen.remember(self.store, self.last_heard, context=text)
        shutil.copyfile(path, out)
        return _require_output(out, "MOSS-TTS")

    def describe(self) -> dict:
        """توصیفِ موتور (نام، مجوز Apache-2.0، تجاری‌بودن) برای رابط."""
        out = super().describe()
        out.update({"license": "Apache-2.0", "commercial": True})
        return out


def tone_payload(spec) -> dict:
    """بخشِ «لحن»ِ payloadِ کارِ `voice.tts` برای MOSS روی گره: دمای نمونه‌برداری، top_p، فاصلهٔ تکه‌ها و فیلترِ مرجعِ هم‌لحن.

    spec: `ToneSpec` یا None (خنثی ⇒ `{}` و کار دقیقاً مثلِ پیش از لحن است). گره فقط فیلترِ مرجع را از لیستِ سفید
    (`tone_dsp.safe_reference_filter`) می‌پذیرد؛ پردازشِ باقی‌مانده (سرعت، زیروبمی، روشنی، بلندی) بعد از دریافتِ فایل در سایت انجام می‌شود.
    """
    if spec is None or not getattr(spec, "active", False):
        return {}
    from . import tone as tone_mod
    from . import tone_dsp

    native = tone_mod.native_for("moss", spec).params
    out = {k: native[k] for k in ("temperature", "top_p", "gap") if k in native}
    out["tone"] = {"key": spec.key, "intensity": spec.intensity, "ref_filter": tone_dsp.reference_filter(spec)}
    return out


def moss_ready() -> tuple[bool, str]:
    """Readiness of the NODE_MOSS / NODE_SFX engine rows: a node is on and has the models."""
    try:
        pick_node("moss", purpose="speech")
        return True, ""
    except NodeAudioError as exc:
        return False, str(exc)


def sfx_ready() -> tuple[bool, str]:
    """`(آماده؟, پیام)`: آیا گره‌ای برای جلوه‌های صوتی در دسترس است؟"""
    try:
        pick_node("sfx", purpose="sfx")
        return True, ""
    except NodeAudioError as exc:
        return False, str(exc)
