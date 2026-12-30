"""آزمونِ «برنامهٔ گوشی از سایتِ خودمان»: خواندنِ APK، قاعده‌های انتشار، پرسشِ نسخه، دانلود، QR و پنل.

فایل‌های APK این‌جا ساختگی و کوچک‌اند (همان قالبِ دودوییِ اندروید: AndroidManifest + بلوکِ امضا).
"""
import io
import shutil
import struct
import tempfile
import zipfile
from pathlib import Path
from unittest import mock

from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import CommandError, call_command
from django.test import override_settings
from rest_framework.test import APIClient

from . import apk_info, app_release
from .models import AppRelease, MobileActionLog
from .tests_base import BASE, MobileTestCase

PKG = "com.nmarketing.mobile"


def _pool(strings, utf8):
    """تکهٔ string pool."""
    body, offsets = b"", []
    for s in strings:
        offsets.append(len(body))
        if utf8:
            raw = s.encode()
            body += bytes([len(s), len(raw)]) + raw + b"\0"
        else:
            body += struct.pack("<H", len(s)) + s.encode("utf-16-le") + b"\0\0"
    body += b"\0" * (-len(body) % 4)
    start = 28 + 4 * len(strings)
    return struct.pack("<HHIIIIII", 1, 28, start + len(body), len(strings), 0, 0x100 if utf8 else 0, start, 0) \
        + struct.pack(f"<{len(offsets)}I", *offsets) + body


def _tag(name, attrs):
    """تکهٔ آغازِ یک برچسب؛ هر ویژگی = (نام، نوع، مقدار)."""
    none = 0xFFFFFFFF
    body = b"".join(struct.pack("<IIIHBBI", none, n, v if t == 3 else none, 8, 0, t, v) for n, t, v in attrs)
    return struct.pack("<HHIIIIIHHHHHH", 0x0102, 16, 36 + len(body), 1, none, none, name, 20, 20, len(attrs), 0, 0, 0) + body


def make_apk(build=12, version="0.2.0", package=PKG, cert=b"CERT-A", utf8=False, sdk=24, extra=b""):
    """یک APK کوچکِ ساختگی با بلوکِ امضای v2."""
    names = ["versionCode", "versionName", "minSdkVersion", "package", "manifest", "uses-sdk", package, version]
    inner = _pool(names, utf8) + struct.pack("<HHIIII", 0x0180, 8, 20, 0x0101021B, 0x0101021C, 0x0101020C)
    inner += _tag(4, [(0, 0x10, build), (1, 3, 7), (3, 3, 6)]) + _tag(5, [(2, 0x10, sdk)])
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("AndroidManifest.xml", struct.pack("<HHI", 3, 8, 8 + len(inner)) + inner)
        z.writestr("classes.dex", b"dex" + extra)
    raw = buf.getvalue()
    if cert is None:
        return raw
    lp = lambda b: struct.pack("<I", len(b)) + b      # noqa: E731
    signed = lp(lp(b"digest")) + lp(lp(cert)) + lp(b"")
    value = lp(lp(lp(signed) + lp(b"sig") + lp(b"key")))
    pair = struct.pack("<QI", 4 + len(value), 0x7109871A) + value
    size = len(pair) + 24
    block = struct.pack("<Q", size) + pair + struct.pack("<Q", size) + b"APK Sig Block 42"
    eocd = raw.rfind(b"PK\x05\x06")
    central = struct.unpack_from("<I", raw, eocd + 16)[0]
    tail = bytearray(raw[eocd:])
    struct.pack_into("<I", tail, 16, central + len(block))
    return raw[:central] + block + raw[central:eocd] + bytes(tail)


class AppReleaseTestCase(MobileTestCase):
    """پایه: پوشهٔ رسانهٔ جدا برای هر آزمون."""

    def setUp(self):
        """پوشهٔ موقت."""
        super().setUp()
        self.media = tempfile.mkdtemp(prefix="nm-apk-")
        self.addCleanup(shutil.rmtree, self.media, True)
        ctx = override_settings(MEDIA_ROOT=self.media)
        ctx.enable()
        self.addCleanup(ctx.disable)

    def publish(self, **kw):
        """انتشارِ یک فایلِ ساختگی."""
        opts = {k: kw.pop(k) for k in ("notes", "min_build") if k in kw}
        return app_release.publish(io.BytesIO(make_apk(**kw)), **opts)


