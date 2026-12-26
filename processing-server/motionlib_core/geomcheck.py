"""مقایسهٔ هندسیِ خروجی با مدلِ منبع: رأس‌های پوست‌دار (skinned) پس از بازخوانیِ فایل باید همان‌جا باشند که در مدلِ منبع‌اند.

چرا: پیش‌تر اعتبارسنج فقط نامِ استخوان، تعدادِ مثلث و «قد» را می‌دید و خروجیِ رُبلاکسی که مش و اسکلتش در دو فضای جدا بودند
(خوابیده و هنگامِ پخش ×۱۰۰ بزرگ‌تر) «درست» اعلام می‌شد. این‌جا خودِ مختصاتِ رأس‌ها در ژستِ استراحت و در چند فریمِ حرکت سنجیده می‌شود.

ترتیبِ رأس‌ها در قالب‌ها فرق دارد (glTF رأس‌ها را سرِ درزها دو تا می‌کند)، پس اول در ژستِ استراحت هر رأسِ منبع به رأس‌های هم‌جای خروجی جفت
می‌شود و همان جفت‌ها در فریم‌های حرکت مقایسه می‌شوند. فقط numpy؛ بی Blender هم آزموده می‌شود.

سه سنجهٔ مستقل از مرجع هم هست، چون اگر خودِ مرجع عیبِ خروجی را داشته باشد مقایسه چیزی نمی‌بیند (پوستِ لگن که در مبدأ جا می‌ماند همین‌طور رد شد):
«پارگی» (torn: یالِ مش که هنگامِ حرکت خیلی کش می‌آید)، «جاماندن» (رأسی که از بدن دور می‌افتد) و چرخشِ تک‌تکِ استخوان‌ها (compare_bones).

نمادهای اصلی: TOL، TOL_R15_SOURCE، TOL_TORN، TOL_BONE_DEG، compare، torn، compare_bones، compare_colors، fail_text.
"""
from __future__ import annotations

import numpy as np

from . import quat as Q

#: حدِ خطا بر حسبِ درصدِ قدِ مدل — بازخوانیِ همان اسکلت باید عملاً بی‌خطا باشد
TOL = {"rest_max": 1.0, "pose_p95": 1.0, "pose_max": 3.0}
#: حدِ خطای R15 در برابرِ مدلِ منبع هنگامِ حرکت: R15 ترقوه/گردن/پنجه و سه مهرهٔ جدا ندارد (کلِ بالاتنه از کمر خم می‌شود) و رانها را در فاصلهٔ
#: خودِ مدل نگه می‌دارد؛ پس چند درصد اختلاف ذاتی است. ژستِ استراحت باز هم باید دقیق باشد. مقدارها از ۱۲ مدلِ کتابخانه × ۴ تا ۸ حرکت (غلت، دو، نشستن):
#: کلِ بدن تا ۲۱٪. part_pct هر قطعه را جدا می‌سنجد (part_errors): خروجیِ سالم در دست و پا تا ۱۲٪، سر (با گردن یکی شده) تا ۳۶٪ و بالاتنه (سه مهره در یکی) تا ۵۷٪.
TOL_R15_SOURCE = {"rest_max": 1.0, "pose_p95": 25.0, "pose_max": 30.0, "part_pct": {"*": 25.0, "Head": 50.0, "UpperTorso": 75.0}}
#: پارگی: بیش از max_edges یال که از edge_pct ِ قد بیشتر کش آمده‌اند، یا یک یال بیش از one_edge_pct؛ رأسی که از وسطِ بدن بیش از far_ratio برابرِ شعاعِ
#: استراحت دور شود «جامانده» است. سالم: حداکثر ۶ یال و ۱۲٫۷٪ (غلت‌زدنِ astronaut)؛ عیبِ واقعیِ لگنِ جامانده: ۹۰ تا ۱۳۷ یال و ده‌ها درصد.
TOL_TORN = {"edge_pct": 10.0, "max_edges": 24, "one_edge_pct": 30.0, "far_ratio": 1.6}
#: بیشترین اختلافِ چرخشِ هر استخوان با مدلِ منبع در طولِ حرکت (درجه)
TOL_BONE_DEG = 3.0
#: بیشترین اختلافِ رنگِ پایهٔ هر ماده (خطی، ۰ تا ۱)
TOL_COLOR = 0.04


