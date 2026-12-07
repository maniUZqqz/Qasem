# -*- coding: utf-8 -*-
"""آزمونِ «ممیزیِ منوی پنل» (۱۴۰۵/۰۹/۱۶): جدولِ `docs/panel/MENU-AUDIT-fa.md` با `frontend/src/features/panel/registry.ts` هم‌خوان است.

هر صفحه یک ردیف دارد؛ «برای همه» یعنی نه staffOnly نه menu:false؛ «فقط کارکنان» یعنی staffOnly (یا بخشِ کارکنان) و در منو؛ «جابه‌جا شد»،
«حذف از منو (تکراری)» و «زبانه» یعنی `menu: false`. صفحه‌ای که ممیزی «جابه‌جا/تکراری» نامیده باید از جای دیگری قابلِ رسیدن باشد: پیوندش در کد هست.
اجرا: `python manage.py test apps.panel.tests_menu_audit`
"""
# ── نقشهٔ فایل ──
# کلاس‌های آزمون: MenuAuditTests
# وابسته به: panel.registry، frontend/src/features/panel/registry.ts، docs/panel/MENU-AUDIT-fa.md
import re
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase

from . import registry

EVERYONE, STAFF, MOVED, DUP, TAB = "برای همه", "فقط کارکنان", "جابه‌جا شد", "حذف از منو (تکراری)", "زبانه (در منو نیست)"
ROOT = Path(settings.BASE_DIR).parent


def _registry_ts() -> str:
    """متنِ registry.ts؛ اگر در این نسخه نبود رشتهٔ خالی (آزمون skip می‌شود).
    خروجی: str.
    """
    path = ROOT / "frontend" / "src" / "features" / "panel" / "registry.ts"
    return path.read_text(encoding="utf-8") if path.is_file() else ""


def _ts_pages(text: str) -> dict:
    """{کلید: {section, staff, hidden}} از خطِ هر صفحه در registry.ts (به‌علاوهٔ داشبورد).
    ورودی: text (متنِ registry.ts)؛ خروجی: dict.
    """
    sections = {}
    head = text[text.index("export const SECTIONS"):text.index("export const DASHBOARD")]
    for m in re.finditer(r'\{ key: "(\w+)", title: "[^"]+"(.*?)\},?\n', head):
        sections[m.group(1)] = "staffOnly: true" in m.group(2)
    pages = {"dashboard": {"section": "home", "staff": False, "hidden": False}}
    for line in text[text.index("export const PAGES"):].splitlines():
        m = re.match(r'\s*\{ key: "(\w+)", section: "(\w+)"', line)
        if m:
            pages[m.group(1)] = {"section": m.group(2), "staff": "staffOnly: true" in line or sections.get(m.group(2), False), "hidden": "menu: false" in line}
    return pages


def _doc_rows() -> dict:
    """{کلید: وضع} از جدولِ «همهٔ صفحه‌ها» در سندِ ممیزی (نبودنِ سند ⇒ {}).
    خروجی: dict.
    """
    path = ROOT / "docs" / "panel" / "MENU-AUDIT-fa.md"
    if not path.is_file():
        return {}
    text = path.read_text(encoding="utf-8")
    block = text[text.index("## همهٔ صفحه‌ها"):]
    rows = {}
    for line in block.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) == 5 and cells[0].startswith("`"):
            rows[cells[0].strip("`")] = cells[3]
    return rows


