# نصب و عملیاتِ NMarketing روی سرور — `deploy/nm`

اسکریپتِ نصب، واحدهای systemd، nginx، ابزارِ دامنه، autopush و پوشه‌های `ops/` و `checks/`. راهنمای کاملِ فارسی: `README_FA.md` در همین پوشه.

## فایل‌ها

| فایل | کار |
|---|---|
| `README_FA.md` | نصب و بازگردانیِ NMarketing روی سرورِ سایت: چیدمانِ پوشه‌ها، سرویس‌ها و پورت‌ها. |
| `build-kit-packages.sh` | ساختِ دو بستهٔ دانلودیِ نودهای پردازش (کیت برنامه‌ها و مدل‌ها) بعد از جابه‌جاییِ سرور. |
| `bump-version.sh` | بالا بردنِ شمارهٔ نسخهٔ NMarketing (۲٫۶۰ ⇒ ۲٫۶۱)؛ از install.sh و autopush هم صدا زده می‌شود. `--stamp-commit <هش>` فقط commit ِ build.json را عوض می‌کند (autopush بعد از push صدایش می‌زند). |
| `env.production` | الگوی `backend/.env` ِ تولید (install.sh جای‌نگهدارها را پر می‌کند). |
| `git-autopush.sh` | همگام‌سازیِ کدِ سرور با مخزنِ عمومیِ GitHub (دو پوشه: site-server و processing-server) هر ۶ ساعت. build.json ِ آینه commit ِ خالی دارد؛ بعد از push هشِ HEAD روی build.json ِ سرور نوشته می‌شود. **ساخت‌های سایت و پنل هرگز در آینه نمی‌مانند** (دورِ دومِ لفت‌اوور): `website/.next*` (از جمله `.next.prev-*` و `.next.failed-*`) و `frontend/dist.*` هم از rsync کنار گذاشته می‌شوند و اگر در اجراهای پیشین رفته باشند در هر اجرا از آینه پاک می‌شوند (rsync بدونِ `--delete-excluded` چیزِ مستثنی را پاک نمی‌کند، پس پاک‌سازیِ صریح هم هست)؛ آزمون: `apps.common.tests_autopush_mirror`. پوشهٔ بازگشتِ ساخت را بیرون از درختِ اجرا نگه دارید (مثلاً `/root/backups/<کار>/`)، نه کنارِ `website/.next`.
| `install-img2code.sh` | نصبِ وابستگی‌های «تصویر به کد» (tesseract، بستهٔ mv2code) بدونِ torch. |
| `install.sh` | نصب/به‌روزرسانیِ کاملِ NMarketing روی سرور (venv، .env، migrate، ساختِ پنل، systemd، nginx)؛ idempotent. |
| `nginx-port_8040.conf` | nginx ِ پورتِ 8040: سایتِ عمومی `/`، پنل `/panel/`، جنگو `/api/ /admin/ …`، فایل‌های ایستا. |
| `nm-celery-beat.service` | سرویسِ systemd ِ celery beat (زمان‌بندِ کارهای دوره‌ای). |
| `nm-insight-geoip.service` | تنها به‌روزرسانی‌کنندهٔ فایلِ GeoIPِ مشترکِ NM، چغر و InstAI (`/var/lib/nm-insight-geoip/`)؛ دانلود در فایلِ موقت، سنجش و rename اتمی. |
| `nm-insight-geoip.timer` | تایمرِ systemd: ماهی یک بار (روزِ ۳، ۰۴:۱۰) `nm-insight-geoip.service` را اجرا می‌کند. |
| `nm-celery-node.service` | سرویسِ systemd ِ کارگرِ celery برای کارهای وابسته به نودِ پردازش (صف‌های ai و gpu). |
| `nm-celery.service` | سرویسِ systemd ِ کارگرِ celery ِ صفِ عمومی (کارهای دقیقه‌ای و نگهداری). |
| `nm-domain.sh` | پوستهٔ نازکِ فراخوانیِ `nm_domain.py` (نصب با symlink در `/root/nm-domain.sh`). |
| `nm-website-warm.sh` | (sweep4) پس از هر شروعِ `nm-website` (خودکار با `nm-website.service.d/warm.conf`، یا دستی): منتظرِ بک‌اند و خودِ Next می‌ماند، صفحه‌های اصلی را یک‌بار می‌خواند تا پیش از بازدیدکننده با دادهٔ زنده ساخته شوند؛ اگر «backend unreachable» در لاگ دید، کشِ برچسب‌دارِ Next را با وب‌هوکِ خودِ سایت باطل می‌کند (رمز از `website/.env.production.local`، نه از کد)، از پنجرهٔ revalidate می‌گذرد و صفحه‌ها را دوباره می‌خواند. فقط GET و باطل‌کردنِ کش؛ کدِ خروجِ ۰.  nmpolish: علتِ اصلیِ «backend unreachable» جوابِ خالیِ بک‌اند بود (اصلاح در `website/lib/api.ts`)؛ این اسکریپت فقط برای قطعیِ واقعی است. |
| `nm-website.service.d/warm.conf` | (sweep4) drop-in ِ systemd: `ExecStartPost` که `nm-website-warm.sh` را در پس‌زمینه اجرا می‌کند (شروعِ سرویس را معطل نمی‌کند). نصب: کپی در `/etc/systemd/system/nm-website.service.d/` و `systemctl daemon-reload`. |
| `nm-git-autopush.service` | واحدِ systemd ِ oneshot که `git-autopush.sh` را اجرا می‌کند. |
| `nm-git-autopush.timer` | تایمرِ systemd: هر ۶ ساعت (و ۱۵ دقیقه پس از بوت) autopush. |
| `nm-up3d-orchestrator.service` | سرویسِ systemd ِ هماهنگ‌کنندهٔ ویدیوی سه‌بعدی (برنامه‌ریزی، پیش‌پردازش، QC، مونتاژ). |
| `nm-up3d-worker.service` | سرویسِ systemd ِ کارگرِ رندرِ CPU سه‌بعدی (فقط پیش‌نمایش/انیماتیک). |
| `nm-web.service` | سرویسِ systemd ِ gunicorn ِ جنگو روی ‎:8041. |
| `nm-website.service` | سرویسِ systemd ِ سایتِ عمومی (Next.js روی ‎:3001). |
| `nm.sh` | مدیریتِ سریعِ سرویس‌ها: `status\|restart\|stop\|start\|logs\|update`. |
| `nm_domain.py` | ابزارِ «دامنه و SSL»: نشاندنِ NM روی دامنهٔ مالک با HTTPS (Let's Encrypt)، بررسیِ DNS و وضعیت؛ پشتِ `nm-domain.sh`. |
| `requirements-img2code.txt` | وابستگی‌های افزودهٔ «تصویر به کد» (mv2code با commit ِ سنجاق‌شده). |
| `post-r6-cleanup.sh` | پاک‌سازیِ یک‌بارهٔ پس‌ماندهٔ دورِ ششم (`--apply`): املای «اباوان» در `data/abaone-brief.json`، حذفِ `frontend/dist.prev-abaone*` فقط وقتی پنلِ جاری سالم است، و ردیف‌های آزمونِ بازبین در آمارِ بازدید. بدونِ `--apply` فقط می‌گوید چه می‌کرد. |
| `retire-old.sh` | بازنشستگیِ نسخه‌های مستقلِ قدیمی (سایت‌سازِ solo و پنلِ 3D) پس از وارسیِ سایتِ یکپارچه. |
| `run-marketing-plan.sh` | ساخت و اجرای «برنامهٔ بازاریابی» برای یک فروشگاه پس از استقرار. |
| `uiux-mirror.sh` | آینهٔ مخزنِ ui-ux-pro-max-skill (MIT) روی سرور برای ورودِ سبک‌ها. |

## زیرپوشه‌ها

- `checks/` — بررسی‌های مرورگری و پاک‌بودن (جزئیات: `checks/README-fa.md`)
- `ops/` — ابزارهای عملیاتِ سرور (جزئیات: `ops/README-fa.md`)
- `wheels/` — 3 فایل

> نکته: این فایل با توضیحِ هر فایل در `docs/FILES-fa.md` و معماریِ کلی در `docs/ARCHITECTURE-fa.md` هماهنگ است. همهٔ تغییرِ این دستهٔ مستندسازی «فقط کامنت» بوده و با `tools/check_comments_only.py` اثبات شده است.
