"""نقشهٔ مسیرهای (URL) کلِ پروژه — هر اپ مسیرهای خودش را در `apps/<app>/urls.py` دارد و اینجا زیرِ
`/api/v1/` سوار می‌شود.
بخش‌ها: پایشِ سلامت (/healthz /readyz /metrics)، ادمین (/admin/)، APIِ هر اپ، مستندِ API
(/api/schema/ و /api/docs/)،
و مسیرِ آخرِ `^api/.*$` که هر نشانیِ ناشناختهٔ API را ۴۰۴ِ JSON فارسی می‌کند.
اگر اپِ تازه ساختید: `path("api/v1/", include("apps.<نام>.urls"))` را **قبل از** مسیرِ
`api-not-found` بگذارید و اپ را در INSTALLED_APPS (settings.py) بیاورید.
فایل‌های مدیا در DEBUG با static() و در تولید با `media_serve` از MEDIA_ROOT خدمت می‌شوند.
"""

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path, re_path
from django.views.static import serve as media_serve
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

from apps.common.api_errors import api_not_found
from apps.jobs.health import LiveView, MetricsView, ReadyView

urlpatterns = [
    # Monitoring (phase 18). Outside /api/v1/ on purpose: a load balancer
    # probing liveness should not be versioned with the product API.
    path("healthz", LiveView.as_view(), name="healthz"),
    path("readyz", ReadyView.as_view(), name="readyz"),
    path("metrics", MetricsView.as_view(), name="metrics"),

    path("admin/", admin.site.urls),
    path("api/v1/", include("apps.common.version_urls")),   # نسخهٔ نرم‌افزار + «چه چیزی تازه است» (عمومی)
    path("api/v1/auth/", include("apps.accounts.urls")),
    path("api/v1/", include("apps.stores.urls")),
    path("api/v1/", include("apps.products.urls")),
    path("api/v1/", include("apps.ai.urls")),
    path("api/v1/", include("apps.jobs.urls")),
    path("api/v1/", include("apps.customers.urls")),
    path("api/v1/", include("apps.content.urls")),
    path("api/v1/", include("apps.campaigns.urls")),
    path("api/v1/", include("apps.analytics.urls")),
    path("api/v1/", include("apps.cms.urls")),
    path("api/v1/", include("apps.billing.urls")),
    path("api/v1/", include("apps.marketing.urls")),
    path("api/v1/", include("apps.api_platform.urls")),
    path("api/v1/", include("apps.regen.urls")),            # بازسازیِ یک تکه از وسطِ ویدیو
    path("api/v1/", include("apps.photoedit.urls")),        # ادیتورِ عکس
    path("api/v1/", include("apps.shoot.urls")),            # فیلم‌برداریِ هدایت‌شده
    path("api/v1/", include("apps.motion.urls")),           # استودیوی موشن (Remotion)
    path("api/v1/", include("apps.thumbs.urls")),           # تامنیل‌ساز
    path("api/v1/", include("apps.ideabank.urls")),         # بانکِ ایده
    path("api/v1/", include("apps.mascot.urls")),           # ماسکوتِ برند
    path("api/v1/", include("apps.brandchar.urls")),        # شخصیتِ برند (لحن + شخصیتِ دیداری)
    path("api/v1/", include("apps.looks.urls")),            # سبک تصویر (۱۱۶ سبک + ۲۴ تم)
    path("api/v1/", include("apps.motionlib.urls")),        # کتابخانهٔ حرکت و مدل
    path("api/v1/", include("apps.design_studio.urls")),    # استودیوی طراحی (کاتالوگ، ارائه، UI/UX)
    path("api/v1/", include("apps.img2code.urls")),         # تصویر به کد (اسکرین‌شات ⇒ پیش‌نویسِ سایت‌ساز و طرحِ UI)
    path("api/v1/", include("apps.pronunciation.urls")),    # تلفظِ صداها (واژه‌نامه، پیش/پس، سنجش)
    path("api/v1/", include("apps.multiangle.urls")),       # چندزاویه
    path("api/v1/", include("apps.product3d.urls")),        # مدل سه‌بعدی از عکس محصول (پنل + صفحهٔ عمومیِ نمایش)
    path("api/v1/", include("apps.igtrends.urls")),         # ترندهای اینستاگرام (خواندن با آباگرام روی سرورِ پردازش)
    path("api/v1/", include("apps.mktplan.urls")),          # برنامهٔ بازاریابی، راهنمای آزمون، گزارشِ ایراد
    path("api/v1/", include("apps.channel_identity.urls")), # هویتِ کانال: هدف/حوزه/سبک/لحنِ ثابت، نگهبانِ هم‌خوانی، پنلِ الگوریتم
    path("api/v1/", include("apps.site_import.urls")),      # ورودِ فروشگاه از روی سایت (خزشِ مؤدبانه ⇒ فروشگاه و محصول)
    path("api/v1/", include("apps.trade.urls")),            # تجارت، واردات و صادرات: پرونده، ماشین‌حساب، اسناد، تعهدِ ارزی، آموزش
    path("api/v1/", include("apps.inbox.urls")),            # صندوقِ یکپارچه: کانال‌ها، تیم، ربات، ارسال گروهی، CRM، API
    path("api/v1/egress/", include("apps.egress.urls")),    # پراکسی و VPN برای هر سرویس (فقط کارکنان) + نشانیِ سرورِ پردازش
    # NMarketing: ابزارهای ادغام‌شده
    path("api/v1/compute/", include("apps.compute.urls")),   # سرورهای پردازش (گره‌ها + پنل)
    path("api/v1/panel/", include("apps.panel.urls")),       # دفترِ صفحه‌ها/قابلیت‌های پنل (خاموش/روشن از ادمین)
    path("api/v1/up3d/", include("apps.up3d.api_urls")),      # ویدیوی سه‌بعدی (پنل)
    path("api/v1/studio/", include("apps.projects.api_urls")),  # سایت‌ساز (پنل)
    path("api/v1/", include("apps.mobile.guide_urls")),          # راهنمای زندهٔ تماس (پنلِ هر فروشگاه)
    path("api/v1/mobile/", include("apps.mobile.urls")),      # برنامهٔ همراهِ اندروید (NM-Mobile)
    path("api/v1/growth/", include("apps.growth_engine.urls")),  # جذب مشتری (فقط کارکنان)
    path("api/v1/insight/", include("apps.insight_hooks.urls")),  # آزمایش A/B روی ردیابِ nm_insight (فقط کارکنان)
    path("3d/", include("apps.up3d.urls")),                   # پروتکلِ کارگرِ رندر + فایل‌های سه‌بعدی
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
    # ⚠ همیشه آخرین مسیرِ «api/…»: هر نشانیِ ناشناختهٔ API ۴۰۴ ِ JSON فارسی بگیرد، نه صفحهٔ HTML ِ جنگو (apps.common.api_errors.api_not_found).
    # مسیرِ تازه را قبل از این بگذارید؛ آزمونِ apps.common.tests_ops.ApiNotFoundTests ترتیب را می‌سنجد.
    re_path(r"^api/.*$", api_not_found, name="api-not-found"),
]

# کنترل بازدید و بازخورد مارکتینگ (nm_insight): ردیاب و پیکن (/insight/…)، لینک‌ها و QRِ کمپین (/go/<نام>/)؛ زیرِ /api/v1/ نیست.
# اگر بسته نصب نباشد (NM_INSIGHT_ENABLED=0) این مسیرها هم نیستند. nginx باید /go و /insight را به جنگو بدهد (deploy/nm/nginx-port_8040.conf).
if "nm_insight" in settings.INSTALLED_APPS:
    urlpatterns += [path("", include("nm_insight.urls"))]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
else:
    # LAN deployment serves media through Django too (product images, generated
    # videos, n8n payload URLs). Put a real web server in front if internet-facing.
    urlpatterns += [
        re_path(
            r"^media/(?P<path>.*)$", media_serve, {"document_root": settings.MEDIA_ROOT}
        )
    ]
