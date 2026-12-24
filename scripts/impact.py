"""Blast radius tất định: thay đổi → symbol bị đổi → nơi gọi → test phủ → chạy. Ảnh hưởng phải được chạy, không đoán.

    python3 impact.py [--base <ref>] [--files a.py b.py] [--run] [--json] [--root .]

- File đổi: `--files` (cả file) hoặc `git diff <base>` + file chưa track (mặc định base = HEAD: thay đổi chưa commit).
- Symbol đổi: symbol ctags gần nhất phía trên mỗi dòng đổi (`git diff -U0`); file mới / `--files` → mọi symbol.
  Thiếu ctags → chỉ dùng tên module (tên file).
- Nơi gọi, theo thứ tự chính xác giảm dần (`engine` ghi tầng đã dùng cho từng file):
  1. `scip`: có `.sdlc/index/index.scip` (sinh bởi `stack.commands.scip_index`, xem code_index.py) và file có trong index →
     symbol đổi = định nghĩa SCIP gần nhất phía trên dòng đổi; nơi gọi = file có tham chiếu tới **đúng symbol đó** (đã phân giải
     kiểu, như Find Usages của IDE). File sửa sau khi sinh index → coi mọi định nghĩa trong file là đổi (dòng có thể lệch).
     File code không có trong index (vd `.vue` — scip-typescript không đọc) → vẫn tìm bằng grep như tầng 2.
  2. `grep`: file code có `git grep -w` tên symbol **và** nhắc tên module của file đổi (import; Go / Java...: cả tên thư mục);
     Java / Kotlin / Go / C# / Scala / Swift: cùng thư mục cũng tính. Tên ngắn (< 4 ký tự), dunder, hoặc khớp > 50 file → bỏ
     (quá chung, ghi vào `too_common`). Có tree-sitter (`pip install tree-sitter tree-sitter-language-pack`) → `grep+tree-sitter`:
     bỏ chỗ khớp chỉ nằm trong comment / chuỗi.
- Test: test gọi trực tiếp / nhắc tên module + test cùng tên (`test_scope`) + IT / E2E khai `covers:`. File bị ảnh hưởng không có test nào
  → `untested` (cần reviewer / tester probe).
- ID: task trong state có `files` chứa file đổi → task + chuỗi truy vết lên (DD, REQ...).
- `--run`: `stack.commands.test_changed` với test tìm được (không có → `stack.commands.test`).
Exit: 0 ok · 1 test fail · 2 lỗi.
"""
import json
import os
import re
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sdlc_common as c  # noqa: E402
import test_scope as ts  # noqa: E402

MAX_HITS = 50
PACKAGE_EXT = {".java", ".kt", ".go", ".cs", ".scala", ".swift"}  # cùng package dùng nhau không cần import
HUNK = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@", re.M)


def git(root, *args):
    p = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, timeout=120)
    if p.returncode not in (0, 1):  # grep không khớp = 1
        raise RuntimeError(p.stderr.strip() or "git lỗi: " + " ".join(args))
    return p.stdout


def changed_lines(root, base):
    """{file: set(dòng) | None (cả file)} của thay đổi so với base, kèm file chưa track."""
    out = {}
    for f in git(root, "diff", "--name-only", "--diff-filter=d", base).split():
        out[f] = {int(m.group(1)) + i for m in HUNK.finditer(git(root, "diff", "-U0", base, "--", f))
                  for i in range(max(int(m.group(2) or 1), 1))}
    for f in git(root, "ls-files", "--others", "--exclude-standard").split():
        out[f] = None
    return out


def symbols(root, files):
    """{file: [(dòng, tên)]} — rỗng nếu thiếu ctags."""
    if not shutil.which("ctags") or not files:
        return {}
    import code_index
    out = {}
    for s in code_index.run_ctags(root, files, None):
        out.setdefault(s["path"], []).append((s["line"], s["name"]))
    return {f: sorted(v) for f, v in out.items()}


