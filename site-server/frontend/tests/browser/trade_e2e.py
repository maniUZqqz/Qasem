# -*- coding: utf-8 -*-
"""آزمونِ مرورگریِ بخشِ «تجارت، واردات و صادرات» (Playwright، Python).

اجرا (از رایانه‌ای که Playwright دارد؛ برای stage با تونلِ ssh به سرورِ آزمایشی):
    python -X utf8 frontend/tests/browser/trade_e2e.py --base http://127.0.0.1:5977 --store 40 --user <مالک> --password '<رمز>' \
        [--viewer کاربر:رمز] [--support کاربر:رمز] [--keep] [--trace]
  روی سرورِ زنده (بی‌دانستنِ رمزِ کسی): توکنِ access ِ مالکِ فروشگاه را از Django بسازید و بدهید:
    python -X utf8 frontend/tests/browser/trade_e2e.py --base https://<نشانی> --store <شناسه> --access '<توکن>' [--viewer token:<توکن>] [--support token:<توکن>]
  (بیننده/پشتیبان اختیارند؛ بدونشان آن دو گام اجرا نمی‌شوند.)

چه می‌کند: ورود با API، نمای کلی، ساختِ «نمونهٔ آموزشی»، دوره/درس/آزمون/واژه‌نامه، دکمهٔ «؟»، یک پروندهٔ صادرات (آبپاش به عراق، حملِ جاده‌ای)
و یک پروندهٔ واردات (گرانول، L/C) با جادوگر، طی‌کردنِ همهٔ مرحله‌ها (کار، سند، انطباق) تا بسته‌شدنِ پرونده، سه PDF و بررسیِ بایتِ %PDF،
هر دو ماشین‌حساب با عددِ دست‌حساب، نرخ، پرداخت و «انجام شد»، تعهدِ ارزی و تسویه، استعلام و مقایسه، گزارش‌ها و اکسل، نقشِ بیننده/پشتیبان و
سرریزِ افقیِ موبایل در هر صفحه. در پایان دادهٔ آزمون (پرونده، طرف، نرخ، پرداخت …) را با API پاک می‌کند؛ فقط «نمونهٔ آموزشی» می‌ماند.

قواعد: chromium با `channel='chromium'` (بدونِ persistent context) و بستنِ مرورگر در finally. خروجی: «OK/FAIL» برای هر گام؛ کدِ خروجِ ۰ فقط اگر همه OK باشد.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
import traceback

from playwright.sync_api import Page, expect, sync_playwright

results: list[tuple[str, bool, str]] = []
# شناسه‌هایی که این اجرا ساخته و در پایان پاک می‌شوند
created: dict[str, list[int]] = {"deals": [], "rates": [], "commitments": [], "rfqs": [], "payments": []}


def step(name):
    """دکوراتورِ گام: اجرا می‌کند، خطا را ثبت می‌کند و ادامه می‌دهد (یک گامِ خراب بقیه را متوقف نمی‌کند)."""
    def deco(fn):
        def run(*a, **k):
            try:
                fn(*a, **k)
                results.append((name, True, ""))
                print("OK  ", name, flush=True)
            except Exception as e:  # noqa: BLE001
                results.append((name, False, f"{type(e).__name__}: {str(e)[:400]}"))
                print("FAIL", name, "\n     ", str(e)[:400].replace("\n", " "), flush=True)
                if "--trace" in sys.argv:
                    traceback.print_exc()
        return run
    return deco


class Api:
    """درخواست‌های مستقیم به API (ورود، سنجشِ PDF، پاک‌سازی)؛ نشانی «بعد از /api/v1» است و روی ۴۰۱ دوباره وارد می‌شود."""

    def __init__(self, pw, base, user="", password="", access="", refresh=""):
        """با «کاربر + رمز» وارد می‌شود، یا (برای سرورِ زنده بی‌دانستنِ رمز) با توکنِ access که از پیش ساخته شده است."""
        self.ctx = pw.request.new_context(base_url=base)
        self.cred = (user, password)
        if access:
            self.tokens = {"access": access, "refresh": refresh}
            self.h = {"Authorization": "Bearer " + access}
        else:
            self.login()

    def login(self):
        """ورودِ تازه؛ در حالتِ توکن، access با refresh تازه می‌شود (اگر refresh داده شده باشد)."""
        if not self.cred[0] and self.tokens.get("refresh"):
            r = self.ctx.post("/api/v1/auth/refresh/", data={"refresh": self.tokens["refresh"]})
            assert r.ok, f"تازه‌سازیِ توکن ناموفق: {r.status}"
            self.tokens["access"] = r.json()["access"]
        else:
            r = self.ctx.post("/api/v1/auth/login/", data={"username": self.cred[0], "password": self.cred[1]})
            assert r.ok, f"ورود ناموفق: {r.status}"
            self.tokens = r.json()
        self.h = {"Authorization": "Bearer " + self.tokens["access"]}

    def _do(self, method, path, **kw):
        r = getattr(self.ctx, method)("/api/v1" + path, headers=self.h, **kw)
        if r.status == 401:
            self.login()
            r = getattr(self.ctx, method)("/api/v1" + path, headers=self.h, **kw)
        return r

    def get(self, path, **kw):
        return self._do("get", path, **kw)

    def delete(self, path):
        return self._do("delete", path)

    def init_script(self, store):
        """اسکریپتی که توکن‌ها را پیش از بارِ برنامه در localStorage می‌گذارد."""
        return (f"localStorage.setItem('access', {json.dumps(self.tokens['access'])}); localStorage.setItem('refresh', {json.dumps(self.tokens['refresh'])}); "
                f"localStorage.setItem('last-store', '{store}');")


def api_from(pw, base, spec: str) -> "Api":
    """«کاربر:رمز» یا «token:<access>» را به یک Api تبدیل می‌کند (برای نقشِ بیننده/پشتیبان)."""
    if spec.startswith("token:"):
        return Api(pw, base, access=spec[len("token:"):])
    u, p = spec.split(":", 1)
    return Api(pw, base, u, p)


def goto(page: Page, base, path):
    page.goto(f"{base}/panel{path}", wait_until="load", timeout=90000)
    page.wait_for_selector("[data-testid=trade-root], [role=alert], .u-card", timeout=60000)


def pick(page_or_loc, selector: str, label_part: str, timeout: float = 25.0):
    """گزینه‌ای از یک select را با بخشی از برچسبش انتخاب می‌کند؛ تا رسیدنِ گزینه‌ها (فهرست‌ها از API می‌آیند) صبر می‌کند."""
    sel = page_or_loc.locator(selector).first
    sel.wait_for(timeout=timeout * 1000)
    end = time.time() + timeout
    while True:
        value = sel.evaluate("(el, part) => { const o = [...el.options].find(x => x.textContent.includes(part)); return o ? o.value : null; }", label_part)
        if value is not None:
            break
        assert time.time() < end, f"گزینهٔ «{label_part}» در {selector} نیست"
        time.sleep(0.3)
    sel.select_option(value)


def field_input(scope, label, timeout: float = 15.0):
    """ورودیِ یک فیلدِ فرم را با متنِ دقیقِ برچسب (خطِ اول، بدونِ ستاره) پیدا می‌کند؛ تا آمدنِ فرم (بارِ تنبل/API) صبر می‌کند."""
    end = time.time() + timeout
    while True:
        cells = scope.locator("div.tr-form-grid > div")
        for i in range(cells.count()):
            first = cells.nth(i).inner_text().split("\n")[0].replace("*", "").strip()
            if first == label:
                return cells.nth(i).locator("input, select, textarea").first
        if time.time() > end:
            raise AssertionError(f"فیلدِ «{label}» پیدا نشد")
        time.sleep(0.3)


def wizard(page, base, store, direction, title, country, quick, currency, incoterm, mode, pay, n_stages_text):
    """جادوگرِ «پروندهٔ تازه» را از گامِ ۱ تا ساخت می‌رود؛ شناسهٔ پرونده را برمی‌گرداند."""
    goto(page, base, f"/stores/{store}/trade/deals?new={direction}")
    expect(page.get_by_role("dialog")).to_be_visible()
    page.locator(f"[data-choice={direction}]").click()
    page.locator("[data-field=title]").fill(title)
    page.get_by_test_id("wizard-next").click()
    pick(page, "[data-field=country]", country)
    page.locator("[data-field=quick-name]").fill(quick)
    page.get_by_test_id("wizard-next").click()
    expect(page.get_by_test_id("wizard-step-2")).to_be_visible()
    pick(page, "[data-field=currency]", currency)
    pick(page, "[data-field=incoterm]", incoterm)
    pick(page, "[data-field=transport_mode]", mode)
    expect(page.get_by_test_id("incoterm-card")).to_be_visible()
    page.get_by_test_id("wizard-next").click()
    pick(page, "[data-field=payment_method]", pay)
    page.get_by_test_id("wizard-next").click()
    expect(page.get_by_test_id("wizard-step-4")).to_contain_text(n_stages_text)
    page.get_by_test_id("wizard-create").click()
    page.wait_for_url(re.compile(r".*/trade/deals/\d+"), timeout=25000)
    did = int(re.search(r"/deals/(\d+)", page.url).group(1))
    created["deals"].append(did)
    expect(page.get_by_test_id("deal-page")).to_be_visible()
    return did


def add_line(page, desc_en, qty, price, hs):
    """یک سطرِ کالا از تبِ «کالاها» (جمعِ ارزشِ کالا در جدول دیده می‌شود)."""
    page.get_by_role("tab", name=re.compile("^کالاها")).click()
    page.get_by_test_id("new-line").click()
    dlg = page.get_by_role("dialog")
    dlg.locator("[data-field=description_en]").fill(desc_en)
    dlg.locator("[data-field=hs_code]").fill(hs)
    field_input(dlg, "تعداد").fill(qty)
    field_input(dlg, "قیمتِ هر واحد (USD)").fill(price)
    page.get_by_test_id("record-save").click()
    expect(page.get_by_test_id("lines-table")).to_be_visible(timeout=15000)


def settle_stage(page, panel):
    """کارهای تیک‌نخورده را تیک می‌زند و سندهای الزامیِ «ندارم/درخواست/ایراد» را «دریافت شد» می‌کند؛ بعد از هر کنش تا تازه‌شدنِ صفحه کمی صبر می‌کند."""
    for _ in range(40):
        box = panel.locator("[data-task] input[type=checkbox]:not(:checked)")
        if box.count() == 0:
            break
        box.first.click()
        page.wait_for_timeout(450)
    for _ in range(40):
        sel = panel.locator("[data-doc] select").evaluate_all("els => els.findIndex(e => ['missing','requested','rejected'].includes(e.value))")
        if sel < 0:
            break
        panel.locator("[data-doc] select").nth(sel).select_option("received")
        page.wait_for_timeout(450)


def complete_all_stages(page, total):
    """هر مرحله: کارها را تیک می‌زند، سندهای الزامی را «دریافت شد» می‌کند و مرحله را تکمیل می‌کند؛ پیش از مرحلهٔ آخر انطباق تأیید می‌شود.
    اگر سرور به‌خاطرِ دیرآمدنِ دادهٔ صفحه موانعی را برگرداند، همان‌ها دوباره انجام و تکمیل تا ۴ بار تکرار می‌شود (آزمونِ پایدار روی سرورِ کند)."""
    for i in range(total):
        page.get_by_role("tab", name=re.compile("^مسیر")).click()
        panel = page.get_by_test_id("stage-panel")
        expect(panel).to_be_visible()
        stage = panel.get_attribute("data-stage")
        if i == 0:
            page.get_by_test_id("stage-complete").click()  # بدونِ انجامِ کارها باید با فهرستِ موانع رد شود
            expect(page.locator("[role=alert]").first).to_contain_text("الزامی")
        for attempt in range(4):
            settle_stage(page, panel)
            if i == total - 1:
                page.get_by_role("tab", name=re.compile("^انطباق")).click()
                page.locator("[data-compliance]").first.wait_for(timeout=15000)  # فهرست از API می‌آید؛ بدونِ صبر findIndex روی فهرستِ خالی ⇒ -1
                page.wait_for_timeout(800)
                for _ in range(60):
                    idx = page.locator("[data-compliance] select").evaluate_all("els => els.findIndex(e => !['approved','not_applicable'].includes(e.value))")
                    if idx < 0:
                        break
                    page.locator("[data-compliance] select").nth(idx).select_option("approved")
                    page.wait_for_timeout(450)
                page.get_by_role("tab", name=re.compile("^مسیر")).click()
                panel = page.get_by_test_id("stage-panel")
            page.wait_for_timeout(500)
            page.get_by_test_id("stage-complete").click()
            try:
                if i < total - 1:
                    expect(page.get_by_test_id("stage-panel")).not_to_have_attribute("data-stage", stage, timeout=20000)
                else:
                    page.wait_for_timeout(1500)
                break
            except AssertionError:
                if attempt == 3:
                    raise
                panel = page.get_by_test_id("stage-panel")  # مانعی مانده بود؛ دوباره انجام می‌دهیم


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True)
    ap.add_argument("--store", required=True)
    ap.add_argument("--user", default="", help="کاربرِ مالک/مدیرِ فروشگاه (یا به‌جایش --access)")
    ap.add_argument("--password", default="")
    ap.add_argument("--access", default="", help="توکنِ access ِ از پیش ساخته‌شده (برای سرورِ زنده، بی‌دانستنِ رمز)")
    ap.add_argument("--refresh", default="", help="توکنِ refresh (اختیاری؛ برای تازه‌سازیِ access)")
    ap.add_argument("--viewer", default="", help="«کاربر:رمز» یا «token:<access>»")
    ap.add_argument("--support", default="", help="«کاربر:رمز» یا «token:<access>»")
    ap.add_argument("--keep", action="store_true", help="دادهٔ آزمون را پاک نکن")
    ap.add_argument("--trace", action="store_true")
    args = ap.parse_args()
    base, store = args.base.rstrip("/"), args.store
    T = f"/stores/{store}/trade"

    with sync_playwright() as pw:
        assert (args.user and args.password) or args.access, "یا --user و --password یا --access لازم است"
        api = Api(pw, base, args.user, args.password, args.access, args.refresh)
        browser = pw.chromium.launch(channel="chromium")
        try:
            ctx = browser.new_context(viewport={"width": 1366, "height": 900}, locale="fa-IR", accept_downloads=True)
            ctx.add_init_script(api.init_script(store))
            page = ctx.new_page()
            page.set_default_timeout(30000)
            errors: list[str] = []
            page.on("pageerror", lambda e: errors.append("pageerror: " + str(e)[:200]))
            page.on("console", lambda m: errors.append(m.text[:200]) if m.type == "error" else None)

            @step("نمای کلی بالا می‌آید، راهنمای صفحه باز/بسته می‌شود و منو گروهِ «تجارت خارجی» دارد")
            def _home():
                goto(page, base, f"/stores/{store}/trade")
                expect(page.get_by_test_id("trade-root")).to_contain_text("تجارت، واردات و صادرات")
                head = page.get_by_test_id("page-help").get_by_role("button").first
                head.click()
                head.click()
                expect(page.get_by_text("قدمِ بعدیِ شما")).to_be_visible()
                expect(page.locator("aside").get_by_text("تجارت خارجی").first).to_be_visible()
            _home()

            @step("دکمهٔ «؟»: پنجرهٔ راهنمای بافتاری با «این چیست؟» باز می‌شود")
            def _help():
                page.locator("[data-help]").first.click()
                expect(page.get_by_test_id("help-drawer")).to_contain_text("این چیست؟", timeout=10000)
                page.keyboard.press("Escape")
                expect(page.get_by_test_id("help-drawer")).to_have_count(0)
            _help()

            @step("نمونهٔ آموزشی ساخته می‌شود (یک‌بار) و پرونده‌هایش علامت دارند")
            def _demo():
                r = api.get(f"{T}/demo/").json()
                if not r["exists"]:
                    goto(page, base, f"/stores/{store}/trade")
                    page.get_by_test_id("make-demo").first.click()
                    page.wait_for_url(re.compile(r".*/trade/deals/\d+"), timeout=40000)
                r = api.get(f"{T}/demo/").json()
                assert r["exists"] and sorted(d["direction"] for d in r["deals"]) == ["export", "import"], r
                goto(page, base, f"/stores/{store}/trade/deals/{r['deals'][0]['id']}")
                expect(page.get_by_test_id("deal-page")).to_contain_text("نمونهٔ آموزشی")
                expect(page.get_by_test_id("next-step")).to_be_visible()
            _demo()

            @step("دوره: ۱۴ فصل، درس، «خواندم»، آزمونِ فصل و واژه‌نامه")
            def _learn():
                goto(page, base, f"/stores/{store}/trade/learn")
                expect(page.locator("[data-module]")).to_have_count(14, timeout=15000)
                page.get_by_test_id("continue-learning").click()
                expect(page.get_by_test_id("lesson-body")).to_be_visible()
                page.get_by_test_id("lesson-done").click()
                expect(page.get_by_test_id("lesson-done")).to_contain_text("✓", timeout=10000)
                goto(page, base, f"/stores/{store}/trade/learn/quiz/m01-big-picture")
                expect(page.get_by_test_id("quiz-page")).to_be_visible()
                for q in page.locator("[data-question]").all():
                    q.locator("[data-option='0'] input").check()
                page.get_by_test_id("quiz-submit").click()
                expect(page.get_by_test_id("quiz-result")).to_be_visible(timeout=10000)
                goto(page, base, f"/stores/{store}/trade/learn/glossary")
                page.get_by_test_id("glossary-q").fill("FOB")
                expect(page.locator("[data-testid=glossary-list] details").first).to_be_visible(timeout=10000)
            _learn()

            ex_id = im_id = 0

            @step("جادوگرِ صادرات (آبپاش به عراق، جاده‌ای): هشدارِ FOB با حملِ جاده‌ای، سپس FCA")
            def _wiz_export():
                nonlocal ex_id
                goto(page, base, f"/stores/{store}/trade/deals?new=export")
                page.locator("[data-choice=export]").click()
                page.locator("[data-field=title]").fill("E2E — صادرات آبپاش به عراق")
                page.get_by_test_id("wizard-next").click()
                pick(page, "[data-field=country]", "عراق")
                page.locator("[data-field=quick-name]").fill("E2E خریدارِ بغداد")
                page.get_by_test_id("wizard-next").click()
                pick(page, "[data-field=currency]", "USD")
                pick(page, "[data-field=incoterm]", "FOB")
                pick(page, "[data-field=transport_mode]", "جاده")
                expect(page.get_by_test_id("incoterm-card")).to_contain_text("فقط برای حملِ دریایی")
                pick(page, "[data-field=incoterm]", "FCA")
                expect(page.get_by_test_id("incoterm-card")).not_to_contain_text("فقط برای حملِ دریایی")
                page.get_by_test_id("wizard-next").click()
                pick(page, "[data-field=payment_method]", "پیش‌پرداخت")
                page.get_by_test_id("wizard-next").click()
                expect(page.get_by_test_id("wizard-step-4")).to_contain_text("۱۱ مرحله")
                page.get_by_test_id("wizard-create").click()
                page.wait_for_url(re.compile(r".*/trade/deals/\d+"), timeout=25000)
                ex_id = int(re.search(r"/deals/(\d+)", page.url).group(1))
                created["deals"].append(ex_id)
                expect(page.get_by_test_id("next-step")).to_be_visible()
            _wiz_export()

            @step("صادرات: سطرِ کالا، همهٔ ۱۱ مرحله (با ردِ تکمیلِ ناقص) و بسته‌شدنِ پرونده")
            def _export_flow():
                add_line(page, "Impact sprinkler 1/2 inch", "500", "2.4", "8424.82")
                expect(page.get_by_test_id("lines-table")).to_contain_text("۱٬۲۰۰")
                complete_all_stages(page, 11)
                d = api.get(f"{T}/deals/{ex_id}/").json()
                assert d["status"] == "done", d["status"]
            if ex_id:
                _export_flow()

            @step("PDFها: پیش‌فاکتور، فاکتور و پکینگ‌لیست ساخته و با بایتِ %PDF سنجیده می‌شوند")
            def _pdf():
                page.get_by_role("tab", name=re.compile("^اسناد")).click()
                for kind in ("proforma", "commercial_invoice", "packing_list"):
                    page.locator("[data-field=kind]").select_option(kind)
                    try:
                        with ctx.expect_page(timeout=12000) as popup:
                            page.get_by_test_id("generate-pdf").click()
                        popup.value.close()
                    except Exception:  # noqa: BLE001 — اگر مرورگر پنجرهٔ تازه را نبست، سنجشِ اصلی با API است
                        page.wait_for_timeout(1500)
                gens = api.get(f"{T}/deals/{ex_id}/generate/").json()
                assert len(gens) == 3, gens
                for g in gens:
                    r = api.get(f"{T}/deals/{ex_id}/generated/{g['id']}/pdf/")
                    assert r.ok and r.headers.get("content-type", "").startswith("application/pdf"), r.status
                    assert r.body()[:5] == b"%PDF-", g["kind"]
                    assert len(r.body()) > 3000, len(r.body())
                expect(page.locator("[data-generated]")).to_have_count(3, timeout=10000)
            if ex_id:
                _pdf()

            @step("واردات (گرانول، دریایی، L/C): جادوگر، سطر و همهٔ ۹ مرحله")
            def _import_flow():
                nonlocal im_id
                im_id = wizard(page, base, store, "import", "E2E — واردات گرانول پلی‌اتیلن", "امارات", "E2E تأمین‌کنندهٔ دبی", "USD", "CFR", "دریایی", "اعتبار اسنادی دیداری", "۹ مرحله")
                add_line(page, "PE100 granules", "1000", "1.2", "3901.20")
                complete_all_stages(page, 9)
                d = api.get(f"{T}/deals/{im_id}/").json()
                assert d["status"] == "done", d["status"]
            _import_flow()

            @step("ماشین‌حسابِ واردات با عددِ دست‌حساب: بهای تمام‌شده ۲۹٬۹۴۰٬۰۰۰٬۰۰۰ ریال")
            def _calc_landed():
                goto(page, base, f"/stores/{store}/trade/calculators?tab=landed")
                pick(page, "[data-field=currency]", "USD")
                pick(page, "[data-field=incoterm]", "FOB")
                field_input(page, "نرخِ ارزِ پرداخت (ریال به ازای هر واحد)").fill("1000000")
                row = page.locator("table.u-table tbody tr").first.locator("input")
                for i, v in enumerate(["PE granules", "3901", "20000", "kg", "1.2", "20000"]):
                    row.nth(i).fill(v)
                field_input(page, "کرایهٔ حملِ اصلی").fill("1500")
                field_input(page, "بیمهٔ باربری").fill("100")
                field_input(page, "حقوقِ گمرکیِ پیش‌فرض ٪").fill("5")
                field_input(page, "سودِ بازرگانیِ پیش‌فرض ٪").fill("10")
                field_input(page, "ارزش‌افزوده ٪").fill("10")
                page.get_by_role("button", name=re.compile("افزودنِ هزینه")).click()
                loc = page.locator("table.u-table").last.locator("tbody tr").first.locator("input")
                loc.nth(0).fill("ترخیص و بندر")
                loc.nth(1).fill("500000000")
                page.get_by_test_id("calc-run").click()
                res = page.get_by_test_id("calc-result")
                expect(res).to_be_visible(timeout=15000)
                for needle in ("۲۹٬۹۴۰٬۰۰۰٬۰۰۰", "۳۲٬۸۸۴٬۰۰۰٬۰۰۰", "۱٬۴۹۷٬۰۰۰", "۲۵٬۶۰۰٬۰۰۰٬۰۰۰"):
                    expect(res).to_contain_text(needle)
            _calc_landed()

            @step("ماشین‌حسابِ صادرات با عددِ دست‌حساب: EXW ۸٬۴۰۰ ⇒ FOB ۸٬۴۹۰ ⇒ CFR ۹٬۶۹۰ ⇒ CIF ۹٬۷۲۲٫۰۸")
            def _calc_export():
                goto(page, base, f"/stores/{store}/trade/calculators?tab=export")
                field_input(page, "نرخِ ارز (ریال به ازای هر واحد)").fill("1000000")
                field_input(page, "تعدادِ کل").fill("100000")
                field_input(page, "هزینهٔ تمام‌شدهٔ هر واحد (ریال)").fill("70000")
                field_input(page, "حاشیهٔ سود ٪").fill("20")
                field_input(page, "حملِ داخلی تا مرز/بندر").fill("30000000")
                field_input(page, "ترخیصِ صادراتی").fill("20000000")
                field_input(page, "هزینهٔ بندر/ترمینالِ مبدأ").fill("40000000")
                field_input(page, "کرایهٔ حملِ اصلی").fill("1200")
                field_input(page, "نرخِ بیمه ٪").fill("0.3")
                page.get_by_test_id("calc-run").click()
                t = page.get_by_test_id("terms-table")
                expect(t).to_be_visible(timeout=15000)
                for needle in ("۸٬۴۰۰", "۸٬۴۹۰", "۹٬۶۹۰", "۹٬۷۲۲٫۰۸"):
                    expect(t).to_contain_text(needle)
            _calc_export()

            @step("کانتینر و تبدیلِ اینکوترمز و تاریخ‌های L/C پاسخ می‌دهند")
            def _calc_small():
                goto(page, base, f"/stores/{store}/trade/calculators?tab=container")
                field_input(page, "حجمِ کلِ بار (مترمکعب)").fill("60")
                field_input(page, "وزنِ کلِ بار (کیلوگرم)").fill("18000")
                page.get_by_test_id("calc-run").click()
                expect(page.get_by_test_id("calc-result")).to_contain_text("20DC", timeout=12000)
                goto(page, base, f"/stores/{store}/trade/calculators?tab=incoterm")
                field_input(page, "قیمتِ کل در شرطِ مبدأ").fill("1000")
                page.get_by_test_id("calc-run").click()
                expect(page.get_by_test_id("calc-result")).to_be_visible(timeout=12000)
                goto(page, base, f"/stores/{store}/trade/calculators?tab=lc")
                page.get_by_test_id("calc-run").click()
                expect(page.get_by_test_id("calc-result")).to_be_visible(timeout=12000)
            _calc_small()

            @step("ارز: ثبتِ نرخِ دلار با منبع")
            def _rate():
                goto(page, base, f"/stores/{store}/trade/currency")
                page.get_by_test_id("new-rate").click()
                dlg = page.get_by_role("dialog")
                pick(dlg, "select[data-field=currency]", "USD")
                field_input(dlg, "ریال به ازای هر واحدِ ارز").fill("1000000")
                dlg.locator("[data-field=source]").fill("E2E")
                page.get_by_test_id("record-save").click()
                expect(page.get_by_test_id("rates-table")).to_contain_text("USD", timeout=12000)
                for r in api.get(f"{T}/rates/").json()["results"]:
                    if r.get("source") == "E2E":
                        created["rates"].append(r["id"])
            _rate()

            @step("پرداخت: ساختِ پرداختِ عقب‌افتاده، «عقب‌افتاده» دیده می‌شود و «انجام شد» می‌خورد")
            def _payments():
                goto(page, base, f"/stores/{store}/trade/payments")
                page.get_by_test_id("new-payment").click()
                dlg = page.get_by_role("dialog")
                pick(dlg, "select[data-field=deal]", "E2E — صادرات")
                field_input(dlg, "مبلغ").fill("500")
                pick(dlg, "select[data-field=currency]", "USD")
                field_input(dlg, "سررسید").fill("2020-01-15")
                page.get_by_test_id("record-save").click()
                expect(page.get_by_test_id("payments-table")).to_contain_text("عقب‌افتاده", timeout=12000)
                page.get_by_test_id("mark-paid").first.click()
                page.get_by_test_id("record-save").click()
                expect(page.get_by_test_id("payments-table")).to_contain_text("انجام شد", timeout=12000)
            _payments()

            @step("تعهدِ ارزی: ساخت و تسویهٔ بخشی (مانده درست حساب می‌شود)")
            def _commit():
                goto(page, base, f"/stores/{store}/trade/currency?tab=commitments")
                page.get_by_test_id("new-commitment").click()
                dlg = page.get_by_role("dialog")
                pick(dlg, "select[data-field=deal]", "E2E — صادرات")
                field_input(dlg, "مبلغِ تعهد").fill("1200")
                pick(dlg, "select[data-field=currency]", "USD")
                page.get_by_test_id("record-save").click()
                expect(page.locator("[data-commitment]").first).to_be_visible(timeout=12000)
                page.get_by_test_id("settle").first.click()
                dlg = page.get_by_role("dialog")
                pick(dlg, "select[data-field=method]", "بانک")
                field_input(dlg, "مبلغ").fill("200")
                page.get_by_test_id("record-save").click()
                expect(page.locator("[data-commitment]").first).to_contain_text("۱٬۰۰۰", timeout=12000)
            _commit()

            @step("استعلام: سه پیشنهاد، مقایسهٔ هم‌پایه (رتبه و درصد) و «برگزین»")
            def _rfq():
                goto(page, base, f"/stores/{store}/trade/rfqs")
                page.get_by_test_id("new-rfq").click()
                dlg = page.get_by_role("dialog")
                field_input(dlg, "عنوان").fill("E2E گرانول")
                page.get_by_test_id("record-save").click()
                page.wait_for_url(re.compile(r".*/rfqs/\d+"), timeout=15000)
                created["rfqs"].append(int(re.search(r"/rfqs/(\d+)", page.url).group(1)))
                for name, price in (("E2E الف", "23500"), ("E2E ب", "24000"), ("E2E ج", "24600")):
                    page.get_by_test_id("new-offer").click()
                    d = page.get_by_role("dialog")
                    field_input(d, "یا نامِ آزاد").fill(name)
                    field_input(d, "قیمتِ کلِ پیشنهاد").fill(price)
                    pick(d, "select[data-field=currency]", "USD")
                    page.get_by_test_id("record-save").click()
                    expect(page.get_by_test_id("compare-table")).to_contain_text(name, timeout=12000)
                tbl = page.get_by_test_id("compare-table")
                expect(tbl).to_contain_text("ارزان‌ترین")
                expect(tbl).to_contain_text("۲٫۱۳٪")  # ۲۴٬۰۰۰ نسبت به ۲۳٬۵۰۰
                expect(tbl).to_contain_text("۴٫۶۸٪")  # ۲۴٬۶۰۰ نسبت به ۲۳٬۵۰۰
                page.get_by_test_id("select-offer").first.click()
                expect(page.get_by_test_id("compare-table")).to_contain_text("برگزیده", timeout=12000)
            _rfq()

            @step("گزارش‌ها باز می‌شوند، اکسل دانلود می‌شود و برآورد در برابر واقعی کار می‌کند")
            def _reports():
                goto(page, base, f"/stores/{store}/trade/reports?tab=excel")
                with page.expect_download(timeout=30000) as dl:
                    page.locator("[data-excel=deals]").click()
                with open(dl.value.path(), "rb") as f:
                    assert f.read(4) == b"PK\x03\x04"
                goto(page, base, f"/stores/{store}/trade/reports?tab=variance")
                pick(page, "[data-testid=variance-deal]", "نمونهٔ آموزشی — صادرات")
                expect(page.get_by_test_id("variance-table")).to_contain_text("۱۰۴٬۰۰۰٬۰۰۰", timeout=12000)
                goto(page, base, f"/stores/{store}/trade/reports")
                expect(page.get_by_text("پرونده‌های بازِ صادرات")).to_be_visible()
            _reports()

            @step("همهٔ صفحه‌ها در موبایل (۳۹۰px) بی‌سرریزِ افقی باز می‌شوند")
            def _pages():
                mob = browser.new_context(viewport={"width": 390, "height": 844}, locale="fa-IR")
                mob.add_init_script(api.init_script(store))
                mp = mob.new_page()
                try:
                    for path in ("", "/deals", f"/deals/{ex_id}", f"/deals/{ex_id}?tab=docs", "/parties", "/fairs", "/rfqs", "/market", "/products", "/calculators", "/calculators?tab=landed", "/shipments", "/payments", "/currency", "/reports", "/learn"):
                        goto(mp, base, f"/stores/{store}/trade{path}")
                        mp.wait_for_timeout(700)
                        over = mp.evaluate("document.documentElement.scrollWidth - window.innerWidth")
                        assert over <= 2, f"سرریزِ افقی ({over}px) در {path or '/'}"
                finally:
                    mob.close()
            _pages()

            @step("حالتِ روشن و تیره: صفحه در هر دو بالا می‌آید")
            def _theme():
                for theme in ("light", "dark"):
                    page.evaluate(f"localStorage.setItem('upmarket-theme','{theme}')")
                    goto(page, base, f"/stores/{store}/trade")
                    assert page.evaluate("document.documentElement.getAttribute('data-theme')") == theme
                    expect(page.get_by_test_id("trade-root")).to_be_visible()
            _theme()

            if args.viewer:
                @step("بیننده: می‌بیند ولی دکمهٔ ساخت/ویرایش ندارد")
                def _viewer():
                    va = api_from(pw, base, args.viewer)
                    vctx = browser.new_context(viewport={"width": 1366, "height": 900}, locale="fa-IR")
                    vctx.add_init_script(va.init_script(store))
                    vp = vctx.new_page()
                    try:
                        goto(vp, base, f"/stores/{store}/trade/deals")
                        expect(vp.get_by_test_id("deals-table")).to_be_visible(timeout=15000)
                        assert vp.get_by_test_id("new-deal").count() == 0
                        assert "فقط‌دیدن" in vp.get_by_test_id("trade-root").inner_text()
                    finally:
                        vctx.close()
                _viewer()

            if args.support:
                @step("پشتیبان: پیامِ «این بخش برای نقشِ شما باز نیست» و بدونِ گروهِ منو")
                def _support():
                    sa = api_from(pw, base, args.support)
                    sctx = browser.new_context(viewport={"width": 1366, "height": 900}, locale="fa-IR")
                    sctx.add_init_script(sa.init_script(store))
                    sp = sctx.new_page()
                    try:
                        sp.goto(f"{base}/panel/stores/{store}/trade", wait_until="domcontentloaded")
                        expect(sp.get_by_text("این بخش برای نقشِ شما باز نیست")).to_be_visible(timeout=15000)
                        assert sp.locator("aside").get_by_text("نمای کلیِ تجارت").count() == 0
                    finally:
                        sctx.close()
                _support()

            @step("خطای جاوااسکریپت/کنسولِ برنامه در کلِ اجرا نبود")
            def _console():
                real = [e for e in errors if "Failed to load resource" not in e and "net::ERR" not in e]
                assert not real, real[:3]
            _console()
        finally:
            browser.close()
            if not args.keep:
                for kind, path in (("commitments", "commitments"), ("payments", "payments"), ("rfqs", "rfqs"), ("rates", "rates"), ("deals", "deals")):
                    for i in created[kind]:
                        api.delete(f"{T}/{path}/{i}/")
                for kind in ("payments", "commitments"):  # این دو در تعریفِ بالا شناسه نداشتند؛ از روی پرونده‌های E2E که پاک شدند حذفِ آبشاری می‌شوند
                    pass
                for p in api.get(f"{T}/parties/", params={"q": "E2E", "limit": 100}).json().get("results", []):
                    api.delete(f"{T}/parties/{p['id']}/")
            api.ctx.dispose()

    bad = [r for r in results if not r[1]]
    print(f"\n{len(results) - len(bad)}/{len(results)} گام OK")
    for name, ok, err in bad:
        print("FAIL:", name, "—", err)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
