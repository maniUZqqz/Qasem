"""«آمادگیِ بازار»: بررسیِ فقط‌خواندنیِ محتوای برنامه‌های بازاریابیِ فروشگاه‌ها (۱۲/۰۵، آزمونِ بازار) — هر بررسی PASS/FAIL با شواهد.

    python manage.py mktplan_verify --stores 34,39            # گزارشِ فارسی + کدِ خروج ۱ اگر چیزی FAIL باشد
    python manage.py mktplan_verify --stores 39 --json        # خروجیِ ماشینی

بررسی‌ها (برای هر فروشگاه، فقط کارهای بدونِ تصمیمِ مالک):

1. ``placeholders`` — هیچ کارِ DRAFTED/READY «[…]»ی پرنشده ندارد؛ هر کارِ دارای جای‌گیر NEEDS_YOU است و ``open_slots`` دارد.
2. ``brand`` — نامِ لاتینِ برند وسطِ جملهٔ فارسی نیست (نشانی/دامنه مجاز)؛ هشتگِ لاتینِ برند نیست.
3. ``numbers`` — شمارِ «n خانواده، m کدِ کالا» در متنِ هر کارِ خط با ``meta.line`` می‌خواند.
4. ``dates`` — تاریخِ همهٔ کارها (``meta.date`` و ``scheduled_for``) از امروز (تهران) کهنه‌تر نیست.
5. ``links`` — هر کارِ محتوایی لینکِ ``/go/<شناسه>/`` دارد، ``CampaignLink`` ساخته شده و مقصدِ UTM‌دارش درست است (کلیک ثبت نمی‌شود: ``build_target`` صدا زده می‌شود، نه نمایِ ``go``).
6. ``text_hygiene`` — در توضیح/دانشِ برند و متنِ کارها تاریخِ میلادیِ ISO و رقمِ لاتینِ بینِ رقمِ فارسی نیست.
7. ``duplicates`` — توضیحِ فروشگاه جملهٔ هم‌معنای تکراری ندارد.
8. ``digits`` — (۱۲/۰۶) در متنِ فارسیِ کارها رقمِ لاتین نیست، جز نشانه‌های ماشین‌خوان (تلفن، نشانی، کدِ کالا مثل PE100).
9. ``brand_texts`` — (۱۲/۰۶) نامِ لاتینِ برند وسطِ متنِ فارسیِ جاهای دیگر هم نیست: ارسالِ گروهیِ پیش‌نویس، پاسخِ آماده، کارتِ کمپین، توضیحِ محصول‌ها، دانشِ برند، ایده‌ها
   (``stores.brand_sync`` با ``dry_run``).
10. ``caption_stale`` — (۱۲/۰۶) کپشنِ خط‌های محصول به قالبِ قدیمیِ «از طریقِ استعلام — https://…» برنگشته (پولیشِ بی‌تغییرِ «انجام‌شده»).
11. ``overlap`` — (۱۲/۱۳) دو برنامهٔ بایگانی‌نشدهٔ یک فروشگاه روی یک روزها نیفتاده‌اند (``pace.overlaps``؛ تیک خودش پشتِ سرِ هم می‌چیند).
12. ``refs_text`` — (۱۲/۱۳) یادداشتِ پیوندها متنِ خامِ انگلیسیِ خطا ندارد (``errors.is_technical``)، برچسبِ پیوند نامِ لاتینِ برند را وسطِ متنِ فارسی ندارد،
    و نامِ برنامه رقمِ لاتین ندارد («دورِ 2»).
13. ``cycle_repeats`` — (۱۲/۱۳) در دورِ دوم به بعد هیچ پیش‌نویسِ بی‌تصمیمی (پس از حذفِ لینک و رقم) عیناً متنِ یکی از دورهای قبل نیست.

هشدارِ بدونِ FAIL: نشانیِ لینک‌های ردیابی آی‌پی/http است (``tracking.base_problem``).

هیچ‌چیز نوشته، منتشر یا فرستاده نمی‌شود.
"""
from __future__ import annotations

import json
import re

from django.core.management.base import BaseCommand, CommandError

from apps.common import fatext
from apps.mktplan import clock, drafts, errors, lines as lines_mod, pace, producers, repair as repair_mod, slots, tracking
from apps.mktplan.models import MarketingPlan, PlanItem
from apps.stores import brand_sync
from apps.stores.models import Store


def _persian_sentence_has_latin_brand(text: str, latin: str) -> list[str]:
    """رخدادهای نامِ لاتینِ برند که وسطِ متنِ فارسی است (نه داخلِ نشانی/دامنه/ایمیل)؛ ⇒ [قطعهٔ متن]."""
    if not latin:
        return []
    kept: list[str] = []
    work = fatext._LATIN_KEEP.sub(lambda m: (kept.append(m.group(0)) or " "), text or "")
    return [work[max(0, m.start() - 12):m.end() + 12] for m in re.finditer(rf"(?<![A-Za-z0-9]){re.escape(latin)}(?![A-Za-z0-9])", work, flags=re.I)]


