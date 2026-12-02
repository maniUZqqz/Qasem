# پیشرفتِ مستندسازی — دستهٔ ۳ (NM: اپ‌های projects … egress + processing)

تاریخ: 2026-12-02 — این فایل را دستهٔ «docsnm3» نوشته است. اگر دسته‌های دیگر هم فایلِ پیشرفت دارند، موردها در `docs/DOCS-PROGRESS.md` یکی شوند.

## وضعیت: همهٔ پوشه‌های این دسته انجام شد

هر پوشه: همهٔ ماژول‌ها یک docstring ماژول و همهٔ کلاس/تابع/متدها (حتی تو در تو) یک docstring دارند. ستون‌ها تعدادِ docstringِ **تازه افزوده‌شده** را نشان می‌دهند (آنچه قبلاً docstring داشت دست نخورد).

| پوشه | جمعِ افزوده‌ها | با توضیحِ دست‌نویس | از یادداشتِ موجودِ کد | ساخته‌شده از ساختارِ کد (نام+ورودی/خروجی+اثر جانبی) |
|---|---|---|---|---|
| `backend/apps/campaigns` | 215 | 19 | 1 | 195 |
| `backend/apps/cms` | 252 | 27 | 7 | 218 |
| `backend/apps/customers` | 402 | 38 | 3 | 361 |
| `backend/apps/design_studio` | 572 | 80 | 1 | 491 |
| `backend/apps/egress` | 210 | 23 | 1 | 186 |
| `backend/apps/growth_engine/analytics` | 18 | 4 | 0 | 14 |
| `backend/apps/growth_engine/compliance` | 106 | 15 | 0 | 91 |
| `backend/apps/growth_engine/core` | 127 | 14 | 0 | 113 |
| `backend/apps/growth_engine/crawler` | 644 | 80 | 7 | 557 |
| `backend/apps/growth_engine/discovery` | 306 | 36 | 1 | 269 |
| `backend/apps/growth_engine/extraction` | 283 | 16 | 5 | 262 |
| `backend/apps/growth_engine/integrations` | 97 | 4 | 1 | 92 |
| `backend/apps/growth_engine/knowledge` | 205 | 16 | 1 | 188 |
| `backend/apps/growth_engine/leads` | 285 | 25 | 2 | 258 |
| `backend/apps/growth_engine` | 4 | 2 | 0 | 2 |
| `backend/apps/growth_engine/outreach` | 818 | 42 | 2 | 774 |
| `backend/apps/growth_engine/sources` | 20 | 3 | 0 | 17 |
| `backend/apps/ideabank` | 239 | 8 | 0 | 231 |
| `backend/apps/igtrends` | 307 | 30 | 2 | 275 |
| `backend/apps/img2code` | 317 | 26 | 3 | 288 |
| `backend/apps/inbox` | 919 | 100 | 5 | 814 |
| `backend/apps/marketing` | 194 | 17 | 2 | 175 |
| `backend/apps/mktplan` | 286 | 26 | 1 | 259 |
| `backend/apps/mobile` | 521 | 47 | 0 | 474 |
| `backend/apps/products` | 118 | 8 | 2 | 108 |
| `backend/apps/project_importer` | 32 | 8 | 0 | 24 |
| `backend/apps/projects` | 1610 | 90 | 1 | 1519 |
| `backend/apps/pronunciation` | 352 | 11 | 1 | 340 |
| `processing/abagram` | 377 | 86 | 5 | 286 |
| `processing` | 784 | 130 | 12 | 642 |
| `processing/audio` | 38 | 12 | 2 | 24 |
| `processing/engine` | 216 | 38 | 5 | 173 |
| `processing/tests` | 1617 | 0 | 13 | 1604 |
| `processing/tools` | 106 | 26 | 1 | 79 |
| `processing/up3d` | 189 | 30 | 0 | 159 |
| **جمع** | **12786** | **1137** | **87** | **11562** |

## معنیِ ستون‌ها

- **با توضیحِ دست‌نویس**: خطِ اولِ docstring را یک آدم/عامل پس از خواندنِ کد نوشته است (ماژول‌های بی‌docstring، همهٔ مدل‌ها/دستورها/viewهای مهم و توابعِ بلند).
- **از یادداشتِ موجودِ کد**: کامنتی که از قبل بالای تابع/کلاس بود به docstring تبدیل شد (در صورتِ انگلیسی‌بودن، با یادداشتِ فارسی کنارش).
- **ساخته‌شده از ساختارِ کد**: توابعِ کوچک و تست‌ها. خطِ اول از نامِ تابع حدس زده شده («دریافتِ «x»»، «آزمون: «…»»)، ولی خطوطِ بعدی دقیق‌اند چون مستقیم از کد استخراج شده‌اند: ورودی‌ها، خروجی، مدل‌های خوانده/نوشته‌شده، اثرهای جانبی (دیتابیس، HTTP، فایل، Celery)، خطاهای صریح، توابعی که صدا می‌زند و (برای توابعِ سطحِ ماژول) جاهایی که صدایش می‌زنند و مسیرِ URL.
- docstringِ ماژول‌هایی که قبلاً انگلیسی بودند یک خطِ فارسی در ابتدایشان گرفتند (متنِ انگلیسیِ قبلی نگه داشته شد).

## ادامهٔ کار (برای بهبودِ کیفیتِ توضیح‌ها)

- خطِ اولِ docstringهای «ساخته‌شده از ساختارِ کد» را وقتی به هر تابع دست می‌زنید با یک جملهٔ دقیق جایگزین کنید (فقط همان خط را عوض کنید).
- بعد از هر تغییرِ مستندسازی: `python tools/check_comments_only.py` (باید «FAIL=0» بدهد).
