"""چرا یک کارِ صف منتظر است، وقتی نصبِ خودکارِ چیزی روی سرورِ پردازش تمام نشده (sweep4، ۱۴۰۵/۰۹/۲۱).

ماجرا: دو کارِ `up3d.render` روزها در صف ماندند و کسی نمی‌دانست چرا؛ علتش این بود که نصبِ خودکارِ Blender روی سرورِ پردازش (بخشِ `blender-3d`) با
خطِ ناپایدار شکست خورده بود و گره در heartbeat می‌گفت `blocked_kinds: {"up3d.render": "blender-3d: failed"}`. سایت درست کار را نگه می‌داشت
(`services.bootstrap_blocked`) ولی دلیلِ نمایشی «منتظرِ آماده شدنِ مدل» (نادرست) یا «منتظرِ روشن شدنِ سرور» (ناقص) بود. همین‌طور `motion.render` وقتی آزمونِ
رندرِ موشن روی گره شکست می‌خورد.

این ماژول فقط **متن می‌سازد** (هیچ چیزِ صف را عوض نمی‌کند): از `caps["bootstrap"]` (و برای موشن `caps["motion"]`) گرهٔ پردازش می‌خواند چه چیزی
مانعِ این نوعِ کار است و جمله‌ای فارسی برمی‌گرداند که `queue._wait_reason` در «چرا منتظر است» نشان می‌دهد؛ حتی وقتی گره الان خاموش است (آخرین گزارشِ آن).

نمادها: blocker(node, kind)، reason_for(kind, nodes)، offline_note(kind, nodes)، why_fa(error)
"""
from __future__ import annotations

import re

from . import bootstrap_fa

_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")

#: علتِ شکستِ نصب (متنِ انگلیسیِ گره) ⇒ جملهٔ فارسیِ کوتاه؛ اولین الگوی منطبق برنده است
WHY_RULES = (
    (re.compile(r"no progress|WinError|getaddrinfo|timed out|timeout|NewConnectionError|Connection (?:reset|refused|aborted)|download failed|unreachable|URLError|Errno 1(?:00|10|11)", re.I),
     "ارتباطِ سرورِ پردازش با اینترنت یا سایت وسطِ دانلود قطع شد"),
    (re.compile(r"No space left|not enough space|disk full|Errno 28", re.I), "فضای دیسکِ سرورِ پردازش کم است"),
    (re.compile(r"sha-?256|checksum|hash mismatch|differs from the pinned", re.I), "فایلِ دانلودشده سالم نبود"),
    (re.compile(r"No matching distribution|pip install failed|pip_failed", re.I), "نصبِ بسته‌های پایتون انجام نشد (اینترنت یا آینه)"),
    (re.compile(r"cmd.*failed|command failed|probe|OptiX|CUDA|Cycles", re.I), "آزمونِ کارتِ گرافیک یا ابزار روی سرورِ پردازش نگذشت"),
)


def _fa(value) -> str:
    """رقم‌های لاتینِ یک عدد/متن را فارسی می‌کند. ورودی: هر چیز؛ خروجی: str."""
    return str(value).translate(_DIGITS)


def why_fa(error: str) -> str:
    """علتِ شکستِ نصب را (از متنِ انگلیسیِ گره) به یک عبارتِ کوتاهِ فارسی تبدیل می‌کند؛ ناشناخته ⇒ «» (جزئیات در صفحهٔ سرورها می‌ماند).

    ورودی: error (str|None)؛ خروجی: str. فقط می‌خواند.
    """
    text = str(error or "")
    for pattern, fa in WHY_RULES:
        if pattern.search(text):
            return fa
    return ""


def _state_of(raw: str) -> str:
    """وضعیتِ خامِ گره را به یکی از «failed | installing | waiting» می‌رساند (ناشناخته ⇒ waiting)."""
    raw = str(raw or "").lower()
    if raw == "failed":
        return "failed"
    if raw in ("installing", "checking", "running"):
        return "installing"
    return "waiting"


def blocker(node, kind: str) -> dict | None:
    """آنچه مانعِ اجرای نوعِ کارِ `kind` روی این گره است، یا None (مانعی نیست / گره آن را نمی‌شناسد).

    دو منبع: `caps["bootstrap"]["blocked_kinds"][kind]` («feature: state»)، و برای `motion.render` وضعیتِ `caps["motion"]` وقتی `ready` نیست.
    خروجی: {"feature", "title" (فارسی)، "state" (failed|installing|waiting)، "why" (فارسی)، "detail" (متنِ فنیِ کوتاه)، "progress" (۰..۱)، "node"}.
    فقط می‌خواند؛ عاملِ قدیمی که این کلیدها را نمی‌فرستد ⇒ None.
    """
    caps = getattr(node, "capabilities", None) or {}
    name = getattr(node, "name", "")
    if kind == "motion.render":
        m = caps.get("motion")
        if isinstance(m, dict) and m.get("state") not in (None, "", "ready", "disabled"):      # «disabled»: گره عمداً موشن ندارد؛ نصبی در جریان نیست
            err = str(m.get("error") or "")
            return {"feature": "motion", "title": "ابزارِ رندرِ موشن (Node.js، بستهٔ Remotion و مرورگر)", "state": _state_of(m.get("state")),
                    "why": why_fa(err) or ("آزمونِ رندرِ کوچک روی سرورِ پردازش نگذشت" if m.get("step") == "test" else ""),
                    "detail": err[:160], "progress": float(m.get("progress") or 0), "node": name}
        return None
    boot = caps.get("bootstrap")
    blocked = boot.get("blocked_kinds") if isinstance(boot, dict) else None
    if not isinstance(blocked, dict) or kind not in blocked:
        return None
    feature, _, raw_state = str(blocked[kind]).partition(":")
    feature, raw_state = feature.strip(), raw_state.strip()      # «blender-3d: installing» ⇒ («blender-3d»، «installing»)
    feats = boot.get("features") if isinstance(boot.get("features"), dict) else {}
    f = feats.get(feature) if isinstance(feats.get(feature), dict) else {}
    fa = (bootstrap_fa.translate({"features": {feature: f}}) or {}).get("features", {}).get(feature, f) if f else {}
    item = next((i for i in (fa.get("items") or []) if i.get("state") in ("failed", "installing", "waiting")), {})
    err = str((f.get("items") and next((i.get("error") for i in f["items"] if i.get("state") == "failed" and i.get("error")), "")) or "")
    return {"feature": feature, "title": str(fa.get("title") or f.get("title") or feature), "state": _state_of(f.get("state") or raw_state),
            "why": why_fa(err), "detail": (err or str(item.get("detail") or ""))[:160], "progress": float(item.get("progress") or 0), "node": name}


