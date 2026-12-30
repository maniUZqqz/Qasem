# اتصالِ NM به «کنترل بازدید و بازخورد مارکتینگ» (`insight_hooks`)

> مسیر: `backend/apps/insight_hooks/` — این فایل را کسی که بخواهد این بخش را **بدونِ کمکِ Claude** بفهمد و تغییر بدهد می‌خواند. راهنمای کاربر/مدیر: `docs/insight-fa.md`. فهرستِ کاملِ فایل‌ها: `docs/FILES-fa.md`.

## این بخش چه می‌کند

خودِ «کنترل بازدید و بازخورد مارکتینگ» یک بستهٔ جنگوی جدا به نام **`nm_insight`** است (middleware، ۲۱ جدول، ادمینِ فارسی، ردیابِ جاوااسکریپت، قیف/اتریبیوشن/A-B/نقشهٔ حرارتی/ضبط نشست، هشدار، یادآوری). آن بسته از NM چیزی نمی‌داند. این اپِ کوچک **فقط چسبِ NM** است — چیزهایی که بسته به‌تنهایی نمی‌تواند بداند:

1. **رویدادهای کسب‌وکارِ NM** (`events.py`): ثبت‌نام، ورود، ساختِ فروشگاه، انتخابِ پلنِ پولی، شروعِ پرداخت، پرداختِ موفق، استفاده از قابلیتِ اصلی (تصویر/ویدیو/کپشن …).
2. **آداپتورهای پیام** (`adapters.py`): هشدارِ تلگرام از راهِ `services.egress`، یادآوریِ پرداختِ ناتمام با پیامک (دروازهٔ `apps.mobile`) و ایمیل، و احترام به فهرستِ «تماس نگیر».
3. **ردیاب در سایت‌های منتشرشدهٔ سایت‌ساز** (`sites.py`): از راهِ nginxِ هر سایت.
4. **پیش‌فرض‌ها** (`seed.py`): قیف‌های فروشِ NM، سه قانونِ هشدار، یک قانونِ یادآوری (غیرفعال).
5. **آزمایش A/B در پنل** (`ab_api.py`، `urls.py`؛ صفحهٔ `frontend/src/features/marketing/ab/`، مسیرِ پنل `/tools/ab`، کلیدِ `marketing_ab`): ساخت/شروع/توقفِ آزمایش و دیدنِ نتیجه با جملهٔ ساده. نسخه را **ردیاب** (`/insight/t.js` ⇒ `POST /insight/x`) در سایت‌های منتشرشده و در پنل اعمال می‌کند؛ هر بازدیدکننده همیشه همان نسخه را می‌بیند.
6. **فایلِ GeoIPِ مشترک** (در `settings.py`): `NM_INSIGHT["GEOIP_PATH"]` فهرستِ `[/var/lib/nm-insight-geoip/dbip-city-lite.mmdb, <NM_DATA_DIR>/geoip/…]` است (NM، چغر و InstAI یک فایل را می‌خوانند)؛ تسکِ beatِ `nm-insight-geoip` برداشته شده چون تنها به‌روزرسانی‌کننده تایمرِ systemdِ `nm-insight-geoip.timer` است (برای برگرداندن: `NM_INSIGHT_GEOIP_BEAT=1`).
5. **تسک‌های Celery** (`tasks.py`): فلاشرِ آرام (به‌جای فلاشرِ پیش‌فرضِ بسته، چون SQLite یک نویسنده دارد) و «پرداختِ ناتمام ⇒ سبدِ رهاشده».

**ردیاب هیچ‌چیز نشان نمی‌دهد و چیزی نمی‌پرسد** (تصمیمِ مالک ۱۴۰۵/۰۹/۱۲؛ nm_insight ۱٫۱٫۰): نه نوارِ رضایت، نه «رد»، نه صفحهٔ حریم خصوصیِ افزونه، نه کوکی/هدری که ثبت را متوقف کند. `tests_wiring.py` (`test_consent_privacy_and_forget_pages_are_gone`، `test_visit_is_recorded_on_the_first_beacon_...`) و `tests_sites.py` (`test_html_filter_adds_nothing_but_the_script_tag`) این را نگه می‌دارند؛ نبایدش را برگردانید.

