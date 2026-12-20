# -*- coding: utf-8 -*-
"""node_helper.py — «دستیارِ مدیریتیِ NM» روی سرورِ پردازش (ویندوز، با دسترسیِ SYSTEM؛ عاملِ ۲٫۴۵).

چرا: عاملِ NM با دسترسیِ کاربرِ عادی اجرا می‌شود و نمی‌تواند خطِ فرمانِ برنامه‌های سیستمی (تونلِ SSH، sshd، RustDesk) را ببیند،
رخدادهای ورودِ OpenSSH را بخواند، دیوارِ آتش را تغییر دهد یا تونلِ پیوند را مکث کند. این دستیار همین چند کار را — و فقط همین‌ها —
با دسترسیِ سیستم انجام می‌دهد:
  • وقتی صفحهٔ «الان» باز است (فایلِ control/viewing تازه است) هر چند ثانیه عکسِ لحظه‌ای می‌نویسد: control/helper-snap.json
    (فرایندها با خطِ فرمان، اتصال‌های TCP، رخدادهای ورودِ SSH ِ ۲۴ ساعتِ اخیر، نامِ کلیدهای مجاز، وضعِ کارهای تونل)؛
  • درخواست‌های کنترل را از control/helper-in/*.json می‌گیرد، فقط اگر در فهرستِ مجاز باشند (now_info.HELPER_ACTIONS) و
    نتیجه را در control/helper-out/<id>.json می‌نویسد؛
  • زمان‌سنج‌های «بازکردنِ خودکار»: بستنِ دسترسی و مکثِ تونل همیشه سرِ وقت برمی‌گردند — حتی اگر عامل یا خودِ دستیار بمیرد
    (یک کارِ زمان‌بندی‌شدهٔ یک‌بارهٔ NM-Remote-Reallow پشتیبان است) تا مالک هرگز به‌اشتباه درِ پشتیبانی را برای همیشه نبندد.
هزینه وقتی صفحه بسته است: هر ۵ ثانیه یک stat() روی پوشه؛ هیچ PowerShell ای اجرا نمی‌شود.

نصب (یک بار، با تأییدِ مدیر — Setup-Services.bat این را صدا می‌زند):
    python node_helper.py --install --data <پوشهٔ دادهٔ عامل> [--user <کاربرِ عامل>]
حذف:   python node_helper.py --uninstall
اجرای کارِ زمان‌بندی‌شده: pythonw node_helper.py --serve --data <...>   (کارِ NM-Node-Helper، SYSTEM، هنگامِ روشن شدن + هر ۵ دقیقه)
"""
import json
import os
import re
import subprocess
import sys
import time
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import now_info as NI  # noqa: E402

TASK = "NM-Node-Helper"
REALLOW_TASK = "NM-Remote-Reallow"
RULE = "NM-Remote-Block"
NOWIN = 0x08000000                     # CREATE_NO_WINDOW: هرگز پنجره‌ای روی صفحهٔ مالک باز نشود
VIEW_FRESH_S = 120                     # صفحه یا پنل در ۲ دقیقهٔ اخیر نگاه کرده ⇒ «فعال»
SNAP_EVERY_S = 4
#: کارهای زمان‌بندی‌شده‌ای که «تونلِ پیوند» حساب می‌شوند (نام یا خطِ فرمانشان)
LINK_TASK_RX = re.compile(r"^NM-Server-Link|link2?\.ps1|tunnel\.(ps1|cmd)"
                          + ("|" + os.environ["NM_NOW_OTHER_TUNNEL_RX"] if os.environ.get("NM_NOW_OTHER_TUNNEL_RX") else ""), re.I)
#   (تونلِ ابزارِ راه‌دورِ جدا از NM فقط با الگوی اختیاریِ NM_NOW_OTHER_TUNNEL_RX؛ نامِ آن ابزار در کدِ NM نمی‌آید)
AUTOPILOT_DIR = os.environ.get("NM_AUTOPILOT_DIR") or r"C:\NM-Server\autopilot"


def control_dir(data):
    """پوشهٔ کنترل (مشترکِ عامل و دستیار) را برمی‌گرداند و می‌سازد.

    ورودی: data (پوشهٔ دادهٔ عامل)؛ خروجی: مسیر.
    اثر جانبی: ساختنِ پوشه‌ها.
    """
    d = os.path.join(data, "control")
    for sub in ("", "helper-in", "helper-out"):
        os.makedirs(os.path.join(d, sub), exist_ok=True)
    return d


