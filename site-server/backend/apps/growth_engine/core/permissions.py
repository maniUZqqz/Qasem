"""چه کسی اجازهٔ استفاده از موتورِ رشد را دارد.

Who may use the Growth Engine.

The tool is internal: only staff accounts (``is_staff``) - the same role the panel
already uses for «ادمین» and «ابزارها». The check is repeated on the server for
every endpoint; hiding the menu is only navigation.
"""
from rest_framework.permissions import BasePermission


class IsGrowthStaff(BasePermission):
    """کلاسِ دسترسیِ DRF «IsGrowthStaff»"""
    message = "این بخش فقط برای کارکنانِ NMarketing است."

    def has_permission(self, request, view):
        """اجازهٔ دسترسی در سطحِ درخواست (True/False)

        ورودی: request, view؛ خروجی: bool(…).
        """
        user = request.user
        return bool(user and user.is_authenticated and user.is_active and user.is_staff)
