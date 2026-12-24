"""Index symbol bằng universal-ctags → `.sdlc/index/` — để codebase-analyst tra thay vì Glob/Grep cả repo.

  python3 code_index.py build [thư mục source] [--languages java,typescript] [--full]
  python3 code_index.py find <tên> [--kind class|method|function|...] [--limit 50]
  python3 code_index.py outline <file>

Ngôn ngữ: `--languages` > `stack.languages` trong `.sdlc/profile.yaml` > tự nhận theo đuôi file (ctags).
Cập nhật tăng dần: chỉ index lại file đổi (size+mtime), bỏ symbol của file đã xoá. `--full` để dựng lại.
Danh sách file lấy từ `git ls-files` (tôn trọng .gitignore). Ra: `symbols.jsonl`, `files.json`.
SCIP (tham chiếu đã phân giải kiểu — impact.py dùng thay cho grep): `build` chạy `stack.commands.scip_index` nếu khai báo,
lệnh phải ghi `.sdlc/index/index.scip`, vd `scip-python index . --output .sdlc/index/index.scip`,
`scip-typescript index --output .sdlc/index/index.scip`, `scip-java index --output .sdlc/index/index.scip`.
"""
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sdlc_common import get, load_yaml, project_dir, sdlc_path  # noqa: E402
from source_tree import list_files  # noqa: E402

# Ngôn ngữ không phải code (nhiễu) — chỉ loại khi tự nhận
NOISE = "JSON,Markdown,XML,HTML,CSS,SCSS,SVG,Diff,Iniconf,Passwd,Txt2tags,ReStructuredText,Asciidoc,Man,Pod,Tex,BibTeX,Make,Maven2,Ant,JavaProperties,Ctags,YAML,Glade,DTD,RelaxNG,Protobuf"
ALIAS = {"js": "JavaScript", "ts": "TypeScript", "csharp": "C#", "cpp": "C++", "py": "Python", "golang": "Go"}


def ctags_langs():
    out = subprocess.run(["ctags", "--list-languages"], capture_output=True, text=True).stdout
    return {x.split()[0].lower(): x.split()[0] for x in out.splitlines() if x.strip()}


def resolve_langs(names, known):
    """['typescript','C#'] → tên ctags; tên lạ bị bỏ (trả thêm danh sách bỏ để báo)."""
    ok, bad = [], []
    for n in names:
        n = str(n).strip()
        t = ALIAS.get(n.lower(), n)
        (ok if t.lower() in known else bad).append(known.get(t.lower(), n))
    return ok, bad


def run_ctags(root, files, langs):
    lang_arg = "--languages=" + (",".join(langs) if langs else "all," + ",".join("-" + x for x in NOISE.split(",")))
    p = subprocess.run(["ctags", "--output-format=json", "--fields=+nKS", "--extras=-F", lang_arg, "-L", "-", "-f", "-"],
                       cwd=root, input="\n".join(files), capture_output=True, text=True)
    if p.returncode != 0 and not p.stdout:
        raise RuntimeError(p.stderr.strip() or "ctags lỗi")
    for line in p.stdout.splitlines():
        try:
            t = json.loads(line)
        except ValueError:
            continue
        if t.get("_type") == "tag":
            yield {"path": t["path"], "name": t["name"], "kind": t.get("kind", ""), "line": t.get("line", 0),
                   **({"scope": t["scope"]} if t.get("scope") else {})}


def stat(root, f):
    s = os.stat(os.path.join(root, f))
    return [s.st_size, s.st_mtime_ns]


def diff(old, now):
    """old/now: {path: [size, mtime]} → (đổi hoặc mới, đã xoá)."""
    return sorted(f for f, v in now.items() if old.get(f) != v), sorted(set(old) - set(now))


def build(root, base, langs, full):
    idx = sdlc_path(root, "index")
    os.makedirs(idx, exist_ok=True)
    prefix = os.path.relpath(base, root)
    files = [os.path.normpath(os.path.join(prefix, f)).replace(os.sep, "/") for f in list_files(base)]
    now = {f: stat(root, f) for f in files if os.path.isfile(os.path.join(root, f))}
    meta_p, sym_p = os.path.join(idx, "files.json"), os.path.join(idx, "symbols.jsonl")
    meta = {} if full else (json.load(open(meta_p)) if os.path.exists(meta_p) else {})
    if meta.get("langs") != langs:  # đổi ngôn ngữ khai báo → dựng lại
        meta, full = {}, True
    old = meta.get("files", {})
    changed, gone = diff(old, now)
    drop = set(changed) | set(gone)
    keep = []
    if os.path.exists(sym_p) and not full:
        keep = [l for l in open(sym_p) if json.loads(l)["path"] not in drop]
    new = list(run_ctags(root, changed, langs)) if changed else []
    with open(sym_p, "w") as fh:
        fh.writelines(keep)
        fh.writelines(json.dumps(s, ensure_ascii=False) + "\n" for s in new)
    json.dump({"langs": langs, "files": now}, open(meta_p, "w"))
    print(f"index: {len(now)} file ({len(changed)} đổi/mới, {len(gone)} xoá), {len(keep) + len(new)} symbol → {os.path.relpath(sym_p, root)}")


