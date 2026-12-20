"""دریافتِ منبع‌های حرکت و مدل (فقط مجوزهای تجاریِ آزاد) روی سرورِ پردازش — اجرای یک‌باره و ازسرگیر.

منبع‌ها (همه با مجوزِ بررسی‌شده؛ شناسنامهٔ کامل در backend/apps/motionlib/sources.py):
  * CMU Graphics Lab Motion Capture (تبدیلِ BVHِ Bruce Hahne): «free for use in research and commercial projects worldwide».
  * 100STYLE (Mason, Starke, Komura) — CC BY 4.0 — فقط چند سبکِ گزیده با خواندنِ بخشی از zip (HTTP Range).
  * Quaternius (از Poly Pizza) — CC0 1.0 — شخصیت‌های انیمیت‌شده. Quaternius Universal Animation Library (Standard) — CC0.
خروجی: <root>/src/<منبع>/… ؛ گزارش در <root>/src/fetch.json. با --only cmu|100style|models|ual می‌شود بخشی را اجرا کرد.
"""
import concurrent.futures as cf
import io
import json
import os
import re
import sys
import time
import zipfile

import requests

ROOT = os.environ.get("NM_MOTIONLIB_ROOT", r"C:\NM-Server\node-data\motionlib")
SRC = os.path.join(ROOT, "src")
UA = {"User-Agent": "Mozilla/5.0 (NM-motionlib asset fetch)"}
CMU_RAW = "https://raw.githubusercontent.com/una-dinosauria/cmu-mocap/master/"


def get(url, **kw):
    """GET با تلاشِ دوباره (۴ بار) و مهلت."""
    last = None
    headers = dict(UA, **kw.pop("headers", {}))
    tmo = kw.pop("timeout", 90)
    for i in range(4):
        try:
            r = requests.get(url, headers=headers, timeout=tmo, **kw)
            if r.status_code == 200 or r.status_code == 206:
                return r
            last = RuntimeError("HTTP %s" % r.status_code)
        except Exception as e:  # noqa: BLE001
            last = e
        time.sleep(2 + 3 * i)
    raise last


# ───────────────────────── CMU

CMU_RULES = [   # (دسته، regex روی توضیح، سقف)
    ("walk", r"^(walk|walk forward|slow walk|fast walk|casual walk|walk, turn|walk and turn|walking)$|^(happy|sad|sneaky|proud)\w* walk|walk forward", 14),
    ("run", r"^(run|jog|run/jog|run, turn|running)", 8),
    ("jump", r"^(jump|hop|leap|jump forward|jump up|forward jump|jumping)", 8),
    ("gesture", r"direct traffic|wave|point", 8),
    ("talk", r"explain with hand gestures|conversation|talking|answering|dialing", 8),
    ("emotion", r"^(laugh|laughing|very happy|happy|sad|angry|arguing|quarrel)|\bangry hand|HappyGoLuck|SadWalk", 12),
    ("idle", r"^(stand|standing|wait for bus|look around|stretching|stretch$|thinker)", 8),
    ("sit", r"sit on|^medium sit|^high sit|^low sit|sitting", 8),
    ("dance", r"^dance|salsa|charleston|indian dance|breakdance|michael jackson|modern dance", 14),
    ("sports", r"basketball|soccer|golf|football|throw|swim|skate|punch|kick|martial|karate|swordplay", 14),
    ("daily", r"drink|phone|headphones|bend|pick up|carry|suitcase|wipe|scoop|lift", 12),
]


