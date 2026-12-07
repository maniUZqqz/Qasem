# کاتالوگِ محصول (products)

> مسیر: `backend/apps/products/` — این فایل را کسی که بخواهد این بخش را **بدونِ کمکِ Claude** بفهمد و تغییر بدهد می‌خواند. فهرستِ کاملِ فایل‌ها: `docs/FILES-fa.md`.

## این بخش چه می‌کند

دسته‌بندی، محصول (قیمت، موجودی، سود)، تنوع، ویژگی و تصویرِ محصولِ هر فروشگاه؛ `digital.py` تشخیص می‌دهد محصول خدمتِ دیجیتال است یا فیزیکی.

## ساختارِ فایل‌ها

| فایل | کار |
|---|---|
| `admin.py` | تنظیمِ پنلِ ادمینِ Django برای مدل‌های این اپ (اپ «products»). |
| `apps.py` | پیکربندیِ AppConfig این اپ در Django (اپ «products»). |
| `digital.py` | آیا این محصول خدمتِ دیجیتال است یا کالای فیزیکی؟ |
| `inquiry_audit.py` | وارسیِ فقط‌خواندنیِ «قیمتِ ۰» در متن‌های تولیدشده (کپشن، فیلم‌نامه، هوشِ محصول، کارهای پرامپتیِ قدیمی) برای محصولاتِ استعلامی؛ منطقِ فرمانِ `price_inquiry_audit`. |
| `management/commands/price_inquiry_audit.py` | `manage.py price_inquiry_audit [--store N] [--json]` — گزارشِ فقط‌خواندنی؛ چیزی را عوض نمی‌کند. |
| `models.py` | مدل‌های کاتالوگِ محصول: Category، Product (موجودی/قیمت/سود)، ProductVariant، ProductAttribute و ProductImage. |
| `pricing.py` | «استعلام قیمت»: قیمتِ صفر + یادداشتِ «استعلام» یعنی «قیمت منتشر نشده»، نه «رایگان» (`is_inquiry`، `product_is_inquiry`)؛ کاتالوگ، ارائه، کارتِ پنل و واقعیت‌های برنامهٔ بازاریابی از همین می‌پرسند. |
| `serializers.py` | سریالایزرهای DRF (تبدیلِ مدل ⇄ JSON و اعتبارسنجی) (اپ «products»). |
| `urls.py` | مسیرهای URLِ این اپ (به urls اصلی include می‌شود) (اپ «products»). استفاده‌کننده‌ها: config/urls.py. |
| `views.py` | viewهای HTTP/API این اپ (اپ «products»). |

## مدل‌های دیتابیس

- `Category` — دسته‌بندیِ محصولاتِ فروشگاه (درختی با parent).
- `Product` — محصولِ فروشگاه (نام، slug، sku، قیمت‌ها، موجودی)؛ موجودیِ در دسترس و سود/حاشیه محاسبه می‌شود؛
- `ProductVariant` — تنوعِ یک محصول (ویژگی‌ها، قیمتِ جایگزین، موجودی و رزرو).
- `ProductAttribute` — ویژگی‌های کلید/مقدار — درگاهِ مدلِ قدیمیِ ProductFeature.
- `ProductImage` — تصویرِ یک محصول (اصلی‌بودن، متنِ جایگزین، ترتیب).

> تغییرِ مدل یعنی مهاجرت: `cd backend && ../venv/bin/python manage.py makemigrations <app>` سپس `migrate`؛ پیش از مهاجرتِ دیتابیسِ زنده نسخهٔ پشتیبان بگیرید.

## مسیرهای API/صفحه (از urlهای واقعیِ Django)

- `GET / POST /api/v1/products/` ⇐ ProductViewSet (هر محصول `price_inquiry` و `price_note` هم دارد؛ زیرِ «sweep3»)
- `GET / PUT / PATCH / DELETE /api/v1/products/<pk>/` ⇐ ProductViewSet
- `POST /api/v1/products/<pk>/attributes/` ⇐ ProductViewSet
- `DELETE /api/v1/products/<pk>/images/<image_id>/` ⇐ ProductViewSet
- `POST /api/v1/products/<pk>/images/` ⇐ ProductViewSet
- `POST /api/v1/products/<pk>/variants/` ⇐ ProductViewSet
- `GET / POST /api/v1/categories/` ⇐ CategoryViewSet
- `GET / PUT / PATCH / DELETE /api/v1/categories/<pk>/` ⇐ CategoryViewSet

