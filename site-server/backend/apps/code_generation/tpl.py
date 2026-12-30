# -*- coding: utf-8 -*-
"""متن‌های ثابتِ پروژهٔ تولیدشده: قالب‌ها، CSS، اپِ سبد، README.

جدا از generator.py تا منطقِ موتور و متنِ خروجی قاطی نشوند.
"""
# ── نقشهٔ فایل (خودکار؛ با تغییرِ ساختار به‌روز کنید) ──
# توسط: ai_engine.services، code_generation.generator

MANAGE_TPL = '''#!/usr/bin/env python
"""%(name)s — خروجیِ سایت‌سازِ NMarketing."""
import os
import sys

if __name__ == '__main__':
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
    from django.core.management import execute_from_command_line
    execute_from_command_line(sys.argv)
'''

APP_CONFIG_TPL = '''from django.apps import AppConfig


class %(cls)sConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = '%(pkg)s'
    label = '%(name)s'
    verbose_name = '%(fa)s'
'''

WSGI_TPL = '''import os
from django.core.wsgi import get_wsgi_application

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
application = get_wsgi_application()
'''

CONTEXT_TPL = '''# -*- coding: utf-8 -*-
"""متغیرهای مشترکِ قالب‌ها — ساختهٔ استودیو."""
from django.conf import settings

MENU = [%(menu)s]


def site(request):
    return {
        'SITE_TITLE': getattr(settings, 'SITE_TITLE', ''),
        'MENU': MENU,
        'CURRENT_PATH': request.path,
        'SITE_PHONE': getattr(settings, 'SITE_PHONE', ''),
        'SITE_EMAIL': getattr(settings, 'SITE_EMAIL', ''),
    }
'''



NUMBERS_PY = '''# -*- coding: utf-8 -*-
"""عدد برای خواننده: جداکنندهٔ هزارگان و، در سایتِ فارسی، رقمِ فارسی — ساختهٔ استودیو."""
from django.conf import settings
from django.utils import timezone

_FA = str.maketrans('0123456789,', '۰۱۲۳۴۵۶۷۸۹٬')
_EN = str.maketrans('۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩', '01234567890123456789')


def show(value):
    """۱۸۹۰۰۰۰ ⇐ «۱٬۸۹۰٬۰۰۰»؛ چیزی که عدد نیست همان‌طور برمی‌گردد."""
    try:
        text = '{:,.0f}'.format(float(value))
    except (TypeError, ValueError):
        return str(value)
    return text.translate(_FA) if settings.LANGUAGE_CODE.lower().startswith('fa') else text


def when(value):
    """زمان به وقتِ سایت؛ در سایتِ فارسی تاریخِ شمسی: «۱۴۰۵/۱۰/۰۸، ۱۲:۳۵»."""
    if not value:
        return ''
    t = timezone.localtime(value) if timezone.is_aware(value) else value
    if not settings.LANGUAGE_CODE.lower().startswith('fa'):
        return t.strftime('%Y-%m-%d %H:%M')
    y, m, d = _jalali(t.year, t.month, t.day)
    return ('%04d/%02d/%02d، %02d:%02d' % (y, m, d, t.hour, t.minute)).translate(_FA)


def _jalali(gy, gm, gd):
    """تاریخِ میلادی ⇐ شمسی (روشِ شناخته‌شدهٔ ۳۳ساله؛ برای سال‌های ۱۳۰۰ تا ۱۵۰۰ درست است)."""
    y2 = gy + 1 if gm > 2 else gy
    days = 355666 + 365 * gy + (y2 + 3) // 4 - (y2 + 99) // 100 + (y2 + 399) // 400 + gd + \
        (0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334)[gm - 1]
    jy = -1595 + 33 * (days // 12053)
    days %= 12053
    jy += 4 * (days // 1461)
    days %= 1461
    if days > 365:
        jy += (days - 1) // 365
        days = (days - 1) % 365
    if days < 186:
        return jy, 1 + days // 31, 1 + days % 31
    return jy, 7 + (days - 186) // 30, 1 + (days - 186) % 30


def digits(text):
    """رقمِ فارسی و عربیِ نوشتهٔ کاربر را انگلیسی می‌کند (برای شمارهٔ تلفن و تعداد)."""
    return str(text).translate(_EN)


def number(value, default=0):
    """تعداد از ورودیِ کاربر؛ متنِ نامعتبر ⇐ default (نه خطا)."""
    try:
        return int(digits(value).strip())
    except (TypeError, ValueError):
        return default
'''

PRODUCT_EXTRAS = '''

def _fmt_price(v):
    from config.numbers import show
    return show(v)


def _product_price_is_inquiry(self):
    """آیا قیمتِ این محصول «استعلام» است؟ (برای قالب و کلاسِ CSS)

    قیمتِ مثبت هرگز استعلام نیست. قیمتِ صفر/خالی: اگر مدلِ محصول ستونِ `price_inquiry` دارد همان پرچم تعیین می‌کند (نشانهٔ «قیمت منتشر نشده»؛
    پرچمِ خاموش = محصولِ واقعاً رایگان)؛ سایتِ تولیدشدهٔ قدیمی که این ستون را ندارد نمی‌تواند فرق بگذارد و مثلِ پیش «استعلام قیمت» می‌نویسد."""
    if self.price:
        return False
    flag = getattr(self, 'price_inquiry', None)
    return True if flag is None else bool(flag)


def _product_price_display(self):
    """قیمت با جداکنندهٔ هزارگان — برای قالب؛ قیمتِ صفر/خالیِ استعلامی «استعلام قیمت» است، نه «۰»؛ قیمتِ صفرِ غیرِاستعلامی (واقعاً رایگان) «رایگان»
    (و قالب «تومان» را کنارِ هیچ‌کدام نمی‌نویسد)."""
    if not self.price:
        return 'استعلام قیمت' if self.price_is_inquiry else 'رایگان'
    return _fmt_price(self.price)


def _product_absolute_url(self):
    from django.urls import reverse
    return reverse('product_detail', kwargs={'slug': self.slug})


Product.price_is_inquiry = property(_product_price_is_inquiry)
Product.price_display = property(_product_price_display)
Product.stock_display = property(lambda self: _fmt_price(self.stock))
Product.get_absolute_url = _product_absolute_url
'''

