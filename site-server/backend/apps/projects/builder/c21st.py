# -*- coding: utf-8 -*-
"""کاتالوگِ 21st.dev برای سایت‌ساز: خزیدنِ فهرستِ عمومی (نه کد)، جست‌وجو، «الهام برای AI»، و گرفتنِ کد فقط با کلیدِ API ِ خودِ مالک.

چه چیزی مجاز است و چه چیزی نه (از robots.txt و llms.txt ِ خودِ 21st.dev، ۱۴۰۵/۰۸/۲۳):

* ``Content-Signal: ai-train=no, search=yes, ai-input=yes`` و ``Allow: /`` ⇒ صفحه‌های ``.md`` ِ دسته‌ها و قطعه‌ها را برای «جست‌وجو» و
  «ورودیِ هوش مصنوعی» می‌شود خواند؛ آموزشِ مدل (train) نه. ما فقط فهرست می‌سازیم و هرگز کتابخانه را به مدل نمی‌دهیم.
* ``Disallow: /r/`` برای خزنده‌ها ⇒ کدِ قطعه (ریجیستری) را **نمی‌خزیم**؛ فقط با کلیدِ API ِ مالک و از راهِ رسمیِ نصب (``x-api-key``) و در سقفِ روزانهٔ
  حسابِ رایگان (۲ قطعه در روز) گرفته می‌شود.
* هر قطعه مجوزِ خودش را دارد؛ فقط مجوزهای آزاد (MIT، Apache-2.0، BSD، ISC، CC0، Unlicense) ``usable`` ‌اند؛ بقیه (و «no-license») فقط برای دیدن‌اند.

داده زیرِ ``NM_DATA_DIR/c21st/`` است (فایل، بدونِ مهاجرت): ``catalog.json`` ، ``crawl.json`` (وضعیتِ خزش، قابلِ ازسرگیری)، ``code/`` ، ``key`` (فقط برای مالک)،
``quota.json``. هیچ کلیدی در پاسخ یا لاگ نمی‌آید.

حالتِ AI: ``ai_context.build(..., refs21=[...])`` حداکثر ۳ قطعه را به‌صورتِ «الهام» (عنوان، خلاصه، برچسب، وابستگی، مجوز و — اگر کدش گرفته شده — یک برشِ
کوتاه) به مدل می‌دهد، زیرِ همان سقفِ ۹۰۰۰ نویسه؛ مدل باید با HTML/CSSِ ساده و کلاس‌های خودمان بنویسد، نه React.
حالتِ دستی: «نزدیک‌ترین قطعهٔ ما» (``nearest_components``) را به بوم اضافه می‌کند.
"""
from __future__ import annotations

import json
import logging
import os
import re
import threading
import time
from pathlib import Path
from urllib.parse import quote, urlsplit

from django.conf import settings

from services import safenet

logger = logging.getLogger(__name__)

BASE = "https://21st.dev"
MAX_PER_CATEGORY = 60                    # ‏«Showing the first 60» ِ خودِ صفحه
DELAY = 1.2                              # ثانیه بینِ دو درخواست (مؤدبانه)
MAX_CODE_CHARS = 60_000
EXCERPT_CHARS = 900
MAX_AI_REFS = 3
DAILY_LIMIT_DEFAULT = 2                  # حسابِ رایگانِ 21st.dev
PERMISSIVE = {"mit", "mit-0", "apache-2.0", "apache 2.0", "bsd", "bsd-2-clause", "bsd-3-clause", "isc", "0bsd", "unlicense", "cc0", "cc0-1.0"}

#: دسته‌های 21st.dev (از llms.txt) ⇒ (برچسبِ فارسی، دسته‌ی نزدیک در قطعه‌های خودمان یا '')؛ ترتیب = اولویتِ خزش برای سایتِ فروشگاهی
CATEGORIES: dict[str, tuple[str, str]] = {
    "hero": ("سربرگِ بزرگ", "hero"), "features": ("ویژگی‌ها", "features"), "cta": ("دعوت به اقدام", "cta"), "pricing-section": ("قیمت", "pricing"),
    "testimonials": ("نظرها", "testimonials"), "navigation": ("منوی بالا", "navbar"), "footer": ("پابرگ", "footer"), "card": ("کارت", "cards"),
    "accordion": ("پرسش‌های پرتکرار", "faq"), "marquee": ("نوارِ متحرک", "gallery"), "landing-page": ("صفحهٔ فرود", "steps"), "background": ("پس‌زمینه", "hero"),
    "text-animation": ("متنِ متحرک", "hero"), "carousel": ("اسلایدر", "gallery"), "animated": ("متحرک", ""), "tabs": ("تب", "features"), "button": ("دکمه", "cta"),
    "badge": ("نشان", ""), "form": ("فرم", "cta"), "search": ("جست‌وجو", ""), "avatar": ("آواتار", "testimonials"), "notification": ("اعلان", ""),
    "dialog": ("پنجرهٔ باز‌شو", ""), "ai-chat": ("گفت‌وگوی AI", ""), "login": ("ورود", ""), "dashboard": ("داشبورد", ""), "table": ("جدول", ""),
    "sidebar": ("نوارِ کناری", ""), "tooltip": ("راهنمای شناور", ""), "chart": ("نمودار", ""),
}


class CatalogError(RuntimeError):
    """پیامِ فارسیِ قابلِ نمایش."""


# ───────────────────────────── ذخیره

_lock = threading.Lock()
_cache: dict = {"mtime": 0.0, "rows": []}


