"""«مدل سه‌بعدی از عکس محصول»: پاک‌سازیِ انتخاب‌ها، مسیردهیِ کار به سرورِ پردازش (انتظارِ فارسی)، گردشِ کاملِ API با یک «گرهٔ» شبیه‌سازی‌شده،
آوردنِ بستهٔ وب، تلاشِ دوباره با مدلِ جایگزین، دریافتِ فایل‌های بزرگ، صفحهٔ عمومی، کتابخانهٔ عکس و دارایی برای ویدیوی سه‌بعدی.

گرهٔ شبیه‌سازی‌شده همان کاری را می‌کند که processing/product3d_jobs.py می‌کند: کار را با compute.claim می‌گیرد، «بستهٔ وب» (result.json، web.glb،
poster.jpg، ...) را در پوشهٔ خروجیِ کار می‌گذارد و compute.finish می‌زند؛ هیچ مدل و Blender واقعی لازم نیست.
"""
# ── نقشهٔ فایل (خودکار؛ با تغییرِ ساختار به‌روز کنید) ──
# کلاس‌های آزمون: Base، OptionsTests، WaitingTests، BuildFlow، RetryTests، PullTests، PublicTests، NodeUseTests، BlockingTests، PublicBaseTests
# وابسته به: compute، compute.models، compute.services، photoedit، products، stores
import hashlib
import io
import json
import shutil
import tempfile
from pathlib import Path
from datetime import timedelta
from unittest import mock

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.utils import timezone
from PIL import Image, ImageDraw
from rest_framework.test import APITestCase

from apps.compute import services as SV
from apps.compute.models import ComputeJob, ComputeNode
from apps.products.models import Product, ProductImage
from apps.stores.models import Store

from . import services
from .models import Product3D, Product3DPull

TMP = Path(tempfile.mkdtemp(prefix="nmp3d-tests-"))
MEDIA = TMP / "media"
DATA = TMP / "data"

READY_CAPS = {"agent": "2.50", "product3d": True, "product3d_version": "1.0", "kinds": ["product3d.build", "product3d.fetch", "product3d.drop", "product3d.selftest"],
              "gpu": "RTX 3060", "code": {"id": "abc", "version": "1"},
              "product3d_ready": {"build": True, "engines": {"triposr": True, "hunyuan": False}, "blender": True, "isnet": True, "detail": ""}}
BOTH_CAPS = {**READY_CAPS, "product3d_ready": {"build": True, "engines": {"triposr": True, "hunyuan": True}, "blender": True, "isnet": True, "detail": ""}}
OLD_CAPS = {"agent": "2.30", "commands": ["status", "update"]}
INSTALLING_CAPS = {**READY_CAPS, "product3d_ready": {"build": False, "engines": {"triposr": False, "hunyuan": False}, "blender": False, "isnet": False, "detail": "x"}}


def setUpModule():
    """آماده‌سازیِ یک‌بارهٔ ماژولِ آزمون: پوشه‌های رسانه و داده."""
    MEDIA.mkdir(parents=True, exist_ok=True)
    DATA.mkdir(parents=True, exist_ok=True)


def tearDownModule():
    """پاک‌سازیِ یک‌بارهٔ ماژولِ آزمون."""
    shutil.rmtree(TMP, ignore_errors=True)


def jpeg(size=(400, 300), color=(200, 40, 40)) -> bytes:
    """یک «عکسِ محصول» ِ ساده: بیضیِ توپُرِ رنگی روی سفید، JPEG. ورودی: اندازه، رنگ. خروجی: bytes."""
    buf = io.BytesIO()
    im = Image.new("RGB", size, "white")
    ImageDraw.Draw(im).ellipse([size[0] * 0.1, size[1] * 0.1, size[0] * 0.9, size[1] * 0.9], fill=color)
    im.save(buf, "JPEG")
    return buf.getvalue()


def line_art(size=(900, 700)) -> bytes:
    """یک خط‌نگاریِ سیاه‌وسفید (نقشهٔ فنی) به‌صورتِ JPEG. ورودی: اندازه. خروجی: bytes."""
    buf = io.BytesIO()
    im = Image.new("RGB", size, "white")
    d = ImageDraw.Draw(im)
    d.rectangle([150, 250, 750, 550], outline="black", width=3)
    d.ellipse([330, 280, 570, 520], outline="black", width=3)
    d.line([450, 80, 450, 250], fill="black", width=3)
    d.line([450, 80, 850, 60], fill="black", width=3)
    im.save(buf, "JPEG")
    return buf.getvalue()


def fake_result(engine="triposr", score=82.0, verdict="excellent"):
    """گزارشِ ساختگیِ result.json با QC و جدولِ فایل‌ها (همان شکلِ p3d_pipeline). ورودی: موتور، امتیاز، حکم. خروجی: dict."""
    return {"version": "1.0", "engine": engine, "quality": "standard", "timings": {"total": 100.0},
            "qc": {"score": score, "verdict": verdict, "verdict_fa": "عالی — آمادهٔ انتشار", "issues": [{"code": "x", "level": "info", "text": "ن"}],
                   "actions": [{"action": "add_photos", "text": "عکس بیشتر"}], "metrics": {"silhouette_iou": 0.9, "size_cm": [8.0, 8.0, 15.0]}},
            "files": {}}