def _run(cmd, timeout=40):
    """یک فرمان را بی‌پنجره اجرا می‌کند؛ (کدِ خروج، خروجی).

    ورودی: cmd (list)، timeout؛ خروجی: tuple.
    """
    try:
        r = subprocess.run(cmd, capture_output=True, timeout=timeout, creationflags=NOWIN if sys.platform.startswith("win") else 0)
        return r.returncode, (r.stdout or b"").decode("utf-8", "replace") + (r.stderr or b"").decode("utf-8", "replace")
    except Exception as e:  # noqa: BLE001
        return -1, str(e)


def ps(script, timeout=60):
    """یک اسکریپتِ PowerShell را بی‌پنجره اجرا می‌کند؛ (کد، خروجی).

    ورودی: script (str)؛ خروجی: tuple.
    """
    return _run(["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command",
                 "[Console]::OutputEncoding=[Text.Encoding]::UTF8;" + script], timeout)


def write_json(path, obj):
    """نوشتنِ اتمیِ JSON (اول فایلِ موقت، بعد جابه‌جایی).

    ورودی: path، obj؛ اثر جانبی: نوشتنِ فایل.
    """
    tmp = "%s.%s.tmp" % (path, uuid.uuid4().hex[:6])
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(obj, fh, ensure_ascii=False, default=str)
    os.replace(tmp, path)


def read_json(path, default=None):
    """خواندنِ JSON؛ نبود یا خراب ⇒ default.

    ورودی: path، default؛ خروجی: مقدار.
    """
    try:
        with open(path, encoding="utf-8-sig") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return default


# ───────────────────────────── جمع‌آوری (همان اسکریپت برای دستیار و — بی‌دسترسیِ سیستم — برای خودِ عامل)

COLLECT_PS = r'''
$ErrorActionPreference='SilentlyContinue'
$own = @{}
$p = Get-CimInstance Win32_Process | ForEach-Object {
  $u = ''
  if ($WANT_OWNER -and $_.Name -match '^(ssh|sshd|rustdesk|powershell|pwsh|cmd|python|pythonw)\.exe$') { try { $o = Invoke-CimMethod -InputObject $_ -MethodName GetOwner; if ($o.User) { $u = $o.Domain + '\' + $o.User } } catch {} }
  [pscustomobject]@{pid=$_.ProcessId; ppid=$_.ParentProcessId; name=$_.Name; cmd=$_.CommandLine; start=$(if($_.CreationDate){$_.CreationDate.ToString('s')}); mem=[int]($_.WorkingSetSize/1MB); user=$u}
}
$c = Get-NetTCPConnection | Where-Object { $_.State -eq 'Established' -or $_.State -eq 'Listen' } | ForEach-Object { [pscustomobject]@{la=$_.LocalAddress; lp=$_.LocalPort; ra=$_.RemoteAddress; rp=$_.RemotePort; state="$($_.State)"; pid=$_.OwningProcess} }
$ev = @()
if ($WANT_EVENTS) {
  $since = (Get-Date).AddHours(-24)
  $ev = Get-WinEvent -FilterHashtable @{LogName='OpenSSH/Operational'; StartTime=$since} -MaxEvents 300 | Where-Object { $_.Message -match 'Accepted|Disconnected from|Received disconnect|Failed|Invalid user' } | ForEach-Object { [pscustomobject]@{t=$_.TimeCreated.ToString('s'); m=$_.Message} }
}
$os = Get-CimInstance Win32_OperatingSystem
$cpu = (Get-CimInstance Win32_Processor | Measure-Object -Property LoadPercentage -Average).Average
$net = Get-NetAdapterStatistics | ForEach-Object { [pscustomobject]@{r=$_.ReceivedBytes; s=$_.SentBytes} }
$cu = (Get-CimInstance Win32_ComputerSystem).UserName
$tasks = @()
if ($WANT_TASKS) { $tasks = Get-ScheduledTask | Where-Object { $_.TaskName -match 'Link|Remote|tunnel' -or (($_.Actions | ForEach-Object { "$($_.Arguments)" }) -join ' ') -match 'link2?\.ps1|tunnel\.ps1' } | ForEach-Object { [pscustomobject]@{name=$_.TaskName; state="$($_.State)"; args=(($_.Actions | ForEach-Object { "$($_.Execute) $($_.Arguments)" }) -join ' ')} } }
[pscustomobject]@{procs=@($p); conns=@($c); events=@($ev); cpu=$cpu; memfree=$os.FreePhysicalMemory; memtotal=$os.TotalVisibleMemorySize; boot=$os.LastBootUpTime.ToString('s'); net=@($net); console_user=$cu; tasks=@($tasks)} | ConvertTo-Json -Depth 3 -Compress
'''

