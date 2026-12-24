"""Phạm vi test cho health check: file agent đã sửa → test liên quan → lệnh test giới hạn.

Placeholder trong stack.commands.test_changed / lint_changed:
  {files}          file code đã sửa (cách nhau bởi dấu cách)
  {test_files}     file test liên quan (đã sửa + tìm theo quy ước tên)
  {packages}       thư mục của file đã sửa dạng ./pkg (Go)
  {test_classes}   tên class / module test, cách nhau dấu cách;  {test_classes_csv} dấu phẩy
  {gradle_tests}   --tests '*FooTest' --tests '*BarTest'
  {dotnet_filter}  FullyQualifiedName~FooTest|FullyQualifiedName~BarTest
  {odoo_addons}    tên addon Odoo (thư mục có __manifest__.py) chứa file đã sửa, cách nhau dấu phẩy
  {odoo_test_tags} /addon_a,/addon_b — cho --test-tags
"""
import fnmatch
import json
import os
import re
import shlex
import subprocess

CODE_EXT = {".py", ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".vue", ".svelte", ".java", ".kt", ".kts",
            ".cs", ".go", ".rb", ".php", ".rs", ".dart", ".scala", ".swift"}
SKIP_DIRS = {".git", "node_modules", "dist", "build", "target", "bin", "obj", ".venv", "venv", "__pycache__",
             ".next", ".nuxt", "coverage", ".gradle", ".idea", ".sdlc", "vendor"}
TEST_NAME = re.compile(r"(^test_.*\.py$|_test\.(py|go)$|\.(test|spec)\.[cm]?[jt]sx?$|Tests?\.(java|kt|cs)$"
                       r"|_spec\.rb$|Test\.php$)")
TEST_DIR = re.compile(r"(^|/)(tests?|__tests__|spec)/")
# File khai báo / sinh tự động: không bắt buộc có unit test riêng
NO_TEST = re.compile(r"(^|/)(__init__\.py|__manifest__\.py|conftest\.py|manage\.py|apps\.py|[^/]*\.d\.ts"
                     r"|vite\.config\.[cm]?[jt]s|vitest\.config\.[cm]?[jt]s)$|(^|/)migrations/")


def is_test(path):
    return bool(TEST_NAME.search(os.path.basename(path)) or TEST_DIR.search(path))


def is_code(path):
    return os.path.splitext(path)[1].lower() in CODE_EXT


def files_from_transcript(path, root):
    """File mà agent đã Edit / Write / MultiEdit — đọc từ transcript JSONL của agent."""
    found = []
    try:
        with open(path, encoding="utf-8") as f:
            for line in f:
                if '"tool_use"' not in line:
                    continue
                try:
                    obj = json.loads(line)
                except ValueError:
                    continue
                content = (obj.get("message") or {}).get("content") or []
                for item in content if isinstance(content, list) else []:
                    if not isinstance(item, dict) or item.get("type") != "tool_use":
                        continue
                    if item.get("name") in ("Edit", "Write", "MultiEdit", "NotebookEdit"):
                        fp = (item.get("input") or {}).get("file_path") or (item.get("input") or {}).get("notebook_path")
                        if fp:
                            found.append(_rel(root, fp))
    except OSError:
        return None
    return sorted(set(found))


