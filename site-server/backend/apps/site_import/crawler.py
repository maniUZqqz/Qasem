"""خزندهٔ مؤدبِ سایت: صفحه‌های یک سایتِ عمومی را (با رعایتِ robots.txt و حداکثر یک درخواست در ثانیه) می‌گیرد و خامشان را روی دیسک می‌گذارد.

قاعده‌ها:

* فقط همان میزبان (و نسخهٔ www/بی‌www)، فقط HTML؛ فایلِ ثابت (js/css/فونت/عکس) صف نمی‌شود، عکس‌ها بعداً و جدا (``download_assets``) گرفته می‌شوند.
* بینِ هر دو درخواست دست‌کم ``delay`` ثانیه (پیش‌فرض ۱)؛ ``Crawl-delay`` ِ robots.txt اگر بزرگ‌تر بود همان.
* robots.txt فقط وقتی «واقعی» حساب می‌شود که متنِ ساده باشد؛ سایت‌هایی که برای هر نشانی همان صفحهٔ HTML را برمی‌گردانند robots ندارند.
* زبان: از ``<link rel="alternate" hreflang>`` ِ صفحهٔ آغاز پیشوندِ هر زبان شناخته می‌شود و فقط زبان‌های خواسته‌شده خزیده می‌شوند.
* خزش قابل‌ادامه است: ``index.json`` در پوشهٔ خروجی می‌ماند و صفحهٔ گرفته‌شده دوباره گرفته نمی‌شود. اگر ``index.json`` گم یا ناقص باشد
  (مثلاً دو خزشِ هم‌زمان روی هم نوشتند)، صفحهٔ کاملِ روی دیسک (نامِ فایل = اثرانگشتِ نشانی، پایانش ``</html>``) بدونِ درخواستِ شبکه بازیابی می‌شود.
* روی هر پوشه فقط یک خزش هم‌زمان کار می‌کند (قفلِ فایلِ ``.crawl.lock``؛ روی لینوکس).
* فایل‌های ثابت (عکس/CSS) تکه‌تکه با ``Range`` گرفته می‌شوند (``Fetcher.get_ranged``)؛ گیرِ وسطِ پاسخ با ادامه از همان بایت جبران می‌شود، نه از نو.
* هر درخواست ``Accept-Encoding: gzip`` دارد (بعضی مسیرهای شبکه پاسخِ بزرگِ بی‌فشرده را نیمه‌کاره رها می‌کنند).

خروجی روی دیسک (زیرِ ``NM_DATA_DIR/site_crawls/<میزبان>/`` یا هر پوشهٔ دلخواه): ``pages/<hash>.html``، ``assets/<hash>.<پسوند>``، ``index.json``.
چیزی در مخزن نمی‌ماند؛ این‌ها دادهٔ خامِ خزش‌اند.
"""
from __future__ import annotations

import hashlib
import json
import logging
import re
import time
import urllib.parse as up
import urllib.robotparser as urobot
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

import requests

try:                                    # قفلِ فایل فقط روی لینوکس/مک هست؛ روی ویندوز (توسعه) قفل اعمال نمی‌شود
    import fcntl
except ImportError:                     # pragma: no cover
    fcntl = None

logger = logging.getLogger(__name__)

USER_AGENT = "NM-SiteImporter/1.0 (store onboarding by the site owner; polite 1 req/s)"
#: پسوندهای فایلِ ثابت که هرگز به‌عنوانِ صفحه صف نمی‌شوند
STATIC_EXT = {"js", "mjs", "css", "map", "woff", "woff2", "ttf", "otf", "eot", "ico", "svg", "png", "jpg", "jpeg", "gif", "webp", "avif", "mp4", "webm", "mp3",
              "pdf", "zip", "rar", "xml", "json", "txt", "xlsx", "xls", "doc", "docx", "csv"}
