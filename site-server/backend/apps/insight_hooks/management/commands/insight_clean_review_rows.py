# -*- coding: utf-8 -*-
"""`manage.py insight_clean_review_rows` — پاک‌کردنِ ردیف‌های آزمونِ بازبین از آمارِ بازدید (فقط همان‌ها، نه چیزِ دیگر).

چرا: بازبینِ مستقل (۱۴۰۵/۰۹/۱۲) برای آزمودنِ ردیاب چند بازدیدِ ساختگی ساخت که با `utm_campaign=rvreview1203` علامت خورده‌اند و روی سایتِ آزمایشیِ
`/sites/rvtest/` رویداد دارند. این ردیف‌ها در گزارش‌ها آمارِ ساختگی‌اند. قاعدهٔ «به سایت‌های زنده دست نزن» آن‌ها را پاک نکرد؛ این فرمان کارِ پاک‌کردن را
به‌صورتِ کنترل‌شده انجام می‌دهد.

چه چیزی پاک می‌شود (به ترتیبِ وابستگی)
1. بازدیدکننده‌هایی که «منبعِ اولین ورود» و «منبعِ آخرین ورود»شان هر دو منبعِ `utm_campaign=<کمپین>` است؛ همراهِ نشست‌ها، رویدادها، نمونه‌های سرعت و تکه‌های ضبط‌شان.
2. رویدادهای باقی‌مانده که مسیرشان با `<پیشوند>` (پیش‌فرض `/sites/rvtest/`) شروع می‌شود (شمارندهٔ رویداد/بازدیدِ صاحبانشان دوباره حساب می‌شود).
3. ردیفِ «منبع»ِ آن کمپین اگر دیگر هیچ بازدیدکننده/نشستی به آن وصل نیست.
4. ردیفِ «صفحهٔ سایت» (`nm_insight_page`، فهرستِ صفحه‌ها در ادمین و گزارش‌ها) که مسیرش با `<پیشوند>` شروع می‌شود و پس از پاک‌کردنِ بالا دیگر هیچ رویداد یا نمونهٔ سرعتی
   به آن وصل نیست (بازبینِ دورِ ششم دید که `/sites/rvtest/` با دو بازدید در فهرستِ صفحه‌ها مانده بود).
هیچ بازدیدکننده‌ای که کاربرِ واردشده دارد (`user_id` پر است) پاک نمی‌شود؛ آن‌ها فقط گزارش می‌شوند.

اجرا: بدونِ `--apply` فقط می‌شمارد و چیزی نمی‌نویسد (dry-run)؛ با `--apply` پاک می‌کند (یک تراکنش). دوباره‌اجراپذیر است: بار دوم صفر.
  python manage.py insight_clean_review_rows                # فقط شمارش
  python manage.py insight_clean_review_rows --apply        # پاک‌کردن
"""
from django.apps import apps
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import Q

DEFAULT_CAMPAIGN = "rvreview1203"
DEFAULT_PREFIX = "/sites/rvtest/"


class Command(BaseCommand):
    """پاک‌کنندهٔ ردیف‌های آزمونِ بازبین (dry-run به‌صورتِ پیش‌فرض)."""

    help = "پاک‌کردنِ بازدیدهای ساختگیِ بازبین (utm_campaign=rvreview1203) و رویدادهای /sites/rvtest/ از nm_insight؛ بدونِ --apply فقط می‌شمارد."

    def add_arguments(self, parser):
        """گزینه‌ها: --apply، --campaign، --path-prefix."""
        parser.add_argument("--apply", action="store_true", help="واقعاً پاک کن (بدونِ آن فقط شمارش)")
        parser.add_argument("--campaign", default=DEFAULT_CAMPAIGN, help="مقدارِ utm_campaign ِ ردیف‌های آزمون (پیش‌فرض %s)" % DEFAULT_CAMPAIGN)
        parser.add_argument("--path-prefix", default=DEFAULT_PREFIX, help="پیشوندِ مسیرِ رویدادهای آزمون (پیش‌فرض %s)" % DEFAULT_PREFIX)

    def handle(self, *args, **options):
        """ردیف‌ها را می‌یابد، شمارش را چاپ می‌کند و (با --apply) پاک می‌کند؛ خروجی: دیکشنریِ شمارش (برای آزمون) از `run`."""
        campaign, prefix = (options["campaign"] or "").strip(), (options["path_prefix"] or "").strip()
        if not campaign or len(prefix) < 3 or not prefix.startswith("/"):
            raise CommandError("campaign نباید خالی باشد و path-prefix باید با «/» شروع شود و دست‌کم ۳ نویسه باشد (تا چیزِ بی‌ربط پاک نشود).")
        try:
            counts = run(campaign, prefix, apply=bool(options["apply"]))
        except LookupError:
            raise CommandError("بستهٔ nm_insight نصب نیست یا جدول‌هایش نیست.")
        verb = "پاک شد" if options["apply"] else "پاک می‌شد (dry-run؛ برای پاک‌کردن --apply بدهید)"
        self.stdout.write("ردیف‌های آزمونِ بازبین — %s:" % verb)
        for label, key in (("بازدیدکننده", "visitors"), ("نشست", "sessions"), ("رویداد", "events"), ("نمونهٔ سرعت", "perf"), ("تکهٔ ضبط", "replay"),
                           ("منبعِ کمپین", "sources"), ("صفحهٔ کاتالوگ", "pages")):
            self.stdout.write("  %-14s %d" % (label, counts[key]))
        if counts["kept_users"]:
            self.stdout.write("  (%d بازدیدکنندهٔ دارای کاربرِ واردشده دست‌نخورده ماند)" % counts["kept_users"])
        return None


