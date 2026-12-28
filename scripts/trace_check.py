"""Truy vết tất định: đọc ID trong tài liệu → đồ thị liên kết → khoảng trống / mồ côi / ID treo / ma trận.

    python3 trace_check.py check [<pha>] [--root .] [--scope INC-xx] [--json] [--all]
                                    # mặc định: loại khoảng trống của các pha tới current_phase; --all: mọi loại
    python3 trace_check.py rebuild [--root .] [--write]        # in diff ma trận tính được vs file hiện tại
    python3 trace_check.py chain <ID> [--root .]
    python3 trace_check.py brief <TASK> [--root .]             # nguyên văn REQ, tiêu chí, thiết kế, test case của TASK — đầu vào review

Định nghĩa một ID (nơi nó "sống"):
  - heading bắt đầu bằng ID (`### DD-001: ...`) → khối tới heading cùng cấp / cao hơn kế tiếp;
  - dòng bảng có ô đầu đúng bằng ID (`| REQ-001 | ...`) → dòng đó;
  - file có tên bắt đầu bằng ID (`SCR-001-login.md`) → cả file;
  - `state.tasks[].links` cho TASK, kể cả task đã dời sang `.sdlc/archive/` (không xét mồ côi / ID treo cho task đã archive).
Liên kết = ID nhắc trong khối định nghĩa + ID ở phần đầu file (trước định nghĩa đầu tiên — vd bảng "Cơ sở" của test spec,
"BD liên quan" của DD). Chỉ giữ liên kết **lên** theo thứ bậc REQ < BD, SCR < DD < INV < AT/ST/IT/UT < TASK.
Counterexample: dòng bảng ô đầu `CE-<n>` có INV → cần test có cả `INV-xxx` và `CE-<n>` trong khối định nghĩa.
Tiêu chí chấp nhận `REQ-001.1` (tùy chọn): dòng bảng / gạch đầu dòng / heading bắt đầu bằng ID đó, nằm trong khối của REQ-001 → phải có
test ghi đúng `REQ-001.1` trong khối định nghĩa (nhắc REQ-001 là chưa đủ). REQ không có ID con → xét như cũ.
Mục hiện trạng (`adopt` lập từ code đang chạy): `[as-is]` trên chính dòng định nghĩa (heading / dòng bảng) → không đòi thiết kế,
test, TASK; vẫn xét mồ côi / ID treo. Mục được thay đổi → bỏ `[as-is]`, xét đầy đủ như mục mới.
Exit: 0 không có khoảng trống · 1 có · 2 lỗi.
"""
import difflib
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sdlc_common as c  # noqa: E402

# kind → (khóa ids trong profile, mặc định, bậc)
KINDS = {
    "REQ": ("requirement", "REQ-{owner}-{n:03}", 0),
    "BD": ("basic_design", "BD-{owner}-{n:03}", 1),
    "SCR": ("screen", "SCR-{owner}-{n:03}", 1),
    "DD": ("detail_design", "DD-{owner}-{n:03}", 2),
    "INV": ("invariant", "INV-{owner}-{n:03}", 2.5),
    "AT": ("test.acceptance", "AT-{n:03}", 3),
    "ST": ("test.system", "ST-{n:03}", 3),
    "IT": ("test.integration", "IT-{n:03}", 3),
    "UT": ("test.unit", "UT-{n:03}", 3),
    "TASK": ("task", "TASK-{owner}-{n:03}", 3.5),
}
TESTS = ("AT", "ST", "IT", "UT")
SKIP_PARTS = {"questions", "pm", "archive", "meeting-notes", "change-requests", "adr", "evidence", "test-reports"}
CE_ROW = re.compile(r"^CE-(\d+)$")
CRIT = r"\.\d+(?![\d.]*\d)"  # phần đuôi của ID tiêu chí: REQ-001.1
HEADING = re.compile(r"^(#{1,6})\s+(.*)$")


def id_patterns(profile):
    """kind → regex theo tiền tố của mẫu ID trong profile (nhận cả dạng cũ không owner)."""
    pats = {}
    for kind, (key, default, _) in KINDS.items():
        tpl = str(c.get(profile, "ids." + key, default) or default)
        prefix = tpl.split("{")[0]
        if prefix:
            pats[kind] = re.compile(rf"(?<![A-Za-z0-9-]){re.escape(prefix)}(?:[A-Z0-9]+-)?\d+(?![0-9])")
    return pats


