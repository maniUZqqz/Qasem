"""آزمونِ لحن روی خودِ سرورِ پردازش: یک جمله را با MOSS در چند لحن می‌سازد و فایل‌ها را کنارِ `probe.json` می‌گذارد.

Tone probe for the processing node: the same Persian sentence, several tones, one model load.

    venvs\\moss-tts\\Scripts\\python.exe audio\\tone_probe.py --home C:\\NM-Server\\node-data --plan plan.json --out C:\\NM-Server\\voicech\\out [--fake]

`plan.json` is written on the site by `backend/tools/tone_node_plan.py` from the REAL tone code (so the node and the site cannot disagree):

    {"text": "...", "voice": "mana", "seed": 7, "tones": [{"key": "excited", "temperature": 0.9, "top_p": 0.65, "gap": 0.2, "ref_filter": "atempo=1.06,..."}, ...]}

What this does per tone (exactly what `agent.h_moss_tts` does for a real job): builds the tone's reference clip from the neutral
reference with the whitelisted ffmpeg filter (never touching the pitch), then runs the MOSS worker with the tone's sampling
parameters. The site-side post-processing (rate, pitch, brightness, loudness) is NOT applied here: it runs on the site when the file
comes back (`services/audio/tone_dsp.py`), so the files from this probe are the «raw engine» take of every tone; the report on the
site measures them before and after that step.

`--fake` exercises the whole script without models (a sine wave per tone): for a smoke check of the plan format on any computer.

`--engine piper` (۱۲/۱۳): the same check with Piper (the voice kit's offline engine, `voice.tts` without MOSS) — for a node where MOSS is
not installed yet. The plan (``tone_node_plan.py plan --engine piper``) carries, per tone, the exact `SynthesisConfig` the site's
`PiperProvider` would use (length/noise scale) and the pause between sentences; this script only needs `piper-tts` and the voice file:

    python audio\\tone_probe.py --engine piper --voice-model C:\\path\\fa_IR-gyro-medium.onnx --plan plan.json --out C:\\NM-Server\\voicech\\out
"""
import argparse
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

#: همان لیستِ سفیدِ agent.TONE_REF_FILTERS؛ فیلتر با هر نامِ دیگر رد می‌شود
ALLOWED = ("atempo", "highshelf", "lowshelf", "volume", "acompressor")


def safe_filter(flt):
    """فیلترِ ffmpegِ مرجع را فقط اگر از نام‌های مجاز و نویسه‌های بی‌خطر باشد برمی‌گرداند؛ وگرنه ''."""
    import re

    flt = str(flt or "").strip()
    if not flt or not re.match(r"^[A-Za-z0-9=:.,\-+_ ]{1,400}$", flt):
        return ""
    return flt if all(p.split("=", 1)[0].strip() in ALLOWED for p in flt.split(",")) else ""


def find_ffmpeg(home):
    """ffmpeg این رایانه: NM_FFMPEG، PATH، یا ffmpegِ کیتِ ویدیو در پوشهٔ داده؛ نبود ⇒ None."""
    import shutil

    env = (os.environ.get("NM_FFMPEG") or "").strip().strip('"')
    if env and os.path.isfile(env):
        return env
    found = shutil.which("ffmpeg")
    if found:
        return found
    cand = os.path.join(home, "tools", "PersianAiKit", "Video", "tools", "ffmpeg", "bin", "ffmpeg.exe")
    return cand if os.path.isfile(cand) else None


def kit_reference(home, voice):
    """مسیرِ فایلِ مرجعِ صدای `voice` از `voices.json` کیتِ صدا؛ نبود ⇒ None."""
    folder = os.path.join(home, "tools", "PersianAiKit", "Voice", "voice", "voices")
    try:
        rows = json.load(open(os.path.join(folder, "voices.json"), encoding="utf-8"))
    except (OSError, ValueError):
        return None
    for row in rows:
        if isinstance(row, dict) and row.get("id") == voice and row.get("file"):
            path = os.path.join(folder, row["file"])
            return path if os.path.isfile(path) else None
    return None


def build_reference(ffmpeg, ref, flt, dest):
    """مرجعِ هم‌لحن را با فیلترِ مجاز می‌سازد؛ هر مشکلی ⇒ همان مرجعِ اصلی."""
    flt = safe_filter(flt)
    if not flt or not ffmpeg:
        return ref
    r = subprocess.run([ffmpeg, "-nostdin", "-y", "-v", "error", "-i", ref, "-af", flt, "-ar", "24000", "-ac", "1", dest],
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL, timeout=120)
    return dest if r.returncode == 0 and os.path.isfile(dest) and os.path.getsize(dest) > 1000 else ref


