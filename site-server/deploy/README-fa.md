# استقرار و عملیات — `deploy`

هر چیزی که NM را روی سرور نصب، اجرا و نگهداری می‌کند: نصب (`nm/install.sh`)، واحدهای systemd، nginx، ابزارهای عملیات (`nm/ops/`: بکاپ، نگهبان، آزمون‌های شبانه، reload)، دامنه/SSL (`nm/nm_domain.py`)، autopush به GitHub، مبدلِ قطعه‌های 21st (`c21/`)، شبیه‌سازیِ نود (`node/sim/`). فایل‌های بالادستیِ `backup.sh` و `nginx.conf` برای نسخهٔ docker-compose‌اند.

## فایل‌ها

| فایل | کار |
|---|---|
| `README.md` | راهنمای استقرارِ Docker/compose (قدیمی‌تر از نصبِ systemd ِ `deploy/nm`). |
| `backup.sh` | دامپِ شبانهٔ پایگاه‌دادهٔ PostgreSQL در نسخهٔ docker-compose (pg_dump فشرده با پاک‌سازیِ فایل‌های قدیمی). |
| `nginx.conf` | nginx ِ reverse proxy برای نسخهٔ docker-compose: سایت در `/`، API زیرِ `/api`، فایل‌ها زیرِ `/media`. |

## زیرپوشه‌ها

- `c21/` — مبدلِ قطعه‌های React/Tailwind (جزئیات: `c21/README-fa.md`)
- `nm/` — نصب و عملیاتِ NMarketing روی سرور (جزئیات: `nm/README-fa.md`)
- `node/` — 17 فایل

## اگر خواستید چیزی را عوض کنید

- پورت/مسیرهای nginx ⇐ `nm/nginx-port_8040.conf`
- تنظیمِ سرویس (نخ‌ها، پورت) ⇐ `nm/nm-*.service` سپس `systemctl daemon-reload`
- زمان‌بندیِ کارهای سرور ⇐ `nm/ops/nm-ops.cron`

> نکته: این فایل با توضیحِ هر فایل در `docs/FILES-fa.md` و معماریِ کلی در `docs/ARCHITECTURE-fa.md` هماهنگ است. همهٔ تغییرِ این دستهٔ مستندسازی «فقط کامنت» بوده و با `tools/check_comments_only.py` اثبات شده است.