class Graph:
    def __init__(self, pats):
        self.pats = pats
        self.kind = {}       # id → kind
        self.files = {}      # id → set(file)
        self.up = {}         # id → set(id) (liên kết lên trực tiếp)
        self.refs = set()    # mọi ID được nhắc (để tìm ID treo)
        self.blocks = {}     # id → text các khối định nghĩa (tìm INV + CE)
        self.ces = []        # (inv, "CE-n", file)
        self.title = {}      # REQ → mô tả ngắn
        self.rest = {}       # file → phần nằm ngoài mọi khối định nghĩa (cr_check.py)
        self.crit_refs = set()  # ID tiêu chí được nhắc (REQ-001.1)
        self.archived = set()  # TASK đã dời sang .sdlc/archive/

    def ids_in(self, text):
        return [(k, m.group(0)) for k, p in self.pats.items() for m in p.finditer(text)]

    def kind_of(self, token):
        return next((k for k, p in self.pats.items() if p.fullmatch(token)), None)

    def define(self, i, kind, path, text, context):
        self.kind[i] = kind
        self.files.setdefault(i, set()).add(path)
        self.blocks[i] = self.blocks.get(i, "") + "\n" + text
        rank = KINDS[kind][2]
        ups = self.up.setdefault(i, set())
        for k, ref in self.ids_in(text + "\n" + context):
            if ref != i and KINDS[k][2] < rank:
                ups.add(ref)

    def as_is(self, i):
        return bool(re.search(rf"(?m)^\s*(?:#+\s+|\|\s*){re.escape(i)}(?![\w-]).*\[as-is\]", self.blocks[i]))

    def criteria(self):
        """{ID tiêu chí: [dòng định nghĩa]} trong khối của REQ mẹ."""
        out = {}
        for i, k in self.kind.items():
            if k == "REQ":
                for m in re.finditer(rf"(?m)^\s*(?:[-*+]\s+|\d+[.)]\s+|\|\s*|#+\s+)[*`]*({re.escape(i)}{CRIT}).*$", self.blocks[i]):
                    out.setdefault(m.group(1), []).append(m.group(0))
        return out

    def tests_of(self, crit):
        rx = re.compile(rf"(?<![A-Za-z0-9-]){re.escape(crit)}(?!\d|\.\d)")
        return sorted(t for t, k in self.kind.items() if k in TESTS and rx.search(self.blocks[t]))

    def closure(self, i):
        seen, todo = set(), [i]
        while todo:
            for u in self.up.get(todo.pop(), ()):
                if u not in seen:
                    seen.add(u)
                    todo.append(u)
        return seen


def parse_file(g, root, path, clean=None):
    text = open(os.path.join(root, path), encoding="utf-8", errors="ignore").read()
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)  # comment hướng dẫn của template
    text = clean(text) if clean else text
    g.refs.update(r for _, r in g.ids_in(text))
    if "REQ" in g.pats:
        g.crit_refs.update(m.group(0) for m in re.finditer(g.pats["REQ"].pattern + CRIT, text))
    lines = text.splitlines()
    defs, first, inside = [], None, set()
    for n, line in enumerate(lines):
        h = HEADING.match(line)
        if h:
            tok = re.split(r"[\s:：(]", h.group(2).strip(), 1)[0]
            k = g.kind_of(tok)
            if k:
                lvl, end = len(h.group(1)), len(lines)
                for m in range(n + 1, len(lines)):
                    h2 = HEADING.match(lines[m])
                    if h2 and len(h2.group(1)) <= lvl:
                        end = m
                        break
                defs.append((tok, k, "\n".join(lines[n:end])))
                inside.update(range(n, end))
                first = n if first is None else first
                if k == "REQ":
                    g.title.setdefault(tok, h.group(2).split(":", 1)[-1].strip())
            continue
        if line.lstrip().startswith("|"):
            cells = [x.strip() for x in line.strip().strip("|").split("|")]
            if not cells:
                continue
            k = g.kind_of(cells[0])
            if k:
                defs.append((cells[0], k, line))
                inside.add(n)
                first = n if first is None else first
                if k == "REQ" and len(cells) > 1 and cells[1]:
                    g.title.setdefault(cells[0], cells[1])
            ce = CE_ROW.match(cells[0])
            if ce:
                inv = next((r for kk, r in g.ids_in(line) if kk == "INV"), None)
                if inv:
                    g.ces.append((inv, cells[0], path))
    context = "\n".join(lines[:first]) if first is not None else ""
    g.rest[path] = "\n".join(x for n, x in enumerate(lines) if n not in inside)
    stem = os.path.basename(path)
    for k, p in g.pats.items():
        m = p.match(stem)
        if m:
            defs.append((m.group(0), k, text))
    for i, k, block in defs:
        g.define(i, k, path, block, context)


