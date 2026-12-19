"""محتوای ساخته‌شدهٔ برنامه‌های بازاریابیِ یک فروشگاه را با سازنده‌های امروز اصلاح می‌کند (``apps/mktplan/repair.py``).

    python manage.py mktplan_repair --store 39                       # همهٔ گام‌ها
    python manage.py mktplan_repair --store 39 --only prices,numbers # فقط این گام‌ها (prices | character | numbers | spoken | texts | brand | drafts | fresh | linesync | docs | visuals | links | cycles | ideas | queue | labels | calendar)
    python manage.py mktplan_repair --store 39 --only spoken --respell "ABAone=اباوان"
    python manage.py mktplan_repair --store 34 --only drafts,fresh,ideas,labels,calendar   # (۱۲/۱۳) دورِ تازهٔ بی‌تکرار، ایده‌های پر، برچسب‌ها، تقویم

فقط محتوای دست‌نخورده عوض می‌شود (متنِ ویرایش‌شده، کارِ تأییدشده/ردشده و خروجیِ تمام‌شده نه)؛ اجرای دوباره بی‌اثر است؛ هیچ‌چیز منتشر یا فرستاده نمی‌شود.
"""
from __future__ import annotations

import json

from django.core.management.base import BaseCommand, CommandError

from apps.mktplan import repair
from apps.stores.models import Store


class Command(BaseCommand):
    """دستورِ manage.py mktplan_repair: اصلاحِ محتوای برنامه‌های بازاریابی (قیمتِ «رایگان»، شخصیتِ نابه‌جا، عددِ خط، متنِ تکراری، املای تلفظ)."""
    help = "اصلاحِ محتوای ساخته‌شدهٔ برنامهٔ بازاریابیِ یک فروشگاه با سازنده‌های امروز (idempotent)"

    def add_arguments(self, parser):
        """گزینه‌های خطِ فرمان: --store (شناسه)، --only (گام‌ها با کاما)، --respell «نام=املا» (قابلِ تکرار)، --json.

        ورودی: parser.
        """
        parser.add_argument("--store", type=int, required=True, help="شناسهٔ فروشگاه")
        parser.add_argument("--only", default="", help=f"گام‌ها با کاما؛ از: {', '.join(repair.STEPS)}؛ خالی ⇒ همه")
        parser.add_argument("--respell", action="append", default=[], help="«نام=املای تلفظ»، مثلاً ABAone=اباوان (برای گامِ spoken؛ قابلِ تکرار)")
        parser.add_argument("--json", action="store_true", help="گزارشِ پایانی را به‌صورتِ JSON بنویس")

    def handle(self, *args, **o):
        """گام‌های اصلاح را اجرا و گزارشِ هر گام را چاپ می‌کند. فروشگاه یا گامِ ناشناخته ⇒ CommandError.

        ورودی: *args, **o. مدل‌ها ⇐ خواندن: Store. اثر جانبی: اصلاحِ محتوای فروشگاه (ماژولِ repair).
        """
        store = Store.objects.filter(pk=o["store"]).first()
        if store is None:
            raise CommandError("فروشگاه پیدا نشد.")
        steps = tuple(x.strip() for x in o["only"].split(",") if x.strip()) or repair.STEPS
        bad = [x for x in steps if x not in repair.STEPS]
        if bad:
            raise CommandError(f"گامِ ناشناخته: {', '.join(bad)} (مجاز: {', '.join(repair.STEPS)})")
        respell = {}
        for raw in o["respell"]:
            name, _, spoken = raw.partition("=")
            if not name.strip() or not spoken.strip():
                raise CommandError("--respell باید «نام=املا» باشد.")
            respell[name.strip()] = spoken.strip()
        rep = repair.repair_store(store, steps=steps, respell=respell, log=lambda m: self.stdout.write(m))
        self.stdout.write(json.dumps(rep, ensure_ascii=False) if o["json"] else "گزارش: " + json.dumps(rep, ensure_ascii=False))