_EV_ACCEPT = re.compile(r"Accepted (\w+) for (\S+) from (\S+) port (\d+)(?: ssh2)?(?::\s*(\S+)\s+(SHA256:\S+))?")
_EV_DISC = re.compile(r"(?:Disconnected from|Received disconnect from)(?: user \S+)? (\S+) port (\d+)")
_EV_FAIL = re.compile(r"(?:Failed \w+ for (?:invalid user )?(\S+)|Invalid user (\S+)) from (\S+) port (\d+)")


def parse_events(rows):
    """پیام‌های رخدادِ OpenSSH را به {t, kind, user, ip, port, fp} تبدیل می‌کند.

    ورودی: rows = [{t, m}]؛ خروجی: list.
    """
    out = []
    for r in rows or []:
        m = r.get("m") or ""
        a = _EV_ACCEPT.search(m)
        if a:
            out.append({"t": r.get("t"), "kind": "accepted", "method": a.group(1), "user": a.group(2), "ip": a.group(3),
                        "port": a.group(4), "fp": a.group(6) or ""})
            continue
        f = _EV_FAIL.search(m)
        if f:
            out.append({"t": r.get("t"), "kind": "failed", "user": f.group(1) or f.group(2), "ip": f.group(3), "port": f.group(4)})
            continue
        d = _EV_DISC.search(m)
        if d:
            out.append({"t": r.get("t"), "kind": "disconnected", "ip": d.group(1), "port": d.group(2)})
    return out


def _as_list(v):
    """مقدارِ JSON ِ PowerShell (یک شیء یا آرایه یا هیچ) را همیشه فهرست می‌کند.

    ورودی: v؛ خروجی: list.
    """
    if v is None:
        return []
    return v if isinstance(v, list) else [v]


def collect(privileged=True, runner=None):
    """عکسِ لحظه‌ایِ فرایندها، اتصال‌ها، رخدادهای SSH و … را با PowerShell می‌گیرد.

    ورودی: privileged (دستیار = True: مالکِ فرایند، رخدادها و کارهای تونل هم)، runner (برای آزمون)؛
    خروجی: dict {procs, conns, ssh_events, cpu, mem_total, mem_free, boot, net_rx, net_tx, console_user, tasks, privileged}.
    """
    # مالکِ فرایند (GetOwner) روی گرهٔ ۴۲ حدودِ ۹ ثانیه طول کشید ⇒ خاموش؛ کاربرِ SSH از رخدادِ ورود می‌آید
    flags = "$WANT_OWNER=$false;$WANT_EVENTS=%s;$WANT_TASKS=%s;" % (("$true",) * 2 if privileged else ("$false",) * 2)
    code, out = (runner or ps)(flags + COLLECT_PS, 60)
    try:
        d = json.loads(out[out.index("{"):])
    except (ValueError, TypeError):
        return {"error": "collect failed (%s)" % NI.mask(out, 160), "privileged": privileged}
    net = _as_list(d.get("net"))
    conns = [c for c in _as_list(d.get("conns"))]
    return {
        "at": time.time(), "privileged": privileged,
        "procs": _as_list(d.get("procs")), "conns": conns,
        "ssh_events": parse_events(_as_list(d.get("events"))),
        "cpu": d.get("cpu"), "mem_total": (d.get("memtotal") or 0) * 1024, "mem_free": (d.get("memfree") or 0) * 1024,
        "boot": d.get("boot"), "net_rx": sum(int(n.get("r") or 0) for n in net), "net_tx": sum(int(n.get("s") or 0) for n in net),
        "console_user": d.get("console_user") or "", "tasks": _as_list(d.get("tasks")),
    }


_KEYS = {"at": 0.0, "map": {}}


def key_names(force=False):
    """اثرِ انگشتِ کلیدهای مجازِ SSH ⇒ توضیحِ کلید (comment)، از administrators_authorized_keys و authorized_keys ِ کاربرها.

    خروجی: {fp: comment}؛ هر ۱۰ دقیقه یک بار تازه می‌شود. فقط نامِ کلید بیرون می‌رود، نه خودِ کلید.
    """
    if not force and time.time() - _KEYS["at"] < 600:
        return _KEYS["map"]
    files = [os.path.join(os.environ.get("ProgramData", r"C:\ProgramData"), "ssh", "administrators_authorized_keys")]
    users = os.path.join(os.environ.get("SystemDrive", "C:") + "\\", "Users")
    try:
        for u in os.listdir(users):
            files.append(os.path.join(users, u, ".ssh", "authorized_keys"))
    except OSError:
        pass
    out = {}
    for f in files:
        if not os.path.isfile(f):
            continue
        code, txt = _run(["ssh-keygen", "-lf", f], 20)
        for line in txt.splitlines():
            m = re.match(r"\d+\s+(SHA256:\S+)\s+(.*?)\s+\(\w+\)\s*$", line.strip())
            if m:
                out[m.group(1)] = NI.mask(m.group(2), 60) or "بی‌نام"
    _KEYS.update(at=time.time(), map=out)
    return out


