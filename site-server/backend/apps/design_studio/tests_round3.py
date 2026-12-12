"""دورِ سومِ «آمادگیِ بازار» (۱۲/۰۷) در استودیوی طراحی: جدولِ سایز و کدِ بی‌سطرِ ناقص، کدِ کامل (شکستن، نه «…»)، جهتِ کد در ارائه، لوک‌بوکِ باکیفیت، همگام‌سازیِ صفحه‌های جدول.

دادهٔ این‌جا ساختگی است؛ هیچ دادهٔ واقعیِ فروشگاه یا شخص نیست."""
from django.test import SimpleTestCase, TestCase

from . import catalog_doc, catalog_pages as cp, deck_doc, products as prod, scene, typeset
from .tests_marketfix import TABLE, make_store

HEAD = "«لولهٔ نمونه» از گروهِ «نمونه» با ۴۰ سایز و کدِ جداگانه.\n\n"


def _table(n_rows: int, *, shown: int | None = None, total: int | None = None, tail: bool = True) -> str:
    """متنِ توضیحِ محصول با جدولِ «• سایز · مشخصات — کد» به‌شکلِ ورودِ از سایت (ساختگی)."""
    shown = n_rows if shown is None else shown
    total = total or n_rows
    head = f"جدولِ سایز و کد ({shown} ردیفِ اول از {total} ردیفِ سایت):" if total > shown else f"جدولِ سایز و کد ({shown} ردیف):"
    rows = [f"• {50 + i} mm · نر · {i} bar — 0971240-83532-{1000 + i:04d}" for i in range(n_rows)]
    return HEAD + head + "\n" + "\n".join(rows) + (f"\n… و {total - shown} ردیفِ دیگر در سایت؛ جدولِ کامل و قیمت با استعلام." if tail and total > shown else "")