def _varint(b, i):
    r = sh = 0
    while True:
        x = b[i]
        i += 1
        r |= (x & 0x7F) << sh
        sh += 7
        if x < 0x80:
            return r, i


def _fields(b):
    """Giải mã protobuf tối giản: (số field, giá trị int | bytes) — đủ cho SCIP, không cần thư viện protobuf."""
    i = 0
    while i < len(b):
        k, i = _varint(b, i)
        w = k & 7
        if w == 0:
            v, i = _varint(b, i)
        elif w == 2:
            n, i = _varint(b, i)
            v, i = b[i:i + n], i + n
        elif w in (1, 5):
            v, i = None, i + (8 if w == 1 else 4)
        else:
            raise ValueError(f"SCIP hỏng (wire type {w})")
        yield k >> 3, v


def read_scip(path):
    """{file: [(dòng 1-based, roles, symbol)]} từ index.scip (Index.documents=2 · Document.relative_path=1, occurrences=2 ·
    Occurrence.symbol=2, symbol_roles=3, range: packed [dòng, ...]=1 hoặc message {1: dòng, ...}=8 / 9 (scip-go, bản mới)).
    Bỏ symbol local (chỉ trong một file)."""
    docs = {}
    for f, d in _fields(open(path, "rb").read()):
        if f != 2:
            continue
        rel, occ = "", []
        for g, v in _fields(d):
            if g == 1:
                rel = v.decode()
            elif g == 2:
                o, line = {}, None
                for h, x in _fields(v):
                    if h == 1 and line is None:
                        line = _varint(x, 0)[0] if isinstance(x, bytes) else x  # packed / không packed
                    elif h in (8, 9) and line is None:
                        line = dict(_fields(x)).get(1, 0)  # proto3: dòng 0 bị lược
                    elif h in (2, 3):
                        o[h] = x
                sym = (o.get(2) or b"").decode()
                if sym and not sym.startswith("local ") and line is not None:
                    occ.append((line + 1, o.get(3) or 0, sym))
        docs[rel] = occ
    return docs


def scip_name(sym):
    """Tên ngắn: …/Cart#add(). → add · module: `src.pricing`/__init__: / src/`pricing.ts`/ / `example.com/x/pricing`/ → pricing."""
    d = sym.split(" ", 4)[-1]
    if d.endswith("/__init__:"):
        return d[:-len("/__init__:")].strip("`").split(".")[-1]
    if d.endswith("/"):
        return os.path.splitext(os.path.basename(d.rstrip("/").replace("`", "")))[0]
    w = re.findall(r"[\w$]+", d)
    return w[-1] if w else sym


def scip_touched(occ, lines):
    """Định nghĩa (role & 1) trong file; bỏ tham số / type param (đuôi `)` `]`)."""
    defs = sorted((ln, s) for ln, r, s in occ if r & 1 and not s.endswith((")", "]")))
    return touched(defs, lines)


_TS_LANG = {".py": "python", ".js": "javascript", ".jsx": "javascript", ".mjs": "javascript", ".cjs": "javascript",
            ".ts": "typescript", ".tsx": "tsx", ".java": "java", ".kt": "kotlin", ".kts": "kotlin", ".cs": "csharp",
            ".go": "go", ".rb": "ruby", ".php": "php", ".rs": "rust", ".dart": "dart", ".scala": "scala", ".swift": "swift"}
_parsers, _idents = {}, {}


def ts_parser(ext):
    """Parser tree-sitter cho đuôi file, None nếu thiếu thư viện / ngôn ngữ (vue, svelte: script nhúng → không lọc)."""
    name = _TS_LANG.get(ext)
    if name not in _parsers:
        _parsers[name] = None
        try:
            import tree_sitter
            try:
                from tree_sitter_language_pack import get_language
                lang = get_language(name)
            except Exception:  # gói lẻ chính thức: tree-sitter-python, tree-sitter-java...
                import importlib
                lang = tree_sitter.Language(importlib.import_module("tree_sitter_" + name).language())
            _parsers[name] = tree_sitter.Parser(lang)
        except Exception:
            pass
    return _parsers[name]


