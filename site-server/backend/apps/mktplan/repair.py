"""اصلاحِ محتوای ساخته‌شدهٔ برنامه‌های بازاریابی با نسخهٔ قبلیِ سازنده (عمومی؛ هیچ‌چیزِ مخصوصِ یک فروشگاه ندارد).

چرا: چند ایرادِ سازنده بعد از ساختنِ محتوا پیدا و رفع شد، ولی محتوایی که پیش‌تر ساخته و در صفِ ماندگارِ سرورِ پردازش گذاشته شده همان ایراد را با خود دارد.
این ماژول **همان سازنده‌های امروز** را دوباره روی همان محتوا می‌گذارد، فقط جایی که محتوا «دست‌نخورده» است (متنی که مالک عوض کرده، کارِ تأییدشده یا ردشده،
کارِ در حالِ اجرا یا تمام‌شده هرگز دست نمی‌خورد). اجرای دوباره بی‌اثر است (idempotent) و هیچ‌چیز منتشر یا فرستاده نمی‌شود.

گام‌ها (``STEPS``):

* ``prices`` — کاتالوگ/ارائه‌ای که قیمتِ صفرِ منتشرنشده را «رایگان» چاپ می‌کرد: «استعلام قیمت»، حذفِ «فهرستِ قیمت»، عکسِ بی‌برشِ کاتالوگِ خط‌ها؛
  ویدیوی منتظرِ اسلایدهای قدیمی با اسلایدهای تازه دوباره ساخته می‌شود (``producers.apply_inquiry`` + ``p_video_edit``).
* ``character`` — شخصیتِ دیداریِ خودکار که «مربیِ ورزشی» ساخته شده بود (فروشگاهِ ورزشی نیست): نقشش از حوزهٔ کار می‌آید (``brandchar.services.suggest_role``)،
  کارهای ساختِ تصویرِ منتظرش لغو و با ظاهرِ درست دوباره صف می‌شوند.
* ``numbers`` — شمارِ خانواده/کدِ هر «خطِ محصول» با آمارِ اعلام‌شدهٔ خودِ سایت یکی شود (``site_import.services.refresh_totals``)؛ پوستر، کپشن و ریلزِ آن خط با
  عددِ درست بازسازی می‌شود. ریلزِ بی‌عکسِ هر خط هم (در صفِ منتظر) با صحنهٔ «محصول» و عکسِ واقعیِ کالای شاخص دوباره ساخته می‌شود.
* ``spoken`` — (با ``respell={"ABAone": "اباوان"}``) املای تلفظِ نامِ برند در پروفایل و صداهای منتظر.
* ``texts`` — پیش‌نویس‌های برنامهٔ دو هفته که همه یک محصول را تکرار می‌کردند (همان ``#رایزر_پلیمری`` زیرِ هر پست) و ریلزِ «نگرانیِ رایج» که نگرانی نداشت:
  بازنویسی با موضوعِ چرخانِ خط‌ها (``drafts``)، با کاورها/موشن/صدای همراهِ منتظر.

مرجع: docs/marketing-plan.md، apps/mktplan/README-fa.md.
"""
from __future__ import annotations

import logging
from typing import Callable

from . import drafts, facts as facts_mod, lines as lines_mod, producers, refs, runner
from .models import MarketingPlan, PlanItem

logger = logging.getLogger(__name__)

#: ترتیبِ اجرا مهم است: «spoken» (املای تلفظ) پیش از «texts» تا صداهای بازنویسی‌شده با املای تازه ساخته شوند
STEPS = ("prices", "character", "numbers", "spoken", "texts")
#: نوع‌های کارِ محتوایی که پیش‌نویسِ متنی دارند و در برنامهٔ دو هفته با زاویه (pillar) ساخته می‌شوند
_CONTENT = ("post", "carousel", "story", "reel")


def _plan(store, key: str) -> MarketingPlan | None:
    """برنامهٔ فروشگاه با کلیدِ ``key`` (``starter`` | ``lines``)؛ نبود ⇒ None."""
    return MarketingPlan.objects.filter(store=store, key=key).first()