class TruncatedRowTests(SimpleTestCase):
    """سطرِ ناقص (توضیحی که وسطِ سطر بریده شده) هرگز چاپ نمی‌شود."""

    def test_complete_table_keeps_all_rows(self):
        """جدولِ کامل و بی‌بریدگی: همهٔ سطرها می‌ماند و یادداشتِ «N از M» درست است."""
        tb = prod.size_table({"desc": _table(5, shown=5, total=40)})
        self.assertEqual(len(tb["rows"]), 5)
        self.assertEqual(tb["total"], 40)
        self.assertIn("5 ردیفِ اول از 40", tb["note"])

    def test_cut_description_drops_the_broken_last_row(self):
        """متنِ بریده‌شده در وسطِ کد (سقفِ ۱۵۰۰ نویسهٔ عکسِ لحظه‌ای): سطرِ آخر ناقص است و کنار می‌رود؛ یادداشت سطرهای واقعی را می‌شمارد."""
        full = _table(30, shown=30, total=71)
        cut = full[:full.index("0971240-83532-1010") + 12]          # وسطِ کدِ سطرِ ۱۱
        tb = prod.size_table({"desc": cut})
        self.assertTrue(all(len(r["code"]) == len("0971240-83532-1000") for r in tb["rows"]))
        self.assertEqual(len(tb["rows"]), 10)
        self.assertEqual(tb["total"], 71)
        self.assertIn("10 ردیفِ اول از 71", tb["note"])

    def test_row_cut_before_the_code_is_dropped(self):
        """سطری که فقط تا «—» یا مشخصات آمده (بی‌کد) ناقص است، حتی وقتی متن به سقف نرسیده باشد."""
        text = HEAD + "جدولِ سایز و کد (3 ردیف):\n• 50 mm · نر — 0971240-83532-0001\n• 63 mm · نر — 0971240-83532-0002\n• 75 mm · نر × ماد"
        tb = prod.size_table({"desc": text})
        self.assertEqual([r["code"] for r in tb["rows"]], ["0971240-83532-0001", "0971240-83532-0002"])
        self.assertEqual(tb["total"], 3)
        self.assertIn("2 ردیفِ اول از 3", tb["note"])

    def test_short_code_stub_is_dropped(self):
        """«09»، «0971»، «0981157-8»: کدِ نیمه‌کاره (کوتاه‌تر یا کم‌خط‌تیره‌تر از کدِ معمولِ جدول) ناقص است."""
        for stub in ("09", "0971", "09712", "0981157-8"):
            text = HEAD + "جدولِ سایز و کد (3 ردیف):\n• 50 mm — 0981157-83532-0001\n• 63 mm — 0981157-83532-0002\n• 75 mm — " + stub
            tb = prod.size_table({"desc": text})
            self.assertEqual(len(tb["rows"]), 2, stub)

    def test_declared_count_without_of_phrase_gives_a_note(self):
        """سرتیترِ «(N ردیف)» وقتی سطرهای کمتری هست: یادداشتِ «n از N» می‌آید، نه هیچ."""
        text = HEAD + "جدولِ سایز و کد (6 ردیف):\n" + "\n".join(f"• {50 + i} mm — 0971240-83532-{i:04d}" for i in range(4))
        tb = prod.size_table({"desc": text + "\n• 99 mm — 0971"})
        self.assertEqual(len(tb["rows"]), 4)
        self.assertEqual(tb["total"], 6)
        self.assertTrue(tb["note"])

    def test_table_without_codes_is_kept(self):
        """جدولی که اصلاً کد ندارد سطرِ آخرش را از دست نمی‌دهد (نبودِ کد عیب نیست)."""
        text = HEAD + "جدولِ سایز و کد (3 ردیف):\n• 50 mm · نر\n• 63 mm · نر\n• 75 mm · ماده"
        self.assertEqual(len(prod.size_table({"desc": text})["rows"]), 3)

    def test_structured_table_beats_cut_desc(self):
        """``table`` ساخت‌یافتهٔ عکسِ لحظه‌ای (از توضیحِ کامل) بر ``desc`` بریده می‌چربد: سطرِ ۱۱ تا ۳۰ هم هست."""
        full = _table(30, shown=30, total=71)
        table = prod.parse_size_table(full)
        self.assertEqual(len(table["rows"]), 30)
        p = {"desc": full[:600], "table": table}
        tb = prod.size_table(p)
        self.assertEqual(len(tb["rows"]), 30)
        self.assertEqual(tb["total"], 71)

    def test_description_without_table_block(self):
        """متنِ معرفیِ بی‌جدول و بدونِ بخشِ جدول؛ ``_without_table`` فقط جملهٔ معرفی را نگه می‌دارد."""
        self.assertEqual(prod._without_table(_table(3)).strip(), HEAD.strip())
        self.assertEqual(prod._without_table("متنِ ساده"), "متنِ ساده")
        self.assertIsNone(prod.size_table({"desc": "متنِ ساده"}))

    def test_sample_codes_never_cut_inside_a_code(self):
        """«نمونه کد» فقط کدهای کامل می‌آورد؛ دست‌کم یکی (هرچند بلند)."""
        v = "0971240-83532-015118016010010، 0971240-83532-015120006310010، 0971240-83532-015120007510010"
        self.assertEqual(prod.sample_codes(v, 48), "0971240-83532-015118016010010")
        self.assertEqual(prod.sample_codes(v, 70), "0971240-83532-015118016010010، 0971240-83532-015120006310010")
        self.assertEqual(prod.sample_codes("", 40), "")


class SplitLongCodeTests(SimpleTestCase):
    """کدِ بلند روی خطِ دوم می‌شکند و «…» نمی‌شود."""

    def test_long_code_wraps_after_a_hyphen(self):
        """کدِ ۴۵ نویسه‌ای در ستونِ باریک: دو خط، شکستن بعد از «-»، بی‌«…»."""
        code = "0971240-83532-015118016010010-0971240-83532-0151"
        lay = typeset.layout_text(code, size=3.5, w=62, h=9, dir="ltr", lh=1.15, max_lines=2, shrink=0.35, valign="middle")
        self.assertFalse(lay["truncated"])
        self.assertGreaterEqual(lay["n"], 2)
        self.assertEqual("".join(ln["t"] for ln in lay["lines"]), code)
        self.assertTrue(lay["lines"][0]["t"].endswith("-"))


