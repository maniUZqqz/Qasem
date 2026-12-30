# -*- coding: utf-8 -*-
"""فروشگاهی که سایت‌ساز تحویل می‌دهد، جدا از سایتِ ما: ساخته می‌شود، در پردازشِ جداگانه اجرا می‌شود و یک خریدار از آن خرید می‌کند.

چیزهایی که پیش از ۱۴۰۵/۱۰/۰۸ در خروجی خراب بود و این‌جا نگه داشته می‌شود: سفارشِ بیشتر از موجودی، کم نشدنِ موجودی، قیمتِ کهنه در سبد،
مبلغِ بی‌جداکننده، خطای ۵۰۰ با تعدادِ نامعتبر، صفحهٔ «پیدا نشد» ِ انگلیسی، نبودنِ راهِ امن برای گذاشتن روی اینترنت، و صفحهٔ سفارش در
مدیریت که نمی‌گفت مشتری چه کالایی خریده است.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

from django.test import TestCase, override_settings

from apps.code_generation import services
from apps.code_generation.generator import ProjectGenerator
from apps.projects.models import Project

#: داخلِ خودِ سایتِ خروجی اجرا می‌شود و نتیجهٔ هر گام را JSON چاپ می‌کند
BUY = r'''
import json, os, sys
sys.path.insert(0, os.getcwd()); os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings"
import django; django.setup()
from django.core.management import call_command
call_command("makemigrations", verbosity=0); call_command("migrate", verbosity=0)
from django.test import Client
from django.conf import settings
settings.ALLOWED_HOSTS = ["*"]
from apps.catalog.models import Category, Product
from apps.orders.models import Order, OrderItem
cat = Category.objects.create(name="راحتی", slug="rahati")
shoe = Product.objects.create(name="کفش", slug="shoe", price=1890000, stock=5, category=cat)
last = Product.objects.create(name="دمپایی", slug="last", price=640000, stock=1, category=cat)
ask = Product.objects.create(name="چکمه", slug="ask", price=0, price_inquiry=True, stock=3, category=cat)
out, c = {}, Client(raise_request_exception=False)
page = lambda p, who=None: (who or c).get(p).content.decode("utf-8")
out["home"] = page("/"); out["detail"] = page("/product/shoe/")
c.post("/cart/add/%d/" % shoe.pk, {"qty": "۵۰۰"}); out["cart"] = page("/cart/")
out["bad_qty"] = c.post("/cart/update/%d/" % shoe.pk, {"qty": "abc"}).status_code
c.post("/cart/add/%d/" % shoe.pk, {"qty": "2"})
out["away"] = c.post("/cart/add/%d/" % shoe.pk, {"qty": "1", "next": "https://evil.example/"}).headers.get("Location")
c.post("/cart/update/%d/" % shoe.pk, {"qty": "2"})
Product.objects.filter(pk=shoe.pk).update(price=2000000)                      # قیمت بعد از گذاشتن در سبد عوض شد
out["cart2"] = page("/cart/"); out["checkout"] = page("/cart/checkout/")
who = {"customer_name": "سارا", "phone": "12", "address": "تهران"}
out["bad_phone"] = c.post("/cart/checkout/", who).content.decode("utf-8")
r = c.post("/cart/checkout/", dict(who, phone="+98 912 ۱۲۳ 4567")); out["placed"] = [r.status_code, r.headers.get("Location")]
out["done"] = page("/cart/done/"); out["again"] = c.post("/cart/checkout/", dict(who, phone="09121234567")).headers.get("Location")
out["other_done"] = Client().get("/cart/done/").headers.get("Location")       # سفارشِ دیگری دیده نمی‌شود
o = Order.objects.get(); out["order"] = [o.phone, int(o.total), [(i.quantity, int(i.unit_price)) for i in OrderItem.objects.all()]]
out["stock"] = Product.objects.get(pk=shoe.pk).stock
a, b = Client(), Client()                                                    # آخرین دمپایی در دو سبد
for who_ in (a, b): who_.post("/cart/add/%d/" % last.pk, {"qty": 1})
a.post("/cart/checkout/", dict(who, phone="09121234567")); r = b.post("/cart/checkout/", dict(who, phone="09121234567"), follow=True)
out["last"] = [Product.objects.get(pk=last.pk).stock, Order.objects.count(), r.content.decode("utf-8")]
from apps.cart import views
from unittest import mock
d = Client(); Product.objects.filter(pk=last.pk).update(stock=1); d.post("/cart/add/%d/" % last.pk, {"qty": 1})
real = views.Order.objects.create                                            # همان لحظهٔ ثبت، نفرِ دیگری آخرین عدد را می‌خرد
def snatch(**k):
    Product.objects.filter(pk=last.pk).update(stock=0); return real(**k)
with mock.patch.object(type(views.Order.objects), "create", side_effect=snatch): r = d.post("/cart/checkout/", dict(who, phone="09121234567"), follow=True)
out["race"] = [Order.objects.count(), Product.objects.get(pk=last.pk).stock, r.content.decode("utf-8")]
e = Client(); e.post("/cart/add/%d/" % ask.pk, {"qty": 1}); out["ask"] = page("/cart/", e); e.post("/cart/checkout/", dict(who, phone="02188776655")); out["ask_done"] = page("/cart/done/", e)
from django.core import mail                                                 # خبرِ سفارش به صاحبِ فروشگاه
settings.EMAIL_BACKEND, settings.SITE_EMAIL, settings.EMAIL_HOST = "django.core.mail.backends.locmem.EmailBackend", "owner@shop.ir", "mail.shop.ir"
f = Client(); f.post("/cart/add/%d/" % shoe.pk, {"qty": 1}); f.post("/cart/checkout/", dict(who, phone="09121234567"))
out["mail"] = [mail.outbox[0].to, mail.outbox[0].subject, mail.outbox[0].body]
settings.EMAIL_BACKEND = "no.such.Backend"; f.post("/cart/add/%d/" % shoe.pk, {"qty": 1})
out["mail_down"] = f.post("/cart/checkout/", dict(who, phone="09121234567")).headers.get("Location")
from django.contrib.auth.models import User
boss = Client(); boss.force_login(User.objects.create_superuser("boss", "", "x"))
out["orders"] = page("/admin/orders/order/", boss); out["one"] = page("/admin/orders/order/%d/change/" % o.pk, boss)
out["items"] = page("/admin/orders/orderitem/", boss); out["products"] = page("/admin/catalog/product/", boss)
print("RESULT " + json.dumps(out, ensure_ascii=False))
'''

#: با تنظیماتِ واقعیِ اینترنت (DEBUG خاموش) و بی‌وب‌سرور
LIVE = r'''
import json, os, sys
sys.path.insert(0, os.getcwd()); os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings"
import django; django.setup()
from django.core.management import call_command
call_command("collectstatic", interactive=False, verbosity=0)
from django.conf import settings
from django.test import Client
c = Client(HTTP_HOST="shop.ir", raise_request_exception=False)
r = c.get("/no-such/"); s = c.get("/static/css/base.css")
print("RESULT " + json.dumps({"debug": settings.DEBUG, "hosts": settings.ALLOWED_HOSTS, "csrf": settings.CSRF_TRUSTED_ORIGINS, "secure": settings.SESSION_COOKIE_SECURE,
      "nf": [r.status_code, r.content.decode("utf-8")], "static": s.status_code, "font": c.get("/static/fonts/vazirmatn-arabic-wght-normal.woff2").status_code, "admin_css": c.get("/static/admin/css/base.css").status_code,
      "stranger": Client(HTTP_HOST="other.ir", raise_request_exception=False).get("/").status_code, "home": c.get("/").content.decode("utf-8")}, ensure_ascii=False))
'''


class ShopOutputTests(TestCase):
    """خریدِ کامل در پروژهٔ خروجی و اجرای آن با تنظیماتِ اینترنت."""
    databases = {"default", "studio"}

    def setUp(self):
        """یک فروشگاهِ آماده در پوشهٔ موقت می‌سازد."""
        self.tmp = tempfile.mkdtemp(prefix='nm-shop-out-')
        self.addCleanup(shutil.rmtree, self.tmp, True)
        s = override_settings(WORKSPACES_ROOT=Path(self.tmp))
        s.enable()
        self.addCleanup(s.disable)
        self.p = Project.objects.create(name='کفش سارا', slug='shop-out', brand_color='#0f766e')
        services.scaffold_shop(self.p)
        ProjectGenerator(self.p).run()
        self.root = str(self.p.path)

    def run_there(self, code, **env):
        """کد را با پایتونِ همین محیط ولی در پوشه و تنظیماتِ سایتِ خروجی اجرا می‌کند. خروجی: (دیکشنریِ نتیجه، متنِ کامل)."""
        base = {k: v for k, v in os.environ.items() if not k.startswith(('DJANGO_', 'SITE_', 'SECRET_', 'PYTHONPATH'))}
        r = subprocess.run([sys.executable, '-X', 'utf8', '-c', code], cwd=self.root, env=dict(base, PYTHONDONTWRITEBYTECODE='1', **env),
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=180)
        text = r.stdout.decode('utf-8', 'replace')
        found = [x for x in text.splitlines() if x.startswith('RESULT ')]
        return (json.loads(found[-1][7:]) if found else None), text

    def test_a_customer_buys_and_the_stock_is_respected(self):
        """آزمون: تعداد بیشتر از موجودی نمی‌شود، قیمتِ روز حساب می‌شود، موجودی کم می‌شود و آخرین عدد دو بار فروخته نمی‌شود."""
        d, text = self.run_there(BUY)
        self.assertIsNotNone(d, text[-3000:])
        self.assertIn('۱٬۸۹۰٬۰۰۰', d['home'])
        self.assertIn('موجود — ۵ عدد', d['detail'])
        self.assertIn('فقط ۵ عدد موجود است', d['cart'])
        self.assertIn('value="5"', d['cart'])
        self.assertIn('۹٬۴۵۰٬۰۰۰', d['cart'])
        self.assertEqual(d['bad_qty'], 302)
        self.assertEqual(d['away'], '/cart/')
        self.assertIn('۴٬۰۰۰٬۰۰۰', d['cart2'])
        self.assertIn('× ۲', d['checkout'])
        self.assertIn('شمارهٔ تماس را کامل بنویسید', d['bad_phone'])
        self.assertEqual(d['placed'], [302, '/cart/done/'])
        self.assertIn('شمارهٔ سفارش: <b>۱</b>', d['done'])
        self.assertIn('۴٬۰۰۰٬۰۰۰', d['done'])
        self.assertEqual((d['again'], d['other_done']), ('/cart/', '/cart/'))
        self.assertEqual(d['order'], ['09121234567', 4000000, [[2, 2000000]]])
        self.assertEqual(d['stock'], 3)
        self.assertEqual(d['last'][:2], [0, 2])
        self.assertIn('«دمپایی» تمام شده و از سبد برداشته شد', d['last'][2])
        self.assertEqual(d['race'][0], 2, 'no order for a thing somebody else just bought')
        self.assertIn('سفارش ثبت نشد', d['race'][2])
        self.assertIn('استعلام قیمت', d['ask'])
        self.assertNotIn('مبلغ:', d['ask_done'])
        # صاحبِ فروشگاه: خبر می‌گیرد و در مدیریت می‌بیند چه کسی چه خریده، چند عدد، چند تومان و کی (شمسی)
        to, subject, body = d['mail']
        self.assertEqual(to, ['owner@shop.ir'])
        self.assertIn('سفارشِ تازه', subject)
        for part in ('سارا', '09121234567', 'تهران', 'کفش × ۱', '۲٬۰۰۰٬۰۰۰ تومان', '/admin/orders/order/'):
            self.assertIn(part, body)
        self.assertEqual(d['mail_down'], '/cart/done/', 'the order is kept when the mail cannot be sent')
        self.assertRegex(d['orders'], '۱۴[۰-۹]{2}/[۰-۹]{2}/[۰-۹]{2}، [۰-۹]{2}:[۰-۹]{2}')
        for part in ('۴٬۰۰۰٬۰۰۰', '09121234567', 'سارا'):
            self.assertIn(part, d['orders'])
        self.assertIn('قلم‌های سفارش', d['one'])
        self.assertIn('>کفش</option>', d['one'])
        self.assertIn('قلمِ سفارش #1', d['one'])
        self.assertIn('کفش سارا</a>', d['orders'], 'the header says the name of the shop, not «Django»')
        self.assertIn('کفش', d['items'])
        self.assertIn('۶۴۰٬۰۰۰', d['products'])

    def test_it_runs_on_the_internet_with_its_own_env_file(self):
        """آزمون: با فایلِ .env ِ راهنما، DEBUG خاموش، صفحهٔ خطای فارسی، عکس و استایل بی‌وب‌سرور؛ و بی کلیدِ محرمانه بالا نمی‌آید."""
        with open(os.path.join(self.root, '.env'), 'w', encoding='utf-8') as fh:
            fh.write('# نمونه\nDJANGO_SECRET_KEY="k-%s"\nDJANGO_DEBUG=False\nDJANGO_ALLOWED_HOSTS=shop.ir, www.shop.ir\nDJANGO_HTTPS=True\n'
                     'DJANGO_SERVE_FILES=True\nSITE_PHONE=02112345678\n' % ('x' * 50))
        _, text = self.run_there('import os,sys; sys.path.insert(0, os.getcwd()); os.environ["DJANGO_SETTINGS_MODULE"]="config.settings"\nimport django; django.setup()\n'
                                 'from django.core.management import call_command; call_command("makemigrations", verbosity=0); call_command("migrate", verbosity=0)')
        d, text = self.run_there(LIVE)
        self.assertIsNotNone(d, text[-3000:])
        self.assertEqual((d['debug'], d['hosts'], d['secure']), (False, ['shop.ir', 'www.shop.ir'], True))
        self.assertEqual(d['csrf'], ['https://shop.ir', 'https://www.shop.ir'])
        self.assertEqual(d['nf'][0], 404)
        self.assertIn('این صفحه پیدا نشد', d['nf'][1])
        self.assertEqual((d['static'], d['font'], d['admin_css'], d['stranger']), (200, 200, 200, 400))
        self.assertIn('tel:02112345678', d['home'])
        self.assertNotIn('cdn.jsdelivr.net', d['home'])
        with open(os.path.join(self.root, '.env'), 'w', encoding='utf-8') as fh:
            fh.write('DJANGO_DEBUG=False\nDJANGO_SECRET_KEY=change-me\n')
        d, text = self.run_there(LIVE)
        self.assertIsNone(d)
        self.assertIn('DJANGO_SECRET_KEY is not set', text)
        names = zipfile.ZipFile(services.export_zip(self.p)).namelist()
        self.assertNotIn('shop-out/.env', names)
        self.assertIn('shop-out/.env.example', names)