def fake_node_finishes(node, engine="triposr", ok=True, error="", with_glb=True, extra_node_files=("model.fbx", "model.blend")):
    """کاری که عاملِ گره می‌کند: کار را می‌گیرد، بستهٔ وب را در خروجی می‌گذارد، finish می‌زند. خروجی: job (تازه‌شده)."""
    job = SV.claim(node)
    assert job is not None and job.kind == "product3d.build", job
    res = fake_result(engine)
    delivered = []
    if ok:
        web = {"poster.jpg": jpeg((64, 64)), "angle_front.jpg": jpeg((64, 64)), "turntable.mp4": b"\x00\x00\x00\x18ftypmp42" + b"0" * 100}
        if with_glb:
            web["web.glb"] = b"glTF" + b"\x00" * 200
            web["web.usdz"] = b"PK" + b"\x00" * 100
        for name, data in web.items():
            SV.output_path(job, name).write_bytes(data)
            res["files"][name] = {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(), "role": "x"}
            delivered.append(name)
        for name in extra_node_files:
            res["files"][name] = {"bytes": 5_000_000, "sha256": "0" * 64, "role": "x"}
        SV.output_path(job, "result.json").write_text(json.dumps(res), encoding="utf-8")
        delivered.append("result.json")
    SV.finish(job, node, ok, error=error, meta={"primary": "result.json", "delivered": delivered, "big": {}, "assets_kept": True})
    job.refresh_from_db()
    return job


@override_settings(MEDIA_ROOT=str(MEDIA), NM_DATA_DIR=DATA, IS_TEST=True)
class Base(APITestCase):
    """پایه: مالکِ فروشگاه، یک گرهٔ آماده، کلاینتِ API."""
    caps = READY_CAPS

    def setUp(self):
        """آماده‌سازیِ هر آزمون: کاربر، فروشگاه، گره، محصولِ نمونه با عکس."""
        self.owner = User.objects.create_user("p3d-owner", password="x")
        self.store = Store.objects.create(owner=self.owner, name="فروشگاهِ آزمون")
        self.client.force_authenticate(self.owner)
        self.node = ComputeNode.objects.create(name="gpu-1", capabilities=dict(self.caps), last_seen=timezone.now())
        self.product = Product.objects.create(store=self.store, name="شیر آزمایشی", slug="p3d-valve", price=1000)
        img = ProductImage(product=self.product, is_main=True)
        img.image.save("valve.jpg", SimpleUploadedFile("valve.jpg", jpeg(), content_type="image/jpeg"), save=True)

    def url(self, tail=""):
        """نشانیِ API ِ این اپ. ورودی: tail. خروجی: str."""
        return f"/api/v1/stores/{self.store.pk}/product3d/{tail}"

    def make(self, **extra):
        """مدل می‌سازد (POST) و پاسخ را برمی‌گرداند. ورودی: فیلدهای اضافه. خروجی: Response."""
        data = {"title": "مدلِ آزمون", "engine": "triposr", "quality": "draft", "photos": [SimpleUploadedFile("a.jpg", jpeg(), content_type="image/jpeg")]}
        data.update(extra)
        return self.client.post(self.url("models/"), data, format="multipart")

    def ready_model(self, **kw):
        """مدلی می‌سازد، گره تمامش می‌کند و refresh می‌زند؛ Product3D ِ آماده را برمی‌گرداند. خروجی: Product3D."""
        r = self.make(**kw)
        self.assertEqual(r.status_code, 201, r.content)
        fake_node_finishes(self.node, engine=r.data["engine"])
        run = Product3D.objects.get(pk=r.data["id"])
        services.refresh(run)
        run.refresh_from_db()
        self.assertEqual(run.state, "READY", run.error)
        return run


class OptionsTests(TestCase):
    """پاک‌سازیِ انتخاب‌های کاربر."""

    def test_defaults(self):
        """بدونِ ورودی: TripoSR، استاندارد، متریالِ خودکار، همهٔ قالب‌ها."""
        p = services.clean_params({})
        self.assertEqual((p["engine"], p["quality"], p["material"]), ("triposr", "standard", "auto"))
        self.assertEqual(set(p["formats"]), set(services.FORMATS))
        self.assertEqual(p["dims_cm"], {})

    def test_hunyuan_needs_the_territory_confirmation(self):
        """مدلِ جایگزین بدونِ تأییدِ قلمرو (شرطِ مجوزِ Tencent) پذیرفته نمی‌شود."""
        with self.assertRaises(services.Product3DError) as cm:
            services.clean_params({"engine": "hunyuan"})
        self.assertEqual(cm.exception.code, "territory")
        self.assertTrue(services.clean_params({"engine": "hunyuan", "accept_territory": "true"})["accept_territory"])

    def test_dimensions_are_cleaned(self):
        """اندازه‌ها: فقط عددِ مثبت و معقول؛ عددِ منفی/صفر کنار می‌رود."""
        p = services.clean_params({"dims_cm": {"width": "12.5", "height": "0", "depth": -3}})
        self.assertEqual(p["dims_cm"], {"width": 12.5})

    def test_persian_digits_are_read(self):
        """رقم‌های فارسی/عربی و «٫» و «,» خوانده می‌شوند (کیبوردِ فارسی؛ پیش از اصلاح بی‌صدا حذف می‌شدند و مدل ۲۰ سانتی درمی‌آمد)."""
        p = services.clean_params({"dims_cm": {"width": "۹", "height": "١٤٫٥", "depth": "3,5"}})
        self.assertEqual(p["dims_cm"], {"width": 9.0, "height": 14.5, "depth": 3.5})
        self.assertEqual(services.clean_params({"width_cm": "۱۲"})["dims_cm"], {"width": 12.0})

    def test_text_that_is_not_a_number_is_an_error(self):
        """متنِ غیرعددی (مثلاً «abc» یا «ده») خطای فارسیِ روشن می‌دهد، نه حذفِ بی‌صدا."""
        with self.assertRaises(services.Product3DError) as cm:
            services.clean_params({"dims_cm": {"width": "12", "height": "abc"}})
        self.assertEqual(cm.exception.code, "dims")
        self.assertIn("بلندا", str(cm.exception))

    def test_unknown_values_fall_back(self):
        """موتور/کیفیت/متریالِ ناشناخته به پیش‌فرض برمی‌گردد."""
        p = services.clean_params({"engine": "zzz", "quality": "ultra", "material": "gold", "formats": ["glb", "exe"]})
        self.assertEqual((p["engine"], p["quality"], p["material"], p["formats"]), ("triposr", "standard", "auto", ["glb"]))


