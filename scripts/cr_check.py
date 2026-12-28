"""CR khép kín: tài liệu đổi → mọi phần liên quan phải được sửa, hoặc có người xác nhận "đã xem, không cần sửa".

    python3 cr_check.py impact <ID | file.md> ... [--root .]          # xem trước vùng ảnh hưởng, không ghi gì
    python3 cr_check.py open <CR> <ID | file.md> ... [--base <ref>]   # CR đã duyệt, TRƯỚC khi sửa: ghi mốc + mục sẽ đổi
    python3 cr_check.py check <CR> [--json]                           # còn sót gì
    python3 cr_check.py ack <CR> <mục> ... --by "<tên>" --reason "<lý do>"   # đã xem, không cần sửa (hook hỏi người dùng)

Mốc = commit lúc `open`; nội dung cũ đọc lại từ git nên tài liệu phải commit trước khi mở CR. Mở lại cùng CR → thêm mục, giữ mốc.
Bản ghi: `.sdlc/cr/<CR>.json` (commit cùng repo) = {base, items, acks} — chỉ script này ghi.
"Đã sửa" = khối định nghĩa của ID khác mốc (bỏ cột kết quả test, dòng phiên bản / ngày / trạng thái, lịch sử thay đổi); DD: thêm phần
chung của file (check spec, hạng mục màn hình...); TASK: một file trong `files` đổi; test case: đặc tả hoặc script đổi.
Lan truyền: mục khai trong CR → liên kết trực tiếp cả hai chiều (BD / REQ ở trên, test / TASK / DD ở dưới). Mục nào cũng đổi thì xét tiếp
từ nó: đổi ở phía trên → cả hai chiều; đổi ở phía dưới → chỉ xuống. Mục không đổi và đã xác nhận → dừng ở đó.
Còn sót (pending):
  not-changed   khai sẽ đổi nhưng chưa đổi            review      liên quan tới mục đã đổi, chưa sửa cũng chưa xác nhận
  script        đặc tả test đổi, script test chưa đổi  task-open   TASK có <CR> trong `links` chưa done
  old-name      tên đã bỏ khỏi db-design / api-spec / message-list / permission-matrix còn được nhắc ở tài liệu hoặc code
Xác nhận hết hiệu lực khi mục gây ảnh hưởng lại đổi tiếp.
Giới hạn: chỉ thấy liên kết bằng ID và tên kỹ thuật (snake_case, camelCase, API-xxx, /path, E0001); một file code chung cho nhiều TASK đổi
→ các TASK đó đều tính là đã sửa. Đã sửa ≠ sửa đúng: phần đó do review và test.
Exit: 0 không còn sót · 1 còn · 2 lỗi.
"""
import glob
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import tarfile
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import junit_report  # noqa: E402
import sdlc_common as c  # noqa: E402
import trace_check  # noqa: E402

RESULT_COL = re.compile(r"(^|/\s*)(Kết quả|Result|結果)$|^結果|実施|回数|Ngày (chạy|thực hiện)|Người (chạy|thực hiện)|Số lần"
                        r"|Bằng chứng|Evidence|^BUG$|Executed|Tested (on|by)", re.I)
META_ROW = re.compile(r"^\|\s*(Phiên bản|Ngày|Trạng thái|Tác giả|Version|Date|Status|Author|版|日付|状態|作成者)\s*\|", re.I)
HISTORY = re.compile(r"^(#+)\s.*(Lịch sử thay đổi|Change history|Revision history|変更履歴|改訂履歴)", re.I)
SHARED = ("db-design.md", "api-spec.md", "message-list.md", "permission-matrix.md")  # nơi định nghĩa tên dùng chung
NAME = re.compile(r"(?<![\w/-])(?:/[a-z][\w{}/-]{3,}|[A-Za-z]\w*_\w+|[a-z]+[A-Z]\w*|(?:API|BATCH)-\d+|[EWICS]\d{4})(?![\w-])")
OLD_OK = re.compile(r"(^|/)(migrations?|alembic|changelog|\.sdlc)/|CHANGELOG", re.I)  # nhắc tên cũ là đúng
UP_KINDS = 3  # bậc < 3: REQ, BD, SCR, DD, INV; còn lại là test / TASK
CR_ITEM = re.compile(r"\bid:\s*[\"']?([A-Z][\w()-]*\d)[\"']?(.*?)(?=\n\s*-\s|\n\S|\Z)", re.S)


