#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""وصلهٔ نصب برای «مدل سه‌بعدی از عکس محصول» روی سرورِ پردازش (فقط کتابخانهٔ استاندارد).

چرا هست: کدِ TripoSR (MIT) برای استخراجِ مش از `torchmcubes` (C++ ؛ روی ویندوز ساخته نمی‌شود) و از `rembg`
(وابستگیِ سنگین) و از دانلودِ `config.json` ِ DINO از هاب استفاده می‌کند؛ کدِ Hunyuan3D-2 هم `pymeshlab` را بالای فایل
import می‌کند. این برنامه همین چند خط را (idempotent) عوض می‌کند تا هیچ‌کدام لازم نباشد:

    python setup_patch.py <DATA>             وصله‌ها را می‌زند
    python setup_patch.py <DATA> --check     فقط می‌سنجد (کد خروج ۰ = همه زده شده)
    python setup_patch.py <DATA> --hunyuan   وصلهٔ Hunyuan3D-2 را هم می‌زند/می‌سنجد
    python setup_patch.py <DATA> --wheels    چرخ‌های دانلودیِ torch را پس از نصبِ درست پاک می‌کند (--check: «پاک شده‌اند؟»)

هر وصله با یک نشانگر «NM-PATCH» در همان فایل ثبت می‌شود. کدِ اصلی (و مجوزِ آن) دست‌نخورده کنار فایل می‌ماند.

TripoSR patch for the node: scikit-image marching cubes instead of torchmcubes, lazy rembg, local DINO config (no network at run time);
Hunyuan3D-2: lazy pymeshlab import. Idempotent, stdlib only.
"""
import json
import os
import sys

MARK = "NM-PATCH"

#: پیکربندیِ DINO ViT-B/16 (Apache-2.0، facebook/dino-vitb16) — همان config.json ِ هاب تا اجرا به اینترنت نیاز نداشته باشد
DINO_CONFIG = {
    "architectures": ["ViTModel"], "attention_probs_dropout_prob": 0.0, "hidden_act": "gelu", "hidden_dropout_prob": 0.0,
    "hidden_size": 768, "image_size": 224, "initializer_range": 0.02, "intermediate_size": 3072, "layer_norm_eps": 1e-12,
    "model_type": "vit", "num_attention_heads": 12, "num_channels": 3, "num_hidden_layers": 12, "patch_size": 16,
    "torch_dtype": "float32", "transformers_version": "4.10.0.dev0",
}

ISOSURFACE_IMPORT = "from torchmcubes import marching_cubes\n"
ISOSURFACE_NEW = '''# NM-PATCH: scikit-image marching cubes (torchmcubes is C++ and cannot be built on the node)
def marching_cubes(level, thresh):
    """جایگزینِ torchmcubes.marching_cubes با scikit-image: (حجمِ N^3، آستانه) -> (رأس‌ها [V,3]، وجه‌ها [F,3]).

    ترتیبِ مختصاتِ خروجی همان است که MarchingCubeHelper انتظار دارد (آخر محور ۲ و اول محور ۰)."""
    from skimage import measure
    vol = level.detach().float().cpu().numpy()
    if not (vol.min() < thresh < vol.max()):
        return torch.zeros((0, 3)), torch.zeros((0, 3), dtype=torch.long)
    verts, faces, _n, _v = measure.marching_cubes(vol, thresh)
    verts = np.ascontiguousarray(verts[:, [2, 1, 0]]).astype(np.float32)
    return torch.from_numpy(verts), torch.from_numpy(np.ascontiguousarray(faces).astype(np.int64))
'''

DINO_OLD = '''                hf_hub_download(
                    repo_id=self.cfg.pretrained_model_name_or_path,
                    filename="config.json",
                )
'''
DINO_NEW = '''                # NM-PATCH: a local folder holding config.json (no network at run time)
                (os.path.join(self.cfg.pretrained_model_name_or_path, "config.json")
                 if os.path.isdir(self.cfg.pretrained_model_name_or_path) else
                 hf_hub_download(repo_id=self.cfg.pretrained_model_name_or_path, filename="config.json"))
'''


def _read(path):
    """فایلِ متنی را UTF-8 می‌خواند؛ نبودن ⇒ رشتهٔ خالی. ورودی: path. خروجی: str."""
    try:
        with open(path, encoding="utf-8") as fh:
            return fh.read()
    except OSError:
        return ""


def _write(path, text):
    """متن را UTF-8 (با LF) می‌نویسد؛ پوشهٔ مقصد را می‌سازد. ورودی: path, text."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)