IMAGE_EXT = {"png", "jpg", "jpeg", "gif", "webp", "avif", "svg"}
#: مسیرهایی که محتوا نیستند (سبد، حساب، جستجو، API، پوشهٔ ابزارها)
SKIP_PATH = re.compile(r"/(cart|checkout|account|login|logout|register|signup|signin|search|admin|wp-admin|api|store-api|cdn-cgi|assets|static|fonts|flags|_next)(/|$)", re.I)
MAX_HTML_BYTES = 4_000_000
MAX_ASSET_BYTES = 8_000_000
#: اندازهٔ هر تکهٔ «Range» برای فایل‌های ثابت؛ بعضی مسیرهای شبکه (دیده‌شده: Cloudflare از شبکهٔ سرور) پاسخِ بزرگ‌تر از ~۷۷ کیلوبایت را وسطش
#: بی‌صدا رها می‌کنند؛ تکه‌های کوچک‌تر از آن همیشه کامل می‌رسند
RANGE_CHUNK = 48 * 1024


class CrawlError(Exception):
    """خطای خزش با متنِ فارسی برای کاربر."""


@dataclass
class CrawlConfig:
    """تنظیمِ یک خزش: نشانیِ آغاز، پوشهٔ خروجی، فاصلهٔ درخواست‌ها، سقفِ صفحه و زبان‌های خواسته‌شده."""
    start_url: str
    out_dir: Path
    delay: float = 1.0
    max_pages: int = 800
    timeout: tuple = (10, 45)
    languages: list[str] = field(default_factory=list)      # خالی ⇒ فقط زبانِ صفحهٔ آغاز؛ مثلاً ["fa", "en"]
    respect_robots: bool = True
    resume: bool = True
    extra_skip: list[str] = field(default_factory=list)       # الگوهای regex که نباید خزیده شوند
    user_agent: str = USER_AGENT
    guard: Callable[[str], bool] | None = None             # ضدِ SSRF: False ⇒ آن نشانی هرگز گرفته نمی‌شود


def host_key(url: str) -> str:
    """میزبانِ یکتای نشانی (بدونِ www و با حروفِ کوچک)؛ برای سنجیدنِ «همان سایت»."""
    h = (up.urlsplit(url).hostname or "").lower()
    return h[4:] if h.startswith("www.") else h


def normalize_url(url: str, base: str = "") -> str:
    """نشانی را کامل و استاندارد می‌کند: بدونِ #، بدونِ پارامترهای ردیابی، بدونِ «/» ِ آخرِ مسیر (جز ریشه). نامعتبر ⇒ رشتهٔ خالی."""
    try:
        u = up.urljoin(base, url.strip()) if base else url.strip()
        p = up.urlsplit(u)
    except ValueError:
        return ""
    if p.scheme not in ("http", "https") or not p.netloc:
        return ""
    q = [(k, v) for k, v in up.parse_qsl(p.query, keep_blank_values=True) if not k.lower().startswith(("utm_", "fbclid", "gclid", "ref"))]
    path = p.path or "/"
    if len(path) > 1 and path.endswith("/"):
        path = path[:-1]
    return up.urlunsplit((p.scheme, p.netloc.lower(), path, up.urlencode(sorted(q)), ""))


def ext_of(url: str) -> str:
    """پسوندِ فایلِ نشانی (حروفِ کوچک، بدونِ نقطه)؛ بدونِ پسوند ⇒ ''."""
    name = up.urlsplit(url).path.rsplit("/", 1)[-1]
    return name.rsplit(".", 1)[-1].lower() if "." in name else ""


def file_key(url: str) -> str:
    """نامِ کوتاه و پایدارِ فایل برای یک نشانی (۱۲ نویسهٔ اولِ sha1)."""
    return hashlib.sha1(url.encode("utf-8")).hexdigest()[:12]


