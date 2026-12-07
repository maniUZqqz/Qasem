# -*- coding: utf-8 -*-
"""«کارهایی که فقط خودِ مالک می‌تواند بکند» — در پنل (ابزارها ⇒ سرورهای پردازش ⇒ آزمونِ خودکار) روشن و زنده، نه فقط در یک فایل.

هدفِ این دور: مالک سرورِ پردازش را به‌روز و روشن می‌کند و همه‌چیز خودش کار می‌کند. چیزهایی که هیچ کدی نمی‌تواند به‌جای مالک انجام دهد
(حساب، اعتبار، مجوز، تأییدِ واقعیت‌های برند) اینجا یک‌جا و با وضعیتِ زنده فهرست می‌شوند:

    state = ok      خودش (از روی داده‌های زنده) معلوم است که انجام شده
            todo    هنوز مانده؛ ``how`` می‌گوید دقیقاً چه کنید
            wait    منتظرِ تأییدِ مالک (تصمیم یا حساب)؛ با تیکِ «انجام شد» بسته می‌شود
            unknown هنوز داده‌ای نیست (مثلاً گره هنوز روشن نشده)

وضعیتِ «تیکِ مالک» در ``NM_DATA_DIR/owner-steps.json`` می‌ماند (فایل؛ بدونِ مهاجرت).

کارهای مخصوصِ هر نصب (مثلاً «تأییدِ قیمت‌ها و ادعاهای یک برندِ مشخص») دیگر در کد نیستند (۱۴۰۵/۰۹/۱۶): هر نصب آن‌ها را در
``NM_DATA_DIR/owner-steps-extra.json`` می‌نویسد — فهرستی از ``{"key", "title", "detail", "how", "decision"}`` — و همین‌جا کنارِ کارهای عمومی نشان داده می‌شود.
رقم‌های لاتینِ متنِ دیده‌شده در خروجی فارسی می‌شود.
هر بررسیِ زنده با try/except می‌گذرد: خرابیِ یکی بقیه را نمی‌اندازد.
"""
# ── نقشهٔ فایل (خودکار؛ با تغییرِ ساختار به‌روز کنید) ──
# اجزای اصلی: set_mark، custom_steps، definitions، build
# وابسته به: compute.digits، compute.models، projects.builder، projects.builder.c21st، services.ai، services.ai.status
# توسط: compute.tonight، compute.views_platform
# آزمون‌ها: compute.tests_gaps_goal
from __future__ import annotations

import json
import logging
import os
import time
from pathlib import Path

from django.conf import settings
from django.utils import timezone

from .digits import prose_digits

logger = logging.getLogger(__name__)

TERMINAL = ("ok",)


def _path() -> Path:
    """مسیرِ فایلِ owner-steps.json در NM_DATA_DIR.
    خروجی: Path.
    برمی‌گرداند: Path (settings.NM_DATA_DIR) / 'owner-steps.json'
    """
    return Path(settings.NM_DATA_DIR) / "owner-steps.json"


