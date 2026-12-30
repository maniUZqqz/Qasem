# -*- coding: utf-8 -*-
"""آزمون‌های سیم‌کشیِ nm_insight در NM: تنظیمات، middleware، آدرس‌ها، زمان‌بندی Celery، ادمین، پیوندِ پنل، بذرِ پیش‌فرض‌ها.

اجرا: `python manage.py test apps.insight_hooks.tests_wiring`

چیزی که اینجا ثابت می‌شود (هر کدام یک بخش از خواستهٔ مالک):
  • ثبتِ بازدید و فراخوانیِ API (middleware)، وصل‌شدنِ کاربرِ JWT به بازدیدکننده؛
  • لینکِ کمپین (/go/…)، QR، ردیاب (/insight/t.js)؛ و اینکه نوارِ رضایت/«رد»/صفحهٔ حریم خصوصی/رضایت‌نامه دیگر نیستند و ثبت به هیچ اقدامِ بازدیدکننده‌ای بسته نیست؛
  • بستنِ راه‌های جعل (رویدادِ خرید/ثبت‌نام از مرورگر، /insight/e بدونِ کلید)؛
  • ادمینِ فارسیِ «کنترل بازدید و بازخورد مارکتینگ» و پیوندش در ابزارهای کارکنانِ پنل؛
  • زمان‌بندیِ Celery (فلاشر و …)، آداپتورها، پیش‌فرض‌های خاموش.
"""
import json

from django.conf import settings
from django.contrib.auth.models import User
from django.test import SimpleTestCase, override_settings
from django.urls import resolve, reverse
from rest_framework.test import APIClient

from .tests_base import UA_DESKTOP, InsightCase, needs_package


def browser():
    """کلاینتِ API با مرورگرِ دسکتاپ و Accept ِ JSON."""
    client = APIClient()
    client.credentials(HTTP_USER_AGENT=UA_DESKTOP, HTTP_ACCEPT="application/json")
    return client


