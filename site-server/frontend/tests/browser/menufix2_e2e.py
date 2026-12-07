# -*- coding: utf-8 -*-
"""آزمونِ مرورگریِ «دورِ دومِ منو و برنامهٔ زمانیِ پردازش» (۱۴۰۵/۰۹/۱۶؛ Playwright، Python؛ بی‌پنجره = headless؛ فقط‌خواندنی).

اجرا روی سرور (بی‌پنجره، با Playwrightِ نصب‌شده برای آزمون‌های up3d):
    PLAYWRIGHT_BROWSERS_PATH=/opt/up3d-uitest/browsers /opt/up3d-uitest/venv/bin/python -X utf8 frontend/tests/browser/menufix2_e2e.py \\
        --base http://127.0.0.1:<پورت> --user <کارمند> --password '<رمز>' [--shots <پوشه>]
هیچ‌چیز نمی‌نویسد (فقط GET و پیمایش)؛ دکمه‌های «دوباره/همین حالا بررسی کن» را نمی‌زند؛ برای سایتِ زنده هم ایمن است.

چه می‌سنجد (هر گام «OK/FAIL»؛ کدِ خروجِ ۰ فقط اگر همه OK باشند):
  ۱ ورود؛ نشانیِ قدیمیِ /tools/compute/tonight ⇒ /tools/compute/schedule؛
  ۲ بخشِ پیشرفت: کارتِ «هر» سرورِ پردازشِ فعال (شمارِ کارت‌ها = شمارِ `nodes` در API)، روشن/خاموش و «آخرین ارتباط»؛ انتخابِ هر سرور
    نامش را در سربرگِ گزارش می‌آورد و «نمایشِ خودکار» برمی‌گرداند؛ چک‌لیست بی‌نامِ مدلِ ثابت؛
  ۳ رقم‌های فارسی: در متنِ دیده‌شدهٔ بخشِ پیشرفت و صفحهٔ آزمونِ خودکار رقمِ لاتینِ ساده (جز نسخه/نشانی/کد) نیست؛
  ۴ برچسبِ «منبعِ قاعده» روی کارت‌های برنامهٔ زمانی بی‌اصطلاحِ فنی («قدیمی»، «داخلی»)؛
  ۵ منو (کارمند): «چت آزمایشی»، «ماسکوتِ قدیمی» و چهار زبانهٔ پردازش (صف، آزمون، گزارش، مدل‌ها) در منوی کناری نیستند ولی «سرورهای پردازش» هست؛
    نوارِ زبانهٔ شش‌تایی بالای صفحهٔ صف هست؛ پیوندِ «چتِ آزمایشی» زیرِ «ایجنت فروش» و پیوندِ «ماسکوتِ قدیمی» در «شخصیتِ برند ⇒ نمای کلی» کار می‌کند؛
  ۶ استودیوی طراحی: دکمهٔ «نمونهٔ آماده» همان‌چیزی است که API (`sample`) می‌گوید (بسته‌دار: برچسبِ سرور؛ بی‌بسته: «نمونهٔ آماده»)؛
  ۷ هیچ خطای جاوااسکریپت و هیچ پاسخِ ۵xx.
قواعد: chromium با `channel='chromium'` (اگر نبود chromium_headless_shell؛ بدونِ persistent context) و بستنِ مرورگر در finally.
"""
from __future__ import annotations

import argparse
import re
import sys
import traceback

from playwright.sync_api import Page, expect, sync_playwright

results: list[tuple[str, bool, str]] = []
HIDDEN_HREFS = ("/tools/compute/queue", "/tools/compute/selftest", "/tools/compute/report", "/tools/models")
LATIN_DIGIT = re.compile(r"[0-9]")
#: بخش‌های «کد/نسخه» که رقمِ لاتینشان درست است: وضعیتِ HTTP در پرانتز «(404)»، نسخهٔ چندبخشی «621.14»، نشانیِ IP با درگاه «87.107.160.17:8040» و نامِ محصول+نسخه «CUDA 12»
TECH = re.compile(r"\(\d{3}\)|\d+(?:\.\d+)+(?::\d+)?|[A-Za-z][\w.\-]*\s+\d+(?:\.\d+)*")


def step(name):
    """دکوراتورِ گام: اجرا می‌کند، خطا را ثبت می‌کند و ادامه می‌دهد (یک گامِ خراب بقیه را متوقف نمی‌کند)."""
    def deco(fn):
        """تابعِ درونیِ دکوراتور: گامِ `fn` را با ثبتِ نتیجه می‌پیچد."""
        def run(*a, **k):
            """اجرای گام: OK/FAIL را چاپ و در `results` ثبت می‌کند (خطا بقیهٔ گام‌ها را متوقف نمی‌کند)."""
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


