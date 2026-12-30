# اپِ موبایل NM-Mobile (mobile)

> مسیر: `backend/apps/mobile/` — این فایل را کسی که بخواهد این بخش را **بدونِ کمکِ Claude** بفهمد و تغییر بدهد می‌خواند. فهرستِ کاملِ فایل‌ها: `docs/FILES-fa.md`.

## این بخش چه می‌کند

سمتِ سرورِ اپِ اندرویدیِ بازاریاب: جفت‌سازیِ گوشی با توکن (`views.PairView`)، صفِ پیامکِ خروجی که گوشی با سیم‌کارت می‌فرستد (`sms.py`)، تماس‌ها و ضبط‌ها (`calls.py`) با رونویسی و یادداشتِ هوش مصنوعی (`asr.py`، `notes.py`، `tasks.py`)، شناساییِ تماس‌گیرنده (`callerid.py`، `lookups.py`، `telegram_provider.py`)، قیمتِ کفِ محصول (`products.py`) و پایش (`monitor.py`).

`api.py` یک رابطِ پایتونیِ پایدار برای اپ‌های دیگر است؛ آن‌ها باید از همان import کنند نه از اجزای داخلی.

## ساختارِ فایل‌ها

| فایل | کار |
|---|---|
| `admin.py` | ادمینِ موبایل: دستگاه‌ها، پیامک‌ها، opt-out و تماس‌ها. |
| `api.py` | APIِ پایدارِ پایتونِ NM-Mobile برای اپ‌های دیگرِ NM (موتورِ رشد، کمپین…)؛ از همین‌جا import شود، نه از اجزای داخلی. |
| `apk_info.py` | خواندنِ نام، نسخه، شمارهٔ ساخت، کمترین اندروید و کلیدِ امضا از خودِ فایلِ نصب (APK)، بی ابزارِ اندروید. |
| `app_release.py` | «برنامهٔ گوشی»: چه فایلی پذیرفته می‌شود، تازه‌ترین نسخه کدام است و فایل‌های کهنه کِی پاک می‌شوند. |
| `app_views.py` | صفحهٔ دانلودِ سایت و به‌روزرسانیِ خودِ برنامه از این‌جا می‌پرسند؛ کارتِ «برنامهٔ گوشی» در پنل هم. |
| `apps.py` | پیکربندیِ AppConfig این اپ در Django (اپ «mobile»). |
| `asr.py` | صدای تماس ⇐ متن، از طریقِ مسیریابِ هوش مصنوعیِ موجودِ NM. |
| `assistant_facts.py` | «حقایقی» که دستیارِ حینِ تماس می‌تواند استفاده کند: چه کسی زنگ می‌زند، محصول‌های مورد بحث و خودِ تماس تا اینجا. برای محصولِ استعلامی «استعلام قیمت»/«استعلام» می‌دهد، نه «۰ تومان» و «موجودیِ ۰». |
| `base.py` | احرازِ هویت، دسترسی‌ها، محدودکننده‌های نرخ و قالبِ خطای APIِ موبایل. |
| `callerid.py` | شناساییِ تماس‌گیرنده فقط از دادهٔ خودِ NM. |
| `calls.py` | تماس‌ها: ثبتِ زنده، بارگذاریِ فهرستِ تماس، رضایت و ضبط‌ها. |
| `guide_ai.py` | «راهنمای تماس»: آماده کردنِ جواب‌های بهتر با هوش مصنوعی پیش از تماس (صفِ پس‌زمینه/صفِ ماندگار)؛ فقط جوابِ وارسی‌شده، فقط در ستونِ `ai_text`. |
| `guide_check.py` | وارسیِ هر جواب با دادهٔ فروشگاه: عدد و مبلغ، کفِ قیمت، تخفیف/ضمانت/قولِ زمان، ادعای درمانی و مالی، حداکثر دو جمله. |
| `guide_defaults.py` | جمله‌های آماده (شروع، پرسش، خوبی‌ها، اعتراض، پایان، قدمِ بعد) که بدونِ هوش مصنوعی کار می‌کنند. |
| `guide_facts.py` | واقعیت‌های فروشگاه و محصول که جمله‌ها از آن ساخته و با آن سنجیده می‌شوند. |
| `guide_live.py` | تماسِ زنده، کارتِ مشتری و جست‌وجوی مشتری؛ و اینکه تماسِ کدام گوشی در کدام فروشگاه دیده شود. |
| `guide_models.py` | جدول‌های راهنمای تماس (از `models.py` import می‌شود). |
| `guide_playbook.py` | ترکیبِ پیش‌فرض، ویرایشِ فروشگاه و پیشنهادِ هوش مصنوعی. |
| `guide_sessions.py` | ذخیرهٔ یادداشت/نتیجه/دکمه‌های هر تماس و گزارشِ پرتکرارها. |
| `guide_urls.py` | مسیرهای `/api/v1/stores/<id>/call-guide/…` (پنلِ هر فروشگاه). |
| `guide_views.py` | APIِ راهنمای تماس؛ دسترسی با `access.CONVERSATIONS`. |
| `lookups.py` | جست‌وجوی پروفایلِ پیام‌رسان برای شناساییِ تماس‌گیرنده (با تأییدِ مالک و محدوده‌ی باریک). |
| `models.py` | NM-Mobile: گوشی‌های جفت‌شده، صفِ پیامک، تماس‌ها، قیمتِ کفِ محصول و جست‌وجوهای حفاظت‌شدهٔ پیام‌رسان. |
| `monitor.py` | خلاصهٔ پایش و کارهای «امن» که گوشی مجاز به انجامشان است. |
| `notes.py` | خلاصه و یادداشتِ گامِ بعدیِ هوش مصنوعی برای تماسِ پیاده‌شده و پاسخ‌های سریعِ دستیارِ حینِ تماس. |
| `phone.py` | شماره‌های تلفن و واژه‌های STOP در یک جا تا همهٔ بخش‌های NM-Mobile هم‌نظر باشند. |
| `products.py` | جست‌وجوی محصول برای بازاریابِ روی گوشی: قیمت، موجودی، بهای تمام‌شده، سود و کمترین قیمتی که ضرر نیست. پاسخ `price_inquiry` دارد: محصولِ «استعلام قیمت» (قیمتِ صفرِ منتشرنشده) در پنل «قیمت: استعلام / موجودی: استعلام» نشان می‌دهد، نه «۰». |
| `sms.py` | دروازهٔ پیامک: NM صف می‌کند، گوشیِ جفت‌شده برمی‌دارد و با سیم‌کارتش می‌فرستد و گزارش می‌دهد. |
| `tasks.py` | کارهای پس‌زمینهٔ تماس: رونویسی و سپس یادداشتِ هوش مصنوعی؛ هرگز خطا نمی‌دهد (ردیفِ گیرکرده شبیهِ قابلیتِ خراب است). |
| `telegram_provider.py` | جست‌وجوی تلگرامیِ تماس‌گیرنده با MTProto رسمی (Telethon) و با حسابِ تلگرامِ خودِ مالک. |
| `urls.py` | مسیرهای /api/v1/mobile/ (قرارداد در مخزنِ NM-Mobile). |
| `views.py` | APIِ موبایل (/api/v1/mobile/…): نقطه‌هایی که گوشی (با توکنِ دستگاه) و در جاهای مشخص پنل (کارمند) استفاده می‌کند. |
| `views_admin.py` | سمتِ پنلِ NM-Mobile («دستگاه‌های موبایل»): دستگاه‌ها، صفِ پیامک، فهرستِ «دیگر پیام نده»، تأییدها، تماس‌ها، قیمت‌ها، تنظیمات و اتصالِ تلگرام. |

