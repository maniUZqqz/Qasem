"""ساختِ فروشگاهِ NM از روی snapshot ِ سایت: فروشگاه، پروفایل، لوگو، شخصیتِ گفتار، دسته‌ها، محصول‌ها (با سایز/کد و عکس).

همان سرویس‌ها و مدل‌هایی که کاربر از پنل می‌زند (سریالایزرِ فروشگاه، ``persona_store``، ``photo_brand``) نه SQL خام. **اجرای دوباره بی‌تکرار است:**
فروشگاه، دسته و محصولی که قبلاً از همین سایت ساخته شده به‌روز می‌شود (نگاشت در ``SiteImportItem``) و محصولِ بی‌تغییر دوباره نوشته نمی‌شود.

قاعده‌ها: قیمت فقط اگر در سایت بود؛ وگرنه ۰ می‌ماند و «استعلام» در یادداشتِ محصول نوشته می‌شود. موجودی ثبت نمی‌شود (۰ و وضعیتِ «پیش‌سفارش»)،
چون سایت موجودی را نمی‌گوید. هیچ‌چیز منتشر یا فرستاده نمی‌شود.

**حالتِ سبک (پیش‌فرض، ``lean.ImportOptions``):** فقط مهم‌ترین محصول‌ها (سقفِ ``max_products``، چرخشی بینِ دسته‌ها)، یک عکسِ WebP ِ ≤۱۲۰۰ پیکسل برای هر محصول،
جدولِ سایز/کد به‌صورتِ متنِ فشرده در توضیحِ محصول (نه هزاران ردیفِ ProductVariant) و شمارِ واقعیِ سایتِ هر دسته در ``SiteImportItem.data``.
``ImportOptions.full()`` ورودِ کاملِ قبلی است.
"""
from __future__ import annotations

import hashlib
import io
import json
import logging
import re
from pathlib import Path
from typing import Callable

from django.core.files.base import ContentFile
from django.db import transaction

from apps.billing import services as billing
from apps.common.fatext import fa_digits
from apps.products.models import Category, Product, ProductAttribute, ProductImage, ProductVariant
from apps.stores.models import Store
from apps.stores.serializers import StoreSerializer

from . import branding, lean
from .crawler import file_key, normalize_url
from .lean import ImportOptions
from .models import SiteImport, SiteImportItem

logger = logging.getLogger(__name__)
MAX_VARIANTS = 400
MAX_ATTR_ROWS = 14


def _fp(obj) -> str:
    """اثرانگشتِ محتوای یک چیز (برای تشخیصِ «بی‌تغییر»)."""
    return hashlib.sha1(json.dumps(obj, ensure_ascii=False, sort_keys=True, default=str).encode("utf-8")).hexdigest()[:20]


def _sentence(text: str, limit: int = 280) -> str:
    """اولین جمله/قطعه از متن تا سقفِ limit نویسه (برای توضیحِ کوتاهِ محصول)."""
    t = re.sub(r"\s+", " ", text or "").strip()
    if len(t) <= limit:
        return t
    cut = max(t.rfind(".", 0, limit), t.rfind("؛", 0, limit), t.rfind("،", 0, limit))
    return (t[:cut] if cut > 80 else t[:limit]).rstrip(" ،؛.") + "…"


def facts_description(prod: dict, group: str, brand: str) -> str:
    """توضیحِ محصول وقتی صفحه توضیحِ متنی ندارد: فقط از خودِ جدولِ سایز (نام، گروه، تعدادِ سایز، مقدارهای هر ستون)."""
    n = lean.variant_count(prod)
    bits = [f"«{prod['name']}»" + (f" از گروهِ «{group}»" if group else "") + f" در سایتِ {brand}" + (f" با {fa_digits(str(n))} سایز و کدِ جداگانه برای هر سایز." if n else ".")]
    for k, v in list(prod["attributes"].items())[:5]:
        bits.append(f"{k}: {v}.")
    return " ".join(bits)


def _convert_image(data: bytes, opts: ImportOptions | None = None) -> tuple[bytes, str] | None:
    """بایت‌های عکس ⇒ (بایتِ خروجی، پسوند) طبق گزینه‌ها (پیش‌فرض: WebP ِ ≤۱۲۰۰px ِ q۸۰)؛ نامعتبر ⇒ None. جزئیات: ``lean.convert_image``."""
    return lean.convert_image(data, opts or ImportOptions())


