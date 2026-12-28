"""Gate tất định: kiểm mọi điều kiện cơ học của gate một pha — reviewer chỉ còn đánh giá tiêu chí cần phán đoán.

    python3 gate_check.py [<pha>] [--increment INC-xx] [--root .] [--json]

Pha mặc định = state.current_phase. Mỗi dòng kết quả: pass | fail | warn | pending | skip | manual.
  outputs        đầu ra bắt buộc của pha tồn tại (thư mục: có ít nhất một file)
  questions      câu hỏi của pha này / pha trước không còn open; deferred có hạn + người chịu trách nhiệm (cột Xử lý)
  waiting        đầu ra không còn "(chờ Q-xxx)" của câu đã answered / closed
  trace          trace_check theo mức của pha (methodology traceability: required → fail, còn lại → warn)
  tla            (design*) mỗi models/*.tla: <stem>.result.json ok + sha256 khớp .tla/.cfg/.reach.cfg hiện tại
  scripts        (qa*, test*) script ghi ở Refer của test case tồn tại, `file::tên` có tên đó trong file
  covers         (qa*, test*, test.strategy trophy) script IT có `covers:`
  test-pass      (implement, test*, gates.require_test_pass) không BUG critical mở; không kết quả NG thiếu BUG-xxx
  test-report    (implement, test*, gates.require_test_pass) kết quả chạy thật (junit_report.py, JUnit XML) của case có script: fail /
                 skip → fail; chưa có báo cáo, code cũ, case không có trong báo cáo → v-model fail, còn lại warn
  mutation       (test*, mutation.enabled, threshold > 0) "Mutation score: X%" của báo cáo mới nhất ≥ threshold
  task-evidence  (implement) task done có `type` → `proof` đủ theo loại: feature (check + result pass) · bugfix
                 (repro, before fail, after pass, root_cause) · perf (baseline / after / target là số, runs ≥ 3,
                 after tốt hơn baseline theo direction và đạt target)
  formal-drift   (implement, test*, release) code trong covers / mô hình đổi sau lần đồng bộ (formal_sync.py):
                 warn, release → fail
  security       (implement, test*, release) báo cáo security_scan.py: phát hiện thuộc review.block_on → fail; release: loại
                 trong security.required thiếu / dở dang / quét trên code cũ → fail, pha khác warn
  change-request (mọi pha) CR `approved` còn phần liên quan chưa sửa / chưa xác nhận (cr_check.py): warn, release → fail
  fields         (design*, qa*, implement, release) một trường ghi khác nhau ở các bảng thiết kế (spec_check.py): warn, release → fail
  code-spec      (implement, test*, release) api-spec / db-design khác code: warn
  task-files     (implement, release) code đổi không thuộc TASK nào, TASK done không ghi files: warn
  review/approve trạng thái trong state (pending khi chưa review / chưa duyệt)
  criteria       exit_criteria của pha → manual (reviewer đánh giá)
Exit: 0 không có fail ở điều kiện cơ học · 1 có fail · 2 lỗi.
"""
import glob
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sdlc_common as c  # noqa: E402
import cr_check  # noqa: E402
import formal_sync  # noqa: E402
import security_scan  # noqa: E402
import spec_check  # noqa: E402
import junit_report  # noqa: E402
import tla_check  # noqa: E402
import trace_check  # noqa: E402

Q_STATUSES = {"open", "answered", "deferred", "closed"}
WAIT_Q = re.compile(rf"\(chờ ({c.Q_ID})\)")
SCRIPT_REF = re.compile(r"`([\w./@-]+\.[A-Za-z0-9]+)(?:::([^`]+))?`")
MECHANICAL = ("outputs", "questions", "waiting", "trace", "tla", "scripts", "covers", "test-pass", "test-report", "mutation",
              "task-evidence", "formal-drift", "security", "change-request", "fields", "code-spec", "task-files")


def row(check, status, detail=""):
    return {"check": check, "status": status, "detail": detail}


def read(root, p):
    try:
        with open(os.path.join(root, p), encoding="utf-8", errors="ignore") as f:
            return f.read()
    except OSError:
        return ""


def output_files(root, outputs):
    files = []
    for o in outputs:
        full = os.path.join(root, o)
        if os.path.isdir(full):
            files += [c.rel(root, p) for p in glob.glob(os.path.join(full, "**", "*.md"), recursive=True)]
        elif os.path.isfile(full):
            files.append(o)
    return files


def check_outputs(root, ph):
    missing = []
    for o in ph.get("outputs") or []:
        full = os.path.join(root, o)
        ok = (os.path.isdir(full) and any(f for _, _, fs in os.walk(full) for f in fs)) if o.endswith("/") \
            else os.path.exists(full)
        if not ok:
            missing.append(o)
    return row("outputs", "fail" if missing else ("pass" if ph.get("outputs") else "skip"),
               "thiếu: " + ", ".join(missing) if missing else "")


