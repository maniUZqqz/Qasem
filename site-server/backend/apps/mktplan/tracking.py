"""لینکِ ردیابی‌شدهٔ هر کارِ برنامه: ``/go/<شناسه>/`` با UTM به صفحهٔ درستِ مقصد، وصل به لینک‌های کمپینِ ``nm_insight``.

چرا (۱۲/۰۵): هیچ کارِ برنامه لینکِ ردیابی‌شده نداشت (نه ``/go/`` نه ``utm_``)؛ بایو و فراخوان‌ها نشانیِ خام می‌دادند، پس معلوم نبود کدام پست/ریلز/ایمیل بازدیدکننده و
ثبت‌نام آورد. حالا هر کارِ محتوایی یک ``CampaignLink`` در NM می‌گیرد؛ کلیک در گزارش‌های «کنترل بازدید» (کمپین‌ها / QR) دیده می‌شود و UTMِ ``utm_content=<کلیدِ کار>`` به مقصد می‌رسد.

مقصد (``landing_for``): کارِ «خطِ محصول» ⇒ صفحهٔ همان محصولِ شاخص (اگر در سایت ثبت است)؛ نگرانیِ «سایز و کد» ⇒ صفحهٔ محصولِ همان خط؛ بقیه ⇒ صفحهٔ شروع/ثبت‌نام
(اپ یا وب‌سایتِ ثبت‌شدهٔ فروشگاه). شناسه پایدار است (``p<برنامه>-<کلید>``)؛ اجرای دوباره همان لینک را برمی‌گرداند. بُعدِ فروشگاه در ``utm_campaign`` (``s<فروشگاه>-<برنامه>``) و
``notes`` (``store=…;plan=…;item=…``) است تا گزارش بر پایهٔ فروشگاه فیلتر شود. هیچ‌چیز منتشر نمی‌شود؛ نبودِ nm_insight یا هر خطایی ⇒ کار بی‌لینک ادامه می‌دهد.
"""
from __future__ import annotations

import logging
import re

from django.conf import settings

logger = logging.getLogger(__name__)

#: نوع‌های کارِ متنی که لینک می‌گیرند؛ کانالِ nm_insight برای هر کدام
CHANNEL = {"profile": "instagram", "post": "instagram", "carousel": "instagram", "story": "instagram", "reel": "instagram", "line_post": "instagram",
           "email": "email", "sms": "sms", "dm": "direct"}
LINK_KINDS = tuple(CHANNEL)
#: خطِ «لینکِ ردیابی‌شده» در انتهای پیش‌نویس (برچسبِ ثابت ⇒ جایگزینیِ بی‌اثرِ تکرارپذیر)
LINE_LABEL = "لینکِ ردیابی‌شده"
_LINE = re.compile(rf"^{LINE_LABEL}:.*$", re.M)


def available() -> bool:
    """آیا ``nm_insight`` نصب و در این نمونه فعال است (مدلِ ``CampaignLink``)؟"""
    if not getattr(settings, "NM_INSIGHT_ON", False):
        return False
    try:
        from nm_insight.models import CampaignLink  # noqa: F401

        return True
    except Exception:  # noqa: BLE001 — بسته نصب نیست
        return False


def public_base() -> str:
    """نشانیِ عمومیِ NM (``PUBLIC_BASE_URL``) که ``/go/<شناسه>/`` رویش است؛ خالی ⇒ ''."""
    raw = getattr(settings, "PUBLIC_BASE_URL", "") or (getattr(settings, "UPMARKET_PUBLISHING", {}) or {}).get("PUBLIC_BASE_URL", "")
    return str(raw or "").rstrip("/")


def slug_for(plan, item) -> str:
    """شناسهٔ پایدارِ لینک: ``p<شناسهٔ برنامه>-<کلیدِ کار>`` (حروفِ کوچکِ لاتین، رقم و خط‌تیره؛ ≤۶۰)."""
    base = re.sub(r"[^a-z0-9]+", "-", f"p{plan.pk}-{item.key}".lower()).strip("-")
    return base[:60]


