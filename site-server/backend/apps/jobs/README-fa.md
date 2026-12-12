# اپِ کارها و صفِ پردازش (jobs)

> راهنمای توسعه‌دهنده (فارسی). مسیر: `backend/apps/jobs/`. این فایل را هر کسی که اپ را تغییر می‌دهد باید به‌روز نگه دارد؛ بخشِ «نقشهٔ فایل‌ها»، مدل‌ها، مسیرها و تسک‌ها از روی کد ساخته شده‌اند.

## این اپ چه می‌کند

مدلِ **`Job`**: یک «کارِ تولیدِ محتوا» (تحلیلِ محصول/بازار، کپشن، تصویر، ویدیو، صدا، انتشار، ...) با وضعیت، پیشرفت، نتیجه و خطا. هر قابلیتِ NM برای کارِ سنگین یک `Job` می‌سازد و یک تسکِ Celery اجرا می‌کند؛ پنل پیشرفتش را می‌خواند.

اجزا:
- **ماشینِ حالت** (`machine.py`): حالت‌های مجاز و گذارها. تغییرِ وضعیتِ کار فقط از این راه.
- **صف و اجرا** (`services.py`): تسک را dispatch می‌کند یا صادقانه و فوری شکست می‌دهد.
- **لغو** (`cancellation.py`)، **ازسرگیریِ کارِ پارک‌شده** (`resume.py`)، **تلاشِ دوباره** (`retry.py`)، **تأیید/رد/بازتولید** (`views_approval.py`).
- **کارِ مرده** (`staleness.py`): کارِ یتیمِ پردازشِ قبلی در اولین درخواست پس از بالا آمدن جمع می‌شود (`apps.py ⇒ ready`).
- **پیشرفتِ زنده** (`stream.py`، SSE) و **سنجه‌ها** (`metrics.py`: مدتِ واقعیِ رندرها).
- **سلامت** (`health.py`: live/ready/metrics؛ در `config/urls.py` وصل شده).
- فرمان‌های مدیریتیِ عیب‌یابی: `doctor`، `selftest`، `aisetup`، `aimode`، `benchmark`، `checkmodels`، `schemadoc`، `whisperbench`.

## نقشهٔ فایل‌ها

- `admin.py` — ثبتِ مدل‌های اپِ «jobs» در ادمینِ جنگو (/admin/): Job.
- `apps.py` — پیکربندیِ اپِ «کارها و صفِ پردازش» (jobs).
- `cancellation.py` — لغوِ واقعیِ کار: فقط پنهان‌کردنِ چرخنده نیست؛ تسکِ Celery و کارِ گره هم متوقف می‌شود.
- `health.py` — سلامتِ سیستم (فاز ۱۸ — پایش): نماهای live/ready/metrics و سنجه‌های «آیا سیستم واقعاً کار می‌کند؟».
- `machine.py` — ماشینِ حالتِ کار: حالت‌هایی که یک کارِ تولید می‌تواند داشته باشد و گذارهای مجاز بینِ آن‌ها.
- `metrics.py` — ثبتِ مدتِ واقعیِ هر رندر (برای تخمینِ زمان و گزارش).
- `models.py` — مدلِ Job: یک کارِ تولید (تحلیل، کپشن، تصویر، ویدیو، صدا، انتشار) با وضعیت، پیشرفت، نتیجه و خطا.
- `resume.py` — ازسرگیریِ کارِ پارک‌شده پس از اینکه آدمی جواب داد (تأیید یا پاسخ به پرسش).
- `retry.py` — «پردازشِ دوباره» برای کارهای فروشگاه (Job) که ناموفق شده‌اند یا لغو شده‌اند.
- `serializers.py` — سریالایزرهای DRF اپِ «jobs»: تبدیلِ مدل‌ها به JSON و اعتبارسنجیِ ورودیِ API (JobSerializer).
- `services.py` — کمکی‌های صف: اجرای تسکِ Celery، یا شکستِ صادقانه و فوری وقتی نمی‌شود اجرا کرد.
- `staleness.py` — تشخیص و جمع‌آوریِ کارهای «مرده» (QUEUED/RUNNING که صاحبِ زنده ندارند).
- `stream.py` — ارسالِ زندهٔ پیشرفتِ کار به پنل (SSE) به‌جای اینکه پنل هر ۲٫۵ ثانیه بپرسد.
- `urls.py` — مسیرهای HTTP اپِ «jobs» (پیشوند: /api/v1/): 9 مسیر؛ هر مسیر به یک نما در views.py وصل است.
- `views.py` — نماهای HTTP/API اپِ «jobs» (DRF): JobDetailView، JobListView، JobCancelView، JobRetryView. مسیرها در urls.py به این نماها وصل می‌شوند.
- `views_approval.py` — نیمهٔ انسانیِ تولیدِ تدریجی: تأیید، رد، بازتولید و تغییرِ حالتِ یک کار.