def run(campaign: str, prefix: str, apply: bool = False) -> dict:
    """ردیف‌های آزمون را می‌شمارد و اگر `apply` باشد در یک تراکنش پاک می‌کند. خروجی: {visitors, sessions, events, perf, replay, sources, pages, kept_users}.

    فقط با مدل‌های `nm_insight` کار می‌کند (از `apps.get_model` تا به نسخهٔ نصب‌شده وابسته نباشد). `LookupError` اگر بسته نصب نباشد.
    """
    Source, Visitor, Session, Event = (apps.get_model("nm_insight", n) for n in ("Source", "Visitor", "Session", "Event"))
    ReplayChunk, PerfSample, Page = (apps.get_model("nm_insight", n) for n in ("ReplayChunk", "PerfSample", "Page"))
    sources = list(Source.objects.filter(utm_campaign=campaign).values_list("pk", flat=True))
    marked = Visitor.objects.filter(first_source__in=sources, last_source__in=sources) if sources else Visitor.objects.none()
    kept = marked.exclude(user_id__isnull=True)
    victims = list(marked.filter(user_id__isnull=True).values_list("pk", flat=True))
    sessions = Session.objects.filter(visitor__in=victims)
    session_ids = list(sessions.values_list("pk", flat=True))
    events = Event.objects.filter(Q(visitor__in=victims) | Q(session__in=session_ids))
    stray = Event.objects.filter(path__startswith=prefix).exclude(pk__in=events.values("pk"))
    perf = PerfSample.objects.filter(session__in=session_ids)
    replay = ReplayChunk.objects.filter(session__in=session_ids)
    counts = {"visitors": len(victims), "sessions": len(session_ids), "events": events.count() + stray.count(), "perf": perf.count(), "replay": replay.count(),
              "sources": 0, "pages": 0, "kept_users": kept.count()}
    # صفحه‌های کاتالوگِ آزمون: مسیر با پیشوند شروع شود و بعد از پاک‌کردنِ رویدادها و نمونه‌های بالا چیزی به آن‌ها وصل نماند (زیرپرسش، نه فهرستِ شناسه)
    page_ids = [p.pk for p in Page.objects.filter(path__startswith=prefix)
                if not Event.objects.filter(page=p).exclude(pk__in=events.values("pk")).exclude(pk__in=stray.values("pk")).exists()
                and not PerfSample.objects.filter(page=p).exclude(pk__in=perf.values("pk")).exists()]
    counts["pages"] = len(page_ids)
    others_use = (Visitor.objects.filter(Q(first_source__in=sources) | Q(last_source__in=sources)).exclude(pk__in=victims).exists()
                  or Session.objects.filter(source__in=sources).exclude(visitor__in=victims).exists())
    if not apply:
        counts["sources"] = 0 if others_use else len(sources)  # در dry-run: چند منبع «پاک می‌شد»
        return counts
    with transaction.atomic():
        touched_v = set(stray.values_list("visitor_id", flat=True))
        touched_s = set(stray.exclude(session__isnull=True).values_list("session_id", flat=True))
        stray.delete()
        events.delete()
        perf.delete()
        replay.delete()
        sessions.delete()
        Visitor.objects.filter(pk__in=victims).delete()
        # شمارنده‌ها برای بازدیدکننده/نشستی که فقط چند رویدادش پاک شد دوباره از روی رویدادهای باقی‌مانده حساب می‌شود
        for v in Visitor.objects.filter(pk__in=touched_v - set(victims)):
            ev = Event.objects.filter(visitor=v)
            v.events_count, v.pageviews_count = ev.count(), ev.filter(type="pageview").count()
            v.save(update_fields=["events_count", "pageviews_count"])
        for s in Session.objects.filter(pk__in=touched_s):
            ev = Event.objects.filter(session=s)
            s.events_count, s.pageviews = ev.count(), ev.filter(type="pageview").count()
            s.save(update_fields=["events_count", "pageviews"])
        if sources and not others_use:
            counts["sources"] = Source.objects.filter(pk__in=sources).delete()[0]
        Page.objects.filter(pk__in=page_ids).delete()
    return counts
