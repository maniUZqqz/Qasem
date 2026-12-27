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
* ``brand`` — (۱۲/۰۵) نامِ فارسیِ برند (``Store.brand_name_fa``) به‌جای نامِ لاتین در متنِ پیش‌نویس‌ها، هشتگ‌ها، کارِ بوردِ کمپین، عنوانِ طراحی‌ها؛ توضیحِ فروشگاه
  بی‌جملهٔ تکراری؛ «۲۰۲۶-۱۲-۰۳»ِ داخلِ متنِ فارسی ⇒ تاریخِ شمسی؛ یادداشتِ کهنهٔ «در متنِ فارسی همان ABAone را بنویس» به‌روز.
  (۱۲/۰۶) بیرون از کارهای برنامه هم: ارسالِ گروهیِ پیش‌نویس (با لینکِ ردیابی)، پاسخِ آماده، کارتِ کمپین، توضیحِ محصول‌ها، دانشِ برند، ایده‌ها (``stores.brand_sync``).
* ``drafts`` — (۱۲/۰۵) پیش‌نویسِ دست‌نخوردهٔ پست/کاروسل/استوری/ریلز/ایمیل با قالبِ هر قالب و واقعیت‌های فروشگاه دوباره ساخته می‌شود (بی‌«[…]»ِ پرنشده)؛ متنِ ویرایش‌شده/پولیش‌شده
  فقط جای‌گیرهای قابلِ‌پرشدنش پر می‌شود؛ کارِ دارای «[…]»ِ فقط-مالک ⇒ «نیازمندِ شما».
* ``linesync`` — (۱۲/۰۵) شمارِ «n خانواده، m کدِ کالا»ی پیش‌نویسِ ریلز/کاتالوگ/کپشنِ هر خط با ``meta.line`` یکی می‌شود (ایرادِ ۳۱۸ به‌جای ۳۲۵).
* ``visuals`` — (۱۲/۰۶) کاتالوگ/ارائه‌ای که جلد یا محصولش عکس ندارد (کادرِ گرادیانِ تهی؛ مثلاً نمونهٔ دستیِ چغر که «بازسازیِ خودکار» رویش اثر ندارد) تصویرِ صحنهٔ
  شخصیتِ برندِ فروشگاه را می‌گیرد؛ فقط جای خالی پر می‌شود و متن/قیمت/صفحه‌ها دست‌نخورده می‌ماند.
* ``cycles`` — (۱۲/۰۷) کارِ «پروفایل»ِ دورِ دوم به بعد که هنوز به کارهای راه‌اندازیِ دورِ قبل وصل است، از آن‌ها جدا و با «بازبینیِ پروفایل» دوباره ساخته می‌شود
  (کارهای قدیمی به‌جای خود می‌مانند و فقط در پیش‌نویس نام برده می‌شوند).
* ``ideas`` — (۱۲/۱۲) کارِ «ایده‌ها»ی ناموفق که خطایش «ایدهٔ تازه‌ای نمانده» بود (بانکِ پر؛ شمارندهٔ تلاشش به سقف رسیده و تیک دیگر امتحانش نمی‌کرد) صفر و با سازندهٔ امروز دوباره
  اجرا می‌شود: ایده می‌سازد یا «نیازمندِ شما» می‌شود (با پیامِ روشن). کارِ تصمیم‌گرفته‌شده و هر کارِ دیگر دست‌نخورده.
* ``queue`` — (۱۲/۰۷) کارِ صفِ «ساختِ گفتار» که صدایی به آن وصل نیست (صدا پاک یا جایگزین شده) لغو می‌شود تا سرورِ پردازش گفتارِ بی‌صاحب نسازد؛ همان
  گفتار فقط یک بار (برای صدای زنده) در صف می‌ماند. فقط کارِ هنوز‌منتظر؛ هیچ صدا یا کارِ در حالِ اجرا دست نمی‌خورد.
* ``links`` — (۱۲/۰۵) برای هر کارِ محتوایی لینکِ ردیابیِ ``/go/<شناسه>/`` (UTM، وصل به ``nm_insight``) ساخته و به پیش‌نویس افزوده می‌شود.
* ``fresh`` — (۱۲/۱۳) در دورِ دوم به بعد، پیش‌نویسِ بی‌تصمیمی که (پس از حذفِ لینک و رقم) عیناً متنِ دورِ قبل است با زاویه/قلابِ تازه دوباره ساخته می‌شود
  (``producers.freshen_item``؛ ایمیل و پیامکِ همان فهرست هم)، متنِ کارِ کمپین/ارسالِ گروهیِ وصل هم؛ کاور/موشن/صدای همراهِ منتظر با متنِ تازه.
* ``labels`` — (۱۲/۱۳) نامِ برنامه با رقمِ فارسی («دورِ ۲»)، برچسبِ پیوندها از عنوانِ امروزِ همان ردیف با نامِ فارسیِ برند و نامِ فارسیِ ژست، یادداشتِ فارسیِ
  پیوندها (``runner.sync_plan``)، و عنوانِ کارِ کمپینِ پیش‌نویسِ برنامه با نامِ فارسیِ برند.
* ``calendar`` — (۱۲/۱۳) کارِ منتظرِ تاریخ‌گذشته در برنامهٔ فعال نمی‌ماند و برنامه‌های یک فروشگاه روی هم نمی‌افتند (``pace.settle_store``).
* ``short`` — (۱۲/۲۶) پیش‌نویسِ پولیش‌شدهٔ خراب به قالبِ امروز برمی‌گردد (``fix_short``): پیامک/دایرکتِ بلند، جملهٔ وارونه، جای خالیِ «[a]»، ساختارِ ازدست‌رفته،
  و پستِ «از کجا شروع کنم؟» که به مشتری راهِ همکار شدن را می‌گفت.
* ``docs`` — (۱۲/۰۵) کاتالوگ/ارائهٔ پیش‌نویسِ قاعده‌ایِ فروشگاه در جا با سازنده‌های امروز دوباره ساخته می‌شود (نامِ فارسی، جدولِ سایز و کد، پشتِ جلد با QR)؛
  پس از آن «استعلام قیمت»/نگهدارِ قیمت دوباره روی سند می‌نشیند و ویدیوی منتظرِ ارائه با اسلایدهای تازه ساخته می‌شود.
