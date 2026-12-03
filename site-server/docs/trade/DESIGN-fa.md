# طراحیِ بخشِ «تجارتِ خارجی» (واردات، صادرات، آموزش) — بخشِ ۱: بک‌اند و محتوا

> نسخه: بخشِ ۱ از ۲ (۱۲ آذر ۱۴۰۵). بخشِ ۲ = رابطِ پنل (React). پایهٔ علمی و منبع‌ها: [`RESEARCH-fa.md`](RESEARCH-fa.md). مسیرها و بدنه‌ها: [`API-fa.md`](API-fa.md).

## ۱. هدف

مالک خواسته است «یک نرم‌افزارِ کاملِ واردات، صادرات و تجارت که **ما را کامل آموزش هم بدهد**»؛ درست، علمی و سفارشی برای ایران. پس سه چیز را هم‌زمان ساختیم:

1. **ابزارِ کار**: طرفِ معامله، کالا + HS، پروندهٔ واردات/صادرات با ماشینِ مرحله، پیش‌فاکتور/فاکتور/پکینگ‌لیست (PDF سه‌زبانه)، ماشین‌حساب‌ها، نرخِ ارز، محموله، پرداخت، اعتبارِ اسنادی، تعهدِ ارزی، چک‌لیستِ انطباق، هشدارِ درون‌برنامه‌ای، گزارش و اکسل.
2. **آموزش**: دوره‌ای گام‌به‌گام (۱۴ فصل، ۴۶ درس، ۷۰ پرسشِ آزمون)، واژه‌نامهٔ ۱۶۸ واژه‌ای، و ۸۷ «راهنمای بافتاری» برای هر مرحله/سند/فیلد؛ تا کاربر در لحظهٔ کار بداند «این چیست و چرا مهم است».
3. **درستیِ علمی**: هر عددِ مقرراتیِ متغیر در جدولِ قابل‌ویرایش با منبع، تاریخِ بررسی و میزانِ اطمینان؛ حدس‌ها صریحاً علامت‌دارند.

## ۲. قیدها و قاعده‌های سختی که رعایت شد

| قاعده | چگونه |
|---|---|
| فارسی، راست‌به‌چپ، تاریخِ جلالی | همهٔ متن‌ها فارسی؛ تاریخ در API میلادیِ ISO است و `services.jalali_text` معادلِ جلالی می‌دهد؛ شماره‌ها `TRI/TRE-<سالِ جلالی>-۰۰۰۱`؛ PDF فارسی راست‌به‌چپ با ارقامِ فارسی |
| مبلغ = Decimal | همهٔ مبلغ‌ها `DecimalField`/`Decimal`؛ API مبلغ را **رشته** می‌دهد؛ ریال واحدِ پایه و ریالِ صحیح |
| محدودهٔ فروشگاه | هر ردیفِ فروشگاهی `store` دارد؛ همهٔ ویوها `access.get_store(..., access.TRADE)`؛ ارجاعِ بین‌فروشگاهی در سریالایزر رد می‌شود |
| دسترسی | مالک/مدیر می‌نویسند؛ بیننده فقط می‌خواند؛ پشتیبان و بازاریاب هیچ؛ غیرعضو ۴۰۴؛ عضوِ بی‌اجازه ۴۰۳ |
| بدونِ ارسالِ بیرونی | هشدارها فقط درون‌برنامه‌اند (محاسبهٔ لحظه‌ای)؛ هیچ ایمیل/پیامک/وب‌هوکی ساخته نشد (آزمونِ ast روی import‌ها) |
| بدونِ شبکه | تنها شبکهٔ اختیاری: دریافتِ نرخِ ارز از نشانیِ **خودِ مالک** و فقط وقتی روشن باشد |
| بدونِ نامِ محصولاتِ ممنوع در متنِ رابط | آزمونِ `test_no_forbidden_product_names_in_ui_text` |
| بدونِ دادهٔ شخصیِ واقعی | تنها دادهٔ همراه: مرجع (کشور، ارز، اینکوترمز، کانتینر، HS، پارامتر) و آموزش |
| بدونِ وابستگیِ تازه | PDF با `fontTools`, `arabic_reshaper`, `python-bidi` و فونتِ وزیرمتنِ موجودِ پروژه ساخته می‌شود؛ اکسل با کتابخانهٔ استاندارد |

## ۳. نگاشت به خواسته‌ها

نگاشتِ زیر بر پایهٔ شرحِ سفارش و فایلِ `idea.md` است (نگاشتِ فهرست‌به‌فهرستِ `idea.md` در §۳٫۱).

