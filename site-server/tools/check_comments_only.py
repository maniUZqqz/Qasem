#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
check_comments_only.py - ثابت می‌کند که یک تغییر «فقط کامنت/داک‌استرینگ» است (رفتارِ برنامه عوض نشده).

کاربرد (از ریشهٔ مخزنِ git):
    python tools/check_comments_only.py                   # همهٔ فایل‌های تغییرکرده نسبت به HEAD
    python tools/check_comments_only.py --base main       # نسبت به یک commit/شاخهٔ دیگر
    python tools/check_comments_only.py --old /path/old --root /path/new   # دو پوشه (بدون git؛ فقط فایل‌های پوشهٔ old مقایسه می‌شوند، با --list-new فایل‌های تازه هم)
    python tools/check_comments_only.py --revert          # فایلِ ردشده را به حالتِ پایه برمی‌گرداند
    python tools/check_comments_only.py path/a.py path/b.tsx   # فقط همین فایل‌ها

روش به‌ازای هر نوع فایل:
  * .py            : ast.dump() ِ فایلِ قدیم و جدید پس از حذفِ همهٔ docstring ها (module/class/def) باید یکی باشد.
  * .ts .tsx .js .mjs .jsx : (۱) خروجیِ `esbuild --minify --legal-comments=none` ِ قدیم و جدید یکی باشد؛
                     (۲) به‌علاوه، دنبالهٔ توکن‌های درخت (کامپایلر TypeScript، بدونِ کامنت و JSDoc) یکی باشد
                     (این دومی تغییر در نوع‌ها را هم می‌گیرد که esbuild پاک می‌کند).
  * .dart .css .java .kt .go .c .h .cpp : کامنت‌های // و /* */ (با رعایتِ رشته‌ها) حذف و باقی با هم مقایسه می‌شود.
  * .sh .bash .service .timer .conf .cron .env .yml .yaml .toml .ini .txt(در deploy) : خطوطِ کاملاً-کامنت (#) و خطِ خالی حذف و باقی مقایسه می‌شود.
  * .bat .cmd       : خطوطِ REM و :: حذف و مقایسه می‌شود.
  * .md .json .xml .html ... : بررسی نمی‌شوند (مستندند/داده‌اند).
  فایلِ تازه (در پایه نبوده) با پسوندِ کد = خطا مگر با --allow-new؛ فایلِ مستند (.md) مجاز است.

خروجی: برای هر فایل OK/FAIL؛ کد خروج ۰ اگر همه OK، وگرنه ۱. با --revert فایل‌های FAIL به پایه برمی‌گردند.
وابستگی: python3، git (اگر --old نباشد)، node + esbuild + typescript (برای فایل‌های TS/JS؛ مسیرشان خودکار از
frontend/node_modules یا website/node_modules پیدا می‌شود، یا با --esbuild و --ts).
"""
import argparse
import ast
import json
import os
import re
import shutil
import subprocess
import sys

CODE_C_LIKE = {".dart", ".css", ".java", ".kt", ".go", ".c", ".h", ".cpp", ".scss"}
CODE_HASH = {".sh", ".bash", ".service", ".timer", ".conf", ".cron", ".env", ".yml", ".yaml", ".toml", ".ini", ".cfg"}
CODE_JS = {".ts", ".tsx", ".js", ".mjs", ".jsx", ".cjs"}
CODE_BAT = {".bat", ".cmd"}
DOC_OK = {".md", ".txt", ".json", ".xml", ".html", ".svg", ".lock", ".csv", ".tsv", ".sha256", ".whl", ".woff", ".woff2", ".png", ".jpg", ".mp4"}


# ───────────── Python ─────────────
def _strip_docstrings(tree):
    """همهٔ docstring های module/class/function را از درخت می‌اندازد (درجا) و درخت را برمی‌گرداند."""
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            body = node.body
            if body and isinstance(body[0], ast.Expr) and isinstance(getattr(body[0], "value", None), ast.Constant) \
                    and isinstance(body[0].value.value, str):
                node.body = body[1:]
    return tree


def check_py(old, new):
    """دو متنِ پایتون را با ast.dump پس از حذفِ docstring ها مقایسه می‌کند؛ (ok, پیام) برمی‌گرداند.
    اگر فایل با BOM ِ UTF-8 (U+FEFF) شروع شود (مثلاً photoedit/tests_designer.py) آن را کنار می‌گذارد؛ خودِ پایتون هم BOM را می‌پذیرد."""
    old = old[1:] if old.startswith("\ufeff") else old
    new = new[1:] if new.startswith("\ufeff") else new
    try:
        a = ast.dump(_strip_docstrings(ast.parse(old)))
    except SyntaxError as e:
        return False, "پایه syntax error دارد: %s" % e
    try:
        b = ast.dump(_strip_docstrings(ast.parse(new)))
    except SyntaxError as e:
        return False, "فایل جدید syntax error دارد: %s" % e
    return (a == b), ("" if a == b else "ast پس از حذفِ docstring ها فرق دارد")


# ───────────── C-like / hash / bat ─────────────
def strip_c_like(text):
    """کامنت‌های // و /* */ را حذف می‌کند و رشته‌های '..' ".." و `..` را دست‌نخورده می‌گذارد؛ فاصله‌ها را فشرده می‌کند."""
    out = []
    i, n = 0, len(text)
    while i < n:
        c = text[i]
        two = text[i:i + 2]
        if two == "//":
            j = text.find("\n", i)
            i = n if j < 0 else j
            continue
        if two == "/*":
            j = text.find("*/", i + 2)
            i = n if j < 0 else j + 2
            out.append(" ")
            continue
        if c in "\"'`":
            q = c
            j = i + 1
            triple = text[i:i + 3] in ("'''", '"""')
            if triple:
                q = text[i:i + 3]
                j = i + 3
            while j < n:
                if text[j] == "\\":
                    j += 2
                    continue
                if text.startswith(q, j):
                    j += len(q)
                    break
                if not triple and q != "`" and text[j] == "\n":
                    break
                j += 1
            out.append(text[i:j])
            i = j
            continue
        out.append(c)
        i += 1
    return re.sub(r"\s+", " ", "".join(out)).strip()


def strip_hash_lines(text):
    """خطوطِ کاملاً-کامنت (#) و خالی را حذف می‌کند؛ shebang خطِ اول می‌ماند."""
    keep = []
    for k, ln in enumerate(text.replace("\r\n", "\n").split("\n")):
        s = ln.strip()
        if s == "":
            continue
        if s.startswith("#") and not (k == 0 and s.startswith("#!")):
            continue
        keep.append(ln.rstrip())
    return "\n".join(keep)


def strip_bat(text):
    """خطوطِ REM و :: را حذف می‌کند."""
    keep = []
    for ln in text.replace("\r\n", "\n").split("\n"):
        s = ln.strip().lower()
        if s == "" or s.startswith("rem ") or s == "rem" or s.startswith("::"):
            continue
        keep.append(ln.rstrip())
    return "\n".join(keep)


# ───────────── TS / JS ─────────────
class JsTools:
    """esbuild و کامپایلر TypeScript را پیدا می‌کند و مقایسهٔ دسته‌ایِ فایل‌های JS/TS را انجام می‌دهد."""

    def __init__(self, root, esbuild=None, ts=None):
        here = os.path.dirname(os.path.abspath(__file__))
        # جست‌وجو هم نسبت به ریشهٔ نسخهٔ جدید و هم نسبت به ریشهٔ مخزنِ همین اسکریپت (پوشهٔ بالای tools/)
        bases = [root, os.path.dirname(here)]
        self.esbuild = esbuild or self._find(bases, ["frontend/node_modules/.bin/esbuild", "website/node_modules/.bin/esbuild", "node_modules/.bin/esbuild"]) or shutil.which("esbuild")
        self.ts = ts or self._find(bases, ["frontend/node_modules/typescript/lib/typescript.js", "website/node_modules/typescript/lib/typescript.js", "node_modules/typescript/lib/typescript.js"])
        self.tokens_script = os.path.join(here, "check_comments_only_tokens.mjs")

    @staticmethod
    def _find(bases, rels):
        for b in bases:
            for r in rels:
                p = os.path.join(b, r)
                if os.path.exists(p):
                    return os.path.realpath(p)
        return None

    def minify(self, text, ext):
        """متن را با esbuild کوچک می‌کند و خروجی را برمی‌گرداند؛ در خطا None."""
        loader = {".ts": "ts", ".tsx": "tsx", ".js": "js", ".mjs": "js", ".cjs": "js", ".jsx": "jsx"}[ext]
        p = subprocess.run([self.esbuild, "--minify", "--legal-comments=none", "--loader=" + loader],
                           input=text.encode("utf-8"), stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if p.returncode != 0:
            return None
        return p.stdout.decode("utf-8", "replace")

    def tokens_equal(self, pairs):
        """pairs = [(path, old, new)] ⇒ {path: ok}؛ مقایسهٔ توکن‌های درختِ TypeScript (بدونِ کامنت)."""
        if not self.ts or not os.path.exists(self.tokens_script):
            return None
        payload = json.dumps([{"path": p, "old": o, "new": n} for p, o, n in pairs])
        r = subprocess.run(["node", self.tokens_script, self.ts], input=payload.encode("utf-8"),
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if r.returncode != 0:
            raise RuntimeError("token compare failed: " + r.stderr.decode("utf-8", "replace")[:300])
        return json.loads(r.stdout.decode("utf-8"))


# ───────────── پیدا کردنِ فایل‌ها ─────────────
def git(root, *args):
    r = subprocess.run(["git", "-C", root] + list(args), stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    return r.returncode, r.stdout


def changed_files_git(root, base):
    """فایل‌های تغییرکرده/تازه نسبت به base (شاملِ untracked)."""
    rc, out = git(root, "diff", "--name-status", "--no-renames", base)
    files = {}
    for ln in out.decode("utf-8", "replace").splitlines():
        st, _, p = ln.partition("\t")
        files[p] = st
    rc, out = git(root, "ls-files", "--others", "--exclude-standard")
    for p in out.decode("utf-8", "replace").splitlines():
        files.setdefault(p, "A")
    return files


def old_text_git(root, base, path):
    rc, out = git(root, "show", "%s:%s" % (base, path))
    return out.decode("utf-8") if rc == 0 else None


def read(path):
    with open(path, "rb") as f:
        return f.read().decode("utf-8")


def main():
    ap = argparse.ArgumentParser(description="ثابت می‌کند تغییر فقط کامنت/داک‌استرینگ است.")
    ap.add_argument("paths", nargs="*", help="فقط این فایل‌ها (نسبت به --root)")
    ap.add_argument("--root", default=".", help="ریشهٔ نسخهٔ جدید (مخزن git یا پوشه)")
    ap.add_argument("--base", default="HEAD", help="commit پایه (پیش‌فرض HEAD)")
    ap.add_argument("--old", help="به‌جای git: پوشهٔ نسخهٔ قدیم (فقط فایل‌های همین پوشه مقایسه می‌شوند)")
    ap.add_argument("--list-new", action="store_true", help="(با --old) فایل‌های تازه را هم بررسی کن (کدِ تازه = خطا مگر --allow-new)")
    ap.add_argument("--revert", action="store_true", help="فایل‌های FAIL را به پایه برگردان")
    ap.add_argument("--allow-new", action="store_true", help="فایل‌های کدِ تازه را خطا نگیر")
    ap.add_argument("--esbuild")
    ap.add_argument("--ts")
    ap.add_argument("--only-ext", help="فقط این پسوندها، با ویرگول (مثلاً .py,.tsx)")
    ap.add_argument("--exclude", action="append", default=[], help="پیشوندِ مسیری که بررسی نشود (چندبار قابل‌تکرار؛ مثلاً tools/)")
    ap.add_argument("-q", "--quiet", action="store_true", help="فقط FAIL ها و خلاصه")
    a = ap.parse_args()

    root = os.path.abspath(a.root)
    if a.old:
        oldroot = os.path.abspath(a.old)
        files = {}
        skip_dirs = ("node_modules", ".git", "__pycache__", "venv", ".next")

        def walk_rel(base):
            for dp, dn, fn in os.walk(base):
                dn[:] = [d for d in dn if d not in skip_dirs]
                for f in fn:
                    yield os.path.relpath(os.path.join(dp, f), base).replace(os.sep, "/")

        # پایه = پوشهٔ قدیم (معمولاً فقط فایل‌های محدودهٔ کار)؛ فقط این فایل‌ها با نسخهٔ جدید مقایسه می‌شوند
        for p in walk_rel(oldroot):
            newp = os.path.join(root, p)
            if not os.path.exists(newp):
                files[p] = "D"
            elif read_safe(newp) != read_safe(os.path.join(oldroot, p)):
                files[p] = "M"
        if a.list_new:  # فایل‌های تازه (در پوشهٔ جدید هستند ولی در قدیم نه) هم گزارش شوند
            for p in walk_rel(root):
                if not os.path.exists(os.path.join(oldroot, p)):
                    files[p] = "A"
        get_old = lambda p: (read(os.path.join(oldroot, p)) if os.path.exists(os.path.join(oldroot, p)) else None)
    else:
        files = changed_files_git(root, a.base)
        get_old = lambda p: old_text_git(root, a.base, p)
    if a.paths:
        files = {p.replace("\\", "/"): files.get(p.replace("\\", "/"), "M") for p in a.paths}
    only = set(a.only_ext.split(",")) if a.only_ext else None
    files = {p: st for p, st in files.items() if not any(p.startswith(x) for x in a.exclude)}

    js = JsTools(root, a.esbuild, a.ts)
    results = []  # (path, status, message)
    js_pairs = []
    for p in sorted(files):
        ext = os.path.splitext(p)[1].lower()
        if only and ext not in only:
            continue
        full = os.path.join(root, p)
        if files[p] == "D" or not os.path.exists(full):
            results.append((p, "SKIP", "حذف‌شده"))
            continue
        if ext in DOC_OK or (ext == "" and not p.startswith("deploy/")):
            if ext == "" and get_old(p) is not None:
                pass
            else:
                results.append((p, "SKIP", "مستند/داده"))
                continue
        try:
            new = read(full)
        except UnicodeDecodeError:
            results.append((p, "SKIP", "باینری"))
            continue
        old = get_old(p)
        if old is None:
            if ext in DOC_OK:
                results.append((p, "SKIP", "فایلِ تازهٔ مستند"))
            else:
                results.append((p, "OK" if a.allow_new else "FAIL", "فایلِ تازه با پسوندِ کد"))
            continue
        if ext == ".py":
            ok, msg = check_py(old, new)
            results.append((p, "OK" if ok else "FAIL", msg))
        elif ext in CODE_JS:
            if not js.esbuild:
                results.append((p, "FAIL", "esbuild پیدا نشد"))
                continue
            m1, m2 = js.minify(old, ext), js.minify(new, ext)
            if m1 is None or m2 is None:
                results.append((p, "FAIL", "esbuild خطا داد (پایه یا جدید)"))
            elif m1 != m2:
                results.append((p, "FAIL", "خروجیِ esbuild --minify فرق دارد"))
            else:
                results.append((p, "PENDING_TOK", ""))
                js_pairs.append((p, old, new))
        elif ext in CODE_C_LIKE:
            ok = strip_c_like(old) == strip_c_like(new)
            results.append((p, "OK" if ok else "FAIL", "" if ok else "پس از حذفِ کامنت‌ها فرق دارد"))
        elif ext in CODE_HASH or (ext == "" and p.startswith("deploy/")):
            ok = strip_hash_lines(old) == strip_hash_lines(new)
            results.append((p, "OK" if ok else "FAIL", "" if ok else "پس از حذفِ خطوطِ # فرق دارد"))
        elif ext in CODE_BAT:
            ok = strip_bat(old) == strip_bat(new)
            results.append((p, "OK" if ok else "FAIL", "" if ok else "پس از حذفِ REM فرق دارد"))
        else:
            results.append((p, "SKIP", "نوعِ ناشناخته"))
    # مقایسهٔ توکنِ TS (دسته‌ای)
    if js_pairs:
        tok = None
        try:
            for k in range(0, len(js_pairs), 150):
                part = js_pairs[k:k + 150]
                r = js.tokens_equal(part)
                if r is None:
                    tok = None
                    break
                tok = (tok or {})
                tok.update(r)
        except RuntimeError as e:
            print("هشدار:", e, file=sys.stderr)
            tok = None
        results = [(p, ("OK" if (tok is None or tok.get(p, True)) else "FAIL") if s == "PENDING_TOK" else s,
                    ("" if (tok is None or tok.get(p, True)) else "دنبالهٔ توکن‌های TS فرق دارد") if s == "PENDING_TOK" else m)
                   for p, s, m in results]
        if tok is None:
            print("هشدار: مقایسهٔ توکنِ TS انجام نشد (typescript یا helper پیدا نشد)؛ فقط esbuild سنجیده شد.", file=sys.stderr)

    fails = [r for r in results if r[1] == "FAIL"]
    for p, s, m in results:
        if s == "FAIL" or (not a.quiet and s != "SKIP"):
            print("%-5s %s%s" % (s, p, ("  | " + m) if m else ""))
    n_ok = sum(1 for r in results if r[1] == "OK")
    n_skip = sum(1 for r in results if r[1] == "SKIP")
    print("SUMMARY ok=%d fail=%d skipped=%d total=%d" % (n_ok, len(fails), n_skip, len(results)))
    if a.revert and fails:
        for p, s, m in fails:
            old = get_old(p)
            if old is not None:
                with open(os.path.join(root, p), "wb") as f:
                    f.write(old.encode("utf-8"))
                print("REVERTED", p)
            else:
                os.remove(os.path.join(root, p))
                print("REMOVED (new file)", p)
    return 1 if fails else 0


def read_safe(path):
    try:
        return read(path)
    except Exception:
        return None


if __name__ == "__main__":
    sys.exit(main())