# ── اپِ سبدِ خرید ─────────────────────────────────────────────────
CART_PY = '''# -*- coding: utf-8 -*-
"""سبدِ خرید روی session — بی‌نیاز به ورود. ساختهٔ استودیو.

در session فقط «کالا و تعداد» می‌ماند: قیمت همیشه از خودِ کالا خوانده می‌شود (قیمتِ کهنه به سفارش نمی‌رسد)
و تعداد هیچ‌وقت از موجودی بیشتر نمی‌شود.
"""
from decimal import Decimal

from apps.catalog.models import Product
from config.numbers import number, show

KEY = 'cart'


def limit(product):
    """بیشترین تعدادی که می‌شود خرید: موجودیِ کالا؛ مدلی که ستونِ «stock» ندارد سقف ندارد (None)."""
    stock = getattr(product, 'stock', None)
    return None if stock is None else max(0, int(stock))


class Cart:
    def __init__(self, request):
        self.session = request.session
        self.data = self.session.get(KEY) or {}

    def _save(self):
        self.session[KEY] = self.data
        self.session.modified = True

    def add(self, product, qty=1):
        """به تعدادِ قبلی اضافه می‌کند. خروجی: تعدادی که حالا در سبد است (شاید به‌خاطرِ موجودی کمتر از خواسته)."""
        have = (self.data.get(str(product.pk)) or {}).get('qty', 0)
        return self.set(product, have + max(1, number(qty, 1)))

    def set(self, product, qty):
        """تعداد را می‌گذارد؛ صفر یعنی حذف، بیشتر از موجودی یعنی همان موجودی. خروجی: تعدادِ ماندگار."""
        if not hasattr(product, 'pk'):
            product = Product.objects.filter(pk=product).first()
            if product is None:
                return 0
        qty, top = number(qty), limit(product)
        qty = max(0, qty if top is None else min(qty, top))
        if qty:
            self.data[str(product.pk)] = {'qty': qty}
        else:
            self.data.pop(str(product.pk), None)
        self._save()
        return qty

    def remove(self, product_id):
        self.data.pop(str(product_id), None)
        self._save()

    def clear(self):
        self.data = {}
        self._save()

    def _products(self):
        found = Product.objects.filter(pk__in=[int(k) for k in self.data])
        return {p.pk: p for p in found if getattr(p, 'is_active', True)}

    def fix(self):
        """سبد را با انبارِ همین لحظه یکی می‌کند. خروجی: جمله‌هایی برای خریدار (کالای حذف‌شده یا کم‌شده)."""
        products, said = self._products(), []
        for pid, row in list(self.data.items()):
            product, want = products.get(int(pid)), row['qty']
            if product is None:
                self.remove(pid)
                said.append('یکی از کالاهای سبد دیگر فروخته نمی‌شود و برداشته شد.')
                continue
            got = self.set(product, want)
            if got == 0:
                said.append('«%s» تمام شده و از سبد برداشته شد.' % product.name)
            elif got < want:
                said.append('از «%s» فقط %s عدد مانده؛ تعداد اصلاح شد.' % (product.name, show(got)))
        return said

    def __iter__(self):
        products = self._products()
        for pid, row in self.data.items():
            p = products.get(int(pid))
            if not p:
                continue
            price = Decimal(p.price or 0)
            total = price * row['qty']
            yield {'product': p, 'qty': row['qty'], 'qty_display': show(row['qty']), 'max': limit(p), 'price': price,
                   'total': total, 'total_display': show(total) if price else p.price_display}

    def __len__(self):
        return sum(r['qty'] for r in self.data.values())

    @property
    def total(self):
        return sum((r['total'] for r in self), Decimal('0'))

    @property
    def total_display(self):
        return show(self.total)

    @property
    def count_display(self):
        return show(len(self))
'''

CART_CP = '''# -*- coding: utf-8 -*-
from .cart import Cart


def cart(request):
    return {'cart': Cart(request)}
'''

CART_FORMS = '''# -*- coding: utf-8 -*-
import re

from django import forms

from config.numbers import digits


class CheckoutForm(forms.Form):
    customer_name = forms.CharField(label='نام و نام خانوادگی', max_length=120,
                                    widget=forms.TextInput(attrs={'autocomplete': 'name'}))
    phone = forms.CharField(label='شمارهٔ تماس', max_length=20,
                            widget=forms.TextInput(attrs={'inputmode': 'tel', 'autocomplete': 'tel', 'dir': 'ltr'}))
    address = forms.CharField(label='نشانی', widget=forms.Textarea(attrs={'rows': 3, 'autocomplete': 'street-address'}))

    def clean_phone(self):
        """شماره با رقمِ فارسی، فاصله یا ‎+98 هم پذیرفته و یک‌دست («09…») ذخیره می‌شود؛ شمارهٔ ناقص نه، چون راهِ دیگری برای
        رسیدن به خریدار نیست."""
        raw = re.sub(r'[\\s()\\u200c-]', '', digits(self.cleaned_data['phone']))
        found = re.fullmatch(r'(?:\\+98|0098|98|0)?([1-9]\\d{9})', raw)
        if found:
            return '0' + found.group(1)
        if re.fullmatch(r'\\+[1-9]\\d{7,14}', raw):          # خارج از ایران
            return raw
        raise forms.ValidationError('شمارهٔ تماس را کامل بنویسید؛ مثلِ ۰۹۱۲۱۲۳۴۵۶۷.')
'''

