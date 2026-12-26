# تجارتِ خارجی (واردات، صادرات، آموزش)

> مسیر: `backend/apps/trade/` — این فایل را برای توسعه‌دهنده‌ای نوشته‌ایم که قرار است بدونِ Claude کد را بفهمد و عوض کند.
> مستندات: [`docs/trade/DESIGN-fa.md`](../../../docs/trade/DESIGN-fa.md) (طراحی)، [`RESEARCH-fa.md`](../../../docs/trade/RESEARCH-fa.md) (پژوهش و منبع‌ها)، [`API-fa.md`](../../../docs/trade/API-fa.md) (مسیرها و بدنه‌ها)، [`SOURCES-fa.md`](../../../docs/trade/SOURCES-fa.md) (دادهٔ همراه و مجوز).

اپِ `trade` پروندهٔ واردات و صادرات را با **ماشینِ مرحله** (۹ و ۱۱ مرحله)، اسنادِ PDF (پیش‌فاکتور، فاکتور، پکینگ‌لیست؛ fa/en/bi)، ماشین‌حساب‌ها (بهای تمام‌شدهٔ واردات، قیمتِ صادراتی، تبدیلِ اینکوترمز، کانتینر، مهلت‌های L/C، تبدیلِ ارز، نمرهٔ بازار)، نرخِ ارز، محموله، پرداخت، اعتبارِ اسنادی، تعهدِ ارزی (رفعِ تعهد)، چک‌لیستِ انطباق، هشدارِ درون‌برنامه‌ای، گزارش و اکسل مدیریت می‌کند — و **آموزش می‌دهد**: دورهٔ ۱۴ فصلی، ۵۱ درس، ۷۵ پرسشِ آزمون، ۱۷۴ واژه و ۸۷ راهنمای بافتاری. پنل: رابطِ React و ردیف‌های رجیستریِ پنل («تجارت خارجی»، ۱۳ صفحه؛ ردیف‌های آماده در `docs/trade/registry-rows.txt`) در بخشِ ۲ ساخته می‌شود. دورِ دوم نمایشگاه، استعلام و مقایسه، اظهارنامهٔ گمرکی، هزینهٔ پرونده (برآورد در برابر واقعی)، قیمت و آمارِ بازار و قیفِ طرف‌ها را افزود (`models_ext.py` و همراهانش).

## قاعده‌های اصلی

* همهٔ مبلغ‌ها `Decimal` و در API **رشته**؛ ریال واحدِ پایه و ریالِ صحیح؛ جمع‌ها دقیقاً می‌خورند (`calc.allocate`).
* **هیچ نرخِ مقرراتی در کد نیست**: همه در `RegParam` / `TariffEntry` / `TradeSettings` با منبع، تاریخِ بررسی و میزانِ اطمینان (`official|secondary|guess`).
* دسترسی `access.TRADE`: مالک/مدیر می‌نویسند؛ بیننده می‌خواند؛ پشتیبان/بازاریاب هیچ؛ غیرِ عضو ۴۰۴. مرجع و آموزش سراسری‌اند؛ پیشرفتِ درس و آزمون به کاربر وصل است.
* هیچ چیزی بیرونِ برنامه فرستاده نمی‌شود (هشدارها فقط درون‌برنامه‌ای)؛ تنها شبکهٔ اختیاری: دریافتِ نرخ از نشانیِ خودِ مدیر و فقط وقتی روشن باشد.
* هر فایل و تابع داکسترینگِ فارسی دارد.

## راه‌اندازی

```bash
cd backend
python manage.py migrate trade      # 0001_initial + 0002_seed (مرجع، HS، آموزش) + 0003_ext_market_customs (افزوده‌ها) + 0004 (فایلِ خصوصی) + 0005 (نامِ فارسیِ HS + کلیدواژه) + 0006 (عمقِ آموزش) + 0007 (عمقِ ۷ درس و واژه‌نامهٔ کامل)
python manage.py trade_seed         # دوباره‌اجراپذیر؛ فقط ردیفِ نبوده را می‌سازد
python manage.py trade_seed --refresh   # ⚠ متنِ ردیف‌های موجود را به پیش‌فرضِ کد برمی‌گرداند (ویرایشِ ادمین را بازنویسی می‌کند)
python manage.py test apps.trade --noinput
```

