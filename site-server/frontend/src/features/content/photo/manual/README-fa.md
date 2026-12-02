# ادیتورِ دستیِ عکس — `frontend/src/features/content/photo/manual`

ویرایشِ غیرمخرب با لغزنده‌ها، منحنی و پیش‌نمایشِ زنده در مرورگر.

## فایل‌ها

| فایل | کار |
|---|---|
| `CurveEditor.tsx` | ویرایشگرِ منحنیِ تُن (Curves) با کشیدنِ نقطه. |
| `PhotoWorkspace.tsx` | فضای کارِ ادیتورِ دستیِ عکس: ابزارها، پیش‌نمایشِ زنده، تاریخچه و ذخیره. |
| `Sliders.tsx` | لغزنده‌های Camera Raw مانند (`ParamSlider`، `SectionBody`). |
| `Viewport.tsx` | نمای عکسِ کاری با زوم، برش و ابزارها. |
| `engine.ts` | موتورِ پیش‌نمایشِ زندهٔ ادیتورِ دستی در مرورگر (LUT، منحنی، تنظیمات). |
| `model.ts` | مدلِ حالتِ ویرایشِ دستی (غیرمخرب): `EditState`، `defaultState`. |

> نکته: این فایل با توضیحِ هر فایل در `docs/FILES-fa.md` و معماریِ کلی در `docs/ARCHITECTURE-fa.md` هماهنگ است. همهٔ تغییرِ این دستهٔ مستندسازی «فقط کامنت» بوده و با `tools/check_comments_only.py` اثبات شده است.
