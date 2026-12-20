#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""موتورِ تصویر←سه‌بعدی (یک فرایندِ جدا با پایتونِ محیطِ venvs/product3d؛ روی کارت گرافیک).

    python p3d_infer.py --engine triposr|hunyuan|synthetic --image cut.png --out raw.ply --data <DATA> [--quality draft|standard|high] [--seed N]

موتورها:
  triposr    TripoSR (MIT؛ Stability AI + Tripo). پیش‌فرض. سریع (چند ثانیه روی RTX 3060)، رنگِ رأس هم می‌دهد؛ شکل کمی نرم/حبابی.
  hunyuan    Hunyuan3D-2 mini (جامعهٔ Tencent؛ شرطِ قلمرو: اتحادیهٔ اروپا/بریتانیا/کرهٔ جنوبی خارج‌اند). جایگزین. شکلِ تیزتر و دقیق‌تر؛ بی‌رنگ
             (رنگ را مرحلهٔ بعد از عکس می‌پزد).
  synthetic  بطریِ ساختگی برای آزمونِ لوله (بی‌GPU و بی‌مدل).

خروجی‌ها روی stdout: «NMPROGRESS <کسر> <پیام>»، در پایان «NMRESULT {json}» یا «NMERROR {json}».
خروجیِ مش: PLY دودویی با رنگِ رأس (در صورتِ وجود). جهتِ مش هرچه موتور بدهد می‌ماند؛ جهت‌یابی کارِ مرحلهٔ بعد است.

