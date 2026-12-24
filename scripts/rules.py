"""Rule tĩnh tất định từ mục `## Rule tĩnh` của stack pack (đã gộp pack dự án) — thay cho checklist reviewer phải đọc.

    python3 rules.py [file ...] [--root .] [--deadcode] [--json]

Không có file → file đã đổi theo `git status`. Pack lấy từ `profile.stack.packs` (`tên@thư mục` → chỉ file trong thư mục đó,
lệnh chạy trong thư mục đó). Cú pháp trong pack:

  - tool `*.py`: `ruff check --no-fix --select B006,S608 {files}`          công cụ có sẵn (AST) — exit ≠ 0 → fail
  - boundary `*.py` khi `.importlinter`: `lint-imports`                    import boundary, chỉ khi file cấu hình có
  - deadcode `*.py`: `vulture . --min-confidence 80`                       chỉ với --deadcode; cả dự án, lọc dòng nhắc file đã đổi

  | ID | File | Regex | Mức | Thông báo |                                  regex (re.M) trên nội dung file
  | PY-SQL-F | *.py | `execute\\(\\s*f["']` | critical | SQL ghép f-string |       `\\|` = dấu | trong regex

Placeholder: {files} (file khớp glob, tương đối với thư mục pack), {plugin}, {source}.
Bỏ qua một vi phạm có lý do: comment `sdlc-allow: <ID> <lý do>` trên cùng dòng hoặc dòng ngay trên.
Exit: 0 sạch (chỉ minor / công cụ chưa cài) · 1 có critical / major / tool fail · 2 lỗi.
"""
import fnmatch
import json
import os
import re
import shlex
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pack  # noqa: E402
import sdlc_common as c  # noqa: E402
import test_scope as ts  # noqa: E402

LINE = re.compile(r"^- (tool|boundary|deadcode) `([^`]+)`(?: khi `([^`]+)`)?: `([^`]+)`", re.M)
BLOCKING = {"critical", "major"}


def parse_section(text):
    """→ (commands [(kind, globs, when, cmd)], regex rules [{id, globs, regex, level, msg}])."""
    cmds = [(k, [g.strip() for g in globs.split(",")], when, cmd) for k, globs, when, cmd in LINE.findall(text)]
    rules = []
    for line in text.splitlines():
        if not line.lstrip().startswith("|"):
            continue
        cells = [x.strip().replace("\\|", "|") for x in re.split(r"(?<!\\)\|", line.strip())[1:-1]]
        if len(cells) < 5 or cells[0] in ("ID", "") or set(cells[0]) <= {"-"}:
            continue
        rx = cells[2].strip("`")
        try:
            rules.append({"id": cells[0], "globs": [g.strip() for g in cells[1].split(",")],
                          "regex": re.compile(rx, re.M), "level": cells[3].lower(), "msg": cells[4]})
        except re.error as e:
            rules.append({"id": cells[0], "error": f"regex hỏng: {e}"})
    return cmds, rules


def match(path, globs):
    return any(fnmatch.fnmatch(path, g) or fnmatch.fnmatch(os.path.basename(path), g) for g in globs)


def packs_of(root, profile):
    """→ [(tên pack, thư mục tương đối hoặc '')]."""
    out = []
    for p in c.get(profile, "stack.packs", []) or []:
        name, _, d = str(p).partition("@")
        out.append((name.strip(), d.strip().strip("/")))
    return out


def allowed(lines, n, rid):
    return any(f"sdlc-allow: {rid}" in lines[i] for i in (n, n - 1) if 0 <= i < len(lines))


def run_regex(root, files, rules):
    hits = []
    for f in files:
        try:
            text = open(os.path.join(root, f), encoding="utf-8", errors="ignore").read()
        except OSError:
            continue
        lines = text.splitlines()
        for r in rules:
            if "error" in r or not match(f, r["globs"]):
                continue
            for m in r["regex"].finditer(text):
                n = text.count("\n", 0, m.start())
                if not allowed(lines, n, r["id"]):
                    hits.append({"rule": r["id"], "level": r["level"], "file": f, "line": n + 1, "msg": r["msg"],
                                 "code": lines[n].strip()[:160] if n < len(lines) else ""})
    return hits


