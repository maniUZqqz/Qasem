"""نشانی‌های «سرورهای پردازش» — mounted at /api/v1/compute/ (config/urls.py)."""
# ── نقشهٔ فایل (خودکار؛ با تغییرِ ساختار به‌روز کنید) ──
# وابسته به: compute.api، compute.transfer، compute.views_commands، compute.views_matting، compute.views_models،
# compute.views_ollama، compute.views_ops و 7 مورد دیگر
from django.urls import path

from . import (api, transfer, views_matting, views_models, views_ollama, views_commands, views_platform, views_report,
               views_retry, views_update, views_voice)

from . import views_readiness  # noqa: E402  (آمادگیِ صبحِ مالک)
from . import views_rules  # noqa: E402  («برنامهٔ زمانیِ پردازش»: قاعده‌های زمانیِ کارهای سنگین)
from . import views_tonight  # noqa: E402  (پیشرفتِ روشن‌شدنِ سرور + درخواست‌های AI ِ صف‌دار)
from . import views_ops  # noqa: E402  (آخرین بکاپ + آزمون‌های شبانهٔ سایت)
from . import views_now  # noqa: E402  («الان چه کاری انجام می‌شود»: صفحهٔ محلیِ گره + کارتِ پنل؛ now.py، عاملِ ۲٫۴۵)

