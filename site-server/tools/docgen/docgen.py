# -*- coding: utf-8 -*-
"""Docstring/comment generator for the NM "docs batch 2" job.

ONLY adds docstrings (and `#:` comments for one-line defs, and one comment block after an existing module
docstring). Never changes code. Proof is done separately by tools/check_comments_only.py.

usage: docgen.py --root /root/stage/docsnm2 --apps compute,jobs --data /root/docsnm2-data [--dry] [--only path]
"""
import argparse
import ast
import collections
import io
import json
import os
import re
import sys
import textwrap
import tokenize

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fa_vocab import (APPCONFIG_METHODS, COMMAND_METHODS, DUNDER, MODEL_METHODS, NOUNS, PREDICATES, PREPS,  # noqa: E402
                      SERIALIZER_METHODS, TEST_METHODS, VERBS, VIEW_METHODS)

FORBIDDEN = ["owner=request.user", "owner=self.request.user", "store__owner", "pc" + "-remote", "pc" + "_remote", "pc" + " remote", "pc" + "remote",
             "remote" + "-d", "api.metisai", "/chat/completions", "api.openai.com/v1/", "11434", "photoshop", "premiere", "after effects", "illustrator"]
NL_MARK = "نقشهٔ فایل"
NEWLINES = ("\n", "\r")
BOM_CHAR = "﻿"
ZWNJ = "‌"

try:                                   # extra vocabulary (kept in its own file so the base list stays readable)
    import fa_vocab_extra as _extra
    VERBS.update({k: v.rstrip("\u0650") for k, v in _extra.VERBS.items()})
    for _k, _v in _extra.NOUNS.items():
        NOUNS.setdefault(_k, _v)
except ImportError:
    pass

CALL_NOISE = set("""len str int float bool list dict set tuple isinstance issubclass getattr hasattr setattr sorted min max sum any all range enumerate zip map
filter print open type round abs repr iter next reversed super id hash bytes bytearray frozenset divmod callable vars dir format chr ord hex
get append extend items keys values join strip split lower upper replace startswith endswith pop add copy encode decode lstrip rstrip setdefault sort
count index read write close exists is_file is_dir resolve relative_to with_suffix as_posix isoformat total_seconds now timedelta dumps loads group
match search findall sub compile exclude order_by first last only values_list select_related prefetch_related annotate aggregate Q F
Count Sum Max Min Avg Exists OuterRef Value Case When ceil floor sqrt exp log pow cos sin atan2 fromtimestamp timestamp utcnow strftime strptime
splitlines partition rpartition rsplit title capitalize casefold isdigit isalpha isnumeric zfill ljust rjust center expandtabs translate maketrans
update clear fromkeys popitem discard remove insert reverse tobytes tolist astype reshape flatten ravel squeeze transpose Path PurePath parent
name stem suffix parts parents sleep time monotonic perf_counter""".split())

BUILTIN_RET = {"True": "bool", "False": "bool"}

# ---------------------------------------------------------------------------------------------- text helpers


def ez(word):
    """append the Persian ezafe to a word (shape depends on its last letter)."""
    if not word or not re.search(r"[؀-ۿ]", word[-1:]):
        return word
    last = word[-1]
    if last == "ه":
        return word + "ٔ"
    if last in "اوی" and last != "ی":
        return word + "ی"
    if last == "ی":
        return word + "ِ"
    if word.endswith("ِ") or word.endswith("ٔ"):
        return word
    return word + "ِ"


def split_name(name):
    """snake/camel name -> lower tokens."""
    name = name.strip("_")
    if "_" in name or name.islower():
        toks = [t for t in name.split("_") if t]
    else:
        toks = re.findall(r"[A-Z]+(?![a-z])|[A-Z]?[a-z]+|\d+", name)
    return [t.lower() for t in toks]


def word_fa(tok):
    """one token -> (text, is_persian)."""
    if tok in NOUNS:
        return NOUNS[tok], True
    if tok.endswith("ies") and tok[:-3] + "y" in NOUNS:
        return NOUNS[tok[:-3] + "y"] + ZWNJ + "ها", True
    if tok.endswith("es") and tok[:-2] in NOUNS:
        return NOUNS[tok[:-2]] + ZWNJ + "ها", True
    if tok.endswith("s") and tok[:-1] in NOUNS:
        return NOUNS[tok[:-1]] + ZWNJ + "ها", True
    if tok in VERBS:
        return VERBS[tok], True
    if tok.isdigit():
        return tok, False
    return tok, False


ADJ_LAST = {"public", "safe", "valid", "active", "default", "current", "raw", "local", "online", "offline", "ready", "real", "small", "full", "free",
            "short", "exact", "effective", "final", "new", "old", "stale", "private", "empty", "blank", "mechanical", "smart", "plain", "soft", "hard",
            "pending", "waiting", "failed", "done", "cloned", "uploaded", "generated", "cancelled", "queued", "parked", "expired", "known", "used"}
FORMAT_LAST = {"dict", "json", "text", "str", "bytes", "list", "html", "svg", "png", "b64", "hex", "csv", "bool", "int", "tuple", "set", "fa", "en", "pdf", "zip"}


def noun_phrase(toks):
    """reverse-order ezafe chain (English noun compounds): [job, status] -> «وضعیتِ کار»; adjective/format words stay last."""
    toks = [t for t in toks if t not in ("the", "a", "an")]
    if len(toks) > 1 and toks[-1] in ADJ_LAST:
        return noun_phrase(toks[:-1]) + " " + word_fa(toks[-1])[0]
    if len(toks) > 1 and toks[-1] in FORMAT_LAST:
        return noun_phrase(toks[:-1]) + " (%s)" % word_fa(toks[-1])[0]
    words = [word_fa(t) for t in toks if t not in ("the", "a", "an")]
    words.reverse()
    out = []
    for i, (w, fa) in enumerate(words):
        if i < len(words) - 1 and fa:
            w = ez(w)
        out.append(w)
    return " ".join(out)


def chunk_phrase(toks):
    """noun phrase with prepositions: split on connector words, translate each side, keep the connector."""
    chunks, cur = [], []
    for t in toks:
        if t in PREPS and cur:
            chunks.append(("n", cur))
            chunks.append(("p", t))
            cur = []
        elif t in PREPS:
            chunks.append(("p", t))
        else:
            cur.append(t)
    if cur:
        chunks.append(("n", cur))
    out = []
    for kind, v in chunks:
        if kind == "p":
            if PREPS[v]:
                out.append(PREPS[v])
        else:
            out.append(noun_phrase(v))
    return " ".join(x for x in out if x)


def verb_phrase(toks):
    """name tokens -> Persian description of the action."""
    if not toks:
        return ""
    first = toks[0]
    rest = toks[1:]
    if first in ("is", "are", "was") and rest:
        return "آیا «%s» برقرار است؟" % " ".join(word_fa(t)[0] for t in rest)
    if first in ("has", "have") and rest:
        return "آیا «%s» وجود دارد؟" % chunk_phrase(rest)
    if first == "can" and rest:
        return "آیا امکانِ «%s» هست؟" % verb_phrase(rest)
    if first == "should" and rest:
        return "آیا باید «%s» انجام شود؟" % verb_phrase(rest)
    if first in ("needs", "need") and rest:
        return "آیا نیاز به «%s» هست؟" % chunk_phrase(rest)
    if first in VERBS:
        head = VERBS[first]
        if not rest:
            return head
        if rest[0] in PREPS and len(rest) > 1:
            return head + " " + chunk_phrase(rest)
        return ez(head) + " " + chunk_phrase(rest)
    return chunk_phrase(toks)