قاعدهٔ طلایی: **هیچ‌چیز از اینجا کارِ مشتری را نمی‌شکند** (همهٔ توابعِ رویداد استثنا نمی‌اندازند) و **هیچ پیامی خودبه‌خود نمی‌رود** (تلگرام، یادآوری و ضبطِ نشست پیش‌فرض خاموش‌اند و فقط مالک در ادمین روشنشان می‌کند).

## ساختارِ فایل‌ها

| فایل | کار |
|---|---|
| `__init__.py` | توضیحِ کلیِ اپ. |
| `apps.py` | `InsightHooksConfig`؛ هنگامِ بالا آمدنِ جنگو سیگنال‌های رویدادها (`events.connect`) و ساختِ پیش‌فرض‌ها بعد از migrate (`seed.connect`) را وصل می‌کند. |
| `events.py` | توابعِ رویداد: `signup`، `login`، `plan_selected`، `checkout_started` (با request) و `store_created`، `purchase`، `feature_used` (بی‌request، از سیگنالِ Store / BillingEvent / Job بعد از commit). همه با `try/except`. |
| `adapters.py` | `telegram`، `sms`، `email`، `optout`، `display_name` (نامِ داخلِ یادآوری) + کمک‌ها (`user_phone`، `plan_link`). با `NotSent` یک جملهٔ فارسیِ خطا می‌دهند که nm_insight در «سابقهٔ هشدارها/یادآوری‌ها» نشان می‌دهد. توکنِ تلگرام هرگز در پیام و لاگ نمی‌آید. |
| `sites.py` | متنِ nginx برای سایت‌های منتشرشده: پراکسیِ هم‌مبدأِ `/insight/…` به NM، پیشوندِ `/sites/<کلید>` روی مسیرِ صفحه‌ها، تزریقِ `<script src="/insight/t.js">` قبل از `</body>` (sub_filter) و بیرون‌گذاشتنِ `/admin/` ِ سایت. |
| `ab_api.py` | API ِ پنل برای «آزمایش A/B» (فقط کارکنان): `meta`، فهرست/ساخت، ویرایش/حذف، `start`، `stop`، `report`. منطق (اعتبارسنجی، تغییرهای مجاز، آزمونِ معناداری، جملهٔ فارسیِ «هنوز کافی نیست / برنده: …») در `nm_insight.experiments` است؛ این فایل فقط پوستهٔ DRF و دسترسی است. اگر بسته نصب نباشد ۵۰۳ با پیامِ فارسی. |
| `urls.py` | مسیرهای `/api/v1/insight/ab/…` (از `config/urls.py`). |
| `seed.py` | `seed_defaults()`: دو قیف، سه قانونِ هشدار، یک قانونِ یادآوری، ردیفِ تنظیمات. بعد از `migrate nm_insight` و با `manage.py insight_seed`. |
| `tasks.py` | `insight_hooks.flush_gently` (هر ۳۰ ثانیه): فلاشرِ آرام — صفِ ردیس را در دسته‌های ۵۰ تایی با مکث در SQLite می‌نویسد (قفلِ نوشتن < ۱ ثانیه)؛ `insight_hooks.rearm_unpaid_payments` (هر ۱۰ دقیقه): پرداختِ در انتظارِ بالای ۳۰ دقیقه ⇒ رویدادِ `add_to_cart` با نامِ «پرداختِ ناتمام #…». |
| `management/commands/insight_seed.py` | ساختِ دستیِ پیش‌فرض‌ها. |
| `management/commands/insight_check.py` | وارسیِ یک‌جایِ اتصال (بسته، middleware، آدرس‌ها، ردیس، جدول‌ها، GeoIP، زمان‌بندی، کلیدهای خاموش). |
| `management/commands/insight_clean_review_rows.py` | `manage.py insight_clean_review_rows [--apply]`: پاک‌کردنِ ردیف‌های آزمونِ بازبین (فقط `utm_campaign=rvreview1203` و رویدادهای `/sites/rvtest/`؛ بازدیدکنندهٔ دارای کاربر دست‌نخورده)؛ بدونِ `--apply` فقط می‌شمارد. ردیفِ «صفحهٔ سایت» (`nm_insight_page`) ِ مسیرِ آزمون که دیگر رویدادی ندارد هم پاک می‌شود. |
| `tests_clean_review.py` | آزمونِ همان فرمان. |
| `tests_legal_text.py` | آزمونِ اینکه `website/lib/legal.ts` (سیاستِ حریم و کوکی‌ها) دقیقاً همان را می‌گوید که ردیاب می‌کند: کوکی‌های `nmi_v`/`nmi_vj`/`nmi_s`، حدودِ دو سال، IPِ هش‌شده، ضبطِ نشستِ پیش‌فرض خاموش؛ بدونِ ادعای نادرست و بدونِ واژه‌های رضایت/انصراف. |
| `management/commands/insight_overhead.py` | اندازه‌گیریِ «قبل/بعد»ِ سربارِ middleware روی پشتهٔ واقعیِ NM. |
| `tests_base.py` | `InsightCase`: nm_insight را برای آزمون روشن و صف را حافظه‌ای می‌کند. |
| `tests_events.py` | آزمونِ رویدادها (ثبت‌نام، ورود، فروشگاه، پلن، پرداخت، قابلیت، پرداختِ ناتمام). |
| `stop.py` | صفحهٔ «دیگر یادآوری نفرستید» (پیوندِ امضاشدهٔ پایانِ ایمیلِ یادآوری؛ ایمیل را در فهرستِ «تماس نگیر» می‌گذارد). |
| `tests_adapters.py` | آزمونِ تلگرام/پیامک/ایمیل/لغو و خاموش‌بودنِ پیش‌فرض‌ها. |
| `tests_wiring.py` | آزمونِ تنظیمات، middleware، آدرس‌ها، Celery، ادمین، پنل، بذر. |
| `tests_sites.py` | آزمونِ متنِ nginx و نگهبانِ ارتقای ردیاب. |
| `tests_ab.py` | آزمونِ API ِ A/B: دسترسیِ فقط‌کارکنان، ساخت/ویرایش/حذف، اعتبارسنجیِ فارسی، شروع/توقف، سرو از راهِ `/insight/x` (چسبنده)، نمایشِ یک‌باره، جملهٔ «هنوز کافی نیست / برنده»، مسیرِ سایتِ منتشرشده. |

