"""مهاجرتِ داده: یکسان‌سازیِ قدِ مدل‌ها به متر و متمایز کردنِ نامِ کلیپ‌های عمومیِ هم‌نام.

* قدِ ذخیره‌شده پیش‌تر به «واحدِ فایل» بود (۰٫۹۶ تا ۴٫۱۵)؛ حالا همان قاعدهٔ خروجیِ Blender: کمتر از ۰٫۵ یا بیشتر از ۲٫۶ ⇒ ۱٫۷۵ متر.
  قدِ خام و ضریب در report (raw_height_units، unit_scale) می‌ماند تا برگشت ممکن باشد.
* دو کلیپِ «اکشن: غلت» (Roll و Roll_RM) ⇒ نسخهٔ _RM «(با جابه‌جایی)» می‌شود (همان قاعدهٔ catalog.dedupe_label).
برگشت: قدِ خام از report بازگردانده می‌شود؛ نام‌ها دست نمی‌خورند (بی‌خطر).
"""
from django.db import migrations


def _norm(raw):
    """قدِ خام ⇒ (قد به متر، ضریب) — رونوشتِ ثابتِ ingest.normalized_height (مهاجرت نباید به کدِ زندهٔ برنامه وابسته باشد)."""
    try:
        raw = float(raw or 0.0)
    except (TypeError, ValueError):
        return 0.0, 1.0
    if raw <= 0:
        return 0.0, 1.0
    if raw > 2.6 or raw < 0.5:
        return 1.75, round(1.75 / raw, 4)
    return round(raw, 3), 1.0


def forwards(apps, schema_editor):
    """قدِ همهٔ مدل‌ها را یکسان و نامِ کلیپ‌های عمومیِ هم‌نام را متمایز می‌کند (idempotent)."""
    M = apps.get_model("motionlib", "CharacterModel")
    C = apps.get_model("motionlib", "MotionClip")
    for m in M.objects.all():
        rep = dict(m.report or {})
        if "raw_height_units" in rep:
            continue
        h, k = _norm(m.height_m)
        rep["raw_height_units"], rep["unit_scale"] = m.height_m, k
        m.height_m, m.report = h, rep
        m.save(update_fields=["height_m", "report"])
    seen = set()
    rows = list(C.objects.filter(visibility="global").order_by("slug").values_list("pk", "slug", "name_fa", "source_ref"))
    taken = {r[2] for r in rows}
    for pk, slug, name, ref in rows:
        if name not in seen:
            seen.add(name)
            continue
        ref = (ref or "").strip()
        new = ("%s (با جابه‌جایی)" % name) if ref.lower().endswith("_rm") else ("%s — %s" % (name, ref or slug))
        new = new[:160]
        if new in taken:
            new = ("%s — %s" % (name, slug))[:160]
        C.objects.filter(pk=pk).update(name_fa=new)
        taken.add(new)
        seen.add(new)


def backwards(apps, schema_editor):
    """قدِ خام را از report برمی‌گرداند."""
    M = apps.get_model("motionlib", "CharacterModel")
    for m in M.objects.all():
        rep = dict(m.report or {})
        if "raw_height_units" not in rep:
            continue
        m.height_m = float(rep.pop("raw_height_units") or 0.0)
        rep.pop("unit_scale", None)
        m.report = rep
        m.save(update_fields=["height_m", "report"])


class Migration(migrations.Migration):
    """مهاجرتِ دادهٔ ۰۰۰۲ (بی‌تغییرِ ساختار)."""

    dependencies = [("motionlib", "0001_initial")]
    operations = [migrations.RunPython(forwards, backwards)]
