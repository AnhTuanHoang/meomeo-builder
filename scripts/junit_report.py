"""Kết quả test THẬT: chạy lệnh test xuất JUnit XML, lưu kết quả kèm vân tay source, nối với test case qua cột Refer / ID.

    python3 junit_report.py run [<bộ>] [--root .]     # chạy stack.commands.test_report (hoặc test_report_<bộ>, vd e2e)
    python3 junit_report.py cases [<pha>] [--root .] [--json]   # trạng thái từng test case có script

Lệnh ghi XML vào `{report}` (thư mục tạm). Tool chỉ ghi được vào chỗ cố định (Maven, Gradle) → khai glob ở config
`test.junit_paths`; chỉ nhận file ghi trong lần chạy này. Kết quả: `.sdlc/state/test-runs/<bộ>.json` (cá nhân, không commit).
Nối một test case với test trong báo cáo:
  - tên test chứa ID của case (`test('UT-012 ...')`); hoặc
  - `đường/dẫn/file::tên` ở khối định nghĩa của case: cùng file, cùng tên (bỏ tham số `[...]`, `(...)`); không ghi tên → mọi test của file.
  Khớp nhiều test → mọi test phải pass. Test skip / xfail → `skip`, không tính là pass.
Báo cáo chạy trên code khác code hiện tại → coi như chưa có.
Giới hạn: file kết quả vẫn là file trên máy — phiên chính cố tình sửa tay được; CI chạy lại mới là bằng chứng độc lập.
Exit: 0 mọi test pass · 1 có test fail / lệnh trả lỗi / case chưa pass · 2 không có báo cáo.
"""
import functools
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sdlc_common as c  # noqa: E402
import security_scan  # noqa: E402
import test_scope as ts  # noqa: E402
import trace_check  # noqa: E402

RANK = {"pass": 0, "skip": 1, "fail": 2}
REF = re.compile(r"`([\w./@-]+\.[A-Za-z0-9]+)(?:::([^`]+))?`")
LEVELS = {"implement": ("UT",), "test-unit": ("UT",), "test-integration": ("IT",), "test-system": ("ST",),
          "test-acceptance": ("AT",), "test": trace_check.TESTS}


def runs_dir(root):
    return c.sdlc_path(root, "state", "test-runs")


def parse_junit(path):
    """→ [{file, name, status}]; file = thuộc tính file, không có → classname."""
    out = []
    for tc in ET.parse(path).getroot().iter("testcase"):
        tags = {ch.tag.split("}")[-1] for ch in tc}
        status = "fail" if tags & {"failure", "error"} else "skip" if "skipped" in tags else "pass"
        out.append({"file": tc.get("file") or tc.get("classname") or "", "cls": tc.get("classname") or "",
                    "name": tc.get("name") or "", "status": status})
    return out


def run(root, suite=""):
    profile, config, _ = c.load_project(root)
    key = "test_report" + (f"_{suite}" if suite else "")
    cmd = c.get(profile, f"stack.commands.{key}", "")
    if not cmd:
        raise ValueError(f"chưa khai stack.commands.{key} trong .sdlc/profile.yaml (mẫu: skills/sdlc-core/stacks.md)")
    tmp = tempfile.mkdtemp(prefix="sdlc-junit-")
    try:
        start = time.time() - 1  # mtime của một số filesystem làm tròn giây
        code = subprocess.run(cmd.replace("{report}", tmp), shell=True, cwd=root).returncode
        files = glob.glob(os.path.join(tmp, "**", "*.xml"), recursive=True)
        for pat in c.get(config, "test.junit_paths", []) or []:
            files += [p for p in glob.glob(os.path.join(root, pat), recursive=True) if os.path.getmtime(p) >= start]
        tests, bad = [], []
        for p in sorted(set(files)):
            try:
                tests += parse_junit(p)
            except ET.ParseError as e:
                bad.append(f"{os.path.basename(p)}: {e}")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    # luôn ghi, kể cả khi không có test nào: kết quả lần trước không còn đúng nữa
    r = {"suite": suite or "default", "command": cmd, "exit": code, "date": time.strftime("%Y-%m-%dT%H:%M:%S"),
         "by": c.tester_slug(root), "tree": security_scan.tree_sha(root, profile), "bad_xml": bad, "tests": tests}
    os.makedirs(runs_dir(root), exist_ok=True)
    with open(os.path.join(runs_dir(root), r["suite"] + ".json"), "w", encoding="utf-8") as f:
        json.dump(r, f, ensure_ascii=False)
    return r


def load_runs(root, profile):
    """→ (báo cáo đúng code hiện tại, [vấn đề của báo cáo không dùng được])."""
    good, notes, sha = [], [], None
    for p in sorted(glob.glob(os.path.join(glob.escape(runs_dir(root)), "*.json"))):
        name = os.path.splitext(os.path.basename(p))[0]
        try:
            with open(p, encoding="utf-8") as f:
                r = json.load(f)
            r["tests"], r["exit"]
        except (OSError, ValueError, KeyError, TypeError):
            notes.append(f"báo cáo `{name}` hỏng")
            continue
        sha = sha or security_scan.tree_sha(root, profile)
        if r.get("tree") != sha:
            notes.append(f"báo cáo `{name}` ({r.get('date')}) chạy trên code cũ")
        else:
            good.append(r)
    return good, notes


