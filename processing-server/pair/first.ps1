# first.ps1 - روی سیستمِ اول: سرویسِ فقط‌خواندنیِ «گرفتن از این سیستم» را ثبت می‌کند و فایلِ سیستمِ دوم را می‌سازد. دوباره اجرا کردنش بی‌خطر است.
$ErrorActionPreference = 'Continue'; $ProgressPreference = 'SilentlyContinue'
$PAIR = 'C:\NM-Server\pair'; $py = 'C:\Program Files\Python312\python.exe'
icacls $PAIR /inheritance:r /grant:r '*S-1-5-18:(OI)(CI)F' '*S-1-5-32-544:(OI)(CI)F' /Q | Out-Null
Get-NetFirewallRule -DisplayName 'NM Pair*' -ErrorAction SilentlyContinue | Remove-NetFirewallRule
foreach ($p in 'TCP', 'UDP') { New-NetFirewallRule -DisplayName "NM Pair $p 8797" -Direction Inbound -Action Allow -Protocol $p -LocalPort 8797 -RemoteAddress LocalSubnet, 169.254.0.0/16, 100.64.0.0/10 -Profile Any | Out-Null }
Stop-ScheduledTask -TaskName 'NM-Pair-Share' -ErrorAction SilentlyContinue; Start-Sleep 2
$a = New-ScheduledTaskAction -Execute 'cmd.exe' -Argument ('/d /s /c ""{0}" -u "{1}\pair.py" serve > "{1}\share.log" 2>&1"' -f $py, $PAIR) -WorkingDirectory $PAIR
$t1 = New-ScheduledTaskTrigger -AtStartup; $t1.Delay = 'PT1M'
$t2 = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval (New-TimeSpan -Minutes 10)
$s = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit ([TimeSpan]::Zero) -MultipleInstances IgnoreNew -StartWhenAvailable -Hidden -RestartCount 999 -RestartInterval (New-TimeSpan -Minutes 1)
$s.Priority = 7
$pr = New-ScheduledTaskPrincipal -UserId 'SYSTEM' -LogonType ServiceAccount -RunLevel Highest
Register-ScheduledTask -TaskName 'NM-Pair-Share' -Action $a -Trigger @($t1, $t2) -Settings $s -Principal $pr -Force -Description 'NM: read-only share of programs and models for the second processing PC (local network only)' | Out-Null
Start-ScheduledTask -TaskName 'NM-Pair-Share'
$name = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('2LHYp9mH4oCM2KfZhtiv2KfYstuMINiz24zYs9iq2YUg2K/ZiNmFLmJhdA=='))
& $py "$PAIR\make_kit.py" "$PAIR\kit.bat"
# دسکتاپِ همان کسی که الان پشتِ سیستم است؛ کسی وارد نشده ⇐ دسکتاپِ همگانی
$who = ((Get-CimInstance Win32_ComputerSystem).UserName -split '\\')[-1]
$prof = Get-CimInstance Win32_UserProfile | Where-Object { $who -and $_.LocalPath -like "*\$who" } | Select-Object -First 1
$desk = if ($prof) { (Get-ItemProperty "Registry::HKEY_USERS\$($prof.SID)\Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders" -ErrorAction SilentlyContinue).Desktop }
if ($prof -and (-not $desk -or $desk -match '%')) { $desk = Join-Path $prof.LocalPath 'Desktop' }
if (-not $desk) { $desk = Join-Path $env:PUBLIC 'Desktop' }
Copy-Item -LiteralPath "$PAIR\kit.bat" -Destination (Join-Path $desk $name) -Force
Get-Item -LiteralPath (Join-Path $desk $name) | % { "DESKTOP $($_.Length) $($_.LastWriteTime)" }
"FIRST-DONE"