CART_VIEWS = '''# -*- coding: utf-8 -*-
"""سبدِ خرید و تسویه‌حساب — ساختهٔ استودیو."""
import logging

from django.conf import settings
from django.contrib import messages
from django.core.mail import send_mail
from django.db import transaction
from django.db.models import F
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from apps.catalog.models import Product
from apps.orders.models import Order, OrderItem
from config.numbers import number, show

from .cart import Cart, limit
from .forms import CheckoutForm


class SoldOut(Exception):
    """کالا میانِ دیدنِ سبد و ثبتِ سفارش تمام شد؛ سفارش ثبت نمی‌شود."""


def _back(request):
    """نشانیِ برگشت: فقط صفحه‌ای از همین سایت."""
    to = request.POST.get('next') or ''
    ok = url_has_allowed_host_and_scheme(to, allowed_hosts={request.get_host()}, require_https=request.is_secure())
    return to if ok else 'cart_detail'


def detail(request):
    for line in Cart(request).fix():
        messages.warning(request, line)
    return render(request, 'pages/cart.html', {'page_title': 'سبد خرید'})


@require_POST
def add(request, pk):
    product = get_object_or_404(Product, pk=pk, is_active=True)
    cart = Cart(request)
    before, want = len(cart), max(1, number(request.POST.get('qty') or 1, 1))
    cart.add(product, want)
    if len(cart) - before >= want:
        messages.success(request, '«%s» به سبد اضافه شد.' % product.name)
    elif limit(product):
        messages.warning(request, 'از «%s» فقط %s عدد موجود است؛ همان در سبد گذاشته شد.' % (product.name, show(limit(product))))
    else:
        messages.warning(request, '«%s» تمام شده است.' % product.name)
    return redirect(_back(request))


@require_POST
def update(request, pk):
    want, product = number(request.POST.get('qty') or 0), Product.objects.filter(pk=pk).first()
    got = Cart(request).set(product, want) if product else 0
    if product and 0 < got < want:
        messages.warning(request, 'از «%s» فقط %s عدد موجود است.' % (product.name, show(got)))
    return redirect('cart_detail')


@require_POST
def remove(request, pk):
    Cart(request).remove(pk)
    return redirect('cart_detail')


def _place(cart, data):
    """سفارش را ثبت و موجودی را کم می‌کند، همه با هم یا هیچ‌کدام. کم کردن مشروط است (stock ≥ تعداد)، پس دو خریدارِ
    هم‌زمان نمی‌توانند آخرین عدد را با هم بخرند."""
    with transaction.atomic():
        rows = list(cart)
        order = Order.objects.create(customer_name=data['customer_name'], phone=data['phone'], address=data['address'],
                                     total=sum(r['total'] for r in rows))
        for row in rows:
            product, qty = row['product'], row['qty']
            if limit(product) is not None and not Product.objects.filter(pk=product.pk, stock__gte=qty).update(stock=F('stock') - qty):
                raise SoldOut(product.name)
            OrderItem.objects.create(order=order, product=product, quantity=qty, unit_price=row['price'])
    return order


def _tell_owner(order, link):
    """خبرِ سفارشِ تازه به ایمیلِ فروشگاه، اگر SITE_EMAIL و EMAIL_HOST در .env پر باشند. نرسیدنِ ایمیل سفارش را خراب نمی‌کند."""
    if not (settings.SITE_EMAIL and settings.EMAIL_HOST):
        return
    lines = ['%s × %s' % (i.product.name, show(i.quantity)) for i in order.items.select_related('product')]
    text = '\\n'.join(['خریدار: ' + order.customer_name, 'تلفن: ' + order.phone, 'نشانی: ' + (order.address or '-'), ''] + lines
                     + ['', 'جمعِ کل: %s تومان' % show(order.total), link])
    try:
        send_mail('سفارشِ تازهٔ شمارهٔ %s' % order.pk, text, None, [settings.SITE_EMAIL])
    except Exception:
        logging.getLogger(__name__).exception('order mail failed')


def checkout(request):
    cart = Cart(request)
    changed = cart.fix()
    if len(cart) == 0:
        messages.info(request, ' '.join(changed) or 'سبدِ خرید خالی است.')
        return redirect('cart_detail')
    if changed:
        for line in changed:
            messages.warning(request, line)
        return redirect('cart_detail')
    form = CheckoutForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        try:
            order = _place(cart, form.cleaned_data)
        except SoldOut as gone:
            messages.warning(request, 'موجودیِ «%s» همین حالا عوض شد؛ سفارش ثبت نشد. لطفاً سبد را دوباره ببینید.' % gone)
            return redirect('cart_detail')
        cart.clear()
        request.session['last_order'] = order.pk
        _tell_owner(order, request.build_absolute_uri('/admin/orders/order/%s/change/' % order.pk))
        return redirect('order_done')          # تازه کردنِ صفحه سفارشِ دوم نمی‌سازد
    return render(request, 'pages/checkout.html', {'form': form, 'page_title': 'تسویه‌حساب'})


def done(request):
    """صفحهٔ «سفارش ثبت شد»؛ فقط برای خودِ خریدار (از روی session)."""
    order = Order.objects.filter(pk=request.session.get('last_order')).first()
    if order is None:
        return redirect('cart_detail')
    return render(request, 'pages/order_done.html', {'order': order, 'order_no': show(order.pk).replace('٬', '').replace(',', ''),
                                                     'order_total': show(order.total) if order.total else '',
                                                     'page_title': 'سفارش ثبت شد'})
'''

CART_URLS = '''# -*- coding: utf-8 -*-
from django.urls import path

from . import views

urlpatterns = [
    path('', views.detail, name='cart_detail'),
    path('add/<int:pk>/', views.add, name='cart_add'),
    path('update/<int:pk>/', views.update, name='cart_update'),
    path('remove/<int:pk>/', views.remove, name='cart_remove'),
    path('checkout/', views.checkout, name='checkout'),
    path('done/', views.done, name='order_done'),
]
'''

# ── قالب‌ها ───────────────────────────────────────────────────────
BASE_TPL = '''<!doctype html>
<html lang="fa" dir="rtl">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{%% block title %%}%(title)s{%% endblock %%}</title>
  {%% block meta %%}{%% endblock %%}
  <meta name="theme-color" content="%(brand)s">
  <link rel="icon" href="%(icon)s">
  {%% load static %%}
  <link rel="stylesheet" href="{%% static 'css/fonts.css' %%}">
  <link rel="stylesheet" href="{%% static 'css/base.css' %%}">
  {%% block extra_css %%}{%% endblock %%}
</head>
<body>
  {%% include "components/header.html" %%}

  {%% if messages %%}
  <div class="wrap flashes">
    {%% for m in messages %%}<div class="flash {{ m.tags }}">{{ m }}</div>{%% endfor %%}
  </div>
  {%% endif %%}

  <main id="page-body">
    {%% block content %%}{%% endblock %%}
  </main>

  {%% include "components/footer.html" %%}
  {%% block extra_js %%}{%% endblock %%}
</body>
</html>
'''

PAGE_TPL = '''{%% extends "base.html" %%}
{%% load static %%}

{%% block title %%}%(title)s{%% endblock %%}

{%% block meta %%}
%(meta)s
{%% endblock %%}

{%% block extra_css %%}
<link rel="stylesheet" href="{%% static 'css/pages/%(css)s.css' %%}">
{%% endblock %%}

{%% block content %%}
%(body)s
{%% endblock %%}
'''

PRODUCT_CARD_TPL = '''{# کارتِ محصول — مشترک بین صفحه‌ها #}
<article class="card product">
  <a class="thumb" href="{{ p.get_absolute_url }}">
    {% if p.image %}<img src="{{ p.image.url }}" alt="{{ p.name }}" loading="lazy">
    {% else %}<span class="ph">{{ p.name|slice:":1" }}</span>{% endif %}
  </a>
  <div class="body">
    {% if p.category %}<span class="cat">{{ p.category.name }}</span>{% endif %}
    <h3><a href="{{ p.get_absolute_url }}">{{ p.name }}</a></h3>
    <div class="row">
      <span class="price{% if p.price_is_inquiry %} inquiry{% endif %}">{{ p.price_display }}{% if p.price %} <small>تومان</small>{% endif %}</span>
      <form method="post" action="{% url 'cart_add' p.pk %}">{% csrf_token %}
        <input type="hidden" name="next" value="{{ request.path }}">
        <button class="btn sm" {% if p.stock <= 0 %}disabled{% endif %}>{% if p.stock > 0 %}افزودن{% else %}ناموجود{% endif %}</button>
      </form>
    </div>
  </div>
</article>
'''

DEFAULT_BODY = '''<section class="section">
  <h1>%(title)s</h1>
  <p>این بخش را می‌توانی از استودیو ویرایش کنی.</p>
</section>'''

