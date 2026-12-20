# آزمونِ سرتاسریِ واقعیِ product3d روی سرورِ پردازش (کارِ خودکارِ p3d-e2e در NM-Autopilot؛ پنهان، SYSTEM).
# پایتونِ venvs/product3d را پیدا و p3d_e2e.py را اجرا می‌کند؛ خروجی در e2e.log. e2e.done را فقط خودِ p3d_e2e.py پس از اجرای موفق می‌نویسد.
$ErrorActionPreference = 'Continue'
$k = $PSScriptRoot   # پوشهٔ کیتِ همین دور (C:\NM-Server\product3d-e2e یا product3d-e2e-<دور>)
$py = $null
foreach ($d in @('C:\NM-Server\node-data', 'C:\NM-Server\data', 'C:\NM-Server\processing\data')) {
  $c = Join-Path $d 'venvs\product3d\Scripts\python.exe'
  if (Test-Path $c) { $py = $c; break }
}
if (-not $py) { Add-Content -Path "$k\e2e.log" -Value "$(Get-Date -Format s) venvs\product3d missing - waiting"; exit 0 }
& $py -X utf8 "$k\p3d_e2e.py" $k *>> "$k\e2e.log"
exit 0
