# APIِ بخشِ تجارت (`/api/v1/`) — مسیرها، بدنه‌ها و پاسخ‌ها

> برای رابطِ پنل (بخشِ ۲). منبعِ حقیقت: `backend/apps/trade/urls.py`، `views.py`، `views_learn.py`، `serializers.py`. همهٔ مسیرها با احرازِ هویتِ معمولِ NM (نشستِ پنل/توکن).

## ۰. قراردادهای مشترک

| موضوع | قرارداد |
|---|---|
| پیشوندِ فروشگاهی | `/api/v1/stores/<store_id>/trade/…` (در این سند `S/…`) |
| پیشوندِ سراسری | `/api/v1/trade/…` (مرجع و آموزش؛ هر کاربرِ واردشده) |
| دسترسی | `access.TRADE`: مالک/مدیر = خواندن و نوشتن؛ بیننده = فقط GET (و «دیدم» و محاسبه)؛ پشتیبان/بازاریاب = ۴۰۳؛ غیرِ عضو = ۴۰۴ |
| مبلغ | **رشته** (مثلاً `"2500000000"`، `"360.0000"`)؛ ورودی می‌تواند رشته یا عدد و حتی با ارقامِ فارسی/جداکننده باشد (`«۱٬۲۰۰»`، `"1,200"`). غیرعدد، NaN، بی‌نهایت، `1e400`، منفی و بیش از ۱۰¹⁵ در ساختِ سند ⇒ ۴۰۰ با پیامِ فارسی (`error.code=bad_number`) |
| شناسه و سال در فیلترِ فهرست | `?party=`، `?deal=`، `?year=`، `?id=` … باید عددِ معقول باشند (رقمِ فارسی هم قبول)؛ غیرعددی/صفر/بسیار بزرگ ⇒ ۴۰۰ `bad_id`/`bad_year`. بدنهٔ POST/PATCH باید شیء باشد، نه فهرست/رشته (۴۰۰ `bad_body`). پیامِ فیلتر فارسی است («فیلترِ طرفِ معامله»، نه «فیلترِ party»). ستون‌های «فهرستِ متن» (`compliance_tags` کالا از میانِ برچسب‌های مجاز، `tags` طرف) باید فهرست باشند؛ عدد/بولی/شیء/رشتهٔ ساده ⇒ ۴۰۰ `{"compliance_tags": ["…باید فهرست باشد."]}` |
| تاریخ | `YYYY-MM-DD`؛ زمان‌ها ISO-8601 |
| فهرست‌ها | `?limit=` (۱ تا ۵۰۰، پیش‌فرض ۱۰۰) و `?offset=` ⇒ `{count, results:[…]}`؛ جست‌وجو `?q=` |
| خطای منطقی | HTTP 400: `{"detail": "...", "error": {"code": "...", "message": "...", "data": {…}}}`. کدها: `requirements`، `reason_required`، `not_optional`، `bad_state`، `no_active_stage`، `not_blocked`، `over_settle`، `no_lines`، `no_currency`، `bad_kind`، `bad_lang`، `no_rate`، `calc`، `unknown_calc` (۴۰۴)، … |
| خطای اعتبارسنجیِ فیلد | قالبِ استانداردِ DRF: `{"field": ["پیام"]}` با ۴۰۰ |
| ارجاعِ بین‌فروشگاهی | رد می‌شود (۴۰۰) |
| ارجاع به ارز، اینکوترمز، کشور و کانتینر | فیلدهای نوشتن (`currency`، `incoterm`، `origin_country`، `destination_country`، `country`، `price_currency` ...) **شناسه (`id`)** یا **کد** (`USD`، `fob`، `AZ`/`AZE`؛ بی‌توجه به حروفِ کوچک/بزرگ) می‌پذیرند؛ خروجی همیشه شناسه است. هر ردیفِ `GET /trade/ref/currencies|incoterms|countries|containers/` فیلدِ `id` دارد. کدِ ناشناخته ⇒ ۴۰۰ با پیامِ فارسی |
| حذفِ طرف/کالای در حالِ استفاده | ۴۰۹ با `error.code=in_use` و `error.data.used_in:[{label,count}]`؛ به‌جای حذف `is_active=false` بگذارید (§۱۲) |
| زبان | همهٔ پیام‌ها فارسی |
| نرخِ درخواست | همان سقفِ عمومیِ NM |

## ۱. تنظیمات، نمای کلی، هشدار

| روش | مسیر | کار |
|---|---|---|
| GET/PATCH | `S/settings/` | (`alert_days_ahead` ۰ تا ۳۶۵۰؛ بیشتر ⇒ ۴۰۰) مشخصاتِ شرکت برای اسناد: `legal_name_fa/en`، `address_fa/en`، `phone`، `email`، `website`، `economic_code`، `national_id`، `commercial_card_no`، `commercial_card_expiry`، `bank_details_en`، `default_currency`، `default_incoterm`، `vat_pct`، `doc_footer_en/fa`، `alert_days_ahead`، `rates_url`، `rates_enabled` |
| GET | `S/dashboard/` | `{open_deals:{import,export}, total_deals, parties, products, alerts:{danger,warn,info,top:[…]}, open_commitments:{count,overdue,items}, shipments:[…], stages:[…]}` |
| GET | `S/alerts/?level=danger|warn|info&all=1` | `{count, results:[{key, level, kind, title, detail, due_on, deal_id, deal_number, link}]}`؛ بدونِ `all=1` موردهای «دیدم»‌شدهٔ همین کاربر حذف می‌شوند |
| POST | `S/alerts/ack/` | `{key, until?}` ⇒ `{ok:true}`؛ برای بیننده هم مجاز. `until` تاریخِ ISOِ ۱۹۰۰ تا ۲۲۰۰ (وگرنه ۴۰۰) |

انواعِ هشدار (`kind`): مرحلهٔ مسدود/سررسیدگذشته، انقضای ثبت سفارش، کارِ سررسیدگذشته، انقضای سند، مهلت‌های L/C، پرداختِ عقب‌افتاده، تعهدِ ارزی، محمولهٔ دیرکرده/نزدیک، کارتِ بازرگانی، نرخِ کهنه/نبودنِ نرخ، پیگیریِ طرف، تعرفهٔ کهنه، پارامترِ حدسی/کهنه، غربالگریِ ناتمام.

## ۲. طرفِ معامله