def root() -> Path:
    """پوشهٔ ریشهٔ دادهٔ کاتالوگِ 21st (NM_DATA_DIR/c21st) را برمی‌گرداند.

    خروجی: Path.
    اثر جانبی: نوشتن/تغییرِ فایل یا پوشه.
    """
    p = Path(settings.NM_DATA_DIR) / "c21st"
    p.mkdir(parents=True, exist_ok=True)
    return p


def _atomic(path: Path, text: str, mode: int | None = None) -> None:
    """فایل را اتمیک می‌نویسد (ابتدا .tmp، سپس جایگزینی)؛ mode اختیاری.

    ورودی: path, text, mode=None؛ خروجی: None.
    اثر جانبی: نوشتن/تغییرِ فایل یا پوشه.
    """
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    if mode is not None:
        try:
            os.chmod(tmp, mode)
        except OSError:
            pass
    tmp.replace(path)


#: نوشتارِ یکدستِ مجوز (کاتالوگ «mit» و «MIT» و «apache-2.0» و «Apache-2.0» را قاطی می‌نوشت)؛ کلیدِ پایین‌حروف ⇒ نامِ استاندارد
_LIC_CANON = {"mit": "MIT", "mit-0": "MIT-0", "apache-2.0": "Apache-2.0", "apache-2": "Apache-2.0", "apache2": "Apache-2.0", "apache-license-2.0": "Apache-2.0",
              "bsd-2-clause": "BSD-2-Clause", "bsd-3-clause": "BSD-3-Clause", "bsd": "BSD", "isc": "ISC", "0bsd": "0BSD", "unlicense": "Unlicense", "cc0": "CC0-1.0", "cc0-1.0": "CC0-1.0",
              "agpl-3.0": "AGPL-3.0", "mpl-2.0": "MPL-2.0", "no-license": "no-license", "unknown": "unknown"}
_MIT_WITH_NAME = re.compile(r"^mit(?:[\s-]license)?,?\s+copyright\b", re.I)          # «MIT License, Copyright (c) 2026 ozzy» = MIT (نه «MIT + Commons Clause»: آن محدودکننده است)


def canon_license(lic) -> str:
    """مجوز ⇒ نوشتارِ یکدست (MIT، Apache-2.0، MIT-0 …)؛ ناشناخته دست‌نخورده."""
    s = str(lic or "").strip()
    if not s:
        return s
    key = re.sub(r"[\s_]+", "-", s.lower())
    if key in _LIC_CANON:
        return _LIC_CANON[key]
    if _MIT_WITH_NAME.match(s):
        return "MIT"
    return s


def reconcile(rows: list[dict]) -> list[dict]:
    """نوشتارِ مجوز یکدست می‌شود و ``usable`` با خودِ مجوز می‌خواند (۱۲ قطعهٔ MIT-0 «غیرقابلِ استفاده» مانده بود چون پرچم پیش از افزودنِ MIT-0 به PERMISSIVE نوشته شده بود).
    فقط ردیفی که جزئیاتش خوانده شده (``detail``) روا می‌شود؛ مجوزِ غیرآزاد هرگز usable نمی‌ماند."""
    for r in rows:
        lic = canon_license(r.get("license"))
        if lic and lic != r.get("license"):
            r["license"] = lic
        if r.get("detail") and lic:
            ok = is_permissive(lic)
            if ok != bool(r.get("usable")):
                r["usable"] = ok
    return rows


def load() -> list[dict]:
    """بارگذاری (متدِ «load»)

    خروجی: list[dict].
    فراخوانی می‌کند: root, reconcile.
    """
    p = root() / "catalog.json"
    try:
        m = p.stat().st_mtime
    except OSError:
        return []
    if _cache["mtime"] != m or _cache.get("path") != str(p):
        try:
            _cache.update(mtime=m, rows=reconcile(json.loads(p.read_text(encoding="utf-8"))), path=str(p))
        except (OSError, ValueError):
            return []
    return _cache["rows"]


def save(rows: list[dict]) -> None:
    """ذخیره (متدِ «save»)

    ورودی: rows؛ خروجی: None.
    فراخوانی می‌کند: _atomic, root.
    """
    with _lock:
        _atomic(root() / "catalog.json", json.dumps(rows, ensure_ascii=False, separators=(",", ":")))
        _cache["mtime"] = 0.0


def by_id(cid: str) -> dict | None:
    """شناسهٔ «by»

    ورودی: cid؛ خروجی: dict | None.
    فراخوانی می‌کند: load.
    """
    return next((r for r in load() if r["id"] == cid), None)


# ───────────────────────────── تجزیهٔ صفحه‌های .md

_ENTRY = re.compile(r"^- \[(?P<title>[^\]]+)\]\((?P<url>https://21st\.dev/@[^)\s]+?)(?:\.md)?\)(?:\s+—\s+by\s+(?P<author>.+))?$", re.M)


def entry_id(url: str) -> str:
    """https://21st.dev/@ppramanik62/components/accordion(/variant) ⇒ ppramanik62/accordion(/variant)"""
    m = re.match(r"^https://21st\.dev/@([^/]+)/components/([^/?#]+)(?:/([^/?#]+))?", url)
    if not m:
        return ""
    return "/".join(p for p in (m.group(1), m.group(2), m.group(3)) if p)