def idents(root, f):
    """Tên định danh thật trong file (không tính comment / chuỗi), None nếu không parse được."""
    if f not in _idents:
        p = ts_parser(os.path.splitext(f)[1].lower()) if f.endswith(tuple(_TS_LANG)) else None
        out = None
        if p:
            out, stack = set(), [p.parse(open(os.path.join(root, f), "rb").read()).root_node]
            while stack:
                n = stack.pop()
                if n.type.endswith("identifier") or n.type in ("name", "constant"):
                    out.add(n.text.decode("utf-8", "replace"))
                stack.extend(n.children)
        _idents[f] = out
    return _idents[f]


def touched(syms, lines):
    if lines is None:
        return {n for _, n in syms}
    out = set()
    for ln in lines:
        above = [n for l, n in syms if l <= ln]
        if above:
            out.add(above[-1])
    return out


def grep_files(root, name):
    return [f for f in git(root, "grep", "-l", "-w", "-F", "--untracked", "-e", name).split() if ts.is_code(f)]


def analyze(root, changes):
    code = [f for f in changes if ts.is_code(f) and os.path.isfile(os.path.join(root, f))]
    src = [f for f in code if not ts.is_test(f)]
    syms = symbols(root, src)
    names, too_common, callers, cache = {}, set(), {}, {}

    def grep(n):
        if n not in cache:
            cache[n] = grep_files(root, n) if len(n) >= 4 and not n.startswith("__") else []
            if len(cache[n]) > MAX_HITS:
                too_common.add(n)
                cache[n] = []
        return cache[n]

    scip_p = c.sdlc_path(root, "index", "index.scip")
    docs = read_scip(scip_p) if os.path.isfile(scip_p) else {}
    refs_of, engine = {}, {}
    for d, occ in docs.items():
        for _, r, s in occ:
            if not r & 1:
                refs_of.setdefault(s, set()).add(d)

    for f in src:
        stem = os.path.splitext(os.path.basename(f))[0]
        # Dùng symbol của f từ file khác phải import f (nhắc tên module / thư mục) — trừ ngôn ngữ theo package
        pkg = os.path.splitext(f)[1].lower() in PACKAGE_EXT
        refs = set(grep(stem)) | (set(grep(os.path.basename(os.path.dirname(f)))) if pkg else set())
        indexed = f in docs
        if indexed:
            stale = os.path.getmtime(os.path.join(root, f)) > os.path.getmtime(scip_p)
            engine[f] = "scip"
            check = set()
            for sym in scip_touched(docs[f], None if stale else changes[f]):
                n = scip_name(sym)
                check.add(n)
                names.setdefault(n, set()).add(f)
                for h in refs_of.get(sym, ()):
                    if h != f and ts.is_code(h):
                        callers.setdefault(h, set()).add(n)
        else:
            engine[f] = "grep+tree-sitter" if ts_parser(os.path.splitext(f)[1].lower()) else "grep"
            check = touched(syms.get(f, []), changes[f]) | {stem}
        # Có SCIP: grep chỉ cho file nằm ngoài index (vd .vue — scip-typescript không đọc)
        for n in check:
            names.setdefault(n, set()).add(f)
            hits = grep(n) if n == stem else [h for h in grep(n) if (idents(root, h) is None or n in idents(root, h))]
            for h in hits:  # stem không lọc: import JS / Go nằm trong chuỗi
                if h != f and not (indexed and h in docs) and (h in refs or (pkg and os.path.dirname(h) == os.path.dirname(f))):
                    callers.setdefault(h, set()).add(n)
    affected = sorted(set(src) | {h for h in callers if not ts.is_test(h)})
    direct = {h for h in callers if ts.is_test(h)} | {f for f in code if ts.is_test(f)}
    source = c.get(c.load_project(root)[0], "paths.source", ".")
    sc = ts.scope(root, affected, source)
    cmap = ts.covers_map(root, ts._index(root, source)) if affected else []
    tested = {}
    for f in affected:
        stem = os.path.splitext(os.path.basename(f))[0]
        hit = {t for t in sc["test_files"] if os.path.basename(t) in ts.counterparts(stem, os.path.splitext(f)[1].lower())}
        hit |= {t for pat, t in cmap if ts._covered(f, pat)}
        hit |= {t for t in direct if any(f in names.get(n, ()) for n in callers.get(t, ()))}
        hit |= {t for t in grep(stem) if ts.is_test(t)}  # test nhắc tên module (vd nơi gọi bậc 2)
        tested[f] = sorted(hit)
    tests = sorted(set(sc["test_files"]) | direct | {t for v in tested.values() for t in v})
    return {
        "changed": sorted(changes),
        "symbols": {f: sorted(n for n, fs in names.items() if f in fs) for f in src},
        "callers": {h: sorted(v) for h, v in sorted(callers.items())},
        "too_common": sorted(too_common),
        "engine": engine,
        "affected": affected,
        "tests": tests,
        "untested": [f for f in affected if not tested[f] and not ts.NO_TEST.search(f)],
        "ids": linked_ids(root, src),
    }


