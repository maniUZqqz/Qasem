"""``manage.py motionlib_issue_key`` — ساختِ کلیدِ API ِ «فقط خواندنِ کتابخانهٔ حرکت» برای یک سرویسِ دیگر (مثلاً InstAI).

کلید دامنهٔ ``motionlib`` دارد: فقط نماهای خواندنیِ کتابخانه (LibraryView: فهرست، کلیپ، pose2d، BVH، مدل) را می‌پذیرد؛ نماهای نوشتنیِ
فروشگاه (بارگذاری، حذف، خروجی) کلیدِ API را اصلاً نمی‌پذیرند و APIهای دیگرِ NM دامنهٔ دیگری می‌خواهند.

    manage.py motionlib_issue_key --store 39 --name "InstAI" --env-file /etc/instai/instai.env --url http://127.0.0.1:8040

با --env-file خطوطِ NM_MOTIONLIB_URL و NM_MOTIONLIB_KEY در آن فایل جایگزین/افزوده می‌شوند (مالک و دسترسیِ فایل حفظ می‌شود) و کلیدِ خام
هرگز چاپ نمی‌شود؛ کلیدِ فعالِ قبلی با همان نام روی همان فروشگاه باطل می‌شود (چرخش). بدونِ --env-file کلید یک بار چاپ می‌شود.
"""
from __future__ import annotations

import os
import re
import tempfile

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

SCOPE = "motionlib"


def upsert_env(path: str, values: dict) -> None:
    """خطوطِ KEY=VALUE را در فایلِ env جایگزین یا اضافه می‌کند (اتمی؛ مالک/دسترسی حفظ). ورودی: مسیر، {کلید: مقدار}. اثر: نوشتنِ فایل."""
    try:
        with open(path, encoding="utf-8") as fh:
            lines = fh.read().splitlines()
        st = os.stat(path)
    except FileNotFoundError:
        lines, st = [], None
    done = set()
    out = []
    for ln in lines:
        m = re.match(r"^\s*([A-Z0-9_]+)=", ln)
        if m and m.group(1) in values:
            if m.group(1) in done:
                continue
            out.append("%s=%s" % (m.group(1), values[m.group(1)]))
            done.add(m.group(1))
        else:
            out.append(ln)
    missing = [k for k in values if k not in done]
    if missing:
        out.append("")
        out.append("# --- NMarketing motion library (read-only key; manage.py motionlib_issue_key) ---")
        out += ["%s=%s" % (k, values[k]) for k in missing]
    d = os.path.dirname(os.path.abspath(path))
    fd, tmp = tempfile.mkstemp(dir=d, prefix=".motionlib-env-")
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write("\n".join(out) + "\n")
    if st is not None:
        os.chmod(tmp, st.st_mode & 0o7777)
        try:
            os.chown(tmp, st.st_uid, st.st_gid)
        except PermissionError:
            pass
    else:
        os.chmod(tmp, 0o640)
    os.replace(tmp, path)


class Command(BaseCommand):
    """ساخت/چرخشِ کلیدِ API با دامنهٔ motionlib."""
    help = "کلیدِ API ِ فقط‌خواندنیِ کتابخانهٔ حرکت (دامنهٔ motionlib) می‌سازد و اختیاری در فایلِ env می‌نویسد."

    def add_arguments(self, p):
        """گزینه‌ها: --store، --name، --env-file، --url."""
        p.add_argument("--store", type=int, required=True, help="شناسهٔ فروشگاهی که کلید به آن تعلق دارد")
        p.add_argument("--name", default="InstAI — کتابخانهٔ حرکت (فقط خواندن)")
        p.add_argument("--env-file", default="", help="فایلِ env ِ سرویسِ گیرنده (کلید فقط آن‌جا نوشته می‌شود)")
        p.add_argument("--url", default="http://127.0.0.1:8040", help="نشانیِ NM از دیدِ سرویسِ گیرنده")

    def handle(self, *a, **o):
        """کلید می‌سازد؛ با --env-file آن را در فایل می‌نویسد و فقط پیشوند را گزارش می‌کند."""
        from apps.api_platform.models import APIKey, generate_key
        from apps.stores.models import Store
        store = Store.objects.filter(pk=o["store"]).first()
        if store is None:
            raise CommandError("فروشگاه %s نیست." % o["store"])
        raw, prefix, h = generate_key()
        old = APIKey.objects.filter(store=store, name=o["name"][:80], revoked_at__isnull=True)
        key = APIKey.objects.create(store=store, name=o["name"][:80], prefix=prefix, key_hash=h, scopes=[SCOPE])
        if o["env_file"]:
            upsert_env(o["env_file"], {"NM_MOTIONLIB_URL": o["url"].rstrip("/"), "NM_MOTIONLIB_KEY": raw})
            n = old.exclude(pk=key.pk).update(revoked_at=timezone.now(), is_active=False)
            self.stdout.write("key %s… (scope %s, store %s) written to %s; %d older key(s) revoked" % (prefix, SCOPE, store.pk, o["env_file"], n))
        else:
            self.stdout.write("key (shown once): %s" % raw)
