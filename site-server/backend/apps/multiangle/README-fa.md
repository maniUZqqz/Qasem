# اپِ چندزاویه (multiangle)

> راهنمای توسعه‌دهنده (فارسی). مسیر: `backend/apps/multiangle/`. این فایل را هر کسی که اپ را تغییر می‌دهد باید به‌روز نگه دارد؛ بخشِ «نقشهٔ فایل‌ها»، مدل‌ها، مسیرها و تسک‌ها از روی کد ساخته شده‌اند.

## این اپ چه می‌کند

از یک عکس یا فیلم **چند زاویهٔ مجازی** یا **حرکتِ دوربینِ ۲٫۵بعدی** می‌سازد (کارِ سنگین روی گرهٔ پردازش). هر بار ساختن یک «اجرا» (`MultiAngleRun`) است.
- منطقِ سایت (`services.py`): انتخاب‌ها، ثبتِ کار روی گره، همگام‌سازیِ نتیجه، و متنِ فارسیِ وضعیت/انتظار (`waiting_text`) برای وقتی که گره نرم‌افزارِ قدیمی دارد و خودش به‌روز می‌شود.
- تسکِ دوره‌ایِ هر دو دقیقه (`tasks.py`): هر گرهِ چندزاویه‌دارِ روشن آماده (نصب) و آزمایش می‌شود.
- API در `views.py` (پنل › فروشگاه › محتوا).

## نقشهٔ فایل‌ها

- `admin.py` — ثبتِ مدل‌های اپِ «multiangle» در ادمینِ جنگو (/admin/): MultiAngleRun.
- `apps.py` — پیکربندیِ اپِ Django «multiangle»: نام، برچسب و (در صورتِ وجود) کارهای هنگامِ بالا آمدنِ اپ.
- `models.py` — «چندزاویه»: هر بار ساختن یک «اجرا» (MultiAngleRun) است — یا چند زاویهٔ مجازی از یک فیلم، یا یک حرکتِ دوربینِ ۲٫۵بعدی، یا آزمونِ خودکارِ سرورِ پردازش.
- `services.py` — «چندزاویه» — منطقِ سایت: انتخاب‌ها، ثبتِ کار روی سرورِ پردازش، همگام‌سازیِ وضعیت، آوردنِ نتیجه به رسانهٔ فروشگاه، ساختِ پروژهٔ ادیتور و آماده‌سازیِ خودکارِ سرورِ پردازش.
- `tasks.py` — کارِ دوره‌ای (beat هر دو دقیقه): هر سرورِ پردازشِ روشنِ چندزاویه‌دار را آماده می‌کند (نصبِ خودکارِ محیط و مدل‌ها) و آزمونِ خودکارش را می‌زند — بی‌آن‌که کسی چیزی را بزند.
- `urls.py` — مسیرهای HTTP اپِ «multiangle» (پیشوند: /api/v1/): 8 مسیر؛ هر مسیر به یک نما در views.py وصل است.
- `views.py` — API ِ «چندزاویه» (پنل › فروشگاه › محتوا).

## مدل‌های دیتابیس

- `MultiAngleRun` (`models.py`) — فیلدها: `store`، `created_by`، `mode`، `state`، `title`، `source_ref`، `params`، `job_uid`، `progress`، `message`، `error`، `plan` …

تغییرِ فیلد یا مدلِ تازه ⇒ در پوشهٔ `backend/`: `../venv/bin/python manage.py makemigrations multiangle` و سپس `migrate` (روی سرورِ زنده فقط از راهِ پروتکلِ استقرار؛ پیش از migrate از دیتابیس با sqlite3 backup نسخه بگیرید).

## مسیرهای API

- `/api/v1/stores/<int:store_id>/multiangle/` ⇒ `OverviewView` (GET) در `views.py`
- `/api/v1/stores/<int:store_id>/multiangle/status/` ⇒ `StatusView` (GET) در `views.py`
- `/api/v1/stores/<int:store_id>/multiangle/prepare/` ⇒ `PrepareView` (POST) در `views.py`
- `/api/v1/stores/<int:store_id>/multiangle/runs/` ⇒ `RunListView` (POST) در `views.py`
- `/api/v1/stores/<int:store_id>/multiangle/runs/<int:pk>/` ⇒ `RunView` (GET، DELETE) در `views.py`
- `/api/v1/stores/<int:store_id>/multiangle/runs/<int:pk>/<str:action>/` ⇒ `RunActionView` (POST) در `views.py`
- `/api/v1/stores/<int:store_id>/multiangle/real/` ⇒ `RealCamerasView` (POST) در `views.py`
- `/api/v1/stores/<int:store_id>/multiangle/selftest/` ⇒ `SelfTestView` (POST) در `views.py`

## تسک‌های Celery

- `apps.multiangle.tasks.autocheck` (`tasks.py`) — زمان‌بندی (beat): `120.0` — بررسیِ خودکار.

زمان‌بندی‌ها در `backend/config/settings.py` ⇒ `CELERY_BEAT_SCHEDULE` اند.

## آزمون‌ها

1 فایلِ آزمون با حدودِ 55 آزمون. اجرا (روی سرور، سنگین است ⇒ زیرِ قفل): 

```
cd /var/www/NM/upmarket/backend
flock -w 3600 /root/nm-heavy.lock ../venv/bin/python -X utf8 manage.py test apps.multiangle --noinput
```

## اگر خواستید X را عوض کنید ⇐ این فایل‌ها

- گزینه‌ها/پیش‌تنظیم‌ها ⇒ `services.py`.
- متنِ انتظار/وضعیت ⇒ `services.waiting_text` (و `compute/queue.py`).

## نکته‌های ایمنی

- هر فایلِ پایتون با یک docstring/کامنتِ سرفایل شروع می‌شود و هر کلاس/تابع توضیحِ خودش را دارد؛ پیش از تغییر همان‌ها را بخوانید و پس از تغییرِ رفتار، توضیح را هم درست کنید.
- بیشترِ فایل‌ها (نه همه) در سرِ خود یک «نقشهٔ فایل» دارند (اجزا و وابستگی‌ها؛ و «توسط» وقتی فایلِ دیگری آن را import می‌کند)؛ فایل‌هایی که اجزا/وابستگیِ خاصی ندارند (کوچک، مایگریشن، آزمونِ ساده) نقشه ندارند. با تغییرِ ساختار نقشه را به‌روز کنید.
- ابزارِ اثباتِ «فقط کامنت عوض شده»: `tools/check_comments_only.py`.