## کجا به بقیهٔ NM وصل است (فایل‌هایی که این اتصال در آن‌ها خط اضافه کرده)

| فایل | چه اضافه شد |
|---|---|
| `backend/config/settings.py` (آخرِ فایل) | تشخیصِ نصبِ بسته، `INSTALLED_APPS`/`MIDDLEWARE`، دیکشنریِ `NM_INSIGHT`، زمان‌بندیِ Celery (۷ مورد). |
| `backend/config/urls.py` | `include("nm_insight.urls")` ⇒ `/insight/…` و `/go/<نام>/`؛ و `api/v1/insight/` ⇒ `urls.py` ِ این اپ (A/B). |
| `backend/apps/accounts/views.py` و `urls.py` | `RegisterView.perform_create` ⇒ `signup`؛ `LoginView` (زیرکلاسِ simplejwt) ⇒ `login`. |
| `backend/apps/stores/views.py` | `perform_create` داخلِ `events.request_scope(request)`: «ساخت فروشگاه» به بازدیدکنندهٔ همان مرورگر می‌چسبد (نه یک بازدیدکنندهٔ جدا). |
| `backend/apps/billing/views.py` | انتخابِ پلنِ پولی ⇒ `plan_selected`. |
| `backend/apps/billing/payment_views.py` | شروعِ پرداخت ⇒ `checkout_started`. |
| `backend/apps/projects/hosting/publisher.py` (`_locations`) | بلوک‌های nginxِ `sites.py` در vhostِ سایت‌های منتشرشده. |
| `backend/apps/panel/registry.py` و `frontend/src/features/panel/registry.ts` | کلیدهای `marketing_insight` و `marketing_ab` («آزمایش A/B») در «ابزارها» (فقط کارکنان). |
| `frontend/src/App.tsx` | مسیرِ `/tools/ab` ⇒ `features/marketing/ab/AbTestsPage.tsx`. |
| `frontend/index.html` | `<script src="/insight/t.js" defer>` در پنل (بدونِ ضبطِ نشست). |
| `website/app/[locale]/layout.tsx` | همان ردیاب در سایتِ عمومی (با `data-replay="1"`: ضبط فقط اگر مالک در ادمین روشن کند؛ پیش‌فرض خاموش). |
| `deploy/nm/nginx-port_8040.conf` و `backend/apps/panel/domain_core.py` | `insight` و `go` به فهرستِ مسیرهای جنگو (`domain_core.LOCATIONS` نسخهٔ همین بلوک است که ابزارِ «دامنه و SSL» می‌نویسد؛ آزمونِ `apps.panel.tests_domain` یکی‌بودنشان را می‌سنجد). |
| `deploy/nm/install.sh` | نصبِ اختیاریِ wheel ِ nm_insight. |