* ``texts`` — پیش‌نویس‌های برنامهٔ دو هفته که همه یک محصول را تکرار می‌کردند (همان ``#رایزر_پلیمری`` زیرِ هر پست) و ریلزِ «نگرانیِ رایج» که نگرانی نداشت:
  بازنویسی با موضوعِ چرخانِ خط‌ها (``drafts``)، با کاورها/موشن/صدای همراهِ منتظر.

مرجع: docs/marketing-plan.md، apps/mktplan/README-fa.md.
"""
from __future__ import annotations

import logging
import re
from typing import Callable

from apps.common import fatext
from apps.stores import brand as brand_mod, brand_sync

from . import drafts, facts as facts_mod, lines as lines_mod, pace, producers, refs, runner, slots as slots_mod, tracking
from .models import MarketingPlan, PlanItem

logger = logging.getLogger(__name__)

#: ترتیبِ اجرا مهم است: «spoken» (املای تلفظ) پیش از «texts» تا صداهای بازنویسی‌شده با املای تازه ساخته شوند
STEPS = ("prices", "character", "numbers", "spoken", "texts", "brand", "drafts", "fresh", "linesync", "docs", "visuals", "links", "cycles", "ideas", "queue",
         "labels", "calendar", "short")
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

    rep = {"totals": 0, "items": 0, "description": 0}
    try:
        changed = SI.refresh_totals(store)
    except Exception as exc:  # noqa: BLE001 — اپِ ورود از سایت نصب/مهاجرت نیست ⇒ شمارِ خودِ دیتابیس
        log(f"  شمارِ سایت خوانده نشد: {exc}")
        changed = {}
    rep["totals"] = len(changed)
    try:                                                                    # جملهٔ «گروه‌های کالا در سایت» در توضیحِ فروشگاه با همان snapshot یکی شود (۱۹۲ و ۱۸۷ نباشد)
        if SI.refresh_group_sentence(store):
            rep["description"] = 1
            log("  توضیحِ فروشگاه: فهرستِ «گروه‌های کالا در سایت» با آمارِ فعلیِ سایت یکی شد.")
    except Exception as exc:  # noqa: BLE001 — اصلاحِ توضیح نباید گامِ شمارها را بخواباند
        log(f"  فهرستِ گروه‌های توضیحِ فروشگاه تازه نشد: {exc}")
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
            if tracking.strip_link(item.draft) == old_text:               # مالک متن را عوض نکرده (خطِ «لینکِ ردیابی‌شده» متنِ مالک حساب نمی‌شود)
                had = item.draft
                item.draft = tracking.carry_link(had, new_text)
                for r in refs.of_type(item, "campaign_task"):
                    task = CT.objects.filter(pk=r["id"]).first()
                    if task is not None and task.detail.startswith(had):
                        task.detail = item.draft + task.detail[len(had):]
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
            if old_text == new_text or tracking.strip_link(item.draft) != old_text:
                continue
            had = item.draft
            item.draft = tracking.carry_link(had, new_text)
            item.meta = {**(item.meta or {}), "checks": drafts.check(new_text, f_new)}
            for r in refs.of_type(item, "campaign_task"):
                task = CT.objects.filter(pk=r["id"]).first()
                if task is not None and task.detail.startswith(had):
                    task.detail = item.draft + task.detail[len(had):]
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


# ----------------------------------------------------------------------------- گام ۶: نامِ فارسیِ برند و توضیحِ فروشگاه (۱۲/۰۵)

_STALE_NOTE = re.compile(r"۸\) یادداشتِ مالک:[^\n]*(?:\n(?!\S)[^\n]*)*")


def _fa_rules(rules: str, latin: str, fa: str) -> str:
    """دانشِ برند: تاریخِ ISO ⇒ شمسی، «۱) خلاصه» بی‌جملهٔ تکراری، یادداشتِ کهنهٔ «همان لاتین را بنویس» ⇒ نامِ فارسی، و سطرِ «نامِ فارسیِ برند در سایت نیست»."""
    out = fatext.jalalize_iso_dates(rules or "")
    m = re.search(r"(۱\) خلاصه:)(.*?)(?=\n\n۲\))", out, re.S)
    if m:
        out = out[:m.start(2)] + " " + fatext.dedupe_text(m.group(2)).strip() + out[m.end(2):]
    if fa and latin and fa != latin:
        note = (f"۸) یادداشتِ مالک: نامِ فارسیِ برند «{fa}» است (املای مالک)؛ در متنِ فارسی و هشتگ‌ها همین را بنویس و «{latin}» لاتین را فقط برای نشانیِ سایت و "
                "لوگو نگه دار. تلفظِ صدا در بخشِ «تلفظ»ِ پروفایلِ برند ثبت است.")
        if "یادداشتِ مالک: نامِ فارسیِ برند" in out and latin in out.split("یادداشتِ مالک:", 1)[1].split("\n\n", 1)[0]:
            out = _STALE_NOTE.sub(lambda _m: note, out, count=1)
        out = "\n".join(ln for ln in out.split("\n") if "نامِ فارسیِ برند در سایت نیست" not in ln)
    return out


def _persian_asset_titles(store, latin: str, fa: str) -> int:
    """عنوانِ پوستر، ریلز و صدای ساخته‌شدهٔ فروشگاه («ABAone — پوسترِ آبپاش») را با نامِ فارسیِ برند می‌نویسد. ⇒ شمارِ عنوان‌های عوض‌شده. فقط عنوان؛ فایل‌ها دست‌نخورده."""
    n = 0
    for path, name in (("apps.thumbs.models", "Thumbnail"), ("apps.motion.models", "MotionRender"), ("apps.ai.audio_library_models", "AudioAsset")):
        try:
            model = getattr(__import__(path, fromlist=[name]), name)
            for row in model.objects.filter(store=store, title__icontains=latin):
                new = fatext.replace_latin_brand(row.title, latin, fa)
                if new != row.title:
                    row.title = new[:200]
                    row.save(update_fields=["title"])
                    n += 1
        except Exception:  # noqa: BLE001 — عنوانِ یک نوع نباید کلِ اصلاح را بخواباند
            logger.info("mktplan.repair: asset titles of %s skipped", name)
    return n


def fix_brand(store, log: Callable[[str], None]) -> dict:
    """نامِ فارسیِ برند را در همهٔ متن‌های دست‌نخوردهٔ برنامه می‌نشاند و توضیحِ فروشگاه را از جملهٔ تکراری و تاریخِ میلادی پاک می‌کند.

    ⇒ {description، rules، items، tasks، companions}. فقط کارِ بدونِ تصمیمِ مالک؛ هشتگ «#ABAone» ⇒ «#اباوان»؛ نشانی/دامنه/ایمیل دست‌نخورده. اگر نامِ
    فارسی با لاتین یکی است (فروشگاهِ فارسی‌نام) فقط توضیح/تاریخ اصلاح می‌شود. اجرای دوباره بی‌اثر است."""
    from apps.campaigns.tasks_board import CampaignTask as CT

    rep = {"description": 0, "rules": 0, "items": 0, "tasks": 0, "companions": 0}
    latin, fa = str(store.name or "").strip(), brand_mod.display_name(store)
    desc = fatext.jalalize_iso_dates(fatext.dedupe_text(store.description or ""))
    if desc != (store.description or ""):
        store.description = desc
        store.save(update_fields=["description", "updated_at"])
        rep["description"] = 1
        log("  توضیحِ فروشگاه: جملهٔ تکراری/تاریخِ میلادی برداشته شد.")
    prof = getattr(store, "profile", None)
    if prof is not None and prof.business_rules:
        new_rules = _fa_rules(prof.business_rules, latin, fa)
        if new_rules != prof.business_rules:
            prof.business_rules = new_rules
            prof.save(update_fields=["business_rules"])
            rep["rules"] = 1
            log("  دانشِ برند: تاریخِ میلادی، خلاصهٔ تکراری و یادداشتِ نام اصلاح شد.")
    if not fa or fa == latin:
        return rep
    rep["assets"] = _persian_asset_titles(store, latin, fa)
    rep["texts"] = brand_sync.persianize_store_texts(store, log)              # محصول، دانشِ برند، پاسخِ آماده، ارسالِ گروهیِ پیش‌نویس، کارتِ کمپین، ایده، عنوانِ عکس
    f = facts_mod.store_facts(store)
    for plan in (p for p in (_plan(store, "starter"), _plan(store, lines_mod.KEY)) if p is not None):
        keys: set[str] = set()
        name, goal = fatext.replace_latin_brand(plan.name or "", latin, fa), fatext.replace_latin_brand(plan.goal or "", latin, fa)
        if (name, goal) != (plan.name, plan.goal):                    # عنوان و هدفِ برنامه («برنامهٔ بازاریابیِ ABAone») هم نامِ فارسی بگیرد
            plan.name, plan.goal = name, goal
            plan.save(update_fields=["name", "goal", "updated_at"])
            rep["plans"] = rep.get("plans", 0) + 1
        for item in plan.items.all():
            if item.decision:
                continue
            changed = False
            for fld in ("title", "brief", "draft"):
                old = getattr(item, fld) or ""
                new = fatext.replace_latin_brand(old, latin, fa)
                if new != old:
                    setattr(item, fld, new[:240] if fld == "title" else new)
                    changed = True
            if changed:
                item.meta = {**(item.meta or {}), "checks": drafts.check(item.draft, f)}
                item.save()
                rep["items"] += 1
            if item.kind == "sms":                                          # ارسالِ گروهیِ پیش‌نویسِ همین کار هم همان متنِ فارسی + لینکِ ردیابی را بگیرد
                rep["broadcasts"] = rep.get("broadcasts", 0) + tracking.sync_broadcasts(item, brand_pairs=[(latin, fa)])
            for r in refs.of_type(item, "campaign_task"):
                task = CT.objects.filter(pk=r["id"]).first()
                if task is None or task.state in (CT.State.DONE, CT.State.DROPPED):
                    continue
                title, detail = fatext.replace_latin_brand(task.title, latin, fa), fatext.replace_latin_brand(task.detail, latin, fa)
                if (title, detail) != (task.title, task.detail):
                    task.title, task.detail = title, detail
                    task.save(update_fields=["title", "detail", "updated_at"])
                    rep["tasks"] += 1
            if item.kind in ("thumbnail", "image", "motion", "voiceover", "line_poster", "line_reel"):
                keys.add(item.key)
        rep["companions"] += _refresh_companions(plan, f, keys, log)
    return rep


def _refresh_companions(plan: MarketingPlan, f: dict, keys: set[str], log: Callable[[str], None]) -> int:
    """کاور/موشن/صدای منتظرِ کارهای ``keys`` را با متنِ تازه (نامِ فارسیِ برند) دوباره می‌سازد. ⇒ شمارِ همراه‌های بازساخته."""
    from apps.motion import services as M
    from apps.motion.models import MotionRender as R
    from apps.thumbs import services as T
    from apps.thumbs.models import Thumbnail

    n = 0
    rerun: set[str] = set()
    for item in plan.items.filter(key__in=keys).order_by("day", "order", "id"):
        pillar = (item.meta or {}).get("pillar") or ""
        line = (item.meta or {}).get("line") or {}
        if item.kind in ("thumbnail", "image", "line_poster"):
            want = lines_mod.poster_content(f, line) if item.kind == "line_poster" and line else drafts.thumb_content(f, pillar or "intro")
            for r in refs.of_type(item, "thumbnail"):
                t = Thumbnail.objects.filter(pk=r["id"]).first()
                content = (t.spec or {}).get("content") or {} if t is not None else {}
                if t is not None and any(content.get(k) != v for k, v in want.items()):
                    T.rerender(t, {"content": want})
                    n += 1
        elif item.kind in ("motion", "line_reel"):
            spec = lines_mod.motion_spec(f, line) if item.kind == "line_reel" and line else drafts.motion_spec(f, pillar or "intro")
            for r in refs.of_type(item, "motion_render"):
                render = R.objects.filter(pk=r["id"]).first()
                if render is not None and render.state in (R.State.QUEUED, R.State.WAITING_NODE, R.State.PREPARING) and _scene_sig(render.spec) != _scene_sig(spec):
                    M.cancel(render)
                    refs.remove(item, "motion_render", render.pk)
                    rerun.add(item.key)
                    n += 1
        elif item.kind == "voiceover":
            rerun.add(item.key)
    runner.sync_plan(plan, refresh=True)
    _rerun(plan, rerun, log)
    return n


# ----------------------------------------------------------------------------- گام ۷: پیش‌نویسِ هر قالب و جای‌گیرها (۱۲/۰۵)

def _variant(plan: MarketingPlan, item: PlanItem) -> int:
    """شمارهٔ کار در میانِ کارهای هم‌زاویه + جابه‌جاییِ دور (همان ``producers.cycle_variant``؛ ۱۲/۱۳: بی‌آن گامِ drafts متنِ دورِ ۲ را به قالبِ دورِ ۱ برمی‌گرداند)."""
    return producers.cycle_variant(plan, item)


_LEAD = re.compile(r"^\s*(?:\d+\)|(?:اسلاید|فریم|صحنه)\s*\d+\)|[•\-]|(?:\d+\s*)?[^:\n]{0,40}:)\s*(?:(?:اسلاید|فریم|صحنه)\s*—\s*)?")


def _core_lines(text: str) -> list[str]:
    """متن را به «هستهٔ خط‌ها» می‌شکند: بی‌برچسبِ ابتدای خط (شماره/اسلاید/«قلاب:»)، بی‌https://، بی‌فاصله و علامت؛ خطِ هشتگ/لینک/پانوشت کنار گذاشته می‌شود."""
    out = []
    for ln in str(text or "").split("\n"):
        if not ln.strip() or ln.lstrip().startswith(("هشتگ", "لینکِ ردیابی", "نوع:", "فقط پیش‌نویس", "موضوع:")):
            continue
        core = re.sub(r"[\W_]+", "", _LEAD.sub("", re.sub(r"https?://", "", ln), count=1))
        if len(core) >= 8:
            out.append(core)
    return out