def api_get(page: Page, path: str):
    """GET با توکنِ ذخیره‌شدهٔ مرورگر (از داخلِ صفحه)؛ برمی‌گرداند {status, json}."""
    return page.evaluate(
        """async (path) => {
            const r = await fetch('/api/v1' + path, {headers: {'Authorization': 'Bearer ' + localStorage.getItem('access')}});
            let j = null; try { j = await r.json(); } catch (e) {}
            return {status: r.status, json: j};
        }""", path)


def latin_digit_texts(page: Page, selector: str) -> list[str]:
    """متن‌های دیده‌شدهٔ زیرِ `selector` که رقمِ لاتینِ ساده دارند (بدونِ نسخه/نشانی/نامِ مدل و بدونِ بخش‌های LTR/کد)."""
    texts = page.evaluate(
        """(sel) => {
            const root = document.querySelector(sel); if (!root) return [];
            const out = [];
            const w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
            while (w.nextNode()) {
                const n = w.currentNode, p = n.parentElement;
                if (!p || !n.textContent.trim()) continue;
                if (p.closest('[dir=ltr], .ltr, .nmtn-ltr, code, pre, script, style')) continue;
                const box = p.closest('[data-testid]');
                out.push([(box && box.getAttribute('data-testid')) || p.className || p.tagName, n.textContent.trim()]);
            }
            return out;
        }""", selector)
    bad = []
    for where, t in texts:
        rest = TECH.sub(" ", t)
        for tok in re.split(r"[\s،؛؟«»()\[\]—–]+", rest):
            if re.search(r"[A-Za-z]", tok):
                continue                       # نامِ مدل/محصول/نشانی (qwen3:30b، 21st.dev، port=443) فنی است
            if LATIN_DIGIT.search(tok):
                bad.append(f"[{where}] «{tok}» در «{t[:60]}»")
                break
    return bad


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
    state: dict = {}
    with sync_playwright() as p:
        try:
            browser = p.chromium.launch(channel="chromium")
        except Exception:  # noqa: BLE001 - روی سرور فقط chromium_headless_shell نصب است (بی‌پنجره)؛ همان را بردار
            browser = p.chromium.launch()
        try:
            ctx = browser.new_context(viewport={"width": 1280, "height": 900}, locale="fa-IR")
            ctx.set_default_timeout(60000)
            ctx.set_default_navigation_timeout(120000)
            page = ctx.new_page()
            page.on("pageerror", lambda e: page_errors.append(str(e)[:200]))
            page.on("response", lambda r: server_errors.append(f"{r.status} {r.url[-80:]}") if r.status >= 500 and "/api/" in r.url else None)

            def shot(name):
                """اگر `--shots` داده شده باشد، از صفحهٔ فعلی عکسِ کامل می‌گیرد."""
                if a.shots:
                    page.screenshot(path=f"{a.shots}/{name}.png", full_page=True)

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

            @step("کارتِ منبعِ قاعده‌ها اصطلاحِ فنی («قدیمی»، «داخلی») ندارد")
            def s_source_labels():
                """گامِ آزمون: کارتِ منبعِ قاعده‌ها اصطلاحِ فنی («قدیمی»، «داخلی») ندارد"""
                cards = page.locator('[data-testid^="rule-card-"]')
                expect(cards.first).to_be_visible(timeout=30000)
                text = " ".join(cards.all_inner_texts())
                assert "پیش‌فرضِ داخلی" not in text and "تنظیمِ قدیمیِ" not in text, "اصطلاحِ فنی در کارت‌ها"
                assert re.search(r"تنظیمِ آماده|تنظیمِ مشترک|پیش‌تر برای دانلودها|تنظیمِ مخصوص", text), "برچسبِ منبع دیده نشد"
            s_source_labels()

            @step("بخشِ پیشرفت: کارتِ هر سرورِ پردازشِ فعال با روشن/خاموش و آخرین ارتباط")
            def s_nodes():
                """گامِ آزمون: بخشِ پیشرفت: کارتِ هر سرورِ پردازشِ فعال با روشن/خاموش و آخرین ارتباط"""
                expect(page.locator('[data-testid="progress-nodes"]')).to_be_visible(timeout=45000)
                rep = api_get(page, "/compute/startup/")
                assert rep["status"] == 200, rep["status"]
                nodes = rep["json"]["nodes"]
                state["nodes"] = nodes
                cards = page.locator('[data-testid="progress-nodes"] .nmr-node')
                assert cards.count() == len(nodes), (cards.count(), len(nodes))
                for n in nodes:
                    c = page.locator(f'[data-testid="progress-nodes"] [data-node="{n["id"]}"]')
                    assert c.count() == 1, n["name"]
                    assert c.get_attribute("data-online") == ("1" if n["online"] else "0")
                    assert n["name"] in c.inner_text()
                    assert "آخرین ارتباط" in c.inner_text()
                shot("progress-nodes")
            s_nodes()

            @step("انتخابِ هر سرور نامش را در سربرگِ گزارش می‌آورد و «نمایشِ خودکار» برمی‌گرداند")
            def s_pick():
                """گامِ آزمون: انتخابِ هر سرور نامش را در سربرگِ گزارش می‌آورد و «نمایشِ خودکار» برمی‌گرداند"""
                nodes = state.get("nodes") or []
                if len(nodes) < 2:
                    print("     (کمتر از دو سرور ثبت است؛ گامِ انتخاب فقط روی یک سرور سنجیده شد)", flush=True)
                for n in nodes:
                    page.locator(f'[data-testid="progress-nodes"] [data-node="{n["id"]}"]').click()
                    expect(page.locator('[data-testid="progress-status"] .nmt-name')).to_have_text(n["name"], timeout=30000)
                if len(nodes) > 1:
                    page.locator('[data-testid="progress-auto"]').click()
                    expect(page.locator('[data-testid="progress-auto"]')).to_have_count(0, timeout=30000)
            s_pick()

            @step("سرورِ خاموش وقتی دیگری روشن است «آماده‌باش» است و کارها را منتظر نمی‌گوید")
            def s_standby():
                """گامِ آزمون: سرورِ خاموش وقتی دیگری روشن است «آماده‌باش» است و کارها را منتظر نمی‌گوید"""
                nodes = state.get("nodes") or []
                on = [n for n in nodes if n["online"]]
                off = [n for n in nodes if not n["online"]]
                if not (on and off):
                    print("     (هم‌زمان یک سرورِ روشن و یک خاموش نیست؛ فقط در آزمونِ بک‌اند سنجیده شده)", flush=True)
                    return
                page.locator(f'[data-testid="progress-nodes"] [data-node="{off[0]["id"]}"]').click()
                expect(page.locator('[data-testid="progress"]')).to_have_attribute("data-phase", "standby", timeout=30000)
                assert "منتظرِ روشن شدنِ سرور" not in page.locator('[data-step="queue"]').inner_text()
                page.locator('[data-testid="progress-auto"]').click()
            s_standby()

            @step("چک‌لیست و پیشرفت: نامِ مدلِ ثابت (qwen3، qwq) و نسخهٔ ثابتِ «۲٫۱۰» ندارند")
            def s_no_fixed():
                """گامِ آزمون: چک‌لیست و پیشرفت: نامِ مدلِ ثابت (qwen3، qwq) و نسخهٔ ثابتِ «۲٫۱۰» ندارند"""
                text = page.locator('[data-testid="progress"]').inner_text()
                for bad in ("qwen3 و qwq", "نسخهٔ قدیمی (۲٫۱۰)"):
                    assert bad not in text, bad
            s_no_fixed()

            @step("رقم‌های فارسی: بخشِ پیشرفت رقمِ لاتینِ ساده ندارد")
            def s_digits_progress():
                """گامِ آزمون: رقم‌های فارسی: بخشِ پیشرفت رقمِ لاتینِ ساده ندارد"""
                bad = latin_digit_texts(page, '[data-testid="progress"]')
                assert not bad, bad[:5]
            s_digits_progress()

            @step("صفحهٔ آزمونِ خودکار: رقم‌های فارسی و بی‌خطا")
            def s_digits_selftest():
                """گامِ آزمون: صفحهٔ آزمونِ خودکار: رقم‌های فارسی و بی‌خطا"""
                page.goto(f"{base}/panel/tools/compute/selftest", wait_until="domcontentloaded")
                expect(page.locator('[data-testid="compute-tabs"]')).to_be_visible(timeout=45000)
                page.wait_for_timeout(2500)
                bad = latin_digit_texts(page, "main")
                assert not bad, bad[:5]
                shot("selftest")
            s_digits_selftest()

            @step("منو (کارمند): چت آزمایشی، ماسکوت و چهار زبانهٔ پردازش در منوی کناری نیستند؛ «سرورهای پردازش» هست")
            def s_menu():
                """گامِ آزمون: منو (کارمند): چت آزمایشی، ماسکوت و چهار زبانهٔ پردازش در منوی کناری نیستند؛ «سرورهای پردازش» هست"""
                page.goto(f"{base}/panel/", wait_until="domcontentloaded")
                expect(page.locator(".u-nav-group").first).to_be_visible(timeout=30000)
                for b in page.locator('.u-nav-group[aria-expanded="false"]').all():
                    b.click()
                hrefs = [h or "" for h in page.locator("a.u-nav-item").evaluate_all("els => els.map(e => e.getAttribute('href'))")]
                labels = " | ".join(page.locator(".u-nav-item").all_inner_texts())
                for h in HIDDEN_HREFS:
                    assert not any(x.endswith(h) for x in hrefs), f"{h} هنوز در منوست"
                assert not any(x.endswith("/chat") or x.endswith("/mascot") for x in hrefs), "چت/ماسکوت هنوز در منوست"
                assert "سرورهای پردازش" in labels, labels
                assert "امشب" not in labels
                state["store_hrefs"] = hrefs
            s_menu()

            @step("نوارِ زبانهٔ شش‌تایی بالای صفحهٔ صفِ پردازش هست")
            def s_tabs():
                """گامِ آزمون: نوارِ زبانهٔ شش‌تایی بالای صفحهٔ صفِ پردازش هست"""
                page.goto(f"{base}/panel/tools/compute/queue", wait_until="domcontentloaded")
                tabs = page.locator('[data-testid="compute-tabs"] a')
                expect(tabs).to_have_count(6, timeout=45000)
            s_tabs()

            stores = api_get(page, "/stores/")
            store_rows = (stores["json"] or {}).get("results", stores["json"]) if stores["status"] == 200 else []
            store_rows = store_rows if isinstance(store_rows, list) else []
            first = store_rows[0]["id"] if store_rows else None

            @step("«ایجنت فروش» پیوندِ «چتِ آزمایشی» دارد و باز می‌شود")
            def s_agent_link():
                """گامِ آزمون: «ایجنت فروش» پیوندِ «چتِ آزمایشی» دارد و باز می‌شود"""
                assert first, "فروشگاهی نیست"
                page.goto(f"{base}/panel/stores/{first}/agent", wait_until="domcontentloaded")
                link = page.locator('[data-testid="agent-try-chat"] a')
                expect(link).to_be_visible(timeout=45000)
                link.click()
                page.wait_for_url(re.compile(rf".*/stores/{first}/chat$"), timeout=30000)
            s_agent_link()

            @step("«شخصیتِ برند ⇒ نمای کلی» پیوندِ «ماسکوتِ قدیمی» دارد و صفحه باز می‌شود")
            def s_mascot_link():
                """گامِ آزمون: «شخصیتِ برند ⇒ نمای کلی» پیوندِ «ماسکوتِ قدیمی» دارد و صفحه باز می‌شود"""
                assert first, "فروشگاهی نیست"
                page.goto(f"{base}/panel/stores/{first}/brand-character", wait_until="domcontentloaded")
                link = page.locator('[data-testid="legacy-mascot-link"] a')
                expect(link).to_be_visible(timeout=45000)
                link.click()
                page.wait_for_url(re.compile(rf".*/stores/{first}/mascot$"), timeout=30000)
                expect(page.locator("main")).not_to_contain_text("صفحه پیدا نشد", timeout=15000)
            s_mascot_link()

            @step("استودیوی طراحی: دکمهٔ «نمونهٔ آماده» همان‌چیزی است که API می‌گوید (بدونِ شاخه روی نامِ فروشگاه)")
            def s_design():
                """گامِ آزمون: استودیوی طراحی: دکمهٔ «نمونهٔ آماده» همان‌چیزی است که API می‌گوید (بدونِ شاخه روی نامِ فروشگاه)"""
                assert store_rows, "فروشگاهی نیست"
                checked = 0
                for s in store_rows[:6]:
                    ov = api_get(page, f"/stores/{s['id']}/design/")
                    if ov["status"] != 200:
                        continue
                    sample = ov["json"].get("sample")
                    page.goto(f"{base}/panel/stores/{s['id']}/design", wait_until="domcontentloaded")
                    expect(page.get_by_role("heading", name="استودیوی طراحی").first).to_be_visible(timeout=45000)
                    want = sample["label"] if sample else "نمونهٔ آماده"
                    btn = page.get_by_role("button", name=re.compile("نمونهٔ آماده"))
                    expect(btn.first).to_be_visible()
                    assert want in btn.first.inner_text(), (s["id"], want, btn.first.inner_text())
                    if sample:
                        expect(page.get_by_text(sample["note"][:30], exact=False).first).to_be_visible()
                    else:
                        assert page.get_by_text("نمونهٔ آمادهٔ").count() == 0, "برچسبِ ویژه برای فروشگاهِ بی‌بسته"
                    checked += 1
                assert checked, "هیچ فروشگاهی نمای طراحی نداد"
                shot("design")
            s_design()

            @step("هیچ خطای جاوااسکریپت و هیچ پاسخِ ۵xx")
            def s_clean():
                """گامِ آزمون: هیچ خطای جاوااسکریپت و هیچ پاسخِ ۵xx"""
                assert not page_errors, page_errors[:3]
                assert not server_errors, server_errors[:3]
            s_clean()
        finally:
            browser.close()
    failed = [r for r in results if not r[1]]
    print(f"\n{len(results) - len(failed)}/{len(results)} OK")
    for name, _ok, why in failed:
        print("  FAIL:", name, "—", why)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
