"""خودکارها (۱۴۰۵/۰۸/۲۱): شب می‌روم خانه و سرورِ پردازش را روشن می‌کنم؛ همه‌چیز خودش انجام شود.

  * به‌روزرسانیِ خودکار — بستهٔ کدِ سایت از عاملِ گره تازه‌تر است و گره بی‌کار است ⇒ سایت خودش دستورِ «update» را می‌فرستد
    (تنظیم: ComputeSettings.auto_update، پیش‌فرض روشن). تا انجامِ به‌روزرسانی کارِ تازه‌ای به گره داده نمی‌شود
    (`should_withhold`)، وگرنه صفِ پر هیچ‌وقت گره را بی‌کار نمی‌گذاشت. حداکثر ۳ تلاش برای هر بسته؛ بعد از آن گره دوباره کار می‌گیرد.
  * آزمونِ خودکار — پس از هر نسخهٔ تازهٔ عامل (همین جا در heartbeat)، هر شب (ساعتِ تنظیم‌شده، وقتِ تهران)، با دکمه، و **هر بار که
    سرورِ پردازش بعد از یک قطعیِ واقعی (≥ ۱۰ دقیقه) دوباره روشن شد** (`note_presence`) ⇒ هر ویژگیِ وابسته به گره بی‌دست‌زدنِ ما سنجیده می‌شود.
  * `tick()` هر دقیقه از `tasks.maintenance` صدا زده می‌شود.
"""
# ── نقشهٔ فایل (خودکار؛ با تغییرِ ساختار به‌روز کنید) ──
# اجزای اصلی: code_key، node_idle، update_wanted، send_update، should_withhold، on_heartbeat، note_presence، nightly_due
# و 2 مورد دیگر
# وابسته به: compute.commands، compute.models، compute.selftests، compute.selftests.runner، compute.selftests.scope،
# compute.services، compute.updates
# توسط: compute.api، compute.readiness، compute.services، compute.tasks، compute.tonight، compute.views_platform،
# multiangle.services
# آزمون‌ها: compute.selftests.runner، compute.tests_audit_queue، compute.tests_e2e_node، compute.tests_gaps_goal و 4
# مورد دیگر
from __future__ import annotations

import json
import logging
import os
import time
from datetime import timedelta
from pathlib import Path

from django.conf import settings
from django.utils import timezone

from . import commands as C
from . import services as SV
from . import updates as U
from .models import ComputeJob, ComputeNode, ComputeSettings, NodeAuto

logger = logging.getLogger(__name__)

MAX_AUTO_TRIES = 3
RETRY_SOON = timedelta(minutes=3)         # گره همان دستور را «تمام شد» گفته و هنوز قدیمی است (خطش قطع بوده) ⇒ لازم نیست بیست دقیقه بی‌کار بماند
RETRY_AFTER = timedelta(minutes=20)       # دستور رفته ولی گره هنوز قدیمی است ⇒ بعد از این‌قدر یک تلاشِ تازه
BACKGROUND_KINDS = ("ollama.pull", "node.models")


def code_key(caps: dict) -> str:
    """شناسهٔ نسخهٔ کدِ عاملِ گره از توانمندی‌ها (رشتهٔ خالی در نبود).
    ورودی: caps: dict؛ خروجی: str.
    """
    code = caps.get("code") if isinstance(caps.get("code"), dict) else {}
    return "%s|%s" % (caps.get("agent") or "", str(code.get("id") or "")[:16])