class SettingsWiringTests(InsightCase):
    """تنظیماتِ ثابتِ سیم‌کشی (فایل config/settings.py و urls.py)."""

    def test_apps_registered(self):
        """هر دو اپ در INSTALLED_APPS هستند (جدول‌ها و ادمینِ nm_insight + اتصالِ NM)."""
        self.assertIn("nm_insight", settings.INSTALLED_APPS)
        self.assertIn("apps.insight_hooks", settings.INSTALLED_APPS)

    def test_nextjs_server_side_calls_are_a_bot_not_a_visitor(self):
        """«node» (آن‌چه Next.js هنگامِ ساختِ صفحه‌های سایتِ عمومی به API می‌فرستد) ربات حساب می‌شود؛ مرورگرِ واقعی نه."""
        from nm_insight.ua import parse_ua

        parse_ua.cache_clear()
        try:
            self.assertTrue(parse_ua("node")["is_bot"])
            self.assertFalse(parse_ua(UA_DESKTOP)["is_bot"])
        finally:
            parse_ua.cache_clear()

    def test_urls_resolve_for_tracker_beacon_and_campaign_links(self):
        """آدرس‌های /insight/… و /go/… به nm_insight می‌رسند (نه به مسیرِ `api/` یا media)."""
        for path in ("/insight/t.js", "/insight/b", "/insight/e", "/insight/replay", "/go/camp-a/", "/insight/qr/camp-a.svg"):
            self.assertTrue(resolve(path).func.__module__.startswith("nm_insight"), path)

    def test_noisy_internal_endpoints_are_not_recorded_but_real_ones_are(self):
        """نظرسنجیِ کارگرِ رندر، گرهٔ پردازش، اعلان‌ها و flags ثبت نمی‌شوند؛ ادمین هم نه؛ APIِ مشتری آری."""
        from nm_insight import runtime
        from nm_insight.collector import path_excluded

        cfg = runtime.runtime(allow_db=False)
        for path in ("/3d/api/worker/claim/", "/3d/api/worker/heartbeat/", "/api/v1/compute/queue/summary/", "/api/v1/notifications/",
                     "/api/v1/panel/flags/", "/api/v1/version/", "/api/v1/jobs/12/stream/", "/api/v1/mobile/admin/overview/", "/healthz", "/readyz",
                     "/metrics", "/admin/login/", "/insight/b", "/go/x/", "/static/a.css", "/media/a.png", "/api/docs/"):
            self.assertTrue(path_excluded(path, cfg), path)
        for path in ("/api/v1/stores/", "/api/v1/auth/login/", "/api/v1/plans/", "/", "/pricing"):
            self.assertFalse(path_excluded(path, cfg), path)

    def test_celery_beat_has_flusher_alerts_reminders_analysis_cleanup_geoip_and_rearm(self):
        """زمان‌بندی‌ها ثبت‌اند و هر کدام `expires` دارد (صفِ پر نشود)؛ به‌روزرسانیِ GeoIP عمداً در beat نیست (تنها به‌روزرسانی‌کننده تایمرِ systemdِ مشترک است)."""
        beat = settings.CELERY_BEAT_SCHEDULE
        for key in ("nm-insight-flush", "nm-insight-alerts", "nm-insight-reminders", "nm-insight-analysis", "nm-insight-cleanup",
                    "insight-rearm-unpaid"):
            self.assertIn(key, beat)
            self.assertIn("expires", beat[key].get("options", {}), key)
        self.assertNotIn("nm-insight-geoip", beat)                 # فایلِ GeoIP بینِ سه پروژه مشترک است؛ یک به‌روزرسانی‌کننده (nm-insight-geoip.timer)
        self.assertEqual(beat["nm-insight-flush"]["task"], "insight_hooks.flush_gently")   # فلاشرِ آرام، نه فلاشرِ پیش‌فرضِ بسته
        self.assertLessEqual(float(beat["nm-insight-flush"]["schedule"]), 30.0)

    def test_geoip_path_lists_the_shared_file_first_and_insight_check_reads_it(self):
        """GEOIP_PATH فهرستِ «فایلِ مشترک، بعد نسخهٔ خودِ NM» است؛ `insight_check` بدونِ کلیدِ beatِ GeoIP «ثبت است» می‌گوید و مسیرِ فایل را از `geoip.db_path()` می‌خواند."""
        from io import StringIO

        from django.core.management import call_command
        from nm_insight import geoip

        paths = settings.NM_INSIGHT["GEOIP_PATH"]
        self.assertIsInstance(paths, list)
        self.assertEqual(paths[0], "/var/lib/nm-insight-geoip/dbip-city-lite.mmdb")      # تنها جای نوشتنِ تایمرِ ماهانه
        self.assertTrue(paths[1].replace("\\", "/").endswith("geoip/dbip-city-lite.mmdb"))                  # نسخهٔ اختصاصیِ NM تا وقتی مشترک نیامده
        self.assertEqual(geoip.write_path(), paths[0])
        out = StringIO()
        try:
            call_command("insight_check", stdout=out)
        except SystemExit:                  # یک مورد جدیِ دیگرِ محیطِ آزمون (مثلاً ردیس) نباید این بررسی را بشکند
            pass
        text = out.getvalue()
        beat_line = [ln for ln in text.splitlines() if "زمان‌بندیِ Celery" in ln]
        self.assertTrue(beat_line and beat_line[0].lstrip().startswith("[بله]"), text)
        self.assertTrue([ln for ln in text.splitlines() if "فایلِ GeoIP" in ln], text)

    def test_celery_registers_the_tasks(self):
        """تسک‌های nm_insight و تسکِ خودِ این اپ در Celery شناخته می‌شوند."""
        from config.celery import app

        app.loader.import_default_modules()
        for name in ("nm_insight.flush_queue", "nm_insight.run_alerts", "nm_insight.run_reminders", "nm_insight.run_analysis",
                     "nm_insight.run_cleanup", "nm_insight.update_geoip", "insight_hooks.rearm_unpaid_payments", "insight_hooks.flush_gently"):
            self.assertIn(name, app.tasks, name)

    def test_all_adapters_import_and_are_callable(self):
        """پنج کلیدِ آداپتور (تلگرام/پیامک/ایمیل/لغو + منابع) به توابعِ واقعیِ این اپ اشاره می‌کنند."""
        from nm_insight import conf

        for key in ("TELEGRAM_ADAPTER", "SMS_ADAPTER", "EMAIL_ADAPTER", "OPTOUT_CHECKER"):
            fn = conf.import_hook(key)
            self.assertTrue(callable(fn), key)
            self.assertTrue(fn.__module__.startswith("apps.insight_hooks"), key)

    def test_data_dir_is_the_nm_data_dir(self):
        """GeoIP و دادهٔ محلیِ nm_insight در NM_DATA_DIR می‌نشیند."""
        from nm_insight import conf

        self.assertEqual(conf.data_dir(), str(settings.NM_DATA_DIR))

    def test_everything_that_sends_is_off_by_default(self):
        """تلگرام، یادآوری و ضبط نشست پیش‌فرض خاموش‌اند؛ ناشناس‌سازیِ آی‌پی روشن."""
        from nm_insight import runtime

        cfg = runtime.static_defaults()
        self.assertFalse(cfg["telegram_enabled"])
        self.assertFalse(cfg["reminders_enabled"])
        self.assertFalse(cfg["replay_enabled"])
        self.assertTrue(cfg["anonymize_ip"])