| روش | مسیر | بدنه / فیلتر |
|---|---|---|
| GET/POST | `S/parties/` | فیلتر: `kind`، `status`، `country` (ISO2)، `screening`، `q`. بدنه: `kind`، `name_fa`، `name_en`، `country` (id)، `city`، `address`، `contact_person`، `email`، `phone`، `website`، `tax_id`، `status`، `rating`، `notes`، `tags`، `is_active` |
| GET/PATCH/DELETE | `S/parties/<id>/` | پاسخ شاملِ `display_name`، `country_name`، `deal_count`. طرفی که در پرونده، اعتبار، پرداخت، استعلام یا اظهارنامه به‌کار رفته حذف نمی‌شود (۴۰۹ `in_use`)؛ غیرفعالش کنید. دست‌کم یکی از `name_fa`/`name_en` لازم است |
| GET/POST | `S/parties/<id>/notes/` | `{kind: call|email|meeting|sample|quote|other, text, next_action, next_action_on}` |
| PATCH/DELETE | `S/parties/<id>/notes/<nid>/` | مثلاً `{done:true}` |
| POST | `S/parties/<id>/screening/` | `{status, note}` (تاریخِ امروز خودکار) |
| GET | `S/parties/<id>/history/` | سابقهٔ معامله با این طرف |

## ۳. کالا و HS

| روش | مسیر | کار |
|---|---|---|
| GET/POST | `S/products/` | فیلتر `hs` (پیشوند)، `q` (نام/SKU/HS). فیلدها: `sku`، `name_fa/en`، `description_en`، `hs_code`، `unit`، `net_weight_kg`، `gross_weight_kg`، `volume_cbm`، `pack_qty`، `origin_country`، `cost_irr`، `list_price`، `price_currency`، `moq`، `lead_time_days`، `compliance_tags`، `notes`، `catalog_product`؛ پاسخ: `heading_name` |
| GET/PATCH/DELETE | `S/products/<id>/` | کالایی که در سطرِ پرونده/بازارشناسی/استعلام به‌کار رفته حذف نمی‌شود (۴۰۹ `in_use`)؛ `is_active=false`. وزن/حجم/هزینه/قیمت نامنفی و `pack_qty` مثبت |
| GET | `/trade/hs/sections/` | ۲۱ بخش `{code, name_en, name_fa, order, chapter_count}` |
| GET | `/trade/hs/chapters/?section=VII` | ۹۶ فصل (یا فصل‌های یک بخش) |
| GET | `/trade/hs/headings/?chapter=39` | سرفصل‌های چهاررقمی `{code, chapter, name_en, name_fa, keywords_fa}`؛ هر ۱۲۲۸ سرفصل نامِ فارسی دارد (ترجمهٔ خلاصه) و `keywords_fa` نام‌های رایج/هم‌معنی است |
| GET | `/trade/hs/search/?q=3917` یا `q=pump` یا `q=اسپرینکلر` (نتیجه‌ها بر پایهٔ «ربط» مرتب‌اند: برابریِ دقیقِ نام/کلیدواژه ⇐ شروع‌شونده ⇐ بقیه؛ مثلاً «پمپ» ⇒ ۸۴۱۳ پیش از ۸۴۰۷) | `{results:[{level: chapter|heading, code, name_fa, name_en, chapter}]}` (حداکثر ۴۰). کد (رقمِ فارسی هم) یا نامِ فارسی/انگلیسی/کلیدواژه؛ **جست‌وجوی فارسی نرمال‌شده است** (§۱۲.۲) |
| GET/POST | `S/tariffs/` | تعرفهٔ ثبت‌شدهٔ کاربر: `hs_prefix`، `country`، `title_fa`، `customs_duty_pct`، `commercial_profit_pct`، `vat_pct`، `levies`، `source`، `last_checked`، `confidence` |
| GET | `S/tariffs/lookup/?hs=8413.70[&country=IR]` | بلندترین پیشوندِ ثبت‌شده: `{found:true, tariff, stale}` (`stale` = بیش از ۹۰ روز بی‌بررسی) یا `{found:false, message}`. کدِ HS با رقمِ فارسی هم قبول است؛ `country` خالی یا `IR` یعنی تعرفهٔ ایران (ردیفِ بدونِ کشور و ردیفِ کشورِ IR هر دو دیده می‌شوند؛ ثبتِ جدید با IR به‌صورتِ «بدونِ کشور» ذخیره می‌شود) |

## ۴. پرونده (Deal)

| روش | مسیر | کار |
|---|---|---|
| GET | `S/deals/` | فیلتر: `direction` (import/export)، `status`، `stage`، `party`؛ `q` (شماره/عنوان/طرف/ثبت سفارش) |
| POST | `S/deals/` | ساخت با برنامهٔ مرحله‌ها. بدنهٔ پیش‌فرض: `{direction, title, currency, incoterm, payment_method, party?, named_place?, exchange_rate?, transport_mode?, origin_country?, destination_country?, port_loading?, port_discharge?, advance_pct?, payment_terms_en?, delivery_terms_en?, validity_days?, registration_no?, registration_expires_on?, expected_close_on?, notes?}` |
| GET/PATCH/DELETE | `S/deals/<id>/` | با عوض‌شدنِ روشِ پرداخت/اینکوترمز/حمل، کارها و سندهای لازم هم‌خوان می‌شود. فیلدهای `number`، `stage`، `status`، `goods_total` فقط‌خواندنی‌اند |
| GET | `S/deals/<id>/full/` | `{deal, lines[], stages[], blockers:{<کلیدِ مرحله>:{tasks,documents,compliance}}, tasks[], documents[], compliance[], events[] (۵۰ تای آخر), lc|null, shipments[], payments[], commitments[]}` — یک پاسخ برای صفحهٔ پرونده |
| GET/POST | `S/deals/<id>/lines/` | `{product?, description_fa, description_en, hs_code, qty, unit, unit_price, net_weight_kg, gross_weight_kg, packages, package_type, volume_cbm, origin_country, remarks}`؛ پاسخ شاملِ `amount` |
| PATCH/DELETE | `S/deals/<id>/lines/<lid>/` | جمعِ پرونده خودکار به‌روز می‌شود |
| GET | `S/deals/<id>/stages/` | مرحله‌ها `{key, order, status, due_on, started_at, done_at, blocked_reason, assignee, note, title}` + موانعِ مرحلهٔ جاری |
| POST | `S/deals/<id>/stages/<key>/<action>/` | `action ∈ complete|block|unblock|skip|reopen`؛ بدنه: `{note?, reason?, force?}`. `block/skip` به `reason` نیاز دارند؛ `skip` فقط برای مرحلهٔ اختیاری؛ `complete` بدونِ `force` در صورتِ نقصِ الزامی‌ها ۴۰۰ با `error.code=requirements` و `error.data:{tasks,documents,compliance}` |
| POST | `S/deals/<id>/status/` | `{status: open|on_hold|cancelled, reason}` |
| POST | `S/deals/<id>/refresh-plan/` | کارها/سندهای لازم را با شرایطِ جاری هم‌خوان می‌کند |
| GET/POST | `S/deals/<id>/tasks/` | کارِ دستی `{title, stage_key?, who?, required?, due_on?, note?}` (پیش‌فرضِ `stage_key` = مرحلهٔ جاری) |
| PATCH/DELETE | `S/deals/<id>/tasks/<tid>/` | `{done:true}` زمان و کاربر را ثبت می‌کند |
| GET/POST | `S/deals/<id>/documents/` | multipart: `{kind, title?, status?, number?, issued_on?, expires_on?, file?, note?, required?, stage_key?}`؛ پسوند و حجمِ مجاز بررسی می‌شود. پاسخ: `kind_title`، `has_file`، `original_name`، `file_url` (= نشانیِ **دانلودِ احرازشده**، نه `/media/…`)؛ فیلدِ `file` در پاسخ نیست (§۱۲.۳) |
| PATCH/DELETE | `S/deals/<id>/documents/<did>/` | |
| GET | `S/deals/<id>/documents/<did>/download/` | دانلودِ فایلِ آپلودشده (فقط اعضای مجازِ همین فروشگاه؛ بیننده هم می‌تواند). پیش‌فرض `attachment` با نامِ اصلی؛ `?inline=1` فقط برای pdf/png/jpg. سندِ بی‌فایل ⇒ ۴۰۴ `no_file` |
| GET/POST | `S/deals/<id>/compliance/` | بندِ انطباقِ تازه؛ PATCH/DELETE: `S/deals/<id>/compliance/<cid>/` با `{status, ref_no, valid_until, note}` |
| GET | `S/deals/<id>/events/` | تاریخچه (جدیدترین اول) |
| GET | `S/deals/<id>/generate/` | فهرستِ اسنادِ PDFِ ساخته‌شده |
| POST | `S/deals/<id>/generate/` | `{kind: proforma|commercial_invoice|packing_list|quote, lang: fa|en|bi, valid_until?, freight?, insurance?, discount?, notes?, marks?, other_charges?:[{label_en,label_fa,amount}]}` ⇒ ۲۰۱ `{id, kind, number, lang, issued_on, valid_until, created_at, total, currency}` |
| GET | `S/deals/<id>/generated/<gid>/pdf/` | بایت‌های PDF (`application/pdf`) از روی عکسِ لحظه‌ای؛ اگر دادهٔ ذخیره‌شده خراب باشد ۴۰۹ `bad_snapshot` (نه ۵۰۰) |
| DELETE | `S/deals/<id>/generated/<gid>/` | حذفِ سندِ تولیدشده (مالک/مدیر؛ در تاریخچهٔ پرونده ثبت می‌شود) ⇒ ۲۰۴ |