def _ctx(store, plan: MarketingPlan, log: Callable[[str], None]) -> producers.Ctx:
    """زمینهٔ سازنده‌ها برای این برنامه (واقعیت‌های تازهٔ فروشگاه)؛ بدونِ کاربر (مالکِ فروشگاه نامِ سازنده است)."""
    return producers.Ctx(plan=plan, store=store, user=None, f=facts_mod.store_facts(store), log=log)


def _rerun(plan: MarketingPlan, keys: set[str], log: Callable[[str], None]) -> None:
    """کارهای ``keys`` از برنامه را با سازنده‌های امروز دوباره می‌سازد (کارِ تصمیم‌گرفته‌شده نادیده است) و وضعیت‌ها را همگام می‌کند."""
    if keys:
        res = runner.run_plan(plan, keys=keys, force=True, log=log)
        log(f"  دوباره‌سازیِ {res['ran']} کار: موفق {res['ok']}، ناموفق {res['failed']}")


# ----------------------------------------------------------------------------- گام ۱: قیمت و عکسِ کاتالوگ/ارائه

def fix_prices(store, log: Callable[[str], None]) -> dict:
    """«رایگان»ِ ساختگی را از کاتالوگ و ارائه برمی‌دارد و ویدیوی منتظرِ اسلایدهای قدیمی را دوباره می‌سازد.

    هر سندِ طراحیِ کاتالوگ/ارائهٔ فروشگاه: ``producers.apply_inquiry`` (قیمتِ منتشرنشده ⇒ «استعلام قیمت»، فهرستِ قیمتِ خالی حذف)؛ سندِ کاتالوگِ هر «خطِ محصول»
    ``image_fit=contain`` می‌گیرد (عکسِ بلند بریده نشود). اگر سندی عوض شد، کارِ «ویدیو از ارائه»ِ همان ارائه (``video_edit``) دوباره اجرا می‌شود:
    ``p_video_edit`` خودش ویدیوی منتظرِ اسلایدهای قدیمی را لغو و با اسلایدهای فعلی می‌سازد. ⇒ {docs، fixed_products، contain، video}."""
    from apps.design_studio import services as DS
    from apps.design_studio.models import DesignDoc

    rep = {"docs": 0, "fixed_products": 0, "contain": 0, "video": 0}
    plans = [p for p in (_plan(store, "lines"), _plan(store, "starter")) if p is not None]
    if not plans:
        return rep
    ctx = _ctx(store, plans[0], log)
    line_docs: set[int] = set()
    lp = _plan(store, "lines")
    if lp is not None:
        for it in lp.items.filter(kind="line_catalog"):
            line_docs |= {int(r["id"]) for r in refs.of_type(it, "design_doc")}
    touched: set[int] = set()
    for doc in DesignDoc.objects.filter(store=store, kind__in=("catalog", "deck")).order_by("id"):
        rev0 = doc.rev
        fixed = producers.apply_inquiry(ctx, doc)
        if fixed:
            rep["fixed_products"] += len(fixed)
        if doc.kind == "catalog" and doc.pk in line_docs and (doc.data.get("settings") or {}).get("image_fit") != "contain":
            DS.apply_ops(doc, [{"op": "set_settings", "set": {"image_fit": "contain"}}])
            rep["contain"] += 1
        doc.refresh_from_db()
        if doc.rev != rev0:
            rep["docs"] += 1
            touched.add(doc.pk)
            log(f"  سند «{doc.title}»: قیمت/عکس اصلاح شد (نسخهٔ {rev0} ⇒ {doc.rev})")
    if touched:
        for plan in plans:
            keys: set[str] = set()
            for it in plan.items.filter(kind="video_edit"):
                deck_item = plan.items.filter(key=(it.meta or {}).get("for") or "").first()
                ids = {int(r["id"]) for r in refs.of_type(deck_item, "design_doc")} if deck_item else set()
                if not ids or ids & touched:
                    keys.add(it.key)
            rep["video"] += len(keys)
            _rerun(plan, keys, log)
    return rep


# ----------------------------------------------------------------------------- گام ۲: شخصیتِ دیداری