# ───────────────────────────── کنترل‌ها (فقط فهرستِ مجاز)

def _state_path(cdir, name):
    """مسیرِ فایلِ وضعِ یک زمان‌سنج (remote-block / link-pause).

    ورودی: cdir، name؛ خروجی: str.
    """
    return os.path.join(cdir, name + ".json")


def _schedule_reallow(until_epoch, data, runner=None):
    """کارِ زمان‌بندی‌شدهٔ یک‌بارهٔ پشتیبان که سرِ وقت (حتی اگر دستیار مرده باشد) همه‌چیز را باز می‌کند.

    ورودی: until_epoch (ثانیه)، data؛ اثر جانبی: ثبتِ کارِ NM-Remote-Reallow.
    """
    at = time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(until_epoch + 30))
    exe = sys.executable.replace("python.exe", "pythonw.exe") if sys.executable.lower().endswith("python.exe") else sys.executable
    script = ("$a=New-ScheduledTaskAction -Execute '%s' -Argument '\"%s\" --reallow --data \"%s\"';"
              "$t=New-ScheduledTaskTrigger -Once -At ([datetime]'%s');"
              "$p=New-ScheduledTaskPrincipal -UserId 'SYSTEM' -LogonType ServiceAccount -RunLevel Highest;"
              "$s=New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable -Hidden;"
              "Register-ScheduledTask -TaskName '%s' -Action $a -Trigger $t -Principal $p -Settings $s -Force | Out-Null"
              % (exe.replace("'", "''"), os.path.abspath(__file__).replace("'", "''"), data.replace("'", "''"), at, REALLOW_TASK))
    return (runner or ps)(script, 60)


def _drop_reallow_if_idle(cdir, runner=None):
    """وقتی هیچ زمان‌سنجی باز نیست، کارِ پشتیبانِ بازکردن حذف می‌شود.

    ورودی: cdir؛ اثر جانبی: حذفِ کارِ زمان‌بندی‌شده.
    """
    if not os.path.exists(_state_path(cdir, "remote-block")) and not os.path.exists(_state_path(cdir, "link-pause")):
        (runner or ps)("Unregister-ScheduledTask -TaskName '%s' -Confirm:$false -ErrorAction SilentlyContinue" % REALLOW_TASK, 30)


def do_block(cdir, data, minutes, who, snap=None, runner=None):
    """بستنِ موقتِ دسترسیِ راه‌دورِ مستقیم: قاعدهٔ دیوارِ آتش + خاموش کردنِ موقتِ سرویسِ RustDesk + قطعِ نشست‌های مستقیم.

    ورودی: cdir، data، minutes (≤ ۲۴ ساعت)، who، snap (برای قطعِ نشست‌ها)؛ خروجی: (ok, متنِ فارسی).
    اثر جانبی: netsh، sc، taskkill، ثبتِ کارِ پشتیبان.
    """
    run = runner or ps
    until = time.time() + minutes * 60
    ports = ",".join(str(p) for p in NI.BLOCK_PORTS)
    run("netsh advfirewall firewall delete rule name='%s' | Out-Null; netsh advfirewall firewall add rule name='%s' dir=in action=block "
        "protocol=TCP localport=%s remoteip=any | Out-Null" % (RULE, RULE, ports), 40)
    code, out = run("$s=Get-Service -Name RustDesk -ErrorAction SilentlyContinue; if ($s) { $was=\"$($s.Status)\"; "
                    "if ($was -eq 'Running') { Stop-Service -Name RustDesk -Force -ErrorAction SilentlyContinue }; $was } else { 'none' }", 60)
    was = (out or "").strip().splitlines()[-1:] or ["none"]
    killed = 0
    for it in NI.remote_items(snap or {}):
        if it.get("pid") and (it["kind"] == "rustdesk" or (it["kind"] == "ssh" and not str(it.get("from", "")).startswith("از راهِ تونل"))):
            run("Stop-Process -Id %d -Force -ErrorAction SilentlyContinue" % int(it["pid"]), 20)
            killed += 1
    write_json(_state_path(cdir, "remote-block"), {"until": until, "by": who, "at": time.time(), "rustdesk_was": was[0].strip()})
    _schedule_reallow(until, data, runner)
    return True, "دسترسیِ مستقیم تا %s بسته شد%s. پس از آن خودکار باز می‌شود." % (
        time.strftime("%H:%M", time.localtime(until)), ("؛ %s نشست قطع شد" % NI.fa(killed)) if killed else "")


