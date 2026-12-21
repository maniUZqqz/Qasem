"""جست‌وجو، دیدپذیری، سریال‌سازی و بارگذاریِ «بسته»ی کتابخانه.

  * ``visible_q`` — چه کسی چه چیزی را می‌بیند (global برای همه، store برای اعضا، private برای سازنده).
  * ``search_clips`` / ``search_models`` — فیلترِ دسته، برچسب، مدت، حلقه‌شدنی، منبع، مجوز و متن.
  * ``clip_json`` / ``model_json`` — قالبِ ردیفِ API (با مجوز و ذکرِ منبع).
  * ``load_pack`` — بستهٔ ساخته‌شده روی سرورِ پردازش (pack/catalog.json + clips + thumbs + models) را به دیتابیس و دیسکِ سایت می‌آورد.

نمادهای اصلی: visible_q، user_store_ids، search_clips، search_models، clip_json، model_json، load_pack، dedupe_clip_names، dedupe_label، category_counts.
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

from django.db.models import Count, Q

from . import sources, storage
from .models import CATEGORIES, VIS_GLOBAL, VIS_PRIVATE, VIS_STORE, CharacterModel, MotionClip

CAT_FA = dict(CATEGORIES)
BASE = "/api/v1/motionlib"


def user_store_ids(user) -> list:
    """شناسهٔ فروشگاه‌هایی که کاربر به آن‌ها دسترسی دارد (کلیدِ API ⇒ فقط فروشگاهِ خودش)."""
    if user is None or not getattr(user, "is_authenticated", False):
        return []
    key = getattr(user, "api_key", None)
    if key is not None:
        return [key.store_id] if getattr(key, "store_id", None) else []
    from apps.stores import access
    return list(access.stores_for(user).values_list("id", flat=True))


def visible_q(user, store_id=None) -> Q:
    """Qِ دیدپذیری: همه‌چیزِ global + مالِ فروشگاه‌های کاربر (store) + مالِ خودش (private). کارکنان همه را می‌بینند.

    store_id (اختیاری): فقط همین فروشگاه (اگر کاربر عضو است) را بیاورد.
    """
    if getattr(user, "is_staff", False) and getattr(user, "is_authenticated", False) and not hasattr(user, "api_key"):
        return Q()
    ids = user_store_ids(user)
    if store_id is not None:
        ids = [i for i in ids if i == int(store_id)]
    q = Q(visibility=VIS_GLOBAL)
    if ids:
        q |= Q(visibility=VIS_STORE, store_id__in=ids)
    uid = getattr(user, "pk", None)
    if uid and not hasattr(user, "api_key"):
        q |= Q(visibility=VIS_PRIVATE, owner_id=uid, store_id__in=ids) if ids else Q(visibility=VIS_PRIVATE, owner_id=uid)
    return q


def _text_q(q: str, fields) -> Q:
    """جست‌وجوی متنیِ ساده (هر واژه باید در یکی از فیلدها بیاید)."""
    out = Q()
    for w in (q or "").split():
        sub = Q()
        for f in fields:
            sub |= Q(**{f + "__icontains": w})
        out &= sub
    return out


def _tag_q(word: str) -> Q:
    """Qِ «برچسب شاملِ word». JSONField در SQLite متن را با گریزِ یونیکد (\\uXXXX) نگه می‌دارد، پس واژهٔ فارسی هم به شکلِ خام و هم
    به شکلِ گریزخورده جست‌وجو می‌شود (PostgreSQL خام را دارد). ورودی: واژه؛ خروجی: Q."""
    esc = json.dumps(word)[1:-1]
    q = Q(tags__icontains=word)
    return q | Q(tags__icontains=esc) if esc != word else q


def search_clips(user, params: dict, store_id=None):
    """جست‌وجوی کلیپ‌ها. params: q، category، tag، loop (1/0)، kind، source، licence، min_dur، max_dur، scope (library|mine|all)، sort.

    خروجی: QuerySet (فقط status=ready مگر scope=mine).
    """
    qs = MotionClip.objects.filter(visible_q(user, store_id))
    scope = params.get("scope") or "all"
    if scope == "library":
        qs = qs.filter(visibility=VIS_GLOBAL)
    elif scope == "mine":
        qs = qs.exclude(visibility=VIS_GLOBAL)
    else:
        qs = qs.filter(status="ready") if scope == "all" else qs
    if params.get("q"):
        qs = qs.filter(_text_q(params["q"], ["name_fa", "name_en", "slug", "source_ref"]) | _tag_q(params["q"].split()[0]))
    if params.get("category"):
        qs = qs.filter(category=params["category"])
    if params.get("tag"):
        qs = qs.filter(_tag_q(params["tag"]))
    if params.get("loop") in ("1", "true", 1, True):
        qs = qs.filter(loopable=True)
    elif params.get("loop") in ("0", "false", 0, False):
        qs = qs.filter(loopable=False)
    for k in ("kind", "source", "licence"):
        if params.get(k):
            qs = qs.filter(**{k: params[k]})
    try:
        if params.get("min_dur"):
            qs = qs.filter(duration__gte=float(params["min_dur"]))
        if params.get("max_dur"):
            qs = qs.filter(duration__lte=float(params["max_dur"]))
    except ValueError:
        pass
    sort = params.get("sort") or "category"
    order = {"category": ["category", "name_fa"], "duration": ["duration"], "-duration": ["-duration"], "new": ["-id"], "name": ["name_fa"]}.get(sort, ["category", "name_fa"])
    return qs.order_by(*order)


def search_models(user, params: dict, store_id=None):
    """جست‌وجوی مدل‌ها. params: q، kind، scope (library|mine|all)، rig (humanoid_ok…)."""
    qs = CharacterModel.objects.filter(visible_q(user, store_id))
    scope = params.get("scope") or "all"
    if scope == "library":
        qs = qs.filter(visibility=VIS_GLOBAL)
    elif scope == "mine":
        qs = qs.exclude(visibility=VIS_GLOBAL)
    if params.get("q"):
        qs = qs.filter(_text_q(params["q"], ["name_fa", "name_en", "slug"]))
    for k in ("kind",):
        if params.get(k):
            qs = qs.filter(**{k: params[k]})
    if params.get("rig"):
        qs = qs.filter(rig_status=params["rig"])
    return qs.order_by("-is_brand", "kind", "name_fa")        # شخصیتِ برند اول


def category_counts(user, store_id=None) -> list:
    """شمارِ کلیپ‌های آماده در هر دسته (برای فیلتر). خروجی: [{key، fa، count}]."""
    rows = MotionClip.objects.filter(visible_q(user, store_id), status="ready").values("category").annotate(n=Count("id"))
    cnt = {r["category"]: r["n"] for r in rows}
    return [{"key": k, "fa": fa, "count": cnt.get(k, 0)} for k, fa in CATEGORIES if cnt.get(k, 0)]


def _file_url(kind: str, slug: str, name: str) -> str:
    """نشانیِ API یک فایل (thumb/preview/data/glb)."""
    return "%s/files/%s/%s/%s" % (BASE, kind, slug, name)


def clip_json(c: MotionClip, user=None, detail: bool = False) -> dict:
    """ردیفِ API یک کلیپ (با مجوز و ذکرِ منبع که در UI نشان داده می‌شود)."""
    src = sources.source_row(c.source) or {}
    out = {
        "id": c.pk, "slug": c.slug, "name_fa": c.name_fa, "name_en": c.name_en, "category": c.category, "category_fa": CAT_FA.get(c.category, c.category),
        "tags": c.tags, "kind": c.kind, "source": c.source, "source_name": src.get("name", c.source), "source_ref": c.source_ref,
        "licence": c.licence, "licence_label": sources.licence_label(c.licence), "attribution": c.attribution,
        "duration": c.duration, "fps": c.fps, "frames": c.frames, "loopable": c.loopable, "root_motion": c.root_motion,
        "foot_contact": c.foot_contact, "visibility": c.visibility, "store": c.store_id, "status": c.status,
        "thumb": _file_url("thumb", c.slug, "thumb.jpg") if c.thumb else "", "preview": _file_url("preview", c.slug, "preview.mp4") if c.preview else "",
        "data": "%s/clips/%s/data/" % (BASE, c.slug), "size_bytes": c.size_bytes, "mine": bool(user and c.owner_id and c.owner_id == getattr(user, "pk", None)),
        "created_at": c.created_at.isoformat() if c.created_at else None,
    }
    if detail:
        out["stats"] = c.stats
        out["error"] = c.error
    return out


def model_json(m: CharacterModel, user=None, detail: bool = False) -> dict:
    """ردیفِ API یک مدل."""
    out = {
        "id": m.pk, "slug": m.slug, "name_fa": m.name_fa, "name_en": m.name_en, "kind": m.kind, "format": m.format, "licence": m.licence,
        "licence_label": sources.licence_label(m.licence), "attribution": m.attribution, "source": m.source, "source_url": m.source_url,
        "triangles": m.triangles, "bones": m.bones, "materials": m.materials, "textures": m.textures, "morph_targets": m.morph_targets,
        "height_m": m.height_m, "rig_status": m.rig_status, "status": m.status, "visibility": m.visibility, "store": m.store_id,
        "thumb": _file_url("mthumb", m.slug, "thumb.jpg") if m.thumb else "", "glb": "%s/models/%s/glb/" % (BASE, m.slug) if m.glb else "",
        "size_bytes": m.size_bytes, "mine": bool(user and m.owner_id and m.owner_id == getattr(user, "pk", None)),
        "humanoid": (m.report or {}).get("humanoid"), "warnings": (m.report or {}).get("warnings", []),
        "is_brand": bool(m.is_brand),
        # نگاشتِ استخوان و پارامترهای سازنده در فهرست هم می‌آیند: نمایشگرِ سه‌بعدیِ پنل مدل را از فهرست می‌گیرد
        # و بی bone_map اسکلت را «ناشناخته» نشان می‌داد (هر کدام چند صد بایت است).
        "bone_map": m.bone_map or {},
        "build_params": m.build_params,
    }
    if detail:
        out["report"] = m.report
        out["error"] = m.error
    return out


def load_pack(pack_dir, replace_library: bool = True, log=print) -> dict:
    """بستهٔ ساخته‌شده (pack/) را به دیتابیس و دیسکِ سایت می‌آورد (کلیپ‌های global و مدل‌های کتابخانه).

    ساختار: catalog.json {clips: […]، models: […]}، clips/<id>.nmclip، thumbs/<id>.jpg، models/<slug>/{model.glb، meta.json}.
    کلیپ‌ها و مدل‌های هم‌شناسه به‌روز می‌شوند (idempotent). خروجی: شمارنده‌ها.
    """
    pack = Path(pack_dir)
    cat = json.loads((pack / "catalog.json").read_text(encoding="utf-8"))
    nc = nm = 0
    for row in cat.get("clips", []):
        cid = row["id"]
        f = pack / "clips" / (cid + ".nmclip")
        if not f.is_file():
            continue
        rel = "clips/%s.nmclip" % cid
        storage.write_bytes(rel, f.read_bytes())
        thumb = ""
        t = pack / "thumbs" / (cid + ".jpg")
        if t.is_file():
            thumb = "thumbs/%s.jpg" % cid
            storage.write_bytes(thumb, t.read_bytes())
        prev = ""
        pv = pack / "previews" / (cid + ".mp4")
        if pv.is_file():
            prev = "previews/%s.mp4" % cid
            storage.write_bytes(prev, pv.read_bytes())
        defaults = dict(
            visibility=VIS_GLOBAL, name_fa=row.get("name_fa", cid)[:160], name_en=row.get("name_en", "")[:160],
            category=row.get("category", "other") if row.get("category") in CAT_FA else "other", tags=row.get("tags", []), kind=row.get("kind", "mocap"),
            source=row.get("source", ""), source_ref=row.get("source_ref", "")[:120], licence=row.get("licence", "user-upload"),
            attribution=row.get("attribution", ""), duration=row.get("duration", 0), fps=row.get("fps", 30), frames=row.get("frames", 0),
            loopable=bool(row.get("loopable")), root_motion=row.get("root_motion", {}), foot_contact=row.get("foot_contact", {}),
            stats={k: v for k, v in row.items() if k in ("height", "foot_slide_cm", "foot_slide_before_cm", "loop_error_cm", "loop_score", "style", "orig_desc")},
            file=rel, thumb=thumb, preview=prev, size_bytes=row.get("bytes", 0), status="ready")
        MotionClip.objects.update_or_create(slug=cid, defaults=defaults)
        nc += 1
    for meta in cat.get("models", []):
        slug = meta["slug"]
        g = pack / "models" / slug / "model.glb"
        if not g.is_file():
            continue
        rel = "models/%s/model.glb" % slug
        size = storage.write_bytes(rel, g.read_bytes())
        th = ""
        t = pack / "models" / slug / "thumb.jpg"
        if t.is_file():
            th = "models/%s/thumb.jpg" % slug
            storage.write_bytes(th, t.read_bytes())
        else:                                   # بندانگشتیِ ساخته‌شده با motionlib_model_thumbs با بارگذاریِ دوبارهٔ بسته پاک نشود
            old = CharacterModel.objects.filter(slug=slug).values_list("thumb", flat=True).first()
            if old and storage.read_bytes(old) is not None:
                th = old
        from .ingest import normalized_height
        h_m, k = normalized_height(meta.get("height_m", 0))
        CharacterModel.objects.update_or_create(slug=slug, defaults=dict(
            visibility=VIS_GLOBAL, name_fa=meta.get("name_fa", slug), name_en=meta.get("name_en", ""), kind="library", format="glb",
            licence=meta.get("licence", "CC0-1.0"), attribution=meta.get("attribution", ""), source=meta.get("source", ""), source_url=meta.get("source_url", ""),
            triangles=meta.get("triangles", 0), bones=meta.get("bones", 0), materials=meta.get("materials", 0), textures=meta.get("textures", 0),
            morph_targets=meta.get("morph_targets", 0), height_m=h_m, bone_map=meta.get("bone_map", {}), rig_status="humanoid_ok",
            report={"humanoid": meta.get("humanoid"), "warnings": [], "raw_height_units": meta.get("height_m", 0), "unit_scale": k}, glb=rel, thumb=th, size_bytes=size, node_ref=meta.get("node_ref", ""), status="ready"))
        nm += 1
    renamed = dedupe_clip_names()
    log("motionlib: %d clips, %d models loaded, %d duplicate names fixed" % (nc, nm, renamed))
    return {"clips": nc, "models": nm, "renamed": renamed}


def dedupe_label(name: str, source_ref: str, slug: str) -> str:
    """نامِ تکراری ⇒ نامِ متمایز. نسخهٔ «_RM» (Root Motion ِ Quaternius) ⇒ «(با جابه‌جایی)»؛ بقیه ⇒ «نام — شناسهٔ منبع». خروجی: متن (≤۱۶۰)."""
    ref = (source_ref or "").strip()
    if ref.lower().endswith("_rm"):
        return ("%s (با جابه‌جایی)" % name)[:160]
    return ("%s — %s" % (name, ref or slug))[:160]


def dedupe_clip_names() -> int:
    """کلیپ‌های عمومیِ هم‌نام را متمایز می‌کند (اولی به ترتیبِ slug دست نمی‌خورد). idempotent. خروجی: تعدادِ نام‌های عوض‌شده."""
    seen, n = set(), 0
    rows = list(MotionClip.objects.filter(visibility=VIS_GLOBAL).order_by("slug").values_list("pk", "slug", "name_fa", "source_ref"))
    taken = {r[2] for r in rows}
    for pk, slug, name, ref in rows:
        if name not in seen:
            seen.add(name)
            continue
        new = dedupe_label(name, ref, slug)
        if new in taken:
            new = ("%s — %s" % (name, slug))[:160]
        MotionClip.objects.filter(pk=pk).update(name_fa=new)
        taken.add(new)
        seen.add(new)
        n += 1
    return n
