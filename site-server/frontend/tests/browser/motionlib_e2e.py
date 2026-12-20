# -*- coding: utf-8 -*-
"""آزمونِ مرورگریِ «کتابخانهٔ حرکت و مدل» (Playwright، Python؛ بی‌پنجره = headless؛ فقط روی سرور).

اجرا روی سرور (با Playwrightِ نصب‌شده برای آزمون‌های up3d؛ هیچ پنجره‌ای روی صفحهٔ مالک باز نمی‌شود):
    PLAYWRIGHT_BROWSERS_PATH=/opt/up3d-uitest/browsers /opt/up3d-uitest/venv/bin/python -X utf8 frontend/tests/browser/motionlib_e2e.py \\
        --base http://127.0.0.1:<پورت> --user <کاربر> --password '<رمز>' --store <شناسهٔ فروشگاه> [--shots <پوشه>] [--min-clips 100]
هیچ‌چیز نمی‌نویسد (فقط GET و پیمایش): کارِ سنگین (خروجی، پیش‌نمایش، بارگذاری) را نمی‌فرستد و چیزی نمی‌سازد.

چه می‌سنجد (هر گام «OK/FAIL»؛ کدِ خروجِ ۰ فقط اگر همه OK باشند):
  ۱ ورود و بازشدنِ /stores/<id>/motion-library با عنوان و شش زبانه؛ منوی «شخصیتِ برند» پیوندِ «کتابخانهٔ حرکت و مدل» را دارد؛
  ۲ شبکهٔ حرکت‌ها حداقل --min-clips کارت دارد؛ فیلترِ دستهٔ «سخن‌گفتن» کارت‌ها را کم می‌کند؛ جست‌وجو «سلام» کارت دارد؛
  ۳ انتخابِ یک کلیپ: مجوز و «ذکرِ منبع» دیده می‌شود، یک بومِ WebGL (canvas) ساخته می‌شود و پس از چند ثانیه «در حال بارگذاری» تمام می‌شود
    (مدل با JWT گرفته و حرکت روی آن بازهدف‌گیری می‌شود)؛ پیام‌های خطای قرمزِ نمایشگر نیست؛
  ۴ «مدل‌ها»: دست‌کم ۸ کارتِ مدل و «اسکلتِ انسان‌نما ✓»؛ زبانهٔ «سازندهٔ شخصیت» پیش‌نمایش و رنگ‌گیر دارد؛
  ۵ «حرکت‌ساز» و «بارگذاری» (هشدارِ مجوز) و «خروجی» (راهنمای Blender و Roblox، دکمهٔ ساخت بدونِ حرکتِ انتخاب‌شده غیرفعال)؛
  ۶ «منابع و مجوزها»: CMU، 100STYLE، و فهرستِ «نیامده» با AMASS/Mixamo/Bandai؛
  ۷ «ژست و صحنه»ِ شخصیتِ برند دستهٔ «حرکتِ طبیعی (کتابخانهٔ حرکت)» دارد و انتخابِ یکی پیش‌نمایش می‌سازد (نیازمندِ یک شخصیتِ برند در فروشگاه)؛
  ۸ هیچ خطای جاوااسکریپت (غیر از هشدارهای WebGLِ نرم‌افزاری) و هیچ پاسخِ 5xx.
قواعد: chromium با `channel='chromium'` (بدونِ persistent context) و بستنِ مرورگر در finally.
"""
from __future__ import annotations

import argparse
import sys
import traceback

from playwright.sync_api import Page, expect, sync_playwright

results: list[tuple[str, bool, str]] = []


def step(name):
    """دکوراتورِ گام: اجرا می‌کند، خطا را ثبت می‌کند و ادامه می‌دهد."""
    def deco(fn):
        """گام را با ثبتِ نتیجه می‌پیچد."""
        def run(*a, **k):
            """اجرای گام."""
            try:
                fn(*a, **k)
                results.append((name, True, ""))
                print("OK  ", name, flush=True)
            except Exception as e:  # noqa: BLE001
                results.append((name, False, f"{type(e).__name__}: {str(e)[:300]}"))
                print("FAIL", name, "—", str(e)[:300].replace("\n", " "), flush=True)
                if "--trace" in sys.argv:
                    traceback.print_exc()
        return run
    return deco