def noop_polish(old: str, template: str) -> bool:
    """True اگر ``old`` که «پولیش‌شده» علامت خورده در واقع همان قالبِ قاعده‌محور است (پولیشِ قدیمی خروجیِ بی‌تغییر را هم «انجام‌شده» می‌گرفت).

    معیار: دست‌کم ۶۰٪ِ خط‌های متن (بی‌برچسب و علامت) عیناً در قالبِ امروز هست؛ بازنویسیِ واقعیِ هوش مصنوعی جمله‌های تازه می‌آورد و این نسبت را پایین می‌آورد."""
    lines = _core_lines(old)
    if not lines:
        return False
    flat = "".join(_core_lines(template))
    return sum(1 for c in lines if c in flat) / len(lines) >= 0.6


def fix_drafts(store, log: Callable[[str], None]) -> dict:
    """پیش‌نویسِ دست‌نخوردهٔ پست/کاروسل/استوری/ریلز/ایمیل را با قالبِ امروز و واقعیت‌های فروشگاه می‌سازد؛ جای‌گیرِ قابلِ‌پرشدن را در بقیه پر می‌کند.

    «دست‌نخورده» = بدونِ تصمیم، ``edited``/``polished``/``adopted`` نیست. متنِ پولیش‌شده یا ویرایش‌شده بازنویسی نمی‌شود؛ فقط جای‌گیرهای شناخته‌شده از واقعیت‌ها پر می‌شود
    (``slots.fill_known``). کارِ کارِ دارای جای‌گیرِ فقط-مالک ⇒ ``needs_you`` (تأییدش بسته). کارِ کمپینِ وصل‌شده هم همان متن را می‌گیرد. ⇒ {redrafted، filled، needs_you}."""
    from apps.campaigns.tasks_board import CampaignTask as CT

    rep = {"redrafted": 0, "filled": 0, "needs_you": 0}
    plan = _plan(store, "starter")
    if plan is None:
        return rep
    f = _ctx(store, plan, log).f                                      # واقعیت‌ها + شمارهٔ دور (``f["cycle"]``) تا قالبِ دورِ تازه ساخته شود، نه قالبِ دورِ ۱ (۱۲/۱۳)
    for item in plan.items.order_by("day", "order", "id"):
        if item.decision or item.kind not in (*_CONTENT, "email", "profile") or not item.draft:
            continue
        meta = item.meta or {}
        pillar = meta.get("pillar") or ""
        variant = _variant(plan, item)
        old = item.draft
        template = ""
        if item.kind == "profile":                                       # بایو/هایلایت: بی‌زاویه؛ از قالبِ امروز (رقمِ فارسی «(۸۸ نویسه)»)
            if (plan.summary or {}).get("previous_cycle"):               # دورِ دوم به بعد: «بازبینیِ پروفایل» است و p_profile مالکِ متنش است
                continue
            template = drafts.profile_draft(f) if not (meta.get("edited") or meta.get("adopted")) else ""
        elif pillar and not (meta.get("edited") or meta.get("adopted")):
            template = drafts.content_draft(item.kind, pillar, f, variant) if item.kind in _CONTENT else drafts.email_draft(f, pillar, variant)
        # «پولیش‌شده»ای که فقط همان قالبِ قاعده‌محور است (پولیشِ قدیمی خروجیِ بی‌تغییر را «انجام‌شده» می‌گرفت) دوباره با قالبِ تازه ساخته و دوباره در صفِ پولیش می‌رود
        stale_polish = bool(template) and bool(meta.get("polished")) and noop_polish(tracking.strip_link(old), template)
        if template and (not meta.get("polished") or stale_polish):
            new = template
            if stale_polish:
                meta = {k: v for k, v in meta.items() if k != "polished"}
            # «موعدِ پیشنهادیِ انتشار» که کارِ کمپین به متن می‌چسباند، سرِ جایش می‌ماند
            kind_of_change = "redrafted"
        else:
            new = slots_mod.fill_known(old, f, variant=variant)
            kind_of_change = "filled"
        new = drafts.sync_note(drafts.tidy_hashtag_lines(new))        # هشتگ‌های یکدست (با #، بی‌تکرار) و پانوشتِ درست حتی در متنِ پولیش‌شده/ویرایش‌شده
        if kind_of_change == "redrafted":
            new = tracking.carry_link(old, new)                       # خطِ «لینکِ ردیابی‌شده» با متنِ تازه هم می‌ماند
        if new != old:
            item.draft = new
            rep[kind_of_change] += 1
            for r in refs.of_type(item, "campaign_task"):
                task = CT.objects.filter(pk=r["id"]).first()
                if task is not None and task.state not in (CT.State.DONE, CT.State.DROPPED) and (task.detail or "").startswith(old):
                    task.detail = new + task.detail[len(old):]
                    task.save(update_fields=["detail", "updated_at"])
            item.ai_wait = kind_of_change == "redrafted" or item.ai_wait
        item.meta = {**slots_mod.status_after({k: v for k, v in meta.items() if k != "needs_you" or meta.get("needs_you_by") == "slots"}, item.draft), "checks": drafts.check(item.draft, f)}
        if item.meta.get("needs_you_by") == "slots":
            rep["needs_you"] += 1
        item.save()
        if new != old:
            log(f"  «{item.key}»: " + ("با قالبِ تازه ساخته شد." if kind_of_change == "redrafted" else "جای‌گیرها از واقعیت‌های فروشگاه پر شد."))
    rep["ideas"] = _rebalance_ideas(plan, f, log)
    rep["ideas_slots"] = _drop_slot_ideas(plan, log)
    runner.sync_plan(plan, refresh=True)
    keys = {i.key for i in plan.items.filter(kind__in=("voiceover", "motion", "thumbnail", "image")) if not i.decision}
    rep["companions"] = _refresh_companions(plan, f, keys, log)
    return rep