def node_idle(node) -> bool:
    """کاری که گره را مشغول نگه می‌دارد نیست (دانلودِ پس‌زمینه، که بعد از ری‌استارت ادامه پیدا می‌کند، حساب نمی‌شود).

    کارِ ساخته‌شده‌ای که فقط فایلش در راه است هم حساب نمی‌شود: صفِ فرستادن روی دیسکِ گره است و بعد از ری‌استارت از همان‌جا ادامه
    می‌دهد. ۱۴۰۵/۱۰/۱۰: روی خطِ ۱۶ کیلوبایتی چهار فایل در راه بود؛ گره نه به‌روز می‌شد و نه کارِ تازه می‌گرفت."""
    return not ComputeJob.objects.filter(node=node, state__in=[ComputeJob.State.CLAIMED, ComputeJob.State.RUNNING]).exclude(
        kind__in=BACKGROUND_KINDS).exclude(uid__in=SV.outbox_uids(node)).exists()


def update_wanted(node, cfg=None) -> tuple[bool, str]:
    """سایت باید برای این گره «به‌روزرسانیِ خودکار» بفرستد (یا تا آن موقع کار ندهد)؟ (بله/خیر، علت)"""
    cfg = cfg or ComputeSettings.get()
    if not cfg.auto_update:
        return False, "به‌روزرسانیِ خودکار خاموش است"
    caps = node.capabilities or {}
    if not caps.get("agent"):
        return False, "عاملِ گره هنوز نسخه‌اش را نگفته است"
    latest = U.latest()
    if not latest.get("id") or not U.update_state(caps, latest).get("update_waiting"):
        return False, "گره با بستهٔ سایت یکی است"
    if not C.supported(node) or "update" not in (caps.get("commands") or []):
        return False, "عاملِ گره دستورِ به‌روزرسانی را نمی‌شناسد (با START.bat خودش به‌روز می‌شود)"
    auto = NodeAuto.of(node)
    tries = auto.update_tries if auto.update_pkg == latest["id"] else 0
    if tries >= MAX_AUTO_TRIES:
        return False, "سه تلاشِ خودکار برای این بسته انجام شد و گره هنوز قدیمی است؛ دستی بررسی کنید"
    return True, ""


def send_update(node, force: bool = False) -> dict | None:
    """اگر لازم و ممکن است دستورِ update را می‌فرستد؛ برمی‌گرداند آخرین دستور یا None."""
    cfg = ComputeSettings.get()
    wanted, why = update_wanted(node, cfg)
    if not wanted or not node.online or not node_idle(node):
        return None
    latest = U.latest()
    auto = NodeAuto.of(node)
    now = timezone.now()
    last = C.state(node).get("last") or {}
    ended = last.get("action") == "update" and last.get("state") == "done"
    if auto.update_pkg == latest["id"] and auto.update_last_at and not force \
            and now - auto.update_last_at < (RETRY_SOON if ended else RETRY_AFTER):
        return None                                      # دستورِ قبلی هنوز در جریان است یا تازه رفته
    try:
        last = C.request(node, "update", "به‌روزرسانیِ خودکار")
    except C.CommandError as exc:
        logger.info("autopilot: update of %s not sent: %s", node.name, exc)
        return None
    caps = node.capabilities or {}
    if auto.update_pkg != latest["id"]:
        auto.update_pkg, auto.update_tries = latest["id"], 0
    auto.update_tries += 1
    auto.update_last_at = now
    auto.update_note = ("v%s ⇒ v%s (تلاش %d)" % (caps.get("agent") or "?", latest.get("version") or "?", auto.update_tries))[:300]
    auto.save()
    logger.info("autopilot: update command sent to %s (%s)", node.name, auto.update_note)
    return last


def should_withhold(node) -> bool:
    """از `services.claim`: بستهٔ تازه‌تر هست و به‌روزرسانیِ خودکار روشن است ⇒ به این گره کارِ تازه نمی‌دهیم تا خودش را به‌روز کند.
    (گره‌ای که کارِ در حال اجرا دارد همین‌طور تا پایانِ کار منتظر می‌ماند؛ همان لحظه که بی‌کار شد دستور می‌رود.)"""
    wanted, _why = update_wanted(node)
    if not wanted:
        return False
    if node_idle(node):
        send_update(node)
    return True


# ───────────────────────────── آزمونِ خودکار

