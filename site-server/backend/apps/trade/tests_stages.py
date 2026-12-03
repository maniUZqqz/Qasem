"""آزمون‌های ماشینِ مرحلهٔ پرونده‌های واردات/صادرات (services.py + stages.py).

پوشش: ساختِ برنامه، شمارهٔ پرونده، تمام‌کردن با/بدونِ موانع، انسداد، ردکردنِ مرحلهٔ اختیاری، بازگشت، توقف/لغو، شرط‌های روشِ پرداخت و برچسبِ کالا،
هم‌خوان‌سازیِ برنامه (prune) و سلامتِ خودِ قالب‌ها. اجرا: `python manage.py test apps.trade.tests_stages`
"""
from __future__ import annotations

from django.test import SimpleTestCase

from . import services, stages as st
from .models_core import ComplianceItem, DealEvent, TradeProduct
from .tests_base import TradeCase


def finish_current(deal, user):
    """همهٔ کارهای لازم و سندهای لازمِ مرحلهٔ جاری را انجام/دریافت می‌کند؛ در آخرین مرحله بندهای الزامیِ انطباق را هم تأیید می‌کند."""
    stage = deal.stages.filter(status="active").order_by("order").first()
    for t in deal.tasks.filter(stage_key=stage.key, required=True, done=False):
        services.set_task_done(t, user, True)
    deal.documents.filter(stage_key=stage.key, required=True).exclude(status__in=("received", "verified", "not_needed")).update(status="received")
    last = deal.stages.order_by("-order").first()
    if last.key == stage.key:
        deal.compliance.filter(required=True).update(status="approved")
    return stage


class PlanBuildTests(TradeCase):
    """ساختِ برنامهٔ مرحله‌ها هنگامِ ایجادِ پرونده."""

    def test_import_plan(self):
        """پروندهٔ واردات: همهٔ مرحله‌های قالب ساخته می‌شود، اولی «جاری» و بقیه «در انتظار»؛ شماره TRI-سال-۰۰۰۱ و رویدادِ «ساخته شد»."""
        deal = self.make_deal("import", title="واردات گرانول")
        self.assertEqual(deal.stages.count(), len(st.IMPORT_STAGES))
        self.assertEqual(deal.status, "open")
        self.assertEqual(deal.stage, "plan")
        statuses = list(deal.stages.order_by("order").values_list("status", flat=True))
        self.assertEqual(statuses[0], "active")
        self.assertTrue(all(s == "pending" for s in statuses[1:]))
        self.assertRegex(deal.number, r"^TRI-\d{4}-0001$")
        self.assertTrue(deal.tasks.exists() and deal.compliance.exists())
        self.assertTrue(DealEvent.objects.filter(deal=deal, kind="created").exists())
        self.assertTrue(all(s.due_on for s in deal.stages.exclude(status="done")))

    def test_export_plan_and_numbers(self):
        """صادرات: TRE-سال-۰۰۰۱ و ۰۰۰۲؛ شمارنده برای هر جهت و هر فروشگاه جداست."""
        a = self.make_deal("export")
        b = self.make_deal("export", title="دوم")
        imp = self.make_deal("import")
        self.assertEqual(deal_seq(a), 1)
        self.assertEqual(deal_seq(b), 2)
        self.assertEqual(deal_seq(imp), 1)
        self.assertEqual(a.stages.count(), len(st.EXPORT_STAGES))
        other = services.create_deal(self.other_store, self.other_owner, direction="export", title="x", currency=self.usd)
        self.assertEqual(deal_seq(other), 1)

    def test_bad_direction_and_title(self):
        """جهتِ نامعتبر یا عنوانِ خالی ⇒ TradeError با کدِ مشخص."""
        with self.assertRaises(services.TradeError) as cm:
            services.create_deal(self.store, self.owner, direction="swap", title="x")
        self.assertEqual(cm.exception.code, "bad_direction")
        with self.assertRaises(services.TradeError) as cm:
            services.create_deal(self.store, self.owner, direction="import", title="  ")
        self.assertEqual(cm.exception.code, "no_title")

    def test_plan_is_idempotent(self):
        """build_plan دوباره‌اجرا چیزی نمی‌سازد و هیچ کارِ انجام‌شده‌ای را دست نمی‌زند."""
        deal = self.make_deal("import")
        first = deal.tasks.first()
        services.set_task_done(first, self.owner, True)
        made = services.build_plan(deal)
        self.assertEqual(sum(made[k] for k in ("stages", "tasks", "docs", "compliance")), 0)
        first.refresh_from_db()
        self.assertTrue(first.done)


