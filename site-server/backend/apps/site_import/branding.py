"""برند از روی سایت: لوگو (SVG ⇒ PNG)، پروفایلِ برند، متنِ «دانشِ برند»، شخصیتِ گفتار و کیتِ طراحی.

همه‌چیز از snapshot (واقعیتِ سایت) و در صورتِ وجود «بریف»ِ مالک (JSON اختیاری) می‌آید؛ بریف فقط قضاوت‌هایی را پر می‌کند که از روی صفحه‌ها درنمی‌آید
(مخاطب، لحن، واژه‌های نگو، تلفظ). هیچ قیمت، آمار، گواهی یا ادعایی ساخته نمی‌شود.
"""
from __future__ import annotations

import json
import logging
import os
import re
import shutil
import subprocess
from pathlib import Path

from django.conf import settings

from apps.common.fatext import fa_digits

logger = logging.getLogger(__name__)

#: واژه‌هایی که در متنِ بازاریابی ادعای بی‌پشتوانه‌اند؛ پیش‌فرضِ «نگو»ی شخصیتِ گفتار (مالک می‌تواند در بریف عوض کند)
DEFAULT_DONT_WORDS = ["بهترین", "ارزان‌ترین", "تضمین", "بی‌رقیب", "تخفیفِ ویژه", "رایگان"]
FAQ_ROUTES = (
    ("shipping_policy", re.compile(r"(ارسال|حمل|shipping|delivery)", re.I)),
    ("payment_info", re.compile(r"(پرداخت|payment|pay\b)", re.I)),
    ("return_policy", re.compile(r"(مرجوع|بازگشت|return)", re.I)),
    ("refund_policy", re.compile(r"(استرداد|refund)", re.I)),
)
LATIN_RE = re.compile(r"[A-Za-z]")


# ───────────────────────────── لوگو

def _sharp_dir() -> Path | None:
    """پوشهٔ بستهٔ node ِ sharp (همراهِ سایتِ عمومیِ NM)؛ نبود ⇒ None. با NM_SHARP_DIR می‌شود عوضش کرد."""
    cands = [os.getenv("NM_SHARP_DIR", ""), str(Path(settings.BASE_DIR).parent / "website" / "node_modules" / "sharp"), "/var/www/NM/upmarket/website/node_modules/sharp"]
    return next((Path(c) for c in cands if c and (Path(c) / "package.json").exists()), None)


_SHARP_JS = r"""
const sharp = require(process.argv[1]);
const W = parseInt(process.argv[2], 10), PAD = parseFloat(process.argv[3]);
let chunks = []; process.stdin.on('data', d => chunks.push(d));
process.stdin.on('end', async () => {
  try {
    const img = sharp(Buffer.concat(chunks), {density: 300}).resize({width: W, fit: 'inside'});
    const buf = await img.png().toBuffer();
    const m = await sharp(buf).metadata();
    const px = Math.round(Math.max(m.width, m.height) * PAD);
    const out = await sharp(buf).extend({top: px, bottom: px, left: px, right: px, background: {r: 0, g: 0, b: 0, alpha: 0}}).png().toBuffer();
    process.stdout.write(out);
  } catch (e) { console.error(String(e)); process.exit(2); }
});
"""


def svg_to_png(svg: str, width: int = 1400, pad: float = 0.06) -> bytes | None:
    """SVG را به PNG ِ شفاف تبدیل می‌کند (اول cairosvg اگر نصب بود، وگرنه sharp ِ سایتِ عمومیِ NM)؛ نشد ⇒ None (لوگو در گزارش «نیست» می‌شود)."""
    if not svg or "<svg" not in svg:
        return None
    try:
        import cairosvg  # type: ignore

        return cairosvg.svg2png(bytestring=svg.encode("utf-8"), output_width=width)
    except Exception:  # noqa: BLE001 — cairosvg اختیاری است
        pass
    sd, node = _sharp_dir(), shutil.which("node")
    if sd is None or node is None:
        return None
    try:
        r = subprocess.run([node, "-e", _SHARP_JS, str(sd), str(width), str(pad)], input=svg.encode("utf-8"), capture_output=True, timeout=90)
    except (OSError, subprocess.SubprocessError):
        return None
    if r.returncode != 0 or not r.stdout.startswith(b"\x89PNG"):
        logger.info("site_import: svg_to_png failed: %s", r.stderr[:200])
        return None
    return r.stdout