class RequestPathTests(InsightCase):
    """رفتارِ زندهٔ middleware و endpointها (با ردیسِ حافظه‌ای)."""

    def test_api_call_is_recorded_and_jwt_user_is_linked_to_the_visitor(self):
        """فراخوانیِ API با توکنِ JWT: رویدادِ api_call ثبت و بازدیدکننده به همان کاربر وصل می‌شود."""
        user = User.objects.create_user("jwt", email="j@example.com", password="pw-12345")
        client = browser()
        token = client.post("/api/v1/auth/login/", {"username": "jwt", "password": "pw-12345"}, format="json").json()["access"]
        client.credentials(HTTP_USER_AGENT=UA_DESKTOP, HTTP_ACCEPT="application/json", HTTP_AUTHORIZATION="Bearer " + token)
        self.assertEqual(client.get("/api/v1/auth/me/").status_code, 200)
        self.flush()
        calls = list(self.events(type="api_call", path="/api/v1/auth/me/"))
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0].user_id, user.pk)
        from nm_insight.models import Visitor

        self.assertEqual(Visitor.objects.get(pk=calls[0].visitor_id).user_id, user.pk)

    def test_excluded_endpoint_leaves_no_trace(self):
        """نظرسنجیِ گرهٔ پردازش هیچ رویدادی نمی‌سازد."""
        browser().get("/api/v1/compute/queue/summary/")
        browser().get("/healthz")
        self.flush()
        self.assertFalse(self.events().exists())

    def test_browser_cannot_forge_purchase_signup_or_checkout(self):
        """پیکنِ مرورگر فقط pageview/click/scroll/custom می‌پذیرد؛ خرید و ثبت‌نامِ ساختگی ثبت نمی‌شود."""
        client = browser()
        body = {"ev": [{"t": "purchase", "val": 9999999}, {"t": "signup"}, {"t": "checkout"}, {"t": "add_to_cart"}, {"t": "login"},
                       {"t": "pageview", "p": "/pricing"}], "hb": 1, "p": "/pricing"}
        resp = client.post("/insight/b", json.dumps(body), content_type="text/plain")
        self.assertEqual(resp.status_code, 204)
        self.flush()
        types = set(self.events().values_list("type", flat=True))
        self.assertEqual(types, {"pageview"})

    def test_mobile_app_endpoint_is_closed_without_the_key(self):
        """/insight/e برای NM لازم نیست و بدونِ کلیدِ سرور ۴۰۳ می‌دهد (کسی نمی‌تواند آمار بسازد)."""
        resp = browser().post("/insight/e", {"device_id": "d" * 16, "events": [{"type": "pageview", "screen": "x"}]}, format="json")
        self.assertEqual(resp.status_code, 403)
        self.flush()
        self.assertFalse(self.events().exists())

    def test_tracker_script_is_served_and_has_no_banner(self):
        """ردیاب (جاوااسکریپت) بدونِ ورود در دسترس است و هیچ نوار/دکمه/متنِ فارسی‌ای برای بازدیدکننده ندارد."""
        js = self.client.get("/insight/t.js")
        self.assertEqual(js.status_code, 200)
        self.assertIn("javascript", js["Content-Type"])
        body = b"".join(js.streaming_content) if getattr(js, "streaming", False) else js.content
        self.assertIn(b"nmInsight", body)
        text = body.decode("utf-8")
        for needle in ("nmi-banner", "innerHTML", "consent", "قبول", "حریم خصوصی", "/privacy/"):
            self.assertNotIn(needle, text, needle)

    def test_consent_privacy_and_forget_pages_are_gone(self):
        """نوارِ رضایت و صفحه‌های وابسته‌اش حذف شده‌اند: هر سه آدرس ۴۰۴ می‌دهند و در nm_insight حل نمی‌شوند."""
        from django.urls import Resolver404

        for path in ("/insight/consent", "/insight/privacy/", "/insight/forget"):
            with self.assertRaises(Resolver404, msg=path):
                resolve(path)
            self.assertEqual(self.client.post(path, data="{}", content_type="application/json").status_code, 404, path)

    def test_visit_is_recorded_on_the_first_beacon_whatever_old_cookies_and_signals_say(self):
        """بازدیدِ اول بی‌هیچ اقدامی ثبت می‌شود؛ کوکیِ «رد»ِ قدیمی (nmi_c=0)، DNT و GPC جلوی ثبت را نمی‌گیرند."""
        self.client.cookies["nmi_c"] = "0"
        body = {"p": "/pricing", "hb": 1, "ev": [{"t": "pageview", "p": "/pricing"}]}
        resp = self.client.post("/insight/b", json.dumps(body), content_type="text/plain;charset=UTF-8",
                                HTTP_USER_AGENT=UA_DESKTOP, HTTP_DNT="1", HTTP_SEC_GPC="1")
        self.assertEqual(resp.status_code, 204)
        self.flush()
        self.assertEqual(self.events(type="pageview", path="/pricing").count(), 1)

    def test_old_consent_settings_in_the_project_are_not_needed(self):
        """settings.NM_INSIGHT در NM هیچ کلیدِ رضایت/حریم خصوصی ندارد (کلیدهای حذف‌شده‌ٔ بسته نباید برگردند)."""
        for key in ("CONSENT_MODE", "COOKIE_CONSENT", "HEADER_CONSENT", "PRIVACY_URL"):
            self.assertNotIn(key, settings.NM_INSIGHT)

    def test_panel_and_public_site_pages_mention_no_banner(self):
        """index.html ِ پنل و layout ِ سایتِ عمومی فقط تگِ ردیاب را می‌گذارند و از نوارِ رضایت حرفی نمی‌زنند."""
        from pathlib import Path

        root = Path(settings.BASE_DIR).parent
        for rel in ("frontend/index.html", "website/app/[locale]/layout.tsx"):
            p = root / rel
            if p.exists():
                self.assertNotIn("رضایت", p.read_text(encoding="utf-8"), rel)

    def test_campaign_link_redirects_with_utm_and_has_qr(self):
        """/go/<نام>/ کلیک را ثبت و با UTM ریدایرکت می‌کند؛ QR (SVG و PNG) ساخته می‌شود."""
        from nm_insight.models import CampaignLink

        CampaignLink.objects.create(name="کمپین الف", slug="camp-a", target_url="/pricing", channel="instagram")
        resp = self.client.get("/go/camp-a/", HTTP_USER_AGENT=UA_DESKTOP)
        self.assertEqual(resp.status_code, 302)
        self.assertIn("utm_campaign=camp-a", resp["Location"])
        self.assertIn("utm_source=instagram", resp["Location"])
        svg = self.client.get("/insight/qr/camp-a.svg")
        self.assertEqual(svg.status_code, 200)
        self.assertIn("svg", svg["Content-Type"])
        self.assertEqual(self.client.get("/insight/qr/camp-a.png").status_code, 200)
        self.assertEqual(self.client.get("/go/nope/").status_code, 404)

    def test_campaign_visit_is_attributed_to_the_purchase(self):
        """زنجیرهٔ اتریبیوشن: کلیکِ کمپین ⇒ ثبت‌نام ⇒ خرید؛ بازدیدکننده «اولین کمپین» را دارد و خرید به او ثبت می‌شود."""
        from nm_insight.models import CampaignLink, Visitor
        from nm_insight.tracking import track_user

        link = CampaignLink.objects.create(name="کمپین ب", slug="camp-b", target_url="/pricing", channel="keek")
        client = browser()
        client.credentials(HTTP_USER_AGENT=UA_DESKTOP, HTTP_ACCEPT="text/html,application/xhtml+xml")   # مرورگرِ واقعی (کوکیِ بازدیدکننده می‌گیرد)
        client.get("/go/camp-b/")
        client.credentials(HTTP_USER_AGENT=UA_DESKTOP, HTTP_ACCEPT="application/json")
        resp = client.post("/api/v1/auth/register/", {"username": "attr", "email": "a@example.com", "password": "Aa123456!x"}, format="json")
        self.assertEqual(resp.status_code, 201)
        user = User.objects.get(username="attr")
        self.flush()                                   # فلاشر بازدیدکننده را می‌سازد (خریدِ بعدی که ساعت‌ها بعد می‌آید به همین می‌چسبد)
        track_user(user.pk, "purchase", value=500000, name="خرید اشتراک")
        self.flush()
        signup = self.events(type="signup").get()
        visitor = Visitor.objects.get(pk=signup.visitor_id)
        dump = list(Visitor.objects.values("vid", "user_id", "first_campaign_id", "purchases_count"))
        self.assertEqual(visitor.user_id, user.pk, dump)
        self.assertEqual(visitor.first_campaign_id, link.pk, dump)
        self.assertEqual(self.events(type="purchase").get().visitor_id, visitor.pk, dump)
        self.assertEqual(visitor.purchases_count, 1, dump)