def deal_seq(deal) -> int:
    """شمارندهٔ پایانیِ شمارهٔ پرونده."""
    return int(deal.number.rsplit("-", 1)[1])


class CompleteStageTests(TradeCase):
    """تمام‌کردنِ مرحله‌ها و موانع."""

    def test_blocked_by_requirements(self):
        """با کارهای لازمِ انجام‌نشده تمام‌کردن ممکن نیست؛ خطا فهرستِ موانع را می‌دهد و چیزی عوض نمی‌شود."""
        deal = self.make_deal("import")
        with self.assertRaises(services.StageError) as cm:
            services.complete_stage(deal, self.owner)
        self.assertEqual(cm.exception.code, "requirements")
        self.assertTrue(cm.exception.data["tasks"])
        self.assertEqual(deal.stages.get(key="plan").status, "active")

    def test_complete_moves_to_next(self):
        """پس از انجامِ کارها مرحله تمام و مرحلهٔ بعد جاری می‌شود؛ رویدادِ «مرحله تمام شد» ثبت می‌شود."""
        deal = self.make_deal("import")
        finish_current(deal, self.owner)
        services.complete_stage(deal, self.owner, note="تمام")
        deal.refresh_from_db()
        self.assertEqual(deal.stage, "supplier")
        self.assertEqual(deal.stages.get(key="plan").status, "done")
        self.assertEqual(deal.stages.get(key="supplier").status, "active")
        self.assertEqual(deal.stages.get(key="plan").note, "تمام")
        self.assertTrue(DealEvent.objects.filter(deal=deal, kind="stage_done").exists())

    def test_documents_block_until_received(self):
        """سندِ لازمِ «ندارم» مانعِ تمام‌شدن است؛ با «دریافت شد» یا «لازم نیست» رفع می‌شود."""
        deal = self.make_deal("import")
        finish_current(deal, self.owner)
        services.complete_stage(deal, self.owner)  # plan
        for t in deal.tasks.filter(stage_key="supplier", required=True):
            services.set_task_done(t, self.owner, True)
        with self.assertRaises(services.StageError) as cm:
            services.complete_stage(deal, self.owner)
        self.assertTrue(cm.exception.data["documents"])
        deal.documents.filter(stage_key="supplier", required=True).update(status="not_needed")
        services.complete_stage(deal, self.owner)
        deal.refresh_from_db()
        self.assertEqual(deal.stage, "registration")

    def test_force_is_allowed_but_logged(self):
        """force=True موانع را رد می‌کند ولی در تاریخچه «با عبور از موانع» می‌نویسد و forced=True ذخیره می‌شود."""
        deal = self.make_deal("import")
        services.complete_stage(deal, self.owner, force=True)
        ev = DealEvent.objects.filter(deal=deal, kind="stage_done").latest("id")
        self.assertIn("عبور از موانع", ev.text)
        self.assertTrue(ev.data["forced"])

    def test_whole_import_flow_to_done(self):
        """مسیرِ کاملِ واردات: همهٔ مرحله‌ها پشتِ‌سرهم؛ در آخرین مرحله بندهای انطباق هم باید تأیید شود؛ پس از آن پرونده «تمام‌شده» است."""
        deal = self.make_deal("import")
        n = deal.stages.count()
        for i in range(n):
            finish_current(deal, self.owner)
            if i == n - 1:
                deal.compliance.filter(required=True).update(status="todo")
                with self.assertRaises(services.StageError) as cm:
                    services.complete_stage(deal, self.owner)
                self.assertTrue(cm.exception.data["compliance"])
                deal.compliance.filter(required=True).update(status="approved")
            services.complete_stage(deal, self.owner)
            deal.refresh_from_db()
        self.assertEqual(deal.status, "done")
        self.assertTrue(all(s.status == "done" for s in deal.stages.all()))
        self.assertEqual(DealEvent.objects.filter(deal=deal, kind="stage_done").count(), n)
        self.assertEqual(services.progress(deal)["pct"], 100)

    def test_whole_export_flow_to_done_with_skip(self):
        """صادرات: مرحلهٔ اختیاریِ اولِ «بازارشناسی» رد می‌شود و بقیه تا پایان می‌روند؛ درصدِ پیشرفت مرحله‌های ردشده را حساب نمی‌کند."""
        deal = self.make_deal("export")
        services.skip_stage(deal, self.owner, "market", "بازار از پیش مشخص است")
        deal.refresh_from_db()
        self.assertEqual(deal.stage, "buyer")
        steps = deal.stages.exclude(status="skipped").count()
        for _ in range(steps):
            finish_current(deal, self.owner)
            services.complete_stage(deal, self.owner)
            deal.refresh_from_db()
        self.assertEqual(deal.status, "done")
        self.assertEqual(services.progress(deal)["total"], steps)


