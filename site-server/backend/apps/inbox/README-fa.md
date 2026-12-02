# صندوقِ یکپارچهٔ شبکه‌های اجتماعی (inbox)

> مسیر: `backend/apps/inbox/` — این فایل را کسی که بخواهد این بخش را **بدونِ کمکِ Claude** بفهمد و تغییر بدهد می‌خواند. فهرستِ کاملِ فایل‌ها: `docs/FILES-fa.md`.

## این بخش چه می‌کند

همهٔ پیام‌های ورودی از هر کانال (تلگرام، بله، ایتا، روبیکا، واتس‌اپ، پیامک، ویجتِ چتِ سایت، API) از یک دروازه (`ingest.py`) می‌گذرند؛ آداپتورهای هر کانال در `adapters/` هستند و `dispatch.py` کانال را به آداپتور وصل می‌کند.

ربات/نوبتِ انسان (`bot.py`)، SLA و ساعتِ کاری (`sla.py`، `hours.py`)، تیم و تقسیمِ گفتگو (`team.py`)، CRM (مخاطب، بخش، ارسالِ گروهی، پیگیری، نظرسنجی) و وب‌هوک‌های خروجی (`events.py`).

## ساختارِ فایل‌ها

| فایل | کار |
|---|---|
| `admin.py` | ادمینِ صندوقِ ورودی: اتصالِ کانال‌ها، تنظیمات، پروفایلِ عامل، مخاطب‌ها و ارسالِ گروهی. |
| `apps.py` | پیکربندیِ AppConfig این اپ در Django (اپ «inbox»). |
| `bot.py` | چه وقت هوش مصنوعی جواب می‌دهد و چه وقت آدم باید جواب بدهد. |
| `broadcast.py` | ارسالِ گروهی: یک پیام به یک بخشِ مخاطبان در چند کانال، بدونِ آسیب به کسی. |
| `contacts.py` | مخاطب‌ها: یک آدم با هر تعداد کانالی که استفاده کرده است. |
| `demo.py` | «چغر» روی صندوق پیام: پیش‌نویسِ تنظیمات + گفتگوهای آزمایشی (علامت‌دار). |
| `dispatch.py` | چسب میانِ کلیدِ کانالِ یک گفتگو و آداپتوری که می‌تواند با آن حرف بزند. |
| `events.py` | وب‌هوک‌های خروجی: صندوق به سیستم‌های خودِ فروشگاه خبر می‌دهد چه شد (امضا، تلاشِ دوباره). |
| `fakes.py` | سرورهای جعلیِ پلتفرم برای آزمون: HTTP واقعی روی localhost و بدونِ mock. |
| `files.py` | پیوست‌های کانال‌هایی که این اپ دارد، برای جریانِ رسیدِ پرداخت. |
| `followups.py` | پیگیری‌های زمان‌بندی‌شده، یادآوریِ پرداخت و ارسالِ نظرسنجی — در یک اجراکننده. |
| `guides.py` | محتوای صفحه‌های اتصال: هر کانال چه می‌خواهد، گام‌به‌گام و به فارسی. |
| `hours.py` | ساعتِ کاری: یک تعریف که ربات، ساعتِ SLA و رابط مشترکاً استفاده می‌کنند. |
| `ingest.py` | یک دروازه برای هر پیامِ ورودی: وب‌هوک، poller، ویجت، پیامک و API. |
| `models.py` | مدل‌های صندوقِ یکپارچهٔ شبکه‌های اجتماعی (آنچه apps.customers ندارد): اتصال کانال، تنظیمات، پروفایل عامل، مخاطب، بخش، ارسال گروهی، پیگیری و … |
| `norm.py` | یکدست‌سازهای کوچک و کسل‌کننده که باعث می‌شوند دو کانال یک آدم شوند. |
| `owed.py` | «چه کسی منتظرِ جواب است؟»: یک تعریف که همهٔ عددهای صفحه استفاده می‌کنند. |
| `publicurl.py` | نشانیِ عمومی که دنیای بیرون با آن به این سایت می‌رسد (برای وب‌هوک‌ها و لینک‌ها). |
| `replies.py` | هر چیزی که آدم (یا سیستم) در یک گفتگو می‌نویسد: پاسخ، یادداشت، انتقال و بستن. |
| `segments.py` | Segments: a saved question about contacts («مشتریِ دائمی»). |
| `serializers.py` | شکل‌های JSON APIِ صندوق (دیکشنری‌های ساده، در یک جا ساخته می‌شوند). |
| `shared.py` | شمارنده‌ها و پرچم‌هایی که باید در همهٔ پروسه‌های worker یکسان باشند. |
| `signals.py` | کارهایی که باید انجام شود، از هر دری که پیام آمده باشد. |
| `sla.py` | ساعتِ SLA: مشتری تا چه مدت حق دارد منتظرِ آدم بماند. |
| `sms_gateway.py` | پل میانِ صندوقِ یکپارچه و دروازهٔ گوشیِ apps.mobile. |
| `surveys.py` | نظرسنجیِ رضایت پس از بسته‌شدنِ گفتگو. |
| `tasks.py` | تسک‌های Celery صندوق؛ همه امنِ اجرای دوباره و اجرای دیرهنگام‌اند. |
| `team.py` | تیم: چه کسی می‌تواند گفتگو بگیرد، گفتگوی بعدی به که می‌رسد و سرعتِ هر نفر. |
| `urls.py` | مسیرهای URLِ این اپ (به urls اصلی include می‌شود) (اپ «inbox»). استفاده‌کننده‌ها: config/urls.py. |
| `views_channels.py` | صفحه‌های اتصالِ کانال (API) و دروازه‌های ورودیِ پلتفرم‌هایی که به ما POST می‌کنند. |
| `views_conversations.py` | APIِ صندوقِ سه‌ستونه: فهرست، رشته پیام، پاسخ، یادداشت، انتقال، بستن و پیگیری. |
| `views_crm.py` | CRM: مخاطب‌ها، بخش‌ها، ارسال‌های گروهی و پیگیری‌ها. |
| `views_dev.py` | بخشِ توسعه‌دهنده‌ها: وب‌هوک‌های خروجی، API مستند و خودِ APIِ عمومی. |
| `views_team.py` | تیم، حضور (presence)، تنظیمات و عددهایی که سرپرستِ تیم می‌خواند. |
| `views_widget.py` | APIِ عمومیِ ویجتِ چتِ سایت (/api/v1/widget/<کلید>/…) و اسکریپتِ آن. |