DEFAULT_BODIES = {
    'home': '''<section class="hero">
  <div class="wrap">
    <span class="eyebrow">تازه‌ها</span>
    <h1>به {{ SITE_TITLE }} خوش آمدید</h1>
    <p>محصولاتِ منتخب با قیمتِ منصفانه و ارسالِ سریع.</p>
    <a class="btn lg" href="/products/">دیدنِ محصولات</a>
  </div>
</section>

{% if categories %}
<section class="section">
  <div class="cats">
    {% for c in categories %}<a class="cat-chip" href="/products/?cat={{ c.slug }}">{{ c.name }}</a>{% endfor %}
  </div>
</section>
{% endif %}

<section class="section">
  <div class="section-h"><h2>محصولاتِ تازه</h2><a href="/products/">همه ←</a></div>
  <div class="grid">
    {% for p in products %}{% include "components/product_card.html" %}
    {% empty %}<p class="muted">{% if user.is_staff %}هنوز محصولی ثبت نشده؛ از <a href="/admin/">پنلِ مدیریت</a> اضافه کنید.{% else %}به‌زودی محصولاتِ تازه این‌جا می‌آید.{% endif %}</p>{% endfor %}
  </div>
</section>''',

    'product_list': '''<section class="section">
  <div class="section-h">
    <h1>محصولات</h1>
    <form class="search" method="get">
      <input name="q" value="{{ q }}" placeholder="جست‌وجو…">
      {% if cat %}<input type="hidden" name="cat" value="{{ cat }}">{% endif %}
      <button class="btn sm">جست‌وجو</button>
    </form>
  </div>
  {% if categories %}
  <div class="cats">
    <a class="cat-chip {% if not cat %}on{% endif %}" href="/products/">همه</a>
    {% for c in categories %}<a class="cat-chip {% if cat == c.slug %}on{% endif %}" href="/products/?cat={{ c.slug }}">{{ c.name }}</a>{% endfor %}
  </div>
  {% endif %}
  <div class="grid">
    {% for p in products %}{% include "components/product_card.html" %}
    {% empty %}<p class="muted">محصولی پیدا نشد.</p>{% endfor %}
  </div>
</section>''',

    'product_detail': '''<section class="section product-detail">
  <nav class="crumbs"><a href="/">خانه</a> › <a href="/products/">محصولات</a>{% if product.category %} › <a href="/products/?cat={{ product.category.slug }}">{{ product.category.name }}</a>{% endif %}</nav>
  <div class="pd">
    <div class="pd-media">
      {% if product.image %}<img src="{{ product.image.url }}" alt="{{ product.name }}">
      {% else %}<span class="ph">{{ product.name|slice:":1" }}</span>{% endif %}
    </div>
    <div class="pd-info">
      <h1>{{ product.name }}</h1>
      <div class="price big{% if product.price_is_inquiry %} inquiry{% endif %}">{{ product.price_display }}{% if product.price %} <small>تومان</small>{% endif %}</div>
      <p class="stock {% if product.stock > 0 %}ok{% else %}no{% endif %}">
        {% if product.stock > 0 %}موجود — {{ product.stock_display }} عدد{% else %}ناموجود{% endif %}</p>
      <form method="post" action="{% url 'cart_add' product.pk %}" class="add-form">{% csrf_token %}
        <input type="number" name="qty" value="1" min="1" max="{{ product.stock|default:1 }}" aria-label="تعداد">
        <button class="btn lg" {% if product.stock <= 0 %}disabled{% endif %}>افزودن به سبد</button>
      </form>
      <div class="desc">{{ product.description|linebreaks }}</div>
    </div>
  </div>
  {% if related %}
  <h2 style="margin-top:36px">محصولاتِ مرتبط</h2>
  <div class="grid">{% for p in related %}{% include "components/product_card.html" %}{% endfor %}</div>
  {% endif %}
</section>''',

    'cart': '''<section class="section">
  <h1>سبد خرید</h1>
  {% if cart|length %}
  <div class="cart-table">
    <table>
      <thead><tr><th>محصول</th><th>قیمت</th><th>تعداد</th><th>جمع</th><th></th></tr></thead>
      <tbody>
      {% for row in cart %}
      <tr>
        <td><a href="{{ row.product.get_absolute_url }}">{{ row.product.name }}</a></td>
        <td>{{ row.product.price_display }}</td>
        <td>
          <form method="post" action="{% url 'cart_update' row.product.pk %}" class="qty">{% csrf_token %}
            <input type="number" name="qty" value="{{ row.qty }}" min="0"{% if row.max is not None %} max="{{ row.max }}"{% endif %} aria-label="تعدادِ {{ row.product.name }}">
            <button class="btn sm ghost">به‌روز</button>
          </form>
        </td>
        <td class="price">{{ row.total_display }}</td>
        <td><form method="post" action="{% url 'cart_remove' row.product.pk %}">{% csrf_token %}<button class="link danger">حذف</button></form></td>
      </tr>
      {% endfor %}
      </tbody>
    </table>
  </div>
  <div class="cart-foot">
    <div class="total">جمعِ کل: <b>{{ cart.total_display }}</b> تومان</div>
    <a class="btn lg" href="{% url 'checkout' %}">ادامه و تسویه‌حساب</a>
  </div>
  {% else %}
  <div class="empty">سبدِ خرید خالی است. <a href="/products/">دیدنِ محصولات</a></div>
  {% endif %}
</section>''',

    'checkout': '''<section class="section">
  <h1>تسویه‌حساب</h1>
  <div class="checkout">
    <form method="post" class="co-form">{% csrf_token %}
      {{ form.non_field_errors }}
      {% for f in form %}
        <label>{{ f.label }}</label>{{ f }}{% if f.errors %}<div class="err">{{ f.errors.0 }}</div>{% endif %}
      {% endfor %}
      <button class="btn lg">ثبتِ سفارش</button>
    </form>
    <aside class="co-sum">
      <h3>خلاصهٔ سفارش</h3>
      {% for row in cart %}
        <div class="line"><span>{{ row.product.name }} × {{ row.qty_display }}</span><span>{{ row.total_display }}</span></div>
      {% endfor %}
      <div class="line total"><span>جمعِ کل</span><span>{{ cart.total_display }} تومان</span></div>
    </aside>
  </div>
</section>''',
}

ORDER_DONE_TPL = '''{% extends "base.html" %}
{% block title %}سفارش ثبت شد · {{ SITE_TITLE }}{% endblock %}
{% block content %}
<section class="section done">
  <div class="done-box">
    <div class="tick">✓</div>
    <h1>سفارشِ شما ثبت شد</h1>
    <p>شمارهٔ سفارش: <b>{{ order_no }}</b>{% if order_total %} · مبلغ: <b>{{ order_total }}</b> تومان{% endif %}</p>
    <p class="muted">به‌زودی برای هماهنگی با شمارهٔ <span dir="ltr">{{ order.phone }}</span> تماس می‌گیریم.</p>
    <a class="btn" href="/">بازگشت به خانه</a>
  </div>
</section>
{% endblock %}
'''

NOT_FOUND_TPL = '''{% extends "base.html" %}
{% block title %}پیدا نشد · {{ SITE_TITLE }}{% endblock %}
{% block content %}
<section class="section done">
  <div class="done-box">
    <h1>این صفحه پیدا نشد</h1>
    <p class="muted">شاید نشانی عوض شده یا کالا دیگر فروخته نمی‌شود.</p>
    <a class="btn" href="/">صفحهٔ اصلی</a>
  </div>
</section>
{% endblock %}
'''

#: بی base.html: هنگامِ خطای برنامه نباید به هیچ متغیر یا پایگاهی تکیه کند
SERVER_ERROR_TPL = '''<!doctype html>
<html lang="fa" dir="rtl">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>مشکلی پیش آمد</title>
  <style>body{margin:0;min-height:100vh;display:grid;place-items:center;font-family:Vazirmatn,Tahoma,sans-serif;background:#f7f8fa;color:#111827;text-align:center;padding:24px;line-height:1.9}a{color:inherit}</style>
</head>
<body><main><h1>مشکلی پیش آمد</h1><p>لطفاً چند دقیقهٔ دیگر دوباره سر بزنید.</p><p><a href="/">صفحهٔ اصلی</a></p></main></body>
</html>
'''

