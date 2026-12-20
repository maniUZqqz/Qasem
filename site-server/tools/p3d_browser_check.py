#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""بررسیِ مرورگرِ بی‌سر (headless) برای صفحهٔ عمومیِ «مدل سه‌بعدی از عکس محصول».

    python tools/p3d_browser_check.py https://<سایت>/api/v1/p3d/<token>/view/ [--screenshot out.png]

چه می‌کند: صفحه را در Chromiumِ بی‌سر (Playwright؛ `channel="chromium"`، بدونِ پروفایلِ ماندگار) باز می‌کند و می‌سنجد که
  ۱) عنصرِ <model-viewer> ثبت شد (کتابخانه از همان سرور بار شد)،
  ۲) مدل بار شد (`loaded`) و ابعادِ واقعیِ آن (متر) خوانده می‌شود،
  ۳) جهتِ صفحه RTL است و دکمهٔ AR تعریف شده،
  ۴) رندرِ آفلاینِ مدل (toBlob) خالی نیست (کسرِ پیکسل‌های غیرشفاف).
خروجی یک خطِ JSON؛ کدِ خروج ۰ فقط اگر همه درست باشد. هیچ‌چیزی روی سرور نمی‌نویسد و پنجره‌ای باز نمی‌کند.
(اسکرین‌شاتِ صفحه در WebGL ِ نرم‌افزاریِ بی‌سر گاهی خالی می‌افتد؛ سنجشِ اصلی toBlob است.)

Headless-browser check of the public product-3D viewer page. Needs only Playwright + Chromium (on the server: PLAYWRIGHT_BROWSERS_PATH=/opt/up3d-uitest/browsers /opt/up3d-uitest/venv/bin/python).
"""
import argparse
import base64
import json
import sys


def launch_chromium(p):
    """Chromiumِ بی‌سر را باز می‌کند: اول channel="chromium" (قاعدهٔ پروژه)، اگر آن نسخه نصب نیست پوستهٔ بی‌سرِ Playwright
    (تنها مرورگرِ /opt/up3d-uitest روی سرور). WebGL با SwiftShader. ورودی: p (sync_playwright). خروجی: Browser."""
    args = ["--use-gl=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"]
    try:
        return p.chromium.launch(channel="chromium", args=args)
    except Exception:  # noqa: BLE001 - executable نیست ⇒ headless shell
        return p.chromium.launch(args=args)


def main(argv=None):
    """نقطهٔ ورودِ خط فرمان. ورودی: argv. خروجی: کدِ خروج (۰ = همه درست)."""
    ap = argparse.ArgumentParser()
    ap.add_argument("url")
    ap.add_argument("--screenshot", default="")
    ap.add_argument("--timeout", type=int, default=60)
    args = ap.parse_args(argv)
    from playwright.sync_api import sync_playwright
    out = {"url": args.url, "ok": False}
    with sync_playwright() as p:
        b = launch_chromium(p)
        try:
            pg = b.new_page(viewport={"width": 900, "height": 700})
            pg.goto(args.url, wait_until="load", timeout=args.timeout * 1000)
            pg.wait_for_function("customElements.get('model-viewer') !== undefined", timeout=args.timeout * 1000)
            out["defined"] = True
            pg.wait_for_function("document.querySelector('model-viewer') && document.querySelector('model-viewer').loaded === true", timeout=args.timeout * 1000)
            out["loaded"] = True
            out["dims_m"] = pg.evaluate("(()=>{const d=document.querySelector('model-viewer').getDimensions(); return [d.x,d.y,d.z]})()")
            out["rtl"] = pg.evaluate("document.documentElement.dir") == "rtl"
            out["ar_attr"] = pg.evaluate("document.querySelector('model-viewer').hasAttribute('ar')")
            pg.wait_for_timeout(2500)
            # کسرِ پیکسل‌های غیرشفافِ رندرِ آفلاینِ مدل، همان‌جا در مرورگر شمرده می‌شود (Playwrightِ سرور numpy/PIL ندارد)
            out["rendered_fraction"] = pg.evaluate("(async()=>{const blob=await document.querySelector('model-viewer').toBlob({mimeType:'image/png'});const bmp=await createImageBitmap(blob);const c=document.createElement('canvas');c.width=bmp.width;c.height=bmp.height;const g=c.getContext('2d');g.drawImage(bmp,0,0);const d=g.getImageData(0,0,c.width,c.height).data;let n=0;for(let k=3;k<d.length;k+=4){if(d[k]>20)n++;}return Math.round(n/(d.length/4)*10000)/10000;})()")
            if args.screenshot:
                pg.screenshot(path=args.screenshot)
                # رندرِ خودِ مدل (toBlob) هم کنارش؛ اسکرین‌شاتِ صفحه با WebGLِ نرم‌افزاری گاهی خالی است
                data = pg.evaluate("(async()=>{const b=await document.querySelector('model-viewer').toBlob({mimeType:'image/png'});"
                                   "const r=new FileReader();return await new Promise(res=>{r.onload=()=>res(r.result);r.readAsDataURL(b)})})()")
                with open(args.screenshot.rsplit(".", 1)[0] + "-model.png", "wb") as fh:
                    fh.write(base64.b64decode(data.split(",", 1)[1]))
            out["ok"] = bool(out["loaded"] and out["rtl"] and out["ar_attr"] and out["rendered_fraction"] > 0.005 and all(x > 0 for x in out["dims_m"]))
        except Exception as exc:  # noqa: BLE001
            out["error"] = "%s: %s" % (type(exc).__name__, str(exc)[:300])
        finally:
            b.close()
    print(json.dumps(out, ensure_ascii=False))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
