# -*- coding: utf-8 -*-
"""آزمونِ مرورگریِ «برنامهٔ زمانیِ پردازش» و پاک‌سازیِ منو (Playwright، Python؛ بی‌پنجره = headless).

اجرا (از رایانه‌ای که Playwright دارد؛ برای stage با تونلِ ssh به سرورِ آزمایشی):
    python -X utf8 frontend/tests/browser/schedule_e2e.py --base http://127.0.0.1:18102 --user <کارمند> --password '<رمز>' [--shots <پوشه>]
  روی سرورِ زنده (پس از استقرار): همان فرمان با نشانیِ سایت و یک کاربرِ کارمند؛ فقط خواندنی نیست (چند قاعده می‌سازد و در پایان پاک می‌کند).

چه می‌کند: ورود؛ نشانیِ قدیمیِ /tools/compute/tonight ⇒ /tools/compute/schedule؛ نوارِ شش‌زبانه؛ پنج کارتِ دسته؛ دانلود «فقط دستی» (و نبودنِ آن
برای دسته‌های دیگر)؛ ساختنِ قاعدهٔ «هر شب» با پیش‌نمایشِ زنده و ذخیره؛ «تاریخ و ساعتِ مشخص» و «امشب»؛ ماندگاری پس از بارگذاریِ دوباره؛ بازنویسیِ
یک فروشگاه و «برگرداندن به پیش‌فرض»؛ بخشِ پیشرفتِ روشن‌شدنِ سرور؛ کارتِ قدیمیِ «زمان‌بندیِ دانلود» با سه حالت؛ نبودنِ «امشب» در منو؛ نبودنِ سرریزِ
افقی در موبایل. در پایان همهٔ قاعده‌های ساخته‌شده را با API پاک می‌کند (قاعدهٔ «دانلود» را نمی‌سازد و دست نمی‌زند).

قواعد: chromium با `channel='chromium'` (بدونِ persistent context) و بستنِ مرورگر در finally. خروجی: «OK/FAIL» برای هر گام؛ کدِ خروجِ ۰ فقط اگر همه OK باشد.
"""
from __future__ import annotations

import argparse
import re
import sys
import time
import traceback
from datetime import datetime, timedelta, timezone

from playwright.sync_api import Page, expect, sync_playwright

results: list[tuple[str, bool, str]] = []
CATS = ["download", "render", "ai_text", "voice", "video"]


def step(name):
    """دکوراتورِ گام: اجرا می‌کند، خطا را ثبت می‌کند و ادامه می‌دهد (یک گامِ خراب بقیه را متوقف نمی‌کند)."""
    def deco(fn):
        """تابعِ گام را در پوششِ «اجرا و ثبتِ نتیجه» می‌پیچد؛ ورودی: fn (گامِ بی‌آرگومان)؛ خروجی: تابعِ اجرا (run)."""
        def run(*a, **k):
            """گام را اجرا می‌کند؛ موفق ⇒ OK در results، خطا ⇒ FAIL با متنِ خطا (و traceback با --trace)؛ هرگز استثنا بیرون نمی‌دهد."""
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


def tehran_now() -> datetime:
    """الانِ تهران (UTC+3:30 ثابت) به‌صورتِ datetime ساده."""
    return (datetime.now(timezone.utc) + timedelta(hours=3, minutes=30)).replace(tzinfo=None)


def card(page: Page, key: str):
    """locator ِ کارتِ یک دسته."""
    return page.locator(f'[data-testid="rule-card-{key}"]')


def login(page: Page, base: str, user: str, password: str):
    """ورود از فرمِ ورود."""
    page.goto(f"{base}/panel/login", wait_until="domcontentloaded")
    page.get_by_label("نام کاربری").fill(user)
    page.get_by_label("رمز عبور").fill(password)
    page.locator("button[type=submit]").click()
    page.wait_for_url(re.compile(r".*/panel/?$"), timeout=30000)


def api(page: Page, method: str, path: str, body=None):
    """فراخوانیِ API با توکنِ ذخیره‌شدهٔ مرورگر (از داخلِ صفحه)."""
    return page.evaluate(
        """async ([method, path, body]) => {
            const r = await fetch('/api/v1' + path, {method, headers: {'Content-Type': 'application/json', 'Authorization': 'Bearer ' + localStorage.getItem('access')},
                body: body ? JSON.stringify(body) : undefined});
            let j = null; try { j = await r.json(); } catch (e) {}
            return {status: r.status, json: j};
        }""", [method, path, body])