def fix_character(store, log: Callable[[str], None]) -> dict:
    """شخصیتِ خودکارِ «مربی» را برای فروشگاهِ غیرورزشی با نقشِ درست جایگزین می‌کند (فقط اگر دست‌نخورده و قفل‌نشده باشد).

    «دست‌نخورده»: نقشِ «coach»، قفل نیست، نام همان نامِ پیش‌فرض و سندش دقیقاً همان سندِ پیش‌فرضِ نقشِ مربی است (مالک چیزی را عوض نکرده). آن‌گاه:
    ``brandchar.services.update`` نقش و نام را عوض می‌کند (ظاهر از نقشِ تازه ساخته می‌شود)، رندرهای کهنهٔ خودکار پاک و کارهای ساختِ تصویرِ منتظر
    (در صفِ ماندگار، هنوز شروع‌نشده) لغو می‌شوند؛ سپس کارهای «شخصیتِ برند»ِ برنامه با سازندهٔ امروز دوباره ساخته می‌شوند. ⇒ {changed، role، cancelled}."""
    from apps.brandchar import services as BS
    from apps.brandchar.engine import doc as D
    from apps.brandchar.models import CharacterAIJob, CharacterRender
    from apps.mascot.engine import brand as B

    rep = {"changed": 0, "role": "", "cancelled": 0}
    char = BS.primary(store)
    if char is None or char.locked or char.role != "coach":
        return rep
    want = BS.suggest_role(store)
    if want == "coach" or want not in B.ROLES:
        return rep
    doc = char.doc or {}
    default_doc = BS.new_doc("coach", BS.effective_brand(char), char.name, style=doc.get("style", "flat"), logo=doc.get("logo") == "chest")
    default_name = f"{B.ROLES['coach']['fa']} {store.name}"[:80]
    if char.name != default_name or D.normalize(doc, name=char.name) != default_doc:
        log("  شخصیت دست‌خورده است؛ تغییری نمی‌دهم.")
        return rep
    new_name = f"{B.ROLES[want]['fa']} {store.name}"[:80]
    BS.update(char, {"role": want, "name": new_name})
    char.refresh_from_db()
    CharacterRender.objects.filter(character=char).exclude(doc_hash=D.doc_hash(char.doc)).exclude(kind="ai").delete()      # کاورِ کهنهٔ «مربی»
    for row in CharacterAIJob.objects.filter(character=char, state=CharacterAIJob.State.QUEUED):
        producers._cancel_char_job(row)
        rep["cancelled"] += 1
    rep.update(changed=1, role=want)
    log(f"  شخصیت «{default_name}» ⇒ «{new_name}» (نقش {want})؛ {rep['cancelled']} کارِ ساختِ تصویرِ قدیمی لغو شد.")
    for plan in (p for p in (_plan(store, "starter"), _plan(store, "lines")) if p is not None):
        keys = set()
        for it in plan.items.filter(kind="character"):
            for r in refs.of_type(it, "character_job"):
                refs.remove(it, "character_job", r["id"])
            it.save(update_fields=["refs", "updated_at"])
            keys.add(it.key)
        _rerun(plan, keys, log)
    return rep


# ----------------------------------------------------------------------------- گام ۳: شمارِ خانواده/کدِ خط‌ها

