"""فروشگاه را از روی سایتِ خودِ مالک می‌سازد: خزشِ مؤدبانه ⇒ snapshot ⇒ فروشگاه + برند + محصول + عکس. تکرارپذیر (اجرای دوباره چیزی دوبرابر نمی‌کند).

    python manage.py site_store_import --url https://example.com --owner-id 2
    python manage.py site_store_import --url https://example.com --like-store 34          # همان مالکِ فروشگاهِ ۳۴
    python manage.py site_store_import --url https://example.com --owner-id 2 --langs fa,en --brief brief.json
    python manage.py site_store_import --url https://example.com --owner-id 2 --no-crawl   # از خزشِ ذخیره‌شدهٔ قبلی
    python manage.py site_store_import --url https://example.com --snapshot-only           # فقط خزش و snapshot، بدونِ نوشتن در دیتابیس
    python manage.py site_store_import --url https://example.com --owner-id 2 --plans starter,lines   # بعد از ساختِ فروشگاه، برنامه‌های بازاریابی را هم بساز و اجرا کن
    python manage.py site_store_import --url https://example.com --owner-id 2 --plans lines --lines "آبپاش,شیرآلات"   # خط‌های اصلی را خودتان بگویید

حجم: پیش‌فرض «سبک» است (مهم‌ترین ~۴۸ محصول، یک عکسِ WebP ِ ≤۱۲۰۰px، جدولِ سایز به‌صورتِ متنِ فشرده، خزشِ خام بعد از ورود پاک می‌شود):

    --max-products 60 --max-images 2 --image-px 1200 --image-quality 80 --variant-rows 0 --keep-raw      # تنظیمِ دستی
    --full                                                    # ورودِ کامل: همهٔ محصول‌ها، ردیفِ سایز، عکس‌های بزرگ‌تر (سنگین)
    --export-pack DIR [--source-dir RAW]                      # از خزشِ خام «بستهٔ فشرده» (حقایق + عکسِ کوچکِ محصول‌های مهم) بساز؛ دیتابیس دست‌نخورده
    --source-dir DIR --no-crawl                               # فروشگاه را از روی یک بسته/پوشهٔ خزش بساز، بی‌شبکه

هیچ‌چیز منتشر یا فرستاده نمی‌شود. حقایقِ استخراج‌شده زیرِ NM_DATA_DIR/site_crawls/<میزبان>/snapshot.json می‌ماند.
"""
from __future__ import annotations

import json

from django.contrib.auth.models import User
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError

from apps.stores.models import Store

from apps.site_import import services
from apps.site_import.crawler import CrawlError
from apps.site_import.lean import ImportOptions