| خواسته | کجا |
|---|---|
| طرفِ معامله | `Party` + یادداشت/قدمِ بعد (`PartyNote`) + غربالگری + سابقه |
| کالا و مرورگرِ HS | `TradeProduct`، `HsSection/Chapter/Heading`، `GET trade/hs/…` |
| پروندهٔ واردات و صادرات + ماشین مرحله | `Deal`، `DealStage`، `stages.py` (۹ و ۱۱ مرحله)، `services.py` |
| پیش‌فاکتور، فاکتور، پکینگ‌لیست | `docs_pdf.py` + `pdfkit.py` + `GeneratedDocument` (عکسِ لحظه‌ای) |
| بهای تمام‌شدهٔ واردات و قیمتِ صادراتی | `calc.landed_cost`، `calc.export_price` |
| نرخِ ارز، محموله، پرداخت | `ExchangeRate`، `Shipment` (+کانتینر و نقطه‌های مسیر)، `Payment` |
| اعتبارِ اسنادی + چک‌لیست | `LetterOfCredit` + `LcDocument` + `calc.lc_check` |
| رفعِ تعهد | `CurrencyCommitment` + `CommitmentSettlement` |
| انطباق | `ComplianceItem` (۱۵ بندِ واردات و ۱۳ بندِ صادرات از قالب) |
| هشدار | `alerts.py` (محاسبهٔ لحظه‌ای + «دیدم»: `AlertAck`) |
| گزارش و اکسل | `reports.py`، `xlsx.py` |
| آموزش کامل | `models_learn.py` + `seed_learn.py` + `learn_*.py` + `views_learn.py` |
| یافتنِ خریدار/تأمین‌کننده: نمایشگاه، قیفِ مشتری | `TradeFair`، `Party.source/fair/status` + `PartyNote`، گزارشِ `party-funnel` |
| استعلام و مقایسهٔ پیشنهاد (کالا، کرایه، بیمه، ترخیص) | `Rfq` + `RfqOffer` + `services_ext.compare_offers` |
| اظهارنامه/کوتاژ و مسیر | `CustomsDeclaration` |
| هزینهٔ واقعی در برابر برآورد | `DealCost` + `services_ext.cost_variance` |
| بازارشناسی: آمار و قیمت | `TradeFlow`، `PriceObservation`، گزارشِ `market-intel`، `MarketStudy` |

### ۳٫۱ نگاشتِ `idea.md` (ERPِ شرکت) به این برنامه

`idea.md` ساختارِ ۴۹۵ جدولِ بازاریابی/تجارت/واردات/صادراتِ دیتابیسِ ERP را شرح می‌دهد و در بخشِ ۹ کمبودها و ۳۳ جدولِ پیشنهادی را می‌گوید. ما آن را **فهرستِ مرجعِ دامنه** گرفتیم و برنامه‌ای ساختیم که مستقل از ERP، فروشگاه‌محور و آموزش‌دهنده است. برنامه از ERP **نمی‌خواند و به آن نمی‌نویسد** (پلِ ERP، در صورتِ لزوم، کارِ جدایی است).

