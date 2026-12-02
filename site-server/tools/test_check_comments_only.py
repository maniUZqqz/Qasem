# -*- coding: utf-8 -*-
"""آزمونِ tools/check_comments_only.py — اجرا:  python tools/test_check_comments_only.py
هر مورد یک پوشهٔ «قدیم» و «جدید» می‌سازد و کدِ خروجِ ابزار را می‌سنجد (۰ = فقط کامنت، ۱ = رفتار عوض شده).
موردهای TS/JS فقط وقتی اجرا می‌شوند که esbuild و typescript (در frontend/node_modules یا website/node_modules) پیدا شوند."""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, "check_comments_only.py")
REPO = os.path.dirname(HERE)
HAS_JS = any(os.path.exists(os.path.join(REPO, d, "node_modules", ".bin", "esbuild")) for d in ("frontend", "website", "."))


def run_case(name, old, new):
    """فایلِ name را با متنِ old/new در دو پوشه می‌گذارد و ابزار را اجرا می‌کند؛ (کدِ خروج، خروجی)."""
    root = tempfile.mkdtemp(prefix="cco_test_")
    try:
        for side, text in (("old", old), ("new", new)):
            p = os.path.join(root, side, name)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "w", encoding="utf-8", newline="") as f:
                f.write(text)
        r = subprocess.run([sys.executable, TOOL, "--old", os.path.join(root, "old"), "--root", os.path.join(root, "new")],
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        return r.returncode, r.stdout.decode("utf-8", "replace")
    finally:
        shutil.rmtree(root, ignore_errors=True)


class PythonCases(unittest.TestCase):
    def test_docstring_only_is_ok(self):
        rc, out = run_case("a.py", "def f(a):\n    return a\n", '"""m"""\n\ndef f(a):\n    """d"""\n    return a  # c\n')
        self.assertEqual(rc, 0, out)

    def test_code_change_fails(self):
        rc, out = run_case("a.py", "def f(a):\n    return a\n", "def f(a):\n    return a + 1\n")
        self.assertEqual(rc, 1, out)

    def test_utf8_bom_file_docstring_only_is_ok(self):
        """فایلِ پایتون با BOM ِ UTF-8 در ابتدا (مثلِ photoedit/tests_designer.py): فقط docstring ⇒ OK؛ تغییرِ کد ⇒ FAIL."""
        bom = "\ufeff"
        rc, out = run_case("a.py", bom + "def f(a):\n    return a\n", bom + '"""m"""\n\ndef f(a):\n    """d"""\n    return a\n')
        self.assertEqual(rc, 0, out)
        rc, out = run_case("a.py", bom + "def f(a):\n    return a\n", bom + "def f(a):\n    return a + 1\n")
        self.assertEqual(rc, 1, out)

    def test_string_statement_not_first_is_code(self):
        rc, out = run_case("a.py", "x = 1\n", "x = 1\n'a note'\n")
        self.assertEqual(rc, 1, out)


class OtherCases(unittest.TestCase):
    def test_css_comment_ok(self):
        rc, out = run_case("a.css", "a{color:red}\n", "/* c */\na{color:red}\n")
        self.assertEqual(rc, 0, out)

    def test_css_value_change_fails(self):
        rc, out = run_case("a.css", "a{color:red}\n", "/* c */\na{color:blue}\n")
        self.assertEqual(rc, 1, out)

    def test_shell_comment_ok_and_change_fails(self):
        self.assertEqual(run_case("a.sh", "#!/bin/sh\necho hi\n", "#!/bin/sh\n# says hi\necho hi\n")[0], 0)
        self.assertEqual(run_case("a.sh", "#!/bin/sh\necho hi\n", "#!/bin/sh\n# says hi\necho hello\n")[0], 1)

    def test_url_with_double_slash_in_string_is_not_a_comment(self):
        rc, out = run_case("a.dart", "var u = 'http://x/y';\n", "// doc\nvar u = 'http://x/y';\n")
        self.assertEqual(rc, 0, out)
        rc, out = run_case("a.dart", "var u = 'http://x/y';\n", "var u = 'http://x/z';\n")
        self.assertEqual(rc, 1, out)

    def test_new_code_file_fails_but_new_doc_is_fine(self):
        root = tempfile.mkdtemp(prefix="cco_test_")
        try:
            os.makedirs(os.path.join(root, "old"))
            os.makedirs(os.path.join(root, "new"))
            open(os.path.join(root, "new", "x.py"), "w").write("print(1)\n")
            r = subprocess.run([sys.executable, TOOL, "--old", os.path.join(root, "old"), "--root", os.path.join(root, "new"), "--list-new"], stdout=subprocess.PIPE)
            self.assertEqual(r.returncode, 1)
            os.remove(os.path.join(root, "new", "x.py"))
            open(os.path.join(root, "new", "README.md"), "w").write("# t\n")
            r = subprocess.run([sys.executable, TOOL, "--old", os.path.join(root, "old"), "--root", os.path.join(root, "new"), "--list-new"], stdout=subprocess.PIPE)
            self.assertEqual(r.returncode, 0)
        finally:
            shutil.rmtree(root, ignore_errors=True)


@unittest.skipUnless(HAS_JS, "esbuild/typescript پیدا نشد")
class TypeScriptCases(unittest.TestCase):
    def test_jsdoc_and_line_comment_ok(self):
        rc, out = run_case("a.ts", "export function a(x: number): number {\n  return x + 1;\n}\n",
                           "/** header */\n\n/** adds one */\nexport function a(x: number): number {\n  // inc\n  return x + 1;\n}\n")
        self.assertEqual(rc, 0, out)

    def test_type_only_change_is_caught_by_token_compare(self):
        rc, out = run_case("a.ts", "export type T = { a: string };\n", "export type T = { a: string; b: number };\n")
        self.assertEqual(rc, 1, out)
        self.assertIn("توکن", out)

    def test_code_change_fails(self):
        rc, out = run_case("a.ts", "export const q = 1;\n", "// x\nexport const q = 2;\n")
        self.assertEqual(rc, 1, out)

    def test_tsx_jsx_text_change_fails(self):
        rc, out = run_case("a.tsx", "export const A = () => <b>hi</b>;\n", "/** c */\nexport const A = () => <b>ho</b>;\n")
        self.assertEqual(rc, 1, out)


if __name__ == "__main__":
    unittest.main(verbosity=2)