## وابستگی به اپ‌های دیگر

از این اپ‌ها import می‌کند (تعدادِ importها): `stores` (5)، `common` (4).

## آزمون‌ها

7 فایلِ آزمون: `tests.py`، `tests_digital_surfaces.py`، `tests_inquiry_everywhere.py`، `tests_is_digital.py`، `tests_no_price.py`، `tests_numbers.py`، `tests_pricing.py`.

اجرا:

```
cd backend && ../venv/bin/python -X utf8 manage.py test apps.products --noinput
```

(روی سرور، کارهای سنگین با `flock -w 3600 /root/nm-heavy.lock <دستور>` پشتِ هم اجرا شوند.)

## اگر خواستید X را عوض کنید ⇐ این فایل‌ها

- **فیلدِ تازهٔ محصول** ⇐ models.py + serializers.py + مهاجرت
- **قاعدهٔ اعتبارسنجی** ⇐ serializers.py (ProductSerializer.validate)
- **«رایگان» یا «استعلام» بودنِ قیمتِ صفر** ⇐ pricing.py (و نمایشِ پنل: `frontend/src/features/products/pricing.ts`)

## قراردادِ مستندسازی

هر فایل یک docstring ماژول (کارِ فایل، اجزای اصلی، چه کسی آن را صدا می‌زند) و هر کلاس/تابع یک docstring (کار، ورودی/خروجی، اثرِ جانبی) دارد. اگر کدی را عوض کردید، docstringِ همان تابع را هم به‌روز کنید. بررسیِ اینکه یک تغییرِ مستندسازی «فقط کامنت» بوده: `python tools/check_comments_only.py`.

## «قیمت با استعلام» برای هر فروشگاه (sweep2)

- محصولی که بدونِ کلیدِ `price` ساخته شود (پنل: کادرِ قیمتِ خالی) ⇒ `ProductSerializer.create` قیمتِ صفر و `pricing.NO_PRICE_NOTE` را می‌گذارد؛ پس برای هر فروشگاه «استعلام قیمت» است. قیمتِ صریحِ «۰» همان محصولِ واقعاً رایگان می‌ماند.
- ثبتِ قیمتِ واقعی (PATCH `price` > ۰) محصول را از حالتِ استعلام درمی‌آورد؛ سفارش تا آن زمان رد می‌شود (`customers.agent.INQUIRY_ORDER_ERROR`).
- سطح‌ها: بستهٔ کمپین، APIِ موبایل (`price_note`)، گزارشِ سود (`price_inquiry`)، فرمِ ویرایشِ محصول. آزمون: `tests_no_price.py`.

## «استعلام قیمت» همه‌جا (sweep3)

- **پرامپتِ هوش مصنوعی:** `pricing.inquiry_prompt_line(store)` خطِ «Price:»ِ `product_context` را برای محصولِ استعلامی می‌سازد («NOT PUBLISHED … ask via WhatsApp/phone/website»)؛ راه‌های تماس را `pricing.inquiry_contact(store)` از `Store.contact` و `Store.social_links` می‌خواند و **چیزی نمی‌سازد** (فروشگاهِ بی‌تماس ⇒ به مدل گفته می‌شود شماره نسازد). محصولِ عادی و رایگانِ واقعی (قیمتِ صفرِ بدونِ یادداشتِ استعلام) همان خطِ پیشین را دارند.
- **API:** `ProductSerializer` دو فیلدِ فقط‌خواندنیِ `price_inquiry` (بولی) و `price_note` («استعلام قیمت» یا `null`) می‌دهد؛ `price` مثلِ قبل (`"0.00"`) می‌ماند تا مشتری‌های موجود نشکنند.
- **وارسی:** `python manage.py price_inquiry_audit [--store N] [--json]` — فقط می‌خواند: محصولِ استعلامی/رایگانِ هر فروشگاه، متنِ مشکوکِ تولیدشده و کارهای پرامپتیِ قدیمی. متنِ مشکوک را با دکمهٔ بازسازیِ برنامه دوباره بسازید، نه ویرایشِ دستی. آزمون: `tests_inquiry_everywhere.py`.