@functools.lru_cache(maxsize=None)  # so mọi case với mọi test
def _segs(path):
    return tuple(x for x in re.split(r"[/\\.]", path) if x)


def same_file(ref, reported):
    """`backend/tests/test_a.py` ~ `tests.test_a.TestX` (pytest), `com.x.ATest` (JUnit), `src/a.spec.ts` (vitest).
    ponytail: hai module có cùng đường dẫn đuôi, chạy từ thư mục con → coi là một file; cần phân biệt thì đặt ID vào tên test."""
    want = _segs(os.path.splitext(ref)[0])
    if ref.endswith("_test.go"):
        want = want[:-1]  # Go báo theo package
    got = _segs(reported)
    for k in range(1, len(got) + 1):
        n = min(k, len(want))
        if n and got[k - n:k] == want[-n:]:
            return True
    return False


def same_name(ref, test):
    parts = [re.split(r"[\[({]", x, maxsplit=1)[0].strip() for x in ref.split("::")]
    names = [test["name"], *re.split(r"\s*[>›]\s*", test["name"])]
    if not any(re.split(r"[\[({]", n, maxsplit=1)[0].strip() == parts[-1] or n.strip() == ref for n in names):
        return False
    return all(p in _segs(test["cls"]) for p in parts[:-1])  # tests/a.py::TestX::test_y → đúng cả lớp


def script_refs(block):
    return [(p, n) for p, n in REF.findall(block) if "/" in p and ts.is_code(p) and (n or ts.is_test(p))]


def matches(case, block, tests):
    # tên hàm không có dấu gạch ngang: test_ut_001_xxx cũng là UT-001
    by_id = re.compile(rf"(?<![A-Za-z0-9-]){re.escape(case)}(?![A-Za-z0-9-])".replace(r"\-", "[-_]"), re.I)
    refs = script_refs(block)
    return [t for t in tests if by_id.search(t["name"]) or by_id.search(t["cls"])
            or any(same_file(p, t["file"]) and (not n or same_name(n, t)) for p, n in refs)]


def case_rows(root, profile):
    """Dòng cuối của mỗi case trong từng file test-design/**.md → [(file, case, cells, line)]."""
    pats = trace_check.id_patterns(profile)
    td = os.path.join(root, c.get(profile, "paths.test_design", "test-design"))
    out = []
    for p in sorted(glob.glob(os.path.join(td, "**", "*.md"), recursive=True)):
        last = {}
        with open(p, encoding="utf-8", errors="ignore") as f:
            for line in f.read().splitlines():
                cells = [x.strip() for x in line.strip().strip("|").split("|")]
                if cells and any(pats[k].fullmatch(cells[0]) for k in trace_check.TESTS if k in pats):
                    last[cells[0]] = (cells, line)
        out += [(c.rel(root, p), case, cells, line) for case, (cells, line) in last.items()]
    return out


def case_status(g, runs, kinds=trace_check.TESTS, scope=None):
    """→ ({case có script: pass | skip | fail | None (không có trong báo cáo)}, số case không có script)."""
    tests = [t for r in runs for t in r["tests"]]
    out, manual = {}, 0
    for i, k in sorted(g.kind.items()):
        if k not in kinds or (scope is not None and not g.closure(i) & set(scope)):
            continue
        hit = matches(i, g.blocks[i], tests)
        if hit:
            out[i] = max((t["status"] for t in hit), key=RANK.get)
        elif script_refs(g.blocks[i]):
            out[i] = None
        else:
            manual += 1
    return out, manual