زیرپوشه‌ها:

- `adapters/` — 7 فایلِ پایتون
- `docs/` — 0 فایلِ پایتون
- `management/` — 1 فایلِ پایتون
- `widget/` — 0 فایلِ پایتون

## مدل‌های دیتابیس

- `ChannelConnection` — One platform account a store has plugged into the inbox.
- `InboxSettings` — Everything about how a store's inbox behaves, in one row.
- `AgentProfile` — A team member as the inbox sees them.
- `ConversationMeta` — The inbox's bookkeeping for one `customers.Conversation`.
- `MessageMeta` — Who wrote an outgoing message, how fast, and whether it arrived.
- `InternalNote` — A note only the team sees. Never sent, never read by the AI.
- `CannedReply` — پاسخِ آماده (عنوان، میان‌بر، متن، کانال‌ها) برای اپراتورها.
- `Contact` — One real person, however many channels they wrote from.
- `ContactLink` — Which `customers.Customer` rows are this contact (one per channel).
- `Segment` — بخش‌بندیِ مخاطب‌ها با قاعده‌های JSON (یا بخشِ ازپیش‌ساخته).
- `Broadcast` — یک ارسالِ گروهی (متن، کانال‌ها، بخش، وضعیت).
- `BroadcastRecipient` — یک گیرنده در ارسالِ گروهی با وضعیتِ تحویلِ او.
- `FollowUp` — پیگیریِ برنامه‌ریزی‌شده (یادآوری به گفتگو/سفارش در زمانِ مشخص).
- `SatisfactionSurvey` — نظرسنجیِ رضایت بعد از گفتگو (زمان ارسال/پاسخ، امتیاز، توضیح).
- `WebhookEndpoint` — Where we POST inbox events (message.received, conversation.closed ...).
- `WebhookDelivery` — یک تلاشِ تحویلِ رویداد به وب‌هوکِ مشتری (رویداد، بار، وضعیت، شمارِ تلاش).
- `WidgetSession` — One browser tab talking to the site-chat widget.

> تغییرِ مدل یعنی مهاجرت: `cd backend && ../venv/bin/python manage.py makemigrations <app>` سپس `migrate`؛ پیش از مهاجرتِ دیتابیسِ زنده نسخهٔ پشتیبان بگیرید.