def variant_of(plan, item) -> int:
    """شمارهٔ کار در میانِ کارهای هم‌زاویه (همان منطقِ ``producers._variant``): ۰ برای اولی، ۱ برای دومی…؛ زاویهٔ خالی ⇒ ۰."""
    pillar = (item.meta or {}).get("pillar") or ""
    if not pillar:
        return 0
    n = 0
    for other in plan.items.order_by("day", "order", "id"):
        if other.pk == item.pk:
            return n
        if other.kind in ("post", "carousel", "story", "reel", "email") and (other.meta or {}).get("pillar") == pillar:
            n += 1
    return n


def landing_for(item, f: dict, variant: int = 0) -> tuple[str, str]:
    """⇒ (نشانیِ مقصد، دلیل: product | register | site). مقصدِ نامعلوم ⇒ ('', '').

    کارِ «نگرانیِ سایز و کد»: مقصد صفحهٔ محصولِ **همان خطی** است که متنِ کار از آن حرف می‌زند (``variant`` همان چرخشِ موضوعِ ``drafts._subject_row``)،
    نه همیشه اولین خط (۱۲/۰۶: ریلزِ «اتصالِ سریع» به صفحهٔ آبپاش می‌رفت)."""
    line = (item.meta or {}).get("line") or {}
    if line.get("site_url"):
        return str(line["site_url"]), "product"
    pillar = (item.meta or {}).get("pillar") or ""
    if pillar == "objection":
        from . import drafts

        row = drafts._size_concern(f, pillar, variant)
        if row is None:
            row = next((s for s in (f.get("subjects") or []) if s.get("url") and s.get("variants")), None)
        if row and row.get("url"):
            return str(row["url"]), "product"
    site = str(f.get("site") or "")
    return (site, "register") if site else ("", "")


def ensure_link(plan, item, f: dict) -> dict:
    """لینکِ ردیابی‌شدهٔ کار را می‌سازد یا همان را برمی‌گرداند و در ``item.meta['link']`` می‌گذارد. ⇒ {slug، url، target، why، clicks} یا {}.

    ورودی: plan، item، f (``facts.store_facts``). مدل‌ها ⇐ نوشتن: ``nm_insight.CampaignLink`` (فقط ساخت/به‌روزرسانیِ مقصد). nm_insight نبود، مقصد نبود یا
    نشانیِ عمومی ست نبود ⇒ {} بی‌خطا. لینکِ کارِ تمام‌شده (done/skipped) دست نمی‌خورد."""
    if item.kind not in LINK_KINDS or not available():
        return {}
    target, why = landing_for(item, f, variant_of(plan, item))
    base = public_base()
    if not target or not base:
        return {}
    from nm_insight.models import CampaignLink

    slug = slug_for(plan, item)
    channel = CHANNEL[item.kind]
    store_id = plan.store_id
    defaults = {
        "name": f"{plan.store.name} — {item.title}"[:120], "target_url": target[:500], "channel": channel, "utm_source": "nm-plan" if channel == "instagram" else channel,
        "utm_medium": "social" if channel == "instagram" else "campaign", "utm_campaign": f"s{store_id}-{plan.key}"[:150], "utm_content": item.key[:150],
        "notes": f"store={store_id};plan={plan.key};item={item.key}",
    }
    row = CampaignLink.objects.filter(slug=slug).first()
    if row is None:
        row = CampaignLink.objects.create(slug=slug, **defaults)
    elif not item.decision and row.target_url != defaults["target_url"]:
        row.target_url = defaults["target_url"]
        row.save(update_fields=["target_url"])
    link = {"slug": slug, "url": f"{base}/go/{slug}/", "target": row.target_url, "why": why, "clicks": int(row.clicks_count or 0)}
    item.meta = {**(item.meta or {}), "link": link}
    return link


def strip_link(text: str) -> str:
    """پیش‌نویس بی‌خطِ «لینکِ ردیابی‌شده: …» (و بی‌خطِ خالیِ اضافه)؛ برای سنجیدنِ «هنوز همان متنِ سازنده است؟» در اصلاح‌ها (لینک متنِ مالک حساب نمی‌شود)."""
    out = _LINE.sub("", text or "")
    return re.sub(r"\n{3,}", "\n\n", out).rstrip("\n") if out != (text or "") else (text or "")


def link_line_of(text: str) -> dict:
    """لینکِ ردیابی‌شدهٔ داخلِ پیش‌نویس (اگر هست) به‌صورتِ {"url": …}؛ نبود ⇒ {}."""
    m = _LINE.search(text or "")
    return {"url": m.group(0).split(":", 1)[1].strip()} if m else {}