def cmu_select(index_text):
    """از فهرستِ CMU مجموعهٔ گزیدهٔ کلیپ‌ها را برمی‌گرداند: [(id، توضیح، دسته)]؛ حداکثر ۳ کلیپ از هر سوژه در هر دسته."""
    rows = []
    for line in index_text.splitlines():
        m = re.match(r"^(\d+)_(\d+)\t(.+)$", line.strip("\r\n"))
        if m:
            rows.append(("%s_%s" % (m.group(1), m.group(2)), m.group(3).strip()))
    chosen, per = [], {}
    used = set()
    for cat, pat, cap in CMU_RULES:
        rx = re.compile(pat, re.I)
        n = 0
        # اولویتِ سوژه‌های پرشماره (کیفیتِ بهتر؛ هشدارِ خودِ CMU)
        for cid, desc in sorted(rows, key=lambda r: -int(r[0].split("_")[0])):
            if n >= cap or cid in used:
                continue
            if "(2 subjects" in desc:
                continue
            if rx.search(desc):
                subj = cid.split("_")[0]
                if per.get((cat, subj), 0) >= 3:
                    continue
                per[(cat, subj)] = per.get((cat, subj), 0) + 1
                chosen.append((cid, desc, cat))
                used.add(cid)
                n += 1
    return chosen