## دانلود و به‌روزرسانیِ برنامهٔ گوشی

برنامه در مایکت و گوگل‌پلی نیست؛ خودِ NM آن را می‌دهد:

1. فایلِ ساخته‌شدهٔ GitHub Actions را در پنل ⇐ **دستگاه‌های موبایل** ⇐ «برنامهٔ گوشی» بگذارید، یا روی سرور: `manage.py mobile_app_release NM-Mobile-0.2.0-12.apk --notes "چه چیزی تازه است"`.
2. صفحهٔ `/app` سایت (و پیوندِ پایینِ همهٔ صفحه‌ها) پیدا می‌شود؛ تا نسخه‌ای نباشد پیوندی هم نیست.
3. گوشی‌ها با باز شدنِ برنامه از `app/latest/` می‌پرسند و خودشان نصب می‌کنند. اگر نسخه‌ای باید کنار برود، «کمترین نسخهٔ پذیرفتنی» را بالا ببرید: گوشی‌های کهنه تا به‌روز نشوند صفحهٔ قفل می‌بینند.

فایل فقط وقتی پذیرفته می‌شود که همان نامِ بسته و همان کلیدِ امضای نسخهٔ قبل را داشته باشد و شمارهٔ ساختش بیشتر باشد؛ وگرنه روی گوشی‌ها نصب نمی‌شد. دو فایلِ آخر روی دیسک می‌ماند.
آزمون: `tests_app_release.py`؛ سمتِ گوشی: `docs/self-update.md` در مخزنِ NM-Mobile.

