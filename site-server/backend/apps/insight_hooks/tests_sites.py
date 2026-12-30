# -*- coding: utf-8 -*-
"""آزمون‌های ردیاب در سایت‌های منتشرشده (nginxِ هر سایت) — متنِ vhost که ناشر می‌نویسد.

اجرا: `python manage.py test apps.insight_hooks.tests_sites`

nginx واقعی اینجا اجرا نمی‌شود (آزمونِ nginx با کانفیگِ موقت در گزارشِ استقرار آمده)؛ اینجا ثابت می‌شود که متنِ ساخته‌شده درست
است، فقط وقتی روشن است ساخته می‌شود، کلیدِ سایت را بی‌خطر می‌گذارد، و ردیابِ nm_insight هنوز همان خطی را دارد که
پیشوندِ مسیر روی آن می‌نشیند (اگر نسخهٔ بسته عوض شود این آزمون می‌شکند و یادآوری می‌کند).
"""
from types import SimpleNamespace

from django.test import SimpleTestCase, override_settings

from apps.projects.hosting import publisher

from . import sites
from .tests_base import needs_package


def _apps_with_insight():
    """INSTALLED_APPS فعلی به‌علاوهٔ nm_insight (اگر هنوز در آن نیست)؛ برای آزمون‌هایی که تنظیمات را عوض می‌کنند."""
    from django.conf import settings

    apps = list(settings.INSTALLED_APPS)
    return apps if "nm_insight" in apps else apps + ["nm_insight"]


@needs_package
class RelayTextTests(SimpleTestCase):
    """متنِ بلوک‌های nginx."""

    def on(self, **extra):
        """override_settings با اتصالِ روشن و ردیابِ سایت‌ها روشن."""
        return override_settings(NM_INSIGHT_ACTIVE=True, NM_INSIGHT_SITES=True, INSTALLED_APPS=_apps_with_insight(), **extra)

    def test_off_means_no_text_at_all(self):
        """خاموش ⇒ هیچ‌چیز به nginx اضافه نمی‌شود (رفتارِ قبلیِ سایت‌ها دست‌نخورده)."""
        with override_settings(NM_INSIGHT_SITES=False):
            self.assertEqual(sites.relay_locations("shop", 18000), "")
            self.assertEqual(sites.html_filter(), "")
        with override_settings(NM_INSIGHT_ACTIVE=False, NM_INSIGHT_SITES=True):
            self.assertEqual(sites.relay_locations("shop", 18000), "")

    def test_relay_proxies_only_insight_and_namespaces_the_tracker_path(self):
        """`/insight/` به NM می‌رود؛ t.js با پیشوندِ `/sites/<کلید>` ساخته می‌شود؛ خطای NM ⇒ ۲۰۴ ِ خالی."""
        with self.on():
            text = sites.relay_locations("my-shop", 18000)
        self.assertIn("location = /insight/t.js {", text)
        self.assertIn("location ^~ /insight/ {", text)
        self.assertIn("location = /insight/h.js {", text)
        self.assertEqual(text.count("proxy_pass http://127.0.0.1:8041;"), 3)
        self.assertEqual(text.count('return "/sites/my-shop" + location.pathname;'), 2)      # t.js و h.js هر دو مسیرِ همین سایت را می‌سنجند
        held = text.split("location = /insight/h.js {")[1].split("    }\n")[0]
        self.assertIn("proxy_connect_timeout 1s;", held)                                     # پیش از رسمِ صفحه است: NM ِ کند صفحه را نگه نمی‌دارد
        self.assertIn("proxy_read_timeout 1s;", held)
        self.assertIn("location ^~ /admin/ {", text)
        self.assertIn("proxy_pass http://127.0.0.1:18000;", text)
        self.assertIn('return "/sites/my-shop" + location.pathname;', text)
        self.assertIn("sub_filter_types application/javascript text/javascript;", text)
        self.assertIn("error_page 502 503 504 = @nmi_empty;", text)
        self.assertIn("location @nmi_empty { return 204; }", text)
        self.assertIn("proxy_set_header X-Real-IP $remote_addr;", text)

    def test_site_key_cannot_inject_nginx_syntax(self):
        """کلیدِ سایت فقط حروف/رقم/خط‌تیره/زیرخط می‌گذارد؛ `;` و `}` و نقل‌قول حذف می‌شوند."""
        with self.on():
            text = sites.relay_locations('evil";} location / { return 200; #', 18000)
        self.assertNotIn('evil"', text)
        self.assertIn('"/sites/evillocationreturn200"', text)
        self.assertEqual(text.count("{"), text.count("}"))
        self.assertNotIn("return 200", text)

    def test_html_filter_injects_script_before_body_end(self):
        """در HTMLِ سایت قبل از `</body>` تگِ ردیاب می‌نشیند و فشرده‌سازیِ بالادست خاموش می‌شود."""
        with self.on():
            text = sites.html_filter()
        self.assertIn("sub_filter '</body>' '<script src=\"/insight/t.js\" defer></script></body>';", text)
        self.assertIn("sub_filter '</head>' '<script src=\"/insight/h.js\"></script></head>';", text)
        self.assertIn('proxy_set_header Accept-Encoding "";', text)
        self.assertIn("sub_filter_once on;", text)

    def test_html_filter_adds_nothing_but_the_script_tag(self):
        """تنها چیزی که به صفحهٔ سایتِ منتشرشده اضافه می‌شود دو تگِ اسکریپت است؛ نوار/دکمه/لینکِ حریم خصوصی نه."""
        with self.on():
            text = sites.html_filter()
        injected = text.split("sub_filter '</body>' '")[1].split("</body>';")[0]
        self.assertEqual(injected, sites.SCRIPT_TAG)
        head = text.split("sub_filter '</head>' '")[1].split("</head>';")[0]
        self.assertEqual(head, sites.HOLD_TAG)
        for needle in ("banner", "consent", "privacy", "<div", "<a "):
            self.assertNotIn(needle, injected + head)

    def test_upstream_is_configurable(self):
        """نشانیِ جنگوی NM با تنظیمات عوض می‌شود."""
        with self.on(NM_INSIGHT_UPSTREAM="http://127.0.0.1:9999/"):
            self.assertIn("proxy_pass http://127.0.0.1:9999;", sites.relay_locations("a", 18000))

    def test_tracker_still_has_the_line_the_prefix_is_applied_to(self):
        """نگهبانِ ارتقا: ردیاب و فایلِ نگه‌داشتنِ nm_insight هنوز دقیقاً همان تابعِ `path()` را دارند که nginx عوضش می‌کند."""
        import nm_insight
        from pathlib import Path

        for name in ("tracker.js", "hold.js"):
            src = (Path(nm_insight.__file__).parent / "static" / "nm_insight" / name).read_text(encoding="utf-8")
            self.assertEqual(src.count(sites.TRACKER_PATH_FUNC), 1, name)