def on_heartbeat(node, step: bool = True) -> None:
    """نسخهٔ تازهٔ عامل (یا کد) دیده شد ⇒ آزمونِ کامل. ارزان: فقط وقتی کلید عوض شده کاری می‌کند.

    step=False (از api.heartbeat): کارهای آزمون همین‌جا ساخته نمی‌شوند؛ tick ِ دقیقه‌ای می‌سازد. وگرنه اولین پیامِ گره پس از هر
    به‌روزرسانی بیش از یک دقیقه بی‌جواب می‌ماند، گره «سایت در دسترس نیست» می‌دید و یک کارگرِ سایت هم گیر می‌کرد.

    دو قاعدهٔ مهم (سناریوی مالک: گره با نسخهٔ قدیمی روشن می‌شود و چند ثانیه بعد با نسخهٔ تازه برمی‌گردد):
      * تا وقتی به‌روزرسانیِ خودکار در راه است برای عاملِ قدیمی اجرا ساخته نمی‌شود (کلید «دیده‌شده» هم ثبت نمی‌شود)؛ آزمون برای
        نسخهٔ تازه ساخته می‌شود، نه گزارشی پر از «رد» برای نسخه‌ای که همین الان کنار می‌رود.
      * اجرای در جریانِ نسخهٔ پیشین (دستی/شبانه) با آمدنِ نسخهٔ تازه متوقف و جایگزین می‌شود — مگر اینکه خودِ همان اجرا دستورِ
        به‌روزرسانی را فرستاده باشد و منتظرِ برگشتِ عامل باشد (آن را خودش تمام می‌کند؛ اجرای نسخهٔ تازه پس از آن می‌آید)."""
    caps = node.capabilities or {}
    key = code_key(caps)
    if not caps.get("agent"):
        return
    auto = NodeAuto.of(node)
    if auto.last_selftest_key == key:
        return
    if ComputeSettings.get().auto_selftest:
        from .selftests import runner

        if update_wanted(node)[0]:
            return                                       # به‌روزرسانی در راه است؛ برای نسخهٔ تازه آزمون می‌سازیم
        old = runner.active_run(node)
        if old is not None and runner.run_outdated(old, caps) and runner.update_in_flight(old):
            return                                       # آن اجرا خودش تمام می‌شود؛ heartbeatِ بعدی اجرای تازه را می‌سازد
        auto.last_selftest_key = key
        auto.save(update_fields=["last_selftest_key", "updated_at"])
        runner.start_run(node, "version", step=step)     # اجرای قدیمیِ همین گره (اگر هست) داخلش متوقف می‌شود
        return
    auto.last_selftest_key = key
    auto.save(update_fields=["last_selftest_key", "updated_at"])


ONLINE_GAP = 600                  # ثانیه: قطعیِ کوتاه‌تر «روشن‌شدن» حساب نمی‌شود (قطعِ لحظه‌ایِ خط)


def _presence_path() -> Path:
    """مسیرِ فایلِ ذخیرهٔ وضعِ آنلاین‌بودنِ گره‌ها (node-online-state.json).
    خروجی: Path.
    برمی‌گرداند: Path (settings.NM_DATA_DIR) / 'node-online-state.json'
    """
    return Path(settings.NM_DATA_DIR) / "node-online-state.json"