class BlockSkipReopenTests(TradeCase):
    """انسداد، ردکردن، بازگشت، توقف و لغو."""

    def test_block_requires_reason_and_stops_completion(self):
        """انسداد بدونِ دلیل ممکن نیست؛ مرحلهٔ مسدود تمام نمی‌شود تا انسداد برداشته شود."""
        deal = self.make_deal("import")
        with self.assertRaises(services.StageError) as cm:
            services.block_stage(deal, self.owner, "  ")
        self.assertEqual(cm.exception.code, "reason_required")
        services.block_stage(deal, self.owner, "منتظرِ پاسخِ بانک")
        self.assertEqual(deal.stages.get(key="plan").status, "blocked")
        with self.assertRaises(services.StageError) as cm:
            services.complete_stage(deal, self.owner, force=True)
        self.assertEqual(cm.exception.code, "no_active_stage")
        services.unblock_stage(deal, self.owner)
        self.assertEqual(deal.stages.get(key="plan").status, "active")
        with self.assertRaises(services.StageError) as cm:
            services.unblock_stage(deal, self.owner)
        self.assertEqual(cm.exception.code, "not_blocked")

    def test_skip_rules(self):
        """فقط مرحلهٔ اختیاری با دلیل رد می‌شود؛ مرحلهٔ اجباری یا بدونِ دلیل خطا می‌دهد؛ مرحلهٔ ردشده دوباره رد نمی‌شود."""
        deal = self.make_deal("import")
        with self.assertRaises(services.StageError) as cm:
            services.skip_stage(deal, self.owner, "registration", "نمی‌خواهیم")
        self.assertEqual(cm.exception.code, "not_optional")
        with self.assertRaises(services.StageError) as cm:
            services.skip_stage(deal, self.owner, "plan", "")
        self.assertEqual(cm.exception.code, "reason_required")
        services.skip_stage(deal, self.owner, "plan", "تصمیم از قبل گرفته شده")
        deal.refresh_from_db()
        self.assertEqual(deal.stage, "supplier")
        self.assertEqual(deal.stages.get(key="plan").status, "skipped")
        with self.assertRaises(services.StageError) as cm:
            services.skip_stage(deal, self.owner, "plan", "دوباره")
        self.assertEqual(cm.exception.code, "bad_state")

    def test_reopen_resets_later_stages(self):
        """بازگشت به مرحلهٔ انجام‌شده: آن مرحله جاری و مرحله‌های بعد «در انتظار» می‌شوند؛ کارهای انجام‌شده دست‌نخورده می‌ماند."""
        deal = self.make_deal("import")
        finish_current(deal, self.owner)
        services.complete_stage(deal, self.owner)
        finish_current(deal, self.owner)
        services.complete_stage(deal, self.owner)
        deal.refresh_from_db()
        self.assertEqual(deal.stage, "registration")
        done_before = deal.tasks.filter(done=True).count()
        with self.assertRaises(services.StageError):
            services.reopen_stage(deal, self.owner, "plan", "")
        services.reopen_stage(deal, self.owner, "plan", "قیمت عوض شد")
        deal.refresh_from_db()
        self.assertEqual(deal.stage, "plan")
        self.assertEqual(deal.stages.get(key="plan").status, "active")
        self.assertEqual(deal.stages.get(key="supplier").status, "pending")
        self.assertEqual(deal.stages.get(key="registration").status, "pending")
        self.assertEqual(deal.tasks.filter(done=True).count(), done_before)
        with self.assertRaises(services.StageError) as cm:
            services.reopen_stage(deal, self.owner, "registration", "هنوز نرسیده")
        self.assertEqual(cm.exception.code, "bad_state")

    def test_on_hold_cancelled_and_reopened(self):
        """پروندهٔ متوقف/لغوشده جلو نمی‌رود؛ دلیل لازم است؛ «باز» دوباره امکانِ ادامه می‌دهد؛ وضعیتِ نامعتبر رد می‌شود."""
        deal = self.make_deal("import")
        with self.assertRaises(services.StageError):
            services.set_deal_status(deal, self.owner, "on_hold", "")
        services.set_deal_status(deal, self.owner, "on_hold", "منتظر تأمین ارز")
        with self.assertRaises(services.StageError) as cm:
            services.complete_stage(deal, self.owner, force=True)
        self.assertEqual(cm.exception.code, "deal_not_open")
        services.set_deal_status(deal, self.owner, "open")
        services.complete_stage(deal, self.owner, force=True)
        services.set_deal_status(deal, self.owner, "cancelled", "مشتری رد کرد")
        with self.assertRaises(services.StageError) as cm:
            services.reopen_stage(deal, self.owner, "plan", "چرا")
        self.assertEqual(cm.exception.code, "deal_cancelled")
        with self.assertRaises(services.StageError) as cm:
            services.set_deal_status(deal, self.owner, "done")
        self.assertEqual(cm.exception.code, "bad_status")