def git(root, *args, binary=False):
    p = subprocess.run(["git", *args], cwd=root, capture_output=True, timeout=120)
    if p.returncode:
        raise ValueError(p.stderr.decode("utf-8", "replace").strip()[:300] or "git lỗi: " + " ".join(args))
    return p.stdout if binary else p.stdout.decode("utf-8", "replace")


def clean(text):
    """Bỏ phần đổi mà không đổi nội dung: cột kết quả test, dòng phiên bản / ngày / trạng thái, mục lịch sử."""
    out, drop, skip, prev = [], [], 0, False
    for line in text.splitlines():
        h = re.match(r"^(#+)\s", line)
        if h and skip and len(h.group(1)) <= skip:
            skip = 0
        m = HISTORY.match(line)
        if m:
            skip = len(m.group(1))
        if skip or META_ROW.match(line):
            continue
        if line.lstrip().startswith("|"):
            cells = [x.strip() for x in line.strip().strip("|").split("|")]
            if not prev:  # dòng đầu bảng = tiêu đề
                drop = [i for i, x in enumerate(cells) if RESULT_COL.search(x)]
            line, prev = "| " + " | ".join(x for i, x in enumerate(cells) if i not in drop) + " |", True
        else:
            prev = False
        out.append(line)
    return "\n".join(out)


def sha(*texts):
    return hashlib.sha256("\0".join(" ".join(t.split()) for t in texts).encode("utf-8", "surrogateescape")).hexdigest()[:16]


class Side:
    """Đồ thị truy vết + nội dung của một phía (mốc hoặc hiện tại)."""

    def __init__(self, root):
        self.root = root
        self.g, self.profile, _ = trace_check.build(root, clean)

    def text(self, path):
        try:
            with open(os.path.join(self.root, path), encoding="utf-8", errors="ignore") as f:
                return f.read()
        except OSError:
            return ""

    def block(self, i):
        return sha(self.g.blocks[i]) if i in self.g.blocks else ""

    def rest(self, i):
        return sha(*(self.g.rest.get(p, "") for p in sorted(self.g.files.get(i, ())) if p.endswith(".md")))

    def names(self, docs):
        out = {}
        for p in glob.glob(os.path.join(glob.escape(self.root), docs, "**", "*.md"), recursive=True):
            if os.path.basename(p) in SHARED:
                body = clean(re.sub(r"<!--.*?-->", "", self.text(c.rel(self.root, p)), flags=re.S))
                for n in NAME.findall(body):
                    out.setdefault(n, c.rel(self.root, p))
        return out


def old_side(root, base, tmp):
    profile = c.load_project(root)[0]
    want = [c.get(profile, "paths.docs", "docs"), c.get(profile, "paths.test_design", "test-design"), ".sdlc"]
    have = [p for p in want if git(root, "ls-tree", "-r", "--name-only", base, "--", p).strip()]
    if have:
        with tarfile.open(fileobj=io.BytesIO(git(root, "archive", "--format=tar", base, "--", *have, binary=True))) as t:
            t.extractall(tmp, filter="data")
    # đọc tài liệu cũ bằng quy ước ID / đường dẫn hiện tại
    os.makedirs(os.path.join(tmp, ".sdlc"), exist_ok=True)
    with open(c.sdlc_path(root, "profile.yaml"), "rb") as f, open(os.path.join(tmp, ".sdlc", "profile.yaml"), "wb") as o:
        o.write(f.read())
    return Side(tmp)


def changed_files(root, base):
    out = git(root, "diff", "--name-only", "--relative", "-z", base) + "\0" + \
        git(root, "ls-files", "-o", "--exclude-standard", "-z")
    return {p for p in out.split("\0") if p}


def rank(kind):
    return trace_check.KINDS[kind][2]


def edges(*sides):
    up, down = {}, {}
    for s in sides:
        for i, ups in s.g.up.items():
            for u in ups:
                up.setdefault(i, set()).add(u)
                down.setdefault(u, set()).add(i)
    return up, down


def ids_of_file(path, *sides):
    return {i for s in sides for i, fs in s.g.files.items() if path in fs and rank(s.g.kind[i]) < UP_KINDS}


def record_path(root, cr):
    if not re.fullmatch(r"[A-Za-z][\w()-]*", cr):
        raise ValueError(f"mã CR sai dạng: {cr}")
    return c.sdlc_path(root, "cr", cr + ".json")


def load(root, cr):
    try:
        with open(record_path(root, cr), encoding="utf-8") as f:
            r = json.load(f)
        r["base"], r["items"], r["acks"]
        return r
    except FileNotFoundError:
        raise ValueError(f"{cr} chưa có mốc — chạy cr_check.py open {cr} <mục sẽ đổi> trước khi sửa tài liệu") from None
    except (ValueError, KeyError, TypeError):
        raise ValueError(f"bản ghi .sdlc/cr/{cr}.json hỏng") from None


