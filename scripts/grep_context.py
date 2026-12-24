"""PostToolUse (Grep) — gắn tên hàm / class chứa mỗi dòng khớp, để agent khỏi Read cả đoạn quanh dòng đó.

Grep ở chế độ content có số dòng (`file:123:...`) → chạy universal-ctags thẳng trên các file khớp (luôn khớp code hiện tại,
không cần .sdlc/index/) → symbol nhỏ nhất có line ≤ L ≤ end → additionalContext gộp theo symbol.
Không có ctags / không có số dòng / không tìm được symbol → im lặng. Tự kiểm: python3 grep_context.py --selfcheck
"""
import json
import os
import re
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sdlc_common as c  # noqa: E402

MAX_FILES = 20
MAX_OUT = 30  # dòng additionalContext
HIT = re.compile(r"^(.+?):(\d+):", re.M)


def strings(x):
    """Mọi chuỗi trong tool_response (dạng của Grep có thể là str hoặc dict lồng)."""
    if isinstance(x, str):
        yield x
    elif isinstance(x, dict):
        for v in x.values():
            yield from strings(v)
    elif isinstance(x, list):
        for v in x:
            yield from strings(v)


def hits(resp, cwd):
    """→ {đường dẫn tuyệt đối: [dòng...]} theo thứ tự xuất hiện, tối đa MAX_FILES file."""
    out = {}
    for s in strings(resp):
        for m in HIT.finditer(s):
            p = m.group(1) if os.path.isabs(m.group(1)) else os.path.join(cwd, m.group(1))
            if p not in out and (len(out) >= MAX_FILES or not os.path.isfile(p)):
                continue
            out.setdefault(p, []).append(int(m.group(2)))
    return out


def symbols(files):
    """ctags trên các file → {path: [(line, end, nhãn)]}; chỉ symbol có end (hàm, class, method...)."""
    p = subprocess.run(["ctags", "--output-format=json", "--fields=+neKZ", "--extras=-F", "-f", "-", *files],
                       capture_output=True, text=True, timeout=5)
    out = {}
    for line in p.stdout.splitlines():
        try:
            t = json.loads(line)
        except ValueError:
            continue
        if t.get("_type") != "tag" or "end" not in t:
            continue
        label = f'{t["scope"]}.{t["name"]}' if t.get("scope") else t["name"]
        out.setdefault(os.path.abspath(t["path"]), []).append((t["line"], t["end"], f'{t.get("kind", "")} {label}'.strip()))
    return out


def annotate(found, syms, cwd):
    lines = []
    for p, ls in found.items():
        groups = {}
        for n in ls:
            enc = [s for s in syms.get(os.path.abspath(p), []) if s[0] <= n <= s[1]]
            if enc:
                groups.setdefault(min(enc, key=lambda s: s[1] - s[0])[2], []).append(n)
        rel = os.path.relpath(p, cwd)
        lines += [f"{rel}:{','.join(map(str, ns))} → {label}" for label, ns in groups.items()]
    if not lines:
        return ""
    more = f"\n… (+{len(lines) - MAX_OUT} nhóm)" if len(lines) > MAX_OUT else ""
    return "Dòng khớp nằm trong (ctags):\n" + "\n".join(lines[:MAX_OUT]) + more


def main():
    inp = c.read_input()
    if inp.get("tool_name") != "Grep" or not shutil.which("ctags"):
        return
    cwd = inp.get("cwd") or c.project_dir(inp)
    found = hits(inp.get("tool_response"), cwd)
    if found:
        text = annotate(found, symbols(list(found)), cwd)
        if text:
            c.add_context("PostToolUse", text)


def _selfcheck():
    import tempfile
    d = tempfile.mkdtemp()
    src = "class Router:\n    def handler(self):\n        x = 1\n        return call(x)\n\n\ndef other():\n    return call(2)\n"
    open(os.path.join(d, "r.py"), "w").write(src)
    found = hits({"content": "r.py:4:        return call(x)\nr.py:8:    return call(2)\nnope.py:1:x"}, d)
    assert found == {os.path.join(d, "r.py"): [4, 8]}, found
    if shutil.which("ctags"):
        text = annotate(found, symbols(list(found)), d)
        assert "r.py:4 → member Router.handler" in text and "r.py:8 → function other" in text, text
    print("ok grep_context")


if __name__ == "__main__":
    if "--selfcheck" in sys.argv:
        _selfcheck()
        sys.exit(0)
    try:
        main()
    except Exception:
        sys.exit(0)