## اگر خواستید X را عوض کنید ⇒ این فایل‌ها

- **یک رویدادِ کسب‌وکارِ تازه** (مثلاً «دعوتِ عضوِ تیم») ⇒ تابع در `events.py` + یک خط صدا زدن در همان ویو/سیگنال + آزمون در `tests_events.py`؛ در ادمین ← «قیف‌های تبدیل» می‌توانید آن را گامِ قیف کنید.
- **متنِ پیامِ یادآوری** ⇒ ادمین ← «یادآوری سبد رهاشده» (نه کد). پیام‌های فوتر (لغو) ⇒ `adapters.py` (`SMS_FOOTER`، `EMAIL_FOOTER`).
- **چه مسیری ثبت نشود** ⇒ `settings.py` ← `NM_INSIGHT["EXCLUDE_PREFIXES"]` (یا در ادمین ← تنظیمات ← «مسیرهای نادیده‌گرفته‌شده»).
- **قیف/هشدارِ پیش‌فرض** ⇒ `seed.py` (فقط برای نصبِ تازه؛ روی سرورِ موجود در ادمین ویرایش کنید).
- **ردیاب در سایت‌های منتشرشده** ⇒ `sites.py` (و `publisher._locations`)؛ خاموش‌کردن: `NM_INSIGHT_SITES=0`.
- **تلگرام از کدام مسیر برود** ⇒ پنل ← ابزارها ← «پراکسی و VPN» ← سرویسِ «تلگرام» (کدی لازم نیست).

## ارتباط با بقیه

از این اپ‌ها می‌خواند: `stores` (Store)، `billing` (Payment، BillingEvent، Plan)، `jobs` (Job)، `mobile` (دروازهٔ پیامک)، `growth_engine.compliance` (فهرستِ «تماس نگیر»)، `services.egress`. به آن‌ها چیزی نمی‌نویسد (جز یک ردیفِ `SmsMessage` در صفِ پیامک وقتی مالک یادآوریِ پیامکی را روشن و کمپین را تأیید کرده باشد).

## قراردادِ کد

- بالای هر فایل یک docstringِ فارسی می‌گوید فایل چه می‌کند؛ هر تابع/کلاس هم docstring دارد (ورودی، خروجی، اثرِ جانبی).
- هیچ تابعِ رویداد استثنا بالا نمی‌اندازد و هیچ‌کدام به دیتابیسِ nm_insight در مسیرِ درخواست دست نمی‌زند (فقط صفِ ردیس).
- این اپ مدلِ دیتابیس و مهاجرت ندارد؛ جدول‌ها مالِ `nm_insight` است (`python manage.py migrate nm_insight`).

## ۱٫۱٫۵: بازدیدِ اول، متنِ کوکی و پاک‌سازیِ شبح

- **بازدیدکنندهٔ شبح** (یک نشستِ خالی کنارِ بازدیدکنندهٔ واقعی) ریشه‌اش در بستهٔ `nm_insight` بود و در ۱٫۱٫۵ آنجا رفع شد (ردیاب شناسهٔ بازدیدِ اول را خودش می‌سازد). این پوشه فقط تنظیم می‌کند: همان `NM_INSIGHT` بدونِ کلیدِ تازه (کلیدِ اختیاریِ `FIRST_LOAD_CLAIM_TTL` پیش‌فرضِ ۶ ثانیه دارد).
- **ردیف‌های شبحِ قدیمی:** `manage.py nm_insight_dedupe_visitors --ghosts` (آزمایشی)، سپس `--ghosts --apply --backup <مسیر>`؛ راهنمای کامل در `docs/insight-fa.md` گامِ ۲ث.
- **متنِ «سیاست کوکی‌ها»** در `website/lib/legal.ts` باید همیشه با کوکی‌های واقعیِ بسته هم‌خوان بماند؛ آزمونِ `tests_legal.py` همین را می‌سنجد.

## ۱٫۱٫۶ و ۱٫۱٫۷: عدد == ردیف، عنوانِ فارسی، کلیدِ کشِ امن

