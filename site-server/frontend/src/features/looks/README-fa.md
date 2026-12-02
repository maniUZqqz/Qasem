# سبکِ تصویر — `frontend/src/features/looks`

انتخابگرِ ۱۱۶ سبکِ هنری و ۲۴ تمِ رنگی برای تبلیغ (apps/looks).

## فایل‌ها

| فایل | کار |
|---|---|
| `LookPicker.tsx` | انتخابگرِ «سبک تصویر» (۱۱۶ سبکِ هنری و ۲۴ تمِ رنگی) برای تبلیغ بدونِ نوشتنِ پرامپتِ انگلیسی. |
| `api.ts` | کلاینتِ API ِ «سبک تصویر» (بک‌اند apps/looks). |
| `lookSearch.ts` | جست‌وجوی سبک‌ها در مرورگر با همان قاعدهٔ سرور (fold/matches). |
| `looks.css` | سبکِ انتخابگرِ سبک. |

## API های بک‌اند که این پوشه صدا می‌زند (نمونه)

- `GET /looks/`
- `GET /looks/check/`
- `GET /looks/suggest/`
- `GET /looks/samples/`

> نکته: این فایل با توضیحِ هر فایل در `docs/FILES-fa.md` و معماریِ کلی در `docs/ARCHITECTURE-fa.md` هماهنگ است. همهٔ تغییرِ این دستهٔ مستندسازی «فقط کامنت» بوده و با `tools/check_comments_only.py` اثبات شده است.