def run_cmd(cmd, cwd, timeout):
    try:
        p = subprocess.run(cmd, shell=True, cwd=cwd, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return 124, f"quá {timeout}s"
    return p.returncode, (p.stdout + "\n" + p.stderr).strip()


def check(root, files, deadcode=False):
    profile, config, _ = c.load_project(root)
    timeout = int(c.get(config, "health_check.timeout_seconds", 600))
    source = c.get(profile, "paths.source", ".")
    result = {"hits": [], "tools": [], "errors": []}
    for name, d in packs_of(root, profile):
        try:
            sec = pack.resolve(name, root)["sections"].get("Rule tĩnh", "")
        except SystemExit as e:
            result["errors"].append(str(e))
            continue
        cmds, rules = parse_section(sec)
        result["errors"] += [f"{name}: {r['id']}: {r['error']}" for r in rules if "error" in r]
        mine = [f for f in files if not d or f == d or f.startswith(d + "/")]
        rel = [os.path.relpath(f, d) if d else f for f in mine]
        result["hits"] += run_regex(root, mine, rules)
        cwd = os.path.join(root, d) if d else root
        for kind, globs, when, cmd in cmds:
            if (kind == "deadcode") != deadcode:
                continue
            sel = [f for f in rel if match(f, globs)]
            if not sel or (when and not os.path.exists(os.path.join(cwd, when))):
                continue
            line = (cmd.replace("{files}", " ".join(shlex.quote(f) for f in sel))
                    .replace("{plugin}", c.PLUGIN_ROOT).replace("{source}", shlex.quote(source)))
            code, out = run_cmd(line, cwd, timeout)
            if kind == "deadcode":  # cả dự án → chỉ giữ dòng nhắc file đã đổi
                out = "\n".join(x for x in out.splitlines() if any(f in x for f in sel))
            status = ("missing" if code == 127 else "fail" if code != 0 and kind != "deadcode" else
                      "found" if kind == "deadcode" and out else "pass")
            result["tools"].append({"pack": name, "kind": kind, "cmd": line, "status": status,
                                    "output": "\n".join(out.splitlines()[-60:])})
    result["ok"] = not (any(h["level"] in BLOCKING for h in result["hits"])
                        or any(t["status"] == "fail" for t in result["tools"]) or result["errors"])
    return result


def main(argv):
    root = os.path.abspath(argv[argv.index("--root") + 1]) if "--root" in argv else os.getcwd()
    vals = {argv[argv.index("--root") + 1]} if "--root" in argv else set()
    files = [ts._rel(root, a) for a in argv if not a.startswith("--") and a not in vals]
    if not files:
        files = [f for f in ts.files_from_git(root) if os.path.isfile(os.path.join(root, f))]
    r = check(root, files, "--deadcode" in argv)
    if "--json" in argv:
        print(json.dumps(r, ensure_ascii=False, indent=2))
    else:
        for h in r["hits"]:
            print(f"{h['file']}:{h['line']}: [{h['level']}] {h['rule']} {h['msg']}\n    {h['code']}")
        for t in r["tools"]:
            if t["status"] == "missing":
                print(f"[bỏ qua] {t['pack']} {t['kind']}: công cụ chưa cài — `{t['cmd']}`")
            elif t["status"] in ("fail", "found"):
                print(f"[{t['status']}] {t['pack']} {t['kind']}: `{t['cmd']}`\n{t['output']}")
        for e in r["errors"]:
            print(f"[lỗi] {e}")
        if r["ok"] and not r["hits"]:
            print(f"rules: sạch ({len(files)} file)")
    return 0 if r["ok"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