class Robots:
    """سیاستِ robots.txt: «آیا می‌توانم این نشانی را بگیرم؟» و «Crawl-delay چقدر است؟»."""

    def __init__(self, text: str | None, agent: str):
        """متنِ robots.txt (یا None = ندارد) را می‌خواند. ورودی: text, agent."""
        self.agent = agent
        self.parser = urobot.RobotFileParser()
        self.present = bool(text and re.search(r"(?im)^\s*(user-agent|disallow|allow|sitemap)\s*:", text) and "<html" not in text[:600].lower())
        self.parser.parse(text.splitlines() if self.present else [])

    def allowed(self, url: str) -> bool:
        """True اگر robots.txt اجازهٔ گرفتنِ این نشانی را می‌دهد (نبودنِ robots ⇒ همیشه True)."""
        return True if not self.present else self.parser.can_fetch(self.agent, url)

    def crawl_delay(self) -> float:
        """Crawl-delay ِ robots.txt به ثانیه (نبود ⇒ 0)."""
        if not self.present:
            return 0.0
        try:
            return float(self.parser.crawl_delay(self.agent) or 0)
        except (TypeError, ValueError):
            return 0.0

    def sitemaps(self) -> list[str]:
        """نشانیِ نقشه‌های سایتی که robots.txt معرفی کرده."""
        return list(self.parser.site_maps() or []) if self.present else []