def parse_category_md(md: str) -> list[dict]:
    """تجزیهٔ «category md»

    ورودی: md؛ خروجی: list[dict].
    فراخوانی می‌کند: entry_id.
    فراخوانی‌شده از: همین فایل: crawl؛ فایل‌های دیگر: projects/builder/c21_crawl.py؛ آزمون‌ها.
    """
    out = []
    for m in _ENTRY.finditer(md or ""):
        cid = entry_id(m.group("url"))
        if cid:
            out.append({"id": cid, "title": m.group("title").strip()[:120], "author_name": (m.group("author") or "").strip()[:80]})
    return out


def _field(md: str, name: str) -> str:
    """مقدارِ فیلدِ «- name: …» را از متنِ markdown برمی‌گرداند.

    ورودی: md, name؛ خروجی: str.
    """
    m = re.search(r"^- %s:\s*(.+)$" % re.escape(name), md, re.M)
    return m.group(1).strip() if m else ""


def link_text(s: str) -> str:
    """«[Spectrum UI](https://21st.dev/@…/library/spectrum-ui)» ⇒ «Spectrum UI» (در کارت‌ها نباید مارک‌داونِ خام دیده شود)."""
    s = (s or "").strip()
    m = re.match(r"^\[([^\]]+)\]\([^)]*\)\s*$", s) or re.match(r"^\[([^\]]+)\]", s)
    return m.group(1).strip() if m else s


def parse_component_md(md: str) -> dict:
    """تجزیهٔ «component md»

    ورودی: md؛ خروجی: dict.
    فراخوانی می‌کند: _field, link_text, canon_license.
    فراخوانی‌شده از: همین فایل: crawl؛ فایل‌های دیگر: projects/builder/c21_crawl.py,
    projects/builder/c21_node.py؛ آزمون‌ها.
    """
    title = re.search(r"^#\s+(.+)$", md or "", re.M)
    desc = re.search(r"^>\s+(.+)$", md or "", re.M)
    link = link_text
    lic = _field(md, "License")
    tags = [t.strip() for t in _field(md, "Tags").split(",") if t.strip()]
    deps = [t.strip() for t in _field(md, "npm dependencies").split(",") if t.strip()]
    return {"title": title.group(1).strip()[:120] if title else "", "description": desc.group(1).strip()[:260] if desc else "",
            "author_name": link(_field(md, "Author"))[:80], "library": link_text(_field(md, "Library"))[:80], "license": canon_license(lic)[:40],
            "tags": tags[:10], "deps": deps[:8]}


def is_permissive(lic: str) -> bool:
    """بررسیِ اینکه «permissive» (خروجی True/False)

    ورودی: lic؛ خروجی: bool.
    فراخوانی‌شده از: همین فایل: reconcile, effective_license, crawl؛ فایل‌های دیگر:
    projects/builder/c21_crawl.py, projects/builder/c21_node.py؛ آزمون‌ها.
    """
    s = (lic or "").strip().lower()
    return s in PERMISSIVE or s.startswith(("bsd", "apache"))


def _lic_norm(lic: str) -> str:
    """یکدست‌سازیِ «lic»

    ورودی: lic؛ خروجی: str.
    فراخوانی‌شده از: همین فایل: effective_license.
    """
    s = re.sub(r"[\s_]+", "-", (lic or "").strip().lower())
    return {"apache-2": "apache-2.0", "apache2": "apache-2.0", "apache-license-2.0": "apache-2.0", "cc0": "cc0-1.0", "bsd": "bsd-3-clause"}.get(s, s)


def effective_license(catalog_license: str, source_license: str = "") -> str:
    """مجوزی که نشان داده می‌شود (کارت، نشان، پیش‌نمایش، توضیحِ HTML) = مجوزِ فایلِ LICENSE ِ مخزنِ کد، وقتی آزاد است و با گفتهٔ کاتالوگ فرق دارد.

    بازبینیِ دورِ ۴: برای ۱۱ قطعهٔ Spectrum UI کاتالوگ «MIT» می‌گفت ولی مخزن Apache-2.0 است و توضیحِ داخلِ HTML «Apache-2.0» می‌نوشت؛ سه‌جا دو مجوز.
    منبعِ حقیقت همان مخزن است (آن را قطعه از آن گرفته‌ایم)؛ گفتهٔ کاتالوگ در ``license_catalog`` می‌ماند."""
    cat, src = (catalog_license or "").strip(), (source_license or "").strip()
    if src and is_permissive(src) and _lic_norm(src) != _lic_norm(cat):
        return src
    return cat or src


# ───────────────────────────── خزش (قابلِ ازسرگیری، مؤدبانه)

def _state_path() -> Path:
    """مسیرِ «state»

    خروجی: Path.
    فراخوانی می‌کند: root.
    فراخوانی‌شده از: همین فایل: crawl_state, _save_state.
    """
    return root() / "crawl.json"