### وضعیت‌ها و مقدارهای مجاز
`GET /trade/ref/enums/` همهٔ فهرست‌های مقدار برای منوها را می‌دهد (جهت، حمل، روشِ پرداخت، وضعیتِ پرونده/مرحله/سند، نوعِ طرف، غربالگری، برچسبِ کالا، نوعِ پرداخت، نوع و وضعیتِ L/C، وضعیتِ محموله، روش‌های تسویه، انواعِ انطباق، نوعِ نرخ، نوع/زبانِ سندِ ساخته‌شده، تصمیمِ بازار، معیارهای بازار با وزن، مؤلفه‌های اینکوترمز، مبناهای عوارض).

## ۵. محموله، پرداخت، L/C، تعهدِ ارزی، نرخ

| روش | مسیر | بدنه / فیلتر |
|---|---|---|
| GET/POST | `S/shipments/` | فیلتر `status`، `deal`، `mode`، `q`. بدنه: `{deal, mode, carrier, vessel, booking_no, transport_doc_type, transport_doc_no, port_loading, port_discharge, etd, eta, atd, ata, status, packages, gross_weight_kg, volume_cbm, freight_amount, freight_currency, tracking_url, notes}` (نقطه‌های مسیر از قالبِ روشِ حمل ساخته می‌شود) |
| POST | `S/deals/<id>/shipments/` | محمولهٔ تازه برای همین پرونده |
| GET/PATCH/DELETE | `S/shipments/<id>/` | پاسخ: `containers[]`، `milestones[]`، `deal_number`. PATCH خطِ زمانی را هم‌خوان می‌کند (sweep2): تغییرِ `etd`/`eta` ⇒ «تاریخِ برنامه»ی نقطه‌های حرکت/رسیدن (پیمایشِ خودکار؛ تاریخِ دستی عوض نمی‌شود)؛ پیشرفتِ `status` (مثلاً `in_transit`) ⇒ تاریخِ واقعیِ نقطهٔ همان وضعیت و `atd`/`ata` ِ خالی (برگشت و `cancelled` اثری ندارد) |
| PATCH | `S/shipments/<id>/milestones/<mid>/` | `{actual_on?, planned_on?, note?}` |
| POST/DELETE | `S/shipments/<id>/containers/` و `…/containers/<cid>/` | `{type, number, seal_no, gross_weight_kg, packages}` |
| GET/POST | `S/payments/` | فیلتر `deal`، `status`، `direction` (in/out)، `kind`، `late=1`. بدنه: `{deal, direction, kind, method, amount, currency, rate_irr?, due_on, status?, party?, reference?, note?}`؛ پاسخ: `late` |
| GET/PATCH/DELETE | `S/payments/<id>/` | |
| POST | `S/payments/<id>/mark-paid/` | `{paid_on?, rate_irr?, reference?}` |
| GET/POST/PATCH/DELETE | `S/deals/<id>/lc/` | اعتبارِ اسنادیِ پرونده: `{lc_number, lc_type, issuing_bank, advising_bank, confirming_bank, amount, currency, tolerance_pct, issue_date, expiry_date, expiry_place, latest_shipment_date, presentation_days, usance_days, partial_shipments, transhipment, port_loading, port_discharge, goods_description, additional_conditions, status, rules}`؛ پاسخِ همهٔ متدها: `{lc, check, shipment_date_used}` — `lc` همین فیلدها + `documents[]` (چک‌لیستِ اسناد)، `check` = `{ok, issues[], dates:{latest_presentation, binding, days_left, warnings[], bank_review_days}}` (بر پایهٔ آخرین محمولهٔ غیرلغوشده)، `shipment_date_used` = تاریخِ بارگیریِ به‌کاررفته (`atd` وگرنه `etd`). POST اگر اعتبار نبود: مبلغ/ارز/نوع/بنادر را از پرونده پر می‌کند و ۶ سندِ پیش‌فرض می‌سازد؛ بار دوم ⇒ ۴۰۰ `lc_exists`. GET بدونِ اعتبار ⇒ ۲۰۰ با `{lc: null, check: null, shipment_date_used: null}` (حالتِ خالی؛ sweep2 — پیش‌تر ۴۰۴ `no_lc` بود و کنسولِ مرورگر هر بار خطا می‌گرفت؛ پروندهٔ ناموجود همچنان ۴۰۴ است). PATCH با `amend=1` شمارندهٔ اصلاح را زیاد می‌کند |
| POST/PATCH/DELETE | `S/deals/<id>/lc/documents/` و `…/<lid>/` | `{kind, originals, copies, wording, status, discrepancy}` |
| GET/POST | `S/commitments/` | `{deal, declaration_no, declared_on, amount, currency, due_on?, note}`؛ بدونِ `due_on` ⇒ از `export_fx_deadline_days` پر می‌شود؛ پاسخ: `settlements[]`، `settled_amount`، `remaining`، `state` (open|partial|overdue|settled) |
| GET/PATCH/DELETE | `S/commitments/<id>/` | |
| POST | `S/commitments/<id>/settle/` | `{method, amount (>0), settled_on?, reference?, note?}` ⇒ ۲۰۱ **`{settlement:{…}, commitment:{…}}`** (`commitment` همان شکلِ `S/commitments/<id>/` با `settlements[]`، `settled_amount`، `remaining`، `state` به‌روز)؛ بیش از باقی‌مانده ⇒ ۴۰۰ `over_settle` با `error.data.remaining` |
| GET/POST | `S/rates/` | فیلتر `currency` (کد)، `kind`، `latest=1`. بدنه `{currency, kind: free|exchange_center|customs|bank|…, rate_irr, as_of, source, note}` (ریال به‌ازای هر واحد ارز) |
| DELETE | `S/rates/<id>/` | |
| POST | `S/rates/fetch/` | دریافتِ اختیاری از `rates_url` (فقط اگر `rates_enabled`) |