class CatalogSizeTablePageTests(TestCase):
    """صفحهٔ جدولِ سایز و کد در کاتالوگ: ستونِ کد گشاد می‌شود، سطرِ ناقص نمی‌ماند، صفحه‌ها هم‌گام می‌شوند."""

    def _doc(self, desc: str):
        """کاتالوگِ آزمون با یک خطِ محصول که توضیحش ``desc`` است ⇒ (doc، store، owner)."""
        from . import services as S

        owner, store = make_store(lines=1)
        for p in store.products.all():
            p.description = desc
            p.save()
        return S.create_doc(store, owner, "catalog", options={"size_tables": True}), store, owner

    def _scene(self, doc, store):
        """صحنهٔ کاتالوگ از دادهٔ سند."""
        from . import services as S

        return catalog_doc.build_scene(doc.data, S.store_info(store, doc.data["settings"]), S.image_source(store))

    def test_pages_cover_all_rows_and_last_has_the_note(self):
        """۳۰ سطر ⇒ دو صفحهٔ جدول (۲۴ + ۶)؛ یادداشتِ «N از M» فقط روی صفحهٔ آخر؛ هیچ سطرِ نیمه‌ای نیست."""
        doc, store, _ = self._doc(_table(30, shown=30, total=71))
        pid = doc.data["products"][0]["id"]
        specs = [sp for sp in doc.data["pages"] if sp["type"] == "size_table" and sp["product"] == pid]
        self.assertEqual([sp["start"] for sp in specs], [0, 24])
        sc = self._scene(doc, store)
        ids = [sp["id"] for sp in specs]
        pages = [p for p in sc["pages"] if p["id"] in ids]
        counts = [len([e for e in pg["elements"] if e["id"].startswith("r") and e["id"].endswith("-code")]) for pg in pages]
        self.assertEqual(counts, [24, 6])
        self.assertEqual([len([e for e in pg["elements"] if e["id"] == "note"]) for pg in pages], [0, 1])
        for pg in pages:
            for e in pg["elements"]:
                if e["id"].startswith("r") and e["id"].endswith("-code"):
                    self.assertGreaterEqual(len(e["text"]), 18)

    def test_long_code_column_is_wider_and_never_ellipsized(self):
        """کدِ ۴۴نویسه‌ای: سلولِ کد بی‌«…» و در حداکثر دو خط."""
        doc, store, _ = self._doc(_table(3))
        long_code = "0971240-83532-015118016010010-0971240-83532"
        rows = [{"size": f"{50 + i} mm", "spec": "نر", "code": f"{long_code}{i}"} for i in range(3)]
        for p in doc.data["products"]:
            p["table"] = {"rows": rows, "total": 3}
        sc = self._scene(doc, store)
        seen = 0
        for pg in sc["pages"]:
            for e in pg["elements"]:
                if e["id"].startswith("r") and e["id"].endswith("-code") and e["text"].startswith("0971240"):
                    seen += 1
                    self.assertFalse(e["lay"]["truncated"], e["text"])
                    self.assertLessEqual(e["lay"]["n"], 2)
                    self.assertNotIn("…", "".join(ln["t"] for ln in e["lay"]["lines"]))
        self.assertGreater(seen, 0)

    def test_sync_table_pages_adds_and_removes_pages(self):
        """جدول بلندتر شد ⇒ صفحهٔ ادامه افزوده؛ جدول کوتاه شد ⇒ صفحهٔ اضافه حذف؛ دوباره‌کاری بی‌اثر."""
        doc, store, _ = self._doc(_table(10, shown=10, total=10))
        data = doc.data
        pid = data["products"][0]["id"]
        mine = lambda: [s for s in data["pages"] if s["type"] == "size_table" and s["product"] == pid]  # noqa: E731
        self.assertEqual(len(mine()), 1)
        data["products"][0]["table"] = prod.parse_size_table(_table(30, shown=30, total=71))
        self.assertEqual(catalog_doc.sync_table_pages(data), 1)
        self.assertEqual([s["start"] for s in mine()], [0, 24])
        ids = [s["id"] for s in data["pages"]]
        self.assertEqual(len(ids), len(set(ids)))
        data["products"][0]["table"] = prod.parse_size_table(_table(5, shown=5, total=5))
        self.assertEqual(catalog_doc.sync_table_pages(data), 1)
        self.assertEqual(len(mine()), 1)
        self.assertEqual(catalog_doc.sync_table_pages(data), 0)

    def test_build_scene_skips_empty_continuation_page(self):
        """صفحهٔ ادامه‌ای که دیگر سطری ندارد چاپ نمی‌شود (جدولی که یک سطرِ ناقصش افتاد)."""
        doc, store, _ = self._doc(_table(10, shown=10, total=10))
        pid = doc.data["products"][0]["id"]
        doc.data["pages"].append({"id": "p98", "type": "size_table", "product": pid, "start": 24, "count": 24})
        self.assertNotIn("p98", [p["id"] for p in self._scene(doc, store)["pages"]])

    def test_sync_products_op_refreshes_tables_and_pages(self):
        """عملِ NM «sync_products» عکسِ لحظه‌ای را تازه می‌کند: جدولِ ساخت‌یافته و صفحه‌های جدول با هم می‌آیند."""
        from . import services as S

        doc, store, _ = self._doc(_table(10, shown=10, total=10))
        for p in store.products.all():
            p.description = _table(30, shown=30, total=71)
            p.save()
        doc = S.apply_ops(doc, [{"op": "sync_products"}])
        self.assertEqual(len(doc.data["products"][0]["table"]["rows"]), 30)
        pid = doc.data["products"][0]["id"]
        self.assertEqual([s["start"] for s in doc.data["pages"] if s["type"] == "size_table" and s["product"] == pid], [0, 24])


