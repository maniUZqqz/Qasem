"""مسیرهای «راهنمای زندهٔ تماس»: /api/v1/stores/<store_id>/call-guide/…"""
from django.urls import path

from . import guide_views as v

BASE = "stores/<int:store_id>/call-guide/"

urlpatterns = [
    path(BASE + "live/", v.LiveView.as_view()),
    path(BASE + "poll/", v.PollView.as_view()),
    path(BASE + "contacts/", v.ContactsView.as_view()),
    path(BASE + "products/", v.ProductsView.as_view()),
    path(BASE + "lines/", v.LinesView.as_view()),
    path(BASE + "prepare/", v.PrepareView.as_view()),
    path(BASE + "sessions/", v.SessionsView.as_view()),
    path(BASE + "sessions/<uuid:client_key>/", v.SessionView.as_view()),
    path(BASE + "report/", v.ReportView.as_view()),
]