def triposr_steps(data):
    """فهرستِ گام‌های وصلهٔ TripoSR: [(نام، تابعِ سنجش()->bool، تابعِ اجرا())]. ورودی: پوشهٔ دادهٔ نود."""
    root = os.path.join(data, "vendor", "triposr")
    iso = os.path.join(root, "tsr", "models", "isosurface.py")
    img = os.path.join(root, "tsr", "models", "tokenizers", "image.py")
    utl = os.path.join(root, "tsr", "utils.py")
    mdir = os.path.join(data, "models", "product3d", "triposr")
    dino = os.path.join(mdir, "dino-vitb16", "config.json")
    local_yaml = os.path.join(mdir, "config.local.yaml")

    def iso_ok():
        """آیا isosurface.py وصله شده؟"""
        return MARK in _read(iso)

    def iso_do():
        """import ِ torchmcubes را با تابعِ scikit-image عوض می‌کند."""
        t = _read(iso)
        if ISOSURFACE_IMPORT not in t:
            raise RuntimeError("isosurface.py is not the pinned TripoSR file")
        _write(iso, t.replace(ISOSURFACE_IMPORT, ISOSURFACE_NEW))

    def img_ok():
        """آیا image.py وصله شده؟"""
        return MARK in _read(img)

    def img_do():
        """گرفتنِ config.json ِ DINO را از پوشهٔ محلی ممکن می‌کند."""
        t = _read(img)
        if DINO_OLD not in t:
            raise RuntimeError("tokenizers/image.py is not the pinned TripoSR file")
        t = t.replace(DINO_OLD, DINO_NEW)
        if "\nimport os\n" not in t:
            t = "import os\n" + t
        _write(img, t)

    def utl_ok():
        """آیا utils.py وصله شده (rembg تنبل)؟"""
        return MARK in _read(utl)

    def utl_do():
        """`import rembg` را شرطی می‌کند (حذفِ پس‌زمینه را خودِ ما با IS-Net انجام می‌دهیم)."""
        t = _read(utl)
        if "import rembg\n" not in t:
            raise RuntimeError("tsr/utils.py is not the pinned TripoSR file")
        _write(utl, t.replace("import rembg\n", "try:  # NM-PATCH: rembg is not needed (IS-Net does the cut-out)\n    import rembg\nexcept Exception:  # noqa: BLE001\n    rembg = None\n", 1))

    def cfg_ok():
        """آیا پیکربندیِ DINO و config.local.yaml هست؟"""
        return os.path.isfile(dino) and "dino-vitb16" in _read(local_yaml) and "facebook/dino-vitb16" not in _read(local_yaml)

    def cfg_do():
        """config.json ِ DINO و نسخهٔ محلیِ config.yaml را می‌نویسد."""
        _write(dino, json.dumps(DINO_CONFIG, indent=2) + "\n")
        base = _read(os.path.join(mdir, "config.yaml"))
        if not base:
            raise RuntimeError("TripoSR config.yaml is not downloaded yet")
        if "image_tokenizer" not in base or '"facebook/dino-vitb16"' not in base:
            raise RuntimeError("config.yaml is not the TripoSR configuration (a damaged download?)")
        folder = os.path.join(mdir, "dino-vitb16").replace("\\", "/")
        _write(local_yaml, base.replace('"facebook/dino-vitb16"', '"%s"' % folder))

    return [("isosurface", iso_ok, iso_do), ("dino-local", img_ok, img_do), ("rembg-lazy", utl_ok, utl_do), ("config", cfg_ok, cfg_do)]


#: وصلهٔ قدیمی (تا نسخهٔ ۲٫۴۲): pymeshlab = None — کافی نبود، چون امضای تابع‌های همان فایل (`mesh: pymeshlab.MeshSet`) هنگامِ import
#: ارزیابی می‌شود و «'NoneType' object has no attribute 'MeshSet'» می‌دهد؛ برای همین موتورِ جایگزین هیچ‌وقت اجرا نشد.
PYMESHLAB_OLD_PATCH = "try:  # NM-PATCH: pymeshlab is optional (Blender does the mesh reduction)\n    import pymeshlab\nexcept Exception:  # noqa: BLE001\n    pymeshlab = None\n"
#: وصلهٔ تازه: اگر pymeshlab نصب نیست یک جانشینِ کوچک با کلاسِ خالیِ MeshSet ساخته می‌شود تا امضاها و isinstance کار کنند
#: (لولهٔ شکلِ Hunyuan به pymeshlab نیازی ندارد؛ کاهشِ وجه و پاک‌سازی را Blender انجام می‌دهد).
PYMESHLAB_STUB_MARK = "NM-PATCH2"
PYMESHLAB_NEW_PATCH = ("try:  # NM-PATCH2: pymeshlab is optional (Blender does the mesh reduction)\n    import pymeshlab\n"
                       "except Exception:  # noqa: BLE001\n    class pymeshlab:  # noqa: N801 - stub so the annotations of this file still evaluate\n"
                       "        class MeshSet:  # noqa: D106\n            pass\n")