class WaitingTests(Base):
    """متنِ فارسیِ انتظار در هر وضعیتِ سرورِ پردازش."""

    def test_node_off(self):
        """گره خاموش: کار در صف می‌ماند و متن می‌گوید با روشن‌شدن اجرا می‌شود."""
        self.node.last_seen = timezone.now() - timedelta(minutes=10)
        self.node.save()
        r = self.make()
        self.assertEqual(r.status_code, 201, r.content)
        self.assertIn("خاموش", r.data["message"])
        self.assertEqual(r.data["state"], "QUEUED")

    def test_old_agent_updates_itself(self):
        """گرهٔ روشنِ قدیمی: کار صف می‌شود و پیام می‌گوید خودش به‌روز می‌شود."""
        self.node.capabilities = dict(OLD_CAPS)
        self.node.save()
        r = self.make()
        self.assertEqual(r.status_code, 201, r.content)
        self.assertIn("به‌روز", r.data["message"])

    def test_installing(self):
        """گرهٔ روشن که هنوز نصب نشده: پیامِ نصبِ خودکار."""
        self.node.capabilities = dict(INSTALLING_CAPS)
        self.node.save()
        self.assertIn("نصبِ خودکار", self.make().data["message"])

    def test_alt_engine_not_installed(self):
        """موتورِ جایگزین روی هیچ گره‌ای آماده نیست: ۴۰۹ با متنِ فارسی و هیچ مدلی ساخته نمی‌شود (پیش از اصلاح کار تا یک هفته بی‌هدف در صف می‌ماند)."""
        r = self.make(engine="hunyuan", accept_territory="true")
        self.assertEqual(r.status_code, 409, r.content)
        self.assertEqual(r.data["error"]["code"], "engine_not_ready")
        self.assertIn("Hunyuan3D", r.data["error"]["message"])
        self.assertEqual(Product3D.objects.count(), 0)
        self.assertEqual(services.status()["engines_ready"], {"triposr": True, "hunyuan": False})

    def test_alt_engine_ready_on_an_offline_node_still_queues(self):
        """گره‌ای که Hunyuan را آماده گزارش کرده ولی الان خاموش است: کار صف می‌شود (با روشن شدنش اجرا می‌شود)."""
        self.node.capabilities = dict(BOTH_CAPS)
        self.node.last_seen = timezone.now() - timedelta(minutes=10)
        self.node.save()
        r = self.make(engine="hunyuan", accept_territory="true")
        self.assertEqual(r.status_code, 201, r.content)
        self.assertIn("خاموش", r.data["message"])

    def test_no_node_ever(self):
        """هیچ گره‌ای ثبت نشده: ۵۰۳ با متنِ روشن و مدلِ نیمه‌کاره پاک می‌شود."""
        ComputeNode.objects.all().delete()
        r = self.make()
        self.assertEqual(r.status_code, 503)
        self.assertEqual(Product3D.objects.count(), 0)

    def test_status_endpoint(self):
        """وضعیتِ سرورها: آماده بودن و گزارشِ موتورها."""
        s = self.client.get(self.url("status/")).data
        self.assertTrue(s["ready"])
        self.assertEqual(s["nodes"][0]["engines"], {"triposr": True, "hunyuan": False})


