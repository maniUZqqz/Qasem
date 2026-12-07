"""هماهنگ‌کنندهٔ ورود: خزش ⇒ فایل‌های ثابت ⇒ snapshot ⇒ (سبک‌کردن) ⇒ ساختِ فروشگاه. هم فرمانِ ``site_store_import`` و هم API/Celery از همین‌جا می‌روند.

مراحل ثبت در ``SiteImport.state`` (PENDING ⇒ CRAWLING ⇒ BUILDING ⇒ DONE/FAILED) و پیامِ فارسیِ مرحله در ``message``.

**حجم:** پیش‌فرض «سبک» است (``lean.ImportOptions``): فقط عکسِ محصول‌های مهم گرفته می‌شود، فروشگاه فقط محصول‌های مهم را می‌گیرد و دادهٔ خامِ خزش (صفحه‌ها و عکس‌ها)
پس از ورود پاک می‌شود؛ فقط ``NM_DATA_DIR/site_crawls/<میزبان>/snapshot.json`` (حقایقِ استخراج‌شده، کمتر از چند مگابایت) می‌ماند. یک «بستهٔ فشرده» (``export_pack``) هم
می‌شود از روی خزشِ خام ساخت (حقایق + عکسِ کوچکِ محصول‌های مهم) و فروشگاه را بدونِ خزشِ دوباره و بدونِ نگه‌داشتنِ خزشِ خام از روی آن ساخت (``source_dir``).
"""
from __future__ import annotations

import json
import logging
import re
import shutil
import time
import urllib.parse as up
from pathlib import Path
from typing import Callable

from django.conf import settings
from django.contrib.auth.models import User
from django.utils import timezone

from apps.stores.models import Store

from . import branding, lean as L, snapshot as S
from .crawler import CrawlConfig, CrawlError, SiteCrawler, file_key, host_key, normalize_url
from .importer import Importer
from .lean import ImportOptions
from .models import SiteImport

logger = logging.getLogger(__name__)
API_MAX_PAGES = 400


def crawl_dir_for(url: str) -> Path:
    """پوشهٔ خزشِ یک سایت: ``NM_DATA_DIR/site_crawls/<میزبان>``."""
    return Path(settings.NM_DATA_DIR) / "site_crawls" / (host_key(url) or "site")


def public_guard(url: str) -> bool:
    """ضدِ SSRF: True فقط اگر میزبانِ نشانی به IPِ عمومی برسد (``services.safenet``)."""
    from services import safenet

    try:
        safenet._prepare(url, safenet.default_resolver)
        return True
    except safenet.FetchError:
        return False


def check_url(url: str, *, guard: bool = True) -> str:
    """نشانیِ ورودی را استاندارد و (در حالتِ guard) از نظرِ ایمنی می‌سنجد؛ خطا ⇒ ``CrawlError`` با پیامِ فارسی."""
    u = normalize_url(url if "://" in (url or "") else f"https://{url}")
    if not u:
        raise CrawlError("نشانیِ سایت معتبر نیست.")
    if guard and not public_guard(u):
        raise CrawlError("این نشانی از بیرون در دسترس نیست یا به شبکهٔ داخلی اشاره می‌کند.")
    return u


def _set(rec: SiteImport | None, state: str, message: str = "") -> None:
    """وضعیت و پیامِ ورود را (اگر رکورد هست) ذخیره می‌کند."""
    if rec is not None:
        rec.state, rec.message = state, message[:300]
        rec.save(update_fields=["state", "message", "updated_at"])


#: هر چند ثانیه یک‌بار «ضربان» (به‌روزرسانیِ ``updated_at``) می‌خورد تا ورودِ زنده با ورودِ نیمه‌کارِ مانده (``SiteImport.objects.expire_stale``) اشتباه نشود
HEARTBEAT_S = 15.0