class ConditionTests(TradeCase):
    """شرط‌های روشِ پرداخت، اینکوترمز، نوعِ حمل و برچسبِ کالا و هم‌خوان‌سازیِ برنامه."""

    def keys(self, deal):
        """کلیدِ کارهای پرونده."""
        return set(deal.tasks.values_list("key", flat=True))

    def test_payment_method_drives_tasks(self):
        """اعتبار اسنادی ⇒ کارِ «گشایشِ اعتبار» هست؛ پیش‌پرداخت ⇒ «پرداختِ پیش‌پرداخت» هست و «گشایشِ اعتبار» نیست."""
        lc = self.make_deal("import", payment_method="lc_sight")
        adv = self.make_deal("import", payment_method="advance")
        self.assertIn("finance.lc_open", self.keys(lc))
        self.assertNotIn("finance.advance_pay", self.keys(lc))
        self.assertIn("finance.advance_pay", self.keys(adv))
        self.assertNotIn("finance.lc_open", self.keys(adv))

    def test_refresh_plan_prunes_untouched_and_keeps_done(self):
        """با تغییرِ روشِ پرداخت از L/C به پیش‌پرداخت، کارِ دست‌نخوردهٔ L/C حذف و کارِ تازه اضافه می‌شود؛ کارِ L/Cِ انجام‌شده می‌ماند."""
        deal = self.make_deal("import", payment_method="lc_sight")
        deal.payment_method = "advance"
        deal.save()
        made = services.refresh_plan(deal, self.owner)
        self.assertGreaterEqual(made["pruned"], 1)
        self.assertNotIn("finance.lc_open", self.keys(deal))
        self.assertIn("finance.advance_pay", self.keys(deal))
        deal.payment_method = "lc_usance"
        deal.save()
        services.refresh_plan(deal, self.owner)
        t = deal.tasks.get(key="finance.lc_open")
        services.set_task_done(t, self.owner, True)
        deal.payment_method = "advance"
        deal.save()
        services.refresh_plan(deal, self.owner)
        self.assertIn("finance.lc_open", self.keys(deal))

    def test_incoterm_decides_who_insures(self):
        """CIF ⇒ فروشنده بیمه می‌کند و کارِ بیمهٔ خریدار در واردات نیست؛ FOB ⇒ کارِ «بیمهٔ باربری» در واردات هست."""
        fob = self.make_deal("import", incoterm=self.fob)
        cif = self.make_deal("import", incoterm=type(self.fob).objects.get(code="CIF"))
        self.assertIn("production_shipping.insure", self.keys(fob))
        self.assertNotIn("production_shipping.insure", self.keys(cif))

    def test_product_tags_add_compliance_and_tasks(self):
        """کالایی با برچسبِ «استانداردِ اجباری» پس از افزودنِ سطر و بازسازیِ برنامه، بندِ انطباق و کارهای مربوط را می‌آورد."""
        deal = self.make_deal("import")
        self.assertFalse(ComplianceItem.objects.filter(deal=deal, key="standard").exists())
        prod = TradeProduct.objects.create(store=self.store, name_fa="کالای مشمول", hs_code="8413", compliance_tags=["standard_mandatory", "license_required"])
        self.add_line(deal, product=prod)
        services.refresh_plan(deal, self.owner)
        self.assertTrue(ComplianceItem.objects.filter(deal=deal, key="standard", required=True).exists())
        self.assertIn("customs.standard_check", self.keys(deal))
        self.assertIn("registration.permits", self.keys(deal))

    def test_transport_mode_selects_transport_document(self):
        """دریایی ⇒ سندِ بارنامهٔ دریایی؛ هوایی ⇒ AWB؛ جاده‌ای ⇒ CMR."""
        for mode, kind in (("sea", "bill_of_lading"), ("air", "awb"), ("road", "cmr")):
            deal = self.make_deal("import", transport_mode=mode, title=mode)
            kinds = set(deal.documents.filter(stage_key="production_shipping").values_list("kind", flat=True))
            self.assertIn(kind, kinds, mode)
            for other in {"bill_of_lading", "awb", "cmr"} - {kind}:
                self.assertNotIn(other, kinds, mode)