class Command(BaseCommand):
    """دستورِ manage.py site_store_import: ورودِ فروشگاه از روی سایت."""
    help = "ساختِ فروشگاه و محصول‌ها از روی سایتِ مالک (خزشِ مؤدبانه، یک درخواست در ثانیه)"

    def add_arguments(self, parser):
        """تعریفِ گزینه‌های خطِ فرمان."""
        parser.add_argument("--url", required=True)
        parser.add_argument("--owner-id", type=int, default=0, help="شناسهٔ کاربرِ مالکِ فروشگاه")
        parser.add_argument("--like-store", type=int, default=0, help="مالک را از این فروشگاه بردار")
        parser.add_argument("--store-id", type=int, default=0, help="فروشگاهِ موجود را به‌روز کن، نه ساختنِ تازه")
        parser.add_argument("--langs", default="", help="زبان‌هایی که خزیده شود (مثلاً fa,en)؛ خالی ⇒ فقط زبانِ اصلی")
        parser.add_argument("--max-pages", type=int, default=800)
        parser.add_argument("--delay", type=float, default=1.0, help="فاصلهٔ درخواست‌ها به ثانیه (کمینه ۱)")
        parser.add_argument("--brief", default="", help="فایلِ JSON ِ بریفِ مالک (مخاطب، لحن، تلفظ…)")
        parser.add_argument("--name", default="", help="نامِ فروشگاه اگر با نامِ سایت فرق دارد")
        parser.add_argument("--no-crawl", action="store_true", help="خزش نکن؛ از دادهٔ ذخیره‌شدهٔ قبلی بساز")
        parser.add_argument("--source-dir", default="", help="فروشگاه را از روی این پوشه (بستهٔ فشردهٔ --export-pack یا خزشِ خام) بساز؛ بی‌خزش")
        parser.add_argument("--export-pack", default="", help="از خزشِ خام (--source-dir یا پوشهٔ پیش‌فرضِ سایت) «بستهٔ فشرده» در این پوشه بساز و بایست؛ دیتابیس دست‌نخورده")
        parser.add_argument("--full", action="store_true", help="ورودِ کامل (همهٔ محصول‌ها، ردیفِ سایز، عکس‌های بزرگ‌تر)؛ پیش‌فرض سبک است")
        parser.add_argument("--max-products", type=int, default=None, help="سقفِ محصولِ مهم (پیش‌فرض ۴۸؛ ۰ = بی‌سقف)")
        parser.add_argument("--max-images", type=int, default=None, help="عکس برای هر محصول (پیش‌فرض ۱)")
        parser.add_argument("--image-px", type=int, default=None, help="بزرگ‌ترین بعدِ عکس به پیکسل (پیش‌فرض ۱۲۰۰؛ ۰ = بدونِ کوچک‌کردن)")
        parser.add_argument("--image-quality", type=int, default=None, help="کیفیتِ WebP/JPEG (پیش‌فرض ۸۰)")
        parser.add_argument("--variant-rows", type=int, default=None, help="چند ردیفِ ProductVariant برای هر محصول (پیش‌فرض ۰: سایز/کد فقط متنِ فشرده)")
        parser.add_argument("--keep-raw", action="store_true", help="دادهٔ خامِ خزش بعد از ورود پاک نشود")
        parser.add_argument("--no-images", action="store_true")
        parser.add_argument("--snapshot-only", action="store_true")
        parser.add_argument("--guard", action="store_true", help="نشانیِ داخلی را رد کن (ضدِ SSRF)")
        parser.add_argument("--lines", default="", help="برای --plans lines: نامِ دسته‌های خطِ اصلی با کاما (خالی ⇒ پرکدترین دسته‌ها)")
        parser.add_argument("--plans", default="", help="پس از ساختِ فروشگاه برنامهٔ بازاریابی بساز و اجرا کن: starter (دو هفتهٔ عمومی)، lines (خط‌های محصول) یا هر دو با کاما")

    @staticmethod
    def _options(o: dict) -> ImportOptions:
        """گزینه‌های حجم از خطِ فرمان: ``--full`` پایه را کامل می‌کند؛ بقیهٔ گزینه‌ها (اگر داده شد) رویش می‌نشینند و به بازهٔ مجاز بسته می‌شوند."""
        raw: dict = {"full": True} if o.get("full") else {}
        for key, opt in (("max_products", "max_products"), ("max_images", "max_images"), ("image_px", "image_max_px"), ("image_quality", "image_quality"),
                         ("variant_rows", "variant_rows")):
            if o.get(key) is not None:
                raw[opt] = o[key]
        if o.get("keep_raw"):
            raw["keep_raw"] = True
        return ImportOptions.from_dict(raw)

    def handle(self, *args, **o):
        """ورودِ فروشگاه را اجرا و خلاصه را چاپ می‌کند. خطا: CommandError."""
        out = self.stdout.write
        langs = [x.strip() for x in o["langs"].split(",") if x.strip()]
        plans = [x.strip() for x in o["plans"].split(",") if x.strip()]
        bad = [k for k in plans if k not in ("starter", "lines")]
        if bad:                                                       # پیش از خزش و ساخت رد می‌شود، نه بعدش
            raise CommandError(f"برنامهٔ «{bad[0]}» ناشناخته است (starter یا lines).")
        opts = self._options(o)
        try:
            if o["export_pack"]:
                url = services.check_url(o["url"], guard=False)
                res = services.export_pack(o["source_dir"] or services.crawl_dir_for(url), o["export_pack"], opts, log=out)
                out(json.dumps(res, ensure_ascii=False))
                return
            if o["snapshot_only"]:
                url = services.check_url(o["url"], guard=o["guard"])
                path, snap = services.crawl_site(url, languages=langs, max_pages=o["max_pages"], delay=max(1.0, o["delay"]), guard=o["guard"], log=out,
                                                 download_assets=not o["no_images"], options=opts)
                out(f"snapshot: {path / 'snapshot.json'}")
                out(json.dumps(snap["counts"], ensure_ascii=False))
                return
            store = Store.objects.filter(pk=o["store_id"]).first() if o["store_id"] else None
            owner_id = o["owner_id"] or (Store.objects.filter(pk=o["like_store"]).values_list("owner_id", flat=True).first() if o["like_store"] else 0) or (store.owner_id if store else 0)
            owner = User.objects.filter(pk=owner_id).first()
            if owner is None:
                raise CommandError("مالک را با --owner-id یا --like-store بدهید.")
            rec = services.run_import(o["url"], owner=owner, store=store, languages=langs, max_pages=o["max_pages"], delay=max(1.0, o["delay"]),
                                      brief=services.load_brief(o["brief"]), name=o["name"], crawl=not o["no_crawl"] and not o["source_dir"], download_images=not o["no_images"],
                                      guard=o["guard"], log=out, options=opts, source_dir=o["source_dir"] or None)
        except CrawlError as exc:
            raise CommandError(str(exc)) from exc
        out(f"\nفروشگاه: «{rec.store.name}» (شناسه {rec.store_id}) · وضعیت: {rec.get_state_display()}")
        out("شمارنده‌ها: " + json.dumps(rec.stats, ensure_ascii=False))
        st = rec.stats
        out(f"سبک: {st.get('products', 0)} محصولِ مهم از {st.get('site_products', 0)} محصولِ سایت؛ {st.get('images', 0)} عکس؛ {st.get('variants', 0)} ردیفِ سایز (سایز/کد در متنِ محصول)")
        for m in (rec.report or {}).get("missing", []):
            out(f"  نیست: {m['text']}")
        for w in (rec.report or {}).get("warnings", [])[:20]:
            out(f"  هشدار: {w}")
        for key in plans:
            out(f"\n— برنامهٔ بازاریابیِ «{key}» —")
            call_command("marketing_plan_run", store=rec.store_id, plan=key, lines=(o["lines"] if key == "lines" else ""), stdout=self.stdout)           # همان فرمانِ برنامهٔ بازاریابی؛ تکرارپذیر و بی‌انتشار
