# تولید محتوا — `frontend/src/features/content`

هستهٔ «تولید محتوا»: استودیوی تصویر/کپشن/ویدیو، صفِ تولید، بانکِ ایده، ماسکوت، موشن، چندزاویه، بازسازیِ یک تکه، تامنیل‌ساز، ادیتورِ عکس و ویدیو (دستی و خودکار).

## فایل‌ها

| فایل | کار |
|---|---|
| `AdvancedModePanel.tsx` | پنلِ «حالتِ تولیدِ پیشرفته» (§25) با وارسیِ آمادگیِ محصول (`/products/{id}/readiness/`). |
| `AutomationSettings.tsx` | تنظیماتِ اتوماسیون و زمان‌بندیِ تولیدِ محتوا (`/stores/{id}/content-automation/`). |
| `CaptionsPanel.tsx` | پنلِ کپشن‌ها و هشتگ‌های اینستاگرام برای محصول. |
| `ContentStudioPage.tsx` | صفحهٔ «تولید محتوا» — اصلی‌ترین صفحه با چهار بخشِ تصویر، کپشن، ویدیو و … |
| `CutsPanel.tsx` | «یک ویدیو، چند خروجی» (بند ۱۰): برش‌های مختلفِ یک فیلمنامه (`/video-scripts/{id}/cuts/`). |
| `ImageStudioPanel.tsx` | پنلِ استودیوی تصویرِ محصول (`/products/{id}/image-studio/`). |
| `MusicLibrary.tsx` | کتابخانهٔ موسیقیِ آزادِ قابل‌استفاده برای فروشگاه (§7). |
| `ProductionQueuePage.tsx` | «صفِ تولید»: همهٔ کارهای هوش مصنوعیِ فروشگاه در یک جا با لغو/تلاشِ دوباره. |
| `RealPhotoPanel.tsx` | «عکسِ واقعی را آخرِ ویدیو بگذار» (`/stores/{id}/video-scripts/{id}/real-photo/`). |
| `SceneSoundCell.tsx` | سلولِ صدای یک صحنه: صدای محیط و افکت‌ها؛ سه حالت برای هر نیمه. |
| `SubtitleMusicPanel.tsx` | پنلِ زیرنویس و موسیقیِ یک فیلمنامه (`null` = پیروی از پیش‌فرضِ فروشگاه). |
| `ToolPicker.tsx` | افزودنِ دستیِ یک ابزارِ تدوین (حذفِ نویز، برش، واترمارک …) از فهرستِ ابزارهای سرور. |
| `VideoEditorPage.tsx` | صفحهٔ ویرایشگرِ ویدیو: فهرستِ ویدیوها و تدوینِ خودکار/با دستور/دستی (`/stores/{id}/videos/…`). |
| `VideoStudioPanel.tsx` | پنلِ استودیوی ویدیوی محصول: فیلمنامه، صحنه‌ها، صدا و ساخت. |

## زیرپوشه‌ها

- `ideas/` — بانکِ ایده (جزئیات: `ideas/README-fa.md`)
- `mascot/` — ماسکوتِ برند (جزئیات: `mascot/README-fa.md`)
- `motion/` — استودیوی موشن (جزئیات: `motion/README-fa.md`)
- `multiangle/` — چندزاویه (جزئیات: `multiangle/README-fa.md`)
- `photo/` — ادیتورِ عکس (جزئیات: `photo/README-fa.md`)
- `regen/` — بازسازیِ یک تکه (جزئیات: `regen/README-fa.md`)
- `thumbs/` — تامنیل‌ساز (جزئیات: `thumbs/README-fa.md`)
- `video/` — ادیتورِ ویدیو (جزئیات: `video/README-fa.md`)

## API های بک‌اند که این پوشه صدا می‌زند (نمونه)

- `GET /products/{}/readiness/?kind={}`
- `GET /stores/{}/content-automation/`
- `PATCH /stores/{}/content-automation/`
- `GET /products/{}/captions/`
- `GET /products/{}/image-studio/`
- `GET /products/{}/video-script/`
- `POST /products/{}/captions/`
- `PATCH /products/{}/captions/{}/`
- `GET /video-scripts/{}/cuts/`
- `POST /video-scripts/{}/cuts/`

## اگر خواستید چیزی را عوض کنید

- ادیتورِ ویدیو ⇐ `video/` (دستی: `video/manual/`)
- ادیتورِ عکس ⇐ `photo/` (حرفه‌ای: `photo/pro/`)

> نکته: این فایل با توضیحِ هر فایل در `docs/FILES-fa.md` و معماریِ کلی در `docs/ARCHITECTURE-fa.md` هماهنگ است. همهٔ تغییرِ این دستهٔ مستندسازی «فقط کامنت» بوده و با `tools/check_comments_only.py` اثبات شده است.