def _beating(rec: SiteImport | None, log: Callable[[str], None]) -> Callable[[str], None]:
    """تابعِ ``log`` را می‌پیچد: پیام را می‌نویسد و (حداکثر هر ``HEARTBEAT_S`` ثانیه) ``updated_at`` ِ رکوردِ ورود را تازه می‌کند.

    ورودی: rec (می‌تواند None باشد)، log(پیام)؛ خروجی: تابعِ log. اثر جانبی: یک UPDATE ِ سبک روی ``SiteImport`` (بی‌اثر بر وضعیت و پیام)."""
    last = {"t": 0.0}

    def beat(msg: str) -> None:
        """پیام را لاگ می‌کند و در صورتِ لزوم ضربان می‌زند."""
        log(msg)
        now = time.monotonic()
        if rec is not None and rec.pk and now - last["t"] >= HEARTBEAT_S:
            last["t"] = now
            SiteImport.objects.filter(pk=rec.pk).update(updated_at=timezone.now())

    return beat


def _write_json(path: Path, data: dict, *, indent: int | None = None) -> int:
    """JSON را (UTF-8، فارسی خوانا) می‌نویسد و اندازهٔ فایل را برمی‌گرداند؛ پوشهٔ مقصد را می‌سازد."""
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(data, ensure_ascii=False, indent=indent, separators=None if indent else (",", ":"))
    path.write_text(text, encoding="utf-8")
    return len(text.encode("utf-8"))


def crawl_site(url: str, *, languages: list[str] | None = None, max_pages: int = 800, delay: float = 1.0, guard: bool = False, resume: bool = True,
               download_assets: bool = True, log: Callable[[str], None] | None = None, options: ImportOptions | None = None) -> tuple[Path, dict]:
    """سایت را می‌خزد، فایل‌های ثابتِ لازم (CSS، لوگو، عکسِ محصول) را می‌گیرد و snapshot را می‌سازد و ذخیره می‌کند. ⇒ (پوشهٔ خزش، snapshotِ کامل).

    ``options`` (پیش‌فرض سبک): فقط عکسِ محصول‌هایی گرفته می‌شود که ورودِ سبک نگه می‌دارد (``lean.slim_snapshot``)؛ ``ImportOptions.full()`` همهٔ عکس‌ها."""
    opts = options or ImportOptions()
    out = crawl_dir_for(url)
    cfg = CrawlConfig(start_url=url, out_dir=out, delay=delay, max_pages=max_pages, languages=languages or [], resume=resume,
                      guard=public_guard if guard else None)
    crawler = SiteCrawler(cfg, log=log)
    crawler.run()
    snap = S.build_snapshot(out)
    if download_assets:
        want = S.wanted_assets(L.slim_snapshot(snap, opts))
        if log:
            log(f"{len(want)} فایلِ ثابت (CSS، لوگو، عکسِ محصول‌های مهم) برای گرفتن")
        for i, a in enumerate(want, 1):
            crawler.download_asset(a)
            if i % 25 == 0:
                crawler.save_index()
                if log:
                    log(f"{i} از {len(want)} فایل")
        crawler.save_index()
        snap = S.build_snapshot(out)                              # دوباره: حالا CSS دانلود شده و رنگ‌ها و لوگو درست حل می‌شوند
    _write_json(out / "snapshot.json", snap, indent=1)
    return out, snap


def load_snapshot(src: Path) -> dict:
    """snapshot را از پوشهٔ خزش می‌خواند: اگر صفحه‌های خام هست از روی آن‌ها می‌سازد؛ وگرنه ``snapshot.json`` (بستهٔ فشرده یا خزشِ پاک‌شده). نبودِ هر دو ⇒ ``CrawlError``."""
    src = Path(src)
    if (src / "pages").is_dir() and (src / "index.json").exists():
        return S.build_snapshot(src)
    f = src / "snapshot.json"
    if f.exists():
        return json.loads(f.read_text(encoding="utf-8"))
    raise CrawlError(f"دادهٔ خزش یا snapshot.json در «{src}» نیست.")


