"""مسیرهای HTTP اپِ «product3d» (پیشوند: /api/v1/): مسیرهای پنل (واردشده) و مسیرهای عمومیِ نمایشِ مدل.

نقشهٔ فایل (خودکار):
وابسته به: product3d.views، product3d.public
"""

from django.urls import path

from . import public, views

urlpatterns = [
    path("stores/<int:store_id>/product3d/", views.OverviewView.as_view(), name="product3d-overview"),
    path("stores/<int:store_id>/product3d/status/", views.StatusView.as_view(), name="product3d-status"),
    path("stores/<int:store_id>/product3d/size-hints/", views.SizeHintsView.as_view(), name="product3d-size-hints"),
    path("stores/<int:store_id>/product3d/models/", views.ModelListView.as_view(), name="product3d-models"),
    path("stores/<int:store_id>/product3d/models/<int:pk>/", views.ModelView.as_view(), name="product3d-model"),
    path("stores/<int:store_id>/product3d/models/<int:pk>/<str:action>/", views.ModelActionView.as_view(), name="product3d-model-action"),
    # عمومی (بی‌ورود): فقط مدل‌هایی که مالک «نمایش عمومی» کرده
    path("p3d/model-viewer.min.js", public.viewer_script, name="p3d-script"),
    path("p3d/<str:token>/", public.public_json, name="p3d-public"),
    path("p3d/<str:token>/view/", public.public_view, name="p3d-view"),
]