DEFAULT_HEADER = '''<header class="site-header">
  <div class="wrap">
    <a class="brand" href="/">{{ SITE_TITLE }}</a>
    <nav class="main-nav">
      {% for title, href in MENU %}<a href="{{ href }}" class="{% if CURRENT_PATH == href %}on{% endif %}">{{ title }}</a>{% endfor %}
    </nav>
    <a class="cart-link" href="/cart/">
      <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="9" cy="21" r="1"/><circle cx="20" cy="21" r="1"/><path d="M1 1h4l2.7 13.4a2 2 0 0 0 2 1.6h9.7a2 2 0 0 0 2-1.6L23 6H6"/></svg>
      سبد{% if cart|length %}<span class="badge">{{ cart.count_display }}</span>{% endif %}
    </a>
  </div>
</header>
'''

DEFAULT_FOOTER = '''<footer class="site-footer">
  <div class="wrap">
    <div class="cols">
      <div><b class="brand">{{ SITE_TITLE }}</b><p>فروشگاهِ آنلاین — ارسال به سراسرِ کشور.</p></div>
      <div><b>دسترسی سریع</b>{% for title, href in MENU %}<a href="{{ href }}">{{ title }}</a>{% endfor %}</div>
      {% if SITE_PHONE or SITE_EMAIL %}<div><b>تماس</b>{% if SITE_PHONE %}<a href="tel:{{ SITE_PHONE }}"><span dir="ltr">{{ SITE_PHONE }}</span></a>{% endif %}{% if SITE_EMAIL %}<a href="mailto:{{ SITE_EMAIL }}">{{ SITE_EMAIL }}</a>{% endif %}</div>{% endif %}
    </div>
    <p class="copy">© {{ SITE_TITLE }} — همهٔ حقوق محفوظ است.</p>
  </div>
</footer>
'''