def _pick(n, k):
    """حداکثر k نمایهٔ یکنواخت از ۰…n−۱. خروجی: آرایهٔ int."""
    return np.unique(np.linspace(0, n - 1, min(n, k)).astype(np.int64))


def _nearest(a, b, chunk=64):
    """فاصلهٔ هر نقطهٔ a تا نزدیک‌ترین نقطهٔ b (تکه‌تکه تا حافظه کم بماند). خروجی: آرایهٔ (len(a),)."""
    out = np.empty(len(a))
    b = b.astype(np.float32)
    for s in range(0, len(a), chunk):
        d = a[s:s + chunk, None, :].astype(np.float32) - b[None]
        out[s:s + chunk] = np.sqrt((d * d).sum(-1).min(1))
    return out


def compare(ref, got, tol=None, samples=1200, max_pairs=24):
    """رأس‌های خروجی را با منبع می‌سنجد.

    ورودی: ref و got = {"rest": (N،۳)، "poses": [(N،۳) …]} در یک فضا و یک مقیاس (ترتیب و تعدادِ رأسِ دو طرف می‌تواند فرق کند)؛
    ref["parts"] (اختیاری، آرایهٔ N نامِ قطعهٔ بدن) ⇒ اگر tol["part_pct"] هم باشد هر قطعه جدا سنجیده می‌شود (part_errors)، چون خطای یک سر یا ساق در
    صدکِ کلِ بدن گم می‌شود. tol حدِ خطا (درصدِ قد؛ پیش‌فرض TOL). خروجی: dict(ok، rest_max_pct، pose_p95_pct، pose_max_pct، size_ref، size_got، reasons، parts_pct). بی اثرِ جانبی.
    """
    tol = dict(TOL, **(tol or {}))
    R, G = np.asarray(ref["rest"], dtype=np.float64), np.asarray(got["rest"], dtype=np.float64)
    out = {"ok": False, "reasons": [], "tolerance": tol}
    if not len(R) or not len(G):
        out["reasons"].append("empty")
        return out
    size = R.max(0) - R.min(0)
    H = max(float(size[2]), 1e-9)
    out["size_ref"] = [round(float(x), 3) for x in size]
    out["size_got"] = [round(float(x), 3) for x in G.max(0) - G.min(0)]
    if not (np.isfinite(R).all() and np.isfinite(G).all()):
        out["reasons"].append("not_finite")
        return out
    ri, gi = _pick(len(R), samples), _pick(len(G), samples)
    out["rest_max_pct"] = round(100.0 * float(max(_nearest(R[ri], G).max(), _nearest(G[gi], R).max())) / H, 3)
    if out["rest_max_pct"] > tol["rest_max"]:
        out["reasons"].append("rest")
    if len(ref["poses"]) != len(got["poses"]):
        out["reasons"].append("missing_motion")
    # جفت‌کردن در ژستِ استراحت؛ رأس‌های هم‌جا (درزِ UV یا دو لایهٔ لباس) همه نامزدند و بهترینشان حساب می‌شود
    pairs = []
    G32 = G.astype(np.float32)
    for i in ri:
        d = np.sqrt(((G32 - R[i].astype(np.float32)) ** 2).sum(1))
        c = np.nonzero(d <= d.min() + 1e-3 * H)[0]
        pairs.append(c[np.argsort(d[c], kind="stable")][:max_pairs])
    errs, moved = [], []
    for a, b in zip(ref["poses"], got["poses"]):
        a, b = np.asarray(a, dtype=np.float64), np.asarray(b, dtype=np.float64)
        if len(a) != len(R) or len(b) != len(G):
            out["reasons"].append("vertex_count")
            return out
        row, near = [], []
        for i, c in zip(ri, pairs):
            d = np.linalg.norm(b[c] - a[i], axis=1)
            k = int(d.argmin())
            row.append(float(d[k]))
            near.append(b[c[k]])
        errs.append(row)
        moved.append((a[ri], np.asarray(near)))
    if errs:
        e = 100.0 * np.asarray(errs) / H
        if not np.isfinite(e).all():
            out["reasons"].append("not_finite")
            return out
        out["pose_p95_pct"] = round(float(np.percentile(e, 95, axis=1).max()), 3)      # بدترین فریم، نه میانگینِ فریم‌ها
        out["pose_max_pct"] = round(float(e.max()), 3)
        out["frames_checked"] = len(errs)
        if out["pose_p95_pct"] > tol["pose_p95"] or out["pose_max_pct"] > tol["pose_max"]:
            out["reasons"].append("pose")
        if ref.get("parts") is not None and tol.get("part_pct"):
            out["parts_pct"] = part_errors(R[ri], moved, np.asarray(ref["parts"])[ri])
            out["bad_parts"] = sorted(k for k, v in out["parts_pct"].items() if v > tol["part_pct"].get(k, tol["part_pct"]["*"]))
            if out["bad_parts"]:
                out["reasons"].append("part")
    out["ok"] = not out["reasons"]
    return out