def fix_numbers(store, log: Callable[[str], None]) -> dict:
    """شمارِ هر دسته را با آمارِ اعلام‌شدهٔ سایت یکی می‌کند و محتوای «خط‌های محصول»ِ آن دسته را (دست‌نخورده‌ها را) با عددِ درست دوباره می‌سازد.

    ``site_import.services.refresh_totals`` شمارِ ثبت‌شده را اصلاح می‌کند؛ سپس برای هر کارِ برنامهٔ «lines» که ``meta.line`` اش عددِ دیگری دارد: پوستر
    (``thumbs.rerender`` با متنِ تازه)، کپشن (فقط اگر هنوز همان پیش‌نویسِ قاعده‌محور است؛ کارتِ کمپین هم به‌روز می‌شود) و ریلز (رندرِ منتظر لغو و با
    موشنِ تازه ساخته می‌شود). ریلزی که هنوز عکسِ محصول ندارد (``meta.line.image_id`` نبود) هم با صحنهٔ «محصول» بازساخته می‌شود. ⇒ {totals (دسته‌های تغییرکرده)، items}."""
    from apps.campaigns.tasks_board import CampaignTask as CT
    from apps.motion import services as M
    from apps.motion.models import MotionRender as R
    from apps.site_import import services as SI
    from apps.thumbs import services as T
    from apps.thumbs.models import Thumbnail

    rep = {"totals": 0, "items": 0}
    try:
        changed = SI.refresh_totals(store)
    except Exception as exc:  # noqa: BLE001 — اپِ ورود از سایت نصب/مهاجرت نیست ⇒ شمارِ خودِ دیتابیس
        log(f"  شمارِ سایت خوانده نشد: {exc}")
        changed = {}
    rep["totals"] = len(changed)
    for name, (old, new) in changed.items():
        log(f"  دستهٔ «{name}»: {old['families']} خانواده/{old['variants']} کد ⇒ {new['families']}/{new['variants']}")
    plan = _plan(store, lines_mod.KEY)
    if plan is None:
        return rep
    pick = list((plan.summary or {}).get("lines_pick") or [])
    fresh = {ln["category_id"]: ln for ln in lines_mod.top_lines(store, only=pick or None)}
    ctx = _ctx(store, plan, log)
    keys: set[str] = set()
    for item in plan.items.filter(kind__in=lines_mod.LINE_KINDS).order_by("day", "order", "id"):
        old = (item.meta or {}).get("line") or {}
        new = fresh.get(old.get("category_id"))
        if not new or item.decision:
            continue
        nums = (old.get("families"), old.get("variants")) != (new["families"], new["variants"])
        photo = item.kind == "line_reel" and bool(new.get("image_id")) and old.get("image_id") != new["image_id"]       # ریلزِ بی‌عکس ⇒ با صحنهٔ «محصول» و عکسِ واقعی
        if not (nums or photo):
            continue
        line = {**old, "families": new["families"], "variants": new["variants"], "image_id": new.get("image_id")}
        item.meta = {**(item.meta or {}), "line": line}
        if not nums and item.kind != "line_reel":
            continue
        if item.kind == "line_poster":
            for r in refs.of_type(item, "thumbnail"):
                t = Thumbnail.objects.filter(pk=r["id"]).first()
                if t is not None:
                    T.rerender(t, {"content": lines_mod.poster_content(ctx.f, line)})
        elif item.kind == "line_post":
            old_text, new_text = lines_mod.caption_draft(ctx.f, old), lines_mod.caption_draft(ctx.f, line)
            if item.draft == old_text:                                    # مالک متن را عوض نکرده
                item.draft = new_text
                for r in refs.of_type(item, "campaign_task"):
                    task = CT.objects.filter(pk=r["id"]).first()
                    if task is not None and task.detail.startswith(old_text):
                        task.detail = new_text + task.detail[len(old_text):]
                        task.save(update_fields=["detail", "updated_at"])
            else:
                log(f"  «{item.title}»: متن ویرایش شده؛ دست نزدم.")
        elif item.kind == "line_reel":
            for r in refs.of_type(item, "motion_render"):
                render = R.objects.filter(pk=r["id"]).first()
                if render is not None and render.state in (R.State.QUEUED, R.State.WAITING_NODE, R.State.PREPARING):
                    M.cancel(render)
                    refs.remove(item, "motion_render", render.pk)
            keys.add(item.key)
        item.save()
        rep["items"] += 1
        log(f"  «{item.title}»: " + ("عددِ خط اصلاح شد." if nums else "با عکسِ واقعیِ محصول بازساخته شد."))
    runner.sync_plan(plan, refresh=True)
    _rerun(plan, keys, log)
    return rep


# ----------------------------------------------------------------------------- گام ۴: پیش‌نویس‌های برنامهٔ دو هفته

def _scene_sig(spec: dict) -> list:
    """امضای صحنه‌های یک سندِ موشن (نوع، عنوان، فهرست) برای سنجیدنِ «هنوز همان است که سازنده ساخته بود»."""
    return [(s.get("type"), s.get("title"), tuple(s.get("items") or [])) for s in (spec or {}).get("scenes") or []]


