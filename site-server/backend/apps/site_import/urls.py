"""مسیرهای URLِ این اپ (به urls اصلی include می‌شود) (اپ «site_import»).
استفاده‌کننده‌ها: config/urls.py.
"""
from django.urls import path

from . import views

urlpatterns = [
    path("site-import/", views.ImportListView.as_view(), name="site-import-list"),
    path("site-import/<int:pk>/", views.ImportDetailView.as_view(), name="site-import-detail"),
]
