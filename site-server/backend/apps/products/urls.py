"""مسیرهای URLِ این اپ (به urls اصلی include می‌شود) (اپ «products»).
استفاده‌کننده‌ها: config/urls.py.
"""
from rest_framework.routers import DefaultRouter

from .views import CategoryViewSet, ProductViewSet

router = DefaultRouter()
router.register(r"products", ProductViewSet, basename="product")
router.register(r"categories", CategoryViewSet, basename="category")

urlpatterns = router.urls