def verify_store(store) -> dict:
    """همهٔ بررسی‌ها را برای یک فروشگاه اجرا می‌کند ⇒ {check: {ok، bad: [..]، n}}."""
    latin = str(store.name or "").strip()
    from apps.stores import brand as brand_mod

    fa = brand_mod.display_name(store)
    check_brand = bool(latin) and brand_mod.is_latin_name(latin) and fa and fa != latin
    today = clock.today_tehran()
    res = {k: {"ok": True, "bad": [], "n": 0} for k in ("placeholders", "brand", "numbers", "dates", "links", "text_hygiene", "duplicates", "digits", "brand_texts", "caption_stale",
                                                       "overlap", "refs_text", "cycle_repeats")}

    def fail(name: str, msg: str) -> None:
        """یک شاهدِ شکست ثبت می‌کند."""
        res[name]["ok"] = False
        if len(res[name]["bad"]) < 12:
            res[name]["bad"].append(msg)

    res["overlap"]["n"] = 1
    for a, b, days in pace.overlaps(store.pk):
        fail("overlap", f"«{a.key}» ({a.start_date}) و «{b.key}» ({b.start_date}) روی {days} روز هم‌زمان‌اند")
    for plan in MarketingPlan.objects.filter(store=store):
        if (plan.summary or {}).get("archived"):                      # دورِ بایگانی‌شده (``planner.start_next_cycle``) تاریخچه است؛ موعدِ گذشته‌اش عیب نیست
            continue
        res["refs_text"]["n"] += 1
        if re.search(r"[0-9]", plan.name or ""):
            fail("refs_text", f"نامِ برنامهٔ «{plan.key}» رقمِ لاتین دارد: {plan.name}")
        prior = producers.prior_cycle_drafts(plan) if producers.plan_cycle(plan) >= 2 else set()
        for it in plan.items.all():
            for r in it.refs or []:
                if errors.is_technical(r.get("note") or ""):
                    fail("refs_text", f"{plan.key}/{it.key}: یادداشتِ پیوندِ {r.get('type')}#{r.get('id')} متنِ خامِ فنی است")
                if check_brand:
                    for frag in _persian_sentence_has_latin_brand(str(r.get("label") or ""), latin):
                        fail("refs_text", f"{plan.key}/{it.key}: برچسبِ پیوند «…{frag.strip()}…»")
            if prior and not it.decision and (it.draft or "").strip():
                res["cycle_repeats"]["n"] += 1
                if drafts.norm_text(it.draft) in prior:
                    fail("cycle_repeats", f"{plan.key}/{it.key}: همان متنِ دورِ قبل است")
        for it in plan.items.all():
            if it.decision in ("done", "skipped"):
                continue
            tag = f"{plan.key}/{it.key}"
            res["dates"]["n"] += 1
            date = (it.meta or {}).get("date") or ""
            if date and date < today.isoformat():
                fail("dates", f"{tag}: meta.date {date} < امروز")
            if it.scheduled_for and it.scheduled_for.astimezone(clock.TEHRAN).date() < today:
                fail("dates", f"{tag}: scheduled_for {it.scheduled_for.date()} < امروز")
            if not (it.draft or "").strip():
                continue
            res["placeholders"]["n"] += 1
            if slots.has_open(it.draft):
                if it.status != PlanItem.Status.NEEDS_YOU or not (it.meta or {}).get("open_slots"):
                    fail("placeholders", f"{tag}: [..] پرنشده ولی وضعیت {it.status}")
            if check_brand:
                res["brand"]["n"] += 1
                for frag in _persian_sentence_has_latin_brand(f"{it.title}\n{it.draft}", latin):
                    fail("brand", f"{tag}: …{frag.strip()}…")
            line = (it.meta or {}).get("line") or {}
            if line:
                res["numbers"]["n"] += 1
                for bad in lines_mod.number_problems(it.draft, line):
                    fail("numbers", f"{tag}: «{bad}» با meta.line ({line.get('families')}/{line.get('variants')}) نمی‌خواند")
            res["text_hygiene"]["n"] += 1
            for iso in fatext.iso_dates_in(f"{it.title}\n{it.draft}"):
                fail("text_hygiene", f"{tag}: تاریخِ میلادی «{iso}» در متنِ فارسی")
            res["digits"]["n"] += 1
            work = re.sub(r"\b[0-9]{1,2}:[0-9]{1,2}\b", " ", fatext._LATIN_KEEP.sub(" ", f"{it.title}\n{it.draft}"))      # نسبتِ قاب (9:16) نشانهٔ فنی است نه رقمِ متن
            m = re.search(r"[^\n]{0,14}[0-9]+[^\n]{0,10}", work)
            if m:
                fail("digits", f"{tag}: رقمِ لاتین در متنِ فارسی: …{m.group(0).strip()}…")
            if it.kind == "line_post":
                res["caption_stale"]["n"] += 1
                if repair_mod.legacy_line_caption(it.draft):
                    fail("caption_stale", f"{tag}: کپشن هنوز قالبِ قدیمیِ «از طریقِ استعلام» است")
            if it.kind in tracking.LINK_KINDS and tracking.available() and tracking.public_base():
                res["links"]["n"] += 1
                link = (it.meta or {}).get("link") or {}
                if not link.get("url"):
                    fail("links", f"{tag}: لینکِ ردیابی‌شده ندارد")
                else:
                    from nm_insight.models import CampaignLink
                    from nm_insight.views import build_target

                    row = CampaignLink.objects.filter(slug=link.get("slug")).first()
                    if row is None:
                        fail("links", f"{tag}: CampaignLink «{link.get('slug')}» نیست")
                    else:
                        target = build_target(row, "")
                        if "utm_campaign=" not in target or not target.startswith("http"):
                            fail("links", f"{tag}: مقصدِ لینک ناقص: {target[:80]}")
    desc = store.description or ""
    res["text_hygiene"]["n"] += 1
    for iso in fatext.iso_dates_in(desc) + fatext.iso_dates_in(getattr(getattr(store, "profile", None), "business_rules", "") or ""):
        fail("text_hygiene", f"توضیح/دانشِ برند: تاریخِ میلادی «{iso}»")
    res["brand_texts"]["n"] = 1
    if check_brand:
        for label, n in brand_sync.persianize_store_texts(store, log=lambda _m: None, dry_run=True).items():
            fail("brand_texts", f"{label}: {n} ردیف هنوز نامِ لاتینِ برند را وسطِ متنِ فارسی دارد")
    res["duplicates"]["n"] = 1
    if fatext.dedupe_text(desc) != desc.strip():
        fail("duplicates", "توضیحِ فروشگاه جملهٔ هم‌معنای تکراری دارد")
    return res


