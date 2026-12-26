"""نویسندهٔ PDF کوچک و بی‌وابستگی برای اسنادِ تجارت (فارسی/انگلیسی، راست‌به‌چپ و چپ‌به‌راست).

فقط از ابزارهای موجودِ پروژه استفاده می‌کند: fontTools (زیرمجموعه‌سازیِ فونت)، arabic_reshaper و python-bidi (شکلِ حروفِ فارسی). فونتِ Vazirmatn
(مجوزِ OFL) از `backend/services/imaging/fonts/` برداشته و در هر PDF به‌صورتِ زیرمجموعه جاسازی می‌شود، پس متنِ سند قابلِ جست‌وجو/کپی است
(نقشهٔ ToUnicode) و روی هر دستگاهی یکسان دیده می‌شود.

کلاس‌ها: `Pdf` (سندِ چندصفحه‌ای)، `Page` (بومِ ترسیم: متن، خط، مستطیل)، `Font` (اندازه‌گیری و رمزگذاریِ متن).
واحد: پوینت؛ مبدأِ مختصات بالا-چپِ صفحه برای کاربر (تبدیل به مختصاتِ PDF داخلی انجام می‌شود).
"""
from __future__ import annotations

import io
import logging
import re
import unicodedata
import zlib
from pathlib import Path

import arabic_reshaper
from bidi.algorithm import get_display
from fontTools import subset as ft_subset
from fontTools.ttLib import TTFont

logging.getLogger("fontTools").setLevel(logging.WARNING)  # گزارشِ ریزِ زیرمجموعه‌سازی لازم نیست
FONT_DIR = Path(__file__).resolve().parents[2] / "services" / "imaging" / "fonts"
A4 = (595.28, 841.89)
_ARABIC = [(0x0600, 0x06FF), (0x0750, 0x077F), (0xFB50, 0xFDFF), (0xFE70, 0xFEFF)]


def has_arabic(text: str) -> bool:
    """آیا متن حرفِ عربی/فارسی دارد؟"""
    return any(any(a <= ord(ch) <= b for a, b in _ARABIC) for ch in text)


#: حروفِ عربی/فارسی
_AR = "\u0600-\u06FF\u0750-\u077F\uFB50-\uFDFF\uFE70-\uFEFF"
#: یک «ران راست‌به‌چپ» در متنِ چپ‌به‌راست: از یک حرفِ فارسی شروع می‌شود و تا آخرین حرف/رقمِ فارسی/«٪» می‌رود؛ میانش فاصله، نیم‌فاصله، رقم و نشانه‌هم می‌آید
#: (پرانتز و ویرگولِ بیرونِ ران جزوِ آن نیست و در متنِ چپ‌به‌راست می‌ماند)
_RTL_RUN = re.compile(rf"[{_AR}](?:[{_AR}\u200c\u200d0-9\u06F0-\u06F9\u0660-\u0669\s\-\u2013/.:\u066A\u060C\u061B\u061F\u00AB\u00BB]*[{_AR}\u06F0-\u06F9\u0660-\u0669\u066A])?")


def _ltr_segments(text: str) -> list[str]:
    """متنِ منطقیِ مخلوط را برای بندِ چپ‌به‌راست به قطعه‌های دیداری می‌شکند: هر ران فارسی جدا (شکل‌داده و راست‌به‌چپ)، بقیه همان‌طور.

    چرا: الگوریتمِ دوجهتیِ یونیکد رقمِ لاتینِ بعد از حرفِ فارسی را «عددِ عربی» می‌شمارد و پرانتز/ویرگولِ بینشان را هم به همان ران می‌چسباند؛ پس
    «30% advance (پیش‌پرداخت ۳۰٪), 70% against B/L» به‌صورتِ «30% advance (70 ,(٪۳۰ …» چاپ می‌شد. اینجا هر ران فارسی مستقل (مثلِ یک «جزیره») چیده می‌شود
    و دورِ آن همان ترتیبِ لاتین می‌ماند. ورودی: متنِ منطقی؛ خروجی: فهرستِ رشته‌های دیداری که به‌ترتیبِ چپ‌به‌راست به هم چسبانده می‌شوند.
    """
    out: list[str] = []
    pos = 0
    for m in _RTL_RUN.finditer(text):
        if m.start() > pos:
            out.append(text[pos:m.start()])
        out.append(get_display(arabic_reshaper.reshape(m.group(0)), base_dir="R"))
        pos = m.end()
    if pos < len(text):
        out.append(text[pos:])
    return out