def files_from_git(root):
    try:
        out = subprocess.run(["git", "status", "--porcelain", "-uall"], cwd=root,
                             capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return []
    if out.returncode != 0:
        return []
    files = []
    for line in out.stdout.splitlines():
        if line[:2].strip() == "D":
            continue
        files.append(line[3:].split(" -> ")[-1].strip().strip('"'))
    return sorted(set(files))


def _rel(root, p):
    p = os.path.relpath(os.path.abspath(os.path.join(root, p)), root)
    return p.replace(os.sep, "/")


def _index(root, source):
    """Tên file → các đường dẫn, trong thư mục source (bỏ thư mục build / thư viện)."""
    idx = {}
    base = os.path.join(root, source)
    for d, dirs, names in os.walk(base):
        dirs[:] = [x for x in dirs if x not in SKIP_DIRS]
        for n in names:
            idx.setdefault(n, []).append(_rel(root, os.path.join(d, n)))
    return idx


def counterparts(stem, ext):
    if ext == ".py":
        return [f"test_{stem}.py", f"{stem}_test.py"]
    if ext in (".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".vue", ".svelte"):
        return [f"{stem}.{k}.{e}" for k in ("test", "spec") for e in ("ts", "tsx", "js", "jsx")]
    if ext in (".java", ".kt"):
        return [f"{stem}Test{ext}", f"{stem}Tests{ext}"]
    if ext == ".cs":
        return [f"{stem}Tests.cs", f"{stem}Test.cs"]
    if ext == ".go":
        return [f"{stem}_test.go"]
    if ext == ".rb":
        return [f"{stem}_spec.rb"]
    if ext == ".php":
        return [f"{stem}Test.php"]
    return []


COVERS = re.compile(r"\bcovers:\s*(.+)$", re.M)
COMMENT_END = re.compile(r"\s*(\*/|-->|\"\"\"|''')\s*$")


def covers_map(root, idx):
    """Test (IT / E2E) khai `covers: a/b.py, src/app/, src/**/*.ts` trong comment → [(mẫu, file test)]."""
    out = []
    for paths in idx.values():
        for p in paths:
            if not (is_code(p) and is_test(p)):
                continue
            try:
                with open(os.path.join(root, p), encoding="utf-8", errors="ignore") as f:
                    text = f.read(20000)  # marker nằm ở đầu file
            except OSError:
                continue
            for m in COVERS.finditer(text):
                pats = COMMENT_END.sub("", m.group(1))
                out += [(pat, p) for pat in re.split(r"[,\s]+", pats) if pat]
    return out


def _covered(path, pat):
    pat = pat[2:] if pat.startswith("./") else pat
    return path == pat or (pat.endswith("/") and path.startswith(pat)) or fnmatch.fnmatch(path, pat)


def scope(root, changed, source="."):
    """→ dict: files (code không phải test), changed_tests, test_files (đã sửa + tìm được), missing,
    covered (file không có UT cùng tên nhưng được IT / E2E khai `covers:` bao phủ → file test)."""
    code = [f for f in changed if is_code(f)]
    changed_tests = sorted(f for f in code if is_test(f))
    tests = set(changed_tests)
    src = [f for f in code if f not in tests]
    idx = _index(root, source) if src else {}
    missing = []
    for f in src:
        stem, ext = os.path.splitext(os.path.basename(f))
        hits = [p for name in counterparts(stem, ext.lower()) for p in idx.get(name, [])]
        if hits:
            tests.update(hits)
        elif ext.lower() != ".go" and not NO_TEST.search(f):  # Go: test theo package
            missing.append(f)
    # IT / E2E không chạy trong health check (chậm, cần môi trường) — chỉ gỡ khỏi missing, chạy ở /sdlc-builder:test
    covered = {}
    if missing:
        cmap = covers_map(root, idx)
        for f in missing:
            hit = next((t for pat, t in cmap if _covered(f, pat)), None)
            if hit:
                covered[f] = hit
        missing = [f for f in missing if f not in covered]
    return {"files": sorted(src), "changed_tests": changed_tests, "test_files": sorted(tests), "missing": missing,
            "covered": covered}


def _odoo_addon(root, path):
    """Thư mục gần nhất chứa __manifest__.py → tên addon."""
    d = os.path.dirname(path)
    while d:
        if os.path.isfile(os.path.join(root, d, "__manifest__.py")):
            return os.path.basename(d)
        d = os.path.dirname(d)
    return None


def render(template, sc, root=None):
    files, tests = sc["files"], sc["test_files"]
    classes = sorted({os.path.splitext(os.path.basename(t))[0] for t in tests})
    pkgs = sorted({"./" + (os.path.dirname(f) or ".") for f in files + tests if f.endswith(".go")})
    addons = sorted({a for a in (_odoo_addon(root, f) for f in files + tests) if a}) if root else []
    q = lambda xs: " ".join(shlex.quote(x) for x in xs)  # noqa: E731
    values = {
        "files": q(files + sc.get("changed_tests", [])),
        "test_files": q(tests),
        "packages": " ".join(pkgs),
        "test_classes": " ".join(classes),
        "test_classes_csv": ",".join(classes),
        "gradle_tests": " ".join(f"--tests '*{x}'" for x in classes),
        "dotnet_filter": "|".join(f"FullyQualifiedName~{x}" for x in classes),
        "odoo_addons": ",".join(addons),
        "odoo_test_tags": ",".join("/" + a for a in addons),
    }
    return re.sub(r"\{(\w+)\}", lambda m: values.get(m.group(1), m.group(0)), template)


def needs(template):
    """Placeholder template cần có dữ liệu mới chạy được (rỗng → bỏ qua lệnh thay vì chạy toàn bộ)."""
    return set(re.findall(r"\{(\w+)\}", template or ""))