class SnapshotTableTests(TestCase):
    """عکسِ لحظه‌ایِ محصول جدولِ کامل را ساخت‌یافته نگه می‌دارد و ``desc`` فقط جملهٔ معرفی است."""

    def test_snapshot_keeps_the_full_table_and_a_short_intro(self):
        """سطرِ ۲۱ تا ۳۰ که پیش‌تر با سقفِ ۱۵۰۰ نویسه بریده می‌شد حالا در ``table`` هست؛ ``desc`` بی‌جدول است."""
        owner, store = make_store(lines=1)
        full = _table(30, shown=30, total=71) + "\n" + "x" * 0
        for p in store.products.all():
            p.description = full
            p.save()
        snap = prod.snapshot(store)
        row = snap[0]
        self.assertEqual(len(row["table"]["rows"]), 30)
        self.assertNotIn("جدولِ سایز و کد", row["desc"])
        self.assertEqual(len(prod.size_table(row)["rows"]), 30)


class DeckCodeDirectionTests(TestCase):
    """کدِ کالا در ارائه چپ‌به‌راست و کامل است (نه «0001-83532-3552000»، نه بریده)."""

    def test_comparison_sample_code_is_complete(self):
        """ستونِ مقایسه فقط کدهای کامل می‌آورد."""
        a = {"id": 1, "name": "الف", "short": "", "attrs": [["نمونه کد کالا", "0971240-83532-015118016010010، 0971240-83532-015120006310010"], ["تعداد سایز", "۴"]], "category": "گروه"}
        b = {"id": 2, "name": "ب", "short": "", "attrs": [["نمونه کد کالا", "3552000-83532-0001"], ["تعداد سایز", "۱"]], "category": "گروه"}
        cols = deck_doc._comparison_columns([a, b])
        pts = " ".join(x for c in cols for x in c["points"])
        self.assertIn("0971240-83532-015118016010010", pts)
        self.assertNotIn("015120006310010،", pts)
        for c in cols:
            for x in c["points"]:
                for code in x.partition(":")[2].split("،"):
                    code = code.strip()
                    if code.startswith(("0971", "3552")):
                        self.assertGreaterEqual(len(code), 18)

    def test_slide_text_with_code_renders_ltr_order(self):
        """بولتِ «نمونه کد کالا: 3552000-83532-0001» در اسلاید با رندرِ واقعی چپ‌به‌راست چیده می‌شود."""
        from PIL import Image, ImageDraw, features

        if not features.check("raqm"):
            self.skipTest("raqm نیست")
        lay = typeset.layout_text("نمونه کد کالا: 3552000-83532-0001", font="vazirmatn", weight=500, size=30, w=900, lh=1.4)
        line = lay["lines"][0]
        self.assertTrue(line["rtl"])
        from apps.common import bidi

        self.assertEqual(bidi.isolate_ltr(line["t"]).count(bidi.LRI), 1)
        wide = Image.new("L", (900, 60), 255)
        typeset.draw_line(ImageDraw.Draw(wide), 10, 40, line["t"], "vazirmatn", 500, 30, 0, True)
        ref = Image.new("L", (900, 60), 255)
        code = "3552000-83532-0001"
        typeset.draw_line(ImageDraw.Draw(ref), 10, 40, code, "vazirmatn", 500, 30, 0, False)
        cw = int(typeset.line_width_px(code, "vazirmatn", 500, 30, False))
        a, b = list(wide.crop((10, 0, 10 + cw, 60)).getdata()), list(ref.crop((10, 0, 10 + cw, 60)).getdata())
        self.assertLess(sum(abs(x - y) for x, y in zip(a, b)) / (len(a) * 255), 0.02)