def shape(text: str, rtl: bool = True) -> str:
    """متنِ منطقی را به ترتیبِ دیداری (چپ‌به‌راست) تبدیل می‌کند: حروفِ فارسی وصل می‌شوند و جهتِ متنِ مخلوط درست می‌شود. متنِ لاتین دست‌نخورده می‌ماند.

    `rtl=True` (سندِ فارسی): جهتِ پایهٔ بند همیشه راست‌به‌چپ است. `rtl=False` (سندِ en/bi که چپ‌به‌راست است): جهتِ بند از «اولین حرفِ قوی» تعیین می‌شود
    (قاعدهٔ استانداردِ یونیکد)، پس خطِ «Documentary letter of credit (L/C) — اعتبار اسنادی (L/C at sight)» که با انگلیسی شروع می‌شود چپ‌به‌راست می‌ماند و
    بخشِ انگلیسی و پرانتزها وارونه نمی‌شوند (پیش‌تر هر خطِ دارایِ حرفِ فارسی را راست‌به‌چپ می‌کرد و خطِ مخلوط خراب درمی‌آمد).
    """
    if not has_arabic(text):
        return text
    if rtl:
        return get_display(arabic_reshaper.reshape(text), base_dir="R")
    return "".join(_ltr_segments(text))


def _hex(s: str) -> str:
    """رشته را به هگزِ UTF-16BE برای ToUnicode تبدیل می‌کند."""
    return s.encode("utf-16-be").hex().upper()


class Font:
    """یک فونتِ TrueType: اندازهٔ حروف، رمزگذاریِ متن به شناسهٔ گلیف (GID) و ساختنِ زیرمجموعهٔ جاسازی‌شونده."""

    def __init__(self, path: Path, tag: str):
        """ورودی: مسیرِ فایلِ TTF و برچسبِ داخلیِ PDF (مثلاً F1)."""
        self.path, self.tag = Path(path), tag
        self.tt = TTFont(str(self.path))
        self.cmap = self.tt.getBestCmap()
        self.upm = self.tt["head"].unitsPerEm
        self.hmtx = self.tt["hmtx"]
        self.order = self.tt.getGlyphOrder()
        self.used: dict[int, str] = {}  # gid ⇒ متنِ یونیکدِ منطقی برای ToUnicode

    def gid(self, ch: str) -> int:
        """شناسهٔ گلیفِ یک نویسه (نبود ⇒ .notdef = ۰)."""
        name = self.cmap.get(ord(ch))
        return self.tt.getGlyphID(name) if name else 0

    def adv(self, gid: int) -> float:
        """پهنای پیشروی (به هزارم em)."""
        return self.hmtx[self.order[gid]][0] * 1000.0 / self.upm

    def width(self, visual: str, size: float) -> float:
        """پهنای متنِ دیداری به پوینت."""
        return sum(self.adv(self.gid(ch)) for ch in visual) * size / 1000.0

    def encode(self, visual: str) -> str:
        """متنِ دیداری ⇐ رشتهٔ هگزِ دوبایتیِ GID و ثبتِ نگاشتِ ToUnicode."""
        out = []
        for ch in visual:
            g = self.gid(ch)
            out.append(f"{g:04X}")
            if g and g not in self.used:
                base = unicodedata.normalize("NFKC", ch)
                self.used[g] = base if base.strip() else ch
        return "".join(out)

    def subset_bytes(self) -> bytes:
        """فونتِ زیرمجموعه (فقط گلیف‌های به‌کاررفته، با همان GIDها) به‌صورتِ بایت."""
        opts = ft_subset.Options()
        opts.retain_gids = True
        opts.notdef_outline = True
        opts.layout_features = []
        opts.name_IDs = [1, 2, 4, 6]
        opts.hinting = False
        opts.glyph_names = False
        opts.drop_tables += ["GSUB", "GPOS", "GDEF", "kern", "DSIG"]
        font = TTFont(str(self.path))
        sub = ft_subset.Subsetter(opts)
        sub.populate(gids=sorted(self.used) or [0])
        sub.subset(font)
        buf = io.BytesIO()
        font.save(buf)
        return buf.getvalue()