## فایل‌ها

| فایل | کارش |
|---|---|
| `models_ref.py` | دادهٔ مرجعِ سراسری: Country، Currency، Incoterm، ContainerType، RegParam، HsSection/HsChapter/HsHeading |
| `models_core.py` | مدل‌های کار (همه به `Store` وصل): TradeSettings، Party، PartyNote، TradeProduct، Deal، DealLine/Stage/Task/Document/Event، GeneratedDocument، Shipment (+Container/Milestone)، Payment، LetterOfCredit (+LcDocument)، CurrencyCommitment (+Settlement)، ComplianceItem، ExchangeRate، TariffEntry، CostEstimate، MarketStudy، AlertAck |
| `models_learn.py` | آموزش: Course، Module، Lesson، GlossaryTerm، Quiz/QuizQuestion، HelpTopic، LessonProgress، QuizAttempt |
| `models.py` | هر سه فایلِ مدل را برای جنگو یک‌جا وارد می‌کند |
| `calc.py` | ماشین‌حساب‌های خالصِ Decimal (بی‌دیتابیس) — `landed_cost`، `export_price`، `convert_incoterm`، `container_fit`، `lc_check`، `convert_currency`، `market_score`، `allocate` |
| `stages.py` | قالبِ مرحله/کار/سند/انطباق/نقطه‌های مسیرِ محموله (داده‌محور؛ شرط‌های `when`) |
| `services.py` | ساختِ پرونده و برنامه، ماشینِ مرحله (complete/block/unblock/skip/reopen)، شماره‌گذاری (TRI/TRE/PI/CI/PL/QT)، محموله، L/C، تعهد، نرخ، تعرفه، جست‌وجوی HS |
| `params.py` | خواندنِ RegParam و تنظیماتِ فروشگاه + گزارشِ کهنگی |
| `alerts.py` | هشدارهای درون‌برنامه‌ای از روی دادهٔ جاری + «دیدم» (AlertAck) |
| `rates.py` | نرخِ ارز: ثبتِ دستی و دریافتِ اختیاری (پیش‌فرض خاموش) |
| `reports.py`، `xlsx.py` | گزارش‌ها و اکسلِ راست‌به‌چپ (فقط zipfile و XML) |
| `pdfkit.py`، `docs_pdf.py` | نویسندهٔ PDF (فونتِ وزیرمتن جاسازی‌شده، راست‌به‌چپ، شکستنِ صفحه) و ساختِ اسناد از «عکسِ لحظه‌ایِ» پرونده |
| `serializers.py`، `views.py`، `views_learn.py`، `urls.py` | API (فروشگاهی زیرِ `/api/v1/stores/<id>/trade/…` و سراسری زیرِ `/api/v1/trade/…`) |
| `admin.py` | ادمینِ فارسی (مرجع و آموزش قابل‌ویرایش؛ پرونده‌ها فقط‌خواندنی) |
| `textnorm.py` | جست‌وجوی فارسیِ نرمال‌شده (HS، واژه‌نامه، درس، کشور و فهرست‌های فروشگاهی): ی/ک عربی، اعراب، همزه، ZWNJ ⇔ فاصله، رقم‌ها |
| `learn_extra.py` | درس‌ها/پرسش‌ها/واژه‌های تازه و بخش‌های افزوده به درس‌های موجود (`seed_learn.all_modules` اعمال می‌کند؛ مهاجرتِ ۰۰۰۶ به دیتابیسِ موجود می‌رساند) |
| `seed_ref.py`، `seed_hs_fa.py`، `seed_learn.py` | ریختنِ مرجع، نامِ فارسیِ HS، دوره/واژه‌نامه/راهنما (idempotent؛ با `get(نامِ مدل)` روی مدلِ واقعی و مدلِ مهاجرت) |
| `learn_mod_a.py`، `learn_mod_b.py`، `learn_mod_c.py` | متنِ ۱۳ فصل (۴۱ درس + آزمون) |
| `learn_glossary.py`، `learn_help.py`، `learn_sources.py` | واژه‌نامه، راهنمای بافتاری، منبع‌ها و سازندهٔ «حقیقتِ متغیر» |
| `learn_glossary_plus.py` + `learn_gloss_a/b/c.py` | تعریفِ کامل و مثالِ فارسی برای هر ۱۷۴ واژه (روی متنِ کوتاهِ `learn_glossary.py` می‌نشیند؛ `UNCERTAIN` = واژه‌های دارای «توجه:») |
| `learn_depth.py` | عمقِ ۷ درسِ کم‌عمق (بدنه، نکته‌های کلیدی، حقیقتِ متغیرِ دارای منبع و تاریخ)؛ `learn_extra` ادغام می‌کند و مهاجرتِ ۰۰۰۷ به دیتابیسِ موجود می‌رساند |
| `inputs.py` | اعتبارسنجیِ ورودیِ API: شناسه/سال/تاریخ/مبلغ/فهرستِ هزینه‌ها ⇒ `TradeError` فارسی (۴۰۰)؛ ویوها و `docs_pdf.make_snapshot` از همین استفاده می‌کنند برچسبِ فارسیِ فیلتر (`filter_label`) و `fa_num` برای رقمِ فارسی در پیام‌ها. |
| `seed_data/` | `hs2022_en.json` (PDDL)، `hs_headings_fa.txt` و `hs_headings_fa2.txt` (ترجمهٔ ما؛ همهٔ سرفصل‌ها) و `hs_keywords_fa.txt` (کلیدواژهٔ جست‌وجو) — در `data/` نگذارید؛ `.gitignore` ریشه آن را نادیده می‌گیرد |
| `management/commands/trade_seed.py` | دستورِ ریختنِ دادهٔ مرجع و آموزش |
| `management/commands/trade_backfill_milestones.py` | پرکردنِ بازاجراپذیرِ «تاریخِ برنامه»ی نقطه‌های مسیرِ محموله‌های موجود از ETD/ETA (`--dry-run`، `--store N`) |
| `migrations/` | `0001_initial` (ساختار)، `0002_seed` (`RunPython` ⇒ `seed_all`)، `0003` (افزوده‌ها)، `0004` (فایلِ خصوصیِ سندها)، `0005` (نامِ فارسیِ HS + کلیدواژه)، `0006` (عمقِ آموزش)، `0007` (عمقِ ۷ درس و واژه‌نامهٔ کامل) |
| `tests_base.py`، `tests_api_helpers.py` | پایهٔ آزمون‌ها (فروشگاه‌ها، نقش‌ها، کلاینت، ساختِ پرونده) |
| `tests_fuzz.py` | «هیچ ورودیِ بدی ۵۰۰ نمی‌دهد»: فازِ همهٔ مسیرها (از روی `urls.py`) + آزمونِ ایرادهای بازبینیِ دورِ ششم؛ `TRADE_FUZZ_FAST=1` سریع‌ترش می‌کند؛ `SerializerFieldFuzzTests` هر فیلدِ نوشتنیِ هر سریالایزر را خودکار می‌زند و `ComplianceTagsTests` ایرادِ `compliance_tags=5` را قفل می‌کند |
| `tests_depth.py` | عمقِ ۷ درس (بیش از ۴۰۰ واژه با حقیقتِ دارای منبع) و واژه‌نامهٔ کامل (۱۷۴ تعریف و مثال)، بدونِ پاک‌شدنِ ویرایشِ ادمین |
| `tests_fix1.py` | آزمون‌های اصلاح‌های fix1 (شناسه/کد، جست‌وجوی فارسی، فایلِ خصوصی، ورودیِ بدشکل، اعتبارسنجی، حذفِ محافظت‌شده، PDF، ادمین، عمقِ آموزش) |
| `tests_calc.py` (۳۴)، `tests_stages.py` (۲۲)، `tests_api.py` (۲۵)، `tests_api2.py` (۲۶)، `tests_pdf.py` (۱۳)، `tests_learn.py` (۳۶)، `tests_admin.py` (۳)، `tests_rates.py` (۶) | آزمون‌ها؛ جمعاً ۱۶۵ آزمون |

