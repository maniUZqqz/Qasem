# مشتری‌ها، گفتگو و سفارش (customers)

> مسیر: `backend/apps/customers/` — این فایل را کسی که بخواهد این بخش را **بدونِ کمکِ Claude** بفهمد و تغییر بدهد می‌خواند. فهرستِ کاملِ فایل‌ها: `docs/FILES-fa.md`.

## این بخش چه می‌کند

چتِ مشتری با فروشگاه و «عاملِ فروش» هوش مصنوعی (`agent.py`، `turn.py`)، سفارش و رسیدِ پرداخت (`receipts.py`، `stock.py`)، تیکتِ پشتیبانی، اعلان‌ها (`links.py`)، تماس و ضبط (`calls.py`)، فروشِ خروجی (`outreach.py`) و وب‌هوکِ ورودیِ کانال‌ها (`webhooks.py`). صندوقِ ورودیِ یکپارچه در اپ جداگانهٔ `inbox` است و روی همین مدل‌ها ساخته شده.

## ساختارِ فایل‌ها

| فایل | کار |
|---|---|
| `admin.py` | تنظیمِ ادمینِ مشتری‌ها، گفتگوها (با پیام‌های درون‌خطی)، سفارش‌ها (با اقلام و رسیدها) و پیگیری‌ها. |
| `agent.py` | هماهنگیِ عاملِ فروش: داده‌های واقعیِ فروشگاه را می‌گیرد، یک بار مدل (qwq) را صدا می‌زند و سپس در کد پاسخ را به واقعیت‌ها گره می‌زند (اعتبارسنجیِ شناسهٔ محصول و …). محصولِ «استعلام قیمت» به مدل با `price=null` و `price_note` می‌رسد (نه «۰ تومان»). سفارش از محصولِ «استعلام قیمت» (بدونِ تنوعِ دارای قیمت) رد می‌شود (`INQUIRY_ORDER_ERROR`)، نه ساختِ سفارشِ ۰ تومانی؛ کارتِ محصولِ چت (`views.product_card`) برای چنین محصولی `price=null` و `price_inquiry=true` دارد. |
| `ai_retry.py` | وقتی هوش مصنوعی نتوانست به مشتری جواب بدهد: این را می‌گوید و هر وقت توانست جواب می‌دهد. |
| `apps.py` | پیکربندیِ AppConfig این اپ در Django (اپ «customers»). |
| `calls.py` | ضبطِ تماس و کاری که با آن می‌شود — صفحه ۷، نیمه‌ای که برگزار شد. |
| `links.py` | مقصدِ هر اعلان: وقتی مالک روی آن می‌زند به کدام صفحه می‌رود. |
| `models.py` | مدل‌های مشتری/گفتگو/پیام/سفارش/رسید پرداخت/تیکت پشتیبانی/اعلان؛ تابعِ notify اعلانِ درون‌برنامه می‌سازد. |
| `outreach.py` | فروشِ خروجی — صفحه ۷، منهای دو بخشی که قانون هنوز اجازه نمی‌دهد. |
| `receipts.py` | تبدیلِ عکسِ رسیده در چت به رسیدِ پرداخت. |
| `serializers.py` | سریالایزرهای مشتری، گفتگو، پیام، سفارش (با اقلام) و رسید پرداخت. |
| `stock.py` | موجودی: رزرو، فروخته‌شده و برگشتِ موجودی. |
| `tasks.py` | کارهای پس‌زمینهٔ صندوقِ ورودی (تسک‌های Celery). |
| `turn.py` | ثبتِ یک «نوبتِ» عامل (پرسش و پاسخ) برای هر کس که بخواهد. |
| `urls.py` | مسیرهای API مشتری‌ها: چت، صندوقِ ورودی، سفارش‌ها، رسیدها، تیکت‌ها، تماس‌ها، outreach و وب‌هوکِ ورودیِ کانال‌ها. استفاده‌کننده‌ها: config/urls.py. |
| `views.py` | viewهای اصلیِ مشتری: چتِ عمومیِ فروشگاه، فهرستِ گفتگو/پیام/سفارش/تیکت، رسیدِ پرداخت و تصمیمِ سفارش. |
| `views_calls.py` | رضایت، ضبط‌ها و آنچه پیش از شماره‌گیری باید گفت. صفحه ۷. |
| `views_inbox.py` | صندوقِ ورودیِ یکپارچه برای همهٔ کانال‌ها (فهرست، پاسخ، تلاشِ دوباره). |
| `views_outreach.py` | The outbound sales list (`ایده‌ها پنل.md` صفحه ۷). |
| `views_webhook.py` | نقطهٔ ورودیِ وب‌هوک که پلتفرم‌های پیام‌رسان به آن POST می‌کنند. |
| `webhooks.py` | پیام‌هایی که از بیرون می‌رسند: اعتبارسنجیِ فرستنده و تبدیل به گفتگوی صندوقِ ورودی. |