def gate(root, profile, meth, phase, scope=None):
    """→ (status, detail). Fail / skip thật → fail. Thiếu bằng chứng (chưa có báo cáo, code cũ, case không có trong báo cáo)
    → fail với v-model, warn với methodology khác. Case fail đã ghi `NG (BUG-xxx)` → warn (luật test-pass quyết theo mức BUG)."""
    g, _, _ = trace_check.build(root)
    kinds = LEVELS.get(phase, ())
    if phase == "test-unit" and meth.get("base", meth.get("name")) == "hybrid":
        kinds = ("UT", "IT")
    runs, notes = load_runs(root, profile)
    status, manual = case_status(g, runs, kinds, scope)
    if phase == "implement":  # UI script cần app đang chạy → chạy ở pha test
        status = {i: s for i, s in status.items() if s or not all("e2e" in _segs(p) for p, _ in script_refs(g.blocks[i]))}
    bug = str(c.get(profile, "ids.bug", "") or "BUG-").split("{")[0] or "BUG-"
    known = {case for _, case, cells, line in case_rows(root, profile)
             if bug in line and any(re.match(r"^NG\b", x) for x in cells[1:])}
    fail, warn = [], []
    lack = fail if meth.get("base", meth.get("name")) == "v-model" else warn
    for i, s in status.items():
        if s == "fail":
            (warn if i in known else fail).append(f"{i}: fail" + (" (đã có BUG)" if i in known else ""))
        elif s == "skip":
            fail.append(f"{i}: bị skip")
    linked = [t for i in g.kind if g.kind[i] in trace_check.TESTS for t in matches(i, g.blocks[i], [
        t for r in runs for t in r["tests"] if t["status"] == "fail"])]
    for r in runs:
        failed = [t for t in r["tests"] if t["status"] == "fail"]
        fail += [f"test ngoài test case fail: {t['file']}::{t['name']}" for t in failed if t not in linked][:10]
        if r["exit"] and not failed:
            fail.append(f"báo cáo `{r['suite']}`: lệnh trả lỗi (exit {r['exit']}) dù không có test fail")
        if r.get("bad_xml"):
            fail.append(f"báo cáo `{r['suite']}`: XML hỏng ({'; '.join(r['bad_xml'])[:120]})")
    if status:
        lack += notes
        miss = [i for i, s in status.items() if s is None]
        if not runs:
            lack.append(f"chưa có kết quả chạy thật cho {len(miss)} case có script → junit_report.py run")
        elif miss:
            lack.append("không có trong báo cáo: " + ", ".join(miss[:20]) + (f" (+{len(miss) - 20})" if len(miss) > 20 else ""))
    done = f"{sum(s == 'pass' for s in status.values())}/{len(status)} case có script pass"
    tail = f"{done}; {manual} case không có script (người xác nhận)" if manual else done
    if not status and not runs:
        return "skip", tail if manual else ""
    return "fail" if fail else "warn" if warn else "pass", "; ".join(fail[:30] + warn[:30] + [tail])


def req_result(g, req, status):
    """Cột Kết quả của ma trận cho một REQ, từ status {case: OK | NG | None}."""
    cases = [i for i, k in g.kind.items() if k in trace_check.TESTS and req in g.closure(i)]
    if not cases:
        return "—"
    ok, ng = [i for i in cases if status.get(i) == "OK"], sorted(i for i in cases if status.get(i) == "NG")
    if ng:
        return f"❌ {len(ok)}/{len(cases)} ({', '.join(ng)})"
    return f"{'✅' if len(ok) == len(cases) else '⏳'} {len(ok)}/{len(cases)}"


def results(root, profile, g):
    """{case: OK | NG | None}: case có script lấy từ báo cáo chạy thật; case thủ công lấy dòng mới nhất người ghi.
    Chưa có báo cáo nào dùng được → None (giữ cột cũ của ma trận)."""
    runs, _ = load_runs(root, profile)
    if not runs:
        return None
    real, _ = case_status(g, runs)
    out, seen = {}, {}
    for _, case, cells, _line in case_rows(root, profile):
        res = next((m.group(1) for x in cells[1:] for m in [re.match(r"^(OK|NG|pass|fail)\b", x)] if m), None)
        day = max(re.findall(r"\d{4}-\d{2}-\d{2}", " ".join(cells)), default="")
        if res and day >= seen.get(case, ""):
            seen[case] = day
            out[case] = {"pass": "OK", "fail": "NG"}.get(res, res)
    out.update({i: {"pass": "OK", "fail": "NG"}.get(s) for i, s in real.items()})
    return out


def main(argv):
    vals = {argv[i + 1] for i, a in enumerate(argv[:-1]) if a == "--root"}
    args = [a for a in argv if not a.startswith("--") and a not in vals]
    root = argv[argv.index("--root") + 1] if "--root" in argv else "."
    mode, arg = (args + ["", ""])[:2]
    if mode == "run":
        if arg and not re.fullmatch(r"\w+", arg):
            print("Lỗi: tên bộ test chỉ gồm chữ, số, _")
            return 2
        try:
            r = run(root, arg)
        except ValueError as e:
            print(f"Lỗi: {e}")
            return 2
        n = {s: sum(t["status"] == s for t in r["tests"]) for s in RANK}
        print(f"\n[junit_report] {r['suite']}: {n['pass']} pass · {n['fail']} fail · {n['skip']} skip (exit {r['exit']})")
        for t in r["tests"]:
            if t["status"] != "pass":
                print(f"  {t['status']}: {t['file']}::{t['name']}")
        if not r["tests"]:
            print("Không có test nào trong báo cáo — lệnh chưa ghi JUnit XML vào {report} / test.junit_paths. "
                  + "; ".join(r["bad_xml"]))
            return 2
        return 1 if r["exit"] or n["fail"] or r["bad_xml"] else 0
    if mode == "cases":
        g, profile, _ = trace_check.build(root)
        runs, notes = load_runs(root, profile)
        status, manual = case_status(g, runs, LEVELS.get(arg, trace_check.TESTS))
        if "--json" in argv:
            print(json.dumps({"cases": status, "manual": manual, "notes": notes}, ensure_ascii=False, indent=2))
        else:
            print("\n".join(notes + ["| Case | Kết quả chạy thật |", "|---|---|"]
                            + [f"| {i} | {s or 'không có trong báo cáo'} |" for i, s in status.items()]
                            + [f"{manual} case không có script"]))
        return 2 if not runs else 0 if all(s == "pass" for s in status.values()) else 1
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