## ۶. ماشین‌حساب‌ها (POST `S/calc/<name>/`)

بیننده هم می‌تواند حساب کند. `save=1` یا `save_title` (و اختیاری `deal`) برآورد را در `S/estimates/` ذخیره می‌کند (دسترسیِ نوشتن) و `estimate_id` برمی‌گرداند. پیش‌فرض‌های پرشده در `defaults_used` گزارش می‌شوند.

| `name` | ورودی | خروجیِ مهم |
|---|---|---|
| `landed-cost` | `currency`، `incoterm`، `fx_rate_pay`، `fx_rate_customs?`، `lines:[{name, qty, unit, unit_price, weight_kg, customs_duty_pct, commercial_profit_pct, hs_code?}]`، هزینه‌های ارزیِ جدا (`origin_inland`، `export_clearance`، `origin_port`، `freight`، `insurance`)، `dest_deductions`، `other_customs_additions`، `customs_duty_pct`/`commercial_profit_pct` پیش‌فرض، `levies:[{name, pct|amount, base}]`، `vat_pct`، `vat_exempt`، `vat_recoverable`، `vat_base_includes_levies`، `local_costs:[{name, amount}]`، `allocation: value|weight` | `landed_cost_irr`، `landed_cost_toman`، `total_cash_irr`، `per_unit_irr` (فقط وقتی همهٔ سطرها یک واحد دارند)، `per_kg_irr`، `goods_foreign`، `customs_value_foreign`، `customs_value_irr`، `duties_total_irr`، `levies_irr`، `vat_irr`، `vat_recoverable`، `local_costs_irr`، `uplift_pct`، `fx_rate_pay`، `fx_rate_customs`، `breakdown:[{key,label,amount}]`، `lines:[{i,name,qty,unit,unit_price,goods_pay,adds_pay,cv,duty_pct,duty,profit_pct,profit,levies,vat,local,total_cash,landed,unit_landed,per_kg}]`، `warnings` (همهٔ ریال‌ها صحیح؛ مبلغ‌ها رشته) |
| `export-price` | `fx_rate`، `unit_cost_irr`، `qty`، `margin_pct`، `margin_mode: markup|margin`، `origin_inland_irr`، `export_clearance_irr`، `origin_port_irr`، `other_costs_irr[]`، `freight`، `insurance|insurance_rate_pct`، `dest_port`، `dest_inland`، `unloading`، `bank_charges_pct`، `commission_pct`، `incentive_irr` | `exw_irr`، `base_cost_irr`، `other_costs_irr`، `fx_rate`، `qty`، `terms:{EXW|FCA|FOB|CFR|CIF|CIP|DAP:{irr, foreign (جمعِ ارزی), unit_foreign (هر واحد), charges_irr, insurance_irr, profit_irr}}`، `profit_irr`، `profit_pct_of_cost`، `margin_pct_of_price`، `incentive_irr`، `profit_with_incentive_irr`، `fx_commitment_foreign` (= جمعِ ارزیِ FOB)، `exw_profit_check_irr`، `notes` |
| `incoterm-convert` | `from_term`، `to_term`، `price`، `costs:{…}`، `insurance_rate_pct?` | `price_from`، `exw_value`، `price_to`، `steps[]`، `insurance`، `notes` |
| `container` | `volume_cbm`، `weight_kg`، `containers?:[کد]`، `efficiency_pct?` | `options[{code,count,by_volume,by_weight,volume_util_pct,weight_util_pct,limiting}]`، `lcl_hint`، `notes` |
| `lc-dates` | `amount`، `lc_amount`، `tolerance_pct`، `shipment_date`، `latest_shipment_date`، `expiry_date`، `presentation_days?` | `ok`، `issues[]`، `dates` |
| `currency` | `amount`، `from`، `to` (یا `from_rate`، `to_rate`) | `amount`، `to_amount`، `irr`، `toman` |
| `market-score` | `scores:{demand,competition,tariff_access,logistics,payment_risk,compliance_risk}` (۱ تا ۵)، `weights?` | `total` (۰–۱۰۰)، `suggestion` (target/watch/drop)، `missing` |

| روش | مسیر | کار |
|---|---|---|
| GET/POST | `S/estimates/` (فیلتر `kind`، `deal`) و `S/estimates/<id>/` | برآوردهای ذخیره‌شده `{kind: landed|export|convert, title, inputs, result}` |
| GET/POST | `S/market/` و `S/market/<id>/` | بازارشناسی `{country, product, hs_code, title, scores, decision, competitors, entry_barriers, sources, notes}`؛ `total_score` هنگامِ ذخیره محاسبه می‌شود |

## ۷. گزارش‌ها