## مسیرهای API/صفحه (از urlهای واقعیِ Django)

- `GET / POST /api/v1/inbox/hook/<str:slug>/<str:secret>/` ⇐ HookView
- `GET /api/v1/widget/<str:key>.js` ⇐ ScriptView
- `GET /api/v1/widget/<str:key>/config/` ⇐ ConfigView
- `POST /api/v1/widget/<str:key>/session/` ⇐ SessionView
- `POST /api/v1/widget/<str:key>/send/` ⇐ SendView
- `GET /api/v1/widget/<str:key>/messages/` ⇐ MessagesView
- `GET /api/v1/inbox-api/conversations/` ⇐ ApiConversations
- `GET /api/v1/inbox-api/conversations/<int:pk>/messages/` ⇐ ApiMessages
- `POST /api/v1/inbox-api/conversations/<int:pk>/reply/` ⇐ ApiReply
- `POST /api/v1/inbox-api/messages/` ⇐ ApiInbound
- `GET /api/v1/inbox-api/contacts/` ⇐ ApiContacts
- `POST /api/v1/inbox-api/contacts/upsert/` ⇐ ApiContactUpsert
- `GET /api/v1/inbox-api/segments/` ⇐ ApiSegments
- `POST /api/v1/inbox-api/broadcasts/` ⇐ ApiBroadcastDraft
- `GET /api/v1/stores/<int:store_id>/inbox/v2/` ⇐ ListView
- `GET /api/v1/stores/<int:store_id>/inbox/v2/<int:pk>/` ⇐ ThreadView
- `POST /api/v1/stores/<int:store_id>/inbox/v2/<int:pk>/reply/` ⇐ ReplyView
- `POST /api/v1/stores/<int:store_id>/inbox/v2/<int:pk>/note/` ⇐ NoteView
- `POST /api/v1/stores/<int:store_id>/inbox/v2/<int:pk>/assign/` ⇐ AssignView
- `POST /api/v1/stores/<int:store_id>/inbox/v2/<int:pk>/state/` ⇐ StateView
- `POST /api/v1/stores/<int:store_id>/inbox/v2/<int:pk>/tags/` ⇐ TagsView
- `POST /api/v1/stores/<int:store_id>/inbox/v2/<int:pk>/followup/` ⇐ FollowUpCreateView
- `GET /api/v1/stores/<int:store_id>/inbox/v2/<int:pk>/contact/` ⇐ ConversationContactView
- `GET / POST /api/v1/stores/<int:store_id>/inbox/canned/` ⇐ CannedListView
- `DELETE / PATCH /api/v1/stores/<int:store_id>/inbox/canned/<int:pk>/` ⇐ CannedDetailView
- `GET /api/v1/stores/<int:store_id>/inbox/mentions/` ⇐ MentionsView
- `GET / PATCH /api/v1/stores/<int:store_id>/inbox/settings/` ⇐ SettingsView
- `POST /api/v1/stores/<int:store_id>/inbox/presence/` ⇐ PresenceView
- `GET /api/v1/stores/<int:store_id>/inbox/team/` ⇐ TeamView
- `PATCH /api/v1/stores/<int:store_id>/inbox/team/<str:username>/` ⇐ TeamMemberView
- `GET /api/v1/stores/<int:store_id>/inbox/stats/` ⇐ StatsView
- `GET /api/v1/stores/<int:store_id>/inbox/channels/` ⇐ ChannelsView
- `POST /api/v1/stores/<int:store_id>/inbox/channels/sms/forwarding/` ⇐ SmsForwardingView
- `PUT /api/v1/stores/<int:store_id>/inbox/channels/<str:kind>/` ⇐ ChannelDetailView
- `POST /api/v1/stores/<int:store_id>/inbox/channels/<str:kind>/check/` ⇐ ChannelCheckView
- `POST /api/v1/stores/<int:store_id>/inbox/channels/<str:kind>/webhook/` ⇐ ChannelWebhookView
- `POST /api/v1/stores/<int:store_id>/inbox/channels/<str:kind>/poll/` ⇐ ChannelPollView
- `GET / POST /api/v1/stores/<int:store_id>/inbox/contacts/` ⇐ ContactListView
- `GET / PATCH /api/v1/stores/<int:store_id>/inbox/contacts/<int:pk>/` ⇐ ContactDetailView
- `POST /api/v1/stores/<int:store_id>/inbox/contacts/<int:pk>/merge/` ⇐ ContactMergeView
- `POST /api/v1/stores/<int:store_id>/inbox/customers/<int:customer_id>/unlink/` ⇐ CustomerUnlinkView
- `GET / POST /api/v1/stores/<int:store_id>/inbox/segments/` ⇐ SegmentListView
- `POST /api/v1/stores/<int:store_id>/inbox/segments/preview/` ⇐ SegmentPreviewView
- `DELETE / PATCH /api/v1/stores/<int:store_id>/inbox/segments/<int:pk>/` ⇐ SegmentDetailView
- `GET / POST /api/v1/stores/<int:store_id>/inbox/broadcasts/` ⇐ BroadcastListView
- `DELETE / GET / PATCH /api/v1/stores/<int:store_id>/inbox/broadcasts/<int:pk>/` ⇐ BroadcastDetailView
- `GET /api/v1/stores/<int:store_id>/inbox/broadcasts/<int:pk>/preview/` ⇐ BroadcastPreviewView
- `POST /api/v1/stores/<int:store_id>/inbox/broadcasts/<int:pk>/<str:action>/` ⇐ BroadcastActionView
- `GET /api/v1/stores/<int:store_id>/inbox/followups/` ⇐ FollowUpListView
- `DELETE /api/v1/stores/<int:store_id>/inbox/followups/<int:pk>/` ⇐ FollowUpDetailView
- `GET / POST /api/v1/stores/<int:store_id>/inbox/dev/webhooks/` ⇐ WebhookListView
- `DELETE / GET / PATCH /api/v1/stores/<int:store_id>/inbox/dev/webhooks/<int:pk>/` ⇐ WebhookDetailView
- `POST /api/v1/stores/<int:store_id>/inbox/dev/webhooks/<int:pk>/test/` ⇐ WebhookTestView
- `GET /api/v1/stores/<int:store_id>/inbox/dev/docs/` ⇐ ApiDocsView

