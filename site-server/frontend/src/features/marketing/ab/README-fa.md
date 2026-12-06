# آزمایش A/B در پنل — `frontend/src/features/marketing/ab`

صفحهٔ «آزمایش A/B» (مسیرِ پنل `/tools/ab`، کلیدِ `marketing_ab`، فقط کارکنان): دو نسخه از یک صفحه یا دکمه را به‌طور تصادفی به بازدیدکننده‌ها نشان بدهید و ببینید کدام بهتر است.
نسخه را ردیابِ `nm_insight` (`/insight/t.js`) روی صفحه می‌گذارد — هم در پنل و هم در «سایت‌های منتشرشدهٔ فروشگاه» — و هر بازدیدکننده همیشه همان نسخه را می‌بیند.

## فایل‌ها

| فایل | کار |
|---|---|
| `AbTestsPage.tsx` | خودِ صفحه: فهرستِ آزمایش‌ها، فرمِ ساخت/ویرایش (نام، صفحه، المان، نسخه‌ها با وزن و «تغییرِ نسخه»، رویدادِ هدف)، شروع/توقف/حذف، و نتیجه با جملهٔ ساده («هنوز کافی نیست» / «برنده: …»). نتیجهٔ آزمایشِ در حال اجرا هر ۳۰ ثانیه تازه می‌شود. شروع/توقف تا چند ثانیه (کمتر از ۵ ثانیه) روی همهٔ کارگرهای وب اعمال می‌شود (بستهٔ nm_insight ۱.۱.۳). |
| `api.ts` | کلاینتِ API: `abMeta`، `listExperiments`، `createExperiment`، `updateExperiment`، `deleteExperiment`، `startExperiment`، `stopExperiment`، `experimentReport` (همه زیرِ `/api/v1/insight/ab/`). |
| `model.ts` | منطقِ خالصِ بدونِ React/شبکه: نوع‌ها، پیش‌نویسِ فرم، `draftToPayload`، `draftError` (اعتبارسنجیِ فارسیِ سمتِ کاربر)، `pct`، `upliftText`، `verdictTone`، `goalLabel` (برچسبِ فارسیِ رویدادِ هدف برای کارتِ آزمایش؛ ۱.۱.۳). آزمون: `frontend/tests/ab-model.test.ts`. |

## بک‌اند

`backend/apps/insight_hooks/ab_api.py` + `urls.py` (فقط `is_staff`). همهٔ منطق در بستهٔ `nm_insight.experiments` است: `save_experiment`، `start`، `stop`، `report` (که `verdict` = جملهٔ فارسی را می‌دهد)، `clean_changes` (هرگز HTML خام، `on…=`، `javascript:`).

## اگر خواستید X را عوض کنید ⇒ این فایل‌ها

- **کمینهٔ بازدیدکننده برای قضاوت** (۳۰ برای هر نسخه) ⇒ `nm_insight/experiments.py` (`MIN_PER_ARM`)؛ صفحه از `meta/` می‌خواندش.
- **کلیدهای مجازِ «تغییرِ نسخه»** ⇒ `experiments.CHANGE_KEYS` / `clean_changes` و فرمِ `AbTestsPage.tsx`.
- **متنِ جملهٔ نتیجه** ⇒ `experiments.verdict` (سرور)، نه این پوشه؛ رنگِ آن ⇒ `model.ts` (`verdictTone`).
- **صفحه‌های قابلِ انتخاب** ⇒ `ab_api._sites()` (سایت‌های منتشرشده) و `ELEMENT_HINTS` در `AbTestsPage.tsx`.

> هر فایلِ این پوشه و هر تابعش توضیحِ فارسی دارد؛ فهرستِ همهٔ فایل‌ها در `docs/FILES-fa.md`.
