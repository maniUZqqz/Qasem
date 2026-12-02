# تدوینِ خودکار — `frontend/src/features/content/video/autoedit`

اجزا و منطقِ تدوینِ خودکار: ظاهرِ زیرنویس، زبان، بازبینیِ مکث‌ها و چند سایز.

## فایل‌ها

| فایل | کار |
|---|---|
| `CaptionLook.tsx` | انتخابگرِ «ظاهرِ زیرنویس» (هفت ظاهرِ آماده). |
| `CaptionMode.tsx` | انتخابِ «زیرنویس: داخلِ تصویر / فایلِ جدا». |
| `LookCompare.tsx` | «قبل/بعد» نور و رنگِ خودکار. |
| `PolishStatus.tsx` | وضعیتِ «تدوینِ حرفه‌ای» از صف تا خروجی. |
| `SilenceReview.tsx` | «این مکث را سناریو خواسته؟» — بازبینیِ مکث‌ها. |
| `SizesPanel.tsx` | «چند سایز با یک کلیک» برای ریلز/استوری/پست/یوتیوب. |
| `SpeechLanguage.tsx` | انتخابِ «زبانِ گفتار» (فارسی/English/تشخیصِ خودکار). |
| `api.ts` | API ِ تدوینِ خودکار: مکث‌ها و اندازه‌ها (`fetchSilences`، `saveSilenceAnswers`). |
| `logic.ts` | منطقِ خالصِ تدوینِ خودکار (اقدام‌های مکث، برچسب‌ها). |

## API های بک‌اند که این پوشه صدا می‌زند (نمونه)

- `GET /jobs/{}/`
- `GET /stores/{}/autoedit/silences/`
- `POST /stores/{}/autoedit/silences/`
- `GET /stores/{}/autoedit/sizes/`
- `POST /stores/{}/editor/projects/{}/sizes/`
- `POST /stores/{}/videos/{}/autoedit/`
- `GET /stores/{}/autoedit/look-preview/`

> نکته: این فایل با توضیحِ هر فایل در `docs/FILES-fa.md` و معماریِ کلی در `docs/ARCHITECTURE-fa.md` هماهنگ است. همهٔ تغییرِ این دستهٔ مستندسازی «فقط کامنت» بوده و با `tools/check_comments_only.py` اثبات شده است.
