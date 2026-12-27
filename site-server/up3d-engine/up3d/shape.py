"""شکلِ سه‌بعدیِ کالا وقتی کسی آن را انتخاب نکرده است.

تا موتورِ ۱٫۳ پیش‌فرض همیشه «شیشهٔ عطر» بود: ویدیوی «رایزر پلیمری» و «برنامهٔ ورزشی» هر دو خانمی را نشان می‌داد که شیشهٔ عطری با
برچسبِ «رایزر پلیمری» دستش است. چنین ویدیویی را هیچ فروشگاهی منتشر نمی‌کند. این‌جا شکل از خودِ کالا می‌آید:

  مدلِ سه‌بعدیِ خودِ کالا (model_path، یا مدلی که در «عکس به سه‌بعدی» با همین نام ساخته شده) ⇐ همان مدل
  اپ، سایت، سامانه، برنامه، آموزش، خدمات ⇐ گوشی با صفحه‌های برند
  عطر ⇐ شیشه؛ کرم و ماسک ⇐ قوطیِ کرم؛ نوشیدنیِ قوطی ⇐ قوطی
  هر کالای دیگر ⇐ جعبهٔ محصول با نام و برندِ خودش (جعبه هیچ‌وقت شکلِ کالا را دروغ نمی‌گوید)

فراخوان: templates.build، templates_ad (قالب‌های محصول)، director.plan. انتخابِ صریحِ کاربر (`product_asset`) همیشه برنده است.
"""
import re

_NORMAL = str.maketrans({'ي': 'ی', 'ك': 'ک', '\u200c': ' ', 'ۀ': 'ه', 'ة': 'ه'})
_MARKS = re.compile('[\u064b-\u065f\u0670]')

#: (شکل، واژه‌های نامِ کالا، واژه‌های توضیحِ کالا). نام مهم‌تر است: «قابِ گوشی برای اپ‌بازها» نباید اپ شمرده شود.
_BY_WORD = (
    ('perfume_bottle', r'عطر|ادکلن|ادو ?پرفیوم|ادو ?تویلت|پرفیوم|perfume|cologne'),
    ('cream_jar', r'کرم(?! ?(?:رنگ|خاکی|کمپوست|ابریشم))|ماسک (?:صورت|مو)|بالم|پماد|واکس مو|اسکراب|cream|balm'),
    ('can_drink', r'نوشابه|انرژی ?زا|ماء ?الشعیر|کنسرو|قوطی|soda|energy drink'),
    ('phone_showcase', r'اپ|اپلیکیشن|وب ?سایت|سایت|سامانه|نرم ?افزار|پلتفرم|پنل|سرویس|خدمات|اشتراک|دوره|کلاس|آموزش|مشاوره|هوش مصنوعی|'
                       r'برنامه (?:ورزشی|غذایی|تمرینی|بدنسازی|رژیم)|app|software|website|platform|course'),
)
_SERVICE_ONLY = r'اپلیکیشن|وب ?سایت|سامانه|نرم ?افزار|پلتفرم|هوش مصنوعی|دستیار|software|platform'


def _plain(value):
    """متنِ ساده برای سنجش: حروفِ یکدست، بی اعراب و نیم‌فاصله، کوچک."""
    return _MARKS.sub('', str(value or '')).translate(_NORMAL).lower()


def _has(words, text):
    """آیا یکی از واژه‌ها، تنها یا با پسوندِ فارسی، در متن هست؟"""
    return re.search(r'(?<!\w)(?:%s)(?:ی|ها|های|هایی)?(?!\w)' % words, text) is not None


def _own_model(b, reg):
    """مدلِ سه‌بعدیِ همین کالا که قبلاً در «عکس به سه‌بعدی» ساخته و به ویدیو فرستاده شده (نامِ یکسان)؛ نبود ⇒ None. تازه‌ترین مدل."""
    name = _plain(b.get('product_name') or b.get('name')).strip()
    same = [a for a in reg.list('product') if a.get('builder') == 'file' and a.id != 'custom_model'
            and name and _plain((a.get('name') or {}).get('fa')).strip() == name]
    return max(same, key=lambda a: [int(x) for x in re.findall(r'\d+', a.id)]).id if same else None


def shape_for(brief, reg):
    """شناسهٔ داراییِ محصول برای این خلاصه. ورودی: brief (dict)، reg (دفترِ دارایی)؛ خروجی: str (همیشه موجود در دفتر)."""
    b = brief or {}
    asked = b.get('product_asset')
    if asked and reg.has('product', asked):
        return asked
    if b.get('model_path') and reg.has('product', 'custom_model'):
        return 'custom_model'
    own = _own_model(b, reg)
    if own:
        return own
    name, about = _plain(b.get('product_name') or b.get('name')), _plain(b.get('description'))
    found = next((asset for asset, words in _BY_WORD if _has(words, name)), None)
    if found is None and _has(_SERVICE_ONLY, about):
        found = 'phone_showcase'
    for asset in (found, 'box_package'):
        if asset and reg.has('product', asset):
            return asset
    return reg.default('product').id


def with_shape(brief, reg):
    """خلاصه به‌همراهِ شکلِ کالا؛ برای گوشی، صفحه‌های نمونه با نام، شعار و رنگِ همین برند. ورودی دست نمی‌خورد؛ خروجی: dict تازه."""
    b = dict(brief or {})
    b['product_asset'] = shape_for(b, reg)
    params = dict(b.get('product_params') or {})
    if b['product_asset'] == 'phone_showcase' and not params.get('screen_image'):
        from . import templates_ad
        shots = templates_ad.phone_screens(b, reg)
        params.update({'screen_image' + ('' if i == 0 else '_%d' % (i + 1)): p for i, p in enumerate(shots)})
        params.setdefault('screen_interval', 2.6)
    if params:
        b['product_params'] = params
    return b