## اگر خواستید X را عوض کنید ⇒ این فایل‌ها

* **عددِ مقرراتی (نرخِ ارزش‌افزوده، مهلتِ L/C، …)** ⇒ ادمین ⇒ «پارامترِ مقرراتی» (منبع و «آخرین بررسی» را هم به‌روز کنید)؛ مقدارِ پیش‌فرضِ کد در `seed_ref.REGPARAMS`.
* **مرحله/کار/سندِ تازه در فرایند** ⇒ `stages.py` (کلیدِ `help` بگذارید و در `learn_help.py` متنش را بنویسید؛ آزمونِ `test_help_covers_every_template_key` یادآوری می‌کند).
* **شرطِ تازه برای «کار/سندِ لازم»** ⇒ `stages.py` (`cond_ok` و فهرستِ شرط‌ها) + `services.py` (مجموعهٔ شرط‌های فعالِ پرونده).
* **نوعِ سندِ PDF یا چینش** ⇒ `docs_pdf.py` (`KINDS`، برچسب‌های `L`)؛ نویسندهٔ سطح‌پایین `pdfkit.py`.
* **فرمولِ ماشین‌حساب** ⇒ `calc.py` + آزمونِ دست‌حسابِ آن در `tests_calc.py`.
* **درس/واژه/آزمون** ⇒ `learn_mod_*.py`، `learn_glossary.py` ⇒ `trade_seed --refresh` (و `CONTENT_VERSION` در `seed_learn.py`). گزینه‌های آزمون در `seed_learn.shuffle_options` درهم می‌شوند؛ گزینهٔ درست را در منبع **اول** بنویسید.
* **هشدارِ تازه** ⇒ `alerts.py`.
* **گزارش/ستونِ اکسل** ⇒ `reports.py`.
* **نمایشگاه/استعلام/اظهارنامه/هزینه/بازار** ⇒ `models_ext.py` + `serializers_ext.py` + `views_ext.py` + مسیر در `urls.py` + آزمون در `tests_ext.py`؛ راهنمای بافتاری در `learn_mod_d.py` (`HELP_D`).
* **دسترسی** ⇒ `apps/stores/access.py` (`TRADE`) و `StoreView.store` در `views.py`.
* **ورودیِ API (شناسه، سال، تاریخ، مبلغ)** ⇒ فقط با `inputs.parse_id/parse_year/parse_date/parse_money/clean_doc_extras`؛ هرگز `int(request…)` یا `Decimal(str(…))` خام. فیلترِ فهرست با `CrudList.filter_value` (شناسهٔ `…_id` و `year` اعتبارسنجی می‌شوند). بدنهٔ غیرِ شیء را `StoreView.store` ۴۰۰ می‌کند. هر مسیرِ تازه را در `tests_fuzz.FuzzEveryEndpointTests.bases` یک بدنهٔ معتبر بدهید.
* **متنِ مخلوطِ فارسی/انگلیسی در PDF** ⇒ `pdfkit.shape(text, rtl)`: سندِ fa راست‌به‌چپ، سندِ en/bi با جهتِ «اولین حرفِ قوی»؛ خطِ دوزبانه را همیشه با `Page.text` بکشید.
* **واژهٔ تازه در واژه‌نامه** ⇒ ردیفِ کوتاه در `learn_glossary.py`/`learn_extra.GLOSSARY_E` و تعریفِ کامل + مثال در `learn_gloss_*.py` (آزمونِ `tests_depth` هر کلید را می‌خواهد؛ قاعدهٔ ایرانیِ مبهم ⇒ «توجه:» بنویسید).
* **فایلِ سندِ پرونده** ⇒ `models_core.PrivateTradeStorage` + `trade_doc_path` (مخزنِ خصوصی، نامِ uuid)؛ دانلود فقط از `views.DealDocumentDownloadView`؛ هرگز `FileField` را با `upload_to` ساده زیرِ MEDIA نگذارید.
* **جست‌وجوی فارسی** ⇒ `textnorm.py`؛ هر `?q=` تازه را با `textnorm.filter_queryset` بنویسید نه `icontains`.
* **ورودیِ ماشین‌حساب** ⇒ فقط با `calc.dec/dec_nonneg/dec_pct/as_dict/as_dict_list/whole_days` بخوانید و تابع را با `@calc.guarded` بپوشانید تا ورودیِ بدشکل ۴۰۰ شود نه ۵۰۰.
* **حذفِ ردیفِ مرجع‌شده** ⇒ `CrudDetail.protect_in_use = True` (۴۰۹ و راهنماییِ غیرفعال‌کردن).