| بخشِ `idea.md` | در برنامه | چه چیزی کنار ماند و چرا |
|---|---|---|
| ۱٫۱ نمایشگاه‌ها (۴۵ جدول: غرفه‌دار، برگزارکننده، تعرفهٔ غرفه) | `TradeFair` (تاریخ، محل، نقش، هزینهٔ غرفه، هدف، نتیجه) و `Party.fair`/`source` | بانکِ ۴۳ هزار غرفه‌دار و تعرفهٔ غرفه‌ها دادهٔ گردآوری است نه کارِ روزمره؛ اگر لازم شد از ERP وارد می‌شود |
| ۱٫۲ ثبت‌یاب، ۱٫۳ سایت/ایمیل/سئو، ۱٫۴ شبکه‌های اجتماعی، ۱٫۵ تماس‌ها، ۱٫۶ نقشه، ۱٫۷ کالایاب | `Party.source` (`registry/website/social/map/…`) + `PartyNote` (تماس، جلسه، نمونه، قدمِ بعد) | خزنده و گردآوریِ خودکار (و ارسالِ بیرونی) عمداً نیست؛ فقط ثبتِ دستیِ منبع و تماس |
| ۱٫۸ ارسال پیشنهاد و لیست قیمت | `TradeProduct.list_price` + پیش‌فاکتورِ PDF سه‌زبانه | ارسالِ خودکار نیست (هیچ‌چیز به بیرون نمی‌رود) |
| ۱٫۹ مشتری/طرفِ تجاری | `Party` (۱۰ نوع، کشور، غربالگری، امتیاز، سابقه) | — |
| ۲٫۱ کشور/قاره/بلوک | `Country` (ISO2/3، منطقه) و درس‌های ترجیحِ تعرفه/موافقتنامه | جدولِ بلوک‌های اقتصادی نیامد (دادهٔ رسمیِ ماشینی پیدا نشد) |
| ۲٫۲ ارز و نرخ | `Currency` با **کدِ ISO ۴۲۱۷** و `ExchangeRate` **یک جدولِ واحد** با نوع/منبع/زمان | همان ایرادهایی که بخشِ ۹٫۲ می‌گوید (بی‌کدِ ISO، دو جدولِ نرخ) از اول رعایت شد |
| ۲٫۳ زبان و بومی‌سازیِ اسناد | `Party.preferred_lang` + PDFِ `fa`/`en`/`bi` + `ref/enums/` | جدول‌های ترجمهٔ عمومی لازم نشد |
| ۳٫۱ HS (۴۰ جدول، بیشترش خالی) | `HsSection/Chapter/Heading` (۲۱/۹۶/۱٬۲۲۸ با نامِ انگلیسیِ PDDL) + `TradeProduct.hs_code`/`DealLine.hs_code` + `TariffEntry` (پیشوندِ ۴ تا ۱۲ رقم، هر کشور) | یک نمایشِ واحد (بخشِ ۹٫۲ «سه شکلِ HS» را رد می‌کند) |
| ۳٫۲ تا ۳٫۷ SITC/BEC/CPC/ISIC/NACE/NAICS/EBOPS | — | ۱۱۹ از ۱۲۵ جدولشان در ERP خالی است و گمرک فقط HS می‌خواهد؛ نیامد |
| ۴ لجستیک (گمرک، مرز، مسیر، حمل‌کننده، نرخ، استعلام) | `Shipment` (+کانتینر، نقطه‌های مسیر)، `Rfq(kind=freight)` + مقایسه، ماشین‌حسابِ کانتینر، `CustomsDeclaration.customs_office` | جدولِ مرجعِ گمرک/مرز/مسیر (دادهٔ رسمیِ ماشینی نیست) و نرخ‌نامهٔ حمل (عددهایش مدام عوض می‌شود) نیامد؛ نرخ را کاربر از استعلام می‌گیرد |
| ۵٫۱ اینکوترمز (سه فهرستِ ناهمخوان) | `Incoterm` **یک فهرست**، ۱۱ مورد ویرایشِ ۲۰۲۰ با ریسک/هزینه/بیمه و ماشین‌حسابِ تبدیل | اصطلاح‌های منسوخ (DAF، DES، DEQ، DDU) عمداً نیست |
| ۵٫۲ اعتبار اسنادی (۱۹ جدول) | `LetterOfCredit` + `LcDocument` (مدرک، نسخه، مغایرت) + `lc-dates`/`lc_check` | قالبِ اکسلِ بانک‌ها و جدول‌های جزئیِ افزونه نیامد؛ بانک‌ها `Party` هستند |
| ۵٫۳ حمل، بارنامه، شرکت‌های حمل | `Party(kind=shipping_line/forwarder)` + `Shipment.transport_doc_*` | بارنامهٔ داخلیِ شهری نیامد (دامنهٔ ما بین‌المللی است) |
| ۵٫۴ استعلام از تأمین‌کننده | `Rfq` + `RfqOffer` + مقایسهٔ هم‌پایه به ریال | — |
| ۶ بورس کالا (۲۷ جدول؛ تجارتِ **داخلی**) | — | واردات/صادرات نیست؛ برنامهٔ تجارتِ خارجی آن را نمی‌سازد (در درس‌ها هم نیامده) |
| ۷ ویوها، ۸ پروسیجرها | گزارش‌های `reports.py` | کپیِ ویوها لازم نبود؛ هر گزارش از دادهٔ همین برنامه ساخته می‌شود |
| ۹٫۲ اصلاح‌های ساختار | ISO ارز، یک اینکوترمز، یک نرخ، یک HS | — |
| ۹٫۳ سرنخ و فرصت و ارتباط | `Party.status` (سرنخ ⇐ تماس ⇐ مذاکره ⇐ فعال)، `PartyNote` (ارتباط + قدمِ بعد با هشدار)، گزارشِ `party-funnel`؛ «فرصتِ فروش» = پروندهٔ صادراتی در مرحله‌های بازارشناسی/خریدار/پیش‌فاکتور | جدولِ جدای سرنخ/فرصت نساختیم تا دوباره‌کاری نشود؛ تصمیمِ «سرنخ جدا بماند؟» با ماست: همان `Party` |
| ۹٫۴ کمپین و ارسالِ گروهی | — | **عمداً نیست**: هیچ‌چیز به بیرون فرستاده نمی‌شود (قاعدهٔ سخت) و فهرستِ «نفرست» و رضایتِ گیرنده مسئولیت دارد |
| ۹٫۵ شناختِ بازار هدف | `MarketStudy` (نمرهٔ وزنی)، `TradeFlow` (آمارِ HS و رشد)، `PriceObservation` (قیمتِ رقبا/بازار)، `TariffEntry` (کشورِ مقصد) و `market-intel` | جدولِ جدای «رقیب» نیامد؛ نامِ رقیب فیلدِ `competitor` است |
| ۹٫۶ HsAssignment، OrderExport، PaymentTerm | `TradeProduct.hs_code` + `TariffEntry`؛ `Deal` (اینکوترمز، محلِ نام‌برده، مقصد، حمل، بنادر، شرطِ پرداخت و پیش‌پرداخت، پیش‌فاکتور) | «شرطِ پرداخت» فهرستِ جدا نیست؛ `payment_method` + `advance_pct` و L/C |
| ۹٫۷ محموله، سند، گمرک، هزینه | `Shipment`، `DealLine`، `ShipmentContainer`، `DealDocument` (۳۵ نوع)، `CustomsDeclaration`، `DealCost` (برآوردی/واقعی) | — |
| ۹٫۸ ثبت سفارش و تسویهٔ ارزی | `Deal.registration_no/expires_on`، `fx_supply`، `bank`، `Payment`، `CurrencyCommitment` + `CommitmentSettlement` | ردیف‌های کالای ثبت سفارش جدا نشد (همان `DealLine`)؛ فهرستِ «محلِ تأمین» **راهنما و ویرایش‌پذیر** است چون با بخشنامه عوض می‌شود |