BASE_CSS = ''':root {
  --brand: %(brand)s;
  --brand-ink: #ffffff;
  --ink: #111827; --ink-2: #374151; --ink-3: #6b7280;
  --line: #e5e7eb; --bg: #f7f8fa; --card: #ffffff;
  --r: 16px; --r-sm: 10px;
  --sh: 0 1px 2px rgba(0,0,0,.04), 0 8px 24px -16px rgba(0,0,0,.18);
}
* { box-sizing: border-box; }
html { scroll-behavior: smooth; }
body {
  margin: 0; background: var(--bg); color: var(--ink);
  font-family: Vazirmatn, "Segoe UI", Tahoma, sans-serif; line-height: 1.85; font-size: 15px;
}
a { color: var(--brand); text-decoration: none; }
img { max-width: 100%%; display: block; }
h1, h2, h3 { margin: 0 0 10px; line-height: 1.35; font-weight: 800; }
h1 { font-size: 1.9rem; } h2 { font-size: 1.35rem; } h3 { font-size: 1rem; }
.wrap { max-width: 1140px; margin: 0 auto; padding: 0 18px; }
.muted { color: var(--ink-3); }
.btn {
  display: inline-flex; align-items: center; gap: 6px; background: var(--brand); color: var(--brand-ink);
  border: 0; border-radius: 999px; padding: 10px 20px; font: inherit; font-weight: 700; cursor: pointer;
  transition: .15s; box-shadow: 0 8px 20px -10px var(--brand);
}
.btn:hover { filter: brightness(1.08); transform: translateY(-1px); }
.btn.lg { padding: 13px 28px; font-size: 1.02rem; }
.btn.sm { padding: 6px 14px; font-size: .86rem; box-shadow: none; }
.btn.ghost { background: #fff; color: var(--ink-2); border: 1px solid var(--line); box-shadow: none; }
.btn[disabled] { opacity: .45; pointer-events: none; }
.link { background: none; border: 0; font: inherit; cursor: pointer; color: var(--brand); padding: 0; }
.link.danger { color: #dc2626; }

/* هدر */
.site-header { background: #fff; border-bottom: 1px solid var(--line); position: sticky; top: 0; z-index: 30; }
.site-header .wrap { display: flex; align-items: center; gap: 18px; padding: 13px 18px; }
.site-header .brand { font-weight: 900; font-size: 1.2rem; color: var(--brand); }
.main-nav { display: flex; gap: 6px; margin-inline-start: auto; }
.main-nav a { color: var(--ink-2); padding: 6px 12px; border-radius: 999px; font-size: .95rem; }
.main-nav a:hover, .main-nav a.on { background: color-mix(in srgb, var(--brand) 12%%, #fff); color: var(--brand); }
.cart-link { display: inline-flex; align-items: center; gap: 6px; color: var(--ink-2); font-weight: 700;
  padding: 6px 12px; border: 1px solid var(--line); border-radius: 999px; background: #fff; }
.cart-link .badge { background: var(--brand); color: #fff; border-radius: 999px; padding: 0 7px;
  font-size: .75rem; min-width: 20px; text-align: center; }
@media (max-width: 720px) {
  .site-header .wrap { flex-wrap: wrap; gap: 8px 12px; padding: 10px 18px; }
  .cart-link { margin-inline-start: auto; }
  .main-nav { order: 3; width: 100%%; margin: 0; overflow-x: auto; }
  .main-nav a { white-space: nowrap; }
}

/* پیام‌ها */
.flashes { padding-top: 12px; }
.flash { padding: 10px 14px; border-radius: var(--r-sm); margin-bottom: 8px; font-size: .92rem;
  background: #ecfdf5; border: 1px solid #a7f3d0; color: #065f46; }
.flash.info { background: #eff6ff; border-color: #bfdbfe; color: #1e3a8a; }
.flash.warning { background: #fffbeb; border-color: #fde68a; color: #92400e; }
.flash.error { background: #fef2f2; border-color: #fecaca; color: #991b1b; }

/* بدنه */
#page-body { min-height: 60vh; }
.section { max-width: 1140px; margin: 0 auto; padding: 34px 18px; }
.section-h { display: flex; align-items: center; justify-content: space-between; gap: 12px; margin-bottom: 16px; flex-wrap: wrap; }
.hero { background: linear-gradient(135deg, var(--brand), color-mix(in srgb, var(--brand) 55%%, #111827));
  color: #fff; padding: 64px 0; text-align: center; }
.hero h1 { color: #fff; font-size: 2.3rem; }
.hero p { opacity: .92; font-size: 1.05rem; max-width: 640px; margin: 0 auto 20px; }
.hero .eyebrow { display: inline-block; background: rgba(255,255,255,.18); border-radius: 999px;
  padding: 3px 12px; font-size: .82rem; margin-bottom: 12px; }
.hero .btn { background: #fff; color: var(--brand); box-shadow: 0 10px 30px -10px rgba(0,0,0,.4); }
.cats { display: flex; gap: 8px; flex-wrap: wrap; margin-bottom: 18px; }
.cat-chip { border: 1px solid var(--line); background: #fff; border-radius: 999px; padding: 6px 14px;
  color: var(--ink-2); font-size: .9rem; }
.cat-chip:hover, .cat-chip.on { border-color: var(--brand); color: var(--brand); background: color-mix(in srgb, var(--brand) 8%%, #fff); }
.search { display: flex; gap: 6px; }
.search input { border: 1px solid var(--line); border-radius: 999px; padding: 8px 14px; font: inherit; min-width: 220px; }

/* کارت‌ها */
.grid { display: grid; gap: 18px; grid-template-columns: repeat(auto-fill, minmax(220px, 1fr)); }
.card { background: var(--card); border: 1px solid var(--line); border-radius: var(--r); box-shadow: var(--sh); overflow: hidden; }
.card.product { display: flex; flex-direction: column; transition: .15s; }
.card.product:hover { transform: translateY(-3px); box-shadow: 0 16px 36px -18px rgba(0,0,0,.3); }
.card .thumb { display: block; aspect-ratio: 1 / 1; background: color-mix(in srgb, var(--brand) 10%%, #fff); overflow: hidden; }
.card .thumb img { width: 100%%; height: 100%%; object-fit: cover; }
.card .thumb .ph, .pd-media .ph { display: grid; place-items: center; width: 100%%; height: 100%%;
  font-size: 3rem; font-weight: 900; color: var(--brand); opacity: .55; }
.card .body { padding: 12px 14px 14px; display: flex; flex-direction: column; gap: 4px; flex: 1; }
.card .cat { font-size: .76rem; color: var(--ink-3); }
.card h3 a { color: var(--ink); }
.card .row { display: flex; align-items: center; justify-content: space-between; margin-top: auto; padding-top: 6px; }
.price { color: var(--brand); font-weight: 800; }
.price small { font-weight: 400; color: var(--ink-3); font-size: .78rem; }
.price.big { font-size: 1.6rem; }

/* محصول */
.crumbs { font-size: .86rem; color: var(--ink-3); margin-bottom: 16px; }
.pd { display: grid; grid-template-columns: 1fr 1.2fr; gap: 28px; align-items: start; }
.pd-media { aspect-ratio: 1/1; border-radius: var(--r); overflow: hidden; background: color-mix(in srgb, var(--brand) 10%%, #fff); border: 1px solid var(--line); }
.pd-media img { width: 100%%; height: 100%%; object-fit: cover; }
.stock.ok { color: #059669; } .stock.no { color: #dc2626; }
.add-form { display: flex; gap: 10px; align-items: center; margin: 14px 0 20px; }
.add-form input { width: 80px; border: 1px solid var(--line); border-radius: var(--r-sm); padding: 10px; font: inherit; text-align: center; }
.desc { color: var(--ink-2); }
@media (max-width: 760px) { .pd { grid-template-columns: 1fr; } }

/* سبد و تسویه */
.cart-table { background: #fff; border: 1px solid var(--line); border-radius: var(--r); overflow: auto; }
table { width: 100%%; border-collapse: collapse; }
th, td { padding: 12px 14px; text-align: right; border-bottom: 1px solid var(--line); }
th { background: #f9fafb; font-size: .84rem; color: var(--ink-3); }
.qty { display: flex; gap: 6px; align-items: center; }
.qty input { width: 64px; border: 1px solid var(--line); border-radius: 8px; padding: 6px; text-align: center; font: inherit; }
.cart-foot { display: flex; justify-content: space-between; align-items: center; margin-top: 18px; flex-wrap: wrap; gap: 12px; }
.total { font-size: 1.1rem; }
.empty { background: #fff; border: 1px dashed var(--line); border-radius: var(--r); padding: 36px; text-align: center; color: var(--ink-3); }
.checkout { display: grid; grid-template-columns: 1.3fr 1fr; gap: 24px; align-items: start; }
.co-form, .co-sum { background: #fff; border: 1px solid var(--line); border-radius: var(--r); padding: 20px; }
.co-form label { display: block; font-size: .88rem; color: var(--ink-3); margin: 12px 0 4px; }
.co-form input, .co-form textarea { width: 100%%; border: 1px solid var(--line); border-radius: var(--r-sm); padding: 10px 12px; font: inherit; }
.co-form .btn { margin-top: 16px; width: 100%%; justify-content: center; }
.co-form .err { color: #dc2626; font-size: .82rem; }
.co-sum .line { display: flex; justify-content: space-between; padding: 7px 0; border-bottom: 1px dashed var(--line); font-size: .92rem; }
.co-sum .line.total { border: 0; font-weight: 800; font-size: 1rem; margin-top: 6px; }
@media (max-width: 760px) {
  .checkout { grid-template-columns: 1fr; }
  /* سبد روی گوشی: هر کالا یک کارت، نه جدولِ پنج‌ستونی که از صفحه بیرون می‌زند */
  .cart-table thead { display: none; }
  .cart-table tr { display: grid; grid-template-columns: 1fr auto; gap: 6px 12px; padding: 12px 14px; border-bottom: 1px solid var(--line); }
  .cart-table td { display: block; padding: 0; border: 0; }
  .cart-table td:first-child { grid-column: 1 / -1; font-weight: 700; }
  .cart-table td:nth-child(2)::before { content: "هر عدد: "; color: var(--ink-3); }
  .cart-table td.price::before { content: "جمع: "; color: var(--ink-3); font-weight: 400; }
  .cart-foot .btn { width: 100%%; justify-content: center; }
}
.done .done-box { max-width: 520px; margin: 20px auto; background: #fff; border: 1px solid var(--line); border-radius: var(--r); padding: 36px; text-align: center; }
.done .tick { width: 64px; height: 64px; border-radius: 50%%; background: #ecfdf5; color: #059669; display: grid; place-items: center; font-size: 2rem; margin: 0 auto 12px; font-weight: 900; }

/* فوتر */
.site-footer { background: #fff; border-top: 1px solid var(--line); margin-top: 48px; padding: 30px 0 18px; color: var(--ink-3); font-size: .92rem; }
.site-footer .cols { display: grid; gap: 20px; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); }
.site-footer b { display: block; color: var(--ink); margin-bottom: 6px; }
.site-footer b.brand { color: var(--brand); font-size: 1.1rem; }
.site-footer a { display: block; color: var(--ink-2); padding: 2px 0; }
.site-footer .copy { border-top: 1px solid var(--line); margin-top: 20px; padding-top: 14px; font-size: .84rem; }
'''

