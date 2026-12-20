"""ساختِ پیش‌نمایشِ ویدیوییِ (mp4، ۱۲fps، ۳۲۰px) و بندانگشتیِ کلیپ‌های کتابخانه روی یک مدلِ مانکن — اجرای ازسرگیر.

    python build_previews.py [--model man] [--batch 20] [--only prefix] [--redo]

برای هر کلیپِ pack/clips/*.nmclip که pack/previews/<id>.mp4 ندارد، در دسته‌های ``--batch`` تایی یک نشستِ Blender اجرا می‌شود
(مدل یک بار وارد می‌شود). خروجی: pack/previews/<id>.mp4 و pack/thumbs/<id>.jpg (جایگزینِ بندانگشتیِ آدمِ خطی).
"""
import json
import os
import shutil
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from motionlib_node import runner  # noqa: E402

ROOT = os.environ.get("NM_MOTIONLIB_ROOT", r"C:\NM-Server\node-data\motionlib")
PACK = os.path.join(ROOT, "pack")


def main():
    """نقطهٔ ورود."""
    args = sys.argv[1:]
    model = args[args.index("--model") + 1] if "--model" in args else "man"
    batch = int(args[args.index("--batch") + 1]) if "--batch" in args else 20
    only = args[args.index("--only") + 1] if "--only" in args else ""
    redo = "--redo" in args
    exe = runner.find_blender(os.environ.get("NM_DATA") or os.path.dirname(ROOT))
    if not exe:
        print("Blender not found")
        sys.exit(2)
    cat = json.load(open(os.path.join(PACK, "catalog.json"), encoding="utf-8"))
    meta = next(m for m in cat["models"] if m["slug"] == model)
    mdl = os.path.join(PACK, "models", model, "model.glb")
    os.makedirs(os.path.join(PACK, "previews"), exist_ok=True)
    todo = []
    for c in cat["clips"]:
        cid = c["id"]
        if only and not cid.startswith(only):
            continue
        if not redo and os.path.isfile(os.path.join(PACK, "previews", cid + ".mp4")):
            continue
        todo.append(cid)
    print("previews to build:", len(todo), flush=True)
    work = os.path.join(ROOT, "work-previews")
    for i in range(0, len(todo), batch):
        part = todo[i:i + batch]
        shutil.rmtree(work, ignore_errors=True)
        os.makedirs(work, exist_ok=True)
        ins = {"model.glb": mdl}
        clips = []
        for cid in part:
            fn = cid + ".nmclip"
            shutil.copyfile(os.path.join(PACK, "clips", fn), os.path.join(work, fn))
            ins[fn] = os.path.join(work, fn)
            clips.append({"file": fn, "id": cid})
        t0 = time.time()
        try:
            rep, _ = runner.run_op(exe, "preview", os.path.join(work, "w"), os.path.join(work, "out"), ins, {"clips": clips, "bone_map": meta["bone_map"]}, timeout=3600)
        except RuntimeError as e:
            print("batch failed:", e, flush=True)
            continue
        for cid in rep.get("done", []):
            shutil.copyfile(os.path.join(work, "out", cid + ".mp4"), os.path.join(PACK, "previews", cid + ".mp4"))
            j = os.path.join(work, "out", cid + ".jpg")
            if os.path.isfile(j):
                os.makedirs(os.path.join(PACK, "thumbs"), exist_ok=True)
                shutil.copyfile(j, os.path.join(PACK, "thumbs", cid + ".jpg"))
        print("batch %d-%d: %d ok, %d failed in %.0fs (%s)" % (i, i + len(part), len(rep.get("done", [])), len(rep.get("failed", [])), time.time() - t0, rep.get("engine")), flush=True)
        for f in rep.get("failed", [])[:5]:
            print("   FAIL", f, flush=True)
    shutil.rmtree(work, ignore_errors=True)
    print("DONE")


if __name__ == "__main__":
    main()
