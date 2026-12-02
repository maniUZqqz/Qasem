"""مدل‌های کاتالوگِ محصول: Category، Product (موجودی/قیمت/سود)، ProductVariant، ProductAttribute و
ProductImage.

شامل: کلاس‌ها: Category, Product, ProductVariant, ProductAttribute, ProductImage.
استفاده‌کننده‌ها: ai/competitor_models.py، ai/competitor_research.py، ai/models.py،
ai/opportunities.py، ai/signals.py (+103 فایلِ دیگر).
"""
from django.core.validators import MinValueValidator
from django.db import models

from apps.common.models import TimeStampedModel
from apps.common.utils import unique_slug
from apps.stores.models import Store


class Category(TimeStampedModel):
    """دسته‌بندیِ محصولاتِ فروشگاه (درختی با parent).

    فیلدها: store, name, parent.
    روابط: store⇒Store، parent⇒self.
    """
    store = models.ForeignKey(Store, on_delete=models.CASCADE, related_name="categories")
    name = models.CharField(max_length=100)
    parent = models.ForeignKey(
        "self", on_delete=models.CASCADE, null=True, blank=True, related_name="children"
    )

    class Meta:
        """تنظیماتِ جدولِ مدل (ترتیب، نام، ایندکس و ...)"""
        verbose_name = "دسته‌بندی محصول"
        verbose_name_plural = "دسته‌بندی‌های محصول"
        constraints = [
            models.UniqueConstraint(fields=["store", "name", "parent"], name="uniq_category_per_store")
        ]

    def __str__(self):
        """نمایشِ متنیِ شیء (در ادمین و لاگ)"""
        return self.name


class Product(TimeStampedModel):
    """محصولِ فروشگاه (نام، slug، sku، قیمت‌ها، موجودی)؛ موجودیِ در دسترس و سود/حاشیه محاسبه می‌شود؛
    save slug را می‌سازد.

    فیلدها: store, category, name, slug, sku, description, short_description, brand, price,
    compare_at_price (+9).
    روابط: store⇒Store، category⇒Category.
    ترتیبِ پیش‌فرض: ['-created_at'].
    """
    class StockStatus(models.TextChoices):
        """گزینه‌های ثابتِ «StockStatus»"""
        IN_STOCK = "IN_STOCK", "موجود"
        OUT_OF_STOCK = "OUT_OF_STOCK", "ناموجود"
        PREORDER = "PREORDER", "پیش‌سفارش"

    store = models.ForeignKey(Store, on_delete=models.CASCADE, related_name="products")
    category = models.ForeignKey(
        Category, on_delete=models.SET_NULL, null=True, blank=True, related_name="products"
    )
    name = models.CharField(max_length=200)
    slug = models.SlugField(max_length=220, unique=True, allow_unicode=True, blank=True)
    sku = models.CharField(max_length=64, blank=True)
    description = models.TextField(blank=True)
    short_description = models.CharField(max_length=300, blank=True)
    brand = models.CharField(max_length=100, blank=True)
    # Never negative — the model says so too (admin forms, `full_clean`), not only the API.
    price = models.DecimalField(
        max_digits=14, decimal_places=2, default=0, validators=[MinValueValidator(0)],
    )
    compare_at_price = models.DecimalField(
        max_digits=14, decimal_places=2, null=True, blank=True, validators=[MinValueValidator(0)],
    )
    # What the shop paid for it. Optional, and null rather than zero on
    # purpose: §5 wants **real** profit, and a missing cost has to read as
    # "unknown" rather than as "free", which would report the entire selling
    # price as margin and make the worst product look like the best one.
    cost_price = models.DecimalField(
        max_digits=14, decimal_places=2, null=True, blank=True,
        validators=[MinValueValidator(0)],
        verbose_name="قیمت تمام‌شده",
        help_text="چقدر برای شما آب خورده. بدون این، سود واقعی قابل محاسبه نیست.",
    )
    currency = models.CharField(max_length=8, default="IRT")
    #: What is physically on the shelf. Only a confirmed sale lowers it.
    stock_quantity = models.PositiveIntegerField(default=0)
    #: Promised to an order that has been given the payment details but has
    #: not paid yet (apps/customers/stock.py). Kept apart from
    #: `stock_quantity` so the owner's count still matches the box.
    reserved_quantity = models.PositiveIntegerField(
        default=0, verbose_name="رزروشده برای سفارش‌های پرداخت‌نشده",
    )
    stock_status = models.CharField(
        max_length=16, choices=StockStatus.choices, default=StockStatus.IN_STOCK
    )
    tags = models.JSONField(default=list, blank=True)
    shipping_info = models.JSONField(default=dict, blank=True)
    marketing_notes = models.TextField(blank=True)
    is_available = models.BooleanField(default=True)

    @property
    def available_quantity(self):
        """What may still be sold: on the shelf minus what is promised."""
        return max(0, self.stock_quantity - self.reserved_quantity)

    @property
    def unit_profit(self):
        """Selling price minus cost, or None when the cost is unknown.

        None, never zero: the difference between "this product makes nothing"
        and "nobody has told us what it cost" is the difference between a
        decision and a guess.
        """
        if self.cost_price is None:
            return None
        return self.price - self.cost_price

    @property
    def margin_percent(self):
        """Profit as a share of the selling price, or None."""
        profit = self.unit_profit
        if profit is None or not self.price:
            return None
        return round(float(profit) / float(self.price) * 100, 1)

    class Meta:
        """تنظیماتِ جدولِ مدل (ترتیب، نام، ایندکس و ...)"""
        verbose_name = "محصول"
        verbose_name_plural = "محصولات"
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["store", "created_at"])]

    def save(self, *args, **kwargs):
        """ذخیرهٔ شیء در دیتابیس (با منطقِ اضافه پیش از/پس از ذخیره، در صورتِ وجود)

        ورودی: *args, **kwargs.
        """
        if not self.slug:
            self.slug = unique_slug(Product, self.name)
        super().save(*args, **kwargs)

    def __str__(self):
        """نمایشِ متنیِ شیء (در ادمین و لاگ)"""
        return f"{self.name} ({self.store.name})"