class Page:
    """یک صفحهٔ A4: دستورهای ترسیم را جمع می‌کند (متن با فونت، خط، مستطیلِ توپر/توخالی)."""

    def __init__(self, pdf: "Pdf"):
        """ورودی: سندِ مالک."""
        self.pdf, self.ops = pdf, []
        self.w, self.h = A4

    def _y(self, y: float) -> float:
        """تبدیلِ y از بالا-به-پایین به مختصاتِ PDF."""
        return self.h - y

    def text(self, x: float, y: float, s: str, size: float = 9, bold: bool = False, align: str = "l", color: str = "0 0 0") -> float:
        """متن را می‌کشد؛ `y` خطِ زمینهٔ متن است. align: l (x = چپ)، r (x = راستِ متن)، c (x = مرکز). پهنای متن را برمی‌گرداند. متنِ فارسی خودکار شکل می‌گیرد."""
        if not s:
            return 0.0
        font = self.pdf.bold if bold else self.pdf.regular
        vis = shape(s, self.pdf.rtl)
        w = font.width(vis, size)
        x0 = x - w if align == "r" else x - w / 2 if align == "c" else x
        self.ops.append(f"BT /{font.tag} {size:g} Tf {color} rg 1 0 0 1 {x0:.2f} {self._y(y):.2f} Tm <{font.encode(vis)}> Tj ET")
        self.pdf.text_log.append(s)
        return w

    def text2(self, x: float, y: float, a: str, b: str = "", size: float = 9, bold: bool = False, align: str = "l", color: str = "0 0 0", suffix: str = "") -> float:
        """برچسبِ دوزبانه: «اصلی / دومی» را به‌صورتِ سه تکه‌ی پشت‌سرهم (چپ‌به‌راست) می‌کشد تا جهتِ فارسی و انگلیسی با هم قاطی نشود؛ `suffix` (مثلاً «:») جدا کشیده می‌شود.

        اگر `b` خالی باشد مثلِ `text` رفتار می‌کند. پهنای کلِ برچسب را برمی‌گرداند.
        """
        if not b:
            return self.text(x, y, a + suffix, size, bold, align, color)
        font = self.pdf.bold if bold else self.pdf.regular
        rtl = self.pdf.rtl
        wa, ws, wb = font.width(shape(a, rtl), size), font.width(" / ", size), font.width(shape(b, rtl), size)
        wc = font.width(suffix, size) if suffix else 0.0
        total = wa + ws + wb + wc
        x0 = x - total if align == "r" else x - total / 2 if align == "c" else x
        self.text(x0, y, a, size, bold, "l", color)
        self.text(x0 + wa, y, " / ", size, bold, "l", color)
        self.text(x0 + wa + ws, y, b, size, bold, "l", color)
        if suffix:
            self.text(x0 + wa + ws + wb, y, suffix, size, bold, "l", color)
        return total

    def image(self, x: float, y: float, w: float, h: float, img) -> None:
        """تصویر را کامل و وسطِ کادرِ (x, y, w, h) می‌نشاند. ورودی: img (PIL)؛ بخشِ شفاف سفید می‌شود."""
        iw, ih = img.size
        k = min(w / iw, h / ih)
        dw, dh = iw * k, ih * k
        self.ops.append(f"q {dw:.2f} 0 0 {dh:.2f} {x + (w - dw) / 2:.2f} {self._y(y + (h + dh) / 2):.2f} cm /{self.pdf.image_tag(img)} Do Q")

    def line(self, x1: float, y1: float, x2: float, y2: float, width: float = 0.5, color: str = "0 0 0") -> None:
        """خطِ مستقیم."""
        self.ops.append(f"{width:g} w {color} RG {x1:.2f} {self._y(y1):.2f} m {x2:.2f} {self._y(y2):.2f} l S")

    def rect(self, x: float, y: float, w: float, h: float, fill: str | None = None, stroke: str | None = "0.55 0.55 0.55", width: float = 0.5) -> None:
        """مستطیل با گوشهٔ بالا-چپِ (x, y)؛ fill/stroke رنگِ RGB به‌صورتِ «r g b» (۰ تا ۱) یا None."""
        parts = []
        if fill:
            parts.append(f"{fill} rg")
        if stroke:
            parts.append(f"{stroke} RG {width:g} w")
        op = "B" if fill and stroke else "f" if fill else "S"
        self.ops.append(" ".join(parts) + f" {x:.2f} {self._y(y + h):.2f} {w:.2f} {h:.2f} re {op}")

    def wrap(self, s: str, size: float, max_w: float, bold: bool = False) -> list[str]:
        """متن را به خط‌هایی که از `max_w` پهن‌تر نشوند می‌شکند: شکستن در فاصله، و کلمه‌ای که تنهایی از `max_w` پهن‌تر است نویسه‌به‌نویسه بریده می‌شود
        (تا از سلول بیرون نزند و چیزی بریده/گم نشود)."""
        font = self.pdf.bold if bold else self.pdf.regular

        def too_wide(t: str) -> bool:
            """آیا متن از پهنای مجاز بیشتر است؟"""
            return font.width(shape(t, self.pdf.rtl), size) > max_w

        lines: list[str] = []
        for para in str(s or "").split("\n"):
            cur = ""
            for word in para.split(" "):
                if too_wide(word):  # کلمهٔ بلند: اول خطِ جاری را ببند، بعد کلمه را تکه‌تکه کن
                    if cur:
                        lines.append(cur)
                    piece = ""
                    for ch in word:
                        if piece and too_wide(piece + ch):
                            lines.append(piece)
                            piece = ch
                        else:
                            piece += ch
                    cur = piece
                    continue
                trial = f"{cur} {word}".strip()
                if cur and too_wide(trial):
                    lines.append(cur)
                    cur = word
                else:
                    cur = trial
            lines.append(cur)
        return lines