| مسیر | خروجی |
|---|---|
| `GET S/reports/deals-by-stage/` | شمارِ پرونده‌های باز به‌تفکیکِ جهت و مرحله |
| `GET S/reports/commitments/` | `{results}` تعهدهای ارزیِ باز با باقی‌مانده و وضعیت |
| `GET S/reports/landed-by-product/` | بهای تمام‌شدهٔ ذخیره‌شده به‌ازای کالا |
| `GET S/reports/payments/` | خلاصهٔ پرداخت‌ها (به‌تفکیکِ ارز، عقب‌افتاده) |
| `GET S/reports/shipments/?days=45` | `{results}` محموله‌های نزدیک (۱–۳۶۵ روز) |
| `GET S/reports/party/?id=<id>` | سابقهٔ معامله با یک طرف (`reports.party_history`) |
| `GET S/reports/party-funnel/` | قیفِ «سرنخ ⇐ مشتری»: `{total, stages:[{status,label,count,by_kind}], sources:[{source,label,total,active,conversion_pct}], conversion_pct, overdue_next_actions:[…]}` |
| `GET S/reports/cost-variance/?deal=<id>` | همان `deals/<id>/cost-variance/` (§۱۱) |
| `GET S/reports/market-intel/?hs=&country=` | آمارِ تجارت (رشدِ سالِ آخر) و آمارِ قیمت‌های دیده‌شده (§۱۱) |
| `GET S/reports/export.xlsx?which=all|deals|payments|shipments|commitments|parties|products|landed|costs|market|fairs|rfqs|customs` | فایلِ اکسل با سرستونِ فارسی |

## ۸. مرجع (سراسری، `GET /trade/ref/<name>/`)

`countries` (`?q=`)، `currencies`، `incoterms` (۱۱ مورد با ریسک/هزینه/بیمه/مؤلفه‌ها)، `containers`، `params` (پارامترهای مقرراتی با منبع، تاریخ، اطمینان)، `doc-types` (۳۵ نوع سند)، `stages` (قالبِ `{import:[…۹], export:[…۱۱]}` با کارها و سندهای هر مرحله و `help`)، `enums`. نامِ ناشناخته ⇒ ۴۰۴ `unknown_ref`.

## ۹. آموزش (سراسری، `/trade/learn/…`)

| روش | مسیر | پاسخ |
|---|---|---|
| GET | `learn/course/` | `{course:{key,title_fa,summary_fa,level_fa,version,reviewed_on}, modules:[{key,order,title_fa,summary_fa,goals,has_quiz,quiz_best:{correct,total,pct,passed}|null,lessons:[{key,title_fa,minutes,done}]}], progress:{done,total,pct}}` |
| GET | `learn/lessons/<key>/` | `{key,module,order,title_fa,minutes,body,example,key_points,changing_facts:[{text,source_title,source_url,checked_on,confidence}],glossary_keys,tool_hint, done, glossary:[…], prev, next, module_title}` |
| POST / DELETE | `learn/lessons/<key>/complete/` | `{done:true}` / `{done:false}` (به‌ازای کاربر) |
| GET | `learn/glossary/?q=&category=` | `{count, categories, results:[{key,term_fa,term_en,abbreviation,category,definition_fa,example_fa,see_also}]}` |
| GET | `learn/glossary/<key>/` | یک واژه |
| GET | `learn/quiz/<module_key>/` | `{module,title_fa,pass_pct,questions:[{id,order,text_fa,options}]}` (بدونِ پاسخِ درست) |
| POST | `learn/quiz/<module_key>/` | `{answers:[شمارهٔ گزینه یا null برای هر پرسش، به‌ترتیب]}` ⇒ `{correct,total,pct,passed,pass_pct,results:[{id,your,correct_index,ok,explanation_fa}]}`؛ تعدادِ نادرست ⇒ ۴۰۰ `bad_answers` |
| GET | `learn/help/` | `{keys:[…]}` همهٔ کلیدها |
| GET | `learn/help/?keys=a,b,c` | `{results:[{key,title_fa,what_fa,why_fa,tip_fa,lesson_key,glossary_key,volatile,volatile_note}], missing:[…]}` |
| GET | `learn/help/<key>/` | یک راهنما؛ نبودن ⇒ ۴۰۴ `no_help` |
| GET | `learn/search/?q=` (≥۲ نویسه) | `{results:[{type: lesson|glossary|help, key, title}]}` |

## ۱۰. نقشهٔ صفحه‌ها به API (برای بخشِ ۲)

| صفحه | API |
|---|---|
| `trade_home` | `dashboard/`، `alerts/` (+`alerts/ack/`)، `learn/course/` (ادامهٔ آموزش) |
| `trade_deals` | `deals/`، `deals/<id>/full/`، `deals/<id>/stages/<key>/<action>/`، `…/tasks/`، `…/documents/`، `…/compliance/`، `…/lines/`، `…/generate/`، `…/events/`، `…/shipments/`، `…/lc/`، `payments/?deal=`، `ref/stages/`، `ref/enums/`، `learn/help/?keys=` |
| `trade_parties` | `parties/` و زیرمسیرها، `ref/countries/` |
| `trade_products` | `products/`، `hs/*`، `tariffs/`، `tariffs/lookup/` |
| `trade_calc` | `calc/<name>/`، `estimates/`، `market/`، `ref/incoterms/`، `ref/containers/`، `rates/?latest=1` |
| `trade_shipments` | `shipments/` و زیرمسیرها |
| `trade_payments` | `payments/`، `deals/<id>/lc/` |
| `trade_currency` | `rates/`، `commitments/`، `ref/params/` |
| `trade_reports` | `reports/*` (شاملِ `party-funnel`، `cost-variance`، `market-intel`)، `reports/export.xlsx` |
| `trade_fairs` (زیرِ «طرف‌ها» یا صفحهٔ جدا) | `fairs/`، `fairs/<id>/`، `ref/enums/` |
| `trade_rfqs` (زیرِ «پرونده‌ها» یا صفحهٔ جدا) | `rfqs/`، `rfqs/<id>/`، `rfqs/<id>/offers/…`، `rfqs/<id>/compare/` |
| صفحهٔ پرونده (تب‌های تازه) | `customs/?deal=`، `costs/?deal=`، `deals/<id>/cost-variance/`، `rfqs/?deal=` |
| `trade_calc` / بازارشناسی (تب‌های تازه) | `prices/`، `flows/`، `reports/market-intel/` |
| `trade_learn` | همهٔ `learn/*`، `hs/*` |

## ۱۱. افزوده‌های دورِ دوم: بازاریابی، استعلام، گمرک، هزینه، بازار

> همان قراردادهای §۰. مبلغ‌ها رشته؛ ارز با شناسهٔ (`id`) `ref/currencies/`. فیلدهای فقط‌خواندنیِ هر پاسخ در عبارتِ «پاسخ» آمده.

### ۱۱.۱ فیلدهای تازهٔ طرف و پرونده
* `Party`: `source` (`fair|registry|map|website|inbound|referral|social|other`)، `fair` (شناسهٔ نمایشگاهِ همین فروشگاه)، `preferred_lang` (`fa|en|bi`؛ پیش‌فرضِ زبانِ سندِ PDF وقتی `lang` در `generate/` نیامده).
* `Deal`: `fx_supply` (`exchange_center|nima|exchange_house|own_fx|export_proceeds|barter|other`؛ فقط یادداشتِ راهنما)، `bank` (شناسهٔ طرفی از نوعِ بانک در همین فروشگاه).
* گزینه‌های همهٔ این‌ها: `GET /trade/ref/enums/` (کلیدها: `party_sources`، `doc_langs`، `fx_supplies`، `fair_statuses`، `fair_roles`، `rfq_kinds`، `rfq_statuses`، `customs_lanes`، `customs_statuses`، `customs_procedures`، `cost_categories`، `price_sources`، `trade_flows`).