def crawl_state() -> dict:
    """خزشِ «state»

    خروجی: dict.
    فراخوانی می‌کند: _state_path.
    فراخوانی‌شده از: همین فایل: is_running, crawl؛ فایل‌های دیگر: projects/c21st_api.py,
    projects/tasks.py, projects/builder/c21_crawl.py؛ آزمون‌ها.
    """
    try:
        return json.loads(_state_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


RUNNING_STALE_S = 600


def is_running(st: dict | None = None) -> bool:
    """نوبتِ خزش همین الان در کار است؟ (اگر کارگر وسطِ نوبت مرد، پس از ۱۰ دقیقه دیگر «در حالِ کار» حساب نمی‌شود.)"""
    st = crawl_state() if st is None else st
    return bool(st.get("running")) and time.time() - float(st.get("running_at") or 0) < RUNNING_STALE_S


def _save_state(st: dict) -> None:
    """ذخیرهٔ «state»

    ورودی: st؛ خروجی: None.
    فراخوانی می‌کند: _atomic, _state_path.
    """
    _atomic(_state_path(), json.dumps(st, ensure_ascii=False))


def _fetch_md(url: str, fetch) -> str:
    """دریافتِ «md»

    ورودی: url, fetch؛ خروجی: str.
    خطا: CatalogError.
    فراخوانی‌شده از: همین فایل: crawl.
    """
    try:
        res = fetch(url, max_bytes=400_000, accept="text/markdown,text/plain;q=0.9,*/*;q=0.1")
    except safenet.FetchError as exc:
        raise CatalogError(exc.message) from exc
    return res.text


def crawl(*, fetch=None, categories=None, detail_limit: int = 400, max_seconds: float = 240.0, delay: float = DELAY, sleep=time.sleep,
          clock=time.monotonic) -> dict:
    """یک «نوبت» از خزش: اول فهرستِ دسته‌ها (۶۰ تای اول هرکدام)، بعد جزئیاتِ قطعه‌ها (مجوز، برچسب، وابستگی) تا سقفِ زمان/تعداد.
    وضعیت در crawl.json می‌ماند؛ دوباره صدا زدن از همان‌جا ادامه می‌دهد. ⇒ {state, ...}"""
    get = fetch or safenet.get
    started = clock()
    st = crawl_state()
    if not st or st.get("finished"):
        st = {"started_at": _now(), "finished": False, "cats_done": [], "details_done": 0, "errors": [], "turns": 0}
    st["running"] = True
    st["running_at"] = time.time()
    st["turns"] = st.get("turns", 0) + 1
    _save_state(st)
    rows = {r["id"]: r for r in load()}
    cats = [c for c in (categories or list(CATEGORIES)) if c in CATEGORIES]
    errors = st.get("errors", [])[-20:]

    def out_of_time() -> bool:
        """آیا زمانِ مجازِ خزشِ این نوبت تمام شده است؟

        خروجی: bool.
        """
        return clock() - started > max_seconds

    for cat in cats:
        if cat in st["cats_done"]:
            continue
        if out_of_time():
            break
        try:
            md = _fetch_md(f"{BASE}/community/components/s/{quote(cat)}.md", get)
            for e in parse_category_md(md)[:MAX_PER_CATEGORY]:
                r = rows.setdefault(e["id"], {"id": e["id"], "title": e["title"], "author_name": e["author_name"], "cats": [], "detail": False})
                if cat not in r["cats"]:
                    r["cats"].append(cat)
            st["cats_done"].append(cat)
        except CatalogError as exc:
            errors.append(f"{cat}: {exc}")
        sleep(delay)
    todo = [r for r in rows.values() if not r.get("detail")]
    # اول قطعه‌هایی که در دسته‌های مهمِ سایتِ فروشگاهی‌اند
    prio = {c: i for i, c in enumerate(CATEGORIES)}
    todo.sort(key=lambda r: min((prio.get(c, 99) for c in r.get("cats", [])), default=99))
    done_now = 0
    for r in todo:
        if done_now >= detail_limit or out_of_time():
            break
        try:
            parts = r["id"].split("/")
            md = _fetch_md(f"{BASE}/@{parts[0]}/components/{'/'.join(parts[1:])}.md", get)
            d = parse_component_md(md)
            r.update({k: v for k, v in d.items() if v}, detail=True)
            r["usable"] = is_permissive(r.get("license", ""))
            r["url"] = f"{BASE}/@{parts[0]}/components/{'/'.join(parts[1:])}"
        except CatalogError as exc:
            r["detail"] = True                       # رد شد؛ دوباره و دوباره تلاش نکن
            r["usable"] = False
            errors.append(f"{r['id']}: {exc}")
        done_now += 1
        st["details_done"] = st.get("details_done", 0) + 1
        sleep(delay)
    save(sorted(rows.values(), key=lambda r: r["id"]))
    remaining = sum(1 for r in rows.values() if not r.get("detail")) + sum(1 for c in cats if c not in st["cats_done"])
    st.update(running=False, errors=errors[-20:], updated_at=_now(), total=len(rows), remaining=remaining, finished=remaining == 0)
    if st["finished"]:
        st["finished_at"] = _now()
    _save_state(st)
    return st


def _now() -> str:
    """زمانِ فعلی را به‌صورتِ ISO متنی برمی‌گرداند.

    خروجی: str.
    """
    from django.utils import timezone

    return timezone.now().isoformat(timespec="seconds")


# ───────────────────────────── جست‌وجو

def _words(text: str) -> set[str]:
    """واژه‌های (فارسی/لاتین) متن را به‌صورتِ مجموعه برمی‌گرداند.

    ورودی: text؛ خروجی: set[str].
    """
    return {w for w in re.split(r"[^\w؀-ۿ]+", (text or "").lower()) if len(w) > 1}


#: واژه‌های فارسیِ رایجِ «چه قطعه‌ای می‌خواهم» ⇒ معادلِ انگلیسی (دادهٔ کاتالوگ انگلیسی است؛ بازبینیِ ۱۱/۱۷: جست‌وجوی «قیمت» چیزی نمی‌یافت). دسته‌های کاتالوگ (CATEGORIES) هم با برچسبِ فارسی‌شان می‌آیند.
UI_FA_EN = (('دکمه', 'button'), ('کلید', 'button toggle switch'), ('کارت', 'card'), ('منو', 'menu navigation navbar'), ('ناوبری', 'navigation navbar'), ('فرم', 'form input'),
            ('ورود', 'login sign in'), ('ثبت نام', 'sign up register'), ('جدول', 'table'), ('نمودار', 'chart graph'), ('داشبورد', 'dashboard'), ('متحرک', 'animated animation'),
            ('انیمیشن', 'animation animated'), ('پس زمینه', 'background'), ('اسلایدر', 'carousel slider'), ('تب', 'tabs'), ('نشان', 'badge'), ('جست وجو', 'search'),
            ('اعلان', 'notification toast'), ('پنجره', 'dialog modal popover'), ('نوار کناری', 'sidebar'), ('تصویر', 'image gallery'), ('گالری', 'gallery'), ('ویدیو', 'video'),
            ('ساعت', 'clock timer'), ('شمارنده', 'counter number'), ('پیشرفت', 'progress'), ('امتیاز', 'rating stars review'), ('نظر', 'testimonial review'), ('سوال', 'faq question'),
            ('پرسش', 'faq question accordion'), ('آکاردئون', 'accordion'), ('تماس', 'contact'), ('خبرنامه', 'newsletter'), ('هدر', 'header navbar'), ('فوتر', 'footer'),
            ('پابرگ', 'footer'), ('قیمت', 'pricing price plans'), ('تعرفه', 'pricing plans'), ('پلن', 'pricing plans'), ('سربرگ', 'hero header'), ('هیرو', 'hero'), ('ویژگی', 'features'),
            ('امکانات', 'features'), ('تیم', 'team'), ('متن', 'text'), ('درباره', 'about'), ('لیست', 'list'), ('چت', 'chat'), ('هوش مصنوعی', 'ai chat'), ('تاریک', 'dark'),
            ('گرادیان', 'gradient'), ('شیشه', 'glass'), ('سه بعدی', '3d'), ('نوار', 'bar'), ('لودینگ', 'loader loading'), ('بارگذاری', 'loader loading upload'), ('آواتار', 'avatar'),
            ('پروفایل', 'profile avatar'), ('خرید', 'shop cart checkout'), ('فروشگاه', 'shop store product'), ('محصول', 'product card'), ('سبد', 'cart'), ('ورزش', 'fitness'),
            ('مراحل', 'steps timeline'), ('گام', 'steps'), ('تقویم', 'calendar'), ('تاریخ', 'calendar date'), ('کد', 'code'), ('ورودی', 'input'), ('انتخاب', 'select dropdown'),
            ('منوی کشویی', 'dropdown menu'), ('کشویی', 'dropdown accordion'), ('نقشه', 'map'), ('لوگو', 'logo'), ('تایپ', 'typing text animation'), ('ذره', 'particles sparkles'))
_FA_RE = re.compile(r"[؀-ۿ]")


def expand_query(q: str) -> str:
    """جست‌وجوی فارسی ⇒ همان متن + معادلِ انگلیسیِ واژه‌ها (آغازِ توکن؛ «قیمت‌ها» ⇒ pricing). متنِ بی‌حرفِ فارسی دست نمی‌خورد."""
    if not _FA_RE.search(q or ""):
        return q or ""
    from . import ai_context as AC

    text = AC._norm(q)
    extra = [AC.en_words(q)]
    for fa, en in UI_FA_EN:
        if AC._find(text, fa) >= 0:
            extra.append(en)
    for key, (label, _near) in CATEGORIES.items():                    # «پرسش‌های پرتکرار» ⇒ accordion، «منوی بالا» ⇒ navigation
        if AC._norm(label) and AC._find(text, label) >= 0:
            extra.append(key.replace("-", " "))
    return " ".join(extra)


def search(q: str = "", cat: str = "", usable_only: bool = False, page: int = 1, size: int = 24, insertable_only: bool = False, kind: str = "") -> dict:
    """جست‌وجو در کتابخانهٔ کامپوننت‌های c21st با فیلترِ متن/دسته/قابل‌استفاده/نوع و صفحه‌بندی.

    ورودی: q='', cat='', usable_only=False, page=1, size=24, insertable_only=False, kind=''؛ خروجی:
    dict.
    فراخوانی می‌کند: load, _words, expand_query, insertable, public, interact_of_row….
    """
    rows = load()
    words = _words(expand_query(q))
    scored = []
    for r in rows:
        if cat and cat not in r.get("cats", []):
            continue
        if usable_only and not r.get("usable"):
            continue
        if insertable_only and not insertable(r):
            continue
        if kind and (not insertable(r) or kind_of(r) != kind):
            continue
        s = 0
        if words:
            hay = _words(" ".join([r.get("title", ""), r.get("description", ""), " ".join(r.get("tags", [])), r.get("library", ""), r.get("author_name", ""), " ".join(r.get("cats", []))]))
            s = 3 * len(words & _words(r.get("title", ""))) + len(words & hay)
            if s == 0:
                continue
        ins = insertable(r)
        # «ثابت (بدونِ حرکت)» بعد از قطعه‌هایی می‌آید که در سایت کار می‌کنند (تعاملی یا بی‌نیاز به تعامل)؛ فهرستِ بی‌جست‌وجو اول تعاملی‌ها، بعد ساده‌ها، بعد ثابت‌ها، بعد فقط-کاتالوگ
        tier = 3 if not ins else {"works": 0, "static": 2}.get(interact_of_row(r), 1)
        scored.append((s, (4 if kind_of(r) == "section" else 0) + (2 if ins else 0) + (1 if r.get("preview") else 0), tier, r))
    scored.sort(key=(lambda x: (-x[0], x[2], -x[1], x[3]["id"])) if words else (lambda x: (x[2], -x[1], x[3]["id"])))
    size = max(1, min(60, size))
    page = max(1, page)
    items = [public(r) for _s, _d, _t, r in scored[(page - 1) * size: page * size]]
    cats = [{"key": k, "label": v[0], "count": sum(1 for r in rows if k in r.get("cats", []))} for k, v in CATEGORIES.items()]
    ins = [r for r in rows if insertable(r)]
    inter = {"works": 0, "plain": 0, "static": 0}
    for r in ins:
        inter[interact_of_row(r) if interact_of_row(r) in inter else "plain"] += 1
    return {"total": len(scored), "page": page, "size": size, "items": items, "categories": [c for c in cats if c["count"]], "catalog_size": len(rows), "interact": inter,
            "insertable": len(ins), "insertable_sections": sum(1 for r in ins if kind_of(r) == "section"), "with_preview": sum(1 for r in rows if r.get("preview")), "query_en": " ".join(sorted(words)) if _FA_RE.search(q or "") else ""}


_rtl_cache: dict = {"mtime": (0, 0), "path": "", "map": {}, "kind": {}, "license": {}, "interact": {}}


def _rtl_index() -> dict:
    """شناسه ⇒ وضعیتِ سنجشِ رکوردِ تبدیل‌شده (converted/index.json؛ منبعِ حقیقت: خزش ممکن است ردیفِ کاتالوگ را با نسخهٔ کهنه بازنویسی کند، پس «fail» فقط از این‌جا هم دیده می‌شود)."""
    p = root() / "converted" / "index.json"
    try:
        stt = p.stat()
        m = (stt.st_mtime_ns, stt.st_size)                 # زمانِ فایل دانه‌درشت است (چند میلی‌ثانیه)؛ اندازه هم در کلید می‌آید
    except OSError:
        return {}
    if _rtl_cache["mtime"] != m or _rtl_cache["path"] != str(p):
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            _rtl_cache.update(mtime=m, path=str(p), map={k: (v or {}).get("rtl", "") for k, v in data.items()}, kind={k: (v or {}).get("kind", "") for k, v in data.items()},
                               license={k: (v or {}).get("license", "") for k, v in data.items()}, interact={k: (v or {}).get("interact", "") for k, v in data.items()})
        except (OSError, ValueError):
            return {}
    return _rtl_cache["map"]


def kind_of(r: dict) -> str:
    """بخشِ صفحه (section) یا ابزارک (widget) ⇒ از سنجشِ مرورگر (c21_rtl.classify)؛ نسنجیده ⇒ ''."""
    _rtl_index()
    return _rtl_cache["kind"].get(r.get("id")) or (r.get("conv") or {}).get("kind", "")


def interact_of_row(r: dict) -> str:
    """works | static | plain برای یک ردیفِ تبدیل‌شده؛ نسنجیده/تبدیل‌نشده ⇒ ''. (از index.json؛ رکوردِ کامل خوانده نمی‌شود.)"""
    _rtl_index()
    return _rtl_cache["interact"].get(r.get("id")) or ""


def shown_license(r: dict) -> str:
    """مجوزی که برای یک ردیف نشان داده می‌شود: قطعهٔ تبدیل‌شده ⇒ مجوزِ مخزنِ کد (index.json ِ تبدیل‌ها)، وگرنه گفتهٔ کاتالوگ."""
    _rtl_index()
    src = _rtl_cache["license"].get(r.get("id")) or ""
    return effective_license(r.get("license", ""), src if src else "")


def insertable(r: dict) -> bool:
    """قطعه‌ای که تبدیل شده و می‌شود در صفحه گذاشت (مجوزِ آزاد + رکوردِ تبدیل + سنجشِ RTL/«خالیِ ایستا» رد نشده)."""
    conv = r.get("conv") or {}
    return bool(r.get("usable") and conv.get("state") == "ok" and conv.get("key") and conv.get("rtl") != "fail" and _rtl_index().get(r.get("id")) != "fail")


def public(r: dict) -> dict:
    """ردیفِ کاتالوگ را برای API آماده می‌کند (با اطلاعاتِ کدِ ذخیره‌شده).

    ورودی: r؛ خروجی: dict.
    فراخوانی می‌کند: link_text, nearest_components, insertable, shown_license, kind_of,
    interact_of_row….
    """
    code = (root() / "code" / (safe_name(r["id"]) + ".tsx")).is_file()
    conv = r.get("conv") or {}
    return {"id": r["id"], "title": r.get("title", ""), "description": r.get("description", ""), "author": r.get("author_name", ""), "library": link_text(r.get("library", "")),
            "license": shown_license(r) or ("بررسی‌نشده" if not r.get("detail") else "بدونِ مجوز"), "usable": bool(r.get("usable")), "tags": r.get("tags", []),
            "deps": r.get("deps", []), "cats": r.get("cats", []), "url": r.get("url") or f"{BASE}/@{r['id'].split('/')[0]}/components/{'/'.join(r['id'].split('/')[1:])}",
            "has_code": code, "nearest": nearest_components(r), "preview": bool(r.get("preview")), "insertable": insertable(r), "conv_key": conv.get("key", "") if insertable(r) else "",
            "conv_state": conv.get("state", ""), "conv_error": (conv.get("error") or "")[:120], "kind": kind_of(r) if insertable(r) else "", "src": r.get("src", ""), "library_id": r.get("library_id", ""),
            "interact": interact_of_row(r) if insertable(r) else ""}


def safe_name(cid: str) -> str:
    """نسخهٔ امنِ «name»

    ورودی: cid؛ خروجی: str.
    """
    return re.sub(r"[^a-zA-Z0-9._-]+", "__", cid)[:120]


# ───────────────────────────── «نزدیک‌ترین قطعهٔ ما» (حالتِ دستی)

def nearest_components(r: dict, limit: int = 2) -> list[dict]:
    """نزدیک‌ترین قطعه‌های آمادهٔ سایت‌ساز را به یک قطعهٔ 21st پیدا می‌کند (تا limit).

    ورودی: r, limit=2؛ خروجی: list[dict].
    فراخوانی می‌کند: _words.
    فراخوانی‌شده از: همین فایل: public.
    """
    from . import components as comps

    want = {CATEGORIES[c][1] for c in r.get("cats", []) if c in CATEGORIES and CATEGORIES[c][1]}
    words = _words(" ".join([r.get("title", ""), " ".join(r.get("tags", [])), r.get("description", "")]))
    scored = []
    for k in comps.ORDER:
        c = comps.COMPONENTS[k]
        if c["root"] != "section" and c["cat"] not in want:
            continue
        s = (3 if c["cat"] in want else 0) + len(words & _words(" ".join(c["tags"]) + " " + c["label"]))
        if s:
            scored.append((s, k))
    scored.sort(key=lambda x: (-x[0], x[1]))
    return [{"key": k, "label": comps.COMPONENTS[k]["label"], "type": comps.block_type(k)} for _s, k in scored[:limit]]


# ───────────────────────────── کلیدِ API و گرفتنِ کد (فقط برای مالک)

def _key_path() -> Path:
    """مسیرِ «key»

    خروجی: Path.
    فراخوانی می‌کند: root.
    فراخوانی‌شده از: همین فایل: get_key, set_key, clear_key.
    """
    return root() / "key"


def get_key() -> str:
    """دریافتِ «key»

    خروجی: str.
    فراخوانی می‌کند: _key_path.
    فراخوانی‌شده از: همین فایل: key_status, fetch_code.
    """
    env = (os.environ.get("API_KEY_21ST") or "").strip()
    if env:
        return env
    try:
        return _key_path().read_text(encoding="utf-8").strip()
    except OSError:
        return ""


def set_key(key: str) -> None:
    """تنظیمِ «key»

    ورودی: key؛ خروجی: None.
    خطا: CatalogError.
    فراخوانی می‌کند: _atomic, _key_path.
    فراخوانی‌شده از: فایل‌های دیگر: projects/c21st_api.py؛ آزمون‌ها.
    """
    key = (key or "").strip()
    if not re.fullmatch(r"[A-Za-z0-9._\-]{16,200}", key):
        raise CatalogError("کلید معتبر نیست؛ همان رشتهٔ بلندی را بچسبانید که 21st.dev/mcp می‌دهد.")
    _atomic(_key_path(), key, mode=0o600)


def clear_key() -> None:
    """پاک‌کردنِ «key»

    خروجی: None.
    اثر جانبی: نوشتن/تغییرِ فایل یا پوشه.
    فراخوانی می‌کند: _key_path.
    فراخوانی‌شده از: فایل‌های دیگر: projects/c21st_api.py؛ آزمون‌ها.
    """
    _key_path().unlink(missing_ok=True)


def daily_limit() -> int:
    """سقفِ روزانهٔ دریافتِ کد را از تنظیمات می‌خواند.

    خروجی: int.
    """
    try:
        return max(1, int(os.environ.get("C21ST_DAILY_LIMIT") or DAILY_LIMIT_DEFAULT))
    except ValueError:
        return DAILY_LIMIT_DEFAULT


def quota_used(today: str | None = None) -> int:
    """تعدادِ دریافت‌های کدِ امروز را برمی‌گرداند.

    ورودی: today=None؛ خروجی: int.
    فراخوانی می‌کند: root.
    فراخوانی‌شده از: همین فایل: _bump_quota, key_status, fetch_code.
    """
    today = today or time.strftime("%Y-%m-%d")
    try:
        d = json.loads((root() / "quota.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return 0
    return int(d.get("n", 0)) if d.get("day") == today else 0


def _bump_quota() -> None:
    """افزایشِ «quota»

    خروجی: None.
    فراخوانی می‌کند: _atomic, root, quota_used.
    فراخوانی‌شده از: همین فایل: fetch_code.
    """
    today = time.strftime("%Y-%m-%d")
    _atomic(root() / "quota.json", json.dumps({"day": today, "n": quota_used(today) + 1}))


def key_status() -> dict:
    """وضعیتِ «key»

    خروجی: dict.
    فراخوانی می‌کند: quota_used, get_key, daily_limit.
    """
    has = bool(get_key())
    used = quota_used()
    return {"has_key": has, "limit": daily_limit(), "used_today": used, "left_today": max(0, daily_limit() - used) if has else 0,
            "how": "کلیدِ API را از 21st.dev/mcp بسازید (رایگان؛ ۲ قطعه در روز). بدونِ کلید فقط فهرست و جست‌وجو کار می‌کند."}


def fetch_code(cid: str, *, fetch=None) -> dict:
    """کدِ یک قطعه (فقط مجوزِ آزاد) از ریجیستریِ رسمی با کلیدِ مالک؛ ⇒ {id, files, chars}. هیچ خطایی کلید را فاش نمی‌کند."""
    r = by_id(cid)
    if r is None:
        raise CatalogError("این قطعه در کاتالوگ نیست.")
    if not r.get("usable"):
        raise CatalogError("مجوزِ این قطعه «%s» است؛ فقط قطعه‌های با مجوزِ آزاد (MIT، Apache، BSD، ISC، CC0) گرفته می‌شوند." % (r.get("license") or "نامعلوم"))
    key = get_key()
    if not key:
        raise CatalogError("برای گرفتنِ کدِ قطعه کلیدِ API ِ 21st.dev لازم است (رایگان؛ ۲ قطعه در روز). کلید را در همین بخش وارد کنید.")
    if quota_used() >= daily_limit():
        raise CatalogError("سقفِ امروزِ حسابِ 21st.dev پر شد (%d قطعه در روز)؛ فردا دوباره یا حسابِ پولی." % daily_limit())
    parts = cid.split("/")
    url = f"{BASE}/r/{quote(parts[0])}/{quote(parts[1])}" + (f"/{quote(parts[2])}" if len(parts) > 2 else "")
    get = fetch or safenet.get
    try:
        res = get(url, max_bytes=800_000, accept="application/json", headers={"x-api-key": key}, allow_status=(200,))
    except safenet.FetchError as exc:
        if exc.code in ("http_401", "http_403"):
            raise CatalogError("21st.dev کلید را نپذیرفت (۴۰۱/۴۰۳)؛ کلید را دوباره بسازید.") from exc
        if exc.code == "http_429":
            raise CatalogError("21st.dev گفت سقفِ استفاده پر شده است؛ بعداً دوباره.") from exc
        raise CatalogError("گرفتنِ قطعه ممکن نشد: " + exc.message) from exc
    try:
        data = json.loads(res.text)
    except ValueError as exc:
        raise CatalogError("جوابِ 21st.dev خوانده نشد.") from exc
    files = [f for f in (data.get("files") or []) if isinstance(f, dict) and isinstance(f.get("content"), str)]
    if not files:
        raise CatalogError("جوابِ 21st.dev فایلی نداشت.")
    out_files, total = [], 0
    for f in files[:6]:
        content = f["content"][: max(0, MAX_CODE_CHARS - total)]
        total += len(content)
        out_files.append({"path": str(f.get("path") or "")[:160], "content": content})
        if total >= MAX_CODE_CHARS:
            break
    d = root() / "code"
    d.mkdir(parents=True, exist_ok=True)
    meta = {"id": cid, "license": r.get("license", ""), "author": r.get("author_name", ""), "url": r.get("url", ""), "fetched_at": _now(),
            "dependencies": data.get("dependencies") or [], "files": out_files}
    _atomic(d / (safe_name(cid) + ".json"), json.dumps(meta, ensure_ascii=False))
    _atomic(d / (safe_name(cid) + ".tsx"), out_files[0]["content"])
    _bump_quota()
    return {"id": cid, "files": [f["path"] for f in out_files], "chars": total}


def code_excerpt(cid: str, limit: int = EXCERPT_CHARS) -> str:
    """بخشِ ابتداییِ کدِ قطعه (تا limit نویسه) را برمی‌گرداند؛ نبود ⇒ رشتهٔ خالی.

    ورودی: cid, limit=EXCERPT_CHARS؛ خروجی: str.
    فراخوانی می‌کند: root, safe_name.
    فراخوانی‌شده از: همین فایل: inspiration_for.
    """
    try:
        text = (root() / "code" / (safe_name(cid) + ".tsx")).read_text(encoding="utf-8")
    except OSError:
        return ""
    text = re.sub(r"\n\s*\n+", "\n", text)
    return text[:limit]


# ───────────────────────────── به مدل (حالتِ AI)

def inspiration_for(ids, limit: int = MAX_AI_REFS) -> list[dict]:
    """حداکثر ``limit`` قطعه ⇒ ردیف‌های کوچک برای پرامپت. شناسهٔ ناشناخته یا بی‌مجوزِ آزاد دور ریخته می‌شود: «بقیه فقط کاتالوگ» (بازبینیِ ۱۱/۱۶:
    پیش‌تر برای قطعه‌های بی‌مجوز هم عنوان و برچسب به مدل می‌رسید)."""
    out: list[dict] = []
    for cid in list(dict.fromkeys(ids or []))[:limit]:
        r = by_id(str(cid))
        if r is None or not r.get("usable"):
            continue
        row = {"id": r["id"], "title": r.get("title", ""), "summary": (r.get("description") or "")[:200], "tags": r.get("tags", [])[:6],
               "deps": r.get("deps", [])[:4], "license": r.get("license", "") or "نامعلوم"}
        if r.get("usable"):
            ex = code_excerpt(r["id"])
            if ex:
                row["code_excerpt"] = ex
        out.append(row)
    return out


def valid_ids(ids) -> list[str]:
    """شناسه‌های معتبرِ «الهام»: فقط قطعه‌های با مجوزِ آزاد (بقیه فقط در کاتالوگ دیده می‌شوند)."""
    have = {r["id"] for r in load() if r.get("usable")}
    return [i for i in dict.fromkeys(str(x) for x in (ids or [])) if i in have][:MAX_AI_REFS]
