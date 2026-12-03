# ورودِ فروشگاه از روی سایت (site_import)

> مسیر: `backend/apps/site_import/` — این فایل را کسی که بخواهد این بخش را **بدونِ کمکِ Claude** بفهمد و تغییر بدهد می‌خواند. فهرستِ کاملِ فایل‌ها: `docs/FILES-fa.md`؛ شرحِ کاربری و نتیجهٔ اولین اجرای واقعی: `docs/site-import-fa.md`.

## این بخش چه می‌کند

سایتِ **خودِ مالک** را مؤدبانه می‌خزد و از روی آن فروشگاهِ NM می‌سازد: فروشگاه (نام، رنگ‌ها، لوگو، تلفن/واتساپ، توضیح)، پروفایلِ برند («دانشِ برند»، سیاست‌ها، لحن، تلفظ)، شخصیتِ گفتار، سبکِ برندِ ادیتورِ عکس، درختِ دسته‌ها و **مهم‌ترین محصول‌ها** با جدولِ سایز/کدِ فشرده، ویژگی‌ها و یک عکسِ سبک (حالتِ «کامل» با ``--full``). هیچ‌چیزِ مخصوصِ یک سایت در کد نیست؛ تشخیص با ساختارِ عمومیِ صفحه است (جدولِ دارای ستونِ کد، JSON-LD، breadcrumb، `<details>`).

اصل‌ها (با آزمون پشتیبانی می‌شوند):

1. **فقط واقعیتِ سایت.** قیمتی که در سایت نبود ۰ می‌ماند و «استعلام» در یادداشتِ محصول نوشته می‌شود؛ موجودی ثبت نمی‌شود (وضعیتِ «پیش‌سفارش»)؛ آمار، گواهی و جایزهٔ ساختگی نیست. هرچه نبود در گزارشِ «چه نبود» (`missing`) برای مالک نوشته می‌شود.
2. **مؤدبانه.** یک درخواست در ثانیه (کمینه، حتی اگر کاربر کمتر بدهد)، `robots.txt` و `Crawl-delay` رعایت می‌شود، فقط همان میزبان، فایل‌های ثابت جدا و تکه‌تکه (`Range`) گرفته می‌شوند.
3. **قابل‌ادامه و بی‌تکرار.** خزش از `index.json` ادامه می‌یابد؛ ورودِ دوباره فروشگاه، دسته یا محصولِ تکراری نمی‌سازد (نگاشتِ `SiteImportItem`) و محصولِ بی‌تغییر را دوباره نمی‌نویسد.
4. **ایمن.** از API، نشانیِ داخلی (`127.0.0.1`، شبکهٔ خصوصی…) رد می‌شود (ضدِ SSRF)؛ هر کاربر هم‌زمان یک ورودِ فعال دارد.
5. **با همان سرویس‌های پنل.** فروشگاه با `StoreSerializer` (همان فرمِ پنل)، شخصیتِ گفتار با `brandchar.persona_store`، سبکِ عکس با `photoedit.brand`؛ SQL خام نیست.
6. **سبک، نه همه‌چیز** (خواستهٔ مالک ۱۴۰۵/۰۹/۱۲: «فقط مهم‌ها؛ فروشگاه را بی‌خودی سنگین نکن»). پیش‌فرض: حداکثر ۴۸ محصولِ مهم (چرخشی بینِ دسته‌ها؛ در هر دسته پرسایز/دارای‌توضیح اول، قطعهٔ جانبی مثلِ واشر آخر)، یک عکسِ WebP ِ ≤۱۲۰۰px با کیفیتِ ۸۰، **بدونِ ردیفِ ProductVariant** (جدولِ سایز/کد متنِ فشرده در توضیحِ محصول؛ شمارِ واقعیِ سایزها در ویژگی «تعداد سایز»)، و دادهٔ خامِ خزش بعد از ورود پاک می‌شود (فقط ``snapshot.json`` می‌ماند). شمارِ واقعیِ هر دستهٔ سایت (چند خانواده، چند کد) در ``SiteImportItem.data`` نگه داشته می‌شود تا آمارِ پوستر/کپشن راست بماند. جزئیات و گزینه‌ها: ``lean.py``.
7. هیچ‌چیز منتشر یا فرستاده نمی‌شود.