## کارهای پس‌زمینه (Celery)

- تسک `poll_channels` در `tasks.py`
- تسک `sla_tick` در `tasks.py`
- تسک `followups_tick` در `tasks.py`
- تسک `broadcast_tick` در `tasks.py`
- تسک `deliver_webhooks` در `tasks.py`
- تسک `health_sweep` در `tasks.py`
- تسک `answer_conversation` در `tasks.py`

## دستورهای manage.py

- `python manage.py seed_inbox_demo` — دستورِ manage.py seed_inbox_demo: تنظیمِ پیش‌نویسِ صندوق با گفتگوهای آزمایشیِ علامت‌دار.

## وابستگی به اپ‌های دیگر

از این اپ‌ها import می‌کند (تعدادِ importها): `customers` (31)، `stores` (10)، `mobile` (10)، `egress` (2)، `common` (2)، `api_platform` (2).

## آزمون‌ها

15 فایلِ آزمون: `tests_adapters.py`، `tests_api.py`، `tests_base.py`، `tests_bot.py`، `tests_core.py`، `tests_crm.py`، `tests_demo.py`، `tests_dev.py`، `tests_files.py`، `tests_fixes.py`، `tests_fixes2.py`، `tests_followups.py` (+3).

اجرا:

```
cd backend && ../venv/bin/python -X utf8 manage.py test apps.inbox --noinput
```

(روی سرور، کارهای سنگین با `flock -w 3600 /root/nm-heavy.lock <دستور>` پشتِ هم اجرا شوند.)

## اگر خواستید X را عوض کنید ⇐ این فایل‌ها

- **کانالِ پیام‌رسانِ تازه** ⇐ adapters/<کانال>.py (بر پایهٔ adapters/base.py) + ثبت در dispatch.py + راهنما در guides.py
- **قاعدهٔ جواب دادنِ ربات** ⇐ bot.py
- **SLA/ساعتِ کاری** ⇐ sla.py و hours.py
- **API** ⇐ views_*.py و urls.py

## قراردادِ مستندسازی

هر فایل یک docstring ماژول (کارِ فایل، اجزای اصلی، چه کسی آن را صدا می‌زند) و هر کلاس/تابع یک docstring (کار، ورودی/خروجی، اثرِ جانبی) دارد. اگر کدی را عوض کردید، docstringِ همان تابع را هم به‌روز کنید. بررسیِ اینکه یک تغییرِ مستندسازی «فقط کامنت» بوده: `python tools/check_comments_only.py`.
