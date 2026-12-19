# فروشگاه — `frontend/src/features/stores`

داشبوردِ فروشگاه‌ها و زیرصفحه‌ها: محصولات، تیم، برند، ایجنتِ فروش، داده، صدا/کلون، اتصال‌ها، کلیدهای API، رقبا و روندها.

## فایل‌ها

| فایل | کار |
|---|---|
| `ApiKeysPage.tsx` | کلیدهای API ِ فروشگاه و مصرف (`/stores/{id}/api-keys/`) با نمونهٔ cURL قابل‌کپی. |
| `CompetitorsPage.tsx` | رقبا و قیمت‌ها: ورودِ دستی یا «یافتنِ خودکارِ رقبا». |
| `ConnectionsPage.tsx` | اتصالِ شبکه‌های اجتماعی (توکن نوین‌هاب، حساب‌ها، لینک‌ها) `/stores/{id}/connections/`. |
| `DashboardPage.tsx` | داشبوردِ فروشگاه‌ها: فهرست/ساختِ فروشگاه و اشتراک. |
| `InboxPage.tsx` | صندوقِ پیامِ قدیمیِ فروشگاه (قبل از صندوقِ یکپارچه) با تلاشِ دوباره برای پیام‌های بی‌پاسخ. |
| `InstagramTrends.tsx` | روندهای اینستاگرام: اسکن، موضوع‌ها و ذخیره در بانکِ ایده. |
| `OpportunitiesPage.tsx` | «چه کاری بکنم که بیشتر بفروشم؟» و اعدادِ پشتِ هر پاسخ (`/stores/{id}/opportunities/`, `/profit/`). |
| `SiteImportCard.tsx` | کارتِ «ساخت فروشگاه از روی سایت» در داشبورد: نشانی ⇒ پیشرفتِ ورود ⇒ شمارنده‌ها و «چه نبود» (`/site-import/`). |
| `StoreAgentPage.tsx` | صفحهٔ قوانینِ ایجنتِ فروش (لحن، همیشه بگو، هرگز نگو، اجازهٔ تخفیف). |
| `BrandToneCard.tsx` | کارتِ «لحنِ پیش‌فرضِ صدا» در پروفایلِ برند: همان لحنِ پیش‌فرضِ «صدا و گوینده» (`StoreProfile.voice_profile.tone*`)؛ بشنو + ذخیره (فقط فیلدهای لحن عوض می‌شود). |
| `StoreBrandPage.tsx` | پروفایلِ برند: لحن، قوانین و اطلاعاتِ پرداخت (`PATCH /stores/{id}/profile/`) + `BrandToneCard`. |
| `StoreDataPage.tsx` | سیاستِ داده و وضعیتِ موتورهای هوش مصنوعی. |
| `StoreLayout.tsx` | قابِ صفحهٔ فروشگاه با زبانه‌ها و Context ِ `useStore`. |
| `StoreProductsPage.tsx` | محصولاتِ فروشگاه و افزودنِ محصول. |
| `StoreTeamPage.tsx` | اعضای فروشگاه و دعوت (شش نقش). |
| `StoreVoiceClonePage.tsx` | کلونِ صدا: رضایت ⇐ خواندنِ جمله‌ها (ضبط/فایل) ⇐ ساختِ صدای فروشگاه. |
| `StoreVoicePage.tsx` | صدا و گوینده: انتخابِ گوینده و موتورها برای فروشگاه (`/stores/{id}/voice/`). |
| `TrendsPage.tsx` | روندها: وضعیتِ آخرین پرکردن، منطقه‌ها و گروه‌های روند (`/stores/{id}/trends/`). |
| `VoiceTabs.tsx` | زبانه‌های «صدا و گوینده»: گوینده و کلونِ صدا. |

## API های بک‌اند که این پوشه صدا می‌زند (نمونه)

- `GET /stores/{}/api-keys/`
- `GET /stores/{}/api-usage/`
- `POST /stores/{}/api-keys/`
- `DELETE /stores/{}/api-keys/{}/`
- `GET /stores/{}/competitors/`
- `POST /stores/{}/competitors/`
- `DELETE /stores/{}/competitors/{}/`
- `POST /stores/{}/competitors/discover/`
- `POST /stores/{}/competitors/discover/add/`
- `POST /stores/{}/competitors/{}/crawl/`

> نکته: این فایل با توضیحِ هر فایل در `docs/FILES-fa.md` و معماریِ کلی در `docs/ARCHITECTURE-fa.md` هماهنگ است. همهٔ تغییرِ این دستهٔ مستندسازی «فقط کامنت» بوده و با `tools/check_comments_only.py` اثبات شده است.
