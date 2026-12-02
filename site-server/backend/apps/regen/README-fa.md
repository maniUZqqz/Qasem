# اپِ بازسازیِ یک تکه از ویدیو (regen)

> راهنمای توسعه‌دهنده (فارسی). مسیر: `backend/apps/regen/`. این فایل را هر کسی که اپ را تغییر می‌دهد باید به‌روز نگه دارد؛ بخشِ «نقشهٔ فایل‌ها»، مدل‌ها، مسیرها و تسک‌ها از روی کد ساخته شده‌اند.

## این اپ چه می‌کند

یک تکه از وسطِ ویدیو را دوباره می‌سازد و به ویدیو برمی‌چسباند. مدل: یک **جلسه** برای هر ویدیو و یک **نسخه** برای هر بارِ ساخت (`models.py`).
گردش (`services.py`): منبع ⇒ جلسه ⇒ نسخه (آماده‌سازی ⇒ ساخت روی گرهٔ پردازش ⇒ چسباندن).
تسک‌های Celery (`tasks.py`) هیچ‌کدام منتظرِ گره نمی‌مانند؛ API در `views.py`.

## نقشهٔ فایل‌ها

- `admin.py` — ثبتِ مدل‌های اپِ «regen» در ادمینِ جنگو (/admin/): RegenSession، RegenVersion.
- `apps.py` — پیکربندیِ اپِ Django «regen»: نام، برچسب و (در صورتِ وجود) کارهای هنگامِ بالا آمدنِ اپ.
- `models.py` — بازسازیِ یک تکه از وسطِ ویدیو: یک «جلسه» برای هر ویدیو، یک «نسخه» برای هر بار ساختن.
- `services.py` — گردشِ کارِ بازسازیِ تکه: منبع ⇐ جلسه ⇐ نسخه (آماده‌سازی ⇐ ساخت روی گره ⇐ چسباندن ⇐ آماده).
- `tasks.py` — کارهای Celery ِ بازسازیِ تکه. هیچ‌کدام منتظرِ سرورِ پردازش نمی‌ماند (نخِ Celery گرو نمی‌رود): poll خودش را هر چند ثانیه دوباره در صف می‌گذارد تا کارِ گره تمام شود.
- `urls.py` — مسیرهای HTTP اپِ «regen» (پیشوند: /api/v1/): 10 مسیر؛ هر مسیر به یک نما در views.py وصل است.
- `views.py` — API ِ «بازسازیِ یک تکه» (پنل › فروشگاه › محتوا).

## مدل‌های دیتابیس

- `RegenSession` (`models.py`) — فیلدها: `store`، `created_by`، `title`، `source_kind`، `source_ref`، `original`، `state`، `error`، `info`، `filmstrip`، `current`
- `RegenVersion` (`models.py`) — فیلدها: `session`، `mode`، `audio`، `number`، `base`، `created_by`، `start_frame`، `end_frame`، `prompt`، `model_prompt`، `negative_prompt`، `engine` …

تغییرِ فیلد یا مدلِ تازه ⇒ در پوشهٔ `backend/`: `../venv/bin/python manage.py makemigrations regen` و سپس `migrate` (روی سرورِ زنده فقط از راهِ پروتکلِ استقرار؛ پیش از migrate از دیتابیس با sqlite3 backup نسخه بگیرید).

## مسیرهای API

- `/api/v1/stores/<int:store_id>/regen/` ⇒ `OverviewView` (GET) در `views.py`
- `/api/v1/stores/<int:store_id>/regen/sessions/` ⇒ `SessionListView` (POST) در `views.py`
- `/api/v1/stores/<int:store_id>/regen/sessions/<int:pk>/` ⇒ `SessionView` (GET، DELETE) در `views.py`
- `/api/v1/stores/<int:store_id>/regen/sessions/<int:pk>/frame/` ⇒ `FrameView` (GET) در `views.py`
- `/api/v1/stores/<int:store_id>/regen/sessions/<int:pk>/estimate/` ⇒ `EstimateView` (GET) در `views.py`
- `/api/v1/stores/<int:store_id>/regen/sessions/<int:pk>/audio/` ⇒ `AudioUploadView` (POST) در `views.py`
- `/api/v1/stores/<int:store_id>/regen/sessions/<int:pk>/waveform/` ⇒ `WaveformView` (GET) در `views.py`
- `/api/v1/stores/<int:store_id>/regen/sessions/<int:pk>/versions/` ⇒ `VersionCreateView` (POST) در `views.py`
- `/api/v1/stores/<int:store_id>/regen/versions/<int:pk>/` ⇒ `VersionView` (GET، POST) در `views.py`
- `/api/v1/stores/<int:store_id>/regen/versions/<int:pk>/<str:action>/` ⇒ `VersionView` (GET، POST) در `views.py`

## تسک‌های Celery

- `apps.regen.tasks.prepare_session_task` (`tasks.py`) — آماده‌سازیِ تسکِ نشست. ورودی: session_id: int.
- `apps.regen.tasks.start_version_task` (`tasks.py`) — شروعِ تسکِ نسخه. ورودی: version_id: int. اثر: صف‌کردنِ poll_version_task؛ مدل‌ها: RegenVersion؛
- `apps.regen.tasks.poll_version_task` (`tasks.py`) — پایشِ تسکِ نسخه. ورودی: version_id: int، n: int = 0. اثر: نوشتن در دیتابیس؛
- `apps.regen.tasks.stitch_version_task` (`tasks.py`) — دوختنِ تسکِ نسخه. ورودی: version_id: int.

زمان‌بندی‌ها در `backend/config/settings.py` ⇒ `CELERY_BEAT_SCHEDULE` اند.

## آزمون‌ها

4 فایلِ آزمون با حدودِ 28 آزمون. اجرا (روی سرور، سنگین است ⇒ زیرِ قفل): 

```
cd /var/www/NM/upmarket/backend
flock -w 3600 /root/nm-heavy.lock ../venv/bin/python -X utf8 manage.py test apps.regen --noinput
```

## اگر خواستید X را عوض کنید ⇐ این فایل‌ها

- مراحلِ گردش ⇒ `services.py`.
- زمان‌بندی/تسک‌ها ⇒ `tasks.py`.

## نکته‌های ایمنی

- هر فایلِ پایتون با یک docstring/کامنتِ سرفایل شروع می‌شود و هر کلاس/تابع توضیحِ خودش را دارد؛ پیش از تغییر همان‌ها را بخوانید و پس از تغییرِ رفتار، توضیح را هم درست کنید.
- بیشترِ فایل‌ها (نه همه) در سرِ خود یک «نقشهٔ فایل» دارند (اجزا و وابستگی‌ها؛ و «توسط» وقتی فایلِ دیگری آن را import می‌کند)؛ فایل‌هایی که اجزا/وابستگیِ خاصی ندارند (کوچک، مایگریشن، آزمونِ ساده) نقشه ندارند. با تغییرِ ساختار نقشه را به‌روز کنید.
- ابزارِ اثباتِ «فقط کامنت عوض شده»: `tools/check_comments_only.py`.
