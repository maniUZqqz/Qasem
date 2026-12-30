"""مایگریشنِ دادهٔ «0005_brand_name» از اپِ growth_outreach: نامِ قدیمیِ برنامه (آپ‌مارکت) در قالب‌های پیام به NMarketing.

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
    Model = apps.get_model("growth_outreach", "MessageTemplate")
    for field in ("name", "subject", "body"):
        for row in Model.objects.filter(**{field + "__contains": OLD}):
            Model.objects.filter(pk=row.pk).update(**{field: renamed(getattr(row, field))[:Model._meta.get_field(field).max_length or None]})


class Migration(migrations.Migration):
    """نامِ قدیمی ⇐ NMarketing (فقط داده)."""

    dependencies = [("growth_outreach", "0004_instagram_tone")]

    operations = [migrations.RunPython(rename, migrations.RunPython.noop)]