def _title(b: dict) -> str:
    """عنوانِ فارسیِ ویژگی برای جمله. ورودی: خروجیِ blocker؛ خروجی: str."""
    return "«%s»" % b["title"]


def sentence(b: dict, offline: bool = False) -> str:
    """از خروجیِ `blocker` جملهٔ فارسیِ «چرا منتظر است» می‌سازد.

    offline=True ⇒ گره خاموش است و این «آخرین گزارش» است؛ جمله می‌گوید با روشن‌شدن خودش ادامه می‌دهد.
    ورودی: b (dict)، offline (bool)؛ خروجی: str.
    """
    where = " روی سرورِ پردازشِ «%s»" % b["node"] if b.get("node") else " روی سرورِ پردازش"
    if b["state"] == "failed":
        why = (" (%s)" % b["why"]) if b.get("why") else ""
        if offline:
            tail = "؛ با روشن‌شدنِ سرور خودش دوباره تلاش می‌کند"
        elif b.get("feature") == "motion":           # نصب‌کنندهٔ موشن آهنگِ خودش را دارد (processing/motion_jobs.RETRY_WAITS: ۲، ۵، ۱۵، ۳۰ دقیقه)
            tail = "؛ خودش چند دقیقهٔ دیگر دوباره تلاش می‌کند (حداکثر هر نیم ساعت)"
        else:                                         # bootstrap: ۱۰/۳۰/۹۰/۲۴۰ دقیقه و بعد هر ۴ ساعت؛ دکمهٔ «تلاش دوباره» = دستورِ bootstrap
            tail = "؛ خودش دوباره تلاش می‌کند (ده دقیقه تا چهار ساعت بعد، یا همین حالا با «تلاش دوباره» در صفحهٔ سرورها)"
        return "نصبِ خودکارِ %s%s ناموفق بود%s%s" % (_title(b), where, why, tail)
    if b["state"] == "installing":
        pct = int(round(b.get("progress", 0) * 100))
        return "%s%s در حالِ نصبِ خودکار است%s؛ پس از پایانِ نصب کار شروع می‌شود" % (_title(b), where, (" (%s٪)" % _fa(pct)) if pct > 0 else "")
    more = (" (%s)" % b["detail"]) if b.get("detail") else ""
    return "نصبِ خودکارِ %s%s منتظرِ پیش‌نیاز یا بازهٔ دانلود است%s" % (_title(b), where, more)


def reason_for(kind: str, nodes) -> str:
    """وقتی همهٔ گره‌های آنلاینِ توانا برای این نوع «نصب‌نشده» اند: جملهٔ کاملِ «در صف — …» برای اولین گره‌ای که مانعش معلوم است؛ وگرنه «».

    ورودی: kind، nodes (گره‌های آنلاین)؛ خروجی: str.
    """
    for n in nodes:
        b = blocker(n, kind)
        if b:
            return "در صف — " + sentence(b)
    return ""


def offline_note(kind: str, nodes) -> str:
    """یادداشتِ کوتاه برای وقتی هیچ گره‌ای روشن نیست ولی آخرین گزارشِ یک گره می‌گوید نصبِ لازم ناتمام بود («» اگر چنین چیزی نیست).

    تازه‌ترین گرهٔ فعال که مانعی دارد انتخاب می‌شود. خروجی با «؛ » شروع می‌شود تا به متنِ «منتظرِ روشن شدنِ سرورِ پردازش» بچسبد.
    ورودی: kind، nodes (همهٔ گره‌ها)؛ خروجی: str.
    """
    best = None
    def seen(x) -> float:
        """زمانِ آخرین حضورِ گره به‌صورتِ عدد (هرگز دیده نشده ⇒ ۰)."""
        return x.last_seen.timestamp() if getattr(x, "last_seen", None) else 0.0

    for n in sorted((n for n in nodes if getattr(n, "enabled", True)), key=seen, reverse=True):
        b = blocker(n, kind)
        if b:
            best = b
            break
    return ("؛ آخرین گزارشِ سرور: " + sentence(best, offline=True)) if best else ""
