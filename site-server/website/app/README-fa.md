# مسیرهای سایتِ عمومی — `website/app`

Next.js App Router: هر پوشه یک مسیر است. `[locale]/` همهٔ صفحه‌ها؛ `api/revalidate` وب‌هوکِ تازه‌سازیِ کش؛ `sitemap.ts`، `robots.ts`، `manifest.ts`، `feed.xml` و آیکون.

## فایل‌ها

| فایل | کار |
|---|---|
| `globals.css` | سبکِ سراسریِ سایتِ عمومی (tailwind + متغیرهای رنگِ روشن/تیره + RTL). |
| `icon.tsx` | آیکونِ سایت (ساخته‌شده هم‌رنگِ پالت). |
| `manifest.ts` | مانیفستِ وب‌اپ. |
| `robots.ts` | robots.txt. |
| `sitemap.ts` | نقشهٔ سایت با اولویتِ صفحه‌ها (فارسی/انگلیسی). |

## زیرپوشه‌ها

- `[locale]/` — 42 فایل
- `api/` — 1 فایل
- `feed.xml/` — 1 فایل

> نکته: این فایل با توضیحِ هر فایل در `docs/FILES-fa.md` و معماریِ کلی در `docs/ARCHITECTURE-fa.md` هماهنگ است. همهٔ تغییرِ این دستهٔ مستندسازی «فقط کامنت» بوده و با `tools/check_comments_only.py` اثبات شده است.
