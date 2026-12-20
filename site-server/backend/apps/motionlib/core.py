"""دسترسی به هستهٔ مشترکِ ریاضی (``processing/motionlib_core``) از داخلِ Django.

هسته در پوشهٔ processing/ است تا همان کد روی سرورِ پردازش هم برود (بستهٔ به‌روزرسانیِ گره از processing/ ساخته می‌شود).
این ماژول مسیرِ آن را به sys.path می‌افزاید و زیرماژول‌ها را با نامِ کوتاه برمی‌گرداند. اگر numpy نباشد خطای روشن می‌دهد.

نمادهای اصلی: PROCESSING_DIR، quat، skeleton، bvh، gltf، retarget، clean، packfmt، author، natural، pose2d، roblox، stickfig، fixtures.
"""
from __future__ import annotations

import importlib
import sys
from pathlib import Path

from django.conf import settings

PROCESSING_DIR = Path(getattr(settings, "NM_PROCESSING_DIR", "") or Path(settings.BASE_DIR).parent / "processing")
if str(PROCESSING_DIR) not in sys.path:
    sys.path.insert(0, str(PROCESSING_DIR))

_pkg = importlib.import_module("motionlib_core")
quat = importlib.import_module("motionlib_core.quat")
skeleton = importlib.import_module("motionlib_core.skeleton")
bvh = importlib.import_module("motionlib_core.bvh")
gltf = importlib.import_module("motionlib_core.gltf")
retarget = importlib.import_module("motionlib_core.retarget")
clean = importlib.import_module("motionlib_core.clean")
packfmt = importlib.import_module("motionlib_core.packfmt")
author = importlib.import_module("motionlib_core.author")
natural = importlib.import_module("motionlib_core.natural")
pose2d = importlib.import_module("motionlib_core.pose2d")
roblox = importlib.import_module("motionlib_core.roblox")
stickfig = importlib.import_module("motionlib_core.stickfig")
fixtures = importlib.import_module("motionlib_core.fixtures")            # دادهٔ ساختگیِ آزمون‌ها (BVH/GLB/VRM)
VERSION = _pkg.VERSION
