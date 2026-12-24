"""Khung cây thư mục source cho `/sdlc-builder:implement source-tree` — không đọc nội dung file.

  python3 source_tree.py [thư mục source] [--depth 3] [--json]

Mỗi thư mục (tới độ sâu --depth): số file, đuôi file phổ biến, vài tên file mẫu, có phải thư mục test,
có manifest (package.json, pom.xml, __manifest__.py...). LLM dùng khung này để chọn file cần mở
khi viết mô tả, thay vì đọc cả repo. Danh sách file lấy từ `git ls-files` (tôn trọng .gitignore);
không phải git repo → os.walk bỏ thư mục build / thư viện.
"""
import json
import os
import subprocess
import sys
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_scope import SKIP_DIRS, is_test  # noqa: E402

MANIFESTS = {"package.json", "pom.xml", "build.gradle", "build.gradle.kts", "pyproject.toml", "requirements.txt",
             "__manifest__.py", "manage.py", "go.mod", "Cargo.toml", "composer.json", "*.csproj"}


def list_files(base):
    try:
        out = subprocess.run(["git", "ls-files", "--cached", "--others", "--exclude-standard"], cwd=base,
                             capture_output=True, text=True, timeout=60)
        if out.returncode == 0:
            return [f for f in out.stdout.splitlines() if f and not set(f.split("/")[:-1]) & SKIP_DIRS]
    except (OSError, subprocess.SubprocessError):
        pass
    files = []
    for d, dirs, names in os.walk(base):
        dirs[:] = [x for x in dirs if x not in SKIP_DIRS and not x.startswith(".")]
        files += [os.path.relpath(os.path.join(d, n), base).replace(os.sep, "/") for n in names]
    return files


def tree(files, depth=3, samples=5):
    """→ {thư mục: {files, ext, sample, test, manifest}}; file sâu hơn depth tính vào thư mục cha ở độ sâu đó."""
    acc = defaultdict(lambda: {"files": 0, "ext": Counter(), "sample": [], "test": 0, "manifest": []})
    for f in sorted(files):
        parts = f.split("/")
        dirs = parts[:-1]
        key = "/".join(dirs[:depth]) or "."
        a = acc[key]
        a["files"] += 1
        a["ext"][os.path.splitext(parts[-1])[1] or parts[-1]] += 1
        a["test"] += is_test(f)
        if len(dirs) <= depth and len(a["sample"]) < samples:
            a["sample"].append(parts[-1])
        if parts[-1] in MANIFESTS or parts[-1].endswith(".csproj"):
            a["manifest"].append(f)
        for i in range(1, min(len(dirs), depth)):  # thư mục trung gian không có file vẫn hiện trong cây
            acc["/".join(dirs[:i])]  # noqa: B018 — defaultdict tạo mục
    return {k: {**v, "ext": dict(v["ext"].most_common(4))} for k, v in sorted(acc.items())}


def to_markdown(t):
    lines = ["| Thư mục | File | Loại | Test | Mẫu |", "|---|---|---|---|---|"]
    for d, v in t.items():
        ext = ", ".join(f"{e}×{n}" for e, n in v["ext"].items())
        mark = " 📦" if v["manifest"] else ""
        lines.append(f"| `{d}/`{mark} | {v['files']} | {ext} | {v['test'] or ''} | {', '.join(v['sample'])} |")
    return "\n".join(lines)


def main(argv):
    base, depth, as_json = ".", 3, False
    args = iter(argv)
    for a in args:
        if a == "--depth":
            depth = int(next(args))
        elif a == "--json":
            as_json = True
        else:
            base = a
    t = tree(list_files(base), depth)
    print(json.dumps(t, ensure_ascii=False, indent=1) if as_json else to_markdown(t))
    return 0


def _selfcheck():
    t = tree(["src/app/main.py", "src/app/api/users.py", "src/app/api/deep/x/y.py", "tests/test_users.py",
              "addons/sale_x/__manifest__.py", "README.md"], depth=3)
    assert t["src/app/api"]["files"] == 2 and "src/app/api/deep" not in t, t  # sâu hơn depth → gộp lên
    assert t["src"]["files"] == 0 and t["src/app"]["files"] == 1
    assert t["tests"]["test"] == 1 and t["addons/sale_x"]["manifest"] == ["addons/sale_x/__manifest__.py"]
    assert t["."]["files"] == 1 and "| `src/app/api/` | 2 |" in to_markdown(t)


if __name__ == "__main__":
    if sys.argv[1:] == ["--selfcheck"]:
        _selfcheck()
        print("ok")
        sys.exit(0)
    sys.exit(main(sys.argv[1:]))
