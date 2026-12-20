# -*- coding: utf-8 -*-
"""آزمونِ مرورگریِ «نوشتن» برای «هویتِ کانال» و «لحنِ صدا» (۱۲/۲۰؛ Playwright، Python، بی‌پنجره).

فقط روی کپیِ stage (پایگاه‌دادهٔ رونوشت) اجرا شود — چون هویت ذخیره می‌کند، نسخه برمی‌گرداند، پیش‌نویسِ کارِ برنامه را عوض می‌کند و
یک نمونهٔ صدا می‌سازد. روی سایتِ زنده فقط `identity_tone_e2e.py` (فقط‌خواندنی) اجرا می‌شود.

    PLAYWRIGHT_BROWSERS_PATH=/opt/up3d-uitest/browsers /opt/up3d-uitest/venv/bin/python -X utf8 frontend/tests/browser/identity_write_e2e.py \\
        --base http://127.0.0.1:<پورتِ stage> --store <شناسه> --user <کاربرِ stage> [--shots <پوشه>] [--hear]
رمز از محیط: `NM_UI_PASSWORD`.

گام‌ها (هر کدام OK/FAIL؛ کدِ خروجِ ۰ فقط اگر همه OK):
  ۱ ورود؛ ۲ ویزارد ⇒ «به‌کار بردن» ⇒ ذخیره ⇒ نسخهٔ تازه؛ ۳ ویرایش و ذخیرهٔ دوباره ⇒ نسخهٔ بعدی؛ ۴ بازگشت به نسخهٔ قبلی از «تاریخچه»؛
  ۵ «یک متن را بسنج»: کپشنِ کوتاهِ بی‌ربط ⇒ «منحرف»، دکمهٔ «حذفِ شکلک‌های اضافه» متن را عوض می‌کند، «بازنویسی در حوزه» فقط راهنماست؛
  ۶ کارِ برنامه با پیش‌نویسِ منحرف ⇒ «نیازمندِ شما» + هشدار؛ دکمهٔ اصلاحِ هشتگ پیش‌نویس را عوض می‌کند؛ «بازنویسی در حوزهٔ کانال» کار را در صف می‌گذارد؛
  ۷ لحنِ دستیِ یک کارِ صدادار (ذخیره با منبعِ «کاربر»)؛ ۸ (با --hear) «بشنو با این لحن» در صفحهٔ صدا یک نمونهٔ صدا پخش‌پذیر می‌سازد؛
  ۹ هیچ خطای جاوااسکریپت و هیچ پاسخِ ۵xx.
قواعد: chromium با `channel='chromium'` (بی persistent context)، بستنِ مرورگر در finally.
"""
from __future__ import annotations

import argparse
import os
import re
import sys

from playwright.sync_api import Page, sync_playwright

results: list[tuple[str, bool, str]] = []
errors: list[str] = []
SHORT_OFF = "ده دستورِ پختِ کیکِ شکلاتی برای تولد 😍😍😍🎉🎉🎉🔥🔥 " + " ".join(
    ["#کیک", "#کیک_تولد", "#شیرینی", "#دسر", "#آشپزی", "#تولد", "#جشن", "#شکلات", "#کیک_خانگی", "#آموزش_آشپزی", "#خوشمزه"])


def step(name):
    """دکوراتورِ گام: اجرا، ثبتِ OK/FAIL و ادامه (یک گامِ خراب بقیه را متوقف نمی‌کند)."""
    def deco(fn):
        """گامِ `fn` را با ثبتِ نتیجه می‌پیچد."""
        def run(*a, **k):
            """اجرای گام و چاپِ نتیجه."""
            try:
                fn(*a, **k)
                results.append((name, True, ""))
                print("OK  ", name, flush=True)
            except Exception as e:  # noqa: BLE001
                results.append((name, False, f"{type(e).__name__}: {str(e)[:300]}"))
                print("FAIL", name, "—", str(e)[:300].replace("\n", " "), flush=True)
        return run
    return deco


