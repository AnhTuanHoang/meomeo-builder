"""Phát hiện phải tái hiện được: chạy cột Repro của phát hiện critical / major trong báo cáo review.

    python3 repro.py <báo cáo review .md> [--json] [--root .]                              # chỉ liệt kê lệnh + mã, KHÔNG chạy
    python3 repro.py <báo cáo review .md> --run <mã> [--expect fail|pass] [--json] [--root .]  # chạy

Lệnh do agent viết và chạy bằng shell → người dùng phải thấy trước: hook pre_tool_use hiện toàn bộ lệnh ở hộp thoại
xin phép khi có --run. <mã> là vân tay của các lệnh + khối R; báo cáo đổi sau khi liệt kê → từ chối chạy.

Bảng phát hiện có cột `Repro` (templates/review/review-report.md). Ô Repro:
  - lệnh trong backtick: `pytest tests/test_x.py::test_y` — `|` trong lệnh viết `\\|`;
  - `R1: <lệnh>` — lệnh chạy file của khối R1 ở mục "Repro" của báo cáo:
        #### R1 `tests/test_repro_r1.py`
        ```python
        ...
        ```
    File được ghi trước khi chạy và xoá sau đó (file đã có với nội dung khác → lỗi, không ghi đè);
  - `n/a: <lý do>` — phát hiện không phải hành vi chạy được (vd thiếu truy vết, sai tài liệu).
--expect fail (mặc định, lúc review): exit ≠ 0 → `reproduced`; exit 0 → `not-reproduced` (hạ thành câu hỏi).
--expect pass (sau khi sửa): exit 0 → `fixed`; ≠ 0 → `still-failing`.
Exit 126 / 127 (không chạy được lệnh), quá giờ → `error`. Ô trống → `missing`.
Exit: 0 mọi phát hiện critical / major đạt (reproduced | fixed | n/a) · 1 có phát hiện không đạt · 2 lỗi
· 3 mới liệt kê, chưa chạy (không phải là đạt).
"""
import hashlib
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sdlc_common as c  # noqa: E402

PIPE = re.compile(r"(?<!\\)\|")
BLOCK = re.compile(r"^#{2,6}\s+(R\d+)\s+`([^`]+)`\s*\n+```[^\n]*\n(.*?)\n```", re.M | re.S)
SEVERE = ("critical", "major")


def cells(line):
    return [x.strip().replace("\\|", "|") for x in PIPE.split(line.strip().strip("|"))]


def findings(text):
    """→ [{no, severity, where, repro}] của bảng có cột Mức độ + Repro."""
    out, head = [], None
    for line in text.splitlines():
        if not line.lstrip().startswith("|"):
            head = None
            continue
        row = cells(line)
        if head is None:
            low = [x.lower() for x in row]
            if "repro" in low and any("mức" in x or "severity" in x for x in low):
                head = low
            continue
        if set("".join(row)) <= set("-: "):
            continue
        get = lambda name: row[head.index(name)] if name in head and head.index(name) < len(row) else ""  # noqa: E731
        sev = next((x for x in head if "mức" in x or "severity" in x), "")
        out.append({"no": row[0], "severity": get(sev).lower(), "where": get("vị trí"), "repro": get("repro")})
    return out


def resolve(f, blocks):
    """→ (trạng thái không cần chạy | None, lệnh, khối (đường dẫn, nội dung) | None)."""
    r = f["repro"].strip()
    if not r:
        return "missing", None, None
    if r.lower().startswith("n/a"):
        return "n/a", None, None
    m = re.match(r"^(R\d+)\s*:\s*(.+)$", r)
    if m and m.group(1) not in blocks:
        return "error", f"không có khối {m.group(1)} ở mục Repro", None
    return None, (m.group(2) if m else r).strip().strip("`"), blocks[m.group(1)] if m else None


def load(root, report):
    """→ (phát hiện critical / major, khối R)."""
    text = re.sub(r"<!--.*?-->", "", open(os.path.join(root, report), encoding="utf-8").read(), flags=re.S)
    return ([f for f in findings(text) if f["severity"] in SEVERE],
            {m.group(1): (m.group(2), m.group(3)) for m in BLOCK.finditer(text)})