class MenuAuditTests(SimpleTestCase):
    """جدولِ ممیزی و registry.ts یک چیز را می‌گویند."""

    def setUp(self):
        """دو منبع را می‌خواند؛ نبودنِ یکی ⇒ skip (نسخه‌ای بدونِ فرانت‌اند)."""
        self.ts = _registry_ts()
        self.doc = _doc_rows()
        if not self.ts or not self.doc:
            self.skipTest("registry.ts یا docs/panel/MENU-AUDIT-fa.md در این نسخه نیست")
        self.pages = _ts_pages(self.ts)

    def test_every_page_has_exactly_one_audit_row_and_nothing_extra(self):
        """آزمون: کلیدهای جدولِ ممیزی دقیقاً همان کلیدهای registry.ts است (صفحهٔ تازه بدونِ ممیزی یا ردیفِ مرده ممکن نیست)."""
        self.assertEqual(sorted(set(self.pages) - set(self.doc)), [], "صفحه‌ای در منو هست که در ممیزی نیست")
        self.assertEqual(sorted(set(self.doc) - set(self.pages)), [], "ردیفی در ممیزی هست که صفحه‌اش در منو نیست")

    def test_each_class_matches_the_flags_in_registry_ts(self):
        """آزمون: «برای همه/فقط کارکنان» ⇒ در منو؛ «جابه‌جا/تکراری/زبانه» ⇒ menu:false؛ «برای همه» ⇒ نه staffOnly؛ «فقط کارکنان» ⇒ staffOnly."""
        for key, cls in self.doc.items():
            p = self.pages[key]
            self.assertIn(cls, (EVERYONE, STAFF, MOVED, DUP, TAB), key)
            if cls in (MOVED, DUP, TAB):
                self.assertTrue(p["hidden"], "%s: در ممیزی «%s» است ولی در منوست" % (key, cls))
            else:
                self.assertFalse(p["hidden"], "%s: در ممیزی «%s» است ولی menu:false دارد" % (key, cls))
            if cls == EVERYONE:
                self.assertFalse(p["staff"], "%s: «برای همه» ولی staffOnly است" % key)
            if cls == STAFF:
                self.assertTrue(p["staff"], "%s: «فقط کارکنان» ولی staffOnly نیست" % key)

    def test_every_menu_page_is_known_to_the_backend_registry(self):
        """آزمون: هر صفحهٔ registry.ts در دفترِ بک‌اند (panel/registry.py) هم هست تا PageGate بتواند روشن/خاموشش کند."""
        backend = {p[0] for _k, _t, _s, _d, pages in registry.SECTIONS for p in pages}
        self.assertEqual(sorted(set(self.pages) - backend), [])

    def test_pages_moved_out_of_the_menu_are_still_reachable(self):
        """آزمون: هر صفحه‌ای که از منو رفته مسیرِ دیگری دارد: «چت آزمایشی» از سربرگِ فروشگاه و صفحهٔ ایجنت، «ماسکوتِ قدیمی» از شخصیتِ برند؛ مسیرها هنوز در App.tsx‌اند."""
        src = ROOT / "frontend" / "src"
        agent = (src / "features" / "stores" / "StoreAgentPage.tsx").read_text(encoding="utf-8")
        layout = (src / "features" / "stores" / "StoreLayout.tsx").read_text(encoding="utf-8")
        overview = (src / "features" / "brandchar" / "OverviewPage.tsx").read_text(encoding="utf-8")
        app = (src / "App.tsx").read_text(encoding="utf-8")
        self.assertIn("/chat`", agent)
        self.assertIn("/chat`", layout)
        self.assertIn("/mascot`", overview)
        for key in ("chat", "mascot", "compute_queue", "compute_selftest", "compute_report", "compute_models"):
            self.assertIn('k="%s"' % key, app, "مسیرِ %s هنوز باید در App.tsx باشد" % key)
        tabs = (src / "features" / "tools" / "compute" / "ComputeTabs.tsx").read_text(encoding="utf-8")
        for path in ("/tools/compute/queue", "/tools/compute/selftest", "/tools/compute/report", "/tools/models", "/tools/compute/schedule"):
            self.assertIn(path, tabs, "زبانهٔ %s در نوارِ بخشِ پردازش نیست" % path)

    def test_no_one_off_or_owner_labels_in_the_menu_for_everyone(self):
        """آزمون: هیچ گزینهٔ «برای همه»ای نامِ ماشین یا فروشگاهِ مشخص یا واژهٔ «امشب»/«آزمایشی» (ابزارِ اشکال‌یابی) را در برچسب ندارد."""
        labels = {m.group(1): m.group(2) for m in re.finditer(r'key: "(\w+)", section: "\w+", label: "([^"]+)"', self.ts)}
        for key, cls in self.doc.items():
            if cls != EVERYONE:
                continue
            label = labels.get(key, "")
            for bad in ("امشب", "چغر", "اباوان", "DESKTOP", "آزمایشی"):
                self.assertNotIn(bad, label, "%s: «%s» در برچسبِ گزینهٔ همگانی" % (key, bad))