> **هشدارِ امنیتی دربارهٔ `idea.md`:** سطرِ اولِ فایل رشتهٔ اتصالِ دیتابیسِ ERP را با نام‌کاربری و **رمزِ آشکار** دارد. هیچ‌جای این مخزن یا برنامه از آن استفاده یا کپی نشده؛ بهتر است آن رمز عوض شود و فایل به‌همین شکل در مخزنِ عمومی یا چت نماند.

### آنچه عمداً کنار گذاشتیم

* **اتصال به سامانه‌های دولتی/بانکی** (NTSW، گمرک، سوئیفت): API عمومی و امنِ قابلِ اتکا نیست؛ همه دستی ثبت می‌شود.
* **تعرفهٔ هشت‌رقمیِ ایران و فهرستِ کالاهای ممنوع/مجاز**: دادهٔ رسمیِ ماشینی پیدا نشد؛ کاربر ثبت می‌کند و برنامه کهنگی را هشدار می‌دهد.
* **غربالگریِ خودکارِ تحریم**: فهرست‌ها مدام عوض می‌شوند و پیامدِ خطا سنگین است؛ ثبتِ دستیِ نتیجه (وضعیت + یادداشت + تاریخ).
* **کنترلِ ISBP سند‌به‌سند** برای L/C: فقط چک‌لیست و مهلت‌ها.
* **بیمه، دموراژ، ردیابیِ زنده، ایمیل/پیامک**: خارج از دامنه.
* **ثبتِ حسابداری/فاکتورِ رسمیِ مالیاتی**: بخشِ تجارت صورتحسابِ رسمی صادر نمی‌کند؛ اسناد تجاریِ بین‌المللی‌اند.

## ۴. معماری

```
backend/apps/trade/
  models_ref.py    مرجع: Country, Currency, Incoterm, ContainerType, RegParam, HsSection/Chapter/Heading
  models_core.py   کار: TradeSettings, Party(+Note), TradeProduct, Deal(+Line/Stage/Task/Document/Event),
                   GeneratedDocument, Shipment(+Container/Milestone), Payment, LetterOfCredit(+LcDocument),
                   CurrencyCommitment(+Settlement), ComplianceItem, ExchangeRate, TariffEntry,
                   CostEstimate, MarketStudy, AlertAck
  models_ext.py    افزوده (دورِ دوم): TradeFair, Rfq(+RfqOffer), CustomsDeclaration, DealCost, PriceObservation, TradeFlow
  services_ext.py serializers_ext.py views_ext.py   منطق و API افزوده (مقایسهٔ پیشنهاد، برآورد در برابر واقعی، قیفِ طرف‌ها، تحلیلِ بازار)
  models_learn.py  آموزش: Course, Module, Lesson, GlossaryTerm, Quiz(+Question), HelpTopic, LessonProgress, QuizAttempt
  calc.py          ماشین‌حساب‌های خالصِ Decimal (بی‌دیتابیس)
  stages.py        قالبِ مرحله‌ها/کارها/سندها/انطباق (داده‌محور، شرط‌های `when`)
  services.py      ماشینِ مرحله، ساختِ پرونده، برنامه، تعهد، تعرفه، شماره‌گذاری
  params.py        خواندنِ RegParam/تنظیماتِ فروشگاه + گزارشِ کهنگی
  alerts.py rates.py reports.py xlsx.py docs_pdf.py pdfkit.py
  serializers.py views.py views_learn.py urls.py admin.py
  seed_ref.py seed_hs_fa.py seed_learn.py learn_*.py seed_data/  ⇐ محتوای seed
  learn_mod_d.py   فصلِ ۱۴ + واژه‌ها و راهنماهای افزوده
  migrations/0001_initial.py  0002_seed.py (RunPython ⇒ seed_all)  0003_ext_market_customs.py (جدول‌های افزوده)
  management/commands/trade_seed.py
```

