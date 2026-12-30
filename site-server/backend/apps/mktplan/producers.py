"""تولیدکننده‌ها: برای هر نوعِ کارِ برنامه یک تابع که «کارِ واقعیِ آن بخش» را با همان سرویسِ آن بخش می‌سازد.

قاعده‌ها (برای همهٔ تولیدکننده‌ها):

* **اول می‌پذیرد، بعد می‌سازد.** اگر فروشگاه از دورهای قبل چیزی دارد که به این کار می‌خورد (کارِ کمپین، رندرِ موشن، تامنیلِ منتظر، سندِ طراحی،
  مأموریتِ مشتری‌یاب…) همان به کار وصل می‌شود (و در صورتِ لزوم زمانش تازه می‌شود)؛ چیزِ تکراری ساخته نمی‌شود.
* **هر اجرا همان نتیجه را می‌دهد.** تولیدکننده اول ``item.refs`` را می‌بیند؛ ردیفی که زنده است دوباره ساخته نمی‌شود، ردیفِ لغوشده/پاک‌شده دوباره ساخته می‌شود.
* **هیچ‌چیز منتشر یا فرستاده نمی‌شود.** همه پیش‌نویس‌اند؛ پیامک فقط یک «ارسالِ گروهیِ پیش‌نویس» است که بدونِ تأیید نمی‌رود.
* **کارِ GPU همیشه در صفِ ماندگار می‌ماند.** گرهٔ خاموش خطا نیست: کار «منتظرِ سرورِ پردازش» می‌شود و با روشن‌شدنِ گره خودش اجرا می‌گردد.
* خطای یک تولیدکننده فقط همان کار را ``FAILED`` می‌کند و می‌ماند تا تیکِ بعدی دوباره امتحان کند؛ بقیهٔ برنامه ادامه می‌دهد.
"""
from __future__ import annotations

import copy
import logging
import re
from dataclasses import dataclass, field
from typing import Callable

from django.utils import timezone

from apps.common.fatext import fa_digits

from . import ai as plan_ai
from . import clock, drafts, errors, kinds, lines as lines_mod, refs, slots as slots_mod, tracking
from .models import PlanItem

logger = logging.getLogger(__name__)

PRODUCERS: dict[str, Callable] = {}


class NeedsYou(Exception):
    """کار فقط با دادهٔ خودِ مالک ادامه می‌یابد؛ متن برای مالک است."""


class NodeNotReady(Exception):
    """سرورِ پردازش (یا مدلِ لازم) هنوز آماده نیست؛ کار منتظر می‌ماند و تیکِ بعدی دوباره امتحان می‌کند."""


#: «ValueError: …» / «apps.x.MyError: …» در ابتدای متنِ خطا (نامِ کلاسِ پایتون) — همان ``errors.PY_ERR_PREFIX`` (نامِ قدیمی برای سازگاری)
_PY_ERR_PREFIX = errors.PY_ERR_PREFIX
_HAS_FA = re.compile(r"[\u0600-\u06FF]")
TECH_ERROR_FA = errors.TECH_ERROR_FA


def public_error(text: str) -> str:
    """متنِ خطای یک کار را برای نمایش به مالک پاک می‌کند: نامِ کلاسِ پایتون («ValueError:») و متنِ خامِ انگلیسی هرگز نمایش داده نمی‌شود.

    ورودی: text (مثلاً ``item.last_error``). خروجی: پیامِ فارسی؛ اگر پیامِ خطا فارسی بود همان (بی‌پیشوند)، اگر انگلیسیِ فنی بود جملهٔ فارسیِ
    الگوی شناخته‌شده (۱۲/۱۳: «سرورِ پردازش در دسترس نبود…»، ``errors.KNOWN``) وگرنه جملهٔ ثابتِ ``TECH_ERROR_FA``؛ خالی ⇒ ''. بدون اثرِ جانبی.
    فراخوانی‌شده از: runner.derive، runner.item_public، refs.state_of (یادداشتِ پیوندها)."""
    return errors.public_text(text)


def ideas_signature(store) -> str:
    """امضای کوتاهِ «وضعِ بانکِ ایده و واقعیت‌های برند»: شمارِ ایده‌های فروشگاه، شمارِ محصول‌ها و آخرین ویرایشِ پروفایل.

    چرا: کارِ «ایده‌ها» وقتی بانک پر است «نیازمندِ شما» می‌شود؛ تیکِ پس‌زمینه با عوض‌شدنِ این امضا (مالک ایده حذف کرد، محصول یا واقعیتِ تازه
    افزود) همان کار را خودکار دوباره امتحان می‌کند. ورودی: store. خروجی: str. مدل‌ها ⇐ خواندن: StoreIdea، Product، StoreProfile."""
    from apps.ideabank.models import StoreIdea

    ideas = StoreIdea.objects.filter(store=store).count()
    try:
        from apps.products.models import Product

        products = Product.objects.filter(store=store).count()
    except Exception:  # noqa: BLE001 — فقط امضاست
        products = 0
    prof = getattr(store, "profile", None)
    stamp = prof.updated_at.isoformat() if prof is not None and getattr(prof, "updated_at", None) else ""
    return f"{ideas}:{products}:{stamp}"


def plan_cycle(plan) -> int:
    """شمارهٔ دورِ یک برنامه: ``plan.summary["cycle"]`` (برنامهٔ نخست بی‌این کلید ⇒ ۱). ورودی: plan؛ خروجی: int ≥ ۱."""
    try:
        return max(1, int(((getattr(plan, "summary", None) or {}).get("cycle")) or 1))
    except (TypeError, ValueError):
        return 1


def prior_cycle_drafts(plan) -> set[str]:
    """متنِ عادی‌شدهٔ پیش‌نویس‌های دورهای قبلِ همین برنامه (برنامه‌های بایگانی‌شدهٔ همان فروشگاه با کلیدِ ``<کلید>-<n>``)؛ برای «متنِ دورِ قبل تکرار نشود».

    ورودی: plan؛ خروجی: set[str] (``drafts.norm_text``؛ تهی‌ها کنار). مدل‌ها ⇐ خواندن: MarketingPlan، PlanItem."""
    from .models import MarketingPlan

    if plan is None or not getattr(plan, "pk", None):
        return set()
    base = str(plan.key or "").split("-")[0]
    out: set[str] = set()
    olds = MarketingPlan.objects.filter(store_id=plan.store_id, key__startswith=f"{base}-").exclude(pk=plan.pk)
    for txt in PlanItem.objects.filter(plan__in=olds).values_list("draft", flat=True):
        n = drafts.norm_text(txt)
        if n:
            out.add(n)
    return out


def producer(*names: str):
    """دکوراتور: تابع را برای نوع‌های کارِ names به‌عنوانِ تولیدکننده ثبت می‌کند.

    ورودی: *names؛ خروجی: deco | fn.
    فراخوانی‌شده از: همین فایل: p_profile, p_content, p_testimonial, p_ideas….
    """
    def deco(fn):
        """تابعِ درونیِ دکوراتور: تابع را برای هر نام در ثبت می‌گذارد و برمی‌گرداند.

        ورودی: fn؛ خروجی: fn.
        """
        for n in names:
            PRODUCERS[n] = fn
        return fn

    return deco


@dataclass
class Ctx:
    """ساختارِ دادهٔ «Ctx» (dataclass)

    متدها: owner, sibling, url، cycle (شمارهٔ دورِ برنامه)، prior_drafts (متنِ عادی‌شدهٔ پیش‌نویس‌های دورهای قبل).
    (۱۲/۱۳) در دورِ دوم به بعد ``f["cycle"]`` گذاشته می‌شود تا ``drafts`` قلاب/زاویهٔ تازه بسازد و متنِ دورِ قبل تکرار نشود.
    """
    plan: object
    store: object
    user: object
    f: dict
    log: Callable = lambda msg: None
    #: مالک «دوباره بساز»ِ همین یک کار را زده است (نه اجرای کلِ برنامه)
    again: bool = False
    _items: dict = field(default_factory=dict)
    _prior: object = None

    def __post_init__(self):
        """دورِ برنامه را در واقعیت‌ها می‌گذارد (``f["cycle"]``، فقط دورِ ۲ به بعد؛ دورِ ۱ همان واقعیت‌های قبلی است). ورودی/خروجی: ندارد."""
        c = plan_cycle(self.plan)
        if c >= 2 and isinstance(self.f, dict) and self.f.get("cycle") != c:
            self.f = {**self.f, "cycle": c}

    @property
    def cycle(self) -> int:
        """شمارهٔ دورِ این برنامه (۱ برای برنامهٔ نخست؛ ``plan.summary.cycle``). خروجی: int."""
        return plan_cycle(self.plan)

    def prior_drafts(self) -> set[str]:
        """متنِ عادی‌شدهٔ (``drafts.norm_text``) همهٔ پیش‌نویس‌های دورهای بایگانی‌شدهٔ همین برنامه (کلیدِ ``<کلید>-<n>``). خروجی: set[str] (کَش در همین ctx).
        مدل‌ها ⇐ خواندن: MarketingPlan، PlanItem."""
        if self._prior is None:
            self._prior = prior_cycle_drafts(self.plan)
        return self._prior

    @property
    def owner(self):
        """ویژگیِ محاسبه‌شدهٔ «owner» (بدونِ پرانتز خوانده می‌شود)

        خروجی: self.user.
        """
        return self.user if getattr(self.user, "is_authenticated", False) else (self.plan.created_by or self.store.owner)

    def sibling(self, key: str):
        """کارِ هم‌پلنِ دیگر، **تازه از پایگاه‌داده**. (پیش‌تر یک بار خوانده و نگه داشته می‌شد؛ گوینده‌ای که زودتر از ریلزِ همراهش اجرا می‌شد پیش‌نویسِ
        خالیِ آن را می‌دید و به‌جای «متنِ گویندگی»ِ همان ریلز، متنِ ساختگیِ خودش را می‌خواند.)"""
        if not key:
            return None
        return self.plan.items.filter(key=key).first()

    def url(self, page_key: str) -> str:
        """نشانیِ صفحهٔ page_key را برای فروشگاهِ این برنامه می‌دهد.

        ورودی: page_key؛ خروجی: str.
        """
        return kinds.url_for(page_key, self.store.pk)


# ----------------------------------------------------------------------------- ابزارها

def _alive(item, type_: str) -> list[dict]:
    """پیوندهای این نوع که هنوز زنده‌اند (لغوشده/پاک‌شده/ناموفق حساب نمی‌شود)."""
    out = []
    for r in refs.of_type(item, type_):
        st, _note = refs.state_of(r)
        if st not in (refs.MISSING, refs.CANCELLED, refs.FAILED):
            out.append(r)
    return out


def _drop_dead(item, type_: str) -> None:
    """حذفِ «dead»

    ورودی: item, type_؛ خروجی: None.
    فراخوانی‌شده از: همین فایل: p_content, p_video_edit, p_motion, p_voiceover….
    """
    for r in refs.of_type(item, type_):
        if refs.state_of(r)[0] in (refs.MISSING, refs.CANCELLED):
            refs.remove(item, type_, r["id"])


def _checks(item, text: str, f: dict) -> None:
    """نتیجهٔ بررسی‌های متن (checks) را در meta آیتم می‌گذارد.

    ورودی: item, text, f؛ خروجی: None.
    """
    item.meta = {**(item.meta or {}), "checks": drafts.check(text, f)}


def _set_draft(ctx: Ctx, item: PlanItem, text: str) -> None:
    """پیش‌نویسِ قاعده‌محور را می‌نویسد، فقط اگر هنوز خالی است (متنِ پولیش‌شده یا ویرایش‌شده را پاک نمی‌کند)."""
    if not item.draft:
        item.draft = text
        item.ai_wait = True          # تا وقتی هوش مصنوعی برگردد و پولیشش کند
    _checks(item, item.draft, ctx.f)


def _owner_product(ctx: Ctx):
    """محصولِ مالکِ فروشگاه را (از واقعیت‌های برنامه) برمی‌گرداند.

    ورودی: ctx؛ خروجی: prod | …(…).
    مدل‌ها ⇐ خواندن: Product.
    فراخوانی‌شده از: همین فایل: _plan_campaign.
    """
    from apps.products.models import Product

    prod = None
    if ctx.f.get("flagship"):
        prod = Product.objects.filter(store=ctx.store, name=ctx.f["flagship"]).first()
    return prod or Product.objects.filter(store=ctx.store).order_by("pk").first()


_CONTENT_KINDS = ("post", "carousel", "story", "reel", "email")


def _variant(ctx: Ctx, item: PlanItem) -> int:
    """شمارهٔ این کار در میانِ کارهای هم‌زاویه (``meta.pillar``) به ترتیبِ برنامه: ۰ برای اولی، ۱ برای دومی…

    پرسش‌وپاسخ و موضوعِ محصولی بینِ دو کارِ هم‌زاویه می‌چرخد تا دو پست همان سه پرسش را تکرار نکنند. (۱۲/۱۳) در دورِ دوم به بعد
    ``drafts.CYCLE_SHIFT × (دور − ۱)`` افزوده می‌شود تا دورِ تازه پرسش‌وپاسخ، اعتراض و خطِ محصولِ دیگری بردارد (``cycle_variant``)."""
    pillar = (item.meta or {}).get("pillar") or ""
    if not pillar:
        return 0
    return cycle_variant(ctx.plan, item)


def cycle_variant(plan, item: PlanItem) -> int:
    """شمارهٔ کار در میانِ کارهای هم‌زاویهٔ ``plan`` + جابه‌جاییِ دور (``drafts.CYCLE_SHIFT × (دور − ۱)``). ورودی: plan، item؛ خروجی: int.
    فراخوانی‌شده از: ``_variant`` و ``repair._variant`` (یک منطق در دو جا)."""
    pillar = (item.meta or {}).get("pillar") or ""
    n = 0
    for other in plan.items.order_by("day", "order", "id"):
        if other.pk == item.pk:
            break
        if other.kind in _CONTENT_KINDS and (other.meta or {}).get("pillar") == pillar:
            n += 1
    return n + drafts.CYCLE_SHIFT * (plan_cycle(plan) - 1)


