"""دستورِ مدیریتیِ `manage.py seed_plans`: پلن‌های فروش را از data.json می‌سازد یا به‌روز می‌کند

Create the sellable plans, matching the pitch deck's data.json.

    python manage.py seed_plans

Safe to run on every deploy: a plan that already exists is left exactly as the
admin last saved it (price, quotas, limits); only missing plans are created.
`--reset` overwrites them with the file's values again.

The first time plans are created, every store that already exists gets a free,
never-expiring access, so switching billing on changes nothing for them.
"""
import json
from pathlib import Path

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from apps.billing import services
from apps.billing.models import Plan, Subscription
from apps.stores.models import Store

# دیتا/1-داده/data.json — the pitch deck's single source of truth
_PARENTS = Path(__file__).resolve().parents
DATA = _PARENTS[min(7, len(_PARENTS) - 1)] / "دیتا" / "0-منبع" / "data.json"

FALLBACK = [
    {"id": "start", "name": "استارت", "price": 690000, "video_sec": 15, "posters": 5, "captions": 5},
    {"id": "pro", "name": "حرفه‌ای", "price": 1490000, "video_sec": 45, "posters": 15, "captions": 15},
    {"id": "unlimited", "name": "بی‌نهایت", "price": 3490000, "video_sec": 120, "posters": 40, "captions": 40},
]

TRIAL = {
    "slug": "trial", "name": "دوره آزمایشی", "price_toman": 0,
    "description": "دو هفته رایگان — بدون کارت بانکی",
    "video_seconds": 15, "images": 5, "captions": 5,
    "is_trial": True, "trial_days": 14, "is_public": False, "sort_order": 0,
    "max_products": 10, "allows_publishing": False, "allows_sales_agent": True,
}


class Command(BaseCommand):
    """دستورِ مدیریتیِ جنگو: پلن‌های فروش را از data.json می‌سازد یا به‌روز می‌کند."""

    help = "پلن‌های فروشِ ناموجود را می‌سازد (قیمت‌های ویرایش‌شده دست نمی‌خورند)"

    def add_arguments(self, parser):
        """گزینه‌ها و آرگومان‌های خطِ فرمانِ دستور را تعریف می‌کند: --file."""
        parser.add_argument("--file", default=str(DATA), help="مسیر data.json")
        parser.add_argument("--reset", action="store_true", help="پلن‌های موجود را هم با مقدارهای فایل بازنویسی کن")

    @transaction.atomic
    def handle(self, *args, **options):
        """پلن‌های ناموجود را می‌سازد و به فروشگاه‌های پیش از فروشِ اشتراک دسترسیِ همیشگی می‌دهد؛
        اجرای دوباره بی‌خطر است (ویرایش‌های ادمین می‌ماند).
        """
        # پیش از ساختِ هر پلن: آیا فروشِ اشتراک همین حالا برای نخستین بار روشن می‌شود؟
        since = (Plan.objects.exclude(slug=services.COMPLIMENTARY_SLUG)
                 .order_by("created_at").values_list("created_at", flat=True).first())
        first_time = since is None
        since = since or timezone.now()
        save = Plan.objects.update_or_create if options.get("reset") else Plan.objects.get_or_create
        packages = self._packages(Path(options["file"]))

        plan, created = save(slug=TRIAL["slug"], defaults=TRIAL)
        self.stdout.write(f"  {'+' if created else '='} {plan.name}")

        for order, pkg in enumerate(packages, start=1):
            plan, created = save(
                slug=pkg["id"],
                defaults={
                    "name": pkg["name"],
                    "price_toman": pkg["price"],
                    "video_seconds": pkg["video_sec"],
                    "images": pkg["posters"],
                    "captions": pkg["captions"],
                    "sort_order": order,
                    "is_public": True,
                    "is_trial": False,
                    "max_products": 0,
                    "allows_publishing": True,
                    "allows_sales_agent": True,
                    "description": (
                        f"{pkg['video_sec']} ثانیه ویدیو · {pkg['posters']} تصویر · "
                        f"{pkg['captions']} کپشن در ماه"
                    ),
                },
            )
            self.stdout.write(f"  {'+' if created else '='} {plan.name} — {plan.price_toman:,}")

        granted = 0
        old = Store.objects.filter(created_at__lte=since)
        if first_time:
            # هر چه آزمایشیِ پرداخت‌نشده دارد هم «از پیش» است
            old = old.exclude(payments__status="PAID")
        else:
            old = old.exclude(pk__in=Subscription.objects.values("store_id"))
        for store in old.distinct():
            if not Subscription.objects.filter(store=store, complimentary=True).exists():
                services.grant_complimentary(store)
                granted += 1
        self.stdout.write(f"دسترسی همیشگی به {granted} فروشگاهِ پیشین داده شد.")
        self.stdout.write(self.style.SUCCESS(f"{Plan.objects.count()} پلن آماده است."))

    def _packages(self, path: Path):
        """فهرستِ بسته‌ها را از فایلِ JSON (کلیدِ `packages`) می‌خواند؛ اگر فایل نبود یا خراب بود از
        `FALLBACK` استفاده می‌کند.
        """
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            packages = data["packages"]
            self.stdout.write(f"از {path.name} خوانده شد.")
            return packages
        except Exception as exc:  # noqa: BLE001 — the deck may not be shipped
            self.stdout.write(
                self.style.WARNING(f"data.json خوانده نشد ({exc}); از مقادیر پیش‌فرض استفاده می‌شود.")
            )
            return FALLBACK