## مدل‌های دیتابیس

- `Customer` — مشتریِ یک فروشگاه (نام، تلفن، شناسهٔ بیرونی در کانال، کانال).
- `Conversation` — یک گفتگوی مشتری با فروشگاه؛ وضعیتِ آن (دستِ هوش مصنوعی/اپراتور…) تعیین می‌کند چه کسی جواب بدهد.
- `Message` — یک پیام در گفتگو (مشتری، هوش مصنوعی یا اپراتور).
- `Order` — پایهٔ سفارش؛ فقط از دادهٔ واقعیِ دیتابیس ساخته می‌شود، هرگز از ادعای هوش مصنوعی.
- `OrderItem` — یک ردیفِ سفارش: محصول، تنوع، تعداد و قیمتِ واحد.
- `PaymentReceipt` — تصویرِ رسیدِ پرداختی که مشتری برای یک سفارش می‌فرستد.
- `SupportTicket` — یک مسئلهٔ پشتیبانی/شکایتِ پی‌گیری‌شده، معمولاً توسط عاملِ هوش مصنوعی باز می‌شود.
- `Notification` — اعلانِ درون‌برنامه برای مالکِ فروشگاه؛ هر وقت هوش مصنوعی به کمکِ انسان نیاز دارد فعال می‌شود.

> تغییرِ مدل یعنی مهاجرت: `cd backend && ../venv/bin/python manage.py makemigrations <app>` سپس `migrate`؛ پیش از مهاجرتِ دیتابیسِ زنده نسخهٔ پشتیبان بگیرید.

## مسیرهای API/صفحه (از urlهای واقعیِ Django)

- `GET / POST /api/v1/webhooks/<str:channel>/<str:secret>/` ⇐ InboundWebhook
- `GET / POST /api/v1/stores/<int:store_id>/prospects/` ⇐ ProspectListView
- `DELETE / PATCH /api/v1/stores/<int:store_id>/prospects/<int:pk>/` ⇐ ProspectDetailView
- `DELETE / GET / POST /api/v1/stores/<int:store_id>/prospects/<int:pk>/consent/` ⇐ ConsentView
- `GET / POST /api/v1/stores/<int:store_id>/prospects/<int:pk>/recordings/` ⇐ RecordingListView
- `GET /api/v1/stores/<int:store_id>/prospects/<int:pk>/prep/` ⇐ CallPrepView
- `GET /api/v1/stores/<int:store_id>/inbox/` ⇐ InboxView
- `POST /api/v1/stores/<int:store_id>/inbox/<int:pk>/assign/` ⇐ ConversationAssignView
- `POST /api/v1/stores/<int:store_id>/inbox/<int:pk>/tags/` ⇐ ConversationTagsView
- `POST /api/v1/stores/<int:store_id>/inbox/<int:pk>/reply/` ⇐ InboxReplyView
- `POST /api/v1/stores/<int:store_id>/inbox/<int:pk>/retry/` ⇐ ConversationRetryView
- `POST /api/v1/stores/<int:store_id>/inbox/<int:pk>/resolve/` ⇐ ConversationResolveView
- `POST /api/v1/stores/<int:store_id>/chat/` ⇐ ChatView
- `GET /api/v1/stores/<int:store_id>/conversations/` ⇐ ConversationListView
- `GET /api/v1/stores/<int:store_id>/orders/` ⇐ OrderListView
- `GET /api/v1/stores/<int:store_id>/tickets/` ⇐ TicketListView
- `GET /api/v1/conversations/<int:pk>/messages/` ⇐ MessageListView
- `POST /api/v1/conversations/<int:pk>/handoff/` ⇐ HandoffView
- `POST /api/v1/orders/<int:pk>/receipt/` ⇐ OrderReceiptView
- `POST /api/v1/orders/<int:pk>/confirm/` ⇐ OrderDecisionView
- `POST /api/v1/orders/<int:pk>/reject/` ⇐ OrderDecisionView
- `POST /api/v1/orders/<int:pk>/cod/` ⇐ OrderDecisionView
- `POST /api/v1/orders/<int:pk>/cancel/` ⇐ OrderDecisionView
- `POST /api/v1/tickets/<int:pk>/resolve/` ⇐ TicketResolveView
- `GET /api/v1/notifications/` ⇐ NotificationListView
- `POST /api/v1/notifications/read-all/` ⇐ NotificationReadView
- `POST /api/v1/notifications/<int:pk>/read/` ⇐ NotificationReadView