## مدل‌های دیتابیس

- `MobileSettings` — تنظیماتِ سراسریِ اپِ موبایل (پیامک فعال؟ بارگذاریِ تماس؟ ASR؟ سقف‌های ارسال در ساعت/روز).
- `AppRelease` — یک نسخهٔ برنامهٔ گوشی که از سایت دانلود می‌شود (فایل، شمارهٔ ساخت، SHA-256، «چه چیزی تازه است»، کمترین نسخهٔ پذیرفتنی، شمارِ دانلود).
- `MobileDevice` — یک گوشیِ جفت‌شده (uid، کاربر، نام، مدل، نسخهٔ اندروید) با وضعیتِ فعال/آنلاین.
- `MobileActionLog` — هر کنشی که از گوشی یا پنل انجام شده: چه کسی، از کدام دستگاه، چه، و با چه پایانی.
- `SmsOptOut` — فهرستِ سراسریِ «دیگر پیام نده»؛ یک شماره با پاسخِ «لغو/stop» برای همیشه از پیام‌دادن حذف می‌شود.
- `SmsCampaignApproval` — تأییدِ انسان برای یک کمپینِ بازاریابی؛ پیامکِ بازاریابی فقط از کمپینی می‌آید که اینجا ردیفِ فعال دارد.
- `SmsMessage` — یک پیامکِ خروجی در صف (شمارهٔ مقصد، متن، نوع، کلیدِ idempotency).
- `SmsInbound` — یک پیامکِ دریافتیِ گزارش‌شده توسطِ گوشی.
- `MobileContact` — مخاطب‌هایی که کاربر صریحاً از گوشی همگام کرده (فقط برای شناساییِ تماس‌گیرنده).
- `MobileCallConsent` — رضایت برای ضبطِ این شخص؛ قاعدهٔ NM (مثلِ «بازاریابی تلفنی»): بدونِ ردیفِ رضایت، ضبطی نگه داشته نمی‌شود.
- `MobileCall` — یک تماسِ ثبت‌شده توسطِ گوشی (شماره، دستگاه، ضبط، رونویسی).
- `ProductPricing` — ورودی‌های قابل‌ویرایشِ مالک برای کفِ قیمتِ بی‌زیان؛ همه اختیاری، و در حالتِ خالی چیزی ساخته نمی‌شود.
- `CallPlaybook` / `PlaybookLine` — وضعِ آماده‌سازیِ هوش مصنوعی و سطرهای ویرایش‌شدهٔ هر فروشگاه (`text` فقط خودِ فروشگاه، `ai_text` فقط هوش مصنوعی).
- `CallGuideSession` / `CallGuideTap` — یک تماسِ راهنمایی‌شده (یادداشت، نتیجه) و حرف‌هایی که مشتری زد.
- `LookupTicket` — یک مجوز برای جست‌وجوی یک شماره در یک پلتفرم؛ یک‌بارمصرف و ۱۰ دقیقه‌ای.
- `ProfileLookup` — یک ردیف به‌ازای هر جست‌وجو (تاریخچه، نه فقط آخرین)؛ فقط آنچه کاربرِ عادیِ پلتفرم می‌بیند.