class AdminWiringTests(InsightCase):
    """ادمینِ فارسیِ «کنترل بازدید و بازخورد مارکتینگ» و پیوندش در پنل."""

    def setUp(self):
        """یک ابرکاربر و یک کارمندِ بی‌مجوز."""
        super().setUp()
        self.admin = User.objects.create_superuser("root", "r@example.com", "pw")
        self.staff = User.objects.create_user("staff", password="pw", is_staff=True)

    def test_section_pages_render_for_superuser(self):
        """همهٔ صفحه‌های گزارش و فهرست‌ها (داشبورد، آنلاین، نقشه، بازدیدکننده، قیف، اتریبیوشن، تنظیمات …) ۲۰۰ می‌دهند."""
        self.client.force_login(self.admin)
        pages = ("dashboardpage", "onlinepage", "mappage", "visitor", "session", "event", "campaignlink", "source", "deviceinfo",
                 "funnelreportpage", "funnel", "cohortpage", "attributionpage", "experimentreportpage", "experiment", "segmentpage",
                 "leadscorerule", "heatmappage", "replaypage", "replaychunk", "performancepage", "perfsample", "clienterror", "botpage",
                 "alertrule", "alertlog", "cartreminderrule", "reminderlog", "insightsettings", "dailystat", "analysisrun")
        for name in pages:
            resp = self.client.get("/admin/nm_insight/%s/" % name, HTTP_USER_AGENT=UA_DESKTOP, follow=True)  # «تنظیمات» ردیفِ تکی است ⇒ به فرمِ ویرایش می‌رود
            self.assertEqual(resp.status_code, 200, name)

    def test_admin_index_lists_the_section_in_persian(self):
        """صفحهٔ اولِ ادمین بخشِ «کنترل بازدید و بازخورد مارکتینگ» را دارد."""
        self.client.force_login(self.admin)
        text = self.client.get("/admin/").content.decode()
        self.assertIn("nm_insight", text)
        self.assertIn("داشبورد تحلیلی", text)

    def test_csv_and_excel_export_work(self):
        """خروجی CSV و Excel از فهرستِ بازدیدکننده‌ها (برای گزارش‌گیری)."""
        from nm_insight.models import Visitor

        Visitor.objects.create(vid="a" * 32, user_label="نمونه")
        self.client.force_login(self.admin)
        csv_resp = self.client.get("/admin/nm_insight/visitor/?_export=csv")
        xlsx_resp = self.client.get("/admin/nm_insight/visitor/?_export=xlsx")
        self.assertEqual(csv_resp.status_code, 200)
        self.assertIn("csv", csv_resp["Content-Type"])
        self.assertEqual(xlsx_resp.status_code, 200)
        self.assertTrue(xlsx_resp.content.startswith(b"PK"))

    def test_anonymous_and_unprivileged_staff_cannot_see_reports(self):
        """ناشناس به صفحهٔ ورود می‌رود؛ کارمندِ بی‌مجوزِ «مشاهدهٔ بازدیدکننده» دسترسی ندارد."""
        self.assertEqual(self.client.get("/admin/nm_insight/dashboardpage/").status_code, 302)
        self.client.force_login(self.staff)
        self.assertIn(self.client.get("/admin/nm_insight/dashboardpage/").status_code, (302, 403, 404))

    def test_no_untranslated_field_labels_in_the_section(self):
        """هیچ برچسبِ فیلدِ انگلیسی در جدول‌های این بخش نمانده (واژه‌نامهٔ config/admin_labels.py)."""
        from config import admin_labels

        missing, _ = admin_labels.report()
        self.assertEqual([m for m in missing if m.startswith("nm_insight.")], [])

    def test_panel_staff_tools_link_points_at_the_dashboard(self):
        """پیوندِ «کنترل بازدید و بازخورد مارکتینگ» در بخشِ ابزارهای کارکنانِ پنل (سمتِ سرور) به داشبوردِ ادمین می‌رود."""
        from apps.panel import registry

        tools = next(s for s in registry.SECTIONS if s[0] == "tools")
        entry = next(p for p in tools[4] if p[0] == "marketing_insight")
        self.assertEqual(entry[1], "کنترل بازدید و بازخورد مارکتینگ")
        self.assertEqual(entry[2], "/admin/nm_insight/dashboardpage/")
        self.assertTrue(tools[2], "بخش ابزارها فقط برای کارکنان است")
        self.assertEqual(resolve(entry[2]).url_name, "nm_insight_dashboardpage_changelist")