def route_text(node, env):
    """evaluate a url-route expression made of string constants, module-level names, + and simple f-strings; None when unknown."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.Name):
        return env.get(node.id)
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        a, b = route_text(node.left, env), route_text(node.right, env)
        return a + b if a is not None and b is not None else None
    if isinstance(node, ast.JoinedStr):
        out = ""
        for part in node.values:
            if isinstance(part, ast.Constant):
                out += str(part.value)
            elif isinstance(part, ast.FormattedValue):
                v = route_text(part.value, env)
                if v is None:
                    return None
                out += v
        return out
    return None


def const_env(tree):
    """module-level NAME = "string" assignments (used to evaluate url routes like P + "items/")."""
    env = {}
    for n in tree.body:
        if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name):
            v = route_text(n.value, env)
            if v is not None:
                env[n.targets[0].id] = v
    return env


def fmt_sched(expr):
    """beat schedule expression -> short Persian text."""
    e = expr.strip()
    m = re.fullmatch(r"(\d+)(\.\d+)?", e)
    if m:
        n = int(m.group(1))
        return "هر %d ثانیه" % n if n < 120 else "هر %d دقیقه" % (n // 60)
    m = re.search(r'getenv\(\s*"[A-Z_]+"\s*,\s*"(\d+)"', e)
    if m and e.startswith("float"):
        n = int(m.group(1))
        return "هر %d ثانیه (قابل‌تنظیم با env)" % n if n < 120 else "هر %d دقیقه (قابل‌تنظیم با env)" % (n // 60)
    return e[:60]


def split_sentence(name):
    return " ".join(split_name(name))


def wrap_text(text, width=96):
    out = []
    for para in text.split("\n"):
        if not para.strip():
            out.append("")
            continue
        out.extend(textwrap.wrap(para, width=width, break_long_words=False, break_on_hyphens=False) or [""])
    return out


def scrub(text):
    """make the text safe for a docstring and for the repo's source-scanning tests."""
    text = text.replace("\\", "/").replace('"""', "'''").replace("\t", " ")
    text = re.sub(r"([A-Za-z0-9_\.\]])\(", r"\1 (", text)
    low = text.lower()
    for bad in FORBIDDEN:
        if bad.lower() in low:
            text = re.sub(re.escape(bad), "…", text, flags=re.I)
            low = text.lower()
    return text.rstrip()


def doc_lines(text, indent, width=96):
    """text (may contain newlines) -> list of source lines with the docstring quotes."""
    text = scrub(text)
    body = []
    for ln in wrap_text(text, max(50, width - len(indent))):
        body.append(ln)
    if len(body) == 1:
        if body[0].endswith('"'):
            body[0] += " "
        return [indent + '"""' + body[0] + '"""']
    out = [indent + '"""' + body[0]]
    for ln in body[1:]:
        out.append((indent + ln) if ln else "")
    out.append(indent + '"""')
    return out


# ---------------------------------------------------------------------------------------------- AST helpers


def src_of(node):
    try:
        return ast.unparse(node)
    except Exception:
        return "?"


def short_const(node, limit=20):
    """default value -> short text."""
    if isinstance(node, ast.Constant):
        v = node.value
        if isinstance(v, str):
            s = v if len(v) <= limit else v[: limit - 1] + "…"
            return "«%s»" % s.replace("\n", " ")
        return repr(v)
    if isinstance(node, ast.UnaryOp) and isinstance(node.operand, ast.Constant):
        return src_of(node)
    if isinstance(node, (ast.Name, ast.Attribute)):
        s = src_of(node)
        return s if len(s) <= 24 else "…"
    if isinstance(node, (ast.List, ast.Tuple, ast.Set, ast.Dict)):
        return "[]" if isinstance(node, ast.List) and not node.elts else ("{}" if isinstance(node, ast.Dict) and not node.keys else "…")
    return "…"


def args_summary(fn, skip_self=True):
    a = fn.args
    items = []
    pos = list(getattr(a, "posonlyargs", [])) + list(a.args)
    defaults = [None] * (len(pos) - len(a.defaults)) + list(a.defaults)
    for arg, d in zip(pos, defaults):
        if skip_self and arg.arg in ("self", "cls"):
            continue
        s = arg.arg
        if arg.annotation is not None:
            ann = src_of(arg.annotation)
            if len(ann) <= 28:
                s += ": " + ann
        if d is not None:
            s += " = " + short_const(d)
        items.append(s)
    if a.vararg:
        items.append("*" + a.vararg.arg)
    for arg, d in zip(a.kwonlyargs, a.kw_defaults):
        s = arg.arg
        if arg.annotation is not None:
            ann = src_of(arg.annotation)
            if len(ann) <= 28:
                s += ": " + ann
        if d is not None:
            s += " = " + short_const(d)
        items.append(s)
    if a.kwarg:
        items.append("**" + a.kwarg.arg)
    return items


def own_walk(node):
    """walk a function body without descending into nested functions/classes/lambdas."""
    stack = list(ast.iter_child_nodes(node))
    while stack:
        n = stack.pop(0)
        yield n
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)):
            continue
        stack = list(ast.iter_child_nodes(n)) + stack


def callee_name(func):
    """dotted callee text, or None when the receiver is itself a call/subscript."""
    parts = []
    n = func
    while isinstance(n, ast.Attribute):
        parts.append(n.attr)
        n = n.value
    if isinstance(n, ast.Name):
        parts.append(n.id)
        return ".".join(reversed(parts))
    return ".".join(reversed(parts)) if parts else None


def last_attr(func):
    if isinstance(func, ast.Attribute):
        return func.attr
    if isinstance(func, ast.Name):
        return func.id
    return None


def chain_text(func):
    """attribute chain with calls collapsed: Model.objects.filter().update"""
    parts = []
    n = func
    while True:
        if isinstance(n, ast.Attribute):
            parts.append(n.attr)
            n = n.value
        elif isinstance(n, ast.Call):
            parts.append("()")
            n = n.func
        elif isinstance(n, ast.Subscript):
            parts.append("[]")
            n = n.value
        elif isinstance(n, ast.Name):
            parts.append(n.id)
            break
        else:
            break
    return ".".join(reversed(parts))


FILE_WRITE_ATTRS = {"write_text", "write_bytes", "mkdir", "unlink", "rename", "replace", "rmtree", "copy2", "copyfile", "copytree", "move", "makedirs",
                    "remove", "rmdir", "touch", "symlink_to", "truncate"}
NET_RECV = {"requests", "httpx", "urllib", "egress", "aiohttp", "urlopen", "websockets", "websocket"}
SUBPROC = {"Popen", "check_output", "check_call", "run", "call", "getoutput"}
BINARIES = {"ffmpeg", "ffprobe", "node", "npx", "blender", "git", "systemctl", "convert", "magick", "python", "pip", "npm", "curl", "wget", "nvidia-smi", "tesseract"}