README_TPL = '''# %(name)s

%(desc)s

> ساختهٔ **سایت‌سازِ NMarketing** — %(when)s
> این یک پروژهٔ کاملاً استانداردِ جنگوست و برای اجرا به استودیو نیازی ندارد.

## اجرا — ساده‌ترین راه

- **ویندوز:** روی `run.bat` دوبار کلیک کن.
- **لینوکس / مک:** در ترمینال `bash run.sh`

این اسکریپت خودش همه‌چیز را انجام می‌دهد و اجرای دوباره‌اش بی‌خطر است:
محیطِ مجازی `.venv` می‌سازد، `requirements.txt` را نصب می‌کند، مهاجرت‌ها (جدول‌های دیتابیس) را
اجرا می‌کند، اگر ادمینی نباشد کاربرِ `admin` با رمزِ تصادفی می‌سازد (رمز در کنسول چاپ و در
`.admin-password.txt` ذخیره می‌شود)، دادهٔ نمونه را (اگر `fixtures/sample_data.json` باشد) بارگذاری
می‌کند و سرور را روی <http://127.0.0.1:8000/> روشن می‌کند (ادمین: `/admin/`).
پورتِ دیگر: `run.bat 8080` یا `bash run.sh 8080`.

## اجرای دستی

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python manage.py migrate
.venv/bin/python scripts/ensure_admin.py
.venv/bin/python manage.py runserver
```

ویندوز:

```bat
py -3 -m venv .venv
.venv\\Scripts\\python -m pip install -r requirements.txt
.venv\\Scripts\\python manage.py migrate
.venv\\Scripts\\python scripts\\ensure_admin.py
.venv\\Scripts\\python manage.py runserver
```

## گذاشتن روی اینترنت

۱. فایلِ `.env.example` را با نامِ `.env` کپی کنید و در آن بنویسید:
   `DJANGO_DEBUG=False`، یک `DJANGO_SECRET_KEY` ِ بلند و تصادفی، و دامنهٔ خودتان در `DJANGO_ALLOWED_HOSTS`
   (مثلِ `shop.ir,www.shop.ir`). اگر سایت با https باز می‌شود `DJANGO_HTTPS=True` هم بگذارید.
   کلیدِ تصادفی: `python -c "import secrets; print(secrets.token_urlsafe(50))"`
۲. جدول‌ها و فایل‌های ایستا: `python manage.py migrate` و `python manage.py collectstatic --noinput`
۳. اجرا با یک سرورِ واقعی، نه `runserver`: `pip install gunicorn` و بعد `gunicorn config.wsgi -b 127.0.0.1:8000`
۴. وب‌سرور (مثلاً nginx) درخواست‌ها را به همان پورت بدهد و پوشه‌های `staticfiles/` و `media/` را روی `/static/` و
   `/media/` بگذارد. هاستِ بی‌وب‌سرور: `DJANGO_SERVE_FILES=True` تا خودِ برنامه فایل‌ها را هم بدهد.
۵. پشتیبان: `db.sqlite3` (سفارش‌ها و کالاها) و پوشهٔ `media/` (عکس‌ها) را هر روز جایی دیگر کپی کنید.

تلفن و ایمیلِ پایینِ صفحه‌ها از `SITE_PHONE` و `SITE_EMAIL` در همان `.env` می‌آید.

سفارش‌ها در `/admin/` ⇐ «سفارش‌ها» هستند: خریدار، تلفن، نشانی و کالاهای هر سفارش در یک صفحه. اگر `EMAIL_HOST` و بقیهٔ
خط‌های `EMAIL_` را هم پر کنید، خبرِ هر سفارشِ تازه به `SITE_EMAIL` می‌رود.

## ساختار

```
config/      تنظیمات، نشانی‌ها و ویوهای صفحه‌ها
apps/        اپ‌های پروژه (هر کدام models/admin/views)
templates/   base.html + components/{header,footer,product_card} + pages/*
static/css/  base.css + pages/<page>.css
```

قالب‌ها سه‌بخشی‌اند: **هدر** و **فوتر** مشترک‌اند و فقط **بدنهٔ** هر صفحه
جداگانه ویرایش می‌شود.

سبدِ خرید: %(cart)s
'''


# ══════════════════════════════════════════════ اسکریپت‌های اجرای یک‌کلیکه
# run.bat (ویندوز) و run.sh (لینوکس/مک): venv + نصب + مهاجرت + ادمین + دادهٔ نمونه + runserver.
# ایدمپوتنت‌اند (اجرای دوباره بی‌خطر). __NAME__ با نامِ پروژه جایگزین می‌شود (نه %-format).
# ⚠ run.bat باید بدونِ BOM و با CRLF نوشته شود؛ chcp 65001 پیش از هر متنِ فارسی می‌آید.

RUN_BAT_TPL = r"""@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"
set "PORT=%~1"
if "%PORT%"=="" set "PORT=8000"
set "PYTHONIOENCODING=utf-8"
set "PYTHONUTF8=1"

echo ============================================================
echo  __NAME__  --  run.bat
echo  venv + requirements + migrate + admin user + runserver
echo  محیطِ مجازی، نصبِ وابستگی‌ها، مهاجرت، کاربرِ ادمین و اجرای سرور
echo  (safe to run again / اجرای دوباره بی‌خطر است)
echo ============================================================

set "PY="
py -3 --version >nul 2>&1 && set "PY=py -3"
if not defined PY python --version >nul 2>&1 && set "PY=python"
if not defined PY (
  echo [ERROR] Python 3 was not found. Install it from https://www.python.org/downloads/ and tick "Add python.exe to PATH".
  echo [خطا] پایتون ۳ پیدا نشد. از python.org نصب کن و گزینهٔ Add python.exe to PATH را بزن.
  pause
  exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
  echo [1/5] Creating virtualenv .venv ...  /  ساختِ محیطِ مجازی
  %PY% -m venv .venv
  if errorlevel 1 (
    echo [ERROR] Could not create the virtualenv.  /  ساختِ محیطِ مجازی شکست خورد.
    pause
    exit /b 1
  )
) else (
  echo [1/5] .venv already exists, reusing it.  /  محیطِ مجازی از قبل هست.
)
set "VPY=.venv\Scripts\python.exe"

echo [2/5] Installing requirements (internet needed the first time) ...  /  نصبِ وابستگی‌ها
"%VPY%" -m pip install --disable-pip-version-check -r requirements.txt
if errorlevel 1 (
  echo [ERROR] pip install failed. Check the internet connection and run again.  /  نصب شکست خورد؛ اینترنت را چک کن و دوباره اجرا کن.
  pause
  exit /b 1
)

echo [3/5] Migrating the database ...  /  ساختِ جدول‌های دیتابیس
"%VPY%" manage.py migrate --noinput
if errorlevel 1 (
  echo [ERROR] migrate failed.  /  مهاجرت شکست خورد.
  pause
  exit /b 1
)

echo [4/5] Admin user ...  /  کاربرِ ادمین
"%VPY%" scripts\ensure_admin.py
if errorlevel 1 echo [WARN] Admin user was not created.  /  کاربرِ ادمین ساخته نشد.

if exist "fixtures\sample_data.json" if exist "apps\catalog\management\commands\load_sample_data.py" (
  echo [4b] Loading sample data ...  /  بارگذاریِ دادهٔ نمونه
  "%VPY%" manage.py load_sample_data
  if errorlevel 1 echo [WARN] Sample data was skipped.  /  دادهٔ نمونه بارگذاری نشد.
)

echo [5/5] Starting the server ...  /  روشن‌کردنِ سرور
echo   Site:   http://127.0.0.1:%PORT%/
echo   Admin:  http://127.0.0.1:%PORT%/admin/
echo   Stop with Ctrl+C.  /  برای خاموش‌کردن Ctrl+C
"%VPY%" manage.py runserver 0.0.0.0:%PORT%
if errorlevel 1 (
  echo [ERROR] The server stopped with an error (is port %PORT% busy? try: run.bat 8080).  /  سرور با خطا متوقف شد (پورت مشغول است؟ run.bat 8080 را امتحان کن).
  pause
  exit /b 1
)
pause
"""