### ۱۱.۲ نمایشگاه‌ها

| روش | مسیر | بدنه / فیلتر |
|---|---|---|
| GET/POST | `S/fairs/` | فیلتر: `status`، `country` (ISO2)، `role`، `upcoming=1` (تمام‌نشده و غیرِ «شرکت نمی‌کنیم»)، `q`. بدنه: `name_fa`/`name_en` (یکی لازم)، `country`، `city`، `venue`، `start_on`، `end_on` (≥ شروع)، `sector`، `website`، `status: considering|registered|attending|attended|skipped`، `role: visitor|exhibitor`، `booth_no`، `booth_cost`، `currency`، `goals`، `results`، `notes`. پاسخ: + `country_name`، `currency_code`، `party_count` |
| GET/PATCH/DELETE | `S/fairs/<id>/` | حذفِ نمایشگاه فقط پیوندِ `Party.fair` را خالی می‌کند |

### ۱۱.۳ استعلام و پیشنهاد

| روش | مسیر | بدنه / پاسخ |
|---|---|---|
| GET/POST | `S/rfqs/` | فیلتر: `kind`، `status`، `deal`، `q`. بدنه: `kind: goods|freight|insurance|clearance|inspection|other`، `title`، `description`، `deal`، `product`، `qty`، `unit`، `incoterm`، `destination`، `needed_by`، `sent_on`، `due_on` (≥ `sent_on`)، `status: draft|sent|comparing|cancelled` (`decided` فقط با انتخاب). **شمارهٔ `RFQ-<سالِ جلالی>-۰۰۰۱` خودکار.** پاسخ: + `offer_count`، `selected_offer`، `deal_number`، `incoterm_code` |
| GET/PATCH/DELETE | `S/rfqs/<id>/` | GET شاملِ `offers:[…]` |
| GET/POST | `S/rfqs/<id>/offers/` | بدنه: `party` (id) یا `party_name` (یکی لازم)، `total_price`، `currency`، `rate_irr?` (خالی ⇒ آخرین نرخ)، `extra_cost` (هزینه‌های جاافتاده به همان ارز)، `incoterm`، `lead_time_days`، `moq`، `payment_terms`، `received_on`، `valid_until`، `notes`. ثبتِ پیشنهاد استعلامِ پیش‌نویس/فرستاده‌شده را «در حالِ مقایسه» می‌کند؛ استعلامِ لغوشده ⇒ ۴۰۰ `rfq_cancelled` |
| GET/PATCH/DELETE | `S/rfqs/<id>/offers/<oid>/` | حذفِ پیشنهادِ برگزیده استعلام را به «در حالِ مقایسه» برمی‌گرداند |
| POST | `S/rfqs/<id>/offers/<oid>/select/` | برمی‌گزیند (فقط یکی)، استعلام ⇒ `decided`، در پرونده رویدادِ `rfq_selected` می‌نویسد؛ بیننده ⇒ ۴۰۳ |
| GET | `S/rfqs/<id>/compare/` | `{rfq_id, number, kind, qty, unit, rows:[{offer_id, name, currency, total_price, extra_cost, total_comparable, rate_irr, total_irr, per_unit_irr, incoterm, lead_time_days, valid_until, expired, is_selected, payment_terms, warnings[], rank, vs_cheapest_pct}], cheapest_offer_id, fastest_offer_id, selected_offer_id, warnings[]}`؛ سطرهای بی‌نرخ (`total_irr:null`) آخرند؛ برای بیننده هم مجاز |

### ۱۱.۴ اظهارنامهٔ گمرکی

| روش | مسیر | بدنه / فیلتر |
|---|---|---|
| GET/POST | `S/customs/` | فیلتر: `deal`، `status`، `lane`، `procedure`، `q`. بدنه: `deal` (لازم)، `shipment` (باید مالِ همان پرونده باشد)، `declaration_no`، `cotage_no`، `cotage_date`، `customs_office`، `procedure: import_final|export_final|temporary_in|temporary_out|transit|re_export|other`، `broker` (طرف)، `lane: green|yellow|red`، `status: draft|lodged|assessed|released|exited|cancelled`، `hs_code`، `foreign_value`، `currency`، `customs_value_irr`، `duty_irr`، `commercial_profit_irr`، `vat_irr`، `other_charges_irr`، `lodged_on`، `released_on` (≥ ثبت)، `exit_on`، `notes`. پاسخ: + `total_charges_irr` (جمعِ چهار حقوق)، `deal_number`، `broker_name` |
| GET/PATCH/DELETE | `S/customs/<id>/` | |

### ۱۱.۵ هزینهٔ پرونده و برآورد در برابر واقعی

| روش | مسیر | بدنه / پاسخ |
|---|---|---|
| GET/POST | `S/costs/` | فیلتر: `deal`، `category`، `estimate=1|0`، `q`. بدنه: `deal`، `category: goods|freight|insurance|duty|vat|port|clearance|inspection|bank|inland|packaging|other`، `title`، `amount`، `currency`، `rate_irr?`، `is_estimate`، `party`، `paid_on`، `reference`، `note`. **پاسخِ فقط‌خواندنی:** `amount_irr` (با نرخِ خودش یا آخرین نرخِ ثبت‌شده؛ ریال ⇒ ۱)، `rate_missing` (نرخی نبود ⇒ ریال صفر و `true`؛ حدس زده نمی‌شود) |
| GET/PATCH/DELETE | `S/costs/<id>/` | پس از ویرایش ریال دوباره حساب می‌شود |
| POST | `S/costs/recalc/` | `{deal?}` ⇒ `{updated, still_missing}`؛ پس از ثبتِ نرخِ ارز بزنید |
| GET | `S/deals/<id>/cost-variance/` | `{deal_id, deal_number, categories:[{category,label,estimate_irr,actual_irr,diff_irr,diff_pct}], totals:{…}, per_unit:{estimate_irr,actual_irr}, qty, missing_rates}`؛ اختلاف = واقعی − برآورد؛ `diff_pct` فقط وقتی برآورد صفر نیست |

### ۱۱.۶ قیمتِ دیده‌شده و آمارِ تجارت

