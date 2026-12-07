"""``audio_normalize --orphans`` (۱۲/۰۶): گفتارِ بی‌ردیفِ کتابخانهٔ صدا (فایل هست، ``AudioAsset`` نیست) گزارش و (بی --dry-run) با نسخهٔ پشتیبان تراز می‌شود.

ffmpeg صدا زده نمی‌شود: ``loudness.measure`` و ``normalize_in_place`` جعلی‌اند. هیچ دادهٔ واقعی‌ای نیست.
"""
import io
import json
from pathlib import Path
from unittest import mock

from django.contrib.auth.models import User
from django.core.management import call_command
from django.test import TestCase

from apps.ai.audio_library_models import AudioAsset
from apps.stores.models import Store
from services.audio import loudness, studio


class OrphanSpeechTests(TestCase):
    """فایلِ بی‌ردیف تراز می‌شود؛ فایلِ دارای ردیف و فروشگاهِ دیگر دست نمی‌خورد."""

    def setUp(self):
        """یک فروشگاه با یک گفتارِ ثبت‌شده، یک گفتارِ بی‌ردیف و یک گفتارِ بی‌ردیفِ فروشگاهِ دیگر (فایل‌های ساختگی)."""
        owner = User.objects.create_user("ao-owner", password="x")
        self.store = Store.objects.create(owner=owner, name="الف")
        self.other = Store.objects.create(owner=owner, name="ب")
        self.dir = studio.root() / f"store_{self.store.pk}"
        self.dir.mkdir(parents=True, exist_ok=True)
        self.known = self.dir / "speech_known.wav"
        self.orphan = self.dir / "speech_orphan.wav"
        self.known.write_bytes(b"RIFFknown")
        self.orphan.write_bytes(b"RIFForphan")
        AudioAsset.objects.create(store=self.store, kind=AudioAsset.Kind.SPEECH, status=AudioAsset.Status.READY, title="ثبت‌شده",
                                  file_name=f"store_{self.store.pk}/speech_known.wav", params={"normalized": True})
        self.other_dir = studio.root() / f"store_{self.other.pk}"
        self.other_dir.mkdir(parents=True, exist_ok=True)
        (self.other_dir / "speech_other.wav").write_bytes(b"RIFFother")

    def _run(self, *args):
        """دستور را با دو تابعِ جعلیِ اندازه‌گیری/تراز اجرا می‌کند ⇒ (JSON خروجی، جعلیِ تراز)."""
        out = io.StringIO()
        with mock.patch.object(loudness, "measure", return_value={"input_i": "-15.4", "input_tp": "0.5"}), \
                mock.patch.object(loudness, "normalize_in_place", return_value=True) as norm:
            call_command("audio_normalize", "--store", str(self.store.pk), *args, stdout=out)
        return json.loads(out.getvalue()), norm

    def test_dry_run_reports_the_orphan_and_touches_nothing(self):
        """--orphans --dry-run: فقط فایلِ بی‌ردیفِ همین فروشگاه گزارش می‌شود؛ تراز و پشتیبان نیست."""
        rep, norm = self._run("--orphans", "--dry-run")
        self.assertEqual([r["file"] for r in rep["orphans"]], [f"store_{self.store.pk}/speech_orphan.wav"])
        self.assertEqual(rep["orphans"][0]["I_before"], "-15.4")
        norm.assert_not_called()
        self.assertFalse((self.dir / "_before_normalize").exists())

    def test_real_run_levels_the_orphan_with_a_backup(self):
        """--orphans: فایلِ بی‌ردیف تراز و نسخهٔ اصلی در ``_before_normalize`` نگه داشته می‌شود؛ بدونِ --orphans فایلِ بی‌ردیف را نمی‌بیند."""
        rep, norm = self._run("--orphans")
        norm.assert_called_once()
        self.assertEqual(Path(norm.call_args.args[0]).name, "speech_orphan.wav")
        self.assertEqual((self.dir / "_before_normalize" / "speech_orphan.wav").read_bytes(), b"RIFForphan")
        self.assertEqual(len(rep["orphans"]), 1)
        rep2, norm2 = self._run()
        self.assertEqual(rep2["orphans"], [])
        norm2.assert_not_called()