def analyze_function(fn):
    """facts from a function body: effects, calls, models, returns, raises."""
    effects = []
    calls = collections.OrderedDict()
    models = collections.OrderedDict()
    raises = collections.OrderedDict()
    returns = []
    yields = False
    celery_calls = []
    has_subproc = False
    subproc_bins = []
    orm_write = False
    file_write = False
    net = False
    atomic = False
    sleeps = False
    for n in ast.walk(fn):
        if isinstance(n, ast.Attribute) and n.attr == "objects" and isinstance(n.value, ast.Name) and n.value.id[:1].isupper():
            models[n.value.id] = 1
        if isinstance(n, ast.Call):
            f = n.func
            attr = last_attr(f)
            ch = chain_text(f)
            dotted = callee_name(f)
            recv = ch.split(".")[0] if ch else ""
            if attr in ("delay", "apply_async", "send_task") and dotted:
                celery_calls.append(dotted.rsplit(".", 1)[0] if "." in dotted else dotted)
            if attr in ("save", "bulk_create", "bulk_update", "update_or_create", "get_or_create") or (
                    attr in ("create", "update", "delete") and (".objects" in ch or ".filter" in ch or ".exclude" in ch or "()" in ch and ".objects" in ch)):
                orm_write = True
            if attr in FILE_WRITE_ATTRS and attr not in ("replace", "remove", "move", "copy2") or (attr in ("replace", "remove", "move", "copy2") and recv in ("os", "shutil", "Path")):
                file_write = True
            if isinstance(f, ast.Name) and f.id == "open" and len(n.args) >= 2 and isinstance(n.args[1], ast.Constant) and isinstance(n.args[1].value, str) and any(c in n.args[1].value for c in "wax+"):
                file_write = True
            if isinstance(f, ast.Name) and f.id == "open":
                for kw in n.keywords:
                    if kw.arg == "mode" and isinstance(kw.value, ast.Constant) and isinstance(kw.value.value, str) and any(c in kw.value.value for c in "wax+"):
                        file_write = True
            if recv in NET_RECV or attr in ("urlopen",):
                net = True
            if (recv == "subprocess" and attr in SUBPROC) or attr == "Popen":
                has_subproc = True
            if attr == "sleep" and recv in ("time", "asyncio"):
                sleeps = True
            if attr in ("atomic", "select_for_update"):
                atomic = True
            if attr and attr not in CALL_NOISE and dotted and not dotted.startswith(("self.assert", "mock.", "cls.assert")):
                disp = dotted
                if len(disp) > 30:
                    disp = attr
                if disp.count(".") > 1:
                    disp = ".".join(disp.split(".")[-2:])
                calls[disp] = 1
        if isinstance(n, ast.Constant) and isinstance(n.value, str) and n.value in BINARIES:
            subproc_bins.append(n.value)
        if isinstance(n, ast.With):
            for it in n.items:
                if isinstance(it.context_expr, ast.Call) and last_attr(it.context_expr.func) == "atomic":
                    atomic = True
    for n in own_walk(fn):
        if isinstance(n, ast.Return):
            returns.append(n.value)
        elif isinstance(n, (ast.Yield, ast.YieldFrom)):
            yields = True
        elif isinstance(n, ast.Raise) and n.exc is not None:
            e = n.exc
            if isinstance(e, ast.Call):
                e = e.func
            nm = src_of(e)
            if len(nm) <= 28:
                raises[nm] = 1
    for d in fn.decorator_list:
        if "atomic" in src_of(d):
            atomic = True
    if orm_write:
        effects.append("نوشتن در دیتابیس")
    if file_write:
        effects.append("نوشتن/حذفِ فایل یا پوشه")
    if has_subproc:
        b = [x for x in dict.fromkeys(subproc_bins)][:3]
        effects.append("اجرای برنامهٔ بیرونی" + (" (%s)" % "، ".join(b) if b else ""))
    if net:
        effects.append("درخواستِ شبکه (HTTP)")
    if celery_calls:
        effects.append("صف‌کردنِ تسکِ Celery: " + "، ".join(dict.fromkeys(celery_calls[:2])))
    if atomic:
        effects.append("داخلِ تراکنش")
    if sleeps:
        effects.append("انتظار (sleep)")
    for cname in calls:
        low = cname.lower().split(".")[-1]
        if low in ("enqueue", "enqueue_durable", "defer") or low.startswith("enqueue_"):
            effects.append("افزودن به صفِ پردازش (compute)")
            break
    return dict(effects=effects, calls=list(calls)[:6], models=list(models)[:5], raises=list(raises)[:3], returns=returns, yields=yields)


def ret_summary(fn, info):
    """return description from annotation or return statements."""
    if fn.returns is not None:
        t = src_of(fn.returns)
        if t == "None":
            return ""
        return t if len(t) <= 40 else t[:37] + "…"
    kinds = []
    for v in info["returns"]:
        if v is None:
            k = "None"
        elif isinstance(v, ast.Constant):
            if v.value is None:
                k = "None"
            elif isinstance(v.value, bool):
                k = "bool"
            elif isinstance(v.value, str):
                k = "str"
            else:
                k = type(v.value).__name__
        elif isinstance(v, ast.Dict):
            keys = [k.value for k in v.keys if isinstance(k, ast.Constant) and isinstance(k.value, str)]
            k = "dict" + (" با کلیدهای " + "/".join(keys[:6]) if keys and len(keys) == len(v.keys) else "")
        elif isinstance(v, (ast.List, ast.ListComp)):
            k = "list"
        elif isinstance(v, (ast.Set, ast.SetComp)):
            k = "set"
        elif isinstance(v, (ast.DictComp,)):
            k = "dict"
        elif isinstance(v, ast.Tuple):
            k = "tuple (%d مقدار)" % len(v.elts)
        elif isinstance(v, ast.JoinedStr):
            k = "str"
        elif isinstance(v, ast.Call):
            nm = last_attr(v.func) or "?"
            k = ("Response" if nm in ("Response", "JsonResponse", "HttpResponse", "FileResponse") else "نتیجهٔ " + nm)
        elif isinstance(v, ast.Name):
            k = "مقدارِ " + v.id
        elif isinstance(v, (ast.Compare, ast.BoolOp)):
            k = "bool"
        else:
            continue
        if k not in kinds:
            kinds.append(k)
    kinds = [k for k in kinds]
    if info["yields"]:
        return "generator"
    if not kinds or kinds == ["None"]:
        return ""
    if len(kinds) > 3:
        kinds = kinds[:3] + ["…"]
    return " | ".join(kinds)


# ---------------------------------------------------------------------------------------------- class kinds


def base_names(cls):
    return [src_of(b) for b in cls.bases]


def decorator_names(node):
    return [src_of(d.func if isinstance(d, ast.Call) else d) for d in node.decorator_list]


def class_kind(cls, is_test_file, parent_kind=None):
    """classify a class by its bases/name: model, serializer, view, admin, test, command, ..."""
    bases = base_names(cls)
    btxt = " ".join(bases)
    if cls.name == "Meta":
        return "meta"
    if "BaseCommand" in btxt:
        return "command"
    if "TestCase" in btxt or (is_test_file and cls.name.endswith(("Tests", "Test", "TestCase")) and not re.search(r"(Serializer|Admin|View)", btxt)) \
            or (is_test_file and not bases and cls.name.startswith("Test")):
        return "test"
    if any(x in btxt for x in ("TextChoices", "IntegerChoices", "Enum", "StrEnum", "IntEnum")):
        return "enum"
    if "Serializer" in btxt:
        return "serializer"
    if re.search(r"(Admin|Inline)\b", btxt):
        return "admin"
    if re.search(r"(^|\W)(\w+\.)?(\w*Form)\b", btxt):
        return "form"
    if re.search(r"(View|ViewSet|APIView)\b", btxt):
        return "view"
    if "AppConfig" in btxt:
        return "appconfig"
    if "BasePermission" in btxt:
        return "permission"
    if any(b == "Model" or b.endswith(".Model") or (b.endswith("Model") and "Base" not in b and "Pydantic" not in b) or "AbstractUser" in b for b in bases):
        return "model"
    if re.search(r"(Exception|Error)\b", btxt) or cls.name.endswith(("Error", "Exception")):
        return "exception"
    if "Thread" in btxt:
        return "thread"
    if any("dataclass" in d for d in decorator_names(cls)):
        return "dataclass"
    if any(x in btxt for x in ("NamedTuple", "TypedDict")):
        return "record"
    return "plain"