class Fetcher:
    """گیرندهٔ HTTP با فاصلهٔ ثابت بینِ درخواست‌ها (یک نخ، یک اتصال؛ نمی‌شود با آن فشارِ موازی آورد)."""

    def __init__(self, delay: float = 1.0, timeout: tuple = (10, 45), user_agent: str = USER_AGENT,
                 sleep: Callable[[float], None] = time.sleep, clock: Callable[[], float] = time.monotonic,
                 guard: Callable[[str], bool] | None = None):
        """ورودی: delay ثانیه، timeout=(اتصال، خواندن)، user_agent؛ sleep/clock برای آزمون جایگزین می‌شوند؛ guard(url) اگر False بدهد نشانی هرگز
        گرفته نمی‌شود (ضدِ SSRF برای ورودِ از راهِ API)."""
        self.delay, self.timeout, self._sleep, self._clock, self.guard = max(0.0, delay), timeout, sleep, clock, guard
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": user_agent, "Accept-Encoding": "gzip, deflate", "Accept-Language": "fa,en;q=0.8"})
        self._last = 0.0
        self.requests_made = 0

    def _wait(self) -> None:
        """تا گذشتنِ delay از درخواستِ قبلی صبر می‌کند."""
        gap = self._clock() - self._last
        if self._last and gap < self.delay:
            self._sleep(self.delay - gap)
        self._last = self._clock()

    def get(self, url: str, *, max_bytes: int = MAX_HTML_BYTES, retries: int = 2) -> tuple[int, str, bytes, str]:
        """نشانی را می‌گیرد. ⇒ (کدِ وضعیت، content-type، بدنه، نشانیِ نهاییِ پس از تغییرمسیر)؛ خطای شبکه ⇒ (0, '', b'', url).

        هر تلاش اتصالِ تازه می‌گیرد (``Connection: close``): بعضی سایت‌ها اتصالِ دوباره‌استفاده‌شده را بی‌پایان باز نگه می‌دارند. اگر
        پاسخ تا ``</html>`` رسیده باشد ولی بسته نشود همان بدنهٔ کامل پذیرفته می‌شود. شکست ⇒ تا ``retries`` بار دیگر (با فاصلهٔ ``delay``).
        """
        last: tuple[int, str, bytes, str] = (0, "", b"", url)
        for attempt in range(retries + 1):
            self._wait()
            self.requests_made += 1
            body = bytearray()
            status, ctype, final = 0, "", url
            try:
                cur = url
                for _hop in range(5):                              # تغییرمسیرها دستی دنبال می‌شوند تا هر مقصد دوباره سنجیده شود و از سایت بیرون نرویم
                    if self.guard is not None and not self.guard(cur):
                        return 0, "", b"", url
                    r = self.session.get(cur, timeout=self.timeout, stream=True, allow_redirects=False, headers={"Connection": "close"})
                    loc = r.headers.get("location") or ""
                    if r.status_code in (301, 302, 303, 307, 308) and loc:
                        nxt = normalize_url(loc, cur)
                        r.close()
                        if not nxt or host_key(nxt) != host_key(url):
                            return 0, "", b"", url
                        cur = nxt
                        self._wait()
                        continue
                    break
                status, final = r.status_code, cur
                ctype = (r.headers.get("content-type") or "").split(";")[0].strip().lower()
                try:
                    for chunk in r.iter_content(65536):
                        body += chunk
                        if len(body) > max_bytes:
                            break
                finally:
                    r.close()
            except requests.RequestException as exc:
                logger.info("site_import: fetch failed %s (try %s): %s", url, attempt + 1, exc)
                complete = status == 200 and ("html" in ctype and body.rstrip().lower().endswith(b"</html>") or ("html" not in ctype and len(body) > 0 and "css" in ctype))
                if not complete:
                    last = (status, ctype, bytes(body), final) if status else (0, "", b"", url)
                    if status and status >= 400:
                        return last
                    continue
            return status, ctype, bytes(body[:max_bytes]), final
        return (0, "", b"", url) if not last[0] or last[0] == 200 else last

    def get_ranged(self, url: str, *, max_bytes: int = MAX_ASSET_BYTES, chunk: int = RANGE_CHUNK, retries: int = 3) -> tuple[int, str, bytes, str]:
        """فایلِ ثابت را تکه‌تکه با ``Range: bytes=a-b`` می‌گیرد و می‌چسباند. ⇒ (کد، content-type، بدنه، نشانیِ نهایی)؛ شکست ⇒ (0, '', b'', url).

        چرا: پاسخِ بزرگ روی بعضی مسیرها وسطش می‌ایستد (خواندن تا ``timeout`` معطل می‌ماند). این‌جا هر تکه کوچک است و اگر وسطِ یک تکه هم گیر کرد
        بایت‌هایِ رسیده نگه داشته می‌شود و درخواستِ بعدی از همان‌جا ادامه می‌دهد. سرورِ بی‌Range (۲۰۰) ⇒ همان یک پاسخ خوانده می‌شود.
        تغییرمسیرها مثلِ ``get`` دستی و فقط در همان سایت دنبال می‌شوند؛ بینِ هر دو درخواست ``delay`` رعایت می‌شود. بیش از ``max_bytes`` ⇒ شکست.
        """
        body = bytearray()
        total: int | None = None
        ctype, cur, hops, fails = "", url, 0, 0
        while True:
            if self.guard is not None and not self.guard(cur):
                return 0, "", b"", url
            self._wait()
            self.requests_made += 1
            start = len(body)
            got, done, code = 0, False, 0
            try:
                r = self.session.get(cur, timeout=(self.timeout[0], min(self.timeout[1], 20)), stream=True, allow_redirects=False,
                                     headers={"Connection": "close", "Accept-Encoding": "identity", "Range": f"bytes={start}-{start + chunk - 1}"})
                code = r.status_code
                loc = r.headers.get("location") or ""
                if code in (301, 302, 303, 307, 308) and loc:
                    nxt = normalize_url(loc, cur)
                    r.close()
                    hops += 1
                    if not nxt or host_key(nxt) != host_key(url) or hops > 5:
                        return 0, "", b"", url
                    cur = nxt
                    continue
                ctype = ctype or (r.headers.get("content-type") or "").split(";")[0].strip().lower()
                if code == 416 and start:                           # «از بایتِ start به بعد چیزی نیست» ⇒ کامل است
                    r.close()
                    return 200, ctype, bytes(body), cur
                if code not in (200, 206) or (code == 200 and start):   # خطا، یا سرور وسطِ راه Range را نادیده گرفت ⇒ بایت‌ها قابلِ چسباندن نیستند
                    r.close()
                    return (code, ctype, b"", cur) if code >= 400 else (0, "", b"", url)
                if code == 206:
                    m = re.match(r"bytes\s+(\d+)-(\d+)/(\d+|\*)", r.headers.get("content-range") or "")
                    if m and int(m.group(1)) != start:
                        r.close()
                        return 0, "", b"", url
                    total = int(m.group(3)) if m and m.group(3).isdigit() else total
                else:
                    total = int(r.headers["content-length"]) if str(r.headers.get("content-length") or "").isdigit() else None
                    chunk = max_bytes                                # ۲۰۰ = کلِ فایل در همین پاسخ
                try:
                    for piece in r.iter_content(16384):
                        body += piece
                        got += len(piece)
                        if len(body) > max_bytes:
                            r.close()
                            return 0, "", b"", url
                    done = True
                finally:
                    r.close()
            except requests.RequestException as exc:
                logger.info("site_import: ranged fetch failed %s at byte %s: %s", cur, start, exc)
            progressed = len(body) > start
            fails = 0 if progressed else fails + 1
            if fails > retries:
                return 0, "", b"", url
            if done and (code == 200 or (total is not None and len(body) >= total) or (total is None and got < chunk)):
                return 200, ctype, bytes(body), cur