### ۴.۱ ماشینِ مرحله
* هر پرونده هنگامِ ساخت از قالبِ جهتِ خودش (`import` ۹، `export` ۱۱) یک «برنامه» می‌گیرد: ردیف‌های `DealStage` + `DealTask` + `DealDocument` + `ComplianceItem`.
* شرط‌های `when` (داده‌محور، در `stages.py`): `lc`، `not_lc`، `advance_like`، `open_account`، `collection`، `seller_insures`، `buyer_insures`، `sea`، `air`، `road`، و `tag:<برچسبِ کالا>`. با عوض‌شدنِ روشِ پرداخت/اینکوترمز/حمل/برچسبِ کالا، `refresh-plan` کارها و سندهای لازم را هم‌خوان می‌کند؛ کارِ **تکمیل‌شده یا سندِ دارای فایل هرگز پاک نمی‌شود** (فقط ردیفِ بی‌اثر و بی‌ثبت «هرس» می‌شود).
* کنش‌ها: `complete`، `block`، `unblock`، `skip` (فقط مرحلهٔ **اختیاری**)، `reopen`. تکمیل فقط وقتی ممکن است که همهٔ کارهای **الزامی**، سندهای **الزامیِ** مرحله و بندهای **الزامیِ انطباقِ** مرحله انجام/دریافت/کنترل شده باشد؛ وگرنه ۴۰۰ با `error.code = "requirements"` و فهرستِ موانع در `error.data` (`tasks`، `documents`، `compliance`)؛ `force=true` آن را دور می‌زند و «با عبور از موانع» در تاریخچه می‌ماند.
* هر تغییر یک `DealEvent` (چه کسی، چه وقت، چه چیزی) می‌نویسد.
* وقتی مرحلهٔ آخر انجام شد، پرونده `done` می‌شود؛ وضعیتِ `on_hold/cancelled` با دلیل (`POST status/`).

### ۴.۲ ماشین‌حساب‌ها (توابعِ خالص)
* گردکردن: هر قلمِ ریالی به ریالِ صحیح (نیم به بالا)، جمع‌ها از جمعِ همین مقدارهای گردشده؛ هزینهٔ مشترک با «بیشترین باقی‌مانده» (`allocate`) بین سطرها تقسیم می‌شود تا جمع دقیقاً حفظ شود.
* `landed-cost` (ارزشِ گمرکی ⇒ حقوقِ ورودی ⇒ عوارض ⇒ ارزش‌افزوده ⇒ هزینهٔ محلی؛ دو نرخ برای پرداخت و گمرک؛ تخصیص بر پایهٔ ارزش یا وزن)، `export-price` (هزینه ⇒ سود ⇒ EXW ⇒ FCA/FOB ⇒ CFR ⇒ CIF/CIP ⇒ DAP)، `incoterm-convert`، `container` (حجم و وزن، بازدهِ چینش)، `lc-dates`، `currency`، `market-score`.
* آزمونِ دست‌محاسبه (`tests_calc.py`): مثلاً ارزشِ گمرکی ۲۵٬۶۰۰٬۰۰۰٬۰۰۰، حقوق ۳٬۸۴۰٬۰۰۰٬۰۰۰، ارزش‌افزوده ۲٬۹۴۴٬۰۰۰٬۰۰۰، جمعِ نقدی ۳۲٬۸۸۴٬۰۰۰٬۰۰۰ ریال؛ EXW ۸۴۰۰، FOB ۸۴۹۰، CFR ۹۶۹۰، CIF ۹۷۲۲٫۰۸.
* **هیچ نرخِ مقرراتی در کد نیست**؛ ورودی نیامده ⇒ از تنظیماتِ فروشگاه/`RegParam`/`TariffEntry` پر می‌شود و در `defaults_used` گزارش می‌شود (منبعِ هر پیش‌فرض).

### ۴.۳ اسنادِ PDF
* `make_snapshot` یک **عکسِ لحظه‌ای JSON** از پرونده (طرف‌ها، سطرها، مبلغ‌ها، شرایط) می‌سازد و در `GeneratedDocument.snapshot` می‌ماند؛ `render_pdf(snapshot)` همیشه همان محتوا را می‌دهد حتی اگر پرونده بعداً عوض شود.
* انواع: `proforma`، `commercial_invoice`، `packing_list`، `quote` (در واردات «درخواستِ قیمت»/RFQ)؛ زبان‌ها: `fa` (راست‌به‌چپ، ارقامِ فارسی، تاریخِ جلالی)، `en`، `bi` (برچسبِ انگلیسی + فارسی).
* شماره‌گذاری: `PI/CI/PL/QT-<سالِ جلالی>-۰۰۰۱` به‌ازای هر فروشگاه.
* جدولِ بلند: شکستنِ صفحه با سرِ تکرارشونده؛ فونتِ وزیرمتن جاسازی (subset) + `ToUnicode` برای کپیِ متن.

### ۴.۴ دسترسی
`access.TRADE = "trade"` (در `ALL` ثبت شد). نقش‌ها: مالک و مدیر ⇒ نوشتن؛ بیننده ⇒ فقط خواندن (و «دیدم» روی هشدار و **محاسبه**، چون چیزی نمی‌نویسد)؛ پشتیبان/بازاریاب ⇒ هیچ. دادهٔ آموزش و مرجع **سراسری** است (هر کاربرِ واردشده)، ولی پیشرفتِ هر درس و نتیجهٔ آزمون **به کاربر** وصل است، نه فروشگاه.

