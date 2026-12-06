#!/bin/bash
# ═══════════════════════════════════════════════════════════════════════════
#  post-r6-cleanup — پاک‌سازیِ پس‌ماندهٔ دورِ ششم روی سرورِ سایت (یک‌بار، بعد از استقرارِ بستهٔ minors)
#
#  سه کار؛ هر کدام فقط همان چیزی را می‌کند که گفته و هیچ‌چیزِ دیگری را لمس نمی‌کند:
#   ۱) data/abaone-brief.json: املای «آباوان» ⇒ «اباوان» (نسخهٔ پیش از اصلاح کنارش می‌ماند: abaone-brief.json.bak-r6).
#      فایلِ پس از اصلاح باید JSONِ معتبر باشد وگرنه نسخهٔ اول برمی‌گردد.
#   ۲) frontend/dist.prev-abaone و frontend/dist.prev-abaone-fix (بازگرداندنیِ ساخت‌های ABAone): فقط اگر پنلِ جاری «سالم» باشد
#      (dist/index.html هست و هر فایلِ محلیِ آن — js/css/… — موجود و ناتهی است؛ و اگر NM_HEALTH_URL داده شده، آن نشانی ۲۰۰ می‌دهد).
#      نام‌ها دقیق‌اند؛ هیچ dist.prev-* ِ دیگری (abfix، insightnm، leftovers-nm، …) پاک نمی‌شود.
#   ۳) ردیف‌های آزمونِ بازبین در آمارِ بازدید (manage.py insight_clean_review_rows)، فقط وقتی NM_SKIP_INSIGHT=1 نباشد.
#
#  استفاده:   post-r6-cleanup.sh            ⇒ فقط می‌گوید چه می‌کرد (dry-run)
#             post-r6-cleanup.sh --apply    ⇒ انجام می‌دهد
#  متغیرها:   NM_ROOT (پیش‌فرض: دو پوشه بالاتر از همین فایل)   NM_HEALTH_URL (مثلاً http://127.0.0.1:8040/panel/)
#             NM_PYTHON (پیش‌فرض $NM_ROOT/venv/bin/python)   NM_SKIP_INSIGHT=1 ⇒ گامِ ۳ را رد کن
#  خروجی: ۰ = همه‌چیز درست (یا چیزی لازم نبود)؛ ۳ = پنلِ جاری سالم نیست و dist.prev-abaone* عمداً نگه داشته شد.
# ═══════════════════════════════════════════════════════════════════════════
set -u
SELF_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" 2>/dev/null && pwd)"
ROOT="${NM_ROOT:-$(cd "$SELF_DIR/../.." 2>/dev/null && pwd)}"
APPLY=0
[ "${1:-}" = "--apply" ] && APPLY=1
RC=0

case "$ROOT" in
  /|/root|/home|/usr|/var|/etc|"") echo "post-r6-cleanup: ریشهٔ نامعتبر «$ROOT»" >&2; exit 2 ;;
esac
[ -d "$ROOT" ] || { echo "post-r6-cleanup: پوشهٔ $ROOT نیست" >&2; exit 2; }
say() { echo "$*"; }
mode() { [ "$APPLY" = 1 ] && echo "انجام شد" || echo "(dry-run؛ با --apply انجام می‌شود)"; }

# ── ۱) املای برندِ ABAone در بریفِ قدیمی ─────────────────────────────────────────────
BRIEF="$ROOT/data/abaone-brief.json"
if [ -f "$BRIEF" ] && grep -q "آباوان" "$BRIEF"; then
  n=$(grep -o "آباوان" "$BRIEF" | wc -l | tr -d ' ')
  say "۱) abaone-brief.json: $n بار «آباوان» ⇒ «اباوان» $(mode)"
  if [ "$APPLY" = 1 ]; then
    cp -p -- "$BRIEF" "$BRIEF.bak-r6"
    sed -i 's/آباوان/اباوان/g' "$BRIEF"
    if ! python3 -c 'import json,sys; json.load(open(sys.argv[1], encoding="utf-8"))' "$BRIEF" 2>/dev/null; then
      cp -p -- "$BRIEF.bak-r6" "$BRIEF"
      say "   ✗ فایلِ اصلاح‌شده JSONِ معتبر نبود؛ نسخهٔ اول برگردانده شد"
      RC=1
    fi
  fi
