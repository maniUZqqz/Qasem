# -*- coding: utf-8 -*-
"""آزمون‌های آداپتورهای پیام: تلگرام (از راهِ egress)، پیامک (دروازهٔ NM)، ایمیل، لغوِ دریافت — و اینکه پیش‌فرض همه خاموش است.

اجرا: `python manage.py test apps.insight_hooks.tests_adapters`

هیچ آزمونی شبکهٔ واقعی را صدا نمی‌زند: تلگرام با mock، ایمیل با صندوقِ حافظه‌ایِ جنگو، پیامک فقط یک ردیفِ صف است.
"""
from datetime import timedelta
from unittest.mock import MagicMock, patch

from django.contrib.auth.models import User
from django.core import mail
from django.test import override_settings
from django.utils import timezone

from apps.stores.models import Store

from . import adapters
from .adapters import NotSent
from .tests_base import InsightCase

TOKEN = "123456:SECRET-TOKEN-VALUE"


def _telegram_on(**extra):
    """تنظیماتِ ادمین را برای تلگرام پر و روشن می‌کند (ردیفِ InsightSettings)."""
    from nm_insight import runtime
    from nm_insight.models import InsightSettings

    InsightSettings.objects.update_or_create(pk=1, defaults={"telegram_enabled": True, "telegram_bot_token": TOKEN,
                                                             "telegram_chat_id": "-100200", **extra})
    runtime.reset()


class TelegramAdapterTests(InsightCase):
    """هشدارِ تلگرام: پیش‌فرض خاموش؛ روشن ⇒ از egress؛ توکن هرگز در پیام‌ها نمی‌آید."""

    def test_default_is_off_and_nothing_goes_out(self):
        """بدونِ روشن‌کردن در ادمین: NotSent و هیچ درخواستِ شبکه‌ای."""
        with patch("services.egress.post") as post:
            with self.assertRaises(NotSent) as ctx:
                adapters.telegram("سلام")
        post.assert_not_called()
        self.assertIn("خاموش", str(ctx.exception))

    def test_enabled_without_token_or_chat_is_refused(self):
        """روشن ولی توکن/چت خالی ⇒ NotSent با توضیح."""
        from nm_insight import runtime
        from nm_insight.models import InsightSettings

        InsightSettings.objects.update_or_create(pk=1, defaults={"telegram_enabled": True})
        runtime.reset()
        with patch("services.egress.post") as post:
            with self.assertRaises(NotSent):
                adapters.telegram("سلام")
        post.assert_not_called()

    def test_sends_through_egress_telegram_service(self):
        """روشن + توکن ⇒ `egress.post("telegram", …)` با نشانیِ بات و متن؛ True برمی‌گردد."""
        _telegram_on()
        resp = MagicMock(ok=True)
        resp.json.return_value = {"ok": True}
        with patch("services.egress.post", return_value=resp) as post:
            self.assertTrue(adapters.telegram("جهش ترافیک"))
        args, kwargs = post.call_args
        self.assertEqual(args[0], "telegram")
        self.assertEqual(args[1], "https://api.telegram.org/bot%s/sendMessage" % TOKEN)
        self.assertEqual(kwargs["json"], {"chat_id": "-100200", "text": "جهش ترافیک"})

    def test_explicit_chat_id_and_proxy_override(self):
        """`chat_id` پارامتر برتری دارد؛ پراکسیِ نوشته‌شده در ادمین مستقیم به requests می‌رود (نه egress)."""
        _telegram_on()
        resp = MagicMock(ok=True)
        resp.json.return_value = {"ok": True}
        with patch("requests.post", return_value=resp) as post, patch("services.egress.post") as egress_post:
            self.assertTrue(adapters.telegram("x", chat_id="777", proxy="http://127.0.0.1:3128"))
        egress_post.assert_not_called()
        self.assertEqual(post.call_args.kwargs["json"]["chat_id"], "777")
        self.assertEqual(post.call_args.kwargs["proxies"], {"http": "http://127.0.0.1:3128", "https": "http://127.0.0.1:3128"})

    def test_failure_never_leaks_the_token(self):
        """خطای شبکه یا ردِ تلگرام ⇒ NotSent؛ نه در پیامِ خطا و نه در لاگ توکن نمی‌آید."""
        _telegram_on()
        boom = RuntimeError("HTTPSConnectionPool: /bot%s/sendMessage failed" % TOKEN)
        with patch("services.egress.post", side_effect=boom), self.assertLogs("apps.insight_hooks.adapters", "WARNING") as logs:
            with self.assertRaises(NotSent) as ctx:
                adapters.telegram("x")
        self.assertNotIn("SECRET-TOKEN-VALUE", str(ctx.exception))
        self.assertNotIn("SECRET-TOKEN-VALUE", "\n".join(logs.output))
        rejected = MagicMock(ok=True)
        rejected.json.return_value = {"ok": False}
        with patch("services.egress.post", return_value=rejected):
            with self.assertRaises(NotSent) as ctx2:
                adapters.telegram("x")
        self.assertNotIn("SECRET-TOKEN-VALUE", str(ctx2.exception))

    def test_alert_run_logs_reason_when_telegram_is_off(self):
        """قانونِ هشدار با تلگرامِ خاموش: در «سابقهٔ هشدارها» ثبت می‌شود (sent=False) و دلیلِ فارسی دارد."""
        from nm_insight.alerts import run_alerts
        from nm_insight.models import AlertLog, AlertRule, Event, Visitor

        AlertRule.objects.all().delete()
        AlertRule.objects.create(name="r", kind="traffic_spike", window_minutes=5, ratio=1.0, min_count=1, cooldown_minutes=1, is_active=True)
        v = Visitor.objects.create(vid="v" * 32)
        Event.objects.create(visitor=v, type="pageview", ts=timezone.now() - timedelta(minutes=1))
        fired = run_alerts(now=timezone.now())
        self.assertEqual(len(fired), 1)
        self.assertEqual(AlertLog.objects.count(), 1)
        self.assertFalse(AlertLog.objects.get().sent)
        self.assertIn("خاموش", AlertLog.objects.get().error)


