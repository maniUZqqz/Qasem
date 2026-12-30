"""مایگریشنِ دادهٔ «0003_brand_name» از اپِ panel: نامِ قدیمیِ برنامه (آپ‌مارکت) در توضیحِ دسته‌ها و صفحه‌های پنل به NMarketing.

سایت حالا nmarketing.ir است؛ پیامی که خود را «آپ‌مارکت» معرفی کند با نشانیِ سایت نمی‌خواند. فقط همین نام عوض می‌شود و بقیهٔ متن (از جمله
ویرایش‌های مالک) دست نمی‌خورد. ساختارِ جدول عوض نمی‌شود.
"""
from django.db import migrations

OLD = "آپ‌مارکت"
PAIRS = (("NMarketing (%s)" % OLD, "NMarketing"), (OLD, "NMarketing"))


def renamed(text):
    """همان متن با نامِ تازه."""
    for old, new in PAIRS:
        text = text.replace(old, new)
    return text


def rename(apps, schema_editor):
    """نام را در ردیف‌هایی که نامِ قدیمی دارند عوض می‌کند."""
    Model = apps.get_model("panel", "PanelSection")
    for field in ("description",):
        for row in Model.objects.filter(**{field + "__contains": OLD}):
            Model.objects.filter(pk=row.pk).update(**{field: renamed(getattr(row, field))[:Model._meta.get_field(field).max_length or None]})
    Model = apps.get_model("panel", "PanelPage")
    for field in ("description",):
        for row in Model.objects.filter(**{field + "__contains": OLD}):
            Model.objects.filter(pk=row.pk).update(**{field: renamed(getattr(row, field))[:Model._meta.get_field(field).max_length or None]})


class Migration(migrations.Migration):
    """نامِ قدیمی ⇐ NMarketing (فقط داده)."""

    dependencies = [("panel", "0002_retire_tonight_page")]

    operations = [migrations.RunPython(rename, migrations.RunPython.noop)]