class BuildFlow(Base):
    """گردشِ کاملِ ساخت تا آماده، با گرهٔ شبیه‌سازی‌شده."""

    def test_create_from_upload_enqueues_a_durable_job(self):
        """ساختن: عکس در رسانه، کارِ product3d.build با payload درست در صف."""
        r = self.make(dims_cm=json.dumps({"height": 15}), material="metal")
        self.assertEqual(r.status_code, 201, r.content)
        run = Product3D.objects.get(pk=r.data["id"])
        self.assertTrue((MEDIA / run.photos[0]["rel"]).is_file())
        job = ComputeJob.objects.get(uid=run.job_uid)
        self.assertEqual(job.kind, "product3d.build")
        self.assertEqual(job.payload["engine"], "triposr")
        self.assertEqual(job.payload["dims_cm"], {"height": 15.0})
        self.assertEqual(job.payload["material"], "metal")
        self.assertEqual(job.payload["key"], run.asset_key)
        self.assertEqual(job.origin, "product3d")
        self.assertIn("src_0.jpg", job.payload["photos"])

    def test_create_from_product_uses_its_main_photo(self):
        """بدونِ بارگذاری: عکسِ اصلیِ محصول به کار می‌رود و مدل به محصول وصل می‌شود."""
        r = self.client.post(self.url("models/"), {"product_id": self.product.pk, "quality": "draft"}, format="multipart")
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual(r.data["product_id"], self.product.pk)
        self.assertEqual(r.data["title"], "شیر آزمایشی")
        self.assertEqual(Product3D.objects.get(pk=r.data["id"]).photos[0]["source"].split(":")[0], "product_image")

    def test_needs_a_photo(self):
        """بدونِ عکس: ۴۰۰ فارسی."""
        r = self.client.post(self.url("models/"), {"title": "x"}, format="multipart")
        self.assertEqual(r.status_code, 400)
        self.assertIn("عکس", r.data["error"]["message"])

    def test_bad_image_is_refused(self):
        """فایلِ غیرِ عکس رد می‌شود و چیزی روی دیسک/دیتابیس نمی‌ماند."""
        r = self.make(photos=[SimpleUploadedFile("x.jpg", b"not an image", content_type="image/jpeg")])
        self.assertEqual(r.status_code, 400)
        self.assertEqual(Product3D.objects.count(), 0)

    def test_full_flow_to_ready(self):
        """گره بسته را می‌سازد؛ refresh مدل را READY می‌کند، فایل‌های وب روی سایت و بزرگ‌ها روی گره‌اند."""
        run = self.ready_model()
        self.assertEqual(run.files["web.glb"]["where"], "site")
        self.assertTrue((MEDIA / run.files["web.glb"]["rel"]).is_file())
        self.assertEqual(run.files["model.fbx"]["where"], "node")
        self.assertEqual(run.node_name, "gpu-1")
        self.assertEqual(run.result["qc"]["score"], 82.0)
        d = self.client.get(self.url(f"models/{run.pk}/")).data
        self.assertEqual(d["state"], "READY")
        self.assertTrue(d["glb_url"].endswith("web.glb"))
        self.assertEqual(d["qc"]["verdict_fa"], "عالی — آمادهٔ انتشار")
        names = {f["name"]: f for f in d["files"]}
        self.assertIsNotNone(names["web.glb"]["url"])
        self.assertIsNone(names["model.fbx"]["url"])
        self.assertEqual(names["model.fbx"]["where"], "node")

    def test_failure_is_translated(self):
        """خطای حافظهٔ کارت به متنِ فارسیِ قابل‌فهم تبدیل می‌شود."""
        r = self.make()
        job = SV.claim(self.node)
        SV.finish(job, self.node, False, error="boom [memory] CUDA out of memory", meta={"retryable": False})
        run = Product3D.objects.get(pk=r.data["id"])
        services.refresh(run)
        run.refresh_from_db()
        self.assertEqual(run.state, "FAILED")
        self.assertIn("حافظهٔ کارت", run.error)

    def test_cancel(self):
        """لغو: مدل CANCELLED و کارِ گره هم لغو."""
        r = self.make()
        out = self.client.post(self.url(f"models/{r.data['id']}/cancel/"))
        self.assertEqual(out.data["state"], "CANCELLED")
        self.assertEqual(ComputeJob.objects.get(uid=Product3D.objects.get(pk=r.data["id"]).job_uid).state, "CANCELLED")

    def test_delete_removes_files_and_queues_a_drop(self):
        """حذف: پوشهٔ سایت پاک و کارِ product3d.drop برای پاک‌سازیِ داراییِ روی گره ثبت می‌شود."""
        run = self.ready_model()
        folder = MEDIA / run.dir_rel
        self.assertTrue(folder.is_dir())
        self.assertEqual(self.client.delete(self.url(f"models/{run.pk}/")).status_code, 204)
        self.assertFalse(folder.exists())
        drop = ComputeJob.objects.filter(kind="product3d.drop").first()
        self.assertIsNotNone(drop)
        self.assertEqual(drop.payload["key"], run.asset_key)

    def test_other_store_cannot_see_it(self):
        """مدلِ فروشگاهِ دیگر ۴۰۴/۴۰۳ است."""
        run = self.ready_model()
        other = User.objects.create_user("p3d-other", password="x")
        self.client.force_authenticate(other)
        self.assertIn(self.client.get(self.url(f"models/{run.pk}/")).status_code, (403, 404))

    def test_overview_lists_models_and_presets(self):
        """نمای کلی: فهرست، گزینه‌ها (موتورها با شرطِ قلمرو)، وضعیتِ سرور؛ فیلترِ محصول."""
        self.make()
        self.client.post(self.url("models/"), {"product_id": self.product.pk}, format="multipart")
        d = self.client.get(self.url()).data
        self.assertEqual(len(d["models"]), 2)
        self.assertTrue(d["presets"]["engines"][0]["default"])
        self.assertTrue({e["key"]: e["territory"] for e in d["presets"]["engines"]}["hunyuan"])
        self.assertEqual(len(self.client.get(self.url(f"?product={self.product.pk}")).data["models"]), 1)

    def test_disk_budget_zero_keeps_only_previews(self):
        """دیسکِ سایت کم: سهمیهٔ بسته صفر می‌شود (گره فقط گزارش را می‌فرستد)."""
        with mock.patch.object(services.shutil, "disk_usage", return_value=mock.Mock(free=100 * 1024 ** 2)):
            self.assertEqual(services._site_budget_mb(), 0)
        with mock.patch.object(services.shutil, "disk_usage", return_value=mock.Mock(free=50 * 1024 ** 3)):
            self.assertEqual(services._site_budget_mb(), services.SITE_BUDGET_MB)


