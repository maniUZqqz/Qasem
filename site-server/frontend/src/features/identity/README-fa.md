# هویتِ کانال (رابطِ کاربری)

> مسیر: `frontend/src/features/identity/` — فهرستِ کاملِ فایل‌ها: `docs/FILES-fa.md`؛ شرحِ محصولی: `docs/channel-identity-fa.md`؛ بک‌اند: `backend/apps/channel_identity/README-fa.md`.

## این بخش چه می‌کند

صفحهٔ «هویتِ کانال» (`/stores/{id}/channel-identity`) با پنج زبانه: **هویت** (فرمِ هدف، حوزه، مخاطب، ستون‌ها، سبک، لحن، ریتم، هرگز نکن؛ ذخیرهٔ نسخه‌دار با یادداشت)، **ویزارد** (پیشنهاد از داده‌های فروشگاه با شاهدِ هر فیلد؛ فقط فرم را پر می‌کند)، **امتیازِ هم‌خوانی** (روی N محتوای اخیر + سنجشِ یک متن با اصلاحِ یک‌کلیکی)، **الگوریتم** (اصولِ منبع‌دار با کلاسِ اطمینان) و **تاریخچه** (تغییرها و بازگشت).

## فایل‌ها

| فایل | کار |
|---|---|
| `ChannelIdentityPage.tsx` | صفحه و زبانه‌ها، بارگذاری/ذخیره، نوارِ کاملیِ پروفایل. |
| `IdentityEditor.tsx` | فرمِ ویرایش (هر بخش یک کادرِ قابلِ‌بستن)؛ `ListField` برای فهرست‌ها. |
| `IdentityPanels.tsx` | `WizardPanel`، `ConsistencyPanel`، `ReportView`، `AlgorithmPanel`، `HistoryPanel`. |
| `api.ts` | کلاینتِ `/stores/{id}/channel-identity/…` و نوع‌ها. |
| `identity.css` | چیدمان؛ رنگ‌ها از توکن‌های `index.css` (حالتِ تیره خودکار). |

## آزمون

`frontend/tests/tone-identity-ui.test.tsx` (esbuild + node؛ دستورش بالای فایل است) و آزمونِ مرورگریِ بی‌پنجره و فقط‌خواندنیِ `frontend/tests/browser/identity_tone_e2e.py` بعد از استقرار.

## اگر خواستید X را عوض کنید ⇐ این فایل‌ها

- فیلدِ تازه در هویت ⇒ `api.ts` (نوع) + `IdentityEditor.tsx` + بک‌اند `schema.py`.
- متنِ یک هشدار یا اصلاح ⇒ بک‌اند `guard.py`/`fixes.py` (رابط فقط نمایش می‌دهد).
- اصلِ تازه در پنلِ الگوریتم ⇒ بک‌اند `algorithm.PRINCIPLES`؛ رابط خودکار می‌کشد.

## قراردادِ مستندسازی

هر فایل یک سرفایلِ فارسی و هر تابع/کامپوننت یک توضیحِ فارسی دارد؛ متن‌های رابط فارسی و راست‌به‌چپ‌اند و از اجزای `components/ui.tsx` می‌آیند.