def open_schedule(page: Page, base: str):
    """صفحهٔ برنامهٔ زمانی را باز می‌کند و منتظرِ کارت‌ها می‌ماند."""
    page.goto(f"{base}/panel/tools/compute/schedule", wait_until="domcontentloaded")
    expect(page.locator('[data-testid="schedule-rules"]')).to_be_visible(timeout=30000)
    expect(card(page, "download")).to_be_visible(timeout=30000)


def main() -> int:
    """اجرای همهٔ گام‌ها؛ کدِ خروج ۰ فقط اگر همه OK باشند."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True)
    ap.add_argument("--user", required=True)
    ap.add_argument("--password", required=True)
    ap.add_argument("--shots", default="")
    ap.add_argument("--trace", action="store_true")
    a = ap.parse_args()
    base = a.base.rstrip("/")
    page_errors: list[str] = []
    server_errors: list[str] = []
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chromium")
        try:
            ctx = browser.new_context(viewport={"width": 1280, "height": 900}, locale="fa-IR")
            ctx.set_default_timeout(60000)
            ctx.set_default_navigation_timeout(120000)
            page = ctx.new_page()
            page.on("pageerror", lambda e: page_errors.append(str(e)[:200]))
            page.on("response", lambda r: server_errors.append(f"{r.status} {r.url[-80:]}") if r.status >= 500 and "/api/" in r.url else None)

            @step("ورود با فرمِ ورود")
            def s_login():
                """گامِ آزمون: ورود با فرمِ ورود"""
                login(page, base, a.user, a.password)
            s_login()

            @step("نشانیِ قدیمیِ /tools/compute/tonight به /tools/compute/schedule هدایت می‌شود")
            def s_redirect():
                """گامِ آزمون: نشانیِ قدیمیِ /tools/compute/tonight به /tools/compute/schedule هدایت می‌شود"""
                page.goto(f"{base}/panel/tools/compute/tonight", wait_until="domcontentloaded")
                page.wait_for_url(re.compile(r".*/tools/compute/schedule$"), timeout=30000)
                expect(page.locator('[data-testid="schedule-rules"]')).to_be_visible(timeout=30000)
            s_redirect()

            @step("عنوانِ صفحه و نوارِ شش‌زبانه (زبانهٔ «برنامهٔ زمانی» فعال)")
            def s_tabs():
                """گامِ آزمون: عنوانِ صفحه و نوارِ شش‌زبانه (زبانهٔ «برنامهٔ زمانی» فعال)"""
                expect(page.get_by_role("heading", name="برنامهٔ زمانیِ پردازش").first).to_be_visible()
                tabs = page.locator('[data-testid="compute-tabs"] a')
                expect(tabs).to_have_count(6)
                labels = [t.strip() for t in tabs.all_inner_texts()]
                assert labels == ["سرورها", "برنامهٔ زمانی", "صفِ پردازش", "آزمونِ خودکار", "گزارش", "دانلودِ مدل‌ها"], labels
                assert "on" in (page.locator('[data-testid="compute-tab-schedule"]').get_attribute("class") or "")
            s_tabs()

            @step("پنج کارتِ دسته؛ دانلود «فقط دستی»؛ «فقط دستی» فقط برای دانلود")
            def s_cards():
                """گامِ آزمون: پنج کارتِ دسته؛ دانلود «فقط دستی»؛ «فقط دستی» فقط برای دانلود"""
                expect(page.locator('[data-testid^="rule-card-"]')).to_have_count(5)
                dl = card(page, "download")
                assert dl.get_attribute("data-state") == "manual", dl.get_attribute("data-state")
                assert "فقط دستی" in page.locator('[data-testid="rule-decision-download"]').inner_text()
                assert page.locator('[data-testid="rule-mode-download-manual"]').count() == 1
                for k in CATS[1:]:
                    assert page.locator(f'[data-testid="rule-mode-{k}-manual"]').count() == 0, k
                    assert page.locator(f'[data-testid="rule-mode-{k}-idle"]').count() == 1, k
                    assert card(page, k).get_attribute("data-state") == "open", k
            s_cards()

            @step("«هر شب»: پیش‌نمایشِ زنده، ذخیره، جملهٔ «الان چه می‌شود و کِی»")
            def s_nightly():
                """گامِ آزمون: «هر شب»: پیش‌نمایشِ زنده، ذخیره، جملهٔ «الان چه می‌شود و کِی»"""
                page.locator('[data-testid="rule-mode-render-nightly"]').check()
                page.locator('[data-testid="rule-start-render"]').fill("01:00")
                page.locator('[data-testid="rule-end-render"]').fill("05:00")
                pv = page.locator('[data-testid="rule-preview-render"]')
                expect(pv).to_contain_text("اگر ذخیره کنید", timeout=15000)
                expect(pv).to_contain_text("هر شب بین", timeout=15000)
                page.locator('[data-testid="rule-save-render"]').click()
                expect(card(page, "render")).to_have_attribute("data-mode", "nightly", timeout=15000)
                txt = page.locator('[data-testid="rule-decision-render"]').inner_text()
                assert "هر شب بین" in txt and "۰۱:۰۰" in txt and "۰۵:۰۰" in txt, txt
            s_nightly()

            @step("«تاریخ و ساعتِ مشخص» (فردا ۰۳:۰۰ تهران): منتظر، و در «بعدی‌ها» می‌آید")
            def s_at():
                """گامِ آزمون: «تاریخ و ساعتِ مشخص» (فردا ۰۳:۰۰ تهران): منتظر، و در «بعدی‌ها» می‌آید"""
                tomorrow = (tehran_now() + timedelta(days=1)).strftime("%Y-%m-%dT03:00")
                page.locator('[data-testid="rule-mode-ai_text-at"]').check()
                page.locator('[data-testid="rule-at-ai_text"]').fill(tomorrow)
                expect(page.locator('[data-testid="rule-preview-ai_text"]')).to_contain_text("اگر ذخیره کنید", timeout=15000)
                page.locator('[data-testid="rule-save-ai_text"]').click()
                expect(card(page, "ai_text")).to_have_attribute("data-state", "waiting", timeout=15000)
                expect(page.locator('[data-testid="schedule-upcoming"]')).to_contain_text("متنِ هوشمند", timeout=15000)
            s_at()

            @step("«امشب» برای صدا: ذخیره می‌شود و جمله «امشب» دارد")
            def s_tonight():
                """گامِ آزمون: «امشب» برای صدا: ذخیره می‌شود و جمله «امشب» دارد"""
                page.locator('[data-testid="rule-mode-voice-tonight"]').check()
                expect(page.locator('[data-testid="rule-after-voice"]')).to_be_visible()
                page.locator('[data-testid="rule-save-voice"]').click()
                expect(card(page, "voice")).to_have_attribute("data-mode", "tonight", timeout=15000)
                assert "امشب" in page.locator('[data-testid="rule-decision-voice"]').inner_text()
            s_tonight()

            @step("خطای فرم: ساعتِ شروع و پایان یکی است ⇒ پیامِ فارسی و دکمهٔ ذخیره خاموش")
            def s_error():
                """گامِ آزمون: خطای فرم: ساعتِ شروع و پایان یکی است ⇒ پیامِ فارسی و دکمهٔ ذخیره خاموش"""
                page.locator('[data-testid="rule-mode-video-nightly"]').check()
                page.locator('[data-testid="rule-start-video"]').fill("03:00")
                page.locator('[data-testid="rule-end-video"]').fill("03:00")
                expect(card(page, "video")).to_contain_text("نباید یکی باشند")
                expect(page.locator('[data-testid="rule-save-video"]')).to_be_disabled()
                page.locator('[data-testid="rule-mode-video-now"]').check()          # برگشت به حالتِ ذخیره‌شده ⇒ بی‌تغییر
                expect(page.locator('[data-testid="rule-save-video"]')).to_be_disabled()
            s_error()

            @step("پس از بارگذاریِ دوباره قاعده‌ها ماندگارند")
            def s_persist():
                """گامِ آزمون: پس از بارگذاریِ دوباره قاعده‌ها ماندگارند"""
                open_schedule(page, base)
                assert card(page, "render").get_attribute("data-mode") == "nightly"
                assert card(page, "voice").get_attribute("data-mode") == "tonight"
                assert card(page, "ai_text").get_attribute("data-state") == "waiting"
                assert page.locator('[data-testid="rule-start-render"]').input_value() == "01:00"
            s_persist()

            @step("بازنویسیِ یک فروشگاه و «برگرداندن به پیش‌فرض»")
            def s_store():
                """گامِ آزمون: بازنویسیِ یک فروشگاه و «برگرداندن به پیش‌فرض»"""
                sel = page.locator('[data-testid="schedule-scope"]')
                if sel.count() == 0:
                    raise AssertionError("فروشگاهی در فهرست نیست (انتخابگر نیامد)")
                value = sel.locator("option").nth(1).get_attribute("value")
                sel.select_option(value)
                expect(card(page, "video")).to_be_visible(timeout=15000)
                page.locator('[data-testid="rule-mode-video-idle"]').check()
                page.locator('[data-testid="rule-save-video"]').click()
                expect(card(page, "video")).to_have_attribute("data-mode", "idle", timeout=15000)
                expect(card(page, "video")).to_contain_text("تنظیمِ مخصوصِ همین فروشگاه")
                page.locator('[data-testid="rule-reset-video"]').click()
                expect(card(page, "video")).to_have_attribute("data-mode", "now", timeout=15000)
                sel.select_option("")
                expect(card(page, "render")).to_have_attribute("data-mode", "nightly", timeout=15000)
            s_store()

            @step("بخشِ «پیشرفتِ روشن‌شدنِ سرورِ پردازش» زنده می‌آید (چک‌لیست یا وضعیتِ گره)")
            def s_progress():
                """گامِ آزمون: بخشِ «پیشرفتِ روشن‌شدنِ سرورِ پردازش» زنده می‌آید (چک‌لیست یا وضعیتِ گره)"""
                expect(page.locator('[data-testid="progress"]')).to_be_visible(timeout=30000)
                expect(page.locator('[data-testid="progress-status"]')).to_be_visible(timeout=30000)
                expect(page.locator('[data-testid="progress-steps"]')).to_be_visible(timeout=30000)
                page.locator('[data-testid="schedule-progress-toggle"]').click()
                expect(page.locator('[data-testid="progress"]')).to_have_count(0)
                page.locator('[data-testid="schedule-progress-toggle"]').click()
                expect(page.locator('[data-testid="progress"]')).to_be_visible(timeout=30000)
            s_progress()

            @step("API: /compute/startup/ و /compute/tonight/ یک پاسخ می‌دهند؛ پیش‌نمایش بدونِ نوشتن؛ غیرکارمند ردّ")
            def s_api():
                """گامِ آزمون: API: /compute/startup/ و /compute/tonight/ یک پاسخ می‌دهند؛ پیش‌نمایش بدونِ نوشتن؛ غیرکارمند ردّ"""
                a1 = api(page, "GET", "/compute/startup/")
                a2 = api(page, "GET", "/compute/tonight/")
                assert a1["status"] == 200 and a2["status"] == 200, (a1["status"], a2["status"])
                assert set(a1["json"].keys()) == set(a2["json"].keys())
                before = api(page, "GET", "/compute/schedule/")["json"]["categories"]
                pv = api(page, "POST", "/compute/schedule/preview/", {"category": "video", "mode": "nightly", "night_start": "22:00", "night_end": "04:00"})
                assert pv["status"] == 200 and "هر شب" in pv["json"]["decision"]["text"], pv
                after = api(page, "GET", "/compute/schedule/")["json"]["categories"]
                assert [c["rule"]["mode"] for c in before] == [c["rule"]["mode"] for c in after]
                bad = api(page, "PUT", "/compute/schedule/rules/", {"category": "render", "mode": "manual"})
                assert bad["status"] == 400, bad
            s_api()

            @step("کارتِ قدیمیِ «زمان‌بندیِ دانلود» در صفحهٔ سرورها: سه حالت و «فقط دستی» انتخاب‌شده")
            def s_legacy():
                """گامِ آزمون: کارتِ قدیمیِ «زمان‌بندیِ دانلود» در صفحهٔ سرورها: سه حالت و «فقط دستی» انتخاب‌شده"""
                page.goto(f"{base}/panel/tools/compute", wait_until="domcontentloaded")
                expect(page.locator('[data-testid="download-schedule"]')).to_be_visible(timeout=30000)
                for m in ("manual", "now", "window"):
                    expect(page.locator(f'[data-testid="download-mode-{m}"]')).to_have_count(1)
                expect(page.locator('[data-testid="download-mode-manual"]')).to_be_checked()
                expect(page.get_by_role("link", name="برنامهٔ زمانیِ پردازش").first).to_be_visible()
                expect(page.locator('[data-testid="compute-tabs"]')).to_be_visible()
            s_legacy()

            @step("منو: «امشب» نیست؛ «سرورهای پردازش» هست و «برنامهٔ زمانی» گزینهٔ جدا نیست")
            def s_menu():
                """گامِ آزمون: منو: «امشب» نیست؛ «سرورهای پردازش» هست و «برنامهٔ زمانی» گزینهٔ جدا نیست"""
                page.goto(f"{base}/panel/", wait_until="domcontentloaded")
                page.wait_for_timeout(1500)
                grp = page.get_by_text("ابزارها", exact=True).first
                if page.get_by_role("link", name="سرورهای پردازش", exact=True).count() == 0 and grp.count():
                    grp.click()
                html = page.content()
                assert "امشب: روشن" not in html and "/tools/compute/tonight" not in html
                expect(page.get_by_role("link", name="سرورهای پردازش", exact=True).first).to_be_visible()
                assert page.locator('nav a[href$="/tools/compute/schedule"]').count() == 0, "نباید گزینهٔ جدایِ منو باشد"
                assert page.locator('nav a[href$="/tools/compute/tonight"]').count() == 0
            s_menu()

            @step("موبایل (۳۹۰ پیکسل): بدونِ سرریزِ افقی در برنامهٔ زمانی و نوارِ زبانه‌ها")
            def s_mobile():
                """گامِ آزمون: موبایل (۳۹۰ پیکسل): بدونِ سرریزِ افقی در برنامهٔ زمانی و نوارِ زبانه‌ها"""
                m = browser.new_context(viewport={"width": 390, "height": 844}, locale="fa-IR")
                m.set_default_timeout(60000)
                m.set_default_navigation_timeout(120000)
                try:
                    mp = m.new_page()
                    login(mp, base, a.user, a.password)
                    mp.goto(f"{base}/panel/tools/compute/schedule", wait_until="domcontentloaded")
                    expect(mp.locator('[data-testid="rule-card-download"]')).to_be_visible(timeout=30000)
                    mp.wait_for_timeout(1500)
                    over = mp.evaluate("document.documentElement.scrollWidth - window.innerWidth")
                    assert over <= 1, f"سرریزِ افقی {over}px"
                    if a.shots:
                        mp.screenshot(path=f"{a.shots}/schedule-mobile.png", full_page=False)
                finally:
                    m.close()
            s_mobile()

            if a.shots:
                try:
                    open_schedule(page, base)
                    page.wait_for_timeout(800)
                    page.screenshot(path=f"{a.shots}/schedule-desktop.png", full_page=False)
                except Exception as e:  # noqa: BLE001
                    print("shot failed:", e)

            @step("پاک‌سازی: همهٔ قاعده‌های این آزمون برداشته شد (دانلود دست نمی‌خورد)")
            def s_cleanup():
                """گامِ آزمون: پاک‌سازی: همهٔ قاعده‌های این آزمون برداشته شد (دانلود دست نمی‌خورد)"""
                for k in CATS[1:]:                       # این آزمون برای «دانلود» قاعده نمی‌سازد؛ تنظیمِ دانلودِ نصب را عوض نمی‌کنیم
                    api(page, "DELETE", f"/compute/schedule/rules/?category={k}&store=default")
                doc = api(page, "GET", "/compute/schedule/")["json"]
                assert [c["rule"]["source"] for c in doc["categories"][1:]] == ["builtin"] * 4, [c["rule"]["source"] for c in doc["categories"]]
                assert doc["categories"][0]["rule"]["mode"] == "manual"
            s_cleanup()

            @step("بدونِ خطای جاوااسکریپت و بدونِ پاسخِ ۵۰۰ از API")
            def s_noerr():
                """گامِ آزمون: بدونِ خطای جاوااسکریپت و بدونِ پاسخِ ۵۰۰ از API"""
                assert not page_errors, page_errors[:3]
                assert not server_errors, server_errors[:3]
            s_noerr()
        finally:
            browser.close()
    bad = [r for r in results if not r[1]]
    print(f"\n{len(results) - len(bad)}/{len(results)} OK")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
