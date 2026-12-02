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

### محدودیت‌های صادقانه (به‌روز شده در دورِ اصلاح — ۱۴۰۵/۰۹/۱۱)

- **عددِ «≈۵٪» در گزارشِ اول نادرست بود.** آن عدد فقط شکلِ «تابعِ «نام»» را می‌شمرد. اندازه‌گیریِ درست روی docstringِ تازهٔ توابع و متدها
  در فایل‌های غیرِ آزمون و غیرِ مایگریشن (۲٬۸۵۶ مورد): پس از دورِ اول، **۲٬۳۳۷ مورد (≈۸۲٪)** جملهٔ «چه می‌کند»شان فقط ترجمهٔ ماشینیِ نامِ تابع بود
  (مثلاً «ساخت.»، «اخیر.»، «گرفتن.»، «نام. (داخلی)»). بخش‌های ورودی/خروجی/اثر/فراخوانی‌ها از خودِ کد خوانده شده و درست‌اند؛ فقط جملهٔ نخست کم‌اطلاعات بود.
- **دورِ اصلاح:** جملهٔ «چه می‌کند» برای ۳٬۱۰۸ تابع را با خواندنِ کد دوباره نوشتیم (۲٬۳۳۷ تابعِ اپ‌ها + ۷۷۱ کمکیِ فایل‌های آزمون): همهٔ نماها و APIها، سرویس‌ها، تسک‌ها، فرمان‌های مدیریتی، مدل/ادمین/سریالایزرها
  و کمکی‌ها (موتورهای تصویر، صف، رندر، شبیه‌سازهای آزمون). ترجمه‌های گمراه‌کننده (مثلاً «تسکِ نشست»، «بندانگشتیِ سبک»، «پستِ do.») درست شدند.
  اکنون در این دامنه هیچ تابعِ غیرِ آزمونی فقط جملهٔ ماشینیِ برگرفته از نام ندارد (۰ از ۲٬۸۵۶)؛ «ورودی/خروجی/فراخوانی‌ها»ی زیرِ هر جمله همچنان از خودِ کد خوانده می‌شود.
- **docstringِ آزمون‌ها:** «آزمون: <نامِ انگلیسیِ آزمون>» بود و فارسی نبود؛ ۲٬۸۶۴ مورد به جملهٔ فارسی بازنویسی شد؛ بقیه (۲ مورد) هنوز شکلِ «آزمون: <نامِ انگلیسی>» دارند.
- **سنجشِ «کامنت‌های غلط» (درخواستِ سفارش):** کامنت‌ها و docstringهای دست‌نوشتهٔ پیشین با دو راه سنجیده شدند: (۱) ارجاع به فایل/نامی که دیگر وجود ندارد، (۲) عددهایی که در متن آمده
  (۲۹ ژست، ۸ حالت، ۱۷ پس‌زمینه، ۱۰ قالب، ۱۲ کهن‌الگو، ۱۱۶ سبک و ۲۴ تم …) در برابرِ داده‌ی واقعی. هیچ مورد غلطی پیدا نشد؛ ارجاع‌هایی مثل `beter.md` و `ایده‌ها.md` به یادداشت‌های
  بیرون از مخزن‌اند و دست نخوردند. این سنجش خودکار است و جایگزینِ بازخوانیِ انسانی نیست.
- **ابزار:** `tools/check_comments_only.py` اکنون فایل‌های پایتونِ دارای BOM ِ UTF-8 (مثل `photoedit/tests_designer.py`) را درست می‌سنجد (آزمونِ واحد افزوده شد).
- **توابعِ مهمِ تازه:** هر کس تابعِ مهمی می‌نویسد جملهٔ نخستِ docstring را خودش بنویسد (`tools/docgen` دست‌نوشته را بازنویسی نمی‌کند). برای دیدنِ جاهای کم‌اطلاعات:
  `python tools/docgen/docgen.py --root . --apps <نام> --dry` یا جست‌وجوی «(داخلی)» و «تابعِ «».

<!-- docsnm2:end -->