def purge_raw(crawl_dir: str | Path) -> int:
    """دادهٔ خامِ خزش (``pages/``، ``assets/``، ``index.json``، قفل) را پاک می‌کند و فقط ``snapshot.json`` را نگه می‌دارد. ⇒ بایتِ آزادشده.

    ایمنی: فقط پوشه‌ای که زیرِ ``NM_DATA_DIR/site_crawls/`` است و فقط همین زیرپوشه‌ها/فایل‌های شناخته‌شده؛ هر پوشهٔ دیگر (مثلاً بستهٔ فشردهٔ بیرون از دادهٔ NM) دست‌نخورده."""
    base = (Path(settings.NM_DATA_DIR) / "site_crawls").resolve()
    d = Path(crawl_dir).resolve()
    if base not in d.parents:
        return 0
    freed = 0
    for sub in ("pages", "assets"):
        p = d / sub
        if p.is_dir():
            freed += sum(f.stat().st_size for f in p.rglob("*") if f.is_file())
            shutil.rmtree(p, ignore_errors=True)
    for name in ("index.json", ".crawl.lock"):
        f = d / name
        if f.is_file():
            freed += f.stat().st_size
            f.unlink()
    return freed


def export_pack(source_dir: str | Path, out_dir: str | Path, options: ImportOptions | None = None, *, log: Callable[[str], None] | None = None) -> dict:
    """از روی یک خزشِ خام «بستهٔ فشرده» می‌سازد: ``snapshot.json`` (فقط محصول‌های مهم) + ``index.json`` + ``assets/`` (فقط عکسِ همان محصول‌ها، کوچک‌شده).

    بسته خودش یک «پوشهٔ خزشِ کوچک» است: ``run_import(source_dir=بسته)`` یا فرمانِ ``--source-dir`` فروشگاه را از روی آن می‌سازد، بدونِ خزش. لوگوی عکسی
    بدونِ فشرده‌سازی کپی می‌شود (لوگوی SVG داخلِ snapshot است). عکسِ گم‌شده شمرده می‌شود و ورود را نمی‌خواباند.
    خروجی: {products، images، bytes (عکس‌ها)، snapshot_bytes، missing، categories}. چیزی در دیتابیس نمی‌نویسد."""
    opts = options or ImportOptions()
    src, out = Path(source_dir), Path(out_dir)
    snap = L.slim_snapshot(load_snapshot(src), opts)
    index = {}
    if (src / "index.json").exists():
        index = json.loads((src / "index.json").read_text(encoding="utf-8")).get("assets", {})
    logo = snap["site"].get("logo") or {}
    todo: list[tuple[str, bool]] = ([(logo["url"], True)] if logo.get("kind") == "img" and logo.get("url") else [])
    todo += [(im["url"], False) for p in snap["products"] for im in p["images"]]
    assets: dict[str, dict] = {}
    size = missing = 0
    (out / "assets").mkdir(parents=True, exist_ok=True)
    for url, is_logo in todo:
        url = normalize_url(url)
        if url in assets:
            continue
        rec = index.get(url) or {}
        f = src / "assets" / (rec.get("file") or "-")
        if not rec.get("file") or not f.is_file():
            missing += 1
            continue
        raw = f.read_bytes()
        conv = (raw, f.suffix.lstrip(".") or "bin") if is_logo else L.convert_image(raw, opts)
        if conv is None:
            missing += 1
            continue
        data, ext = conv
        name = f"{file_key(url)}.{ext}"
        (out / "assets" / name).write_bytes(data)
        assets[url] = {"status": 200, "file": name, "bytes": len(data)}
        size += len(data)
    _write_json(out / "index.json", {"assets": assets})
    sb = _write_json(out / "snapshot.json", snap)
    res = {"products": len(snap["products"]), "images": len(assets), "bytes": size, "snapshot_bytes": sb, "missing": missing, "categories": len(snap["categories"])}
    if log:
        log(f"بسته: {res['products']} محصول، {res['images']} عکس ({size // 1024} کیلوبایت)، snapshot ({sb // 1024} کیلوبایت)، عکسِ گم‌شده {missing}")
    return res


