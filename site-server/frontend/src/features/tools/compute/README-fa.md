# سرورهای پردازش — `frontend/src/features/tools/compute`

مدیریتِ نودهای GPU: فهرست، صف، گزارش، خودآزمون، دانلودِ مدل‌ها و برنامهٔ زمانیِ پردازش (apps/compute). فایل‌های `model.ts`/`schedule.ts` منطقِ خالص (آزمون‌پذیر بدونِ مرورگر)اند.

## فایل‌ها

| فایل | کار |
|---|---|
| `AutoModelsCard.tsx` | کارتِ «دانلودِ خودکارِ مدل‌ها»: مدل‌های موردنیازِ قابلیت‌های روشنِ پنل خودشان روی سرورِ پردازش می‌آیند (`/compute/models/auto/`). |
| `faDigits.ts` | رقم‌های فارسی در متنِ دیده‌شده (همتای `backend/apps/compute/digits.py`): عدد، اعشار و ساعت فارسی می‌شود؛ نسخه، نشانی و نامِ مدل نه. |
| `CapabilityPills.tsx` | قرص‌های توانایی‌های هر سرورِ پردازش در ردیفِ «سرورها» (فقط برچسبِ فارسیِ مجاز). |
| `DownloadSchedule.tsx` | کارتِ «زمان‌بندیِ دانلود»: تنظیمِ کلیِ زمانِ دانلودِ مدل‌ها (`/compute/settings/`). |
| `DownloadWhen.tsx` | انتخابگرِ «زمانِ دانلود» (طبقِ تنظیمِ کلی/الان/زمان‌بندی) کنارِ هر دکمهٔ دانلود و هوکِ `useDownloadSettings`. |
| `ModelsPage.tsx` | صفحهٔ «دانلودِ مدل‌ها»: یک جا برای همهٔ مدل‌های هوش مصنوعیِ سرورِ پردازش، و کارتِ ورودیِ آن (`ModelsEntryCard`). |
| `NodeCommands.tsx` | «دستورها»ی یک سرورِ پردازش: به‌روزرسانی، راه‌اندازیِ دوباره، ساختِ ویرایشگرها، وضعیت و لاگ (`/compute/nodes/{id}/commands/`). |
| `NodeModelsCard.tsx` | «مدل‌های سرورِ پردازش»: بسته‌های دانلودیِ ComfyUI/Hugging Face (تصویر، ویدیو، صدا، …) با دکمهٔ دانلود. |
| `OllamaModelsCard.tsx` | «مدل‌های متن و بینایی (Ollama)»: دانلود/لغوِ مدل‌ها (`/ai/models/pull/`). |
| `OpsStatus.tsx` | دو کارتِ «عملیاتِ سرور» (فقط کارکنان): آخرین بکاپ (`BackupLine`) و آزمون‌های شبانه (`SiteTestsCard`). |
| `capabilities.css` | سبکِ قرص‌های توانایی. |
| `capabilities.ts` | منطقِ خالصِ نمایشِ توانایی‌های سرورِ پردازش (بدونِ React): برچسب‌ها و ردیف‌های فنی. |
| `index.tsx` | صفحهٔ «سرورهای پردازش» (GPU بی‌IP ثابت): فهرست و وضعیتِ نودها، ثبتِ سرورِ تازه، تنظیمات، دستورها و مدل‌ها. |
| `NodeNowCard.tsx` | کارتِ «الان» ِ هر سرورِ پردازش (دکمهٔ «الان»؛ عاملِ ۲٫۴۵): کارهای در حالِ اجرا و «برای چه»، دانلودها، اتصال‌های راه‌دور، منابع، مدل‌ها، برنامه‌ها، صفِ انتظار و همان کنترل‌های صفحهٔ محلی (هر کدام با تأیید)؛ `GET/POST /compute/nodes/{}/now/`. |
| `nodeModels.ts` | منطقِ خالصِ صفحهٔ «دانلودِ مدل‌ها» و کارتِ مدل‌های سرور: وضعیتِ بسته، مجوز، جاشدنِ VRAM. |
| `ops-status.css` | سبکِ کارت‌های عملیاتِ سرور. |
| `opsModel.ts` | منطقِ خالصِ نمایشِ «بکاپِ شبانه» و «آزمون‌های شبانهٔ سایت». |
| `schedule.ts` | منطقِ خالصِ «زمان‌بندیِ دانلود» (بازه‌ها به وقتِ تهران). |
| `useModelsListing.ts` | هوکِ `GET /compute/models/`: بسته‌های هر سرور + مدل‌های Ollama + تنظیمِ دانلودِ خودکار در یک درخواست. |

## زیرپوشه‌ها

- `queue/` — صفِ پردازش (جزئیات: `queue/README-fa.md`)
- `report/` — گزارشِ سرورهای پردازش (جزئیات: `report/README-fa.md`)
- `selftest/` — خودآزمونِ نود (جزئیات: `selftest/README-fa.md`)
- `rules/` — برنامهٔ زمانیِ پردازش و پیشرفتِ روشن‌شدنِ سرور (جزئیات: `rules/README-fa.md`؛ جایگزینِ پوشهٔ `tonight/` که برداشته شد)

## API های بک‌اند که این پوشه صدا می‌زند (نمونه)

- `POST /compute/models/auto/`
- `GET /compute/settings/`
- `POST /compute/settings/`
- `GET /compute/nodes/{}/now/` و `POST /compute/nodes/{}/now/` (کارتِ «الان»)
- `GET /compute/nodes/{}/commands/`
- `POST /compute/nodes/{}/commands/`
- `POST /compute/nodes/{}/models/download/`
- `POST /ai/models/pull/`
- `POST /ai/models/pull/cancel/`
- `GET /compute/ops/`
- `GET /compute/nodes/`

> نکته: این فایل با توضیحِ هر فایل در `docs/FILES-fa.md` و معماریِ کلی در `docs/ARCHITECTURE-fa.md` هماهنگ است. همهٔ تغییرِ این دستهٔ مستندسازی «فقط کامنت» بوده و با `tools/check_comments_only.py` اثبات شده است.

## زبانهٔ «برنامهٔ زمانیِ پردازش» (۱۴۰۵/۰۹/۱۵)

- `rules/` صفحهٔ `/tools/compute/schedule` است (جایگزینِ صفحهٔ یک‌شبهٔ «امشب»؛ پوشهٔ `tonight/` برداشته شد). `ComputeTabs.tsx` نوارِ زبانه‌های بخشِ پردازش است و `App.tsx` هر صفحه را با `ComputeFrame` می‌پوشاند.
- `schedule.ts` و `DownloadSchedule.tsx` حالتِ «فقط دستی» را هم دارند (پیش‌فرضِ دانلود)؛ ریزِ زمان‌بندی (امشب، فردا شب، تاریخ، بیکار) در `rules/` است.


## NodeHealth.tsx (۱۴۰۵/۰۹/۲۹)

- نوارِ «سلامتِ سرورِ پردازش» زیرِ نوارهای حافظهٔ هر گره: دما و مصرفِ کارت، فضای آزادِ C: و درایوِ داده، هشدارهای فارسی (خاموشِ بیش از ۱۰ دقیقه، C: ِ کم، کارتِ داغ)، نوع‌هایی که گره فعلاً نمی‌گیرد و هشدارِ Ollama ِ بیرونی. داده: `health` ِ `GET /compute/nodes/` (`backend/apps/compute/node_health.py`).
