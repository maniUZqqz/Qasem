"""آزمونِ ساختِ نشانی‌های بیرونی از یک تنظیم. اجرا: `python manage.py test apps.common.tests_public_links`"""
from django.test import SimpleTestCase

from config.links import public_link


class PublicLinkTests(SimpleTestCase):
    """دامنه بر IP/محلی مقدم است."""

    def test_cases(self):
        """چهار وضعیتِ رایج."""
        dev = "http://127.0.0.1:5173"
        site = "https://shop.example"
        self.assertEqual(public_link("", site, "/panel", dev), site + "/panel")
        self.assertEqual(public_link("http://10.0.0.1:8040/panel", site, "/panel", dev), site + "/panel")
        self.assertEqual(public_link("https://panel.example/", site, "/panel", dev), "https://panel.example")
        self.assertEqual(public_link("", "http://localhost:8000", "/panel", dev), dev)
        self.assertEqual(public_link("", "http://10.0.0.1:8040", "/panel", dev), "http://10.0.0.1:8040/panel")