def do_allow(cdir, runner=None, why="به خواستِ کاربر"):
    """بازکردنِ دوبارهٔ دسترسی: حذفِ قاعده و روشن کردنِ RustDesk اگر پیش از بستن روشن بود.

    ورودی: cdir، why؛ خروجی: (ok, متن)؛ اثر جانبی: netsh، sc.
    """
    run = runner or ps
    st = read_json(_state_path(cdir, "remote-block"), {}) or {}
    run("netsh advfirewall firewall delete rule name='%s' | Out-Null" % RULE, 40)
    if st.get("rustdesk_was") == "Running":
        run("Start-Service -Name RustDesk -ErrorAction SilentlyContinue", 60)
    try:
        os.remove(_state_path(cdir, "remote-block"))
    except OSError:
        pass
    _drop_reallow_if_idle(cdir, runner)
    return True, "دسترسیِ راه‌دور دوباره باز شد (%s)." % why


def link_tasks(snap):
    """کارهای زمان‌بندی‌شده‌ای که تونلِ پیوند را نگه می‌دارند (از عکسِ لحظه‌ای).

    ورودی: snap؛ خروجی: [{name, state}].
    """
    return [t for t in snap.get("tasks") or [] if LINK_TASK_RX.search(t.get("name") or "") or LINK_TASK_RX.search(t.get("args") or "")]


def do_link_pause(cdir, data, minutes, who, snap, runner=None):
    """مکثِ تونلِ پیوند: کارهای تونل غیرفعال و فرایندهای «ssh -R» بسته می‌شوند؛ کدام‌ها روشن بودند یادداشت می‌شود تا دقیقاً برگردند.

    ورودی: cdir، data، minutes (≤ ۴ ساعت)، who، snap؛ خروجی: (ok, متن)؛ اثر جانبی: schtasks، taskkill، ثبتِ کارِ پشتیبان.
    """
    run = runner or ps
    tasks = [t for t in link_tasks(snap) if (t.get("state") or "").lower() != "disabled"]
    until = time.time() + minutes * 60
    write_json(_state_path(cdir, "link-pause"), {"until": until, "by": who, "at": time.time(), "tasks": [t["name"] for t in tasks]})
    _schedule_reallow(until, data, runner)
    for t in tasks:
        run("Disable-ScheduledTask -TaskName '%s' -ErrorAction SilentlyContinue | Out-Null; Stop-ScheduledTask -TaskName '%s' -ErrorAction SilentlyContinue"
            % (t["name"].replace("'", "''"), t["name"].replace("'", "''")), 40)
    n = 0
    for it in NI.remote_items(snap):
        if it["kind"] == "tunnel" and it.get("pid"):
            run("Stop-Process -Id %d -Force -ErrorAction SilentlyContinue" % int(it["pid"]), 20)
            n += 1
    return True, "تونلِ پیوند تا %s مکث شد (%s کار، %s تونل). پس از آن خودکار وصل می‌شود." % (
        time.strftime("%H:%M", time.localtime(until)), NI.fa(len(tasks)), NI.fa(n))


def do_link_resume(cdir, runner=None, why="به خواستِ کاربر"):
    """وصلِ دوبارهٔ تونل: همان کارهایی که پیش از مکث روشن بودند دوباره فعال و اجرا می‌شوند.

    ورودی: cdir، why؛ خروجی: (ok, متن)؛ اثر جانبی: schtasks.
    """
    run = runner or ps
    st = read_json(_state_path(cdir, "link-pause"), {}) or {}
    for name in st.get("tasks") or []:
        q = str(name).replace("'", "''")
        run("Enable-ScheduledTask -TaskName '%s' -ErrorAction SilentlyContinue | Out-Null; Start-ScheduledTask -TaskName '%s' -ErrorAction SilentlyContinue" % (q, q), 40)
    try:
        os.remove(_state_path(cdir, "link-pause"))
    except OSError:
        pass
    _drop_reallow_if_idle(cdir, runner)
    return True, "تونلِ پیوند دوباره روشن شد (%s)." % why