> تغییرِ مدل یعنی مهاجرت: `cd backend && ../venv/bin/python manage.py makemigrations <app>` سپس `migrate`؛ پیش از مهاجرتِ دیتابیسِ زنده نسخهٔ پشتیبان بگیرید.

## مسیرهای API/صفحه (از urlهای واقعیِ Django)

- `GET /api/v1/mobile/app/latest/`، `…/app/download/`، `…/app/qr.svg` ⇐ نسخهٔ تازهٔ برنامه (بی ورود)
- `GET / POST /api/v1/mobile/admin/app/`، `PATCH …/admin/app/<id>/` ⇐ کارتِ «برنامهٔ گوشی» در پنل
- `POST /api/v1/mobile/pair/` ⇐ PairView
- `GET /api/v1/mobile/me/` ⇐ MeView
- `POST /api/v1/mobile/heartbeat/` ⇐ HeartbeatView
- `POST /api/v1/mobile/unpair/` ⇐ UnpairView
- `GET /api/v1/mobile/monitor/summary/` ⇐ MonitorSummaryView
- `GET / POST /api/v1/mobile/monitor/actions/` ⇐ MonitorActionsView
- `POST /api/v1/mobile/sms/claim/` ⇐ SmsClaimView
- `POST /api/v1/mobile/sms/incoming/` ⇐ SmsIncomingView
- `GET / POST /api/v1/mobile/sms/queue/` ⇐ SmsQueueView
- `GET /api/v1/mobile/sms/optouts/` ⇐ OptOutsFeedView
- `POST /api/v1/mobile/sms/<uuid:uid>/report/` ⇐ SmsReportView
- `POST /api/v1/mobile/sms/<uuid:uid>/cancel/` ⇐ SmsCancelView
- `POST /api/v1/mobile/calls/log/` ⇐ CallsLogView
- `POST /api/v1/mobile/calls/live/` ⇐ CallsLiveView
- `GET / POST /api/v1/mobile/calls/consent/` ⇐ ConsentView
- `POST /api/v1/mobile/calls/consent/revoke/` ⇐ ConsentRevokeView
- `GET /api/v1/mobile/calls/` ⇐ CallsListView
- `GET /api/v1/mobile/calls/<uuid:uid>/` ⇐ CallDetailView
- `POST /api/v1/mobile/calls/<uuid:uid>/recording/` ⇐ CallRecordingView
- `GET /api/v1/mobile/calls/<uuid:uid>/audio/` ⇐ CallAudioView
- `POST /api/v1/mobile/calls/<uuid:uid>/reprocess/` ⇐ CallReprocessView
- `GET /api/v1/mobile/products/search/` ⇐ ProductSearchView
- `GET /api/v1/mobile/callerid/` ⇐ CallerIdView
- `POST /api/v1/mobile/assistant/ask/` ⇐ AssistantAskView
- `DELETE / POST /api/v1/mobile/contacts/sync/` ⇐ ContactsSyncView
- `GET /api/v1/mobile/lookups/config/` ⇐ LookupConfigView
- `POST /api/v1/mobile/lookups/authorize/` ⇐ LookupAuthorizeView
- `POST /api/v1/mobile/lookups/server/` ⇐ LookupServerView
- `GET /api/v1/mobile/lookups/latest/` ⇐ LookupLatestView
- `GET /api/v1/mobile/lookups/<uuid:uid>/avatar/` ⇐ LookupAvatarView
- `GET / POST /api/v1/mobile/lookups/` ⇐ LookupListView
- `GET /api/v1/mobile/admin/overview/` ⇐ OverviewView
- `GET /api/v1/mobile/admin/devices/` ⇐ DevicesView
- `DELETE / PATCH /api/v1/mobile/admin/devices/<uuid:uid>/` ⇐ DeviceDetailView
- `POST /api/v1/mobile/admin/devices/<uuid:uid>/revoke/` ⇐ DeviceRevokeView
- `GET / POST /api/v1/mobile/admin/optouts/` ⇐ OptOutsView
- `DELETE /api/v1/mobile/admin/optouts/<int:pk>/` ⇐ OptOutDetailView
- `GET / POST /api/v1/mobile/admin/approvals/` ⇐ ApprovalsView
- `POST /api/v1/mobile/admin/approvals/<int:pk>/revoke/` ⇐ ApprovalRevokeView
- `GET /api/v1/mobile/admin/consents/` ⇐ ConsentsListView
- `GET / PATCH /api/v1/mobile/admin/settings/` ⇐ SettingsView
- `GET /api/v1/mobile/admin/products/` ⇐ AdminProductsView
- `PATCH /api/v1/mobile/admin/products/<int:pk>/pricing/` ⇐ ProductPricingView
- `GET /api/v1/mobile/admin/lookups/` ⇐ AdminLookupsView
- `GET / POST /api/v1/mobile/admin/lookups/telegram/` ⇐ TelegramAdminView
- `GET /api/v1/mobile/admin/actions-log/` ⇐ ActionLogView