def hunyuan_steps(data):
    """گام‌های وصلهٔ Hunyuan3D-2: import ِ pymeshlab را اختیاری می‌کند (با جانشینِ MeshSet).

    ورودی: پوشهٔ دادهٔ نود. خروجی: list[(نام، ok()، do())]. فایلِ اصلی و وصلهٔ قدیمیِ «pymeshlab = None» هر دو به وصلهٔ تازه می‌رسند.
    """
    post = os.path.join(data, "vendor", "hunyuan3d", "hy3dgen", "shapegen", "postprocessors.py")

    def ok():
        """آیا postprocessors.py با وصلهٔ تازه (جانشینِ MeshSet) وصله شده؟"""
        return PYMESHLAB_STUB_MARK in _read(post)

    def do():
        """`import pymeshlab` را شرطی می‌کند و در نبودش جانشین می‌گذارد؛ اثر جانبی: بازنویسیِ postprocessors.py."""
        t = _read(post)
        if PYMESHLAB_OLD_PATCH in t:
            _write(post, t.replace(PYMESHLAB_OLD_PATCH, PYMESHLAB_NEW_PATCH, 1))
            return
        if "import pymeshlab\n" not in t:
            raise RuntimeError("postprocessors.py is not the pinned Hunyuan3D-2 file")
        _write(post, t.replace("import pymeshlab\n", PYMESHLAB_NEW_PATCH, 1))

    return [("pymeshlab-stub", ok, do)]


#: چرخ‌های torch که فقط برای نصب دانلود می‌شوند (requirements.d/product3d.json، آیتمِ torch-wheel)
TORCH_WHEELS = ("torch-2.5.1+cu121-cp312-cp312-win_amd64.whl", "torchvision-0.20.1+cu121-cp312-cp312-win_amd64.whl")


def _torch_works():
    """آیا torch ِ ۲٫۵٫۱ با CUDA در همین پایتون import می‌شود؟ (همان سنجشِ آیتمِ «torch»). خروجی: bool."""
    try:
        import torch
        import torchvision  # noqa: F401
        return torch.__version__.startswith("2.5.1") and bool(torch.version.cuda)
    except Exception:  # noqa: BLE001
        return False


def wheels_steps(data):
    """گامِ «پاک‌کردنِ چرخ‌های torch»: فقط وقتی torch واقعاً کار می‌کند پاک می‌شوند؛ وگرنه خطا (چرخ‌ها برای نصبِ دوباره می‌مانند).

    ورودی: ریشهٔ دادهٔ گره. خروجی: list[(نام، ok()، do())].
    """
    paths = [os.path.join(data, "pip-wheels", n) for n in TORCH_WHEELS]

    def ok():
        """چرخ‌ها دیگر روی دیسک نیستند؟"""
        return not any(os.path.exists(p) for p in paths)

    def do():
        """چرخ‌ها را پاک می‌کند (فقط اگر torch کار می‌کند)؛ اثر جانبی: حذفِ دو فایل."""
        if not _torch_works():
            raise RuntimeError("torch does not import with CUDA yet - the wheels are kept")
        for p in paths:
            if os.path.exists(p):
                os.remove(p)

    return [("torch-wheels-removed", ok, do)]


def main(argv=None):
    """نقطهٔ ورود: --check فقط می‌سنجد؛ بدونِ آن وصله می‌زند. کد خروج ۰ = همه درست."""
    args = list(sys.argv[1:] if argv is None else argv)
    if not args:
        print("usage: setup_patch.py <DATA> [--check] [--hunyuan | --wheels]")
        return 2
    data = args[0]
    check = "--check" in args
    steps = wheels_steps(data) if "--wheels" in args else hunyuan_steps(data) if "--hunyuan" in args else triposr_steps(data)
    bad = 0
    for name, ok, do in steps:
        if ok():
            print("ok      %s" % name)
            continue
        if check:
            print("MISSING %s" % name)
            bad += 1
            continue
        try:
            do()
            print("patched %s" % name)
        except Exception as exc:  # noqa: BLE001
            print("FAILED  %s: %s" % (name, exc))
            bad += 1
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
