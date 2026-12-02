# مبدلِ قطعه‌های React/Tailwind — `deploy/c21`

جعبه‌ابزارِ سمتِ سرور برای تبدیلِ قطعه‌های عمومیِ 21st.dev (فقط مجوزِ آزاد) به HTMLِ ایستا و RTL برای سایت‌ساز؛ جدا از node_modules پنل در `/opt/nm-c21` نصب می‌شود. توضیحِ کامل: `docs/c21-crawler.md`.

## فایل‌ها

| فایل | کار |
|---|---|
| `README.md` | توضیحِ مبدلِ قطعه‌های React/Tailwind (کاتالوگِ 21st.dev) به HTMLِ ایستا. |
| `convert.mjs` | مبدلِ سمتِ سرور: قطعهٔ React/Tailwind ⇒ HTML ایستا + CSSِ محدودشده (بدونِ مرورگر)؛ `node convert.mjs job.json out.json`. |
| `extras.css` | انیمیشن‌های رایجِ کتابخانه‌های قطعه (marquee، fade، accordion …) که tailwind.config آن‌ها را ندارد. |
| `install.sh` | نصب/تازه‌سازیِ جعبه‌ابزارِ مبدل در `/opt/nm-c21` (idempotent؛ نیازمندِ Node 20). |
| `package.json` | وابستگی‌های جعبه‌ابزارِ مبدلِ c21 (جدا از node_modules پنل). |
| `rtl_check.py` | بررسیِ RTL/موبایلِ قطعه‌های تبدیل‌شده در مرورگرِ واقعی (Playwright). |
| `shims.mjs` | جایگزین‌های امنِ کتابخانه‌هایی که قطعه‌های React معمولاً import می‌کنند (cn، motion، آیکون …) برای خروجیِ ایستا. |
| `shims_interact.mjs` | جایگزین‌های اجزای تعاملی (آکاردئون، تب …) که همهٔ پنل‌ها را در HTML می‌گذارند تا runtime سایت بازشان کند. |

> نکته: این فایل با توضیحِ هر فایل در `docs/FILES-fa.md` و معماریِ کلی در `docs/ARCHITECTURE-fa.md` هماهنگ است. همهٔ تغییرِ این دستهٔ مستندسازی «فقط کامنت» بوده و با `tools/check_comments_only.py` اثبات شده است.