class BadSourceAndBrokenModelTests(Base):
    """عکسِ نامناسب پیش از صف رد/هشدار می‌شود؛ مدلی که گره «failed» اعلام کرد «ناموفق» ثبت می‌شود."""

    def up(self, raw, name="a.jpg"):
        """فایلِ بارگذاری از بایت."""
        return SimpleUploadedFile(name, raw, content_type="image/jpeg")

    def test_line_drawing_is_refused_before_the_queue(self):
        """خط‌نگاری ⇒ ۴۰۰ با دلیلِ فارسی؛ نه مدل ساخته می‌شود نه کار."""
        r = self.make(photos=[self.up(line_art())])
        self.assertEqual(r.status_code, 400, r.content)
        self.assertEqual(r.json()["error"]["code"], "bad_source")
        self.assertIn("خط‌نگاری", r.json()["error"]["message"])
        self.assertEqual((Product3D.objects.count(), ComputeJob.objects.count()), (0, 0))

    def test_blank_and_tiny_are_refused(self):
        """تصویرِ یکدست و محصولِ خیلی کوچک هر کدام پیامِ خودشان را دارند."""
        blank, tiny = io.BytesIO(), io.BytesIO()
        Image.new("RGB", (500, 400), (30, 90, 140)).save(blank, "JPEG")
        im = Image.new("RGB", (900, 900), "white")
        ImageDraw.Draw(im).ellipse([400, 400, 460, 450], fill=(20, 20, 20))
        im.save(tiny, "JPEG")
        self.assertIn("پیدا نشد", self.make(photos=[self.up(blank.getvalue())]).json()["error"]["message"])
        self.assertIn("کوچک", self.make(photos=[self.up(tiny.getvalue())]).json()["error"]["message"])

    def test_one_good_photo_is_enough_and_the_bad_one_is_noted(self):
        """یک عکسِ خوب کافی است؛ عکسِ بد با یادداشت می‌ماند."""
        r = self.make(photos=[self.up(jpeg()), self.up(line_art(), "b.jpg")])
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual([bool(p["note"]) for p in r.data["photos"]], [False, True])

    def test_node_refusal_text_reaches_the_user_unchanged(self):
        """ردِ گره (bad_source) بدونِ کد و پیشوند نمایش داده می‌شود."""
        self.assertEqual(services.error_fa("این تصویر خط‌نگاری است. [bad_source]"), "این تصویر خط‌نگاری است.")

    def test_broken_model_is_marked_failed_with_the_reason(self):
        """حکمِ failed ⇒ وضعیتِ FAILED با دلیلِ فارسی؛ گزارش می‌ماند، نمایشِ عمومی بسته است، ساختِ دوباره باز."""
        import apps.product3d.tests as T
        r = self.make()
        orig = T.fake_result
        qc = {"score": 19.9, "verdict": "failed", "verdict_fa": "ناموفق", "actions": [], "metrics": {},
              "issues": [{"code": "flat_mesh", "level": "bad", "text": "مدل یک صفحهٔ تخت شده."}, {"code": "x", "level": "info", "text": "اطلاع"}]}
        T.fake_result = lambda engine="triposr": dict(orig(engine), qc=qc)
        try:
            fake_node_finishes(self.node)
        finally:
            T.fake_result = orig
        run = services.refresh(Product3D.objects.get(pk=r.data["id"]))
        self.assertEqual(run.state, "FAILED")
        self.assertIn("صفحهٔ تخت", run.error)
        self.assertNotIn("اطلاع", run.error)
        d = services.run_dict(run)
        self.assertEqual((d["verdict"], d["actions_ready"], d["can_retry_alt"]), ("failed", False, services.engine_ready("hunyuan")))
        self.assertTrue(d["glb_url"])
        with self.assertRaises(services.Product3DError):
            services.set_public(run, True)


class RetryTests(Base):
    """«دوباره با مدلِ جایگزین» و «عکسِ بیشتر»."""

    def test_retry_with_alt_engine_keeps_photos_and_links_parent(self):
        """ساختِ تازه با Hunyuan: همان عکس‌ها، parent، تلاشِ ۲؛ بدونِ تأییدِ قلمرو ۴۰۰."""
        run = self.ready_model()
        self.node.capabilities = dict(BOTH_CAPS)
        self.node.save()
        bad = self.client.post(self.url(f"models/{run.pk}/retry/"), {"engine": "hunyuan"}, format="multipart")
        self.assertEqual(bad.status_code, 400)
        self.assertEqual(bad.data["error"]["code"], "territory")
        ok = self.client.post(self.url(f"models/{run.pk}/retry/"), {"engine": "hunyuan", "accept_territory": "true"}, format="multipart")
        self.assertEqual(ok.status_code, 201, ok.content)
        self.assertEqual((ok.data["engine"], ok.data["parent"], ok.data["attempt"]), ("hunyuan", run.pk, 2))
        new = Product3D.objects.get(pk=ok.data["id"])
        self.assertEqual(len(new.photos), 1)
        self.assertTrue((MEDIA / new.photos[0]["rel"]).is_file())
        self.assertEqual(ComputeJob.objects.get(uid=new.job_uid).payload["engine"], "hunyuan")
        run.refresh_from_db()
        self.assertEqual(run.state, "READY")                          # قبلی دست نمی‌خورد

    def test_retry_with_more_photos(self):
        """عکسِ بیشتر: عکس‌های قبلی + عکسِ تازه در ساختِ جدید."""
        run = self.ready_model()
        r = self.client.post(self.url(f"models/{run.pk}/retry/"), {"photos": [SimpleUploadedFile("b.jpg", jpeg((300, 300), (10, 10, 200)), content_type="image/jpeg")]}, format="multipart")
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual(len(Product3D.objects.get(pk=r.data["id"]).photos), 2)

    def test_alt_engine_is_suggested_when_the_result_is_poor(self):
        """«دوباره با مدلِ جایگزین» فقط وقتی پیشنهاد می‌شود که آن موتور روی گره‌ای آماده باشد؛ وگرنه متنِ انتظار (alt_wait)."""
        run = self.ready_model()
        d = services.run_dict(run)
        self.assertEqual(d["alt_engine"], "hunyuan")
        self.assertFalse(d["can_retry_alt"])
        self.assertIn("Hunyuan3D", d["alt_wait"])
        self.node.capabilities = dict(BOTH_CAPS)
        self.node.save()
        d = services.run_dict(run)
        self.assertTrue(d["can_retry_alt"])
        self.assertEqual(d["alt_wait"], "")

    def test_retry_with_an_engine_that_is_not_installed_is_refused(self):
        """«دوباره با Hunyuan» وقتی هیچ گره‌ای آن را ندارد: ۴۰۹ و هیچ ساختِ تازه‌ای در صف نمی‌نشیند."""
        run = self.ready_model()
        n = Product3D.objects.count()
        r = self.client.post(self.url(f"models/{run.pk}/retry/"), {"engine": "hunyuan", "accept_territory": "true"}, format="multipart")
        self.assertEqual(r.status_code, 409, r.content)
        self.assertEqual(Product3D.objects.count(), n)


