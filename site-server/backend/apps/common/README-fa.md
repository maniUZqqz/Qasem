# ابزارهای مشترک

> مسیر: `backend/apps/common/` — این فایل را برای توسعه‌دهنده‌ای نوشته‌ایم که قرار است بدونِ Claude کد را بفهمد و عوض کند.

مدلِ پایهٔ زمان‌دار (`models.py`)، ارقام و پولِ فارسی (`numbers.py`، `fatext.py`)، خطای فارسیِ API (`api_errors.py`)، رندرِ JSON (`renderers.py`)، نسخهٔ نرم‌افزار (`versioning.py`، `version_views.py`) و `unique_slug`/`with_tag` (`utils.py`).

## فایل‌ها

| فایل | کارش |
|---|---|
| `__init__.py` | اپِ «common»: ابزارهای مشترکِ همهٔ اپ‌ها — مدلِ پایهٔ زمان‌دار، تبدیلِ ارقام/پول فارسی، متنِ فارسی (fatext)، خطای فارسیِ API، رندرِ JSON، نسخهٔ نرم‌افزار و ساختِ slug. |
| `api_errors.py` | خطاهای API به فارسی: `exception_handler` (در REST_FRAMEWORK["EXCEPTION_HANDLER"] ثبت شده) متنِ انگلیسیِ ۴۰۴ را فارسی می‌کند؛ `api_not_found` پاسخِ ۴۰۴ِ JSON برای هر نشانیِ ناشناختهٔ `api/…` است (آخرین مسیرِ config/urls.py).؛ تورِ ایمنیِ سراسری: عددِ صحیحِ بیش‌ازحد بزرگ در ورودی (`OverflowError` ِ SQL) ⇒ ۴۰۰ فارسیِ `number_too_big`، نه ۵۰۰. |
| `fatext.py` | ابزارهای متنِ فارسی: `en_digits`/`fa_digits` (تبدیلِ ارقام)، `fa_datetime` (تاریخ شمسی)، `normalize` (یکدست‌سازیِ نویسه‌ها)، `contains_phrase` (جست‌وجوی عبارت، با گزینهٔ نادیده‌گرفتنِ نفی). |
| `models.py` | مدلِ پایهٔ مشترکِ اپ‌ها: `TimeStampedModel` (فیلدهای `created_at` و `updated_at`). |
| `numbers.py` | تبدیلِ عددهای فارسی/عربی به عددِ قابل‌خواندن برای کد (`normalize_number_text`، `parse_decimal`) و نمایشِ عدد/پول به فارسی (`fa_digits`، `fa_money`). |
| `renderers.py` | رندرِ JSON که هرگز بدنهٔ خالی نمی‌دهد: `NullableJSONRenderer` مقدارِ `None` را به `null` تبدیل می‌کند (در REST_FRAMEWORK["DEFAULT_RENDERER_CLASSES"] ثبت شده). |
| `resume_range.py` | ادامهٔ دانلود از وسط پشتِ nginx ِ کَش‌دار (`ResumeRangeMiddleware`، سرآیندِ `X-Resume-Range`)؛ همتای یک‌به‌یکِ `instai/core/resume_range.py`. |
| `tests_api_errors.py` | آزمون‌های «common» — موضوع: api errors (۶ آزمون در ۳ کلاس)؛ کلاسِ `IntOverflowTests`: عددِ صحیحِ بزرگ در `/jobs/?store=` و `store_id` ِ site-import ⇒ ۴۰۰/۴۰۴ نه ۵۰۰ (سرریز). |
| `tests_autopush_mirror.py` | آزمونِ «ساخت‌های سایت و پنل در آینهٔ عمومی نمی‌مانند»: `git-autopush.sh` را روی ریشه/آینه/راه‌دورِ ساختگی اجرا می‌کند (زبالهٔ `.next.prev-*`، `.next.failed-*`، `dist.*` از آینه می‌رود و به راه‌دور نمی‌رود، کدِ واقعی می‌ماند، اجرای دوم بی‌تغییر است) و می‌بیند مسیرِ `/favicon.ico` پویا (force-dynamic) است (۵ آزمون در ۲ کلاس). |
| `tests_fatext.py` | آزمون‌های «common» — موضوع: fatext (10 آزمون در 3 کلاس). |
| `tests_ops.py` | آزمونِ «عملیاتِ سرور» (ممیزیِ ۱۴۰۵/۰۸/۲۳، دستهٔ nm_ops): پوشهٔ موقتِ آزمون‌ها، اسکریپت‌های deploy/nm/ops، لاگ، و ۴۰۴ ِ JSON. |
| `tests_stamp_commit.py` | آزمونِ `bump-version.sh --stamp-commit` و رفتارِ `git-autopush.sh`: هشِ HEAD بعد از push در commit ِ build.json ِ سرور می‌نشیند و نسخهٔ آینه commit ِ خالی دارد. |
| `tests_versioning.py` | آزمونِ نسخه: خواندنِ فایل‌ها، تحمل‌پذیریِ تجزیه‌گر، دو اندپوینتِ عمومی و bump-version.sh. |
| `utils.py` | ابزارهای کوچکِ مشترک: `unique_slug` (slugِ یکتا با پشتیبانی از فارسی) و `with_tag` (فیلترِ رکوردهایی که فهرستِ JSONِ `tags`شان فلان برچسب را دارد، سازگار با SQLite و PostgreSQL). |
| `version_urls.py` | مسیرهای نسخه — در config/urls.py زیرِ `api/v1/` سوار می‌شوند. |
| `version_views.py` | دو ویوی عمومیِ سبک: `VersionView` (نسخهٔ ساخت) و `ChangelogView` («چه چیزی تازه است»). |
| `versioning.py` | خواندنِ نسخهٔ نرم‌افزار از فایل‌های `VERSION`، `build.json` و `CHANGELOG-fa.md` در ریشهٔ پروژه (با کشِ بر پایهٔ تغییرِ فایل). |

