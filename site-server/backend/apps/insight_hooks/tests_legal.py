# -*- coding: utf-8 -*-
"""آزمونِ هم‌خوانیِ «سیاست کوکی‌ها» با کوکی‌هایی که nm_insight واقعاً می‌گذارد (۱٫۱٫۵؛ مکملِ tests_legal_text).

اجرا: `python manage.py test apps.insight_hooks.tests_legal`

tests_legal_text متنِ حریم و کوکی را از ادعاهای نادرست و از وعدهٔ نوارِ رضایت پاک نگه می‌دارد. این آزمون از سوی دیگر می‌سنجد: هر کوکیِ واقعیِ بسته
(`nmi_v`، `nmi_vj`، `nmi_s`، `nmi_js`، `nmi_cl`) و کلیدِ localStorage (`nmi_vid`) در بخشِ «سیاست کوکی‌ها»ی هر دو زبان نامش آمده؛ و ماندگاریِ کوکیِ نشست و
اثرانگشتِ بدونِ کوکی توضیح داده شده. نام‌ها از `nm_insight.conf` خوانده می‌شوند، پس اگر بسته کوکیِ تازه‌ای افزود و متن عوض نشد، آزمون می‌شکند.
"""
import re
from pathlib import Path

from django.test import SimpleTestCase

from .tests_base import needs_package

LEGAL = Path(__file__).resolve().parents[3] / "website" / "lib" / "legal.ts"


def _section(text: str, slug: str, nth: int) -> str:
    """متنِ سندِ حقوقیِ `slug` که nامین بار (۰ = فارسی، ۱ = انگلیسی) در فایل آمده؛ تا شروعِ سندِ بعدی یا پایانِ فایل. خروجی: رشته."""
    starts = [m.start() for m in re.finditer(r'slug: "%s",' % re.escape(slug), text)]
    start = starts[nth]
    nxt = [m.start() for m in re.finditer(r'\r?\n  \{\r?\n    slug: ', text) if m.start() > start]
    return text[start:(nxt[0] if nxt else len(text))]


@needs_package
class CookiePolicyNamesEveryRealCookie(SimpleTestCase):
    """متنِ سیاست کوکی‌ها همهٔ کوکی‌های واقعیِ ردیاب را نام می‌برد."""

    @classmethod
    def setUpClass(cls):
        """legal.ts را می‌خواند و نامِ کوکی‌ها را از `nm_insight.conf.DEFAULTS` برمی‌دارد."""
        super().setUpClass()
        from nm_insight import conf
        cls.text = LEGAL.read_text(encoding="utf-8")
        d = conf.DEFAULTS
        cls.names = [d["COOKIE_VISITOR"], d["COOKIE_VISITOR_JS"], d["COOKIE_SESSION"], d["COOKIE_JS"], d["COOKIE_CAMPAIGN"]]
        cls.storage_key = "nmi_vid"

    def test_every_cookie_and_the_storage_key_are_named_in_both_languages(self):
        """هر کوکیِ بسته و کلیدِ localStorage در متنِ فارسی و انگلیسیِ «سیاست کوکی‌ها» هست."""
        for nth in (0, 1):
            doc = _section(self.text, "cookie-policy", nth)
            for name in self.names + [self.storage_key]:
                self.assertRegex(doc, r"\b%s\b" % re.escape(name), "cookie %s missing in cookie-policy #%d" % (name, nth))

    def test_session_cookie_lifetime_and_cookieless_fallback_are_explained(self):
        """ماندگاریِ کوکیِ نشست (دو ساعت) و اثرانگشتِ هش‌شدهٔ بدونِ کوکی (حافظهٔ موقت، نه پایگاه‌داده) در هر دو زبان توضیح داده شده."""
        fa = _section(self.text, "cookie-policy", 0)
        en = _section(self.text, "cookie-policy", 1)
        for doc, needles in ((fa, ("حدود دو ساعت", "هش برگشت‌ناپذیر", "در پایگاه‌داده نمی‌ماند")),
                             (en, ("about two hours", "irreversible hash", "not in the database"))):
            for n in needles:
                self.assertIn(n, doc, n)

    def test_cookie_page_never_promises_a_consent_banner(self):
        """هیچ وعدهٔ نوارِ رضایت یا دکمهٔ «قبول/رد» در «سیاست کوکی‌ها» نیست (مالک: رضایت‌گیری هرگز)."""
        for nth in (0, 1):
            doc = _section(self.text, "cookie-policy", nth).lower()
            for bad in ("consent banner", "accept all", "reject all", "نوار رضایت", "قبول همه", "رد همه"):
                self.assertNotIn(bad, doc, "%s #%d" % (bad, nth))
