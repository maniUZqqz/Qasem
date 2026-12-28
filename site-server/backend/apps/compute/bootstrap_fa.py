"""متنِ فارسیِ «نصبِ خودکارِ نیازمندی‌ها» برای پنل (۱۴۰۵/۰۸/۲۳).

عاملِ گره (processing/bootstrap.py) برای کنسولِ ویندوز انگلیسی می‌نویسد (کنسولِ فارسی خراب می‌شود)، ولی هر چه به پنل می‌رسد باید فارسی باشد:
عنوانِ هر گام (از requirements.d) و جمله‌های وضعیت («installing ...»، «waiting for: gpu-runtime»، «failed (try 2)») این‌جا هنگامِ ساختنِ پاسخِ
پنل ترجمه می‌شوند. چیزِ ناشناخته همان‌طور که هست می‌ماند (متنِ فنیِ خطا و مسیرها عمداً دست‌نخورده‌اند)."""
# ── نقشهٔ فایل (خودکار؛ با تغییرِ ساختار به‌روز کنید) ──
# اجزای اصلی: fa_detail، translate
# توسط: compute.tonight، compute.views_platform
# آزمون‌ها: compute.tests_bootstrap_fa
from __future__ import annotations

import copy
import re

_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")

TITLES = {
    "FLUX image-edit profile + checkpoint are present for ComfyUI": "پروفایلِ ویرایشِ تصویرِ FLUX و فایلِ مدلِ آن برای ComfyUI آماده است",
    "Python packages of Abagram (FastAPI, Playwright ...)": "بسته‌های پایتونِ آباگرام (FastAPI، Playwright …)",
    "Browser for Abagram (Microsoft Edge / Chrome)": "مرورگرِ آباگرام (Edge یا Chrome)",
    "Python environment asr": "محیطِ پایتونِ تشخیصِ گفتار",
    "Python environment pron": "محیطِ پایتونِ بررسیِ تلفظ",
    # «لب‌خوانی» (requirements.d/lipsync.json)
    "Python environment lipsync (torch comes from moss-sfx)": "محیطِ پایتونِ لب‌خوانی (torch از محیطِ صدای محیط می‌آید)",
    "MediaPipe + OpenCV": "MediaPipe و OpenCV (پیدا کردنِ چهره و دهان)",
    "LatentSync 1.5 (5.1 GB) + VAE (335 MB)": "مدلِ لب‌خوانی LatentSync 1.5 (۵٫۱ گیگابایت) و VAE (۳۳۵ مگابایت)",
    "torch sees the card and MediaPipe imports": "torch کارتِ گرافیک را می‌بیند و MediaPipe بالا می‌آید",
    "piper-tts 1.8.0 (+ onnxruntime, numpy)": "piper-tts 1.8.0 (به‌همراهِ onnxruntime و numpy)",
    "Persian Piper voices amir + gyro (2 x 63 MB)": "دو صدای فارسیِ Piper: امیر و گیرو (۲ × ۶۳ مگابایت)",
    "piper-tts + onnxruntime import in venvs/pron": "piper-tts و onnxruntime در محیطِ بررسیِ تلفظ بالا می‌آیند",
    "faster-whisper, CTranslate2, CUDA 12 runtime wheels": "faster-whisper، CTranslate2 و بسته‌های اجرای CUDA 12",
    "Whisper small model (484 MB)": "مدلِ Whisper کوچک (۴۸۴ مگابایت)",
    "CTranslate2 sees the GPU": "CTranslate2 کارتِ گرافیک را می‌بیند",
    "Whisper large-v3-turbo model (1.6 GB)": "مدلِ Whisper large-v3-turbo (۱٫۶ گیگابایت)",
    "Robust Video Matting (mobilenetv3 fp32, ONNX, 14 MB)": "مدلِ جداسازیِ پس‌زمینهٔ ویدیو (RVM، ۱۴ مگابایت)",
    "numpy + Pillow + onnxruntime are importable in venvs/matting": "numpy، Pillow و onnxruntime در محیطِ جداسازی بالا می‌آیند",
    "Blender 4.5.14 LTS (win-x64)": "Blender 4.5.14 LTS (ویندوز)",
    "Cycles sees the graphics card (OptiX, else CUDA)": "Cycles کارتِ گرافیک را می‌بیند (OptiX یا CUDA)",
    "MPFB character data (about 430 MB)": "دادهٔ شخصیت‌های MPFB (حدود ۴۳۰ مگابایت)",
    "ffmpeg with a working NVENC encoder": "ffmpeg با رمزگذاریِ NVENC",
    "Python environment (venvs/matting)": "محیطِ پایتونِ جداسازی (venvs/matting)",
    "Python environment (venvs/crawl)": "محیطِ پایتونِ مشتری‌یاب (venvs/crawl)",
    "Playwright (headless browser driver)": "Playwright (راننده‌ٔ مرورگرِ بی‌سر)",
    "Browser (Microsoft Edge / Chrome / the site's Chromium pack)": "مرورگر (Edge، Chrome یا بستهٔ Chromiumِ سایت)",
    "Playwright is importable in venvs/crawl": "Playwright در محیطِ مشتری‌یاب بالا می‌آید",
    "numpy, Pillow, OpenCV, onnxruntime-directml": "numpy، Pillow، OpenCV و onnxruntime-directml",
    "onnxruntime offers a GPU provider": "onnxruntime روی کارتِ گرافیک کار می‌کند",
    "Node.js 20.18.0 (win-x64)": "Node.js 20.18.0 (ویندوز)",
    "Python environment venvs/crawl21": "محیطِ پایتونِ خزندهٔ 21st.dev (venvs/crawl21)",
    "Playwright for Python": "Playwright برای پایتون",
    "a headless browser starts (Edge, Chrome or Playwright's Chromium)": "یک مرورگرِ بی‌سر بالا می‌آید (Edge، Chrome یا Chromiumِ خودِ Playwright)",
    # «مدل سه‌بعدی از عکس محصول» (requirements.d/product3d.json و product3d-hunyuan.json)
    "Python environment venvs/product3d": "محیطِ پایتونِ مدلِ سه‌بعدی از عکس (venvs/product3d)",
    "numpy, networkx, sympy ... (what torch needs, from PyPI)": "numpy، networkx، sympy … (پیش‌نیازهای torch از PyPI)",
    "torch 2.5.1 + CUDA 12.1 (2.4 GB; resumable)": "torch 2.5.1 با CUDA 12.1 (۲٫۴ گیگابایت؛ دانلودِ ازسرگیر)",
    "install torch + torchvision from the downloaded wheels": "نصبِ torch و torchvision از فایل‌های دانلودشده",
    "delete the torch wheels once torch works (2.4 GB back on drive C)": "پاک‌کردنِ فایل‌های نصبِ torch پس از کارکردنش (۲٫۴ گیگابایت به درایوِ C برمی‌گردد)",
    "transformers, diffusers, scikit-image, trimesh, onnxruntime ...": "transformers، diffusers، scikit-image، trimesh، onnxruntime …",
    "Blender 4.5.14 LTS (win-x64; shared with blender-3d)": "Blender 4.5.14 LTS (ویندوز؛ مشترک با ویدیوی سه‌بعدی)",
    "IS-Net general use (Apache-2.0): background removal": "مدلِ IS-Net (Apache-2.0): حذفِ پس‌زمینهٔ عکس",
    "TripoSR code (MIT) at a pinned commit": "کدِ TripoSR (مجوزِ MIT) در نسخهٔ سنجاق‌شده",
    "TripoSR weights (MIT, 1.7 GB)": "وزن‌های TripoSR (مجوزِ MIT، ۱٫۷ گیگابایت)",
    "patch TripoSR (scikit-image marching cubes)": "وصلهٔ TripoSR (ساختِ سطح با scikit-image)",
    "the card is visible to torch and the engine imports": "torch کارتِ گرافیک را می‌بیند و موتورِ سه‌بعدی بالا می‌آید",
    "Hunyuan3D-2 code at a pinned commit (Tencent community licence)": "کدِ Hunyuan3D-2 در نسخهٔ سنجاق‌شده (مجوزِ اجتماعیِ Tencent)",
    "Hunyuan3D-2 mini weights (fp16, model+vae+conditioner in one file, 3.8 GB)": "وزن‌های Hunyuan3D-2 mini (fp16، همه در یک فایل، ۳٫۸ گیگابایت)",
    "patch the Hunyuan code (lazy optional imports)": "وصلهٔ کدِ Hunyuan (بارگذاریِ تنبلِ بخش‌های اختیاری)",
    "the Hunyuan shape pipeline imports": "لولهٔ ساختِ شکلِ Hunyuan بالا می‌آید",
}