class ApkInfoTests(AppReleaseTestCase):
    """خواندنِ مشخصات از خودِ فایل."""

    def test_reads_both_string_encodings_and_the_signer(self):
        """آزمون: بسته، نسخه و اثرِ انگشت با هر دو شیوهٔ نوشتنِ رشته‌ها خوانده می‌شود"""
        import hashlib
        for utf8 in (False, True):
            info = apk_info.read(io.BytesIO(make_apk(build=31, version="1.4.2", utf8=utf8)))
            self.assertEqual((info.package, info.version, info.build, info.min_sdk), (PKG, "1.4.2", 31, 24))
            self.assertEqual(info.cert_sha256, hashlib.sha256(b"CERT-A").hexdigest())
            self.assertFalse(info.debug_key)

    def test_not_an_apk(self):
        """آزمون: فایلِ دیگر با جملهٔ فارسی رد می‌شود، نه با خطای برنامه"""
        z = io.BytesIO()
        with zipfile.ZipFile(z, "w") as f:
            f.writestr("a.txt", "x")
        broken = io.BytesIO()
        with zipfile.ZipFile(broken, "w") as f:
            f.writestr("AndroidManifest.xml", struct.pack("<HHI", 3, 8, 60) + b"\x01\x00\x1c\x00\x40\x00\x00\x00" + b"\xff" * 30)
        for raw in (b"", b"hello", z.getvalue(), broken.getvalue(), make_apk()[:300]):
            with self.assertRaises(apk_info.ApkError):
                apk_info.read(io.BytesIO(raw))


class PublishTests(AppReleaseTestCase):
    """قاعده‌های پذیرفتنِ نسخه."""

    def refused(self, code, **kw):
        """این فایل باید با همین دلیل رد شود و ردیفی نسازد."""
        before = AppRelease.objects.count()
        with self.assertRaises(app_release.ReleaseError) as c:
            self.publish(**kw)
        self.assertEqual(c.exception.code, code)
        self.assertEqual(AppRelease.objects.count(), before)

    def test_rules(self):
        """آزمون: فقط نسخهٔ تازه‌ترِ همان برنامه با همان کلید پذیرفته می‌شود"""
        self.refused("not_signed", cert=None)
        self.refused("not_signed", cert=b"CN=Android Debug,O=Android")
        first = self.publish(build=12)
        self.assertTrue(Path(self.media, first.file.name).is_file())
        self.refused("not_newer", build=12)
        self.refused("not_newer", build=3)
        self.refused("other_app", build=13, package="com.other.app")
        self.refused("other_key", build=13, cert=b"CERT-B")
        self.refused("bad_min_build", build=13, min_build=14)
        self.assertEqual(self.publish(build=13, version="0.2.1").build, 13)

    def test_full_disk_is_refused_before_writing(self):
        """آزمون: جای کم ⇒ جملهٔ روشن و هیچ فایلی نوشته نمی‌شود"""
        with mock.patch.object(app_release.shutil, "disk_usage", return_value=mock.Mock(free=10 * 1024 * 1024)):
            self.refused("disk_full")
        self.assertFalse(list(Path(self.media).rglob("*.apk")))

    def test_only_two_files_stay(self):
        """آزمون: فقط دو فایلِ آخر روی دیسک می‌ماند و تاریخچه کامل است"""
        for b in (1, 2, 3, 4):
            self.publish(build=b, version=f"0.{b}.0")
        self.assertEqual(sorted(p.name for p in Path(self.media).rglob("*.apk")), ["NM-Mobile-0.3.0-3.apk", "NM-Mobile-0.4.0-4.apk"])
        self.assertEqual(AppRelease.objects.count(), 4)

    def test_command(self):
        """آزمون: فرمانِ انتشار"""
        f = Path(self.media, "x.apk")
        f.write_bytes(make_apk(build=20, version="0.3.0"))
        out = io.StringIO()
        call_command("mobile_app_release", str(f), notes="تازه", stdout=out)
        self.assertIn("PUBLISHED 0.3.0 build 20", out.getvalue())
        with self.assertRaises(CommandError):
            call_command("mobile_app_release", str(f), stdout=out)