def plan(fs, blocks):
    """→ (mã, [{no, severity, where, cmd, file, body}]) — đúng những gì --run sẽ chạy."""
    out = []
    for f in fs:
        status, cmd, block = resolve(f, blocks)
        if status is None:
            path, body = block or (None, None)
            out.append({"no": f["no"], "severity": f["severity"], "where": f["where"], "cmd": cmd, "file": path, "body": body})
    return hashlib.sha256(json.dumps(out, ensure_ascii=False).encode()).hexdigest()[:12], out


def describe(items):
    """Danh sách lệnh cho người đọc: lệnh trước, nội dung file sau; ký tự điều khiển hiện dạng mã."""
    show = lambda s: "".join(ch if ch.isprintable() or ch == "\n" else repr(ch)[1:-1] for ch in s)  # noqa: E731
    lines = [f"#{i['no']} {i['severity']}: {i['cmd']}" + (f"   (tạo tạm file {i['file']})" if i["file"] else "") for i in items]
    files = {i["file"]: i["body"] for i in items if i["file"]}
    return show("\n".join(lines + [f"--- {p}\n{b}" for p, b in files.items()]))


def run(root, f, blocks, expect, timeout):
    status, cmd, block = resolve(f, blocks)
    if status:
        return status, cmd
    written = []
    try:
        if block:
            path, body = block
            full = os.path.realpath(os.path.join(root, path))
            if not full.startswith(os.path.realpath(root) + os.sep):
                return "error", f"{path} nằm ngoài dự án"
            if os.path.exists(full):
                if open(full, encoding="utf-8").read().rstrip("\n") != body.rstrip("\n"):
                    return "error", f"{path} đã có với nội dung khác — không ghi đè"
            else:
                os.makedirs(os.path.dirname(full) or ".", exist_ok=True)
                with open(full, "w", encoding="utf-8") as fh:
                    fh.write(body + "\n")
                written.append(full)
        try:
            p = subprocess.run(cmd, shell=True, cwd=root, capture_output=True, text=True, timeout=timeout)
        except subprocess.TimeoutExpired:
            return "error", f"quá {timeout}s: {cmd}"
        tail = (p.stdout + p.stderr)[-1500:]
        if p.returncode in (126, 127):
            return "error", tail
        if expect == "pass":
            return ("fixed" if p.returncode == 0 else "still-failing"), tail
        return ("reproduced" if p.returncode != 0 else "not-reproduced"), tail
    finally:
        for w in written:
            os.remove(w)


def check(root, fs, blocks, expect="fail"):
    _, config, _ = c.load_project(root)
    timeout = int(c.get(config, "review.repro_timeout", 300))
    out = []
    for f in fs:
        status, tail = run(root, f, blocks, expect, timeout)
        out.append({**f, "status": status, **({"output": tail} if tail else {})})
    return out


def main(argv):
    root = argv[argv.index("--root") + 1] if "--root" in argv else "."
    expect = argv[argv.index("--expect") + 1] if "--expect" in argv else "fail"
    code = argv[argv.index("--run") + 1] if "--run" in argv[:-1] else None
    args = [a for i, a in enumerate(argv) if not a.startswith("--") and (i == 0 or argv[i - 1] not in ("--root", "--expect", "--run"))]
    if not args or expect not in ("fail", "pass"):
        print(__doc__)
        return 2
    try:
        fs, blocks = load(root, args[0])
        want, items = plan(fs, blocks)
        if items and code is None:
            if "--json" in argv:
                print(json.dumps({"status": "awaiting-approval", "code": want, "commands": items}, ensure_ascii=False, indent=1))
            else:
                print(f"{describe(items)}\n\nCHƯA CHẠY. Chạy {len(items)} lệnh trên: thêm --run {want}")
            return 3
        if items and code != want:
            raise ValueError(f"mã {code} không khớp nội dung báo cáo hiện tại — liệt kê lại rồi chạy")
        res = check(root, fs, blocks, expect)
    except (OSError, ValueError) as e:
        print(f"repro: {e}", file=sys.stderr)
        return 2
    if "--json" in argv:
        print(json.dumps(res, ensure_ascii=False, indent=1))
    else:
        for r in res:
            print(f"#{r['no']} {r['severity']} {r['where']}: {r['status']}")
    return 0 if all(r["status"] in ("reproduced", "fixed", "n/a") for r in res) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