def questions(root, profile):
    """→ [(id, phase, status, deadline, action)] từ docs/questions/*.md (+ questions.md cũ)."""
    out = []
    for path in c.question_files(root, profile):
        for line in read(root, path).splitlines():
            cells = [x.strip() for x in line.strip().strip("|").split("|")]
            if cells and re.fullmatch(c.Q_ID, cells[0]):
                st = next((x.lower() for x in cells if x.lower() in Q_STATUSES), None)
                get = lambda i: cells[i] if len(cells) > i and cells[i] not in ("", "—", "-") else ""  # noqa: E731
                out.append((cells[0], get(2), st, get(6), get(11)))
    return out


def relevant(q_phase, phase, ids):
    """Câu hỏi của pha `q_phase` có chặn gate pha `phase` không: pha đó đứng trước / bằng `phase`."""
    if phase not in ids:
        return True
    cur = ids.index(phase)
    hits = [i for i, x in enumerate(ids) if x == q_phase or x.startswith(q_phase + "-")]
    return not hits or min(hits) <= cur  # pha lạ → coi là chặn (an toàn)


def check_questions(qs, phase, ids):
    bad = []
    for qid, qph, st, deadline, action in qs:
        if not relevant(qph, phase, ids):
            continue
        if st == "open":
            bad.append(f"{qid} open")
        elif st == "deferred" and not (deadline and action):
            bad.append(f"{qid} deferred thiếu hạn / người chịu trách nhiệm")
        elif st is None:
            bad.append(f"{qid} thiếu trạng thái")
    return row("questions", "fail" if bad else "pass", "; ".join(bad))


def check_waiting(root, files, qs):
    done = {q[0] for q in qs if q[2] in ("answered", "closed")}
    bad = [f"{f}: (chờ {m})" for f in files for m in WAIT_Q.findall(read(root, f)) if m in done]
    return row("waiting", "fail" if bad else "pass", "; ".join(bad[:20]))


def check_trace(root, meth, phase, state, inc):
    g, _, _ = trace_check.build(root)
    scope = trace_check.increment_scope(state, inc) if inc else None
    want = trace_check.phase_gaps(meth, phase)
    found = [x for x in trace_check.gaps(g, scope) if x["gap"] in want]
    detail = "; ".join(f"{x['id']}: {trace_check.LABEL[x['gap']]}" for x in found[:30])
    if not found:
        return row("trace", "pass")
    return row("trace", "fail" if meth.get("traceability") == "required" else "warn", detail)


def check_tla(root, profile):
    specs = sorted(glob.glob(os.path.join(root, c.get(profile, "paths.docs", "docs"), "**", "models", "*.tla"),
                             recursive=True))
    bad = []
    for s in specs:
        stem = os.path.splitext(s)[0]
        try:
            r = json.load(open(stem + ".result.json", encoding="utf-8"))
        except (OSError, ValueError):
            bad.append(f"{c.rel(root, s)}: chưa chạy model-check")
            continue
        reach = stem + ".reach.cfg"
        if r.get("sha256") != tla_check.sha(s, stem + ".cfg", reach if os.path.isfile(reach) else None):
            bad.append(f"{c.rel(root, s)}: mô hình đã sửa sau lần chạy cuối — chạy lại tla_check")
        elif not r.get("ok"):
            bad.append(f"{c.rel(root, s)}: vỡ {r.get('broken')}, không đạt {r.get('unreachable')}, "
                       f"chưa kiểm {r.get('not_checked')}")
    return row("tla", "fail" if bad else ("pass" if specs else "skip"), "; ".join(bad))


def test_blocks(root):
    g, _, _ = trace_check.build(root)
    return {i: g.blocks[i] for i, k in g.kind.items() if k in trace_check.TESTS}


def check_scripts(root, profile, config, blocks):
    src = c.get(profile, "paths.source", ".")
    trophy = c.get(config, "test.strategy", "pyramid") == "trophy"
    missing, no_covers = [], []
    for tid, block in sorted(blocks.items()):
        for path, name in SCRIPT_REF.findall(block):
            if "/" not in path:
                continue
            full = next((p for p in (os.path.join(root, path), os.path.join(root, src, path)) if os.path.isfile(p)), None)
            if not full:
                missing.append(f"{tid}: {path}")
                continue
            text = read(root, full)
            base = re.split(r"[\[(]", name)[0] if name else ""
            if base and base.split("::")[-1] not in text:
                missing.append(f"{tid}: {path}::{name} (không thấy tên test)")
            if trophy and tid.startswith("IT") and "covers:" not in text:
                no_covers.append(f"{tid}: {path}")
    rows = [row("scripts", "fail" if missing else "pass", "; ".join(missing[:30]))]
    if trophy:
        rows.append(row("covers", "fail" if no_covers else "pass", "; ".join(no_covers[:30])))
    return rows