def build(root, clean=None):
    """clean(text): lọc nội dung file trước khi đọc (cr_check.py bỏ cột kết quả, phiên bản, lịch sử)."""
    profile, _, state = c.load_project(root)
    g = Graph(id_patterns(profile))
    matrix = matrix_path(profile)
    for base in (c.get(profile, "paths.docs", "docs"), c.get(profile, "paths.test_design", "test-design")):
        for d, dirs, names in os.walk(os.path.join(root, base)):
            dirs[:] = sorted(x for x in dirs if x not in SKIP_PARTS)
            for n in sorted(names):
                p = c.rel(root, os.path.join(d, n))
                if n.endswith(".md") and p != matrix and "/test-results/" not in "/" + p:
                    parse_file(g, root, p, clean)
    for t, archived in c.all_tasks(root, state):
        if "TASK" in g.pats and g.pats["TASK"].fullmatch(str(t["id"])):
            links = " ".join(str(x) for x in t.get("links") or [])
            if archived:  # lịch sử: REQ / DD nó trỏ tới có thể đã bị bỏ hợp lệ
                g.archived.add(str(t["id"]))
            else:
                g.refs.update(r for _, r in g.ids_in(links))
            g.define(str(t["id"]), "TASK", ".sdlc/state.yaml", links, "")
    return g, profile, state


def matrix_path(profile):
    return f'{c.get(profile, "paths.test_design", "test-design")}/traceability-matrix.md'


def downstream(g):
    """id → {kind: set(id)} của các ID có closure chứa nó."""
    down = {}
    for i in g.kind:
        for u in g.closure(i):
            down.setdefault(u, {}).setdefault(g.kind[i], set()).add(i)
    return down


def gaps(g, scope_ids=None):
    """→ list {id, kind, gap}. gap: no_design | no_test | no_task | bd_no_dd | no_<AT|ST|IT|UT> | inv_no_test |
    ce_no_test | orphan | dangling."""
    down, out = downstream(g), []

    def has(i, kinds):
        return any(down.get(i, {}).get(k) for k in kinds)

    for i, k in sorted(g.kind.items()):
        if k == "REQ":
            # SCR chỉ tính là thiết kế khi có đặc tả riêng (file / heading), không phải dòng danh sách trong SRS
            scr = [s for s in down.get(i, {}).get("SCR", ()) if any(
                os.path.basename(f).startswith(s) or re.search(rf"(?m)^#+\s+{re.escape(s)}\b", g.blocks[s]) for f in g.files[s])]
            if not (has(i, ("BD", "DD")) or scr):
                out.append({"id": i, "kind": k, "gap": "no_design"})
            if not has(i, TESTS):
                out.append({"id": i, "kind": k, "gap": "no_test"})
            if not has(i, ("TASK",)):
                out.append({"id": i, "kind": k, "gap": "no_task"})
            if not has(i, ("AT",)):
                out.append({"id": i, "kind": k, "gap": "no_AT"})
        elif k == "BD":
            if not has(i, ("DD",)):
                out.append({"id": i, "kind": k, "gap": "bd_no_dd"})
            if not has(i, ("ST",)):
                out.append({"id": i, "kind": k, "gap": "no_ST"})
        elif k == "DD":
            if not has(i, TESTS):
                out.append({"id": i, "kind": k, "gap": "no_test"})
            for t in ("IT", "UT"):
                if not has(i, (t,)):
                    out.append({"id": i, "kind": k, "gap": f"no_{t}"})
        elif k == "INV" and not has(i, TESTS):
            out.append({"id": i, "kind": k, "gap": "inv_no_test"})
        if k != "REQ" and i not in g.archived and not any(g.kind.get(u) == "REQ" for u in g.closure(i)):
            out.append({"id": i, "kind": k, "gap": "orphan"})
    for inv, ce, path in g.ces:
        n = ce.split("-")[1]
        if not any(g.kind[t] in TESTS and inv in g.blocks[t] and re.search(rf"\bCE-{n}\b", g.blocks[t]) for t in g.kind):
            out.append({"id": f"{inv} {ce}", "kind": "CE", "gap": "ce_no_test", "file": path})
    crit = g.criteria()
    split = {x.rsplit(".", 1)[0] for x in crit}  # REQ đã chia tiêu chí
    for i, lines in sorted(crit.items()):
        if len(lines) > 1:
            out.append({"id": i, "kind": "AC", "gap": "ac_dup"})
        if not g.tests_of(i) and "[as-is]" not in lines[0] and not g.as_is(i.rsplit(".", 1)[0]):
            out.append({"id": i, "kind": "AC", "gap": "ac_no_test"})
    for i in sorted(g.crit_refs - set(crit)):
        if i.rsplit(".", 1)[0] in split:
            out.append({"id": i, "kind": "AC", "gap": "dangling"})
    for r in sorted(g.refs - set(g.kind)):
        out.append({"id": r, "kind": g.kind_of(r), "gap": "dangling"})
    out = [x for x in out if x["gap"] in ("orphan", "dangling", "ce_no_test") or x["kind"] == "AC" or not g.as_is(x["id"])]
    if scope_ids:
        keep = set(scope_ids)
        for i in list(g.kind):
            if g.closure(i) & keep:
                keep.add(i)
        keep |= {u for s in scope_ids for u in g.closure(s)}
        out = [x for x in out if re.sub(r"\.\d+$", "", x["id"].split()[0]) in keep]
    return out