def save(root, cr, rec):
    os.makedirs(c.sdlc_path(root, "cr"), exist_ok=True)
    with open(record_path(root, cr), "w", encoding="utf-8") as f:
        json.dump(rec, f, ensure_ascii=False, indent=2)
        f.write("\n")


def analyze(root, cr, rec):
    """→ {changed: [id], pending: [{item, why, cause, where}], acked: [id]}."""
    with tempfile.TemporaryDirectory(prefix="sdlc-cr-") as tmp:
        old, new = old_side(root, rec["base"], tmp), Side(root)
        files = changed_files(root, rec["base"])
        docs = c.get(new.profile, "paths.docs", "docs")
        old_names, new_names = old.names(docs), new.names(docs)
    src = str(c.get(new.profile, "paths.source", ".")).strip("./")
    touched = lambda p: p in files or (src and f"{src}/{p}" in files)  # noqa: E731
    kind = {**old.g.kind, **new.g.kind}
    tasks = {str(t["id"]): t for t, _ in c.all_tasks(root, c.load_project(root)[2])}
    seeds = [i for i in rec["items"] if not i.endswith(".md")]
    seed_files = [i for i in rec["items"] if i.endswith(".md")]
    up, down = edges(old, new)

    def scripts(i):
        return [p for p, _ in junit_report.script_refs(new.g.blocks.get(i, ""))]

    def changed(i):
        k = kind.get(i)
        if k is None:
            return False
        if k == "TASK":
            return any(touched(str(f)) for f in tasks.get(i, {}).get("files") or [])
        if old.block(i) != new.block(i):
            return True
        if k in trace_check.TESTS:
            return any(touched(p) for p in scripts(i))
        return (k == "DD" or i in seeds) and old.rest(i) != new.rest(i)

    def state(i):  # vân tay của mục gây ảnh hưởng: đổi tiếp → xác nhận cũ hết hiệu lực
        return new.block(i) + new.rest(i)

    causes, direction, todo = {}, {}, []
    for i in seeds:
        direction[i] = "both"
        todo.append(i)
    for f in seed_files:
        for i in ids_of_file(f, old, new) if f in files else ():
            if changed(i) and i not in direction:
                direction[i] = "both"
                todo.append(i)
    while todo:
        i = todo.pop()
        if not changed(i):
            continue
        near = [(d, "down") for d in down.get(i, ())]
        if direction[i] == "both":
            near += [(u, "both") for u in up.get(i, ())]
        for n, d in near:
            causes.setdefault(n, set()).add(i)
            if n not in direction or (d == "both" and direction[n] == "down"):
                direction[n] = d
                todo.append(n)

    pending, acked = [], []

    def add(item, why, cause="", where="", stamp=""):
        a = rec["acks"].get(item)
        if a and a.get("stamp") == stamp:
            acked.append(item)
        else:
            pending.append({"item": item, "why": why, "cause": cause, "where": where, "stamp": stamp})

    for i in seeds:
        if not changed(i):
            add(i, "not-changed", where=", ".join(sorted(new.g.files.get(i, ()))) or "không có trong tài liệu")
    for f in seed_files:
        if f not in files:
            add(f, "not-changed", where=f)
    for i in sorted(causes):
        by, k = sorted(causes[i]), kind.get(i)
        stamp = sha(*(b + state(b) for b in by))
        if i in seeds:
            continue
        if k == "TASK" and tasks.get(i, {}).get("status") != "done" and i not in new.g.archived:
            continue  # chưa làm: sẽ làm theo tài liệu mới
        if not changed(i):
            fs = tasks.get(i, {}).get("files") if k == "TASK" else sorted(new.g.files.get(i, old.g.files.get(i, ())))
            add(i, "review", ", ".join(by), ", ".join(map(str, fs or [])) or "TASK không ghi file", stamp)
        elif k in trace_check.TESTS and i in new.g.blocks and i in old.g.blocks and old.block(i) != new.block(i) \
                and scripts(i) and not any(touched(p) for p in scripts(i)):
            add(i, "script", ", ".join(by), ", ".join(scripts(i)), stamp)
    for i, t in sorted(tasks.items()):
        if cr in [str(x) for x in t.get("links") or []] and t.get("status") != "done" and i not in new.g.archived:
            pending.append({"item": i, "why": "task-open", "cause": cr, "where": str(t.get("status")), "stamp": ""})
    for n in sorted(set(old_names) - set(new_names)):
        for p in mentions(root, new.profile, n):
            add(f"{n}@{p}", "old-name", old_names[n], p)
    return {"changed": sorted(i for i in direction if changed(i)), "pending": pending, "acked": sorted(acked)}


