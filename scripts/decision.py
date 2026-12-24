"""Nhật ký quyết định — mỗi lựa chọn command / agent tự đưa ra mà không hỏi người dùng thành một dòng TSV để xem lại sau.

    python3 decision.py add <pha> "<quyết định>" "<lý do>" ["<bằng chứng>"] ["<kết quả>"] [--root .]
    python3 decision.py list [--last 20] [--root .]

File: `.sdlc/state/decisions.tsv` (cá nhân, không commit — chép vào báo cáo review / PR khi cần người khác xem).
Cột: time · by · phase · decision · reason · evidence · result. Tab / xuống dòng trong giá trị được thay bằng dấu cách.
"""
import datetime
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sdlc_common as c  # noqa: E402

COLS = ["time", "by", "phase", "decision", "reason", "evidence", "result"]


def path(root):
    return c.sdlc_path(root, "state", "decisions.tsv")


def add(root, phase, decision, reason, evidence="", result=""):
    p = path(root)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    new = not os.path.isfile(p)
    clean = lambda v: " ".join(str(v).split())  # noqa: E731 — gộp tab / xuống dòng / khoảng trắng thừa
    row = [datetime.datetime.now().isoformat(timespec="seconds"), c.tester_slug(root),
           phase, decision, reason, evidence, result]
    with open(p, "a", encoding="utf-8") as f:
        if new:
            f.write("\t".join(COLS) + "\n")
        f.write("\t".join(clean(v) for v in row) + "\n")


def rows(root):
    try:
        lines = open(path(root), encoding="utf-8").read().splitlines()
    except OSError:
        return []
    return [dict(zip(COLS, line.split("\t"))) for line in lines[1:] if line]


def main(argv):
    root = argv[argv.index("--root") + 1] if "--root" in argv else "."
    last = int(argv[argv.index("--last") + 1]) if "--last" in argv else 20
    vals = {argv[i + 1] for i, a in enumerate(argv[:-1]) if a in ("--root", "--last")}
    args = [a for a in argv if not a.startswith("--") and a not in vals]
    if args[:1] == ["add"] and len(args) >= 4:
        add(root, *args[1:7])
        return 0
    if args[:1] in (["list"], []):
        for r in rows(root)[-last:]:
            print(f"{r['time']} {r['phase']}: {r['decision']} — {r['reason']}"
                  + (f" [{r['evidence']}]" if r.get("evidence") else "") + (f" → {r['result']}" if r.get("result") else ""))
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