# ───────────────────────────── متن‌ها

def fa_phone(raw: str) -> str:
    """+98… ⇒ 0… (قالبِ ثبتِ تلفن در فروشگاه‌های NM)؛ غیرِ ایرانی دست‌نخورده."""
    t = re.sub(r"[^\d+]", "", raw or "")
    if t.startswith("+98"):
        return "0" + t[3:]
    if t.startswith("0098"):
        return "0" + t[4:]
    return t


def _brief(snap: dict, brief: dict | None, key: str, default=""):
    """مقدارِ بریفِ مالک برای key؛ نبود ⇒ default."""
    v = (brief or {}).get(key)
    return v if v not in (None, "", [], {}) else default


def group_lines(snap: dict) -> list[str]:
    """فهرستِ گروه‌های کالا با شمارهایی که خودِ سایت نوشته: «شیرآلات — ۱۵ خانواده، ۲۱۱ کالا»."""
    out = []
    for c in snap["categories"]:
        if c.get("depth", 0) != 0:
            continue
        stat = "، ".join(c.get("stats") or [])
        out.append(f"{c['name']}" + (f" — {stat}" if stat else f" — {fa_digits(str(c['products']))} محصول"))
    return out


def business_type(snap: dict, brief: dict | None) -> str:
    """نوعِ کسب‌وکار: بریف، وگرنه بخشِ دومِ عنوانِ صفحهٔ اصلیِ سایت (مثلاً «آبپاش، اتصالات و شیرآلاتِ آبیاری، مستقیم از تولیدکننده»)."""
    got = _brief(snap, brief, "business_type")
    if got:
        return str(got)[:100]
    parts = re.split(r"\s+[|–—\-]\s+", snap["site"].get("title") or "")
    return (parts[1] if len(parts) > 1 else snap["site"].get("lead", ""))[:100]


def strip_brand_prefix(text: str, name: str) -> str:
    """«فروشگاهِ ABAone: آبپاش…» ⇒ «آبپاش…»: پیشوندِ نامِ برند از اولِ توضیحِ سایت برداشته می‌شود.

    نامِ برند را برنامه‌های بازاریابی خودشان کنارِ جملهٔ معرفی می‌گذارند؛ اگر در خودِ جمله هم باشد، متن‌ها «ABAone: فروشگاهِ ABAone: …» می‌شوند.
    فقط وقتی برمی‌دارد که بعدش متنِ دیگری بماند؛ بقیهٔ جمله دست‌نخورده (عینِ سایت) است."""
    t = (text or "").strip()
    if not t or not name:
        return t
    cut = re.sub(rf"^(?:فروشگاه(?:\s+اینترنتی)?ِ?\s+)?{re.escape(name)}\s*[:：\-–—|،]\s*", "", t, count=1, flags=re.I).strip()
    return cut or t


def store_description(snap: dict, brief: dict | None) -> str:
    """توضیحِ فروشگاه: بریف، وگرنه توضیحِ صفحهٔ اصلی + جملهٔ معرفی + فهرستِ گروه‌های کالا (همه از سایت)."""
    got = _brief(snap, brief, "description")
    if got:
        return str(got)
    s = snap["site"]
    bits = [strip_brand_prefix(s.get("description", ""), s.get("name", ""))]
    if s.get("lead") and s["lead"] not in bits[0]:
        bits.append(s["lead"])
    groups = group_lines(snap)
    if groups:
        bits.append("گروه‌های کالا در سایت: " + "؛ ".join(groups) + ".")
    return "\n".join(b for b in bits if b)


def social_links(snap: dict) -> dict:
    """نشانیِ سایت + شبکه‌های اجتماعی و واتساپ که در خودِ سایت پیوند شده‌اند."""
    c = snap["site"]["contact"]
    out = {"website": snap["source"]["url"].rstrip("/")}
    out.update(c.get("socials") or {})
    if c.get("whatsapp"):
        out["whatsapp"] = c["whatsapp"][0]
    return out


def contact_dict(snap: dict) -> dict:
    """{phone, email, address} به قالبِ فروشگاه‌های NM (فقط چیزی که در سایت بود)."""
    c = snap["site"]["contact"]
    out = {}
    if c.get("phones"):
        out["phone"] = fa_phone(c["phones"][0])
    if c.get("emails"):
        out["email"] = c["emails"][0]
    if c.get("address"):
        out["address"] = c["address"]
    return out