class PullTests(Base):
    """دریافتِ فایل‌های بزرگ از سرورِ پردازش."""

    def test_pull_roundtrip(self):
        """درخواست ⇐ کارِ product3d.fetch روی همان گره ⇐ فایل به سایت می‌آید و لینکِ دانلود می‌دهد."""
        run = self.ready_model()
        r = self.client.post(self.url(f"models/{run.pk}/pull/"), {"names": ["model.fbx"]}, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        job = SV.claim(self.node)
        self.assertEqual(job.kind, "product3d.fetch")
        self.assertEqual(job.node_wanted, "gpu-1")
        data = b"FBX" * 1000
        SV.output_path(job, "model.fbx").write_bytes(data)
        SV.finish(job, self.node, True, meta={"primary": "model.fbx", "delivered": ["model.fbx"], "big": {"model.fbx": {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}}})
        d = self.client.get(self.url(f"models/{run.pk}/")).data
        row = {f["name"]: f for f in d["files"]}["model.fbx"]
        self.assertEqual(row["where"], "pulled")
        self.assertTrue(row["url"].endswith("model.fbx"))
        pull = Product3DPull.objects.get(pk=r.data["id"])
        self.assertEqual(pull.state, "READY")
        self.assertTrue(pull.expires_at > timezone.now())

    def test_pull_unknown_or_site_file_is_refused(self):
        """نامِ ناشناخته یا فایلی که روی سایت است: ۴۰۰ فارسی."""
        run = self.ready_model()
        r = self.client.post(self.url(f"models/{run.pk}/pull/"), {"names": ["web.glb", "nope.bin"]}, format="json")
        self.assertEqual(r.status_code, 400)

    def test_sweep_expires_old_pulls(self):
        """نگهبان: درخواستِ دریافتِ منقضی فایل‌هایش را پاک می‌کند."""
        run = self.ready_model()
        folder = MEDIA / run.dir_rel / "pull1"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "x.bin").write_bytes(b"1")
        pl = Product3DPull.objects.create(model=run, names=["x.bin"], state="READY", files={"x.bin": {"rel": "a", "bytes": 1}}, expires_at=timezone.now() - timedelta(hours=1))
        folder2 = MEDIA / run.dir_rel / ("pull%d" % pl.pk)
        folder2.mkdir(parents=True, exist_ok=True)
        (folder2 / "x.bin").write_bytes(b"1")
        self.assertEqual(services.sweep()["expired"], 1)
        pl.refresh_from_db()
        self.assertEqual(pl.state, "EXPIRED")
        self.assertFalse(folder2.exists())

    def test_sweep_ingests_a_finished_build_without_a_viewer(self):
        """نگهبان (beat): کارِ تمام‌شده بی‌حضورِ کاربر هم به سایت می‌آید."""
        r = self.make()
        fake_node_finishes(self.node)
        services.sweep()
        self.assertEqual(Product3D.objects.get(pk=r.data["id"]).state, "READY")