def _drop_slot_ideas(plan: MarketingPlan, log: Callable[[str], None]) -> int:
    """ایده‌ای که جای‌گیرِ فقط-مالک («[پیشنهادِ واقعیِ شما]») دارد از کارِ «بانکِ ایده»ِ بی‌تصمیم برداشته می‌شود (در بانکِ ایده می‌ماند) و فهرستِ کار از ایده‌های بی‌جای‌گیر نوشته می‌شود.

    چرا (۱۲/۰۷): کارِ «ایده‌های دو هفتهٔ بعد» آماده بود ولی ایدهٔ ۱۲۵ یک جای‌گیرِ مالک داشت. ⇒ تعدادِ کارهای اصلاح‌شده. اجرای دوباره بی‌اثر است."""
    from apps.ideabank.models import StoreIdea

    n = 0
    for item in plan.items.filter(kind="ideas", decision=""):
        rows = {int(r["id"]): r for r in refs.of_type(item, "idea")}
        ideas = {r.pk: r for r in StoreIdea.objects.filter(pk__in=list(rows))}
        bad = [pk for pk, r in ideas.items() if slots_mod.has_open(" ".join(str((r.data or {}).get(k) or "") for k in ("title", "logline", "hook", "shoot", "cta")))]
        if not bad:
            continue
        for pk in bad:
            refs.remove(item, "idea", pk)
        keep = [ideas[pk] for pk in rows if pk in ideas and pk not in bad]
        item.draft = "\n".join(f"• {(r.data or {}).get('title', r.key)}" for r in keep)
        item.save()
        n += 1
        log(f"  «{item.key}»: {len(bad)} ایدهٔ دارای جای‌گیرِ مالک از فهرستِ آماده برداشته شد.")
    return n


def _rebalance_ideas(plan: MarketingPlan, f: dict, log: Callable[[str], None]) -> int:
    """بانکِ ایده‌ای که بیشترِ ایده‌هایش روی یک محصول (محصولِ شاخص) می‌چرخد، در فروشگاهِ چندخطی دوباره با ایده‌های متعادلِ بینِ خط‌ها پر می‌شود.

    ایده‌های قبلی در بانک می‌ماند (چیزی پاک نمی‌شود)؛ فقط پیوندِ «ایده»ی کارِ برنامه برداشته و تولیدکننده دوباره اجرا می‌شود. ⇒ تعدادِ کارهای اصلاح‌شده."""
    from apps.ideabank.models import StoreIdea

    flagship = str(f.get("flagship") or "").strip()
    if len(f.get("subjects") or []) < 3 or not flagship:
        return 0
    keys: set[str] = set()
    for item in plan.items.filter(kind="ideas"):
        rows = list(StoreIdea.objects.filter(pk__in=[int(r["id"]) for r in refs.of_type(item, "idea")]))
        titles = [str((r.data or {}).get("title", "")) for r in rows]
        if item.decision or not titles or sum(flagship in t for t in titles) * 2 < len(titles):
            continue
        for r in refs.of_type(item, "idea"):
            refs.remove(item, "idea", r["id"])
        item.save(update_fields=["refs", "updated_at"])
        keys.add(item.key)
    _rerun(plan, keys, log)
    return len(keys)


# ----------------------------------------------------------------------------- گام ۸: هم‌خوانیِ شمارِ خط‌های محصول (۱۲/۰۵)

#: نشانهٔ قالبِ قدیمیِ کپشنِ خط‌ها: «قیمت و موجودی: از طریقِ استعلام — https://…» (بی‌آنکه بگوید «چطور»)؛ قالبِ امروز «با استعلام — واتساپ یا تلفن …» می‌گوید
_LEGACY_LINE_MARK = "از طریقِ استعلام"


