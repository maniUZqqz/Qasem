# -*- coding: utf-8 -*-
"""آزمونِ مرورگریِ «مدل سه‌بعدی از عکس محصول» در پنل (Playwright، Python؛ بی‌پنجره = headless؛ فقط روی سرور).

اجرا روی سرور، پس از استقرار (همان Playwrightِ آزمون‌های up3d؛ هیچ پنجره‌ای روی صفحهٔ مالک باز نمی‌شود):
    PLAYWRIGHT_BROWSERS_PATH=/opt/up3d-uitest/browsers /opt/up3d-uitest/venv/bin/python -X utf8 frontend/tests/browser/product3d_e2e.py \\
        --base http://127.0.0.1:<پورت> --user <کاربر> --password '<رمز>' --store <شناسهٔ فروشگاه> [--product <شناسهٔ محصول>] [--shots <پوشه>]
فقط می‌خواند (GET و پیمایش): هیچ مدلی نمی‌سازد، چیزی را عمومی نمی‌کند و کاری در صف نمی‌گذارد.

چه می‌سنجد (هر گام «OK/FAIL»؛ کدِ خروجِ ۰ فقط اگر همه OK باشند):
  ۱ ورود و بازشدنِ /stores/<id>/product3d: تیتر، نوارِ وضعیتِ سرورِ پردازش (آماده یا «کارها در صف می‌مانند»)، فرمِ «ساختِ مدلِ تازه» با انتخابِ محصول؛
  ۲ منوی «محتوا» پیوندِ «مدل سه‌بعدی از عکس» دارد؛ صفحهٔ محصول (اگر --product) دکمهٔ «مدل سه‌بعدی» دارد که فرم را با همان محصول باز می‌کند؛
  ۳ اگر مدلِ آماده‌ای هست: بازکردنش، کنترلِ کیفیت با حکمِ فارسی، جدولِ فایل‌ها و نمایشگرِ سه‌بعدی که بار می‌شود (model-viewer ⇒ loaded)؛
  ۴ هیچ خطای جاوااسکریپت (غیر از هشدارهای WebGLِ نرم‌افزاری) و هیچ پاسخِ 5xx.
قواعد: chromium با `channel='chromium'` (بدونِ persistent context) و بستنِ مرورگر در finally.
"""
from __future__ import annotations

import argparse
import sys

from playwright.sync_api import Page, expect, sync_playwright

results: list[tuple[str, bool, str]] = []


def step(name):
    """دکوراتورِ گام: اجرا می‌کند، نتیجه را ثبت می‌کند و ادامه می‌دهد. ورودی: نامِ فارسیِ گام. خروجی: دکوراتور."""
    def deco(fn):
        """گام را با ثبتِ نتیجه می‌پیچد."""
        def run(*a, **k):
            """اجرای گام؛ خطا ⇒ FAIL با پیامِ کوتاه."""
            try:
                fn(*a, **k)
                results.append((name, True, ""))
                print("OK  ", name, flush=True)
            except Exception as e:  # noqa: BLE001
                results.append((name, False, f"{type(e).__name__}: {str(e)[:300]}"))
                print("FAIL", name, "—", str(e)[:300].replace("\n", " "), flush=True)
        return run
    return deco


def login(page: Page, base: str, user: str, password: str):
    """ورود از فرمِ ورودِ پنل. ورودی: page، base، user، password."""
    page.goto(f"{base}/panel/login", wait_until="domcontentloaded")
    page.get_by_label("نام کاربری").fill(user)
    page.get_by_label("رمز عبور").fill(password)
    page.get_by_role("button", name="ورود").click()
    page.wait_for_url(lambda u: "/login" not in u, timeout=20000)


def launch_chromium(p):
    """Chromiumِ بی‌سر را باز می‌کند: اول channel="chromium" (قاعدهٔ پروژه)، اگر آن نسخه نصب نیست پوستهٔ بی‌سرِ Playwright
    (تنها مرورگرِ /opt/up3d-uitest روی سرور). WebGL با SwiftShader. ورودی: p (sync_playwright). خروجی: Browser."""
    args = ["--use-gl=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"]
    try:
        return p.chromium.launch(channel="chromium", args=args)
    except Exception:  # noqa: BLE001 - executable نیست ⇒ headless shell
        return p.chromium.launch(args=args)


