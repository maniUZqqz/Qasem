"""آزمونِ «سریِ هم‌شکل» در تامنیل‌ساز: یک کاورِ الگو ⇒ برای هر عنوان یک کاور با همان طرح و شمارهٔ خودش."""
# ── نقشهٔ فایل (خودکار؛ با تغییرِ ساختار به‌روز کنید) ──
# کلاس‌های آزمون: SeriesTests
# وابسته به: thumbs.models، thumbs.services، thumbs.styles، thumbs.tests_api
import io
import zipfile

from . import services
from .models import Thumbnail
from .styles import STYLES
from .tests_api import SPEC, ThumbsApiBase


class SeriesTests(ThumbsApiBase):
    """گروهِ آزمونِ «سریِ هم‌شکل»."""

    def _model(self, **patch):
        """کاورِ الگو را می‌سازد."""
        return services.create(self.store, self.owner, {**SPEC, **patch})[0]

    def test_every_title_gets_its_own_number_on_the_same_design(self):
        """سه عنوان ⇒ سه کاور با همان سبک، رنگ و قالب، «قسمت ۴» تا «قسمت ۶»، زیرعنوانِ کاورِ الگو تکرار نمی‌شود، و همه با هم دانلود می‌شوند."""
        t = self._model()
        r = self.api.post(f"{self.base}/items/{t.pk}/series/", {"titles": ["چطور شروع کنیم", "  ", "سه اشتباهِ رایج", "برنامهٔ هفتهٔ اول"], "start": 4}, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        items = r.json()["items"]
        self.assertEqual([i["spec"]["content"]["title"] for i in items], ["چطور شروع کنیم", "سه اشتباهِ رایج", "برنامهٔ هفتهٔ اول"])
        self.assertEqual([i["spec"]["content"]["kicker"] for i in items], ["قسمت ۴", "قسمت ۵", "قسمت ۶"])
        self.assertEqual({(i["style"], i["format"], str(i["spec"]["colors"]), i["spec"]["seed"]) for i in items}, {(t.style, t.format, str(t.spec["colors"]), t.spec["seed"])})
        self.assertTrue(all(i["state"] == "READY" and not i["spec"]["content"]["subtitle"] for i in items))
        self.assertEqual(len({i["batch"] for i in items}), 1)
        z = zipfile.ZipFile(io.BytesIO(self.api.get(f"{self.base}/batches/{items[0]['batch']}/zip/").content))
        self.assertEqual(len([n for n in z.namelist() if n.endswith(".png")]), 3)
        t.refresh_from_db()
        self.assertEqual(t.spec["content"]["title"], SPEC["content"]["title"])            # الگو دست نمی‌خورد

    def test_the_number_is_visible_in_every_style(self):
        """در هر سبک، شمارهٔ قسمت در خانه‌ای می‌نشیند که همان سبک واقعاً نشان می‌دهد."""
        for key, style in STYLES.items():
            c = services.series_content({"title": "الف", "kicker": "ک", "number": "۷", "subtitle": "ز", "badge": "ن"}, style, "عنوانِ تازه", "قسمت ۲")
            shown = {k for k, _ in style.fields}
            where = [k for k, v in c.items() if "قسمت ۲" in str(v)]
            self.assertTrue(where and set(where) <= shown | {"title"}, (key, where))
            self.assertIn("عنوانِ تازه", c["title"])

    def test_the_picture_from_the_ai_is_reused(self):
        """پس‌زمینهٔ هوش مصنوعیِ آمادهٔ الگو برای همهٔ سری به کار می‌رود؛ کارِ تازه‌ای به صف نمی‌رود."""
        from unittest import mock

        t = self._model()
        t.spec["background"].update(kind="ai", asset=None, job="done-job")
        t.save()
        with mock.patch.object(services.aibg, "request") as ask, mock.patch.object(services, "refresh"), mock.patch.object(services, "kick_poll"):
            made = services.series(t, ["یک", "دو"], user=self.owner)
        ask.assert_not_called()
        self.assertEqual({m.spec["background"]["job"] for m in made}, {"done-job"})

    def test_wrong_requests_are_answered_plainly(self):
        """بی عنوان یا بیشتر از سقف ⇒ خطای روشن؛ فروشگاهِ دیگر ⇒ ۴۰۴؛ و چیزی ساخته نمی‌شود."""
        t = self._model()
        n = Thumbnail.objects.count()
        for titles in ([], ["  "], ["الف"] * (services.SERIES_MAX + 1), "الف"):
            r = self.api.post(f"{self.base}/items/{t.pk}/series/", {"titles": titles}, format="json")
            self.assertEqual(r.status_code, 400, titles)
        self.assertEqual(self.api.post(f"{self.base}/items/999999/series/", {"titles": ["الف"]}, format="json").status_code, 404)
        self.assertEqual(Thumbnail.objects.count(), n)
