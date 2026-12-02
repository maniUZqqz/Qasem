# ویرایشگرِ آزادِ صحنه — `frontend/src/features/tools/up3d/scene`

ویرایشگرِ سه‌بعدی با react-three-fiber (مدار، گیزمو، کتابخانه، خطِ زمانِ کلیدها)؛ ریاضیِ کلیدها همان `up3d/keys.py` است.

## فایل‌ها

| فایل | کار |
|---|---|
| `HelpPanel.tsx` | راهنمای کوتاهِ ویرایشگرِ آزاد. |
| `Library.tsx` | کتابخانهٔ دارایی‌ها و بسته‌ها؛ کشیدنِ کارت به نما. |
| `Outliner.tsx` | فهرستِ صحنه (محیط، آدم‌ها، محصول‌ها، اشیا، نورها، دوربین‌ها). |
| `RenderDrawer.tsx` | کشوی «رندر» داخلِ ویرایشگرِ آزاد. |
| `SceneEditorPage.tsx` | «ویرایشگرِ آزاد»: نمای سه‌بعدی، گیزمو، خطِ زمان؛ سادهٔ Blender/Unreal. |
| `SceneInspector.tsx` | بازرسِ ویرایشگرِ آزاد برای شیء/کلید/… |
| `SceneTimeline.tsx` | خطِ زمانِ ویرایشگرِ آزاد (نماها، کلیدها). |
| `Viewport.tsx` | نمای سه‌بعدیِ ویرایشگر (react-three-fiber): مدار/جابه‌جایی، گیزمو، رها کردنِ دارایی. |
| `anim.ts` | ریاضیِ کلیدهای ویرایشگرِ آزاد؛ عیناً مثلِ `up3d/keys.py` و موتورِ Blender. |
| `clock.ts` | ساعتِ ویرایشگر بیرون از state ِ React (`Clock`، `useClockTime`، `useClockPlaying`). |
| `editor.css` | سبکِ ویرایشگرِ آزاد. |
| `loaders.ts` | بارگذاریِ مدل‌های نما و پیش‌نمایشِ دارایی‌ها (`usePreview`، `rebuildPreview`). |
| `model.ts` | مدلِ ویرایشگرِ آزاد: اشیا (محیط، آدم‌ها، محصول، نور، دوربین) و انتخاب. |
| `objects.tsx` | اشیای نمای سه‌بعدی؛ مختصاتِ Blender (Z بالا، متر). |

## API های بک‌اند که این پوشه صدا می‌زند (نمونه)

- `GET /up3d/asset-preview/{}/{}/`
- `POST /up3d/asset-preview/{}/{}/`

> نکته: این فایل با توضیحِ هر فایل در `docs/FILES-fa.md` و معماریِ کلی در `docs/ARCHITECTURE-fa.md` هماهنگ است. همهٔ تغییرِ این دستهٔ مستندسازی «فقط کامنت» بوده و با `tools/check_comments_only.py` اثبات شده است.