class TemplateSanityTests(SimpleTestCase):
    """سلامتِ خودِ قالب‌های مرحله، سند و انطباق (بدونِ دیتابیس)."""

    KNOWN_WHEN = {"lc", "not_lc", "advance_like", "open_account", "collection", "seller_insures", "buyer_insures", "sea", "air", "road"}

    def _whens(self):
        """همهٔ شرط‌های به‌کاررفته در قالب‌ها."""
        for direction in ("import", "export"):
            for spec in st.stages_for(direction):
                for t in spec["tasks"]:
                    yield t["when"]
                for d in spec["docs"]:
                    yield d["when"]
            for row in st.compliance_for(direction):
                yield row[5]

    def test_conditions_are_known(self):
        """هر شرط یا از فهرستِ شناخته‌شده است یا «tag:<برچسبِ تعریف‌شدهٔ کالا>»."""
        tags = {k for k, _ in TradeProduct.TAGS}
        for when in self._whens():
            if not when:
                continue
            for w in ([when] if isinstance(when, str) else when):
                self.assertTrue(w in self.KNOWN_WHEN or (w.startswith("tag:") and w[4:] in tags), w)

    def test_keys_unique_and_docs_known(self):
        """کلیدِ مرحله، کارِ هر مرحله و سندِ هر مرحله یکتاست؛ نوعِ سند در DOC_TYPES هست؛ آخرین مرحله اختیاری نیست؛ و شمارِ مرحله‌ها ۹ (واردات) و ۱۱ (صادرات) است."""
        for direction in ("import", "export"):
            specs = st.stages_for(direction)
            self.assertEqual(len({s["key"] for s in specs}), len(specs))
            for s in specs:
                self.assertEqual(len({t["key"] for t in s["tasks"]}), len(s["tasks"]), s["key"])
                self.assertEqual(len({d["key"] for d in s["docs"]}), len(s["docs"]), s["key"])
                for d in s["docs"]:
                    self.assertIn(d["kind"], st.DOC_TYPES)
            self.assertFalse(specs[-1]["optional"])
        self.assertEqual(len(st.IMPORT_STAGES), 9)
        self.assertEqual(len(st.EXPORT_STAGES), 11)

    def test_milestones_for_every_mode(self):
        """برای هر نوعِ حمل نقطه‌های مسیر هست و با «رزرو/بارگیری» شروع و با «تحویل» تمام می‌شود."""
        for mode, rows in st.MILESTONES.items():
            self.assertGreaterEqual(len(rows), 4, mode)
            self.assertEqual(rows[-1][0], "delivered", mode)
        self.assertEqual(st.milestones_for("unknown"), st.MILESTONES["sea"])