def mentions(root, profile, name):
    """File còn nhắc tên cũ: tài liệu (bỏ thư mục lịch sử, mục lịch sử thay đổi) và code."""
    p = subprocess.run(["git", "grep", "-lwzF", "--untracked", "-e", name], cwd=root, capture_output=True, timeout=60)
    out = []
    dirs = [str(c.get(profile, k, d)).strip("/") + "/" for k, d in (("paths.docs", "docs"), ("paths.test_design", "test-design"))]
    for f in p.stdout.decode("utf-8", "replace").split("\0"):
        if not f or OLD_OK.search(f):
            continue
        if f.startswith(tuple(dirs)):
            if set(f.split("/")) & trace_check.SKIP_PARTS or "/test-results/" in f:
                continue
            with open(os.path.join(root, f), encoding="utf-8", errors="ignore") as fh:
                if not re.search(rf"(?<!\w){re.escape(name)}(?!\w)", clean(fh.read())):
                    continue
        elif f.endswith(".md"):
            continue
        out.append(f)
    return sorted(out)


def preview(root, items):
    """Vùng ảnh hưởng trước khi sửa: mọi mục trên / dưới của các mục, kèm nơi định nghĩa và file code."""
    s = Side(root)
    tasks = {str(t["id"]): t for t, _ in c.all_tasks(root, c.load_project(root)[2])}
    ids = {i for x in items for i in (ids_of_file(x, s) if x.endswith(".md") else [x])}
    unknown = [i for i in ids if i not in s.g.kind] + [x for x in items if x.endswith(".md") and not s.text(x)]
    if unknown:
        raise ValueError("không có trong tài liệu: " + ", ".join(sorted(unknown)))
    near = {}
    for i in ids:
        for u in s.g.closure(i):
            near.setdefault(u, "trên")
    for i in s.g.kind:
        if s.g.closure(i) & ids:
            near[i] = "dưới"
    rows = []
    for i in sorted(near, key=lambda x: (rank(s.g.kind[x]), x)):
        if i not in ids:
            fs = (tasks.get(i, {}).get("files") or []) if s.g.kind[i] == "TASK" else sorted(s.g.files[i])
            rows.append((i, near[i], ", ".join(map(str, fs)) or "—"))
    return rows


def cr_status(text):
    """state.yaml (chuỗi) → {CR: status}. Đọc bằng regex để chạy cả khi thiếu PyYAML."""
    m = re.search(r"(?m)^change_requests:(.*?)(?=^\S|\Z)", text, re.S)
    out = {}
    for i, body in CR_ITEM.findall(m.group(1)) if m else ():
        s = re.search(r"\bstatus:\s*[\"']?([\w-]+)", body)
        out[i] = s.group(1) if s else ""
    return out


def closing(root, before, after):
    """CR vừa chuyển sang done giữa hai bản state.yaml → [lý do chưa được đóng]."""
    b, bad = cr_status(before), []
    for cr, st in cr_status(after).items():
        if st == "done" and b.get(cr) != "done":
            try:
                left = analyze(root, cr, load(root, cr))["pending"]
            except (ValueError, OSError, subprocess.SubprocessError) as e:
                bad.append(f"{cr}: {e}")
                continue
            if left:
                bad.append(f"{cr} còn {len(left)} phần chưa xử lý: " + ", ".join(x["item"] for x in left[:15]))
    return bad


def gate(root, phase):
    """→ (status, detail): CR đã duyệt mà còn sót → release fail, pha khác warn."""
    try:
        with open(c.sdlc_path(root, "state.yaml"), encoding="utf-8") as f:
            crs = [k for k, v in cr_status(f.read()).items() if v == "approved"]
    except OSError:
        crs = []
    bad = []
    for cr in crs:
        try:
            left = analyze(root, cr, load(root, cr))["pending"]
            bad.append(f"{cr}: " + (f"còn {len(left)} phần: " + ", ".join(x["item"] for x in left[:10]) if left
                                    else "đã xử lý đủ, chưa chuyển done"))
        except (ValueError, OSError, subprocess.SubprocessError) as e:
            bad.append(f"{cr}: {e}")
    if not bad:
        return ("pass" if crs else "skip"), ""
    return ("fail" if phase == "release" else "warn"), "; ".join(bad) + " → cr_check.py check"


