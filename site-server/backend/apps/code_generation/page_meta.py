"""سربرگِ نامرئیِ صفحه‌های سایتِ ساخته‌شده: چیزی که گوگل و پیش‌نمایشِ لینک در واتساپ و تلگرام می‌بینند.

بی این‌ها عنوانِ سایتِ مشتری در گوگل «صفحهٔ اصلی» می‌شد و لینکش در پیام‌رسان بی عکس و بی توضیح بود. هیچ‌چیز ساخته نمی‌شود: عنوان، توضیح و عکس
از متنِ منتشرشدهٔ خودِ همان صفحه برداشته می‌شود؛ صفحه‌ای که متنِ مناسب ندارد فقط همان عنوان را می‌گیرد.

- `page_title(pg, body)`: عنوانِ زبانه؛ صفحهٔ اصلی «نامِ سایت | حرفِ اصلیِ صفحه»، بقیه «عنوانِ صفحه · نامِ سایت».
- `page_meta(pg, body)`: توضیح، کارتِ اشتراک (og) و عکس.
- `icon_href(name, color)`: نشانِ کوچکِ زبانهٔ مرورگر (حرفِ اولِ نام روی رنگِ برند)، بی‌فایل.

فراخوانی‌شده از: generator.py (`_templates`). آزمون: tests_page_meta.py.
"""
import html
import re
from urllib.parse import quote

HOME_TITLES = ('', 'صفحهٔ اصلی', 'صفحه اصلی', 'خانه', 'home')
DESC_MIN, DESC_MAX, TITLE_MAX = 40, 158, 58
_LEAD = re.compile(r'<p\b[^>]*class="[^"]*\bnbc-lead\b[^"]*"[^>]*>(.*?)</p>', re.S)
_PARA = re.compile(r'<p\b[^>]*>(.*?)</p>', re.S)
_KICK = re.compile(r'<span\b[^>]*class="[^"]*\bnbc-kicker\b[^"]*"[^>]*>(.*?)</span>', re.S)
_H1 = re.compile(r'<h1\b[^>]*>(.*?)</h1>', re.S)
_IMG = re.compile(r'<img\b[^>]*?\ssrc="(\{% static \'site-media/[A-Za-z0-9._-]+\' %\})"')
_TAG = re.compile(r'<[^>]+>')

PRODUCT_META = ('<meta name="description" content="{{ product.description|striptags|truncatechars:158 }}">\n'
                '<meta property="og:type" content="product">\n<meta property="og:title" content="{{ product.name }}">\n'
                '<meta property="og:description" content="{{ product.description|striptags|truncatechars:158 }}">\n'
                '{% if product.image %}<meta property="og:image" content="{{ request.scheme }}://{{ request.get_host }}{{ product.image.url }}">{% endif %}')
PRIVATE_META = '<meta name="robots" content="noindex">'          # سبد و تسویه‌حساب در گوگل نمی‌آید


def _plain(fragment):
    """متنِ خامِ یک تکه HTML؛ تکه‌ای که کدِ قالب دارد («{{ … }}») «» می‌شود (مقدارش این‌جا معلوم نیست)."""
    t = re.sub(r'\s+', ' ', html.unescape(_TAG.sub(' ', fragment or ''))).strip()
    return '' if '{' in t or '}' in t else t


def cut(text, limit):
    """متن تا limit حرف، سرِ جمله یا واژهٔ کامل (نه وسطِ واژه)."""
    if len(text) <= limit:
        return text
    head = text[:limit - 1]
    stop = max(head.rfind(x) for x in ('. ', '؟ ', '! ', '؛ '))
    if stop >= limit * 0.5:
        return head[:stop + 1].rstrip(' ؛')
    return head[:head.rfind(' ')].rstrip(' ،؛:.') + '…'


def _first(patterns, body, low, high=10 ** 6):
    """اولین متنِ به‌اندازه از میانِ الگوها به همان ترتیب؛ نبود ⇒ «»."""
    for rx in patterns:
        for m in rx.finditer(body or ''):
            t = _plain(m.group(1))
            if low <= len(t) <= high:
                return t
    return ''


def page_title(pg, body):
    """متنِ <title>ِ صفحه (قالبِ جنگو). صفحهٔ اصلیِ بی‌نام «نامِ سایت | برچسبِ بالای تیتر یا خودِ تیتر» می‌شود."""
    title = (pg.title or '').strip()
    if pg.kind == 'home' and title in HOME_TITLES:
        tag = _first((_KICK, _H1), body, 4, TITLE_MAX)
        return '{{ SITE_TITLE }}' + (' | ' + html.escape(tag) if tag else '')
    return title + ' · {{ SITE_TITLE }}'


def page_meta(pg, body):
    """برچسب‌های توضیح و کارتِ اشتراکِ صفحه؛ هر چه در متنِ صفحه نباشد نوشته نمی‌شود."""
    if pg.kind == 'product_detail':
        return PRODUCT_META
    if pg.kind in ('cart', 'checkout'):
        return PRIVATE_META
    out = []
    desc = html.escape(cut(_first((_LEAD, _PARA), body, DESC_MIN), DESC_MAX))
    if desc:
        out.append('<meta name="description" content="%s">' % desc)
    head = html.escape(_first((_H1,), body, 3, 120) or (pg.title or ''))
    out += ['<meta property="og:type" content="website">', '<meta property="og:locale" content="fa_IR">', '<meta property="og:site_name" content="{{ SITE_TITLE }}">',
            '<meta property="og:title" content="%s">' % head]
    if desc:
        out.append('<meta property="og:description" content="%s">' % desc)
    pic = _IMG.search(body or '')
    if pic:
        out.append('<meta property="og:image" content="{{ request.scheme }}://{{ request.get_host }}%s">' % pic.group(1))
        out.append('<meta name="twitter:card" content="summary_large_image">')
    return '\n'.join(out)


def icon_href(name, color):
    """نشانیِ data: برای نشانِ زبانه: حرفِ اولِ نامِ سایت روی مربعِ رنگِ برند. رنگِ حرف با روشناییِ زمینه عوض می‌شود."""
    color = color if re.fullmatch(r'#[0-9a-fA-F]{6}', color or '') else '#334155'
    r, g, b = (int(color[i:i + 2], 16) for i in (1, 3, 5))
    ink = '#111827' if 0.299 * r + 0.587 * g + 0.114 * b > 165 else '#ffffff'
    letter = next((c for c in (name or '') if c.isalnum()), '•')
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><rect width="64" height="64" rx="14" fill="%s"/>'
           '<text x="32" y="45" font-size="38" font-weight="700" font-family="Vazirmatn,Tahoma,sans-serif" text-anchor="middle" fill="%s">%s</text></svg>' % (color, ink, html.escape(letter)))
    return 'data:image/svg+xml,' + quote(svg, safe="/:='")