def discover_languages(html: str, page_url: str) -> dict[str, str]:
    """از ``<link rel=alternate hreflang>`` ِ صفحه ⇒ {زبان: پیشوندِ مسیر}؛ «/» برای زبانِ ریشه. x-default نادیده است."""
    out: dict[str, str] = {}
    for m in re.finditer(r"<link\b[^>]*>", html, re.I):
        tag = m.group(0)
        if not re.search(r"rel=[\"']alternate[\"']", tag, re.I):
            continue
        lang = re.search(r"hreflang=[\"']([^\"']+)[\"']", tag, re.I)
        href = re.search(r"href=[\"']([^\"']+)[\"']", tag, re.I)
        if not lang or not href or lang.group(1).lower() == "x-default":
            continue
        path = up.urlsplit(normalize_url(href.group(1), page_url)).path or "/"
        out[lang.group(1).lower().split("-")[0]] = path.rstrip("/") or "/"
    return out


def page_language(path: str, prefixes: dict[str, str]) -> str:
    """زبانِ یک مسیر با پیشوندهای شناخته‌شده (بلندترین پیشوندِ منطبق؛ وگرنه زبانِ ریشه)؛ بدونِ پیشوند ⇒ ''."""
    best, best_len = "", -1
    for lang, pre in prefixes.items():
        if pre == "/":
            if best_len < 0:
                best, best_len = lang, 0
            continue
        if (path == pre or path.startswith(pre + "/")) and len(pre) > best_len:
            best, best_len = lang, len(pre)
    return best


def extract_links(html: str, page_url: str) -> list[str]:
    """همهٔ پیوندهای ``<a href>`` ِ صفحه (کامل و استاندارد، بدونِ تکرار)."""
    seen, out = set(), []
    for m in re.finditer(r"<a\b[^>]*?\bhref=(?:\"([^\"]*)\"|'([^']*)')", html, re.I):
        href = (m.group(1) or m.group(2) or "").strip()
        if not href or href.startswith(("javascript:", "mailto:", "tel:", "#", "data:")):
            continue
        u = normalize_url(href, page_url)
        if u and u not in seen:
            seen.add(u)
            out.append(u)
    return out


