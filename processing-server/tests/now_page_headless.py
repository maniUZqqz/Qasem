# -*- coding: utf-8 -*-
"""بازبینیِ مرورگریِ صفحهٔ «الان چه کاری انجام می‌شود» با headless Chromium روی خودِ VPS و دادهٔ ساختگیِ گره (هیچ پنجره‌ای روی رایانهٔ مالک).

    PLAYWRIGHT_BROWSERS_PATH=/opt/up3d-uitest/browsers /opt/up3d-uitest/venv/bin/python processing/tests/now_page_headless.py <پوشهٔ processing> <پوشهٔ خروجیِ عکس‌ها>

بررسی‌ها: RTL و فارسی، رقمِ فارسی، همهٔ بخش‌ها پر، بی‌خطای جاوااسکریپت، بی‌اسکرولِ افقی در عرضِ ۳۹۰، کادرِ تأیید با متنِ اثر،
«مکثِ کلِ سرور» ⇒ وضعِ مکث در سربرگ، مکثِ تونل بی تیکِ «می‌دانم» اجرا نمی‌شود. خروجی: PASS/FAIL.
"""
import json
import os
import sys
import tempfile
import time

PROC, OUT = sys.argv[1], sys.argv[2]
sys.path.insert(0, PROC)
sys.path.insert(0, os.path.join(PROC, "tests"))
os.makedirs(OUT, exist_ok=True)
import now_page as NP  # noqa: E402
from test_now_page import SNAP, FakeAgent, FakeJob, FakeSite  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

tmp = tempfile.mkdtemp(prefix="nodenow-ui-")
agent = FakeAgent(tmp)
agent.SITE_FOR_NOW = FakeSite()
ctl = NP.Control(tmp)
snap = dict(SNAP)
snap["privileged"] = True
NP.NOW = NP.Now(agent, ctl, snap_provider=lambda: dict(snap))
open(os.path.join(ctl.cdir, "helper-alive"), "w").write("1")
job = FakeJob()
ctl.job_started(job)
ctl.on_progress(job, 0.2, "در حالِ ساختنِ تصویر")
time.sleep(0.2)
ctl.on_progress(job, 0.3, "در حالِ ساختنِ تصویر")
NP.NOW.prev_files = {}
srv = NP.serve(port=0)
port = srv.server_address[1]
url = "http://127.0.0.1:%d/" % port
fails, errors = [], []


def check(cond, what):
    """یک بررسی؛ شکست در فهرست می‌رود."""
    print(("ok   " if cond else "FAIL ") + what)
    if not cond:
        fails.append(what)


with sync_playwright() as p:
    browser = p.chromium.launch()
    try:
        for width in (390, 1200):
            page = browser.new_page(viewport={"width": width, "height": 900}, bypass_csp=True)
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(url)
            page.wait_for_function("document.getElementById('sum').textContent.indexOf('سرورِ پردازش') >= 0", timeout=20000)
            check(page.evaluate("document.documentElement.dir") == "rtl", "rtl (%d)" % width)
            sw = page.evaluate("document.documentElement.scrollWidth")
            check(sw <= width + 1, "no horizontal scroll at %d (scrollWidth %s)" % (width, sw))
            body = page.evaluate("document.body.textContent")
            for word in ("تونلِ پیوندِ NM", "نشستِ SSH", "RustDesk", "ساختِ گفتار", "ComfyUI", "دفترِ کنترل‌ها", "۳۰٪"):
                check(word in body, "shows «%s» (%d)" % (word, width))
            check("abcdef123" not in body and "AAAABBBBCCCC" not in body, "no secrets on the page (%d)" % width)
            page.screenshot(path=os.path.join(OUT, "now-%d.png" % width), full_page=True)
            page.close()
        page = browser.new_page(viewport={"width": 390, "height": 900}, bypass_csp=True)
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(url)
        page.wait_for_selector("button[data-a='node.pause']", timeout=20000)
        page.click("button[data-a='node.pause']")
        page.wait_for_selector("#dlg", state="visible")
        check("کارِ تازه برداشته نمی‌شود" in page.inner_text("#dlg"), "confirm dialog explains the effect")
        page.screenshot(path=os.path.join(OUT, "now-confirm-390.png"))
        page.click("#dlg-ok")
        page.wait_for_function("document.getElementById('sum').textContent.indexOf('مکث شده') >= 0", timeout=20000)
        check(bool(ctl.paused()), "node.pause reached the control (paused)")
        check(ctl.actions(1)[0]["action"] == "node.pause", "the action is in the log")
        page.click("button[data-a='link.pause']")
        page.wait_for_selector("#dlg", state="visible")
        page.click("#dlg-ok")                     # without «می‌دانم»
        time.sleep(0.5)
        check(page.is_visible("#dlg"), "link pause needs the «I understand» tick")
        page.click("#dlg-no")
        st = json.loads(page.evaluate("fetch('/api/now').then(r => r.text())"))
        check(st["node"]["paused"] is not None, "api/now says paused")
        page.close()
    finally:
        browser.close()
        srv.shutdown()

check(not errors, "no JavaScript errors %s" % errors[:3])
print("PASS" if not fails else "FAIL: %s" % fails)
sys.exit(0 if not fails else 1)