class PublicTests(Base):
    """صفحهٔ عمومیِ نمایش و کدِ جاسازی."""

    def test_private_model_is_404(self):
        """مدلِ غیرِ عمومی: JSON و صفحه ۴۰۴ می‌دهند."""
        run = self.ready_model()
        self.client.force_authenticate(None)
        self.assertEqual(self.client.get(f"/api/v1/p3d/{run.token}/").status_code, 404)
        self.assertEqual(self.client.get(f"/api/v1/p3d/{run.token}/view/").status_code, 404)

    def test_publish_and_view(self):
        """روشن‌کردنِ نمایشِ عمومی: JSON درست، صفحهٔ HTML با model-viewer، AR و بارِ تنبل؛ کدِ جاسازی در پاسخِ پنل."""
        run = self.ready_model()
        d = self.client.post(self.url(f"models/{run.pk}/public/")).data
        self.assertTrue(d["is_public"])
        self.assertIn("iframe", d["embed"]["iframe"])
        self.assertIn(run.token, d["embed"]["view_url"])
        self.client.force_authenticate(None)
        j = self.client.get(f"/api/v1/p3d/{run.token}/")
        self.assertEqual(j.status_code, 200)
        self.assertTrue(j.json()["glb"].endswith("web.glb"))
        self.assertEqual(j["Access-Control-Allow-Origin"], "*")
        page = self.client.get(f"/api/v1/p3d/{run.token}/view/")
        self.assertEqual(page.status_code, 200)
        html = page.content.decode("utf-8")
        self.assertIn("<model-viewer", html)
        self.assertIn("quick-look", html)
        self.assertIn('loading="lazy"', html)
        self.assertIn("web.glb", html)
        self.assertIn('dir="rtl"', html)
        self.assertNotIn("X-Frame-Options", page.headers)

    def test_public_hides_internal_data(self):
        """نمای عمومی فقط عنوان/پیوندها/اندازه را می‌دهد، نه QC و پارامتر و نامِ گره."""
        run = self.ready_model()
        self.client.post(self.url(f"models/{run.pk}/public/"))
        self.client.force_authenticate(None)
        body = self.client.get(f"/api/v1/p3d/{run.token}/").json()
        self.assertEqual(set(body), {"title", "glb", "usdz", "poster", "turntable", "size_cm", "token"})

    def test_cannot_publish_without_a_glb(self):
        """بدونِ GLB روی سایت (مثلاً دیسک پر بود): نمایشِ عمومی ۴۰۰."""
        r = self.make()
        fake_node_finishes(self.node, with_glb=False)
        run = Product3D.objects.get(pk=r.data["id"])
        services.refresh(run)
        self.assertEqual(self.client.post(self.url(f"models/{run.pk}/public/")).status_code, 400)

    def test_viewer_script_is_served(self):
        """کتابخانهٔ model-viewer از همین سرور (Apache-2.0)."""
        self.client.force_authenticate(None)
        r = self.client.get("/api/v1/p3d/model-viewer.min.js")
        self.assertEqual(r.status_code, 200)
        self.assertIn("javascript", r["Content-Type"])
        head = b"".join(r.streaming_content)[:400]
        self.assertIn(b"license", head.lower())


class NodeUseTests(Base):
    """استفاده در NM: کتابخانهٔ عکس/ویدیو و دارایی برای ویدیوی سه‌بعدی."""

    def test_add_to_library_creates_photo_assets_once(self):
        """زاویه‌ها به کتابخانهٔ عکس (PhotoAsset) می‌روند؛ بارِ دوم تکراری نمی‌سازد."""
        from apps.photoedit.models import PhotoAsset

        run = self.ready_model()
        a = self.client.post(self.url(f"models/{run.pk}/library/"))
        self.assertEqual(a.status_code, 200, a.content)
        self.assertEqual(len(a.data["photos"]), 1)                      # فقط angle_front در بستهٔ ساختگی
        self.assertEqual(PhotoAsset.objects.filter(store=self.store).count(), 1)
        self.assertEqual(PhotoAsset.objects.get(store=self.store).product_id, None)
        again = self.client.post(self.url(f"models/{run.pk}/library/"))
        self.assertEqual(PhotoAsset.objects.filter(store=self.store).count(), 1)
        self.assertEqual(again.status_code, 200)

    def test_up3d_prop_manifest(self):
        """دارایی برای ویدیوی سه‌بعدی: zip با manifest (product/file) و GLB، ابعادِ واقعی (متر)؛ نصب با packs.install_zip (اینجا شبیه‌سازی‌شده تا دادهٔ زنده دست نخورد)."""
        import zipfile

        run = self.ready_model()
        self.owner.is_staff = True
        self.owner.save()
        seen = {}

        def fake_install(zp, pack_id=None, name=None, replace=False, **kw):
            """نصبِ ساختگی: محتوای zip را برای سنجش نگه می‌دارد."""
            with zipfile.ZipFile(zp) as z:
                seen["names"] = z.namelist()
                seen["manifest"] = json.loads(z.read([n for n in z.namelist() if n.endswith("manifest.json")][0]))
            seen["pack"] = pack_id
            return {"installed": True}

        with mock.patch("up3d.packs.install_zip", side_effect=fake_install):
            r = self.client.post(self.url(f"models/{run.pk}/up3d/"))
        self.assertEqual(r.status_code, 200, r.content)
        m = seen["manifest"]
        self.assertEqual((m["kind"], m["builder"], m["file"]), ("product", "file", "model.glb"))
        self.assertEqual(m["dimensions"], [0.08, 0.08, 0.15])
        self.assertTrue(any(n.endswith("model.glb") for n in seen["names"]))
        self.assertEqual(seen["pack"], f"nm_product3d_{self.store.pk}")
        self.assertEqual(r.data["asset_id"], f"p3d_{self.store.pk}_{run.pk}")
        run.refresh_from_db()
        self.assertEqual(run.result["up3d"]["asset_id"], r.data["asset_id"])

    def test_up3d_is_admin_only(self):
        """صاحبِ فروشگاهِ عادی (نه مدیرِ سامانه): ۴۰۳ فارسی و چیزی در فهرستِ سراسریِ up3d نصب نمی‌شود؛ پنل هم can_up3d=False می‌گیرد."""
        run = self.ready_model()
        with mock.patch("up3d.packs.install_zip") as inst:
            r = self.client.post(self.url(f"models/{run.pk}/up3d/"))
        self.assertEqual(r.status_code, 403, r.content)
        self.assertEqual(r.data["error"]["code"], "up3d_admin_only")
        inst.assert_not_called()
        self.assertFalse(self.client.get(self.url(f"models/{run.pk}/")).data["can_up3d"])
        self.owner.is_staff = True
        self.owner.save()
        self.assertTrue(self.client.get(self.url(f"models/{run.pk}/")).data["can_up3d"])

    def test_actions_are_only_ready_for_a_ready_model(self):
        """مدلِ لغوشده: actions_ready=False (پنل دکمه‌های «استفاده در NM» را خاموش می‌کند) و کتابخانه ۴۰۰ ِ فارسی می‌دهد."""
        r = self.make()
        run = Product3D.objects.get(pk=r.data["id"])
        services.cancel(run)
        run.refresh_from_db()
        d = self.client.get(self.url(f"models/{run.pk}/")).data
        self.assertFalse(d["actions_ready"])
        self.assertEqual(self.client.post(self.url(f"models/{run.pk}/library/")).status_code, 400)
        self.assertTrue(services.run_dict(self.ready_model())["actions_ready"])

    def test_up3d_needs_a_glb_on_the_site(self):
        """بدونِ GLB روی سایت: ۴۰۰ فارسی (نه خطای ۵۰۰)."""
        r = self.make()
        fake_node_finishes(self.node, with_glb=False)
        run = Product3D.objects.get(pk=r.data["id"])
        services.refresh(run)
        self.owner.is_staff = True
        self.owner.save()
        self.assertEqual(self.client.post(self.url(f"models/{run.pk}/up3d/")).status_code, 400)