| روش | مسیر | بدنه / فیلتر |
|---|---|---|
| GET/POST | `S/prices/` | فیلتر: `hs` (پیشوند)، `country`، `source_kind`، `q`. بدنه: `title`، `product`، `hs_code`، `country`، `competitor`، `price` (>0)، `currency`، `unit`، `incoterm`، `observed_on`، `source_kind: web|fair|buyer|catalog|stat|other`، `source`، `note` |
| GET/PATCH/DELETE | `S/prices/<id>/` | |
| GET/POST | `S/flows/` | فیلتر: `hs`، `country`، `partner`، `flow`، `year`، `q`. بدنه: `country` (لازم)، `partner?`، `hs_code` (۲ تا ۶ رقم)، `flow: import|export`، `year` (۱۹۸۸–۲۱۰۰)، `value_usd`، `quantity`، `unit`، `source`، `source_url`، `note` |
| GET/PATCH/DELETE | `S/flows/<id>/` | |
| GET | `S/reports/market-intel/?hs=&country=` | `{hs, country, flows:[{country,country_name,partner,hs_code,flow,years:[{year,value_usd}],last_year,last_value_usd,growth_pct}], prices:[{hs_code,country,currency,count,min,max,avg,latest,latest_on}]}` |

### ۱۱.۷ هشدارهای تازه (`S/alerts/`)
`fair_soon` (نمایشگاهِ ثبت‌نام‌شده/در حالِ شرکت که در `۴ × alert_days_ahead` روز شروع می‌شود)، `fair_result` (نمایشگاهِ تمام‌شده که نتیجه‌اش ثبت نشده)، `rfq_due` (استعلامِ فرستاده/در حالِ مقایسه با مهلتِ پاسخِ گذشته). `dashboard/` شمارنده‌های `fairs_upcoming`، `open_rfqs`، `open_declarations` را هم دارد.

### ۱۱.۸ درس و راهنمای تازه
فصلِ ۱۴ (`m14-marketing-sourcing-costs`، ۵ درس و آزمونِ ۵ پرسشی)، ۷ واژهٔ تازه و ۱۴ راهنمای بافتاری (`fair`، `fair_status`، `party_source`، `doc_lang`، `rfq`، `rfq_offer`، `rfq_extra_cost`، `customs_declaration`، `customs_lane`، `deal_cost`، `cost_variance`، `price_observation`، `trade_flow`، `fx_supply`). مقدارِ `tool_hint` درس‌ها: `fairs`، `rfqs`، `customs`، `costs`، `market-intel` (به صفحه/تبِ مربوط نگاشت شود).

## ۱۲. اصلاح‌های پس از بازبینیِ بخشِ ۱ (fix1)

### ۱۲.۱ شناسه و کد در فهرست‌های مرجع
`GET /trade/ref/countries|currencies|incoterms/` اکنون `id` هم می‌دهد (کانتینر از پیش داشت). همهٔ فیلدهای نوشتنی که به این جدول‌ها اشاره می‌کنند شناسه **یا** کد می‌پذیرند. مثالِ پروندهٔ صادراتی با منوی ارز/اینکوترمز/کشور:

```
GET /api/v1/trade/ref/currencies/   → [{"id": 3, "code": "USD", "name_fa": "...", "decimals": 2, ...}]
POST S/deals/  {"direction":"export","title":"t","currency":3,"incoterm":"FOB","payment_method":"advance","destination_country":"AZ"}
```

### ۱۲.۲ جست‌وجوی فارسیِ نرمال‌شده
`hs/search`، `learn/glossary?q=`، `learn/search`، `ref/countries?q=` و همهٔ `?q=`های فهرست‌های فروشگاهی (طرف، کالا، پرونده، محموله، پرداخت، تعهد، تعرفه، بازارشناسی، نمایشگاه، استعلام، اظهارنامه، هزینه، قیمت، آمار) پرسش و متن را پیش از مقایسه به یک شکل درمی‌آورند: ی/ک/ة عربی ⇐ فارسی، کسره و تشدید و تنوین و همزه حذف، آ/أ/إ ⇐ ا، ZWNJ و نقطه و خط‌تیره ⇐ فاصله، رقمِ فارسی/عربی ⇐ لاتین، حروفِ لاتین کوچک. همهٔ کلمه‌های پرسش باید در متن باشند؛ شکلِ بی‌فاصله هم می‌خواند («پلیاتیلن» = «پلی اتیلن» = «پلی‌اتیلن»). بنابراین «گواهی مبدأ»، «گواهیِ مبدأ» و «گواهي مبدا» یک نتیجه می‌دهند. سقفِ نتیجه در فهرست‌های فروشگاهی ۵٬۰۰۰ ردیف است.

### ۱۲.۳ فایل‌های سند خصوصی‌اند
فایلِ آپلودشده زیرِ `NM_DATA_DIR/trade_private/<سال>/<ماه>/<uuid>.<پسوند>` می‌ماند (نه `/media/`) و فقط از `S/deals/<id>/documents/<did>/download/` با احرازِ هویتِ عضوِ فروشگاه داده می‌شود. نامِ اصلی در `original_name` است. کلاینت باید برای نمایشِ پیوند از `file_url` استفاده کند و برای PDFِ درون‌صفحه `?inline=1` را اضافه کند. با حذفِ سند یا جایگزینیِ فایل، فایلِ قبلی از دیسک پاک می‌شود.

### ۱۲.۴ ورودیِ بدشکلِ ماشین‌حساب ⇒ ۴۰۰
بدنهٔ غیرِ شیء، رشته به‌جای فهرست یا شیء، `null` در فهرست، عددِ نامعتبر یا بزرگ‌تر از ۱۰ به توانِ ۱۸ (`1e400`)، `presentation_days` غیرِ صحیح یا بیش از ۳۶۵۰ همه ۴۰۰ با `error.code=calc` و پیامِ فارسی می‌دهند (دیگر ۵۰۰ نیست). درصدها: حقوق و سودِ بازرگانی و عوارض ۰ تا ۱۰۰۰؛ ارزش‌افزوده، بیمه، کارمزد، کمیسیون و رواداری ۰ تا ۱۰۰؛ `margin_pct` نامنفی؛ مبلغ و وزن و هزینهٔ نامنفی. `containers` باید فهرست باشد. نمرهٔ بازارشناسی (`scores`) باید شیءِ «معیار ⇐ ۱ تا ۵» با معیارهای شناخته‌شده باشد.

### ۱۲.۴.۱ اعتبارسنجی‌های منطقیِ نوشتن (۴۰۰)
تعهدِ ارزی و تسویه: مبلغ > ۰ · سطرِ کالا: تعداد > ۰، قیمت/وزن/حجم ≥ ۰ · محموله: `eta ≥ etd` و `ata ≥ atd`، وزن/حجم/کرایه ≥ ۰ · طرف: دست‌کم یکی از `name_fa`/`name_en` (در ویرایش هم) · کالا: وزن/حجم/هزینه/قیمت/`moq` ≥ ۰، `pack_qty` > ۰، دست‌کم یک نام · برآورد: `inputs` و `result` باید شیء باشند · پرونده: `advance_pct` ۰–۱۰۰، `exchange_rate` > ۰، `expected_close_on ≥ opened_on` · اعتبارِ اسنادی: مبلغ ≥ ۰، رواداری ۰–۱۰۰، انقضا ≥ گشایش، آخرین مهلتِ بارگیری ≤ انقضا · تعرفه: حقوق/سود ۰–۱۰۰۰، ارزش‌افزوده ۰–۱۰۰، عوارض نامنفی.