## افزوده‌های بخشِ ۲ (رابطِ پنل)

- `demo.py` — «نمونهٔ آموزشی» (دو پروندهٔ فرضیِ علامت‌دار): `status(store)`، `create_demo(store, user)` (دوباره‌اجراپذیر)، `remove_demo(store)`؛ API: `GET/POST/DELETE stores/<id>/trade/demo/` (`views_ext.DemoView`).
- `reports.money_in_transit()` — «پول در راه» به‌تفکیکِ ارز؛ در پاسخِ `dashboard/` با کلیدِ `money_in_transit`.
- `tests_demo.py` — آزمونِ نمونه (ساخت، محتوای دست‌حساب، دسترسی، حذفِ فقط علامت‌دار) و پول در راه.
- رابطِ پنل: `frontend/src/features/trade/` — [`README-fa.md`](../../../frontend/src/features/trade/README-fa.md).

## افزوده‌های sweep2 (باقی‌ماندهٔ بازبینیِ trade2)

- `services.fa_digits/fa_amount` — رقمِ فارسی در جمله‌های ساخته‌شده در سرور (هشدار، تاریخچه)؛ شناسه‌ها را با آن‌ها نبرید (لاتین می‌مانند).
- `services.sync_milestone_plan / sync_status_to_timeline / sync_shipment_timeline` — خطِ زمانیِ محموله: «تاریخِ برنامه» از ETD/ETA و تاریخِ واقعیِ نقطهٔ وضعیتِ تازه؛ `views.ShipmentView.update` صدایشان می‌زند و `create_shipment` هم همین‌ها را برای ساخت اجرا می‌کند.
- `xlsx.jalali_cell_text` — هر تاریخِ اکسل متنِ شمسی است (مثلِ پنل)، نه سریالِ میلادی.
- `pdfkit._ltr_segments` — در سندِ چپ‌به‌راست هر ران فارسی جدا و راست‌به‌چپ چیده می‌شود (متنِ مخلوطِ «30% advance (پیش‌پرداخت ۳۰٪), 70% …»).
- `GET deals/<id>/lc/` بدونِ اعتبار ⇒ ۲۰۰ با `lc: null`؛ `learn/course/` ⇒ `quiz_best` شیءِ `{correct,total,pct,passed}`.
- آزمون: `tests_sweep2.py` (همهٔ موارد بالا).

