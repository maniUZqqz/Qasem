# سایتِ عمومیِ NMarketing (Next.js) — `website`

سایتِ بازاریابی با Next.js (App Router) و سئو‌محور: صفحه‌ها در `app/[locale]/…` (فارسی در ریشه، انگلیسی با `/en`)، متن‌ها در `lib/` و `copy.ts`ها، و قیمت/نمونه‌کارها/وبلاگ/FAQ از API ِ Django (با پشتیبانِ نسخهٔ همراهِ کد). در تولید با `nm-website.service` روی پورتِ 3001 اجرا می‌شود و nginx مسیرِ `/` را به آن می‌دهد؛ `/api/` مستقیم به Django می‌رود.

## فایل‌ها

| فایل | کار |
|---|---|
| `.env.example` | نمونهٔ متغیرهای محیطیِ سایتِ عمومی (نشانی‌های API؛ مقدارِ واقعی در .env.local / .env.production.local که در git نیست). |
| `.gitignore` | فایل‌های نادیده‌گرفتهٔ git در سایتِ عمومی. |
| `Dockerfile` | ساختِ imageِ docker سایتِ عمومی (چندمرحله‌ای؛ خروجیِ standalone ِ Next.js). |
| `README.md` | راهنمای سایتِ عمومی: اجرا، چرا Next.js، فهرستِ صفحه‌ها (فارسی). |
| `middleware.ts` | میان‌افزارِ Next: فارسی از ریشه سرو می‌شود (`/pricing` به `/fa/pricing` بازنویسی می‌شود بی‌آنکه نشانی عوض شود)، `/en/…` دست‌نخورده می‌ماند و `/fa/…` مستقیم به نشانیِ بدونِ پیشوند ریدایرکت (۳۰۸) می‌شود تا صفحه یک نشانی داشته باشد. |
| `next-env.d.ts` | تایپ‌های تولیدشدهٔ Next.js (ویرایش نمی‌شود). |
| `next.config.mjs` | پیکربندیِ Next.js: خروجیِ standalone برای Docker، rewrite ِ `/api/*` به Django (فقط در توسعه؛ در تولید nginx جلوتر است)، ریدایرکتِ نشانی‌های قدیمیِ `upmarket-vs-*` و تنظیمِ تصویر. |
| `package-lock.json` | قفلِ نسخهٔ وابستگی‌های npm (تولیدشده؛ دست نزنید). |
| `package.json` | وابستگی‌ها و اسکریپت‌های npm سایتِ عمومی (dev/build/start و بررسی‌های ساخت). |
| `postcss.config.mjs` | پیکربندیِ PostCSS (tailwind). |
| `tsconfig.json` | تنظیماتِ TypeScript سایتِ عمومی (alias ِ @/ به ریشهٔ website). |

## زیرپوشه‌ها

- `app/` — مسیرهای سایتِ عمومی (جزئیات: `app/README-fa.md`)
- `assets/` — 2 فایل
- `components/` — اجزای سایتِ عمومی (جزئیات: `components/README-fa.md`)
- `content/` — 1 فایل
- `lib/` — منطق و دادهٔ سایتِ عمومی (جزئیات: `lib/README-fa.md`)
- `public/` — 9 فایل
- `scripts/` — اسکریپت‌های سایتِ عمومی (جزئیات: `scripts/README-fa.md`)

## اگر خواستید چیزی را عوض کنید

- متنِ صفحه ⇐ `app/[locale]/<صفحه>/copy.ts` یا `lib/content.ts` / `lib/dict.ts`
- قیمت ⇐ در بک‌اند (پلن‌ها)؛ اینجا فقط نمایش
- مسیرِ تازه ⇐ پوشهٔ تازه با `page.tsx` زیرِ `app/[locale]/`، و ورودی در `app/sitemap.ts`
- زبان/ریدایرکت ⇐ `middleware.ts`، `lib/i18n.ts`

> نکته: این فایل با توضیحِ هر فایل در `docs/FILES-fa.md` و معماریِ کلی در `docs/ARCHITECTURE-fa.md` هماهنگ است. همهٔ تغییرِ این دستهٔ مستندسازی «فقط کامنت» بوده و با `tools/check_comments_only.py` اثبات شده است.
