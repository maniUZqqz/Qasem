#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""گفتار به متنِ دسته‌ای برای بررسیِ تلفظ؛ داخلِ محیطِ asr اجرا می‌شود.

Batch speech-to-text for the pronunciation check. Runs INSIDE the `asr` environment (venvs/asr), started by pron_jobs.py.

    pron_asr_worker.py --dir wavs/ --model-dir DIR --out hyps.json [--cpu-model-dir DIR]

Loads the Whisper model ONCE and transcribes every audio file in --dir (wav / mp3 / ogg / m4a - whatever faster-whisper decodes),
Persian, no timestamps, no prompt (a prompt would bias the recogniser towards the words we want to hear, which is exactly what the
check must not do). CUDA first, the CPU (int8, small model) when the card cannot be used - and the result says which. Licence: MIT.
"""
import argparse
import json
import os
import sys
import time

import asr_worker  # same folder: CUDA DLL paths


def load(model_dir, cpu_model_dir, device="auto", ctypes=("float16", "int8_float16")):
    """بارگذاری (متدِ «load»)

    ورودی: model_dir, cpu_model_dir, device='auto'؛ خروجی: tuple(5).
    """
    from faster_whisper import WhisperModel
    import ctranslate2

    asr_worker.add_cuda_dlls()
    reason = ""
    if device in ("auto", "cuda") and ctranslate2.get_cuda_device_count() > 0:
        for ctype in ctypes:
            try:
                return WhisperModel(model_dir, device="cuda", compute_type=ctype), "cuda", ctype, "", model_dir
            except Exception as e:  # noqa: BLE001
                reason = "CUDA could not be used: %s" % str(e)[:200]
    elif device == "auto":
        reason = "CTranslate2 sees no CUDA device"
    use = cpu_model_dir or model_dir
    return WhisperModel(use, device="cpu", compute_type="int8", cpu_threads=4), "cpu", "int8", reason, use


def serve(model, language):
    """گوشِ ماندگار (hear.Ear): هر خطِ ورودی یک فایل {"file", "language"} است و جوابش یک خط «HEARD {json}»؛ پایانِ ورودی ⇒ پایان.

    One JSON line in, one "HEARD {json}" line out, the model stays loaded between sentences."""
    for line in sys.stdin:
        try:
            row = json.loads(line)
            timed = {"word_timestamps": True} if row.get("words") else {"without_timestamps": True}
            segments, info = model.transcribe(row["file"], language=row.get("language") or language or None, beam_size=5, vad_filter=False,
                                              condition_on_previous_text=False, **timed)
            segments = list(segments)
            out = {"text": " ".join(s.text.strip() for s in segments).strip(), "duration": round(info.duration, 2)}
            if row.get("words"):                       # زمانِ هر واژه، برای زیرنویس (hear.Ear.clock)
                out["words"] = [{"w": w.word.strip(), "s": round(w.start, 2), "e": round(w.end, 2)} for s in segments for w in s.words or () if w.word.strip()]
        except Exception as e:  # noqa: BLE001 - one bad file must not end the service
            out = {"text": "", "error": str(e)[:200]}
        print("HEARD " + json.dumps(out), flush=True)


def main(argv=None):
    """کارگرِ ASR ارزیابیِ تلفظ: فایل‌ها را رونویسی و نتیجه را در خروجی می‌نویسد؛ کدِ خروج.

    ورودی: argv=None؛ خروجی: int.
    اثر جانبی: نوشتن/تغییرِ فایل یا پوشه.
    فراخوانی می‌کند: load.
    """
    ap = argparse.ArgumentParser()
    ap.add_argument("--serve", action="store_true", help="stay loaded and answer one JSON line per file on stdin (hear.py)")
    ap.add_argument("--dir")
    ap.add_argument("--model-dir", required=True)
    ap.add_argument("--cpu-model-dir", default=None)
    ap.add_argument("--out")
    ap.add_argument("--language", default="fa")
    ap.add_argument("--device", default="auto")
    args = ap.parse_args(argv)
    t0 = time.time()
    if args.serve:
        # beside the speech engine on a 12 GB card: the small precision first (about 1 GB instead of 1.7)
        model, device, compute, _reason, _used = load(args.model_dir, args.cpu_model_dir, args.device, ctypes=("int8_float16", "float16"))
        print("READY %s %s %.1fs" % (device, compute, time.time() - t0), flush=True)
        serve(model, args.language)
        return 0
    if not args.dir or not args.out:
        ap.error("--dir and --out are required")
    model, device, compute, reason, used = load(args.model_dir, args.cpu_model_dir, args.device)
    load_s = time.time() - t0
    names = sorted(n for n in os.listdir(args.dir) if n.lower().endswith((".wav", ".mp3", ".ogg", ".m4a", ".flac")))
    results = {}
    for i, name in enumerate(names):
        t1 = time.time()
        try:
            segments, info = model.transcribe(os.path.join(args.dir, name), language=args.language or None, beam_size=5,
                                              vad_filter=False, condition_on_previous_text=False, without_timestamps=True)
            text = " ".join(s.text.strip() for s in segments).strip()
            results[name] = {"text": text, "seconds": round(time.time() - t1, 2), "duration": round(info.duration, 2)}
        except Exception as e:  # noqa: BLE001
            results[name] = {"text": "", "error": str(e)[:200]}
        if i % 10 == 0:
            print("ASR %d/%d" % (i + 1, len(names)), flush=True)
    out = {"model": os.path.basename(used.rstrip("/\\")), "device": device, "compute_type": compute, "fallback_reason": reason,
           "load_seconds": round(load_s, 1), "seconds": round(time.time() - t0, 1), "results": results}
    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False)
    print("RESULT " + json.dumps({k: out[k] for k in ("device", "compute_type", "model", "seconds")}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