def legacy_line_caption(text: str) -> bool:
    """True اگر کپشنِ خط هنوز قالبِ قدیمی (بی‌راهِ استعلام) است؛ نشانهٔ «پولیشِ بی‌تغییرِ قدیمی که انجام‌شده علامت خورده بود»."""
    return _LEGACY_LINE_MARK in str(text or "")


def fix_linesync(store, log: Callable[[str], None]) -> dict:
    """هر شمارِ «n خانواده، m کدِ کالا»ی داخلِ پیش‌نویسِ کارهای «خط‌های محصول» (ریلز، کاتالوگ، کپشن، کارِ کمپین) را با ``meta.line`` یکی می‌کند.

    کپشنِ دست‌نخوردهٔ هر خط (بی‌ویرایش/پذیرش) با قالبِ امروز (نامِ فارسیِ برند، راهِ استعلام، هشتگ) دوباره ساخته می‌شود؛ کپشنی که «پولیش‌شده» علامت خورده ولی
    در واقع همان قالبِ قاعده‌محور است (پولیشِ قدیمی خروجیِ بی‌تغییر را «انجام‌شده» می‌گرفت: ``noop_polish`` یا نشانهٔ قالبِ قدیمی) هم از نو ساخته و دوباره در صفِ پولیش می‌رود
    (۱۲/۰۶: سه کپشنِ آبپاش/شیرآلات/اتصالِ سریع همین‌طور جا مانده بود). تغییرِ ``meta.line`` (صفحهٔ محصولِ شاخص، یادداشتِ ستون‌ها) حتی وقتی متن عوض نشود ذخیره می‌شود.
    ⇒ {items، captions، stale_polish، mismatches (پس از اصلاح)}."""
    from apps.campaigns.tasks_board import CampaignTask as CT

    rep = {"items": 0, "captions": 0, "stale_polish": 0, "mismatches": 0}
    plan = _plan(store, lines_mod.KEY)
    if plan is None:
        return rep
    f = facts_mod.store_facts(store)
    pick = list((plan.summary or {}).get("lines_pick") or [])
    fresh = {ln["category_id"]: ln for ln in lines_mod.top_lines(store, only=pick or None, light=True)}
    for item in plan.items.filter(kind__in=lines_mod.LINE_KINDS).order_by("day", "order", "id"):
        line = (item.meta or {}).get("line") or {}
        if not line or item.decision:
            continue
        new_line = fresh.get(line.get("category_id")) or {}
        meta = dict(item.meta or {})
        meta_touched = False
        for key in ("site_url", "column_notes"):                    # صفحهٔ محصولِ شاخص برای لینکِ ردیابی؛ یادداشتِ ستون‌ها: عددِ مرتب‌شدهٔ فارسی
            if new_line.get(key) and line.get(key) != new_line[key]:
                line = {**line, key: new_line[key]}
                meta_touched = True
        if meta_touched:
            meta["line"] = line
        old = item.draft or ""
        new = lines_mod.sync_numbers(old, line)
        stale = False
        if item.kind == "line_post" and not (meta.get("edited") or meta.get("adopted")):
            template = lines_mod.caption_draft(f, line)
            stale = bool(meta.get("polished")) and (legacy_line_caption(old) or noop_polish(tracking.strip_link(old), template))
            if not meta.get("polished") or stale:
                new = tracking.carry_link(old, template)
                if stale:
                    meta.pop("polished", None)
                    rep["stale_polish"] += 1
        if new == old and not meta_touched and not stale:
            rep["mismatches"] += len(lines_mod.number_problems(item.draft, line))
            continue
        item.draft = new
        if new != old:
            if item.kind == "line_post":
                rep["captions"] += 1
                item.ai_wait = True
            for r in refs.of_type(item, "campaign_task"):
                task = CT.objects.filter(pk=r["id"]).first()
                if task is not None and task.state not in (CT.State.DONE, CT.State.DROPPED) and (task.detail or "").startswith(old):
                    task.detail = new + task.detail[len(old):]
                    task.save(update_fields=["detail", "updated_at"])
        item.meta = {**meta, "checks": drafts.check(new, f)}
        item.save()
        rep["items"] += 1
        log(f"  «{item.title}»: " + ("شمارِ خط/کپشن با دادهٔ خط یکی شد." if new != old else "دادهٔ خط (صفحهٔ محصول/یادداشتِ ستون‌ها) به‌روز شد."))
        rep["mismatches"] += len(lines_mod.number_problems(item.draft, line))
    return rep


# ----------------------------------------------------------------------------- گام ۱۰: لینکِ ردیابی‌شدهٔ هر کار (۱۲/۰۵)

def fix_links(store, log: Callable[[str], None]) -> dict:
    """برای هر کارِ محتوایی (پست، کاروسل، استوری، ریلز، پروفایل، ایمیل، پیامک، دایرکت، کپشنِ خط) لینکِ ``/go/<شناسه>/`` می‌سازد و به پیش‌نویسِ دست‌نخورده می‌افزاید.

    ⇒ {links، items، skipped}. ``nm_insight`` نصب نباشد یا نشانیِ عمومی/مقصد ست نباشد ⇒ بی‌لینک. اجرای دوباره همان لینک‌ها را برمی‌گرداند."""
    from . import tracking

    rep = {"links": 0, "items": 0, "skipped": 0}
    if not tracking.available() or not tracking.public_base():
        log("  nm_insight یا PUBLIC_BASE_URL در دسترس نیست؛ لینکی ساخته نشد.")
        return rep
    f = facts_mod.store_facts(store)
    for plan in (p for p in (_plan(store, "starter"), _plan(store, lines_mod.KEY)) if p is not None):
        for item in plan.items.filter(kind__in=tracking.LINK_KINDS).order_by("day", "order", "id"):
            old_draft = item.draft
            if tracking.apply(plan, item, f):
                item.save()
                rep["links"] += 1
                rep["items"] += int(item.draft != old_draft)
            else:
                rep["skipped"] += 1
    log(f"  {rep['links']} لینکِ ردیابی‌شده.")
    return rep


# ----------------------------------------------------------------------------- گام ۹: بازسازیِ کاتالوگ و ارائه (۱۲/۰۵)

def _persian_doc_brand(store, doc) -> bool:
    """عنوان و «brief»ِ سندِ طراحی را از نامِ لاتینِ برند به نامِ فارسی می‌برد (سندِ قدیمی «ارائهٔ کوتاهِ ABAone» بود). ⇒ آیا چیزی عوض شد؟ نامِ فارسی/لاتین یکی ⇒ بی‌اثر."""
    latin, fa = str(store.name or "").strip(), brand_mod.display_name(store)
    if not fa or fa == latin:
        return False
    title = fatext.replace_latin_brand(doc.title or "", latin, fa)
    data = dict(doc.data or {})
    brief = fatext.replace_latin_brand(str(data.get("brief") or ""), latin, fa)
    if title == (doc.title or "") and brief == str(data.get("brief") or ""):
        return False
    doc.title = title
    if "brief" in data:
        data["brief"] = brief
        doc.data = data
    doc.save(update_fields=["title", "data", "updated_at"])
    return True