def fix_texts(store, log: Callable[[str], None]) -> dict:
    """پیش‌نویس‌های دست‌نخوردهٔ برنامهٔ دو هفته را با موضوعِ چرخانِ خط‌ها بازنویسی می‌کند و همراه‌های منتظرِ زاویه‌هایی که عوض شد را دوباره می‌سازد.

    فقط فروشگاهِ چندخطی (``facts.subjects``). «دست‌نخورده» = متنِ کارت دقیقاً همان است که سازنده‌ی **قبلی** (بدونِ موضوع‌ها) می‌ساخت. پیش‌نویسِ کمپین و
    ایمیل بازنویسی می‌شوند؛ کاور/تصویر (اگر محتوایشان همان پیش‌فرضِ قبلی بود) با ``thumbs.rerender``؛ موشن (اگر صحنه‌هایش همان بود) و صدا (متنِ گوینده فرق کرده)
    لغو و دوباره ساخته می‌شوند. ⇒ {items، companions}."""
    from apps.campaigns.tasks_board import CampaignTask as CT
    from apps.motion import services as M
    from apps.motion.models import MotionRender as R
    from apps.thumbs import services as T
    from apps.thumbs.models import Thumbnail

    rep = {"items": 0, "companions": 0}
    plan = _plan(store, "starter")
    if plan is None:
        return rep
    ctx = _ctx(store, plan, log)
    f_new = ctx.f
    if not f_new.get("subjects"):
        return rep
    f_old = {**f_new, "subjects": []}
    keys: set[str] = set()
    for item in plan.items.order_by("day", "order", "id"):
        if item.decision:
            continue
        pillar = (item.meta or {}).get("pillar") or ""
        if not pillar:
            continue
        if item.kind in _CONTENT or item.kind == "email":
            make = (lambda f: drafts.content_draft(item.kind, pillar, f)) if item.kind in _CONTENT else (lambda f: drafts.email_draft(f, pillar))
            old_text, new_text = make(f_old), make(f_new)
            if old_text == new_text or item.draft != old_text:
                continue
            item.draft = new_text
            item.meta = {**(item.meta or {}), "checks": drafts.check(new_text, f_new)}
            for r in refs.of_type(item, "campaign_task"):
                task = CT.objects.filter(pk=r["id"]).first()
                if task is not None and task.detail.startswith(old_text):
                    task.detail = new_text + task.detail[len(old_text):]
                    task.save(update_fields=["detail", "updated_at"])
            item.save()
            rep["items"] += 1
            log(f"  «{item.title}»: پیش‌نویس با موضوعِ خطِ زاویه بازنویسی شد.")
        elif item.kind in ("thumbnail", "image"):
            want_old, want_new = drafts.thumb_content(f_old, pillar), drafts.thumb_content(f_new, pillar)
            if want_old == want_new:
                continue
            for r in refs.of_type(item, "thumbnail"):
                t = Thumbnail.objects.filter(pk=r["id"]).first()
                content = (t.spec or {}).get("content") or {} if t is not None else {}
                if t is not None and all(content.get(k) == v for k, v in want_old.items()):
                    T.rerender(t, {"content": want_new})
                    rep["companions"] += 1
        elif item.kind == "motion":
            old_spec, new_spec = drafts.motion_spec(f_old, pillar), drafts.motion_spec(f_new, pillar)
            if _scene_sig(old_spec) == _scene_sig(new_spec):
                continue
            for r in refs.of_type(item, "motion_render"):
                render = R.objects.filter(pk=r["id"]).first()
                if render is not None and render.state in (R.State.QUEUED, R.State.WAITING_NODE, R.State.PREPARING) and _scene_sig(render.spec) == _scene_sig(old_spec):
                    M.cancel(render)
                    refs.remove(item, "motion_render", render.pk)
                    keys.add(item.key)
                    rep["companions"] += 1
        elif item.kind == "voiceover":
            keys.add(item.key)                                            # p_voiceover خودش می‌سنجد متنِ گوینده عوض شده یا نه و صدای منتظر را دوباره می‌سازد
    runner.sync_plan(plan, refresh=True)
    _rerun(plan, keys, log)
    return rep