def linked_ids(root, files):
    import trace_check
    try:
        g, _, state = trace_check.build(root)
    except ValueError:
        return []
    ids = set()
    for t in c.get(state, "tasks", []) or []:
        if isinstance(t, dict) and t.get("id") and set(t.get("files") or []) & set(files):
            ids |= {str(t["id"])} | g.closure(str(t["id"]))
    return sorted(ids)


def run_tests(root, rep):
    profile = c.load_project(root)[0]
    scoped = c.get(profile, "stack.commands.test_changed", "")
    sc = {"files": rep["affected"], "changed_tests": [], "test_files": rep["tests"]}
    if scoped and (rep["tests"] or "files" in ts.needs(scoped)):
        cmd = ts.render(scoped, sc, root)
    else:
        cmd = c.get(profile, "stack.commands.test", "")
    if not cmd or not (rep["tests"] or rep["affected"]):
        return {"cmd": cmd, "exit": None, "note": "không có lệnh test hoặc không có gì để chạy"}
    p = subprocess.run(cmd, shell=True, cwd=root, capture_output=True, text=True, timeout=1800)
    return {"cmd": cmd, "exit": p.returncode, "tail": (p.stdout + p.stderr)[-3000:]}


def main(argv):
    root = argv[argv.index("--root") + 1] if "--root" in argv else "."
    try:
        if "--files" in argv:
            i = argv.index("--files") + 1
            files = []
            while i < len(argv) and not argv[i].startswith("--"):
                files.append(argv[i])
                i += 1
            changes = {f: None for f in files}
        else:
            changes = changed_lines(root, argv[argv.index("--base") + 1] if "--base" in argv else "HEAD")
        rep = analyze(root, changes)
        if "--run" in argv:
            rep["run"] = run_tests(root, rep)
    except (RuntimeError, OSError, ValueError, subprocess.SubprocessError) as e:
        print(f"impact: {e}", file=sys.stderr)
        return 2
    if "--json" in argv:
        print(json.dumps(rep, ensure_ascii=False, indent=1))
    else:
        print(f"đổi: {len(rep['changed'])} file · ảnh hưởng: {len(rep['affected'])} · test: {len(rep['tests'])}")
        for h, v in rep["callers"].items():
            print(f"  {h} ← {', '.join(v)}")
        for f in rep["untested"]:
            print(f"  CHƯA CÓ TEST: {f}")
        if rep["ids"]:
            print("  ID: " + ", ".join(rep["ids"]))
        if rep.get("run"):
            print(f"  chạy: {rep['run']['cmd']} → exit {rep['run']['exit']}")
    return 1 if (rep.get("run") or {}).get("exit") not in (None, 0) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
