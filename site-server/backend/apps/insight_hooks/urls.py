# -*- coding: utf-8 -*-
"""مسیرهای API ِ اتصالِ NM به nm_insight، زیرِ `/api/v1/insight/` (از `config/urls.py`): «آزمایش A/B» (فقط کارکنان؛ جز `ab/hold/` که سایتِ عمومی می‌خواند).

مسیرها: `ab/meta/`، `ab/experiments/`، `ab/experiments/<id>/`، `…/start/`، `…/stop/`، `…/report/`، `ab/hold/`. ویوها در `ab_api.py`. و `stop/<token>/`: لغوِ یادآوری از پیوندِ ایمیل (`stop.py`، عمومی).
"""
from django.urls import path

from . import ab_api, stop

urlpatterns = [
    path("stop/<str:token>/", stop.page, name="insight-reminder-stop"),
    path("ab/hold/", ab_api.hold, name="insight-ab-hold"),
    path("ab/meta/", ab_api.meta, name="insight-ab-meta"),
    path("ab/experiments/", ab_api.experiments_list, name="insight-ab-list"),
    path("ab/experiments/<int:pk>/", ab_api.experiment_detail, name="insight-ab-detail"),
    path("ab/experiments/<int:pk>/start/", ab_api.experiment_start, name="insight-ab-start"),
    path("ab/experiments/<int:pk>/stop/", ab_api.experiment_stop, name="insight-ab-stop"),
    path("ab/experiments/<int:pk>/report/", ab_api.experiment_report, name="insight-ab-report"),
]
