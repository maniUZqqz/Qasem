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
- دستهٔ ۳ — NM بک‌اند (۱۷ اپ: projects، design_studio، img2code، cms، campaigns، customers، inbox، growth_engine، marketing، mktplan، ideabank، igtrends، products، project_importer، mobile، pronunciation، egress) و `processing/` — **انجام شد** (۱۴۰۵/۰۹/۱۱). جزئیاتِ هر پوشه: [DOCS-PROGRESS-nm3.md](DOCS-PROGRESS-nm3.md)
- هنوز در هیچ دسته‌ای کامنت‌گذاریِ سیستماتیک نشده: `up3d-engine/`، `motion/`، `backend/tools/`، `backend/templates/`
  (برای این‌ها فقط در `docs/FILES-fa.md` توضیحِ هر فایل هست؛ مرحلهٔ بعدی).

<!-- docsnm2:begin -->
## دستهٔ ۲ — backend/apps (compute، jobs، content، motion، photoedit، thumbs، looks، mascot، brandchar، multiangle، shoot، regen، up3d، template_editor، code_generation) ✅

**دامنه:** `backend/apps/{compute, jobs, content, motion, photoedit, thumbs, looks, mascot, brandchar, multiangle, shoot, regen, up3d, template_editor, code_generation}` — ۶۳۲ فایلِ پایتون (شاملِ آزمون‌ها و ۶۸ فایلِ مایگریشن)؛ ۶۳۱ فایل توضیح گرفت و `motion/catalog_looks.py` عمداً دست نخورد (فایلِ تولیدشده است).
**وضعیت:** همهٔ پوشه‌های بالا انجام شد (کامنت‌گذاری + README).

### چه چیزی نوشته شد

| بخش | تعداد | روش |
|---|---|---|
| docstringِ سرفایل (فایل‌های بی‌توضیح) | ۱۵۵ | ۱۲ تا دستی؛ بقیه از روی نقشِ فایل (models/admin/urls/views/tasks/…) |
| «نقشهٔ فایل» (اجزا، وابستگی، چه کسی صدایش می‌زند، آزمون‌ها) | ۴۶۲ بلوکِ کامنت زیرِ docstringهای موجود + یک بندِ «نقشهٔ فایل» داخلِ هر docstringِ تازه | خودکار از گرافِ importِ کلِ backend |
| docstringِ کلاس | ۱٬۰۹۶ | خودکار از نوعِ کلاس (مدل: فیلدها/جدول، سریالایزر، نما: مسیرها، ادمین، فرمان، آزمون، enum، …) |
| docstringِ تابع/متد | ≈ ۶٬۸۰۰ | خودکار (ورودی/خروجی/اثرها/فراخوانی‌ها از خودِ کد) + ۹ تابعِ مهم دستی |
| README-fa.md | ۱۵ اپ + ۴ پوشهٔ مهم (`photoedit/designer`، `mascot/engine`، `brandchar/engine`، `compute/selftests`) | مقدمه و «اگر خواستید X را عوض کنید» دستی؛ نقشهٔ فایل/مدل/مسیر/تسک/فرمان خودکار |
| `docs/FILES-fa.md` | همهٔ فایل‌های دامنه (مسیر — کار) | خودکار از سرفایل‌ها + ۵۷ سطرِ دستی |

هیچ توضیحِ خوبِ موجودی بازنویسی نشد؛ فقط جاهای بی‌توضیح پر شد.

### اثبات «صفر تغییرِ رفتار»

- `tools/check_comments_only.py --git HEAD backend/apps`: برای هر فایل، `ast.dump` نسخهٔ قبل و بعد (پس از برداشتنِ docstringها) **یکی** است ⇒ ۶۳۱ از ۶۳۱ فایلِ تغییرکرده OK، صفر FAIL.
- `python -m compileall` روی ۱۵ اپ و `manage.py check` در استیج: بدونِ خطا.
- آزمون‌های «منبع‌گردِ» پروژه (که متنِ فایل‌ها را می‌گردند) در استیج گذشتند: `RouteAuditTests`، `RemoteToolIsNotPartOfNMTests`، `AIBoundaryTests`، `OwnershipQueryBoundaryTests`، `egress AuditTests`، `notification_links`، `brandchar WiringTests` + آزمون‌های اپ‌های looks، mascot، multiangle، shoot، regen، `compute.tests_queue` (۳۵۷ آزمون، همه OK).

### محدودیت‌های صادقانه

- توضیحِ «تابع چه می‌کند» برای توابعِ بی‌توضیح از روی **نامِ تابع** با یک فرهنگ‌لغتِ کوچک ساخته شده؛ برای نام‌های مبهم کلی است (حدود ۵٪ توابع — بیشترشان یک‌حرفی/ریاضیِ کوچک — فقط شکلِ «تابعِ «نام»» دارند). ورودی/خروجی/اثر/فراخوانی از خودِ کد خوانده شده‌اند و درست‌اند. توابعِ مهمِ دیگر را هر کس دست می‌زند دستی بنویسد (ابزار دست‌نوشته را بازنویسی نمی‌کند).
- فایل‌های غیرِ پایتونیِ این اپ‌ها (قالب‌ها، JSON، فایل‌های Remotion زیرِ `motion/`، `kit_catalog.json`) طبقِ قاعده توضیح نگرفتند.

- `motion/catalog_looks.py` را `backend/tools/gen_instai_looks.py` می‌سازد و آزمونِ `apps.motion.tests_looks` آن را بایت‌به‌بایت با خروجیِ مولد می‌سنجد؛ پس توضیحِ آن را باید در خودِ مولد نوشت، نه در فایل. ابزارِ `tools/docgen` فایل‌های تولیدشده را رد می‌کند.
- آزمونِ کاملِ همهٔ ماژول‌های آزمونِ این ۱۵ اپ اجرا نشد؛ آزمون‌های منبع‌گرد + آزمون‌های اپ‌ها اجرا شدند (۱٬۶۳۷ آزمون) و فقط همین یک مورد (فایلِ تولیدشده) افتاد و برطرف شد.

### بازتولید / به‌روزرسانی

ابزارها در `tools/docgen/` (و README-fa آن) و `tools/check_comments_only.py` هستند. روی یک کپیِ استیج اجرا کنید، سپس اثبات را بزنید و با پروتکلِ استقرار ببرید؛ توضیحِ دستی دست‌نخورده می‌ماند.
<!-- docsnm2:end -->