def _plan_campaign(ctx: Ctx, suffix: str):
    """کمپینِ این برنامه را (با پسوندِ suffix) پیدا یا می‌سازد.

    ورودی: ctx, suffix؛ خروجی: Campaign.objects.create(…) | c.
    مدل‌ها ⇐ نوشتن: Campaign.
    اثر جانبی: نوشتن در دیتابیس.
    خطا: NeedsYou.
    فراخوانی می‌کند: _owner_product.
    فراخوانی‌شده از: همین فایل: p_profile, p_content.
    """
    from apps.campaigns.models import Campaign

    brand = ctx.f.get("brand") or ctx.store.name                        # نامِ فارسیِ برند (نه «ABAone» لاتین) در نامِ کارتِ کمپین
    name = f"{brand} — برنامهٔ بازاریابی — {suffix}"[:200]
    legacy = f"{ctx.store.name} — برنامهٔ بازاریابی — {suffix}"[:200]      # کارتِ ساخته‌شده با نامِ لاتینِ قدیمی همان کارت است (اصلاح‌کننده نامش را فارسی می‌کند)
    c = Campaign.objects.filter(store=ctx.store, name=name).first() or (Campaign.objects.filter(store=ctx.store, name=legacy).first() if legacy != name else None)
    if c is not None:
        return c
    prod = _owner_product(ctx)
    if prod is None:
        raise NeedsYou("برای ساختنِ کمپین دست‌کم یک محصول ثبت کنید (فروشگاه ⇐ محصولات).")
    return Campaign.objects.create(store=ctx.store, product=prod, name=name, goal=(ctx.plan.goal or "")[:200], audience=ctx.f["audience"][:200],
                                   notes="ساخته‌شده توسط «برنامهٔ بازاریابی»؛ فقط پیش‌نویس است و چیزی خودکار منتشر نمی‌شود.")


def _retime_task(task, when) -> None:
    """تسکِ «retime»

    ورودی: task, when؛ خروجی: None.
    اثر جانبی: نوشتن در دیتابیس.
    فراخوانی‌شده از: همین فایل: p_profile, p_content, p_testimonial, p_image.
    """
    from apps.campaigns.tasks_board import CampaignTask

    if task.state in (CampaignTask.State.DONE, CampaignTask.State.DROPPED):
        return
    detail = clock.retime_detail(task.detail, when)
    if task.due_at != when or detail != task.detail:
        task.due_at, task.detail = when, detail
        task.save(update_fields=["due_at", "detail", "updated_at"])


def _retime_now(item: PlanItem) -> bool:
    """موعدِ کارِ کمپینِ وصل‌شده فقط وقتی تازه می‌شود که تازه وصل شده یا تاریخِ برنامه عوض شده؛ موعدی که مالک دستی گذاشته هر اجرا پاک نمی‌شود."""
    flag = bool((item.meta or {}).get("retime"))
    if flag:
        item.meta = {k: v for k, v in (item.meta or {}).items() if k != "retime"}
    return flag


def _task_ref(ctx: Ctx, task) -> dict:
    """مرجعِ (ref) یک کارِ بوردِ کمپین را می‌سازد.

    ورودی: ctx, task؛ خروجی: dict.
    فراخوانی‌شده از: همین فایل: p_profile, p_content, p_testimonial, p_image.
    """
    return refs.make("campaign_task", task.pk, task.title, ctx.url("campaigns"))


def _prior_cycle_task_ids(ctx: Ctx) -> set[str]:
    """شناسهٔ کارهای کمپینی که یکی از دورهای بایگانی‌شدهٔ همین برنامه (``<key>-<n>``) پذیرفته است؛ دورِ تازه همان را دوباره نمی‌پذیرد (فقط مرجع می‌ماند).

    ورودی: ctx؛ خروجی: set[str]. مدل‌ها ⇐ خواندن: PlanItem."""
    out: set[str] = set()
    for it in PlanItem.objects.filter(plan__store=ctx.store, plan__key__startswith=f"{ctx.plan.key}-").only("refs"):
        for r in it.refs or []:
            if r.get("type") == "campaign_task":
                out.add(str(r.get("id")))
    return out


def _candidate_tasks(ctx: Ctx, item: PlanItem, prefixes: tuple[str, ...], *, skip_words: tuple[str, ...] = ()) -> list:
    """کارهای بوردِ کمپین را که با پیشوندهای prefixes برای این آیتم مناسب‌اند برمی‌گرداند.

    ورودی: ctx, item, prefixes, skip_words=()؛ خروجی: list.
    مدل‌ها ⇐ خواندن: CampaignTask.
    فراخوانی‌شده از: همین فایل: p_content, p_testimonial, p_image.
    """
    from apps.campaigns.tasks_board import CampaignTask

    linked = refs.linked_ids(ctx.plan, "campaign_task", exclude_item=item) | _prior_cycle_task_ids(ctx)
    qs = (CampaignTask.objects.filter(store=ctx.store, kind=CampaignTask.Kind.CONTENT).exclude(state__in=(CampaignTask.State.DONE, CampaignTask.State.DROPPED))
          .select_related("campaign").order_by("campaign_id", "order", "id"))
    out = []
    for t in qs:
        if str(t.pk) in linked or "پروفایل" in t.campaign.name or "تصمیم" in t.campaign.name or (t.because or "") == lines_mod.BECAUSE:
            continue                                     # کپشنِ «خط‌های محصول» مالِ برنامهٔ خودش است؛ برنامهٔ دو هفته آن را قرض نمی‌گیرد
        if not any(t.title.startswith(p) for p in prefixes) or any(w in t.title for w in skip_words):
            continue
        out.append(t)
    return out


# ----------------------------------------------------------------------------- محتوا: پروفایل، پست، کاروسل، استوری، ریلز

def _profile_review(ctx: Ctx, item: PlanItem, old_tasks: list, when) -> None:
    """کارِ «پروفایل» در دورِ دوم به بعد، وقتی کارهای راه‌اندازی را دورِ قبل پذیرفته است: یک کارِ تازهٔ «بازبینیِ پروفایل» می‌سازد، نه کپیِ همان کارها.

    ورودی: ctx, item, old_tasks (کارهای راه‌اندازیِ دورِ قبل)، when (موعد). مدل‌ها ⇒ نوشتن: CampaignTask (یک کارِ تازه، یک بار).
    کارهای قدیمیِ هنوز بازِ دورِ قبل در پیش‌نویس فقط نام برده می‌شوند (مرجع)؛ به کارِ این دور وصل یا تاریخ‌زده نمی‌شوند.
    فراخوانی می‌کند: drafts.profile_review_draft, _plan_campaign, _task_ref, _set_draft."""
    from apps.campaigns.tasks_board import CampaignTask as CT

    still_open = [t.title for t in old_tasks if t.state not in (CT.State.DONE, CT.State.DROPPED)]
    text = item.draft or drafts.profile_review_draft(ctx.f, still_open)
    camp = _plan_campaign(ctx, "بازبینیِ پروفایل")
    task = CT.objects.create(campaign=camp, store=ctx.store, kind=CT.Kind.CONTENT, title="بازبینیِ پروفایل — پیش از پستِ این دور", detail=text, due_at=when,
                             because="برنامهٔ بازاریابی: پروفایل با دورِ تازه هم‌خوان باشد", order=0)
    refs.add(item, _task_ref(ctx, task))
    item.title = "بازبینیِ پروفایل پیش از دورِ تازه"
    _set_draft(ctx, item, text)
    item.message = "راه‌اندازیِ پروفایل دورِ قبل پذیرفته شده؛ این دور فقط بازبینی است."


@producer("profile")
def p_profile(ctx: Ctx, item: PlanItem):
    """تولیدکنندهٔ «پروفایل/کمپین»: کمپین و پیش‌نویسِ متن را برای کارِ طرح می‌سازد یا همگام می‌کند.

    ورودی: ctx, item.
    مدل‌ها ⇐ خواندن: CampaignTask؛ نوشتن: CT.
    اثر جانبی: نوشتن در دیتابیس.
    فراخوانی می‌کند: producer, _alive, _plan_campaign, _set_draft, _task_ref, _retime_now….
    """
    from apps.campaigns.tasks_board import CampaignTask

    prior = _prior_cycle_task_ids(ctx)                                # کارِ راه‌اندازیِ پروفایلی که دورِ قبل پذیرفته شد، دوباره پذیرفته و تاریخش عوض نمی‌شود (فقط مرجع می‌ماند)
    every = list(CampaignTask.objects.filter(store=ctx.store, campaign__name__icontains="پروفایل").select_related("campaign").order_by("campaign_id", "order", "id")[:12])
    existing = [t for t in every if str(t.pk) not in prior]
    when = item.scheduled_for or clock.when_for("post", clock.today_tehran())
    if not existing and every and not _alive(item, "campaign_task"):
        _profile_review(ctx, item, [t for t in every if str(t.pk) in prior], when)
        return
    if existing:
        fresh = not refs.of_type(item, "campaign_task") or _retime_now(item)
        for t in existing:
            refs.add(item, _task_ref(ctx, t))
            if fresh:
                _retime_task(t, clock.at(when.astimezone(clock.TEHRAN).date(), 10, 0))
        item.draft = existing[0].detail
        item.ai_wait = False
        if all("بازبینی" in t.campaign.name for t in existing):       # دورِ دوم به بعد: کارِ «بازبینیِ پروفایل» است نه راه‌اندازیِ از نو
            item.title = "بازبینیِ پروفایل پیش از دورِ تازه"
            item.message = "راه‌اندازیِ پروفایل دورِ قبل پذیرفته شده؛ این دور فقط بازبینی است."
        else:
            item.title = f"پروفایل: بایو، هایلایت و پستِ سنجاق‌شده ({fa_digits(str(len(existing)))} کارِ آماده)"
            item.message = "پیش‌نویس‌های پروفایل از قبل ساخته شده بود؛ همان‌ها به برنامه وصل و زمان‌شان تازه شد."
        return
    if _alive(item, "campaign_task"):
        return
    from apps.campaigns.tasks_board import CampaignTask as CT

    camp = _plan_campaign(ctx, "راه‌اندازی پروفایل")
    text = item.draft or drafts.profile_draft(ctx.f)
    task = CT.objects.create(campaign=camp, store=ctx.store, kind=CT.Kind.CONTENT, title="بایو و هایلایت‌ها — پیش‌نویس", detail=text, due_at=item.scheduled_for,
                             because="برنامهٔ بازاریابی: پروفایل پیش از اولین پست آماده باشد", order=0)
    refs.add(item, _task_ref(ctx, task))
    _set_draft(ctx, item, text)


_PREFIX = {"carousel": ("کاروسل",), "reel": ("ریلز",), "story": ("استوری",), "post": ("پست",)}
_RESERVED = ("نظرِ واقعی", "ویدیوی واقعی")


@producer("post", "carousel", "story", "reel")
def p_content(ctx: Ctx, item: PlanItem):
    """تولیدکنندهٔ «محتوا»: پیش‌نویسِ آمادهٔ کپشن/کمپین را برای یک کارِ طرح فراهم می‌کند.

    ورودی: ctx, item.
    مدل‌ها ⇐ نوشتن: CT.
    اثر جانبی: نوشتن در دیتابیس.
    فراخوانی می‌کند: producer, _drop_dead, _alive, _candidate_tasks, _plan_campaign, _set_draft….
    """
    from apps.campaigns.tasks_board import CampaignTask as CT

    _drop_dead(item, "campaign_task")
    live = _alive(item, "campaign_task")
    when = item.scheduled_for
    if live:
        t = CT.objects.filter(pk=live[0]["id"]).first()
        if t is not None:
            if _retime_now(item):
                _retime_task(t, when)
            item.draft = item.draft or t.detail
        return
    cands = _candidate_tasks(ctx, item, _PREFIX[item.kind], skip_words=_RESERVED)
    if cands:
        t = cands[0]
        refs.add(item, _task_ref(ctx, t))
        _retime_task(t, when)
        item.title, item.draft, item.ai_wait = t.title[:240], t.detail, False
        item.meta = {**(item.meta or {}), "adopted": True, "checks": []}
        item.message = "پیش‌نویسِ آماده از کمپین‌های قبلیِ این فروشگاه به برنامه وصل شد."
        return
    pillar = (item.meta or {}).get("pillar") or "intro"
    camp = _plan_campaign(ctx, f"هفتهٔ {clock.fa_digits(str((item.meta or {}).get('week') or 1))}")
    text = item.draft or drafts.content_draft(item.kind, pillar, ctx.f, variant=_variant(ctx, item))
    task = CT.objects.create(campaign=camp, store=ctx.store, kind=CT.Kind.CONTENT, title=item.title[:200],
                             detail=f"{text}\n\nموعدِ پیشنهادیِ انتشار: {clock.fa_when(when)} — فقط پیشنهاد؛ چیزی خودکار منتشر نمی‌شود.",
                             due_at=when, because="برنامهٔ بازاریابی", order=item.day * 10 + item.order)
    refs.add(item, _task_ref(ctx, task))
    _set_draft(ctx, item, text)


@producer("testimonial")
def p_testimonial(ctx: Ctx, item: PlanItem):
    """تولیدکنندهٔ کارِ «نظرِ مشتری» (testimonial) را اجرا می‌کند.

    ورودی: ctx, item.
    فراخوانی می‌کند: producer, _alive, _candidate_tasks, _retime_task, _task_ref.
    """
    from apps.campaigns.tasks_board import CampaignTask as CT

    live = _alive(item, "campaign_task")
    if not live:
        for t in _candidate_tasks(ctx, item, ("ریلز", "پست", "استوری", "کاروسل")):
            if any(w in t.title for w in _RESERVED):
                refs.add(item, _task_ref(ctx, t))
                _retime_task(t, item.scheduled_for)
                item.title = t.title[:240]
                break
    item.draft = item.draft or drafts.testimonial_request(ctx.f)
    item.meta = {**(item.meta or {}), "needs_you": "نظرِ واقعیِ یک مشتری لازم است؛ هیچ نظری ساخته نمی‌شود. متنِ درخواستِ اجازه آماده است."}
    item.message = item.meta["needs_you"]


# ----------------------------------------------------------------------------- راه‌اندازی: ایده، ترند، مأموریت، صندوق

#: پیامِ مالک وقتی بانکِ ایده پر است و هیچ ایدهٔ تازه‌ای نمانده (نه «ناموفق»: خرابی نیست، کارِ مالک است)
IDEAS_FULL_FA = ("بانکِ ایدهٔ این فروشگاه پر شده و ایدهٔ تازه‌ای نمانده (دورِ قبل ایده‌ها را مصرف کرد). برای ادامه در «بانکِ ایده» چند واقعیتِ تازهٔ برند یا "
                 "موضوعِ تازه اضافه کنید یا ایده‌های قدیمیِ بی‌استفاده را حذف کنید؛ بعد از آن این کار خودش دوباره امتحان می‌شود.")


#: کارِ «بانکِ ایده» دست‌کم این‌قدر ایده نشان می‌دهد (ایدهٔ تازه + ایدهٔ استفاده‌نشدهٔ بانک)؛ کمتر ⇒ از بانک پر می‌شود (۱۲/۱۳)
MIN_IDEAS = 4


def _idea_text(row) -> str:
    """متنِ قابلِ‌بررسیِ یک ایدهٔ بانک (عنوان، خلاصه، قلاب، فیلم‌برداری، فراخوان) برای پیدا کردنِ جای‌گیرِ پرنشده. ورودی: StoreIdea؛ خروجی: str."""
    d = (row.data or {})
    d = d.get("filled") or d
    return " ".join(str(d.get(k) or "") for k in ("title", "logline", "hook", "shoot", "cta"))


#: خبرِ کهنه‌تر از این، ایدهٔ «این هفته» نیست
_NEWS_DAYS = 3


