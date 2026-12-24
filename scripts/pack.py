"""Resolve stack pack: pack của dự án (workspace) ưu tiên hơn pack của plugin.

  python3 pack.py <tên pack> [--root <repo>] [--sections "Lệnh,Test"] [--meta]

Tìm `<tên>.md` theo thứ tự: <root>/<packs_dir> (mặc định .sdlc/packs, đổi bằng config `packs.dir`)
→ <plugin>/skills/sdlc-core/packs/. Dòng đầu dạng `extends: <cha> · ...`:
  - `extends: python`        → nạp pack `python` trước (lại theo thứ tự tìm ở trên), rồi gộp.
  - `extends: plugin:odoo`   → nạp pack `odoo` CỦA PLUGIN (dùng khi pack dự án trùng tên, chỉ ghi đè vài mục).
Gộp theo mục `## <tên>`: mục con trùng tên thay mục cha; `## <tên> (+)` nối thêm vào cuối mục cha; mục mới thêm vào cuối.
Dòng `skills: a, b` (nếu có) — skill coding bên ngoài, gộp từ mọi tầng (bỏ trùng).
--meta → in JSON {chain, skills, sections} thay vì nội dung.
"""
import json
import os
import re
import sys

PLUGIN = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "skills", "sdlc-core", "packs")


def packs_dir(root):
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import sdlc_common as c
    d = c.get(c.load_yaml(c.sdlc_path(root, "config.yaml")), "packs.dir", "") or ".sdlc/packs"
    return os.path.join(root, d)


def parse(text):
    """→ (meta, [(heading, body)]); meta: extends, skills."""
    meta = {"extends": None, "skills": []}
    m = re.search(r"^extends:\s*([^\s·]+)", text, re.M)
    if m and m.group(1) not in ("—", "-"):
        meta["extends"] = m.group(1)
    m = re.search(r"^skills:\s*(.+)$", text, re.M)
    if m:
        meta["skills"] = [s.strip() for s in re.split(r"[,·]", m.group(1)) if s.strip() and s.strip() != "—"]
    parts = re.split(r"^## (.+)$", text, flags=re.M)
    return meta, [(parts[i].strip(), parts[i + 1].strip("\n")) for i in range(1, len(parts), 2)]


def locate(name, root, plugin_only=False):
    for d in ([] if plugin_only else [packs_dir(root)]) + [PLUGIN]:
        p = os.path.join(d, name + ".md")
        if os.path.isfile(p):
            return p
    return None


def resolve(name, root=".", plugin_only=False, _seen=None):
    """→ {chain: [đường dẫn], skills: [...], sections: {tên: nội dung}} (thứ tự mục giữ theo cha → con)."""
    seen = _seen or set()
    path = locate(name, root, plugin_only)
    if not path or path in seen:
        raise SystemExit(f"pack `{name}` không tìm thấy" if not path else f"pack `{name}`: extends vòng lặp")
    seen.add(path)
    meta, secs = parse(open(path, encoding="utf-8").read())
    base = {"chain": [], "skills": [], "sections": {}}
    if meta["extends"]:
        parent = meta["extends"]
        base = resolve(parent.split(":", 1)[-1], root, parent.startswith("plugin:"), seen)
    for head, body in secs:
        if head.endswith("(+)"):
            key = head[:-3].strip()
            base["sections"][key] = (base["sections"].get(key, "") + "\n" + body).strip("\n")
        else:
            base["sections"][head] = body
    base["chain"].append(os.path.relpath(path, root) if path.startswith(os.path.abspath(root)) else path)
    base["skills"] += [s for s in meta["skills"] if s not in base["skills"]]
    return base


def render(r, only=None):
    out = [f"<!-- pack: {' → '.join(r['chain'])} -->"]
    if r["skills"]:
        out.append("skills: " + ", ".join(r["skills"]))
    for head, body in r["sections"].items():
        if not only or head in only:
            out += [f"## {head}", body]
    return "\n".join(out)


def main(argv):
    name, root, only, meta = None, ".", None, False
    it = iter(argv)
    for a in it:
        if a == "--root":
            root = next(it)
        elif a == "--sections":
            only = {s.strip() for s in next(it).split(",")}
        elif a == "--meta":
            meta = True
        else:
            name = a
    if not name:
        print(__doc__)
        return 2
    r = resolve(name, os.path.abspath(root))
    print(json.dumps({**r, "sections": list(r["sections"])}, ensure_ascii=False) if meta else render(r, only))
    return 0


def _selfcheck():
    import shutil
    import tempfile
    root = tempfile.mkdtemp(prefix="sdlc-pack-")
    try:
        os.makedirs(os.path.join(root, ".sdlc", "packs"))
        w = lambda n, t: open(os.path.join(root, ".sdlc", "packs", n + ".md"), "w").write(t)  # noqa: E731
        # ghi đè một phần pack plugin cùng tên
        w("odoo", "# odoo\nextends: plugin:odoo\nskills: odoo-dev\n\n## Lệnh\nmake test\n\n## Pitfall (+)\n- riêng dự án\n")
        r = resolve("odoo", root)
        assert r["chain"][-1] == ".sdlc/packs/odoo.md" and r["chain"][-2].endswith("packs/odoo.md"), r["chain"]
        assert r["sections"]["Lệnh"] == "make test"                       # thay
        assert r["sections"]["Pitfall"].endswith("- riêng dự án")          # nối thêm
        assert "Checklist implement" in r["sections"]                     # giữ của plugin
        assert "pytest" in r["sections"]["Test"] or "TransactionCase" in r["sections"]["Test"]
        assert r["skills"] == ["odoo-dev"]
        # pack riêng dự án, kế thừa pack plugin khác; pack dự án thay hẳn khi không extends
        w("python", "# python\nextends: —\n\n## Lệnh\nuv run pytest\n")
        w("litestar", "# litestar\nextends: python\n\n## Test\nlitestar test\n")
        r = resolve("litestar", root)
        assert list(r["sections"]) == ["Lệnh", "Test"] and r["sections"]["Lệnh"] == "uv run pytest", r
        assert "## Test" in render(r, {"Test"}) and "## Lệnh" not in render(r, {"Test"})
    finally:
        shutil.rmtree(root)


if __name__ == "__main__":
    if sys.argv[1:] == ["--selfcheck"]:
        _selfcheck()
        print("ok")
        sys.exit(0)
    sys.exit(main(sys.argv[1:]))
