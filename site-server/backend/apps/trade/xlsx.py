"""نویسندهٔ فایلِ اکسل (.xlsx) بی‌وابستگی (فقط zipfile و XML)، با برگهٔ راست‌به‌چپ، سرستونِ پررنگ و ستون‌های عددی.

چرا بی‌وابستگی؟ openpyxl در محیطِ NM نصب نیست و نصبِ بستهٔ تازه روی سرورِ زنده لازم نیست؛ قالبِ xlsx برای جدول‌های ساده کوچک است.
رشته‌ها به‌صورتِ inlineStr نوشته می‌شوند (هیچ‌وقت فرمول اجرا نمی‌شود، پس «تزریقِ فرمول» از سلولِ متنی ممکن نیست).

تاریخ‌ها: هر `date`/`datetime` (و رشتهٔ دقیقاً «YYYY-MM-DD») به‌صورتِ **متنِ شمسی** با رقم‌های فارسی («۱۴۰۵/۰۹/۱۵») نوشته می‌شود، دقیقاً مثلِ پنل؛
پیش‌تر سریالِ تاریخِ میلادی بود و اکسل «2026-12-06» نشان می‌داد (بازبینیِ trade2). متنِ «سال/ماه/روز» با ترتیبِ حروف هم درست مرتب می‌شود.
"""
from __future__ import annotations

import datetime as dt
import io
import re
import zipfile
from decimal import Decimal
from xml.sax.saxutils import escape

from apps.common.versioning import gregorian_to_jalali

_BAD = re.compile(r"[\[\]:*?/\\]")
_CTRL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")
#: رشته‌ای که کاملاً یک تاریخِ ISO است («2026-12-06»)؛ فقط همین به متنِ شمسی تبدیل می‌شود (متنِ آزادِ دارای تاریخ دست نمی‌خورد)
_ISO_DATE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")
_TO_FA = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")


def jalali_cell_text(day: dt.date) -> str:
    """تاریخِ میلادی ⇐ متنِ شمسیِ «۱۴۰۵/۰۹/۱۵» با رقم‌های فارسی (همان شکلِ پنل). ورودی: date؛ خروجی: str."""
    jy, jm, jd = gregorian_to_jalali(day.year, day.month, day.day)
    return f"{jy:04d}/{jm:02d}/{jd:02d}".translate(_TO_FA)


def _as_date(v):
    """مقدار را در صورتِ تاریخ‌بودن به `date` برمی‌گرداند (date، datetime یا رشتهٔ ISO)، وگرنه None. ورودی: هر مقدار."""
    if isinstance(v, dt.datetime):
        return v.date()
    if isinstance(v, dt.date):
        return v
    if isinstance(v, str):
        m = _ISO_DATE.match(v)
        if m:
            try:
                return dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
            except ValueError:
                return None
    return None


def _col(n: int) -> str:
    """شمارهٔ ستون (۰-مبنا) ⇐ حرفِ اکسل (A, B, ..., AA)."""
    s = ""
    n += 1
    while n:
        n, r = divmod(n - 1, 26)
        s = chr(65 + r) + s
    return s


def _cell(ref: str, v, style: int = 0) -> str:
    """یک سلول: عدد ⇐ عددی، تاریخ ⇐ متنِ شمسی («۱۴۰۵/۰۹/۱۵»)، بقیه ⇐ متن. ورودی: مرجعِ سلول، مقدار، شمارهٔ سبک؛ خروجی: XML."""
    if v is None or v == "":
        return f'<c r="{ref}" s="{style}"/>' if style else ""
    if isinstance(v, bool):
        return f'<c r="{ref}" t="inlineStr"><is><t>{"بله" if v else "خیر"}</t></is></c>'
    if isinstance(v, (int, float, Decimal)):
        return f'<c r="{ref}" s="{style or 3}"><v>{v}</v></c>'
    day = _as_date(v)
    if day is not None and not style:
        # تاریخِ شمسی به‌صورتِ متن (نه سریالِ میلادی): همان چیزی که پنل نشان می‌دهد
        return f'<c r="{ref}" t="inlineStr"><is><t>{jalali_cell_text(day)}</t></is></c>'
    text = escape(_CTRL.sub("", str(v)))
    sattr = ' s="%d"' % style if style else ""
    return f'<c r="{ref}" t="inlineStr"{sattr}><is><t xml:space="preserve">{text}</t></is></c>'


