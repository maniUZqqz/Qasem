# activate.ps1 - روی سیستمِ دوم، بعد از رسیدنِ فایل‌ها: برنامه‌ها را ثبت و روشن می‌کند. (pair.py آن را با دسترسیِ SYSTEM و پنهان اجرا می‌کند)
#   -Phase stop  : برنامهٔ پردازشِ همین سیستم را می‌ایستاند تا نسخه‌ها عوض شوند
#   -Phase start : پیش‌نیازها، ثبتِ وظیفه‌های ویندوز، روشن کردن و وارسی
#   -Phase sync  : فقط دوباره روشن کردن (هم‌گام‌سازیِ شبانه)
# هر نتیجه یک خط است:  OK|کلید|متنِ فارسی   یا   NO|کلید|متنِ فارسی   (پنجرهٔ فارسی همین را نشان می‌دهد)
# قاعده: چیزی که خودِ این سیستم از قبل دارد (وظیفه، اتصال، کلید، نام) عوض نمی‌شود؛ فقط کم‌ها اضافه می‌شود.
param([string]$Phase, [string]$User, [string]$UserHome, [string]$Code, [string]$Data, [string]$Comfy, [string]$Ollama, [string]$OllamaOwn = '0', [string]$Fresh = '0')
$ErrorActionPreference = 'Continue'; $ProgressPreference = 'SilentlyContinue'
[Console]::OutputEncoding = New-Object Text.UTF8Encoding $false
$NM = 'C:\NM-Server'; $PAIR = "$NM\pair"; $T = "$NM\tools"
$cfg = Get-Content "$PAIR\pair.json" -Raw -Encoding UTF8 | ConvertFrom-Json
function Out-Step([bool]$ok, [string]$key, [string]$text) { Write-Output ("{0}|{1}|{2}" -f $(if ($ok) { 'OK' } else { 'NO' }), $key, $text) }
function Get-Task2($n) { Get-ScheduledTask -TaskName $n -ErrorAction SilentlyContinue }
$mine = 'NM-Node', 'NM-Node-Helper', 'NM-NodeNow'

if ($Phase -eq 'stop') {
  if (Get-Task2 'NM-Autopilot') { Disable-ScheduledTask -TaskName 'NM-Autopilot' | Out-Null }
  foreach ($n in $mine) { if (Get-Task2 $n) { Stop-ScheduledTask -TaskName $n -ErrorAction SilentlyContinue } }
  Start-Sleep 3
  $real = (Get-Item $Data -ErrorAction SilentlyContinue).Target | Select-Object -First 1
  $dirs = @($Data, $Code, $real, (Get-Item $Code -ErrorAction SilentlyContinue).Target) | Where-Object { $_ } | ForEach-Object { [regex]::Escape("$_") }
  Get-CimInstance Win32_Process -Filter "Name='python.exe' OR Name='pythonw.exe'" | Where-Object { $c = "$($_.CommandLine) $($_.ExecutablePath)"; $dirs | Where-Object { $c -match $_ } } |
    ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
  Start-Sleep 2
  exit 0
}