RUN_SH_TPL = r"""#!/usr/bin/env bash
# __NAME__ -- run.sh : venv + requirements + migrate + admin user + runserver (safe to run again)
# محیطِ مجازی، نصبِ وابستگی‌ها، مهاجرت، کاربرِ ادمین و اجرای سرور (اجرای دوباره بی‌خطر است)
set -u
cd "$(dirname "$0")"
PORT="${1:-${PORT:-8000}}"
export PYTHONIOENCODING=utf-8 PYTHONUNBUFFERED=1

echo "============================================================"
echo " __NAME__  --  run.sh"
echo " venv + requirements + migrate + admin user + runserver"
echo " محیطِ مجازی، نصبِ وابستگی‌ها، مهاجرت، کاربرِ ادمین و اجرای سرور"
echo "============================================================"

PY="${PYTHON:-}"
if [ -z "$PY" ]; then
  for c in python3 python; do
    if command -v "$c" >/dev/null 2>&1; then PY="$c"; break; fi
  done
fi
if [ -z "$PY" ]; then
  echo "[ERROR] Python 3 was not found (Ubuntu: sudo apt install python3 python3-venv).  /  پایتون ۳ پیدا نشد."
  exit 1
fi

if [ ! -x ".venv/bin/python" ]; then
  echo "[1/5] Creating virtualenv .venv ...  /  ساختِ محیطِ مجازی"
  "$PY" -m venv .venv || { echo "[ERROR] Could not create the virtualenv (is python3-venv installed?).  /  ساختِ محیطِ مجازی شکست خورد."; exit 1; }
else
  echo "[1/5] .venv already exists, reusing it.  /  محیطِ مجازی از قبل هست."
fi
VPY=".venv/bin/python"

echo "[2/5] Installing requirements (internet needed the first time) ...  /  نصبِ وابستگی‌ها"
"$VPY" -m pip install --disable-pip-version-check -r requirements.txt || { echo "[ERROR] pip install failed; check the internet connection and run again.  /  نصب شکست خورد."; exit 1; }

echo "[3/5] Migrating the database ...  /  ساختِ جدول‌های دیتابیس"
"$VPY" manage.py migrate --noinput || { echo "[ERROR] migrate failed.  /  مهاجرت شکست خورد."; exit 1; }

echo "[4/5] Admin user ...  /  کاربرِ ادمین"
"$VPY" scripts/ensure_admin.py || echo "[WARN] Admin user was not created.  /  کاربرِ ادمین ساخته نشد."

if [ -f fixtures/sample_data.json ] && [ -f apps/catalog/management/commands/load_sample_data.py ]; then
  echo "[4b] Loading sample data ...  /  بارگذاریِ دادهٔ نمونه"
  "$VPY" manage.py load_sample_data || echo "[WARN] Sample data was skipped.  /  دادهٔ نمونه بارگذاری نشد."
fi

echo "[5/5] Starting the server ...  /  روشن‌کردنِ سرور"
echo "  Site:   http://127.0.0.1:$PORT/"
echo "  Admin:  http://127.0.0.1:$PORT/admin/"
echo "  Stop with Ctrl+C.  /  برای خاموش‌کردن Ctrl+C"
exec "$VPY" manage.py runserver "0.0.0.0:$PORT"
"""

ENSURE_ADMIN_TPL = '''# -*- coding: utf-8 -*-
"""scripts/ensure_admin.py — ساختِ کاربرِ ادمین بدونِ پرسش (run.bat / run.sh آن را صدا می‌زنند).

اگر هیچ ابرکاربری نباشد، «admin» با رمزِ تصادفی ساخته می‌شود؛ رمز در کنسول چاپ و در
.admin-password.txt (کنارِ manage.py) ذخیره می‌شود. اجرای دوباره چیزی را عوض نمی‌کند.
ADMIN_USER / ADMIN_PASSWORD در محیط ⇒ همان‌ها به کار می‌رود.
"""
import os
import secrets
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault('DJANGO_SETTINGS_MODULE', '__SETTINGS__')

import django  # noqa: E402

django.setup()

from django.contrib.auth import get_user_model  # noqa: E402

User = get_user_model()
FIELD = User.USERNAME_FIELD
PW_FILE = os.path.join(ROOT, '.admin-password.txt')


def guess(key):
    k = key.lower()
    if 'mail' in k:
        return 'admin@example.com'
    if 'phone' in k or 'mobile' in k:
        return '09000000000'
    return 'admin'


def say(line):
    try:
        print(line)
    except UnicodeEncodeError:
        print(line.encode('ascii', 'replace').decode('ascii'))


existing = None
try:
    existing = User.objects.filter(is_superuser=True).order_by('pk').first()
except Exception:  # noqa — مدلِ کاربرِ بدونِ is_superuser
    existing = User.objects.order_by('pk').first()

if existing is not None:
    saved = ''
    try:
        with open(PW_FILE, encoding='utf-8') as fh:
            saved = fh.read().strip()
    except OSError:
        pass
    say('  Admin user already exists  /  کاربرِ ادمین از قبل هست')
    say('  USERNAME: %s' % getattr(existing, FIELD))
    say('  PASSWORD: %s' % (saved or '(the one you set before; change it with: manage.py changepassword %s)'
                            % getattr(existing, FIELD)))
    sys.exit(0)

username = os.environ.get('ADMIN_USER') or guess(FIELD)
password = os.environ.get('ADMIN_PASSWORD') or secrets.token_urlsafe(9)
extra = {k: guess(k) for k in getattr(User, 'REQUIRED_FIELDS', [])}
extra[FIELD] = username
User.objects.create_superuser(password=password, **extra)
with open(PW_FILE, 'w', encoding='utf-8') as fh:
    fh.write(password + '\\n')
say('  Admin user created  /  کاربرِ ادمین ساخته شد (رمز در .admin-password.txt هم هست)')
say('  USERNAME: %s' % username)
say('  PASSWORD: %s' % password)
'''

RUN_README_TPL = '''# اجرای __NAME__

- **ویندوز:** روی `run.bat` دوبار کلیک کن.
- **لینوکس / مک:** در ترمینال `bash run.sh`

اسکریپت خودش محیطِ مجازی `.venv` می‌سازد، `requirements.txt` را نصب می‌کند، مهاجرت‌ها را اجرا
می‌کند، اگر ادمینی نباشد کاربرِ `admin` با رمزِ تصادفی می‌سازد (رمز در کنسول و در `.admin-password.txt`)،
دادهٔ نمونه را (اگر باشد) بارگذاری می‌کند و سرور را روی <http://127.0.0.1:8000/> روشن می‌کند
(ادمین: `/admin/`). اجرای دوباره بی‌خطر است. پورتِ دیگر: `run.bat 8080` یا `bash run.sh 8080`.
'''