def check_test_pass(root, profile, state):
    bad = [f"{b.get('id')} critical mở" for b in c.get(state, "bugs", []) or []
           if isinstance(b, dict) and b.get("severity") == "critical" and b.get("status") not in ("closed", "fixed", "done")]
    bug = str(c.get(profile, "ids.bug", "") or "BUG-").split("{")[0] or "BUG-"  # tiền tố theo profile, vd BUG(INC)-
    bad += [f"{p}: {case} NG thiếu {bug}xxx" for p, case, cells, line in junit_report.case_rows(root, profile)
            if any(re.match(r"^NG\b", x) for x in cells[1:]) and bug not in line]
    return row("test-pass", "fail" if bad else "pass", "; ".join(bad[:30]))


def check_mutation(root, profile, config, phase):
    threshold = float(c.get(config, "test.mutation.threshold", 0) or 0)
    level = phase.split("-", 1)[1] if "-" in phase else "*"
    td = os.path.join(root, c.get(profile, "paths.test_design", "test-design"))
    reports = sorted(glob.glob(os.path.join(td, "**", f"mutation-{level}-*.md"), recursive=True))
    if not reports:
        return row("mutation", "fail", f"không có báo cáo mutation-{level}-*.md")
    m = re.search(r"Mutation score:\s*([\d.]+)\s*%", read(root, reports[-1]))
    if not m:
        return row("mutation", "fail", f"{c.rel(root, reports[-1])}: thiếu dòng 'Mutation score: X%'")
    score = float(m.group(1))
    return row("mutation", "pass" if score >= threshold else "fail",
               f"{score}% (ngưỡng {threshold}%) — {c.rel(root, reports[-1])}")


def task_problems(t):
    """→ [thiếu gì] của một task done theo loại (luật: skills/implement/SKILL.md#3b)."""
    p, kind, bad = t.get("proof") or {}, t.get("type"), []
    if kind == "bugfix":
        bad += [k for k in ("repro", "root_cause") if not p.get(k)]
        if p.get("before") != "fail":
            bad.append("before ≠ fail (repro phải fail trên code cũ)")
        if p.get("after") != "pass":
            bad.append("after ≠ pass")
    elif kind == "perf":
        try:
            base, after, target = float(p["baseline"]), float(p["after"]), float(p["target"])
            lower = p.get("direction", "lower") == "lower"
            if int(p.get("runs") or 0) < 3:
                bad.append("runs < 3")
            if (after >= base) if lower else (after <= base):
                bad.append(f"after {after} không tốt hơn baseline {base}")
            if (after > target) if lower else (after < target):
                bad.append(f"after {after} chưa đạt target {target}")
        except (KeyError, TypeError, ValueError):
            bad.append("baseline / after / target phải là số")
    else:
        if not p.get("check"):
            bad.append("thiếu proof.check (lệnh / test chứng minh done_check)")
        if p.get("result") != "pass":
            bad.append("proof.result ≠ pass")
    return bad


def check_task_evidence(state):
    bad = [f"{t['id']} ({t.get('type')}): " + ", ".join(task_problems(t))
           for t in c.get(state, "tasks", []) or []
           if isinstance(t, dict) and t.get("type") and t.get("status") == "done" and task_problems(t)]
    return row("task-evidence", "fail" if bad else "pass", "; ".join(bad[:20]))


def check_formal_drift(root, phase):
    found = formal_sync.drift(root)
    detail = "; ".join(f"{x['model']} (từ {x['since']}): " + ", ".join(x["files"] + (["mô hình"] if x["model_changed"] else []))
                       for x in found)
    if not found:
        return row("formal-drift", "pass")
    return row("formal-drift", "fail" if phase == "release" else "warn", detail + " → /sdlc-builder:design model-sync")


def phase_status(state, ph, inc):
    """→ (review dict | None, approved dict | None, status)."""
    if ph.get("loop") and inc:
        for x in c.get(state, "increments", []) or []:
            if isinstance(x, dict) and x.get("id") == inc:
                st = (x.get("phases") or {}).get(ph["id"])
                return None, None, st
        return None, None, None
    p = c.get(state, f"phases.{ph['id']}", {}) or {}
    return p.get("review"), p.get("approved"), p.get("status")