class PptxCodeTests(SimpleTestCase):
    """PPTX: کد با نشانهٔ LRM چپ‌به‌راست می‌شود (PowerPoint جداساز را همه‌جا نمی‌شناسد)."""

    def test_pptx_text_has_lrm_around_codes(self):
        """XMLِ اسلاید دورِ کد LRM دارد و متنِ دیگر دست‌نخورده است."""
        import io
        import zipfile

        from apps.common import bidi
        from . import images, pptx

        page = scene.finalize_page({"id": "s1", "w": 1920, "h": 1080, "bg": "#ffffff", "notes": "", "elements": [
            scene.text("t", 100, 100, 900, 80, "نمونه کد کالا: 3552000-83532-0001", font="vazirmatn", size=40, color="#000000", align="right")]})
        data = pptx.build_pptx([page], images.ImageSource(), unit="px")
        xml = zipfile.ZipFile(io.BytesIO(data)).read("ppt/slides/slide1.xml").decode("utf-8")
        self.assertIn(f"{bidi.LRM}3552000-83532-0001{bidi.LRM}", xml)


class LookbookImagesTests(SimpleTestCase):
    """لوک‌بوک فقط عکسِ شایسته می‌گیرد: نه ریز، نه کشیده، نه لولهٔ باریکِ وسطِ کادرِ خالی."""

    class FakeSrc:
        """منبعِ تصویرِ ساختگی با کیفیتِ از پیش‌تعیین‌شده برای هر ref."""

        def __init__(self, table):
            """جدولِ {ref: کیفیت} را نگه می‌دارد (ورودی: table)."""
            self.table = table

        def quality(self, ref):
            """کیفیتِ ref؛ نبود ⇒ None."""
            return self.table.get(ref)

        def fingerprint(self, ref):
            """اثرانگشتِ یکتا برای هر ref."""
            return ref

    def test_picks_good_images_best_first(self):
        """عکسِ ریز (۲۰۰px)، کشیده (۱۰۸۰×۱۷۰) و کم‌پُر کنار می‌رود؛ باقی به ترتیبِ کیفیت."""
        good = lambda w, h: {"w": w, "h": h, "fill_w": 0.95, "fill_h": 0.9}  # noqa: E731
        q = {"a": good(700, 700), "b": {"w": 1080, "h": 170, "fill_w": 1.0, "fill_h": 0.8}, "c": good(200, 200), "d": good(900, 800),
             "e": {"w": 900, "h": 900, "fill_w": 0.9, "fill_h": 0.2}, "f": good(1000, 900), "g": good(650, 700)}
        items = [{"id": i, "images": [r]} for i, r in enumerate("abcdefg")]
        got = prod.lookbook_images(items, self.FakeSrc(q), 4)
        self.assertEqual(got, ["f", "d", "a", "g"])

    def test_sparse_exploded_view_is_skipped(self):
        """نمای انفجاریِ پراکنده (چگالیِ ۰٫۱۹) کنار می‌رود؛ عکسِ چگالِ هم‌اندازه می‌ماند."""
        base = {"w": 1000, "h": 900, "fill_w": 0.95, "fill_h": 0.9}
        q = {"a": {**base, "density": 0.19}, "b": {**base, "density": 0.5}, "c": {**base, "density": 0.4}, "d": {**base, "density": 0.45}}
        items = [{"id": i, "images": [r]} for i, r in enumerate("abcd")]
        self.assertEqual(sorted(prod.lookbook_images(items, self.FakeSrc(q), 4)), ["b", "c", "d"])

    def test_too_few_good_images_gives_no_lookbook(self):
        """کمتر از ۳ عکسِ شایسته (حتی با آستانهٔ نرم) ⇒ فهرستِ کوتاه؛ ``default_pages`` لوک‌بوک نمی‌سازد."""
        q = {"a": {"w": 900, "h": 800, "fill_w": 0.9, "fill_h": 0.9}, "b": {"w": 100, "h": 100, "fill_w": 0.9, "fill_h": 0.9}}
        got = prod.lookbook_images([{"id": 1, "images": ["a"]}, {"id": 2, "images": ["b"]}], self.FakeSrc(q), 4)
        self.assertLess(len(got), 3)