class ReminderAdapterTests(InsightCase):
    """پیامک و ایمیلِ یادآوری و لغوِ دریافت."""

    def setUp(self):
        """کاربرِ دارای ایمیل، فروشگاهِ دارای تلفن."""
        super().setUp()
        self.user = User.objects.create_user("mina", email="mina@example.com", password="x")
        self.store = Store.objects.create(owner=self.user, name="فروشگاه مینا", contact={"phone": "09121234567"})
        self.rule = MagicMock(pk=7)

    def test_user_phone_and_plan_link(self):
        """شماره از `Store.contact` خوانده و نرمال می‌شود؛ لینک به صفحهٔ پلنِ همان فروشگاه."""
        self.assertEqual(adapters.user_phone(self.user.pk), "989121234567")
        with override_settings(UPMARKET_PAYMENT={"PANEL_URL": "http://panel/panel"}):
            self.assertEqual(adapters.plan_link(self.user.pk), "http://panel/panel/stores/%d/plan" % self.store.pk)
        other = User.objects.create_user("none", password="x")
        self.assertEqual(adapters.user_phone(other.pk), "")

    def test_email_sent_with_plan_link_and_footer(self):
        """ایمیل با لینکِ پلنِ همین فروشگاه (به‌جای CART_URL) و جملهٔ لغو ارسال می‌شود."""
        generic = "http://x/panel/"
        with override_settings(UPMARKET_PAYMENT={"PANEL_URL": "http://panel/panel"},
                               NM_INSIGHT={"CART_URL": generic}, DEFAULT_FROM_EMAIL="noreply@test"):
            ok = adapters.email(self.user.pk, "موضوع", "سلام، ادامه بدهید: %s" % generic, rule=self.rule)
        self.assertTrue(ok)
        self.assertEqual(len(mail.outbox), 1)
        msg = mail.outbox[0]
        self.assertEqual(msg.to, ["mina@example.com"])
        self.assertIn("/stores/%d/plan" % self.store.pk, msg.body)
        self.assertNotIn(generic, msg.body)
        self.assertIn("لغو", msg.body)
        self.assertNotIn("پاسخ دهید", msg.body)                  # فرستنده no-reply است؛ پاسخ به هیچ‌کس نمی‌رسد

    def test_the_link_at_the_end_of_the_email_really_stops_the_reminders(self):
        """پیوندِ لغو: باز کردنش کاری نمی‌کند (برنامه‌هایی پیوندها را پیشاپیش باز می‌کنند)، دکمه‌اش ایمیل را در «تماس نگیر» می‌گذارد؛ بارِ دوم هم بی‌خطاست."""
        import re

        from django.test import Client

        with override_settings(DEFAULT_FROM_EMAIL="noreply@test", UPMARKET_PUBLISHING={"PUBLIC_BASE_URL": "https://site.example"}):
            adapters.email(self.user.pk, "موضوع", "سلام")
        msg = mail.outbox[0]
        url = re.search(r"https://site\.example(/api/v1/insight/stop/\S+/)", msg.body).group(1)
        self.assertEqual(msg.extra_headers["List-Unsubscribe"], "<https://site.example%s>" % url)
        self.assertEqual(msg.extra_headers["List-Unsubscribe-Post"], "List-Unsubscribe=One-Click")
        web = Client(enforce_csrf_checks=True)
        self.assertContains(web.get(url), "دیگر نفرستید")
        self.assertFalse(adapters.optout(self.user.pk))
        for _ in range(2):
            self.assertContains(web.post(url), "انجام شد")
        self.assertTrue(adapters.optout(self.user.pk))
        broken = web.post(url[:-4] + "xyz/")
        self.assertEqual(broken.status_code, 404)
        self.assertIn("این پیوند درست نیست", broken.content.decode())

    def test_without_a_public_address_the_email_has_no_dead_link(self):
        """نشانیِ عمومی تنظیم نشده ⇒ ایمیل بی جملهٔ لغو می‌رود، نه با پیوندِ شکسته."""
        with override_settings(UPMARKET_PUBLISHING={"PUBLIC_BASE_URL": ""}):
            adapters.email(self.user.pk, "موضوع", "سلام")
        self.assertEqual(mail.outbox[0].body, "سلام")
        self.assertNotIn("List-Unsubscribe", mail.outbox[0].extra_headers)

    def test_email_refused_without_address_or_for_inactive_user(self):
        """بدونِ ایمیل یا کاربرِ غیرفعال ⇒ NotSent و هیچ ایمیلی نمی‌رود."""
        nomail = User.objects.create_user("nm", password="x")
        with self.assertRaises(NotSent):
            adapters.email(nomail.pk, "s", "t")
        User.objects.filter(pk=self.user.pk).update(is_active=False)
        with self.assertRaises(NotSent):
            adapters.email(self.user.pk, "s", "t")
        self.assertEqual(len(mail.outbox), 0)

    def test_sms_needs_an_approved_campaign(self):
        """پیامک «تبلیغاتی» است: بدونِ تأییدِ کمپینِ insight-cart در «دستگاه‌های موبایل» رد می‌شود و چیزی در صف نمی‌ماند."""
        from apps.mobile.models import SmsMessage

        with self.assertRaises(NotSent) as ctx:
            adapters.sms(self.user.pk, "سلام", rule=self.rule)
        self.assertIn("کمپین", str(ctx.exception))
        self.assertEqual(SmsMessage.objects.count(), 0)

    def test_sms_queued_when_campaign_approved(self):
        """با کمپینِ تأییدشده: یک ردیفِ SmsMessage (marketing) با شمارهٔ درست و جملهٔ لغو؛ اجرای دوباره در همان روز تکرار نمی‌سازد."""
        from apps.mobile import sms as gateway
        from apps.mobile.models import SmsMessage

        gateway.register_campaign_approval(adapters.SMS_CAMPAIGN_REF, "یادآوری سبد")
        self.assertTrue(adapters.sms(self.user.pk, "پرداخت شما ناتمام است", rule=self.rule))
        self.assertTrue(adapters.sms(self.user.pk, "پرداخت شما ناتمام است", rule=self.rule))
        msg = SmsMessage.objects.get()
        self.assertEqual(msg.to_number, "989121234567")
        self.assertEqual(msg.kind, SmsMessage.Kind.MARKETING)
        self.assertEqual(msg.campaign_ref, adapters.SMS_CAMPAIGN_REF)
        self.assertTrue(msg.body.endswith(adapters.SMS_FOOTER))

    def test_sms_refused_without_phone_or_when_number_opted_out(self):
        """بدونِ شماره یا شمارهٔ لغوداده ⇒ NotSent."""
        from apps.mobile import sms as gateway

        gateway.register_campaign_approval(adapters.SMS_CAMPAIGN_REF, "یادآوری سبد")
        stranger = User.objects.create_user("st", email="st@example.com", password="x")
        with self.assertRaises(NotSent):
            adapters.sms(stranger.pk, "x", rule=self.rule)
        gateway.add_opt_out("09121234567")
        with self.assertRaises(NotSent):
            adapters.sms(self.user.pk, "x", rule=self.rule)

    def test_optout_checker(self):
        """لغوِ دریافت: غیرفعال، ایمیلِ فهرستِ «تماس نگیر»، یا شمارهٔ لغوداده ⇒ True؛ کاربرِ عادی ⇒ False."""
        self.assertFalse(adapters.optout(self.user.pk))
        from apps.growth_engine.compliance.models import SuppressionEntry

        SuppressionEntry.objects.create(kind="email", normalized="mina@example.com", value="mina@example.com")
        self.assertTrue(adapters.optout(self.user.pk))
        SuppressionEntry.objects.all().delete()
        from apps.mobile import sms as gateway

        gateway.add_opt_out("09121234567")
        self.assertTrue(adapters.optout(self.user.pk))
        User.objects.filter(pk=self.user.pk).update(is_active=False)
        self.assertTrue(adapters.optout(self.user.pk))

    def test_the_message_uses_the_persons_own_name_never_the_username(self):
        """«سلام علی» فقط وقتی کاربر نامش را گفته؛ نامِ کاربری (یا ایمیل) جای نام نمی‌نشیند و جمله هم سوراخ نمی‌شود."""
        from nm_insight.reminders import fill

        from .adapters import display_name

        self.user.first_name, self.user.last_name = " علی ", "رضایی"
        self.user.save()
        self.assertEqual(display_name(self.user.pk), "علی")
        self.user.first_name = ""
        self.user.save()
        self.assertEqual(display_name(self.user.pk), "رضایی")
        self.user.last_name = ""
        self.user.save()
        self.assertEqual(display_name(self.user.pk), "")
        self.assertEqual(fill("سلام {name}، پرداختتان ناتمام مانده.", display_name(self.user.pk), ""), "سلام، پرداختتان ناتمام مانده.")
        self.assertEqual(display_name(0), "")

    def test_reminder_run_is_off_by_default_even_with_an_abandoned_cart(self):
        """کلیدِ کلیِ یادآوری خاموش ⇒ `run_reminders` هیچ ایمیل/پیامکی نمی‌فرستد."""
        from nm_insight.models import CartReminderRule
        from nm_insight.reminders import run_reminders

        CartReminderRule.objects.create(name="r", is_active=True, channel="email", delay_minutes=1)
        result = run_reminders(now=timezone.now())
        self.assertTrue(result["disabled"])
        self.assertEqual(len(mail.outbox), 0)

    def test_full_reminder_flow_when_owner_switches_it_on(self):
        """مالک روشن کرد + قانون فعال + سبدِ رهاشده ⇒ دقیقاً یک ایمیل؛ دفعهٔ بعد (cooldown) نه؛ پس از خرید هم نه."""
        from nm_insight import flusher, runtime
        from nm_insight.models import CartReminderRule, InsightSettings, ReminderLog
        from nm_insight.reminders import run_reminders
        from nm_insight.tracking import track_user

        InsightSettings.objects.update_or_create(pk=1, defaults={"reminders_enabled": True, "quiet_hours_start": 0, "quiet_hours_end": 0})
        runtime.reset()
        CartReminderRule.objects.create(name="r", is_active=True, channel="email", delay_minutes=1, message="سلام {name} {url}")
        track_user(self.user.pk, "add_to_cart", value=1000, name="انتخاب پلن", label="mina")
        flusher.flush()
        from nm_insight.models import Event

        Event.objects.update(ts=timezone.now() - timedelta(minutes=30))
        with override_settings(DEFAULT_FROM_EMAIL="noreply@test"):
            first = run_reminders(now=timezone.now())
            second = run_reminders(now=timezone.now())
        self.assertEqual(first["sent"], 1, first)
        self.assertEqual(second["sent"], 0)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(ReminderLog.objects.filter(status="sent").count(), 1)