## مسیرِ کار

```
نشانیِ سایت ─► crawler.SiteCrawler (صفحه‌های HTML ⇒ NM_DATA_DIR/site_crawls/<میزبان>/pages/…، index.json)
            ─► services.crawl_site ─► download_asset (CSS، لوگو، عکس ⇒ assets/…)
            ─► snapshot.build_snapshot (extract.parse_page برای هر صفحه) ⇒ snapshot.json
            ─► lean.slim_snapshot (فقط محصولِ مهم، یک عکس، سایزِ فشرده؛ شمارِ واقعیِ دسته‌ها ثبت)
            ─► importer.Importer.run ⇒ فروشگاه + لوگو + پروفایل + دسته‌ها + محصول‌ها
            ─► purge_raw (دادهٔ خام پاک؛ فقط snapshot.json می‌ماند)
            ─► (اختیاری) marketing_plan_run ⇒ برنامهٔ بازاریابی (apps/mktplan)
```

## ساختارِ فایل‌ها

| فایل | کار |
|---|---|
| `crawler.py` | خزندهٔ مؤدب: صف، robots، تأخیر، ادامه از `index.json`، قفلِ فایل، گرفتنِ فایلِ ثابت با `Range`. |
| `extract.py` | خواندنِ یک صفحه: عنوان، breadcrumb، عکس‌ها، جدول‌ها، JSON-LD، پرسش‌وپاسخ (`details` و `dt` ِ پرسشی)، مراحل، تماس، لوگو. |
| `snapshot.py` | تبدیلِ صفحه‌های خزیده به «تصویرِ لحظه‌ایِ سایت»: برند، رنگ‌ها، لوگو، دسته‌ها، محصول‌ها، متن‌های دانش و فهرستِ «چه نبود». |
| `branding.py` | لوگو (SVG ⇒ PNG)، متنِ «دانشِ برند»، پروفایل، شخصیتِ گفتار، تلفظ و کیتِ طراحی از روی snapshot و بریفِ اختیاریِ مالک. |
| `importer.py` | ساختِ فروشگاه، دسته‌ها و محصول‌ها (بی‌تکرار) با سرویس‌های خودِ NM. |
| `services.py` | هماهنگ‌کننده: خزش ⇒ snapshot ⇒ سبک‌کردن ⇒ ساخت ⇒ پاک‌کردنِ دادهٔ خام؛ `export_pack` (بستهٔ فشرده)، `purge_raw`، `category_totals`؛ بررسیِ نشانی؛ ثبتِ وضعیت در `SiteImport`. |
| `lean.py` | حالتِ سبک (شمارِ **اعلام‌شدهٔ خودِ سایت**، مثلاً «۳۲۵ کالا»، بر شمارِ شمرده‌شدهٔ جدول‌ها مقدم است: `declared_counts`، `with_declared`):  `ImportOptions` (پیش‌فرض‌های سبک و `full()`)، `select_products` (انتخابِ چرخشیِ محصولِ مهم)، `slim_snapshot`، `convert_image` (WebP ِ ≤۱۲۰۰px)، `compact_table` (متنِ فشردهٔ سایز/کد)، شمارِ واقعیِ دسته‌ها. تابع‌های خالص. |
| `models.py` | `SiteImport` (یک ورود و وضعیتش) و `SiteImportItem` (نگاشتِ چیزِ سایت ⇐ ردیفِ NM + `data`: شمارِ واقعیِ دسته در سایت). |
| `views.py` / `urls.py` | API: `POST/GET /api/v1/site-import/`، `GET /api/v1/site-import/<id>/`. |
| `tasks.py` | کارِ Celery (`run_import_task`، صفِ `ai`) برای ورود از API. |
| `management/commands/site_store_import.py` | همان ورود از خطِ فرمان (و ساختِ برنامهٔ بازاریابی بعد از آن). |
| `testkit.py` | سایتِ ساختگیِ «آکمه» (بدونِ شبکه) برای آزمون‌ها؛ هیچ دادهٔ واقعی‌ای نیست. |
| `tests.py` | آزمون‌ها: خزنده، استخراج، snapshot، ساختِ فروشگاه (حالتِ کامل)، بی‌تکراری، API. |
| `tests_fixes.py` | آزمونِ رفعِ ایرادها: شمارِ اعلام‌شدهٔ سایت مقدم است، ورودیِ نامعتبرِ API ⇒ ۴۰۰، ورودِ نیمه‌کارِ مانده بسته می‌شود، ضربانِ ورودِ زنده. |
| `tests_lean.py` | آزمونِ حالتِ سبک: گزینه‌ها، انتخابِ محصولِ مهم، عکسِ WebP، متنِ فشرده، شمارِ واقعیِ دسته، بستهٔ فشرده، پاک‌کردنِ خزشِ خام، آمارِ «خط‌های محصول». |
| `migrations/0001_initial.py` | جدول‌های `SiteImport` و `SiteImportItem`. |