def carry_link(old_text: str, new_text: str) -> str:
    """متنِ تازه با همان خطِ لینکِ ردیابیِ متنِ قدیم (اگر داشت)؛ بی‌لینکِ قدیم ⇒ همان متنِ تازه."""
    return with_link(new_text, link_line_of(old_text))


def with_link(text: str, link: dict) -> str:
    """پیش‌نویس با خطِ «لینکِ ردیابی‌شده: …» در انتها (جایگزینیِ خطِ قبلی؛ بی‌اثرِ تکرارپذیر). بی‌لینک ⇒ همان متن."""
    if not link or not link.get("url"):
        return text
    line = f"{LINE_LABEL}: {link['url']}"
    if _LINE.search(text or ""):
        return _LINE.sub(line, text, count=1)
    note = "فقط پیش‌نویس است؛ چیزی خودکار منتشر نمی‌شود."
    if note in (text or ""):
        i = text.index(note)
        return text[:i].rstrip("\n") + "\n" + line + "\n\n" + text[i:]
    return (text or "").rstrip("\n") + "\n" + line


def apply(plan, item, f: dict) -> bool:
    """لینک را برای کار می‌سازد و (برای متنِ دست‌نخوردهٔ بی‌تصمیم) به پیش‌نویس و کارِ بوردِ کمپین می‌افزاید. ⇒ آیا چیزی عوض شد؟ هیچ‌وقت استثنا نمی‌دهد."""
    try:
        if item.decision in ("done", "skipped"):
            return False
        link = ensure_link(plan, item, f)
        if not link:
            return False
        meta = item.meta or {}
        if item.kind in ("post", "carousel", "story", "reel", "email", "sms", "dm", "profile", "line_post") and item.draft and not (meta.get("edited") or meta.get("adopted")):
            old = item.draft
            new = with_link(old, link)
            if new != old:
                item.draft = new
                from apps.campaigns.tasks_board import CampaignTask
                from . import refs

                for r in refs.of_type(item, "campaign_task"):
                    t = CampaignTask.objects.filter(pk=r["id"]).first()
                    if t is not None and t.state not in (CampaignTask.State.DONE, CampaignTask.State.DROPPED) and (t.detail or "").startswith(old):
                        t.detail = new + t.detail[len(old):]
                        t.save(update_fields=["detail", "updated_at"])
                if item.kind == "sms":                    # ارسالِ گروهیِ پیش‌نویس هم همان متن را با لینکِ ردیابی بگیرد (نه نشانیِ خام)
                    sync_broadcasts(item)
        return True
    except Exception as exc:  # noqa: BLE001 — لینک فقط یک کمک است؛ کار بی‌آن ادامه می‌دهد
        logger.info("mktplan.tracking: link for %s failed: %s", getattr(item, "key", "?"), exc)
        return False


def refresh_clicks(plan) -> int:
    """شمارِ کلیکِ هر لینکِ برنامه را از nm_insight در ``meta.link.clicks`` به‌روز می‌کند. ⇒ تعدادِ لینک‌های به‌روزشده."""
    if not available():
        return 0
    from nm_insight.models import CampaignLink

    n = 0
    links = {l["slug"]: it for it in plan.items.all() for l in [(it.meta or {}).get("link") or {}] if l.get("slug")}
    for row in CampaignLink.objects.filter(slug__in=list(links)):
        it = links[row.slug]
        link = dict((it.meta or {}).get("link") or {})
        if link.get("clicks") != int(row.clicks_count or 0):
            link["clicks"] = int(row.clicks_count or 0)
            it.meta = {**(it.meta or {}), "link": link}
            it.save(update_fields=["meta", "updated_at"])
            n += 1
    return n


# ----------------------------------------------------------------------------- نشانیِ پایه و ارسالِ گروهی (۱۲/۰۶)

_IP_HOST = re.compile(r"^\d{1,3}(?:\.\d{1,3}){3}$")