def _stale_idea(row, now=None) -> bool:
    """آیا وقتِ این ایده گذشته است؟ (مناسبتی که گذشته یا خبری که بیش از ``_NEWS_DAYS`` روز از آن رفته). ورودی: StoreIdea؛ خروجی: bool."""
    from django.utils import timezone
    from django.utils.dateparse import parse_datetime

    from apps.ideabank import bank

    data = row.data or {}
    if bank.past_occasion(data):
        return True
    try:
        at = parse_datetime(str((data.get("news") or {}).get("published") or ""))
    except (AttributeError, TypeError, ValueError):
        at = None
    if at is None:
        return False
    at = at if timezone.is_aware(at) else timezone.make_aware(at)
    return ((now or timezone.now()) - at).days >= _NEWS_DAYS


def _idea_title(row, values: dict) -> str:
    """عنوانِ ایده با جای‌خالیِ پرشده («استفادهٔ بهینه از {محصول}» ⇐ نامِ محصول). ورودی: StoreIdea، ``fill.context``؛ خروجی: str."""
    from apps.ideabank import fill

    return fill.fill_text((row.data or {}).get("title") or row.key, values)


def _drop_old_ideas(ctx: Ctx, item) -> int:
    """ایده‌ای که وقتش گذشته یا مالک پنهانش کرده از کار جدا می‌شود؛ با «دوباره بساز» همهٔ ایده‌های بی‌ستاره و استفاده‌نشده هم. ⇒ شمار.

    چرا (۱۲/۲۶): فهرستِ برنامهٔ زندهٔ چغر پنج روز بعد از یلدا هنوز با «مناسبتِ پیش‌رو: شب یلدا» شروع می‌شد و «دوباره بساز» هیچ کاری نمی‌کرد، چون هشت ایدهٔ
    قدیمی «زنده» بودند. خودِ ایده‌ها در بانک می‌مانند؛ فقط پیوندِ کار برداشته می‌شود."""
    from apps.ideabank.models import IdeaMark, IdeaUse, StoreIdea

    ids = [int(x["id"]) for x in refs.of_type(item, "idea") if str(x.get("id", "")).isdigit()]
    marks = {m.key: m for m in IdeaMark.objects.filter(store=ctx.store)}
    used = set(IdeaUse.objects.filter(store=ctx.store).values_list("key", flat=True))
    gone = 0
    for row in StoreIdea.objects.filter(store=ctx.store, pk__in=ids):
        mark = marks.get(row.key)
        kept = getattr(mark, "favorite", False) or row.key in used
        if getattr(mark, "hidden", False) or (not kept and (ctx.again or _stale_idea(row))):
            refs.remove(item, "idea", row.pk)
            gone += 1
    return gone


def bank_topup(ctx: Ctx, need: int, exclude: set[str]) -> list:
    """ایده‌های استفاده‌نشدهٔ بانکِ ایدهٔ همین فروشگاه برای پر کردنِ کارِ «ایده‌ها» («راهِ معمولِ NM»: همان ایده‌های بانک، نه ایدهٔ ساختگی).

    ورودی: ctx، need (چند ایده لازم است)، exclude (شناسه‌های ایدهٔ وصل‌شده به کارهای همین فروشگاه در هر دور). خروجی: list[StoreIdea] (تا need).
    ترتیب: ستاره‌دار، بعد ایده‌ای که حرفِ واقعی دارد (نکته‌های زیرِ خلاصه)، بعد تازه‌تر. کنار: ایدهٔ پنهان‌شده (IdeaMark.hidden)، ایده‌ای که از آن کاری شروع
    شده (IdeaUse)، مناسبت یا خبری که وقتش گذشته، ایدهٔ دارای جای‌گیرِ فقط-مالک. مدل‌ها ⇐ خواندن: StoreIdea، IdeaMark، IdeaUse. بدونِ نوشتن."""
    from apps.ideabank.models import IdeaMark, IdeaUse, StoreIdea

    if need <= 0:
        return []
    marks = {m.key: m for m in IdeaMark.objects.filter(store=ctx.store)}
    used = set(IdeaUse.objects.filter(store=ctx.store).values_list("key", flat=True))
    rows = [r for r in StoreIdea.objects.filter(store=ctx.store).order_by("-id")
            if str(r.pk) not in exclude and r.key not in used and not getattr(marks.get(r.key), "hidden", False) and not slots_mod.has_open(_idea_text(r))
            and not _stale_idea(r)]
    # پایدار: ستاره‌دار جلو، بعد ایدهٔ نکته‌دار («• …»)، بقیه همان «تازه‌تر اول»
    rows.sort(key=lambda r: (not getattr(marks.get(r.key), "favorite", False), "\n•" not in str((r.data or {}).get("logline") or "")))
    return rows[:need]


def _store_idea_ids(ctx: Ctx) -> set[str]:
    """شناسهٔ همهٔ ایده‌هایی که به کارهای برنامه‌های همین فروشگاه (همهٔ دورها) وصل‌اند. خروجی: set[str]. مدل‌ها ⇐ خواندن: MarketingPlan."""
    from .models import MarketingPlan

    out: set[str] = set()
    for plan in MarketingPlan.objects.filter(store=ctx.store):
        out |= refs.linked_ids(plan, "idea")
    return out