def build_xlsx(sheets: list[dict], rtl: bool = True) -> bytes:
    """ساختِ فایلِ xlsx. sheets: [{name, headers: [..], rows: [[..]], widths: [..] (اختیاری)}]؛ خروجی: بایت‌ها."""
    if not sheets:
        sheets = [{"name": "Sheet1", "headers": [], "rows": []}]
    names: list[str] = []
    for sh in sheets:
        n = _BAD.sub(" ", str(sh.get("name") or "Sheet"))[:31].strip() or "Sheet"
        base, i = n, 1
        while n in names:
            i += 1
            n = f"{base[:28]} {i}"
        names.append(n)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                   '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/>'
                   '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
                   '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
                   + "".join(f'<Override PartName="/xl/worksheets/sheet{i}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>' for i in range(1, len(sheets) + 1))
                   + "</Types>")
        z.writestr("_rels/.rels", '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                   '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>')
        z.writestr("xl/workbook.xml", '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
                   'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets>'
                   + "".join(f'<sheet name="{escape(n)}" sheetId="{i}" r:id="rId{i}"/>' for i, n in enumerate(names, 1)) + "</sheets></workbook>")
        z.writestr("xl/_rels/workbook.xml.rels", '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                   + "".join(f'<Relationship Id="rId{i}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet{i}.xml"/>' for i in range(1, len(sheets) + 1))
                   + f'<Relationship Id="rId{len(sheets) + 1}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/></Relationships>')
        z.writestr("xl/styles.xml", '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
                   '<numFmts count="1"><numFmt numFmtId="164" formatCode="#,##0.####"/></numFmts>'
                   '<fonts count="2"><font><sz val="11"/><name val="Calibri"/></font><font><b/><sz val="11"/><color rgb="FFFFFFFF"/><name val="Calibri"/></font></fonts>'
                   '<fills count="3"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill>'
                   '<fill><patternFill patternType="solid"><fgColor rgb="FF1F3354"/><bgColor indexed="64"/></patternFill></fill></fills>'
                   '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
                   '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
                   '<cellXfs count="4"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
                   '<xf numFmtId="0" fontId="1" fillId="2" borderId="0" xfId="0" applyFont="1" applyFill="1"><alignment horizontal="center" vertical="center" wrapText="1"/></xf>'
                   '<xf numFmtId="14" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/>'
                   '<xf numFmtId="164" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/></cellXfs>'
                   '<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>')
        for i, sh in enumerate(sheets, 1):
            headers, rows = sh.get("headers") or [], sh.get("rows") or []
            ncols = max([len(headers)] + [len(r) for r in rows] + [1])
            widths = sh.get("widths") or []
            cols = "<cols>" + "".join(f'<col min="{c + 1}" max="{c + 1}" width="{widths[c] if c < len(widths) else 18}" customWidth="1"/>' for c in range(ncols)) + "</cols>"
            body = []
            r = 1
            if headers:
                body.append(f'<row r="1" ht="22" customHeight="1">' + "".join(_cell(f"{_col(c)}1", h, 1) for c, h in enumerate(headers)) + "</row>")
                r = 2
            for row in rows:
                body.append(f'<row r="{r}">' + "".join(_cell(f"{_col(c)}{r}", v) for c, v in enumerate(row)) + "</row>")
                r += 1
            rattr = ' rightToLeft="1"' if rtl else ""
            view = f'<sheetViews><sheetView workbookViewId="0"{rattr}><pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews>' if headers else ""
            z.writestr(f"xl/worksheets/sheet{i}.xml", '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
                       + view + cols + "<sheetData>" + "".join(body) + "</sheetData></worksheet>")
    return buf.getvalue()