Image-to-3D engines in their own process (CUDA torch). stdout protocol: NMPROGRESS / NMRESULT / NMERROR.
"""
import argparse
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

#: کیفیتِ ساخت ← تنظیمِ هر موتور
QUALITY = {
    "draft": {"mc": 192, "steps": 20, "octree": 256, "chunks": 20000},
    "standard": {"mc": 256, "steps": 30, "octree": 320, "chunks": 20000},
    "high": {"mc": 320, "steps": 50, "octree": 384, "chunks": 16000},
}


def say(frac, msg):
    """پیشرفت را چاپ می‌کند (NMPROGRESS). ورودی: کسر ۰..۱، پیام."""
    print("NMPROGRESS %.3f %s" % (frac, msg), flush=True)


def fail(code, message):
    """خطا را چاپ می‌کند و با کدِ ۱ خارج می‌شود (NMERROR). ورودی: کد، پیام."""
    print("NMERROR " + json.dumps({"code": code, "message": message}), flush=True)
    sys.exit(1)


def free_cuda():
    """حافظهٔ کشِ CUDA را آزاد می‌کند (پس از هر موتور). اثر جانبی: gc و empty_cache."""
    try:
        import gc
        import torch
        gc.collect()
        torch.cuda.empty_cache()
    except Exception:  # noqa: BLE001
        pass


def run_triposr(args, data):
    """TripoSR: تصویر (RGBA بریده) ← مش با رنگِ رأس. ورودی: args، data. خروجی: (verts، faces، colors uint8 | None، dict اطلاعات)."""
    import numpy as np
    import torch
    from PIL import Image
    root = os.path.join(data, "vendor", "triposr")
    sys.path.insert(0, root)
    from tsr.system import TSR
    from tsr.utils import resize_foreground
    q = QUALITY[args.quality]
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    say(0.05, "load-model")
    t0 = time.time()
    mdir = os.path.join(data, "models", "product3d", "triposr")
    model = TSR.from_pretrained(mdir, config_name="config.local.yaml", weight_name="model.ckpt")
    model.renderer.set_chunk_size(8192)
    model.to(dev)
    t_load = time.time() - t0
    say(0.25, "preprocess")
    img = Image.open(args.image).convert("RGBA")
    img = resize_foreground(img, 0.85)
    arr = np.asarray(img).astype(np.float32) / 255.0
    arr = arr[:, :, :3] * arr[:, :, 3:4] + (1.0 - arr[:, :, 3:4]) * 0.5
    img = Image.fromarray((arr * 255.0).astype(np.uint8))
    say(0.35, "infer")
    torch.manual_seed(int(args.seed))
    t1 = time.time()
    with torch.no_grad():
        codes = model([img], device=dev)
    say(0.6, "extract-mesh")
    mesh = model.extract_mesh(codes, True, resolution=q["mc"])[0]
    t_gen = time.time() - t1
    verts = np.asarray(mesh.vertices, dtype=np.float32)
    faces = np.asarray(mesh.faces, dtype=np.int32)
    cols = None
    try:
        vc = np.asarray(mesh.visual.vertex_colors)
        if vc.ndim == 2 and vc.shape[0] == len(verts):
            cols = vc[:, :3].astype(np.uint8)
    except Exception:  # noqa: BLE001
        cols = None
    info = {"engine": "triposr", "device": dev, "load_s": round(t_load, 1), "generate_s": round(t_gen, 1), "mc_resolution": q["mc"],
            "vram_peak_mb": int(torch.cuda.max_memory_allocated() / 1048576) if dev == "cuda" else 0}
    del model, codes
    free_cuda()
    return verts, faces, cols, info


def run_hunyuan(args, data):
    """Hunyuan3D-2 mini (فقط شکل). ورودی: args، data. خروجی: (verts، faces، None، dict اطلاعات)."""
    import numpy as np
    import torch
    from PIL import Image
    os.environ["HY3DGEN_MODELS"] = os.path.join(data, "models", "product3d", "hunyuan")
    sys.path.insert(0, os.path.join(data, "vendor", "hunyuan3d"))
    from hy3dgen.shapegen import Hunyuan3DDiTFlowMatchingPipeline
    q = QUALITY[args.quality]
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    say(0.05, "load-model")
    t0 = time.time()
    pipe = Hunyuan3DDiTFlowMatchingPipeline.from_pretrained("tencent/Hunyuan3D-2mini", subfolder="hunyuan3d-dit-v2-mini", use_safetensors=True, device=dev)
    t_load = time.time() - t0
    say(0.3, "infer")
    img = Image.open(args.image).convert("RGBA")
    t1 = time.time()
    gen = torch.Generator(device="cpu").manual_seed(int(args.seed))
    out = pipe(image=img, num_inference_steps=q["steps"], octree_resolution=q["octree"], num_chunks=q["chunks"], generator=gen, output_type="trimesh")
    mesh = out[0] if isinstance(out, (list, tuple)) else out
    t_gen = time.time() - t1
    verts = np.asarray(mesh.vertices, dtype=np.float32)
    faces = np.asarray(mesh.faces, dtype=np.int32)
    info = {"engine": "hunyuan", "device": dev, "load_s": round(t_load, 1), "generate_s": round(t_gen, 1), "steps": q["steps"], "octree": q["octree"],
            "vram_peak_mb": int(torch.cuda.max_memory_allocated() / 1048576) if dev == "cuda" else 0}
    del pipe
    free_cuda()
    return verts, faces, None, info


def run_synthetic(args, data):
    """بطریِ ساختگی (آزمونِ لوله). خروجی: (verts، faces، colors، info)."""
    import p3d_synth
    v, f, c = p3d_synth.make_bottle()
    # عمداً چرخانده: Y بالا (مثلِ برخی موتورها) تا جهت‌یابی تمرین شود
    import numpy as np
    v = v[:, [0, 2, 1]] * np.array([1.0, 1.0, -1.0], dtype=np.float32)
    return v, f, c, {"engine": "synthetic", "device": "cpu", "load_s": 0.0, "generate_s": 0.1}


def main(argv=None):
    """نقطهٔ ورودِ خط فرمان. ورودی: argv. خروجی: کدِ خروج (۰ = درست)."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--engine", required=True, choices=["triposr", "hunyuan", "synthetic"])
    ap.add_argument("--image", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--data", required=True)
    ap.add_argument("--quality", default="standard", choices=list(QUALITY))
    ap.add_argument("--seed", default=0)
    args = ap.parse_args(argv)
    import p3d_mesh as M
    try:
        fn = {"triposr": run_triposr, "hunyuan": run_hunyuan, "synthetic": run_synthetic}[args.engine]
        v, f, c, info = fn(args, args.data)
    except MemoryError:
        fail("memory", "out of memory")
    except Exception as exc:  # noqa: BLE001
        text = "%s: %s" % (type(exc).__name__, str(exc)[:300])
        if "out of memory" in text.lower() or "OutOfMemory" in type(exc).__name__:
            fail("memory", text)
        fail("engine", text)
    if len(v) < 50 or len(f) < 50:
        fail("empty", "the engine returned an empty mesh (%d vertices)" % len(v))
    M.write_ply(args.out, v, f, c)
    info.update({"verts": int(len(v)), "faces": int(len(f)), "vertex_colors": c is not None})
    say(0.98, "write")
    print("NMRESULT " + json.dumps(info), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
