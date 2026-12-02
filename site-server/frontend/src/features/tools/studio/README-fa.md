# سایت‌ساز (استودیو) — `frontend/src/features/tools/studio`

سایت‌سازِ جنگو-محور: پروژه، اپ/مدل/ویو/نشانی، فرانتِ سه‌بخشی، ویرایشگرِ دیداری (`builder/`)، انتشار (`hosting/`)، هوش مصنوعی و منبع‌های طراحی (apps/projects).

## فایل‌ها

| فایل | کار |
|---|---|
| `AiBox.tsx` | کادرِ «با هوشِ مصنوعی عوض کن» روی صفحه/بخشِ مشترک/قالبِ ویو (یک درخواست به پیشنهاددهنده). |
| `AiHomePage.tsx` | خانهٔ هوشِ مصنوعیِ هر پروژهٔ سایت‌ساز: ساختِ فرانت، دستیارِ مدل و فهرستِ پیشنهادها. |
| `AiProposalPage.tsx` | صفحهٔ یک پیشنهادِ هوش مصنوعی: «قبل/بعد» همهٔ تغییرها و تأیید/ردِ دسته‌جمعی. |
| `AiSettingsPage.tsx` | تنظیماتِ هوشِ مصنوعیِ سایت‌ساز: سرویس، نشانی، کلید، مدل. |
| `AppDetailPage.tsx` | صفحهٔ یک اپِ جنگو در پروژه: مدل‌ها، ویوها، نشانی‌ها، کد و مشخصات. |
| `BackendPage.tsx` | «بک‌اندِ گرافیکی»: اپ‌ها و مدل‌های پروژه. |
| `C21stBrowser.tsx` | مرورگرِ کاتالوگِ 21st.dev (فهرستِ عمومی با رعایتِ robots) و نشانِ ایستا/تعاملی. |
| `DesignPicker.tsx` | «حالتِ AI»: انتخابِ سبکِ طراحی و سنجاق‌کردنِ قطعه‌ها برای پیشنهادِ هوش مصنوعی. |
| `DesignSourcesPage.tsx` | «منبع‌های طراحی»: مخزنِ ui-ux-pro-max-skill (MIT) و خطِ لولهٔ 21st. |
| `ErDiagram.tsx` | نمودارِ مدل‌ها و رابطه‌ها (هر اپ یک ستون، هر مدل یک جدول). |
| `FieldEditPage.tsx` | ویرایشِ یک فیلدِ مدل. |
| `FieldForm.tsx` | فرمِ مشترکِ افزودن/ویرایشِ فیلد (`FieldForm`، `emptyField`، `fromField`). |
| `FilesPage.tsx` | فایل‌های پروژه: کدِ واقعیِ جنگو (همان که در ZIP می‌آید). |
| `FrontendPage.tsx` | فرانتِ سه‌بخشی: صفحه‌ها و بخش‌های مشترک. |
| `HistoryPage.tsx` | تاریخچهٔ نسخه‌های پروژه (Git) و دیدنِ هر نسخه. |
| `ImportPage.tsx` | واردکردنِ پروژهٔ جنگوی موجود (ZIP یا پوشه روی سرور). |
| `ImportReportPage.tsx` | گزارشِ سازگاریِ پروژهٔ واردشده و محیطِ اجرا (وابستگی‌ها). |
| `ModelEditPage.tsx` | ویرایشِ مدل: فیلدها، مشخصات، ادمین، کد و ویوها. |
| `PageEditPage.tsx` | ویرایشِ یک صفحه (بدنه + CSS) یا قالبِ واردشده، با بررسیِ رفت‌وبرگشتِ ویرایشگرِ دیداری. |
| `PreviewPage.tsx` | پیش‌نمایشِ زندهٔ پروژه روی پورتِ جدا. |
| `ProjectCreatePage.tsx` | ساختِ پروژه: نام و نوعِ سایت؛ بقیه را ویرایشگرِ دیداری می‌پرسد. |
| `ProjectDetailPage.tsx` | نمای کلیِ پروژه و اقدام‌ها (مهاجرت، ساخت، …). |
| `ProjectListPage.tsx` | فهرستِ پروژه‌ها — صفحهٔ اولِ سایت‌ساز. |
| `QuickEditPage.tsx` | ویرایشِ درجای متن و عکسِ قالب‌های کدی (پروژهٔ واردشده). |
| `RouteEditPage.tsx` | ویرایشِ یک نشانی (route). |
| `RoutesPage.tsx` | نقشهٔ کاملِ نشانی‌های سایت و افزودنِ نشانی. |
| `SettingsPage.tsx` | تنظیماتِ پروژه — `settings.py` ِ گرافیکی. |
| `SharedEditPage.tsx` | ویرایشِ هدر/فوتر/CSSِ مشترک. |
| `ViewEditPage.tsx` | ویرایشِ ویو: رفتار، قالب، CSS، پیش‌نمایش و کد. |
| `api.ts` | کمک‌تابع‌های مشترکِ صفحه‌های سایت‌ساز: نشانیِ پایه، خطا، تاریخ. |
| `c21st.css` | سبکِ مرورگرِ 21st. |
| `common.tsx` | تکه‌های مشترکِ صفحه‌های سایت‌ساز: `statusTone`، `Loading`، `SectionHead` و … |
| `designsrc.css` | سبکِ صفحهٔ منبع‌های طراحی. |
| `index.tsx` | مسیرهای سایت‌ساز زیرِ `/tools/studio/*` در قابِ پنل. |
| `shell.tsx` | قابِ سایت‌ساز (`StudioShell`، `ProjectShell`) و Context ِ `useProject`. |
| `types.ts` | نوع‌های API ِ استودیو/سایت‌ساز (`/api/v1/studio/…`). |
| `visualEntry.tsx` | نشانیِ ورود به ویرایشگرِ دیداریِ یک صفحه (`openVisual`، `VisualCta`). |

## زیرپوشه‌ها

- `builder/` — ویرایشگرِ دیداریِ سایت‌ساز (جزئیات: `builder/README-fa.md`)
- `hosting/` — انتشار روی اینترنت (جزئیات: `hosting/README-fa.md`)

## API های بک‌اند که این پوشه صدا می‌زند (نمونه)

- `POST /studio/projects/{}/{}`
- `GET /studio/projects/{}/ai/`
- `POST /studio/projects/{}/ai/`
- `GET /studio/projects/{}/ai/proposals/{}/`
- `GET /studio/projects/{}/ai/proposals/{}/status/`
- `POST /studio/projects/{}/ai/proposals/{}/retry/`
- `POST /studio/projects/{}/ai/proposals/{}/{}/`
- `GET /studio/ai/settings/`
- `POST /studio/ai/settings/`
- `POST /studio/ai/settings/test/`

> نکته: این فایل با توضیحِ هر فایل در `docs/FILES-fa.md` و معماریِ کلی در `docs/ARCHITECTURE-fa.md` هماهنگ است. همهٔ تغییرِ این دستهٔ مستندسازی «فقط کامنت» بوده و با `tools/check_comments_only.py` اثبات شده است.