def phase_gaps(meth, phase):
    """Loại khoảng trống cần xét khi tới pha `phase` (gồm mọi pha trước nó trong methodology)."""
    ids = [p.get("id") for p in meth["phases"]]
    upto = ids[: ids.index(phase) + 1] if phase in ids else ids
    want = {"orphan", "dangling", "ac_dup"}
    vmodel = meth.get("base") == "v-model"
    for pid in upto:
        if pid.startswith("design"):
            want.add("no_design")
        if pid == "design-detail":
            want.add("bd_no_dd")
        if pid.startswith("qa"):
            want |= {"inv_no_test", "ce_no_test"}
            if vmodel:
                want |= {"qa-acceptance": {"no_AT"}, "qa-system": {"no_ST"}, "qa-integration": {"no_IT"},
                         "qa-unit": {"no_UT", "ac_no_test"}}.get(pid, set())
            else:
                want |= {"no_test", "ac_no_test"}
        if pid == "implement":
            want.add("no_task")
    return want


LABEL = {"ac_no_test": "tiêu chí chấp nhận chưa có test nào ghi ID này", "ac_dup": "ID tiêu chí định nghĩa trùng",
         "no_design": "chưa có thiết kế (BD / DD / đặc tả SCR)", "no_test": "chưa có test case",
         "no_task": "chưa có TASK", "bd_no_dd": "chưa có DD chi tiết hóa", "inv_no_test": "bất biến chưa có test",
         "ce_no_test": "counterexample chưa có test `model`", "orphan": "mồ côi — không truy về REQ nào",
         "dangling": "được nhắc nhưng không có định nghĩa", "no_AT": "chưa có test acceptance",
         "no_ST": "chưa có test system", "no_IT": "chưa có test integration", "no_UT": "chưa có test unit"}
MATRIX_COLS = ["BD", "DD", "SCR", "TASK", "AT", "ST", "IT", "UT"]


def matrix_rows(g):
    down = downstream(g)
    reqs = sorted(i for i, k in g.kind.items() if k == "REQ")
    return [[r, g.title.get(r, "")] + [", ".join(sorted(down.get(r, {}).get(k, ()))) for k in MATRIX_COLS] for r in reqs]


def render_matrix(g, old_text, results=None):
    old = {}
    for line in old_text.splitlines():
        cells = [x.strip() for x in line.strip().strip("|").split("|")]
        if len(cells) >= 11 and g.kind_of(cells[0]) == "REQ":
            old[cells[0]] = (cells[1], cells[-1])  # giữ mô tả + cột Kết quả (do test update-results ghi)
    head = ["# Ma trận truy vết", "", "Dựng bởi scripts/trace_check.py từ tài liệu — không sửa tay các cột ID; "
            "cột Kết quả: máy tính khi có báo cáo test thật (junit_report.py), chưa có thì do /sdlc-builder:trace update ghi.", "",
            "| REQ | Mô tả ngắn | " + " | ".join(MATRIX_COLS) + " | Kết quả |", "|" + "---|" * 11]
    body = []
    for row in matrix_rows(g):
        desc, res = old.get(row[0], (row[1], "—"))
        if results is not None:
            import junit_report
            res = junit_report.req_result(g, row[0], results)
        body.append("| " + " | ".join([row[0], desc or row[1]] + row[2:] + [res or "—"]) + " |")
    return "\n".join(head + body) + "\n"


def increment_scope(state, inc):
    for x in c.get(state, "increments", []) or []:
        if isinstance(x, dict) and x.get("id") == inc:
            return [str(s) for s in x.get("scope") or []]
    return None


