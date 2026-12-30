# اپِ فیلم‌برداریِ هدایت‌شده (shoot)

> راهنمای توسعه‌دهنده (فارسی). مسیر: `backend/apps/shoot/`. این فایل را هر کسی که اپ را تغییر می‌دهد باید به‌روز نگه دارد؛ بخشِ «نقشهٔ فایل‌ها»، مدل‌ها، مسیرها و تسک‌ها از روی کد ساخته شده‌اند.

## این اپ چه می‌کند

کاربر (فروشنده) با گوشی طبقِ **برنامهٔ برداشت‌ها** عکس/فیلم می‌گیرد و سایت خودکار تدوین می‌کند.
- برنامه: تحلیلِ محصول ⇒ برنامهٔ عکاسی/فیلم‌برداری (`plan.py`)؛ صدای راهنما و گوینده (`voice.py`).
- جلسه و برداشت با آپلودِ تکه‌تکه و قابلِ ادامه (`services.py`، `media.py`)؛ وارسیِ هر برداشت همان لحظه (تاری، نور، محصول در کادر — `checks.py`).
- خروجی: تدوینِ خودکارِ ویدیوی ۹:۱۶ یا ۱:۱ (`render.py`)، پوستر/کارتِ پایانی (`poster.py`).
- همهٔ تسک‌ها روی سرورِ سایت (`tasks.py`)؛ API در `views.py` (پنل › محتوا و «عکس‌برداری با دوربین»).

## نقشهٔ فایل‌ها

- `admin.py` — ثبتِ مدل‌های اپِ «shoot» در ادمینِ جنگو (/admin/): ShootSession، ShootTake، ShootOutput.
- `apps.py` — پیکربندیِ اپِ Django «shoot»: نام، برچسب و (در صورتِ وجود) کارهای هنگامِ بالا آمدنِ اپ.
- `checks.py` — وارسیِ هر برداشت، همان لحظه: تاری، نور، «محصول دیده می‌شود و وسطِ کادر است؟».
- `cut.py` — برداشت‌ها ⇐ یک پروژهٔ ادیتور با همان موتورِ «آگهی از فیلمِ واقعی» (`services/editing/director/adcut.py`): برشِ روی ضرب، لرزش‌گیر، رنگِ درست، گوینده یا صدای خودِ فروشنده. اگر نشد، `render.py` با روشِ ساده می‌سازد.
- `media.py` — فایل‌ها و ffmpeg ِ «فیلم‌برداریِ هدایت‌شده».
- `models.py` — فیلم‌برداری و عکاسیِ هدایت‌شده (پنل › محتوا، و دکمهٔ «عکس‌برداری با دوربین» در تعریفِ محصول).
- `plan.py` — تحلیلِ محصول ⇐ برنامهٔ عکاسی و فیلم‌برداری (shot plan).
- `poster.py` — پوسترِ تبلیغاتی (و کارتِ پایانیِ ویدیو) با Pillow روی سرورِ سایت.
- `render.py` — تدوینِ خودکار: برداشت‌ها ⇐ ویدیوی تبلیغاتیِ ۹:۱۶ (یا ۱:۱). همه روی سرورِ سایت با ffmpeg (nice).
- `services.py` — جلسه، برداشت (با آپلودِ تکه‌تکه و قابلِ ادامه) و خروجی‌ها.
- `tasks.py` — کارهای Celery ِ فیلم‌برداریِ هدایت‌شده (صفِ پیش‌فرضِ celery؛ همه روی سرورِ سایت به جز حذفِ پس‌زمینه).
- `urls.py` — مسیرهای HTTP اپِ «shoot» (پیشوند: /api/v1/): 9 مسیر؛ هر مسیر به یک نما در views.py وصل است.
- `views.py` — API ِ «فیلم‌برداریِ هدایت‌شده» (پنل › محتوا) و «عکس‌برداری با دوربین» (تعریفِ محصول).
- `voice.py` — صدای راهنمای فیلم‌برداری و گویندهٔ تبلیغ، با همان موتورِ گفتارِ سایت (services.audio.tts: Edge/Piper/…).

## مدل‌های دیتابیس

- `ShootSession` (`models.py`) — فیلدها: `store`، `product`، `created_by`، `purpose`، `state`، `plan`، `plan_source`، `message`، `error`، `voice`
- `ShootTake` (`models.py`) — فیلدها: `session`، `shot`، `kind`، `file`، `thumb`، `preview`، `mime`، `size`، `width`، `height`، `duration`، `mode` …
- `ShootOutput` (`models.py`) — فیلدها: `session`، `kind`، `aspect`، `version`، `template`، `options`، `state`، `progress`، `message`، `error`، `file`، `thumb` …

