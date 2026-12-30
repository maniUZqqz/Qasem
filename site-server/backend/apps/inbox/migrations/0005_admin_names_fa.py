"""نامِ فارسیِ جدول‌ها در ادمین (فقط برچسب؛ هیچ تغییری در دیتابیس نیست)."""

from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ("inbox", "0004_inboxsettings_public_base_url"),
    ]

    operations = [
        migrations.AlterModelOptions(
            name="broadcast",
            options={
                "ordering": ["-created_at"],
                "verbose_name": "پیامِ گروهی",
                "verbose_name_plural": "پیام\u200cهای گروهی",
            },
        ),
        migrations.AlterModelOptions(
            name="cannedreply",
            options={
                "ordering": ["title"],
                "verbose_name": "پاسخِ آماده",
                "verbose_name_plural": "پاسخ\u200cهای آماده",
            },
        ),
        migrations.AlterModelOptions(
            name="followup",
            options={
                "ordering": ["due_at"],
                "verbose_name": "پیگیری",
                "verbose_name_plural": "پیگیری\u200cها",
            },
        ),
        migrations.AlterModelOptions(
            name="satisfactionsurvey",
            options={
                "verbose_name": "نظرسنجیِ رضایت",
                "verbose_name_plural": "نظرسنجی\u200cهای رضایت",
            },
        ),
        migrations.AlterModelOptions(
            name="segment",
            options={
                "ordering": ["name"],
                "verbose_name": "گروهِ مخاطب",
                "verbose_name_plural": "گروه\u200cهای مخاطب",
            },
        ),
        migrations.AlterModelOptions(
            name="webhookendpoint",
            options={
                "verbose_name": "نشانیِ وب\u200cهوک",
                "verbose_name_plural": "نشانی\u200cهای وب\u200cهوک",
            },
        ),
    ]