def main():
    """نقطهٔ ورود: گام‌ها را اجرا و خلاصه را چاپ می‌کند. خروجی: کدِ خروج (۰ = همه OK)."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True)
    ap.add_argument("--user", required=True)
    ap.add_argument("--password", required=True)
    ap.add_argument("--store", required=True)
    ap.add_argument("--product", default="")
    ap.add_argument("--shots", default="")
    a = ap.parse_args()
    base = a.base.rstrip("/")
    root = f"{base}/panel/stores/{a.store}/product3d"
    errors: list[str] = []
    bad_http: list[str] = []

    def shot(page, name):
        """عکسِ صفحه (اختیاری؛ فقط روی سرور ذخیره می‌شود)."""
        if a.shots:
            page.screenshot(path=f"{a.shots}/product3d-{name}.png", full_page=True)

    with sync_playwright() as p:
        browser = launch_chromium(p)
        try:
            ctx = browser.new_context(locale="fa-IR", viewport={"width": 1366, "height": 900})
            page = ctx.new_page()
            page.on("pageerror", lambda e: errors.append(str(e)[:200]))
            page.on("console", lambda m: m.type == "error" and "WebGL" not in m.text and "GPU" not in m.text and errors.append("console: " + m.text[:200]))
            page.on("response", lambda r: r.status >= 500 and bad_http.append(f"{r.status} {r.url[:120]}"))

            @step("۱ ورود، صفحهٔ مدل سه‌بعدی، نوارِ سرورِ پردازش و فرمِ ساخت")
            def s1():
                """گامِ ۱: ورود، صفحه، نوارِ وضعیت، فرم و جهتِ RTL."""
                login(page, base, a.user, a.password)
                page.goto(root, wait_until="domcontentloaded")
                expect(page.get_by_test_id("product3d-page")).to_be_visible(timeout=20000)
                expect(page.get_by_text("مدل سه‌بعدی از عکس محصول").first).to_be_visible()
                expect(page.get_by_text("سرورِ پردازش").first).to_be_visible(timeout=20000)
                expect(page.get_by_text("ساختِ مدلِ تازه")).to_be_visible()
                expect(page.get_by_test_id("p3d-product")).to_be_visible()
                assert page.evaluate("document.documentElement.dir") == "rtl"
                shot(page, "page")
            s1()

            @step("۲ منوی محتوا و دکمهٔ «مدل سه‌بعدی» در صفحهٔ محصول")
            def s2():
                """گامِ ۲: پیوندِ منو و دکمهٔ «مدل سه‌بعدی» در صفحهٔ محصول."""
                expect(page.get_by_role("link", name="مدل سه‌بعدی از عکس").first).to_be_attached(timeout=15000)
                if a.product:
                    page.goto(f"{base}/panel/stores/{a.store}/products/{a.product}", wait_until="domcontentloaded")
                    link = page.get_by_test_id("product-3d-link")
                    expect(link).to_be_visible(timeout=20000)
                    link.click()
                    page.wait_for_url(lambda u: "/product3d" in u and f"product={a.product}" in u, timeout=20000)
                    expect(page.get_by_test_id("p3d-product")).to_have_value(str(a.product), timeout=20000)
            s2()

            @step("۳ مدلِ آماده: کنترلِ کیفیت، فایل‌ها و نمایشگرِ سه‌بعدی")
            def s3():
                """گامِ ۳: بازکردنِ یک مدلِ آماده و بارشدنِ نمایشگر."""
                page.goto(root, wait_until="domcontentloaded")
                expect(page.get_by_test_id("product3d-page")).to_be_visible(timeout=20000)
                page.wait_for_timeout(2500)
                ready = page.locator("[data-testid=p3d-card][data-state=READY]")
                if ready.count() == 0:
                    print("     (مدلِ آماده‌ای در این فروشگاه نیست؛ گامِ نمایشگر رد شد)", flush=True)
                    return
                ready.first.locator("xpath=..").get_by_role("button", name="باز کردن").click()
                detail = page.get_by_test_id("p3d-detail")
                expect(detail).to_be_visible(timeout=20000)
                expect(detail.get_by_text("کنترلِ کیفیت").first).to_be_visible()
                expect(page.get_by_test_id("p3d-files-table")).to_be_visible()
                expect(page.get_by_test_id("model-viewer-box")).to_be_visible()
                page.wait_for_function("() => { const m = document.querySelector('model-viewer'); return !!m && m.loaded === true; }", timeout=60000)
                shot(page, "detail")
            s3()

            @step("۴ بی‌خطای جاوااسکریپت و بی‌پاسخِ 5xx")
            def s4():
                """گامِ ۴: نبودِ خطای جاوااسکریپت و پاسخِ 5xx."""
                assert not errors, errors[:5]
                assert not bad_http, bad_http[:5]
            s4()
        finally:
            browser.close()
    bad = [r for r in results if not r[1]]
    print("نتیجه: %d از %d گام درست" % (len(results) - len(bad), len(results)), flush=True)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