def fix_docs(store, log: Callable[[str], None]) -> dict:
    """کاتالوگ و ارائهٔ پیش‌نویسِ قاعده‌ایِ فروشگاه را در جا دوباره می‌سازد و قیمتِ منتشرنشده را دوباره «استعلام» می‌کند. ⇒ {rebuilt، skipped، video}.

    سندی که دستی/هوشمند است (``source``) یا کارِ برنامهٔ وصل‌شده‌اش تصمیم گرفته شده دست نمی‌خورد. پس از بازسازی ``producers.apply_inquiry`` + نگهدارِ قیمت اجرا و ویدیوی ارائه
    دوباره ساخته می‌شود (مثلِ گامِ prices)."""
    from apps.design_studio import services as DS
    from apps.design_studio.models import DesignDoc

    rep = {"rebuilt": 0, "skipped": 0, "video": 0}
    plans = [p for p in (_plan(store, "lines"), _plan(store, "starter")) if p is not None]
    if not plans:
        return rep
    ctx = _ctx(store, plans[0], log)
    decided: set[int] = set()
    for plan in plans:
        for it in plan.items.filter(kind__in=("catalog", "deck", "line_catalog")).exclude(decision=""):
            decided |= {int(r["id"]) for r in refs.of_type(it, "design_doc")}
    touched: set[int] = set()
    for doc in DesignDoc.objects.filter(store=store, kind__in=("catalog", "deck", "ui")).order_by("id"):
        if doc.pk in decided:
            rep["skipped"] += 1
            continue
        _persian_doc_brand(store, doc)
        try:
            DS.rebuild_doc(doc)
        except DS.DesignError as exc:
            rep["skipped"] += 1
            log(f"  سند «{doc.title}»: {exc}")
            continue
        doc.refresh_from_db()
        if doc.kind == "ui":                          # پیش‌نویسِ سایتِ ساخته‌شده از طرحِ قدیمی کنار گذاشته می‌شود (منتشر نشده)؛ کارِ «صفحهٔ فرود» دوباره از طرحِ تازه می‌سازد
            doc.meta = {k: v for k, v in (doc.meta or {}).items() if k != "site"}
            doc.save(update_fields=["meta", "updated_at"])
            for plan in plans:
                for it in plan.items.filter(kind="landing"):
                    for r in refs.of_type(it, "site_project"):
                        refs.remove(it, "site_project", r["id"])
                    it.save(update_fields=["refs", "updated_at"])
                    _rerun(plan, {it.key}, log)
            rep["rebuilt"] += 1
            log(f"  طرحِ «{doc.title}»: با قالبِ فروشگاهی از دادهٔ واقعی دوباره ساخته شد.")
            continue
        producers.apply_price_hold(ctx, doc)
        if doc.kind == "catalog" and doc.pk in {int(r["id"]) for p in plans if p.key == lines_mod.KEY for it in p.items.filter(kind="line_catalog") for r in refs.of_type(it, "design_doc")}:
            DS.apply_ops(doc, [{"op": "set_settings", "set": {"image_fit": "contain"}}])
        rep["rebuilt"] += 1
        touched.add(doc.pk)
        log(f"  سند «{doc.title}»: دوباره ساخته شد (نسخهٔ {doc.rev}).")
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


def fix_visuals(store, log: Callable[[str], None]) -> dict:
    """جای خالیِ عکسِ کاتالوگ/ارائه (جلد و محصولِ بی‌عکس) را با تصویرِ صحنهٔ شخصیتِ برندِ فروشگاه پر می‌کند. ⇒ {docs، products، covers}.

    چرا (۱۲/۰۶): نمونهٔ دستیِ چغر (``source=sample``) را ``fix_docs`` بازسازی نمی‌کند و محصولاتش بی‌عکس‌اند؛ جلد و صفحهٔ محصول کادرِ گرادیانِ تهی بود.
    «بی‌عکس» یعنی بدونِ تصویر یا فقط یک زمینهٔ سادهٔ بی‌جزئیات (``images.looks_like_placeholder``؛ چغر «backdrop-teal.jpg» داشت).
    فقط سندِ تصمیم‌نگرفته؛ فقط محصول/جلدِ بی‌عکس؛ متن، قیمت، صفحه‌ها و ``price_hold`` دست‌نخورده. تصویر از ``products.brand_visuals`` (صحنهٔ بی‌شفافیتِ شخصیتِ اصلی) و
    به‌ترتیبِ چرخشی می‌آید؛ جلد ترجیحاً تصویرِ افقی می‌گیرد. فروشگاهِ بی‌شخصیت ⇒ بی‌اثر. اجرای دوباره بی‌اثر است."""
    from apps.design_studio import images as dimg, products as prod
    from apps.design_studio.models import DesignDoc

    rep = {"docs": 0, "products": 0, "covers": 0}
    src = dimg.ImageSource(store)

    def blank(ref) -> bool:
        """مرجعِ تصویرِ خالی یا فقط «زمینهٔ سادهٔ بی‌جزئیات» (گرادیانِ جای‌خالی)؟"""
        if not ref:
            return True
        path = src.path(str(ref))
        return bool(path and path.is_file() and dimg.looks_like_placeholder(path))

    vis = prod.brand_visuals(store)
    pool = [r for k in ("wide", "square", "portrait", "tall") for r in vis.get(k, [])]
    if not pool:
        return rep
    cover = (vis.get("wide") or pool)[0]
    decided: set[int] = set()
    for plan in (p for p in (_plan(store, "lines"), _plan(store, "starter")) if p is not None):
        for it in plan.items.filter(kind__in=("catalog", "deck", "line_catalog")).exclude(decision=""):
            decided |= {int(r["id"]) for r in refs.of_type(it, "design_doc")}
    for doc in DesignDoc.objects.filter(store=store, kind__in=("catalog", "deck")).order_by("id"):
        if doc.pk in decided:
            continue
        data = dict(doc.data or {})
        products = [dict(p) for p in data.get("products") or []]
        n_prod = n_cover = k = 0
        for p in products:
            if not p.get("images") or all(blank(r) for r in p["images"]):
                p["images"], p["image_fallback"] = [pool[k % len(pool)]], True
                k += 1
                n_prod += 1
        key, ctype = ("pages", "cover") if doc.kind == "catalog" else ("slides", "title")
        pages = [dict(x) for x in data.get(key) or []]
        for pg in pages:
            if pg.get("type") == ctype and blank(pg.get("image")):
                pg["image"] = cover
                n_cover += 1
        if not (n_prod or n_cover):
            continue
        data["products"], data[key] = products, pages
        doc.data = data
        doc.rev += 1
        doc.save(update_fields=["data", "rev", "updated_at"])
        rep["docs"] += 1
        rep["products"] += n_prod
        rep["covers"] += n_cover
        log(f"  سند «{doc.title}»: {n_prod} محصولِ بی‌عکس و {n_cover} جلدِ بی‌عکس تصویرِ شخصیتِ برند گرفت (نسخهٔ {doc.rev}).")
    return rep


# ----------------------------------------------------------------------------- گام ۱۱: دورِ دوم و کارهای دورِ قبل (۱۲/۰۷)