WHY = {"not-changed": "khai sẽ đổi, chưa đổi", "review": "chưa sửa, chưa xác nhận", "script": "đặc tả test đổi, script chưa đổi",
       "task-open": "TASK của CR chưa done", "old-name": "còn nhắc tên cũ"}


def main(argv):
    opt = {}
    args = []
    it = iter(argv)
    for a in it:
        if a in ("--root", "--base", "--by", "--reason"):
            opt[a] = next(it, "")
        elif not a.startswith("--"):
            args.append(a)
    root, mode, rest = os.path.abspath(opt.get("--root", ".")), (args or [""])[0], args[1:]
    items = [c.rel(root, x) if x.endswith(".md") else x for x in rest[1:]]
    try:
        if mode == "impact" and rest:
            show(preview(root, [c.rel(root, x) if x.endswith(".md") else x for x in rest]))
            return 0
        if mode == "open" and items:
            cr, exists = rest[0], os.path.exists(record_path(root, rest[0]))
            rows = preview(root, [i for i in items if i.endswith(".md") or i in Side(root).g.kind])  # mục mới: chưa có liên kết
            if exists:
                rec = load(root, cr)
            else:
                profile = c.load_project(root)[0]
                dirs = [c.get(profile, "paths.docs", "docs"), c.get(profile, "paths.test_design", "test-design")]
                base = git(root, "rev-parse", "--verify", "--end-of-options", opt.get("--base", "HEAD") + "^{commit}").strip()
                dirty = [p for p in changed_files(root, base) if p.endswith(".md") and p.startswith(tuple(str(d) + "/" for d in dirs))
                         and not set(p.split("/")) & (trace_check.SKIP_PARTS | {"test-results"})]
                if dirty and "--base" not in opt:
                    raise ValueError("tài liệu chưa commit nên không có mốc so sánh: " + ", ".join(sorted(dirty)[:10])
                                     + ". Commit trước, hoặc chỉ rõ mốc bằng --base <ref> nếu đã lỡ sửa")
                rec = {"base": base, "opened": time.strftime("%Y-%m-%d"), "items": [], "acks": {}}
            rec["items"] = sorted({*rec["items"], *items})
            save(root, cr, rec)
            print(f"{cr}: mốc {rec['base'][:10]}, mục sẽ đổi: {', '.join(rec['items'])}\nVùng cần xem:")
            show(rows)
            return 0
        if mode == "ack" and items:
            if not opt.get("--by", "").strip() or len(opt.get("--reason", "").strip()) < 5:
                raise ValueError("cần --by \"<tên người xác nhận>\" và --reason \"<lý do>\"")
            rec = load(root, rest[0])
            left = {x["item"]: x for x in analyze(root, rest[0], rec)["pending"]}
            items = rest[1:]  # giữ nguyên `tên@file.md`
            bad = [i for i in items if i not in left or left[i]["why"] == "task-open"]
            if bad:
                raise ValueError("không phải mục đang chờ xác nhận: " + ", ".join(bad))
            for i in items:
                rec["acks"][i] = {"by": opt["--by"].strip(), "date": time.strftime("%Y-%m-%d"),
                                  "reason": opt["--reason"].strip(), "stamp": left[i]["stamp"]}
            save(root, rest[0], rec)
            print(f"Đã ghi xác nhận {len(items)} mục, còn {len(left) - len(items)}")
            return 0
        if mode == "check" and rest:
            r = analyze(root, rest[0], load(root, rest[0]))
            if "--json" in argv:
                print(json.dumps(r, ensure_ascii=False, indent=2))
            else:
                print(f"{rest[0]}: {len(r['changed'])} mục đã đổi ({', '.join(r['changed']) or '—'}), "
                      f"{len(r['acked'])} đã xác nhận không cần sửa, còn {len(r['pending'])}")
                if r["pending"]:
                    print("| Mục | Còn thiếu | Vì mục này đổi | Ở đâu |\n|---|---|---|---|")
                    for x in r["pending"]:
                        print(f"| {x['item']} | {WHY[x['why']]} | {x['cause'] or '—'} | {x['where']} |")
            return 1 if r["pending"] else 0
    except (ValueError, OSError, subprocess.SubprocessError) as e:
        print(f"Lỗi: {e}")
        return 2
    print(__doc__)
    return 2


def show(rows):
    print("| Mục | Phía | Ở đâu |\n|---|---|---|")
    for r in rows:
        print("| " + " | ".join(r) + " |")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