def fetch_cmu():
    """فهرست و BVHهای گزیدهٔ CMU را می‌گیرد."""
    d = os.path.join(SRC, "cmu")
    os.makedirs(d, exist_ok=True)
    idx = get(CMU_RAW + "cmu-mocap-index-text.txt").content.decode("utf-8", "replace")
    readme = get(CMU_RAW + "READMEFIRST.txt").content
    open(os.path.join(d, "READMEFIRST.txt"), "wb").write(readme)
    sel = cmu_select(idx)
    json.dump([{"id": a, "desc": b, "cat": c} for a, b, c in sel], open(os.path.join(d, "selection.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    def one(item):
        """یک BVH را اگر نبود می‌گیرد."""
        cid = item[0]
        subj = int(cid.split("_")[0])
        out = os.path.join(d, cid + ".bvh")
        if os.path.isfile(out) and os.path.getsize(out) > 1000:
            return cid, "have"
        r = get(CMU_RAW + "data/%03d/%s.bvh" % (subj, cid), timeout=120)
        open(out, "wb").write(r.content)
        return cid, "ok"

    with cf.ThreadPoolExecutor(4) as ex:
        res = list(ex.map(lambda it: _safe(one, it), sel))
    return {"selected": len(sel), "results": res}


def _safe(fn, *a):
    """اجرای امن: خطا را به‌جای پرتاب برمی‌گرداند."""
    try:
        return fn(*a)
    except Exception as e:  # noqa: BLE001
        return (str(a[0])[:40], "ERR %s" % e)


# ───────────────────────── 100STYLE (zip از راه دور)

class RangeFile(io.RawIOBase):
    """فایلِ فقط‌خواندنیِ HTTP با Range و بافرِ بلوکی؛ برای بازکردنِ بخشی از یک zipِ بزرگ."""

    def __init__(self, url, block=4 * 1024 * 1024):
        """url نشانی؛ block اندازهٔ بلوکِ پیش‌خوانی."""
        self.url, self.block, self.pos = url, block, 0
        r = requests.get(url, headers=dict(UA, Range="bytes=0-0"), timeout=60, stream=True)
        self.final = r.url
        cr = r.headers.get("Content-Range", "")
        self.size = int(cr.split("/")[-1])
        r.close()
        self.buf, self.buf_start = b"", 0

    def readable(self):
        """قابل‌خواندن."""
        return True

    def seekable(self):
        """قابل‌جست‌وجو."""
        return True

    def tell(self):
        """جایگاه."""
        return self.pos

    def seek(self, off, whence=0):
        """جابه‌جاییِ مکان‌نما."""
        self.pos = off if whence == 0 else (self.pos + off if whence == 1 else self.size + off)
        return self.pos

    def read(self, n=-1):
        """خواندنِ n بایت با بلوکِ پیش‌خوان."""
        if n is None or n < 0:
            n = self.size - self.pos
        n = min(n, self.size - self.pos)
        if n <= 0:
            return b""
        out = b""
        while n > 0:
            if not (self.buf_start <= self.pos < self.buf_start + len(self.buf)):
                start = self.pos
                end = min(self.size - 1, start + max(n, self.block) - 1)
                r = get(self.final, headers={"Range": "bytes=%d-%d" % (start, end)}, timeout=180)
                self.buf, self.buf_start = r.content, start
            o = self.pos - self.buf_start
            chunk = self.buf[o:o + n]
            out += chunk
            self.pos += len(chunk)
            n -= len(chunk)
        return out

    def readinto(self, b):
        """readinto برای سازگاری با zipfile."""
        d = self.read(len(b))
        b[:len(d)] = d
        return len(d)


STYLE_PICK = {   # سبک ⇒ (برچسبِ فارسی، دستهٔ حس)
    "Neutral": ("خنثی", "neutral"), "Happy": ("شاد", "emotion"), "Proud": ("با غرور", "emotion"), "Depressed": ("غمگین", "emotion"),
    "Angry": ("عصبانی", "emotion"), "Tired": ("خسته", "emotion"), "Elated": ("سرخوش", "emotion"), "Hurried": ("عجول", "emotion"),
    "Jaunty": ("بشاش", "emotion"), "Sneaky": ("دزدکی", "style"), "Old": ("پیر", "style"), "Strutting": ("با فیس و افاده", "style"),
    "Heavyset": ("درشت‌هیکل", "style"), "Childlike": ("کودکانه", "style"), "Robot": ("رباتی", "style"), "Zombie": ("زامبی", "style"),
    "Rushed": ("با عجله", "emotion"), "HandsInPockets": ("دست‌ها در جیب", "style"), "ArmsFolded": ("دست به سینه", "style"),
    "Akimbo": ("دست به کمر", "style"), "GracefulArms": ("با دست‌های برازنده", "style"), "Phone": ("با گوشی", "style"),
}
STYLE_FILES = ("FW", "ID", "FR")


def fetch_100style():
    """چند سبکِ گزیدهٔ 100STYLE را (فقط فایل‌های لازم) از Zenodo می‌گیرد."""
    d = os.path.join(SRC, "100style")
    os.makedirs(d, exist_ok=True)
    url = "https://zenodo.org/api/records/8127870/files/100STYLE.zip/content"
    rf = RangeFile(url)
    zf = zipfile.ZipFile(rf)
    names = zf.namelist()
    json.dump(names[:400], open(os.path.join(d, "names_head.json"), "w"), indent=0)
    got = []
    for st in STYLE_PICK:
        for ft in STYLE_FILES:
            hit = [n for n in names if n.endswith("/%s_%s.bvh" % (st, ft)) or n == "%s_%s.bvh" % (st, ft)]
            if not hit:
                continue
            out = os.path.join(d, "%s_%s.bvh" % (st, ft))
            if os.path.isfile(out) and os.path.getsize(out) > 1000:
                got.append((st, ft, "have"))
                continue
            try:
                data = zf.read(hit[0])
                open(out, "wb").write(data)
                got.append((st, ft, len(data)))
            except Exception as e:  # noqa: BLE001
                got.append((st, ft, "ERR %s" % e))
    for n in names:
        if re.search(r"(readme|licen[cs]e|Frame_Cuts|StyleList)", n, re.I) and not n.endswith(".bvh"):
            try:
                open(os.path.join(d, os.path.basename(n)), "wb").write(zf.read(n))
            except Exception:  # noqa: BLE001
                pass
    return {"members": len(names), "got": got}


# ───────────────────────── مدل‌ها (Poly Pizza، Quaternius، CC0)

MODELS = [   # (کلید، نام، صفحهٔ Poly Pizza، uuid فایل)
    ("business_man", "Business Man", "JFrLIKqvCH", "e599abbe-7d73-488c-9d7e-3ead281e705c"),
    ("man_in_suit", "Man in Suit", "mQnGoME1ez", "66b57880-bcb0-479a-8d72-5c3e88afaa39"),
    ("woman_in_dress", "Woman in Dress", "zMyPlQXBzq", "a642af96-e239-4c5f-b50d-7661ff51deec"),
    ("woman_casual", "Woman Casual", "jpKRgGDxhk", "51d5abdd-bb87-4b8d-9967-21738ffb8437"),
    ("casual_character", "Casual Character", "kZ3DmIoGip", "90a9e2d4-053f-42f1-99a2-8f5e1180ea7f"),
    ("adventurer", "Adventurer", "5EGWBMpuXq", "bbe369ee-a686-42c7-adad-14356f5f2f15"),
    ("woman", "Woman", "AQsd9ngvKU", "906a0cbe-b0a4-4312-b898-0f974b6f6771"),
    ("man", "Man", "HMnuH5geEG", "3746be88-6799-4817-929b-6bc067c47caa"),
    ("worker", "Worker", "Yg2bQZO6Hj", "3a5f3056-ffe6-42eb-bd52-122afcbd22b2"),
    ("anne", "Anne", "tZYaOQ4l94", "1cc2232d-b43e-4fc0-b97f-134b4a528bf8"),
    ("woman_tank_top", "Woman in Tank Top", "XqzeZGB7iU", "9a6a3e55-23ce-4d5c-89bc-7d3f30307ed0"),
    ("astronaut", "Astronaut", "OgeSH89Nmx", "29010dcf-84c9-4eaf-a874-c44ef3166f55"),
]


def fetch_models():
    """GLB شخصیت‌های Quaternius (CC0) را از Poly Pizza می‌گیرد و صفحهٔ هر مدل را برای مجوز بررسی می‌کند."""
    d = os.path.join(SRC, "models")
    os.makedirs(d, exist_ok=True)
    rep = []
    for key, name, page, uuid in MODELS:
        info = {"key": key, "name": name, "page": "https://poly.pizza/m/" + page}
        try:
            t = get("https://poly.pizza/m/" + page).text
            lic = re.search(r'"Licence":"([^"]*)"', t)
            cre = re.search(r'"Creator":\{"Username":"([^"]+)"', t)
            info["licence"], info["creator"] = lic and lic.group(1), cre and cre.group(1)
            if info["licence"] != "CC0 1.0" or info["creator"] != "Quaternius":
                info["status"] = "SKIPPED: licence/creator mismatch"
                rep.append(info)
                continue
            out = os.path.join(d, key + ".glb")
            if not (os.path.isfile(out) and os.path.getsize(out) > 1000):
                open(out, "wb").write(get("https://static.poly.pizza/%s.glb" % uuid, timeout=180).content)
            info["status"] = "ok"
            info["size"] = os.path.getsize(out)
        except Exception as e:  # noqa: BLE001
            info["status"] = "ERR %s" % e
        rep.append(info)
    return rep


def fetch_ual():
    """Quaternius Universal Animation Library (Standard، CC0) از آینهٔ glTF در GitHub."""
    d = os.path.join(SRC, "ual")
    os.makedirs(d, exist_ok=True)
    base = "https://raw.githubusercontent.com/J-Ponzo/gltf-universal-animation-library/main/"
    rep = {}
    for f in ("LICENSE", "README.md", "glTF/AnimationLibrary_Godot_Standard.gltf", "glTF/AnimationLibrary_Godot_Standard.bin"):
        try:
            data = get(base + f, timeout=180).content
            open(os.path.join(d, os.path.basename(f)), "wb").write(data)
            rep[f] = len(data)
        except Exception as e:  # noqa: BLE001
            rep[f] = "ERR %s" % e
    return rep


def main():
    """نقطهٔ ورود: --only cmu,100style,models,ual (پیش‌فرض همه)."""
    only = None
    if "--only" in sys.argv:
        only = sys.argv[sys.argv.index("--only") + 1].split(",")
    os.makedirs(SRC, exist_ok=True)
    rep = {}
    for key, fn in (("models", fetch_models), ("ual", fetch_ual), ("cmu", fetch_cmu), ("100style", fetch_100style)):
        if only and key not in only:
            continue
        t0 = time.time()
        try:
            rep[key] = fn()
        except Exception as e:  # noqa: BLE001
            rep[key] = "ERR %s" % e
        print(key, "done in %.0fs" % (time.time() - t0), flush=True)
        json.dump(rep, open(os.path.join(SRC, "fetch.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=str)
    print("DONE")


if __name__ == "__main__":
    main()