تغییرِ فیلد یا مدلِ تازه ⇒ در پوشهٔ `backend/`: `../venv/bin/python manage.py makemigrations shoot` و سپس `migrate` (روی سرورِ زنده فقط از راهِ پروتکلِ استقرار؛ پیش از migrate از دیتابیس با sqlite3 backup نسخه بگیرید).

## مسیرهای API

- `/api/v1/stores/<int:store_id>/shoot/` ⇒ `OverviewView` (GET) در `views.py`
- `/api/v1/stores/<int:store_id>/shoot/sessions/` ⇒ `SessionListView` (POST) در `views.py`
- `/api/v1/stores/<int:store_id>/shoot/sessions/<int:pk>/` ⇒ `SessionView` (GET، PATCH، DELETE) در `views.py`
- `/api/v1/stores/<int:store_id>/shoot/sessions/<int:pk>/upload/` ⇒ `UploadView` (GET، POST) در `views.py`
- `/api/v1/stores/<int:store_id>/shoot/sessions/<int:pk>/takes/<int:tid>/` ⇒ `TakeView` (PATCH، DELETE) در `views.py`
- `/api/v1/stores/<int:store_id>/shoot/sessions/<int:pk>/outputs/` ⇒ `OutputListView` (POST) در `views.py`
- `/api/v1/stores/<int:store_id>/shoot/sessions/<int:pk>/outputs/<int:oid>/` ⇒ `OutputView` (DELETE، POST) در `views.py`
- `/api/v1/stores/<int:store_id>/shoot/sessions/<int:pk>/outputs/<int:oid>/<str:action>/` ⇒ `OutputView` (DELETE، POST) در `views.py`
- `/api/v1/stores/<int:store_id>/shoot/sessions/<int:pk>/<str:action>/` ⇒ `SessionActionView` (POST) در `views.py`

## تسک‌های Celery

- `apps.shoot.tasks.analyze_task` (`tasks.py`) — تحلیلِ تسک. ورودی: session_id: int. مدل‌ها: ShootSession؛ فراخوانی‌ها: shared_task، services.run_analysis.
- `apps.shoot.tasks.voice_task` (`tasks.py`) — تسکِ صدا. ورودی: session_id: int. اثر: نوشتن در دیتابیس؛ مدل‌ها: ShootSession؛
- `apps.shoot.tasks.render_video_task` (`tasks.py`) — رندرِ تسکِ ویدیو. ورودی: output_id: int، user_id = None. کار: _run_output (output_id, user_id, ShootOutput.Kind.VIDEO)
- `apps.shoot.tasks.render_poster_task` (`tasks.py`) — رندرِ تسکِ پوستر. ورودی: output_id: int، user_id = None. کار: _run_output (output_id, user_id, ShootOutput.Kind.POSTER)

زمان‌بندی‌ها در `backend/config/settings.py` ⇒ `CELERY_BEAT_SCHEDULE` اند.

## آزمون‌ها

1 فایلِ آزمون با حدودِ 30 آزمون. اجرا (روی سرور، سنگین است ⇒ زیرِ قفل): 

```
cd /var/www/NM/upmarket/backend
flock -w 3600 /root/nm-heavy.lock ../venv/bin/python -X utf8 manage.py test apps.shoot --noinput
```

## اگر خواستید X را عوض کنید ⇐ این فایل‌ها

- قاعدهٔ وارسیِ برداشت ⇒ `checks.py`.
- برنامهٔ برداشت‌ها ⇒ `plan.py`.
- چیدمانِ تدوین/پوستر ⇒ `render.py` / `poster.py`.
- قیمتِ محصولِ «استعلام قیمت» در فهرستِ محصول، `session_dict` و پرامپتِ برنامه ⇒ `views.OverviewView`، `services.session_dict`، `plan._price_prompt_text` (`null`/«استعلام قیمت»، نه «0.00»؛ قاعده در `apps/products/pricing.py`).

## نکته‌های ایمنی

- هر فایلِ پایتون با یک docstring/کامنتِ سرفایل شروع می‌شود و هر کلاس/تابع توضیحِ خودش را دارد؛ پیش از تغییر همان‌ها را بخوانید و پس از تغییرِ رفتار، توضیح را هم درست کنید.
- بیشترِ فایل‌ها (نه همه) در سرِ خود یک «نقشهٔ فایل» دارند (اجزا و وابستگی‌ها؛ و «توسط» وقتی فایلِ دیگری آن را import می‌کند)؛ فایل‌هایی که اجزا/وابستگیِ خاصی ندارند (کوچک، مایگریشن، آزمونِ ساده) نقشه ندارند. با تغییرِ ساختار نقشه را به‌روز کنید.
- ابزارِ اثباتِ «فقط کامنت عوض شده»: `tools/check_comments_only.py`.
