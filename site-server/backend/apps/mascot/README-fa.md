# اپِ ماسکوتِ برند (mascot)

> راهنمای توسعه‌دهنده (فارسی). مسیر: `backend/apps/mascot/`. این فایل را هر کسی که اپ را تغییر می‌دهد باید به‌روز نگه دارد؛ بخشِ «نقشهٔ فایل‌ها»، مدل‌ها، مسیرها و تسک‌ها از روی کد ساخته شده‌اند.

## این اپ چه می‌کند

یک **شخصیتِ کارتونیِ ثابت (آدمک‌چوبی) که با کد کشیده می‌شود** (فقط Pillow؛ بدونِ GPU و هوش مصنوعی) و در پست/استوری، استیکر و برگهٔ مدل به کار می‌رود.
- موتور (`engine/`): قطعه‌ها (`parts.py`)، اسکلت (`rig.py`)، ژست‌ها (`poses.py`)، کشیدنِ یک ژست (`stage.py`)، پس‌زمینه‌ها (`scenes.py`)، ساختِ تصویر (`compose.py`)، متن (`text.py`)، نگهبانِ ادعا در متن (`copy_guard.py`) و بررسیِ ثباتِ رنگِ امضا (`qa.py`).
- منطق: ساخت/ویرایش، قفل، رندرِ کَش‌دار (`services.py`)؛ مدل‌ها `Mascot` و `MascotRender`؛ API زیرِ `stores/<id>/mascot/` (`views.py`).
- خودآزمونِ قطعی بی دیتابیس: `selftest.py` / فرمانِ `mascot_selftest`؛ نمونه: `mascot_demo`.

## نقشهٔ فایل‌ها

- `admin.py` — ثبتِ مدل‌های اپِ «mascot» در ادمینِ جنگو (/admin/): Mascot، MascotRender.
- `apps.py` — پیکربندیِ اپِ Django «mascot»: نام، برچسب و (در صورتِ وجود) کارهای هنگامِ بالا آمدنِ اپ.
- `models.py` — ماسکوتِ برند (پنل › فروشگاه › محتوا): یک شخصیتِ کارتونیِ ثابت که با کد کشیده می‌شود؛ در همهٔ پست‌ها، استوری‌ها و تامنیل‌ها دقیقاً یکی است.
- `selftest.py` — خودآزمونِ قطعیِ ماسکوت (فقط پردازنده؛ بدونِ دیتابیس، بدونِ سرورِ پردازش، بدونِ هوش مصنوعی).
- `services.py` — منطقِ ماسکوت: ساخت و ویرایشِ شخصیت، قفل، رندرِ کَش‌دار (پست/استوری، استیکر، برگهٔ مدل)، ثبت در کتابخانهٔ ادیتورِ عکس، بررسیِ ثبات.
- `urls.py` — مسیرهای HTTP اپِ «mascot» (پیشوند: /api/v1/): 12 مسیر؛ هر مسیر به یک نما در views.py وصل است.
- `views.py` — ماسکوت — API پنل (همه زیرِ ``stores/<id>/mascot/``).

**پوشهٔ `engine/`**

- `brand.py` — ماسکوتِ فروشگاه: نقش‌های آماده (مربی، فروشنده، آشپز، پیک، مشاور) و ساختنِ spec از رنگ‌های برند.
- `compose.py` — ساختِ تصویر از ماسکوت: پست و استوری با پس‌زمینه، حبابِ گفتار، کپشن، استیکرِ شفاف، برگهٔ مدل و برگهٔ نمونه.
- `copy_guard.py` — متنِ حباب و کپشنِ ماسکوت: نگهبانِ ادعا + جمله‌های پیشنهادیِ بی‌ادعا.
- `parts.py` — قطعه‌های آدمک‌چوبی (فقط Pillow): بدن، سر، دست و پا، چهره، کلاه، شال، وسیله‌ها، شستِ «👍» و نشانِ لوگو روی سینه.
- `poses.py` — ژست‌های ماسکوت (قابِ ثابت) و برچسب‌های بازاریابیِ هر ژست.
- `qa.py` — بررسیِ ثباتِ ماسکوت («کلیدِ رنگ»): آیا هر رنگِ امضای شخصیت در تصویر دیده می‌شود؟
- `rig.py` — اسکلتِ شخصیت (قطعه‌های لایه‌ای با لولا، سلسله‌مراتبِ پدر و فرزند و ترتیبِ عمق) و ریاضیاتِ تبدیل — فقط برای «یک قابِ ثابت».
- `scenes.py` — پس‌زمینه‌های ماسکوت: ۴ صحنهٔ بازاریابی (پیشخوانِ فروشگاه، سالنِ باشگاه، میزِ آشپزخانه، رنگِ برند) + ۱۳ صحنهٔ آمادهٔ InstAI. فقط Pillow؛
- `spec.py` — هویتِ ماسکوت (شخصیتِ ثابتِ برند) به‌صورتِ داده.
- `stage.py` — کشیدنِ یک شخصیت در یک ژست روی بومِ شفاف (یک قابِ ثابت).
- `text.py` — متنِ فارسی روی تصویرِ ماسکوت (حباب، کپشن، برگهٔ مدل) با موتورِ تایپوگرافیِ تامنیل‌ساز.

**پوشهٔ `management/commands/`**

- `mascot_demo.py` — «ماسکوت» را با رنگ‌ها و لوگوی واقعیِ یک فروشگاه امتحان می‌کند (فقط می‌خواند؛ هیچ ردیفی در دیتابیس و هیچ عکسی در کتابخانه نمی‌سازد).
- `mascot_selftest.py` — خودآزمونِ قطعیِ ماسکوت (فقط پردازنده): همهٔ ژست‌ها × ۴ اندازه؛ کدِ خروج ۱ اگر چیزی رد شد.

