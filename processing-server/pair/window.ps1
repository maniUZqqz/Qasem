# window.ps1 - پنجرهٔ فارسیِ «راه‌اندازیِ سیستمِ دوم». خودش کاری روی فایل‌ها نمی‌کند: کار را pair.py انجام می‌دهد و این پنجره
# فایلِ status.json را هر ثانیه می‌خواند و نشان می‌دهد. بستنِ پنجره کار را متوقف نمی‌کند.
#   روی سیستمِ اول باز شود  ⇒ «ریختن روی هاردِ اکسترنال»
#   روی سیستمِ دوم باز شود ⇒ «شروع» (گرفتن از شبکه یا هارد)
param([string]$Kit = '', [string]$Shot = '', [string]$Fake = '')
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
[Windows.Forms.Application]::EnableVisualStyles()
$PAIR = Split-Path -Parent $MyInvocation.MyCommand.Path
$cfg = Get-Content "$PAIR\pair.json" -Raw -Encoding UTF8 | ConvertFrom-Json
$first = ($env:COMPUTERNAME -eq $cfg.name); if ($Fake) { $first = ($Fake -eq 'first') }
$file = if ($first) { "$PAIR\fill-status.json" } else { "$PAIR\status.json" }
$fa = '۰۱۲۳۴۵۶۷۸۹'
function Fa([string]$s) { -join ($s.ToCharArray() | ForEach-Object { if ($_ -match '\d') { $fa[[int]"$_"] } elseif ($_ -eq '.') { '٫' } else { $_ } }) }
function Size($b) { if ($b -ge 1GB) { (Fa ('{0:N1}' -f ($b / 1GB)).Replace(',', '')) + ' گیگابایت' } else { (Fa ('{0:N0}' -f ($b / 1MB)).Replace(',', '')) + ' مگابایت' } }
function Dur($s) { if (-not $s) { return '' }; $m = [int]($s / 60); if ($m -lt 1) { 'کمتر از یک دقیقه' } elseif ($m -lt 60) { (Fa "$m") + ' دقیقه' } else { (Fa "$([int][math]::Floor($m / 60))") + ' ساعت و ' + (Fa "$($m % 60)") + ' دقیقه' } }