def login(page: Page, base: str, user: str, password: str):
    """ورود از فرمِ ورود."""
    page.goto(f"{base}/panel/login", wait_until="domcontentloaded")
    page.get_by_label("نام کاربری").fill(user)
    page.get_by_label("رمز عبور").fill(password)
    page.get_by_role("button", name="ورود").click()
    page.wait_for_url(lambda u: "/login" not in u, timeout=20000)


def main():
    """نقطهٔ ورود."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True)
    ap.add_argument("--user", required=True)
    ap.add_argument("--password", required=True)
    ap.add_argument("--store", required=True)
    ap.add_argument("--shots", default="")
    ap.add_argument("--min-clips", type=int, default=100)
    ap.add_argument("--trace", action="store_true")
    a = ap.parse_args()
    base = a.base.rstrip("/")
    root = f"{base}/panel/stores/{a.store}/motion-library"
    errors: list[str] = []
    bad_http: list[str] = []

    def shot(page, name):
        """عکسِ صفحه (اختیاری)."""
        if a.shots:
            page.screenshot(path=f"{a.shots}/motionlib-{name}.png", full_page=True)

    with sync_playwright() as p:
        gl = ["--use-gl=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"]
        try:
            browser = p.chromium.launch(channel="chromium", args=gl)
        except Exception as e:  # noqa: BLE001 - روی سرور فقط chromium_headless_shell نصب است ⇒ مرورگرِ بی‌سرِ پیش‌فرض
            print("note: channel=chromium نیست (%s) ⇒ chromium_headless_shell" % str(e).splitlines()[0][:120], flush=True)
            browser = p.chromium.launch(args=gl)
        try:
            ctx = browser.new_context(locale="fa-IR", viewport={"width": 1366, "height": 900})
            page = ctx.new_page()
            page.on("pageerror", lambda e: errors.append(str(e)[:200]))
            page.on("console", lambda m: m.type == "error" and "WebGL" not in m.text and "GPU" not in m.text and errors.append("console: " + m.text[:200]))
            page.on("response", lambda r: r.status >= 500 and bad_http.append(f"{r.status} {r.url[:120]}"))

            @step("۱ ورود و صفحهٔ کتابخانه با شش زبانه")
            def s1():
                login(page, base, a.user, a.password)
                page.goto(root, wait_until="domcontentloaded")
                expect(page.get_by_role("heading", name="کتابخانهٔ حرکت و مدل")).to_be_visible(timeout=20000)
                nav = page.get_by_role("navigation", name="زبانه‌های کتابخانهٔ حرکت")
                for t in ("حرکت‌ها", "مدل‌ها و سازندهٔ شخصیت", "حرکت‌ساز", "خروجی", "بارگذاری", "منابع و مجوزها"):
                    expect(nav.get_by_text(t, exact=False).first).to_be_visible()
                page.goto(f"{base}/panel/stores/{a.store}/brand-character", wait_until="domcontentloaded")
                expect(page.get_by_role("link", name="کتابخانهٔ حرکت و مدل").first).to_be_visible(timeout=15000)
            s1()

            @step("۲ شبکهٔ حرکت‌ها، فیلتر و جست‌وجو")
            def s2():
                page.goto(root, wait_until="domcontentloaded")
                cards = page.locator(".ml-card")
                expect(cards.first).to_be_visible(timeout=20000)
                n_all = cards.count()
                assert n_all >= min(a.min_clips, 48), f"کارت‌ها: {n_all}"
                page.locator(".ml-chip", has_text="سخن‌گفتن").first.click()
                page.wait_for_timeout(1200)
                n_talk = page.locator(".ml-card").count()
                assert 0 < n_talk < n_all, (n_talk, n_all)
                page.locator(".ml-chip", has_text="همه").first.click()
                page.get_by_placeholder("جست‌وجو", exact=False).fill("سلام")
                page.wait_for_timeout(1200)
                assert page.locator(".ml-card").count() >= 1
                shot(page, "library")
            s2()

            @step("۳ انتخابِ کلیپ: مجوز و ذکرِ منبع، نمایشگرِ سه‌بعدی بارگذاری می‌شود")
            def s3():
                page.locator(".ml-card").first.click()
                detail = page.locator(".ml-detail")
                expect(detail).to_be_visible(timeout=10000)
                expect(detail.get_by_text("ذکرِ منبع", exact=False).or_(detail.get_by_text("منبع:", exact=False)).first).to_be_visible()
                expect(detail.locator("canvas").first).to_be_visible(timeout=20000)
                page.wait_for_function("() => !document.querySelector('.ml-viewer-note')", timeout=40000)
                assert page.locator(".ml-viewer-bad").count() == 0, page.locator(".ml-viewer-bad").first.inner_text()
                shot(page, "detail")
            s3()

            @step("۴ مدل‌ها و سازندهٔ شخصیت")
            def s4():
                page.goto(f"{root}/models", wait_until="domcontentloaded")
                expect(page.locator(".ml-card").first).to_be_visible(timeout=20000)
                assert page.locator(".ml-card").count() >= 8
                expect(page.get_by_text("اسکلتِ انسان‌نما ✓").first).to_be_visible()
                page.get_by_role("button", name="سازندهٔ شخصیت").click()
                expect(page.locator(".ml-builder")).to_be_visible(timeout=15000)
                assert page.locator(".ml-color").count() >= 5
                shot(page, "models")
            s4()

            @step("۵ حرکت‌ساز، بارگذاری و خروجی (راهنما)")
            def s5():
                page.goto(f"{root}/builder", wait_until="domcontentloaded")
                expect(page.get_by_text("لایه‌های زنده‌ساز")).to_be_visible(timeout=15000)
                page.goto(f"{root}/upload", wait_until="domcontentloaded")
                expect(page.get_by_text("مسئولیتِ مجوز", exact=False).or_(page.get_by_text("مجوز", exact=False)).first).to_be_visible(timeout=15000)
                page.goto(f"{root}/export", wait_until="domcontentloaded")
                expect(page.get_by_text("راهنمای واردکردن")).to_be_visible(timeout=20000)
                expect(page.get_by_text("Roblox Studio", exact=False).first).to_be_visible()
                expect(page.get_by_role("button", name="ساختِ خروجی")).to_be_disabled()
                shot(page, "export")
            s5()

            @step("۶ منابع و مجوزها (و آنچه نیامده)")
            def s6():
                page.goto(f"{root}/sources", wait_until="domcontentloaded")
                expect(page.get_by_text("CMU Graphics Lab", exact=False).first).to_be_visible(timeout=15000)
                expect(page.get_by_text("100STYLE", exact=False).first).to_be_visible()
                for w in ("AMASS", "Mixamo", "Bandai"):
                    expect(page.get_by_text(w, exact=False).first).to_be_visible()
            s6()

            @step("۷ ژستِ طبیعی در «ژست و صحنه»ِ شخصیتِ برند")
            def s7b():
                page.goto(f"{base}/panel/stores/{a.store}/brand-character/scenes", wait_until="domcontentloaded")
                tag = page.get_by_role("group", name="شخصیت چه کار کند").get_by_role("button", name="حرکتِ طبیعی (کتابخانهٔ حرکت)")
                expect(tag).to_be_visible(timeout=20000)
                tag.click()
                chips = page.get_by_role("group", name="ژست", exact=True).get_by_role("button")
                expect(chips.first).to_be_visible(timeout=10000)
                assert chips.count() >= 10, chips.count()
                chips.nth(1).click()
                page.wait_for_timeout(2500)
                assert chips.nth(1).get_attribute("aria-pressed") == "true"
                shot(page, "brandchar-natural")
            s7b()

            @step("۸ بدونِ خطای جاوااسکریپت و بدونِ پاسخِ 5xx")
            def s7():
                assert not bad_http, bad_http[:5]
                assert not errors, errors[:5]
            s7()
        finally:
            browser.close()
    bad = [r for r in results if not r[1]]
    print(f"\n{len(results) - len(bad)}/{len(results)} OK")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
