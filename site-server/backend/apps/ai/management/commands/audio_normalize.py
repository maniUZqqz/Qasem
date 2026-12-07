"""گفتارهای آمادهٔ کتابخانهٔ صدا را به هدفِ بلندیِ فروشگاه (−۱۸ LUFS، قلهٔ ≤ −۱٫۵ dBTP) می‌رساند (``services/audio/loudness.py``).

    python manage.py audio_normalize --store 34 --dry-run     # فقط اندازه می‌گیرد و گزارش می‌دهد
    python manage.py audio_normalize --store 34               # فایل‌ها را در جا تراز می‌کند (``params.normalized``)
    python manage.py audio_normalize --store 34 --orphans     # گفتارهای بی‌ردیف (فایل هست، ``AudioAsset`` نیست) را هم تراز می‌کند (با نسخهٔ پشتیبان)

چرا: گفتارهای ساخته‌شده پیش از ۱۲/۰۵ بی‌تراز ذخیره شده بودند (Piper با قلهٔ −۰٫۰ dBFS، MOSS ~۱۰ dB کم‌صدا). فقط ``SPEECH`` با وضعیتِ READY که هنوز تراز نشده؛ اجرای دوباره بی‌اثر
است. موسیقی و افکت دست نمی‌خورد. نبودِ فایل یا ffmpeg ⇒ همان ردیف رد می‌شود.

``--orphans`` (۱۲/۰۶): فایلِ ``speech_*.wav`` ی که در پوشهٔ ``store_<شناسه>`` هست ولی هیچ ``AudioAsset`` به آن اشاره نمی‌کند (ساخته‌شده و ردیفش از بین رفته) تا حالا نه در
کتابخانه دیده می‌شد نه تراز می‌شد (−۱۵ LUFS و قلهٔ +۰٫۵ dBFS). این‌ها هم با همان هدف تراز می‌شوند؛ نسخهٔ اصلی پیش از تغییر در ``store_<شناسه>/_before_normalize/`` می‌ماند.
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

from django.core.management.base import BaseCommand

from apps.ai.models import AudioAsset
from services.audio import loudness, studio


class Command(BaseCommand):
    """دستورِ manage.py audio_normalize: تراز بلندیِ گفتارهای آمادهٔ یک (یا همهٔ) فروشگاه."""
    help = "تراز بلندیِ گفتارهای آمادهٔ کتابخانهٔ صدا به هدفِ فروشگاه (−۱۸ LUFS، قله ≤ −۱٫۵ dBTP)"

    def add_arguments(self, parser):
        """گزینه‌ها: --store (شناسه؛ خالی ⇒ همه)، --dry-run (فقط اندازه‌گیری)."""
        parser.add_argument("--store", type=int, default=0, help="شناسهٔ فروشگاه؛ خالی ⇒ همهٔ فروشگاه‌ها")
        parser.add_argument("--dry-run", action="store_true", help="فقط اندازه بگیر و گزارش بده؛ فایلی عوض نشود")
        parser.add_argument("--orphans", action="store_true", help="گفتارهای بی‌ردیف (فایل بدونِ AudioAsset) را هم تراز کن (با نسخهٔ پشتیبان)")

    def handle(self, *args, **o):
        """هر گفتارِ READY را می‌سنجد و (بی --dry-run) تراز می‌کند؛ گزارشِ JSON چاپ می‌شود.

        ورودی: --store، --dry-run. مدل‌ها ⇐ AudioAsset (نوشتن: params). اثر جانبی: بازنویسیِ فایلِ صوتی در جا."""
        qs = AudioAsset.objects.filter(kind=AudioAsset.Kind.SPEECH, status=AudioAsset.Status.READY).exclude(file_name="").select_related("store")
        if o["store"]:
            qs = qs.filter(store_id=o["store"])
        rows, changed = [], 0
        for a in qs.order_by("id"):
            if (a.params or {}).get("normalized"):
                continue
            path = studio.asset_path(a)
            if path is None:
                continue
            before = loudness.measure(path) or {}
            row = {"id": a.pk, "title": a.title[:40], "I_before": before.get("input_i"), "TP_before": before.get("input_tp")}
            if not o["dry_run"]:
                target = loudness.target_for(a.store)
                if loudness.normalize_in_place(path, target=target):
                    after = loudness.measure(path) or {}
                    row.update(I_after=after.get("input_i"), TP_after=after.get("input_tp"), target=target)
                    a.params = {**(a.params or {}), "lufs_target": target, "normalized": True}
                    a.duration = studio._probe(path)
                    a.size = path.stat().st_size
                    a.save(update_fields=["params", "duration", "size", "updated_at"])
                    changed += 1
            rows.append(row)
        orphans = self._orphans(o) if o["orphans"] else []
        self.stdout.write(json.dumps({"checked": len(rows), "changed": changed, "dry_run": o["dry_run"], "rows": rows[:40], "orphans": orphans}, ensure_ascii=False))

    def _orphans(self, o) -> list[dict]:
        """گفتارهای بی‌ردیفِ پوشهٔ ``store_<شناسه>`` را می‌سنجد و (بی --dry-run) با نسخهٔ پشتیبان تراز می‌کند. ⇒ فهرستِ {file، I_before، TP_before، I_after، TP_after}.

        «بی‌ردیف»: ``speech_*.wav`` ی که نامش در هیچ ``AudioAsset.file_name`` نیست. با ``--store`` فقط همان فروشگاه. نبودِ ffmpeg ⇒ همان فایل رد می‌شود."""
        known = set(AudioAsset.objects.exclude(file_name="").values_list("file_name", flat=True))
        base = studio.root()
        dirs = [base / f"store_{o['store']}"] if o["store"] else sorted(d for d in base.glob("store_*") if d.is_dir())
        out = []
        for d in dirs:
            for path in sorted(d.glob("speech_*.wav")):
                rel = f"{d.name}/{path.name}"
                if rel in known:
                    continue
                before = loudness.measure(path) or {}
                row = {"file": rel, "I_before": before.get("input_i"), "TP_before": before.get("input_tp")}
                store_id = int(d.name.split("_", 1)[1]) if d.name.split("_", 1)[1].isdigit() else 0
                if not o["dry_run"] and before:
                    from apps.stores.models import Store

                    target = loudness.target_for(Store.objects.filter(pk=store_id).first())
                    keep = d / "_before_normalize"
                    keep.mkdir(exist_ok=True)
                    if not (keep / path.name).exists():
                        shutil.copy2(path, keep / path.name)
                    if loudness.normalize_in_place(Path(path), target=target):
                        after = loudness.measure(path) or {}
                        row.update(I_after=after.get("input_i"), TP_after=after.get("input_tp"), target=target)
                out.append(row)
        return out