**پوشهٔ `management/commands/`**

- `aimode.py` — حالتِ هوش‌مصنوعیِ این ماشین را چاپ می‌کند: لانچر چه چیزهایی را باید بالا بیاورد.
- `aisetup.py` — یک بار می‌پرسد این ماشین کدام موتورها (Ollama، ComfyUI، ...) را اجرا می‌کند و تنظیم را در .env می‌نویسد.
- `benchmark.py` — گزارشِ فازِ ۰٫۵ (سخت‌افزار و زمان‌های اندازه‌گیری‌شده) از روی ردیف‌های بنچمارک.
- `checkmodels.py` — بررسی می‌کند مدل‌هایی که پروژه می‌خواهد با همین نام‌ها روی همین ماشین نصب‌اند (Ollama و ComfyUI).
- `doctor.py` — چرا کار نمی‌کند؟ — یک گزارش از همه‌چیزِ این سیستم، در یک اجرا.
- `schemadoc.py` — نقشهٔ واقعیِ دیتابیس را از خودِ مدل‌ها می‌نویسد.
- `selftest.py` — همهٔ قابلیت‌های هوش‌مصنوعی را سرتاسری و بدونِ مدل اجرا می‌کند (با سرورِ ساختگی).
- `whisperbench.py` — اندازه می‌گیرد کدام مدلِ Whisper برای این ماشین مناسب است (حدس نمی‌زند).

## مدل‌های دیتابیس

- `Job` (`models.py`) — فیلدها: `store`، `type`، `state`، `progress_step`، `total_steps`، `current_step_label`، `retry_count`، `error`، `context`، `result`، `celery_task_id`، `mode` …

تغییرِ فیلد یا مدلِ تازه ⇒ در پوشهٔ `backend/`: `../venv/bin/python manage.py makemigrations jobs` و سپس `migrate` (روی سرورِ زنده فقط از راهِ پروتکلِ استقرار؛ پیش از migrate از دیتابیس با sqlite3 backup نسخه بگیرید).

## مسیرهای API

- `/api/v1/jobs/` ⇒ `JobListView` در `views.py` (فیلترها: `active`، `state`، `type`، `product_id`، `script_id` و `store=<شناسه>` = فقط کارهای همان فروشگاه؛ شناسهٔ نامعتبر/غیرِ خودی ⇒ فهرستِ خالی، هرگز دسترسی را بازتر نمی‌کند)
- `/api/v1/jobs/<int:pk>/` ⇒ `JobDetailView` در `views.py`
- `/api/v1/jobs/<int:pk>/cancel/` ⇒ `JobCancelView` (POST) در `views.py`
- `/api/v1/jobs/<int:pk>/retry/` ⇒ `JobRetryView` (POST) در `views.py`
- `/api/v1/jobs/<int:pk>/approve/` ⇒ `JobApproveView` (POST) در `views_approval.py`
- `/api/v1/jobs/<int:pk>/reject/` ⇒ `JobRejectView` (POST) در `views_approval.py`
- `/api/v1/jobs/<int:pk>/regenerate/` ⇒ `JobRegenerateView` (POST) در `views_approval.py`
- `/api/v1/jobs/<int:pk>/mode/` ⇒ `JobModeView` (PATCH) در `views_approval.py`
- `/api/v1/jobs/<int:pk>/stream/` ⇒ `JobStreamView` (GET) در `stream.py`

