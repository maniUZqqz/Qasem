# تجارتِ خارجی (واردات، صادرات، آموزش)

> مسیر: `backend/apps/trade/` — این فایل را برای توسعه‌دهنده‌ای نوشته‌ایم که قرار است بدونِ Claude کد را بفهمد و عوض کند.
> مستندات: [`docs/trade/DESIGN-fa.md`](../../../docs/trade/DESIGN-fa.md) (طراحی)، [`RESEARCH-fa.md`](../../../docs/trade/RESEARCH-fa.md) (پژوهش و منبع‌ها)، [`API-fa.md`](../../../docs/trade/API-fa.md) (مسیرها و بدنه‌ها)، [`SOURCES-fa.md`](../../../docs/trade/SOURCES-fa.md) (دادهٔ همراه و مجوز).

اپِ `trade` پروندهٔ واردات و صادرات را با **ماشینِ مرحله** (۹ و ۱۱ مرحله)، اسنادِ PDF (پیش‌فاکتور، فاکتور، پکینگ‌لیست؛ fa/en/bi)، ماشین‌حساب‌ها (بهای تمام‌شدهٔ واردات، قیمتِ صادراتی، تبدیلِ اینکوترمز، کانتینر، مهلت‌های L/C، تبدیلِ ارز، نمرهٔ بازار)، نرخِ ارز، محموله، پرداخت، اعتبارِ اسنادی، تعهدِ ارزی (رفعِ تعهد)، چک‌لیستِ انطباق، هشدارِ درون‌برنامه‌ای، گزارش و اکسل مدیریت می‌کند — و **آموزش می‌دهد**: دورهٔ ۱۴ فصلی، ۴۶ درس، ۷۰ پرسشِ آزمون، ۱۶۸ واژه و ۸۷ راهنمای بافتاری. پنل: رابطِ React و ردیف‌های رجیستریِ پنل («تجارت خارجی»، ۱۳ صفحه؛ ردیف‌های آماده در `docs/trade/registry-rows.txt`) در بخشِ ۲ ساخته می‌شود. دورِ دوم نمایشگاه، استعلام و مقایسه، اظهارنامهٔ گمرکی، هزینهٔ پرونده (برآورد در برابر واقعی)، قیمت و آمارِ بازار و قیفِ طرف‌ها را افزود (`models_ext.py` و همراهانش).

## قاعده‌های اصلی

* همهٔ مبلغ‌ها `Decimal` و در API **رشته**؛ ریال واحدِ پایه و ریالِ صحیح؛ جمع‌ها دقیقاً می‌خورند (`calc.allocate`).
* **هیچ نرخِ مقرراتی در کد نیست**: همه در `RegParam` / `TariffEntry` / `TradeSettings` با منبع، تاریخِ بررسی و میزانِ اطمینان (`official|secondary|guess`).
* دسترسی `access.TRADE`: مالک/مدیر می‌نویسند؛ بیننده می‌خواند؛ پشتیبان/بازاریاب هیچ؛ غیرِ عضو ۴۰۴. مرجع و آموزش سراسری‌اند؛ پیشرفتِ درس و آزمون به کاربر وصل است.
* هیچ چیزی بیرونِ برنامه فرستاده نمی‌شود (هشدارها فقط درون‌برنامه‌ای)؛ تنها شبکهٔ اختیاری: دریافتِ نرخ از نشانیِ خودِ مدیر و فقط وقتی روشن باشد.
* هر فایل و تابع داکسترینگِ فارسی دارد.

## راه‌اندازی

```bash
cd backend
python manage.py migrate trade      # 0001_initial + 0002_seed (مرجع، HS، آموزش) + 0003_ext_market_customs (افزوده‌ها)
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
| `seed_ref.py`، `seed_hs_fa.py`، `seed_learn.py` | ریختنِ مرجع، نامِ فارسیِ HS، دوره/واژه‌نامه/راهنما (idempotent؛ با `get(نامِ مدل)` روی مدلِ واقعی و مدلِ مهاجرت) |
| `learn_mod_a.py`، `learn_mod_b.py`، `learn_mod_c.py` | متنِ ۱۳ فصل (۴۱ درس + آزمون) |
| `learn_glossary.py`، `learn_help.py`، `learn_sources.py` | واژه‌نامه، راهنمای بافتاری، منبع‌ها و سازندهٔ «حقیقتِ متغیر» |
| `seed_data/` | `hs2022_en.json` (PDDL) و `hs_headings_fa.txt` (ترجمهٔ ما) — در `data/` نگذارید؛ `.gitignore` ریشه آن را نادیده می‌گیرد |
| `management/commands/trade_seed.py` | دستورِ ریختنِ دادهٔ مرجع و آموزش |
| `migrations/` | `0001_initial` (ساختار) و `0002_seed` (`RunPython` ⇒ `seed_all`) |
| `tests_base.py`، `tests_api_helpers.py` | پایهٔ آزمون‌ها (فروشگاه‌ها، نقش‌ها، کلاینت، ساختِ پرونده) |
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
* **نمایشگاه/استعلام/اظهارنامه/هزینه/بازار** ⇒ `models_ext.py` + `serializers_ext.py` + `views_ext.py` + مسیر در `urls.py` + آزمون در `tests_ext.py`؛ راهنمای بافتاری در `learn_mod_d.py` (`HELP_D`).
* **دسترسی** ⇒ `apps/stores/access.py` (`TRADE`) و `StoreView.store` در `views.py`.