### ۴.۵ آموزش و راهنمای بافتاری
* سه لایه: **دوره** (فصل ⇐ درس ⇐ «خواندم»)، **واژه‌نامه**، **آزمونِ هر فصل** (۵ پرسشِ چهارگزینه‌ای؛ نمره‌دهی در سرور؛ پاسخِ درست تا پیش از ثبتِ پاسخ فرستاده نمی‌شود؛ هر پرسش «توضیحِ پاسخ» دارد؛ گزینه‌ها با نمکِ ثابت درهم‌ریخته می‌شوند تا گزینهٔ درست همیشه اولی نباشد).
* **راهنمای بافتاری**: هر مرحله/کار/سند/بندِ انطباق/فیلد یک کلیدِ `help` دارد (در `GET ref/stages/` و پاسخِ پرونده می‌آید)؛ رابط با `GET learn/help/?keys=a,b,c` متنِ «این چیست؟ / چرا مهم است؟ / نکتهٔ عملی» و پیوند به درس/واژه می‌گیرد. برای هر کلیدِ قالب‌ها محتوا هست (آزمون: `test_help_covers_every_template_key`).
* راهنماهای «متغیر» (`volatile`) در `volatile_note` هشدارِ استانداردِ «این بخش مدام عوض می‌شود؛ تاریخِ آخرین بررسی را ببینید» را هم می‌دهند.

## ۵. مدلِ داده — خلاصه

| گروه | جدول‌ها (برخی فیلدهای مهم) |
|---|---|
| مرجع (سراسری) | `Country(iso2, name_fa/en, region)`، `Currency(code, decimals)`، `Incoterm(code, mode, risk/cost/insurance_fa, components)`، `ContainerType(code, volume_cbm, max_payload_kg, source)`، `RegParam(key, value_num/text, source_title/url, last_checked, confidence, volatile)`، `HsSection/Chapter/Heading` |
| تنظیمات | `TradeSettings(store, legal_name_*, address_*, commercial_card_no/expiry, default_currency/incoterm, vat_pct, alert_days_ahead, rates_url, rates_enabled)` |
| طرف و کالا | `Party(kind, status, rating, screening_status/note/at)`، `PartyNote(kind, next_action, next_action_on, done)`، `TradeProduct(hs_code, heading, compliance_tags, cost_irr, list_price, moq)` |
| پرونده | `Deal(number, direction, party, incoterm, named_place, currency, payment_method, advance_pct, status, stage, goods_total, registration_no/expires_on)`، `DealLine`، `DealStage`، `DealTask`، `DealDocument(+فایل)`، `DealEvent`، `GeneratedDocument(snapshot)` |
| حمل | `Shipment(number, mode, vessel, transport_doc_*, etd/eta/atd/ata, status)`، `ShipmentContainer`، `ShipmentMilestone` |
| پول | `Payment(direction, kind, method, amount, currency, rate_irr, due_on, paid_on)`، `LetterOfCredit(lc_number, type, amount, tolerance_pct, expiry/latest_shipment, presentation_days, status, amendments)`، `LcDocument(kind, originals, copies, status, discrepancy)`، `CurrencyCommitment(declaration_no, amount, currency, due_on)`، `CommitmentSettlement(method, amount, settled_on)`، `ExchangeRate(currency, kind, rate_irr, as_of, source)` |
| انطباق و تحلیل | `ComplianceItem(kind, authority, status, ref_no, valid_until)`، `TariffEntry(hs_prefix, customs_duty_pct, commercial_profit_pct, vat_pct, levies, source, last_checked, confidence)`، `CostEstimate(kind, inputs, result)`، `MarketStudy(scores, total_score, decision)`، `AlertAck` |
| افزوده (دورِ دوم) | `TradeFair(status, role, start_on, booth_cost, results)`، `Rfq(number, kind, deal, qty, due_on, status)`، `RfqOffer(total_price, currency, extra_cost, incoterm, lead_time_days, valid_until, is_selected)`، `CustomsDeclaration(deal, cotage_no, lane, status, customs_value_irr, duty_irr, commercial_profit_irr, vat_irr, other_charges_irr)`، `DealCost(deal, category, amount, currency, rate_irr, amount_irr, rate_missing, is_estimate)`، `PriceObservation(hs_code, country, competitor, price, currency, incoterm, source_kind)`، `TradeFlow(country, partner, hs_code, flow, year, value_usd, source)`؛ فیلدهای تازهٔ `Party.source/fair/preferred_lang` و `Deal.fx_supply/bank` |
| آموزش | `Course`، `Module`، `Lesson(body, example, key_points, changing_facts, glossary_keys, tool_hint)`، `GlossaryTerm`، `Quiz`، `QuizQuestion`، `HelpTopic`، `LessonProgress(user)`، `QuizAttempt(user)` |

۴۹ مدل در چهار فایل (۸ مرجع، ۲۵ کاری، ۷ افزوده، ۹ آموزشی)؛ مهاجرتِ `0001_initial` ساختار، `0002_seed` (`RunPython`) محتوا و `0003_ext_market_customs` جدول‌های افزوده را می‌سازد.

## ۶. محتوای seed (شمارش)

