"""نمای کاملِ «صفِ تولید»ِ یک فروشگاه: هر کاری که منتظرِ سرورِ پردازش (GPU) یا در حالِ ساخت است، نه فقط ``jobs.Job``.

چرا (۱۲/۰۵): صفحهٔ «صف تولید» فقط ``jobs.Job`` را می‌خواند، پس وقتی ۲۴ کارِ ABAone (پوستر، موشن، صدا، شخصیت، ویدیوی ارائه) در صفِ ماندگارِ سرورِ پردازش بود
می‌نوشت «صف خالی است… هیچ کاری روی GPU نیست» و شمارنده‌ها صفر بود. این ماژول کارهای واقعیِ صف را از مدل‌های سازنده‌شان جمع می‌کند:

* ``MotionRender`` (ریلز/موشن)، ``Thumbnail`` (پس‌زمینهٔ پوستر)، ``AudioAsset`` (گوینده/موسیقی)، ``CharacterAIJob`` (شخصیتِ برند)، ``DesignExport`` (ویدیو از ارائه)؛
* ``ComputeJob``ِ همین فروشگاه که ردیفِ بالایی ندارد (مثلاً درخواستِ هوش مصنوعیِ منتظر، ``wait.node``).

فقط می‌خواند. هر ردیف: {kind، kind_label، id، title، state، state_label، waiting_node، message، created_at، url}. خروجیِ ``overview(store)``: {rows، counts، node}.
"""
from __future__ import annotations

from django.utils import timezone


def _url(page_key: str, store_id: int) -> str:
    """نشانیِ صفحهٔ پنل برای ردیف (از دفترِ پنل؛ نبود ⇒ '')."""
    try:
        from apps.mktplan import kinds

        return kinds.url_for(page_key, store_id)
    except Exception:  # noqa: BLE001 — فقط یک پیوند است
        return ""


def _row(kind: str, label: str, obj, title: str, state: str, state_label: str, *, waiting: bool = False, message: str = "", url: str = "") -> dict:
    """یک ردیفِ یکدستِ صف."""
    return {"kind": kind, "kind_label": label, "id": obj.pk, "title": (title or label)[:120], "state": state, "state_label": state_label, "waiting_node": waiting,
            "message": (message or "")[:200], "created_at": obj.created_at.isoformat() if getattr(obj, "created_at", None) else "", "url": url}


def _hashes_of(uids: set[str]) -> set[str]:
    """امضای درخواست (``request_hash``)ِ کارهای پردازشیِ ``uids`` (شناسه‌های رشته‌ای)؛ امضای خالی یا شناسهٔ نامعتبر نادیده گرفته می‌شود. فقط می‌خواند."""
    out: set[str] = set()
    if not uids:
        return out
    try:
        import uuid

        from apps.compute.models import ComputeJob

        valid = []
        for u in uids:
            try:
                valid.append(uuid.UUID(str(u)))
            except ValueError:
                continue
        out = {h for h in ComputeJob.objects.filter(uid__in=valid).values_list("request_hash", flat=True) if h}
    except Exception:  # noqa: BLE001 — فقط حذفِ تکراری است
        return set()
    return out


def _job_titles(store, refs) -> dict[int, str]:
    """{شناسهٔ کارِ سایت: «تولید کپشن: نامِ محصول»} برای کارهایی که منتظرِ سرورِ پردازش‌اند.

    ردیفِ منتظر خودش فقط «کارِ منتظرِ سرورِ پردازش» است؛ صاحبِ فروشگاه باید بداند کدام کارش مانده. خطا ⇒ {} (همان عنوانِ کلی می‌ماند).
    """
    ids = {int(r) for r in refs if str(r or "").isdigit()}
    if not ids:
        return {}
    try:
        from apps.jobs.models import Job
        from apps.products.models import Product

        jobs = list(Job.objects.filter(store=store, pk__in=ids))
        wanted = {j.pk: (j.context or {}).get("product_id") for j in jobs}
        names = dict(Product.objects.filter(store=store, pk__in=[p for p in wanted.values() if p]).values_list("pk", "name"))
        return {j.pk: j.get_type_display() + (f": {names[wanted[j.pk]]}" if wanted[j.pk] in names else "") for j in jobs}
    except Exception:  # noqa: BLE001 — فقط زیباییِ عنوان است
        return {}