def migration_header(rel, tree):
    """one-line header for a Django migration: number + what the operations do."""
    base = rel.rsplit("/", 1)[-1][:-3]
    ops = []
    for n in ast.walk(tree):
        if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "operations" for t in n.targets) and isinstance(n.value, ast.List):
            for e in n.value.elts:
                if not isinstance(e, ast.Call):
                    continue
                nm = last_attr(e.func)
                kw = {k.arg: k.value for k in e.keywords}

                def v(key, pos=None, e=e, kw=kw):
                    x = kw.get(key)
                    if x is None and pos is not None and len(e.args) > pos:
                        x = e.args[pos]
                    return x.value if isinstance(x, ast.Constant) else (src_of(x) if x is not None else "")
                if nm == "CreateModel":
                    ops.append("ایجادِ مدلِ %s" % v("name", 0))
                elif nm == "AddField":
                    ops.append("افزودنِ فیلدِ %s.%s" % (v("model_name", 0), v("name", 1)))
                elif nm == "AlterField":
                    ops.append("تغییرِ فیلدِ %s.%s" % (v("model_name", 0), v("name", 1)))
                elif nm == "RemoveField":
                    ops.append("حذفِ فیلدِ %s.%s" % (v("model_name", 0), v("name", 1)))
                elif nm == "RenameField":
                    ops.append("تغییر نامِ فیلدِ %s" % v("model_name", 0))
                elif nm == "DeleteModel":
                    ops.append("حذفِ مدلِ %s" % v("name", 0))
                elif nm in ("AddIndex", "RemoveIndex"):
                    ops.append("%s روی %s" % ("افزودنِ ایندکس" if nm == "AddIndex" else "حذفِ ایندکس", v("model_name", 0)))
                elif nm == "RunPython":
                    ops.append("اجرای کدِ پایتونی روی داده (RunPython)")
                elif nm == "RunSQL":
                    ops.append("اجرای SQL خام")
                elif nm:
                    ops.append(nm)
    app = rel.split("/")[1]
    txt = "مایگریشنِ Django «%s» از اپِ %s" % (base, app)
    if ops:
        txt += ": " + "؛ ".join(ops[:6]) + (" و %d عملیاتِ دیگر" % (len(ops) - 6) if len(ops) > 6 else "")
    return txt + "."


# ---------------------------------------------------------------------------------------------- global data


class Globals:
    def __init__(self, backend):
        self.backend = backend
        self.mod_of_path = {}
        self.path_of_mod = {}
        self.importers = collections.defaultdict(set)
        self.imports = collections.defaultdict(set)
        self.routes = collections.defaultdict(list)     # (app, ViewName) -> [route]
        self.fn_routes = collections.defaultdict(list)
        self.beat = {}
        self.prefix_of_urlmod = {}
        self._scan()

    def _scan(self):
        be = self.backend
        for top in ("apps", "services", "config"):
            for dp, dn, fn in os.walk(os.path.join(be, top)):
                dn[:] = [d for d in dn if d not in ("__pycache__", "node_modules", "migrations")]
                for f in fn:
                    if not f.endswith(".py"):
                        continue
                    p = os.path.join(dp, f)
                    rel = os.path.relpath(p, be).replace(os.sep, "/")
                    mod = rel[:-3].replace("/", ".")
                    if mod.endswith(".__init__"):
                        mod = mod[: -len(".__init__")]
                    self.mod_of_path[rel] = mod
                    self.path_of_mod[mod] = rel
        for rel, mod in list(self.mod_of_path.items()):
            try:
                src = open(os.path.join(be, rel), encoding="utf-8-sig").read()
                tree = ast.parse(src)
            except Exception:
                continue
            is_pkg = rel.endswith("__init__.py")
            pkg = mod.split(".") if is_pkg else mod.split(".")[:-1]
            for n in ast.walk(tree):
                targets = []
                if isinstance(n, ast.Import):
                    for a in n.names:
                        targets.append(a.name)
                elif isinstance(n, ast.ImportFrom):
                    if n.level:
                        base = pkg[: len(pkg) - (n.level - 1)] if n.level - 1 <= len(pkg) else []
                        basemod = ".".join(base + ([n.module] if n.module else []))
                    else:
                        basemod = n.module or ""
                    if basemod:
                        targets.append(basemod)
                    for a in n.names:
                        targets.append(basemod + "." + a.name if basemod else a.name)
                for t in targets:
                    if t in self.path_of_mod and t != mod:
                        self.importers[t].add(mod)
                        self.imports[mod].add(t)
        # url prefixes from config/urls.py
        try:
            text = open(os.path.join(be, "config", "urls.py"), encoding="utf-8").read()
            for m in re.finditer(r'path\(\s*["\']([^"\']*)["\']\s*,\s*include\(\s*["\']([\w\.]+)["\']', text):
                self.prefix_of_urlmod[m.group(2)] = m.group(1)
        except Exception:
            pass
        # beat schedule
        try:
            text = open(os.path.join(be, "config", "settings.py"), encoding="utf-8").read()
            for m in re.finditer(r'"task":\s*"([\w\.]+)"\s*,\s*\n\s*"schedule":\s*([^\n]+)', text):
                sched = m.group(2).strip().rstrip(",")
                self.beat[m.group(1)] = sched
        except Exception:
            pass

    def scan_urls(self, app):
        """routes of apps/<app>/urls*.py -> (app, view name) -> [full route]."""
        d = os.path.join(self.backend, "apps", app)
        for f in sorted(os.listdir(d)):
            if not (f.startswith("urls") or f.startswith("api_urls")) or not f.endswith(".py"):
                continue
            mod = "apps.%s.%s" % (app, f[:-3])
            prefix = self.prefix_of_urlmod.get(mod, "")
            try:
                tree = ast.parse(open(os.path.join(d, f), encoding="utf-8-sig").read())
            except Exception:
                continue
            env = const_env(tree)
            for n in ast.walk(tree):
                if isinstance(n, ast.Call) and last_attr(n.func) in ("path", "re_path") and len(n.args) >= 2:
                    rv = route_text(n.args[0], env)
                    if rv is None:
                        continue
                    route = "/" + (prefix + rv).lstrip("/")
                    v = n.args[1]
                    name = None
                    if isinstance(v, ast.Call) and last_attr(v.func) == "as_view":
                        name = last_attr(v.func.value) if isinstance(v.func, ast.Attribute) else None
                        if isinstance(v.func, ast.Attribute):
                            name = last_attr(v.func.value)
                        key = (app, name)
                        self.routes[key].append(route)
                    elif isinstance(v, (ast.Name, ast.Attribute)):
                        self.fn_routes[(app, last_attr(v))].append(route)


# ---------------------------------------------------------------------------------------------- file processing


