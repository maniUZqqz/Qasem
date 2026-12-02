"""تنظیمِ پنلِ ادمینِ Django برای مدل‌های این اپ (اپ «products»).

شامل: کلاس‌ها: ProductImageInline, ProductAttributeInline, ProductVariantInline, ProductAdmin,
CategoryAdmin.
استفاده‌کننده: Django هنگامِ بالا آمدن آن را خودکار بارگذاری می‌کند (admin autodiscover).
"""
from django.contrib import admin

from .models import Category, Product, ProductAttribute, ProductImage, ProductVariant


class ProductImageInline(admin.TabularInline):
    """تنظیمِ ادمینِ «ProductImageInline»"""
    model = ProductImage
    extra = 0


class ProductAttributeInline(admin.TabularInline):
    """تنظیمِ ادمینِ «ProductAttributeInline»"""
    model = ProductAttribute
    extra = 0


class ProductVariantInline(admin.TabularInline):
    """تنظیمِ ادمینِ «ProductVariantInline»"""
    model = ProductVariant
    extra = 0


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    """تنظیمِ ادمینِ «ProductAdmin»

    list_display: ['name', 'store', 'price', 'stock_status', 'is_available', 'created_at'].
    """
    name_en = "Products"
    description = (
        "محصولات فروشگاه‌ها. همه‌ی تولید محتوا از روی یک ردیف همین جدول شروع می‌شود."
    )
    list_display = ["name", "store", "price", "stock_status", "is_available", "created_at"]
    list_filter = ["stock_status", "is_available"]
    search_fields = ["name", "store__name", "sku"]
    inlines = [ProductImageInline, ProductAttributeInline, ProductVariantInline]


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    """تنظیمِ ادمینِ «CategoryAdmin»

    list_display: ['name', 'store', 'parent'].
    """
    name_en = "Product categories"
    description = (
        "دسته‌بندی محصولات، به تفکیک هر فروشگاه."
    )
    list_display = ["name", "store", "parent"]