#: نوعِ گام ⇐ عنوانِ فارسیِ عمومی، وقتی ویژگی عنوانِ خودش را نداده است
TYPE_TITLES = {"venv": "ساختنِ محیطِ پایتون", "pip": "نصبِ بسته‌های پایتون", "archive": "دانلود و بازکردنِ فایل‌ها", "files": "دانلودِ فایل‌های مدل",
               "ffmpeg-nvenc": "ffmpeg با NVENC", "ort-gpu": "onnxruntime روی کارتِ گرافیک", "cmd": "بررسی و نصب"}

#: (الگو، جایگزین) — برای «detail» و «why»
RULES = [
    (re.compile(r"^installing \.\.\.$"), "در حال نصب …"),
    (re.compile(r"^waiting for the download window$"), "منتظرِ بازهٔ دانلودِ شبانه (نصبِ نخست منتظر نمی‌ماند؛ این نصبِ دوباره است)"),
    (re.compile(r"^waiting for the previous step$"), "منتظرِ گامِ پیش از خود"),
    (re.compile(r"^waiting for: (.+)$"), r"منتظرِ نصبِ پیش‌نیاز: \1"),
    (re.compile(r"^failed \(try (\d+)\)$"), lambda m: "ناموفق (تلاشِ %s)؛ خودش دوباره تلاش می‌کند" % m.group(1).translate(_DIGITS)),
    (re.compile(r"^creating the Python environment (\S+)$"), r"ساختنِ محیطِ پایتونِ \1"),
    (re.compile(r"^pip install from (\S+)$"), r"نصبِ بسته‌ها از \1"),
    (re.compile(r"^pip failed on (\S+), trying the next source$"), r"نصب از \1 نشد؛ سراغِ منبعِ بعدی می‌رود"),
    (re.compile(r"^source failed \(.*\) - trying the next$"), "این منبع جواب نداد؛ سراغِ منبعِ بعدی می‌رود"),
    (re.compile(r"^downloading (.+)$"), r"دانلودِ \1"),
    (re.compile(r"^unpacking$"), "بازکردنِ فایل‌ها"),
    (re.compile(r"^no NVIDIA GPU on this computer$"), "کارتِ NVIDIA در این رایانه نیست"),
    (re.compile(r"^not for this operating system$"), "برای این سیستم‌عامل نیست"),
]