def _marks() -> dict:
    """علامت‌های «انجام شد»ِ مالک را از فایل می‌خواند؛ خطا ⇒ {}.
    خروجی: dict.
    فراخوانی‌ها: read_text، _path.
    """
    try:
        d = json.loads(_path().read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def set_mark(key: str, done: bool) -> dict:
    """یک کارِ مالک را «انجام‌شده/نشده» علامت می‌زند؛ کلیدِ ناشناخته ⇒ خطا.
    ورودی: key: str، done: bool؛ خروجی: dict.
    اثر: نوشتن/حذفِ فایل یا پوشه؛ خطا: KeyError؛ فراخوانی‌ها: _marks، _path، tmp.write_text،
    KeyError، definitions.
    """
    if key not in {s["key"] for s in definitions()}:
        raise KeyError(key)
    m = _marks()
    if done:
        m[key] = {"at": timezone.now().isoformat(timespec="seconds")}
    else:
        m.pop(key, None)
    p = _path()
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(m, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, p)
    return m


# ───────────────────────────── بررسی‌های زنده (هرکدام ⇒ (state, detail))

def _latest_selftest(key: str):
    """آخرین نتیجهٔ آزمونِ خودکارِ key روی هر گره (با زمان) برای تشخیصِ وضعِ کار.
    ورودی: key: str؛ خروجی: tuple (2 مقدار).
    مدل‌ها: ComputeNode، SelfTestResult.
    """
    from .models import ComputeNode, SelfTestResult

    nodes = list(ComputeNode.objects.filter(enabled=True).order_by("-last_seen"))
    node = next((n for n in nodes if n.online), nodes[0] if nodes else None)       # سرورِ روشن اول (دو سرور ⇒ آن که کار می‌کند)
    if node is None:
        return None, None
    r = SelfTestResult.objects.filter(run__node=node, key=key).order_by("-run_id").first()
    return node, r


def _age_text(last_seen) -> str:
    """«۳۰ ساعت» / «۲ روز» / «۱۵ دقیقه» از آخرین ضربان (رقمِ فارسی)؛ نامعلوم ⇒ «نامعلوم».
    ورودی: last_seen (datetime | None)؛ خروجی: str.
    """
    if not last_seen:
        return "نامعلوم"
    secs = max(0, int((timezone.now() - last_seen).total_seconds()))
    if secs >= 2 * 86400:
        n, unit = secs // 86400, "روز"
    elif secs >= 3600:
        n, unit = secs // 3600, "ساعت"
    else:
        n, unit = max(1, secs // 60), "دقیقه"
    return prose_digits("%d %s" % (n, unit))


def _live_node():
    """وضعِ «سرورهای پردازش» (همهٔ سرورهای فعال، نه فقط یکی): هر کدام روشن باشد کافی است؛ خاموش‌ها فقط گزارش می‌شوند.
    خروجی: tuple (وضع، متن).
    مدل‌ها: ComputeNode.
    """
    from .models import ComputeNode

    nodes = list(ComputeNode.objects.filter(enabled=True, last_seen__isnull=False).order_by("-last_seen"))
    if not nodes:
        return "unknown", "هنوز هیچ سرورِ پردازشی ثبت نشده است."
    online = [n for n in nodes if n.online]
    off = [n for n in nodes if not n.online]
    if online:
        text = "؛ ".join("«%s» روشن است (نسخهٔ عامل %s)" % (n.name, prose_digits(str((n.capabilities or {}).get("agent") or "؟"))) for n in online) + "."
        if off:
            text += " (%s خاموش است، ولی تا وقتی یکی روشن است کارها منتظر نمی‌مانند.)" % "، ".join("«%s»" % n.name for n in off)
        return "ok", text
    names = "، ".join("«%s» (از %s پیش)" % (n.name, _age_text(n.last_seen)) for n in off)
    return "todo", "%s خاموش است؛ هر کدام را روشن کنید کافی است (همه‌چیز خودش بالا می‌آید و آزمایش می‌شود)." % names


def _instai_auto() -> bool:
    """عاملِ گره «همسایهٔ InstAI» (processing/instai_jobs.py) را دارد؟ آن‌گاه خودش پوشه را پیدا، به‌روز و روشن می‌کند."""
    try:
        return (Path(settings.BASE_DIR).parent / "processing" / "instai_jobs.py").is_file()
    except Exception:  # noqa: BLE001
        return False


_INSTAI_ZIP = ("ZIPِ شاخهٔ main از github.com/maniUZqqz/Instai را بگیرید، data و models و tools و فایلِ .env را از پوشهٔ قدیمی رویش کپی کنید و START.bat را بزنید. "
               "از آن به بعد خودش به‌روز می‌شود و با ورود به ویندوز بالا می‌آید.")


def _instai():
    """InstAI را (اگر عاملِ گره همسایه‌اش را داشته باشد) خودِ عامل پیدا، به‌روز و روشن می‌کند؛ آزمونِ «instai» از گزارشِ ضربان می‌خواند.
    بدونِ آن عامل، همان یک بار ZIPِ تازه کارِ دستیِ مالک می‌ماند."""
    if not _instai_auto():
        return "todo", "عاملِ سرورِ پردازش هنوز InstAI را خودکار به‌روز نمی‌کند؛ پوشه را یک بار دستی با ZIPِ تازه عوض کنید."
    node, r = _latest_selftest("instai")
    if r is None:
        return "unknown", "آزمونِ InstAI هنوز اجرا نشده (با روشن‌شدنِ سرورِ پردازش خودکار اجرا می‌شود)."
    if r.state == "PASSED":
        return "ok", r.detail or "InstAI روشن و به‌روز است."
    if r.state in ("PENDING", "WAITING", "QUEUED", "RUNNING"):
        return "wait", r.detail or "InstAI در حالِ به‌روزرسانی یا بالا آمدن است؛ خودش تمام می‌کند."
    return "todo", r.detail or "InstAI به توجهِ شما نیاز دارد."


def _abagram():
    """وضعِ کارِ مالک «اباگرام» از آخرین آزمونِ ig_scrape؛ برمی‌گرداند (وضع، متن).
    خروجی: tuple (2 مقدار).
    فراخوانی‌ها: _latest_selftest.
    """
    node, r = _latest_selftest("ig_scrape")
    if r is None:
        return "unknown", "آزمونِ خوانندهٔ اینستاگرام هنوز اجرا نشده."
    if r.state == "PASSED":
        return "ok", r.detail or "خوانندهٔ اینستاگرام کار می‌کند."
    return "todo", r.detail or "خوانندهٔ اینستاگرام نیاز به ورود و پراکسی دارد."


def _metis():
    """وضعِ کارِ مالک «Metis» (اعتبار/کلید)؛ برمی‌گرداند (وضع، متن).
    خروجی: tuple (2 مقدار).
    فراخوانی‌ها: ai_status.snapshot.
    """
    try:
        from services.ai import status as ai_status

        snap = ai_status.snapshot()
    except Exception as exc:  # noqa: BLE001
        return "unknown", "وضعِ هوش مصنوعی خوانده نشد (%s)." % exc.__class__.__name__
    metis = (snap.get("providers") or {}).get("metis") if isinstance(snap.get("providers"), dict) else None
    text = json.dumps(snap, ensure_ascii=False)
    if metis and (metis.get("state") in ("ok", "healthy") or metis.get("ok") is True):
        return "ok", "متیس جواب می‌دهد."
    if "402" in text or "no_credit" in text or "اعتبار" in text:
        return "todo", "اعتبارِ متیس تمام شده (۴۰۲). تا شارژ نشود فقط هوشِ مصنوعیِ روی سرورِ پردازش کار می‌کند؛ درخواست‌های ساخت در صف می‌مانند و با برگشتنِ AI خودکار اجرا می‌شوند."
    return "unknown", "وضعِ متیس معلوم نیست؛ «تنظیماتِ هوش مصنوعی ⇒ آزمونِ اتصال» را بزنید."


def _c21st_key():
    """وضعِ کارِ مالک «کلیدِ 21st.dev»؛ برمی‌گرداند (وضع، متن).
    خروجی: tuple (2 مقدار).
    فراخوانی‌ها: c21st.key_status، c21st.load.
    """
    try:
        from apps.projects.builder import c21st

        ks = c21st.key_status()
        n = len(c21st.load())
    except Exception as exc:  # noqa: BLE001
        return "unknown", "کاتالوگِ 21st.dev خوانده نشد (%s)." % exc.__class__.__name__
    if ks["has_key"]:
        return "ok", prose_digits("کلید ثبت است؛ سهمِ امروز %d از %d. کاتالوگ %d قطعه دارد." % (ks["left_today"], ks["limit"], n))
    return "wait", prose_digits("فهرستِ 21st.dev (%d قطعه) بی‌کلید کار می‌کند؛ برای گرفتنِ «کدِ» قطعه‌ها کلیدِ رایگانِ 21st.dev/mcp لازم است (۲ قطعه در روز)." % n)


def _remotion():
    """وضعِ کارِ مالک «Remotion» (مجوز برای شرکت‌های بزرگ)؛ همیشه «منتظرِ مالک».
    خروجی: tuple (2 مقدار).
    """
    return "wait", ("«استودیوی موشن» با Remotion ساخته می‌شود؛ برای شرکت‌های بزرگ‌تر از سه نفر مجوزِ تجاریِ Remotion لازم است. اگر کسب‌وکارتان کوچک‌تر است یا مجوز دارید تیک بزنید.")


def _extra_path() -> Path:
    """مسیرِ فایلِ کارهای مخصوصِ این نصب: NM_DATA_DIR/owner-steps-extra.json.
    خروجی: Path.
    """
    return Path(settings.NM_DATA_DIR) / "owner-steps-extra.json"


def custom_steps() -> list[dict]:
    """کارهای مخصوصِ این نصب (مثلاً تأییدِ واقعیت‌های یک برند) را از فایلِ داده می‌خواند؛ نبودنِ فایل یا خرابیِ آن ⇒ [] (هرگز خطا نمی‌دهد).

    قالبِ فایل: فهرستی از ``{"key": "یکتا", "title": "...", "detail": "وضعِ فعلی", "how": "چه کنید", "decision": true}``؛
    ``decision`` (پیش‌فرض true) یعنی با تیکِ مالک بسته می‌شود. کلیدِ تکراری یا کلیدی که با کارهای عمومی یکی است نادیده گرفته می‌شود.
    خروجی: list[dict] به شکلِ ``definitions()`` (با ``live`` که ("wait", detail) می‌دهد).
    """
    try:
        data = json.loads(_extra_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    if not isinstance(data, list):
        return []
    taken = {"node_on", "instai_fresh", "ig_login", "metis_credit", "c21st_key", "remotion_licence"}
    out = []
    for item in data:
        if not isinstance(item, dict):
            continue
        key = str(item.get("key") or "").strip()[:60]
        title = str(item.get("title") or "").strip()[:200]
        if not key or not title or key in taken:
            continue
        taken.add(key)
        detail = str(item.get("detail") or "")[:600]
        out.append({"key": key, "title": title, "decision": item.get("decision", True) is not False,
                    "live": (lambda d=detail: ("wait", d)), "how": str(item.get("how") or "")[:600]})
    return out


def definitions() -> list[dict]:
    """فهرستِ ثابتِ کارها؛ ``live`` تابعِ بررسیِ زنده (یا None)."""
    auto = _instai_auto()
    return [
        {"key": "node_on", "title": "روشن‌کردنِ سرورِ پردازش (کامپیوترِ گرافیکی)", "live": _live_node,
         "how": "کامپیوترِ گرافیکی را روشن کنید؛ برنامه خودش به‌روز و بالا می‌آید، نیازمندی‌ها نصب می‌شوند و آزمونِ خودکار اجرا می‌شود؛ کارهای منتظر خودشان اجرا می‌شوند."},
        {"key": "instai_fresh", "live": _instai,
         "title": ("InstAI: به‌روز و روشن‌شدنِ خودکار (فقط اگر آزمون خطا داد، یک بار ZIPِ تازه)" if auto else "InstAI: یک بار پوشه را با ZIPِ تازه عوض کنید"),
         "how": (("کارِ دستی لازم نیست: عاملِ سرورِ پردازش پوشهٔ InstAI را پیدا می‌کند، اگر قدیمی بود با به‌روزرسانِ خودِ InstAI از GitHub به‌روزش می‌کند و روشنش می‌کند. "
                  "فقط اگر این ردیف «خطا» نشان داد (مثلاً پوشه پیدا نشد): ") if auto else "") + _INSTAI_ZIP},
        {"key": "ig_login", "title": "اینستاگرام: ورود با حسابِ خودتان و پراکسیِ VPN در Abagram", "live": _abagram,
         "how": "«Open-Abagram.bat» را باز کنید، یک بار با حسابِ خودتان وارد شوید و در تنظیمات پراکسیِ VPN را بگذارید (خودِ برنامه این را برای شما نمی‌تواند)."},
        {"key": "metis_credit", "title": "اعتبارِ متیس (هوش مصنوعیِ ابری)", "live": _metis,
         "how": "حسابِ متیس را شارژ کنید؛ یا فقط با مدل‌های روی کارت کار کنید (درخواست‌های ساخت تا آن موقع در صف می‌مانند)."},
        {"key": "c21st_key", "decision": True, "title": "21st.dev: کلیدِ API برای گرفتنِ کدِ قطعه‌ها (اختیاری)", "live": _c21st_key,
         "how": "در سایت‌ساز ⇒ قطعه‌ها ⇒ «کاتالوگِ 21st.dev» ⇒ «کلیدِ API» کلیدِ رایگانِ 21st.dev/mcp را بچسبانید."},
        {"key": "remotion_licence", "decision": True, "title": "Remotion: تأییدِ مجوز", "live": _remotion,
         "how": "از remotion.dev/license ببینید به کسب‌وکارِ شما مجوزِ رایگان می‌رسد یا تجاری لازم است."},
        *custom_steps(),
    ]


def build() -> dict:
    """فهرستِ «کارهایی که فقط مالک می‌تواند بکند» با وضعِ هر کار و علامتِ انجام‌شدنش را می‌سازد.
    خروجی: dict.
    فراخوانی‌ها: _marks، definitions، logger.exception.
    """
    marks = _marks()
    rows = []
    for d in definitions():
        try:
            state, detail = d["live"]()
        except Exception as exc:  # noqa: BLE001
            logger.exception("owner step %s failed", d["key"])
            state, detail = "unknown", "بررسی نشد (%s)." % exc.__class__.__name__
        mark = marks.get(d["key"])
        if d.get("decision") and mark and state == "wait":
            state = "ok"                                   # تصمیم/تأییدِ مالک؛ داده‌ای نیست که زنده بسنجیم
        rows.append({"key": d["key"], "title": prose_digits(d["title"]), "state": state, "detail": prose_digits(detail), "how": prose_digits(d["how"]),
                     "marked": bool(mark), "marked_at": (mark or {}).get("at", ""), "markable": bool(d.get("decision"))})
    open_n = sum(1 for r in rows if r["state"] in ("todo", "wait"))
    return {"steps": rows, "open": open_n, "total": len(rows), "checked_at": timezone.now().isoformat(timespec="seconds")}