def fix_cycles(store, log: Callable[[str], None]) -> dict:
    """کارِ «پروفایل»ِ برنامهٔ دورِ دوم به بعد را از کارهای راه‌اندازیِ دورِ قبل جدا می‌کند و با «بازبینیِ پروفایل» (``producers._profile_review``) دوباره می‌سازد.

    فقط برنامه‌ای که ``summary.previous_cycle`` دارد و کارِ بی‌تصمیم؛ کارِ کمپینیِ دورِ قبل (``producers._prior_cycle_task_ids``) از ``refs`` برداشته می‌شود، خودِ کارِ
    کمپین و تاریخش دست‌نخورده می‌ماند. اجرای دوباره بی‌اثر است. ⇒ {detached، rebuilt}."""
    rep = {"detached": 0, "rebuilt": 0}
    for plan in MarketingPlan.objects.filter(store=store):
        if not (plan.summary or {}).get("previous_cycle") or (plan.summary or {}).get("archived"):
            continue
        prior = producers._prior_cycle_task_ids(_ctx(store, plan, log))
        keys: set[str] = set()
        for item in plan.items.filter(kind="profile", decision=""):
            mine = [r for r in refs.of_type(item, "campaign_task") if str(r.get("id")) in prior]
            if not mine:
                continue
            for r in mine:
                refs.remove(item, "campaign_task", r["id"])
            item.draft = ""
            item.meta = {k: v for k, v in (item.meta or {}).items() if k not in ("adopted", "polished", "checks")}
            item.save(update_fields=["refs", "draft", "meta", "updated_at"])
            rep["detached"] += len(mine)
            keys.add(item.key)
            log(f"  {item.key}: {len(mine)} کارِ راه‌اندازیِ دورِ قبل جدا شد.")
        if keys:
            _rerun(plan, keys, log)
            rep["rebuilt"] += len(keys)
    return rep


# ----------------------------------------------------------------------------- گام ۱۲: بانکِ ایدهٔ پر (۱۲/۱۲)

#: خطای قدیمیِ «بانکِ ایده پر است» در last_error («ValueError: برای این درخواست ایدهٔ تازه‌ای نمانده؛ …»)
_POOL_FULL = re.compile(r"ایدهٔ تازه.?ای نمانده")


def fix_ideas(store, log: Callable[[str], None]) -> dict:
    """کارِ «ایده‌ها»ی ناموفقِ بانکِ پر را صفر و دوباره اجرا می‌کند؛ ⇒ {reset}.

    فقط کارِ بی‌تصمیمِ ``FAILED`` از برنامهٔ بایگانی‌نشده که ``last_error`` اش «ایدهٔ تازه‌ای نمانده» است: شمارندهٔ ``meta.tries`` (به ۶ رسیده بود، پس تیکِ
    پس‌زمینه دیگر امتحانش نمی‌کرد) صفر می‌شود و ``producers.p_ideas`` ی امروز اجرا می‌شود (ایده می‌سازد یا «نیازمندِ شما»). اجرای دوباره بی‌اثر است."""
    rep = {"reset": 0}
    thin = 0
    for plan in MarketingPlan.objects.filter(store=store):
        if (plan.summary or {}).get("archived"):
            continue
        keys: set[str] = set()
        for item in plan.items.filter(kind="ideas", decision="", status=PlanItem.Status.FAILED):
            if not _POOL_FULL.search(item.last_error or ""):
                continue
            item.meta = {**(item.meta or {}), "tries": 0}
            item.save(update_fields=["meta", "updated_at"])
            keys.add(item.key)
            rep["reset"] += 1
            log(f"  {item.key}: خطای «بانکِ ایده پر است» صفر شد و دوباره اجرا می‌شود.")
        # (۱۲/۱۳) کارِ «ایده‌ها»ی بی‌تصمیمی که کمتر از ``producers.MIN_IDEAS`` ایده دارد (مثلاً یک ایدهٔ تنها) با ایده‌های استفاده‌نشدهٔ بانک پر می‌شود
        for item in plan.items.filter(kind="ideas", decision="").exclude(status=PlanItem.Status.FAILED):
            if 0 < len(refs.of_type(item, "idea")) < producers.MIN_IDEAS:
                keys.add(item.key)
                thin += 1
                log(f"  {item.key}: فقط {len(refs.of_type(item, 'idea'))} ایده داشت؛ از بانکِ ایده پر می‌شود.")
        _rerun(plan, keys, log)
    if thin:
        rep["topped_up"] = thin
    return rep


# ----------------------------------------------------------------------------- گام ۱۳: کارِ صفِ بی‌صاحب (۱۲/۰۷)

def fix_queue(store, log: Callable[[str], None]) -> dict:
    """کارهای صفِ «ساختِ گفتار»ِ بی‌صاحبِ فروشگاه را لغو می‌کند (``services.audio.studio.cancel_orphan_jobs``). ⇒ {cancelled}. اجرای دوباره بی‌اثر است."""
    from services.audio import studio

    n = studio.cancel_orphan_jobs(store)
    log(f"  صف: {n} کارِ ساختِ گفتارِ بی‌صاحب لغو شد." if n else "  صف: کارِ بی‌صاحبی نبود.")
    return {"cancelled": n}


# ----------------------------------------------------------------------------- گام‌های ۱۲/۱۳: دورِ تازه بی‌تکرار، برچسب‌ها، تقویم

def fix_fresh(store, log: Callable[[str], None]) -> dict:
    """پیش‌نویس‌های بی‌تصمیمِ برنامهٔ دورِ ۲ به بعد که عیناً متنِ دورِ قبل‌اند تازه می‌شوند (``producers.freshen_item``). ⇒ {items، companions}.

    چرا (۱۲/۱۳): ۲۱ از ۴۵ پیش‌نویسِ دورِ ۲ِ چغر (ایمیل، پیامک، فهرست‌های کار، یادداشت‌های ساخت) کلمه‌به‌کلمه همان دورِ ۱ بود. فقط برنامهٔ بایگانی‌نشده با
    ``summary.cycle ≥ 2``؛ کارِ تصمیم‌گرفته یا پذیرفته‌شده از کمپین دست نمی‌خورد. کاری که پولیش‌پذیر است دوباره در صفِ بازنویسیِ هوش مصنوعی می‌رود. کاور/موشن/صدای
    منتظرِ همراهِ کارهای عوض‌شده با متنِ تازه دوباره ساخته می‌شوند (``_refresh_companions``). اجرای دوباره بی‌اثر است (متنِ تازه دیگر تکراری نیست)."""
    rep = {"items": 0, "companions": 0}
    for plan in MarketingPlan.objects.filter(store=store):
        if (plan.summary or {}).get("archived") or producers.plan_cycle(plan) < 2:
            continue
        ctx = _ctx(store, plan, log)
        changed: set[str] = set()
        for item in plan.items.order_by("day", "order", "id"):
            if item.decision:
                continue
            if producers.freshen_item(ctx, item):
                item.meta = {**slots_mod.status_after(item.meta, item.draft), "checks": drafts.check(item.draft, ctx.f)}
                if item.kind in runner._POLISHABLE:
                    item.ai_wait = True
                item.save()
                changed.add(item.key)
                rep["items"] += 1
                log(f"  «{item.key}»: متنِ دورِ قبل بود؛ با زاویهٔ تازه نوشته شد.")
        comp = {i.key for i in plan.items.filter(kind__in=("voiceover", "motion", "thumbnail", "image"), decision="") if (i.meta or {}).get("for") in changed}
        if comp:
            rep["companions"] += _refresh_companions(plan, ctx.f, comp, log)
        runner.sync_plan(plan, refresh=False)
    return rep


#: پیامک و پیامِ خصوصیِ قالبِ پیش از ۱۲/۲۶ (نه دلیل داشت نه دعوت)
_OLD_SHORT = re.compile(r"برای لغو دریافتِ پیام، «لغو»|فکر کردم شاید برای ")
#: جای خالی‌ای که مدل ساخته («[a]»، «[q1]»)؛ جای‌گیرِ مالک همیشه فارسی است
_MODEL_SLOT = re.compile(r"\[[A-Za-z][A-Za-z0-9_ ]{0,12}\]")


