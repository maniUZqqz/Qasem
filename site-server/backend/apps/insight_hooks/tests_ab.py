# -*- coding: utf-8 -*-
"""آزمونِ API ِ «آزمایش A/B» پنل (apps/insight_hooks/ab_api.py) و اتصالِ آن به ردیابِ nm_insight.

چه را می‌سنجد: دسترسیِ فقط‌کارکنان؛ ساخت/ویرایش/حذف؛ اعتبارسنجیِ فارسی؛ شروع/توقف؛ سروِ نسخه از راهِ `/insight/x` (چسبنده، برای هر بازدیدکننده همان)؛
گزارش با جملهٔ «هنوز کافی نیست / برنده»؛ پاک‌بودنِ تغییرها (بی HTML خام)؛ آزمایش روی مسیرِ سایتِ منتشرشده (`/sites/<کلید>/`).
"""
from __future__ import annotations

import datetime
import hashlib
import json

from django.contrib.auth import get_user_model
from django.test import Client
from django.utils import timezone
from rest_framework.test import APIClient

from .tests_base import UA_DESKTOP, InsightCase

VID = "a1b2c3d4e5f60718a1b2c3d4e5f60718"
BASE = "/api/v1/insight/ab/"


def payload(**kw):
    """بدنهٔ ساختِ یک آزمایشِ دو نسخه‌ای."""
    data = {"name": "دکمهٔ خرید سبز", "page_path": "/pricing", "element": "#buy", "goal_event_type": "purchase",
            "variants": [{"key": "A", "name": "اصلی", "weight": 50, "is_control": True},
                         {"key": "B", "name": "سبز", "weight": 50, "changes": {"text": "همین حالا بخرید", "css": "background:#0a0"}}]}
    data.update(kw)
    return data


