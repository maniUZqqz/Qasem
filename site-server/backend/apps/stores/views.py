"""ویوهای اصلیِ فروشگاه: `StoreViewSet` (فهرست و ساخت و ویرایش و حذفِ فروشگاه‌هایی که کاربر به آن‌ها
دسترسی دارد + `profile`). مجوزها همه از apps/stores/access.py می‌آیند.
"""

import logging

from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response

from apps.insight_hooks import events as insight_events

from .models import Store
from .serializers import StoreProfileSerializer, StoreSerializer
from . import access

logger = logging.getLogger(__name__)


class StoreViewSet(viewsets.ModelViewSet):
    """Stores of the authenticated user only — tenancy enforced server-side."""

    serializer_class = StoreSerializer
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    def get_queryset(self):
        """فقط فروشگاه‌هایی که کاربرِ جاری به آن‌ها دسترسی دارد (مالک یا عضو) — `access.stores_for`."""
        return access.stores_for(self.request.user)

    # Membership is what get_queryset enforces; WHAT a member may do is the
    # role's business. Before these, any member — a «بازدیدکننده» included —
    # could rename the store through PATCH and delete it through DELETE.

    def update(self, request, *args, **kwargs):
        """ویرایشِ فروشگاه (PUT/PATCH) فقط برای کسی که دسترسیِ SETTINGS دارد؛ سپس ویرایشِ معمولیِ DRF."""
        store = self.get_object()
        access.get_store(request.user, store.pk, access.SETTINGS)
        before = str(store.brand_name_fa or "")
        response = super().update(request, *args, **kwargs)
        self._persianize_after_rename(store.pk, before)
        return response

    def _persianize_after_rename(self, store_id: int, before: str) -> None:
        """نامِ فارسیِ برند عوض شد ⇒ متن‌های ذخیره‌شدهٔ پیش‌نویس (توضیحِ محصول، پاسخِ آماده، ارسالِ گروهیِ پیش‌نویس، کارتِ کمپین، دانشِ برند) هم با نامِ تازه نوشته شود
        (``brand_sync``). هیچ‌وقت درخواست را نمی‌شکند؛ خطا فقط در لاگ می‌ماند."""
        try:
            store = Store.objects.get(pk=store_id)
            if str(store.brand_name_fa or "") != before and store.brand_name_fa:
                from . import brand_sync

                brand_sync.persianize_store_texts(store, log=lambda m: logger.info("brand_sync store=%s %s", store_id, m))
        except Exception:  # noqa: BLE001 — همگام‌سازیِ متن‌ها نباید ذخیرهٔ نام را بشکند
            logger.exception("brand_sync after rename failed (store=%s)", store_id)

    def destroy(self, request, *args, **kwargs):
        """حذفِ فروشگاه فقط برای مالک؛ غیرِ مالک ⇒ `NoAccess`."""
        store = self.get_object()
        if access.role_of(request.user, store) != access.Role.OWNER:
            raise access.NoAccess("فقط مالک فروشگاه می‌تواند آن را حذف کند.")
        return super().destroy(request, *args, **kwargs)

    def perform_create(self, serializer):
        """فروشگاهِ تازه را با کاربرِ جاری به‌عنوانِ مالک می‌سازد و منبعِ آشناییِ او (attribution) را ثبت می‌کند."""
        # «ساخت فروشگاه» در کنترل بازدید با requestِ همین مرورگر ثبت می‌شود (به بازدیدکنندهٔ ثبت‌نام‌کرده می‌چسبد)
        with insight_events.request_scope(self.request):
            store = serializer.save(owner=self.request.user)
        self._record_where_they_came_from(store)

    def _record_where_they_came_from(self, store) -> None:
        """Attribution, written once, at the only moment it can be known.

        A store is the first thing that exists per customer, so this is where
        phase 26 gets its answer to «این مشتری از کجا آمد». Reconstructing it
        later is impossible — the referrer header and the code they typed are
        gone by the second request.

        Never fails the creation. A shop that could not create their store
        because an analytics row would not save is a far worse outcome than an
        attribution we cannot report on.
        """
        from apps.marketing.gtm import record_signup

        data = self.request.data
        try:
            record_signup(
                store,
                code=str(data.get("code", "") or data.get("referral_code", "")),
                utm=data.get("utm") if isinstance(data.get("utm"), dict) else {},
                landing_path=str(data.get("landing_path", "")),
                referrer=str(
                    data.get("referrer")
                    or self.request.META.get("HTTP_REFERER", "")
                ),
            )
        except Exception as exc:  # noqa: BLE001
            logger.warning("Could not record attribution for store %s: %s", store.pk, exc)

    @action(detail=True, methods=["get", "put", "patch"], url_path="profile")
    def profile(self, request, pk=None):
        """GET/PUT/PATCH روی `/stores/<id>/profile/`: خواندنِ پروفایلِ برند برای همهٔ اعضا، و ویرایش
        فقط با دسترسیِ SETTINGS (مالک/مدیر).
        """
        store = self.get_object()
        if request.method == "GET":
            # Every member reads it: the brand voice feeds every page they
            # work on. The credentials are not in it (see the serializer).
            return Response(StoreProfileSerializer(store.profile).data)
        # Changing it is a settings change: owner and admin.
        access.get_store(request.user, store.pk, access.SETTINGS)
        serializer = StoreProfileSerializer(
            store.profile, data=request.data, partial=(request.method == "PATCH")
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)