class Pdf:
    """سندِ PDF چندصفحه‌ای: ساختِ صفحه‌ها، فونت‌ها و نوشتنِ فایلِ نهایی."""

    def __init__(self, title: str = "", author: str = "", subject: str = "", lang: str = "fa-IR"):
        """ورودی: فراداده. فونت‌های Regular/Bold بارگذاری می‌شوند."""
        self.regular = Font(FONT_DIR / "Vazirmatn-Regular.ttf", "F1")
        self.bold = Font(FONT_DIR / "Vazirmatn-Bold.ttf", "F2")
        self.pages: list[Page] = []
        self.title, self.author, self.subject, self.lang = title, author, subject, lang
        self.rtl = str(lang).lower().startswith("fa")  # سندِ فارسی راست‌به‌چپ است؛ en/bi چپ‌به‌راست (جهتِ بندِ مخلوط در `shape`)
        self.text_log: list[str] = []
        self.images: list[tuple[str, tuple[int, int], bytes]] = []      # (نام، اندازه، RGB)

    def image_tag(self, img) -> str:
        """تصویر را یک بار در سند ثبت می‌کند (حداکثر ۶۰۰ پیکسل، روی زمینهٔ سفید) و نامِ منبعش را برمی‌گرداند."""
        from PIL import Image

        im = img.convert("RGBA")
        im.thumbnail((600, 600))
        flat = Image.new("RGB", im.size, "#ffffff")
        flat.paste(im, (0, 0), im)
        data = flat.tobytes()
        for tag, size, old in self.images:
            if size == flat.size and old == data:
                return tag
        self.images.append((f"Im{len(self.images) + 1}", flat.size, data))
        return self.images[-1][0]

    def new_page(self) -> Page:
        """صفحهٔ تازه اضافه و برمی‌گرداند."""
        p = Page(self)
        self.pages.append(p)
        return p

    def _tounicode(self, font: Font) -> bytes:
        """نقشهٔ ToUnicode برای جست‌وجو و کپیِ متن."""
        rows = [f"<{g:04X}> <{_hex(u)}>" for g, u in sorted(font.used.items())]
        chunks = ["\n".join(f"{len(rows[i:i + 100])} beginbfchar\n" + "\n".join(rows[i:i + 100]) + "\nendbfchar" for i in range(0, len(rows), 100))] if rows else [""]
        body = ("/CIDInit /ProcSet findresource begin 12 dict begin begincmap /CIDSystemInfo << /Registry (Adobe) /Ordering (UCS) /Supplement 0 >> def "
                "/CMapName /Adobe-Identity-UCS def /CMapType 2 def 1 begincodespacerange <0000> <FFFF> endcodespacerange\n" + chunks[0] +
                "\nendcmap CMapName currentdict /CMap defineresource pop end end")
        return body.encode("ascii")

    def save(self) -> bytes:
        """فایلِ PDF را می‌سازد و بایت‌ها را برمی‌گرداند."""
        objs: list[bytes] = [b""]  # ایندکس ۰ استفاده نمی‌شود

        def add(body: bytes) -> int:
            """یک شیءِ PDF اضافه و شمارهٔ آن را برمی‌گرداند."""
            objs.append(body)
            return len(objs) - 1

        def stream(d: str, data: bytes, flate: bool = True) -> int:
            """شیءِ استریم (با فشرده‌سازیِ zlib)."""
            raw = zlib.compress(data) if flate else data
            head = f"<< {d} /Length {len(raw)}" + (" /Filter /FlateDecode" if flate else "") + " >>"
            return add(head.encode("ascii") + b"\nstream\n" + raw + b"\nendstream")

        font_ids = {}
        for f in (self.regular, self.bold):
            data = f.subset_bytes()
            ff = stream(f"/Length1 {len(data)}", data)
            name = "AAAAAA+Vazirmatn" + ("-Bold" if f is self.bold else "-Regular")
            desc = add(f"<< /Type /FontDescriptor /FontName /{name} /Flags 4 /FontBBox [-300 -500 1500 1200] /ItalicAngle 0 /Ascent 1100 /Descent -500 "
                       f"/CapHeight 700 /StemV 80 /FontFile2 {ff} 0 R >>".encode("ascii"))
            widths = " ".join(f"{g} [{f.adv(g):.0f}]" for g in sorted(f.used))
            cid = add(f"<< /Type /Font /Subtype /CIDFontType2 /BaseFont /{name} /CIDSystemInfo << /Registry (Adobe) /Ordering (Identity) /Supplement 0 >> "
                      f"/FontDescriptor {desc} 0 R /DW 600 /W [{widths}] /CIDToGIDMap /Identity >>".encode("ascii"))
            tu = stream("", self._tounicode(f))
            font_ids[f.tag] = add(f"<< /Type /Font /Subtype /Type0 /BaseFont /{name} /Encoding /Identity-H /DescendantFonts [{cid} 0 R] /ToUnicode {tu} 0 R >>".encode("ascii"))
        pics = {tag: stream(f"/Type /XObject /Subtype /Image /Width {w} /Height {h} /ColorSpace /DeviceRGB /BitsPerComponent 8", data)
                for tag, (w, h), data in self.images}
        res = "<< /Font << " + " ".join(f"/{t} {i} 0 R" for t, i in font_ids.items()) + " >>"
        res += (" /XObject << " + " ".join(f"/{t} {i} 0 R" for t, i in pics.items()) + " >>" if pics else "") + " >>"
        pages_id_placeholder = len(objs) + 2 * len(self.pages)  # شمارهٔ شیءِ Pages (پس از صفحه‌ها و محتواها)
        page_ids = []
        for pg in self.pages:
            content = stream("", ("\n".join(pg.ops)).encode("latin-1"))
            page_ids.append(add(f"<< /Type /Page /Parent {pages_id_placeholder} 0 R /MediaBox [0 0 {pg.w:.2f} {pg.h:.2f}] /Resources {res} /Contents {content} 0 R >>".encode("ascii")))
        pages_id = add(("<< /Type /Pages /Kids [" + " ".join(f"{i} 0 R" for i in page_ids) + f"] /Count {len(page_ids)} >>").encode("ascii"))
        assert pages_id == pages_id_placeholder, (pages_id, pages_id_placeholder)
        info = add(f"<< /Title <FEFF{_hex(self.title)}> /Author <FEFF{_hex(self.author)}> /Subject <FEFF{_hex(self.subject)}> /Producer (NM Trade) >>".encode("ascii"))
        root = add(f"<< /Type /Catalog /Pages {pages_id} 0 R /Lang ({self.lang}) >>".encode("ascii"))
        out = io.BytesIO()
        out.write(b"%PDF-1.5\n%\xe2\xe3\xcf\xd3\n")
        offsets = [0]
        for i in range(1, len(objs)):
            offsets.append(out.tell())
            out.write(f"{i} 0 obj\n".encode("ascii") + objs[i] + b"\nendobj\n")
        xref = out.tell()
        out.write(f"xref\n0 {len(objs)}\n".encode("ascii") + b"0000000000 65535 f \n")
        for off in offsets[1:]:
            out.write(f"{off:010d} 00000 n \n".encode("ascii"))
        out.write(f"trailer\n<< /Size {len(objs)} /Root {root} 0 R /Info {info} 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode("ascii"))
        return out.getvalue()