def fa_detail(text: str) -> str:
    """جزئیاتِ فنیِ نصبِ خودکار را به متنِ فارسیِ قابلِ فهم برای پنل تبدیل می‌کند.
    ورودی: text: str؛ خروجی: str.
    فراخوانی‌ها: repl.
    """
    text = str(text or "")
    for pattern, repl in RULES:
        if pattern.match(text):
            return pattern.sub(repl, text) if not callable(repl) else repl(pattern.match(text))
    return text


def translate(boot: dict) -> dict:
    """caps["bootstrap"] ⇒ همان با عنوان و جمله‌های وضعیتِ فارسی (نسخهٔ کپی؛ ورودی عوض نمی‌شود)."""
    if not isinstance(boot, dict) or not boot:
        return boot
    out = copy.deepcopy(boot)
    for feat in (out.get("features") or {}).values():
        if not isinstance(feat, dict):
            continue
        if feat.get("why"):
            feat["why"] = fa_detail(feat["why"])
        for item in feat.get("items") or []:
            if not isinstance(item, dict):
                continue
            title = item.get("title")
            item["title"] = TITLES.get(title) or (TYPE_TITLES.get(item.get("type")) if title in (None, "", item.get("id")) else title) or title
            item["detail"] = fa_detail(item.get("detail"))
    return out