@producer("ideas")
def p_ideas(ctx: Ctx, item: PlanItem):
    """تولیدکنندهٔ «ایده‌ها»: ایده‌های بانکِ ایده را برای فروشگاه می‌سازد.

    ورودی: ctx, item.
    مدل‌ها ⇒ نوشتن: StoreIdea (از راهِ generator).
    بانکِ پر (``IdeaPoolExhausted``) خطا نیست: اول یک بار بی‌موضوع (با نامِ محصول‌های فروشگاه) و با چرخشِ دیگر امتحان می‌شود؛ (۱۲/۱۳) بعد کار با ایده‌های
    استفاده‌نشدهٔ خودِ بانک (``bank_topup``) تا دست‌کم ``MIN_IDEAS`` (یا ``count``) پر می‌شود — کارِ آماده با یک ایدهٔ تنها نمی‌ماند؛ ایده‌ای که در دورِ دیگری
    وصل شده دوباره نمی‌آید. هیچ ایده‌ای نماند ⇒ ``NeedsYou`` با پیامِ فارسیِ ``IDEAS_FULL_FA`` و امضای بانک در ``meta['pool_sig']`` (``runner._needs_rerun``
    با عوض‌شدنِ آن دوباره امتحان می‌کند).
    خطا: NeedsYou. فراخوانی می‌کند: producer, _alive, ideas_signature, bank_topup.
    """
    from apps.ideabank import fill, generator
    from apps.ideabank.models import StoreIdea

    count = 8 if item.key.endswith(".bank") else 6
    dropped = _drop_old_ideas(ctx, item)
    values = fill.context(ctx.store)
    alive = _alive(item, "idea")
    if len(alive) >= min(count, MIN_IDEAS) and not dropped:
        return
    ok_ai, _why = plan_ai.available(ctx.store)
    # موضوع = محصولِ اصلی؛ واقعیت‌ها = جملهٔ معرفیِ خودِ فروشگاه (ایده‌ها فقط از همین‌ها می‌آیند، نه از نامِ بسته‌ها و قیمت‌ها)
    facts = [x for x in (ctx.f.get("one_liner"), ctx.f.get("tagline")) if x]
    variation = (0 if item.key.endswith(".bank") else 1) + drafts.CYCLE_SHIFT * (ctx.cycle - 1)
    subjects = ctx.f.get("subjects") or []
    full = {"n": 0}

    def gen(topic: str, count_: int, var: int):
        """یک دورِ ساختِ ایده؛ بانکِ پر ⇒ None (شمارش می‌شود)، هر خطای دیگر بالا می‌رود."""
        try:
            return generator.generate_and_save(ctx.store, count=count_, use_ai=bool(ok_ai), ctx=fill.context(ctx.store), topic=topic, facts=facts, variation=var)
        except generator.IdeaPoolExhausted:
            full["n"] += 1
            return None

    results: list[dict] = []
    if not alive or ctx.again:                                                # «دوباره بساز» با ایدهٔ ستاره‌دارِ مانده هم ایدهٔ تازه می‌خواهد
        if len(subjects) >= 3:
            # فروشگاهِ چندخطی: ایده‌ها بینِ خط‌های محصول تقسیم می‌شود (۱۲/۰۵: همه روی «رایزر پلیمری» می‌چرخید)؛ هر خط ۱ تا ۲ ایده، ترتیبِ خط‌ها با variation می‌چرخد
            k = (variation * 2) % len(subjects)
            pool = subjects[k:] + subjects[:k]
            picks = pool[:max(3, min(4, count // 2))]
            per = max(1, -(-count // len(picks)))
            results = [r for r in (gen(s["name"], per, variation + i) for i, s in enumerate(picks)) if r is not None]
        else:
            results = [r for r in (gen(ctx.f.get("flagship", ""), count, variation),) if r is not None]
        if not any(r["ideas"] for r in results) and full["n"]:
            # موضوعِ خودِ فروشگاه تمام شده؛ یک بار بی‌موضوع (ایده برای هر یک از محصول‌های خودِ فروشگاه) با چرخشِ دیگر
            extra = gen("", count, variation + 3)
            if extra is not None:
                results.append(extra)
    ideas = [i for r in results for i in r["ideas"]]
    # ایده‌ای که جای‌گیرِ فقط-مالک دارد («[پیشنهادِ واقعیِ شما]») در بانکِ ایده می‌ماند ولی در کارِ آمادهٔ برنامه نمی‌آید؛ این کار بدونِ دخالتِ مالک آماده است (۱۲/۰۷)
    usable = [i for i in ideas if not slots_mod.has_open(" ".join(str((i.get("filled") or i).get(k) or "") for k in ("title", "logline", "hook", "shoot", "cta")))]
    keys = [i.get("key") for i in usable if i.get("key")]
    fresh_rows = list(StoreIdea.objects.filter(store=ctx.store, key__in=keys))
    for row in fresh_rows:
        refs.add(item, refs.make("idea", row.pk, _idea_title(row, values), ctx.url("ideas")))
    have = len(refs.of_type(item, "idea"))
    topped = bank_topup(ctx, count - have, _store_idea_ids(ctx)) if have < count else []
    for row in topped:
        refs.add(item, refs.make("idea", row.pk, _idea_title(row, values), ctx.url("ideas")))
    rows = {r.pk: r for r in StoreIdea.objects.filter(pk__in=[int(x["id"]) for x in refs.of_type(item, "idea") if str(x.get("id", "")).isdigit()])}
    if not rows and full["n"]:
        item.ai_wait = False
        item.meta = {**(item.meta or {}), "pool_sig": ideas_signature(ctx.store)}
        raise NeedsYou(IDEAS_FULL_FA)
    meta = dict(item.meta or {})
    meta.pop("pool_sig", None)
    item.meta = meta
    res_msg = next((r["message"] for r in results if r.get("message")), "")
    item.draft = "\n".join(f"• {_idea_title(rows[int(x['id'])], values)}" for x in refs.of_type(item, "idea")
                           if str(x.get("id", "")).isdigit() and int(x["id"]) in rows)
    item.ai_wait = bool(results) and all(r["via"] == "formula" for r in results)
    item.message = res_msg[:280]
    if topped:
        item.message = (f"{fa_digits(str(len(fresh_rows)))} ایدهٔ تازه + {fa_digits(str(len(topped)))} ایدهٔ استفاده‌نشده از بانکِ ایده؛ "
                        "ستاره بزنید یا «از این ایده شروع کن» را بزنید.")[:280]
    elif not keys and not alive:
        item.message = "ایده‌های تازه‌ای نماند (همه از قبل در بانکِ ایده هست)؛ بانکِ ایده را ببینید."


@producer("trends")
def p_trends(ctx: Ctx, item: PlanItem):
    """تولیدکنندهٔ کارِ «ترندها»: seedها و اسکن را آماده می‌کند.

    ورودی: ctx, item.
    مدل‌ها ⇐ خواندن: IgSeed، IgScanRun.
    خطا: NeedsYou، NodeNotReady.
    فراخوانی می‌کند: producer.
    """
    from apps.igtrends import dispatch, seeds
    from apps.igtrends.models import IgScanRun, IgSeed

    seeds.apply_defaults(ctx.store)
    n_seeds = IgSeed.objects.filter(store=ctx.store).count()
    if not n_seeds:
        raise NeedsYou("هیچ صفحه یا هشتگی برای خواندنِ ترند ثبت نشده؛ در «بازار ⇐ ترندها» چند پیجِ هم‌حوزه اضافه کنید.")
    last = IgScanRun.objects.filter(store=ctx.store).order_by("-id").first()
    if last is not None and last.state in (IgScanRun.State.OK, IgScanRun.State.QUEUED, IgScanRun.State.RUNNING):
        refs.add(item, refs.make("scan", last.pk, "خواندنِ ترندهای اینستاگرام", ctx.url("trends")))
        item.message = f"{n_seeds} صفحه/هشتگ برای خواندن ثبت است."
        return
    try:
        run = dispatch.request_scan(ctx.store, auto=False)
    except dispatch.ScanRefused as exc:
        raise NodeNotReady(str(exc)) from exc
    refs.add(item, refs.make("scan", run.pk, "خواندنِ ترندهای اینستاگرام", ctx.url("trends")))
    item.message = "خواندنِ ترندها در صفِ سرورِ پردازش (آباگرام) گذاشته شد؛ با روشن‌شدنِ گره خودش اجرا می‌شود."


@producer("finder")
def p_finder(ctx: Ctx, item: PlanItem):
    """تولیدکنندهٔ کارِ «مشتری‌یاب»: ماموریتِ یابنده را می‌سازد.

    ورودی: ctx, item.
    مدل‌ها ⇐ خواندن: CrawlMission.
    خطا: NeedsYou.
    فراخوانی می‌کند: producer.
    """
    from apps.growth_engine.crawler.models import CrawlMission

    linked = refs.linked_ids(ctx.plan, "mission", exclude_item=item)
    if not refs.of_type(item, "mission"):
        missions = [m for m in CrawlMission.objects.filter(store=ctx.store, is_archived=False).order_by("id") if str(m.pk) not in linked]
        if not missions:
            missions = list(CrawlMission.objects.filter(store=ctx.store, is_archived=False).order_by("id")[:2])
        for m in missions[:2] if item.key.endswith(".m2") else missions[:1]:
            refs.add(item, refs.make("mission", m.pk, m.name, "/growth/finder"))
    if not refs.of_type(item, "mission"):
        item.draft = (f"پیشنهادِ مأموریت: پیدا کردنِ «{ctx.f['audience_short']}» در شهرِ هدفِ شما.\n"
                      "در «جذب مشتری ⇐ مشتری‌یاب» نوعِ کسب‌وکار، کلیدواژه و شهر را بدهید و «بساز و اجرا کن» را بزنید؛ خودکار چیزی فرستاده نمی‌شود.")
        raise NeedsYou("برای این فروشگاه هنوز مأموریتِ مشتری‌یاب ساخته نشده؛ نوعِ کسب‌وکار و شهر را شما می‌دانید.")
    names = [r["label"] for r in refs.of_type(item, "mission")]
    item.draft = "مأموریت‌ها:\n" + "\n".join(f"• {n}" for n in names) + "\n\nنتیجه در «مشتری‌یاب ⇐ نتایج»؛ هیچ پیامی خودکار نمی‌رود."
    item.message = "مأموریت از قبل ساخته و اجرا شده؛ به برنامه وصل شد."


@producer("leads_review")
def p_leads_review(ctx: Ctx, item: PlanItem):
    """تولیدکنندهٔ کارِ «بازبینیِ سرنخ‌ها» را اجرا می‌کند.

    ورودی: ctx, item.
    مدل‌ها ⇐ خواندن: CrawlMission.
    خطا: NeedsYou.
    فراخوانی می‌کند: producer.
    """
    from apps.growth_engine.crawler.models import CrawlMission

    ms = list(CrawlMission.objects.filter(store=ctx.store, is_archived=False).order_by("id")[:3])
    for m in ms:
        refs.add(item, refs.make("mission", m.pk, m.name, "/growth/finder/results"))
    if not ms:
        raise NeedsYou("اول در «مشتری‌یاب» یک مأموریت بسازید و اجرا کنید؛ بعد لیدها اینجا بازبینی می‌شود.")
    item.draft = ("بازبینیِ لیدها: در «نتایج مشتری‌یاب» لیدهای با امتیازِ تناسبِ بالا را ببینید، برچسب بزنید و برای مهم‌ترین‌ها «یادآوریِ پیگیری» بگذارید. "
                  "دلیلِ هر امتیاز کنارش نوشته شده است.")


@producer("dm")
def p_dm(ctx: Ctx, item: PlanItem):
    """تولیدکنندهٔ کارِ «پیامِ مستقیم» (DM) را اجرا می‌کند.

    ورودی: ctx, item.
    مدل‌ها ⇐ خواندن: CrawlMission، OutreachDraft.
    فراخوانی می‌کند: producer, _set_draft.
    """
    from apps.growth_engine.crawler.models import CrawlMission, OutreachDraft

    mids = list(CrawlMission.objects.filter(store=ctx.store).values_list("pk", flat=True))
    rows = []
    if mids:
        try:
            rows = list(OutreachDraft.objects.filter(mission_id__in=mids).order_by("-id")[:3])
        except Exception:  # noqa: BLE001 — اگر ساختارِ جدول فرق کرد، فقط متنِ آماده می‌ماند
            rows = []
    for r in rows:
        refs.add(item, refs.make("outreach_draft", r.pk, "پیش‌نویسِ پیامِ مشتری‌یاب", "/growth/finder/drafts"))
    _set_draft(ctx, item, drafts.dm_text(ctx.f))
    item.message = ("پیش‌نویس‌های مشتری‌یاب از قبل هست؛ متنِ نمونه هم آماده است." if rows else
                    "متنِ نمونه آماده است؛ بعد از پیدا شدنِ لیدها در «پیش‌نویسِ پیام‌ها» برای هر لید ساخته می‌شود.")


@producer("inbox")
def p_inbox(ctx: Ctx, item: PlanItem):
    """تولیدکنندهٔ «صندوقِ ورودی»: کانال و پاسخ‌های آماده/تنظیماتِ صندوق را برای فروشگاه راه می‌اندازد.

    ورودی: ctx, item.
    مدل‌ها ⇐ خواندن: ChannelConnection؛ نوشتن: InboxSettings، CannedReply.
    اثر جانبی: نوشتن در دیتابیس.
    فراخوانی می‌کند: producer.
    """
    from apps.inbox.models import CannedReply, ChannelConnection, InboxSettings

    st, _ = InboxSettings.objects.get_or_create(store=ctx.store)
    base = {
        "معرفی": ctx.f["tagline"] and f"{ctx.f['brand']}: {ctx.f['tagline']}" or f"{ctx.f['brand']}: {drafts._one_liner(ctx.f) or '[یک جمله دربارهٔ کارتان]'}",
        "شروع": f"برای شروع از این نشانی استفاده کنید: {drafts._site(ctx.f)}",
        "پشتیبانی": "پیامتان را دریافت کردیم؛ همکارانمان در اولین فرصت پاسخ می‌دهند.",
    }
    for short, text in base.items():
        row = CannedReply.objects.filter(store=ctx.store, shortcut=short).first()
        if row is None:
            row = CannedReply.objects.create(store=ctx.store, title=f"[برنامه] {short}", shortcut=short, text=text)
        refs.add(item, refs.make("canned", row.pk, row.title, ctx.url("inbox")))
    conns = ChannelConnection.objects.filter(store=ctx.store, enabled=True).count()
    n_canned = CannedReply.objects.filter(store=ctx.store).count()
    steps = [
        (conns > 0, f"کانال: {fa_digits(conns)} کانالِ فعال" if conns else "کانال: هیچ کانالی وصل نیست — در «کانال‌های صندوق» توکنِ ربات یا ویجتِ سایت را وصل کنید"),
        (bool(st.bot_enabled), "ربات: روشن است" if st.bot_enabled else "ربات: خاموش است — در «ربات و تنظیمات» روشنش کنید"),
        (bool(st.working_hours), "ساعتِ کاری: ثبت شده" if st.working_hours else "ساعتِ کاری: ثبت نشده — در «تیم و مهلتِ پاسخ» بنویسید"),
        (bool((st.greeting_message or "").strip()), "پیامِ خوش‌آمد: ثبت شده" if (st.greeting_message or "").strip() else "پیامِ خوش‌آمد: ثبت نشده"),
        (n_canned >= 3, f"پاسخ‌های آماده: {fa_digits(n_canned)} مورد"),
    ]
    item.draft = "\n".join(("✓ " if ok else "✗ ") + line for ok, line in steps)
    missing = [line for ok, line in steps if not ok]
    if conns == 0:
        item.meta = {**(item.meta or {}), "needs_you": "هیچ کانالی وصل نیست؛ وصل‌کردنِ ربات و کانال به توکنِ خودتان نیاز دارد."}
        item.message = item.meta["needs_you"]
    else:
        item.meta = {k: v for k, v in (item.meta or {}).items() if k != "needs_you"}
        item.message = ("همه‌چیز آماده است." if not missing else f"{fa_digits(len(missing))} مورد مانده: " + "؛ ".join(missing)[:200])


# ----------------------------------------------------------------------------- طراحی: کاتالوگ، ارائه، صفحهٔ فرود، ویدیو از ارائه

def _scrub_price_text(value, ids: set[int]):
    """قیمتِ «محاسبه‌شده / منتشرنشده» را از اسلایدها برمی‌دارد: بندهای «points» (جدولِ مقایسه) که نوشتهٔ «منتشر نشده» دارند، و خطِ «قیمتِ ثبت‌شده»
    در یادداشتِ گویندهٔ اسلایدِ همان محصول. ⇒ (مقدارِ تازه، آیا چیزی عوض شد)."""
    from .facts import UNCONFIRMED_PRICE

    if isinstance(value, list):
        out, changed = [], False
        for x in value:
            nx, ch = _scrub_price_text(x, ids)
            out.append(nx)
            changed = changed or ch
        return out, changed
    if isinstance(value, dict):
        out, changed = {}, False
        for k, x in value.items():
            if k == "points" and isinstance(x, list):
                nx = [pt for pt in x if not (isinstance(pt, str) and UNCONFIRMED_PRICE.search(pt))]
                ch = len(nx) != len(x)
            elif k == "notes" and isinstance(x, str) and ids and int(value.get("product") or 0) in ids:
                lines = x.splitlines()
                kept = [ln for ln in lines if not ln.strip().startswith("قیمتِ ثبت‌شده")]
                nx, ch = "\n".join(kept), len(kept) != len(lines)
            else:
                nx, ch = _scrub_price_text(x, ids)
            out[k] = nx
            changed = changed or ch
        return out, changed
    return value, False


def _hold_prices(ctx: Ctx, item: PlanItem, doc) -> list[str]:
    """قیمتِ «محاسبه‌شده / منتشرنشده»ی محصول‌ها را از ارائه و کاتالوگ برمی‌دارد و در کارت هشدار می‌دهد.

    مالک هنوز این قیمت‌ها را تأیید نکرده (در سندِ واقعیت‌های چغر: قیمتِ تومانیِ هر برنامه جداگانه منتشر نشده و واحدش تأیید نشده)؛ پس نباید در اسلایدِ
    ارائه، PDFِ کاتالوگ یا ویدیویی که از اسلایدها ساخته می‌شود چاپ شود. فقط **نسخهٔ داخلِ سندِ طراحی** عوض می‌شود (قیمت و ویژگی‌های «معادلِ تومانی» خالی
    می‌شود)؛ خودِ محصول در فروشگاه دست نمی‌خورد. هر اجرا همین را تکرار می‌کند، پس اگر سند دوباره از محصولات همگام شد باز کنار می‌رود؛ وقتی مالک
    نوشتهٔ «منتشر نشده» را از محصول بردارد، دیگر کنار گذاشته نمی‌شود. ⇒ نامِ محصول‌های کنارگذاشته‌شده."""
    meta = dict(item.meta or {})
    names = apply_price_hold(ctx, doc)
    if doc is None or doc.kind not in ("deck", "catalog"):
        return []
    if not names:                                  # مالک قیمت را تأیید کرده؛ هشدارِ قبلی برداشته می‌شود
        if meta.pop("price_hold", None) is not None:
            meta["checks"] = [c for c in (meta.get("checks") or []) if "تأیید نشده" not in c]
            item.meta = meta
        return []
    note = ("قیمتِ «" + "»، «".join(n[:40] for n in names[:3]) + "» هنوز تأیید نشده (فقط از روی قیمتِ بستهٔ توکن محاسبه شده و جداگانه منتشر نشده)؛ "
            "تا تأییدِ شما در این سند و خروجی‌هایش (اسلاید، کاتالوگ، ویدیو) نشان داده نمی‌شود. بعد از تأییدِ قیمت، نوشتهٔ «منتشر نشده» را از محصول بردارید.")
    meta["checks"] = [note] + [c for c in (meta.get("checks") or []) if "تأیید نشده" not in c]
    meta["price_hold"] = names
    item.meta = meta
    return names


def apply_inquiry(ctx: Ctx, doc) -> list[int]:
    """محصول‌های «استعلام قیمت» (قیمتِ صفر + یادداشتِ «استعلام»؛ ``apps.products.pricing``) را در سندِ کاتالوگ/ارائه اصلاح می‌کند تا «رایگان» چاپ نشود.

    قیمتِ منتشرنشده «رایگان» نیست. این تابع روی **نسخهٔ داخلِ سندِ طراحی** کار می‌کند (محصول در فروشگاه دست نمی‌خورد):
    ``price=None`` + ``price_note="استعلام قیمت"`` برای هر محصولِ استعلامی (قرص/دکمهٔ قیمت «استعلام قیمت» می‌نویسد)؛ صفحهٔ «فهرستِ قیمت»ی که هیچ محصولِ
    قیمت‌داری ندارد حذف می‌شود؛ خطِ «قیمتِ ثبت‌شده: …» از یادداشتِ گوینده‌ی اسلایدِ محصولِ استعلامی برداشته می‌شود. بی‌تغییر ⇒ دست نمی‌زند
    (اجرای دوباره بی‌اثر است)؛ تغییر ⇒ ``rev`` بالا می‌رود (ویدیوی منتظرِ اسلایدهای قدیمی با اسلایدهای تازه دوباره ساخته می‌شود).
    ⇒ شناسهٔ محصول‌های اصلاح‌شده؛ فروشگاهِ بی‌محصولِ استعلامی یا سندِ غیرِ کاتالوگ/ارائه ⇒ []."""
    from apps.products.pricing import INQUIRY_LABEL

    ids = {int(i) for i in (ctx.f.get("inquiry_ids") or [])}
    if doc is None or doc.kind not in ("deck", "catalog") or not ids:
        return []
    data = copy.deepcopy(doc.data or {})
    fixed: list[int] = []
    for p in data.get("products") or []:
        if int(p.get("id") or 0) in ids and (p.get("price") is not None or p.get("price_note") != INQUIRY_LABEL):
            p["price"], p["price_note"] = None, INQUIRY_LABEL
            fixed.append(int(p["id"]))
    priced = {int(p["id"]) for p in data.get("products") or [] if p.get("price") is not None}
    changed = bool(fixed)
    pages = data.get("pages")
    if isinstance(pages, list):
        keep = [sp for sp in pages if not (isinstance(sp, dict) and sp.get("type") == "price_list" and not (priced & {int(x) for x in (sp.get("products") or []) if str(x).isdigit()}))]
        if len(keep) != len(pages) and keep:
            data["pages"], changed = keep, True
    slides, ch = _scrub_price_text(data.get("slides") or [], ids)
    if ch:
        data["slides"], changed = slides, True
    if changed:
        doc.data = data
        doc.rev += 1
        doc.save(update_fields=["data", "rev", "updated_at"])
    return fixed


def apply_price_hold(ctx: Ctx, doc) -> list[str]:
    """نیمهٔ دادهٔ ``_hold_prices``: قیمتِ تأییدنشده را از خودِ سند برمی‌دارد (اگر لازم بود ``rev`` بالا می‌رود). ⇒ نامِ محصول‌های کنارگذاشته‌شده.

    پیش از آن «استعلام قیمت»ها هم اصلاح می‌شوند (``apply_inquiry``): قیمتِ صفرِ منتشرنشده هرگز «رایگان» چاپ نمی‌شود."""
    from .facts import UNCONFIRMED_PRICE

    apply_inquiry(ctx, doc)
    held = ctx.f.get("price_review") or []
    if doc is None or doc.kind not in ("deck", "catalog") or not held:
        return []
    ids = {int(h["id"]) for h in held}
    data = copy.deepcopy(doc.data or {})
    changed = False
    for p in data.get("products") or []:
        if int(p.get("id") or 0) not in ids:
            continue
        if p.get("price") is not None or p.get("compare_at") is not None:
            p["price"], p["compare_at"], changed = None, None, True
        attrs = [a for a in (p.get("attrs") or []) if not UNCONFIRMED_PRICE.search(" ".join(str(x) for x in a))]
        if len(attrs) != len(p.get("attrs") or []):
            p["attrs"], changed = attrs, True
    slides, ch = _scrub_price_text(data.get("slides") or [], ids)
    if ch:
        data["slides"], changed = slides, True
    names = [h["name"] for h in held]
    if changed:
        doc.data = data
        doc.rev += 1
        doc.meta = {**(doc.meta or {}), "price_hold": names}
        doc.save(update_fields=["data", "rev", "meta", "updated_at"])
    elif (doc.meta or {}).get("price_hold") != names:
        doc.meta = {**(doc.meta or {}), "price_hold": names}
        doc.save(update_fields=["meta", "updated_at"])
    return names


def _design(ctx: Ctx, item: PlanItem, kind: str, title: str, options: dict, *, adopt: bool = True):
    """یک سندِ طراحی (نوعِ مشخص) را برای کارِ طرح می‌سازد؛ منتظرِ کاربر ⇒ NeedsYou.

    ورودی: ctx, item, kind, title, options؛ ``adopt`` (پیش‌فرض True): سندِ هم‌نوعِ آزادِ قبلی را بپذیر؛ False ⇒ همیشه سندِ تازه (کاتالوگِ هر خطِ محصول سندِ خودش را دارد)؛ خروجی: doc.
    مدل‌ها ⇐ خواندن: DesignDoc.
    خطا: NeedsYou.
    فراخوانی می‌کند: _alive, _hold_prices.
    """
    from apps.design_studio import services as S
    from apps.design_studio.models import DesignDoc

    live = _alive(item, "design_doc")
    if live:
        doc = DesignDoc.objects.filter(pk=live[0]["id"]).first()
        _hold_prices(ctx, item, doc)
        return doc
    taken = refs.linked_ids(ctx.plan, "design_doc", exclude_item=item)
    docs = [d for d in DesignDoc.objects.filter(store=ctx.store, kind=kind).order_by("id") if str(d.pk) not in taken] if adopt else []
    doc = docs[0] if docs else None
    adopted = doc is not None
    if doc is None:
        try:
            doc = S.create_doc(ctx.store, ctx.owner, kind, title=title, options=options)
        except S.DesignError as exc:
            raise NeedsYou(str(exc)) from exc
    refs.add(item, refs.make("design_doc", doc.pk, doc.title, ctx.url({"catalog": "design_catalog", "deck": "design_deck", "ui": "design_ui"}[kind])))
    _hold_prices(ctx, item, doc)
    item.message = "پیش‌نویسِ آماده از استودیوی طراحی به برنامه وصل شد." if adopted else "پیش‌نویس در استودیوی طراحی ساخته شد."
    return doc


@producer("catalog")
def p_catalog(ctx: Ctx, item: PlanItem):
    """تولیدکنندهٔ کارِ «کاتالوگ»: سندِ طراحیِ کاتالوگ می‌سازد.

    ورودی: ctx, item.
    فراخوانی می‌کند: producer, _design.
    """
    _design(ctx, item, "catalog", f"کاتالوگِ {ctx.f['brand']} (پیش‌نویس)", {})
    item.draft = item.draft or "خروجی‌ها: PDF چاپی، PDF نمایشی، PNG/JPG و PPTX از «استودیوی طراحی ⇐ کاتالوگ محصولات»."


@producer("deck")
def p_deck(ctx: Ctx, item: PlanItem):
    """تولیدکنندهٔ کارِ «ارائهٔ کوتاه»: سندِ طراحیِ دک می‌سازد.

    ورودی: ctx, item.
    فراخوانی می‌کند: producer, _design.
    """
    _design(ctx, item, "deck", f"ارائهٔ کوتاهِ {ctx.f['brand']} (پیش‌نویس)",
            {"brief": f"معرفیِ {ctx.f['brand']} به {ctx.f['audience_short']}: چه کاری می‌کند و چطور شروع کنیم.", "use_ai": False})
    item.draft = item.draft or "خروجی‌ها: PPTX، PDF، PNG و ویدیو (همین برنامه، روزِ ۶) از «استودیوی طراحی ⇐ ارائه»."


@producer("landing")
def p_landing(ctx: Ctx, item: PlanItem):
    """تولیدِ طرحِ UI و پیش‌نویسِ صفحهٔ فرود (چیزی منتشر نمی‌شود).

    ورودی: ctx, item.
    فراخوانی می‌کند: producer, _design.
    """
    from apps.design_studio import bridges

    doc = _design(ctx, item, "ui", f"طرحِ صفحهٔ فرودِ {ctx.f['brand']} (UI/UX)", {"template": "landing"})
    if doc is None:
        return
    site = (doc.meta or {}).get("site") or {}
    if not site.get("project_id"):
        try:
            made = bridges.create_site(doc, ctx.owner, {"name": f"{ctx.f['brand']} — پیش‌نویسِ صفحهٔ فرود"})
            site = made if isinstance(made, dict) else {}
            doc.refresh_from_db()
            site = (doc.meta or {}).get("site") or site
        except Exception as exc:  # noqa: BLE001 — بدونِ سایت‌ساز هم طرحِ UI پیش‌نویس است
            item.message = f"طرحِ UI آماده است؛ پیش‌نویسِ سایت ساخته نشد: {str(exc)[:120]}"
    pid = site.get("project_id") or site.get("id")
    if pid:
        refs.add(item, refs.make("site_project", pid, "پیش‌نویسِ صفحهٔ فرود (سایت‌ساز)", "/tools/studio"))
        item.message = "طرحِ UI و پیش‌نویسِ سایت آماده است؛ هیچ‌چیز منتشر نشده."
    item.draft = item.draft or "طرحِ دسکتاپ، تبلت و گوشی با قطعه‌های سایت‌ساز؛ از «ساختِ سایت از این طرح» پیش‌نویسِ سایت ساخته می‌شود (منتشر نمی‌شود)."


@producer("video_edit")
def p_video_edit(ctx: Ctx, item: PlanItem):
    """تولیدکنندهٔ «ویرایشِ ویدئو»: سند/خروجیِ ویدئو را می‌سازد یا وضعیتش را پی می‌گیرد؛ نودِ خاموش ⇒
    NodeNotReady.

    ورودی: ctx, item.
    مدل‌ها ⇐ خواندن: DesignDoc، DesignExport.
    خطا: NeedsYou، NodeNotReady.
    فراخوانی می‌کند: producer, _drop_dead, _alive, apply_price_hold, _cancel_queued_export.
    """
    from apps.design_studio import bridges, services as S
    from apps.design_studio.models import DesignDoc, DesignExport

    _drop_dead(item, "design_export")
    deck_item = ctx.sibling((item.meta or {}).get("for"))
    deck_ref = refs.of_type(deck_item, "design_doc") if deck_item else []
    doc = DesignDoc.objects.filter(pk=deck_ref[0]["id"]).first() if deck_ref else DesignDoc.objects.filter(store=ctx.store, kind="deck").order_by("id").first()
    held = apply_price_hold(ctx, doc) if doc is not None else []                 # قیمتِ تأییدنشده پیش از ساختنِ اسلایدهای ویدیو برداشته شود
    meta = dict(item.meta or {})
    if held:
        meta["checks"] = ["اسلایدهای این ویدیو بدونِ قیمتِ تأییدنشده ساخته شد (قیمتِ «" + "»، «".join(n[:40] for n in held[:3]) + "» هنوز تأیید نشده)."]
    else:
        meta.pop("checks", None)
    item.meta = meta
    live = _alive(item, "design_export")
    if live and doc is not None:
        e = DesignExport.objects.filter(pk=live[0]["id"]).first()
        old_id = e.pk if e is not None else None
        if e is not None and e.doc_rev != doc.rev and _cancel_queued_export(e):
            refs.remove(item, "design_export", old_id)           # ویدیوی منتظر با اسلایدهای قدیمی (مثلاً با قیمتِ تأییدنشده) ⇒ دوباره با اسلایدهای فعلی
            live = []
    if live:
        return
    if doc is None:
        raise NeedsYou("اول «ارائه» ساخته شود (روزِ ۶)؛ ویدیو از اسلایدهای آن ساخته می‌شود.")
    old = DesignExport.objects.filter(doc=doc, kind="mp4").exclude(state=DesignExport.State.FAILED).order_by("-id").first()
    try:
        exp = old or bridges.deck_to_video(doc, ctx.owner, {"seconds": 5})
    except S.DesignError as exc:
        raise NodeNotReady(str(exc)) from exc
    refs.add(item, refs.make("design_export", exp.pk, "ویدیو از ارائه", ctx.url("design_deck")))
    item.draft = item.draft or "اسلایدها با گذارِ ملایم به MP4 تبدیل می‌شود؛ ساختنش روی سرورِ پردازش است."
    item.message = "ویدیو در صفِ ماندگارِ سرورِ پردازش است و با روشن‌شدنِ گره خودش ساخته می‌شود."


def _cancel_queued_export(e) -> bool:
    """ویدیوی ارائه‌ای که هنوز در صف است (کار شروع نشده) را لغو و پاک می‌کند تا با اسلایدهای فعلی دوباره ساخته شود. ⇒ True اگر پاک شد."""
    from apps.compute import services as CS
    from apps.compute.models import ComputeJob
    from apps.design_studio.models import DesignExport

    if e.kind != "mp4" or e.state not in (DesignExport.State.QUEUED, DesignExport.State.RUNNING):
        return False
    job = ComputeJob.objects.filter(uid=(e.info or {}).get("job")).first() if (e.info or {}).get("job") else None
    if job is not None and job.state != ComputeJob.State.QUEUED:
        return False                                               # کار شروع شده؛ دست نمی‌زنیم
    if job is not None:
        CS.cancel(job, "اسلایدهای ارائه عوض شد؛ ویدیو با اسلایدهای تازه دوباره ساخته می‌شود")
    e.delete()
    return True


# ----------------------------------------------------------------------------- رسانه (GPU): موشن، گوینده، موسیقی، تامنیل، تصویر، شخصیت، سه‌بعدی

def _script_for(ctx: Ctx, item: PlanItem) -> str:
    """متنِ گوینده: اول همان چیزی که ریلزِ همراه برای گفتن نوشته («متنِ گویندگی (پیشنهادی)» یا خط‌های «نریشن:»)، وگرنه متنِ ساختهٔ زاویه
    (که فقط جمله‌های خواندنی دارد، نه دستورِ نویسنده)."""
    comp = ctx.sibling((item.meta or {}).get("for"))
    if comp is not None and comp.draft:
        said = drafts.narration_from_draft(comp.draft)
        if said:
            return said
    return drafts.reel_script(ctx.f, (item.meta or {}).get("pillar") or "intro")


_KIND_PREFIX = re.compile(r"^(?:ریلزِ هوش مصنوعی|ریلز|کاروسل|استوری|پست)\s*:\s*")


def _follow_companion_title(ctx: Ctx, item: PlanItem) -> None:
    """عنوانِ کارِ «گوینده» همان موضوعِ ریلزِ همراهش را دارد، نه عنوانِ «زاویه»؛ عنوانِ ریلز عوض شد (مثلاً کارگردان آن را «۳ نکته» ساخت) عنوانِ گوینده هم عوض می‌شود.

    چرا (۱۲/۰۷): کارِ گوینده‌ٔ «دعوت به شروع» متنِ ریلزِ «۳ نکته» را می‌خواند. فقط کارِ بی‌تصمیم؛ بی‌همراه یا بی‌عنوانِ همراه ⇒ بی‌اثر. ورودی: ctx, item؛ اثر: item.title."""
    comp = ctx.sibling((item.meta or {}).get("for"))
    if item.decision or comp is None or not (comp.title or "").strip():
        return
    base = (item.title or "").split(" — ")[0].strip() or "صدای گوینده (با لایهٔ تلفظ)"
    item.title = f"{base} — {_KIND_PREFIX.sub('', comp.title).strip()}"[:240]


def _voice_title(ctx: Ctx, item: PlanItem) -> str:
    """عنوانِ صدا از خودِ ریلزِ همراه (قلابش، وگرنه عنوانش)؛ پیش‌تر عنوانِ «زاویه» (مثلاً «دعوت به شروع») می‌آمد و صدا با ریلز جور درنمی‌آمد."""
    comp = ctx.sibling((item.meta or {}).get("for"))
    if comp is not None:
        hook = drafts.hook_of(comp.draft or "")
        if hook:
            return f"گوینده — {hook}"[:100]
        return f"گوینده — {comp.title}"[:100]
    return item.title[:100]


ZWNJ = chr(0x200C)                                   # نیم‌فاصله
_WORD = re.compile(r"[\w" + ZWNJ + r"]+")
_DIAC = re.compile("[" + chr(0x64B) + "-" + chr(0x65F) + chr(0x670) + "]")      # اعراب (کسره، فتحه، …)؛ «نگرانیِ» با «نگرانی» یکی است
_STOP = {"موشن", "ویدیو", "ویدیوی", "ریلز", "ریلزِ", "پیش‌نویس", "چیست", "برای", "این", "همین", "یک", "با", "از", "در", "به", "که", "را", "کاورِ", "کاور",
         "صدای", "گوینده", "لایهٔ", "تلفظ", "تصویر", "هوش", "مصنوعی", "مصنوعیِ", "پست"}
_STOP = {_DIAC.sub("", w) for w in _STOP}


def _topic_words(text: str, f: dict) -> set[str]:
    """واژه‌های معنادارِ یک متنِ فارسی (بدونِ نامِ فروشگاه و واژه‌های عمومیِ «موشن/ریلز/…»)، برای سنجیدنِ این‌که دو چیز دربارهٔ یک موضوع‌اند."""
    brand = {_DIAC.sub("", w) for w in _WORD.findall(str(f.get("name") or "") + " " + str(f.get("brand") or ""))}
    out = set()
    for w in _WORD.findall(str(text or "")):
        w = _DIAC.sub("", w).strip(ZWNJ)
        if len(w) >= 3 and w not in _STOP and w not in brand and not w.isdigit():
            out.add(w)
    return out


def _motion_fits(render, item: PlanItem, ctx: Ctx) -> bool:
    """رندرِ موشنِ دورهای قبل فقط وقتی به این کار وصل می‌شود که هم‌قاب (۹:۱۶) و هم‌موضوع باشد؛ وگرنه عنوانِ کار یک چیز می‌گوید و ویدیو چیزِ دیگر."""
    if render.aspect != "9:16":
        return False
    want = _topic_words(item.title, ctx.f)
    have = _topic_words(f"{render.title} {render.spec}", ctx.f)
    return bool(want & have)


@producer("motion")
def p_motion(ctx: Ctx, item: PlanItem):
    """تولیدکنندهٔ «موشن»: رندرِ موشن را فراهم یا پی‌گیری می‌کند.

    ورودی: ctx, item.
    مدل‌ها ⇐ خواندن: R.
    خطا: RuntimeError، NodeNotReady.
    فراخوانی می‌کند: producer, _drop_dead, _alive, _motion_fits.
    """
    from apps.motion import services as M
    from apps.motion.models import MotionRender as R

    for r in refs.of_type(item, "motion_render"):                     # رندرِ قدیمیِ ناهم‌موضوع/ناهم‌قاب که پیش‌تر وصل شده بود جدا می‌شود (خودِ رندر دست‌نخورده می‌ماند)
        old = R.objects.filter(pk=r["id"]).first()
        if old is not None and old.created_at < ctx.plan.created_at and not _motion_fits(old, item, ctx):
            refs.remove(item, "motion_render", old.pk)
    _drop_dead(item, "motion_render")
    if _alive(item, "motion_render"):
        return
    for r in refs.of_type(item, "motion_render"):                     # رندرِ ناموفق: خودش در بخش «موشن» می‌ماند، ولی این کار دوباره می‌سازد و پیوندِ کهنه نمی‌ماند
        refs.remove(item, "motion_render", r["id"])
    taken = refs.linked_ids(ctx.plan, "motion_render", exclude_item=item)
    spare = [r for r in R.objects.filter(store=ctx.store, target=R.Target.NODE).exclude(state__in=(R.State.FAILED, R.State.CANCELLED)).order_by("id")
             if str(r.pk) not in taken and _motion_fits(r, item, ctx)]
    if spare:
        render = spare[0]
        item.message = "رندرِ موشنِ آماده از قبل (هم‌موضوع و هم‌قاب) به برنامه وصل شد."
    else:
        spec = drafts.motion_spec(ctx.f, (item.meta or {}).get("pillar") or "intro")
        try:
            render = M.create(ctx.store, ctx.owner, mode=R.Mode.TEMPLATE, title=item.title[:120], spec=spec, quality="720", target="node")
            render = M.start(render)
        except M.MotionError as exc:
            raise NodeNotReady(str(exc)) from exc
        if render.state == R.State.FAILED:           # مثلاً «فروشگاه لوگو ندارد»: خطای کار می‌شود و بعد از چند بار تلاش متوقف می‌شود (نه هر ده دقیقه یک رندرِ ناموفقِ تازه)
            raise RuntimeError((render.error or render.message or "رندرِ موشن شروع نشد")[:200])
        item.message = "رندرِ موشن در صفِ سرورِ پردازش گذاشته شد؛ با روشن‌شدنِ گره خودش رندر می‌شود."
    refs.add(item, refs.make("motion_render", render.pk, render.title, ctx.url("motion")))
    item.draft = item.draft or f"سبک: {render.style} · قاب: {fa_digits(str(render.aspect))}"


@producer("voiceover")
def p_voiceover(ctx: Ctx, item: PlanItem):
    """تولیدکنندهٔ «گویندگی»: متنِ گویندگی را می‌سازد و صدا را (روی نود) تولید می‌کند.

    ورودی: ctx, item.
    مدل‌ها ⇐ خواندن: AudioAsset.
    خطا: NodeNotReady.
    فراخوانی می‌کند: producer, _drop_dead, _script_for, _checks, _alive, _retire_pending_voice.
    """
    from apps.ai.models import AudioAsset
    from services.audio import studio

    _drop_dead(item, "audio_asset")
    _follow_companion_title(ctx, item)
    meta = dict(item.meta or {})
    auto = _script_for(ctx, item)
    # متنی که مالک خودش در کارت عوض کرده (با آخرین متنِ خودکار فرق دارد) همان می‌ماند؛ وگرنه هر اجرا متنِ درستِ روز را از ریلزِ همراه می‌گیرد
    edited = bool(item.draft) and meta.get("auto_script") is not None and item.draft != meta["auto_script"]
    script = item.draft if edited else auto
    item.draft = script
    item.meta = {**meta, "auto_script": auto}
    _checks(item, script, ctx.f)
    live = _alive(item, "audio_asset")
    if live:
        asset = AudioAsset.objects.filter(pk=live[0]["id"]).first()
        if asset is None or asset.status != AudioAsset.Status.PENDING or " ".join(str(asset.text).split()) == " ".join(script.split()):
            want = _voice_title(ctx, item)
            if asset is not None and asset.status == AudioAsset.Status.PENDING and asset.title != want:
                asset.title = want                                # صدای هنوز ساخته‌نشده: فقط عنوانش با ریلزِ همراه هم‌خوان می‌شود (متن همان است)
                asset.save(update_fields=["title", "updated_at"])
            return
        old_id = asset.pk
        _retire_pending_voice(asset)              # صدایی که هنوز ساخته نشده و متنش با متنِ درست فرق دارد (مثلاً دستورِ نویسنده یا نشانیِ خراب) ⇒ با متنِ درست دوباره
        refs.remove(item, "audio_asset", old_id)
    voices = [v for v in studio.voices(ctx.store) if v.get("engine") == "moss-fa"]
    if not voices:
        raise NodeNotReady("صداهای MOSS هنوز از سرورِ پردازش گزارش نشده؛ با روشن‌شدنِ گره ساخته می‌شود.")
    try:
        asset = studio.create_speech(ctx.store, ctx.owner, text=script, voice_id=voices[0]["id"], title=_voice_title(ctx, item),
                                     tone=(item.meta or {}).get("tone") or None)      # لحنِ این کار (پیشنهادِ برنامه‌ریز یا انتخابِ کاربر)
    except studio.StudioError as exc:
        raise NodeNotReady(str(exc)) from exc
    if isinstance(asset, AudioAsset):
        refs.add(item, refs.make("audio_asset", asset.pk, asset.title or "گوینده", ctx.url("audio_speech")))
    item.message = "صدا با لایهٔ تلفظِ فارسی در صفِ سرورِ پردازش گذاشته شد؛ با روشن‌شدنِ گره ساخته می‌شود."


def _retire_pending_voice(asset) -> None:
    """صدای ساخته‌نشده را با کارِ صفش کنار می‌گذارد: کارِ منتظر لغو می‌شود و ردیفِ صدا پاک (جایش را صدای تازه با متنِ درست می‌گیرد)."""
    from apps.compute import services as CS
    from apps.compute.models import ComputeJob

    job = ComputeJob.objects.filter(uid=asset.job_uid).first() if asset.job_uid else None
    if job is not None and not job.final:
        CS.cancel(job, "متنِ گوینده اصلاح شد؛ صدا با متنِ درست دوباره ساخته می‌شود")
    asset.delete()


@producer("music")
def p_music(ctx: Ctx, item: PlanItem):
    """تولیدِ موسیقیِ بی‌کلام (ACE-Step) برای زیرِ ویدئو؛ نودِ خاموش ⇒ NodeNotReady.

    ورودی: ctx, item.
    مدل‌ها ⇐ خواندن: AudioAsset.
    خطا: NodeNotReady.
    فراخوانی می‌کند: producer, _drop_dead, _alive.
    """
    from apps.ai.models import AudioAsset
    from services.audio import studio

    _drop_dead(item, "audio_asset")
    #: «موسیقیِ آغازین» (starter) نمونهٔ CC0 ِ خودِ سامانه است، نه موسیقیِ ساخته‌شده با ACE-Step که این کار می‌خواهد؛ فقط برای شنیدنِ فوری کنارش می‌ماند
    music_rows = {a.pk: a for a in AudioAsset.objects.filter(pk__in=[r["id"] for r in _alive(item, "audio_asset")])}
    if any(a.kind == AudioAsset.Kind.MUSIC and a.engine != "starter" for a in music_rows.values()):
        return
    taken = refs.linked_ids(ctx.plan, "audio_asset", exclude_item=item)
    spare = [a for a in AudioAsset.objects.filter(store=ctx.store, kind=AudioAsset.Kind.MUSIC).exclude(status=AudioAsset.Status.FAILED).exclude(engine="starter").order_by("id")
             if str(a.pk) not in taken]
    tone = ctx.f.get("tone", "")
    style, word = ("calm", "آرام") if "آرام" in tone else ("corporate", "رسمی") if "رسمی" in tone else ("upbeat", "شاد")
    if spare:
        asset = next((a for a in spare if word in (a.title or "")), spare[0])
    else:
        try:
            asset = studio.create_music(ctx.store, ctx.owner, style=style, seconds=30, title=f"موسیقیِ زمینهٔ {ctx.f['brand']}"[:100])
        except studio.StudioError as exc:
            raise NodeNotReady(str(exc)) from exc
    refs.add(item, refs.make("audio_asset", asset.pk, asset.title or "موسیقی", ctx.url("audio_music")))
    starter = next((a for a in music_rows.values() if a.engine == "starter"), None)
    item.draft = item.draft or ("موسیقیِ بی‌کلام (ACE-Step) برای زیرِ ریلز و ویدیو" + (
        f"؛ تا ساخته‌شدنش «{(starter.title or 'موسیقیِ آغازین')[:50]}» (نمونهٔ بی‌حق‌نشرِ سامانه) را می‌شود شنید." if starter else "."))
    item.message = "موسیقیِ ACE-Step در صفِ سرورِ پردازش است و با روشن‌شدنِ گره ساخته می‌شود."


_THUMB_STYLE = {"intro": "magazine_cover", "how": "number_list", "objection": "question_hook", "faq": "question_hook", "offer": "product_hero",
                "process": "split_ba", "behind": "minimal_luxury", "series": "quote_card"}


def _thumb(ctx: Ctx, item: PlanItem, fmt: str, label: str, *, style: str | None = None, content: dict | None = None, subject: dict | None = None, preset: str | None = None):
    """تامنیلِ یک قالب را برای کارِ طرح می‌سازد یا آمادگی‌اش را بررسی می‌کند.

    ورودی: ctx, item, fmt, label؛ اختیاری (فقط برای پوسترِ خطِ محصول): ``style`` (سبکِ قالب)، ``content`` (متنِ پوستر)، ``subject`` (عکسِ محصولِ قهرمان)،
    ``preset`` (پیش‌تنظیمِ پس‌زمینهٔ FLUX)؛ بدونِ آن‌ها همان رفتارِ پیشین.
    مدل‌ها ⇐ خواندن: Thumbnail.
    خطا: NodeNotReady.
    فراخوانی می‌کند: _drop_dead, _alive.
    """
    from apps.thumbs import aibg, services as T
    from apps.thumbs.models import Thumbnail

    for r in refs.of_type(item, "thumbnail"):                          # تامنیلِ دورهای قبل که قابش با این کار نمی‌خواند (مثلاً ۴:۵ برای «کاورِ ۹:۱۶») جدا می‌شود
        old = Thumbnail.objects.filter(pk=r["id"]).first()
        if old is not None and old.created_at < ctx.plan.created_at and old.format != fmt:
            refs.remove(item, "thumbnail", old.pk)
    _drop_dead(item, "thumbnail")
    if _alive(item, "thumbnail"):
        return
    taken = refs.linked_ids(ctx.plan, "thumbnail", exclude_item=item)
    waiting = [t for t in Thumbnail.objects.filter(store=ctx.store, state=Thumbnail.State.WAITING_BG, format=fmt).order_by("id") if str(t.pk) not in taken]
    if waiting and item.kind == "thumbnail":
        made = [waiting[0]]
        item.message = "تامنیلِ هم‌قابِ منتظرِ پس‌زمینهٔ هوش مصنوعی از قبل به برنامه وصل شد."
    else:
        if aibg._active_count(ctx.store) >= aibg.MAX_ACTIVE:
            raise NodeNotReady("چند پس‌زمینهٔ هوش مصنوعی در صف است؛ بعد از اجرای آن‌ها این یکی ساخته می‌شود.")
        pillar = (item.meta or {}).get("pillar") or "intro"
        spec = {"format": fmt, "style": style or _THUMB_STYLE.get(pillar, "question_hook"), "content": content or drafts.thumb_content(ctx.f, pillar),
                "background": {"kind": "ai", "job": ""}}
        if subject:
            spec["subject"] = subject
        try:
            made = T.create(ctx.store, ctx.owner, spec, variants=1, title=f"{ctx.f['brand']} — {label}"[:150],
                            ai={"text": "", "preset": preset or drafts.bg_preset(ctx.f, pillar), "prompt_en": ""})
        except T.ThumbError as exc:
            raise NodeNotReady(str(exc)) from exc
        item.message = "نسخهٔ خودکار همین حالا آماده است؛ پس‌زمینهٔ هوش مصنوعی (FLUX) با روشن‌شدنِ گره جایگزین می‌شود."
    for t in made:
        refs.add(item, refs.make("thumbnail", t.pk, t.title, ctx.url("thumbnail_maker")))


@producer("thumbnail")
def p_thumbnail(ctx: Ctx, item: PlanItem):
    """تولیدکنندهٔ کارِ «کاور»: کاورِ ریلز می‌سازد.

    ورودی: ctx, item.
    فراخوانی می‌کند: producer, _thumb.
    """
    _thumb(ctx, item, "story", "کاورِ ریلز")
    item.draft = item.draft or "کاورِ ۹:۱۶ با تیترِ قلاب‌دار؛ بعد از آماده شدن در ادیتورِ عکس هم قابل‌ویرایش است."


@producer("image")
def p_image(ctx: Ctx, item: PlanItem):
    """تولیدکنندهٔ کارِ «تصویر» را اجرا می‌کند.

    ورودی: ctx, item.
    فراخوانی می‌کند: producer, _thumb, _alive, _candidate_tasks, _retime_task, _task_ref.
    """
    from apps.campaigns.tasks_board import CampaignTask as CT

    # کارِ «تصویرِ زمینهٔ هوش مصنوعی» که کمپین‌های قبلی نوشته‌اند به همین کار وصل می‌شود
    if not _alive(item, "campaign_task"):
        for t in _candidate_tasks(ctx, item, ("تصویرِ زمینهٔ هوش مصنوعی",)):
            refs.add(item, _task_ref(ctx, t))
            _retime_task(t, item.scheduled_for)
            item.draft = item.draft or t.detail
            break
    _thumb(ctx, item, "ig_portrait", "تصویرِ هوش مصنوعیِ پست")
    item.draft = item.draft or "پس‌زمینهٔ FLUX بی‌متن؛ در «ادیتور عکس ⇐ طراحِ خودکار» لوگو و متنِ فارسی رویش می‌نشیند."


def _cancel_char_job(row) -> None:
    """کارِ ساختِ تصویرِ شخصیتِ تکراری (هنوز در صف) را لغو می‌کند."""
    from apps.brandchar import ai_render
    from apps.brandchar.models import CharacterAIJob
    from apps.compute import services as CS

    job = ai_render._job_of(row)
    if job is not None and not job.final:
        CS.cancel(job, "ژستِ تکراریِ برنامه؛ لغو شد")
    row.state, row.message = CharacterAIJob.State.FAILED, "لغو شد (ژستِ تکراریِ برنامه)"
    row.save(update_fields=["state", "message", "updated_at"])


#: نامِ فارسیِ ژست‌های شخصیت برای برچسبِ پیوند (پیش‌تر «(stand)» لاتین وسطِ متنِ فارسی دیده می‌شد؛ ۱۲/۱۳)
POSE_FA = {"stand": "ایستاده", "wave": "دست‌تکان‌دادن", "think": "در فکر", "cheer": "شادی", "point": "اشاره", "sit": "نشسته", "walk": "در حالِ راه رفتن"}


#: کارِ ناموفقِ ساختِ تصویرِ شخصیت حداکثر چند بار با کارِ تازه جایگزین شود (بعد «ناموفق» با پیامِ فارسی می‌ماند تا مالک ببیند؛ صفِ GPU بی‌پایان پر نشود)
MAX_CHAR_RETRIES = 3


def char_job_label(pose: str) -> str:
    """برچسبِ فارسیِ پیوندِ «تصویرِ هوش مصنوعیِ شخصیت» با نامِ فارسیِ ژست. ورودی: pose (کلیدِ لاتینِ ژست)؛ خروجی: str (ژستِ ناشناخته ⇒ بی‌پرانتز)."""
    fa = POSE_FA.get(str(pose or "").strip().lower(), "")
    return f"تصویرِ هوش مصنوعیِ شخصیت ({fa})" if fa else "تصویرِ هوش مصنوعیِ شخصیت"


@producer("character")
def p_character(ctx: Ctx, item: PlanItem):
    """تولیدکنندهٔ «شخصیتِ برند»: کارِ ساختِ شخصیت را می‌سازد/پی می‌گیرد.

    ورودی: ctx, item.
    مدل‌ها ⇐ خواندن: CharacterAIJob، BrandCharacter.
    خطا: NodeNotReady. (۱۲/۱۳) کارِ ساختِ تصویرِ «ناموفق» کنار می‌رود و همان ژست دوباره در صفِ ماندگار ساخته می‌شود؛ برچسب با نامِ فارسیِ ژست.
    فراخوانی می‌کند: producer, _drop_dead, _alive, _cancel_char_job, char_job_label.
    """
    from apps.brandchar import ai_render, services as S
    from apps.brandchar.models import BrandCharacter, CharacterAIJob

    _drop_dead(item, "character_job")
    retried = int((item.meta or {}).get("char_retries") or 0)
    for r in refs.of_type(item, "character_job"):   # کارِ ناموفق (مثلاً «سرورِ پردازش در دسترس نبود») کنار می‌رود تا کارِ تازهٔ همان ژست در صفِ ماندگار بنشیند (۱۲/۱۳)
        if refs.state_of(r)[0] == refs.FAILED and retried < MAX_CHAR_RETRIES:
            refs.remove(item, "character_job", r["id"])
            retried += 1
            item.meta = {**(item.meta or {}), "char_retries": retried}
    char = S.primary(ctx.store) or BrandCharacter.objects.filter(store=ctx.store).order_by("id").first()
    if char is None:                                  # نقش از حوزهٔ کارِ فروشگاه (نه همیشه «مربیِ ورزش»): suggest_role
        char = S.create(ctx.store, ctx.owner, role=S.suggest_role(ctx.store))
    try:
        S.ensure_cover(char, ctx.owner)               # تصویرِ برداریِ فوری (بدونِ GPU) تا گالری خالی نماند
    except Exception as exc:  # noqa: BLE001
        logger.info("mktplan: cover render skipped: %s", exc)
    refs.add(item, refs.make("character", char.pk, char.name, ctx.url("brandchar_gallery")))
    # «کاور» همان ژستِ ایستاده است؛ «ژست‌های بیشتر» فقط ژست‌های دیگر (ایستاده را دوباره با seedِ دیگر نمی‌سازد)
    poses = ["wave", "think", "cheer"] if item.key.endswith(".poses") else ["stand"]
    have_poses = set()
    for r in _alive(item, "character_job"):
        j = CharacterAIJob.objects.filter(pk=r["id"]).first()
        if j is not None and j.pose not in poses and j.created_at >= ctx.plan.created_at and j.state == CharacterAIJob.State.QUEUED:
            refs.remove(item, "character_job", j.pk)       # تکرارِ «ایستاده»ی همین برنامه (هنوز شروع نشده) لغو می‌شود
            _cancel_char_job(j)
        elif j is not None and j.pose in poses:
            have_poses.add(j.pose)
    taken = refs.linked_ids(ctx.plan, "character_job", exclude_item=item)
    spare = [j for j in CharacterAIJob.objects.filter(store=ctx.store).exclude(state=CharacterAIJob.State.FAILED).order_by("id") if str(j.pk) not in taken]
    for pose in poses:
        if pose in have_poses:
            continue
        job = next((j for j in spare if j.pose == pose and j.mode == "illustrated"), None)
        if job is not None:
            spare.remove(job)
        else:
            try:
                job = ai_render.start(char, ctx.owner, mode="illustrated", pose=pose, expression="happy")
            except ai_render.AIRenderError as exc:
                raise NodeNotReady(str(exc)) from exc
        refs.add(item, refs.make("character_job", job.pk, char_job_label(job.pose or pose), ctx.url("brandchar_gallery")))
    item.draft = item.draft or "تصویرهای FLUX از شخصیتِ برند (ژست‌های مختلف)؛ در «شخصیتِ برند ⇐ گالری» دیده و در موشن و تامنیل استفاده می‌شود."
    item.message = "کارِ ساختِ تصویر در صفِ ماندگارِ سرورِ پردازش است."


#: پروفایلِ رندرِ ویدیوی سه‌بعدیِ برنامه: «standard» (۱۲۸۰ پیکسل، کلاسِ GPU)؛ کارِ GPU در صفِ پردازش کمترین اولویت را دارد (۱۵۰) و بعد از کارهای دیگرِ برنامه اجرا می‌شود
RENDER_PROFILE = "standard"
MAX_RENDER_FAILS = 3


def _up3d_brief(ctx: Ctx) -> dict:
    """خلاصهٔ پروژهٔ سه‌بعدی از واقعیت‌های فروشگاه. «cta» و «cta_short» را عمداً می‌دهیم: قالبِ «showcase» بدونِ آن‌ها می‌گوید «همین حالا از آپ‌مارکت
    سفارش بدید!» و روی صفحه می‌نویسد «سفارش در آپ‌مارکت»؛ یعنی ادعایی که دربارهٔ هیچ فروشگاهِ دیگری درست نیست."""
    cta = (ctx.f.get("cta") or "همین حالا شروع کنید").strip()
    return {"product_name": ctx.f["flagship"] or ctx.f["brand"], "description": drafts._one_liner(ctx.f)[:300], "brand": ctx.f["brand"],
            "audience": ctx.f["audience"][:160], "cta": cta[:80], "cta_short": cta[:30]}


def _fix_default_cta(ctx: Ctx, proj) -> bool:
    """پروژه‌ای که صحنه‌اش هنوز دعوتِ پیش‌فرضِ قالب («آپ‌مارکت») را دارد دوباره از قالب با دعوتِ خودِ برند ساخته می‌شود (نسخهٔ تازه؛ نسخهٔ قبلی می‌ماند). ⇒ True اگر عوض شد."""
    import json

    from apps.up3d import services as U

    default = "آپ" + ZWNJ + "مارکت"
    v = proj.current
    if v is None or default in str(ctx.f.get("name") or "") or default not in json.dumps(v.document, ensure_ascii=False):
        return False
    brief = {**(proj.brief or {}), **_up3d_brief(ctx)}
    plan_job = proj.jobs.filter(kind="plan").order_by("created").first()
    template = ((plan_job.params or {}).get("template") if plan_job is not None else None) or "showcase"
    doc = U.templates.build(template, brief, U.reg())
    proj.brief = brief
    proj.save(update_fields=["brief"])
    new = U.new_version(proj, doc, source="template", note="اصلاح: دعوتِ آخر از برندِ فروشگاه، نه قالبِ «آپ‌مارکت»")
    for j in proj.jobs.exclude(state__in=("COMPLETED", "FAILED", "CANCELLED")).filter(kind="render").exclude(version=new):
        U.cancel(j)                                                       # رندری که هنوز با صحنهٔ قدیمی در صف بود
    return True


@producer("up3d")
def p_up3d(ctx: Ctx, item: PlanItem):
    """تولیدکنندهٔ «ویدئوی سه‌بعدی» (UP3D): بریفِ پروژه را می‌سازد و پروژه را رندر می‌کند.

    ورودی: ctx, item.
    مدل‌ها ⇐ خواندن: Project.
    خطا: RuntimeError.
    فراخوانی می‌کند: producer, _drop_dead, _alive, _fix_default_cta, _up3d_brief.
    """
    from apps.up3d import services as U
    from apps.up3d.models import Project

    _drop_dead(item, "up3d_job")
    live = _alive(item, "up3d_project")
    proj = Project.objects.filter(pk=live[0]["id"]).first() if live else None
    if proj is None:
        taken = refs.linked_ids(ctx.plan, "up3d_project", exclude_item=item)
        title = f"{ctx.f['brand']} — ویدیوی سه‌بعدیِ کوتاه"
        proj = Project.objects.filter(owner=ctx.owner, title=title).first()
        if proj is None:
            proj, _job = U.create_project(ctx.owner, _up3d_brief(ctx), mode="template", template="showcase", title=title)
        if str(proj.pk) in taken:
            return
        refs.add(item, refs.make("up3d_project", proj.pk, proj.title, "/tools/3d"))
    if _fix_default_cta(ctx, proj):                                   # صحنه‌ای که با دعوتِ آماده‌ٔ قالب («سفارش در آپ‌مارکت») ساخته شده بود از نو با دعوتِ خودِ برند ساخته می‌شود
        item.message = "دعوتِ آخرِ ویدیوی سه‌بعدی (قالب «آپ‌مارکت» می‌گفت) با دعوتِ خودِ برند عوض شد."
    item.draft = item.draft or "پیش‌نویسِ پروژه ساخته شد؛ رندرِ نهایی همین حالا در صفِ سرورِ پردازش است و با روشن‌شدنِ کارتِ گرافیک خودش ساخته می‌شود."
    # رندرِ نهایی هم همین‌جا در صفِ ماندگار گذاشته می‌شود (پیش‌تر فقط پیش‌نویسِ پروژه بود و رندر یک کلیکِ دستی می‌خواست)
    if _alive(item, "up3d_job"):
        return
    for r in refs.of_type(item, "up3d_job"):                          # رندرِ ناموفق: خودش در صفحهٔ سه‌بعدی می‌ماند؛ این کار از نو صف می‌شود
        refs.remove(item, "up3d_job", r["id"])
    existing = proj.jobs.filter(kind="render").exclude(state__in=("FAILED", "CANCELLED")).order_by("-created").first()
    if existing is not None:
        job = existing
    else:
        # فقط شکست‌های رندرهایی که با «silent_fallback» خواسته شده‌اند حساب می‌شوند؛ رندرهای قدیمیِ بی‌پرچم (که با خطای ۴۰۲ی صدا همان لحظه می‌شکستند) نه
        failed = [j for j in proj.jobs.filter(kind="render", state="FAILED").order_by("-created")[:20] if (j.params or {}).get("silent_fallback")][:MAX_RENDER_FAILS]
        if len(failed) >= MAX_RENDER_FAILS:           # بارها ناموفق بوده؛ هر ده دقیقه یک رندرِ ناموفقِ تازه نمی‌سازیم (خطا به کارت می‌رسد و تلاش‌ها بعد از چند بار متوقف می‌شود)
            raise RuntimeError(f"رندرِ سه‌بعدی {fa_digits(str(len(failed)))} بار ناموفق بود: {(failed[0].message or failed[0].error or '')[:160]}")
        try:
            # silent_fallback: اگر سرویسِ صدای آنلاین (اعتبارِ متیس) جواب نداد رندر بی‌صدا ادامه می‌دهد، نه این‌که از همان اول بشکند
            job = U.request_job(proj, "render", RENDER_PROFILE, {"silent_fallback": True})
        except ValueError as exc:                    # پروژه هنوز صحنه ندارد (برنامه‌ریزیِ قالب چند ثانیه می‌گیرد) ⇒ تیکِ بعد دوباره
            item.meta = {**(item.meta or {}), "retry_soon": True}
            item.message = f"پروژهٔ سه‌بعدی ساخته شد؛ رندرش چند لحظهٔ دیگر در صف می‌رود ({str(exc)[:80]})."
            return
    item.meta = {k: v for k, v in (item.meta or {}).items() if k != "retry_soon"}
    refs.add(item, refs.make("up3d_job", job.pk, "رندرِ ویدیوی سه‌بعدی", "/tools/3d"))
    item.message = "رندرِ ویدیوی سه‌بعدی در صفِ ماندگارِ سرورِ پردازش است و با روشن‌شدنِ گره خودش ساخته می‌شود."


# ----------------------------------------------------------------------------- برنامهٔ «خط‌های محصول» (apps/mktplan/lines.py)

def _line(item: PlanItem) -> dict:
    """دادهٔ خطِ محصولِ این کار (از ``meta.line``)؛ نبود ⇒ NeedsYou."""
    line = (item.meta or {}).get("line") or {}
    if not line.get("name"):
        raise NeedsYou("این کار به یک خطِ محصول وصل نیست؛ برنامهٔ «خط‌های محصول» را دوباره بسازید.")
    return line


@producer("line_poster")
def p_line_poster(ctx: Ctx, item: PlanItem):
    """پوسترِ یک خطِ محصول: عکسِ واقعیِ کالای شاخصِ آن خط + پس‌زمینهٔ FLUX (در صفِ ماندگار) + لوگوی برند؛ نسخهٔ خودکار همان لحظه آماده است.

    ورودی: ctx, item (``meta.line``). مدل‌ها ⇐ خواندن: ProductImage؛ نوشتن: PhotoAsset (کتابخانهٔ ادیتورِ عکس)، Thumbnail. خطا: NeedsYou، NodeNotReady.
    """
    from apps.photoedit import services as photo
    from apps.products.models import ProductImage
    from apps.thumbs import cutout as thumb_cutout, primitives as thumb_prim

    line = _line(item)
    subject = None
    if not _alive(item, "thumbnail"):
        img = ProductImage.objects.filter(product_id=line.get("product_id"), product__store=ctx.store).order_by("-is_main", "order", "id").first()
        if img is not None:
            try:
                asset, _created = photo.add_ref(ctx.store, ctx.owner, f"product_image:{img.pk}")
                pic = thumb_cutout.load_asset(asset)
                # عکسِ کالا با پس‌زمینهٔ شفاف همان «برش» است (قهرمانِ محصول بدونِ قاب و بدونِ سیاهی)؛ عکسِ کاملِ بی‌شفافیت به‌صورتِ عکس می‌آید (برشِ سنگین روی سایت نمی‌رود)
                subject = {"asset": asset.pk, "mode": "auto" if pic is not None and thumb_prim.has_cutout(pic) else "photo", "scale": 1.0}
            except photo.PhotoError as exc:
                logger.info("mktplan: poster subject skipped: %s", exc)
    _thumb(ctx, item, "ig_portrait", f"پوسترِ {line['name']}", style="product_hero" if subject else "minimal_luxury", content=lines_mod.poster_content(ctx.f, line),
           subject=subject, preset=drafts.bg_preset(ctx.f, "intro"))
    item.draft = item.draft or (f"پوسترِ ۴:۵ «{line['name']}» با {'عکسِ واقعیِ ' + line['product_name'] if subject else 'زمینهٔ برند'}؛ پس‌زمینهٔ FLUX با روشن‌شدنِ سرورِ پردازش جایگزین می‌شود "
                                "و بعد در «ادیتور عکس» قابل‌ویرایش است.")


@producer("line_post")
def p_line_post(ctx: Ctx, item: PlanItem):
    """کپشن و هشتگِ یک خط: یک کارِ بوردِ کمپین با متنِ قاعده‌محور (فقط از دادهٔ همان دسته)؛ هوش مصنوعی بعداً پولیشش می‌کند.

    ورودی: ctx, item (``meta.line``). مدل‌ها ⇐ نوشتن: CampaignTask. خطا: NeedsYou (فروشگاه محصول ندارد).
    """
    from apps.campaigns.tasks_board import CampaignTask as CT

    line = _line(item)
    _drop_dead(item, "campaign_task")
    live = _alive(item, "campaign_task")
    if live:
        t = CT.objects.filter(pk=live[0]["id"]).first()
        if t is not None:
            if _retime_now(item):
                _retime_task(t, item.scheduled_for)
            item.draft = item.draft or t.detail
        return
    camp = _plan_campaign(ctx, "خط‌های محصول")
    text = item.draft or lines_mod.caption_draft(ctx.f, line)
    task = CT.objects.create(campaign=camp, store=ctx.store, kind=CT.Kind.CONTENT, title=f"پست: {line['name']} — کپشن و هشتگ",
                             detail=f"{text}\n\nموعدِ پیشنهادیِ انتشار: {clock.fa_when(item.scheduled_for)} — فقط پیشنهاد؛ چیزی خودکار منتشر نمی‌شود.",
                             due_at=item.scheduled_for, because=lines_mod.BECAUSE, order=item.day * 10 + item.order)
    refs.add(item, _task_ref(ctx, task))
    _set_draft(ctx, item, text)


@producer("line_reel")
def p_line_reel(ctx: Ctx, item: PlanItem):
    """ریلزِ ۹:۱۶ (موشن) برای یک خطِ محصول؛ رندرِ نهایی در صفِ ماندگارِ سرورِ پردازش.

    ورودی: ctx, item (``meta.line``). خطا: NodeNotReady، RuntimeError.
    """
    from apps.motion import services as M
    from apps.motion.models import MotionRender as R

    line = _line(item)
    _drop_dead(item, "motion_render")
    if _alive(item, "motion_render"):
        return
    for r in refs.of_type(item, "motion_render"):                     # رندرِ ناموفق: خودش در بخش «موشن» می‌ماند و این کار دوباره می‌سازد
        refs.remove(item, "motion_render", r["id"])
    try:
        render = M.start(M.create(ctx.store, ctx.owner, mode=R.Mode.TEMPLATE, title=item.title[:120], spec=lines_mod.motion_spec(ctx.f, line), quality="720", target="node"))
    except M.MotionError as exc:
        raise NodeNotReady(str(exc)) from exc
    if render.state == R.State.FAILED:
        raise RuntimeError((render.error or render.message or "رندرِ موشن شروع نشد")[:200])
    refs.add(item, refs.make("motion_render", render.pk, render.title, ctx.url("motion")))
    item.draft = item.draft or f"ریلزِ «{line['name']}» — {lines_mod.stats_text(line)}؛ سبک: {render.style} · قاب: {fa_digits(str(render.aspect))}"
    item.message = "رندرِ موشن در صفِ سرورِ پردازش گذاشته شد؛ با روشن‌شدنِ گره خودش رندر می‌شود."


@producer("line_catalog")
def p_line_catalog(ctx: Ctx, item: PlanItem):
    """کاتالوگِ یک خط: سندِ طراحیِ «کاتالوگ» فقط با محصول‌های همان دسته (حداکثر ۴۰)؛ سندِ کاتالوگِ دیگری به این کار وصل نمی‌شود.

    ورودی: ctx, item (``meta.line``). خطا: NeedsYou (طراحی ناموفق).
    """
    line = _line(item)
    # عکسِ کالای بلند/قوطی در شبکه بریده نشود («contain»)؛ قیمتِ صفرِ منتشرنشده «استعلام قیمت» چاپ می‌شود، نه «رایگان» (design_studio/products.py + apply_inquiry)
    _design(ctx, item, "catalog", f"کاتالوگِ {line['name']} — {ctx.f['brand']} (پیش‌نویس)",
            {"products": line.get("product_ids") or [], "settings": {"image_fit": "contain"}}, adopt=False)
    item.draft = item.draft or f"کاتالوگِ «{line['name']}» ({lines_mod.stats_text(line)}) در «استودیوی طراحی ⇐ کاتالوگ»؛ خروجی PDF و تصویر."


# ----------------------------------------------------------------------------- پیام‌ها: ایمیل، پیامک، بازبینی

@producer("email")
def p_email(ctx: Ctx, item: PlanItem):
    """تولیدکنندهٔ کارِ «ایمیل»: پیش‌نویسِ ایمیل را در آیتم می‌گذارد.

    ورودی: ctx, item.
    فراخوانی می‌کند: producer, _set_draft.
    """
    _set_draft(ctx, item, drafts.email_draft(ctx.f, (item.meta or {}).get("pillar") or "intro", _variant(ctx, item)))
    item.message = "متنِ ایمیل آماده است؛ چیزی نرفته است. موضوع و متن را بخوانید و از همین‌جا کپی کنید."


@producer("sms")
def p_sms(ctx: Ctx, item: PlanItem):
    """تولیدکنندهٔ کارِ «پیامک»: پیش‌نویسِ ارسالِ گروهی می‌سازد.

    ورودی: ctx, item.
    مدل‌ها ⇐ نوشتن: Broadcast.
    اثر جانبی: نوشتن در دیتابیس.
    فراخوانی می‌کند: producer, _set_draft.
    """
    from apps.inbox.models import Broadcast

    text = item.draft or drafts.sms_text(ctx.f)
    _set_draft(ctx, item, text)
    name = f"[برنامه] {item.title}"[:120]
    b = Broadcast.objects.filter(store=ctx.store, name=name).first()
    if b is None:
        b = Broadcast.objects.create(store=ctx.store, name=name, text=item.draft, channels=["SMS"], status=Broadcast.Status.DRAFT, created_by=ctx.owner)
    refs.add(item, refs.make("broadcast", b.pk, b.name, ctx.url("inbox_broadcasts")))
    item.message = "پیش‌نویسِ ارسالِ گروهی ساخته شد؛ تا «پیش‌نمایش ← ارسال برای تأیید ← تأییدِ مالک» چیزی نمی‌رود."


@producer("review")
def p_review(ctx: Ctx, item: PlanItem):
    """تولیدکنندهٔ کارِ «بازبینیِ هفته» را اجرا می‌کند.

    ورودی: ctx, item.
    فراخوانی می‌کند: producer.
    """
    wk = (item.meta or {}).get("week") or 1
    lo, hi = (1, 7) if wk == 1 else (8, 14)
    items = [i for i in ctx.plan.items.all() if lo <= i.day <= hi and i.kind != "review"]
    done = sum(1 for i in items if i.decision in ("approved", "done"))
    item.draft = (f"هفتهٔ {clock.fa_digits(str(wk))}: {clock.fa_digits(str(len(items)))} کار در برنامه بود، {clock.fa_digits(str(done))} کار تأیید یا منتشر شد.\n"
                  "برای بازبینی: «کمپین‌ها ⇐ چه چیزی جواب داد» را ببینید؛ هر پستی که منتشر شد را آنجا ثبت کنید تا NM یاد بگیرد چه چیزی جواب می‌دهد. "
                  "بعد تصمیم بگیرید: کدام زاویه را تکرار کنیم و کدام را کنار بگذاریم؟")
    item.meta = {**(item.meta or {}), "needs_you": "این بازبینی با نتیجهٔ واقعیِ پست‌ها انجام می‌شود؛ فقط شما می‌توانید ثبتش کنید."}
    item.message = item.meta["needs_you"]


def _slot_state(item: PlanItem) -> None:
    """پیش‌نویسی که هنوز «[…]»ی پرنشده دارد (چیزی که فقط مالک می‌داند) ⇒ ``needs_you`` + ``open_slots`` (کار ⇐ «نیازمندِ شما» و تأییدش بسته)؛
    پیش‌نویسِ کامل ⇒ این دو برداشته می‌شود. ``needs_you``ِ تولیدکننده (مثلاً «نظرِ واقعیِ مشتری») را عوض نمی‌کند."""
    meta = dict(item.meta or {})
    if meta.get("needs_you") and meta.get("needs_you_by") != "slots":
        return
    item.meta = slots_mod.status_after(meta, item.draft or "")
    if item.meta.get("needs_you") and item.meta.get("needs_you_by") == "slots":
        item.message = str(item.meta["needs_you"])[:290]


_FRESH_CONTENT = ("post", "carousel", "story", "reel")


def freshen_item(ctx: Ctx, item: PlanItem) -> bool:
    """در دورِ دوم به بعد، پیش‌نویسی که (پس از حذفِ پیوند و رقم) عیناً همان متنِ یکی از دورهای قبل است تازه می‌شود. ⇒ آیا عوض شد؟

    چرا (۱۲/۱۳): دورِ ۲ِ چغر ۲۱ از ۴۵ پیش‌نویس (از جمله ایمیل و پیامکِ همان فهرست) را کلمه‌به‌کلمه از دورِ ۱ تکرار می‌کرد.
    ترتیب: محتوا (پست/کاروسل/استوری/ریلز) و ایمیل با چرخش‌های بعدیِ همان زاویه دوباره ساخته می‌شوند (قلاب/پرسش‌وپاسخ/خطِ دیگر، ``drafts``)؛ پیامک با
    جملهٔ دیگری از واقعیت‌ها؛ اگر باز هم تکراری بود یا نوعِ کار متنِ قالبی دارد (فهرستِ کار، یادداشتِ ساخت) یک خطِ واقعیِ «این دور» بالای متن می‌آید
    (``drafts.freshen``: برای کارِ همراه قلابِ همان ریلز/پستِ این دور). کارِ تصمیم‌گرفته، پذیرفته‌شده از کمپین یا دورِ ۱ دست نمی‌خورد.
    اثر جانبی: ``item.draft`` و متنِ کارِ کمپین/ارسالِ گروهیِ وصل (``runner._apply_text``)؛ ذخیره با فراخواننده."""
    if ctx.cycle < 2 or item.decision or not (item.draft or "").strip() or (item.meta or {}).get("adopted"):
        return False
    prior = ctx.prior_drafts()
    if drafts.norm_text(item.draft) not in prior:
        return False
    old, new = item.draft, None
    pillar = (item.meta or {}).get("pillar") or ""
    if pillar and (item.kind in _FRESH_CONTENT or item.kind == "email"):
        base = _variant(ctx, item)
        for k in range(1, 6):
            cand = (drafts.content_draft(item.kind, pillar, ctx.f, variant=base + k) if item.kind in _FRESH_CONTENT
                    else drafts.email_draft(ctx.f, pillar, base + k))
            if drafts.norm_text(cand) not in prior:
                new = cand
                break
    elif item.kind == "sms":
        for k in range(0, 4):
            cand = drafts.sms_text({**ctx.f, "cycle": ctx.cycle + k}, pillar or "offer")
            if drafts.norm_text(cand) not in prior:
                new = cand
                break
    if new is None or drafts.norm_text(new) in prior:
        sib = ctx.sibling((item.meta or {}).get("for") or "")
        companion = drafts.hook_of(sib.draft, sib.title) if sib is not None else ""
        new = drafts.freshen(item.kind, old, ctx.f, companion=companion)
        if drafts.norm_text(new) in prior:                    # دورِ ۳ به بعد: خطِ قالبیِ «دورِ n» بی‌رقم همان خطِ دورِ قبل است ⇒ زاویهٔ پرسش‌وپاسخِ این دور
            new = drafts.freshen("", old, ctx.f)
    if new == old:
        return False
    item.draft = new
    from . import runner                                      # runner خودش producers را می‌خواند؛ این‌جا دیر بارگذاری می‌شود

    runner._apply_text(item, new, old)
    return True


def _freshen_quietly(ctx: Ctx, item: PlanItem) -> None:
    """``freshen_item`` برای کاری که با «نیاز به شما»/«منتظرِ سرور» تمام شد ولی پیش‌نویس دارد (۱۲/۱۳). ورودی: ctx، item؛ خروجی: ندارد.
    هیچ‌وقت استثنا نمی‌دهد (خطا فقط در گزارش)؛ اثر جانبی: همان ``freshen_item``."""
    try:
        freshen_item(ctx, item)
    except Exception:  # noqa: BLE001 — تازه‌سازیِ متن نباید وضعِ کار را خراب کند
        logger.exception("mktplan: freshen failed for %s", item.key)


def run_one(ctx: Ctx, item: PlanItem) -> dict:
    """یک کار را می‌سازد. ⇒ {"ok": bool, "error": str, "waiting": bool}؛ هیچ‌وقت استثنا نمی‌دهد."""
    fn = PRODUCERS.get(item.kind)
    meta = dict(item.meta or {})
    for k in ("waiting_node", "needs_you"):          # هر تولیدکننده اگر هنوز لازم باشد دوباره می‌گذاردشان
        meta.pop(k, None)
    meta.pop("error_tech", None)
    item.meta = meta
    if fn is None:
        return {"ok": False, "error": "تولیدکنندهٔ این نوع کار ثبت نشده", "waiting": False}
    try:
        fn(ctx, item)
        item.last_error = ""
        freshen_item(ctx, item)                                 # دورِ ۲ به بعد: متنِ دورِ قبل عیناً تکرار نمی‌شود (۱۲/۱۳)
        _slot_state(item)
        tracking.apply(ctx.plan, item, ctx.f)                  # لینکِ ردیابی‌شدهٔ /go/<شناسه> (UTM)؛ هیچ‌وقت کار را نمی‌شکند
        return {"ok": True, "error": "", "waiting": False}
    except NeedsYou as exc:
        item.meta = {**(item.meta or {}), "needs_you": str(exc)}
        item.message, item.last_error = str(exc)[:290], ""
        _freshen_quietly(ctx, item)                             # پیش‌نویسِ «نیاز به شما» (مثلاً مشتری‌یابِ بی‌مأموریت) هم در دورِ ۲ تکرار نشود
        return {"ok": True, "error": "", "waiting": False}
    except NodeNotReady as exc:
        item.meta = {**(item.meta or {}), "waiting_node": str(exc)}
        item.message, item.last_error = str(exc)[:290], ""
        _freshen_quietly(ctx, item)
        return {"ok": True, "error": "", "waiting": True}
    except Exception as exc:  # noqa: BLE001 — خرابیِ یک کار نباید برنامه را متوقف کند
        logger.exception("mktplan: producer %s failed for %s", item.kind, item.key)
        item.last_error = f"{exc.__class__.__name__}: {exc}"[:500]          # فنی (برای گزارش/دیباگ)؛ مالک ⇐ public_error(last_error) را می‌بیند، بی‌نامِ کلاسِ پایتون
        item.meta = {**(item.meta or {}), "error_tech": item.last_error[:300]}
        item.message = "ساخته نشد؛ در اجرای بعدی دوباره امتحان می‌شود."
        return {"ok": False, "error": item.last_error, "waiting": False}
