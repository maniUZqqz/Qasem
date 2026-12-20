"""مسیرهای HTTP اپِ «motionlib» (پیشوند: /api/v1/): خواندنِ کتابخانه (motionlib/…) و نوشتنِ فروشگاه (stores/<id>/motionlib/…).

نکته: مسیرهای ثابت (sources، howto، builder …) پیش از «<slug>/» می‌آیند.
"""
from django.urls import path

from . import views as v

S = "stores/<int:store_id>/motionlib/"

urlpatterns = [
    path("motionlib/", v.OverviewView.as_view(), name="motionlib-overview"),
    path("motionlib/sources/", v.SourcesView.as_view(), name="motionlib-sources"),
    path("motionlib/howto/", v.HowtoView.as_view(), name="motionlib-howto"),
    path("motionlib/builder/", v.BuilderInfoView.as_view(), name="motionlib-builder"),
    path("motionlib/compose/", v.ComposeView.as_view(), name="motionlib-compose"),
    path("motionlib/visemes/", v.VisemesView.as_view(), name="motionlib-visemes"),
    path("motionlib/up3d/sync/", v.Up3dSyncView.as_view(), name="motionlib-up3d-sync"),
    path("motionlib/clips/", v.ClipsView.as_view(), name="motionlib-clips"),
    path("motionlib/clips/<str:slug>/", v.ClipView.as_view(), name="motionlib-clip"),
    path("motionlib/clips/<str:slug>/data/", v.ClipDataView.as_view(), name="motionlib-clip-data"),
    path("motionlib/clips/<str:slug>/pose2d/", v.ClipPose2dView.as_view(), name="motionlib-clip-pose2d"),
    path("motionlib/clips/<str:slug>/bvh/", v.ClipBvhView.as_view(), name="motionlib-clip-bvh"),
    path("motionlib/models/", v.ModelsView.as_view(), name="motionlib-models"),
    path("motionlib/models/<str:slug>/", v.ModelView.as_view(), name="motionlib-model"),
    path("motionlib/models/<str:slug>/glb/", v.ModelGlbView.as_view(), name="motionlib-model-glb"),
    path("motionlib/files/<str:kind>/<str:slug>/<str:name>", v.PublicFileView.as_view(), name="motionlib-file"),
    path("motionlib/jobs/<int:pk>/download/<str:name>/", v.JobDownloadView.as_view(), name="motionlib-job-download"),
    # فروشگاه
    path(S + "clips/", v.StoreClipsView.as_view(), name="motionlib-store-clips"),
    path(S + "clips/<str:slug>/", v.StoreClipView.as_view(), name="motionlib-store-clip"),
    path(S + "models/", v.StoreModelsView.as_view(), name="motionlib-store-models"),
    path(S + "models/build/", v.StoreBuildCharacterView.as_view(), name="motionlib-store-build"),
    path(S + "models/<str:slug>/", v.StoreModelView.as_view(), name="motionlib-store-model"),
    path(S + "timelines/", v.StoreTimelinesView.as_view(), name="motionlib-store-timelines"),
    path(S + "timelines/<int:pk>/", v.StoreTimelineView.as_view(), name="motionlib-store-timeline"),
    path(S + "bake/", v.StoreBakeView.as_view(), name="motionlib-store-bake"),
    path(S + "blend/", v.StoreBlendImportView.as_view(), name="motionlib-store-blend"),
    path(S + "exports/", v.StoreExportsView.as_view(), name="motionlib-store-exports"),
    path(S + "preview/", v.StorePreviewView.as_view(), name="motionlib-store-preview"),
    path(S + "jobs/", v.StoreJobsView.as_view(), name="motionlib-store-jobs"),
    path(S + "jobs/<int:pk>/", v.StoreJobView.as_view(), name="motionlib-store-job"),
]