else
  say "۱) abaone-brief.json: چیزی برای اصلاح نیست"
fi

# ── ۲) بازگرداندنیِ ساختِ ABAone، فقط وقتی پنلِ جاری سالم است ───────────────────────────
DIST="$ROOT/frontend/dist"
healthy() {
  [ -f "$DIST/index.html" ] || { say "   ✗ $DIST/index.html نیست"; return 1; }
  python3 - "$DIST" <<'PY' || return 1
import re, sys
from pathlib import Path
dist = Path(sys.argv[1])
html = (dist / "index.html").read_text(encoding="utf-8", errors="replace")
bad = []
for ref in re.findall(r'(?:src|href)="(/panel/[^"#?]+)"', html):
    p = dist / ref[len("/panel/"):]
    if not p.is_file() or p.stat().st_size == 0:
        bad.append(ref)
if bad:
    print("   ✗ فایل‌های ناموجود/خالی در dist:", ", ".join(bad[:5]))
    sys.exit(1)
PY
  if [ -n "${NM_HEALTH_URL:-}" ]; then
    code="$(curl -s -o /dev/null -m 10 -w '%{http_code}' "$NM_HEALTH_URL" 2>/dev/null || echo 000)"
    [ "$code" = "200" ] || { say "   ✗ $NM_HEALTH_URL پاسخِ $code داد"; return 1; }
  fi
  return 0
}
found=0
for name in dist.prev-abaone dist.prev-abaone-fix; do
  [ -d "$ROOT/frontend/$name" ] && found=$((found + 1))
done
if [ "$found" -gt 0 ]; then
  if healthy; then
    for name in dist.prev-abaone dist.prev-abaone-fix; do
      d="$ROOT/frontend/$name"
      [ -d "$d" ] || continue
      size="$(du -sk -- "$d" 2>/dev/null | cut -f1)"
      say "۲) $name (${size:-?} KB) $(mode)"
      if [ "$APPLY" = 1 ]; then
        # نامِ دقیق؛ هرگز الگو/ستاره: هیچ dist.prev-* ِ دیگری دست نمی‌خورد
        [ -L "$d" ] && { say "   ✗ $name پیوندِ نمادین است؛ نگه داشته شد"; RC=1; continue; }
        rm -rf -- "$d"
      fi
    done
  else
    say "۲) پنلِ جاری سالم نیست ⇒ dist.prev-abaone* نگه داشته شد (بازگرداندنی لازم می‌شود)"
    RC=3
  fi
else
  say "۲) dist.prev-abaone* نیست"
fi

# ── ۳) ردیف‌های آزمونِ بازبین در آمارِ بازدید ───────────────────────────────────────────
if [ "${NM_SKIP_INSIGHT:-0}" = "1" ]; then
  say "۳) آمارِ بازدید: رد شد (NM_SKIP_INSIGHT=1)"
else
  PY="${NM_PYTHON:-$ROOT/venv/bin/python}"
  if [ -x "$PY" ] && [ -f "$ROOT/backend/manage.py" ]; then
    say "۳) ردیف‌های آزمونِ بازبین در آمارِ بازدید:"
    if [ "$APPLY" = 1 ]; then
      ( cd "$ROOT/backend" && "$PY" -X utf8 manage.py insight_clean_review_rows --apply ) || RC=1
    else
      ( cd "$ROOT/backend" && "$PY" -X utf8 manage.py insight_clean_review_rows ) || RC=1
    fi
  else
    say "۳) پایتونِ پروژه پیدا نشد؛ دستی اجرا کنید: manage.py insight_clean_review_rows [--apply]"
  fi
fi
exit "$RC"
