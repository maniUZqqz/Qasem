# استودیوی طراحی (design_studio)

> مسیر: `backend/apps/design_studio/` — این فایل را کسی که بخواهد این بخش را **بدونِ کمکِ Claude** بفهمد و تغییر بدهد می‌خواند. فهرستِ کاملِ فایل‌ها: `docs/FILES-fa.md`.

## این بخش چه می‌کند

ساختِ سندهای طراحی: کاتالوگِ محصول، ارائه (اسلاید) و طراحیِ UI/UX («Figma-lite») با «صحنه» (`scene.py`) به‌عنوان قراردادِ مشترکِ هندسه. چیدمان (`layout.py`) ⇒ حروف‌چینی (`typeset.py`) ⇒ خروجی‌ها: PDF (`pdf.py`)، PPTX (`pptx.py`)، PNG/JPG (`render_png.py`)، SVG (`render_svg.py`). ویدئو/سایت از راهِ `bridges.py` به نودِ پردازش و سایت‌ساز می‌روند.

هر عددِ متنِ هوش مصنوعی باید در منبعِ واقعی باشد (`guard.py`)؛ فونت‌ها فقط SIL OFL (`fonts.py`).

## ساختارِ فایل‌ها

| فایل | کار |
|---|---|
| `ai.py` | هوش مصنوعیِ استودیوی طراحی: همان مسیریابِ پروژه (Ollama روی سرورِ پردازش ⇐ متیس) با بازگشتِ قاعده‌ای. |
| `apps.py` | پیکربندیِ AppConfig این اپ در Django (اپ «design_studio»). |
| `brand.py` | کیتِ برند + «سبک» (look) + «پرسونا» برای استودیوی طراحی — از همان منبع‌هایی که ادیتورِ عکس و ایجنت می‌خوانند. |
| `bridges.py` | پل‌ها: «ویرایش در طراح» (ادیتورِ عکس)، «ساخت ویدیو» (سرورِ پردازش)، «ساختِ سایت از این طرح» (سایت‌ساز). |
| `catalog_doc.py` | سندِ کاتالوگ: ساختِ خودکارِ صفحه‌ها از محصولات، ساختنِ صحنه، و «چک‌لیستِ چاپخانه» (همان چک‌لیستِ راهنمای فایل‌ها). |
| `catalog_pages.py` | قالب‌های صفحهٔ کاتالوگ: جلد، فهرست، متن، شبکهٔ محصول، محصولِ ویژه (hero)، فهرستِ قیمت، لوک‌بوک، گام‌ها، جداکننده و پشتِ جلد. |
| `chagher.py` | (۱۴۰۵/۰۹/۱۶: فقط برای فروشگاهِ دارای «بستهٔ برندِ chagher» اجرا می‌شود؛ `GET /design/` در `sample` برچسب و توضیحِ دکمه را می‌دهد و رابط نامِ فروشگاه را نمی‌خواند.) «چغر» — بررسیِ واقعیِ کیفیتِ استودیوی طراحی با محصولِ خودِ مالک: یک کاتالوگ، یک ارائهٔ کوتاه و یک طرحِ UI صفحهٔ فرود که به سایت‌ساز (پیش‌نویس) می‌رود. |
| `colors.py` | رنگ: ابزارهای کوچکِ هگز، تباینِ WCAG و ساختنِ «پالتِ نقش‌ها» از کیتِ برند + «تمِ سبک» (looks). |
| `deck_doc.py` | سندِ ارائه (اسلاید): پیش‌نویسِ قاعده‌ای از محصولات و واقعیت‌های واقعی، پیش‌نویسِ هوش مصنوعی (با نگهبانِ عددِ ساختگی)، ساختنِ صحنه و بازبینی. |
| `deck_slides.py` | قالب‌های اسلاید (۱۹۲۰×۱۰۸۰ پیکسل): عنوان، فهرست، متن، محصول، مقایسه، آمار، خط زمان، تیم، دعوت به اقدام، جداکننده و تصویر. |
| `exports.py` | خروجی‌ها و «کدام فایل را به چه کسی بده»: PDF چاپی، PDF نمایشی، PNG/JPG هر صفحه، PPTX/PPSX، SVG، توکن‌ها و بسته‌های تحویل (چاپخانه، شبکه‌های اجتماعی، طراحِ بعدی، مشتری… |
| `fixtures.py` | دادهٔ ساختگیِ آزمون و خودآزمون (هیچ دادهٔ واقعیِ آدم‌ها نیست؛ فقط نام‌های نمونه، عکسِ تولیدشده و قیمتِ نمونه). |
| `fonts.py` | فونت‌های فارسیِ استودیوی طراحی: همان فونت‌های ادیتورِ عکس (همه SIL OFL 1.1) + مجوزِ هر کدام. |
| `guard.py` | نگهبانِ «عددِ ساختگی»: هر عددی که در متنِ هوش مصنوعی هست باید در منبعِ واقعی (محصولات، واقعیت‌های برند، شرحِ کاربر) هم باشد. |
| `images.py` | تصویرهای صحنه: مرجعِ متنی (``product:12``، ``photo:7``، ``logo``) ⇒ فایلِ واقعیِ همان فروشگاه. |
| `layout.py` | چیدمانِ خودکار (Auto Layout) شبیهِ Figma: قاب‌های «پشته» (عمودی/افقی) و «شبکه» با فاصلهٔ داخلی، فاصله و ترازِ فرزندها. |
| `models.py` | استودیوی طراحی: سندها (کاتالوگ، ارائه، طراحیِ UI)، خروجی‌های ساخته‌شده و نظرها. |
| `outline.py` | متن ⇒ منحنی (outline): هر خطِ متن با همان شکل‌دهیِ Pillow + raqm به ماسکِ پرجزئیات تبدیل و به چندضلعیِ دقیق برگردانده می‌شود. |
| `pdf.py` | نویسندهٔ PDF (بی‌وابستگی؛ فقط zlib + Pillow): صفحهٔ برداری با متنِ منحنی‌شده، عکسِ JPEG، شیب، خونریزی، علامتِ برش، پیوند و نشانک. |
| `pptx.py` | نویسندهٔ PPTX (بی‌وابستگی؛ فقط zipfile): هر صفحه/اسلاید یک اسلایدِ قابل‌ویرایش — متنِ زنده (راست‌به‌چپ)، شکل، تصویر، یادداشتِ گوینده و پیوند. |
| `products.py` | محصولاتِ فروشگاه ⇒ «عکسِ لحظه‌ای» (snapshot) برای کاتالوگ و ارائه. محصولِ «استعلام قیمت» (قیمتِ صفر + یادداشتِ «استعلام»؛ `apps/products/pricing.py`) `price=None` و `price_note="استعلام قیمت"` می‌گیرد: «رایگان» چاپ نمی‌شود و «فهرستِ قیمت» ساخته نمی‌شود. |
| `render_png.py` | رندرِ صحنه به PNG/JPG با Pillow: شکل، شیب، سایه، تصویر (cover/contain)، متنِ فارسی (raqm)، چرخش و علامتِ برش. |
| `render_svg.py` | رندرِ صحنه به SVG (خروجیِ فریم‌های UI): خودکفا، با تصویرِ جاسازی‌شده و متنِ منحنی (پیش‌فرض) یا متنِ زنده. |
| `scene.py` | «صحنه»: قراردادِ مشترکِ هندسه بینِ چیدمان‌ها و همهٔ خروجی‌ها. |
| `selftest.py` | خودآزمونِ استودیوی طراحی (برای «آزمونِ خودکارِ سرورِ پردازش» و دستِ‌ما). |
| `services.py` | لایهٔ سرویسِ استودیوی طراحی: ساخت و ذخیرهٔ سند، ویرایش‌ها (ops)، پیش‌نمایش، خروجی‌ها و نظرها. |
| `tasks.py` | کارهای Celery ِ استودیوی طراحی: ساختِ خروجی‌ها (PDF چاپی، بسته‌ها…) پشتِ صف تا درخواستِ وب منتظر نماند. |
| `typeset.py` | حروف‌چینی: اندازه‌گیری، شکستنِ خط، ترازِ دوطرفه و جاگیری با Pillow + raqm (همان موتورِ ادیتورِ عکس). |
| `ui_blocks.py` | بلوک‌های سایت‌ساز ⇒ گره‌های Auto Layout (طرحِ تقریباً نهایی برای فریم‌های UI). |
| `ui_doc.py` | سندِ طراحیِ UI/UX («Figma-lite» پیش از سایت‌ساز): فریم‌های دسکتاپ/تبلت/گوشی، قطعه‌های سایت‌ساز، توکن‌ها، پیوندِ نمونهٔ اولیه و «ساختِ سایت از این طرح». |
| `ui_frames.py` | فریم‌های UI ⇒ صحنه: توکن‌های طراحی (سبکِ ui-ux-pro-max + رنگِ برند)، متغیرهای روشن/تیره، Auto Layout، راهنمای سبک و نقطه‌های کلیکِ نمونهٔ اولیه. |
| `urls.py` | مسیرهای URLِ این اپ (به urls اصلی include می‌شود) (اپ «design_studio»). استفاده‌کننده‌ها: config/urls.py. |
| `views.py` | استودیوی طراحی — API پنل (همه زیرِ ``stores/<id>/design/``). |

زیرپوشه‌ها:

- `licenses/` — 0 فایلِ پایتون
- `management/` — 2 فایلِ پایتون

## مدل‌های دیتابیس

- `DesignDoc` — یک سندِ طراحی (ارائه/کاتالوگ/پوستر…) با داده‌های JSON و شمارندهٔ نسخه.
- `DesignExport` — یک درخواستِ خروجی‌گرفتن (PDF/PNG/ویدئو/…) از یک سند با وضعیت و پیشرفت.
- `DesignComment` — نظر روی یک فریم (و جای دقیق روی آن) — برای بازبینیِ طرح پیش از سایت‌ساز.

> تغییرِ مدل یعنی مهاجرت: `cd backend && ../venv/bin/python manage.py makemigrations <app>` سپس `migrate`؛ پیش از مهاجرتِ دیتابیسِ زنده نسخهٔ پشتیبان بگیرید.

## مسیرهای API/صفحه (از urlهای واقعیِ Django)

- `GET /api/v1/design/fonts/<str:key>/<int:weight>.ttf` ⇐ FontFileView
- `GET /api/v1/stores/<int:store_id>/design/` ⇐ OverviewView
- `POST /api/v1/stores/<int:store_id>/design/sample/` ⇐ SampleView
- `GET /api/v1/stores/<int:store_id>/design/ui/catalog/` ⇐ UiCatalogView
- `GET / POST /api/v1/stores/<int:store_id>/design/docs/` ⇐ DocListView
- `DELETE / GET / PATCH /api/v1/stores/<int:store_id>/design/docs/<int:pk>/` ⇐ DocView
- `POST /api/v1/stores/<int:store_id>/design/docs/<int:pk>/ops/` ⇐ OpsView
- `GET /api/v1/stores/<int:store_id>/design/docs/<int:pk>/scene/` ⇐ SceneView
- `GET /api/v1/stores/<int:store_id>/design/docs/<int:pk>/preview/<str:page>.png` ⇐ PreviewView
- `GET / POST /api/v1/stores/<int:store_id>/design/docs/<int:pk>/exports/` ⇐ ExportListView
- `POST /api/v1/stores/<int:store_id>/design/docs/<int:pk>/designer/` ⇐ DesignerView
- `POST /api/v1/stores/<int:store_id>/design/docs/<int:pk>/video/` ⇐ VideoView
- `POST /api/v1/stores/<int:store_id>/design/docs/<int:pk>/site/` ⇐ SiteView
- `POST /api/v1/stores/<int:store_id>/design/docs/<int:pk>/ai/` ⇐ AiView
- `GET / POST /api/v1/stores/<int:store_id>/design/docs/<int:pk>/comments/` ⇐ CommentListView
- `DELETE / PATCH /api/v1/stores/<int:store_id>/design/comments/<int:cid>/` ⇐ CommentView
- `DELETE / GET /api/v1/stores/<int:store_id>/design/exports/<int:pk>/` ⇐ ExportView
- `GET /api/v1/stores/<int:store_id>/design/exports/<int:pk>/download/` ⇐ ExportDownloadView

## کارهای پس‌زمینه (Celery)

- تسک `run_export_task` در `tasks.py`

## دستورهای manage.py

- `python manage.py design_chagher_drafts` — (پیش‌فرض: قدیمی‌ترین فروشگاهِ دارای «بستهٔ برندِ chagher»؛ یا `--store`) ساختِ سه پیش‌نویسِ «چغر» در استودیوی طراحی (کاتالوگ، ارائهٔ کوتاه، طرحِ صفحهٔ فرود) و فرستادنِ طرحِ UI به سایت‌ساز به‌صورتِ پیش‌نویس.
- `python manage.py design_selftest` — خودآزمونِ بی‌گره: ``python manage.py design_selftest`` (خروجی ۰ = قبول).

## وابستگی به اپ‌های دیگر

از این اپ‌ها import می‌کند (تعدادِ importها): `projects` (12)، `photoedit` (10)، `compute` (6)، `products` (3)، `ai` (2)، `looks` (2)، `common` (2)، `stores` (2)، `ideabank` (1).

## آزمون‌ها

فایل‌های آزمون: `tests_c21.py`، `tests_docs.py`، `tests_engine.py`، `tests_exports.py`، `tests_fixround.py`، `tests_fixture_paths.py`، `tests_inquiry.py`، `tests_marketfix.py`، `tests_round3.py`، `tests_bidi_tables.py` (۱۲/۱۳: ترتیبِ عدد/تلفنِ فارسی و جهتِ خانه‌های جدول).

جای خالیِ عکس: `products.brand_visuals(store)` تصویرِ صحنهٔ شخصیتِ برند را برای محصولِ بی‌عکس می‌دهد (`snapshot` خودکار؛ برای سندِ نمونه/دستی گامِ `visuals` در `mktplan.repair`)؛ آمارِ «عددهای واقعی» از `products.site_totals`؛ «دربارهٔ…» از `catalog_doc.about_extras`.

اجرا:

```
cd backend && ../venv/bin/python -X utf8 manage.py test apps.design_studio --noinput
```

(روی سرور، کارهای سنگین با `flock -w 3600 /root/nm-heavy.lock <دستور>` پشتِ هم اجرا شوند.)

## اگر خواستید X را عوض کنید ⇐ این فایل‌ها

- **عکسِ بی‌برشِ شبکهٔ کاتالوگ** ⇐ تنظیمِ `image_fit=contain` (catalog_pages.py `_product_image`؛ پیش‌فرض `cover`)
- **قالبِ صفحهٔ کاتالوگ/اسلاید تازه** ⇐ catalog_pages.py یا deck_slides.py + ثبت در catalog_doc.py / deck_doc.py
- **نوعِ خروجیِ تازه** ⇐ exports.py + services.run_export + یک نویسندهٔ جدید مثل pdf.py
- **بلوکِ سایت‌ساز ⇒ طراحیِ UI** ⇐ ui_blocks.py و ui_frames.py
- **APIِ پنل** ⇐ views.py و urls.py
- **مدل‌ها** ⇐ models.py (+ مهاجرت)

## دورِ سومِ «آمادگیِ بازار» (۱۲/۰۷)

- **جدولِ سایز و کد** ⇐ `products.py` (`snapshot` جدولِ کامل را ساخت‌یافته در `row["table"]` نگه می‌دارد؛ `parse_size_table`، `size_table`، `sample_codes`)، `catalog_pages.size_table` (ستونِ کدِ گشاد، کدِ بلند دوخطی)، `catalog_doc.sync_table_pages`/`_table_page_missing`، `typeset._split_long` (شکستن بعد از «-»). سندِ قدیمی با «به‌روزرسانیِ محصولات» یا `mktplan_repair --only docs` جدولِ تازه می‌گیرد.
- **جهتِ کد و عدد** ⇐ `apps/common/bidi.py` (از `photoedit/textlayer._shape` و `text_overlay.shape_rtl`)، `pptx.py` (LRM)، `render_svg.py` (جداساز). متنِ ذخیره‌شدهٔ سند دست‌نخورده می‌ماند.
- **لوک‌بوک** ⇐ `products.lookbook_images` + `images.ImageSource.quality`/`content_metrics`: فقط عکسِ بزرگ (ضلعِ کوتاه ≥ ۶۰۰)، نه‌چندان کشیده، پُر و چگال (نمای انفجاریِ پراکنده کنار می‌رود)؛ قابِ هر عکس «contain» با زمینهٔ سفید است (کالا بریده یا بزرگ‌نمایی نمی‌شود)؛ کمتر از ۳ عکسِ شایسته ⇒ بی‌لوک‌بوک.

## دورِ «بازبینیِ بازارِ ۴» (۱۲/۱۳): رقمِ فارسی و جهتِ خانه‌های جدول

- **رقمِ فارسی/عربی در جداسازی** ⇐ `apps/common/bidi.py`: تلفنِ «۰۹۱۹ ۹۱۲ ۲۵۱۷»، کسرِ «۱ ۱/۲»، «۶٫۳ bar»، «۲۰ × ۳۰» و کدِ رقمِ فارسی هم یک قطعهٔ چپ‌به‌راست‌اند (پیش‌تر فقط `[A-Za-z0-9]`). همهٔ مسیرها از همان می‌گذرند: PNG/PDF/SVG-منحنی (`photoedit/textlayer._shape`)، SVGِ متنی (`render_svg`)، PPTX با LRM (`pptx.py`)، لایهٔ متنِ قابلِ‌جست‌وجوی PDF (`pdf._visual`؛ python-bidiِ نسخهٔ Rust با جداساز)، پوسترِ فروشگاه (`text_overlay.shape_rtl`) و تامبنیل (`thumbs/typo._shape`). در نتیجه کاتالوگ (صفحهٔ فهرست و پشتِ جلد)، ارائه (اسلایدِ دعوت و کارتِ مقایسه) و صفحهٔ فرود (CTA و پاورقی) تلفن و سایز را به ترتیبِ درست می‌کشند.
- **جهتِ صریحِ هر خانهٔ جدول** ⇐ `catalog_pages.cell_dir` (= `bidi.content_dir`): خانهٔ «مشخصات»ِ جدولِ سایز و کد و نام/توضیح/قیمتِ فهرستِ قیمت با حرفِ فارسی ⇒ `dir="rtl"` (قطعه‌های لاتین داخلش جدا می‌شوند)؛ سایزِ «۹۰ mm» و کد ⇒ `"ltr"`. پیش‌تر `dir=auto` بود و خانهٔ «۹۰ mm · بات فیوژن · ۲۶ · ۶٫۳ bar» با «mm» چپ‌به‌راست و درهم کشیده می‌شد.
- **«auto» در حروف‌چینی** ⇐ `typeset.is_rtl`: هر حرفِ فارسی ⇒ راست‌به‌چپ (نه «اولین حرفِ قوی»)؛ `typeset.wrap` و ترازِ دوطرفه قطعهٔ چندواژه‌ای (تلفن) را یک واژه می‌بینند (`bidi.split_words`).
- **عنوانِ کادرِ تماسِ فهرست** ⇐ `catalog_pages.help_title`: کالای کددار «برای قیمت و موجودی و سفارش با کد»، استعلامی «برای قیمت، موجودی و سفارش»، نرم‌افزار/خدمتِ قیمت‌دار «برای پرسش و سفارش» (کاتالوگِ چغر عبارتِ کالای آبیاری داشت).
- **کشِ پیش‌نمایش** ⇐ `services.RENDER_REV` در نامِ فایلِ کش (`r<rev>-<RENDER_REV>-…png`): کشِ PNG با `rev`ِ سند کلید می‌خورد و با استقرارِ کد عوض نمی‌شد؛ با عوض‌شدنِ خروجیِ رندر این ثابت را بالا ببرید. خروجی‌های ساخته‌شدهٔ قبلی (PDF/PPTX/ZIP در «خروجی‌ها») همان می‌مانند؛ خروجیِ تازه رندرِ درست دارد.
- آزمون: `tests_bidi_tables.py` (رندرِ واقعیِ ردیف‌های جدول با Pillow/raqm و مقایسهٔ پیکسلیِ ترتیب، PPTX، SVG، ترازِ دوطرفه، کادرِ تماس، کش).

## قراردادِ مستندسازی

هر فایل یک docstring ماژول (کارِ فایل، اجزای اصلی، چه کسی آن را صدا می‌زند) و هر کلاس/تابع یک docstring (کار، ورودی/خروجی، اثرِ جانبی) دارد. اگر کدی را عوض کردید، docstringِ همان تابع را هم به‌روز کنید. بررسیِ اینکه یک تغییرِ مستندسازی «فقط کامنت» بوده: `python tools/check_comments_only.py`.

## مدلِ سه‌بعدیِ محصول در کاتالوگ

`products.snapshot` برای محصولی که در «مدل سه‌بعدی از عکس» (`apps.product3d`) مدلِ آماده و عمومی دارد `model3d_url` می‌گذارد (فقط وقتی `PUBLIC_BASE_URL` نشانیِ کامل است) و `catalog_pages.hero` روی عکسِ محصول یک QR ِ «سه‌بعدی و AR» می‌کشد. اپِ product3d نصب نباشد هیچ اثری ندارد.