## اگر خواستید X را عوض کنید ⇒ این فایل‌ها

- **نسخه یا «چه چیزی تازه است»** ⇒ `versioning.py` و فایلِ `VERSION`/`CHANGELOG-fa.md`
- **پیامِ ۴۰۴ فارسی** ⇒ `api_errors.py`

## ارتباط با بقیه

تقریباً همهٔ اپ‌ها از `TimeStampedModel` و `utils` استفاده می‌کنند.

## جهتِ کد و عدد (`bidi.py`، ۱۲/۰۷)

`bidi.isolate_ltr(text)` هر قطعهٔ لاتین/عددی (`3552000-83532-0001`، `75 mm`، `wa.me/…`) را داخلِ متنِ فارسی با LRI…PDI چپ‌به‌راست و جدا می‌کند (حالتِ `"lrm"` برای PowerPoint)؛ بی‌اثرِ تکرارپذیر؛ متنِ بی‌حرفِ راست‌به‌چپ یا دارای جداسازِ دستی بی‌تغییر می‌ماند. فقط از نقطه‌های شکل‌دهیِ متن صدا زده می‌شود، نه از داده.

(۱۲/۱۳) قطعه رقمِ فارسی (۰-۹) و عربی (٠-٩) را هم می‌شناسد: تلفنِ «۰۹۱۹ ۹۱۲ ۲۵۱۷»، کسرِ «۱ ۱/۲»، «۶٫۳ bar»، «۲۰ × ۳۰»، «+98 912 …» و کدِ رقمِ فارسی هر کدام یک قطعه‌اند. دو استثنای عمدی: عددِ تکِ فارسیِ بی‌جداکننده (رندرش یکی است) و بازهٔ دوبخشیِ کوتاه («۱۰-۲۰»؛ خوانندهٔ فارسی از راست می‌خواند). ابزارهای تازه: `content_dir(text)` (جهتِ صریحِ خانهٔ جدول: حرفِ فارسی ⇒ rtl، فقط کد/عدد ⇒ ltr)، `has_rtl_letter`، `ltr_runs` و `split_words` (واژه‌های خطِ راست‌به‌چپ بی‌شکستنِ قطعهٔ چندواژه‌ای). آزمون‌ها: `tests_bidi.py` (قاعده‌ها + رندرِ واقعیِ Pillow/raqm + پوسترِ فروشگاه، تامبنیل و لایهٔ متنِ PDF).

## قراردادِ کد

- بالای هر فایل یک docstringِ فارسی می‌گوید فایل چه می‌کند؛ هر تابع/کلاس هم docstring دارد (ورودی، خروجی، اثرِ جانبی).
- مهاجرت‌ها (`migrations/`) فقط یک سرفایلِ کوتاه دارند.
- برای اطمینان از اینکه فقط کامنت عوض شده: `python tools/check_comments_only.py` (از ریشهٔ مخزن).
