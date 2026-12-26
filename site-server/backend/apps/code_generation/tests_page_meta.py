"""آزمونِ سربرگِ صفحه‌های سایتِ ساخته‌شده (page_meta.py): عنوان، توضیح، کارتِ اشتراک و نشانِ زبانه."""
from types import SimpleNamespace
from urllib.parse import unquote

from django.template import Context, Engine
from django.test import SimpleTestCase

from . import page_meta as M
from .tpl import BASE_TPL, PAGE_TPL

HOME = ('<section><span class="nbc-kicker">اتصالاتِ آبیاری</span><h1 class="nbc-title">هر قطره، سرِ جای خودش</h1>'
        '<p class="nbc-lead">کوتاه</p><p class="nbc-lead">آبپاش، اتصالات &amp; شیرآلاتِ آبیاری برای مزرعه، باغ و گلخانه؛ مستقیم از تولیدکننده.</p>'
        '<img class="nbc-img" src="{% static \'site-media/ab12.webp\' %}" alt="x"></section>')


def pg(kind='home', title='صفحهٔ اصلی'):
    """صفحهٔ ساختگی با همان دو فیلدی که page_meta می‌خواند."""
    return SimpleNamespace(kind=kind, title=title)


class PageMetaTests(SimpleTestCase):
    """گوگل و پیام‌رسان همان متن و عکسِ خودِ صفحه را می‌بینند."""

    def test_home_title_is_the_business_not_the_word_home(self):
        """صفحهٔ اصلی «نامِ سایت | …»؛ صفحه‌ای که صاحبش نام داده دست نمی‌خورد؛ بی‌متن ⇒ فقط نامِ سایت."""
        self.assertEqual(M.page_title(pg(), HOME), '{{ SITE_TITLE }} | اتصالاتِ آبیاری')
        self.assertEqual(M.page_title(pg('static', 'دربارهٔ ما'), HOME), 'دربارهٔ ما · {{ SITE_TITLE }}')
        self.assertEqual(M.page_title(pg('home', 'فروشِ ویژه'), HOME), 'فروشِ ویژه · {{ SITE_TITLE }}')
        self.assertEqual(M.page_title(pg(), '<h1>{{ x }}</h1>'), '{{ SITE_TITLE }}')

    def test_share_card_comes_from_the_page_itself(self):
        """توضیح از اولین متنِ به‌اندازه، عکس از اولین عکسِ سایت؛ کدِ قالب و نقلِ‌قول بیرون نمی‌زند."""
        out = M.page_meta(pg(), HOME)
        self.assertIn('content="آبپاش، اتصالات &amp; شیرآلاتِ آبیاری برای مزرعه، باغ و گلخانه؛ مستقیم از تولیدکننده."', out)
        self.assertIn("{% static 'site-media/ab12.webp' %}", out)
        self.assertNotIn('کوتاه', out)
        bad = M.page_meta(pg(), '<h1>تیتر "نقل"</h1><p>{{ secret }} متنی که کدِ قالب دارد و نباید توی توضیحِ گوگل بیاید چون معلوم نیست</p>')
        self.assertNotIn('secret', bad)
        self.assertIn('تیتر &quot;نقل&quot;', bad)
        self.assertIn('noindex', M.page_meta(pg('cart', 'سبد'), ''))

    def test_long_text_is_cut_at_a_word(self):
        """توضیحِ بلند سرِ جمله یا واژهٔ کامل بریده می‌شود و از سقف نمی‌گذرد."""
        t = M.cut('واژهٔ بلندِ آزمون ' * 30, M.DESC_MAX)
        self.assertLessEqual(len(t), M.DESC_MAX)
        self.assertTrue(t.endswith('…'))
        self.assertEqual(M.cut('جملهٔ اول تمام شد. ' + 'ب' * 40, 30), 'جملهٔ اول تمام شد.')

    def test_icon_is_a_self_contained_picture(self):
        """نشانِ زبانه حرفِ اولِ نام را دارد، گیومهٔ خام ندارد و رنگِ خراب آن را نمی‌شکند."""
        self.assertIn('>ا</text>', unquote(M.icon_href('اباوان', '#55b848')))
        self.assertNotIn('"', M.icon_href('"><script>', 'red'))

    def test_base_and_page_templates_render_together(self):
        """قالبِ پایه و صفحه با هم رندر می‌شوند و برچسب‌ها داخلِ head می‌نشینند."""
        from django.template.loaders.locmem import Loader  # noqa: F401 — فقط برای روشن‌بودنِ موتور
        base = BASE_TPL % {'title': 'اباوان', 'icon': M.icon_href('اباوان', '#55b848'), 'brand': '#55b848'}
        page = PAGE_TPL % {'title': M.page_title(pg(), HOME), 'meta': M.page_meta(pg(), HOME), 'css': 'home', 'body': HOME}
        eng = Engine(loaders=[('django.template.loaders.locmem.Loader', {'base.html': base, 'home.html': page, 'components/header.html': '', 'components/footer.html': ''})],
                     libraries={'static': 'django.templatetags.static'})
        out = eng.get_template('home.html').render(Context({'SITE_TITLE': 'اباوان', 'request': SimpleNamespace(scheme='https', get_host='shop.test')}))
        head = out.split('</head>')[0]
        self.assertIn('<title>اباوان | اتصالاتِ آبیاری</title>', head)
        self.assertIn('content="https://shop.test/', head)
        self.assertIn('rel="icon"', head)