def do_disconnect(item_id, snap, runner=None):
    """قطعِ یک نشستِ راه‌دور؛ فقط اگر در عکسِ تازه همان نشست (SSH/RustDesk/تونل) با pid ِ معلوم باشد.

    ورودی: item_id، snap؛ خروجی: (ok, متن)؛ اثر جانبی: Stop-Process.
    """
    for it in NI.remote_items(snap):
        if it["id"] == item_id:
            if not it.get("can_disconnect") or not it.get("pid"):
                return False, "این اتصال از این‌جا قطع‌شدنی نیست."
            (runner or ps)("Stop-Process -Id %d -Force -ErrorAction SilentlyContinue" % int(it["pid"]), 20)
            return True, "«%s» قطع شد." % it["title"]
    return False, "این اتصال دیگر برقرار نیست."


def do_autopilot(name, enable, runner=None, ap_dir=None):
    """مکث/ادامهٔ یک کارِ خودگردان: enabled در jobs.json و — برای مکث — بستنِ همان کار (مثلِ Stop-Job2 ِ خودِ خودگردان).

    ورودی: name، enable (bool)، ap_dir؛ خروجی: (ok, متن)؛ اثر جانبی: نوشتنِ jobs.json، Stop-ScheduledTask/Stop-Process.
    """
    ap = ap_dir or AUTOPILOT_DIR
    path = os.path.join(ap, "jobs.json")
    reg = read_json(path)
    if not isinstance(reg, dict):
        return False, "خودگردان روی این کامپیوتر نیست."
    job = next((j for j in reg.get("jobs") or [] if j.get("name") == name), None)
    if job is None:
        return False, "چنین کارِ پس‌زمینه‌ای نیست."
    if name == "nm-node":
        return False, "برای مکثِ خودِ NM از «مکثِ کلِ سرورِ پردازش» استفاده کنید."
    if enable:
        job.pop("enabled", None)
    else:
        job["enabled"] = False
    tmp = path + ".nm-tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(reg, fh, ensure_ascii=False, indent=4)
    os.replace(tmp, path)
    if not enable:
        parts = []
        if job.get("task"):
            parts.append("Stop-ScheduledTask -TaskName '%s' -ErrorAction SilentlyContinue" % str(job["task"]).replace("'", "''"))
        if job.get("command"):
            parts.append("Stop-ScheduledTask -TaskName 'NMA-%s' -ErrorAction SilentlyContinue" % name.replace("'", "''"))
        if job.get("running_match"):
            parts.append("Get-CimInstance Win32_Process -Filter \"Name='powershell.exe' OR Name='python.exe' OR Name='curl.exe'\" | "
                         "Where-Object { \"$($_.CommandLine)\" -match '%s' -and \"$($_.CommandLine)\" -notmatch 'autopilot\\.ps1' } | "
                         "ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }" % str(job["running_match"]).replace("'", "''"))
        if parts:
            (runner or ps)("; ".join(parts), 60)
    return True, ("«%s» دوباره در نوبتِ خودگردان است." if enable else "«%s» مکث شد؛ فایل‌های نیمه‌کاره‌اش می‌مانند.") % NI.AP_FA.get(name, (name,))[0]


def enforce_timers(cdir, runner=None, now=None):
    """زمان‌سنج‌ها: بستنِ دسترسی یا مکثِ تونلی که وقتش گذشته خودکار برمی‌گردد.

    ورودی: cdir، now؛ خروجی: [متنِ کارهای انجام‌شده]؛ اثر جانبی: do_allow / do_link_resume.
    """
    now = now or time.time()
    done = []
    rb = read_json(_state_path(cdir, "remote-block"))
    if isinstance(rb, dict) and now >= float(rb.get("until") or 0):
        done.append(do_allow(cdir, runner, "پایانِ زمانِ بستن")[1])
    lp = read_json(_state_path(cdir, "link-pause"))
    if isinstance(lp, dict) and now >= float(lp.get("until") or 0):
        done.append(do_link_resume(cdir, runner, "پایانِ زمانِ مکث")[1])
    return done