@needs_package
class PublisherVhostTests(SimpleTestCase):
    """متنِ vhost که `publisher.render_vhost` می‌نویسد."""

    def site(self, domain=""):
        """یک سایتِ ساختگی با کلید و پورت (فقط فیلدهایی که render_vhost می‌خواند)."""
        return SimpleNamespace(key="mystore", port=8625, local_port=18625, domain=domain, domain_state="none",
                               domain_names=[domain] if domain else [])

    def test_vhost_unchanged_when_off(self):
        """خاموش ⇒ vhost هیچ اثری از insight ندارد."""
        with override_settings(NM_INSIGHT_SITES=False):
            text = publisher.render_vhost(self.site())
        self.assertNotIn("insight", text)
        self.assertNotIn("sub_filter", text)

    def test_vhost_has_relay_and_html_filter_when_on(self):
        """روشن ⇒ هر دو بلوکِ relay و sub_filter در server{} و داخلِ location / ."""
        with override_settings(NM_INSIGHT_ACTIVE=True, NM_INSIGHT_SITES=True, INSTALLED_APPS=_apps_with_insight()):
            text = publisher.render_vhost(self.site())
        self.assertIn("location = /insight/t.js {", text)
        self.assertIn("/sites/mystore", text)
        main = text.split("    location / {")[1].split("    }")[0]
        self.assertIn("sub_filter '</body>'", main)
        self.assertIn("proxy_pass http://127.0.0.1:18625;", main)
        self.assertEqual(text.count("{"), text.count("}"))

    def test_https_vhost_has_it_on_the_443_block_only(self):
        """سایتِ دارای دامنهٔ فعالِ https: ردیاب در بلوکِ ۴۴۳ است و بلوکِ ۸۰ فقط ریدایرکت می‌کند."""
        from apps.projects.models import PublishedSite

        site = self.site("shop.example.ir")
        site.domain_state = PublishedSite.DOMAIN_ACTIVE
        with override_settings(NM_INSIGHT_ACTIVE=True, NM_INSIGHT_SITES=True, INSTALLED_APPS=_apps_with_insight()):
            text = publisher.render_vhost(site)
        blocks = text.split("server {")
        with_relay = [b for b in blocks if "/insight/t.js" in b]
        self.assertEqual(len(with_relay), 1)
        self.assertIn("listen 443 ssl;", with_relay[0])
        self.assertEqual(text.count("{"), text.count("}"))