class BlockingTests(TestCase):
    """قاعده‌های صف: product3d.build تا آماده‌شدنِ محیط و موتورِ خواسته‌شده نگه داشته می‌شود؛ fetch/drop آزادند."""

    def setUp(self):
        """گره و دو کار (ساخت با موتورِ پیش‌فرض و جایگزین)."""
        self.node = ComputeNode.objects.create(name="n1", capabilities=dict(READY_CAPS), last_seen=timezone.now())

    def job(self, kind="product3d.build", engine="triposr"):
        """کارِ ساختگیِ بدونِ ذخیره. ورودی: نوع، موتور. خروجی: ComputeJob."""
        return ComputeJob(kind=kind, payload={"engine": engine})

    def test_default_engine_runs_alt_waits(self):
        """TripoSR نصب است ⇒ آزاد؛ Hunyuan نصب نیست ⇒ مسدود (در صف می‌ماند)."""
        self.assertFalse(SV.product3d_blocked(self.node, self.job()))
        self.assertTrue(SV.product3d_blocked(self.node, self.job(engine="hunyuan")))
        self.node.capabilities = dict(BOTH_CAPS)
        self.assertFalse(SV.product3d_blocked(self.node, self.job(engine="hunyuan")))

    def test_installing_blocks_build_but_not_fetch(self):
        """در حالِ نصب: ساخت مسدود؛ دریافت/حذف مسدود نیست."""
        self.node.capabilities = dict(INSTALLING_CAPS)
        self.assertTrue(SV.product3d_blocked(self.node, self.job()))
        self.assertFalse(SV.product3d_blocked(self.node, self.job("product3d.fetch")))
        self.assertFalse(SV.product3d_blocked(self.node, self.job("product3d.drop")))

    def test_capability_and_rules(self):
        """نگاشتِ توانایی و دسته‌ی «تصویر و رندر» برای قاعده‌های زمانی؛ fetch/drop از قاعده معاف‌اند."""
        from apps.compute import rules
        from apps.compute.models import capability_for

        self.assertEqual(capability_for("product3d.build"), "product3d")
        self.assertEqual(rules.category_of("product3d.build"), "render")
        self.assertIsNone(rules.category_of("product3d.fetch"))
        self.assertIsNone(rules.category_of("product3d.drop"))
        self.assertTrue(SV.kind_unsupported(ComputeNode(name="old", capabilities={"kinds": ["echo"]}), self.job()))

    def test_queue_labels_are_persian(self):
        """برچسبِ کار در صفِ پردازش فارسی است."""
        from apps.compute import queue as QV

        self.assertEqual(QV.KIND_LABELS["product3d.build"], "مدل سه‌بعدی از عکس")


class PublicBaseTests(Base):
    """نشانیِ پایهٔ عمومی از UPMARKET_PUBLISHING (همان جایی که NM نگهش می‌دارد) — کدِ جاسازی، QR ِ کاتالوگ و بلوکِ سازنده نشانیِ کامل می‌گیرند."""

    PUB = {"PUBLIC_BASE_URL": "http://203.0.113.7:8040"}

    def test_public_base_reads_upmarket_publishing(self):
        """بی settings.PUBLIC_BASE_URL (مثلِ سرورِ زنده) نشانی از UPMARKET_PUBLISHING خوانده می‌شود؛ پیش از اصلاح '' بود."""
        from apps.projects.builder import render as R

        with override_settings(UPMARKET_PUBLISHING=self.PUB, PUBLIC_BASE_URL=""):
            self.assertEqual(services.public_base(), "http://203.0.113.7:8040")
            run = self.ready_model()
            run.is_public, run.product = True, self.product
            run.save(update_fields=["is_public", "product"])
            emb = services.embed_snippets(run)
            self.assertTrue(emb["view_url"].startswith("http://203.0.113.7:8040/api/v1/p3d/"))
            self.assertIn('src="http://203.0.113.7:8040/api/v1/p3d/', emb["iframe"])
            self.assertIn('src="http://203.0.113.7:8040/media/', emb["model_viewer"])
            self.assertEqual(services.public_view_urls(self.store, [self.product.pk]), {self.product.pk: emb["view_url"]})
            self.assertEqual(R.model3d_embed(run.token), "http://203.0.113.7:8040/api/v1/p3d/%s/view/" % run.token)

    def test_explicit_setting_wins(self):
        """settings.PUBLIC_BASE_URL ِ صریح (اگر کسی گذاشته باشد) بر UPMARKET_PUBLISHING مقدم است."""
        with override_settings(UPMARKET_PUBLISHING=self.PUB, PUBLIC_BASE_URL="https://shop.example/"):
            self.assertEqual(services.public_base(), "https://shop.example")