def faq_policies(snap: dict) -> dict[str, str]:
    """پرسش‌وپاسخ‌های سایت را به فیلدهای سیاستِ پروفایل نگاشت می‌کند (ارسال، پرداخت، بازگشت…)؛ متنِ پاسخ عیناً از سایت."""
    out: dict[str, str] = {}
    for qa in snap["texts"]["faq"]:
        for field, rx in FAQ_ROUTES:
            if field not in out and rx.search(qa["q"]):
                out[field] = qa["a"]
    return out


def knowledge_text(snap: dict, brief: dict | None) -> str:
    """«قوانین کسب‌وکار» (دانشِ برند برای ایجنتِ فروش و نویسندهٔ محتوا): همهٔ جمله‌ها از سایت؛ هرچه نبود صریح «نامعلوم» نوشته می‌شود."""
    s, c = snap["site"], snap["site"]["contact"]
    host = snap["source"]["host"]
    out = [f"دانشِ برندِ {s['name']} — برگرفته از سایتِ {host} در {snap['source']['built_at'][:10]}؛ هر جمله از خودِ سایت است و چیزی از بیرون به آن افزوده نشده."]
    out.append(f"۱) خلاصه: {store_description(snap, brief)}")
    if s.get("headline"):
        out.append(f"۲) تیترِ صفحهٔ اصلی: «{s['headline']}»" + (f" — {s['lead']}" if s.get("lead") else ""))
    if s.get("footer_tagline"):
        out.append(f"   شعارِ پاورقیِ سایت: «{s['footer_tagline']}»")
    groups = group_lines(snap)
    if groups:
        out.append("۳) گروه‌های کالا (به‌نوشتهٔ سایت):\n" + "\n".join(f"   - {g}" for g in groups))
    if snap["texts"]["steps"]:
        out.append("۴) روندِ سفارش (به‌نوشتهٔ سایت):\n" + "\n".join(f"   {fa_digits(str(i))}. {t['title']}: {t['text']}" for i, t in enumerate(snap["texts"]["steps"][:8], 1)))
    pages = [p for p in snap["texts"].get("pages", []) if p.get("title") and p.get("description")]
    if pages:                                                    # توضیحِ خودِ سایت از هر صفحهٔ اطلاعاتی (کاربردها، همکاران، راهنما…)؛ عیناً، بدونِ افزوده
        out.append("۴ب) صفحه‌های سایت (توضیحِ خودِ سایت):\n" + "\n".join(f"   - {p['title']}: {p['description']}" for p in pages[:14]))
    if snap["texts"]["faq"]:
        out.append("۵) پرسش‌های پرتکرار (پاسخ‌ها عیناً از سایت):\n" + "\n".join(f"   پرسش: {qa['q']}\n   پاسخ: {qa['a']}" for qa in snap["texts"]["faq"][:12]))
    cl = []
    if c.get("phones"):
        cl.append("تلفن: " + fa_phone(c["phones"][0]))
    if c.get("whatsapp"):
        cl.append("واتساپ: " + c["whatsapp"][0])
    if c.get("emails"):
        cl.append("ایمیل: " + c["emails"][0])
    out.append("۶) راه‌های تماس در سایت: " + ("؛ ".join(cl) if cl else "نامعلوم"))
    out.append("۷) قاعده‌های گفت‌وگو:\n   - قیمت و موجودی را حدس نزن؛ آنچه در سایت «استعلام» است همین‌طور بگو و مشتری را به تماس/واتساپ هدایت کن.\n"
               "   - کد و سایزِ کالا را فقط از جدولِ سایزِ محصول بگو.\n   - از گواهی، استاندارد، آمار، جایزه و مقایسه با رقیب حرفی نزن مگر در همین متن آمده باشد.")
    extra = _brief(snap, brief, "business_rules_extra")
    if extra:
        out.append("۸) یادداشتِ مالک: " + str(extra))
    if snap.get("missing"):
        out.append("نامعلوم (در سایت نیست):\n" + "\n".join(f"   - {m['text']}" for m in snap["missing"]))
    return "\n\n".join(out)[:12000]


