"""گفتارهای آمادهٔ کتابخانهٔ صدا را به هدفِ بلندیِ فروشگاه (−۱۸ LUFS، قلهٔ ≤ −۱٫۵ dBTP) می‌رساند (``services/audio/loudness.py``).

    python manage.py audio_normalize --store 34 --dry-run     # فقط اندازه می‌گیرد و گزارش می‌دهد
    python manage.py audio_normalize --store 34               # فایل‌ها را در جا تراز می‌کند (``params.normalized``)

چرا: گفتارهای ساخته‌شده پیش از ۱۲/۰۵ بی‌تراز ذخیره شده بودند (Piper با قلهٔ −۰٫۰ dBFS، MOSS ~۱۰ dB کم‌صدا). فقط ``SPEECH`` با وضعیتِ READY که هنوز تراز نشده؛ اجرای دوباره بی‌اثر
است. موسیقی و افکت دست نمی‌خورد. نبودِ فایل یا ffmpeg ⇒ همان ردیف رد می‌شود.
"""
from __future__ import annotations

import json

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
        self.stdout.write(json.dumps({"checked": len(rows), "changed": changed, "dry_run": o["dry_run"], "rows": rows[:40]}, ensure_ascii=False))