def run_piper(args, plan):
    """همان گفتار با Piper در هر لحن (همان کاری که `PiperProvider.synthesize` در سایت می‌کند: یک تکه برای هر جمله، مکثِ لحن بینِ
    جمله‌ها و نفسِ پایانی). ورودی: args (`voice_model`, `out`)، plan (`text_piper`/`text`، و برای هر لحن length/noise scale و مکث).
    خروجی: گزارشِ dict؛ اثرِ جانبی: `<out>\\<tone>.wav`."""
    import wave

    from piper import PiperVoice, SynthesisConfig

    t0 = time.time()
    voice = PiperVoice.load(args.voice_model)
    report = {"engine": "piper", "device": "cpu (onnxruntime)", "load_seconds": round(time.time() - t0, 1),
              "voice": os.path.basename(args.voice_model), "text": plan["text"], "tones": []}
    text = plan.get("text_piper") or plan["text"]
    for row in plan["tones"]:
        key = row["key"]
        cfg = SynthesisConfig(length_scale=row.get("length_scale"), noise_scale=row.get("noise_scale"), noise_w_scale=row.get("noise_w_scale"))
        silence = float(row.get("sentence_silence") or 0.25)
        dest = os.path.join(args.out, "%s.wav" % key)
        t1 = time.time()
        with wave.open(dest, "wb") as handle:
            first, last = True, None
            for chunk in voice.synthesize(text, syn_config=cfg):
                if first:
                    handle.setframerate(chunk.sample_rate)
                    handle.setsampwidth(chunk.sample_width)
                    handle.setnchannels(chunk.sample_channels)
                    first = False
                else:
                    handle.writeframes(b"\x00" * int(chunk.sample_rate * silence) * chunk.sample_width * chunk.sample_channels)
                handle.writeframes(chunk.audio_int16_bytes)
                last = chunk
            if last is not None:
                handle.writeframes(b"\x00" * int(last.sample_rate * max(0.3, silence)) * last.sample_width * last.sample_channels)
        report["tones"].append({"key": key, "took": round(time.time() - t1, 2), "length_scale": row.get("length_scale"),
                                "noise_scale": row.get("noise_scale"), "sentence_silence": silence})
        print("%s ok %.1fs" % (key, time.time() - t1), flush=True)
    return report


def main():
    """طرح را می‌خواند، مدل را یک‌بار بار می‌کند و هر لحن را می‌سازد؛ خروجی: `<out>\\<tone>.wav` و `probe.json`."""
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--home", default=os.environ.get("NM_DATA") or os.path.dirname(HERE))
    ap.add_argument("--plan", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--fake", action="store_true")
    ap.add_argument("--engine", default="moss", choices=("moss", "piper"))
    ap.add_argument("--voice-model", default="", help="فایلِ .onnxِ صدای Piper (فقط با --engine piper)")
    args = ap.parse_args()
    plan = json.load(open(args.plan, encoding="utf-8"))
    os.makedirs(args.out, exist_ok=True)
    if args.engine == "piper":
        report = run_piper(args, plan)
        json.dump(report, open(os.path.join(args.out, "probe.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print("DONE", flush=True)
        return
    from moss_tts_server import MossTTS

    worker = MossTTS(args)
    t0 = time.time()
    if args.fake:
        worker.device = "fake"
    else:
        worker.load(args)
    worker.status = "ready"
    load_s = round(time.time() - t0, 1)
    ffmpeg = find_ffmpeg(args.home)
    voice = plan.get("voice") or "mana"
    ref0 = kit_reference(args.home, voice) or (os.path.join(args.home, "models", "moss-tts", "persian-lora", "ref.wav") if voice == "lora" else None)
    if not ref0 and not args.fake:
        sys.exit("reference voice '%s' not found under %s" % (voice, args.home))
    if args.fake and not ref0:
        from _common import fake_tone, write_wav

        ref0 = os.path.join(args.out, "ref-fake.wav")
        write_wav(ref0, fake_tone(2.0, 24000), 24000)
    report = {"device": worker.device, "load_seconds": load_s, "voice": voice, "text": plan["text"], "ffmpeg": ffmpeg, "tones": []}
    for row in plan["tones"]:
        key = row["key"]
        ref = build_reference(ffmpeg, ref0, row.get("ref_filter"), os.path.join(args.out, "ref-%s.wav" % key))
        body = {"text": plan["text"], "reference": ref, "out": os.path.join(args.out, "%s.wav" % key), "seed": plan.get("seed", 7)}
        for k in ("temperature", "top_p", "top_k", "repetition_penalty", "gap"):
            if row.get(k) not in (None, ""):
                body[k] = row[k]
        t1 = time.time()
        res = worker.fake_run(body) if args.fake else worker.run(body)
        report["tones"].append({"key": key, "seconds": res.get("seconds"), "took": round(time.time() - t1, 1), "ref_filter": row.get("ref_filter") or "",
                                "reference_changed": ref != ref0, "temperature": body.get("temperature"), "top_p": body.get("top_p"), "gap": body.get("gap")})
        print("%s ok %.1fs" % (key, time.time() - t1), flush=True)
    json.dump(report, open(os.path.join(args.out, "probe.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("DONE", flush=True)


if __name__ == "__main__":
    main()