$f = New-Object Windows.Forms.Form; $f.AutoScaleMode = 'None'      # اندازه‌ها با قلمِ ویندوز عوض نشود
$f.Text = 'راه‌اندازیِ سیستمِ دومِ پردازش'; $f.ClientSize = '680,600'; $f.StartPosition = 'CenterScreen'; $f.RightToLeft = 'Yes'; $f.RightToLeftLayout = $true
$f.Font = New-Object Drawing.Font('Tahoma', [single]10); $f.BackColor = 'White'; $f.FormBorderStyle = 'FixedSingle'; $f.MaximizeBox = $false
function Lbl($x, $y, $w, $h, $size, $bold) { $l = New-Object Windows.Forms.Label; $l.Location = "$x,$y"; $l.Size = "$w,$h"; $l.Font = New-Object Drawing.Font('Tahoma', [single]$size, [Drawing.FontStyle]$(if ($bold) { 'Bold' } else { 'Regular' })); $f.Controls.Add($l); $l }
$title = Lbl 20 14 640 32 15 $true
$sub = Lbl 20 48 640 58 10 $false
$msg = Lbl 20 110 640 48 10.5 $true
$bar = New-Object Windows.Forms.ProgressBar; $bar.Location = '20,162'; $bar.Size = '640,22'; $bar.Maximum = 1000; $f.Controls.Add($bar)
$num = Lbl 20 190 640 24 10 $false
$list = New-Object Windows.Forms.ListView; $list.Location = '20,220'; $list.Size = '640,300'; $list.View = 'Details'; $list.FullRowSelect = $true; $list.HeaderStyle = 'Nonclickable'
$list.RightToLeftLayout = $true; [void]$list.Columns.Add('بخش', 390); [void]$list.Columns.Add('وضعیت', 120); [void]$list.Columns.Add('حجم', 105); $f.Controls.Add($list)
$go = New-Object Windows.Forms.Button; $go.Location = '20,536'; $go.Size = '300,46'; $go.Font = New-Object Drawing.Font('Tahoma', [single]12, [Drawing.FontStyle]'Bold'); $go.BackColor = '#1f7a4d'; $go.ForeColor = 'White'; $go.FlatStyle = 'Flat'; $f.Controls.Add($go)
$rep = New-Object Windows.Forms.Button; $rep.Location = '340,536'; $rep.Size = '150,46'; $rep.Text = 'گزارشِ کامل'; $rep.FlatStyle = 'Flat'; $f.Controls.Add($rep)
$cls = New-Object Windows.Forms.Button; $cls.Location = '510,536'; $cls.Size = '150,46'; $cls.Text = 'بستنِ پنجره'; $cls.FlatStyle = 'Flat'; $f.Controls.Add($cls)
$cls.Add_Click({ $f.Close() })
$rep.Add_Click({ foreach ($x in "$PAIR\activate.log", "$PAIR\clone.log", "$PAIR\fill.log") { if (Test-Path $x) { Start-Process notepad.exe $x } } })
if ($first) {
  $title.Text = 'این همان سیستمِ اول است'
  $sub.Text = 'اگر سیستمِ دوم در همین شبکه است، این‌جا کاری لازم نیست؛ فایل را روی سیستمِ دوم اجرا کنید. اگر جای دیگری است، یک هاردِ اکسترنال وصل کنید و دکمهٔ پایین را بزنید.'
  $go.Text = 'ریختن روی هاردِ اکسترنال…'
} else {
  $title.Text = 'هرچه روی سیستمِ اول است، این‌جا هم نصب می‌شود'
  $sub.Text = 'سیستمِ اول روشن باشد و هر دو به یک مودم یا یک کابل وصل باشند. اگر نیستند، هاردی را که روی سیستمِ اول پر کرده‌اید وصل کنید. چیزی از این سیستم پاک نمی‌شود.'
  $go.Text = 'شروع'
}
$state = @{ have = 'از قبل دارد'; wait = 'در نوبت'; run = 'در حالِ آمدن'; ready = 'رسید'; done = 'نصب شد'; prep = 'در حالِ آماده شدن'; noroom = 'جا نیست'; busy = 'در حالِ استفاده'; fail = 'نیاز به دیدن'; again = 'دوباره' }
function Start-Engine([string]$engineArgs, [string]$task, [bool]$boot) {
  $a = New-ScheduledTaskAction -Execute "$PAIR\py\python.exe" -Argument "`"$PAIR\pair.py`" $engineArgs" -WorkingDirectory $PAIR
  $s = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit ([TimeSpan]::Zero) -MultipleInstances IgnoreNew -StartWhenAvailable -Hidden -RestartCount 20 -RestartInterval (New-TimeSpan -Minutes 1)
  $p = New-ScheduledTaskPrincipal -UserId 'SYSTEM' -LogonType ServiceAccount -RunLevel Highest
  $k = @{ TaskName = $task; Action = $a; Settings = $s; Principal = $p; Force = $true; Description = 'NM: second processing PC (pair.py)' }
  if ($boot) { $k.Trigger = New-ScheduledTaskTrigger -AtStartup }      # بعد از قطعِ برق خودش ادامه می‌دهد
  Register-ScheduledTask @k | Out-Null
  Start-ScheduledTask -TaskName $task
}
function Test-Busy { $t = Get-ScheduledTask -TaskName $(if ($first) { 'NM-Pair-Fill' } else { 'NM-Pair-Clone' }) -ErrorAction SilentlyContinue; $t -and $t.State -eq 'Running' }
$go.Add_Click({
  if ($first) {
    $d = New-Object Windows.Forms.FolderBrowserDialog; $d.Description = 'هاردِ اکسترنال را انتخاب کنید (بهتر است ۱۵۰ گیگ یا بیشتر خالی داشته باشد)'
    if ($d.ShowDialog($f) -ne 'OK') { return }
    if ([IO.Path]::GetPathRoot($d.SelectedPath) -eq 'C:\') { [void][Windows.Forms.MessageBox]::Show($f, 'درایوِ C مالِ خودِ همین سیستم است. هاردِ اکسترنال را انتخاب کنید.', 'هاردِ اکسترنال'); return }
    if ($Kit -and (Test-Path -LiteralPath $Kit)) { Copy-Item -LiteralPath $Kit -Destination $d.SelectedPath -Force -ErrorAction SilentlyContinue }
    Start-Engine ('fill "{0}"' -f $d.SelectedPath.TrimEnd('\')) 'NM-Pair-Fill' $false
  } else {
    $who = "$((Get-CimInstance Win32_ComputerSystem).UserName)".Split('\')[-1]; if (-not $who) { $who = $env:USERNAME }
    $sid = (New-Object Security.Principal.NTAccount($who)).Translate([Security.Principal.SecurityIdentifier]).Value
    $userDir = (Get-ItemProperty "HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\ProfileList\$sid").ProfileImagePath
    $kd = if ($Kit) { Split-Path -Parent $Kit } else { '' }
    [IO.File]::WriteAllText("$PAIR\user.json", (@{ user = $who; home = $userDir; kit = $kd } | ConvertTo-Json -Compress), (New-Object Text.UTF8Encoding $false))
    Start-Engine 'clone' 'NM-Pair-Clone' $true
  }
  $go.Enabled = $false; $go.Text = 'در حالِ انجام…'
})
$script:sig = ''
function Update-View {
  $s = $null
  if (Test-Path $file) { try { $s = [IO.File]::ReadAllText($file) | ConvertFrom-Json } catch { } }
  if (-not $s) { $msg.Text = $(if ($first) { '' } else { 'برای شروع، دکمهٔ «شروع» را بزنید.' }); return }
  $msg.Text = $s.msg
  $tot = [double]$s.total_bytes; $don = [double]$s.done_bytes
  if ($first) {
    $bar.Value = $(if ($s.state -eq 'done') { 1000 } elseif ($s.of) { [int](1000 * $s.n / $s.of) } else { 0 })
    $num.Text = $(if ($don) { 'ریخته شد: ' + (Size $don) } else { '' })
  } else {
    $bar.Value = $(if ("$($s.state)" -like 'done*') { 1000 } elseif ($tot -gt 0) { [int][math]::Min(1000, 1000 * $don / $tot) } else { 0 })
    $n = $(if ($tot -gt 0) { (Size $don) + ' از ' + (Size $tot) } else { '' })
    if ($s.speed -gt 1000 -and $s.state -eq 'run') { $n += '   |   سرعت: ' + (Fa ('{0:N1}' -f ($s.speed / 1MB))) + ' مگابایت در ثانیه' ; if ($s.eta) { $n += '   |   مانده: ' + (Dur $s.eta) } }
    if ($s.route) { $n += '   |   از ' + $s.route }
    $num.Text = $n
    $sig = ($s.comps | ForEach-Object { "$($_.key)$($_.state)" }) -join ''
    if ($sig -ne $script:sig) {
      $script:sig = $sig; $list.BeginUpdate(); $list.Items.Clear()
      $order = @{ fail = 0; noroom = 0; busy = 0; run = 1; again = 1; wait = 2; prep = 3; ready = 4; done = 5; have = 6 }
      foreach ($c in $s.comps | Sort-Object { $order["$($_.state)"] }) {
        $i = New-Object Windows.Forms.ListViewItem($(if ($c.fa) { $c.fa } else { $c.key })); [void]$i.SubItems.Add("$($state["$($c.state)"])"); [void]$i.SubItems.Add($(if ($c.bytes) { Size $c.bytes } else { '' }))
        $i.ForeColor = $(switch ("$($c.state)") { 'done' { '#1f7a4d' } 'fail' { '#b3261e' } 'noroom' { '#b3261e' } 'busy' { '#9a6700' } 'run' { '#0b57d0' } default { '#444444' } })
        [void]$list.Items.Add($i)
      }
      $list.EndUpdate()
    }
  }
  if ("$($s.state)" -like 'done*') { $go.Enabled = $true; $go.Text = $(if ($first) { 'دوباره (فقط چیزهای تازه)' } else { 'دوباره دیدن و آوردنِ تازه‌ها' }) }
  elseif (-not $Shot) { $b = Test-Busy; $go.Enabled = -not $b; if (-not $b) { $go.Text = $(if ($first) { 'ادامهٔ ریختن…' } else { 'ادامه' }) } else { $go.Text = 'در حالِ انجام…' } }
}
$f.ClientSize = '680,600'
Update-View
if ($Shot) { $f.ShowInTaskbar = $false; $f.CreateControl(); [void]$f.Handle; foreach ($c in $f.Controls) { [void]$c.Handle }; Update-View; $b = New-Object Drawing.Bitmap($f.Width, $f.Height); $f.DrawToBitmap($b, (New-Object Drawing.Rectangle(0, 0, $f.Width, $f.Height))); $b.Save($Shot); exit 0 }
$tm = New-Object Windows.Forms.Timer; $tm.Interval = 1000; $tm.Add_Tick({ Update-View }); $tm.Start()
[void]$f.ShowDialog()