## مدل‌های دیتابیس

- `SiteImport` — یک ورودِ فروشگاه از یک سایت (مالک، فروشگاه، نشانی، وضعیت: `PENDING ⇒ CRAWLING ⇒ BUILDING ⇒ DONE/FAILED`، شمارنده‌ها، گزارشِ «چه نبود» و هشدارها).
- `SiteImportItem` — نگاشتِ (فروشگاه، نوع: دسته/محصول، نشانیِ سایت) ⇐ شناسهٔ ردیفِ ساخته‌شده + اثرانگشتِ محتوا؛ کلیدِ یکتا همین سه‌تاست. `data` (JSON): برای دسته `{families, variants, imported, site_name}` = شمارِ **واقعیِ سایت** و تعدادِ محصولِ آمده در NM.

> دادهٔ خامِ خزش (`pages/`، `assets/`، `index.json`) در دیتابیس و مخزن نیست و پس از ورودِ موفق **پاک می‌شود** (مگر `--keep-raw`)؛ فقط `NM_DATA_DIR/site_crawls/<میزبان>/snapshot.json` (حقایقِ استخراج‌شده، < ۱ مگابایت) می‌ماند.

## مسیرهای API

- `GET /api/v1/site-import/` — ورودهای قابلِ‌دیدنِ کاربر (تازه‌ترین اول، حداکثر ۳۰): ورودهای فروشگاه‌هایی که مالک/عضوِ آن‌هاست + ورودهای بی‌فروشگاهِ خودش.
- `POST /api/v1/site-import/` `{url, store_id?, languages?, name?, brief?, max_pages?, download_images?, max_products?, full?}` ⇒ ۲۰۲؛ کار در Celery. پیش‌فرض سبک؛ `max_products` ۱۰ تا ۲۰۰؛ `full: true` (ورودِ کامل و سنگین) فقط برای کارکنان. خطا: ۴۰۰ (نشانیِ نامعتبر/داخلی)، ۴۰۹ (ورودِ دیگری در جریان است). سقفِ صفحه ۴۰۰ (کارکنان ۱۵۰۰).
- **ایمنیِ ورودی و ورودِ مانده:** `store_id` غیرعددی ⇒ ۴۰۰ (فارسی)، `languages` غیرِ فهرست نادیده؛ خزش/ساخت هر ~۲۰ ثانیه ضربان می‌زند (`services._beating`) و `SiteImport.objects.expire_stale()` ورودِ بی‌ضربانِ بیش از ۲۰ دقیقه (در صف ۳۰) را «ناموفق» می‌کند (در فهرست، جزئیات و ورودِ تازه) تا کاربر با ۴۰۹ و کارتِ چرخان گیر نماند.
- `GET /api/v1/site-import/<id>/` — وضعیت، شمارنده‌ها، «چه نبود» و هشدارها (مالک/عضوِ فروشگاهِ همان ورود؛ ورودِ بی‌فروشگاه فقط شروع‌کننده؛ دیگران ۴۰۴). دیدن/شمارشِ ورودها از `SiteImport.objects.visible_to(user)` / `started_by(user)` می‌آید (لایهٔ `apps.stores.access`)، نه از فیلترِ مستقیمِ مالک؛ آزمونِ `OwnershipQueryBoundaryTests` این را نگه می‌دارد.