## مدل‌های دیتابیس

- `Mascot` (`models.py`) — فیلدها: `store`، `created_by`، `name`، `role`، `spec`، `brand_colours`، `version`، `locked`، `locked_at`، `last_check`
- `MascotRender` (`models.py`) — فیلدها: `mascot`، `store`، `created_by`، `kind`، `key`، `spec_hash`، `version`، `locked`، `params`، `qa`، `width`، `height` …

تغییرِ فیلد یا مدلِ تازه ⇒ در پوشهٔ `backend/`: `../venv/bin/python manage.py makemigrations mascot` و سپس `migrate` (روی سرورِ زنده فقط از راهِ پروتکلِ استقرار؛ پیش از migrate از دیتابیس با sqlite3 backup نسخه بگیرید).

## مسیرهای API

- `/api/v1/stores/<int:store_id>/mascot/` ⇒ `OverviewView` (GET، POST) در `views.py`
- `/api/v1/stores/<int:store_id>/mascot/<int:pk>/` ⇒ `MascotView` (GET، PATCH، DELETE) در `views.py`
- `/api/v1/stores/<int:store_id>/mascot/<int:pk>/lock/` ⇒ `LockView` (POST) در `views.py`
- `/api/v1/stores/<int:store_id>/mascot/<int:pk>/unlock/` ⇒ `UnlockView` (POST) در `views.py`
- `/api/v1/stores/<int:store_id>/mascot/<int:pk>/preview/` ⇒ `PreviewView` (POST) در `views.py`
- `/api/v1/stores/<int:store_id>/mascot/<int:pk>/render/` ⇒ `RenderView` (POST) در `views.py`
- `/api/v1/stores/<int:store_id>/mascot/<int:pk>/sticker/` ⇒ `StickerView` (POST) در `views.py`
- `/api/v1/stores/<int:store_id>/mascot/<int:pk>/sheet/` ⇒ `SheetView` (POST) در `views.py`
- `/api/v1/stores/<int:store_id>/mascot/<int:pk>/check/` ⇒ `CheckView` (POST) در `views.py`
- `/api/v1/stores/<int:store_id>/mascot/<int:pk>/shots/` ⇒ `ShotListView` (GET) در `views.py`
- `/api/v1/stores/<int:store_id>/mascot/<int:pk>/shots/<int:rid>/` ⇒ `ShotView` (GET، DELETE) در `views.py`
- `/api/v1/stores/<int:store_id>/mascot/<int:pk>/shots/<int:rid>/download/` ⇒ `ShotDownloadView` (GET) در `views.py`

## فرمان‌های مدیریتی

- `python manage.py mascot_demo` — «ماسکوت» را با رنگ‌ها و لوگوی واقعیِ یک فروشگاه امتحان می‌کند (فقط می‌خواند؛ هیچ ردیفی در دیتابیس و هیچ عکسی در کتابخانه نمی‌سازد).
- `python manage.py mascot_selftest` — خودآزمونِ قطعیِ ماسکوت (فقط پردازنده): همهٔ ژست‌ها × ۴ اندازه؛ کدِ خروج ۱ اگر چیزی رد شد.

## آزمون‌ها

3 فایلِ آزمون با حدودِ 70 آزمون. اجرا (روی سرور، سنگین است ⇒ زیرِ قفل): 

```
cd /var/www/NM/upmarket/backend
flock -w 3600 /root/nm-heavy.lock ../venv/bin/python -X utf8 manage.py test apps.mascot --noinput
```

## اگر خواستید X را عوض کنید ⇐ این فایل‌ها

- ژستِ تازه ⇒ `engine/poses.py` (+ قطعه‌ها در `engine/parts.py`).
- ژستِ «طبیعی» از کتابخانهٔ حرکت ⇒ نیازی به ژستِ دستی نیست: هر نامِ `lib:<حرکت>@<ثانیه>` معتبر است (`poses.valid`، `stage.pose_of/pose_tuples`)؛ فهرستِ پیشنهادی در انتخابگرِ ژست از `services._add_natural_poses` ⇐ `apps.motionlib.puppet.natural_options` می‌آید (دستهٔ «حرکتِ طبیعی»؛ کتابخانهٔ خالی ⇒ همان ۲۹ ژستِ دستی) و برچسبِ فارسیِ آن از `poses.label_fa` ⇐ `puppet.label_for_ref`.
- نقشِ آماده (مربی، فروشنده، ...) ⇒ `engine/brand.py`.
- پس‌زمینهٔ تازه ⇒ `engine/scenes.py`.

## نکته‌های ایمنی

- هر فایلِ پایتون با یک docstring/کامنتِ سرفایل شروع می‌شود و هر کلاس/تابع توضیحِ خودش را دارد؛ پیش از تغییر همان‌ها را بخوانید و پس از تغییرِ رفتار، توضیح را هم درست کنید.
- بیشترِ فایل‌ها (نه همه) در سرِ خود یک «نقشهٔ فایل» دارند (اجزا و وابستگی‌ها؛ و «توسط» وقتی فایلِ دیگری آن را import می‌کند)؛ فایل‌هایی که اجزا/وابستگیِ خاصی ندارند (کوچک، مایگریشن، آزمونِ ساده) نقشه ندارند. با تغییرِ ساختار نقشه را به‌روز کنید.
- ابزارِ اثباتِ «فقط کامنت عوض شده»: `tools/check_comments_only.py`.