## کارهای پس‌زمینه (Celery)

- تسک `answer_inbound` در `tasks.py`
- تسک `analyse_call` در `tasks.py`
- تسک `release_expired_reservations` در `tasks.py`
- تسک `retry_failed_ai_replies` در `tasks.py`
- تسک `retry_conversation` در `tasks.py`
- زمان‌بندی (beat، config/settings.py): `apps.customers.tasks.release_expired_reservations` هر float(os.getenv("RESERVATION_TICK_SECONDS" ثانیه
- زمان‌بندی (beat، config/settings.py): `apps.customers.tasks.retry_failed_ai_replies` هر float(os.getenv("CUSTOMER_AI_RETRY_TICK_SECONDS" ثانیه

## وابستگی به اپ‌های دیگر

از این اپ‌ها import می‌کند (تعدادِ importها): `stores` (10)، `common` (4)، `ai` (3)، `products` (2)، `inbox` (2)، `brandchar` (1).

## آزمون‌ها

9 فایلِ آزمون: `tests.py`، `tests_ai_failure.py`، `tests_calls.py`، `tests_inbox.py`، `tests_inquiry_price.py`، `tests_notification_links.py`، `tests_outreach.py`، `tests_stock.py`، `tests_webhook.py`.

اجرا:

```
cd backend && ../venv/bin/python -X utf8 manage.py test apps.customers --noinput
```

(روی سرور، کارهای سنگین با `flock -w 3600 /root/nm-heavy.lock <دستور>` پشتِ هم اجرا شوند.)

## اگر خواستید X را عوض کنید ⇐ این فایل‌ها

- **رفتارِ عاملِ فروش** ⇐ agent.py و turn.py (محصولِ «استعلام قیمت»: `catalog_payload(products, store)` یادداشت و راه‌های تماسِ ثبت‌شدهٔ فروشگاه را به مدل می‌دهد؛ قاعده در `apps/products/pricing.py`)
- **منطقِ موجودی/سفارش** ⇐ stock.py و views.py (OrderDecisionView)
- **کانال تازه** ⇐ webhooks.py (و اپ inbox برای آداپتور)

## قراردادِ مستندسازی

هر فایل یک docstring ماژول (کارِ فایل، اجزای اصلی، چه کسی آن را صدا می‌زند) و هر کلاس/تابع یک docstring (کار، ورودی/خروجی، اثرِ جانبی) دارد. اگر کدی را عوض کردید، docstringِ همان تابع را هم به‌روز کنید. بررسیِ اینکه یک تغییرِ مستندسازی «فقط کامنت» بوده: `python tools/check_comments_only.py`.