class ProductVariant(TimeStampedModel):
    """تنوعِ یک محصول (ویژگی‌ها، قیمتِ جایگزین، موجودی و رزرو).

    فیلدها: product, name, attributes, price_override, stock_quantity, reserved_quantity, sku.
    روابط: product⇒Product.
    """
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="variants")
    name = models.CharField(max_length=100)
    attributes = models.JSONField(default=dict, blank=True)
    price_override = models.DecimalField(
        max_digits=14, decimal_places=2, null=True, blank=True, validators=[MinValueValidator(0)],
    )
    stock_quantity = models.PositiveIntegerField(default=0)
    reserved_quantity = models.PositiveIntegerField(
        default=0, verbose_name="رزروشده برای سفارش‌های پرداخت‌نشده",
    )
    sku = models.CharField(max_length=64, blank=True)

    @property
    def available_quantity(self):
        """Same rule as the product: on the shelf minus what is promised."""
        return max(0, self.stock_quantity - self.reserved_quantity)

    def __str__(self):
        """نمایشِ متنیِ شیء (در ادمین و لاگ)"""
        return f"{self.product.name} / {self.name}"


class ProductAttribute(models.Model):
    """Key/value specs — port of the legacy `ProductFeature` model."""

    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="attributes")
    key = models.CharField(max_length=100)
    value = models.CharField(max_length=300)

    def __str__(self):
        """نمایشِ متنیِ شیء (در ادمین و لاگ)"""
        return f"{self.key}: {self.value}"


class ProductImage(models.Model):
    """تصویرِ یک محصول (اصلی‌بودن، متنِ جایگزین، ترتیب).

    فیلدها: product, image, is_main, alt_text, order, created_at.
    روابط: product⇒Product.
    ترتیبِ پیش‌فرض: ['order', 'id'].
    """
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="images")
    image = models.ImageField(upload_to="products/images/")
    is_main = models.BooleanField(default=False)
    alt_text = models.CharField(max_length=200, blank=True)
    order = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        """تنظیماتِ جدولِ مدل (ترتیب، نام، ایندکس و ...)"""
        ordering = ["order", "id"]

    def __str__(self):
        """نمایشِ متنیِ شیء (در ادمین و لاگ)"""
        return f"Image {self.id} of {self.product.name}"