class SeedTests(InsightCase):
    """قیف‌ها و قانون‌های پیش‌فرض."""

    def test_defaults_exist_after_migrate_and_are_idempotent(self):
        """بعد از migrate: دو قیف (۶ و ۳ گام)، سه قانونِ هشدار، یک قانونِ یادآوریِ غیرفعال؛ اجرای دوباره چیزی نمی‌سازد."""
        from nm_insight.models import AlertRule, CartReminderRule, Funnel, InsightSettings

        from . import seed

        seed.seed_defaults()
        again = seed.seed_defaults()
        self.assertEqual(again, {"funnels": 0, "alerts": 0, "reminders": 0, "settings": 0})
        sales = Funnel.objects.get(name__startswith="مسیر فروشِ NM")
        self.assertEqual([s.event_type for s in sales.steps.order_by("order")],
                         ["pageview", "signup", "custom", "add_to_cart", "checkout", "purchase"])
        self.assertEqual(Funnel.objects.get(name__startswith="ثبت‌نام").steps.count(), 3)
        self.assertEqual(set(AlertRule.objects.values_list("kind", flat=True)), {"traffic_spike", "error_spike", "bot_spike"})
        rule = CartReminderRule.objects.get()
        self.assertFalse(rule.is_active)
        self.assertEqual(rule.channel, "email")
        self.assertTrue(InsightSettings.objects.filter(pk=1).exists())
        self.assertFalse(InsightSettings.objects.get(pk=1).telegram_enabled)

    def test_seed_command_prints_counts(self):
        """`manage.py insight_seed` اجرا می‌شود و خلاصه می‌نویسد."""
        from io import StringIO

        from django.core.management import call_command

        out = StringIO()
        call_command("insight_seed", stdout=out)
        self.assertIn("ساخته شد", out.getvalue())

    def test_sales_funnel_counts_the_nm_journey(self):
        """قیفِ فروشِ NM با رویدادهایی که خودِ NM می‌سازد درست می‌شمارد: ۲ نفر قیمت‌ها را دیدند، ۱ نفر خرید."""
        from django.utils import timezone
        from nm_insight.analysis.funnels import run_funnel
        from nm_insight.models import Event, Funnel, Visitor

        from . import seed

        seed.seed_defaults()
        funnel = Funnel.objects.get(name__startswith="مسیر فروشِ NM")
        now = timezone.now()
        steps = [("pageview", "/pricing", ""), ("signup", "", ""), ("custom", "", "ساخت فروشگاه"), ("add_to_cart", "", ""),
                 ("checkout", "", ""), ("purchase", "", "")]
        for i, upto in enumerate((len(steps), 2)):
            v = Visitor.objects.create(vid="v%d" % i * 8)
            for n, (etype, path, name) in enumerate(steps[:upto]):
                Event.objects.create(visitor=v, type=etype, path=path, name=name, ts=now + timezone.timedelta(seconds=n))
        rows = run_funnel(funnel, now - timezone.timedelta(days=1), now + timezone.timedelta(days=1))
        self.assertEqual([r["count"] for r in rows], [2, 2, 1, 1, 1, 1])


