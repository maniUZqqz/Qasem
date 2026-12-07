"""دستورِ `manage.py price_inquiry_audit`: گزارشِ فقط‌خواندنیِ «قیمتِ ۰» در متن‌های تولیدشده برای محصولاتِ «استعلام قیمت».

    python manage.py price_inquiry_audit              # همهٔ فروشگاه‌ها
    python manage.py price_inquiry_audit --store 39   # یک فروشگاه
    python manage.py price_inquiry_audit --json       # خروجیِ ماشین‌خوان

هیچ ردیفی را عوض نمی‌کند و چیزی را به بیرون نمی‌فرستد؛ منطقِ وارسی در ``apps.products.inquiry_audit`` است. اگر «متنِ مشکوک» پیدا شد، همان متن را با دکمهٔ
بازسازیِ خودِ برنامه (کپشنِ تازه / تحلیلِ دوباره) بسازید؛ پرامپتِ تازه برای محصولِ استعلامی «NOT PUBLISHED — sold by inquiry» می‌نویسد.
"""
from __future__ import annotations

import json

from django.core.management.base import BaseCommand

from apps.products import inquiry_audit


class Command(BaseCommand):
    """گزارشِ فقط‌خواندنیِ نشتِ «قیمتِ ۰» برای محصولاتِ استعلامی."""

    help = "محصولاتِ «استعلام قیمت» و متن‌های تولیدشدهٔ مشکوکِ آن‌ها (کپشن، فیلم‌نامه، هوشِ محصول، کارهای پرامپتی) را می‌شمارد؛ چیزی را عوض نمی‌کند."

    def add_arguments(self, parser):
        """گزینه‌ها: --store (یک فروشگاه) و --json (خروجیِ ماشین‌خوان)."""
        parser.add_argument("--store", type=int, default=None, help="فقط همین فروشگاه")
        parser.add_argument("--json", action="store_true", help="خروجی را JSON چاپ کن")

    def handle(self, *args, **opts):
        """وارسی را اجرا و چاپ می‌کند؛ کدِ خروج همیشه ۰ است (گزارش است، نه آزمونِ شکست)."""
        report = inquiry_audit.audit(opts["store"])
        if opts["json"]:
            self.stdout.write(json.dumps(report, ensure_ascii=False, indent=2))
            return
        if not report["stores"]:
            self.stdout.write("هیچ فروشگاهی محصولِ «استعلام قیمت» یا قیمتِ صفر ندارد.")
            return
        for row in report["stores"]:
            self.stdout.write(f"فروشگاه {row['id']} «{row['name']}»: {row['inquiry']} محصولِ استعلامی، {row['free_zero']} محصولِ قیمتِ صفرِ بدونِ استعلام (رایگانِ واقعی؛ دست‌نخورده).")
            if row["suspects"]:
                self.stdout.write(f"  متنِ مشکوکِ تولیدشده: {len(row['suspects'])}")
                for s in row["suspects"][:40]:
                    self.stdout.write(f"    - {s['kind']} #{s['id']} (محصول {s['product_id']}) {s['field']}: …{s['text']}…")
                self.stdout.write("  ⇒ این متن‌ها را با دکمهٔ بازسازیِ برنامه دوباره بسازید (دستی ویرایش نکنید).")
            else:
                self.stdout.write("  متنِ تولیدشده‌ای با نشانهٔ قیمتِ صفر برای محصولاتِ استعلامی نیست.")
            jobs = row["jobs"]
            if jobs["total"]:
                states = "، ".join(f"{k}: {v}" for k, v in sorted(jobs["by_state"].items()))
                self.stdout.write(f"  کارِ پرامپتیِ قدیمی با «Price: 0.00» برای محصولِ استعلامی: {jobs['total']} ({states}) — فقط سابقه‌اند؛ پرامپتِ تازه آن خط را نمی‌نویسد.")
