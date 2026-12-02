# منو و پنجره‌های ادیتورِ عکس — `frontend/src/features/content/photo/pro/menu`

منوی کامل، پالتِ فرمان (Ctrl+K)، و پنجره‌های افکت/انتخاب/سبک/حذفِ پس‌زمینه.

## فایل‌ها

| فایل | کار |
|---|---|
| `ChannelsDialog.tsx` | پنجرهٔ «کانال‌ها»: پنج نمای خاکستری از ترکیبِ فعلی. |
| `ColorToolsDialog.tsx` | «رنگ از فایل/عکسِ دیگر»: LUT و تطبیقِ رنگ. |
| `CommandPalette.tsx` | «جستجوی ابزار» (Ctrl+K) با نام فارسی/انگلیسی. |
| `EffectDialog.tsx` | پنجرهٔ فیلتر/افکت با پارامترها و اجرا (`/photo-editor/effects/`). |
| `GradientStopsEditor.tsx` | ویرایشگرِ توقف‌های شیب. |
| `MattingDialog.tsx` | «حذفِ پس‌زمینه با مدل»: انتخابِ مدل و اجرا. |
| `MenuBar.tsx` | منوی کاملِ ادیتور (پرونده/ویرایش/تصویر/لایه/انتخاب/فیلتر/نما …). |
| `MultiDialog.tsx` | «کارهای چندعکسی»: شیتِ تماس، ادغامِ HDR، پانوراما. |
| `SelDialogs.tsx` | پنجره‌های کوچکِ انتخاب: مقدار، بازهٔ رنگ، انتخابِ ذخیره‌شده. |
| `SelXformDialog.tsx` | «تبدیلِ انتخاب»: مقیاس، چرخش و جابه‌جاییِ خودِ ناحیه. |
| `ShapeDialog.tsx` | «شکل‌های آماده»: چندضلعی و ستاره. |
| `StyleDialog.tsx` | «سبک‌ها»: سبکِ لایه و سبکِ حرف/پاراگراف. |
| `effects.css` | سبکِ پنجرهٔ افکت‌ها. |
| `effects.ts` | دستورهای «جعبهٔ فیلترها» برای منو و جست‌وجو (`effectCommands`). |
| `menu.css` | سبکِ منوی ادیتور. |
| `registry.ts` | فهرستِ یگانهٔ دستورهای ادیتورِ عکس (منو، جست‌وجو، میان‌بر). |

## API های بک‌اند که این پوشه صدا می‌زند (نمونه)

- `GET /stores/{}/photo-editor/effects/`
- `POST /stores/{}/photo-editor/effects/preview/`
- `POST /stores/{}/photo-editor/effects/apply/`

> نکته: این فایل با توضیحِ هر فایل در `docs/FILES-fa.md` و معماریِ کلی در `docs/ARCHITECTURE-fa.md` هماهنگ است. همهٔ تغییرِ این دستهٔ مستندسازی «فقط کامنت» بوده و با `tools/check_comments_only.py` اثبات شده است.
