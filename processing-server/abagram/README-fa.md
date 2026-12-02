# اباگرام (abagram)

> مسیر: `processing/abagram/` — این فایل را کسی که بخواهد این بخش را **بدونِ کمکِ Claude** بفهمد و تغییر بدهد می‌خواند. فهرستِ کاملِ فایل‌ها: `docs/FILES-fa.md`.

## این بخش چه می‌کند

خوانندهٔ اینستاگرام با مرورگرِ واقعی (Chromium) به‌عنوان سرویسِ محلیِ نود (سایتِ آزمایشیِ `app.py` با FastAPI/uvicorn). `ig_login.py` کلاسِ `LoginJob` را می‌سازد که از mixinهای `ig_reader/deep/reels/follow/harvest/lookup/browse/grid/media/request` ارث می‌برد؛ ذخیره و ایمنی در `ig_store.py`، `ig_budget.py`، `ig_health.py`؛ خروجیِ xlsx در `ig_xlsx.py`. NM آن را با کارِ `ig.scrape` (در `processing/abagram_jobs.py`) صدا می‌زند.

## ساختارِ فایل‌ها

| فایل | کار |
|---|---|
| `app.py` | سایتِ آزمایشیِ محلیِ اباگرام: ورود به اینستاگرام از راهِ پنجرهٔ مرورگرِ واقعی و خواندنِ پروفایل‌ها با همان نشست. |
| `ig_accounts.py` | حساب‌های اینستاگرامِ کاربر که هر بار یکی‌شان فعال است؛ هر حساب پوشهٔ مرورگر و نشستِ خودش را دارد. |
| `ig_auth.py` | Who may use the site (his order 2026-11-05): a login with an AbaOne account — LoginApi, the same four steps as the AbaOne site's own login page (/chk → /getCo → /getYear… |
| `ig_browse.py` | «پردازش» step 2 in ONE browser window (his design, 2026-11-02): the window opens once, the candidates are read one after another in score order, and it closes only at… |
| `ig_budget.py` | لایهٔ ایمنی: سقف‌های قابلِ تغییر، شمارشِ درخواست‌ها (ساعتی و روزانه) و مکث پس از هشدارِ اینستاگرام. |
| `ig_comments.py` | نظرها و لایک‌کننده‌های یک پست: از JSONِ داخلِ HTML پست و از پاسخ‌های خودِ اینستاگرام. |
| `ig_common.py` | مشترکِ همهٔ گام‌ها: تنظیمات از محیط، دو استثنا و ابزارهای کوچکِ متن. |
| `ig_deep.py` | خواندنِ زیرِ پست (نظرها و لایک‌کننده‌ها) با مرورگرِ واردشده؛ mixin برای LoginJob. |
| `ig_detect.py` | سنجه‌های صفحه برای جریانِ ورود به اینستاگرام: انتخابگرها، خواندنِ خطا و طبقه‌بندیِ وضعیت. |
| `ig_export.py` | The JSON of one page («دریافت JSON»): everything saved about it — its profile, posts, highlights, stories, reels, similar pages, comments, the list of downloaded files,… |
| `ig_files.py` | عکس و ویدئوی پست‌ها، هایلایت‌ها و استوری‌ها روی دیسک، یک پوشه برای هر نفر. |
| `ig_follow.py` | خواندنِ «چه کسی او را دنبال می‌کند» و «او چه کسانی را»؛ mixin برای LoginJob. |
| `ig_grid.py` | خواندنِ پست‌های بیشتر از آنچه صفحهٔ پروفایل در ابتدا دارد، با اسکرولِ شبیهِ شستِ دست. |
| `ig_harvest.py` | خواندنِ کاملِ فهرستِ دنبال‌کننده/دنبال‌شونده (هزاران نفر)؛ mixin برای LoginJob. |
| `ig_health.py` | سلامتِ حساب برای برگهٔ پایش: لاگِ رویدادهای مهم (اینستاگرام گفت صبر کن، خط قطع شد، نشست رفت). |
| `ig_import.py` | Taking a page's JSON in («آپلود JSON»): the format ig_export writes (abagram-page). What is new is added, what is newer replaces ours, what we have newer stays; a… |
| `ig_login.py` | یک کار در هر زمان: یک پنجرهٔ واقعیِ Chromium را از اینستاگرام می‌گذراند (ورود، بررسیِ نشست، خواندنِ پروفایل). |
| `ig_lookup.py` | Reading many profiles fast («پردازش»). A mixin for LoginJob, job mode 'lookup'. One browser session for a whole batch: the first person's profile is opened like a hand,… |
| `ig_media.py` | دانلودِ عکس و ویدئوی پست‌ها، هایلایت‌ها و استوریِ فعال؛ بدونِ مرورگر. |
| `ig_monitor.py` | «رصدها»: the pages he watches. Each watched page is checked about twice a day (every `every_h` hours, give or take a few minutes so the times never form a fixed… |
| `ig_more.py` | پاسخ‌های دیگرِ صفحهٔ پروفایل: نوارِ هایلایت و فهرستِ حساب‌های مشابه (توابعِ خالص). |
| `ig_people.py` | دنبال‌کننده/دنبال‌شونده: آدم‌هایی که اینستاگرام در دیالوگِ پروفایل فهرست می‌کند، از JSONِ پاسخ‌های خودش. |
| `ig_posts.py` | پست‌ها: آنچه پاسخ‌های اینستاگرام دربارهٔ پست‌های یک نفر می‌گوید (توابعِ خالص). |
| `ig_prefs.py` | تنظیماتی که کاربر در سایت عوض می‌کند و خودِ موتور می‌خواند (data/settings.json). |
| `ig_process.py` | «پردازش»: who among a page's saved followers (or following) may matter. Step 1, the filter, asks nothing of Instagram: words he chooses are looked for in each person's… |
| `ig_profile.py` | پروفایل چیست: عددها و متنِ آن از صفحه، پاسخ‌های API اینستاگرام و متای صفحه ادغام می‌شود. |
| `ig_proxy.py` | نمایشِ عکس و ویدئوی اینستاگرام در صفحهٔ خودمان (پراکسیِ محتوا به‌خاطر Cross-Origin-Resource-Policy). |
| `ig_queue.py` | The queue: «استخراج کامل» of one person (every step, in chunks, waiting for the budget when it is full) and the watch on a sent follow request (checked every… |
| `ig_reader.py` | خواندنِ یک پروفایل با مرورگرِ واردشده؛ mixin برای LoginJob (ig_login.py). |
| `ig_reels.py` | خواندنِ استوریِ فعال و آیتم‌های هایلایت با مرورگرِ واردشده؛ mixin برای LoginJob. |
| `ig_request.py` | فرستادنِ درخواستِ دنبال‌کردن به حسابِ خصوصی، مثل دست: پروفایل را باز و «Follow» را می‌زند و پاسخِ اینستاگرام را می‌خواند. |
| `ig_runs.py` | Every finished job, kept for «فعالیت»: what ran, for whom, how it went, its steps and its whole log. One file per run in data/runs/ plus a small index of the newest… |
| `ig_score.py` | Scores for «پردازش»: who among a list's people matters most, and what each one is. Two moments: - before any profile is read, from the list itself (pre_score): public or… |
| `ig_share.py` | Splitting the work between several copies of آباگرام (his rule, 2026-11-06: the project is copied to several computers, there is no shared database, and no person or… |
| `ig_store.py` | هر آنچه دربارهٔ یک نفر ذخیره شده، یک پوشه برای هر نوع (posts، highlights، followers …). |
| `ig_stories.py` | رییل‌های استوری: استوریِ فعال و آیتم‌های هایلایت از JSONِ داخلِ HTMLِ صفحه. |
| `ig_trend.py` | خواندنِ ترند (نودِ NMarketing): پست‌های اخیرِ یک صفحه با عددهایشان از آنچه خواندنِ پروفایل قبلاً دارد. |
| `ig_vpn.py` | دروازهٔ VPN دفتر (Xray Gateway، پورتالِ /me): ترافیکِ این کامپیوتر از کدام کشور خارج می‌شود و تغییرِ آن. |
| `ig_xlsx.py` | نویسندهٔ ساده‌ی xlsx (بدونِ بستهٔ اضافه): یک برگهٔ راست‌به‌چپ با سرستونِ ثابت و فیلتر. |

## آزمون‌ها

5 فایلِ آزمون: `tests/mock_ig.py`، `tests/nm_fixture.py`، `tests/nm_node_e2e.py`، `tests/test_node_mode.py`، `tests/test_trend_unit.py`.

## اگر خواستید X را عوض کنید ⇐ این فایل‌ها

- **یک قابلیتِ خواندنِ تازه** ⇐ یک mixin ig_<نام>.py بساز و به LoginJob در ig_login.py اضافه‌اش کن
- **سقفِ ایمنی** ⇐ ig_budget.py

## قراردادِ مستندسازی

هر فایل یک docstring ماژول (کارِ فایل، اجزای اصلی، چه کسی آن را صدا می‌زند) و هر کلاس/تابع یک docstring (کار، ورودی/خروجی، اثرِ جانبی) دارد. اگر کدی را عوض کردید، docstringِ همان تابع را هم به‌روز کنید. بررسیِ اینکه یک تغییرِ مستندسازی «فقط کامنت» بوده: `python tools/check_comments_only.py`.