# ----------------------------------------------------------------------------- گام ۵: املای تلفظ

def fix_spoken(store, respell: dict[str, str], log: Callable[[str], None]) -> dict:
    """املای تلفظِ یک نام را در پروفایلِ فروشگاه عوض می‌کند و صداهای ساخته‌نشدهٔ برنامه‌ها را با املای تازه دوباره می‌سازد.

    ``respell``: {نام: املای تازه}، مثلاً {"ABAone": "اباوان"}؛ فقط کلیدی که در ``profile.pronunciations`` هست و املایش فرق دارد عوض می‌شود. صدای
    در صف (هنوز ساخته‌نشده) که متنش با املای قدیمی ساخته شده لغو و دوباره صف می‌شود (``producers._retire_pending_voice``). ⇒ {changed، voices}."""
    from apps.ai.models import AudioAsset
    from apps.stores.models import StoreProfile

    rep = {"changed": 0, "voices": 0}
    prof = StoreProfile.objects.filter(store=store).first()
    if prof is None or not respell:
        return rep
    pron = dict(prof.pronunciations or {})
    old_values: set[str] = set()
    for name, new in respell.items():
        if name in pron and pron[name] != new:
            old_values.add(pron[name])
            pron[name] = new
            rep["changed"] += 1
    if not rep["changed"]:
        return rep
    prof.pronunciations = pron
    prof.save()
    log(f"  تلفظ: {', '.join(f'{k}⇒{v}' for k, v in respell.items())}")
    for plan in (p for p in (_plan(store, "starter"), _plan(store, "lines")) if p is not None):
        keys: set[str] = set()
        for item in plan.items.filter(kind="voiceover"):
            if item.decision:
                continue
            for r in refs.of_type(item, "audio_asset"):
                asset = AudioAsset.objects.filter(pk=r["id"]).first()
                if asset is not None and asset.status == AudioAsset.Status.PENDING:
                    producers._retire_pending_voice(asset)
                    refs.remove(item, "audio_asset", asset.pk)
                    keys.add(item.key)
                    rep["voices"] += 1
            item.save(update_fields=["refs", "updated_at"])
        _rerun(plan, keys, log)
    return rep


# ----------------------------------------------------------------------------- ورودیِ اصلی

def repair_store(store, *, steps: tuple[str, ...] = STEPS, respell: dict[str, str] | None = None, log: Callable[[str], None] = print) -> dict:
    """گام‌های ``steps`` را به‌ترتیب روی فروشگاه اجرا می‌کند و گزارشِ هر گام را برمی‌گرداند.

    ورودی: store، steps (زیرمجموعهٔ ``STEPS``)، respell (فقط برای گامِ ``spoken``)، log(متن). خطای یک گام بقیه را نمی‌خواباند (در گزارش ``{"error": ...}``). اجرای دوباره بی‌اثر است. خروجی: {گام: گزارش}."""
    out: dict[str, dict] = {}
    for step in steps:
        if step not in STEPS:
            raise ValueError(f"گامِ ناشناخته: {step}")
        log(f"گام «{step}»")
        try:
            # عمداً بدونِ یک تراکنشِ بزرگ: رندرِ تامنیل/اسلاید چند ثانیه طول می‌کشد و قفلِ نوشتنِ SQLite نباید سایتِ زنده را بگیرد؛ هر گام idempotent است
            if step == "prices":
                out[step] = fix_prices(store, log)
            elif step == "character":
                out[step] = fix_character(store, log)
            elif step == "numbers":
                out[step] = fix_numbers(store, log)
            elif step == "texts":
                out[step] = fix_texts(store, log)
            else:
                out[step] = fix_spoken(store, respell or {}, log)
        except Exception as exc:  # noqa: BLE001 — خرابیِ یک گام بقیه را نمی‌خواباند
            logger.exception("mktplan repair step %s failed", step)
            out[step] = {"error": f"{exc.__class__.__name__}: {exc}"[:300]}
            log(f"  ✗ {out[step]['error']}")
    return out