### ۱۲.۵ حذفِ طرف/کالا (۴۰۹)
`DELETE S/parties/<id>/` و `S/products/<id>/` اگر ردیفی (پرونده، بانکِ پرونده، اعتبار، پرداخت، استعلام، اظهارنامه، سطرِ کالا، بازارشناسی ...) به آن‌ها ارجاع داده باشد ۴۰۹ می‌دهد: `{"detail": "این مورد در ۳ پروندهٔ معامله … به‌کار رفته …", "error": {"code": "in_use", "data": {"used_in": [{"label": "پروندهٔ معامله", "count": 3}]}}}`. به‌جای حذف: `PATCH {"is_active": false}` (و برای طرف می‌توان `status: inactive`). طرفِ بی‌استفاده مثلِ قبل ۲۰۴ می‌دهد.

### ۱۲.۶ GET چیزی نمی‌نویسد
`GET S/settings/` و `S/dashboard/` و هشدارها اگر ردیفِ تنظیماتِ فروشگاه نبود، مقدارهای پیش‌فرضِ ذخیره‌نشده می‌دهند؛ ردیف با اولین `PATCH S/settings/` (یا ساختِ پرونده/سند) ساخته می‌شود.

### ۱۲.۷ هشدارِ اینکوترمز/حمل (`warnings`)
پاسخِ پرونده (`DealSer`: فهرست، جزئیات، ساخت، ویرایش، `full/`) فیلدِ فقط‌خواندنیِ `warnings: [متن]` دارد. اکنون: قاعدهٔ دریایی‌محض (FOB، FAS، CFR، CIF؛ `mode="sea"` در مرجع) با نوعِ حملِ هوایی/جاده‌ای/ریلی/ترکیبی/پیک، و روشِ پرداختِ اعتبارِ اسنادی بدونِ ارز. فهرستِ خالی = مشکلی دیده نشد. خطا نیست و ذخیره می‌شود؛ رابط باید به‌صورتِ تذکر نشان دهد.

### ۱۲.۸ PDF
سندِ `lang=en` «شرایطِ پرداخت» را فقط انگلیسی می‌نویسد، `fa` فقط فارسی و `bi` هر دو؛ متنِ آزادِ `payment_terms_en` در en/bi جای برچسبِ استاندارد را می‌گیرد. کلمهٔ بسیار بلندِ بی‌فاصله (مثلاً ۱۶۰ نویسه) در سلول نویسه‌به‌نویسه شکسته می‌شود و بریده نمی‌ماند. عکسِ لحظه‌ایِ سندِ جدید کلیدِ `payment_key` هم دارد.

### ۱۲.۹ محتوای آموزشی (نسخهٔ ۳)
۵۱ درس (۵ درسِ تازه)، ۷۵ پرسش، ۱۷۴ واژه. درسِ تازه: `l04b-without-card` (چه کسانی بدونِ کارتِ بازرگانی هم می‌توانند معامله کنند)، `l12b-incoterm-choice`، `l14b-hidden-costs`، `l17b-choose-payment`، `l37b-first-deal-checklist`؛ بخش‌های افزوده به ۱۵ درسِ کم‌عمق. نامِ فارسیِ هر ۱۲۲۸ سرفصلِ HS کامل شد (ترجمهٔ خلاصه با برچسبِ «تقریبی؛ متنِ رسمی را از تعرفه بخوانید») و کلیدواژهٔ جست‌وجو برای ۱۴۰ سرفصلِ مهم (آبیاری، پلاستیک، فلز، برق) اضافه شد.

## ۱۳. افزوده‌های بخشِ ۲ (رابطِ پنل)

### ۱۳.۱ نمونهٔ آموزشی (`S/demo/`)

| روش | مسیر | کار |
|---|---|---|
| GET | `S/demo/` | `{exists, deals:[{id, number, title, direction}]}` — آیا نمونه هست؟ (بیننده هم می‌تواند) |
| POST | `S/demo/` | دو پروندهٔ فرضیِ علامت‌دار می‌سازد: **صادرات آبپاش به عراق** (حملِ جاده‌ای، FCA، پرداختِ ترکیبیِ ۳۰٪ پیش‌پرداخت، سه مرحلهٔ اول انجام‌شده، یک پیش‌پرداختِ ثبت‌شده، یک محموله، دو هزینه) و **واردات گرانولِ پلی‌اتیلن** (دریایی، CFR، L/C، دو مرحلهٔ اول، چک‌لیستِ اسنادِ اعتبار). ۲۰۱ با `created=true`؛ اگر نمونه هست ۲۰۰ و `created=false` و چیزی ساخته نمی‌شود. فقط مالک/مدیر |
| DELETE | `S/demo/` | فقط ردیف‌های علامت‌دارِ نمونه را پاک می‌کند (عنوانِ پرونده شاملِ «نمونهٔ آموزشی»، طرفی با برچسبِ `demo` که پروندهٔ دیگری ندارد، کالایی با `sku` که با `DEMO-` شروع می‌شود) و شمارش می‌دهد `{deals, parties, products}`. فقط مالک/مدیر |

همهٔ نام‌ها، شماره‌ها و مبلغ‌ها ساختگی‌اند و **هیچ نرخِ ارزی ساخته نمی‌شود** (نرخ را کاربر با منبع ثبت می‌کند).

### ۱۳.۲ «پول در راه» در `S/dashboard/`

کلیدِ تازهٔ `money_in_transit` (به‌تفکیکِ ارز؛ ارزهای مختلف هرگز جمع نمی‌شوند و تبدیلِ ریالی حدس زده نمی‌شود):

```
{ "commitments": [{"currency": "USD", "amount": "150.0000"}],            // مانده از تعهدِ ارزیِ باز
  "payments_in":  [{"currency": "USD", "amount": "100.0000", "late": "100.0000"}],   // دریافتِ برنامه‌ریزی‌شده و سهمِ عقب‌افتاده
  "payments_out": [{"currency": "USD", "amount": "50.0000",  "late": "0.0000"}],     // پرداختِ برنامه‌ریزی‌شده
  "goods": {"export": [{"currency": "USD", "amount": "250.0000"}], "import": []} }   // ارزشِ کالای پرونده‌های بازِ دارای محمولهٔ فعال
```