def run_import(url: str, *, owner: User, store: Store | None = None, languages: list[str] | None = None, max_pages: int = 800, delay: float = 1.0,
               brief: dict | None = None, name: str = "", crawl: bool = True, download_images: bool = True, guard: bool = False,
               record: SiteImport | None = None, log: Callable[[str], None] | None = None, options: ImportOptions | None = None,
               source_dir: str | Path | None = None) -> SiteImport:
    """ورودِ کامل. ⇒ رکوردِ SiteImport (state=DONE/FAILED).

    * ``crawl=False`` ⇒ از دادهٔ ذخیره‌شدهٔ قبلی (صفحه‌های خام یا ``snapshot.json``) می‌سازد؛ دادهٔ نبود ⇒ خزش.
    * ``source_dir`` ⇒ از آن پوشه (مثلاً بستهٔ فشردهٔ ``export_pack``) می‌سازد، بی‌خزش و بی‌شبکه؛ حقایقِ سبک‌شده در ``NM_DATA_DIR/site_crawls/<میزبان>/snapshot.json`` ذخیره می‌شود.
    * ``options`` (پیش‌فرض سبک): نگاه کنید به ``lean.ImportOptions``. بعد از یک خزشِ خودِ همین اجرا، دادهٔ خام پاک می‌شود مگر ``options.keep_raw``.
    * ``store`` ندادید ولی همین مالک همین سایت را پیش‌تر وارد کرده بود ⇒ همان فروشگاه به‌روز می‌شود (اجرای دوباره فروشگاهِ دوم نمی‌سازد)."""
    opts = options or ImportOptions()
    url = check_url(url, guard=guard)
    if store is None:                                              # همین سایت پیش‌تر برای همین مالک ساخته شده ⇒ همان فروشگاه به‌روز می‌شود، نه فروشگاهِ تازه
        prior = (SiteImport.objects.filter(owner=owner, host=host_key(url), store__isnull=False).exclude(pk=getattr(record, "pk", None)).select_related("store").first())
        store = prior.store if prior is not None else None
    rec = record or SiteImport.objects.create(owner=owner, store=store, url=url, host=host_key(url), languages=languages or [],
                                              options={"max_pages": max_pages, "delay": delay, "name": name, "download_images": download_images, "lean": opts.to_dict()})
    log = _beating(rec, log or (lambda m: logger.info("site_import[%s]: %s", rec.pk, m)))
    try:
        out = crawl_dir_for(url)
        src = Path(source_dir) if source_dir else out
        rec.crawl_dir = str(src)
        has_data = (out / "index.json").exists() or (out / "snapshot.json").exists()
        own_crawl = source_dir is None and (crawl or not has_data)
        if own_crawl:
            _set(rec, SiteImport.State.CRAWLING, "سایت را می‌خوانم (یک صفحه در ثانیه)")
            out, snap = crawl_site(url, languages=languages, max_pages=max_pages, delay=delay, guard=guard, download_assets=download_images, log=log, options=opts)
        else:
            snap = load_snapshot(src)
        snap = L.slim_snapshot(snap, opts)
        raw_here = (out / "pages").is_dir() or (out / "index.json").exists()
        if not (opts.keep_raw and raw_here):                       # حقایقِ سبک‌شده را (اگر خزشِ خام را نگه نمی‌داریم) به‌جای snapshotِ کامل می‌نویسیم
            _write_json(out / "snapshot.json", snap)
        _set(rec, SiteImport.State.BUILDING, "فروشگاه را از روی سایت می‌سازم")
        crawler = None
        if source_dir is None and download_images and (out / "index.json").exists():
            crawler = SiteCrawler(CrawlConfig(start_url=url, out_dir=out, delay=delay, resume=True, guard=public_guard if guard else None))
        result = Importer(snap, owner=owner, crawl_dir=src, store=store or rec.store, brief=brief, name=name, download_images=download_images,
                          fetch_asset=crawler.download_asset if crawler else None, record=rec, log=log, options=opts).run()
        rec.stats = {**{f"site_{k}": v for k, v in snap["counts"].items()}, **result["stats"], "lean": opts.to_dict(), "selected": snap.get("selected", {})}
        rec.report = {"missing": snap["missing"], "warnings": result["warnings"], "site": {"name": snap["site"]["name"], "colors": snap["site"]["colors"],
                      "phone": snap["site"]["contact"]["phones"][:1], "languages": snap["site"]["languages"]}}
        rec.store = Store.objects.get(pk=result["store_id"])
        if crawler is not None:
            crawler.save_index()
        if own_crawl and not opts.keep_raw:
            freed = purge_raw(out)
            log(f"دادهٔ خامِ خزش پاک شد ({freed // (1024 * 1024)} مگابایت آزاد)؛ فقط snapshot.json ماند")
        _set(rec, SiteImport.State.DONE, f"فروشگاه «{rec.store.name}» ساخته شد")
        rec.save()
    except Exception as exc:  # noqa: BLE001 — هر شکستی با پیامِ فارسی در رکورد می‌ماند
        logger.exception("site_import failed")
        rec.report = {**(rec.report or {}), "error": str(exc)[:500]}
        rec.save(update_fields=["report", "updated_at"])
        _set(rec, SiteImport.State.FAILED, f"ناموفق: {exc}")
        raise
    return rec


