"""هشتگ‌های کپشن‌های ذخیره‌شده را یکدست می‌کند: همه با «#»، بی‌تکرار («چغر» و «#چغر»)، برچسبِ لاتینِ فنی (#pdf) فارسی.

    python manage.py tidy_caption_hashtags --store 34 --check    # فقط فهرستِ تغییرها
    python manage.py tidy_caption_hashtags --store 34            # اعمال

فقط قالبِ برچسب‌ها عوض می‌شود (معنا و متنِ کپشن نه)؛ اجرای دوباره بی‌اثر است؛ چیزی منتشر یا فرستاده نمی‌شود (۱۲/۰۵، آزمونِ بازار P1-13).
"""
from __future__ import annotations

from django.core.management.base import BaseCommand

from apps.content import hashtags as hashtag_tools
from apps.content.models import Caption


class Command(BaseCommand):
    """دستورِ manage.py tidy_caption_hashtags: یکدست‌سازیِ هشتگ‌های کپشن‌ها."""
    help = "هشتگ‌های کپشن‌های ذخیره‌شده را یکدست می‌کند (با #، بی‌تکرار، لاتینِ فنی فارسی)"

    def add_arguments(self, parser):
        """گزینه‌ها: --store (شناسه؛ خالی ⇒ همه)، --check (فقط گزارش)."""
        parser.add_argument("--store", type=int, default=0, help="شناسهٔ فروشگاه؛ خالی ⇒ همه")
        parser.add_argument("--check", action="store_true", help="فقط بگو چه چیزی عوض می‌شود")

    def handle(self, *args, **o):
        """هر کپشن را می‌خواند و اگر هشتگ‌هایش یکدست نبود (در حالتِ بی --check) ذخیره می‌کند؛ شمارش را چاپ می‌کند.

        ورودی: --store، --check. مدل‌ها ⇐ Caption (نوشتن: hashtags). اثر جانبی: بازنویسیِ فیلدِ hashtags."""
        qs = Caption.objects.all()
        if o["store"]:
            qs = qs.filter(product__store_id=o["store"])
        changed = 0
        for c in qs.order_by("id"):
            new = hashtag_tools.tidy(c.hashtags)
            if c.hashtags and new != list(c.hashtags):
                changed += 1
                self.stdout.write(f"#{c.pk}: {c.hashtags} ⇒ {new}")
                if not o["check"]:
                    c.hashtags = new
                    c.save(update_fields=["hashtags", "updated_at"])
        self.stdout.write(f"{'نیاز به تغییر' if o['check'] else 'تغییر کرد'}: {changed} کپشن")
