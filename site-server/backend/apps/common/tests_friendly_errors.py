"""آزمونِ نگاشتِ خطا برای مشتری. اجرا: `python manage.py test apps.common.tests_friendly_errors`"""
from django.contrib.auth.models import User
from django.test import SimpleTestCase, TestCase
from rest_framework.test import APIClient

from apps.jobs.models import Job
from apps.stores.models import Store

from . import friendly_errors as fe


class FriendlyTests(SimpleTestCase):
    """جمله‌ها بر اساسِ نوعِ خطا."""

    def test_kinds(self):
        """هر خطای خامِ رایج به جملهٔ خودش می‌رسد."""
        for raw, expected in (
            ("Workflow submission failed: Value not in list: ckpt_name", fe.NOT_READY),
            ("Command failed (ffmpeg): moov atom not found", fe.BAD_MEDIA),
            ("RuntimeError: ComfyUI is not reachable at http://127.0.0.1:8188", fe.UNREACHABLE),
            ("صف پردازش (Redis) در دسترس نیست، پس این کار اجرا نشد. start.bat", fe.QUEUE),
            ("CUDA out of memory", fe.TOO_HEAVY),
            ("cannot identify image file 'x.png'", fe.BAD_IMAGE),
            ("KeyError: 'scenes'", fe.GENERIC),
        ):
            self.assertEqual(fe.friendly(raw), expected, raw)

    def test_clean_persian_is_kept(self):
        """پیامِ فارسیِ تمیز و کدِ ماشینی دست نمی‌خورد."""
        for text in ("اول توکن را وارد کنید.", "فقط فایل MP4 پذیرفته می‌شود.", "needs_choice", ""):
            self.assertEqual(fe.friendly(text), text)

    def test_scrub_leaves_validation_messages_alone(self):
        """پیامِ اعتبارسنجی با نامِ فیلدِ لاتین عوض نمی‌شود."""
        body = {"error": {"code": "invalid", "message": "email: نشانی درست نیست."}}
        self.assertEqual(fe.scrub(body), body)

    def test_an_address_in_the_advice_is_not_a_developer_word(self):
        """پیامی که نمونهٔ نشانی می‌دهد همان می‌ماند و نامِ فیلدِ برنامه از آغازش برداشته می‌شود؛ نامِ متغیرِ محیطی هنوز فنی است."""
        advice = "نشانی باید با http:// یا https:// شروع شود، مثل https://chat.example.ir"
        self.assertEqual(fe.friendly(advice), advice)
        self.assertEqual(fe.scrub({"message": "«public_base_url»: " + advice}), {"message": advice})
        self.assertTrue(fe.has_developer_words("مقدارِ GPU_BACKEND_URL را در تنظیمات بگذارید"))

    def test_a_shop_is_never_told_to_switch_on_our_computer(self):
        """جمله‌های صاحبِ برنامه («آن کامپیوتر را روشن کنید»، نامِ تنظیم‌ها) در هیچ کلیدی به مشتری نمی‌رسد."""
        moss = ("MOSS-TTS فارسی (گفتار و کلونِ صدا) فقط روی سرورِ پردازش (کامپیوترِ گرافیکی) اجرا می‌شود و الان هیچ سرورِ پردازشی روشن نیست "
                "(هیچ سروری ثبت نشده). آن کامپیوتر را روشن کنید؛ سرورِ پردازش خودش بالا می‌آید و کار همان‌جا ادامه پیدا می‌کند.")
        metis = "لوکال: هیچ سرورِ پردازشی ثبت نشده؛ متیس: متیس (API) تنظیم نشده است (AI_API_BASE_URL و AI_API_KEY)"
        out = fe.scrub({"engines": {"moss": {"message": moss}}, "voices": [{"why": moss}], "ai": {"why": metis}})
        self.assertEqual(out["engines"]["moss"]["message"], fe.WAITING)
        self.assertEqual(out["voices"][0]["why"], fe.WAITING)
        self.assertEqual(out["ai"]["why"], fe.AI_DOWN)
        self.assertEqual(fe.scrub({"why": "این محصول عکس ندارد."}), {"why": "این محصول عکس ندارد."})


class JobErrorApiTests(TestCase):
    """مشتری جملهٔ فارسی می‌بیند و کارمند متنِ خام."""

    def setUp(self):
        """یک کارِ ناموفقِ قدیمی با متنِ انگلیسی."""
        self.owner = User.objects.create_user("fe-owner", password="x")
        store = Store.objects.create(owner=self.owner, name="فروشگاه")
        self.job = Job.objects.create(store=store, type=Job.Type.PUBLISHING, state=Job.State.FAILED,
                                      error="Command failed (ffmpeg): boom")

    def _error(self, user):
        """متنِ خطای همان کار، آن‌طور که این کاربر از API می‌گیرد."""
        client = APIClient()
        client.force_authenticate(user)
        return client.get(f"/api/v1/jobs/{self.job.pk}/").json()["error"]

    def test_customer_and_staff(self):
        """مشتری: فارسی؛ کارمند: خام."""
        self.assertEqual(self._error(self.owner), fe.BAD_MEDIA)
        self.owner.is_staff = True
        self.owner.save()
        self.assertEqual(self._error(self.owner), "Command failed (ffmpeg): boom")
