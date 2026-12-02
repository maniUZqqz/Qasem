# پنلِ مدیریتِ NMarketing (SPA) — `frontend/src`

پنلِ پشتِ لاگین با React 18 + TypeScript + Vite + Tailwind 4 ساخته شده، فارسی و راست‌به‌چپ است و زیرِ `/panel/` (ساختِ `frontend/dist`) سرو می‌شود. با API ِ Django روی `/api/v1` حرف می‌زند؛ توکنِ JWT در localStorage است و `api/client.ts` آن را می‌فرستد و روی 401 تازه می‌کند. هر «دامنهٔ کاری» یک پوشه زیرِ `features/` است و صفحه‌هایش در `App.tsx` (تنها فهرستِ مسیرها) ثبت می‌شوند؛ منوی کناری از `features/panel/registry.ts` ساخته می‌شود و ادمین می‌تواند هر صفحه را با «پرچم‌ها» (`/panel/flags/`) خاموش کند.

## فایل‌ها

| فایل | کار |
|---|---|
| `App.tsx` | ریشهٔ پنل: مسیرهای react-router (همهٔ صفحه‌ها)، `AuthProvider`، `FlagsProvider` و گیتِ صفحه‌ها (`PageGate`)؛ صفحه‌های سنگین با `lazyPage` تنبل بار می‌شوند. |
| `index.css` | سبکِ سراسریِ پنل: tailwind، متغیرهای رنگِ روشن/تیره، RTL، فونت Vazirmatn و کلاس‌های پایه. |
| `main.tsx` | نقطهٔ ورودِ پنل: React را روی عنصرِ #root سوار می‌کند و `App` را رندر می‌کند. |
| `types.ts` | نوع‌های TypeScript مشترکِ پنل که شکلِ پاسخ‌های API بک‌اند را وصف می‌کنند (User، Store، Product، Job و …). |

## زیرپوشه‌ها

- `api/` — کلاینتِ API (جزئیات: `api/README-fa.md`)
- `components/` — اجزای مشترکِ پنل (جزئیات: `components/README-fa.md`)
- `features/` — ویژگی‌های پنل (دامنه‌های کاری) (جزئیات: `features/README-fa.md`)
- `hooks/` — هوک‌های مشترک (جزئیات: `hooks/README-fa.md`)

## اگر خواستید چیزی را عوض کنید

- مسیرِ تازه/صفحهٔ تازه ⇐ `App.tsx` + `features/panel/registry.ts` (و کلیدِ هم‌نامش در backend/apps/panel/registry.py)
- رنگ/تم/کلاس‌های پایه ⇐ `index.css` و `components/ui.tsx`
- نشانیِ API یا هدرها ⇐ `api/client.ts`
- نوعِ پاسخِ API ِ مشترک ⇐ `types.ts`؛ نوعِ مخصوصِ هر ویژگی کنارِ همان ویژگی (`features/<x>/api.ts`)

> نکته: این فایل با توضیحِ هر فایل در `docs/FILES-fa.md` و معماریِ کلی در `docs/ARCHITECTURE-fa.md` هماهنگ است. همهٔ تغییرِ این دستهٔ مستندسازی «فقط کامنت» بوده و با `tools/check_comments_only.py` اثبات شده است.
