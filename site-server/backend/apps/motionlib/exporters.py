"""خروجی به Blender و رُبلاکس — اعتبارسنجیِ درخواست، ساختِ کارِ گره، و راهنمای فارسیِ وارد کردن.

قالب‌ها:
  * blend  — .blend با آرماتور، مش و **اکشن‌های نام‌دار** (هر حرکت یک Action با fake-user).
  * glb    — glTF باینری با انیمیشن‌های نام‌دار (برای وب/Unity/Godot).
  * fbx    — FBX با انیمیشن‌های نام‌دار.
  * roblox — بستهٔ آمادهٔ Roblox Studio: اسکلتِ سازگار با R15 (۱۵ استخوانِ استاندارد)، FBX، مقیاس به استاد، گزارشِ حدّ‌ها.
همهٔ خروجی‌ها روی سرورِ پردازش (Blender بی‌سر) ساخته و **با بازخوانیِ دوباره در Blender اعتبارسنجی** می‌شوند (گزارش در report.json).
در رُبلاکس-Studio روی این سرور آزمایش نشده؛ راهنمای ورود در ``howto()`` است و گزارش حدّ‌ها (مثلثِ MeshPart، بافت، استخوان) همراهِ خروجی می‌آید.

نمادهای اصلی: FORMATS، ExportError، validate_request، request_export، howto.
"""
from __future__ import annotations

from . import catalog, nodejobs
from .models import CharacterModel, MotionClip

FORMATS = {"blend": "فایلِ Blender (.blend) با آرماتور و اکشن‌های نام‌دار", "glb": "glTF باینری (.glb) با انیمیشن‌ها",
           "fbx": "FBX با انیمیشن‌ها", "roblox": "بستهٔ رُبلاکس (FBX سازگار با R15)"}
MAX_CLIPS = 12


class ExportError(ValueError):
    """درخواستِ خروجیِ نامعتبر (پیامِ فارسی)."""


def validate_request(model: CharacterModel, clips: list, formats: list, options: dict) -> dict:
    """درخواست را وارسی می‌کند. خروجی: options پاک. خطا: ExportError."""
    if model.status != "ready":
        raise ExportError("مدل هنوز آماده نیست.")
    if model.rig_status != "humanoid_ok":
        raise ExportError("مدل اسکلتِ انسان‌نمای شناخته‌شده ندارد؛ پیش از خروجی باید اسکلت‌گذاری شود.")
    if not formats or any(f not in FORMATS for f in formats):
        raise ExportError("قالبِ خروجی نامعتبر است (blend، glb، fbx، roblox).")
    if len(clips) > MAX_CLIPS:
        raise ExportError("حداکثر %d حرکت در یک خروجی." % MAX_CLIPS)
    o = options or {}
    fps = int(o.get("fps", 30))
    if fps not in (24, 30, 60):
        raise ExportError("fps باید ۲۴، ۳۰ یا ۶۰ باشد.")
    try:
        studs = float(o.get("height_studs", 5.5))
    except (TypeError, ValueError):
        raise ExportError("قد به استاد عدد نیست.")
    if not (3.0 <= studs <= 12.0):
        raise ExportError("قد به استاد باید بین ۳ و ۱۲ باشد.")
    return {"fps": fps, "height_studs": studs, "apply_builder": bool(o.get("apply_builder", True)), "bake_loops": bool(o.get("bake_loops", False)),
            "tpose_first_frame": bool(o.get("tpose_first_frame", True))}


def request_export(store, user, model: CharacterModel, clip_slugs: list, formats: list, options: dict):
    """کارِ خروجی را صف می‌کند. خروجی: AssetJob. خطا: ExportError."""
    clips = []
    for slug in clip_slugs:
        c = MotionClip.objects.filter(catalog.visible_q(user, store.pk if store else None), slug=slug, status="ready").first()
        if c is None:
            raise ExportError("حرکتِ «%s» در دسترس نیست." % slug)
        clips.append(c)
    opts = validate_request(model, clips, formats, options)
    return nodejobs.submit_export(store, user, model, clips, formats, opts)


def howto() -> dict:
    """راهنمای فارسیِ وارد کردنِ خروجی در Blender و رُبلاکس-Studio (برای صفحهٔ «راهنما»)."""
    return {
        "blender": {
            "title": "وارد کردن در Blender",
            "steps": [
                "فایلِ .blend را مستقیم با File ▸ Open باز کنید؛ یا برای .glb/.fbx از File ▸ Import ▸ glTF 2.0 (.glb) یا FBX (.fbx) استفاده کنید.",
                "آرماتور را انتخاب کنید و در Dope Sheet ▸ Action Editor اکشن‌ها را ببینید؛ هر حرکت یک Action با نامِ خودش است (Fake User روشن است).",
                "برای پخشِ پشتِ‌هم اکشن‌ها را در NLA Editor روی هم بچینید؛ نرخِ فریم روی همان مقداری که در خروجی انتخاب کردید (۳۰ پیش‌فرض) است.",
                "اگر بافت‌ها دیده نشدند: Viewport Shading ▸ Material Preview. مقیاس: ۱ واحد = ۱ متر.",
                "برای وارد کردنِ فایلِ خودتان به کتابخانه: «بارگذاری ▸ از Blender» و فایلِ .blend را بدهید؛ هر Action یک حرکت می‌شود و مدلِ انسان‌نما هم برداشته می‌شود.",
            ],
        },
        "roblox": {
            "title": "وارد کردن در Roblox Studio",
            "steps": [
                "در Roblox Studio ▸ تبِ Avatar ▸ Import 3D (یا File ▸ Import 3D) فایلِ FBXِ بستهٔ رُبلاکس را انتخاب کنید.",
                "در پنجرهٔ تنظیمات: Rig Type = R15، و «Scale Unit» را Stud بگذارید (مدل از پیش روی ≈ ۵٫۵ استاد قد ساخته شده است).",
                "برای انیمیشن: Animation Editor ▸ سه‌نقطه ▸ Import From FBX و فایلِ حرکت را بدهید؛ نامِ استخوان‌ها همان R15 است (LowerTorso، UpperTorso، Head، LeftUpperArm …).",
                "حدّ‌ها: هر MeshPart حداکثر ۲۱٬۸۴۴ مثلث؛ بافت تا ۱۰۲۴px؛ حداکثر ۴ استخوان برای هر رأس. گزارشِ report.json همراهِ خروجی می‌گوید کدام را رد کرده‌اید.",
                "برای شیءِ غیرانسانی (محصول، دکور): File ▸ Import 3D را بزنید، MeshPart می‌شود؛ اگر مثلث‌ها زیاد بود در Blender Decimate بزنید یا مدل را به چند قطعه بشکنید.",
                "⚠ این خروجی روی سرورِ NM داخلِ Roblox Studio آزمایش نشده؛ بازخوانیِ اعتبارسنج در Blender انجام می‌شود. اگر ژستِ بازوها در Studio خمیده بود، گزینهٔ «tpose_first_frame» را در خروجی روشن کنید و دوباره بسازید.",
            ],
        },
    }
