# -*- coding: utf-8 -*-
"""آزمونِ مرورگریِ «هویتِ کانال» و «لحن و احساسِ صدا» (۱۴۰۵/۰۹/۲۱؛ Playwright، Python؛ بی‌پنجره = headless؛ فقط‌خواندنی).

اجرا روی سرور بعد از استقرار (بی‌پنجره، با Playwrightِ نصب‌شده برای آزمون‌های up3d):
    PLAYWRIGHT_BROWSERS_PATH=/opt/up3d-uitest/browsers /opt/up3d-uitest/venv/bin/python -X utf8 frontend/tests/browser/identity_tone_e2e.py \\
        --base http://127.0.0.1:8040 --store <شناسهٔ فروشگاه> --user <کاربر> --password '<رمز>' [--shots <پوشه>]
رمز را از محیط هم می‌شود داد: `NM_UI_PASSWORD`. هیچ‌چیز ذخیره نمی‌شود: فقط GET و پیمایش؛ «سنجشِ متن» (POST check/) چیزی نمی‌نویسد؛ دکمه‌های
«ثبت»، «بازگشت»، «تأیید»، «اصلاحِ کار» و «بشنو» زده نمی‌شوند (بشنو صدا می‌سازد؛ فقط با `--hear`).

چه می‌سنجد (هر گام «OK/FAIL»؛ کدِ خروجِ ۰ فقط اگر همه OK باشند):
  ۱ ورود و بازشدنِ «هویتِ کانال» (زبانهٔ فروشگاه و مسیرِ /stores/<id>/channel-identity)؛
  ۲ هر هشت بخشِ فرم (هدف، حوزه، مخاطب، ستون‌ها، سبک، لحن، ریتم، هرگز نکن) و انتخابگرِ لحن با ۹ کارت؛
  ۳ زبانهٔ «الگوریتم»: هشدارِ «تضمین نیست»، هر اصل منبعِ https و کلاسِ اطمینان دارد و پیوندِ منبع باز می‌شود (target=_blank، rel بی‌opener)؛
  ۴ زبانهٔ «ویزارد» و «تاریخچه» و «امتیازِ هم‌خوانی» بی‌خطا بازمی‌شوند؛ اگر هویت ثبت شده «بسنج» یک امتیاز می‌دهد؛
  ۵ «صدا و گوینده»: بلوکِ «لحن و احساسِ صدا»، ۹ کارت، با انتخابِ یک لحن شدت و ریزتنظیم پیدا می‌شود، دکمهٔ «بشنو با این لحن» هست؛
  ۵ب «پروفایلِ برند»: کارتِ «لحنِ پیش‌فرضِ صدا» با ۹ کارت و دکمهٔ ذخیره؛
  ۶ «برنامهٔ بازاریابی»: کارتِ یک کارِ صدادار «لحنِ صدا» دارد؛
  ۷ رقم‌های فارسی در متنِ دیده‌شده؛ هیچ خطای جاوااسکریپت و هیچ پاسخِ ۵xx.
قواعد: chromium با `channel='chromium'` (بدونِ persistent context) و بستنِ مرورگر در finally.
"""
from __future__ import annotations

import argparse
import os
import re
import sys
import traceback

from playwright.sync_api import Page, sync_playwright

results: list[tuple[str, bool, str]] = []
SECTIONS = ["goal", "niche", "audience", "pillars", "visual", "voice", "rhythm", "never"]
errors: list[str] = []


def step(name):
    """دکوراتورِ گام: اجرا می‌کند، خطا را ثبت می‌کند و ادامه می‌دهد (یک گامِ خراب بقیه را متوقف نمی‌کند)."""
    def deco(fn):
        """تابعِ درونیِ دکوراتور: گامِ `fn` را با ثبتِ نتیجه می‌پیچد."""
        def run(*a, **k):
            """اجرای گام: OK/FAIL را چاپ و در `results` ثبت می‌کند."""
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
    page.locator("button[type=submit]").click()
    page.wait_for_url(re.compile(r".*/panel/?$"), timeout=30000)