class PublicAppTests(AppReleaseTestCase):
    """آنچه گوشی و سایت می‌بینند (بی ورود)."""

    def test_nothing_published_yet(self):
        """آزمون: پیش از نخستین نسخه جوابِ روشن می‌آید، نه خطا"""
        c = APIClient()
        self.assertEqual(self.get(c, "app/latest/", build=1).data, {"available": False})
        r = self.get(c, "app/download/")
        self.assertEqual((r.status_code, r.data["error"]["code"]), (404, "no_release"))

    def test_latest_tells_each_phone_what_to_do(self):
        """آزمون: گوشیِ کهنه «به‌روزرسانی هست»، گوشیِ خیلی کهنه «باید»، گوشیِ تازه «نه»"""
        row = self.publish(build=12, notes="پیامک‌ها تندتر", min_build=8)
        c = APIClient()
        got = {b: self.get(c, "app/latest/", build=b).data for b in (3, 8, 12, 99)}
        self.assertEqual([(got[b]["update"], got[b]["required"]) for b in (3, 8, 12, 99)],
                         [(True, True), (True, False), (False, False), (False, False)])
        self.assertEqual((got[3]["sha256"], got[3]["size"], got[3]["notes"]), (row.sha256, row.size, "پیامک‌ها تندتر"))
        self.assertTrue(got[3]["url"].startswith("/media/apps/NM-Mobile-0.2.0-12"))
        for bad in ("", "abc", "-1", "9" * 30, "۱۲"):
            self.assertNotIn("update", self.get(c, "app/latest/", build=bad).data)

    def test_download_goes_to_the_file_and_is_counted(self):
        """آزمون: دانلود به فایل می‌رود و شمرده می‌شود"""
        row = self.publish()
        r = self.get(APIClient(), "app/download/")
        self.assertEqual((r.status_code, r["Location"]), (302, row.file.url))
        row.refresh_from_db()
        self.assertEqual(row.downloads, 1)

    def test_a_switched_off_release_is_not_offered(self):
        """آزمون: نسخهٔ خاموش پیشنهاد نمی‌شود و نسخهٔ قبلی برمی‌گردد"""
        self.publish(build=12)
        bad = self.publish(build=13, version="0.2.1")
        c = self.panel_client()
        self.assertEqual(c.patch(f"{BASE}admin/app/{bad.pk}/", {"is_active": False}, format="json").status_code, 200)
        self.assertEqual(self.get(APIClient(), "app/latest/").data["build"], 12)

    def test_qr(self):
        """آزمون: QR به صفحهٔ برنامهٔ همین سرور می‌رود"""
        with mock.patch("apps.design_studio.qr.matrix", return_value=[[True, False], [False, True]]) as m:
            r = self.get(APIClient(), "app/qr.svg")
        self.assertEqual((r.status_code, r["Content-Type"]), (200, "image/svg+xml"))
        self.assertTrue(m.call_args.args[0].endswith("/app"))
        with mock.patch("apps.design_studio.qr.matrix", return_value=None):
            self.assertEqual(self.get(APIClient(), "app/qr.svg").status_code, 404)


class PanelAppTests(AppReleaseTestCase):
    """گذاشتنِ نسخه از پنل."""

    def up(self, client, raw, **data):
        """بارگذاری."""
        return client.post(BASE + "admin/app/", {"file": SimpleUploadedFile("a.apk", raw), **data}, format="multipart")

    def test_upload_and_required(self):
        """آزمون: کارمند نسخه می‌گذارد؛ «اجباری» کمینهٔ نسخه را می‌برد بالا؛ در گزارشِ اقدام‌ها می‌ماند"""
        c = self.panel_client(self.staff)
        r = self.up(c, make_apk(build=12), notes="شروع")
        self.assertEqual((r.status_code, r.data["build"], r.data["min_build"], r.data["by"]), (201, 12, 0, "marketer"))
        self.assertEqual(self.up(c, make_apk(build=13), required="1").data["min_build"], 13)
        self.assertEqual(MobileActionLog.objects.filter(action="app.release").count(), 2)
        rows = self.get(c, "admin/app/").data
        self.assertEqual([x["build"] for x in rows["results"]], [13, 12])
        self.assertTrue(rows["page_url"].endswith("/app"))

    def test_bad_file_answers_in_persian(self):
        """آزمون: فایلِ نادرست ⇒ ۴۰۰ با جملهٔ فارسی"""
        c = self.panel_client()
        r = self.up(c, b"not an apk")
        self.assertEqual((r.status_code, r.data["error"]["code"]), (400, "not_apk"))
        self.assertEqual(c.post(BASE + "admin/app/", {}, format="multipart").data["error"]["code"], "no_file")

    def test_only_staff_from_the_panel(self):
        """آزمون: مهمان، کاربرِ عادی و خودِ گوشی نمی‌توانند نسخه بگذارند"""
        raw = make_apk()
        self.assertEqual(self.up(APIClient(), raw).status_code, 401)
        self.assertEqual(self.up(self.panel_client(self.plain), raw).status_code, 403)
        self.assertEqual(self.up(self.device_client(), raw).data["error"]["code"], "panel_only")
        self.assertEqual(AppRelease.objects.count(), 0)


class SiteHearsAboutItTests(MobileTestCase):
    """نسخهٔ تازه همان لحظه روی صفحهٔ دانلودِ سایت دیده می‌شود."""

    def test_a_new_version_refreshes_the_site(self):
        """ذخیره و حذف خبر می‌دهند؛ شمارِ دانلود (که پشتِ سرِ هم عوض می‌شود) نه."""
        with mock.patch("apps.cms.revalidate.ping") as ping:
            row = AppRelease.objects.create(package="com.nmarketing.mobile", version="0.2.0", build=3, sha256="a" * 64, cert_sha256="b" * 64)
            ping.assert_called_with("mobile-app")
            ping.reset_mock()
            AppRelease.objects.filter(pk=row.pk).update(downloads=5)
            ping.assert_not_called()
            row.delete()
            ping.assert_called_with("mobile-app")