## افزوده‌های sweep3

- `services.backfill_milestone_plans(store=None, dry_run=False)` و `manage.py trade_backfill_milestones [--dry-run] [--store N]` — محموله‌های ساخته‌شده پیش از `sync_milestone_plan` «تاریخِ برنامه»ی خالی داشتند؛ این فرمان فقط نقطه‌های حرکت/رسیدن (حملِ پیک: در راه/تحویل) با تاریخِ برنامهٔ **خالی** را از ETD/ETA پر می‌کند. تاریخِ دستی (حتی اگر با ETD/ETA فرق کند) هرگز بازنویسی نمی‌شود و فقط در «تاریخِ دستیِ نگه‌داشته‌شده» شمرده می‌شود؛ اجرای دوباره چیزی را عوض نمی‌کند و رویدادی در تاریخچه نمی‌نویسد. ابتدا با `--dry-run` ببینید.
- آزمون: `tests_backfill.py` (۸ آزمون).

## سندی که به دستِ مشتری می‌رسد (۱۴۰۵/۱۰/۰۵)

- سربرگ لوگو، نام، تلفن و ایمیل دارد؛ هر چه در تنظیماتِ تجارت خالی است از خودِ فروشگاه برداشته می‌شود (`docs_pdf._us`، `_logo`).
- سندِ فارسی: رقمِ فارسی، «مبلغ به حروف» (`amount_words`؛ ریال همراهِ تومان، مبلغِ اعشاری نوشته نمی‌شود)، تلفنِ فارسی. سندِ en/bi: ‎+98‎ و یکای انگلیسی (`phone_text`، `UNITS_EN`).
- شمارِ اعشار از ارز می‌آید (ریال صفر). ستونی که هیچ سطری برایش مقدار ندارد چاپ نمی‌شود. عنوانِ هر ستون هم‌راستای عددهای همان ستون است.
- `pdfkit.Page.image` تصویر را یک بار در فایل می‌نشاند. آزمون: `MarketDocumentTests` در `tests_pdf.py`.