def pronunciations(snap: dict, brief: dict | None) -> dict[str, str]:
    """لایهٔ تلفظِ صدا: {«ABAone»: «اَبا وان»…} از بریف؛ بی‌بریف فقط «نامِ لاتینِ برند» با نشانِ «تأییدنشده» ثبت نمی‌شود (چیزی حدس نمی‌زنیم)."""
    got = _brief(snap, brief, "pronunciations", {})
    return {str(k): str(v) for k, v in got.items()} if isinstance(got, dict) else {}


def persona_data(snap: dict, brief: dict | None) -> dict:
    """سندِ شخصیتِ گفتار (برای ``brandchar.persona_store.save``): شعار و شرح از سایت، لحن/ارزش‌ها از بریف یا مقدارهای بی‌ادعا."""
    s = snap["site"]
    tone = _brief(snap, brief, "tone_sliders", {})
    return {
        "name": f"شخصیتِ {s['name']}", "archetype": _brief(snap, brief, "archetype", "sage"), "secondary": _brief(snap, brief, "secondary_archetype", "everyman"),
        "tagline": _brief(snap, brief, "tagline", s.get("headline", "")), "summary": _brief(snap, brief, "summary", s.get("description", "")),
        "audience": _brief(snap, brief, "target_audience", ""), "tone": tone if isinstance(tone, dict) else {},
        "values": _brief(snap, brief, "values", []), "do_words": _brief(snap, brief, "do_words", []),
        "dont_words": _brief(snap, brief, "dont_words", DEFAULT_DONT_WORDS), "catchphrases": _brief(snap, brief, "catchphrases", [s["headline"]] if s.get("headline") else []),
        "emoji": _brief(snap, brief, "emoji", "none"), "address": _brief(snap, brief, "address_style", "shoma"),
        "greeting": _brief(snap, brief, "greeting", ""), "signoff": _brief(snap, brief, "signoff", ""), "sample_lines": _brief(snap, brief, "sample_lines", []),
    }


def profile_fields(snap: dict, brief: dict | None) -> dict:
    """فیلدهای StoreProfile: لحن، سبکِ محتوا، ترجیح‌های دیداری، سیاست‌ها (از پرسش‌وپاسخِ سایت) و «قوانین کسب‌وکار»."""
    s = snap["site"]
    col = s["colors"]
    fields = {
        "brand_voice": _brief(snap, brief, "brand_voice", ""), "tone": _brief(snap, brief, "tone", ""), "content_style": _brief(snap, brief, "content_style", ""),
        "visual_preferences": {
            "palette": col.get("palette", []), "font": _brief(snap, brief, "font", "Vazirmatn"),
            "style": _brief(snap, brief, "visual_style", "رنگ‌ها و لوگوی خودِ سایت؛ بدونِ متنِ داخلِ تصویرِ تولیدشده (متن را قالب می‌گذارد)"),
            "logo": _brief(snap, brief, "logo_note", "لوگوی خودِ سایت؛ نباید با هوش مصنوعی بازسازی شود"),
            "avoid": _brief(snap, brief, "avoid", ["مقایسه با رقیب", "ادعای بی‌منبع", "قیمتِ حدسی"]),
        },
        "business_rules": knowledge_text(snap, brief),
        "pronunciations": pronunciations(snap, brief),
    }
    fields.update(faq_policies(snap))
    return {k: v for k, v in fields.items() if v not in ("", None, {}, [])}


def photo_kit(snap: dict, brief: dict | None) -> dict:
    """سبکِ برندِ ادیتورِ عکس: رنگ‌های لوگو/سایت، فونتِ تیتر و متن (از فونت‌های ثبت‌شدهٔ NM)."""
    from apps.photoedit import fontreg

    css = " ".join(snap["site"].get("css_color_vars", {}).keys())
    heading = _brief(snap, brief, "heading_font", "estedad" if fontreg.known("estedad") else "vazirmatn")
    body = _brief(snap, brief, "body_font", "vazirmatn")
    _ = css
    return {"colors": snap["site"]["colors"].get("palette", [])[:5], "heading_font": heading, "body_font": body, "logo": {"mode": "store", "asset": None, "position": "top_center", "size": 0.14},
            "tone": _brief(snap, brief, "tone", "")[:200]}


def load_brief(path: str | Path | None) -> dict:
    """بریفِ مالک (JSON اختیاری) را می‌خواند؛ نبود/خراب ⇒ {}."""
    if not path:
        return {}
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}
