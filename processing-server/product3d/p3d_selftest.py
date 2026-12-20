#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""آزمونِ خودکارِ «مدل سه‌بعدی از عکس محصول» روی سرورِ پردازش.

دو حالت:
  --env <DATA> [--hunyuan]   سنجشِ محیط (کد خروج ۰ = درست): torch کارت گرافیک را می‌بیند، موتورِ TripoSR (و در صورتِ --hunyuan:
                             لولهٔ شکلِ Hunyuan3D-2) import می‌شود، Blender در جای خود است. برای نصبِ خودکار (requirements.d) هم به کار می‌رود.
  --make-photo <مسیر>        عکسِ ساختگیِ بطری برای آزمونِ خودکارِ product3d.selftest (product3d_jobs.run_selftest).

Environment / selftest of the product-photo-to-3D feature. Python 3.8+.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def env_check(data, hunyuan=False):
    """محیط را می‌سنجد و گزارشِ JSON چاپ می‌کند. ورودی: data (پوشهٔ دادهٔ نود)، hunyuan. خروجی: کد خروج (۰ = درست)."""
    out = {"ok": False}
    try:
        import torch
        out["torch"] = torch.__version__
        out["cuda"] = bool(torch.cuda.is_available())
        out["gpu"] = torch.cuda.get_device_name(0) if out["cuda"] else ""
        if not out["cuda"]:
            raise RuntimeError("torch does not see the NVIDIA card")
        sys.path.insert(0, os.path.join(data, "vendor", "triposr"))
        import tsr.system  # noqa: F401
        out["triposr"] = True
        if hunyuan:
            sys.path.insert(0, os.path.join(data, "vendor", "hunyuan3d"))
            from hy3dgen.shapegen import Hunyuan3DDiTFlowMatchingPipeline  # noqa: F401
            out["hunyuan"] = True
        out["ok"] = True
    except Exception as exc:  # noqa: BLE001
        out["error"] = "%s: %s" % (type(exc).__name__, str(exc)[:300])
    print(json.dumps(out))
    return 0 if out["ok"] else 1


def make_photo(path):
    """عکسِ بریدهٔ بطریِ ساختگی را (با پس‌زمینهٔ سفیدِ کدر، تا حذفِ پس‌زمینه هم آزموده شود) در path می‌نویسد. ورودی: path. خروجی: کد خروج."""
    sys.path.insert(0, HERE)
    import p3d_synth
    v, f, _c = p3d_synth.make_bottle(noise=0.0, floater=False, hole=False)
    p3d_synth.make_photo(path, v, f, with_alpha=False)
    return 0


def main(argv=None):
    """نقطهٔ ورود خط فرمان. ورودی: argv. خروجی: کد خروج."""
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) >= 2 and args[0] == "--env":
        return env_check(args[1], "--hunyuan" in args)
    if len(args) >= 2 and args[0] == "--make-photo":
        return make_photo(args[1])
    print("usage: p3d_selftest.py --env <DATA> [--hunyuan] | --make-photo <path>")
    return 2


if __name__ == "__main__":
    sys.exit(main())