## راهنمای زندهٔ تماس (`/panel/stores/<id>/call-guide`)

گوشیِ اندروید صدای تماسِ سیم‌کارت را وسطِ تماس نمی‌شنود؛ پس این صفحه گوش نمی‌دهد. تماسی که گوشی با `calls/live/` خبر داده خودش روی صفحه می‌آید و فروشنده دکمهٔ حرفِ مشتری را می‌زند.

- `GET  /api/v1/stores/<id>/call-guide/live/` ⇐ همه‌چیزِ صفحه در یک درخواست (بدونِ هوش مصنوعی)
- `GET  …/poll/` ⇐ تماسِ تازه هست؟ · `GET …/contacts/?q=` · `GET …/products/?q=`
- `GET / PUT …/lines/` ⇐ ویرایشِ جمله‌ها · `POST …/prepare/` ⇐ جواب‌های بهتر
- `PUT  …/sessions/<uuid>/` ⇐ یادداشت و نتیجه (تکرارش بی‌خطر) · `GET …/sessions/` · `GET …/report/`

گوشیِ کاربری که عضوِ چند فروشگاه است فقط به خودِ او نشان داده می‌شود. کفِ قیمت فقط راهنمای فروشنده است و در جملهٔ گفتنی نمی‌آید.

## کارهای پس‌زمینه (Celery)

- تسک `prepare_call_playbook` در `tasks.py` (مدل در دسترس نبود ⇒ صفِ ماندگار `mobile.playbook`)
- تسک `process_call` در `tasks.py`

## وابستگی به اپ‌های دیگر

از این اپ‌ها import می‌کند (تعدادِ importها): `compute` (6)، `stores` (4)، `ai` (4)، `products` (4)، `customers` (3)، `jobs` (3)، `marketing` (1)، `common` (1).

## آزمون‌ها

9 فایلِ آزمون: `tests_call_guide.py`، `tests_admin_assistant.py`، `tests_base.py`، `tests_calls.py`، `tests_lookups.py`، `tests_monitor.py`، `tests_pairing.py`، `tests_products_callerid.py`، `tests_sms.py`.

اجرا:

```
cd backend && ../venv/bin/python -X utf8 manage.py test apps.mobile --noinput
```

(روی سرور، کارهای سنگین با `flock -w 3600 /root/nm-heavy.lock <دستور>` پشتِ هم اجرا شوند.)

## اگر خواستید X را عوض کنید ⇐ این فایل‌ها

- **قاعدهٔ ارسالِ پیامک/سقف** ⇐ sms.py و models.MobileSettings
- **API برای گوشی** ⇐ views.py و urls.py
- **رونویسی/یادداشتِ تماس** ⇐ asr.py، notes.py، tasks.py

## قراردادِ مستندسازی

هر فایل یک docstring ماژول (کارِ فایل، اجزای اصلی، چه کسی آن را صدا می‌زند) و هر کلاس/تابع یک docstring (کار، ورودی/خروجی، اثرِ جانبی) دارد. اگر کدی را عوض کردید، docstringِ همان تابع را هم به‌روز کنید. بررسیِ اینکه یک تغییرِ مستندسازی «فقط کامنت» بوده: `python tools/check_comments_only.py`.