| چیز | تعداد |
|---|---|
| کشور / ارز / اینکوترمز / نوعِ کانتینر / پارامترِ مقرراتی | بسته به `seed_ref.py`؛ اینکوترمز **۱۱**، پارامتر **۲۰** |
| HS: بخش / فصل / سرفصل | ۲۱ / ۹۶ / ۱٬۲۲۸ |
| دوره / فصل / درس / پرسش | ۱ / ۱۴ / ۴۶ / ۷۰ (۵ پرسش در هر فصل) |
| «حقیقتِ متغیر» با منبع و تاریخ در درس‌ها | ۳۳ (۱۳ رسمی، ۲۰ ثانویه) |
| واژه‌نامه | ۱۶۸ واژه در ۹ دسته |
| راهنمای بافتاری | ۸۷ کلید (۷۳ کلیدِ قالب‌ها + ۱۴ کلیدِ بخش‌های افزوده) |
| قالب‌ها | ۹ مرحلهٔ واردات، ۱۱ مرحلهٔ صادرات، ۳۵ نوع سند، ۱۵+۱۳ بندِ انطباق |

seed idempotent است: `manage.py trade_seed` فقط ردیفِ نبوده را می‌سازد؛ `--refresh` متنِ ردیف‌های موجود را به پیش‌فرضِ کد برمی‌گرداند (ویرایشِ ادمین را بازنویسی می‌کند).

## ۷. تصمیم‌های طراحی و دلیلشان

1. **ریال به‌عنوان واحدِ پایه و گردکردنِ هر قلم**: در تجارتِ ایران ستونِ اعداد باید دقیقاً جمع بخورد (ترخیص‌کار و حسابدار با ریالِ صحیح کار می‌کنند)؛ برای ارزِ خارجی ۴ رقمِ اعشار نگه می‌داریم.
2. **عکسِ لحظه‌ایِ سند**: اسنادِ صادرشده نباید با ویرایشِ بعدیِ پرونده عوض شوند (اسنادِ تجاری سندِ حقوقی‌اند).
3. **قالبِ مرحله به‌صورت داده** (نه کدِ پراکنده): تغییرِ یک مرحله/سند = یک ویرایشِ جدول؛ آزمونِ `TemplateSanityTests` یکتاییِ کلیدها و شناخته‌بودنِ سندها را می‌سنجد.
4. **هشدارِ محاسبه‌ای** (نه ذخیره‌شده): همیشه با وضعیتِ جاری هم‌خوان است و جدولِ هشدارِ کهنه ندارد؛ فقط «دیدم» ذخیره می‌شود.
5. **پارامترِ مقرراتی با اطمینان**: به‌جای وانمودِ قطعیت، سه سطحِ `official/secondary/guess` و تاریخ.
6. **آموزش در همان برنامه، نه سندِ جدا**: هر مرحله/سند/فیلد کلیدِ راهنما دارد و هر درس به یک «ابزارِ مرتبط» (`tool_hint`) اشاره می‌کند تا کاربر از درس مستقیم به ماشین‌حساب برود.
7. **محاسبه فقط‌خواندنی است**: بیننده هم می‌تواند ماشین‌حساب بزند؛ ذخیرهٔ برآورد دسترسیِ نوشتن می‌خواهد.

## ۸. آنچه بخشِ ۲ (رابطِ پنل) باید بسازد

صفحه‌ها ۱۳ ردیفِ بخشِ «تجارت خارجی»اند (مسیرها زیرِ `/stores/:id/trade`)؛ ردیف‌های آمادهٔ رجیستری در [`registry-rows.txt`](registry-rows.txt) است. **بخشِ ۲ باید** آن‌ها را در `apps/panel/registry.py` و `frontend/src/features/panel/registry.ts` ثبت کند و برای هر صفحه در `apps/mktplan/guide.py` «راهنمای آزمون» بنویسد؛ آزمونِ `apps.mktplan.tests_guide` پوششِ همهٔ صفحه‌های رجیستری را می‌خواهد و به همین دلیل بخشِ ۱ ردیفی در رجیستری نگذاشته است تا صفحه‌ای بی‌رابط در منو/راهنما نیاید. هر صفحه از کدام API می‌خواند ⇐ [`API-fa.md`](API-fa.md) §«نقشهٔ صفحه‌ها».

