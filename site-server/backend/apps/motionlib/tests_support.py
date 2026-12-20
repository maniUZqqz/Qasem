"""کمکِ آزمون‌های motionlib: ساختِ «بستهٔ کتابخانه»ی ساختگی (کلیپ‌های دست‌کلیدی + دو مدلِ ساختگی)، کاربر و فروشگاه، و پایهٔ آزمونِ API.

هیچ دادهٔ واقعی یا مجوزداری در آزمون‌ها نیست؛ مدل‌ها و حرکت‌ها با motionlib_core.fixtures و author ساخته می‌شوند.
"""
from __future__ import annotations

import json
import shutil
import tempfile
from pathlib import Path

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from apps.stores.models import Membership, Store

from . import catalog, core
from .core import fixtures
from .models import CharacterModel, MotionClip

User = get_user_model()

CLIP_IDS = ["wave_hello", "idle_neutral", "talk_open_palms", "present_hold_item", "point_forward"]


def make_pack(root: Path) -> Path:
    """بسته‌ای شبیهِ خروجیِ build_library.py می‌سازد: ۵ کلیپ + ۲ مدلِ GLB (man و woman_casual با نامِ سازندهٔ بدنه). خروجی: مسیرِ بسته."""
    pack = Path(root)
    (pack / "clips").mkdir(parents=True, exist_ok=True)
    (pack / "thumbs").mkdir(exist_ok=True)
    rows = []
    for cid in CLIP_IDS:
        rot, root_t, c = core.author.make(cid)
        size = core.packfmt.save_gz(str(pack / "clips" / ("nm_%s.nmclip" % cid)), rot, root_t, 30.0, {"loop": c["loop"]})
        st = core.clean.clip_stats(rot, root_t, 30.0, loopable=c["loop"])
        rows.append({"id": "nm_" + cid, "name_fa": c["name_fa"], "name_en": c["name_en"], "category": c["category"], "tags": c["tags"], "kind": "keyframed",
                     "source": "nm_original", "source_ref": cid, "licence": "NM-Original", "attribution": "NM", "duration": st["duration"], "fps": 30,
                     "frames": st["frames"], "loopable": bool(c["loop"]), "root_motion": st["root_motion"], "foot_contact": st["foot_contact"], "bytes": size, "height": st["height"]})
    # یک کلیپِ CC BY تا ذکرِ منبع در آزمون‌ها دیده شود
    rot, root_t, c = core.author.make("point_forward")
    core.packfmt.save_gz(str(pack / "clips" / "style_proud_fw.nmclip"), rot, root_t, 30.0, {})
    rows.append({"id": "style_proud_fw", "name_fa": "راه رفتن — سبکِ با غرور", "name_en": "Forward walk — Proud", "category": "walk", "tags": ["سبک", "walk"], "kind": "mocap",
                 "source": "100style", "source_ref": "Proud_FW", "licence": "CC-BY-4.0", "attribution": "100STYLE dataset — Ian Mason, Sebastian Starke, Taku Komura (2022), CC BY 4.0",
                 "duration": 2.6, "fps": 30, "frames": 79, "loopable": True, "bytes": 1000})
    models = []
    for slug, fa in (("man", "مرد"), ("woman_casual", "زن (غیررسمی)")):
        d = pack / "models" / slug
        d.mkdir(parents=True, exist_ok=True)
        (d / "model.glb").write_bytes(fixtures.make_glb())
        models.append({"slug": slug, "name_fa": fa, "name_en": slug, "licence": "CC0-1.0", "attribution": "Quaternius — CC0 1.0", "source": "quaternius_chars", "source_url": "https://poly.pizza",
                       "triangles": 1, "bones": 22, "materials": 1, "textures": 0, "morph_targets": 0, "height_m": 1.7,
                       "bone_map": {b: b for b in core.skeleton.BONES}, "humanoid": {"mapped": 22, "missing": []}})
    (pack / "catalog.json").write_text(json.dumps({"clips": rows, "models": models}, ensure_ascii=False), encoding="utf-8")
    return pack


class Base(TestCase):
    """پایهٔ آزمون‌های API: پوشهٔ دادهٔ موقت، کتابخانهٔ ساختگی، دو کاربر (مالک، بیگانه) و فروشگاه."""

    def setUp(self):
        """دادهٔ موقت، بسته، کاربران و کلاینت‌ها."""
        self.data = Path(tempfile.mkdtemp(prefix="nmml-data-"))
        self.media = Path(tempfile.mkdtemp(prefix="nmml-media-"))
        self.override = override_settings(NM_DATA_DIR=self.data, MEDIA_ROOT=str(self.media))
        self.override.enable()
        self.pack = make_pack(self.data / "_pack")
        catalog.load_pack(self.pack, log=lambda *_: None)
        self.owner = User.objects.create_user("ml-owner", password="x")
        self.member = User.objects.create_user("ml-member", password="x")
        self.stranger = User.objects.create_user("ml-stranger", password="x")
        self.staff = User.objects.create_user("ml-staff", password="x", is_staff=True)
        self.store = Store.objects.create(owner=self.owner, name="فروشگاهِ آزمون", business_type="پوشاک", target_audience="جوان‌ها", colors={"primary": "#126F85", "secondary": "#163F75"})
        Membership.objects.create(store=self.store, user=self.member, role="CONTENT", is_active=True)
        self.viewer = User.objects.create_user("ml-viewer", password="x")
        Membership.objects.create(store=self.store, user=self.viewer, role="VIEWER", is_active=True)
        self.api = APIClient()
        self.api.force_authenticate(self.owner)
        self.member_api = APIClient()
        self.member_api.force_authenticate(self.member)
        self.viewer_api = APIClient()
        self.viewer_api.force_authenticate(self.viewer)
        self.stranger_api = APIClient()
        self.stranger_api.force_authenticate(self.stranger)
        self.base = "/api/v1/motionlib"
        self.sbase = "/api/v1/stores/%d/motionlib" % self.store.pk

    def tearDown(self):
        """پاک‌سازی."""
        self.override.disable()
        shutil.rmtree(self.data, ignore_errors=True)
        shutil.rmtree(self.media, ignore_errors=True)