صفحهٔ پنل: کارتِ «ساخت فروشگاه از روی سایت» در داشبوردِ فروشگاه‌ها (`frontend/src/features/stores/SiteImportCard.tsx`) که پس از «+ فروشگاه جدید» دیده می‌شود.

## دستورِ manage.py

```
python manage.py site_store_import --url https://example.com --owner-id 2                 # خزش + ساخت
python manage.py site_store_import --url https://example.com --like-store 34              # مالک را از فروشگاهِ ۳۴ بردار
python manage.py site_store_import --url https://example.com --owner-id 2 --no-crawl      # از خزشِ ذخیره‌شدهٔ قبلی (بی‌شبکه)
python manage.py site_store_import --url https://example.com --snapshot-only              # فقط خزش و snapshot؛ بدونِ نوشتن در دیتابیس
python manage.py site_store_import --url … --owner-id 2 --brief brief.json --plans starter,lines --lines "نامِ دسته۱,نامِ دسته۲"
# حجم (پیش‌فرض سبک):
python manage.py site_store_import --url … --owner-id 2 --max-products 60 --max-images 2 --image-px 1200 --image-quality 80 --variant-rows 0 --keep-raw
python manage.py site_store_import --url … --owner-id 2 --full                                  # همه‌چیز (سنگین)
python manage.py site_store_import --url … --source-dir خزشِ_خام --export-pack بسته            # بستهٔ فشرده (دیتابیس دست‌نخورده)
python manage.py site_store_import --url … --owner-id 2 --source-dir بسته --no-crawl           # فروشگاه از روی بسته، بی‌شبکه
```

`--brief` فایلِ JSON اختیاریِ مالک است و فقط قضاوت‌هایی را پر می‌کند که از صفحه‌ها درنمی‌آید: `target_audience`، `tone`، `brand_voice`، `pronunciations` (تلفظِ نامِ برند برای صدا)، `values`، `do_words`، `dont_words`، `business_rules_extra` و …؛ بریف را زیرِ `NM_DATA_DIR` نگه دارید، نه در مخزن.

## چه چیزی را عوض کنم؟

| می‌خواهم … | ببین |
|---|---|
| یک نوعِ صفحه یا ساختارِ HTML ِ تازه شناخته شود | `extract.py` (خواندنِ صفحه) و `snapshot.py` (تشخیصِ محصول/دسته) |
| متنِ «دانشِ برند» یا پروفایل عوض شود | `branding.knowledge_text` / `branding.profile_fields` |
| قاعدهٔ قیمت/موجودی/ویژگیِ محصول | `importer.Importer._product_values` / `_attributes` |
| سقفِ صفحه، تأخیر، robots | `crawler.CrawlConfig` و `services.API_MAX_PAGES`، `views.ImportListView` |
| سقف و قاعدهٔ انتخابِ «محصولِ مهم»، اندازه/کیفیتِ عکس، متنِ فشردهٔ سایز | `lean.ImportOptions`، `lean.select_products` / `product_score`، `lean.convert_image`، `lean.compact_table` |

## وابستگی به اپ‌های دیگر

`stores` (فروشگاه و اجازه)، `products` (دسته، محصول، سایز، ویژگی، عکس)، `brandchar` (شخصیتِ گفتار)، `photoedit` (سبکِ برند)، `common` (ارقامِ فارسی)، `mktplan` (برنامهٔ بازاریابی، فقط در فرمان)؛ ایمنیِ شبکه: `services/safenet`.

## آزمون‌ها

```
cd backend && ../venv/bin/python -X utf8 manage.py test apps.site_import --noinput          # tests.py (کامل) + tests_lean.py (سبک)
```
