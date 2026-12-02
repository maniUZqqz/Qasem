# پیشرفتِ مستندسازیِ کد (کامنت‌گذاریِ فایل‌ها و تابع‌ها)

هدف: توسعه‌دهنده‌ای که با Claude کار نمی‌کند بتواند کد را بفهمد و تغییر دهد.
هر دسته جدا کار و جدا اثبات می‌شود؛ هر تغییر فقط کامنت/docstring است و با `python tools/check_comments_only.py` سنجیده می‌شود.

## دستهٔ ۴ — frontend/src، website، deploy، مستنداتِ سطحِ بالا (۱۴۰۵/۰۹/۱۱) ✅

| پوشه | وضع | یادداشت |
|---|---|---|
| `frontend/src/` (همهٔ TS/TSX — ۶۲۱ فایل) | ✅ | سربرگِ هر فایل + توضیحِ هر تابع/کامپوننت/هوک/کلاس/متدِ شیء + نوع‌های اصلی/props |
| `frontend/src/**.css` | ✅ | سربرگِ فایل‌هایی که نداشتند (بقیه از قبل داشتند) |
| `website/` (app، components، lib، middleware، scripts) | ✅ | TS/TSX/mjs + docstring ِ اسکریپتِ پایتونیِ `scripts/site_browser_check.py` |
| `deploy/c21/*.mjs` | ✅ | سربرگ و توضیحِ توابع |
| `deploy/**` (sh، py، service، timer، conf) | ✅ | سربرگِ فایل‌های بی‌سربرگ + docstring ِ همهٔ توابعِ بی‌docstring در `nm_domain.py`، `rtl_check.py`، `checks/*.py`، `node/sim/*.py` (به‌جز fixture ِ `node/sim/old210/` که به‌عمد دست‌نخورده است) |
| `docs/ARCHITECTURE-fa.md` | ✅ | معماریِ کلِ NM، جریانِ درخواست/داده، کارهای پس‌زمینه، استقرار، «اگر خواستید X را عوض کنید» |
| `docs/FILES-fa.md` | ✅ | همهٔ فایل‌های NM، ادغامِ فهرستِ دسته‌ها (۱ تا ۴) |
| `README-fa.md` در پوشه‌های اصلی | ✅ | ۷۳ پوشه (frontend/src و featureها، website، deploy) |
| `tools/check_comments_only.py` | ✅ | بررسِ «فقط کامنت» (Python/TS/JS/CSS/Dart/sh/bat) |

### نحوهٔ تولید (برای تکرار)

- سربرگ/توضیحِ TS با تحلیلِ درختِ TypeScript ساخته شده: سربرگ = «کارِ فایل» (دستی) + نمادهای اصلی + وابستگی‌ها + چه کسی استفاده می‌کند (گرافِ import)؛
  توضیحِ تابع = جملهٔ برگرفته از نام + ورودی/خروجی + اثرهای جانبیِ مشاهده‌شده در بدنه (فراخوانیِ API، تغییرِ state، localStorage، …).
- جمله‌های برگرفته از نام ماشینی‌اند؛ اگر جایی مبهم بود، «ورودی/خروجی/اثر جانبی» زیرِ آن مرجعِ درست است. جاهایی که توضیحِ دستیِ قبلی بود دست نخورد.
- بعد از هر تغییرِ بزرگ: `python tools/check_comments_only.py` (باید `fail=0` بدهد) و `npx tsc --noEmit -p frontend` .

## دستهٔ ۱ — NM: backend/config، backend/services (همه)، backend/apps/{accounts, ai, ai_engine, common, panel, stores, billing, api_platform, analytics}

وضعیت: **انجام شد** (۱۴۰۵/۰۹/۱۱). ثابت‌شده با `tools/check_comments_only.py`: فقط کامنت/docstring اضافه شده و AST بدونِ docstring با نسخهٔ پیشین یکسان است.

| پوشه | وضع |
|---|---|
| `backend/config` | انجام شد |
| `backend/services` | انجام شد |
| `backend/apps/accounts` | انجام شد |
| `backend/apps/ai` | انجام شد |
| `backend/apps/ai_engine` | انجام شد |
| `backend/apps/common` | انجام شد |
| `backend/apps/panel` | انجام شد |
| `backend/apps/stores` | انجام شد |
| `backend/apps/billing` | انجام شد |
| `backend/apps/api_platform` | انجام شد |
| `backend/apps/analytics` | انجام شد |

## دسته‌های دیگر (هر دسته وضعیتِ خودش را در همین فایل ثبت می‌کند)

- دستهٔ ۱: انجام شد (بالا): backend — config، services، accounts، ai، ai_engine، common، panel، stores، billing، api_platform، analytics.
- دستهٔ ۲: backend/apps — compute، jobs، content، motion، photoedit، thumbs، looks، mascot، brandchar، multiangle، shoot، regen، up3d، template_editor، code_generation.
- دستهٔ ۳: backend/apps — customers، inbox، growth_engine، … و `processing/`.
- هنوز در هیچ دسته‌ای کامنت‌گذاریِ سیستماتیک نشده: `up3d-engine/`، `motion/`، `backend/tools/`، `backend/templates/`
  (برای این‌ها فقط در `docs/FILES-fa.md` توضیحِ هر فایل هست؛ مرحلهٔ بعدی).
