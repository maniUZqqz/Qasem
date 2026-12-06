# ابزارهای عملیاتِ سرور — `deploy/nm/ops`

بکاپِ شبانه، نگهبانِ سلامت، reload بی‌وقفه، پاک‌سازیِ tmp، آزمون‌های شبانه، logrotate و cron؛ نصب با `install-ops.sh`.

## فایل‌ها

| فایل | کار |
|---|---|
| `install-ops.sh` | نصبِ ابزارهای عملیاتِ سرور (اسکریپت‌ها، logrotate، cron) idempotent. |
| `nm-backup` | بکاپِ شبانهٔ NM (دیتابیس‌ها با `sqlite3 .backup`، فایل‌ها، ۷ نسخهٔ آخر) ساعتِ ۰۳:۵۰ از cron. |
| `nm-logrotate.conf` | چرخشِ لاگ‌های NM (روزانه، ۱۴ نسخه، copytruncate). |
| `nm-nightly-tests` | اجرای شبانهٔ آزمون‌ها اپ‌به‌اپ با nice و قفلِ سنگین؛ خروجی `test-report.json` برای صفحهٔ «خودآزمایی». |
| `nm-ops.cron` | زمان‌بندیِ کارهای عملیات در `/etc/cron.d/nm-ops` (نگهبان، بکاپ، پاک‌سازیِ tmp، آزمون‌های شبانه). |
| `nm-reload` | بازنشانیِ بی‌وقفهٔ gunicorn با سیگنال HUP (به‌جای `systemctl restart nm-web`). |
| `nm-insight-ghosts` | (دستیِ یک‌باره، نه کرون) پاک‌سازیِ «بازدیدکنندهٔ شبح» nm_insight: بدونِ آرگومان فقط گزارش؛ با `--apply` اول نسخهٔ sqlite3-backup در `/root/backups/nm_lofix-<تاریخ>/` و سنجشِ آن، بعد حذفِ شبح‌ها. |
| `nm-tmp-sweep` | پاک‌سازیِ روزانهٔ پس‌ماندهٔ آزمون‌ها در `/tmp` (فقط نام‌های مشخص و قدیمی‌تر از یک روز). |
| `nm-watchdog` | نگهبانِ `/healthz` هر دو دقیقه؛ پس از سه شکستِ پشتِ‌هم nm-web را ری‌استارت می‌کند. |

> نکته: این فایل با توضیحِ هر فایل در `docs/FILES-fa.md` و معماریِ کلی در `docs/ARCHITECTURE-fa.md` هماهنگ است. همهٔ تغییرِ این دستهٔ مستندسازی «فقط کامنت» بوده و با `tools/check_comments_only.py` اثبات شده است.
