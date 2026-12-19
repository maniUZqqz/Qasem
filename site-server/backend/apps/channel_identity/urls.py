"""مسیرهای «هویتِ کانال» که زیرِ /api/v1/ سوار می‌شوند (config/urls.py).

Mounted at /api/v1/."""
from django.urls import path

from . import views

P = "stores/<int:store_id>/channel-identity/"

urlpatterns = [
    path(P, views.IdentityView.as_view(), name="channel-identity"),
    path(P + "history/", views.HistoryView.as_view(), name="channel-identity-history"),
    path(P + "versions/<int:version>/", views.VersionView.as_view(), name="channel-identity-version"),
    path(P + "rollback/", views.RollbackView.as_view(), name="channel-identity-rollback"),
    path(P + "wizard/", views.WizardView.as_view(), name="channel-identity-wizard"),
    path(P + "check/", views.CheckView.as_view(), name="channel-identity-check"),
    path(P + "fix-text/", views.FixTextView.as_view(), name="channel-identity-fix-text"),
    path(P + "items/<int:item_id>/fix/", views.ItemFixView.as_view(), name="channel-identity-item-fix"),
    path(P + "items/<int:item_id>/ignore/", views.ItemIgnoreView.as_view(), name="channel-identity-item-ignore"),
    path(P + "consistency/", views.ConsistencyView.as_view(), name="channel-identity-consistency"),
    path(P + "algorithm/", views.AlgorithmView.as_view(), name="channel-identity-algorithm"),
]
