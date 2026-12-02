# پلن، اشتراک و پرداخت

> مسیر: `backend/apps/billing/` — این فایل را برای توسعه‌دهنده‌ای نوشته‌ایم که قرار است بدونِ Claude کد را بفهمد و عوض کند.

پلن‌ها (`Plan`)، اشتراک (`Subscription`)، مصرفِ سهمیه (`Usage` و `services.py`: رزرو/تأیید/آزادسازی)، «اعتبارِ مشروط به کیفیت» (`credits.py`)، پرداخت‌ها و حسابرسی (`payment_models.py`، `payment_services.py`، `payment_views.py`) و درگاه‌ها (`payments/`: زرین‌پال، کارت‌به‌کارت، آزمایشی).

## فایل‌ها

| فایل | کارش |
|---|---|
| `__init__.py` | اپِ «پلن، اشتراک و پرداخت»: پلن‌های فروش (Plan)، اشتراکِ هر فروشگاه (Subscription)، مصرفِ سهمیه (Usage)، پرداخت‌ها و رویدادهای حسابرسی (Payment، BillingEvent)، درگاه‌ها (payments/) و «اعتبارِ مشروط به کیفیت» (credits.py). |
| `admin.py` | ثبتِ مدل‌های اپِ `billing` در ادمینِ جنگو (ستون‌ها، فیلتر، جست‌وجو، اقدام‌ها): PlanAdmin، UsageInline، SubscriptionAdmin، UsageAdmin، PaymentAdmin، BillingEventAdmin. |
| `apps.py` | پیکربندیِ اپِ جنگوی `billing` (نام، نامِ فارسی، و راه‌اندازیِ اولیه در `ready`). |
| `credits.py` | «اعتبارِ مشروط به کیفیت»: فروشگاه برای خروجیِ قابل‌استفاده پول می‌دهد نه برای هر خروجی. |
| `guards.py` | نگهبانِ سهمیه پیش از هر ویوی تولیدی: `check(...)` و `check_feature(...)` یا `None` (ادامه بده) برمی‌گردانند یا پاسخِ آمادهٔ ۴۰۲ با دلیلِ دقیق. |
| `models.py` | مدل‌های دیتابیسِ اپِ `billing`: Plan، Subscription، Usage. |
| `payment_models.py` | مدل‌های پرداخت: `Payment` (هر «تلاشِ» پرداخت، حتی ناموفق، برای تحلیل) و `BillingEvent` (دفترِ حسابرسیِ رویدادهای مالی). |
| `payment_services.py` | تبدیلِ «پرداخت» به «اشتراکِ فعال» — قواعدِ تغییرناپذیر یک‌جا: فعال‌سازی فقط پس از تأییدِ سمتِ سرور، هر پرداخت حداکثر یک‌بار فعال می‌شود، همهٔ رویدادها در BillingEvent ثبت می‌شود. |
| `payment_views.py` | نقطه‌های API پرداخت: فهرستِ درگاه‌ها، شروعِ پرداخت، بازگشت از درگاه (callback؛ تنها نقطهٔ عمومی) و تاریخچهٔ پرداخت. |
| `serializers.py` | سریالایزرهای DRF اپِ `billing` (تبدیلِ مدل ⇄ JSON و اعتبارسنجیِ ورودی): PlanSerializer، SubscriptionSerializer، UsageSerializer. |
| `services.py` | دروازهٔ سهمیه: هر کارِ پرهزینه اول سهمیه را «رزرو» می‌کند (`reserve`)، پس از موفقیت «تأیید» (`commit`) و در شکست «آزاد» (`release`) تا رندرِ ناموفق از ماه کم نشود. |
| `signals.py` | سیگنالِ `start_trial`: با ساختِ هر فروشگاه، دورهٔ آزمایشیِ رایگان («دو هفته، بدونِ کارتِ بانکی») بلافاصله آغاز می‌شود. |
| `tests.py` | آزمون‌های «billing» — موضوع: عمومی (19 آزمون در 2 کلاس). |
| `tests_credits.py` | آزمون‌های «billing» — موضوع: credits (21 آزمون در 5 کلاس). |
| `tests_payments.py` | آزمون‌های «billing» — موضوع: payments (24 آزمون در 2 کلاس). |
| `tests_roles.py` | آزمون‌های «billing» — موضوع: roles (10 آزمون در 1 کلاس). |
| `urls.py` | مسیرهای `/api/v1/…` برای پلن‌ها، مصرفِ فروشگاه، اشتراک، تاریخچهٔ مصرف/پرداخت، شروعِ پرداخت و بازگشت از درگاه (callback). |
| `views.py` | API پلن و مصرف برای رسمِ نمودارهای پنل: فهرستِ پلن‌ها، مصرفِ فروشگاه، اشتراک، تاریخچهٔ مصرف و بازگشتِ اعتبارِ یک مصرفِ ناخوب (`UsageQualityView`). |
| `migrations/` | 4 فایلِ مهاجرتِ دیتابیس؛ با `makemigrations` ساخته می‌شوند و دستی ویرایش نمی‌شوند |
| `management/` | زیرپوشه — جزئیات در `management/README-fa.md` (اگر هست) یا فهرستِ `docs/FILES-fa.md` |
| `payments/` | زیرپوشه — جزئیات در `payments/README-fa.md` (اگر هست) یا فهرستِ `docs/FILES-fa.md` |

## اگر خواستید X را عوض کنید ⇒ این فایل‌ها

- **درگاهِ پرداختِ تازه** ⇒ `payments/` (یک `PaymentProvider`) و ثبتش در `payments/__init__.py`
- **قیمت و سهمیهٔ پلن** ⇒ `management/commands/seed_plans.py` یا ادمین
- **قاعدهٔ مهلتِ تأخیر** ⇒ `models.py` ⇒ `Subscription` و `UPMARKET_PAYMENT` در settings

## ارتباط با بقیه

دروازهٔ سهمیه (`guards.py`) پیش از هر تولیدِ محتوا در اپ‌های `content`، `ai` و `api_platform` صدا زده می‌شود.

## قراردادِ کد

- بالای هر فایل یک docstringِ فارسی می‌گوید فایل چه می‌کند؛ هر تابع/کلاس هم docstring دارد (ورودی، خروجی، اثرِ جانبی).
- مهاجرت‌ها (`migrations/`) فقط یک سرفایلِ کوتاه دارند.
- برای اطمینان از اینکه فقط کامنت عوض شده: `python tools/check_comments_only.py` (از ریشهٔ مخزن).