def gate(root, phase=None, inc=None, fast=False):
    """fast: bỏ phần đọc toàn bộ code (code-spec) — cho hộp thoại duyệt, chỉ có vài giây."""
    profile, config, state = c.load_project(root)
    meth = c.methodology(root, profile)
    ids = [p.get("id") for p in meth["phases"]]
    phase = phase or c.get(state, "current_phase", "")
    if inc is None and any(p.get("id") == phase and p.get("loop") for p in meth["phases"]):
        inc = c.current_increment(root, state)
    ph = next((p for p in meth["phases"] if p.get("id") == phase), None)
    if ph is None:
        raise ValueError(f"pha `{phase}` không có trong methodology `{meth['name']}` (đã bỏ: {meth['skipped']})")
    qs = questions(root, profile)
    rows = [check_outputs(root, ph), check_questions(qs, phase, ids),
            check_waiting(root, output_files(root, ph.get("outputs") or []), qs),
            check_trace(root, meth, phase, state, inc)]
    if phase.startswith("design") and c.get(config, "formal.tla.enabled", True):
        rows.append(check_tla(root, profile))
    if phase.startswith(("qa", "test")):
        rows += check_scripts(root, profile, config, test_blocks(root))
    if (phase == "implement" or phase.startswith("test")) and c.get(config, "gates.require_test_pass", True):
        rows.append(check_test_pass(root, profile, state))
        rows.append(row("test-report", *junit_report.gate(root, profile, meth, phase,
                                                         trace_check.increment_scope(state, inc) if inc else None)))
    if phase.startswith("test") and c.get(config, "test.mutation.enabled", False) \
            and float(c.get(config, "test.mutation.threshold", 0) or 0) > 0 and phase not in ("test-system", "test-acceptance"):
        rows.append(check_mutation(root, profile, config, phase))
    if phase == "implement":
        rows.append(check_task_evidence(state))
    if phase in ("implement", "release") or phase.startswith("test"):
        rows.append(check_formal_drift(root, phase))
        rows.append(row("security", *security_scan.gate(root, profile, config, phase)))
    rows.append(row("change-request", *cr_check.gate(root, phase)))
    if phase.startswith(("design", "qa")) or phase in ("implement", "release"):
        rows.append(row("fields", *spec_check.fields_gate(root, profile, phase)))
    if phase in ("implement", "release") or phase.startswith("test"):
        rows.append(row("code-spec", *(("skip", "bỏ qua (--fast)") if fast else spec_check.code_gate(root, profile))))
    if phase in ("implement", "release"):
        rows.append(row("task-files", *spec_check.files_gate(root, profile, config, state)))
    review, approved, status = phase_status(state, ph, inc)
    if c.get(config, "gates.require_review", True):
        res = (review or {}).get("result")
        rows.append(row("review", "pass" if res == "pass" or status == "approved" else ("fail" if res == "fail" else "pending"),
                        (review or {}).get("report", "")))
    if c.get(config, "gates.approval", "human") == "human":
        ok = status == "approved" or (approved or {}).get("by")
        rows.append(row("approve", "pass" if ok else "pending",
                        f"{(approved or {}).get('by', '')} {(approved or {}).get('date', '')}".strip()))
    rows += [row("criteria", "manual", str(x)) for x in ph.get("exit_criteria") or []]
    mech_ok = not any(r["status"] == "fail" for r in rows if r["check"] in MECHANICAL)
    gate_ok = mech_ok and all(r["status"] in ("pass", "skip") for r in rows if r["check"] in ("review", "approve"))
    return {"phase": phase, "increment": inc, "methodology": meth["name"], "mechanical_ok": mech_ok,
            "gate_ok": gate_ok, "rows": rows}


ICON = {"pass": "✅", "fail": "❌", "warn": "⚠️", "pending": "⏳", "skip": "⏭", "manual": "👤"}


def main(argv):
    vals = {argv[i + 1] for i, a in enumerate(argv[:-1]) if a in ("--root", "--increment")}
    args = [a for a in argv if not a.startswith("--") and a not in vals]
    root = argv[argv.index("--root") + 1] if "--root" in argv else "."
    inc = argv[argv.index("--increment") + 1] if "--increment" in argv else None
    try:
        r = gate(root, args[0] if args else None, inc, "--fast" in argv)
    except ValueError as e:
        print(f"Lỗi: {e}")
        return 2
    if "--json" in argv:
        print(json.dumps(r, ensure_ascii=False, indent=2))
    else:
        print(f"Gate {r['phase']}{' / ' + r['increment'] if r['increment'] else ''} ({r['methodology']}) — "
              f"điều kiện máy: {'đạt' if r['mechanical_ok'] else 'KHÔNG đạt'}")
        print("| | Kiểm tra | Chi tiết |\n|---|---|---|")
        for x in r["rows"]:
            print(f"| {ICON[x['status']]} | {x['check']} | {x['detail'].replace('|', '/')} |")
    return 0 if r["mechanical_ok"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