class AbApiTests(InsightCase):
    """API ِ پنل: دسترسی، ساخت، ویرایش، شروع/توقف، حذف، گزارش."""

    def setUp(self):
        """یک کارمند (is_staff) و یک کاربرِ عادی."""
        super().setUp()
        User = get_user_model()
        self.staff = User.objects.create_user(username="ab-staff", email="ab-staff@example.com", password="x", is_staff=True)
        self.user = User.objects.create_user(username="ab-user", email="ab-user@example.com", password="x")
        self.api = APIClient()
        self.api.force_authenticate(self.staff)

    def create(self, **kw):
        """یک آزمایش می‌سازد و پاسخِ JSON را برمی‌گرداند."""
        r = self.api.post(BASE + "experiments/", payload(**kw), format="json")
        self.assertEqual(r.status_code, 201, r.content)
        return r.json()

    def test_only_staff_can_use_the_api(self):
        """ناشناس ۴۰۱، کاربرِ عادی ۴۰۳؛ کارمند ۲۰۰."""
        anon = APIClient()
        self.assertIn(anon.get(BASE + "meta/").status_code, (401, 403))
        user = APIClient()
        user.force_authenticate(self.user)
        self.assertEqual(user.get(BASE + "experiments/").status_code, 403)
        self.assertEqual(user.post(BASE + "experiments/", payload(), format="json").status_code, 403)
        self.assertEqual(self.api.get(BASE + "experiments/").status_code, 200)

    def test_meta_lists_goal_events_without_internal_ones(self):
        """رویدادهای هدف (بدونِ api_call و link_click) و کمینهٔ ۳۰ بازدید برای هر نسخه."""
        m = self.api.get(BASE + "meta/").json()
        keys = [g["key"] for g in m["goal_events"]]
        self.assertIn("purchase", keys)
        self.assertNotIn("api_call", keys)
        self.assertEqual(m["min_per_arm"], 30)
        self.assertEqual(m["max_variants"], 6)

    def test_create_returns_a_draft_with_variants(self):
        """ساخت ⇒ پیش‌نویس با کلیدِ خودکار، نسخهٔ پایه و تغییرهای پاک‌شده."""
        e = self.create()
        self.assertEqual(e["status"], "draft")
        self.assertTrue(e["key"])
        self.assertEqual([v["key"] for v in e["variants"]], ["A", "B"])
        self.assertTrue(e["variants"][0]["is_control"])
        self.assertEqual(e["variants"][1]["changes"], {"text": "همین حالا بخرید", "css": "background:#0a0"})

    def test_validation_errors_are_persian_400(self):
        """نام خالی، یک نسخه، مسیرِ بی‌اسلش، ⇒ ۴۰۰ با جملهٔ فارسی."""
        for bad, word in ((payload(name=" "), "نام"), (payload(variants=[{"key": "A"}]), "دو نسخه"), (payload(page_path="pricing"), "مسیر")):
            r = self.api.post(BASE + "experiments/", bad, format="json")
            self.assertEqual(r.status_code, 400)
            self.assertIn(word, r.json()["detail"])

    def test_unsafe_changes_are_dropped(self):
        """HTML خام، onclick و javascript: هرگز ذخیره نمی‌شوند."""
        e = self.create(variants=[{"key": "A", "is_control": True},
                                  {"key": "B", "changes": {"html": "<script>x</script>", "attrs": {"onclick": "x()", "href": "javascript:alert(1)", "title": "ok"}, "text": "t"}}])
        self.assertEqual(e["variants"][1]["changes"], {"text": "t", "attrs": {"title": "ok"}})

    def test_start_stop_edit_and_delete_rules(self):
        """شروع ⇒ running؛ ویرایشِ نسخه‌ها در حال اجرا ممنوع؛ حذفِ در حال اجرا ممنوع؛ بعد از توقف همه آزاد."""
        e = self.create()
        url = BASE + "experiments/%d/" % e["id"]
        self.assertEqual(self.api.post(url + "start/").json()["status"], "running")
        r = self.api.patch(url, {"variants": [{"key": "A"}, {"key": "B"}, {"key": "C"}]}, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertIn("متوقف", r.json()["detail"])
        self.assertEqual(self.api.patch(url, {"name": "نامِ تازه"}, format="json").json()["name"], "نامِ تازه")
        self.assertEqual(self.api.delete(url).status_code, 400)
        self.assertEqual(self.api.post(url + "stop/").json()["status"], "stopped")
        r = self.api.patch(url, {"variants": [{"key": "A"}, {"key": "B"}, {"key": "C"}]}, format="json")
        self.assertEqual(len(r.json()["variants"]), 3)
        self.assertEqual(self.api.delete(url).status_code, 204)
        self.assertEqual(self.api.get(url).status_code, 404)

    def test_the_key_never_changes_on_edit(self):
        """کلیدِ آزمایش پس از ساخت ثابت می‌ماند (حتی اگر در PATCH بیاید)."""
        e = self.create()
        r = self.api.patch(BASE + "experiments/%d/" % e["id"], {"name": "دیگر", "key": "hacked"}, format="json")
        self.assertEqual(r.json()["key"], e["key"])


class HoldTests(InsightCase):
    """آزمایشِ بی‌پرش: سایتِ عمومی متنِ `<head>` را می‌گیرد و بعد از هر تغییرِ واقعی خبر می‌شود."""

    def setUp(self):
        """کشِ «آخرین فهرستِ خبرداده‌شده» از آزمونِ قبلی نماند."""
        super().setUp()
        from django.core.cache import cache

        from .ab_api import HELD_KEY

        cache.delete(HELD_KEY)
        self.addCleanup(cache.delete, HELD_KEY)

    def test_the_website_gets_the_head_text_without_logging_in(self):
        """بی‌آزمایش خالی؛ با آزمایشِ در حال اجرا مسیر و انتخابگر هست، ولی نامِ آزمایش و متنِ نسخه‌ها نیست."""
        from nm_insight import experiments as ex

        anon = APIClient()
        self.assertEqual(anon.get(BASE + "hold/").json(), {"js": ""})
        ex.start(ex.save_experiment(payload()))
        js = anon.get(BASE + "hold/").json()["js"]
        self.assertIn('[["/pricing", "#buy"]]', js)
        self.assertNotIn("دکمهٔ خرید سبز", js)
        self.assertNotIn("همین حالا بخرید", js)

    def test_the_website_is_told_only_when_the_list_really_changes(self):
        """ساختنِ پیش‌نویس و ویرایشِ نامش سایت را تازه نمی‌کند؛ شروع و توقف هر کدام یک بار."""
        from unittest.mock import patch

        from nm_insight import experiments as ex

        with patch("apps.cms.revalidate.ping") as ping:
            exp = ex.save_experiment(payload())
            exp.name = "نامِ دیگر"
            exp.save()
            self.assertEqual(ping.call_count, 0)
            ex.start(exp)
            self.assertEqual([c.args for c in ping.call_args_list], [("ab",)])
            ex.stop(exp)
            self.assertEqual(ping.call_count, 2)


class AbServingTests(InsightCase):
    """ردیاب و پنل واقعاً نسخه را می‌دهند: `POST /insight/x`، چسبندگی، سایتِ منتشرشده، نتیجه."""

    def setUp(self):
        """یک کارمند، کلاینتِ API و یک آزمایشِ در حال اجرا روی `/sites/shop1/`."""
        super().setUp()
        self.staff = get_user_model().objects.create_user(username="ab-staff2", email="ab2@example.com", password="x", is_staff=True)
        self.api = APIClient()
        self.api.force_authenticate(self.staff)
        r = self.api.post(BASE + "experiments/", payload(page_path="/sites/shop1/", element=".hero h1"), format="json")
        self.exp = r.json()
        self.api.post(BASE + "experiments/%d/start/" % self.exp["id"])

    def ask(self, path, vid=VID):
        """مثلِ ردیاب به `/insight/x` می‌زند؛ خروجی: JSON."""
        r = Client().post("/insight/x", data=json.dumps({"p": path, "vid": vid}), content_type="text/plain", HTTP_USER_AGENT=UA_DESKTOP)
        self.assertEqual(r.status_code, 200, r.content)
        return r.json()

    def test_the_tracker_gets_the_variant_for_a_published_site_page_and_it_is_sticky(self):
        """روی صفحهٔ سایتِ منتشرشده نسخه می‌آید، برای همان بازدیدکننده همیشه همان است، روی صفحهٔ سایتِ دیگر نمی‌آید."""
        first = self.ask("/sites/shop1/products")
        self.assertEqual(len(first["x"]), 1)
        item = first["x"][0]
        self.assertEqual((item["k"], item["el"]), (self.exp["key"], ".hero h1"))
        for _ in range(3):
            self.assertEqual(self.ask("/sites/shop1/")["x"][0]["v"], item["v"])
        self.assertEqual(self.ask("/sites/shop2/")["x"], [])
        self.assertEqual(self.ask("/pricing")["x"], [])

    def test_both_variants_are_served_to_different_visitors(self):
        """با ۴۰ بازدیدکنندهٔ مختلف هر دو نسخه دیده می‌شوند."""
        seen = {self.ask("/sites/shop1/", vid=hashlib.md5(str(i).encode()).hexdigest())["x"][0]["v"] for i in range(40)}
        self.assertEqual(seen, {"A", "B"})

    def test_exposure_is_recorded_once_and_the_report_says_not_enough_yet(self):
        """نمایش فقط یک بار ثبت می‌شود؛ گزارش با کمتر از ۳۰ بازدیدکننده می‌گوید «هنوز کافی نیست»."""
        for _ in range(3):
            self.ask("/sites/shop1/")
        self.flush()
        self.assertEqual(self.events(name="ab_exposure").count(), 1)
        rep = self.api.get(BASE + "experiments/%d/report/" % self.exp["id"]).json()
        self.assertEqual(rep["verdict"]["state"], "not_enough")
        self.assertIn("هنوز کافی نیست", rep["verdict"]["text"])
        self.assertEqual(rep["visitors"], 1)

    def test_a_winner_is_announced_in_plain_persian(self):
        """با داده‌ی کافی و تفاوتِ معنادار: «برنده: سبز»."""
        from nm_insight import experiments
        from nm_insight.models import Event, Experiment, Visitor

        exp = Experiment.objects.get(pk=self.exp["id"])
        t0 = timezone.now() - datetime.timedelta(hours=2)
        exp.started_at = t0 - datetime.timedelta(hours=1)        # «از دو ساعت پیش شروع شده»؛ نمایش‌های بالا بعد از شروع‌اند
        exp.save(update_fields=["started_at"])
        evs = []
        for arm, n, conv in (("A", 200, 20), ("B", 200, 60)):
            for i in range(n):
                v = Visitor.objects.create(vid=hashlib.md5(("w%s%d" % (arm, i)).encode()).hexdigest())
                evs.append(Event(ts=t0, visitor=v, type="custom", name=experiments.EXPOSURE, props={"experiment": exp.key, "variant": arm}))
                if i < conv:
                    evs.append(Event(ts=t0 + datetime.timedelta(minutes=5), visitor=v, type="purchase"))
        Event.objects.bulk_create(evs)
        rep = self.api.get(BASE + "experiments/%d/report/" % exp.pk).json()
        self.assertEqual(rep["verdict"]["state"], "winner")
        self.assertTrue(rep["verdict"]["text"].startswith("برنده: سبز"))
        rows = {r["key"]: r for r in rep["rows"]}
        self.assertEqual((rows["A"]["visitors"], rows["B"]["conversions"]), (200, 60))

    def test_stopping_stops_serving(self):
        """بعد از توقف، ردیاب چیزی نمی‌گیرد."""
        self.api.post(BASE + "experiments/%d/stop/" % self.exp["id"])
        self.assertEqual(self.ask("/sites/shop1/")["x"], [])