def load_symbols(root):
    p = sdlc_path(root, "index", "symbols.jsonl")
    if not os.path.exists(p):
        sys.exit("chưa có index — chạy: code_index.py build")
    return [json.loads(l) for l in open(p)]


def find(syms, q, kind=None, limit=50):
    q = q.lower()
    r = [s for s in syms if q in s["name"].lower() and (not kind or s["kind"] == kind)]
    r.sort(key=lambda s: (s["name"].lower() != q, len(s["name"])))  # khớp đúng tên lên trước
    return r[:limit]


def fmt(s):
    return f"{s['path']}:{s['line']}  {s['kind']} {s.get('scope', '') + '.' if s.get('scope') else ''}{s['name']}"


def main(argv):
    if not argv or argv[0] not in ("build", "find", "outline"):
        print(__doc__)
        return 2
    cmd, rest, opt, pos = argv[0], iter(argv[1:]), {}, []
    for a in rest:
        if a in ("--languages", "--kind", "--limit"):
            opt[a] = next(rest)
        elif a == "--full":
            opt[a] = True
        else:
            pos.append(a)
    root = project_dir()
    if cmd == "build":
        scip = get(load_yaml(sdlc_path(root, "profile.yaml")), "stack.commands.scip_index", "")
        if scip:
            os.makedirs(sdlc_path(root, "index"), exist_ok=True)
            p = subprocess.run(scip, shell=True, cwd=root, capture_output=True, text=True, timeout=1800)
            print(f"scip: {scip} → exit {p.returncode}", **({} if p.returncode == 0 else {"file": sys.stderr}))
            if p.returncode:
                print((p.stdout + p.stderr)[-2000:], file=sys.stderr)
        if subprocess.run(["which", "ctags"], capture_output=True).returncode:
            sys.exit("thiếu universal-ctags (apt install universal-ctags | brew install universal-ctags)")
        declared = opt.get("--languages", "").split(",") if opt.get("--languages") else \
            get(load_yaml(sdlc_path(root, "profile.yaml")), "stack.languages", []) or []
        langs, bad = resolve_langs([x for x in declared if x], ctags_langs())
        if bad:
            print("bỏ qua ngôn ngữ ctags không hỗ trợ:", ", ".join(bad), file=sys.stderr)
        build(root, os.path.abspath(pos[0] if pos else get(load_yaml(sdlc_path(root, "profile.yaml")), "paths.source", ".")),
              langs, bool(opt.get("--full")))
    elif cmd == "find":
        if not pos:
            return 2
        for s in find(load_symbols(root), pos[0], opt.get("--kind"), int(opt.get("--limit", 50))):
            print(fmt(s))
    else:
        for s in sorted((s for s in load_symbols(root) if s["path"] == pos[0]), key=lambda s: s["line"]):
            print(fmt(s))
    return 0


def _selfcheck():
    assert diff({"a": [1, 1], "b": [1, 1], "c": [1, 1]}, {"a": [1, 1], "b": [2, 1], "d": [1, 1]}) == (["b", "d"], ["c"])
    ok, bad = resolve_langs(["TypeScript", "csharp", "cobolx"], {"typescript": "TypeScript", "c#": "C#"})
    assert ok == ["TypeScript", "C#"] and bad == ["cobolx"], (ok, bad)
    syms = [{"path": "a", "name": "UserService", "kind": "class", "line": 1}, {"path": "b", "name": "User", "kind": "class", "line": 2},
            {"path": "c", "name": "user", "kind": "method", "line": 3}]
    assert [s["path"] for s in find(syms, "user")][:2] in (["b", "c"], ["c", "b"]) and find(syms, "user", "method")[0]["path"] == "c"
    import shutil
    import tempfile
    if shutil.which("ctags"):  # end-to-end + tăng dần
        d = tempfile.mkdtemp()
        try:
            os.makedirs(d + "/src")
            open(d + "/src/a.py", "w").write("class A:\n    def go(self): pass\n")
            os.environ["CLAUDE_PROJECT_DIR"] = d
            assert main(["build", d + "/src"]) == 0
            assert any(s["name"] == "go" and s["scope"] == "A" for s in load_symbols(d))
            open(d + "/src/b.py", "w").write("def helper(): pass\n")
            main(["build", d + "/src"])
            assert {s["name"] for s in load_symbols(d)} >= {"A", "go", "helper"}
            os.remove(d + "/src/a.py")
            main(["build", d + "/src"])
            assert {s["name"] for s in load_symbols(d)} == {"helper"}
        finally:
            shutil.rmtree(d)
            os.environ.pop("CLAUDE_PROJECT_DIR", None)


if __name__ == "__main__":
    if sys.argv[1:] == ["--selfcheck"]:
        _selfcheck()
        print("ok")
        sys.exit(0)
    sys.exit(main(sys.argv[1:]))