class Importer:
    """اجراکنندهٔ ساختِ فروشگاه از snapshot. ``run()`` گزارشِ شمارنده‌ها را برمی‌گرداند."""

    def __init__(self, snap: dict, *, owner, crawl_dir: Path | None = None, store: Store | None = None, brief: dict | None = None, name: str = "",
                 download_images: bool = True, fetch_asset: Callable[[str], str] | None = None, record: SiteImport | None = None,
                 log: Callable[[str], None] | None = None, options: ImportOptions | None = None):
        """ورودی: snap، owner (کاربرِ مالک)، crawl_dir (برای خواندنِ فایل‌های ثابتِ گرفته‌شده)، store (به‌روزرسانیِ فروشگاهِ موجود)، brief، name (نامِ دلخواه)،
        fetch_asset(url)⇒نامِ فایل (گرفتنِ ثابتِ جاافتاده)، record، log، options (``ImportOptions``؛ پیش‌فرض سبک؛ ``ImportOptions.full()`` ورودِ کامل).
        snapshot همین‌جا طبقِ options سبک می‌شود (``lean.slim_snapshot``؛ اگر قبلاً سبک شده بود بی‌ضرر است)."""
        self.opts = options or ImportOptions()
        self.snap, self.owner, self.brief = lean.slim_snapshot(snap, self.opts), owner, brief or {}
        self.crawl = Path(crawl_dir) if crawl_dir else None
        self.store, self.name = store, name or self.brief.get("name") or snap["site"]["name"]
        self.download_images, self.fetch_asset, self.record = download_images, fetch_asset, record
        self.log = log or (lambda m: logger.info("site_import: %s", m))
        counts = snap.get("counts") or {}
        self.stats = {"store_created": 0, "categories": 0, "products_new": 0, "products_updated": 0, "products_unchanged": 0, "variants": 0, "images": 0,
                      "images_missing": 0, "attributes": 0, "product_errors": 0, "site_products": counts.get("products", len(snap.get("products") or [])),
                      "site_variants": counts.get("variants", 0), "site_images": counts.get("images", 0)}
        self.warnings: list[str] = []
        #: جای خالیِ محصول در پلن؛ None = بی‌سقف
        self.product_room: int | None = None
        self._cats: dict[str, Category] = {}
        self._index = {}
        if self.crawl and (self.crawl / "index.json").exists():
            self._index = json.loads((self.crawl / "index.json").read_text(encoding="utf-8")).get("assets", {})

    # ---- فایل‌های ثابت

    def asset_bytes(self, url: str) -> bytes | None:
        """بایت‌های یک فایلِ ثابتِ گرفته‌شده (از پوشهٔ خزش)؛ نبود و ``fetch_asset`` موجود ⇒ همان‌جا می‌گیرد؛ نشد ⇒ None."""
        url = normalize_url(url)
        rec = self._index.get(url) or {}
        name = rec.get("file")
        if not name and self.fetch_asset:
            name = self.fetch_asset(url)
        if not name or not self.crawl:
            return None
        p = self.crawl / "assets" / name
        return p.read_bytes() if p.exists() else None

    # ---- فروشگاه

    def ensure_store(self) -> Store:
        """فروشگاه را می‌سازد (سریالایزرِ همان فرمِ پنل) یا موجود را به‌روز می‌کند. فیلدهای ساده از سایت/بریف؛ لوگو جدا."""
        s = self.snap["site"]
        data = {
            "name": self.name, "business_type": branding.business_type(self.snap, self.brief), "description": branding.store_description(self.snap, self.brief),
            "target_audience": str(branding._brief(self.snap, self.brief, "target_audience", ""))[:255], "contact": branding.contact_dict(self.snap),
            "colors": {k: v for k, v in s["colors"].items() if k in ("primary", "secondary", "accent", "dark") and v},
            "social_links": branding.social_links(self.snap),
        }
        if "dark" in data["colors"]:
            data["colors"]["text"] = data["colors"].pop("dark")
        if self.store is None:
            ser = StoreSerializer(data=data)
            ser.is_valid(raise_exception=True)
            self.store = ser.save(owner=self.owner)
            self.stats["store_created"] = 1
            self.log(f"فروشگاه ساخته شد: «{self.store.name}» (شناسه {self.store.pk})")
        else:
            ser = StoreSerializer(self.store, data=data, partial=True)
            ser.is_valid(raise_exception=True)
            ser.save()
            self.log(f"فروشگاه به‌روز شد: «{self.store.name}» (شناسه {self.store.pk})")
        return self.store

    def apply_logo(self) -> bool:
        """لوگو را (SVG ⇒ PNG یا عکسِ سایت) روی فروشگاه می‌گذارد؛ اگر نشد در هشدارها می‌نویسد. ⇒ True اگر لوگو ذخیره شد."""
        logo = self.snap["site"].get("logo") or {}
        png: bytes | None = None
        if logo.get("kind") == "svg":
            png = branding.svg_to_png(logo["svg"])
            if png is None:
                self.warnings.append("لوگوی سایت SVG است و تبدیلش به PNG شدنی نبود (cairosvg یا sharp لازم است)؛ لوگو را از پنل بارگذاری کنید.")
        elif logo.get("kind") == "img":
            raw = self.asset_bytes(logo["url"])
            conv = _convert_image(raw, ImportOptions.full()) if raw else None            # لوگو همیشه PNG/JPEG ِ اصلی‌اندازه (کوچک است)
            png = conv[0] if conv else None
        if png is None:
            return False
        self.store.logo.save(f"logo-{self.store.pk}.png", ContentFile(png), save=True)
        return True

    def apply_profile(self) -> None:
        """پروفایلِ برند (لحن، سیاست‌ها، «قوانین کسب‌وکار»، تلفظ)، سبکِ برندِ ادیتورِ عکس و شخصیتِ گفتار را می‌نویسد."""
        prof = self.store.profile
        for k, v in branding.profile_fields(self.snap, self.brief).items():
            if k == "pronunciations":
                prof.pronunciations = {**(prof.pronunciations or {}), **v}
            else:
                setattr(prof, k, v)
        prof.save()
        try:
            from apps.photoedit import brand as photo_brand

            photo_brand.save(self.store, branding.photo_kit(self.snap, self.brief))
        except Exception as exc:  # noqa: BLE001 — سبکِ برند اختیاری است
            self.warnings.append(f"سبکِ برندِ ادیتورِ عکس ذخیره نشد: {exc}")
        try:
            from apps.brandchar import persona_store

            persona_store.save(self.store, self.owner, branding.persona_data(self.snap, self.brief), source="facts", active=True, note="ساخته‌شده از سایت")
        except Exception as exc:  # noqa: BLE001
            self.warnings.append(f"شخصیتِ گفتار ذخیره نشد: {exc}")

    # ---- دسته‌ها و محصول‌ها

    def _item(self, kind: str, url: str) -> SiteImportItem | None:
        """نگاشتِ قبلیِ (نوع، نشانی) برای این فروشگاه."""
        return SiteImportItem.objects.filter(store=self.store, kind=kind, source_url=url).first()

    def _remember(self, kind: str, url: str, obj_id: int, fp: str = "", data: dict | None = None) -> None:
        """نگاشت را ثبت یا به‌روز می‌کند. ``data`` (اختیاری): واقعیتِ اضافه، مثلاً شمارِ واقعیِ خانواده/سایزِ دسته در سایت."""
        defaults = {"object_id": obj_id, "fingerprint": fp, "site_import": self.record}
        if data is not None:
            defaults["data"] = data
        SiteImportItem.objects.update_or_create(store=self.store, kind=kind, source_url=url, defaults=defaults)

    def build_categories(self) -> None:
        """درختِ دسته‌ها را می‌سازد (به ترتیبِ عمق)؛ دسته‌ای که قبلاً از همین نشانی ساخته شده دوباره ساخته نمی‌شود."""
        for c in self.snap["categories"]:
            parent = self._cats.get(c.get("parent", ""))
            prior = self._item("category", c["url"])
            cat = Category.objects.filter(pk=prior.object_id, store=self.store).first() if prior else None
            if cat is None:
                cat, made = Category.objects.get_or_create(store=self.store, name=c["name"][:100], parent=parent)
                self.stats["categories"] += int(made)
            elif cat.name != c["name"][:100]:
                cat.name = c["name"][:100]
                cat.save(update_fields=["name", "updated_at"])
            tot = c.get("totals") or {}
            self._remember("category", c["url"], cat.pk, data={"families": int(tot.get("families") or 0), "variants": int(tot.get("variants") or 0),
                                                              "imported": int(c.get("imported") or 0), "site_name": c["name"]})
            self._cats[c["url"]] = cat

    def _product_values(self, p: dict) -> dict:
        """مقدارهای فیلدهای Product از روی محصولِ snapshot."""
        cat = self._cats.get((p["category_path"][-1]["url"]) if p["category_path"] else "")
        group = cat.name if cat else ""
        from apps.stores import brand as brand_mod

        # توضیحِ ساخته‌شده از جدولِ سایز («… در سایتِ اباوان …») با نامِ فارسیِ برندِ فروشگاه (اگر فروشگاه هست و نامِ فارسی دارد)؛ نامِ لاتین فقط وقتی که فارسی نیست
        brand = (brand_mod.display_name(self.store) if self.store is not None else "") or self.snap["site"]["name"]
        desc = p["description"] or facts_description(p, group, brand)
        table = lean.compact_table(p, self.opts.compact_rows)
        if table:
            desc = f"{desc}\n\n{table}"
        price = p["price"] if p["price"] else 0
        if not p["price"]:
            for v in p["variants"]:
                if v.get("price"):
                    price = v["price"]
                    break
        notes = ("قیمت و موجودی در سایت منتشر نشده؛ مشتری را به استعلام (تلفن/واتساپِ فروشگاه) هدایت کنید و قیمت نگویید." if not price else "")
        return {"name": p["name"][:200], "description": desc, "short_description": _sentence(p["description"] or f"{group} — {fa_digits(str(lean.variant_count(p)))} سایز با کد و مشخصات", 280),
                "brand": self.store.name[:100], "price": price, "category": cat, "stock_status": Product.StockStatus.PREORDER, "is_available": True,
                "tags": [t for t in [group, self.store.name, p["names"].get("en", "")] if t][:6], "marketing_notes": notes}

    def _attributes(self, p: dict, group: str) -> list[tuple[str, str]]:
        """ردیف‌های «ویژگی» ِ محصول: گروه، تعدادِ سایز، نامِ زبانِ دیگر، مقدارِ هر ستونِ جدول، نمونهٔ کدها و نشانیِ سایت."""
        rows: list[tuple[str, str]] = []
        if group:
            rows.append(("گروه کالا", group))
        if lean.variant_count(p):
            rows.append(("تعداد سایز", fa_digits(str(lean.variant_count(p)))))
        if p["variants"]:
            rows.append(("نمونه کد کالا", "، ".join(v["sku"] for v in p["variants"][:3])))
        for lang, nm in (p.get("names") or {}).items():
            rows.append((f"نام ({lang})", nm))
        for k, v in p["attributes"].items():
            rows.append((k, v))
        if not p["price"] and not any(v.get("price") for v in p["variants"]):
            rows.append(("قیمت و موجودی", "استعلام (در سایت منتشر نشده)"))
        rows.append(("نشانی در سایت", p["url"]))
        return [(k[:100], v[:300]) for k, v in rows[:MAX_ATTR_ROWS] if v]

    def _save_images(self, product: Product, p: dict) -> None:
        """عکس‌های محصول را (از فایل‌های گرفته‌شده) به‌صورتِ PNG/JPEG ذخیره می‌کند؛ عکسِ اول اصلی است."""
        if not self.download_images or product.images.exists():
            return
        order = 0
        for im in p["images"][: self.opts.max_images]:
            raw = self.asset_bytes(im["url"])
            conv = _convert_image(raw, self.opts) if raw else None
            if conv is None:
                self.stats["images_missing"] += 1
                continue
            data, ext = conv
            row = ProductImage(product=product, is_main=(order == 0), alt_text=(im.get("alt") or product.name)[:200], order=order)
            row.image.save(f"{file_key(im['url'])}.{ext}", ContentFile(data), save=True)
            order += 1
            self.stats["images"] += 1

    def build_product(self, p: dict) -> None:
        """یک محصول را می‌سازد/به‌روز می‌کند (هر محصول در تراکنشِ خودش؛ خطای یکی بقیه را نمی‌خواباند)."""
        fp = _fp({k: p[k] for k in ("name", "description", "variants", "attributes", "price")} | {"imgs": [i["url"] for i in p["images"]], "names": p.get("names"),
                                                                                            "total": lean.variant_count(p), "opts": [self.opts.variant_rows, self.opts.compact_rows]})
        prior = self._item("product", p["url"])
        prod = Product.objects.filter(pk=prior.object_id, store=self.store).first() if prior else None
        if prod is None and self.product_room is not None:
            # سقفِ محصولِ پلن: محصول‌های قبلی به‌روز می‌شوند، تازه‌های بیشتر از سقف ساخته نمی‌شوند
            if self.product_room <= 0:
                self.stats["products_over_limit"] += 1
                return
            self.product_room -= 1
        if prod is not None and prior.fingerprint == fp:
            self.stats["products_unchanged"] += 1
            self._ensure_images_later(prod, p)
            return
        vals = self._product_values(p)
        with transaction.atomic():
            if prod is None:
                prod = Product.objects.create(store=self.store, **vals)
                self.stats["products_new"] += 1
            else:
                for k, v in vals.items():
                    setattr(prod, k, v)
                prod.save()
                prod.variants.all().delete()
                prod.attributes.all().delete()
                self.stats["products_updated"] += 1
            group = vals["category"].name if vals["category"] else ""
            rows = self._attributes(p, group)
            ProductAttribute.objects.bulk_create([ProductAttribute(product=prod, key=k, value=v) for k, v in rows])
            self.stats["attributes"] += len(rows)
            vs = [ProductVariant(product=prod, name=v["name"][:100], sku=v["sku"][:64], attributes=v["attrs"], price_override=v.get("price") or None, stock_quantity=0)
                  for v in p["variants"][: min(self.opts.variant_rows, MAX_VARIANTS)]]
            ProductVariant.objects.bulk_create(vs)
            self.stats["variants"] += len(vs)
            if self.opts.variant_rows and lean.variant_count(p) > min(self.opts.variant_rows, MAX_VARIANTS):
                self.warnings.append(f"«{p['name']}» {lean.variant_count(p)} سایز دارد؛ فقط {min(self.opts.variant_rows, MAX_VARIANTS)} تای اول ردیف شد.")
        self._save_images(prod, p)
        self._remember("product", p["url"], prod.pk, fp)

    def _ensure_images_later(self, prod: Product, p: dict) -> None:
        """محصولِ بی‌تغییری که عکس ندارد (ورودِ قبلی بی‌عکس بود) را عکس می‌دهد."""
        self._save_images(prod, p)

    def run(self) -> dict:
        """همهٔ مراحل را اجرا می‌کند: فروشگاه ⇒ لوگو ⇒ پروفایل ⇒ دسته‌ها ⇒ محصول‌ها. ⇒ {store_id, stats, warnings}."""
        self.ensure_store()
        if self.record is not None:
            self.record.store = self.store
            self.record.save(update_fields=["store", "updated_at"])
        self.stats["logo"] = int(self.apply_logo())
        self.apply_profile()
        self.build_categories()
        self.product_room = billing.product_room(self.store)
        self.stats["products_over_limit"] = 0
        total = len(self.snap["products"])
        self.stats["categories_total"] = len(self.snap["categories"])
        for i, p in enumerate(self.snap["products"], 1):
            try:
                self.build_product(p)
            except Exception as exc:  # noqa: BLE001 — یک محصولِ خراب نباید ورودِ بقیه را بخواباند
                logger.exception("site_import: product failed %s", p.get("url"))
                self.stats["product_errors"] += 1
                self.warnings.append(f"محصولِ «{p.get('name')}» ساخته نشد: {exc}"[:300])
            if i % 25 == 0:
                self.log(f"{i} از {total} محصول")
        self.stats["products"] = self.stats["products_new"] + self.stats["products_updated"] + self.stats["products_unchanged"]
        self.stats["products_skipped"] = max(0, self.stats["site_products"] - total)
        if self.stats["products_over_limit"]:
            self.warnings.append(
                f"{self.stats['products_over_limit']} محصول به‌خاطرِ سقفِ محصولِ پلنِ شما وارد نشد؛ "
                "از صفحهٔ «پلن و مصرف» پلنِ بالاتر بخرید و دوباره وارد کنید.")
        return {"store_id": self.store.pk, "stats": self.stats, "warnings": self.warnings}
