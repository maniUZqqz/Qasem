# بازسازیِ یک تکه — `frontend/src/features/content/regen`

بازسازیِ یک بازه از میانِ هر ویدیو با نسخه‌ها و بررسیِ درزها (apps/regen).

## فایل‌ها

| فایل | کار |
|---|---|
| `AudioPanel.tsx` | صدای همان بازه: بماند/بی‌صدا/آرام‌تر/صدای تازه. |
| `ExtendCard.tsx` | «درازتر کردنِ ویدیو»: چند ثانیهٔ تازه بعد از آخرین فریم. |
| `PieceRegenPage.tsx` | «بازسازیِ یک تکه»: یک بازه از وسطِ هر ویدیو دوباره ساخته می‌شود. |
| `RangePicker.tsx` | انتخابِ بازه روی نوارِ کوچک‌نمایی و شکلِ موج. |
| `TimeInput.tsx` | ورودیِ ثانیه با اعشار («۳۰٫۵»، «1:05.25»). |
| `VersionCard.tsx` | کارتِ یک نسخهٔ بازسازی‌شده و خلاصهٔ عملِ صدا. |
| `Waveform.tsx` | شکلِ موجِ صدا (ستون‌های متقارن) زیرِ خطِ زمان. |
| `api.ts` | کلاینتِ API ِ بازسازیِ یک تکه (بک‌اند apps/regen). |

## API های بک‌اند که این پوشه صدا می‌زند (نمونه)

- `GET {}/`
- `POST {}/sessions/`
- `GET {}/sessions/{}/`
- `DELETE {}/sessions/{}/`
- `GET {}/sessions/{}/frame/`
- `GET {}/sessions/{}/estimate/`
- `POST {}/sessions/{}/versions/`
- `POST {}/sessions/{}/audio/`

> نکته: این فایل با توضیحِ هر فایل در `docs/FILES-fa.md` و معماریِ کلی در `docs/ARCHITECTURE-fa.md` هماهنگ است. همهٔ تغییرِ این دستهٔ مستندسازی «فقط کامنت» بوده و با `tools/check_comments_only.py` اثبات شده است.
