#!/bin/bash
# when_pc_up.sh - آزمونِ سرتاسریِ واقعیِ product3d وقتی سرورِ پردازش (DESKTOP-D1292JE) روشن شد — خودکار، از cron (/etc/cron.d/nm-p3d-e2e، هر ۱۰ دقیقه).
# ۱) کیت را روی PC می‌گذارد و کارِ p3d-e2e را در NM-Autopilot ثبت می‌کند (Autopilot تا نوشته‌شدنِ e2e.done هر ۱۰ دقیقه امتحان می‌کند).
# ۲) پس از e2e.done نتیجه‌ها (summary.json، compare.jpg، پوسترها، result.json) را به $S/real/ می‌آورد و cron ِ خودش را برمی‌دارد.
# هیچ چیزی را روی PC پاک یا ری‌استارت نمی‌کند. لاگ: $S/pc.log
set -u
S=${S:-$(cd "$(dirname "$0")" && pwd)}; L=$S/pc.log   # S = همان پوشهٔ make_kit.sh (kit.zip و همین اسکریپت این‌جاست)
# هر دور پوشهٔ خودش را دارد: /root/stage/product3d-e2e[-<دور>] ⇐ پوشهٔ PC: C:\NM-Server\<همان نام>، کار: p3d-e2e[-<دور>]، cron: /etc/cron.d/nm-<همان نام>
N=$(basename "$S"); J=${N/product3d-/p3d-}; W='C:\NM-Server\'$N; CR=/etc/cron.d/nm-$N
[ "$N" = product3d-e2e ] && CR=/etc/cron.d/nm-p3d-e2e
exec 9>$S/pc.lock; flock -n 9 || exit 0
[ -f $S/pulled ] && { rm -f $CR; exit 0; }
O="-i /root/.ssh/pc_admin -o BatchMode=yes -o LogLevel=ERROR -o UserKnownHostsFile=/root/.ssh/pc_known_hosts -o StrictHostKeyChecking=yes -o HostKeyAlias=[127.0.0.1]:22302 -o ConnectTimeout=20"
P=""; for p in 22302 22303; do timeout 60 ssh $O -p $p Dragon@127.0.0.1 "echo ok" 2>/dev/null | grep -q ok && { P=$p; break; }; done
[ -z "$P" ] && exit 0
pcps() { timeout 600 ssh $O -p $P Dragon@127.0.0.1 "powershell -NoProfile -NonInteractive -Command \"$1\"" 2>&1 | tr -d '\r'; }
if [ ! -f $S/registered ]; then
  echo "$(date '+%F %T') PC up via $P - copying kit" >> $L
  timeout 900 scp $O -P $P $S/kit.zip Dragon@127.0.0.1:C:/NM-Server/$N.zip >> $L 2>&1 || { echo "copy failed" >> $L; exit 0; }
  pcps "New-Item -ItemType Directory -Force $W | Out-Null; Expand-Archive -Force $W.zip $W; Remove-Item $W.zip; 'unzipped'" >> $L
  pcps "if (Test-Path $W\\e2e.ps1) { 'KIT-OK' }" | grep -q KIT-OK || { echo "kit not unpacked" >> $L; exit 0; }
  /root/gpu-node/pc-add-job.sh -Name $J -Priority 55 -Command powershell.exe \
     -CmdArgs "-NoProfile -NonInteractive -WindowStyle Hidden -ExecutionPolicy Bypass -File $W\\e2e.ps1" \
     -DoneFlag "$W\\e2e.done" -RunningMatch "$N" -RunNow >> $L 2>&1 && touch $S/registered && echo "$(date '+%F %T') registered $J" >> $L
  exit 0
fi
st=$(pcps "if (Test-Path $W\\e2e.done) { 'DONE' } else { 'WAIT' }; Get-Content $W\\e2e.log -Tail 3 -EA 0")
echo "$(date '+%F %T') $(echo "$st" | tr '\n' ' ' | cut -c1-300)" >> $L
echo "$st" | head -1 | grep -q DONE || exit 0
mkdir -p $S/real
for f in summary.json compare.jpg e2e.log photos.json; do timeout 300 scp $O -P $P "Dragon@127.0.0.1:C:/NM-Server/$N/$f" $S/real/ >> $L 2>&1; done
for k in $(python3 -c "import json;print(' '.join(r['key'] for r in json.load(open('$S/real/summary.json',encoding='utf-8'))['rows']))"); do
  mkdir -p $S/real/$k
  for f in result.json poster.jpg angle_front.jpg angle_left34.jpg angle_top.jpg run.log; do timeout 300 scp $O -P $P "Dragon@127.0.0.1:C:/NM-Server/$N/results/$k/$f" $S/real/$k/ >> $L 2>&1; done
done
touch $S/pulled; echo "$(date '+%F %T') results pulled to $S/real" >> $L; echo DONE >> $L
rm -f $CR
