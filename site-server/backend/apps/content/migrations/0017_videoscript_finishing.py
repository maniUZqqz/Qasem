"""مایگریشنِ Django «0017_videoscript_finishing» از اپِ content: افزودنِ فیلدِ
videoscript.finishing.
"""

from django.db import migrations, models


class Migration(migrations.Migration):
    """کلاسِ «migration» (زیرکلاسِ migrations.Migration)؛ ویژگی‌ها: dependencies، operations."""

    dependencies = [
        ("content", "0016_videoscene_speaker_on_camera"),
    ]

    operations = [
        migrations.AddField(
            model_name="videoscript",
            name="finishing",
            field=models.JSONField(blank=True, default=dict),
        ),
    ]
