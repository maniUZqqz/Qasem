"""مسیرهای HTTP اپِ «jobs» (پیشوند: /api/v1/): 9 مسیر؛ هر مسیر به یک نما در views.py وصل است.
نمونه: jobs/، jobs/<int:pk>/، jobs/<int:pk>/cancel/، jobs/<int:pk>/retry/،
jobs/<int:pk>/approve/، jobs/<int:pk>/reject/.

نقشهٔ فایل (خودکار):
وابسته به: jobs.stream، jobs.views، jobs.views_approval
"""

from django.urls import path

from .views import JobCancelView, JobDetailView, JobListView, JobRetryView, StoreQueueOverviewView
from .stream import JobStreamView
from .views_approval import JobApproveView, JobModeView, JobRegenerateView, JobRejectView

urlpatterns = [
    path("stores/<int:store_id>/queue-overview/", StoreQueueOverviewView.as_view(), name="store-queue-overview"),
    path("jobs/", JobListView.as_view(), name="job-list"),
    path("jobs/<int:pk>/", JobDetailView.as_view(), name="job-detail"),
    path("jobs/<int:pk>/cancel/", JobCancelView.as_view(), name="job-cancel"),
    path("jobs/<int:pk>/retry/", JobRetryView.as_view(), name="job-retry"),
    path("jobs/<int:pk>/approve/", JobApproveView.as_view(), name="job-approve"),
    path("jobs/<int:pk>/reject/", JobRejectView.as_view(), name="job-reject"),
    path("jobs/<int:pk>/regenerate/", JobRegenerateView.as_view(), name="job-regenerate"),
    path("jobs/<int:pk>/mode/", JobModeView.as_view(), name="job-mode"),
    path("jobs/<int:pk>/stream/", JobStreamView.as_view(), name="job-stream"),
]