## فرمان‌های مدیریتی

- `python manage.py aimode` — حالتِ هوش‌مصنوعیِ این ماشین را چاپ می‌کند: لانچر چه چیزهایی را باید بالا بیاورد.
- `python manage.py aisetup` — یک بار می‌پرسد این ماشین کدام موتورها (Ollama، ComfyUI، ...) را اجرا می‌کند و تنظیم را در .env می‌نویسد.
- `python manage.py benchmark` — گزارشِ فازِ ۰٫۵ (سخت‌افزار و زمان‌های اندازه‌گیری‌شده) از روی ردیف‌های بنچمارک.
- `python manage.py checkmodels` — بررسی می‌کند مدل‌هایی که پروژه می‌خواهد با همین نام‌ها روی همین ماشین نصب‌اند (Ollama و ComfyUI).
- `python manage.py doctor` — چرا کار نمی‌کند؟ — یک گزارش از همه‌چیزِ این سیستم، در یک اجرا.
- `python manage.py schemadoc` — نقشهٔ واقعیِ دیتابیس را از خودِ مدل‌ها می‌نویسد.
- `python manage.py selftest` — همهٔ قابلیت‌های هوش‌مصنوعی را سرتاسری و بدونِ مدل اجرا می‌کند (با سرورِ ساختگی).
- `python manage.py whisperbench` — اندازه می‌گیرد کدام مدلِ Whisper برای این ماشین مناسب است (حدس نمی‌زند).

## آزمون‌ها

8 فایلِ آزمون با حدودِ 123 آزمون. اجرا (روی سرور، سنگین است ⇒ زیرِ قفل): 

```
cd /var/www/NM/upmarket/backend
flock -w 3600 /root/nm-heavy.lock ../venv/bin/python -X utf8 manage.py test apps.jobs --noinput
```

## اگر خواستید X را عوض کنید ⇐ این فایل‌ها

- نوع/وضعیتِ تازه برای کار ⇒ `models.py` (فیلدِ `type`/`state`) + `machine.py` (گذارها) و مایگریشن.
- رفتارِ لغو ⇒ `cancellation.py`؛ «پردازشِ دوباره» ⇒ `retry.py`.
- چه چیزی «مرده» حساب شود ⇒ `staleness.py`.
- نمایِ فهرست/جزئیاتِ کار ⇒ `views.py` + `urls.py` + `serializers.py`.
- گزارشِ عیب‌یابی ⇒ `management/commands/doctor.py`.

## صفِ تولید (۱۲/۰۷)

`queue_overview.overview`: هر کار یک‌بار شمرده می‌شود؛ کارِ شخصیتِ برند با `compute_uid` (نه `job_uid`) به `ComputeJob`ِ همراهش وصل است؛ برچسبِ نوعِ هر کار فارسی است (`compute.queue.kind_label`).

(۱۲/۰۷، دورِ ۴) کارِ پردازشیِ هم‌امضا (`request_hash`) با ردیفِ دامنه‌ای دوباره نمی‌آید و کارهای بی‌صاحبِ هم‌نوع و هم‌امضا یک ردیف‌اند؛ امضای خالی هرگز با دیگری یکی نمی‌شود. کارِ بی‌صاحبِ صدا را `mktplan_repair --only queue` لغو می‌کند.

## نکته‌های ایمنی

- هر فایلِ پایتون با یک docstring/کامنتِ سرفایل شروع می‌شود و هر کلاس/تابع توضیحِ خودش را دارد؛ پیش از تغییر همان‌ها را بخوانید و پس از تغییرِ رفتار، توضیح را هم درست کنید.
- بیشترِ فایل‌ها (نه همه) در سرِ خود یک «نقشهٔ فایل» دارند (اجزا و وابستگی‌ها؛ و «توسط» وقتی فایلِ دیگری آن را import می‌کند)؛ فایل‌هایی که اجزا/وابستگیِ خاصی ندارند (کوچک، مایگریشن، آزمونِ ساده) نقشه ندارند. با تغییرِ ساختار نقشه را به‌روز کنید.
- ابزارِ اثباتِ «فقط کامنت عوض شده»: `tools/check_comments_only.py`.
