# اسکریپت‌های سایتِ عمومی — `website/scripts`

بررسیِ ساخت (نبودِ نشانیِ localhost در JS)، همگام‌سازیِ نمونه‌کارها و آزمونِ مرورگریِ سایت.

## فایل‌ها

| فایل | کار |
|---|---|
| `check-static-no-localhost.mjs` | اسکریپتِ ساخت: اگر JavaScriptِ ارسالی به بازدیدکننده نشانیِ loopback داشت بیلد را رد می‌کند. |
| `site_browser_check.py` | آزمونِ مرورگریِ سایتِ عمومی (Playwright): فرمِ تماس، سربرگ روی گوشی و ۴۰۴ِ برنددار؛ اجرا: `python site_browser_check.py BASE_URL OUT_DIR [--submit]`. |
| `sync-showcase.mjs` | کپیِ خروجیِ واقعیِ نمونه به سایت و دوختنِ ویدیو (برای `public/showcase`). |
| `test-api-reach.mjs` | (nmpolish) آزمونِ واحدِ `lib/api.ts` بی‌شبکه: جوابِ خالی ≠ «backend unreachable»؛ اجرا: `node scripts/test-api-reach.mjs`. |

> نکته: این فایل با توضیحِ هر فایل در `docs/FILES-fa.md` و معماریِ کلی در `docs/ARCHITECTURE-fa.md` هماهنگ است. همهٔ تغییرِ این دستهٔ مستندسازی «فقط کامنت» بوده و با `tools/check_comments_only.py` اثبات شده است.
