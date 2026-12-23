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

۱۲/۲۰ (دورِ دوم): `plan --intensities medium,high` هر لحن را در چند شدت در یک طرح می‌گذارد (ردیفِ `id` = «لحن@شدت»؛ خنثی یک بار) و
`report` هر شدت را جدا با خنثی مقایسه می‌کند (`verdict_final[شدت]`، و `ok` = همه قبول).

۱۲/۲۲: `report --engine clone_moss` مسیرِ صدای کلون‌شده را می‌سنجد (زیروبمی دست نمی‌خورد و سنجیده نمی‌شود) و `summary` چند گزارش (صدا، جمله و seedهای
مختلف) را یک‌جا می‌کند: میانه، کمینه و بیشینهٔ هر محور و «چند اجرا از چند اجرا قبول»؛ حکم روی میانه است چون یک اجرای MOSS به‌تنهایی پراکنده است:

       ... tools/tone_node_plan.py summary --reports r1.json r2.json ... --out summary.json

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
    levels = [x.strip() for x in (args.intensities or args.intensity).split(",") if x.strip()]
    multi = len(levels) > 1
    for key in [k.strip() for k in args.tones.split(",") if k.strip()]:
        for level in (levels[:1] if key == tone_mod.NEUTRAL else levels):
            spec = tone_mod.ToneSpec(key, level)
            spec.validate()
            row = {"key": key, "intensity": level, "id": key if (key == tone_mod.NEUTRAL or not multi) else f"{key}@{level}"}
            row.update({k: v for k, v in node_audio.tone_payload(spec).items() if k != "tone"})
            row["ref_filter"] = (node_audio.tone_payload(spec).get("tone") or {}).get("ref_filter", "")
            rows.append(row)
            if key == tone_mod.NEUTRAL:              # پایهٔ مقایسه: میانهٔ چند اجرای خنثی با seedهای مختلف
                rows += [{**row, "id": f"{row['id']}#{n + 1}", "seed": args.seed + 97 * n} for n in range(1, max(1, getattr(args, "neutral_takes", 1)))]
    plan = {"engine": "moss", "text": args.text, "voice": args.voice, "seed": args.seed, "intensity": levels[0] if not multi else "",
            "intensities": levels, "tones": rows}
    Path(args.out).write_text(json.dumps(plan, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"plan written: {args.out} ({len(rows)} tones)")


def by_intensity(specs: dict) -> dict:
    """شناسهٔ ردیف‌ها را بر پایهٔ شدت گروه می‌کند؛ ردیفِ خنثی در همهٔ گروه‌ها (پایهٔ مقایسه) با کلیدِ «neutral» می‌آید.

    ورودی: {id: ToneSpec}. خروجی: {شدت: {کلید در verify: id}}."""
    from services.audio import tone as tone_mod

    neutral = [rid for rid, sp in specs.items() if sp.key == tone_mod.NEUTRAL]
    groups: dict = {}
    for rid, sp in specs.items():
        if sp.key == tone_mod.NEUTRAL:
            continue
        groups.setdefault(sp.intensity, {})[rid] = rid
    for g in groups.values():
        if neutral:
            g[tone_mod.NEUTRAL] = neutral[0]
    return groups


def neutral_median(data: dict, specs: dict) -> dict:
    """`data` (اندازه‌های هر ردیف) با ردیفِ خنثای اول = میانهٔ همهٔ اجراهای خنثی (`neutral`، `neutral#2`…). یک اجرای خنثای MOSS خودش پراکنده است.

    ورودی: {id: اندازه‌ها} و {id: ToneSpec}؛ خروجی: رونوشتِ تازه (ورودی دست نمی‌خورد). با یک اجرای خنثی همان داده برمی‌گردد."""
    from statistics import median

    from services.audio import tone as tone_mod

    ids = [r for r, sp in specs.items() if sp.key == tone_mod.NEUTRAL and r in data and not data[r].get("error")]
    if len(ids) < 2:
        return data
    keys = [k for k, v in data[ids[0]].items() if isinstance(v, (int, float))]
    return {**data, ids[0]: {k: median(data[r][k] for r in ids if data[r].get(k) is not None) for k in keys} | {"takes": len(ids)}}


def pick(data: dict, ids: dict) -> dict:
    """از `data` (بر پایهٔ id) زیرمجموعهٔ یک گروه را با کلیدِ مقایسه برمی‌گرداند."""
    return {name: data[rid] for name, rid in ids.items() if rid in data}


def cmd_report(args):
    """فایل‌های برگشته از گره را پس‌پردازش و اندازه‌گیری و با `verify` قضاوت می‌کند."""
    _setup()
    from services.audio import tone as tone_mod, tone_dsp, tone_measure

    folder = Path(args.dir)
    plan_path = Path(args.plan) if getattr(args, "plan", "") else folder / "plan.json"
    plan = json.loads(plan_path.read_text(encoding="utf-8")) if plan_path.is_file() else {}
    intensity = args.intensity or plan.get("intensity") or "high"
    engine = args.engine or plan.get("engine") or "moss"
    clone = engine.startswith("clone")
    skip = ("pitch",) if clone else ()
    base = {"sentence_silence": 0.25} if engine == "piper" else None        # همان `PiperProvider._tone_base` با گزینهٔ پیش‌فرض
    rows = {r.get("id") or r["key"]: r for r in plan.get("tones", []) if isinstance(r, dict) and r.get("key")}
    raw, final, specs, files = {}, {}, {}, {}
    out_dir = Path(args.out_dir or folder / "final")
    out_dir.mkdir(parents=True, exist_ok=True)
    for wav in sorted([*folder.glob("*.wav"), *folder.glob("*.flac")]):
        rid = wav.stem
        row = rows.get(rid) or dict(zip(("key", "intensity"), rid.split("@", 1)))     # بدونِ plan.json: نامِ فایل «لحن@شدت»
        key = row["key"]
        if rid.startswith("ref-") or key not in tone_mod.TONES:
            continue
        spec = tone_mod.ToneSpec(key, row.get("intensity") or intensity)
        specs[rid] = spec
        raw[rid] = tone_measure.measure(wav)
        done = tone_dsp.apply(wav, out_dir / f"{rid}.wav", spec, tone_mod.native_for(engine, spec, base=base), use_pitch=not clone,
                              text=plan.get("text") or "")
        final[rid] = tone_measure.measure(done)
        final[rid]["lufs"] = tone_measure.lufs(done)
        raw[rid]["lufs"] = tone_measure.lufs(wav)
        files[rid] = str(done)
    report = {"engine": engine, "intensity": intensity, "raw_engine": raw, "after_site_processing": final, "files": files}
    groups = by_intensity(specs)
    raw_n, final_n = neutral_median(raw, specs), neutral_median(final, specs)
    report["verdict_raw"] = {lvl: tone_measure.verify(pick(raw_n, ids), specs=pick(specs, ids), skip=skip) for lvl, ids in groups.items()}
    report["verdict_final"] = {lvl: tone_measure.verify(pick(final_n, ids), specs=pick(specs, ids), skip=skip) for lvl, ids in groups.items()}
    report["ok"] = all(v.get("ok") for v in report["verdict_final"].values()) if groups else False
    if len(groups) == 1:                                      # شکلِ قدیمیِ گزارش برای یک شدت (سازگاری با گزارش‌های ۱۲/۱۳)
        only = next(iter(groups))
        report["verdict_raw"], report["verdict_final"] = report["verdict_raw"][only], report["verdict_final"][only]
    text = json.dumps(report, ensure_ascii=False, indent=1)
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
    print(text)


AXES = {"pitch": ("expected_st", "measured_st"), "rate": ("expected_pct", "measured_pct"), "bright": ("expected_db", "measured_tilt_db")}


def summarise(reports: list[dict], *, fraction: float = 0.25) -> dict:
    """چند گزارشِ `report` ⇒ برای هر «لحن@شدت» و هر محور: اسمی، میانه، کمینه، بیشینه، تعدادِ اجرای قبول و حکم روی میانه.

    حکمِ محور: میانه هم‌جهت و دست‌کم `fraction` از اندازهٔ اسمی. خروجی: {"ok", "takes", "rows": {id: {"ok", "axes": {...}}}}. بی‌اثرِ جانبی."""
    from statistics import median

    got: dict = {}
    for rep in reports:
        final = rep.get("verdict_final") or {}
        groups = [final] if "tones" in final else list(final.values())
        for g in groups:
            for rid, t in (g.get("tones") or {}).items():
                for axis, c in (t.get("checks") or {}).items():
                    exp, meas = AXES[axis]
                    got.setdefault(rid, {}).setdefault(axis, {"nominal": c[exp], "values": [], "passed": 0})
                    got[rid][axis]["values"].append(c[meas])
                    got[rid][axis]["passed"] += bool(c["ok"])
    rows = {}
    for rid, axes in sorted(got.items()):
        out = {}
        for axis, a in axes.items():
            mid = round(median(a["values"]), 2)
            ok = mid * a["nominal"] > 0 and abs(mid) >= fraction * abs(a["nominal"])
            out[axis] = {"nominal": a["nominal"], "median": mid, "min": min(a["values"]), "max": max(a["values"]),
                         "passed": a["passed"], "takes": len(a["values"]), "ok": ok}
        rows[rid] = {"ok": all(x["ok"] for x in out.values()), "axes": out}
    return {"ok": bool(rows) and all(r["ok"] for r in rows.values()), "reports": len(reports), "rows": rows}


def cmd_summary(args):
    """گزارش‌های `--reports` را می‌خواند، `summarise` می‌کند، می‌نویسد و چاپ می‌کند."""
    data = summarise([json.loads(Path(p).read_text(encoding="utf-8")) for p in args.reports])
    text = json.dumps(data, ensure_ascii=False, indent=1)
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
    p.add_argument("--intensities", default="", help="چند شدت با ویرگول (مثلاً medium,high)؛ هر لحن در هر شدت یک ردیف با id «لحن@شدت»")
    p.add_argument("--seed", type=int, default=7)
    p.add_argument("--neutral-takes", type=int, default=1, help="چند اجرای خنثی با seedهای مختلف؛ گزارش با میانهٔ آن‌ها مقایسه می‌کند")
    p.add_argument("--engine", default="moss", choices=("moss", "piper"))
    p.add_argument("--piper-voice", default="fa_IR-gyro-medium")
    p.set_defaults(fn=cmd_plan)
    r = sub.add_parser("report")
    r.add_argument("--dir", required=True)
    r.add_argument("--out", default="")
    r.add_argument("--out-dir", default="")
    r.add_argument("--plan", default="", help="مسیرِ plan.json (پیش‌فرض: کنارِ فایل‌ها در --dir)")
    r.add_argument("--intensity", default="")
    r.add_argument("--engine", default="", help="خالی ⇒ از plan.json (پیش‌فرض moss)")
    r.set_defaults(fn=cmd_report)
    s = sub.add_parser("summary")
    s.add_argument("--reports", nargs="+", required=True)
    s.add_argument("--out", default="")
    s.set_defaults(fn=cmd_summary)
    args = ap.parse_args()
    args.fn(args)


if __name__ == "__main__":
    main()