def note_presence(node, now_ts: float | None = None) -> bool:
    """حضورِ گره را در فایلِ کوچکی نگه می‌دارد؛ ⇒ True وقتی همین الان بعد از قطعیِ ≥ ONLINE_GAP دوباره روشن شده (یک بار برای هر قطعی).
    اولین بار که گره دیده می‌شود، «از کِی قطع بود» را از last_seen می‌خواند (روزی که سایت به‌روز شد و گره از دیروز خاموش بود هم می‌شمارد)."""
    now_ts = now_ts if now_ts is not None else time.time()
    path = _presence_path()
    try:
        st = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        st = {}
    key = str(node.pk)
    rec = st.get(key) or {}
    online = bool(node.online)
    fire = False
    if online:
        if rec.get("online") is False and now_ts - float(rec.get("since", now_ts)) >= ONLINE_GAP:
            fire = True
        if rec.get("online") is not True:
            rec = {"online": True, "since": now_ts}
    elif rec.get("online") is not False:
        seen = node.last_seen.timestamp() if node.last_seen else now_ts
        rec = {"online": False, "since": min(now_ts, seen)}
    if st.get(key) != rec:
        st[key] = rec
        tmp = path.with_suffix(".tmp")
        try:
            tmp.write_text(json.dumps(st), encoding="utf-8")
            os.replace(tmp, path)
        except OSError:
            logger.warning("autopilot: could not write the presence state")
    return fire


def nightly_due(node, cfg, now=None) -> str:
    """تاریخِ امروزِ تهران اگر آزمونِ شبانه باید الان بسته شود، وگرنه ''."""
    if not cfg.nightly_selftest:
        return ""
    t = SV.tehran_now(now)
    today = t.strftime("%Y-%m-%d")
    try:
        hh, mm = cfg.nightly_time.split(":")
        due = t.hour * 60 + t.minute >= int(hh) * 60 + int(mm)
    except ValueError:
        due = False
    return today if due and NodeAuto.of(node).last_nightly != today else ""


def tick(now=None) -> dict:
    """هر دقیقه: به‌روزرسانیِ گره‌های بی‌کار، آزمونِ شبانه، و جلو بردنِ آزمون‌های در جریان."""
    from .selftests import runner, scope

    cfg = ComputeSettings.get()
    out = {"updates": 0, "nightly": 0, "online": 0}
    for node in ComputeNode.objects.filter(enabled=True):
        try:
            came_online = note_presence(node)
        except Exception:  # noqa: BLE001
            came_online = False
        if not node.online:
            continue
        try:
            if came_online and cfg.auto_selftest and (node.capabilities or {}).get("agent") and not update_wanted(node, cfg)[0]:
                runner.start_run(node, "online")             # روشن شد ⇒ همهٔ قابلیت‌های وابسته به گره خودکار سنجیده می‌شود (اجرای در جریان بود ⇒ همان)
                out["online"] += 1
            if send_update(node):
                out["updates"] += 1
            today = nightly_due(node, cfg, now)
            if today and update_wanted(node, cfg)[0]:
                today = ""                                # اول به‌روزرسانی؛ شبانه همان روز بعد از آن اجرا می‌شود (روزش مصرف نمی‌شود)
            if today:
                auto = NodeAuto.of(node)
                auto.last_nightly = today
                auto.save(update_fields=["last_nightly", "updated_at"])
                if scope.full_run_exists(node, scope.NIGHTLY_SKIP_H, now):
                    out["nightly_skipped"] = out.get("nightly_skipped", 0) + 1       # سقفِ «یک اجرای کامل در روز»: امروز همین حالا کاملی بوده
                else:
                    runner.start_run(node, "nightly")
                    out["nightly"] += 1
        except Exception:  # noqa: BLE001 — خطای یک گره بقیه را نمی‌خواباند
            logger.exception("autopilot: node %s failed", node.name)
    out.update(runner.advance_all())
    return out


def status_of(node) -> dict:
    """برای پنل: وضعیتِ خودکارهای یک گره."""
    cfg = ComputeSettings.get()
    wanted, why = update_wanted(node, cfg)
    auto = NodeAuto.of(node)
    latest = U.latest()
    return {"auto_update": cfg.auto_update, "update_wanted": wanted, "update_note": why or auto.update_note,
            "update_tries": auto.update_tries if auto.update_pkg == latest.get("id") else 0, "update_last_at": auto.update_last_at,
            "latest_version": latest.get("version"), "node_version": (node.capabilities or {}).get("agent"),
            "withholding": bool(wanted and node.online)}
