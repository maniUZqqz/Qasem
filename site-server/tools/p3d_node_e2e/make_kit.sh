#!/bin/bash
# make_kit.sh - کیتِ آزمونِ سرتاسریِ واقعیِ product3d برای سرورِ پردازش را می‌سازد: $S/kit.zip (کدِ processing/product3d همین مخزن، ۴ عکسِ واقعیِ محصول، اسکریپت‌ها).
# ورودی (متغیرِ محیط): S پوشهٔ خروجی (پیش‌فرض /root/stage/product3d-e2e)، MEDIA پوشهٔ عکس‌های محصولِ NM، CHG_MEDIA پوشهٔ کاتالوگِ تجهیزاتِ چغر.
# ENGINES (اختیاری، مثلاً «hunyuan» یا «triposr,hunyuan»): موتورهای این دور ⇐ kit/e2e.json (دور تا نصبِ همهٔ آن‌ها منتظر می‌ماند).
# عکس‌ها: سه محصولِ ABAone (شیر توپی، زانویی، آبپاش) و فوم‌رولرِ کاتالوگِ چغر — همه عکسِ کالا، بی دادهٔ شخصی. اثرِ جانبی: فقط پوشهٔ $S/kit و $S/kit.zip.
set -e
HERE=$(cd "$(dirname "$0")" && pwd); REPO=$(cd "$HERE/../.." && pwd)
S=${S:-/root/stage/product3d-e2e}; K=$S/kit; SRC=$REPO/processing; mkdir -p "$S"
rm -rf "$K"; mkdir -p $K/code/product3d $K/photos
cp $SRC/product3d/*.py $K/code/product3d/
cp $SRC/photo_matting.py $K/code/
cp $HERE/p3d_e2e.py $K/p3d_e2e.py
cp $HERE/e2e.ps1 $K/e2e.ps1
M=${MEDIA:-/var/www/NM/upmarket/backend/media/products/images}; C=${CHG_MEDIA:-/www/wwwroot/Cheghar/backend/gym/media/equipment_catalog}
$REPO/venv/bin/python - <<EOF
from PIL import Image
import json
src = [("$M/b1c3689301bb.webp", "abaone-27-ball-valve.jpg", "ABAone 27 شیر توپی پلیمری"),
       ("$M/0fd66edfa106.webp", "abaone-38-elbow.jpg", "ABAone 38 زانویی پلیمری پیچی رزوه ای 90°"),
       ("$M/29f033e5b483.webp", "abaone-34-sprinkler.jpg", "ABAone 34 آبپاش تمام دور اورمیا"),
       ("$C/cat-25.jpg", "chagher-foam-roller.jpg", "چغر — فوم‌رولر (کاتالوگِ تجهیزات)")]
rows = []
for s, d, label in src:
    im = Image.open(s).convert("RGB")
    im.save("$K/photos/" + d, quality=92)
    rows.append({"file": d, "label": label, "dims_cm": None, "size": im.size})
json.dump(rows, open("$K/photos.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(rows)
EOF
if [ -n "${ENGINES:-}" ]; then python3 -c "import json,sys; json.dump({'engines': [e for e in sys.argv[1].split(',') if e]}, open('$K/e2e.json', 'w'))" "$ENGINES"; fi
cd $K && rm -f $S/kit.zip && python3 -c "import shutil; shutil.make_archive('$S/kit', 'zip', '$K')"
ls -la $S/kit.zip; echo KIT-OK
