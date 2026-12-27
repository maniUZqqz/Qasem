# harden.ps1 (12/20) - production settings for an NM processing PC (idempotent; changes only power/update-timing/task-retry settings)
$ErrorActionPreference = 'Continue'
# 1. power: no hibernate (also turns fast startup off), never sleep, disks never spin down, on AC
powercfg /hibernate off
Set-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\Power' -Name HiberbootEnabled -Value 0 -Type DWord
powercfg /change standby-timeout-ac 0
powercfg /change hibernate-timeout-ac 0
powercfg /change disk-timeout-ac 0
"power: hibernate=$((Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\Power').HibernateEnabled) fast_startup=$((Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\Power').HiberbootEnabled)"
# 2. Windows Update stays ON; only its automatic restarts are kept out of the working hours: Tehran 08:00-02:00 (18 h, the max)
$teh = [TimeZoneInfo]::FindSystemTimeZoneById('Iran Standard Time')
$d = [DateTime]::SpecifyKind((Get-Date).Date.AddHours(8), 'Unspecified')
$localStart = [TimeZoneInfo]::ConvertTime($d, $teh, [TimeZoneInfo]::Local).Hour
$localEnd = ($localStart + 18) % 24
$p = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate'
New-Item -Path $p -Force | Out-Null
Set-ItemProperty $p -Name SetActiveHours -Value 1 -Type DWord
Set-ItemProperty $p -Name ActiveHoursStart -Value $localStart -Type DWord
Set-ItemProperty $p -Name ActiveHoursEnd -Value $localEnd -Type DWord
New-Item -Path "$p\AU" -Force | Out-Null
Set-ItemProperty "$p\AU" -Name NoAutoRebootWithLoggedOnUsers -Value 1 -Type DWord
$u = 'HKLM:\SOFTWARE\Microsoft\WindowsUpdate\UX\Settings'
Set-ItemProperty $u -Name ActiveHoursStart -Value $localStart -Type DWord
Set-ItemProperty $u -Name ActiveHoursEnd -Value $localEnd -Type DWord
"update: active hours (local) $localStart-$localEnd  (= Tehran 08:00-02:00; local zone $((Get-TimeZone).Id))"
# 3. our tasks: restart on failure (in addition to their boot trigger + repetition)
foreach ($t in Get-ScheduledTask | Where-Object { $_.TaskName -match '^(NM-Server-Link|NM-Server-Link-Fallback|NM-NodeNow|NM-Node|NM-Autopilot)$' }) {
  $s = $t.Settings
  if (-not $s.RestartCount -or $s.RestartCount -lt 3) {
    $s.RestartCount = 999; $s.RestartInterval = 'PT1M'
    Set-ScheduledTask -TaskName $t.TaskName -Settings $s | Out-Null
    "task $($t.TaskName): restart-on-failure 999 x 1 min"
  }
}
# 4. our always-on tasks get a boot trigger too (not only the 5/10-min repetition)
foreach ($t in Get-ScheduledTask | Where-Object { $_.TaskName -match '^(NM-Server-Link|NM-Server-Link-Fallback|NM-NodeNow|NM-Node|NM-Autopilot)$' -and $_.State -ne 'Disabled' }) {
  if (-not ($t.Triggers | Where-Object { $_.CimClass.CimClassName -eq 'MSFT_TaskBootTrigger' })) {
    $b = New-ScheduledTaskTrigger -AtStartup; $b.Delay = 'PT30S'
    Set-ScheduledTask -TaskName $t.TaskName -Trigger (@($t.Triggers) + $b) | Out-Null
    "task $($t.TaskName): boot trigger added"
  }
}
"HARDEN-DONE"