def part_errors(rest, moved, parts, least=8):
    """خطای شکلِ هر قطعهٔ بدن، بی‌توجه به جابه‌جاییِ خودِ قطعه: ۰ یعنی قطعه درست همان چرخشِ منبع را دارد و ۱۰۰ یعنی حدودِ ۶۰ درجه اشتباه است.

    ورودی: rest (N،۳)، moved [(رأس‌های منبع، رأس‌های خروجی)] در هر فریم، parts (N نام؛ "" = نادیده). قطعهٔ کمتر از least رأس سنجیده نمی‌شود.
    خروجی: {نامِ قطعه: درصدِ شعاعِ خودش در بدترین فریم}."""
    out = {}
    for name in np.unique(parts):
        m = parts == name
        if not name or int(m.sum()) < least:
            continue
        r = float(np.sqrt(((rest[m] - rest[m].mean(0)) ** 2).sum(1).mean()))
        if r < 1e-9:
            continue
        worst = max(float(np.sqrt((((b[m] - b[m].mean(0)) - (a[m] - a[m].mean(0))) ** 2).sum(1).mean())) for a, b in moved)
        out[str(name)] = round(100.0 * worst / r, 1)
    return out


def torn(rest, poses, edges, tol=None):
    """آیا مش هنگامِ حرکت پاره یا تکه‌ای از آن جا می‌ماند؟ هیچ مرجعی نمی‌خواهد؛ فقط خودِ فایل با ژستِ استراحتِ خودش سنجیده می‌شود.

    ورودی: rest (N،۳)، poses [(N،۳) …]، edges (E،۲) نمایهٔ رأس‌ها، tol (پیش‌فرض TOL_TORN). خروجی: dict(ok، reasons، edges = بیشترین یالِ پاره در
    یک فریم، stretch_pct = بیشترین کش‌آمدنِ یک یال (درصدِ قد)، far = دورترین رأس نسبت به شعاعِ استراحت). بی اثرِ جانبی."""
    tol = dict(TOL_TORN, **(tol or {}))
    rest = np.asarray(rest, dtype=np.float64)
    out = {"ok": True, "reasons": [], "edges": 0, "stretch_pct": 0.0, "far": 0.0}
    if not len(rest) or not poses:
        return out
    H = max(float(rest[:, 2].max() - rest[:, 2].min()), 1e-9)
    edges = np.asarray(edges, dtype=np.int64).reshape(-1, 2)
    length = np.linalg.norm(rest[edges[:, 0]] - rest[edges[:, 1]], axis=1)
    radius = max(float(np.linalg.norm(rest - np.median(rest, axis=0), axis=1).max()), 1e-9)
    for p in poses:
        p = np.asarray(p, dtype=np.float64)
        grow = 100.0 * (np.linalg.norm(p[edges[:, 0]] - p[edges[:, 1]], axis=1) - length) / H
        if len(grow):
            out["edges"] = max(out["edges"], int((grow > tol["edge_pct"]).sum()))
            out["stretch_pct"] = max(out["stretch_pct"], round(float(grow.max()), 2))
        out["far"] = max(out["far"], round(float(np.linalg.norm(p - np.median(p, axis=0), axis=1).max()) / radius, 3))
    if out["edges"] > tol["max_edges"] or out["stretch_pct"] > tol["one_edge_pct"]:
        out["reasons"].append("torn")
    if out["far"] > tol["far_ratio"]:
        out["reasons"].append("left_behind")
    out["ok"] = not out["reasons"]
    return out


