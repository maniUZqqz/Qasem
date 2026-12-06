# -*- coding: utf-8 -*-
"""آزمونِ «متنِ حقوقیِ سایتِ عمومی با رفتارِ واقعیِ ردیاب می‌خواند» — بدونِ هیچ نوار، پرسش یا گزینهٔ انصراف (تصمیمِ مالک ۱۴۰۵/۰۹/۱۲).

بازبینِ دورِ ششم دید که `website/lib/legal.ts` (سیاستِ حریمِ خصوصی و سیاستِ کوکی‌ها) هنوز می‌گفت «کوکیِ ردیابی ذخیره نمی‌شود و شناسه با بستنِ تب پاک می‌شود»
در حالی که `nm_insight` کوکیِ `nmi_v` را ۲ سال نگه می‌دارد. متن اکنون «فقط توصیفِ درست» است. این آزمون سه چیز را قفل می‌کند: ادعاهای نادرستِ قدیمی برنگردند،
نام و ماندگاریِ کوکی‌ها در هر دو زبان بیاید، و در این دو صفحه واژه‌ای از جنسِ «قبول/رد/انصراف/opt-out/consent banner» نباشد.
"""
from __future__ import annotations

import re
from pathlib import Path

from django.test import SimpleTestCase

LEGAL = Path(__file__).resolve().parents[3] / "website" / "lib" / "legal.ts"
#: ادعاهای قدیمیِ نادرست (فارسی و انگلیسی) که نباید برگردند
FALSE_CLAIMS = (
    "که با بستن تب از بین می‌رود",
    "این شناسه کوکی نیست",
    "کوکی ردیابی، اثر انگشت مرورگر",
    "What is stored: the page address, the language, and a random id for this visit that disappears when you close the tab",
    "It is not a cookie",
    "What is not stored: tracking cookies",
)
#: کلیدواژه‌هایی که یعنی نوار/پرسش/انصراف (فقط در متنِ دو صفحهٔ حریم و کوکی سنجیده می‌شود)
CONSENT_WORDS = ("opt out", "opt-out", "consent", "accept all", "reject all", "نوار رضایت", "انصراف از", "رد کنید", "قبول می‌کنید", "موافقم")


def _docs() -> dict[tuple[str, str], str]:
    """متنِ هر صفحهٔ حقوقی به‌تفکیکِ (زبان، slug)؛ زبان از نامِ آرایه (`const fa` / `const en`) و slug از `slug: "…"` خوانده می‌شود."""
    text = LEGAL.read_text(encoding="utf-8")
    out: dict[tuple[str, str], str] = {}
    for lang in ("fa", "en"):
        start = text.index(f"const {lang}: LegalDoc[] = [")
        end = text.find("const ", start + 10)
        block = text[start: end if end != -1 else len(text)]
        parts = re.split(r'\n  \{\n    slug: "', block)[1:]
        for part in parts:
            slug = part.split('"', 1)[0]
            out[(lang, slug)] = part
    return out


class LegalTextTruthfulTests(SimpleTestCase):
    """متنِ حریمِ خصوصی و کوکی‌ها در سایتِ عمومی با رفتارِ واقعیِ nm_insight می‌خواند."""

    def test_the_four_pages_exist(self):
        """سیاستِ حریم و کوکی در هر دو زبان هستند."""
        docs = _docs()
        for lang in ("fa", "en"):
            for slug in ("privacy-policy", "cookie-policy"):
                self.assertIn((lang, slug), docs)

    def test_old_false_claims_are_gone(self):
        """هیچ‌کدام از ادعاهای نادرستِ قدیمی در این دو صفحه نیست."""
        for key, body in _docs().items():
            if key[1] not in ("privacy-policy", "cookie-policy"):
                continue
            for claim in FALSE_CLAIMS:
                self.assertNotIn(claim, body, (key, claim))

    def test_cookie_names_and_lifetimes_are_stated(self):
        """نامِ کوکی‌های واقعی (`nmi_v`، `nmi_vj`، `nmi_s`) و ماندگاریِ حدودِ دو سال در هر دو صفحه و هر دو زبان آمده است."""
        docs = _docs()
        for lang, two_years in (("fa", "دو سال"), ("en", "two years")):
            for slug in ("privacy-policy", "cookie-policy"):
                body = docs[(lang, slug)]
                for name in ("nmi_v", "nmi_s"):
                    self.assertIn(name, body, (lang, slug, name))
                self.assertIn(two_years, body, (lang, slug))
        for lang in ("fa", "en"):
            self.assertIn("nmi_vj", docs[(lang, "cookie-policy")])
            self.assertIn("localStorage", docs[(lang, "privacy-policy")])

    def test_session_storage_id_is_described(self):
        """شناسهٔ کوتاه‌عمرِ `sessionStorage` (کلیدِ upmarket.sid؛ کلاینتِ `lib/track.ts`) هم در حریم و کوکی‌ها و هر دو زبان آمده است، و همان کلید در `track.ts` هست."""
        docs = _docs()
        for lang in ("fa", "en"):
            for slug in ("privacy-policy", "cookie-policy"):
                self.assertIn("upmarket.sid", docs[(lang, slug)], (lang, slug))
                self.assertIn("sessionStorage", docs[(lang, slug)], (lang, slug))
        track = (LEGAL.parent / "track.ts").read_text(encoding="utf-8")
        self.assertIn('const KEY = "upmarket.sid"', track)
        self.assertNotIn("the cookie policy says we set no tracking cookie", track)

    def test_ip_is_described_as_hashed_and_replay_as_off_by_default(self):
        """IP فقط به‌صورتِ هش و پیشوندِ /24 نگه داشته می‌شود و ضبطِ نشست پیش‌فرض خاموش است؛ متن همین را می‌گوید."""
        docs = _docs()
        self.assertIn("/24", docs[("fa", "privacy-policy")])
        self.assertIn("/24", docs[("en", "privacy-policy")])
        self.assertIn("پیش‌فرض خاموش", docs[("fa", "privacy-policy")])
        self.assertIn("off by default", docs[("en", "privacy-policy")])

    def test_no_consent_or_opt_out_language(self):
        """در دو صفحه هیچ نوار/پرسشِ رضایت یا گزینهٔ انصراف وعده داده نشده (قاعدهٔ مالک: توصیفِ درست، نه اجازه‌خواستن)."""
        for key, body in _docs().items():
            if key[1] not in ("privacy-policy", "cookie-policy"):
                continue
            low = body.lower()
            for word in CONSENT_WORDS:
                self.assertNotIn(word, low, (key, word))
