"""طرحِ آزمونِ لحن برای سرورِ پردازش و گزارشِ عینیِ نتیجه — دو مرحله با همان کدِ تولیدی.

Tone check of the processing node, in two steps that both use the production tone code:

1. `plan`  — writes the plan for `processing/audio/tone_probe.py` (text, voice, and per tone the MOSS sampling parameters and the
   whitelisted reference filter). Run on the site/stage:

       cd backend && ../venv/bin/python -X utf8 tools/tone_node_plan.py plan --out plan.json [--tones neutral,excited,...] [--text "..."]

2. `report` — takes the folder of `<tone>.wav` files that came back from the node, applies the site-side post-processing exactly as
   `studio.store_file` does for a MOSS take, measures pitch / rate / brightness / loudness BEFORE and AFTER, and prints the verdict
   (`tone_measure.verify`) as JSON:

       cd backend && ../venv/bin/python -X utf8 tools/tone_node_plan.py report --dir /path/to/node-out --out report.json

`--engine piper` (۱۲/۱۳): the same two steps for Piper (the voice kit's offline engine on a node without MOSS). `plan` loads the Piper
voice on the site and asks the production `PiperProvider` for the exact `SynthesisConfig` (length/noise scale) and sentence pause of
every tone; `report` applies the remaining tone processing exactly as `PiperProvider._apply_tone` does.

Nothing here talks to the database or the network.
"""
import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

DEFAULT_TEXT = "سلام! محصول تازهٔ ما همین امروز رسیده و می‌توانید با ارسال رایگان سفارش بدهید."
DEFAULT_TONES = "neutral,excited,empathetic_sad,calm_assured"


def _setup():
    """جنگو را (فقط برای ماژول‌های صدا) آماده می‌کند."""
    import django

    django.setup()


def _piper_rows(args, keys):
    """برای هر لحن، پیکربندیِ دقیقِ Piper را از خودِ `PiperProvider` (کدِ تولیدی) می‌گیرد: length/noise scale و مکثِ بینِ جمله‌ها.

    ورودی: args (`piper_voice`, `intensity`)، keys (کلیدِ لحن‌ها). خروجی: (ردیف‌ها، متنِ نرمال‌شدهٔ Piper، نامِ صدا).
    اثرِ جانبی: مدلِ Piper را روی همین رایانه بار می‌کند (CPU)."""
    from services.audio import tone as tone_mod
    from services.audio.tts import PiperProvider, _normalise_persian

    prov = PiperProvider(args.piper_voice)
    voice = prov._load()
    rows = []
    for key in keys:
        spec = tone_mod.ToneSpec(key, args.intensity)
        spec.validate()
        prov.set_tone(spec)
        cfg = prov._config(voice)
        silence = float(prov._native().params.get("sentence_silence") or prov.options.get("sentence_silence", 0.25))
        rows.append({"key": key, "length_scale": cfg.length_scale, "noise_scale": cfg.noise_scale,
                     "noise_w_scale": cfg.noise_w_scale, "sentence_silence": silence})
    return rows, _normalise_persian(args.text), prov.voice


def cmd_plan(args):
    """`plan.json` را برای تونِ‌های خواسته می‌نویسد (MOSS: پارامترهای نمونه‌برداری و فیلترِ مرجع؛ Piper: SynthesisConfig و مکث)."""
    _setup()
    from services.audio import node_audio, tone as tone_mod

    if args.engine == "piper":
        keys = [k.strip() for k in args.tones.split(",") if k.strip()]
        rows, spoken, voice = _piper_rows(args, keys)
        plan = {"engine": "piper", "text": args.text, "text_piper": spoken, "voice": voice, "intensity": args.intensity, "tones": rows}
        Path(args.out).write_text(json.dumps(plan, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"plan written: {args.out} ({len(rows)} tones, piper)")
        return
    rows = []
    for key in [k.strip() for k in args.tones.split(",") if k.strip()]:
        spec = tone_mod.ToneSpec(key, args.intensity)
        spec.validate()
        row = {"key": key}
        row.update({k: v for k, v in node_audio.tone_payload(spec).items() if k != "tone"})
        row["ref_filter"] = (node_audio.tone_payload(spec).get("tone") or {}).get("ref_filter", "")
        rows.append(row)
    plan = {"engine": "moss", "text": args.text, "voice": args.voice, "seed": args.seed, "intensity": args.intensity, "tones": rows}
    Path(args.out).write_text(json.dumps(plan, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"plan written: {args.out} ({len(rows)} tones)")


def cmd_report(args):
    """فایل‌های برگشته از گره را پس‌پردازش و اندازه‌گیری و با `verify` قضاوت می‌کند."""
    _setup()
    from services.audio import tone as tone_mod, tone_dsp, tone_measure

    folder = Path(args.dir)
    plan = json.loads((folder / "plan.json").read_text(encoding="utf-8")) if (folder / "plan.json").is_file() else {}
    intensity = args.intensity or plan.get("intensity") or "high"
    engine = args.engine or plan.get("engine") or "moss"
    base = {"sentence_silence": 0.25} if engine == "piper" else None        # همان `PiperProvider._tone_base` با گزینهٔ پیش‌فرض
    raw, final, specs, files = {}, {}, {}, {}
    out_dir = Path(args.out_dir or folder / "final")
    out_dir.mkdir(parents=True, exist_ok=True)
    for wav in sorted(folder.glob("*.wav")):
        key = wav.stem
        if key.startswith("ref-") or key not in tone_mod.TONES:
            continue
        spec = tone_mod.ToneSpec(key, intensity)
        specs[key] = spec
        raw[key] = tone_measure.measure(wav)
        done = tone_dsp.apply(wav, out_dir / f"{key}.wav", spec, tone_mod.native_for(engine, spec, base=base), use_pitch=True)
        final[key] = tone_measure.measure(done)
        final[key]["lufs"] = tone_measure.lufs(done)
        raw[key]["lufs"] = tone_measure.lufs(wav)
        files[key] = str(done)
    report = {"engine": engine, "intensity": intensity, "raw_engine": raw, "after_site_processing": final, "files": files,
              "verdict_raw": tone_measure.verify(raw, specs=specs), "verdict_final": tone_measure.verify(final, specs=specs)}
    text = json.dumps(report, ensure_ascii=False, indent=1)
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
    print(text)


def main():
    """نقطهٔ ورودیِ خط فرمان."""
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("plan")
    p.add_argument("--out", required=True)
    p.add_argument("--tones", default=DEFAULT_TONES)
    p.add_argument("--text", default=DEFAULT_TEXT)
    p.add_argument("--voice", default="mana")
    p.add_argument("--intensity", default="high")
    p.add_argument("--seed", type=int, default=7)
    p.add_argument("--engine", default="moss", choices=("moss", "piper"))
    p.add_argument("--piper-voice", default="fa_IR-gyro-medium")
    p.set_defaults(fn=cmd_plan)
    r = sub.add_parser("report")
    r.add_argument("--dir", required=True)
    r.add_argument("--out", default="")
    r.add_argument("--out-dir", default="")
    r.add_argument("--intensity", default="")
    r.add_argument("--engine", default="", help="خالی ⇒ از plan.json (پیش‌فرض moss)")
    r.set_defaults(fn=cmd_report)
    args = ap.parse_args()
    args.fn(args)


if __name__ == "__main__":
    main()