def fix_short(store, log: Callable[[str], None]) -> dict:
    """پیش‌نویسِ خرابِ پولیش‌شده به قالبِ امروز برمی‌گردد و دوباره در صفِ بازنویسی می‌رود. ⇒ {items}. اجرای دوباره بی‌اثر است.

    خراب یعنی: پیامک/دایرکتِ بلندتر از سقف، جملهٔ وارونه، جای خالیِ ساختهٔ مدل («[a]»)، ساختارِ ازدست‌رفتهٔ اسلاید/ثانیه، یا «چطور کار می‌کند»ِ مشتری با قدم‌های همکار.

    کارِ تصمیم‌گرفته‌شده و متنِ ویرایش‌شدهٔ مالک دست نمی‌خورد. ارسالِ گروهیِ پیش‌نویسِ وصل هم همان متن را می‌گیرد (``runner._apply_text``)."""
    rep = {"items": 0}
    for plan in MarketingPlan.objects.filter(store=store):
        if (plan.summary or {}).get("archived"):
            continue
        f = _ctx(store, plan, log).f
        for item in plan.items.filter(kind__in=(*drafts.LIMITS, *_CONTENT), decision="").exclude(draft=""):
            meta, pillar = item.meta or {}, (item.meta or {}).get("pillar") or ""
            if meta.get("edited") or meta.get("adopted") or (item.kind in _CONTENT and not pillar):
                continue
            old = item.draft
            if item.kind in _CONTENT:
                fresh = drafts.content_draft(item.kind, pillar, f, _variant(plan, item))
            else:
                fresh = drafts.sms_text(f, pillar or "offer") if item.kind == "sms" else drafts.dm_text(f)
            broken = (drafts.too_long(item.kind, old) or (item.kind in drafts.LIMITS and _OLD_SHORT.search(old)) or drafts.flipped(old, f) or _MODEL_SLOT.search(old)
                      or (meta.get("polished") and drafts.lost_structure(fresh, old))
                      or (pillar == "how" and drafts.partner_steps(f) and "از کجا شروع کنم" in old))
            new = tracking.carry_link(old, fresh)
            if not broken or new == old:
                continue
            runner._apply_text(item, new, old)
            item.draft, item.ai_wait = new, True
            item.meta = {**slots_mod.status_after({k: v for k, v in meta.items() if k not in ("polished", "polish")}, new), "checks": drafts.check(new, f)}
            item.save()
            rep["items"] += 1
            log(f"  «{item.key}»: پیش‌نویسِ خراب بود؛ با قالبِ امروز نوشته شد.")
    return rep


def fix_labels(store, log: Callable[[str], None]) -> dict:
    """نامِ برنامه‌ها با رقمِ فارسی، برچسب/یادداشتِ پیوندها فارسی و با نامِ امروزِ برند، عنوانِ کارِ کمپینِ پیش‌نویس با نامِ فارسیِ برند. ⇒ {plans، tasks، items}.

    چرا (۱۲/۱۳): «برنامهٔ بازاریابیِ چغر — دورِ 2»، برچسب‌های «کاتالوگِ آبپاش — ABAone (پیش‌نویس)» و «کاروسل: معرفی: ABAone چیست؟» با این‌که سندها «اباوان»
    نام گرفته بودند، و یادداشتِ «RuntimeError: ComfyUI is not reachable…» روی کارتِ «شخصیتِ برند». کارِ کمپینِ «انجام شد/لغو» دست نمی‌خورد. اجرای دوباره بی‌اثر است."""
    from apps.campaigns.tasks_board import CampaignTask as CT

    rep = {"plans": 0, "tasks": 0, "items": 0}
    latin, fa = runner.brand_names(store)
    for plan in MarketingPlan.objects.filter(store=store):
        name = fatext.fa_digits(plan.name or "") if re.search(r"[0-9]", plan.name or "") else plan.name
        if latin and fa and latin != fa:
            name = fatext.replace_latin_brand(name, latin, fa)
        if name != plan.name:
            plan.name = name[:200]
            plan.save(update_fields=["name", "updated_at"])
            rep["plans"] += 1
            log(f"  نامِ برنامه: {plan.name}")
        if (plan.summary or {}).get("archived"):
            continue
        if latin and fa and latin != fa:
            for item in plan.items.all():
                for r in refs.of_type(item, "campaign_task"):
                    t = CT.objects.filter(pk=r["id"]).first()
                    if t is None or t.state in (CT.State.DONE, CT.State.DROPPED):
                        continue
                    title = fatext.replace_latin_brand(t.title, latin, fa)[:200]
                    if title != t.title:
                        t.title = title
                        t.save(update_fields=["title", "updated_at"])
                        rep["tasks"] += 1
        before = {i.pk: (i.refs, i.status) for i in plan.items.all()}
        runner.sync_plan(plan, refresh=False)
        rep["items"] += sum(1 for i in plan.items.all() if before.get(i.pk) != (i.refs, i.status))
    return rep


def fix_calendar(store, log: Callable[[str], None]) -> dict:
    """تقویمِ برنامه‌های فعالِ فروشگاه: کارِ منتظرِ تاریخ‌گذشته به امروز و بعد می‌رود و برنامه‌ها پشتِ سرِ هم چیده می‌شوند (``pace.settle_store``). ⇒ گزارش.
    همان کاری که تیکِ پس‌زمینه هر ۱۰ دقیقه می‌کند؛ این گام برای اجرای فوری پس از استقرار است. اجرای دوباره بی‌اثر است."""
    out = pace.settle_store(store.pk)
    for pid in out["caught_up"]:
        p = MarketingPlan.objects.get(pk=pid)
        log(f"  «{p.key}»: کارهای منتظرِ تاریخ‌گذشته از {clock_jalali(p.start_date)} ادامه می‌یابد.")
    for pid in out["aligned"]:
        p = MarketingPlan.objects.get(pk=pid)
        log(f"  «{p.key}»: بعد از برنامهٔ قبلیِ فروشگاه، از {clock_jalali(p.start_date)} شروع می‌شود.")
    if not out["caught_up"] and not out["aligned"]:
        log("  تقویم درست بود؛ تغییری لازم نشد.")
    return out


def clock_jalali(d) -> str:
    """تاریخِ شمسیِ یک روز برای پیامِ گزارش. ورودی: date؛ خروجی: str."""
    from . import clock

    return clock.jalali(d)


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
            elif step == "brand":
                out[step] = fix_brand(store, log)
            elif step == "drafts":
                out[step] = fix_drafts(store, log)
            elif step == "linesync":
                out[step] = fix_linesync(store, log)
            elif step == "docs":
                out[step] = fix_docs(store, log)
            elif step == "visuals":
                out[step] = fix_visuals(store, log)
            elif step == "links":
                out[step] = fix_links(store, log)
            elif step == "cycles":
                out[step] = fix_cycles(store, log)
            elif step == "ideas":
                out[step] = fix_ideas(store, log)
            elif step == "queue":
                out[step] = fix_queue(store, log)
            elif step == "fresh":
                out[step] = fix_fresh(store, log)
            elif step == "labels":
                out[step] = fix_labels(store, log)
            elif step == "calendar":
                out[step] = fix_calendar(store, log)
            elif step == "short":
                out[step] = fix_short(store, log)
            else:
                out[step] = fix_spoken(store, respell or {}, log)
        except Exception as exc:  # noqa: BLE001 — خرابیِ یک گام بقیه را نمی‌خواباند
            logger.exception("mktplan repair step %s failed", step)
            out[step] = {"error": f"{exc.__class__.__name__}: {exc}"[:300]}
            log(f"  ✗ {out[step]['error']}")
    return out
