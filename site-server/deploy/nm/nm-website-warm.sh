#!/usr/bin/env bash
# گرم‌کردنِ سایتِ عمومی بعد از ری‌استارت (sweep4، ۱۴۰۵/۰۹/۲۲):  bash deploy/nm/nm-website-warm.sh
#
# چرا: درست بعد از `systemctl restart nm-website` اگر بک‌اند هنوز بالا نیامده یا زیرِ بار است، صفحه‌های نمونه‌کار/پرسش‌ها/وبلاگ با «کپیِ داخلِ مخزن»
# ساخته می‌شوند («backend unreachable — using the copy in this repo») و Next همان صفحه را تا پایانِ revalidate (۱۲۰ تا ۳۰۰ ثانیه) نگه می‌دارد.
# `lib/api.ts` حالا پیش از تسلیم یک بار دوباره (با مهلتِ بلندتر) می‌پرسد؛ این اسکریپت لایهٔ دوم است:
#   ۱) تا ۱۸۰ ثانیه منتظرِ جوابِ بک‌اند (`/api/v1/version/`) می‌ماند؛
#   ۲) صفحه‌های اصلی را یک‌بار از روی :3001 می‌خواند تا پیش از بازدیدکننده با دادهٔ زنده ساخته شوند؛
#   ۳) اگر در لاگِ سرویس از زمانِ شروع «backend unreachable» دید: کشِ برچسب‌دارِ Next را با وب‌هوکِ خودِ سایت (`/api/revalidate`، رمز از
#      website/.env.production.local — در کد نیست) باطل می‌کند، از پنجرهٔ revalidate می‌گذرد، صبر می‌کند تا بک‌اند زیرِ ۳ ثانیه جواب بدهد و صفحه‌ها را
#      دو بار می‌خواند (بارِ اول ساختِ تازه را در پس‌زمینه شروع می‌کند، بارِ دوم نسخهٔ تازه را می‌گیرد).
# nmpolish (۱۴۰۵/۰۹/۲۸): علتِ اصلیِ آن پیام پس از ری‌استارت «جوابِ خالی» ِ بک‌اند بود، نه کندی؛ lib/api.ts حالا جوابِ خالی را «empty» لاگ می‌کند و
#   «backend unreachable» فقط برای قطعیِ واقعی می‌ماند — این اسکریپت لایهٔ دومِ همان حالتِ واقعی است.
# فقط می‌خواند (GET) و کشِ خودِ سایت را باطل می‌کند؛ هیچ داده‌ای را عوض نمی‌کند و همیشه با کدِ ۰ برمی‌گردد (خطا نباید ری‌استارت را بشکند).
# اجرای خودکار پس از هر شروعِ سرویس: deploy/nm/nm-website.service.d/warm.conf (در پس‌زمینه؛ شروعِ سرویس را معطل نمی‌کند).
#
# متغیرها: NM_API (پیش‌فرض http://127.0.0.1:8040)، NM_SITE (پیش‌فرض http://127.0.0.1:3001)، NM_WARM_UNIT (پیش‌فرض nm-website)،
#          NM_WARM_ENV (پیش‌فرض website/.env.production.local کنارِ همین مخزن)، NM_WARM_WINDOW (پیش‌فرض ۳۰۵ ثانیه = بلندترین revalidate + ۵)
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"
API="${NM_API:-http://127.0.0.1:8040}"
SITE="${NM_SITE:-http://127.0.0.1:3001}"
UNIT="${NM_WARM_UNIT:-nm-website}"
ENVF="${NM_WARM_ENV:-$HERE/../../website/.env.production.local}"
WINDOW="${NM_WARM_WINDOW:-305}"
PATHS=(/ /fa /en /fa/showcase /en/showcase /fa/faq /en/faq /fa/blog /en/blog /fa/pricing /en/pricing)
TAGS='{"tags":["articles","categories","plans","showcase","settings"]}'
SINCE="$(date '+%Y-%m-%d %H:%M:%S')"

say() { echo "[warm] $*"; }

# همهٔ صفحه‌ها را یک بار می‌خواند (فقط GET؛ خروجی دور ریخته می‌شود)
read_pages() {
  for p in "${PATHS[@]}"; do
    curl -s -m 60 -o /dev/null "$SITE$p" || true
  done
}

# آیا از SINCE تا حالا صفحه‌ای «کپیِ داخلِ مخزن» را به‌کار برده؟ (لاگِ سرویس)
fell_back() {
  command -v journalctl >/dev/null 2>&1 && journalctl -u "$UNIT" --since "$SINCE" --no-pager 2>/dev/null | grep -q "backend unreachable"
}

# کشِ برچسب‌دارِ Next را با وب‌هوکِ خودِ سایت باطل می‌کند (رمز فقط از فایلِ env ِ سرور خوانده می‌شود)
revalidate_tags() {
  local secret=""
  [ -r "$ENVF" ] && secret="$(grep -E '^REVALIDATE_SECRET=' "$ENVF" | tail -1 | cut -d= -f2- | tr -d "\"'\r")"
  if [ -z "$secret" ]; then say "no REVALIDATE_SECRET readable; waiting for the cache window only"; return 0; fi
  curl -s -m 20 -o /dev/null -X POST -H "Content-Type: application/json" -H "x-revalidate-secret: $secret" -d "$TAGS" "$SITE/api/revalidate" || true
}

# ۱) بک‌اند جواب بدهد
for _ in $(seq 1 36); do
  curl -fsS -m 5 "$API/api/v1/version/" >/dev/null 2>&1 && break
  sleep 5
done
curl -fsS -m 5 "$API/api/v1/version/" >/dev/null 2>&1 || say "backend did not answer in 180 s; warming anyway"
# … و خودِ Next روی :3001 گوش بدهد (درست پس از شروعِ سرویس چند ثانیه طول می‌کشد)
for _ in $(seq 1 24); do
  [ "$(curl -s -m 5 -o /dev/null -w '%{http_code}' "$SITE/" 2>/dev/null)" != "000" ] && break
  sleep 5
done

# ۲) صفحه‌ها را بخوان
read_pages
if ! fell_back; then
  say "all pages rendered from the live backend"
  exit 0
fi

# ۳) صفحه‌ای کپیِ مخزن را کش کرده: باطل‌کردن + گذشتن از پنجره + (وقتی بک‌اند سرحال است) دو بار خواندن.
# (`announce` در lib/api.ts هر موضوع را فقط یک بار در هر پروسه لاگ می‌کند؛ پس بعد از این، لاگ دیگر نشانهٔ قابلِ اتکایی نیست و دورِ دوم نداریم.)
say "a page used the repo copy; revalidating and reading again after ${WINDOW}s"
revalidate_tags
sleep "$WINDOW"
for _ in $(seq 1 12); do
  curl -fsS -m 3 "$API/api/v1/version/" >/dev/null 2>&1 && break        # بک‌اند در کمتر از ۳ ثانیه جواب بدهد
  sleep 5
done
read_pages
sleep 10
read_pages
say "pages read again after the cache window (backend answering); the cached repo copy is replaced"
exit 0