def base_problem(base: str | None = None) -> str:
    """هشدارِ فارسی اگر نشانیِ عمومیِ لینک‌های ردیابی (``PUBLIC_BASE_URL``) برای انتشارِ واقعی مناسب نیست؛ مناسب (دامنهٔ https بی‌پورتِ خاص) ⇒ ''.

    چرا: لینکِ «http://87.107.160.17:8040/go/…» در کپشن و پیامک، برای مخاطبِ ایرانی مشکوک و ناپایدار است و با عوض‌شدنِ سرور از کار می‌افتد. ورودی: base
    (پیش‌فرض ``public_base()``). مشکل‌ها: آی‌پیِ خام، localhost، http بی‌TLS، پورتِ غیراستاندارد؛ بی‌نشانی ⇒ هشدارِ «تنظیم نشده». فقط می‌خواند."""
    from urllib.parse import urlparse

    raw = (public_base() if base is None else str(base or "")).strip()
    if not raw:
        return "نشانیِ عمومیِ NM (PUBLIC_BASE_URL) تنظیم نشده؛ لینکِ ردیابی ساخته نمی‌شود."
    u = urlparse(raw)
    host = (u.hostname or "").lower()
    bad = []
    if _IP_HOST.match(host) or host in ("localhost", "127.0.0.1", "0.0.0.0"):
        bad.append("آی‌پیِ خام")
    if u.scheme != "https":
        bad.append("http بی‌رمزنگاری")
    if u.port not in (None, 80, 443):
        bad.append(f"پورتِ غیراستاندارد ({u.port})")
    if not bad:
        return ""
    return (f"لینک‌های ردیابی روی «{raw}» ساخته می‌شود ({'، '.join(bad)}). پیش از انتشارِ واقعی دامنهٔ https را در PUBLIC_BASE_URL بگذارید و "
            "«manage.py mktplan_repair --store <شناسه> --only links» را اجرا کنید تا همهٔ لینک‌های پیش‌نویس‌ها یک‌جا عوض شود.")


def sendable(text: str) -> str:
    """متنِ پیش‌نویس برای ارسال به مخاطب (پیامک/ارسالِ گروهی): خطِ «لینکِ ردیابی‌شده: URL» برداشته می‌شود و URL جای نشانیِ خامِ سایت (اگر در متن بود) می‌نشیند،
    وگرنه به‌صورتِ یک خطِ تنها می‌آید. متنِ بی‌لینک دست‌نخورده است. بی‌اثرِ تکرارپذیر."""
    m = _LINE.search(text or "")
    if m is None:
        return str(text or "")
    url = m.group(0).split(":", 1)[1].strip()
    body = re.sub(r"\n{3,}", "\n\n", _LINE.sub("", text)).rstrip("\n")
    raw = re.search(r"https?://(?:[A-Za-z0-9-]+\.)+[A-Za-z]{2,}/?(?=\s|$)", body)
    if raw and "/go/" not in raw.group(0):
        return body[:raw.start()] + url + body[raw.end():]
    return body + "\n" + url


def sync_broadcasts(item, *, brand_pairs: list[tuple[str, str]] | None = None) -> int:
    """پیش‌نویسِ ارسالِ گروهیِ وصل‌شدهٔ کار (``refs.broadcast``، وضعیتِ DRAFT) را با متنِ فعلیِ کار هم‌خوان می‌کند (نامِ فارسیِ برند + لینکِ ردیابی). ⇒ شمارِ ارسال‌های به‌روزشده.

    متنی که مالک عوض کرده دست نمی‌خورد: «دست‌نخورده» یعنی متنِ فعلیِ ارسال، پس از جایگزینیِ نامِ لاتینِ برند و برداشتنِ لینکِ ردیابی، همان متنِ کار (بی‌لینک) است. مثال: کارِ
    پیامک که «ABAone: …» بود و ارسالِ گروهی هنوز همان را داشت. ``brand_pairs`` = [(لاتین، فارسی)]؛ ارسالِ تأییدشده/ارسال‌شده هرگز تغییر نمی‌کند."""
    from apps.common import fatext
    from apps.inbox.models import Broadcast

    from . import refs

    want = sendable(item.draft or "")
    if not want:
        return 0
    n = 0
    base = strip_link(item.draft or "")
    for r in refs.of_type(item, "broadcast"):
        b = Broadcast.objects.filter(pk=r["id"], status=Broadcast.Status.DRAFT).first()
        if b is None or b.text == want:
            continue
        cur = str(b.text or "")
        for latin, fa in brand_pairs or []:
            cur = fatext.replace_latin_brand(cur, latin, fa)
        if cur == want or cur == base:
            b.text = want
            b.save(update_fields=["text", "updated_at"])
            n += 1
    return n

