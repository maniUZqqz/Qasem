"""مهاجرتِ ۰۰۰۴: فایلِ سندهای پرونده خصوصی می‌شود.

* `DealDocument.original_name` (نامِ اصلیِ فایلِ آپلودشده برای نمایش) اضافه می‌شود.
* `DealDocument.file` به مخزنِ خصوصیِ `<NM_DATA_DIR>/trade_private/` با نامِ تصادفی (uuid) منتقل می‌شود (پیش‌تر زیرِ `/media/trade/docs/…`
  با نامِ اصلی و بدونِ احرازِ هویت قابلِ دانلود بود).
* فایل‌های قدیمیِ زیرِ MEDIA_ROOT (اگر باشند) به مخزنِ خصوصی کپی و از جای عمومی پاک می‌شوند؛ برگشت (reverse) آن‌ها را برنمی‌گرداند.
"""
import os
import shutil
from pathlib import Path

from django.conf import settings
from django.db import migrations, models

import apps.trade.models_core


def move_public_files(apps_registry, schema_editor):
    """فایل‌های سندِ زیرِ `trade/docs/` در MEDIA_ROOT را به مخزنِ خصوصی با نامِ تصادفی می‌برد و مسیر و نامِ اصلی را در ردیف ثبت می‌کند.

    ردیفی که فایلش روی دیسک نیست دست‌نخورده می‌ماند (نامِ قدیمی؛ دانلودش ۴۰۴ می‌دهد). مسیرِ مقصد را `trade_doc_path` می‌سازد.
    """
    Doc = apps_registry.get_model("trade", "DealDocument")
    media = Path(settings.MEDIA_ROOT)
    private = Path(settings.NM_DATA_DIR) / "trade_private"
    for d in Doc.objects.exclude(file="").exclude(file__isnull=True):
        name = d.file.name
        if not name.startswith("trade/docs/"):
            continue
        src = media / name
        if not src.is_file():
            continue
        new_rel = apps.trade.models_core.trade_doc_path(None, name)
        dst = private / new_rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        d.file = new_rel
        d.original_name = os.path.basename(name)[:200]
        d.save(update_fields=["file", "original_name"])
        try:
            src.unlink()
        except OSError:
            pass


def noop(apps_registry, schema_editor):
    """برگشت: فایل‌ها به جای عمومی برنمی‌گردند (عمداً)."""


class Migration(migrations.Migration):
    """۰۰۰۴: فایلِ سندها خصوصی و با نامِ تصادفی."""

    dependencies = [
        ("trade", "0003_ext_market_customs"),
    ]

    operations = [
        migrations.AddField(
            model_name="dealdocument",
            name="original_name",
            field=models.CharField(blank=True, max_length=200, verbose_name="نامِ اصلیِ فایلِ آپلودشده"),
        ),
        migrations.AlterField(
            model_name="dealdocument",
            name="file",
            field=models.FileField(blank=True, null=True, storage=apps.trade.models_core.PrivateTradeStorage(), upload_to=apps.trade.models_core.trade_doc_path, verbose_name="فایل"),
        ),
        migrations.RunPython(move_public_files, noop),
    ]