def api(page: Page, method: str, path: str, body=None):
    """درخواستِ API با توکنِ همان نشستِ مرورگر (localStorage.access) ⇒ {status، data}."""
    return page.evaluate(
        """async ([m, p, b]) => { const t = localStorage.getItem('access');
             const r = await fetch('/api/v1/' + p, {method: m, headers: {'Content-Type': 'application/json', 'Authorization': 'Bearer ' + t},
                                                     body: b === null ? undefined : JSON.stringify(b)});
             let d = null; try { d = await r.json(); } catch (e) {} return {status: r.status, data: d}; }""",
        [method, path, body])


def main() -> int:
    """نقطهٔ ورود: همهٔ گام‌ها را اجرا و خلاصه را چاپ می‌کند."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True)
    ap.add_argument("--store", required=True)
    ap.add_argument("--user", required=True)
    ap.add_argument("--password", default=os.environ.get("NM_UI_PASSWORD", ""))
    ap.add_argument("--shots", default="")
    ap.add_argument("--hear", action="store_true")
    args = ap.parse_args()
    base, sid = args.base.rstrip("/"), args.store
    ci = f"stores/{sid}/channel-identity/"
    state: dict = {}

    def shot(page: Page, name: str):
        """عکسِ صفحه در پوشهٔ --shots (اگر داده شده)."""
        if args.shots:
            os.makedirs(args.shots, exist_ok=True)
            page.screenshot(path=os.path.join(args.shots, f"{name}.png"), full_page=True)

    with sync_playwright() as p:
        try:
            browser = p.chromium.launch(channel="chromium", headless=True)
        except Exception:  # noqa: BLE001 — روی سرور فقط «headless shell» نصب است
            browser = p.chromium.launch(headless=True)
        try:
            ctx = browser.new_context(locale="fa-IR", viewport={"width": 1366, "height": 900})
            page = ctx.new_page()
            page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
            page.on("response", lambda r: errors.append(f"{r.status} {r.url}") if r.status >= 500 else None)

            @step("۱ ورود")
            def s1():
                """ورود از فرم."""
                page.goto(f"{base}/panel/login", wait_until="domcontentloaded")
                page.get_by_label("نام کاربری").fill(args.user)
                page.get_by_label("رمز عبور").fill(args.password)
                page.locator("button[type=submit]").click()
                page.wait_for_url(re.compile(r".*/panel/?$"), timeout=30000)
            s1()

            @step("۲ ویزارد ⇒ به‌کار بردن ⇒ ذخیره ⇒ نسخهٔ تازه")
            def s2():
                """پیشنهادِ ویزارد را در فرم می‌ریزد و ذخیره می‌کند."""
                before = api(page, "GET", ci + "history/", None)
                state["v0"] = len((before["data"] or {}).get("versions") or []) if before["status"] == 200 else 0
                page.goto(f"{base}/panel/stores/{sid}/channel-identity", wait_until="networkidle")
                page.get_by_test_id("ci-tab-wizard").click()
                page.get_by_test_id("wizard-apply").click(timeout=60000)
                page.get_by_test_id("identity-editor").wait_for(timeout=20000)
                page.get_by_test_id("ci-note").fill("آزمونِ stage: ویزارد")
                page.get_by_test_id("ci-save").click()
                page.wait_for_timeout(2500)
                h = api(page, "GET", ci + "history/", None)
                n = len(h["data"].get("versions") or [])
                assert h["status"] == 200 and n == state["v0"] + 1, f"history {h['status']} {n} vs {state['v0']}"
                cur = api(page, "GET", ci, None)
                assert cur["status"] == 200 and cur["data"].get("exists"), cur["status"]
                state["voice_tone"] = (cur["data"]["data"].get("voice") or {}).get("tone")
                assert state["voice_tone"], "ویزارد لحنِ صدا پیشنهاد نداد"
                shot(page, "w2-saved")
            s2()

            @step("۳ ویرایش ⇒ ذخیره ⇒ نسخهٔ بعدی")
            def s3():
                """سقفِ هشتگ را عوض و ذخیره می‌کند."""
                page.get_by_test_id("ci-tab-identity").click() if page.get_by_test_id("ci-tab-identity").count() else None
                hm = page.get_by_test_id("hashtag-max")
                hm.fill("6")
                page.get_by_test_id("ci-note").fill("آزمونِ stage: سقفِ هشتگ")
                page.get_by_test_id("ci-save").click()
                page.wait_for_timeout(2500)
                h = api(page, "GET", ci + "history/", None)
                assert len(h["data"]["versions"]) == state["v0"] + 2, len(h["data"]["versions"])
            s3()

            @step("۴ بازگشت به نسخهٔ قبلی از تاریخچه")
            def s4():
                """دکمهٔ «بازگشت» نسخهٔ قبلی را به‌صورتِ نسخهٔ تازه فعال می‌کند."""
                h = api(page, "GET", ci + "history/", None)
                vers = sorted(v["version"] for v in h["data"]["versions"])
                target = vers[-2]
                page.get_by_test_id("ci-tab-history").click()
                page.once("dialog", lambda d: d.accept())
                page.get_by_test_id(f"rollback-{target}").click()
                page.wait_for_timeout(2500)
                h2 = api(page, "GET", ci + "history/", None)
                assert len(h2["data"]["versions"]) == len(vers) + 1, "نسخهٔ بازگشت ثبت نشد"
                cur = api(page, "GET", ci, None)
                hmax = cur["data"]["data"]["visual"]["caption"]["hashtag_max"]
                assert hmax != 6, f"hashtag_max after rollback = {hmax}"
                shot(page, "w4-history")
            s4()

            @step("۵ سنجشِ متن: منحرف + اصلاحِ شکلک + راهنمای بازنویسی")
            def s5():
                """کپشنِ کوتاهِ بی‌ربط در ابزارِ سنجش."""
                page.get_by_test_id("ci-tab-consistency").click()
                page.get_by_test_id("check-text").fill(SHORT_OFF)
                page.get_by_test_id("check-run").click()
                page.get_by_test_id("guard-report").wait_for(timeout=20000)
                txt = page.get_by_test_id("guard-report").inner_text()
                assert "منحرف" in txt, txt[:200]
                assert page.get_by_test_id("refocus-hint").count() == 1, "راهنمای بازنویسی نیست"
                assert page.get_by_test_id("fix-refocus_niche").count() == 0
                page.get_by_test_id("fix-trim_emoji").click()
                page.wait_for_timeout(1500)
                after = page.get_by_test_id("check-text").input_value()
                assert after != SHORT_OFF and after.count("😍") < 3, after[:120]
                shot(page, "w5-check")
            s5()

            @step("۶ کارِ برنامهٔ منحرف ⇒ نیازمندِ شما؛ اصلاحِ هشتگ؛ بازنویسی در حوزه")
            def s6():
                """پیش‌نویسِ یک پستِ برنامه را منحرف می‌کند، در صفحهٔ برنامه دکمه‌های اصلاح را می‌زند."""
                plan = api(page, "GET", f"stores/{sid}/marketing-plan/", None)
                assert plan["status"] == 200 and plan["data"].get("plan"), "برنامه نیست"
                items = plan["data"]["plan"].get("items", [])
                post = next(i for i in items if i["kind"] in ("post", "line_post") and not i.get("decision"))
                state["item"] = post["id"]
                r = api(page, "PATCH", f"stores/{sid}/marketing-plan/items/{post['id']}/", {"draft": SHORT_OFF})
                assert r["status"] == 200, r
                it = r["data"]["item"]
                assert str(it["status"]).lower() == "needs_you" and "هویتِ کانال" in (it.get("message") or ""), (it["status"], it.get("message"))
                page.goto(f"{base}/panel/stores/{sid}/marketing-plan", wait_until="networkidle")
                box = page.locator("[data-testid=identity-warnings]").first
                if not box.is_visible():
                    page.get_by_text(post["title"][:30]).first.click()
                box.wait_for(timeout=20000)
                box.scroll_into_view_if_needed()
                shot(page, "w6-warn")
                box.locator("[data-testid=item-fix-trim_hashtags]").click()
                page.wait_for_timeout(2500)
                r2 = api(page, "GET", f"stores/{sid}/marketing-plan/", None)
                items2 = r2["data"]["plan"].get("items", [])
                cur = next(i for i in items2 if i["id"] == post["id"])
                assert cur["draft"] != SHORT_OFF and cur["draft"].count("#") <= 6, cur["draft"][:200]
                box = page.locator("[data-testid=identity-warnings]").first
                box.locator("[data-testid=item-fix-refocus_niche]").click()
                page.wait_for_timeout(2500)
                r3 = api(page, "GET", f"stores/{sid}/marketing-plan/", None)
                items3 = r3["data"]["plan"].get("items", [])
                cur3 = next(i for i in items3 if i["id"] == post["id"])
                assert cur3.get("identity_refocus") and cur3.get("ai_wait"), (cur3.get("identity_refocus"), cur3.get("ai_wait"))
                assert "در صفِ بازنویسی" in page.inner_text("body")
                shot(page, "w6-refocus")
            s6()

            @step("۷ لحنِ دستیِ یک کارِ صدادار")
            def s7():
                """انتخابگرِ لحنِ کار ⇒ «هیجان‌زده» ⇒ ذخیره ⇒ منبع «کاربر»."""
                if "/marketing-plan" not in page.url:
                    page.goto(f"{base}/panel/stores/{sid}/marketing-plan", wait_until="networkidle")
                tog = page.locator("[data-testid=item-tone-toggle]").first
                if not tog.is_visible():
                    plan = api(page, "GET", f"stores/{sid}/marketing-plan/", None)
                    voiced = next(i for i in plan["data"]["plan"]["items"] if i["kind"] in ("reel", "story", "voiceover", "line_reel", "motion"))
                    page.get_by_text(voiced["title"][:30]).first.click()
                tog.scroll_into_view_if_needed()
                tog.click()
                page.locator("[data-testid=tone-excited]").first.click()
                page.locator("[data-testid=item-tone-save]").first.click()
                page.wait_for_timeout(2500)
                r = api(page, "GET", f"stores/{sid}/marketing-plan/", None)
                items = r["data"]["plan"].get("items", [])
                users = [i for i in items if i.get("tone_source") == "user" and (i.get("tone") or {}).get("tone") == "excited"]
                assert users, "لحنِ کاربر ذخیره نشد"
            s7()

            if args.hear:
                @step("۸ بشنو با این لحن (نمونهٔ صدا)")
                def s8():
                    """صفحهٔ صدا: انتخابِ لحن و «بشنو» ⇒ عنصرِ audio با src."""
                    page.goto(f"{base}/panel/stores/{sid}/voice", wait_until="networkidle")
                    page.locator("[data-testid=tone-cheerful_energetic]").first.click()
                    page.locator("[data-testid=tone-hear]").first.click()
                    page.wait_for_selector("audio[src]", timeout=180000)
                    shot(page, "w8-hear")
                s8()

            @step("۹ بی‌خطای جاوااسکریپت و بی‌۵xx")
            def s9():
                """خطاهای جمع‌شده."""
                assert not errors, errors[:5]
            s9()
        finally:
            browser.close()
    bad = [r for r in results if not r[1]]
    print(f"SUMMARY {len(results) - len(bad)}/{len(results)} OK")
    for name, _ok, why in bad:
        print("  FAIL", name, why)
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