def category_totals(store) -> dict[int, dict]:
    """شمارِ واقعیِ سایتِ هر دستهٔ فروشگاه: {شناسهٔ دسته: {families، variants، imported}} (از ``SiteImportItem.data`` که ورودِ سبک ثبت کرد). فروشگاهِ بی‌ورود ⇒ {}.

    برنامهٔ «خط‌های محصول» (apps/mktplan/lines.py) از این برای آمارِ درستِ پوستر/کپشن استفاده می‌کند: ورودِ سبک فقط چند محصولِ شاخص را دارد ولی سایت خانواده/کدِ بیشتری."""
    from .models import SiteImportItem

    out: dict[int, dict] = {}
    for it in SiteImportItem.objects.filter(store=store, kind="category"):
        if isinstance(it.data, dict) and it.data.get("families"):
            out[it.object_id] = it.data
    return out


def refresh_totals(store: Store, *, dry_run: bool = False) -> dict[str, tuple[dict, dict]]:
    """شمارِ هر دستهٔ فروشگاه (``SiteImportItem.data``: families/variants) را با آمارِ **اعلام‌شدهٔ خودِ سایت** (``snapshot.json`` ِ همان ورود) یکی می‌کند.

    برای فروشگاه‌هایی که پیش از قاعدهٔ «شمارِ اعلام‌شده مقدم است» (``lean.with_declared``) وارد شده‌اند: مثلاً «اتصالِ سریع» که سایت ۳۲۵ کالا می‌گوید ولی جدول‌ها ۳۱۸
    می‌شمردند. فقط کلیدی که سایت اعلام کرده عوض می‌شود (چیزِ اعلام‌نشده همان مقدارِ ثبت‌شده می‌ماند) و فقط ``data`` ِ دسته‌ها (نه محصول و عکس). snapshot نبود ⇒ {}.
    ⇒ {نامِ دستهٔ سایت: (قبل، بعد)} فقط برای دسته‌های تغییرکرده؛ ``dry_run`` نمی‌نویسد."""
    from .models import SiteImportItem

    rec = SiteImport.objects.filter(store=store, state=SiteImport.State.DONE).order_by("-id").first() or SiteImport.objects.filter(store=store).order_by("-id").first()
    if rec is None:
        return {}
    f = crawl_dir_for(rec.url) / "snapshot.json"
    if not f.is_file():
        return {}
    try:
        snap = json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    declared = {c["url"]: L.declared_counts(c) for c in snap.get("categories") or [] if c.get("url")}
    changed: dict[str, tuple[dict, dict]] = {}
    for it in SiteImportItem.objects.filter(store=store, kind="category"):
        d = declared.get(it.source_url)
        if not d or not isinstance(it.data, dict):
            continue
        old = {k: int(it.data.get(k) or 0) for k in ("families", "variants")}
        new = {**old, **{k: int(v) for k, v in d.items() if v}}
        if new != old:
            changed[str(it.data.get("site_name") or it.source_url)] = (old, new)
            if not dry_run:
                it.data = {**it.data, **new}
                it.save(update_fields=["data", "updated_at"])
    return changed