def main(argv):
    root = argv[argv.index("--root") + 1] if "--root" in argv else "."
    vals = {argv[i + 1] for i, a in enumerate(argv[:-1]) if a in ("--root", "--scope")}
    args = [a for a in argv if not a.startswith("--") and a not in vals]
    mode = args[0] if args else "check"
    g, profile, state = build(root)
    if mode == "chain" and len(args) > 1:
        i, down = args[1], downstream(g)
        crit = g.criteria()
        if i in crit:
            print(f"{i}: {crit[i][0].strip()}\n  test: " + (", ".join(g.tests_of(i)) or "—"))
            return 0
        print(f"{i} ({g.kind.get(i, '?')}) — định nghĩa: {', '.join(sorted(g.files.get(i, ()))) or 'không có'}")
        print("  lên:   " + (", ".join(sorted(g.closure(i))) or "—"))
        for k, ids in sorted(down.get(i, {}).items()):
            print(f"  {k}:".ljust(9) + ", ".join(sorted(ids)))
        for x in sorted(x for x in crit if x.rsplit(".", 1)[0] == i):
            print(f"  {x}: test " + (", ".join(g.tests_of(x)) or "—"))
        return 0 if i in g.kind else 1
    if mode == "brief" and len(args) > 1:
        i = args[1]
        if g.kind.get(i) != "TASK":
            print(f"{i} không phải TASK có trong state.yaml")
            return 2
        crit, up = g.criteria(), sorted(g.closure(i), key=lambda x: (KINDS[g.kind[x]][2] if x in g.kind else 9, x))
        reqs = [x for x in up if g.kind.get(x) == "REQ"]
        print(f"# {i}\nLiên kết: {', '.join(up) or '—'}" + ("" if reqs else "\n⚠ Không truy về REQ nào — không có yêu cầu gốc để so."))
        for x in up:
            print(f"\n## {x} — {', '.join(sorted(g.files.get(x, ()))) or 'KHÔNG CÓ ĐỊNH NGHĨA'}\n{g.blocks.get(x, '').strip()}")
        rows = [(x, ", ".join(g.tests_of(x)) or "CHƯA CÓ") for x in sorted(crit) if x.rsplit(".", 1)[0] in reqs]
        if rows:
            print("\n## Tiêu chí → test\n" + "\n".join(f"- {x}: {t}" for x, t in rows))
        return 0
    if mode == "rebuild":
        path = os.path.join(root, matrix_path(profile))
        old = open(path, encoding="utf-8").read() if os.path.isfile(path) else ""
        import junit_report  # import muộn: junit_report dùng lại trace_check
        new = render_matrix(g, old, junit_report.results(root, profile, g))
        if "--write" in argv:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as f:
                f.write(new)
            print(f"Đã ghi {matrix_path(profile)} ({len(matrix_rows(g))} REQ)")
        else:
            sys.stdout.writelines(difflib.unified_diff(old.splitlines(True), new.splitlines(True), "hiện tại", "tính được"))
        return 0
    scope = None
    if "--scope" in argv:
        inc = argv[argv.index("--scope") + 1]
        scope = increment_scope(state, inc)
        if scope is None:
            print(f"Không có increment {inc} trong state.yaml")
            return 2
    try:
        meth = c.methodology(root, profile)
    except ValueError as e:
        print(f"Lỗi: {e}")
        return 2
    phase = next((a for a in args[1:]), None) or c.get(state, "current_phase", "")
    want = phase_gaps(meth, phase) if "--all" not in argv else set(LABEL)
    found = [x for x in gaps(g, scope) if x["gap"] in want]
    if "--json" in argv:
        print(json.dumps({"gaps": found, "counts": {k: sum(1 for v in g.kind.values() if v == k) for k in KINDS}},
                         ensure_ascii=False, indent=2))
    else:
        down = downstream(g)
        reqs = [i for i, k in g.kind.items() if k == "REQ"]
        n = len(reqs) or 1
        cov = lambda kinds: sum(1 for r in reqs if any(down.get(r, {}).get(k) for k in kinds))  # noqa: E731
        print(f"Bao phủ ({len(reqs)} REQ): thiết kế {cov(('BD', 'DD'))}/{len(reqs)} ({100 * cov(('BD', 'DD')) // n}%) · "
              f"test case {cov(TESTS)}/{len(reqs)} ({100 * cov(TESTS) // n}%) · TASK {cov(('TASK',))}/{len(reqs)}")
        old = sum(g.as_is(r) for r in reqs)
        if old:
            print(f"Trong đó {old} REQ hiện trạng [as-is]: không đòi thiết kế / test / TASK")
        if found:
            print("| ID | Thiếu |\n|---|---|")
            for x in found:
                print(f"| {x['id']} | {LABEL[x['gap']]} |")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