if ($Phase -eq 'start') {
  # ---- پیش‌نیازها
  if (-not (Test-Path "$env:WINDIR\System32\msvcp140.dll") -or -not (Test-Path "$env:WINDIR\System32\vcruntime140_1.dll")) {
    $vc = Get-ChildItem "$PAIR\setup" -Recurse -Filter 'VC_redist*.exe' -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($vc) { Start-Process $vc.FullName -ArgumentList '/install', '/quiet', '/norestart' -Wait }
    Out-Step (Test-Path "$env:WINDIR\System32\msvcp140.dll") 'vc' 'کتابخانهٔ ویژوال‌سی'
  }
  $py = 'C:\Program Files\Python312\python.exe'
  $mp = [Environment]::GetEnvironmentVariable('Path', 'Machine')
  $has = Get-Command python.exe -All -ErrorAction SilentlyContinue | Where-Object { $_.Source -notmatch 'WindowsApps' }
  if (-not $has -and (Test-Path $py)) { [Environment]::SetEnvironmentVariable('Path', "C:\Program Files\Python312;C:\Program Files\Python312\Scripts;$mp", 'Machine'); $env:Path = "C:\Program Files\Python312;$env:Path" }
  if (Test-Path 'C:\Program Files\dotnet\dotnet.exe') { if ($mp -notmatch 'dotnet') { $q = [Environment]::GetEnvironmentVariable('Path', 'Machine'); [Environment]::SetEnvironmentVariable('Path', "$q;C:\Program Files\dotnet\", 'Machine') } }
  Out-Step (Test-Path $py) 'python' 'پایتون'
  $smi = & "$env:WINDIR\System32\nvidia-smi.exe" --query-gpu=name,memory.total --format=csv,noheader 2>$null
  Out-Step ([bool]$smi) 'gpu' $(if ($smi) { "کارتِ گرافیک: $($smi | Select-Object -First 1)" } else { 'درایورِ کارتِ گرافیک نصب نیست؛ از سایتِ NVIDIA نصبش کنید' })

  # ---- روشن ماندن، بیدار ماندن، زمانِ ری‌استارتِ ویندوز
  try { & powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$PAIR\harden.ps1" | Out-Null; Out-Step $true 'power' 'سیستم به خواب نمی‌رود' } catch { Out-Step $false 'power' 'تنظیمِ برقِ ویندوز انجام نشد' }

  # ---- ابزارها با نامِ کاربرِ همین سیستم
  $rl = "$T\run-logged.cmd"
  if (Test-Path $rl) { $x = [IO.File]::ReadAllText($rl); $y = $x.Replace('C:\Users\Dragon', $UserHome); if ($x -ne $y) { [IO.File]::WriteAllText($rl, $y) } }

  # ---- برنامهٔ پردازش
  $local = "$Code\START-local.bat"
  if (-not (Test-Path $local)) {
    $l = @('@echo off', 'rem this PC''s own settings for the NM node (never replaced by an update); written by pair/activate.ps1',
      'set "NM_INSTAI_DIR=C:\NM-Server\instai"', 'set "NM_INSTAI_START=0"', 'set "NM_AUTOSTART=0"')
    if (Test-Path "$Comfy\ComfyUI\main.py") { $l += "set `"NM_COMFY_DIR=$Comfy\ComfyUI`"", "set `"NM_COMFYUI_DIR=$Comfy`"" }
    if ($OllamaOwn -eq '1') { $l += "set `"OLLAMA_MODELS=$Ollama`"" }
    [IO.File]::WriteAllText($local, ($l -join "`r`n") + "`r`n", (New-Object Text.UTF8Encoding $false))
  }
  if ((Test-Path "$Comfy\ComfyUI\main.py") -and -not (Test-Path 'C:\ComfyUI')) { & cmd.exe /d /c mklink /J C:\ComfyUI "$Comfy" | Out-Null }
  if (-not (Test-Path "$Data\node.json")) {                      # سیستمِ نو: با نامِ خودش در سایت ثبت می‌شود
    $env:NM_DATA = $Data; $env:NM_ENROLL_KEY = $cfg.enroll_key
    & $py "$Code\agent.py" --prepare 2>&1 | Out-Null
    Remove-Item Env:\NM_ENROLL_KEY
    Out-Step (Test-Path "$Data\node.json") 'enroll' 'ثبتِ این سیستم در سایت'
  }
  # مالکِ پوشه‌ها کاربرِ خودِ سیستم است، چون برنامه با نامِ او اجرا می‌شود
  foreach ($d in $Data, $Code, "$NM\logs", "$NM\tools", "$NM\instai", $Ollama) { if (Test-Path $d) { & icacls.exe $d /grant "${User}:(OI)(CI)M" /Q 2>$null | Out-Null } }
  New-Item -ItemType Directory -Force "$NM\logs" | Out-Null
  if (-not (Get-Task2 'NM-Node')) { & "$T\register-task.ps1" -Name 'NM-Node' -Mode Run -Script "$Code\START.bat" -Log "$NM\logs\node-console.log" -User $User | Out-Null }
  if (-not (Get-Task2 'NM-BootCheck') -and (Test-Path "$T\nm_boot_check.py")) { & "$T\register-task.ps1" -Name 'NM-BootCheck' -Mode Exe -Exe $py -Args "$T\nm_boot_check.py --reason auto" -RepeatMin 360 -DelayMin 3 -User $User | Out-Null }
  if (-not (Get-Task2 'NM-Node-Helper') -and (Test-Path "$Code\node_helper.py")) { & $py "$Code\node_helper.py" --install --data $Data --user $User 2>&1 | Out-Null }

  # ---- ادامهٔ خودکار بعد از قطعِ برق
  if (-not (Test-Path "$NM\autopilot\jobs.json")) {
    $jobs = '{"_about":"NM-Autopilot registry (autopilot.ps1 reads it every 10 min). Add jobs with add-job.ps1.","max_line_jobs":4,"jobs":[{"name":"gitea","priority":5,"kind":"service","service":"NMGitea","needs_line":false},{"name":"nm-node","priority":6,"task":"NM-Node","needs_line":false,"running_match":"node\\\\agent\\.py"}]}'
    [IO.File]::WriteAllText("$NM\autopilot\jobs.json", $jobs, (New-Object Text.UTF8Encoding $false))
  }
  if (-not (Get-Task2 'NM-Autopilot')) { & "$NM\autopilot\register-autopilot.ps1" | Out-Null } else { Enable-ScheduledTask -TaskName 'NM-Autopilot' | Out-Null }
  Out-Step ([bool](Get-Task2 'NM-Autopilot')) 'autopilot' 'ادامهٔ خودکارِ کارها بعد از قطعِ برق'

  # ---- اتصال به سایت. ابزارِ دسترسیِ راه‌دور جزوِ NM نیست و مخزنِ خودش را دارد؛ اگر پوشه‌اش همراه باشد
  #      اسکریپتِ خودش (remote\link.ps1) اتصال را می‌سازد و در خطِ آخر ok می‌نویسد.
  $linked = [bool]@(Get-ScheduledTask -ErrorAction SilentlyContinue | Where-Object { $_.TaskName -like 'NM-Server-Link*' -and $_.State -ne 'Disabled' }).Count
  if (-not $linked -and (Test-Path "$NM\remote\link.ps1")) { $linked = "$(& "$NM\remote\link.ps1" -User $User | Select-Object -Last 1)" -eq 'ok' }
  Out-Step $linked 'link' 'اتصال به سرور و ریموت'

  # ---- سرورِ کد (گیت) و ابزارِ انتشارِ نسخه‌ها؛ حساب و رمزِ آن مخصوصِ همین سیستم ساخته می‌شود
  if (-not (Get-Service NMGitea -ErrorAction SilentlyContinue) -and (Test-Path "$NM\standby\gitea-install.ps1") -and (Test-Path "$NM\standby\dl2\gitea-windows-amd64.exe")) {
    $gi = "$PAIR\gitea-install.local.ps1"
    $s = [IO.File]::ReadAllText("$NM\standby\gitea-install.ps1").Replace('$env:COMPUTERNAME\Dragon', "`$env:COMPUTERNAME\$User") -replace '100\.91\.71\.87', '127.0.0.1'
    [IO.File]::WriteAllText($gi, $s, (New-Object Text.UTF8Encoding $true))
    & powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -File $gi *> "$NM\logs\gitea-install.out"
  }
  $g = Get-Service NMGitea -ErrorAction SilentlyContinue
  Out-Step ([bool]($g -and $g.Status -eq 'Running')) 'gitea' 'سرورِ کد و ابزارِ انتشارِ نسخه‌ها'
  $ws = New-Object -ComObject WScript.Shell; $desk = "$UserHome\Desktop"
  foreach ($b in 'Deploy-To-Server', 'Update-From-Server') {
    if ((Test-Path "$NM\$b.bat") -and (Test-Path $desk) -and -not (Test-Path "$desk\$b.lnk")) { $k = $ws.CreateShortcut("$desk\$b.lnk"); $k.TargetPath = "$NM\$b.bat"; $k.WorkingDirectory = $NM; $k.Save() }
  }

  # ---- هم‌گام ماندن: هر شب ۰۳:۳۰ و بعد از روشن شدن، اگر سیستمِ اول در همین شبکه بود، چیزهای تازه می‌آید
  $exe = "$PAIR\py\python.exe"
  $a = New-ScheduledTaskAction -Execute $exe -Argument "`"$PAIR\pair.py`" sync" -WorkingDirectory $PAIR
  $t1 = New-ScheduledTaskTrigger -Daily -At '03:30'; $t2 = New-ScheduledTaskTrigger -AtStartup; $t2.Delay = 'PT20M'
  $st = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Hours 10) -Hidden
  $pr = New-ScheduledTaskPrincipal -UserId 'SYSTEM' -LogonType ServiceAccount -RunLevel Highest
  Register-ScheduledTask -TaskName 'NM-Pair-Sync' -Action $a -Trigger @($t1, $t2) -Settings $st -Principal $pr -Description 'NM: brings new programs/models from the first processing PC when it is on the same network' -Force | Out-Null
  if (Get-Task2 'NM-Pair-Clone') { Disable-ScheduledTask -TaskName 'NM-Pair-Clone' | Out-Null }
}

# ---- روشن کردن و وارسی (start و sync)
if (Get-Task2 'NM-Autopilot') { Enable-ScheduledTask -TaskName 'NM-Autopilot' | Out-Null }
$log = "$NM\logs\node-console.log"
foreach ($n in $mine) { $t = Get-Task2 $n; if ($t -and $t.State -ne 'Disabled') { Start-ScheduledTask -TaskName $n -ErrorAction SilentlyContinue } }
$beat = $false; $since = Get-Date
for ($i = 0; $i -lt 60 -and -not $beat; $i++) {
  Start-Sleep 5
  $t = Get-Task2 'NM-Node'
  if ($t.State -ne 'Running') { Start-ScheduledTask -TaskName 'NM-Node' -ErrorAction SilentlyContinue }
  if ((Test-Path $log) -and (Get-Item $log).LastWriteTime -gt $since) { $beat = [bool](Get-Content $log -Tail 60 -Encoding UTF8 -ErrorAction SilentlyContinue | Select-String 'heartbeat ok' -Quiet) }
}
$ver = (Get-Content $log -Tail 400 -Encoding UTF8 -ErrorAction SilentlyContinue | Select-String 'processing node v([\d.]+)' | Select-Object -Last 1).Matches.Groups[1].Value
Out-Step $beat 'node' $(if ($beat) { "برنامهٔ پردازش روشن است و به سایت وصل شد (نسخهٔ $ver)" } else { 'برنامهٔ پردازش هنوز به سایت وصل نشده؛ اینترنتِ این سیستم را ببینید. خودش دوباره تلاش می‌کند' })
$bad = @(); $n = 0
foreach ($v in Get-ChildItem "$Data\venvs" -Directory -ErrorAction SilentlyContinue | Where-Object { $_.Name -notmatch '^\.' }) {
  $e = "$($v.FullName)\Scripts\python.exe"; if (-not (Test-Path $e)) { continue }
  $n++; $o = & $e -c "import sys,importlib.util as u; t=u.find_spec('torch'); x=__import__('torch').cuda.is_available() if t else True; print('GOOD' if x else 'NOCUDA')" 2>$null
  if ("$o" -notmatch 'GOOD') { $bad += $v.Name }
}
Out-Step (-not $bad.Count) 'venvs' $(if ($bad.Count) { "این برنامه‌ها روی این سیستم اجرا نشدند: $($bad -join '، ')" } else { "همهٔ $n برنامهٔ هوش مصنوعی روی این سیستم اجرا شدند" })