def compare_bones(ref, got, tol_deg=TOL_BONE_DEG):
    """چرخشِ هر استخوان در طولِ حرکت را با منبع می‌سنجد (نسبت به فریمِ اولِ خودش، پس فرقِ ژستِ استراحت یا محورِ استخوان اثری ندارد).

    چرا: استخوانی که حرکتش در فایل نیامده (سر، ساق، ستونِ فقرات) با والدش می‌رود و جای رأس‌هایش فقط چند درصد عوض می‌شود.
    ورودی: ref و got = [{نقش: آرایهٔ (f،۴) چرخشِ جهانی} برای هر حرکت]؛ tol_deg عدد یا {نقش: حد، "*": حد}. خروجی: dict(ok، reasons، max_deg {نقش: درجه}، bad)."""
    lim = tol_deg if isinstance(tol_deg, dict) else {"*": tol_deg}
    worst = {}
    for a, b in zip(ref, got):
        for role in a:
            if role not in b or len(a[role]) != len(b[role]):
                worst[role] = 180.0
                continue
            ra, rb = (Q.mul(np.asarray(x, dtype=np.float64), Q.conj(np.asarray(x, dtype=np.float64)[:1])) for x in (a[role], b[role]))
            worst[role] = max(worst.get(role, 0.0), round(float(np.degrees(np.max(Q.angle_between(ra, rb)))), 2))
    bad = sorted(k for k, v in worst.items() if v > lim.get(k, lim["*"]))
    return {"ok": not bad, "reasons": ["bones"] if bad else [], "max_deg": worst, "bad": bad}


def compare_colors(ref, got, tol=TOL_COLOR):
    """رنگِ پایهٔ مواد را می‌سنجد. ورودی: {نامِ ماده: (r، g، b، بافت دارد؟)} ِ منبع و فایل. خروجی: dict(ok، reasons، bad). ماده‌ای که در فایل نیست «بد» است."""
    bad = [n for n, c in ref.items() if n not in got or bool(c[3]) != bool(got[n][3]) or max(abs(float(x) - float(y)) for x, y in zip(c[:3], got[n][:3])) > tol]
    return {"ok": not bad, "reasons": ["color"] if bad else [], "bad": sorted(bad)}


def fail_text(name, geo):
    """متنِ فارسیِ خطای هندسه برای کاربر. ورودی: نامِ فایل، خروجیِ compare. خروجی: str."""
    why = {"rest": "شکل/اندازه/جهتِ مدل در ژستِ استراحت با مدلِ منبع نمی‌خواند", "pose": "هنگامِ پخشِ حرکت، پوست از مدلِ منبع دور می‌شود",
           "missing_motion": "همهٔ حرکت‌ها در فایل پیدا نشد", "empty": "فایل مش ندارد", "not_finite": "مختصاتِ نامعتبر دارد", "vertex_count": "تعدادِ رأس‌ها ثابت نیست",
           "torn": "هنگامِ حرکت پوستِ مدل پاره می‌شود و کش می‌آید", "left_behind": "بخشی از بدن هنگامِ حرکت جا می‌ماند",
           "part": "بعضی قطعه‌های بدن در جهتِ درست نیستند", "bones": "حرکتِ بعضی استخوان‌ها (مثلِ سر، پا یا ستونِ فقرات) در فایل نیامده یا فرق دارد",
           "color": "رنگِ بعضی قسمت‌ها با مدلِ اصلی فرق دارد"}
    parts = [why.get(r, r) for r in geo.get("reasons", [])] or ["بازخوانی ناموفق بود"]
    return "خروجیِ «%s» خراب بود و تحویل داده نشد: %s." % (name, "؛ ".join(parts))