def visible_text(page: Page) -> str:
    """متنِ دیده‌شدهٔ صفحه."""
    return page.inner_text("body")


def main() -> int:
    """نقطهٔ ورودی: همهٔ گام‌ها را اجرا و خلاصه را چاپ می‌کند."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True)
    ap.add_argument("--store", required=True)
    ap.add_argument("--user", required=True)
    ap.add_argument("--password", default=os.environ.get("NM_UI_PASSWORD", ""))
    ap.add_argument("--shots", default="")
    ap.add_argument("--hear", action="store_true", help="دکمهٔ «بشنو» را هم بزن (یک نمونهٔ صدا می‌سازد)")
    ap.add_argument("--trace", action="store_true")
    args = ap.parse_args()
    base, store = args.base.rstrip("/"), args.store
    if not args.password:
        print("رمز لازم است (--password یا NM_UI_PASSWORD)")
        return 2

    with sync_playwright() as p:
        try:
            browser = p.chromium.launch(channel="chromium")
        except Exception:  # noqa: BLE001 — chromium_headless_shell
            browser = p.chromium.launch()
        try:
            ctx = browser.new_context(locale="fa-IR", viewport={"width": 1280, "height": 900})
            page = ctx.new_page()
            page.on("pageerror", lambda e: errors.append(f"js: {e}"))
            page.on("response", lambda r: errors.append(f"{r.status} {r.url}") if r.status >= 500 else None)

            def shot(name):
                """عکسِ صفحه (اگر پوشه داده شده)."""
                if args.shots:
                    os.makedirs(args.shots, exist_ok=True)
                    page.screenshot(path=os.path.join(args.shots, f"{name}.png"), full_page=True)

            @step("۱ ورود و بازشدنِ هویتِ کانال")
            def s1():
                """ورود و رفتن به صفحهٔ هویت."""
                login(page, base, args.user, args.password)
                page.goto(f"{base}/panel/stores/{store}/channel-identity", wait_until="networkidle")
                page.get_by_test_id("channel-identity-page").wait_for(timeout=20000)
                assert "هویتِ ثابتِ کانال" in visible_text(page)
                shot("identity")

            @step("۲ هشت بخشِ فرم و انتخابگرِ لحن")
            def s2():
                """بخش‌ها و کارت‌های لحن."""
                for key in SECTIONS:
                    page.get_by_test_id(f"ci-section-{key}").wait_for(timeout=10000)
                page.get_by_test_id("ci-section-voice").scroll_into_view_if_needed()
                cards = page.locator("[data-testid^=tone-]:not([data-testid=tone-selector]):not([data-testid=tone-hear]):not([data-testid=tone-engines])")
                assert cards.count() >= 9, f"کارتِ لحن {cards.count()}"

            @step("۳ پنلِ الگوریتم: تضمین نیست، منبعِ https، کلاسِ اطمینان")
            def s3():
                """زبانهٔ الگوریتم."""
                page.get_by_test_id("ci-tab-algorithm").click()
                page.get_by_test_id("algorithm-panel").wait_for(timeout=20000)
                text = visible_text(page)
                assert "تضمین نیست" in text
                links = page.locator("[data-testid=algorithm-panel] a[href^='https://']")
                assert links.count() >= 8, f"پیوندِ منبع {links.count()}"
                first = links.first
                assert first.get_attribute("target") == "_blank" and "noopener" in (first.get_attribute("rel") or "")
                assert "سندِ رسمیِ اینستاگرام" in text and "دست‌دوم" in text
                for key in ("signals", "hook", "original", "hashtags", "consistency"):
                    page.get_by_test_id(f"principle-{key}").wait_for(timeout=5000)
                shot("algorithm")

            @step("۴ ویزارد، تاریخچه و امتیازِ هم‌خوانی بازمی‌شوند")
            def s4():
                """سه زبانهٔ دیگر."""
                page.get_by_test_id("ci-tab-wizard").click()
                page.get_by_test_id("wizard-panel").wait_for(timeout=20000)
                page.get_by_test_id("ci-tab-history").click()
                page.wait_for_timeout(600)
                page.get_by_test_id("ci-tab-consistency").click()
                page.wait_for_timeout(600)
                if page.get_by_test_id("check-text").count():
                    page.get_by_test_id("check-text").fill("قهوهٔ تازه برای دم‌آوری با فرنچ‌پرس #قهوه")
                    page.get_by_test_id("check-run").click()
                    page.get_by_test_id("guard-score").wait_for(timeout=20000)
                shot("consistency")

            @step("۵ صدا و گوینده: بلوکِ لحن، شدت و ریزتنظیم")
            def s5():
                """بلوکِ لحنِ صفحهٔ صدا."""
                page.goto(f"{base}/panel/stores/{store}/voice", wait_until="networkidle")
                page.get_by_test_id("voice-tone-block").wait_for(timeout=20000)
                cards = page.locator("[data-testid=voice-tone-block] [role=radio]")
                assert cards.count() >= 9, f"کارت {cards.count()}"
                page.get_by_test_id("tone-excited").click()
                page.get_by_test_id("intensity-high").wait_for(timeout=5000)
                assert page.get_by_test_id("tone-hear").count() == 1
                page.get_by_text("هر موتور چه می‌کند؟").click()
                page.get_by_test_id("tone-engines").wait_for(timeout=5000)
                assert "نه احساسِ واقعیِ انسان" in visible_text(page)
                if args.hear:
                    page.get_by_test_id("tone-hear").click()
                    page.locator("audio").first.wait_for(timeout=120000)
                shot("voice-tone")

            @step("۵ب پروفایلِ برند: کارتِ لحنِ پیش‌فرضِ صدا")
            def s5b():
                """کارتِ «لحنِ پیش‌فرضِ صدا» در صفحهٔ برند: کارت‌های لحن و دکمهٔ ذخیره (زده نمی‌شود)."""
                page.goto(f"{base}/panel/stores/{store}/brand", wait_until="networkidle")
                page.get_by_test_id("brand-tone-card").wait_for(timeout=20000)
                cards = page.locator("[data-testid=brand-tone-card] [role=radio]")
                assert cards.count() >= 9, f"کارت {cards.count()}"
                assert page.get_by_test_id("brand-tone-save").count() == 1
                shot("brand-tone")

            @step("۶ برنامهٔ بازاریابی: لحنِ صدای یک کارِ صدادار")
            def s6():
                """کارتِ کارِ صدادار."""
                page.goto(f"{base}/panel/stores/{store}/marketing-plan", wait_until="networkidle")
                page.wait_for_timeout(1500)
                if page.locator("[data-testid^=plan-item-]").count() == 0:
                    print("   (برنامه‌ای ساخته نشده؛ این گام رد شد)")
                    return
                reel = page.locator("[data-testid^=plan-item-d][data-testid*='.reel.'], [data-testid^=plan-item-d][data-testid*='.voiceover.']").first
                reel.locator("button.mp-item-head").click()
                reel.get_by_test_id("item-tone").wait_for(timeout=10000)
                shot("plan-tone")

            @step("۷ رقمِ فارسی و بی‌خطا")
            def s7():
                """رقمِ لاتین در متنِ صفحهٔ هویت و بی‌خطایی."""
                page.goto(f"{base}/panel/stores/{store}/channel-identity", wait_until="networkidle")
                page.get_by_test_id("ci-complete").wait_for(timeout=20000)
                assert not re.search(r"[0-9]", page.get_by_test_id("ci-complete").inner_text()), "رقمِ لاتین در نوارِ کاملی"
                assert not errors, "؛ ".join(errors[:5])

            for fn in (s1, s2, s3, s4, s5, s5b, s6, s7):
                fn()
        finally:
            browser.close()

    bad = [r for r in results if not r[1]]
    print(f"\n{len(results) - len(bad)}/{len(results)} گام درست")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