class SiteCrawler:
    """خزندهٔ BFS روی یک سایت. ``run()`` صفحه‌ها را می‌گیرد و ``index.json`` را به‌روز نگه می‌دارد."""

    def __init__(self, cfg: CrawlConfig, fetcher: Fetcher | None = None, log: Callable[[str], None] | None = None):
        """ورودی: cfg، fetcher (برای آزمون)، log(پیام)."""
        self.cfg = cfg
        self.out = Path(cfg.out_dir)
        (self.out / "pages").mkdir(parents=True, exist_ok=True)
        (self.out / "assets").mkdir(parents=True, exist_ok=True)
        self.fetcher = fetcher or Fetcher(cfg.delay, cfg.timeout, cfg.user_agent, guard=cfg.guard)
        self.log = log or (lambda m: logger.info("site_import: %s", m))
        self.start = normalize_url(cfg.start_url)
        if not self.start:
            raise CrawlError("نشانیِ سایت معتبر نیست (باید با http:// یا https:// شروع شود).")
        self.host = host_key(self.start)
        self.robots = Robots(None, cfg.user_agent)
        self.lang_prefixes: dict[str, str] = {}
        self._wanted: set[str] = set()
        self.index: dict = {"start_url": self.start, "host": self.host, "pages": {}, "assets": {}, "languages": {}, "robots": {}, "skipped": []}
        self._skip_extra = [re.compile(p) for p in cfg.extra_skip]
        p = self.out / "index.json"
        if cfg.resume and p.exists():
            try:
                self.index = json.loads(p.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                pass

    # ---- ذخیره

    def save_index(self) -> None:
        """index.json را (اتمیک) روی دیسک می‌نویسد."""
        tmp = self.out / "index.json.tmp"
        tmp.write_text(json.dumps(self.index, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(self.out / "index.json")

    def page_path(self, url: str) -> Path:
        """مسیرِ فایلِ HTML ِ ذخیره‌شدهٔ یک نشانی."""
        return self.out / "pages" / f"{file_key(url)}.html"

    def recovered_html(self, url: str) -> str:
        """HTML ِ کاملِ همین نشانی از روی دیسک (حتی اگر ``index.json`` از آن خبر ندارد)؛ نبود یا نیمه‌کاره (بدونِ ``</html>``) ⇒ ''.

        نامِ فایل اثرانگشتِ نشانی است؛ پس بازیابی بدونِ هیچ درخواستی ممکن است. فایلِ نیمه‌کاره (خزشِ کشته‌شده) دوباره گرفته می‌شود."""
        f = self.page_path(url)
        if not f.exists():
            return ""
        try:
            html = f.read_text(encoding="utf-8", errors="replace")
        except OSError:
            return ""
        return html if html.rstrip().lower().endswith("</html>") else ""

    def _lock(self):
        """قفلِ غیرمسدودکنندهٔ پوشهٔ خزش (``.crawl.lock``)؛ اگر خزشِ دیگری کار می‌کند ⇒ ``CrawlError``. ⇒ شیءِ فایلِ باز (تا پایانِ خزش نگه داشته شود) یا None."""
        if fcntl is None:
            return None
        fh = open(self.out / ".crawl.lock", "w")
        try:
            fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            fh.close()
            raise CrawlError("یک خزشِ دیگر روی همین پوشه در جریان است؛ بعد از پایانش دوباره امتحان کنید.") from exc
        return fh

    # ---- سیاست

    def _load_robots(self) -> None:
        """robots.txt را می‌گیرد و سیاست و Crawl-delay را اعمال می‌کند (نبود/HTML ⇒ بدونِ محدودیت)."""
        if not self.cfg.respect_robots:
            return
        origin = up.urlunsplit((up.urlsplit(self.start).scheme, up.urlsplit(self.start).netloc, "/robots.txt", "", ""))
        code, ctype, body, _final = self.fetcher.get(origin, max_bytes=300_000)
        text = body.decode("utf-8", "replace") if code == 200 and ctype in ("text/plain", "") else ""
        self.robots = Robots(text, self.cfg.user_agent)
        cd = self.robots.crawl_delay()
        if cd > self.fetcher.delay:
            self.fetcher.delay = cd
        self.index["robots"] = {"present": self.robots.present, "crawl_delay": cd, "sitemaps": self.robots.sitemaps()}
        self.log("robots.txt: " + ("دارد" if self.robots.present else "ندارد (محدودیتی نیست)"))

    def accepts(self, url: str) -> bool:
        """آیا این نشانی باید خزیده شود؟ (همان سایت، HTML، زبانِ خواسته‌شده، مجازِ robots، غیرِ سبد/حساب/…)."""
        if host_key(url) != self.host:
            return False
        p = up.urlsplit(url)
        if ext_of(url) in STATIC_EXT or SKIP_PATH.search(p.path) or any(r.search(url) for r in self._skip_extra):
            return False
        if self.lang_prefixes:
            lang = page_language(p.path or "/", self.lang_prefixes)
            if lang and self._wanted and lang not in self._wanted:
                return False
        return self.robots.allowed(url)

    # ---- اجرا

    def run(self) -> dict:
        """خزش را تا خالی‌شدنِ صف یا رسیدن به ``max_pages`` انجام می‌دهد. ⇒ index (شمارنده‌ها در ``stats``).

        روی پوشهٔ خروجی قفل می‌گیرد (دو خزشِ هم‌زمان ممنوع)؛ خطا: ``CrawlError``."""
        lock = self._lock()
        try:
            return self._run()
        finally:
            if lock is not None:
                lock.close()                                          # بستنِ فایل قفل را آزاد می‌کند

    def _run(self) -> dict:
        """بدنهٔ ``run`` (بدونِ قفل)."""
        self._load_robots()
        queue: list[str] = [self.start]
        seen: set[str] = {self.start}
        for sm in self.robots.sitemaps():                          # نقشهٔ سایتِ معرفی‌شده در robots (اگر بود) به صف می‌رود
            self._queue_sitemap(sm, queue, seen)
        fetched = 0
        while queue and fetched < self.cfg.max_pages:
            url = queue.pop(0)
            rec = self.index["pages"].get(url)
            if rec and rec.get("status") in (403, 404, 410) and self.cfg.resume:
                continue                                              # «نیست» بودنِ قطعی دوباره پرسیده نمی‌شود (۵xx و قطعیِ شبکه دوباره تلاش می‌شود)
            html = ""
            if self.cfg.resume and (not rec or rec.get("status") == 200):
                html = self.recovered_html(url)                      # ⇐ index.json گم‌شده/ناقص هم مشکلی نیست
                if html and not rec:
                    self.index["pages"][url] = {"status": 200, "type": "text/html", "file": self.page_path(url).name, "final": "", "at": "recovered"}
            if not html:
                code, ctype, body, final = self.fetcher.get(url)
                fetched += 1
                if code == 0 or code >= 400 or (ctype and "html" not in ctype):
                    self.index["pages"][url] = {"status": code, "type": ctype}
                    continue
                html = body.decode("utf-8", "replace")
                tmp = self.page_path(url).with_suffix(".part")          # اتمیک: خزشِ کشته‌شده فایلِ نیمه‌کاره بر جا نگذارد
                tmp.write_text(html, encoding="utf-8")
                tmp.replace(self.page_path(url))
                fin = normalize_url(final)
                self.index["pages"][url] = {"status": code, "type": ctype, "file": self.page_path(url).name, "final": fin if fin != url else "",
                                            "at": time.strftime("%Y-%m-%dT%H:%M:%S")}
                if fetched % 20 == 0:
                    self.save_index()
                    self.log(f"{fetched} صفحه گرفته شد؛ {len(queue)} در صف")
            if url == self.start and not self.lang_prefixes:
                self.lang_prefixes = discover_languages(html, url)
                self.index["languages"] = self.lang_prefixes
                home = next((l for l, pre in self.lang_prefixes.items() if pre == "/"), "")
                self._wanted = set(self.cfg.languages or ([home] if home else []))
                if self._wanted and not (self._wanted & set(self.lang_prefixes)):
                    self._wanted = {home} if home else set()
                origin = f"{up.urlsplit(self.start).scheme}://{up.urlsplit(self.start).netloc}"
                for lang in sorted(self._wanted):                       # صفحهٔ اصلیِ زبان‌های دیگرِ خواسته‌شده را هم به صف می‌گذاریم (منوی زبان معمولاً پیوندِ HTML نیست)
                    pre = self.lang_prefixes.get(lang, "/")
                    seed = normalize_url(origin + pre) if pre != "/" else ""
                    if seed and seed not in seen:
                        seen.add(seed)
                        queue.append(seed)
            for link in extract_links(html, url):
                if link in seen:
                    continue
                seen.add(link)
                if self.accepts(link):
                    queue.append(link)
                else:
                    self.index["skipped"].append(link)
        self.index["stats"] = {"fetched_now": fetched, "pages_total": sum(1 for r in self.index["pages"].values() if r.get("status") == 200),
                               "left_in_queue": len(queue), "requests": self.fetcher.requests_made, "max_pages": self.cfg.max_pages}
        self.index["skipped"] = sorted(set(self.index["skipped"]))[:400]
        self.save_index()
        return self.index

    def _queue_sitemap(self, url: str, queue: list[str], seen: set[str]) -> None:
        """نقشهٔ سایت (XML) را می‌خواند و نشانی‌های ``<loc>`` ِ آن را به صف می‌افزاید (تا یک سطحِ نقشهٔ تو در تو)."""
        code, _ct, body, _f = self.fetcher.get(url, max_bytes=2_000_000)
        if code != 200:
            return
        for loc in re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", body.decode("utf-8", "replace")):
            u = normalize_url(loc)
            if u.endswith(".xml") and "sitemap" in u and u not in seen:
                seen.add(u)
                self._queue_sitemap(u, queue, seen)
            elif u and u not in seen:
                seen.add(u)
                if self.accepts(u):
                    queue.append(u)

    # ---- فایل‌های ثابت (عکس، لوگو، کاتالوگ)

    def download_asset(self, url: str) -> str:
        """یک فایلِ ثابت (عکس/لوگو/PDF) را می‌گیرد و نامِ فایل را برمی‌گرداند؛ از قبل گرفته‌شده دوباره گرفته نمی‌شود. شکست ⇒ ''."""
        url = normalize_url(url)
        if not url or host_key(url) != self.host or not self.robots.allowed(url):
            return ""
        rec = self.index["assets"].get(url)
        if rec and rec.get("file") and (self.out / "assets" / rec["file"]).exists():
            return rec["file"]
        guess = f"{file_key(url)}.{ext_of(url)}" if ext_of(url) else ""
        if guess and (self.out / "assets" / guess).exists() and (self.out / "assets" / guess).stat().st_size > 0:
            self.index["assets"][url] = {"status": 200, "type": "", "file": guess, "bytes": (self.out / "assets" / guess).stat().st_size}   # index.json گم‌شده ⇒ از روی فایلِ موجود
            return guess
        fetch = getattr(self.fetcher, "get_ranged", None) or self.fetcher.get             # گیرندهٔ ساختگیِ آزمون Range ندارد
        code, ctype, body, _final = fetch(url, max_bytes=MAX_ASSET_BYTES)
        if code != 200 or not body or ctype.startswith("text/html"):
            self.index["assets"][url] = {"status": code, "type": ctype}
            return ""
        ext = ext_of(url) or {"image/png": "png", "image/jpeg": "jpg", "image/webp": "webp", "image/svg+xml": "svg"}.get(ctype, "bin")
        name = f"{file_key(url)}.{ext}"
        (self.out / "assets" / name).write_bytes(body)
        self.index["assets"][url] = {"status": code, "type": ctype, "file": name, "bytes": len(body)}
        return name