def _snapshot_of(store: Store) -> dict:
    """snapshotِ آخرین ورودِ فروشگاه از ``snapshot.json``؛ بی‌ورود/بی‌فایل/ناخوانا ⇒ {}. فقط می‌خواند."""
    rec = SiteImport.objects.filter(store=store, state=SiteImport.State.DONE).order_by("-id").first() or SiteImport.objects.filter(store=store).order_by("-id").first()
    if rec is None:
        return {}
    f = crawl_dir_for(rec.url) / "snapshot.json"
    if not f.is_file():
        return {}
    try:
        return json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def declared_totals(store: Store) -> dict[str, int]:
    """جمعِ آمارِ **اعلام‌شدهٔ خودِ سایت** برای گروه‌های اصلی (depth صفر) ⇒ ``{families، variants، groups}``؛ بدونِ snapshot یا بدونِ آمارِ اعلام‌شده ⇒ ``{}``.

    همان عددی است که «توضیحِ فروشگاه» (``branding.group_lines``) و صفحهٔ فرود می‌گویند (۱۸۷ خانواده، ۲٬۰۹۳ کالا)؛ ارائه و کاتالوگ همین را می‌نویسند نه شمارِ محصولِ ثبت‌شده در
    NM. فقط می‌خواند (``snapshot.json`` ِ آخرین ورود)."""
    snap = _snapshot_of(store)
    fam = var = groups = 0
    for c in snap.get("categories") or []:
        if c.get("depth", 0) != 0:
            continue
        d = L.declared_counts(c)
        if d.get("families"):
            fam += int(d["families"])
            var += int(d.get("variants") or 0)
            groups += 1
    return {"families": fam, "variants": var, "groups": groups} if fam else {}


_GROUP_SENTENCE = re.compile(r"گروه‌های کالا در سایت:[^\n]*")


def refresh_group_sentence(store: Store, *, dry_run: bool = False) -> bool:
    """جملهٔ «گروه‌های کالا در سایت: …» در توضیحِ فروشگاه را با فهرستِ گروه‌های اصلیِ snapshot ِ فعلی (همان که ``branding.group_lines`` می‌سازد) یکی می‌کند. ⇒ آیا عوض شد؟

    چرا (۱۲/۰۶): توضیحِ ABAone هنگامِ ورود ساخته شده و گروهِ «آبپاش» (۵ خانواده، ۶ کالا) را نداشت، در حالی که سایت و دانشِ برند ۱۲ گروه می‌گفتند و ارائه ۱۹۲ خانواده؛ جمعِ
    توضیح ۱۸۷ می‌شد. فقط وقتی این جمله در توضیح هست، فقط خودِ جمله عوض می‌شود (بقیهٔ متنِ مالک دست‌نخورده)؛ بدونِ snapshot یا بدونِ گروهِ دارای آمار ⇒ بی‌اثر. بی‌اثرِ تکرارپذیر."""
    snap = _snapshot_of(store)
    if not snap:
        return False
    groups = branding.group_lines(snap)
    if not groups:
        return False
    new = "گروه‌های کالا در سایت: " + "؛ ".join(groups) + "."
    changed = False
    desc = str(store.description or "")
    m = _GROUP_SENTENCE.search(desc)
    if m is not None and m.group(0) != new:
        changed = True
        if not dry_run:
            store.description = desc[:m.start()] + new + desc[m.end():]
            store.save(update_fields=["description", "updated_at"])
    # «۱) خلاصه: …» در «قوانین کسب‌وکار» (دانشِ برند) نسخهٔ جدایی از توضیح است و همان جمله را دارد؛ با توضیح یکی شود (۱۲/۰۷: ۱۱ گروه بدونِ «آبپاش» می‌ماند، بخشِ ۳ همان متن ۱۲ گروه)
    prof = getattr(store, "profile", None)
    rules = str(getattr(prof, "business_rules", "") or "")
    rm = _GROUP_SENTENCE.search(rules)
    if prof is not None and rm is not None and rm.group(0) != new:
        changed = True
        if not dry_run:
            prof.business_rules = rules[:rm.start()] + new + rules[rm.end():]
            prof.save()
    return changed


def load_brief(path: str | Path | None) -> dict:
    """بریفِ مالک (JSON اختیاری) از فایل؛ همان ``branding.load_brief``."""
    return branding.load_brief(path)


def host_of(url: str) -> str:
    """میزبانِ نشانی (برای نمایش)."""
    return up.urlsplit(url).hostname or ""