class Command(BaseCommand):
    """دستورِ manage.py mktplan_verify: بررسیِ فقط‌خواندنیِ آمادگیِ بازارِ برنامه‌های بازاریابی."""
    help = "بررسیِ فقط‌خواندنیِ آمادگیِ بازار: جای‌گیر، نامِ فارسیِ برند، شمارِ خط‌ها، تاریخ‌ها، لینکِ ردیابی، بهداشتِ متن"

    def add_arguments(self, parser):
        """گزینه‌ها: --stores (شناسه‌ها با کاما)، --json."""
        parser.add_argument("--stores", required=True, help="شناسهٔ فروشگاه‌ها با کاما، مثلاً 34,39")
        parser.add_argument("--json", action="store_true", help="خروجیِ JSON")

    def handle(self, *args, **o):
        """هر فروشگاه را می‌سنجد و گزارش می‌دهد؛ هر FAIL ⇒ کدِ خروجِ ۱ (CommandError). (۱۲/۱۳) بررسی‌های تازه: ``overlap``، ``refs_text``، ``cycle_repeats``.

        ورودی: --stores، --json. مدل‌ها ⇐ فقط خواندن: Store، MarketingPlan، PlanItem، CampaignLink."""
        ids = [int(x) for x in o["stores"].split(",") if x.strip().isdigit()]
        out, failed = {}, False
        for sid in ids:
            store = Store.objects.filter(pk=sid).first()
            if store is None:
                raise CommandError(f"فروشگاه {sid} نیست.")
            out[sid] = verify_store(store)
            failed = failed or any(not v["ok"] for v in out[sid].values())
        warn = tracking.base_problem()
        if o["json"]:
            self.stdout.write(json.dumps({"stores": out, "warnings": [warn] if warn else []}, ensure_ascii=False, indent=1))
        else:
            for sid, checks in out.items():
                self.stdout.write(f"== فروشگاه {sid}")
                for name, r in checks.items():
                    self.stdout.write(f"  {'PASS' if r['ok'] else 'FAIL'}  {name} (بررسی‌شده: {r['n']})")
                    for b in r["bad"]:
                        self.stdout.write(f"      - {b}")
            if warn:
                self.stdout.write(f"  هشدار (FAIL نیست): {warn}")
        if failed:
            raise CommandError("دست‌کم یک بررسی FAIL شد.")
