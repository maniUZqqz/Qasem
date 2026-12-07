# فروشگاه‌ها

> مسیر: `backend/apps/stores/` — این فایل را برای توسعه‌دهنده‌ای نوشته‌ایم که قرار است بدونِ Claude کد را بفهمد و عوض کند.

فروشگاه (`Store`)، پروفایلِ برند (`StoreProfile`)، عضویتِ همکاران با نقش (`Membership`)، سطحِ دسترسی (`access.py`)، تنظیماتِ «کارمندِ فروش» (`agent_settings.py`)، اتوماسیونِ محتوا (`content_automation.py`) و راهنمای شروعِ کار (`onboarding.py`).

## فایل‌ها

| فایل | کارش |
|---|---|
| `__init__.py` | اپِ «فروشگاه‌ها»: فروشگاه (Store)، پروفایلِ برند (StoreProfile)، عضویتِ همکاران با نقش (Membership)، سطحِ دسترسی (access.py)، تنظیماتِ «کارمندِ فروش» و اتوماسیونِ محتوا، و راهنمای شروعِ کار (onboarding). |
| `access.py` | «چه کسی در یک فروشگاه چه کاری می‌تواند بکند»: نقش‌ها (`Role`: مالک، مدیر، بازاریاب، محتوا، پشتیبان، بیننده) و کارها (BILLING، MEMBERS، SETTINGS، PRODUCTS، CONTENT، …). |
| `admin.py` | ثبتِ مدل‌های اپِ `stores` در ادمینِ جنگو (ستون‌ها، فیلتر، جست‌وجو، اقدام‌ها): StoreProfileInline، ContentAutomationInline، StoreAdmin. |
| `agent_settings.py` | تنظیماتِ «لحنِ کارمندِ فروش» برای هر فروشگاه: مدلِ `SalesAgentSettings` (لحن، لحنِ سفارشی، عبارت‌های ممنوع و …)، تابعِ `settings_for(store)` (ردیفِ تنظیمات را می‌دهد/می‌سازد) و `violations` (کدام عبارتِ ممنوعه در پاسخِ AI آمده… |
| `apps.py` | پیکربندیِ اپِ جنگوی `stores` (نام، نامِ فارسی، و راه‌اندازیِ اولیه در `ready`). |
| `content_automation.py` | تنظیماتِ «اتوماسیونِ محتوا» (چقدر کارِ محتوا بدونِ درخواست انجام شود): مدلِ `ContentAutomation` (حالتِ اجرا، روزهای انتشار، تأیید، حالتِ تصویر، طولِ ویدیو) و `automation_for(store)`. |
| `brand_packs.py` | «بستهٔ برند» (۱۴۰۵/۰۹/۱۶): رفتارِ ویژهٔ یک برند با ستونِ `Store.brand_pack` (فقط کارکنان در ادمین) انتخاب می‌شود، نه با نامِ فروشگاه؛ `PACKS`، `pack_key`، `has_pack`، `pack_info`، `stores_with_pack`، `design_sample_info`. |
| `tests_brand_packs.py` | آزمونِ بستهٔ برند و نگهبانِ «کدِ عمومی نامِ فروشگاه یا شناسهٔ ثابت نمی‌خواند». |
| `brand.py` | نامِ نمایشیِ فارسیِ برند (`display_name`): `Store.brand_name_fa`، وگرنه املای تلفظِ ساده، وگرنه خودِ نام. |
| `brand_sync.py` | جایگزینیِ نامِ لاتینِ برند با فارسی در متن‌های ذخیره‌شدهٔ پیش‌نویس (توضیحِ محصول، دانشِ برند، پاسخِ آماده، ارسالِ گروهیِ پیش‌نویس، کارتِ کمپین، ایده، عنوانِ عکس)؛ از گامِ `brand` و پس از تغییرِ `brand_name_fa` در API. |
| `tests_brand.py` | آزمون‌های نامِ فارسیِ برند. |
| `tests_brand_sync.py` | آزمون‌های `brand_sync` و همگام‌سازی پس از ویرایشِ نام. |
| `models.py` | مدل‌های دیتابیسِ اپِ `stores`: Store، StoreProfile، Membership. |
| `onboarding.py` | «این فروشگاه هنوز چه کم دارد؟»: فهرستِ گام‌های شروعِ کار که هر کدام از روی دیتابیس جواب داده می‌شود (نه یک تورِ ثابت). |
| `serializers.py` | سریالایزرهای DRF اپِ `stores` (تبدیلِ مدل ⇄ JSON و اعتبارسنجیِ ورودی): StoreProfileSerializer، StoreSerializer. |
| `tests.py` | آزمون‌های «stores» — موضوع: عمومی (5 آزمون در 1 کلاس). |
| `tests_access.py` | آزمون‌های «stores» — موضوع: access (35 آزمون در 5 کلاس). |
| `tests_agent_flagship.py` | آزمون‌های «stores» — موضوع: agent flagship (3 آزمون در 1 کلاس). |
| `tests_agent_settings.py` | آزمون‌های «stores» — موضوع: agent settings (23 آزمون در 5 کلاس). |
| `tests_automation.py` | آزمون‌های «stores» — موضوع: automation (18 آزمون در 4 کلاس). |
| `tests_connections.py` | آزمون‌های «stores» — موضوع: connections (9 آزمون در 1 کلاس). |
| `tests_connections_shared.py` | آزمون‌های «stores» — موضوع: connections shared (9 آزمون در 4 کلاس). |
| `tests_onboarding.py` | آزمون‌های «stores» — موضوع: onboarding (19 آزمون در 2 کلاس). |
| `urls.py` | مسیرهای `/api/v1/stores/…`: روترِ `StoreViewSet` (فهرست/ساخت/پروفایل) به‌علاوهٔ مسیرهای اتوماسیونِ محتوا، اتصال‌ها (حساب‌های اجتماعی)، اعضا، تنظیماتِ کارمندِ فروش و راهنمای شروع. |
| `views.py` | ویوهای اصلیِ فروشگاه: `StoreViewSet` (فهرست و ساخت و ویرایش و حذفِ فروشگاه‌هایی که کاربر به آن‌ها دسترسی دارد + `profile`). |
| `views_automation.py` | API تنظیماتِ «اتوماسیونِ محتوا» (`StoreContentAutomationView`): GET مقدارها + گزینه‌ها با برچسبِ فارسی، ترتیبِ روزهای هفته و محصولاتِ فروشگاه؛ PATCH ذخیره با اعتبارسنجی. |
| `views_connections.py` | API «اتصال‌ها»: توکن NovinHub و ربات تلگرامِ فروشگاه، شناسهٔ حساب‌های اینستاگرام، لینک‌های شبکه‌های اجتماعی و وضعیتِ کانال‌های صندوقِ ورودی (`StoreConnectionsView`). |
| `views_members.py` | مدیریتِ همکاران و تنظیماتِ فروشگاه: اعضا (`StoreMembersView` افزودن/فهرست، `StoreMemberView` تغییرِ نقش/حذف)، تنظیماتِ کارمندِ فروش (`StoreAgentSettingsView`) و راهنمای شروع (`StoreOnboardingView`). |
| `migrations/` | 14 فایلِ مهاجرتِ دیتابیس؛ با `makemigrations` ساخته می‌شوند و دستی ویرایش نمی‌شوند |

## اگر خواستید X را عوض کنید ⇒ این فایل‌ها

- **نامِ فارسیِ برند در متن‌های فارسی** ⇒ `brand.py` + فیلدِ `Store.brand_name_fa` (پنل: «پروفایل برند»)
- **رفتارِ ویژهٔ یک برندِ مشخص (نمونهٔ آمادهٔ طراحی، واقعیت‌های تأییدشده، شعار …)** ⇒ `brand_packs.py` (داده) + فیلدِ `Store.brand_pack` در ادمین؛ هرگز با «نامِ فروشگاه شامل …» در کد

- **نقش یا سطحِ دسترسیِ تازه** ⇒ `access.py` ⇒ `Role` و ثابت‌های کار
- **قاعدهٔ لحنِ کارمندِ فروش** ⇒ `agent_settings.py`
- **گامِ تازه در راهنمای شروع** ⇒ `onboarding.py`

## ارتباط با بقیه

همهٔ اپ‌های دیگر دسترسی را از `apps.stores.access.get_store` می‌گیرند.

## قراردادِ کد

- بالای هر فایل یک docstringِ فارسی می‌گوید فایل چه می‌کند؛ هر تابع/کلاس هم docstring دارد (ورودی، خروجی، اثرِ جانبی).
- مهاجرت‌ها (`migrations/`) فقط یک سرفایلِ کوتاه دارند.
- برای اطمینان از اینکه فقط کامنت عوض شده: `python tools/check_comments_only.py` (از ریشهٔ مخزن).
