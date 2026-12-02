"""ثبتِ مدل‌های اپِ «brandchar» در ادمینِ جنگو (/admin/): BrandPersona، BrandCharacter،
CharacterRender، UsageEvent.

نقشهٔ فایل (خودکار):
اجزای اصلی: PersonaAdmin، CharacterAdmin، RenderAdmin، UsageAdmin
وابسته به: brandchar.models
"""

from django.contrib import admin

from .models import BrandCharacter, BrandPersona, CharacterRender, UsageEvent


@admin.register(BrandPersona)
class PersonaAdmin(admin.ModelAdmin):
    """پیکربندیِ ادمینِ جنگو برای «شخصیتِ برند» (register (BrandPersona))؛ ستون‌ها: store، version،
    locked، active، source، updated_at.
    """
    list_display = ("store", "version", "locked", "active", "source", "updated_at")


@admin.register(BrandCharacter)
class CharacterAdmin(admin.ModelAdmin):
    """پیکربندیِ ادمینِ جنگو برای «شخصیت» (register (BrandCharacter))؛ ستون‌ها: name، store،
    version، locked، is_primary، updated_at.
    """
    list_display = ("name", "store", "version", "locked", "is_primary", "updated_at")


@admin.register(CharacterRender)
class RenderAdmin(admin.ModelAdmin):
    """پیکربندیِ ادمینِ جنگو برای «رندر» (register (CharacterRender))؛ ستون‌ها: character، kind،
    created_at.
    """
    list_display = ("character", "kind", "created_at")


@admin.register(UsageEvent)
class UsageAdmin(admin.ModelAdmin):
    """پیکربندیِ ادمینِ جنگو برای «مصرف» (register (UsageEvent))؛ ستون‌ها: store، surface، ref،
    created_at.
    """
    list_display = ("store", "surface", "ref", "created_at")
