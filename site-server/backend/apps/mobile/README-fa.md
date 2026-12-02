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
| `apps.py` | پیکربندیِ AppConfig این اپ در Django (اپ «mobile»). |
| `asr.py` | صدای تماس ⇐ متن، از طریقِ مسیریابِ هوش مصنوعیِ موجودِ NM. |
| `assistant_facts.py` | «حقایقی» که دستیارِ حینِ تماس می‌تواند استفاده کند: چه کسی زنگ می‌زند، محصول‌های مورد بحث و خودِ تماس تا اینجا. |
| `base.py` | احرازِ هویت، دسترسی‌ها، محدودکننده‌های نرخ و قالبِ خطای APIِ موبایل. |
| `callerid.py` | شناساییِ تماس‌گیرنده فقط از دادهٔ خودِ NM. |
| `calls.py` | تماس‌ها: ثبتِ زنده، بارگذاریِ فهرستِ تماس، رضایت و ضبط‌ها. |
| `lookups.py` | جست‌وجوی پروفایلِ پیام‌رسان برای شناساییِ تماس‌گیرنده (با تأییدِ مالک و محدوده‌ی باریک). |
| `models.py` | NM-Mobile: گوشی‌های جفت‌شده، صفِ پیامک، تماس‌ها، قیمتِ کفِ محصول و جست‌وجوهای حفاظت‌شدهٔ پیام‌رسان. |
| `monitor.py` | خلاصهٔ پایش و کارهای «امن» که گوشی مجاز به انجامشان است. |
| `notes.py` | خلاصه و یادداشتِ گامِ بعدیِ هوش مصنوعی برای تماسِ پیاده‌شده و پاسخ‌های سریعِ دستیارِ حینِ تماس. |
| `phone.py` | شماره‌های تلفن و واژه‌های STOP در یک جا تا همهٔ بخش‌های NM-Mobile هم‌نظر باشند. |
| `products.py` | جست‌وجوی محصول برای بازاریابِ روی گوشی: قیمت، موجودی، بهای تمام‌شده، سود و کمترین قیمتی که ضرر نیست. |
| `sms.py` | دروازهٔ پیامک: NM صف می‌کند، گوشیِ جفت‌شده برمی‌دارد و با سیم‌کارتش می‌فرستد و گزارش می‌دهد. |
| `tasks.py` | کارهای پس‌زمینهٔ تماس: رونویسی و سپس یادداشتِ هوش مصنوعی؛ هرگز خطا نمی‌دهد (ردیفِ گیرکرده شبیهِ قابلیتِ خراب است). |
| `telegram_provider.py` | جست‌وجوی تلگرامیِ تماس‌گیرنده با MTProto رسمی (Telethon) و با حسابِ تلگرامِ خودِ مالک. |
| `urls.py` | مسیرهای /api/v1/mobile/ (قرارداد در مخزنِ NM-Mobile). |
| `views.py` | APIِ موبایل (/api/v1/mobile/…): نقطه‌هایی که گوشی (با توکنِ دستگاه) و در جاهای مشخص پنل (کارمند) استفاده می‌کند. |
| `views_admin.py` | Panel side of NM-Mobile («دستگاه‌های موبایل»): devices, SMS queue, opt-outs, approvals, calls, prices, settings, Telegram link. |

## مدل‌های دیتابیس

- `MobileSettings` — تنظیماتِ سراسریِ اپِ موبایل (پیامک فعال؟ بارگذاریِ تماس؟ ASR؟ سقف‌های ارسال در ساعت/روز).
- `MobileDevice` — یک گوشیِ جفت‌شده (uid، کاربر، نام، مدل، نسخهٔ اندروید) با وضعیتِ فعال/آنلاین.
- `MobileActionLog` — Every action taken from a phone or the panel: who, from which device, what, and how it ended.
- `SmsOptOut` — Global «never message again» list. A number replies لغو / stop once and is never messaged again.
- `SmsCampaignApproval` — A human said yes to a marketing campaign. Marketing SMS can only come from a campaign with an active row here.
- `SmsMessage` — یک پیامکِ خروجی در صف (شمارهٔ مقصد، متن، نوع، کلیدِ idempotency).
- `SmsInbound` — یک پیامکِ دریافتیِ گزارش‌شده توسطِ گوشی.
- `MobileContact` — Contacts the user explicitly chose to sync from the phone (used only for caller identification).
- `MobileCallConsent` — Consent to record this person. NM's rule (same as «بازاریابی تلفنی»): no consent row, no stored recording.
- `MobileCall` — یک تماسِ ثبت‌شده توسطِ گوشی (شماره، دستگاه، ضبط، رونویسی).
- `ProductPricing` — Owner-editable inputs for the no-loss floor price. All optional; nothing is invented when empty.
- `LookupTicket` — One authorization to look up ONE number on ONE platform. Single use, 10 minutes.
- `ProfileLookup` — One row per lookup (history, not just the latest). Only what a normal user of the platform sees.

> تغییرِ مدل یعنی مهاجرت: `cd backend && ../venv/bin/python manage.py makemigrations <app>` سپس `migrate`؛ پیش از مهاجرتِ دیتابیسِ زنده نسخهٔ پشتیبان بگیرید.

## مسیرهای API/صفحه (از urlهای واقعیِ Django)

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

## کارهای پس‌زمینه (Celery)

- تسک `process_call` در `tasks.py`

## وابستگی به اپ‌های دیگر

از این اپ‌ها import می‌کند (تعدادِ importها): `compute` (6)، `stores` (4)، `ai` (4)، `products` (4)، `customers` (3)، `jobs` (3)، `marketing` (1)، `common` (1).

## آزمون‌ها

8 فایلِ آزمون: `tests_admin_assistant.py`، `tests_base.py`، `tests_calls.py`، `tests_lookups.py`، `tests_monitor.py`، `tests_pairing.py`، `tests_products_callerid.py`، `tests_sms.py`.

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