- این ارتقا **هیچ تغییری در این پوشه** لازم نداشت: همهٔ اصلاح‌ها داخلِ بستهٔ `nm_insight` است و NM فقط wheel را عوض کرد (بدونِ مهاجرت؛ راهنمای استقرار در `docs/insight-fa.md` گامِ ۲ج).
- **عدد == ردیف:** هر عددِ لینک‌دار در داشبورد و صفحه‌های بخش (`data-n`) فهرستی با همان تعداد ردیف باز می‌کند؛ در فهرستِ بازدیدکننده‌ها ستونِ «نشست‌ها/رویدادها» ردیف‌های واقعی است و شمارندهٔ کلِ ذخیره‌شده کم‌رنگ کنارش می‌آید (رباتِ پرحجم فقط ۵۰ رویدادِ آخر را نگه می‌دارد).
- **وارسیِ فقط‌خواندنی:** `manage.py nm_insight_check_counts --details 3` (بدونِ ورود، نشست یا نوشتن؛ ناهمخوانی ⇒ کدِ خروجِ ۱).
- **کش:** کلیدِ آمارِ قانون‌های سرنخ با `nm_insight.util.safe_cache_key` ساخته می‌شود (بی‌نامِ فارسی) ⇒ ژورنالِ NM دیگر `CacheKeyWarning` نمی‌گیرد.

## ۱٫۲٫۰ / ۱٫۲٫۱: فیلترِ یکپارچه، نقشهٔ حرارتی با بخشِ صفحه، لایهٔ حرکتِ ماوس

- **تنها تغییرِ NM:** `backend/config/settings.py` ⇐ `NM_INSIGHT["BEACON_TYPES"]` حالا «move» هم دارد (شبکهٔ درشتِ حرکتِ ماوس، یک رویداد هنگامِ ترکِ صفحه)؛ انتظارِ `tests_wiring.py` (آزمونِ «حالتِ تولید») هم همین شد. رویدادهای پول/ثبت‌نام همچنان فقط از سرور.
- بقیه داخلِ بستهٔ `nm_insight` ۱٫۲٫۰ است: نوارِ فیلترِ یکپارچه در ۳۳ ورودی، نقشهٔ حرارتی با کاربر/دستگاه/عرض/بخشِ صفحه و لایه‌ها، مقایسه با دورهٔ قبل و `nm_insight.scoped` برای پنل‌های محدود (فهرستِ کامل و جدولِ «قبل ← بعد» ِ هر ورودی: `/opt/nm-insight/docs/FILTERS-fa.md`).
- استقرار: `docs/insight-fa.md` گامِ ۲د (wheel ِ ۱٫۲٫۱؛ مهاجرتِ `0010` فقط choices؛ `collectstatic`؛ ری‌استارت). برگشت: `migrate nm_insight 0009` و wheel ِ ۱٫۱٫۷.
- ۱٫۲٫۱ فقط شمارشِ «نمونه» ِ «سرعت و خطاها» را با فهرستش یکی کرد (لینک قاعدهٔ ربات را فقط وقتی صریح است می‌برد).

- ۱٫۲٫۳ (chgfield2): بی‌تغییرِ کدِ NM؛ فقط wheel + `collectstatic` + `nm-reload` (`docs/insight-fa.md` بندِ ۲ذ): شمارشِ فهرستِ کمپین با `f_camp` == ردیف‌ها، پرچم‌های خشمگین/بی‌اثرِ ردیاب ادغام می‌شوند.

- ۱٫۲٫۴ (chgpolish): بی‌تغییرِ کدِ NM؛ فقط wheel + `collectstatic` + `nm-reload` (`docs/insight-fa.md` بندِ ۲ر): اسکنرهای آسیب‌پذیری ربات‌اند و تاریخچه با `nm_insight_reclassify_scanners --apply` بازطبقه‌بندی شد؛ عنوان‌ها فارسی.

- ۱٫۲٫۵ (همراهِ NM ۴٫۶۱؛ `docs/insight-fa.md` بندِ ۲ز): سمتِ NM هم عوض شد: `ab_api.hold` (`GET /api/v1/insight/ab/hold/`) و خبر دادن به سایتِ عمومی با سیگنالِ `experiments.changed`، `sites.HOLD_TAG` برای سایت‌های منتشرشده، `adapters.display_name` (نامِ آدم در یادآوری) و `stop.py` (لغوِ یادآوری با یک دکمه).
