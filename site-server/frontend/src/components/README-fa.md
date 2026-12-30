# اجزای مشترکِ پنل — `frontend/src/components`

قابِ اصلی (`Layout.tsx`)، اجزای پایهٔ رابط (`ui.tsx`، `Icon.tsx`، `charts.tsx`) و کارت‌های مشترکی که در چند صفحه می‌آیند (نسخه، صف، مصرف، اعلان‌ها، …).

## فایل‌ها

| فایل | کار |
|---|---|
| `AIStatusCard.tsx` | کارتِ وضعیتِ هوش مصنوعی (نودِ GPU / سرویس‌دهنده‌ها) از `/ai/status/`. |
| `AgentSettingsCard.tsx` | کارتِ تنظیماتِ عاملِ هوشمندِ فروشگاه (لحن، قوانین، روشن/خاموش) با GET/PATCH ِ `/stores/{id}/agent-settings/`. |
| `BeforeAfter.tsx` | مقایسهٔ «قبل/بعد» روی تصویر با لغزنده و اندازه‌گیریِ تغییرات. |
| `CodeField.tsx` | فیلدِ ورودیِ کدِ تخفیف/معرف با بررسیِ زنده (`/codes/check/`). |
| `DataPolicyCard.tsx` | کارتِ سیاستِ داده و حریم خصوصیِ هوش مصنوعیِ فروشگاه (`/stores/{id}/ai-policy/`). |
| `EmbeddingsCard.tsx` | کارتِ وضعیتِ و بازسازیِ embedding های فروشگاه (`/stores/{id}/embeddings/`). |
| `FilePick.tsx` | خانهٔ انتخابِ فایل با دکمهٔ فارسی و نامِ فایل؛ جای `<input type="file">`ِ خامِ مرورگر که نوشته‌اش انگلیسی است. |
| `Icon.tsx` | مجموعهٔ آیکون‌های SVG دست‌ساز پنل و کامپوننتِ `Icon` (جایگزینِ ایموجی). |
| `JobProgress.tsx` | نوارِ پیشرفتِ یک Job (وضعیت، درصد، «در انتظارِ نود»، خطا). |
| `Layout.tsx` | قابِ اصلیِ پنل: نوارِ کناری، منوی ابزارها، انتخابِ فروشگاه، عنوانِ تب و `Outlet` ِ صفحه‌ها. |
| `MembersCard.tsx` | کارتِ اعضای تیمِ فروشگاه (دعوت، نقش، حذف) از `/stores/{id}/members/`. |
| `ModeSwitch.tsx` | کلیدِ «ساده/پیشرفته» ویرایشگرها و هوکِ `useEditorMode` (ذخیره در localStorage). |
| `NotificationsBell.tsx` | زنگِ اعلان‌های هدر (`/notifications/`) با علامت‌زدنِ خوانده‌شده. |
| `NumberField.tsx` | فیلدِ عددیِ فارسی‌پسند (پذیرشِ ارقامِ فارسی/هزارگان، مقدارِ تمیز به والد). |
| `OnboardingCard.tsx` | کارتِ چک‌لیستِ شروعِ کار برای فروشگاهِ تازه (`/stores/{id}/onboarding/`). |
| `QueueBadge.tsx` | نشانِ «تعدادِ کارهای در صف» در هدر (`/compute/queue/summary/`). |
| `QueuedAi.tsx` | نمایشِ کارهای هوش مصنوعی که چون نود خاموش است در صفِ پایدار مانده‌اند (`/compute/deferred/`) و هوکِ `useQueuedAi`. |
| `ReferralCard.tsx` | کارتِ معرفی و نسبت‌دهی (referral/attribution) فروشگاه. |
| `SegmentApproval.tsx` | تأییدِ قطعه‌های ساخته‌شده (ویدیو) پیش از ادامه و تغییرِ حالتِ کار (`/jobs/{id}/approve/`, `/mode/`). |
| `SegmentQualityChip.tsx` | چیپِ کیفیتِ هر قطعهٔ ساخته‌شده: وضعیتِ تولید (در انتظار/در حال تولید/آماده/ناموفق) و حکمِ کیفیت. |
| `SoundDesignCard.tsx` | کارتِ «طراحیِ صدا»: چه کسی روایت را خوانده، چه چیزی زیرِ هر صحنه پخش می‌شود و حکمِ کیفیتِ روایت (عالی/خوب/یک بار گوش بدهید/ضعیف). |
| `SubtitleSwitch.tsx` | کلیدِ سه‌حالتهٔ زیرنویس (طبقِ تصمیمِ فروشگاه / روشن / خاموش) با نمایشِ پاسخِ مؤثر کنارِ کنترل. |
| `ThemeToggle.tsx` | دکمهٔ تغییرِ پوستهٔ روشن/تیره. |
| `UsageWidget.tsx` | ویجتِ مصرف و سهمیهٔ فروشگاه (`/stores/{id}/usage/`). |
| `VersionBadge.tsx` | نشانِ نسخهٔ نرم‌افزار (از `/api/v1/version/`) با راهنمای ساختِ آخرین نسخه. |
| `Workspace.tsx` | قابِ «فضای کارِ دستی» (فتوشاپ‌مانند/پریمیرمانند): نوارِ عنوان و دکمهٔ تمام‌صفحه (Esc می‌بندد). |
| `charts.tsx` | نمودارهای سبکِ SVG (میله‌ای روزانه، کاشیِ آمار، رنگِ سری‌ها). |
| `editors.css` | سبک‌های مشترکِ ویرایشگرها. |
| `fmt.tsx` | قالب‌بندیِ نمایشی: تاریخ/زمانِ فارسی، موجودیِ نامحدود، متنِ غنی. |
| `lazyPage.tsx` | کمکیِ `lazyPage` برای بارگذاریِ تنبل (React.lazy) صفحه‌ها با پیامِ «در حال بارگیری». |
| `numberInput.ts` | تبدیلِ ارقام (فارسی⇄لاتین) و پاک‌سازیِ عددِ تایپ‌شده برای فیلدهای عددی. |
| `productErrors.ts` | ترجمهٔ خطاهای API ِ محصول به پیامِ فارسی. |
| `queue-badge.css` | سبکِ نشانِ صف. |
| `ui.tsx` | اجزای پایهٔ رابط: Button، Input، TextArea، Select، Field، Spinner، Badge، Card و … (پایهٔ طراحیِ پنل). |
| `version-badge.css` | سبکِ نشانِ نسخه. |
| `versionInfo.ts` | منطقِ خالصِ نسخهٔ نرم‌افزار (تجزیهٔ `build.json`، قالبِ زمانِ ساخت، متنِ راهنما) بدونِ React. |

## API های بک‌اند که این پوشه صدا می‌زند (نمونه)

- `GET /ai/status/`
- `GET /stores/{}/agent-settings/`
- `PATCH /stores/{}/agent-settings/`
- `POST /api/v1/codes/check/`
- `GET /stores/{}/ai-policy/`
- `PATCH /stores/{}/ai-policy/`
- `GET /stores/{}/embeddings/`
- `POST /stores/{}/embeddings/rebuild/`
- `GET /stores/`
- `GET /stores/{}/members/`

## اگر خواستید چیزی را عوض کنید

- منوی کناری/قاب ⇐ `Layout.tsx`
- دکمه/ورودی/کارتِ پایه ⇐ `ui.tsx`
- آیکونِ تازه ⇐ `Icon.tsx`

> نکته: این فایل با توضیحِ هر فایل در `docs/FILES-fa.md` و معماریِ کلی در `docs/ARCHITECTURE-fa.md` هماهنگ است. همهٔ تغییرِ این دستهٔ مستندسازی «فقط کامنت» بوده و با `tools/check_comments_only.py` اثبات شده است.