@needs_package
class ProductionSettingsTests(SimpleTestCase):
    """تنظیماتِ حالتِ تولید (بدونِ «test» در argv) در یک فرایندِ تازه: در اجرای آزمون‌ها middleware عمداً نیست، پس اینجا بررسی می‌شود."""

    PROBE = """
import json
from django.conf import settings as s
mw = list(s.MIDDLEWARE)
print("PROBE" + json.dumps({
    "active": s.NM_INSIGHT_ACTIVE, "on": s.NM_INSIGHT_ON, "sites": s.NM_INSIGHT_SITES,
    "apps": [a for a in s.INSTALLED_APPS if "insight" in a],
    "mw_index": mw.index("nm_insight.middleware.InsightMiddleware") if "nm_insight.middleware.InsightMiddleware" in mw else -1,
    "auth_index": mw.index("django.contrib.auth.middleware.AuthenticationMiddleware"),
    "redis": s.NM_INSIGHT["REDIS_URL"], "prefix": s.NM_INSIGHT["KEY_PREFIX"], "enabled": s.NM_INSIGHT["ENABLED"],
    "batch": s.NM_INSIGHT["FLUSH_BATCH"], "thread": s.NM_INSIGHT["FLUSH_THREAD"], "api_keys": len(s.NM_INSIGHT["API_KEYS"]),
    "exclude": s.NM_INSIGHT["EXCLUDE_PREFIXES"], "beacon": s.NM_INSIGHT["BEACON_TYPES"],
}))
"""

    def probe(self, **env):
        """settings را در یک فرایندِ جدید (حالتِ تولید) می‌خواند. خروجی: دیکشنریِ مقدارها."""
        import json
        import os
        import subprocess
        import sys

        base = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        full = dict(os.environ)
        for key in ("NM_INSIGHT_ENABLED", "NM_INSIGHT_TEST_ON", "NM_INSIGHT_SITES", "NM_INSIGHT_REDIS_URL", "NM_INSIGHT_KEY_PREFIX", "NM_INSIGHT_API_KEY"):
            full.pop(key, None)
        full.update(env)
        out = subprocess.run([sys.executable, "-X", "utf8", "manage.py", "shell", "-c", self.PROBE], cwd=base, env=full,
                             capture_output=True, text=True, timeout=180)
        line = [ln for ln in out.stdout.splitlines() if ln.startswith("PROBE")]
        self.assertTrue(line, out.stdout[-500:] + out.stderr[-1500:])
        return json.loads(line[0][5:])

    def test_production_mode_is_fully_wired(self):
        """حالتِ تولید: middleware بعد از AuthenticationMiddleware، ردیسِ db 5 با پیشوندِ nm:insight:، فلاشرِ Celery، کلیدِ /insight/e، مسیرهای پرسروصدا حذف."""
        got = self.probe()
        self.assertTrue(got["active"] and got["on"] and got["sites"])
        self.assertEqual(set(got["apps"]), {"nm_insight", "apps.insight_hooks"})
        self.assertGreater(got["mw_index"], got["auth_index"])
        self.assertEqual(got["redis"], "redis://127.0.0.1:6379/5")
        self.assertEqual(got["prefix"], "nm:insight:")
        self.assertTrue(got["enabled"])
        self.assertFalse(got["thread"])
        self.assertLessEqual(got["batch"], 50)
        self.assertEqual(got["api_keys"], 1)
        for path in ("/3d/", "/api/v1/compute/", "/api/v1/notifications", "/health", "/insight/", "/go/", "/static/"):
            self.assertIn(path, got["exclude"])
        # ۱٫۲٫۰: «move» (لایهٔ حرکتِ ماوس ِ نقشهٔ حرارتی) هم از مرورگر پذیرفته می‌شود؛ رویدادهای پول/ثبت‌نام همچنان فقط از سرور
        self.assertEqual(got["beacon"], ["pageview", "click", "scroll", "custom", "move"])

    KILL_PROBE = """
import json
from django.conf import settings as s
print("PROBE" + json.dumps({
    "apps": [a for a in s.INSTALLED_APPS if "insight" in a], "mw": [m for m in s.MIDDLEWARE if "insight" in m],
    "on": s.NM_INSIGHT_ON, "active": s.NM_INSIGHT_ACTIVE, "beat": [k for k in s.CELERY_BEAT_SCHEDULE if "insight" in k],
}))
"""

    def test_kill_switch_removes_everything(self):
        """`NM_INSIGHT_ENABLED=0`: بسته نه در INSTALLED_APPS است نه در MIDDLEWARE و زمان‌بندی‌اش ثبت نمی‌شود (مثلِ پیش از نصب)."""
        old, self.PROBE = self.PROBE, self.KILL_PROBE
        try:
            got = self.probe(NM_INSIGHT_ENABLED="0")
        finally:
            self.PROBE = old
        self.assertEqual(got, {"apps": ["apps.insight_hooks"], "mw": [], "on": False, "active": False, "beat": []})