def overview(store) -> dict:
    """همهٔ کارهای منتظر/در حالِ ساختِ فروشگاه + شمارش‌ها + وضعِ سرورِ پردازش. خطا در یک منبع بقیه را نمی‌خواباند."""
    rows: list[dict] = []
    covered: set[str] = set()                                        # شناسهٔ ComputeJob هایی که ردیفِ دامنه‌ای دارند (دوبار شمرده نشوند)

    try:
        from apps.motion.models import MotionRender as R

        for r in R.objects.filter(store=store, state__in=(R.State.QUEUED, R.State.PREPARING, R.State.WAITING_NODE, R.State.RENDERING)).order_by("id"):
            rows.append(_row("motion", "ریلز / ویدیوی موشن", r, r.title, r.state, r.get_state_display(), waiting=r.state in (R.State.QUEUED, R.State.WAITING_NODE),
                             message=r.message, url=_url("motion", store.pk)))
            if r.job_uid:
                covered.add(str(r.job_uid))
    except Exception:  # noqa: BLE001
        pass
    try:
        from apps.thumbs.models import Thumbnail as T

        for t in T.objects.filter(store=store, state=T.State.WAITING_BG).order_by("id"):
            rows.append(_row("thumbnail", "پوستر / کاور (پس‌زمینهٔ هوش مصنوعی)", t, t.title, t.state, t.get_state_display(), waiting=True, url=_url("thumbnail_maker", store.pk)))
            if t.bg_job:
                covered.add(str(t.bg_job))
    except Exception:  # noqa: BLE001
        pass
    try:
        from apps.ai.audio_library_models import AudioAsset as A

        for a in A.objects.filter(store=store, status__in=(A.Status.PENDING, A.Status.RUNNING)).order_by("id"):
            label = {"SPEECH": "گوینده", "MUSIC": "موسیقیِ زمینه", "SFX": "صدای محیط/افکت"}.get(a.kind, "صدا")
            rows.append(_row("audio", label, a, a.title, a.status, a.get_status_display(), waiting=a.status == A.Status.PENDING,
                             url=_url("audio_speech" if a.kind == "SPEECH" else "audio_music", store.pk)))
            if a.job_uid:
                covered.add(str(a.job_uid))
    except Exception:  # noqa: BLE001
        pass
    try:
        from apps.brandchar.models import CharacterAIJob as C

        for j in C.objects.filter(store=store, state__in=(C.State.QUEUED, C.State.RUNNING)).order_by("id"):
            rows.append(_row("character", "شخصیتِ برند (تصویر)", j, getattr(j, "label", "") or "تصویرِ شخصیتِ برند", j.state, j.get_state_display(), waiting=j.state == C.State.QUEUED,
                             url=_url("brandchar_studio", store.pk)))
            uid = getattr(j, "compute_uid", "") or getattr(j, "job_uid", "")       # ۱۲/۰۷: فیلدِ واقعیِ پیوند «compute_uid» است؛ با «job_uid» کارِ پردازشی دوباره (انگلیسی) شمرده می‌شد
            if uid:
                covered.add(str(uid))
    except Exception:  # noqa: BLE001
        pass
    try:
        from apps.design_studio.models import DesignExport as E

        from apps.compute.models import ComputeJob as CJ

        for e in E.objects.filter(doc__store=store, state__in=(E.State.QUEUED, E.State.RUNNING)).select_related("doc").order_by("id"):
            # خروجیِ ویدیو «RUNNING» ثبت می‌شود ولی تا روشن‌شدنِ سرور در صف است؛ کارِ پردازشیِ همراهش (``info.job``) همان کار است و دوباره شمرده نمی‌شود (۱۲/۰۶)
            uid = str((e.info or {}).get("job") or getattr(e, "job_uid", "") or "")
            job = CJ.objects.filter(uid=uid).first() if uid else None
            waiting = e.state == E.State.QUEUED or (job is not None and job.state == CJ.State.QUEUED)
            rows.append(_row("design_export", "خروجیِ طراحی (ویدیو از ارائه)", e, getattr(e.doc, "title", ""), e.state, "در صفِ سرورِ پردازش" if waiting else e.get_state_display(),
                             waiting=waiting, message=e.message, url=_url("design_deck", store.pk)))
            if uid:
                covered.add(uid)
    except Exception:  # noqa: BLE001
        pass
    try:
        from apps.compute import queue as cq
        from apps.compute.models import ComputeJob as J

        # درخواستِ هم‌امضا (request_hash) که ردیفِ دامنه‌ای‌اش (صدا، موشن، …) نمایش داده شده، دوباره به‌صورتِ «کارِ پردازشی» نمی‌آید؛ و کارهای هم‌امضای باقی‌مانده
        # یک ردیف‌اند (۱۲/۰۷: شش «ساختِ گفتار» کنارِ شش «گوینده» برای شش متن). امضای خالی (کارِ صف‌شدهٔ بی‌هش) هرگز با دیگری یکی حساب نمی‌شود.
        shown_hash = _hashes_of(covered)
        seen: set[tuple[str, str]] = set()
        open_jobs = list(J.objects.filter(store=store, state__in=(J.State.QUEUED, J.State.CLAIMED, J.State.RUNNING)).order_by("id"))
        titles = _job_titles(store, [j.job_ref for j in open_jobs])
        for j in open_jobs:
            if str(j.uid) in covered:
                continue
            h = (j.request_hash or "").strip()
            if h and (h in shown_hash or (j.kind, h) in seen):
                continue
            if h:
                seen.add((j.kind, h))
            title = titles.get(int(j.job_ref)) if str(j.job_ref or "").isdigit() else None
            rows.append(_row("compute", cq.kind_label(j.kind), j, title or cq.kind_label(j.kind), j.state, j.get_state_display(), waiting=j.state == J.State.QUEUED, message=j.message))
    except Exception:  # noqa: BLE001
        pass

    node = {"online": False, "name": ""}
    try:
        from apps.mktplan.runner import node_state

        node = node_state()
    except Exception:  # noqa: BLE001
        pass
    by_kind: dict[str, int] = {}
    for r in rows:
        by_kind[r["kind"]] = by_kind.get(r["kind"], 0) + 1
    counts = {"total": len(rows), "waiting_node": sum(1 for r in rows if r["waiting_node"]), "running": sum(1 for r in rows if not r["waiting_node"]), "by_kind": by_kind}
    return {"rows": rows, "counts": counts, "node": node, "at": timezone.now().isoformat()}