| صفحه (کلید) | مسیر | باید داشته باشد |
|---|---|---|
| نمای کلی (`trade_home`) | `/trade` | `dashboard/` شمارنده‌ها؛ `alerts/` با دکمهٔ «دیدم»؛ پرونده‌های باز؛ تعهدهای باز؛ محموله‌های نزدیک؛ «ادامهٔ آموزش» |
| پرونده‌ها (`trade_deals`) | `/trade/deals` | فهرست + فیلتر (جهت، وضعیت، مرحله، طرف)؛ فرمِ ساخت (مرحله‌به‌مرحله با راهنمای هر فیلد)؛ صفحهٔ پرونده با `deals/<id>/full/`: نوارِ مرحله‌ها و کنش‌ها، کارها، سندها (آپلود)، چک‌لیستِ انطباق، سطرها، تاریخچه، تولیدِ PDF، محموله، پرداخت، L/C |
| طرف‌ها (`trade_parties`) | `/trade/parties` | فهرست/فرم، یادداشت و قدمِ بعد، غربالگری، سابقه |
| کالاها و HS (`trade_products`) | `/trade/products` | کالا، مرورگرِ سه‌سطحیِ HS و جست‌وجو، تعرفه‌های ثبت‌شده با نشانِ کهنگی |
| ماشین‌حساب‌ها (`trade_calc`) | `/trade/calculators` | ۷ ماشین‌حساب با فرمِ ورودی، نمایشِ `defaults_used`، «ذخیره برآورد»، فهرستِ برآوردها |
| محموله‌ها (`trade_shipments`) | `/trade/shipments` | فهرست، نقطه‌های مسیر (تاریخِ برنامه/واقعی)، کانتینرها |
| پرداخت و L/C (`trade_payments`) | `/trade/payments` | پرداخت‌ها (فیلترِ عقب‌افتاده)، «انجام شد»، فرمِ L/C و چک‌لیستِ اسناد، مهلت‌ها |
| ارز و تعهد (`trade_currency`) | `/trade/currency` | نرخ‌ها (آخرین نرخِ هر ارز/نوع، کهنگی)، تعهدهای ارزی و تسویه |
| گزارش‌ها (`trade_reports`) | `/trade/reports` | ۵+۱ گزارش و دکمهٔ خروجیِ اکسل |
| آموزش (`trade_learn`) | `/trade/learn` | درختِ دوره + پیشرفت، صفحهٔ درس (متنِ ساده با `## `، فهرست‌های «- » و «۱. »)، حقیقت‌های متغیر با منبع و تاریخ و برچسبِ اطمینان، آزمون، واژه‌نامه، جست‌وجو |

**تب‌ها و صفحه‌های تازهٔ افزوده (دورِ دوم):**

| کجا | باید داشته باشد |
|---|---|
| «طرف‌ها» | ستون/فیلترِ «منبعِ آشنایی» و «نمایشگاه»؛ نمودارِ قیف (`reports/party-funnel/`) و فهرستِ قدم‌های بعدیِ گذشته؛ زبانِ پیش‌فرضِ سند |
| «نمایشگاه‌ها» (زیرِ طرف‌ها) | فهرست + فیلترِ «پیشِ رو»، فرم (وضعیت، نقش، هزینه، هدف، نتیجه)، شمارِ طرف‌های آمده از آن‌جا |
| «استعلام‌ها» | فهرست/فرم؛ صفحهٔ استعلام با پیشنهادها؛ جدولِ مقایسه (`compare/`: ریالِ هم‌پایه، رتبه، ٪ گران‌تر از ارزان‌ترین، هشدارها، دکمهٔ «برگزین») |
| صفحهٔ پرونده | تب‌های «اظهارنامه» (`customs/?deal=`)، «هزینه‌ها» (`costs/?deal=` + دکمهٔ «بازمحاسبه») و «برآورد در برابر واقعی» (`deals/<id>/cost-variance/`)؛ فیلدهای «محلِ تأمینِ ارز» و «بانکِ عامل» در فرمِ پرونده |
| «بازارشناسی» | تب‌های «آمارِ تجارت» (`flows/`) و «قیمت‌های دیده‌شده» (`prices/`) و کارتِ «تحلیلِ بازار» (`reports/market-intel/`) |
| «گزارش‌ها» | گزارش‌های `party-funnel`، `cost-variance`، `market-intel` و خروجی‌های اکسلِ `costs|market|fairs|rfqs|customs` |
| «آموزش» | فصلِ ۱۴؛ نگاشتِ `tool_hint` (`fairs`، `rfqs`، `customs`، `costs`، `market-intel`) به صفحه/تب |

**اجزای مشترکِ لازم:** دکمهٔ «؟» که با `help_key` راهنما را در پنجرهٔ کنار باز کند (و `volatile_note` را نشان دهد)؛ نشانِ اطمینان (رسمی/ثانویه/حدس)؛ قالب‌بندیِ مبلغ با جداکننده (مبلغ‌ها **رشته** هستند؛ تبدیل به عدد فقط برای نمایش)؛ نمایشِ تاریخِ جلالی؛ خطاها از `error.code/message/data`.

## ۹. آزمون‌ها

`apps.trade` شامل: `tests_calc` (محاسبه‌ها با دست بررسی‌شده)، `tests_stages` (ماشینِ مرحله و شرط‌ها)، `tests_api` و `tests_api2` (دسترسی/محدودهٔ فروشگاه و همهٔ مسیرها)، `tests_pdf` (ساختارِ PDF، سه زبان، صفحه‌بندی)، `tests_learn` (یکپارچگیِ محتوا، seed، APIِ آموزش/مرجع/HS)، `tests_ext` (نمایشگاه، استعلام و مقایسهٔ دست‌حساب، اظهارنامه، هزینه و برآورد در برابر واقعی، آمارِ بازار، قیف، هشدار، اکسل، راهنما و «هر تابع داکسترینگِ فارسی دارد»)، `tests_admin`، `tests_rates`. نتیجهٔ اجرا در گزارشِ تحویل ذکر می‌شود.
