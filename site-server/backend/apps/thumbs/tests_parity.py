"""آزمونِ اصلاح‌هایی که از محصولِ هم‌ریشه (InstAI) آورده شد؛ هر کدام بدونِ اصلاحش می‌شکند:
برچسبِ بالای تامنیل بیرونِ تصویر نیفتد، عددِ ساختگی در عنوان نیاید، موسیقی «پژواک» شمرده نشود.
"""
from unittest import mock

import numpy as np
from django.test import SimpleTestCase
from PIL import Image

from apps.thumbs import formats as F
from apps.thumbs import ideation, primitives, render, styles
from services.editing import audioqc

TOP_LABELS = ("برچسبِ بالا", "برچسبِ بالای عنوان")


class TopLabelTests(SimpleTestCase):
    def test_the_top_label_is_never_cut_by_the_upper_edge(self):
        """در هیچ سبک و قالبی برچسبِ بالا بالاتر از لبهٔ تصویر گذاشته نمی‌شود."""
        real, cut = primitives.Composer.add, []

        def add(self, name, kind, img, xy=(0, 0), *a, **k):
            """جای هر برچسبِ بالا را ثبت می‌کند."""
            if name in TOP_LABELS and xy[1] < 0:
                cut.append((name, round(xy[1])))
            return real(self, name, kind, img, xy, *a, **k)

        content = {"title": "کیکِ خانگیِ تازه", "subtitle": "سفارش بده", "kicker": "پیشنهادِ ویژهٔ امروز"}
        with mock.patch.object(primitives.Composer, "add", add):
            for style in ("face_text", "question_hook", "sticker_outline", "retro_poster", "product_hero"):
                for fmt in ("youtube", "aparat", "telegram"):
                    render.render(render.clean_spec({"format": fmt, "style": style, "content": content}, styles.STYLES), render.Inputs())
                    self.assertEqual(cut, [], f"{style} {fmt}")
        self.assertIn("youtube", F.FORMATS)


class InventedNumberTests(SimpleTestCase):
    def _titles(self, title, source="کیک خانگی", **extra):
        """عنوان‌هایی که از وارسی می‌گذرند."""
        return [i["title"] for i in ideation.clean_ai_ideas({"ideas": [{"title": title, **extra}]}, fmt="youtube", source_text=source)]

    def test_a_number_that_is_not_in_the_facts_is_rejected(self):
        """آمارِ ساختگی (شمارِ مشتری) در عنوان نمی‌ماند."""
        self.assertEqual(self._titles("۵۰۰۰ مشتری راضی از کیک ما"), [])

    def test_real_numbers_and_small_list_counts_stay(self):
        """عددِ خودِ محصول و «۵ نکته» مجاز است."""
        self.assertEqual(len(self._titles("کیک ۲ کیلویی تازه", "کیک 2 کیلویی")), 1)
        self.assertEqual(len(self._titles("۵ نکتهٔ کیک خانگی", number="۵")), 1)


class MusicIsNotEchoTests(SimpleTestCase):
    def test_a_beat_is_not_reported_as_a_doubled_voice(self):
        """ملودیِ ضرب‌دار با خودش همبسته است ولی گفتارِ دوبار پخش‌شده نیست."""
        t = np.arange(16000 * 30) / 16000
        music = sum(np.sin(2 * np.pi * f * t) for f in (440, 554.37, 659.25)) / 3 * (np.sin(2 * np.pi * 2.0 * t) > 0) * 0.3
        self.assertFalse(audioqc.echo_report(music.astype(np.float32), 16000)["doubled"])


class FloorShadowTests(SimpleTestCase):
    def test_the_shadow_is_soft_at_its_edges_and_sits_under_the_base(self):
        """کالای نامتقارن: سایه زیرِ پایه (نه وسطِ کادر) است و لبهٔ لایه کاملاً شفاف، پس نوارِ مستطیلی دیده نمی‌شود."""
        sub = Image.new("RGBA", (400, 500), (0, 0, 0, 0))
        sub.paste((20, 20, 20, 255), (0, 0, 400, 200))          # بالای پهن
        sub.paste((20, 20, 20, 255), (40, 200, 120, 500))       # پایهٔ باریک در سمتِ چپ
        layer, (dx, dy) = primitives.floor_shadow(sub, 26)
        a = np.asarray(layer.getchannel("A"))
        self.assertLessEqual(int(max(a[0].max(), a[-1].max(), a[:, 0].max(), a[:, -1].max())), 2)
        self.assertGreater(int(a.max()), 60)
        self.assertAlmostEqual(dx + layer.width / 2, 80, delta=2)
        self.assertAlmostEqual(dy + layer.height / 2, 0, delta=1)
