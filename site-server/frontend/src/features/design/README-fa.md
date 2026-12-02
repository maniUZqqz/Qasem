# استودیوی طراحی — `frontend/src/features/design`

ساختِ سندهای طراحی (صفحهٔ کاتالوگ، اسلاید) با ویرایشگرِ فرم، پیش‌نمایش، ارائه‌دهنده و خروجی (apps/design_studio).

## فایل‌ها

| فایل | کار |
|---|---|
| `C21Panel.tsx` | پنلِ قطعه‌های آمادهٔ 21st.dev در استودیوی طراحی (جست‌وجو، پیش‌نمایش، درج؛ فقط مجوزِ آزاد و HTMLِ امن). |
| `DesignPages.tsx` | صفحه‌های خانه/فهرست/راهنمای «استودیوی طراحی». |
| `DocEditor.tsx` | ویرایشگرِ سندِ طراحی (فرمِ فیلدهای هر نوعِ صفحه/اسلاید). |
| `ExportDialog.tsx` | پنجرهٔ خروجیِ سندِ طراحی (PDF/PNG/HTML/PPTX). |
| `PresenterPage.tsx` | نمای ارائه‌دهنده: اسلایدِ جاری و بعدی، یادداشتِ گوینده و زمان‌سنج. |
| `UiEditor.tsx` | ویرایشگرِ رابط (بلوک‌ها و مشخصه‌ها بر پایهٔ سایت‌ساز). |
| `api.ts` | کلاینتِ API ِ «استودیوی طراحی» (بک‌اند apps/design_studio). |
| `design.css` | سبکِ استودیوی طراحی. |
| `fields.ts` | تعریفِ فیلدهای فرمِ هر نوعِ صفحهٔ کاتالوگ و هر نوعِ اسلاید (هر نوعِ بک‌اند اینجا فرم دارد). |
| `hooks.ts` | هوک‌های سندِ طراحی: `useDocEditor` (ذخیره با rev و تازه‌سازی روی ۴۰۹)، `usePreview`، `useOverview`، `useDebounced`. |
| `labels.ts` | برچسب‌های فارسیِ نوعِ گره‌ها و مسیرِ سایت‌ساز. |
| `parts.tsx` | اجزای مشترکِ استودیوی طراحی: فیلدِ رنگ، Field، بومِ صفحه (`PageCanvas`) و تامنیل. |
| `routes.tsx` | مسیرهای `/stores/:id/design/…` (هر صفحه پشتِ کلیدِ registry). |

## API های بک‌اند که این پوشه صدا می‌زند (نمونه)

- `GET /studio/c21st/`
- `GET /studio/c21st/preview/{}/`
- `GET /studio/c21st/block/{}/`
- `GET {}/`
- `GET {}/docs/`
- `POST {}/docs/`
- `GET {}/docs/{}/`
- `PATCH {}/docs/{}/`
- `DELETE {}/docs/{}/`
- `POST {}/docs/{}/ops/`

> نکته: این فایل با توضیحِ هر فایل در `docs/FILES-fa.md` و معماریِ کلی در `docs/ARCHITECTURE-fa.md` هماهنگ است. همهٔ تغییرِ این دستهٔ مستندسازی «فقط کامنت» بوده و با `tools/check_comments_only.py` اثبات شده است.