class FileProc:
    def __init__(self, g, backend, rel, data, apps_scope):
        self.g = g
        self.rel = rel                      # path relative to backend, e.g. apps/compute/queue.py
        self.abspath = os.path.join(backend, rel)
        self.data = data
        parts = rel.split("/")
        self.app = parts[1]
        self.base = parts[-1]
        self.is_migration = "/migrations/" in rel
        self.is_test = (self.base.startswith(("tests", "test_")) or "/selftests/" in rel or "/uitest/" in rel or self.base == "tests.py"
                        or "/tests/" in rel)
        self.mod = g.mod_of_path.get(rel) or g.mod_of_path.get(rel)
        self.edits = collections.defaultdict(list)    # insert-after line -> [lines]
        self.stats = collections.Counter()
        raw = open(self.abspath, "rb").read()
        self.bom = raw.startswith(b"\xef\xbb\xbf")
        text = raw.decode("utf-8-sig")
        self.crlf = "\r\n" in text
        self.nl = "\r\n" if self.crlf else "\n"
        self.lines = io.StringIO(text, newline="").readlines()
        self.text = text
        self.tree = ast.parse(text)
        self.logical_end = {}
        self._tokenize()
        self.manual = data.get("manual", {})
        self.cmd_name = self.base[:-3] if "/management/commands/" in rel else None

    # -- tokenization: logical line ends
    def _tokenize(self):
        cur = None
        try:
            for tok in tokenize.generate_tokens(io.StringIO(self.text, newline="").readline):
                if tok.type in (tokenize.COMMENT, tokenize.NL, tokenize.INDENT, tokenize.DEDENT, tokenize.ENCODING, tokenize.ENDMARKER):
                    continue
                if cur is None:
                    cur = tok.start[0]
                if tok.type == tokenize.NEWLINE:
                    self.logical_end[cur] = tok.start[0]
                    cur = None
        except (tokenize.TokenError, IndentationError):
            pass

    # -- helpers
    def add(self, after, lines):
        self.edits[after].extend(lines)

    def indent_of(self, lineno):
        ln = self.lines[lineno - 1]
        return ln[: len(ln) - len(ln.lstrip(" \t"))]

    def has_doc(self, node):
        b = node.body
        return bool(b) and isinstance(b[0], ast.Expr) and isinstance(getattr(b[0], "value", None), ast.Constant) and isinstance(b[0].value.value, str)

    def start_line(self, node):
        ls = [node.lineno] + [d.lineno for d in getattr(node, "decorator_list", [])]
        return min(ls)

    # -- attach a docstring (or #: comment for one-liners) to a def/class
    def attach(self, node, text):
        if not text:
            return
        hdr_end = self.logical_end.get(node.lineno)
        first = node.body[0]
        if hdr_end is None:
            self.stats["skipped_nohdr"] += 1
            return
        if first.lineno <= hdr_end:
            # one-liner: comment above the first decorator/def line
            st = self.start_line(node)
            ind = self.indent_of(st)
            prev = self.lines[st - 2] if st >= 2 else ""
            if prev.lstrip().startswith("#:"):
                self.stats["already_comment"] += 1
                return
            t = scrub(text).replace("\n", " ")
            lines = [ind + "#: " + ln for ln in textwrap.wrap(t, width=max(50, 110 - len(ind)), break_long_words=False)[:3]]
            self.add(st - 1, lines)
            self.stats["comment"] += 1
            return
        ind = self.indent_of(first.lineno)
        self.add(hdr_end, doc_lines(text, ind))
        self.stats["doc_" + ("class" if isinstance(node, ast.ClassDef) else "func")] += 1

    # -- module part
    def module_names(self):
        classes, funcs = [], []
        for n in self.tree.body:
            if isinstance(n, ast.ClassDef):
                classes.append(n.name)
            elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
                funcs.append(n.name)
        return classes, funcs

    def short(self, mod):
        return mod[5:] if mod.startswith("apps.") else mod

    def map_lines(self):
        """auto «file map»: main parts, imports, importers, tests."""
        classes, funcs = self.module_names()
        out = []
        pub = [f for f in funcs if not f.startswith("_")]
        parts = ["%s" % c for c in classes[:8]] + [f for f in pub[:8]]
        extra = len(classes) + len(pub) - len(parts)
        if self.is_test:
            tcls = [c for c in classes]
            if tcls:
                out.append("کلاس‌های آزمون: " + "، ".join(tcls[:8]) + (" و %d مورد دیگر" % (len(tcls) - 8) if len(tcls) > 8 else ""))
        elif parts:
            out.append("اجزای اصلی: " + "، ".join(parts) + (" و %d مورد دیگر" % extra if extra > 0 else ""))
        mod = self.mod
        imps = sorted(m for m in self.g.imports.get(mod, ()) if m != mod and not mod.startswith(m + "."))
        imps_show = [self.short(m) for m in imps][:7]
        if imps and imps_show:
            out.append("وابسته به: " + "، ".join(imps_show) + (" و %d مورد دیگر" % (len(imps) - 7) if len(imps) > 7 else ""))
        if not self.is_test:
            users = sorted(self.g.importers.get(mod, ()))
            tests = [u for u in users if re.search(r"\.tests?(_|$|\.)|\.selftests|\.uitest", u)]
            nonlib = [u for u in users if u not in tests]
            if nonlib:
                out.append("توسط: " + "، ".join(self.short(u) for u in nonlib[:7]) + (" و %d مورد دیگر" % (len(nonlib) - 7) if len(nonlib) > 7 else ""))
            if tests:
                out.append("آزمون‌ها: " + "، ".join(self.short(u) for u in tests[:4]) + (" و %d مورد دیگر" % (len(tests) - 4) if len(tests) > 4 else ""))
        return out

    def do_module(self):
        existing = ast.get_docstring(self.tree, clean=False)
        has_doc = self.has_doc(self.tree)
        maplines = [] if self.base == "__init__.py" and not self.tree.body else self.map_lines()
        if self.is_migration:
            if has_doc:
                return
            text = ("بستهٔ مایگریشن‌های اپِ «%s» (فایل‌های شماره‌دار تغییراتِ جدول‌ها را به‌ترتیب اعمال می‌کنند)." % self.app) if self.base == "__init__.py" else migration_header(self.rel, self.tree)
            self.add_module_doc(text, [])
            return
        if has_doc:
            if not maplines:
                return
            # comment block after the docstring
            end = self.tree.body[0].end_lineno
            nxt = self.lines[end] if end < len(self.lines) else ""
            if NL_MARK in nxt:
                self.stats["map_present"] += 1
                return
            block = ["# ── " + NL_MARK + " (خودکار؛ با تغییرِ ساختار به‌روز کنید) ──"] + ["# " + scrub(x) for ln in maplines for x in textwrap.wrap(ln, width=118, break_long_words=False)]
            self.add(end, block)
            self.stats["map_comment"] += 1
            return
        head = self.data.get("headers", {}).get(self.rel) or self.default_header()
        self.add_module_doc(head, maplines)

    def default_header(self):
        """module docstring for files that have none: standard Django file names get a specific text."""
        b = self.base
        rel = self.rel
        app = self.app
        classes, funcs = self.module_names()
        if b == "__init__.py":
            return "بستهٔ پایتونیِ «%s»؛ جز علامتِ بسته بودن چیزِ دیگری در این فایل نیست." % os.path.dirname(rel).split("/")[-1]
        stem = b[:-3]
        if "/management/commands/" in rel:
            helptxt = ""
            for n in self.tree.body:
                if isinstance(n, ast.ClassDef):
                    for x in n.body:
                        if isinstance(x, ast.Assign) and isinstance(x.targets[0], ast.Name) and x.targets[0].id == "help" and isinstance(x.value, ast.Constant):
                            helptxt = str(x.value.value).strip().replace("\n", " ")
            return "فرمانِ مدیریتیِ «%s» از اپِ %s: اجرا با  python manage.py %s%s" % (stem, app, stem, (" — " + helptxt) if helptxt else ".")
        if stem == "apps":
            return "پیکربندیِ اپِ Django «%s»: نام، برچسب و (در صورتِ وجود) کارهای هنگامِ بالا آمدنِ اپ." % app
        if stem == "models":
            return ("مدل‌های دیتابیسِ اپِ «%s»: هر کلاسِ Model یک جدول است (%s). تغییرِ فیلد ⇒ python manage.py makemigrations و migrate."
                    % (app, "، ".join(classes[:10]) + (" و ..." if len(classes) > 10 else ""))) if classes else \
                "جای مدل‌های دیتابیسِ اپِ «%s»؛ این اپ مدلِ خودش را ندارد." % app
        if stem == "admin":
            regs = []
            for n in ast.walk(self.tree):
                if isinstance(n, ast.Call) and last_attr(n.func) == "register" and n.args:
                    regs.append(src_of(n.args[0]) if not isinstance(n.args[0], ast.Constant) else str(n.args[0].value))
            for n in ast.walk(self.tree):
                if isinstance(n, ast.ClassDef):
                    for d in n.decorator_list:
                        if isinstance(d, ast.Call) and last_attr(d.func) == "register" and d.args:
                            regs.append(src_of(d.args[0]))
            return "ثبتِ مدل‌های اپِ «%s» در ادمینِ جنگو (/admin/)%s." % (app, (": " + "، ".join(dict.fromkeys(regs))[:200]) if regs else "")
        if stem.startswith("urls") or stem.startswith("api_urls"):
            routes = []
            env = const_env(self.tree)
            for n in ast.walk(self.tree):
                if isinstance(n, ast.Call) and last_attr(n.func) in ("path", "re_path") and n.args:
                    rv = route_text(n.args[0], env)
                    routes.append(rv if rv is not None else src_of(n.args[0]))
            pre = self.g.prefix_of_urlmod.get("apps.%s.%s" % (app, stem), "")
            return ("مسیرهای HTTP اپِ «%s» (پیشوند: /%s): %d مسیر؛ هر مسیر به یک نما در views.py وصل است. نمونه: %s."
                    % (app, pre, len(routes), "، ".join(routes[:6])))
        if stem == "views":
            return "نماهای HTTP/API اپِ «%s» (DRF): %s. مسیرها در urls.py به این نماها وصل می‌شوند." % (app, "، ".join(classes[:8] + funcs[:4]))
        if stem == "serializers":
            return "سریالایزرهای DRF اپِ «%s»: تبدیلِ مدل‌ها به JSON و اعتبارسنجیِ ورودیِ API (%s)." % (app, "، ".join(classes[:8]))
        if stem == "tasks":
            return "تسک‌های Celery اپِ «%s» (کارهای پس‌زمینه و زمان‌بندی‌شده): %s." % (app, "، ".join(funcs[:8]))
        if stem == "tests":
            return "آزمون‌های اپِ «%s» (اجرا: python manage.py test apps.%s)." % (app, app)
        return "فایلِ «%s» از اپِ %s." % (stem, app)

    def add_module_doc(self, head, maplines):
        if not head:
            return
        text = head.strip()
        if maplines:
            text += "\n\n" + NL_MARK + " (خودکار):\n" + "\n".join(maplines)
        # insert after shebang / coding lines
        pos = 0
        while pos < len(self.lines) and pos < 2 and (self.lines[pos].startswith("#!") or re.match(r"#.*coding[:=]", self.lines[pos])):
            pos += 1
        dl = doc_lines(text, "")
        if pos < len(self.lines) and self.lines[pos].strip():
            dl.append("")
        self.add(pos, dl)
        self.stats["doc_module"] += 1

    # -- classes / functions
    def walk(self, body, cls_stack, in_func=False):
        for n in body:
            if isinstance(n, ast.ClassDef):
                kind = class_kind(n, self.is_test, cls_stack[-1][0] if cls_stack else None)
                if not self.has_doc(n):
                    key = "%s::%s" % (self.rel, ".".join([c[1] for c in cls_stack] + [n.name]))
                    text = self.manual.get(key) or self.class_doc(n, kind, cls_stack)
                    self.attach(n, text)
                self.walk(n.body, cls_stack + [(kind, n.name)], in_func)
            elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
                if not self.has_doc(n):
                    key = "%s::%s" % (self.rel, ".".join([c[1] for c in cls_stack] + [n.name]))
                    text = self.manual.get(key) or self.func_doc(n, cls_stack, in_func)
                    self.attach(n, text)
                self.walk(n.body, cls_stack, True)
            elif isinstance(n, (ast.If, ast.Try, ast.With, ast.For, ast.While, ast.AsyncWith, ast.AsyncFor)):
                for fld in ("body", "orelse", "finalbody"):
                    sub = getattr(n, fld, None)
                    if sub:
                        self.walk(sub, cls_stack, in_func)
                for h in getattr(n, "handlers", []) or []:
                    self.walk(h.body, cls_stack, in_func)

    # class docs
    def class_doc(self, n, kind, stack):
        name = n.name
        toks = [t for t in split_name(name)]
        bases = base_names(n)
        if kind == "meta":
            items = []
            for s in n.body:
                if isinstance(s, ast.Assign) and isinstance(s.targets[0], ast.Name):
                    items.append(s.targets[0].id)
            parent = stack[-1][1] if stack else ""
            return "تنظیماتِ Django برای «%s»%s." % (parent, (": " + "، ".join(items[:8])) if items else "")
        if kind == "test":
            core = [t for t in toks if t not in ("tests", "test", "case")]
            nt = sum(1 for s in n.body if isinstance(s, (ast.FunctionDef, ast.AsyncFunctionDef)) and s.name.startswith("test"))
            ph = chunk_phrase(core) if core else name
            return "گروهِ آزمون‌های «%s» — %d آزمون." % (ph, nt) if nt else "گروهِ آزمونِ «%s»." % ph
        if kind == "command":
            helptxt = ""
            for s in n.body:
                if isinstance(s, ast.Assign) and isinstance(s.targets[0], ast.Name) and s.targets[0].id == "help" and isinstance(s.value, ast.Constant):
                    helptxt = str(s.value.value).strip().replace("\n", " ")
            cn = self.cmd_name or "?"
            return "فرمانِ مدیریتی: python manage.py %s%s" % (cn, (" — " + helptxt[:160]) if helptxt else ".")
        if kind == "model":
            fields, rels = [], []
            for s in n.body:
                if isinstance(s, (ast.Assign, ast.AnnAssign)):
                    tgt = s.targets[0] if isinstance(s, ast.Assign) else s.target
                    val = s.value
                    if isinstance(tgt, ast.Name) and isinstance(val, ast.Call):
                        cn = last_attr(val.func) or ""
                        if cn.endswith("Field") or cn in ("ForeignKey", "OneToOneField", "ManyToManyField"):
                            t = cn[:-5] if cn.endswith("Field") else cn
                            if cn in ("ForeignKey", "OneToOneField", "ManyToManyField") and val.args:
                                a0 = val.args[0]
                                tgtname = a0.value if isinstance(a0, ast.Constant) else src_of(a0)
                                fields.append("%s→%s" % (tgt.id, str(tgtname).split(".")[-1]))
                            else:
                                fields.append(tgt.id)
            abstract = any(isinstance(s, ast.ClassDef) and s.name == "Meta" and any(isinstance(x, ast.Assign) and isinstance(x.targets[0], ast.Name) and x.targets[0].id == "abstract" for x in s.body) for s in n.body)
            table = "%s_%s" % (self.app, name.lower())
            txt = "مدلِ دیتابیس «%s»%s" % (chunk_phrase(toks), " (انتزاعی؛ پایهٔ مدل‌های دیگر)" if abstract else " — جدولِ %s" % table)
            if fields:
                txt += ". فیلدها: " + "، ".join(fields[:14]) + (" و %d فیلدِ دیگر" % (len(fields) - 14) if len(fields) > 14 else "")
            meths = [s.name for s in n.body if isinstance(s, ast.FunctionDef) and not s.name.startswith("__")]
            if meths:
                txt += ". متدها: " + "، ".join(meths[:8]) + (" و ..." if len(meths) > 8 else "")
            return txt + "."
        if kind == "serializer":
            model, fields = "", ""
            for s in n.body:
                if isinstance(s, ast.ClassDef) and s.name == "Meta":
                    for x in s.body:
                        if isinstance(x, ast.Assign) and isinstance(x.targets[0], ast.Name):
                            if x.targets[0].id == "model":
                                model = src_of(x.value)
                            elif x.targets[0].id == "fields":
                                if isinstance(x.value, (ast.List, ast.Tuple)):
                                    fields = "، ".join(e.value for e in x.value.elts if isinstance(e, ast.Constant))
                                elif isinstance(x.value, ast.Constant):
                                    fields = str(x.value.value)
            txt = "سریالایزرِ DRF «%s» — تبدیلِ داده بین API و پایتون" % chunk_phrase([t for t in toks if t != "serializer"])
            if model:
                txt += "؛ مدل: " + model
            if fields:
                txt += "؛ فیلدها: " + (fields if len(fields) < 140 else fields[:137] + "…")
            return txt + "."
        if kind == "view":
            routes = self.g.routes.get((self.app, name), [])
            meths = [s.name.upper() for s in n.body if isinstance(s, ast.FunctionDef) and s.name in ("get", "post", "put", "patch", "delete")]
            txt = "نمای API «%s»" % chunk_phrase([t for t in toks if t != "view"])
            if routes:
                txt += "؛ مسیر: " + "، ".join(routes[:3]) + (" و %d مسیرِ دیگر" % (len(routes) - 3) if len(routes) > 3 else "")
            if meths:
                txt += "؛ متدها: " + "، ".join(meths)
            perm = ""
            for s in n.body:
                if isinstance(s, ast.Assign) and isinstance(s.targets[0], ast.Name) and s.targets[0].id == "permission_classes":
                    perm = src_of(s.value)
            if perm:
                txt += "؛ دسترسی: " + perm.strip("[]()")[:60]
            return txt + "."
        if kind == "admin":
            ld = ""
            for s in n.body:
                if isinstance(s, ast.Assign) and isinstance(s.targets[0], ast.Name) and s.targets[0].id == "list_display" and isinstance(s.value, (ast.Tuple, ast.List)):
                    ld = "، ".join(e.value for e in s.value.elts if isinstance(e, ast.Constant))
            reg = [src_of(d) for d in n.decorator_list if "register" in src_of(d)]
            txt = "پیکربندیِ ادمینِ جنگو برای «%s»" % chunk_phrase([t for t in toks if t != "admin"])
            if reg:
                txt += " (%s)" % reg[0].replace("admin.register", "register")
            if ld:
                txt += "؛ ستون‌ها: " + ld[:120]
            return txt + "."
        if kind == "appconfig":
            has_ready = any(isinstance(x, ast.FunctionDef) and x.name == "ready" for x in n.body)
            return "پیکربندیِ اپِ Django «%s»%s." % (self.app, "؛ متدِ ready هنگامِ بالا آمدنِ اپ اجرا می‌شود" if has_ready else " (نام، برچسب و نامِ نمایشی)")
        if kind == "exception":
            return "خطای اختصاصی «%s»؛ از %s." % (chunk_phrase([t for t in toks if t not in ("error", "exception")]) or name, "، ".join(bases) or "Exception")
        if kind == "enum":
            vals = [s.targets[0].id for s in n.body if isinstance(s, ast.Assign) and isinstance(s.targets[0], ast.Name)]
            return "فهرستِ گزینه‌ها (enum) «%s»: %s." % (chunk_phrase(toks), "، ".join(vals[:10]) + (" ..." if len(vals) > 10 else ""))
        if kind == "dataclass":
            flds = [s.target.id for s in n.body if isinstance(s, ast.AnnAssign) and isinstance(s.target, ast.Name)]
            return "ساختارِ داده (dataclass) «%s»%s." % (chunk_phrase(toks), ("؛ فیلدها: " + "، ".join(flds[:10])) if flds else "")
        if kind == "record":
            return "ساختارِ دادهٔ «%s» (%s)." % (chunk_phrase(toks), "، ".join(bases))
        if kind == "permission":
            return "کلاسِ دسترسیِ DRF «%s»؛ تعیین می‌کند چه کسی به این نما دسترسی دارد." % chunk_phrase([t for t in toks if t != "permission"])
        if kind == "form":
            return "فرمِ جنگو «%s»." % chunk_phrase(toks)
        if kind == "thread":
            return "رشتهٔ پس‌زمینه (Thread) «%s»." % chunk_phrase(toks)
        # plain
        meths = [s.name for s in n.body if isinstance(s, (ast.FunctionDef, ast.AsyncFunctionDef)) and not s.name.startswith("_")]
        attrs = []
        for s in n.body:
            if isinstance(s, ast.Assign) and isinstance(s.targets[0], ast.Name) and not s.targets[0].id.startswith("_"):
                attrs.append(s.targets[0].id)
        txt = "کلاسِ «%s»" % chunk_phrase(toks)
        if bases:
            txt += " (زیرکلاسِ %s)" % "، ".join(bases[:3])
        if attrs:
            txt += "؛ ویژگی‌ها: " + "، ".join(attrs[:8]) + (" ..." if len(attrs) > 8 else "")
        if meths:
            txt += "؛ متدهای عمومی: " + "، ".join(meths[:8]) + (" ..." if len(meths) > 8 else "")
        return txt + "."

    # function docs
    def func_doc(self, n, stack, in_func):
        name = n.name
        kind = stack[-1][0] if stack else None
        decos = decorator_names(n)
        dtxt = " ".join(decos)
        info = analyze_function(n)
        # --- test methods
        if self.is_test and name in TEST_METHODS:
            return TEST_METHODS[name]
        if kind == "test" or (self.is_test and name.startswith("test")):
            if name in TEST_METHODS:
                return TEST_METHODS[name]
            if name.startswith("test"):
                sent = split_sentence(name)[5:].strip() if split_sentence(name).startswith("test ") else split_sentence(name)
                return "آزمون: %s." % (sent or name)
        # --- special names
        if name in DUNDER:
            txt = DUNDER[name]
            if name == "__init__":
                attrs = []
                for x in ast.walk(n):
                    if isinstance(x, (ast.Assign, ast.AnnAssign)):
                        tg = x.targets if isinstance(x, ast.Assign) else [x.target]
                        for t in tg:
                            if isinstance(t, ast.Attribute) and isinstance(t.value, ast.Name) and t.value.id == "self" and t.attr not in attrs:
                                attrs.append(t.attr)
                a = args_summary(n)
                if a:
                    txt += " ورودی: " + "، ".join(a[:7]) + ("، …" if len(a) > 7 else "") + "."
                if attrs:
                    txt += " ویژگی‌ها: " + "، ".join(attrs[:8]) + (" ..." if len(attrs) > 8 else "") + "."
            return txt
        table = {"model": MODEL_METHODS, "view": VIEW_METHODS, "serializer": SERIALIZER_METHODS, "command": COMMAND_METHODS,
                 "appconfig": APPCONFIG_METHODS, "permission": VIEW_METHODS, "admin": {}}.get(kind, {})
        if kind == "view" and name in ("get", "post", "put", "patch", "delete", "head", "options"):
            cls = stack[-1][1]
            routes = self.g.routes.get((self.app, cls), [])
            txt = "%s." % VIEW_METHODS[name]
            if routes:
                txt = "%s — %s." % (VIEW_METHODS[name], routes[0])
            return self._tail(txt, n, info, name, with_io=True, skip_args=True)
        if name in table and table[name]:
            txt = table[name]
            return self._tail(txt, n, info, name, with_io=(kind in ("serializer",)), skip_args=(kind in ("model", "appconfig")))
        if kind == "command" and name == "handle":
            return self._tail("اجرای فرمانِ مدیریتی «%s» (کارِ اصلیِ فرمان)." % (self.cmd_name or ""), n, info, name, with_io=False, skip_args=True)
        # --- generic
        toks = split_name(name)
        head = ""
        if "shared_task" in dtxt or re.search(r"\b(app\.)?task\b", dtxt):
            full = "%s.%s" % (self.mod, name)
            sched = self.g.beat.get(full)
            head = "تسکِ Celery: "
            tail = ""
            if sched:
                tail = " زمان‌بندی (beat): %s." % fmt_sched(sched)
            phrase = verb_phrase(toks) or name
            return self._tail(head + phrase + "." + tail, n, info, name)
        if "receiver" in dtxt:
            return self._tail("دریافت‌کنندهٔ سیگنالِ Django: %s." % (verb_phrase(toks) or name), n, info, name)
        if "api_view" in dtxt:
            m = re.search(r"api_view\(\s*\[([^\]]*)\]", " ".join(src_of(d) for d in n.decorator_list))
            meth = m.group(1).replace("'", "").replace('"', "").replace(" ", "") if m else ""
            routes = self.g.fn_routes.get((self.app, name), [])
            txt = "نمای API (تابعی)%s: %s." % ((" — متدها: " + meth) if meth else "", verb_phrase(toks) or name)
            if routes:
                txt += " مسیر: " + "، ".join(routes[:2]) + "."
            return self._tail(txt, n, info, name)
        if "property" in dtxt and "cached" not in dtxt:
            return self._tail("ویژگیِ محاسبه‌شده (property): %s." % (verb_phrase(toks) or name), n, info, name, skip_args=True)
        if "cached_property" in dtxt:
            return self._tail("ویژگیِ محاسبه‌شده با کَش (cached_property): %s." % (verb_phrase(toks) or name), n, info, name, skip_args=True)
        phrase = verb_phrase(toks) if toks else name
        if not re.search(r"[؀-ۿ]", phrase):
            phrase = ("متدِ «%s»" if stack else "تابعِ «%s»") % " ".join(toks)
        extra = []
        if name.startswith("_") and not name.startswith("__"):
            extra.append("داخلی")
        if in_func:
            extra.append("تودرتو")
        if "staticmethod" in dtxt:
            extra.append("static")
        if "classmethod" in dtxt:
            extra.append("classmethod")
        if "contextmanager" in dtxt:
            extra.append("مدیرِ زمینه برای with")
        if "lru_cache" in dtxt or re.search(r"\bcache\b", dtxt):
            extra.append("نتیجه کَش می‌شود")
        if isinstance(n, ast.AsyncFunctionDef):
            extra.append("async")
        txt = phrase.rstrip(".؟") + ("؟" if phrase.endswith("؟") else ".")
        if extra:
            txt += " (" + "، ".join(extra) + ")"
        return self._tail(txt, n, info, name)

    def _tail(self, first, n, info, name, with_io=True, skip_args=False):
        """compose: first sentence + inputs/outputs + effects/calls."""
        out = [first]
        if with_io:
            a = [] if skip_args else args_summary(n)
            ret = ret_summary(n, info)
            seg = []
            if a:
                seg.append("ورودی: " + "، ".join(a[:7]) + ("، …" if len(a) > 7 else ""))
            if ret:
                seg.append("خروجی: " + ret)
            if seg:
                out.append("؛ ".join(seg) + ".")
        seg = []
        if info["effects"]:
            seg.append("اثر: " + "؛ ".join(info["effects"][:3]))
        if info["models"]:
            seg.append("مدل‌ها: " + "، ".join(info["models"]))
        if info["raises"]:
            seg.append("خطا: " + "، ".join(info["raises"]))
        if info["calls"]:
            seg.append("فراخوانی‌ها: " + "، ".join(info["calls"]))
        if seg:
            out.append("؛ ".join(seg) + ".")
        body_len = (n.end_lineno or n.lineno) - n.lineno
        if body_len <= 3:                       # tiny function: keep it to the first two lines
            out = out[:2]
        formula = self.formula(n) if not self.is_test else ""
        if formula:
            out.append(formula)
        note = self.code_note(n) if not self.is_test else ""
        if note:
            out.append("یادداشتِ کد: " + note)
        return "\n".join(out)

    def formula(self, n):
        """for a function whose body is one statement: that statement (short) — it says exactly what the helper does."""
        stmts = n.body
        if len(stmts) != 1:
            return ""
        st = stmts[0]
        if isinstance(st, ast.Return) and st.value is not None:
            txt, label = src_of(st.value), "برمی‌گرداند"
        elif isinstance(st, ast.Expr) and isinstance(st.value, ast.Call):
            txt, label = src_of(st.value), "کار"
        else:
            return ""
        txt = " ".join(txt.split())
        if len(txt) > 110 or re.search(r"\blink\s*=|/stores/|\\", txt):
            return ""
        return "%s: %s" % (label, txt)

    def code_note(self, n):
        """text of the human comment right above the def/decorators or between the header and the first statement."""
        lines = []
        st = self.start_line(n)
        i = st - 2
        above = []
        while i >= 0 and self.lines[i].strip().startswith("#"):
            above.append(self.lines[i].strip().lstrip("#:").strip())
            i -= 1
        above.reverse()
        lines.extend(above)
        hdr_end = self.logical_end.get(n.lineno)
        if hdr_end and n.body and n.body[0].lineno > hdr_end:
            j = hdr_end
            while j < n.body[0].lineno - 1 and j < len(self.lines):
                t = self.lines[j].strip()
                if t.startswith("#"):
                    lines.append(t.lstrip("#:").strip())
                elif t:
                    break
                j += 1
        keep = []
        for t in lines:
            if not t or re.search(r"[─━═=-]{4,}|^(noqa|type:|pragma|pylint|fmt:|isort|TODO|FIXME)", t) or len(t) < 6:
                continue
            keep.append(t)
        return " ".join(keep)[:220].rstrip()

    # -- run
    def run(self):
        self.do_module()
        self.walk(self.tree.body, [])
        return self

    def render(self):
        if not self.edits:
            return None
        out = list(self.lines)
        nl = self.nl
        for after in sorted(self.edits, reverse=True):
            ins = [ln + nl for ln in self.edits[after]]
            if after > 0 and not out[after - 1].endswith(NEWLINES):
                out[after - 1] += nl                  # the file's last line had no newline
            out[after:after] = ins
        text = "".join(out)
        return (BOM_CHAR if self.bom else "") + text