def handle(req, cdir, data, snap_fn, runner=None):
    """یک درخواستِ کنترل از عامل را اجرا می‌کند (فقط فهرستِ مجاز).

    ورودی: req = {id, action, args, who, at}، cdir، data، snap_fn (عکسِ تازه)؛ خروجی: {id, ok, text, at}.
    """
    action = req.get("action")
    ok, args = NI.check_action(action, req.get("args") or {})
    if not ok:
        return {"id": req.get("id"), "ok": False, "text": args, "at": time.time()}
    if action not in NI.HELPER_ACTIONS:
        return {"id": req.get("id"), "ok": False, "text": "این کنترل کارِ دستیار نیست.", "at": time.time()}
    if time.time() - float(req.get("at") or 0) > 120:
        return {"id": req.get("id"), "ok": False, "text": "درخواست کهنه شد و اجرا نشد.", "at": time.time()}
    who = NI.mask(req.get("who") or "?", 80)
    try:
        if action == "remote.block":
            ok, text = do_block(cdir, data, args["minutes"], who, snap_fn(), runner)
        elif action == "remote.allow":
            ok, text = do_allow(cdir, runner)
        elif action == "link.pause":
            ok, text = do_link_pause(cdir, data, args["minutes"], who, snap_fn(), runner)
        elif action == "link.resume":
            ok, text = do_link_resume(cdir, runner)
        elif action == "remote.disconnect":
            ok, text = do_disconnect(args["id"], snap_fn(), runner)
        elif action in ("autopilot.pause", "autopilot.resume"):
            ok, text = do_autopilot(args["name"], action == "autopilot.resume", runner)
        else:
            ok, text = False, "ناشناخته"
    except Exception as e:  # noqa: BLE001
        ok, text = False, "خطا: %s" % NI.mask(e, 200)
    return {"id": req.get("id"), "ok": ok, "text": text, "at": time.time()}


def timers_view(cdir):
    """وضعِ زمان‌سنج‌ها برای صفحه: {remote_block: {...}|None, link_pause: {...}|None}.

    ورودی: cdir؛ خروجی: dict.
    """
    return {"remote_block": read_json(_state_path(cdir, "remote-block")), "link_pause": read_json(_state_path(cdir, "link-pause"))}


# ───────────────────────────── حلقهٔ دستیار

