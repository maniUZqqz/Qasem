"""ادمینِ «درخواست‌های حساب»: کارمند می‌بیند چه کسی خواسته حسابش بسته شود."""
from django.contrib import admin

from .models import AccountState


class ClosureFilter(admin.SimpleListFilter):
    """فیلترِ «درخواستِ بستن دارد»."""

    title = "درخواست بستن حساب"
    parameter_name = "closure"

    def lookups(self, request, model_admin):
        """گزینه‌ها."""
        return [("yes", "درخواست داده")]

    def queryset(self, request, queryset):
        """فقط درخواست‌دارها."""
        return queryset.filter(closure_requested_at__isnull=False) if self.value() == "yes" else queryset


@admin.register(AccountState)
class AccountStateAdmin(admin.ModelAdmin):
    """فهرستِ درخواست‌ها؛ حذفِ خودِ حساب از صفحهٔ «کاربران» و دستی است."""

    name_en = "Account requests"
    description = "درخواست‌های بستن حساب. چیزی خودکار حذف نمی‌شود؛ پس از هماهنگی با کاربر، حساب را دستی ببندید."
    list_display = ["user", "closure_requested_at", "closure_reason"]
    list_filter = [ClosureFilter]
    search_fields = ["user__username", "user__email"]
    readonly_fields = ["user", "closure_requested_at", "closure_reason", "sessions_valid_after"]

    def has_add_permission(self, request):
        """ردیف فقط از پنل ساخته می‌شود."""
        return False