def load_data(datadir):
    """merge every docdata*.py of the data dir: HEADERS (module docstrings), MANUAL (docstring overrides), PURPOSE (FILES text)."""
    data = {"headers": {}, "manual": {}, "purpose": {}}
    for name in sorted(os.listdir(datadir)):
        if not (name.startswith("docdata") and name.endswith(".py")):
            continue
        ns = {}
        exec(compile(open(os.path.join(datadir, name), encoding="utf-8").read(), name, "exec"), ns)
        for key in ("headers", "manual", "purpose"):
            data[key].update(ns.get(key.upper(), {}))
            data[key].update((ns.get("DATA") or {}).get(key, {}))
    return data


#: Markers (in the first lines of a file) of a GENERATED module: such a file is never commented by this tool.
GENERATED_MARKS = ("فایلِ تولیدشده", "دستی ویرایش نکنید", "DO NOT EDIT", "do not edit by hand")


def process(args):
    backend = os.path.join(args.root, "backend")
    g = Globals(backend)
    data = load_data(args.data) if args.data else {}
    apps = args.apps.split(",")
    total = collections.Counter()
    changed = []
    for app in apps:
        g.scan_urls(app)
    for app in apps:
        for dp, dn, fn in os.walk(os.path.join(backend, "apps", app)):
            dn[:] = sorted(d for d in dn if d != "__pycache__")
            for f in sorted(fn):
                if not f.endswith(".py"):
                    continue
                p = os.path.join(dp, f)
                rel = os.path.relpath(p, backend).replace(os.sep, "/")
                if args.only and rel not in args.only:
                    continue
                with open(p, "rb") as fh:
                    head = fh.read(1500).decode("utf-8", "replace")
                if any(m in head for m in GENERATED_MARKS):
                    # a generated file is compared byte for byte with the generator output by a test: never touch it
                    print("SKIP-GENERATED", rel)
                    continue
                try:
                    fp = FileProc(g, backend, rel, data, apps)
                except SyntaxError as e:
                    print("SYNTAX", rel, e)
                    continue
                fp.run()
                new = fp.render()
                total.update(fp.stats)
                if new is not None:
                    changed.append(rel)
                    if not args.dry:
                        with open(p, "wb") as fh:
                            fh.write(new.encode("utf-8"))
    print("changed files:", len(changed))
    print(dict(total))
    return changed


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default="/root/stage/docsnm2")
    ap.add_argument("--apps", required=True)
    ap.add_argument("--data", default="")
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--only", action="append", default=[])
    process(ap.parse_args())