urlpatterns = [
    # پروتکلِ گره‌ها (Authorization: Node <token>)
    path("heartbeat/", api.heartbeat),
    path("claim/", api.claim),
    path("jobs/<uuid:uid>/package/", api.package),
    path("jobs/<uuid:uid>/progress/", api.progress),
    path("jobs/<uuid:uid>/upload/", api.upload),
    path("jobs/<uuid:uid>/finish/", api.finish),
    # فایل‌های بزرگِ رندرِ نهایی: دانلودِ ازسرگیرِ ورودی‌ها (Range) و آپلودِ ازسرگیرِ خروجی (تکه‌تکه) — transfer.py
    path("jobs/<uuid:uid>/files/<str:fid>/", transfer.job_file),
    path("jobs/<uuid:uid>/chunks/<str:name>/", transfer.output_chunks),
    path("jobs/<uuid:uid>/outputs/<str:name>", api.output_file),
    path("log/", api.node_log),
    path("enroll/", api.enroll),
    path("node/now/", views_now.node_now),                         # گره: صفِ خودش (GET) / عکسِ کارتِ پنل + گرفتنِ کنترل‌ها (POST)
    path("node/jobs/<uuid:uid>/requeue/", views_now.node_requeue),  # گره: «برگرداندن به صف» به خواستِ مالکِ گره
    path("commands/<str:cid>/", views_commands.command_report),     # گره: نتیجهٔ «دستورها» ِ پنل
    path("ollama/pullable/", views_ollama.pullable),                # فهرستِ مجازِ دانلودِ مدل (گره پیش از ollama.pull می‌پرسد)
    # به‌روزرسانیِ کدِ گره از خودِ سایت (توکنِ گره یا کارمند) — updates.py
    path("update/", views_update.manifest),
    path("update/package/", views_update.package),
    path("update/changes/", views_update.changes),               # خطِ تنگ: زیپِ کوچکِ فقط فایل‌های عوض‌شده
    path("update/Update.bat", views_update.update_bat),            # همگانی (بی راز): دانلودِ Update.bat برای هر پوشهٔ نسخه
    path("update/bootstrap/", views_update.bootstrap),             # همگانی: ابزارِ کوچکِ به‌روزرسانی که Update.bat می‌گیرد
    path("downloads/", views_update.downloads),                    # اندازه + sha256 ِ فایل‌های بزرگِ سایت (توکنِ گره/کارمند)
    # پنل (کارکنان، JWT)
    path("nodes/", api.nodes),
    path("nodes/<int:pk>/", api.node_action),
    path("nodes/<int:pk>/start.bat", api.node_bat),
    path("jobs/", api.jobs),
    path("jobs/<uuid:uid>/", api.job_detail),
    path("submit/", api.submit),
    path("nodes/<int:pk>/logs/", api.node_logs),
    path("nodes/<int:pk>/desired/", api.node_desired),
    path("settings/", api.compute_settings),
    # جداسازیِ پس‌زمینهٔ عکس (u2netp / isnet / birefnet-lite روی گره): وضعیت، دانلود، تست
    path("matting/", views_matting.matting_status),
    path("matting/download/", views_matting.matting_download),
    path("matting/test/", views_matting.matting_test),
    # صفِ پردازش (کارکنان): فهرست، شمارش برای نوارِ بالا، لغو و تلاشِ دوباره
    path("queue/", api.queue_list),
    path("queue/summary/", api.queue_summary),
    path("queue/cancel-waiting/", api.queue_cancel_waiting),
    path("queue/retry-failed/", views_retry.queue_retry_failed),     # «پردازشِ دوبارهٔ همه» (ناموفق/لغوشده) ِ همان فیلتر
    path("store-jobs/", views_retry.store_jobs),                       # کارهای فروشگاه‌ها که ناموفق/لغو شدند
    path("store-jobs/retry-all/", views_retry.store_jobs_retry_all),
    path("store-jobs/<int:pk>/retry/", views_retry.store_job_retry),
    path("models/", views_models.models_listing),                      # همهٔ بسته‌های دانلودیِ گره‌ها (حذفِ پس‌زمینه، صدا، ویدیو…)
    path("models/auto/", views_models.models_auto),                    # «دانلودِ خودکار»: قابلیت‌های روشن ⇒ بسته‌هایی که خودکار می‌آیند
    path("queue/<uuid:uid>/cancel/", api.queue_cancel),
    path("queue/<uuid:uid>/retry/", api.queue_retry),
    # گزارشِ سرورهای پردازش (کارکنان): یک JSON برای کلِ صفحه، لاگ‌ها با فیلتر، خروجیِ CSV
    path("report/", views_report.report),
    path("report/logs/", views_report.logs),
    path("report/export.csv", views_report.export_csv),
    # «مدل‌های صدا» of a node: switches, «تست», status, «دانلود» (staff)
    path("nodes/<int:pk>/audio/", views_voice.node_audio),
    path("nodes/<int:pk>/audio/test/", views_voice.node_audio_test),
    path("nodes/<int:pk>/audio/tests/", views_voice.node_audio_tests),
    path("nodes/<int:pk>/models/download/", views_voice.node_models_download),
    path("nodes/<int:pk>/update/", views_update.node_update),
    path("nodes/<int:pk>/commands/", views_commands.node_commands),  # «دستورها»: به‌روزرسانی/راه‌اندازیِ دوباره/ساخت/وضعیت/لاگ
    path("nodes/<int:pk>/now/", views_now.staff_now),               # کارتِ «الان» ِ پنل: دیدن + کنترل‌ها (کارمند)
    # آزمونِ خودکارِ سرورِ پردازش، پیشرفتِ کلیِ صف، نصبِ خودکار و شروعِ خودکار (کارکنان) — views_platform.py
    path("selftests/", views_platform.overview),
    path("ops/", views_ops.ops),                                    # «آخرین بکاپ» + «آزمون‌های شبانهٔ سایت» (فقط کارکنان؛ ops_status.py)
    path("startup/", views_tonight.tonight_report),                # پیشرفتِ روشن‌شدنِ سرورِ پردازش (نامِ «progress/» از پیش «پیشرفتِ کلیِ صف» است؛ views_platform): پیش از روشن شدن چک‌لیست، بعد از آن پیشرفتِ زنده (tonight.py)
    path("startup/retry/", views_tonight.tonight_retry),
    path("tonight/", views_tonight.tonight_report),                # نامِ قدیمیِ همان (برای پیوندها و ابزارهای قدیمی)
    path("tonight/retry/", views_tonight.tonight_retry),
    path("schedule/", views_rules.schedule_report),                # «برنامهٔ زمانیِ پردازش»: گزارشِ قاعده‌ها و «چه می‌شود و کِی» (rules.py)
    path("schedule/rules/", views_rules.schedule_rule),
    path("schedule/preview/", views_rules.schedule_preview),
    path("schedule/release/", views_rules.schedule_release),
    path("deferred/<uuid:uid>/", views_tonight.deferred_status),   # درخواستِ AI ِ «در صفِ سرورِ پردازش» (deferred.py)
    path("deferred/<uuid:uid>/cancel/", views_tonight.deferred_cancel),
    path("readiness/", views_readiness.readiness_report),          # «اگر همین حالا گره را روشن کنند…»: فقط‌خواندنی (readiness.py)
    path("selftests/run/", views_platform.start),
    path("selftests/history/", views_platform.history),
    path("selftests/<int:pk>/", views_platform.run_detail),
    path("selftests/<int:pk>/rerun/", views_platform.rerun),
    path("progress/", views_platform.progress),
    path("owner-steps/", views_platform.owner_steps),             # «کارهای مالک» با وضعیتِ زنده (owner_steps.py)
    path("nodes/<int:pk>/bootstrap/", views_platform.node_bootstrap_retry),
    path("nodes/<int:pk>/autostart/", views_platform.node_autostart),
]