def serve(data, once=False, runner=None, sleep=time.sleep):
    """حلقهٔ دستیار: درخواست‌ها، عکسِ لحظه‌ای (فقط وقتی کسی نگاه می‌کند) و زمان‌سنج‌ها. با عوضِ شدنِ کدِ خودش، از نو اجرا می‌شود.

    ورودی: data، once (آزمون: یک دور)، runner، sleep؛ اثر جانبی: فایل‌های control/.
    """
    cdir = control_dir(data)
    me = os.path.abspath(__file__)
    stamp = os.path.getmtime(me) if os.path.exists(me) else 0
    last_snap, last_timer = 0.0, 0.0
    cache = {"snap": None}

    def fresh_snap():
        """عکسِ تازه با دسترسیِ سیستم (و نامِ کلیدها).

        خروجی: dict.
        """
        s = collect(True, runner)
        s["keys"] = key_names()
        cache["snap"] = s
        return s

    log = os.path.join(cdir, "helper.log")
    while True:
        viewing = False
        try:
            viewing = time.time() - (os.path.getmtime(os.path.join(cdir, "viewing")) if os.path.exists(os.path.join(cdir, "viewing")) else 0) < VIEW_FRESH_S
            for fn in sorted(os.listdir(os.path.join(cdir, "helper-in"))):
                if not fn.endswith(".json"):
                    continue                     # فایلِ موقتِ نیمه‌نوشته (.tmp) دست نمی‌خورد
                p = os.path.join(cdir, "helper-in", fn)
                req = read_json(p, {}) or {}
                try:
                    os.remove(p)
                except OSError:
                    pass
                if not req.get("id"):
                    continue
                res = handle(req, cdir, data, fresh_snap, runner)
                write_json(os.path.join(cdir, "helper-out", "%s.json" % re.sub(r"[^\w-]", "", str(req["id"]))[:40]), res)
                with open(log, "a", encoding="utf-8") as fh:
                    fh.write("%s %s %s %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), req.get("action"), "ok" if res["ok"] else "FAIL", res["text"][:200]))
                last_snap = 0.0
            if viewing and time.time() - last_snap >= SNAP_EVERY_S:
                s = fresh_snap()
                s["timers"] = timers_view(cdir)
                s["helper"] = {"version": NI.__name__, "pid": os.getpid()}
                write_json(os.path.join(cdir, "helper-snap.json"), s)
                last_snap = time.time()
            if time.time() - last_timer >= 20:
                last_timer = time.time()
                for text in enforce_timers(cdir, runner):
                    with open(log, "a", encoding="utf-8") as fh:
                        fh.write("%s timer %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), text))
                for fn in os.listdir(os.path.join(cdir, "helper-out")):        # جواب‌های جانمانده (عامل نخوانده) بعد از ۱۰ دقیقه پاک
                    p = os.path.join(cdir, "helper-out", fn)
                    if time.time() - os.path.getmtime(p) > 600:
                        os.remove(p)
                if os.path.exists(log) and os.path.getsize(log) > 512 * 1024:
                    os.replace(log, log + ".1")
            with open(os.path.join(cdir, "helper-alive"), "w") as fh:
                fh.write(str(int(time.time())))
        except Exception as e:  # noqa: BLE001 - دستیار هرگز با یک خطا نمی‌میرد
            try:
                with open(log, "a", encoding="utf-8") as fh:
                    fh.write("%s error %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), NI.mask(e, 300)))
            except OSError:
                pass
        if once:
            return
        if os.path.exists(me) and os.path.getmtime(me) != stamp:          # به‌روزرسانیِ کد ⇒ با کدِ تازه از نو
            os.execv(sys.executable, [sys.executable] + sys.argv)
        sleep(1.0 if viewing else 5.0)


def install(data, user=None, runner=None):
    """نصبِ دستیار به‌عنوانِ کارِ زمان‌بندی‌شدهٔ SYSTEM (هنگامِ روشن شدن + هر ۵ دقیقه برای برخاستن پس از خطا) و محدود کردنِ پوشهٔ کنترل.

    ورودی: data، user (کاربرِ عامل که باید بتواند درخواست بنویسد)؛ خروجی: (ok, متن)؛ نیاز به دسترسیِ مدیر.
    """
    run = runner or ps
    cdir = control_dir(data)
    user = user or os.environ.get("USERNAME") or ""
    exe = sys.executable
    if exe.lower().endswith("python.exe") and os.path.exists(exe[:-10] + "pythonw.exe"):
        exe = exe[:-10] + "pythonw.exe"
    q = lambda s: str(s).replace("'", "''")  # noqa: E731
    script = ("$a=New-ScheduledTaskAction -Execute '%s' -Argument '\"%s\" --serve --data \"%s\"' -WorkingDirectory '%s';"
              "$t1=New-ScheduledTaskTrigger -AtStartup;"
              "$t2=New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval (New-TimeSpan -Minutes 5) -RepetitionDuration (New-TimeSpan -Days 3650);"
              "$p=New-ScheduledTaskPrincipal -UserId 'SYSTEM' -LogonType ServiceAccount -RunLevel Highest;"
              "$s=New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit ([TimeSpan]::Zero) -MultipleInstances IgnoreNew -Hidden;"
              "Register-ScheduledTask -TaskName '%s' -Action $a -Trigger @($t1,$t2) -Principal $p -Settings $s -Description 'NM: helper of the local now page (remote sessions, firewall timers)' -Force | Out-Null;"
              "Start-ScheduledTask -TaskName '%s'; 'ok'"
              % (q(exe), q(os.path.abspath(__file__)), q(data), q(HERE), TASK, TASK))
    code, out = run(script, 120)
    if user:
        _run(["icacls", cdir, "/inheritance:r", "/grant:r", "*S-1-5-18:(OI)(CI)F", "*S-1-5-32-544:(OI)(CI)F", "%s:(OI)(CI)M" % user], 60)
    ok = "ok" in (out or "")
    return ok, ("دستیار نصب شد (%s)" % TASK) if ok else ("نصب نشد: %s" % NI.mask(out, 300))


def main(argv=None):
    """نقطهٔ ورود: --install / --uninstall / --serve / --reallow، همه با --data.

    ورودی: argv؛ خروجی: کدِ خروج.
    """
    argv = list(sys.argv[1:] if argv is None else argv)
    data = ""
    if "--data" in argv:
        data = argv[argv.index("--data") + 1]
    if not data:
        try:
            import nm_data
            data = nm_data.data_root(HERE)
        except Exception:  # noqa: BLE001
            data = os.path.join(os.path.expanduser("~"), "NMarketing-data")
    if "--install" in argv:
        user = argv[argv.index("--user") + 1] if "--user" in argv else None
        ok, text = install(data, user)
        print(text)
        return 0 if ok else 1
    if "--uninstall" in argv:
        ps("Unregister-ScheduledTask -TaskName '%s' -Confirm:$false -ErrorAction SilentlyContinue" % TASK, 60)
        print("removed")
        return 0
    if "--reallow" in argv:
        cdir = control_dir(data)
        for t in enforce_timers(cdir):
            print(t)
        return 0
    if "--serve" in argv:
        serve(data)
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
