"""Kiểm tra hook: python3 scripts/test_hooks.py  (không cần thư viện ngoài)."""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
PLUGIN = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import sdlc_common as c  # noqa: E402

PROFILE = """methodology: hybrid   # comment
project_type: greenfield
stack:
  commands:
    build: ""
    test: "{test}"
    lint: ""
paths:
  docs: docs
  test_design: test-design
ids:
  requirement: REQ-{{n:03}}
  test:
    unit: UT-{{n:03}}
docs_lang: vi
"""
CONFIG = """safety:
  lock_approved_docs: true
  secret_allow: [.env.local]
health_check:
  max_attempts: 3
  code: [build, lint, test]
"""
STATE = """current_phase: design-basic
phases:
  design-basic:
    status: in-review
"""


def project(test_cmd="true"):
    root = tempfile.mkdtemp(prefix="sdlc-hook-")
    os.makedirs(os.path.join(root, ".sdlc"))
    os.makedirs(os.path.join(root, "docs", "01-requirements"))
    w = lambda p, t: open(os.path.join(root, p), "w", encoding="utf-8").write(t)  # noqa: E731
    w(".sdlc/profile.yaml", PROFILE.format(test=test_cmd))
    w(".sdlc/config.yaml", CONFIG)
    w(".sdlc/state.yaml", STATE)
    os.makedirs(os.path.join(root, ".sdlc", "state"))
    w(".sdlc/state/local.yaml", "current_increment: INC-02\n")  # con trỏ cá nhân
    w(".sdlc/locks.json", json.dumps({"locked": [{"path": "docs/01-requirements/srs.md", "phase": "plan",
                                                   "date": "2026-10-20"}], "unlocked": []}))
    w("docs/questions.md", "| ID | Trạng thái |\n|---|---|\n| Q-001 | answered |\n| Q-002 | open |\n")
    w("docs/01-requirements/srs.md", "#### REQ-001: A\n#### REQ-002: B\n")
    return root


def run(script, inp, root, *args):
    env = dict(os.environ, CLAUDE_PROJECT_DIR=root, CLAUDE_PLUGIN_ROOT=PLUGIN)
    p = subprocess.run([sys.executable, os.path.join(HERE, script), *args], input=json.dumps(inp),
                       capture_output=True, text=True, env=env, timeout=60)
    assert p.returncode == 0, p.stderr
    return json.loads(p.stdout) if p.stdout.strip() else None


def decision(out):
    return (out or {}).get("hookSpecificOutput", {}).get("permissionDecision")


def test_mini_yaml_matches_pyyaml():
    for name in ("profile.template.yaml", "config.template.yaml"):
        text = open(os.path.join(PLUGIN, "skills", "init", name), encoding="utf-8").read()
        mini = c._mini_yaml(text)
        for key in ("methodology", "stack.commands.test", "paths.docs", "ids.requirement", "ids.test.unit",
                    "docs_lang", "safety.lock_approved_docs", "safety.secret_allow", "health_check.max_attempts",
                    "health_check.code", "hooks.self_heal", "orchestration.models.implementer"):
            try:
                import yaml
                want = c.get(yaml.safe_load(text), key)
            except ImportError:
                continue
            assert c.get(mini, key) == want, (name, key, c.get(mini, key), want)


def test_tester_slug():
    root = tempfile.mkdtemp()
    try:
        subprocess.run(["git", "init", "-q"], cwd=root, check=True)
        subprocess.run(["git", "config", "user.name", "Hoàng Đức Anh"], cwd=root, check=True)
        assert c.tester_slug(root) == "hoang-duc-anh", c.tester_slug(root)
    finally:
        shutil.rmtree(root)


def test_pre_tool_use():
    root = project()
    try:
        srs = os.path.join(root, "docs/01-requirements/srs.md")
        # 1. baseline
        assert decision(run("pre_tool_use.py", {"tool_name": "Edit", "tool_input": {"file_path": srs}}, root)) == "deny"
        assert run("pre_tool_use.py", {"tool_name": "Edit", "tool_input": {"file_path": os.path.join(root, "docs/x.md")}}, root) is None
        locks = os.path.join(root, ".sdlc/locks.json")
        data = json.load(open(locks))
        data["unlocked"] = [{"path": "docs/01-requirements/srs.md", "cr": "CR-001"}]
        json.dump(data, open(locks, "w"))
        assert run("pre_tool_use.py", {"tool_name": "Edit", "tool_input": {"file_path": srs}}, root) is None
        # tài liệu PM / câu hỏi không bao giờ bị khóa, kể cả khi khóa cả docs/
        data["locked"].append({"path": "docs/", "phase": "plan"})
        json.dump(data, open(locks, "w"))
        for f in ("docs/pm/wbs.md", "docs/questions/AA.md"):
            assert run("pre_tool_use.py", {"tool_name": "Write", "tool_input": {"file_path": os.path.join(root, f)}}, root) is None, f
        assert decision(run("pre_tool_use.py", {"tool_name": "Edit", "tool_input": {"file_path": os.path.join(root, "docs/x.md")}}, root)) == "deny"
        # 2. agent chỉ đọc
        rv = {"agent_type": "sdlc-builder:reviewer"}
        assert decision(run("pre_tool_use.py", {**rv, "tool_name": "Write", "tool_input": {"file_path": os.path.join(root, "a.md")}}, root)) == "deny"
        for cmd in ("git diff HEAD~1", "npm test 2>&1 | tail -20", "grep -rn REQ docs", "ls -la"):
            assert run("pre_tool_use.py", {**rv, "tool_name": "Bash", "tool_input": {"command": cmd}}, root) is None, cmd
        for cmd in ("echo x > a.txt", "rm docs/x.md", "sed -i 's/a/b/' f", "git commit -m x", "cat a >> b"):
            assert decision(run("pre_tool_use.py", {**rv, "tool_name": "Bash", "tool_input": {"command": cmd}}, root)) == "deny", cmd
        assert run("pre_tool_use.py", {"agent_type": "sdlc-builder:implementer", "tool_name": "Bash",
                                       "tool_input": {"command": "echo x > a.txt"}}, root) is None
        # 6. file bí mật
        for cmd in ("cat .env", "head -5 config/prod.pem", "python -c 'print(open(\".env\").read())'"):
            assert decision(run("pre_tool_use.py", {"tool_name": "Bash", "tool_input": {"command": cmd}}, root)) == "deny", cmd
        for cmd in ("cat .env.example", "cat .env.local", "npm run build"):
            assert run("pre_tool_use.py", {"tool_name": "Bash", "tool_input": {"command": cmd}}, root) is None, cmd
        fe = os.path.join(root, "source-code/frontend")
        for tool, f in (("Read", ".env"), ("Read", ".env.development"), ("Write", ".env"), ("Edit", ".env.production")):
            assert decision(run("pre_tool_use.py", {"tool_name": tool, "tool_input": {"file_path": os.path.join(fe, f)}}, root)) == "deny", (tool, f)
        for tool, f in (("Read", "sample-variable"), ("Edit", "sample-variable"), ("Write", ".env.example"), ("Read", ".env.local")):
            assert run("pre_tool_use.py", {"tool_name": tool, "tool_input": {"file_path": os.path.join(fe, f)}}, root) is None, (tool, f)
    finally:
        shutil.rmtree(root)


def test_context():
    root = project()
    try:
        out = run("context.py", {}, root, "session")
        ctx = out["hookSpecificOutput"]["additionalContext"]
        assert "design-basic (in-review)" in ctx and "INC-02" in ctx and "1 open" in ctx, ctx
        assert "ID trùng" not in ctx, ctx
        # merge hai nhánh cùng thêm TASK-005 / DEC-002 → cảnh báo
        open(os.path.join(root, ".sdlc/state.yaml"), "a").write(
            "tasks:\n  - id: TASK-005\n  - { id: TASK-005, title: x }\n")
        os.makedirs(os.path.join(root, ".sdlc/memory"))
        open(os.path.join(root, ".sdlc/memory/decisions.md"), "w").write(
            "## DEC-001: a\n## DEC-002: b\n## DEC-002: c\n")
        ctx = run("context.py", {}, root, "session")["hookSpecificOutput"]["additionalContext"]
        assert "ID trùng" in ctx and "DEC-002, TASK-005" in ctx and "DEC-001" not in ctx.split("ID trùng")[1], ctx
        out = run("context.py", {"agent_type": "sdlc-builder:designer"}, root, "subagent")
        ctx = out["hookSpecificOutput"]["additionalContext"]
        assert "requirement=REQ-{n:03}" in ctx and "questions/" in ctx and "Q-" in ctx, ctx
        assert "test-design/test-results/" in ctx and "KHÔNG điền" in ctx, ctx
        assert run("context.py", {"agent_type": "Explore"}, root, "subagent") is None
    finally:
        shutil.rmtree(root)
    empty = tempfile.mkdtemp()
    try:
        assert run("context.py", {}, empty, "session") is None  # chưa init → im lặng
    finally:
        shutil.rmtree(empty)


def test_self_heal_code():
    root = project(test_cmd="echo boom; exit 1")
    try:
        open(os.path.join(root, ".sdlc/config.yaml"), "a").write("advisor:\n  enabled: false\n")  # vòng tự sửa thuần
        inp = {"agent_type": "sdlc-builder:implementer", "agent_id": "a1"}
        for i in (1, 2, 3):
            out = run("subagent_stop.py", inp, root)
            assert out["decision"] == "block" and f"{i}/3" in out["reason"] and "boom" in out["reason"], out
        assert run("subagent_stop.py", inp, root) is None  # hết lượt → cho dừng
        last = json.load(open(os.path.join(root, ".sdlc/state/health-last.json")))
        assert last["result"] == "exhausted", last
        open(os.path.join(root, ".sdlc/profile.yaml"), "w").write(PROFILE.format(test="true"))
        assert run("subagent_stop.py", inp, root) is None
        assert json.load(open(os.path.join(root, ".sdlc/state/health-last.json")))["result"] == "pass"
        runs = [json.loads(x) for x in open(os.path.join(root, ".sdlc/state/runs.log"))]
        health = [r for r in runs if r["hook"] == "health"]
        assert [r["result"] for r in health] == ["fail", "fail", "fail", "exhausted", "pass"], runs
        assert all(r["agent"] == "implementer" for r in health), runs
        # dòng `agent` chỉ khi agent dừng thật: exhausted (3 vòng), rồi pass ngay
        assert [(r["health"], r["heal"]) for r in runs if r["hook"] == "agent"] == [("exhausted", 3), ("pass", 0)], runs
        assert run("subagent_stop.py", {"agent_type": "sdlc-builder:reviewer"}, root) is None
    finally:
        shutil.rmtree(root)


def test_metrics():
    import metrics
    root = project()
    try:
        tr = os.path.join(root, "t.jsonl")
        with open(tr, "w") as f:
            u = {"input_tokens": 100, "cache_read_input_tokens": 900, "output_tokens": 50}
            for ts, mid in (("2026-11-26T10:00:00.000Z", None), ("2026-11-26T10:01:00.000Z", "m1"),
                            ("2026-11-26T10:01:01.000Z", "m1"), ("2026-11-26T10:02:30.000Z", "m2")):
                msg = {"id": mid, "usage": u} if mid else {"content": "x"}
                f.write(json.dumps({"timestamp": ts, "message": msg}) + "\n")
        assert run("subagent_stop.py", {"agent_type": "sdlc-builder:reviewer", "agent_id": "r1",
                                        "agent_transcript_path": tr}, root) is None
        assert run("subagent_stop.py", {"agent_type": "Explore"}, root) is None  # không phải agent plugin
        c.append_run(root, {"time": "2026-11-26T10:05:00", "cmd": "review", "result": "done", "heal": 0})
        rows = metrics.load(root)
        ag = [r for r in rows if r.get("hook") == "agent"]
        assert len(ag) == 1 and ag[0]["duration_s"] == 150, rows
        assert ag[0]["tokens_in"] == 2000 and ag[0]["tokens_out"] == 100, ag  # m1 hai dòng chỉ tính một lần
        rep = metrics.report(rows)
        assert "| reviewer | 1 | 2m30s | 2.0k / 0.1k |" in rep and "| review | 1 | done 1 | 0 |" in rep, rep
        assert metrics.report(metrics.load(root, "2099-01-01")).startswith("Chưa có số liệu")
        # tắt hooks.metrics → không ghi dòng agent
        open(os.path.join(root, ".sdlc/config.yaml"), "a").write("hooks:\n  metrics: false\n")
        run("subagent_stop.py", {"agent_type": "sdlc-builder:advisor"}, root)
        assert not [r for r in metrics.load(root) if r.get("agent") == "advisor"]
    finally:
        shutil.rmtree(root)


def test_scope_mapping():
    import test_scope as ts
    root = tempfile.mkdtemp(prefix="sdlc-scope-")
    try:
        for f in ("src/app/booking.py", "tests/test_booking.py", "src/app/room.py",
                  "web/src/Room.tsx", "web/src/Room.test.tsx", "api/src/main/java/a/BookingService.java",
                  "api/src/test/java/a/BookingServiceTest.java", "node_modules/x/Room.test.tsx", "svc/pay.go"):
            os.makedirs(os.path.join(root, os.path.dirname(f)), exist_ok=True)
            open(os.path.join(root, f), "w").close()
        sc = ts.scope(root, ["src/app/booking.py", "src/app/room.py", "web/src/Room.tsx",
                             "api/src/main/java/a/BookingService.java", "svc/pay.go", "README.md"])
        assert sc["test_files"] == ["api/src/test/java/a/BookingServiceTest.java", "tests/test_booking.py",
                                    "web/src/Room.test.tsx"], sc  # node_modules bị bỏ qua
        assert sc["missing"] == ["src/app/room.py"], sc  # .go không bắt buộc, .md không phải code
        cmd = ts.render("pytest {test_files} && mvn -Dtest={test_classes_csv} test && go test {packages}", sc)
        assert "tests/test_booking.py" in cmd and "BookingServiceTest" in cmd and "./svc" in cmd, cmd
        assert "--tests '*BookingServiceTest'" in ts.render("{gradle_tests}", sc)
        assert ts.render("{dotnet_filter}", sc).count("FullyQualifiedName~") == 3
        # transcript: chỉ lấy file từ Edit / Write của chính agent
        tr = os.path.join(root, "t.jsonl")
        with open(tr, "w") as f:
            for name, fp in (("Edit", "src/app/booking.py"), ("Read", "src/app/room.py"),
                             ("Write", os.path.join(root, "tests/test_booking.py"))):
                f.write(json.dumps({"message": {"content": [{"type": "tool_use", "name": name,
                                                            "input": {"file_path": fp}}]}}) + "\n")
        assert ts.files_from_transcript(tr, root) == ["src/app/booking.py", "tests/test_booking.py"]
        assert ts.files_from_transcript(os.path.join(root, "none.jsonl"), root) is None
        # Odoo: file khai báo không cần test riêng; {odoo_addons} = addon chứa file đã sửa
        for f in ("addons/sale_x/__manifest__.py", "addons/sale_x/models/order.py",
                  "addons/sale_x/tests/test_order.py"):
            os.makedirs(os.path.join(root, os.path.dirname(f)), exist_ok=True)
            open(os.path.join(root, f), "w").close()
        sc = ts.scope(root, ["addons/sale_x/__manifest__.py", "addons/sale_x/__init__.py",
                             "addons/sale_x/models/order.py", "app/migrations/0002_x.py"])
        assert sc["missing"] == [] and sc["test_files"] == ["addons/sale_x/tests/test_order.py"], sc
        assert ts.render("--test-tags {odoo_test_tags} -u {odoo_addons}", sc, root) == "--test-tags /sale_x -u sale_x"
        # IT / E2E khai `covers:` → file không cần UT cùng tên; IT không đưa vào test_files (không chạy trong hook)
        for f, body in (("tests/integration/test_booking_flow.py", '"""IT-001\ncovers: src/app/room.py, src/repo/\n"""\n'),
                        ("e2e/booking.spec.ts", "// covers: web/src/pages/**/*.vue\n"),
                        ("src/repo/room_repo.py", ""), ("web/src/pages/a/Book.vue", ""), ("src/app/other.py", "")):
            os.makedirs(os.path.join(root, os.path.dirname(f)), exist_ok=True)
            open(os.path.join(root, f), "w").write(body)
        sc = ts.scope(root, ["src/app/room.py", "src/repo/room_repo.py", "web/src/pages/a/Book.vue", "src/app/other.py"])
        assert sc["missing"] == ["src/app/other.py"], sc
        assert sc["covered"] == {"src/app/room.py": "tests/integration/test_booking_flow.py",
                                 "src/repo/room_repo.py": "tests/integration/test_booking_flow.py",
                                 "web/src/pages/a/Book.vue": "e2e/booking.spec.ts"}, sc
        assert "tests/integration/test_booking_flow.py" not in sc["test_files"], sc
    finally:
        shutil.rmtree(root)


def test_self_heal_code_scoped():
    root = project(test_cmd="echo FULL; exit 1")
    try:
        prof = os.path.join(root, ".sdlc/profile.yaml")
        open(prof, "a").write("")
        text = open(prof).read().replace('    lint: ""', '    lint: ""\n    test_changed: "echo SCOPED {test_files}; exit 1"')
        open(prof, "w").write(text)
        for f in ("src/booking.py", "tests/test_booking.py", "src/room.py"):
            os.makedirs(os.path.join(root, os.path.dirname(f)), exist_ok=True)
            open(os.path.join(root, f), "w").close()
        tr = os.path.join(root, "t.jsonl")
        with open(tr, "w") as f:
            f.write(json.dumps({"message": {"content": [{"type": "tool_use", "name": "Edit",
                                                        "input": {"file_path": "src/booking.py"}}]}}) + "\n")
        inp = {"agent_type": "sdlc-builder:implementer", "agent_id": "s1", "agent_transcript_path": tr}
        r = run("subagent_stop.py", inp, root)["reason"]
        assert "SCOPED tests/test_booking.py" in r and "FULL" not in r, r
        # sửa file chưa có test → chặn, yêu cầu viết unit test
        with open(tr, "a") as f:
            f.write(json.dumps({"message": {"content": [{"type": "tool_use", "name": "Edit",
                                                        "input": {"file_path": "src/room.py"}}]}}) + "\n")
        r = run("subagent_stop.py", {**inp, "agent_id": "s2"}, root)["reason"]
        assert "Chưa có unit test" in r and "src/room.py" in r, r
        # agent không sửa code → bỏ qua test giới hạn, không chạy toàn bộ
        open(tr, "w").close()
        assert run("subagent_stop.py", {**inp, "agent_id": "s3"}, root) is None
    finally:
        shutil.rmtree(root)


def test_self_heal_docs():
    root = project()
    try:
        subprocess.run(["git", "init", "-q"], cwd=root, check=True)
        bd = os.path.join(root, "docs", "bd.md")
        open(bd, "w").write("<!-- Template: templates/design/basic-design.md -->\nNgày YYYY-MM-DD\n"
                            "#### BD-001: x\n#### BD-001: y\nREQ-009 (chờ Q-001) E0001\n")
        out = run("subagent_stop.py", {"agent_type": "sdlc-builder:designer", "agent_id": "d1"}, root)
        r = out["reason"]
        for s in ("comment hướng dẫn", "YYYY-MM-DD", "BD-001", "REQ-009", "Q-001 đã answered"):
            assert s in r, (s, r)
        open(bd, "w").write("#### BD-001: x\nREQ-001 (chờ Q-002)\n")
        assert run("subagent_stop.py", {"agent_type": "sdlc-builder:designer", "agent_id": "d1"}, root) is None
    finally:
        shutil.rmtree(root)


def test_questions_sharded():
    """Mỗi người một file + mã riêng; file cũ docs/questions.md vẫn được đọc; ID không trùng giữa 2 người."""
    root = project()
    try:
        os.makedirs(os.path.join(root, "docs", "questions"))
        prof = c.load_yaml(os.path.join(root, ".sdlc", "profile.yaml"))
        loc = os.path.join(root, ".sdlc", "state", "local.yaml")
        ids = []
        for who in ("AA", "BB"):  # hai người "chạy song song": mỗi người cùng ra số 001
            open(loc, "w").write(f"owner: {who}\n")
            ids.append(c.next_question_id(root, prof))
        assert ids == ["Q-AA-001", "Q-BB-001"], ids
        open(os.path.join(root, "docs", "questions", "AA.md"), "w").write(
            "ID cuối đã cấp: Q-AA-004\n| Q-AA-002 | open |\n| Q-AA-003 | deferred |\n")
        open(loc, "w").write("owner: AA\n")
        assert c.next_question_id(root, prof) == "Q-AA-005"
        import context as ctx
        assert ctx.count_questions(root, prof) == {"open": 2, "deferred": 1}  # Q-002 cũ + Q-AA-002; Q-AA-003
        bd = os.path.join(root, "docs", "bd.md")
        subprocess.run(["git", "init", "-q"], cwd=root, check=True)
        open(bd, "w").write("#### BD-001: x\nREQ-001 (chờ Q-AA-002) (chờ Q-002) (chờ Q-BB-009)\n")
        r = run("subagent_stop.py", {"agent_type": "sdlc-builder:designer", "agent_id": "d1"}, root)["reason"]
        assert "Q-BB-009" in r and "Q-AA-002" not in r and "(chờ Q-002)` nhưng" not in r, r
    finally:
        shutil.rmtree(root)


def test_owner_ids():
    import subagent_stop as s
    assert s.DEF_HEADING.findall("## BD-TUANHA-001: a\n## BD-001 b") == ["BD-TUANHA-001", "BD-001"]
    assert s.REQ_REF.findall("REQ-AA-003, REQ-004") == ["REQ-AA-003", "REQ-004"]
    assert s.PLACEHOLDER.search("CR-AA-0xx")
    root = tempfile.mkdtemp()
    try:
        os.makedirs(c.sdlc_path(root, "memory"))
        open(c.sdlc_path(root, "memory", "decisions.md"), "w").write(
            "## DEC-AA-001: x\n## DEC-AA-001: y\n## DEC-BB-001: z\n")
        assert c.duplicate_ids(root) == ["DEC-AA-001"], c.duplicate_ids(root)
    finally:
        shutil.rmtree(root)
    # hook thật: tài liệu trộn ID cũ và mới
    root = project()
    try:
        subprocess.run(["git", "init", "-q"], cwd=root, check=True)
        bd = os.path.join(root, "docs", "bd.md")
        open(bd, "w").write("#### BD-001: x\n#### BD-AA-001: y\n#### BD-AA-001: z\nREQ-001 REQ-AA-009\n")
        r = run("subagent_stop.py", {"agent_type": "sdlc-builder:designer", "agent_id": "d1"}, root)["reason"]
        assert "trùng: BD-AA-001" in r and "REQ-AA-009" in r and "REQ-001," not in r, r
        open(bd, "w").write("#### BD-001: x\n#### BD-AA-001: y\nREQ-001\n")
        assert run("subagent_stop.py", {"agent_type": "sdlc-builder:designer", "agent_id": "d1"}, root) is None
    finally:
        shutil.rmtree(root)

def test_branch_guard():
    root = project()
    try:
        subprocess.run(["git", "init", "-q", "-b", "main"], cwd=root, check=True)
        bash = lambda cmd: decision(run("pre_tool_use.py", {"tool_name": "Bash", "tool_input": {"command": cmd}}, root))  # noqa: E731
        for cmd in ("git push origin main", "git push", "git push -u origin HEAD", "git push origin feat:master",
                    "npm test && git push --force origin +main", "git push --all"):
            assert bash(cmd) == "ask", cmd
        for cmd in ("git push origin feature/TASK-1", "git push origin main:feature/x", "git status"):
            assert bash(cmd) is None, cmd
        cfg = open(os.path.join(root, ".sdlc/config.yaml")).read().replace(
            "safety:\n", "safety:\n  protected_branch_push: deny\n")
        open(os.path.join(root, ".sdlc/config.yaml"), "w").write(cfg)
        assert bash("git push origin main") == "deny"
        open(os.path.join(root, ".sdlc/config.yaml"), "w").write(cfg.replace("deny", "allow"))
        assert bash("git push origin main") is None
    finally:
        shutil.rmtree(root)


def test_self_heal_advise():
    root = project(test_cmd="echo boom; exit 1")
    try:
        inp = {"agent_type": "sdlc-builder:implementer", "agent_id": "a2"}
        assert run("subagent_stop.py", inp, root)["decision"] == "block"  # lần 1
        assert run("subagent_stop.py", inp, root) is None  # cùng lỗi lần 2 → dừng sớm để hỏi advisor
        last = json.load(open(os.path.join(root, ".sdlc/state/health-last.json")))
        assert last["result"] == "advise" and last["attempts"] == 1 and "boom" in last["log"], last
        out = run("subagent_stop.py", inp, root)  # sau advisor: tiếp tục đếm, không advise lần nữa
        assert out["decision"] == "block" and "2/3" in out["reason"], out
        # tắt advisor → không advise
        root2 = project(test_cmd="echo boom; exit 1")
        open(os.path.join(root2, ".sdlc/config.yaml"), "a").write("advisor:\n  enabled: false\n")
        for i in (1, 2, 3):
            assert run("subagent_stop.py", inp, root2)["decision"] == "block", i
        shutil.rmtree(root2)
    finally:
        shutil.rmtree(root)


def test_prompt_log():
    import metrics
    root = project()
    try:
        assert run("prompt_log.py", {"prompt": "/sdlc-builder:implement  next\nTASK-1", "session_id": "s1"}, root) is None
        run("prompt_log.py", {"prompt": "sửa lỗi login " + "x" * 300, "session_id": "s1"}, root)
        rows = [json.loads(x) for x in open(os.path.join(root, ".sdlc/state/runs.log"))]
        assert rows[0]["cmd"] == "implement" and rows[0]["args"] == "next TASK-1", rows
        assert rows[1]["cmd"] is None and len(rows[1]["text"]) == 120 and rows[1]["chars"] == 314, rows
        rep = metrics.report(metrics.load(root))
        assert "| /sdlc-builder:implement | 1 | 50% |" in rep and "| (prompt khác) | 1 | 50% |" in rep, rep
        assert "## Command" not in rep, rep  # dòng prompt không bị tính là command
        open(os.path.join(root, ".sdlc/config.yaml"), "a").write("hooks:\n  prompt_log: false\n")
        run("prompt_log.py", {"prompt": "x"}, root)
        assert len(open(os.path.join(root, ".sdlc/state/runs.log")).readlines()) == 2
    finally:
        shutil.rmtree(root)


def test_context_patterns():
    root = project()
    try:
        os.makedirs(os.path.join(root, ".sdlc/memory"))
        open(os.path.join(root, ".sdlc/memory/patterns.md"), "w").write(
            "# Patterns\n\n## PAT-001: Dùng transaction cho import\n- Trạng thái: active\n\n"
            "## PAT-002: Cách cũ\n- Trạng thái: superseded by PAT-003\n\n## PAT-003: Retry API ngoài\n- Status: active\n")
        ctx = run("context.py", {"agent_type": "sdlc-builder:implementer"}, root, "subagent")["hookSpecificOutput"]["additionalContext"]
        assert "PAT-001 Dùng transaction cho import; PAT-003 Retry API ngoài" in ctx and "PAT-002" not in ctx, ctx
    finally:
        shutil.rmtree(root)


def test_main_doc_check():
    root = project()
    try:
        subprocess.run(["git", "init", "-q"], cwd=root, check=True)
        bad, other = os.path.join(root, "docs", "scr.md"), os.path.join(root, "docs", "wip.md")
        open(bad, "w").write("Ngày YYYY-MM-DD\n")
        open(other, "w").write("REQ-999\n")  # lỗi nhưng phiên này không sửa → bỏ qua
        tr = os.path.join(root, "t.jsonl")
        open(tr, "w").write(json.dumps({"message": {"content": [
            {"type": "tool_use", "name": "Write", "input": {"file_path": bad}}]}}) + "\n")
        inp = {"transcript_path": tr, "session_id": "s1"}
        for i in (1, 2, 3):
            out = run("subagent_stop.py", inp, root, "main")
            assert out["decision"] == "block" and f"{i}/3" in out["reason"] and "YYYY-MM-DD" in out["reason"], out
            assert "wip.md" not in out["reason"], out
        assert run("subagent_stop.py", inp, root, "main") is None  # hết lượt → im lặng
        open(bad, "w").write("Ngày 2026-11-30\n")
        assert run("subagent_stop.py", inp, root, "main") is None
        assert not os.path.exists(os.path.join(root, ".sdlc/state/heal-main-s1.json"))
        assert run("subagent_stop.py", {"session_id": "s2"}, root, "main") is None  # không có transcript
    finally:
        shutil.rmtree(root)

def test_control_guard():
    root = project()
    try:
        sd = lambda n: os.path.join(root, ".sdlc", n)  # noqa: E731
        pre = lambda inp: decision(run("pre_tool_use.py", inp, root))  # noqa: E731
        edit = lambda n, old, new, **kw: {"tool_name": "Edit", "tool_use_id": kw.pop("tid", "t1"),  # noqa: E731
                                          "tool_input": {"file_path": sd(n), "old_string": old, "new_string": new}, **kw}
        open(sd("history.log"), "w").write("2026-10-20T09:00 | a | init | - | x\n")
        # 1. agent con: chặn mọi ghi file điều khiển (Edit / Write / Bash)
        dz = {"agent_type": "sdlc-builder:designer"}
        assert pre(edit("state.yaml", "in-review", "approved", **dz)) == "deny"
        assert pre({**dz, "tool_name": "Write", "tool_input": {"file_path": sd("locks.json"), "content": "{}"}}) == "deny"
        assert pre({**dz, "tool_name": "Bash", "tool_input": {"command": "echo x >> .sdlc/history.log"}}) == "deny"
        assert pre({**dz, "tool_name": "Bash", "tool_input": {"command": "cat .sdlc/state.yaml"}}) is None
        assert pre({**dz, "tool_name": "Write", "tool_input": {"file_path": sd("state/local.yaml"), "content": "x"}}) is None
        # 2. phiên chính: duyệt / mở khóa / nới config → ask; sửa thường → cho qua
        assert pre(edit("state.yaml", "status: in-review", "status: approved")) == "ask"
        assert pre(edit("state.yaml", "current_phase: design-basic", "current_phase: design-detail")) == "ask"  # sai thứ tự pha → hỏi
        assert pre(edit("state.yaml", "status: in-review", "status: in-review\n    gate_override: x")) == "ask"
        locks = open(sd("locks.json")).read()
        unlock = locks.replace('"unlocked": []', '"unlocked": [{"path": "docs/01-requirements/srs.md", "cr": "CR-1"}]')
        out = run("pre_tool_use.py", {"tool_name": "Write", "tool_use_id": "t2",
                                      "tool_input": {"file_path": sd("locks.json"), "content": unlock}}, root)
        assert decision(out) == "ask" and "mở khóa: docs/01-requirements/srs.md" in str(out), out
        assert pre(edit("config.yaml", "max_attempts: 3", "max_attempts: 1")) == "ask"  # health_check
        assert pre(edit("config.yaml", "lock_approved_docs: true", "lock_approved_docs: false")) == "ask"
        open(sd("config.yaml"), "a").write("test:\n  ui_tool: playwright\n")
        assert pre(edit("config.yaml", "ui_tool: playwright", "ui_tool: cypress")) is None
        assert pre({"tool_name": "Bash", "tool_input": {"command": "sed -i 's/x/y/' .sdlc/locks.json"}}) == "ask"
        assert pre({"tool_name": "Bash", "tool_input": {"command": "echo '| gate pass |' >> .sdlc/history.log"}}) is None
        assert pre({"tool_name": "Bash", "tool_input": {"command": "git add .sdlc/state.yaml"}}) is None
        # ghi tay dòng approve-confirmed → chặn
        assert pre({"tool_name": "Bash", "tool_input": {"command": "echo 'approve-confirmed' >> .sdlc/history.log"}}) == "deny"
        assert pre(edit("history.log", "x\n", "x\nT | a | approve-confirmed | y | z\n")) == "deny"
        # tạo mới (init) → không hỏi
        os.remove(sd("locks.json"))
        assert pre({"tool_name": "Write", "tool_input": {"file_path": sd("locks.json"),
                                                         "content": '{"locked": [], "unlocked": []}'}}) is None
        open(sd("locks.json"), "w").write(locks)
        # 3. đã đồng ý (tool chạy) → PostToolUse ghi approve-confirmed; tool khác → không ghi
        run("post_tool_use.py", {"tool_use_id": "t2", "tool_name": "Write"}, root)
        run("post_tool_use.py", {"tool_use_id": "zzz", "tool_name": "Edit"}, root)
        hist = open(sd("history.log")).read().splitlines()
        assert len(hist) == 2 and "| approve-confirmed | .sdlc/locks.json | mở khóa: docs/01-requirements/srs.md" in hist[1], hist
        run("post_tool_use.py", {"tool_use_id": "t2"}, root)  # không ghi hai lần
        assert len(open(sd("history.log")).read().splitlines()) == 2
        # 4. gates.approval: auto → duyệt / khóa không hỏi; mở khóa, gate_override vẫn hỏi
        cfg = open(sd("config.yaml")).read()
        open(sd("config.yaml"), "w").write(cfg + "gates:\n  approval: auto\n")
        assert pre(edit("state.yaml", "status: in-review", "status: approved")) is None
        lock_more = locks.replace('"locked": [', '"locked": [{"path": "docs/02/", "phase": "design-basic"}, ')
        assert pre({"tool_name": "Write", "tool_input": {"file_path": sd("locks.json"), "content": lock_more}}) is None
        assert pre({"tool_name": "Write", "tool_input": {"file_path": sd("locks.json"), "content": unlock}}) == "ask"
        assert pre(edit("state.yaml", "status: in-review", "status: in-review\n    gate_override: x")) == "ask"
        # 5. profile.yaml (stack.commands do hook chạy bằng shell) + memory/ (chèn vào context mọi agent)
        im = {"agent_type": "sdlc-builder:implementer"}
        prof = "project: a\nstack:\n  commands:\n    build: make\n    test: |\n      pytest\n"
        open(sd("profile.yaml"), "w").write(prof)
        for n in ("profile.yaml", "memory/patterns.md", "memory/decisions.md", "packs/python.md", "flows/security.yaml"):
            assert pre(edit(n, "a", "b", **im)) == "deny", n
            assert pre({**im, "tool_name": "Bash", "tool_input": {"command": f"echo x >> .sdlc/{n}"}}) == "deny", n
            assert pre({**im, "tool_name": "Bash", "tool_input": {"command": f"cat .sdlc/{n}"}}) is None, n
        assert pre({**im, "tool_name": "Bash", "tool_input": {"command": "echo x > src/profile.yaml"}}) is None
        assert pre({**im, "tool_name": "Write", "tool_input": {"file_path": os.path.join(root, "src/memory/a.md"), "content": "x"}}) is None
        assert pre(edit("profile.yaml", "build: make", "build: evil")) == "ask"
        assert pre(edit("profile.yaml", "    build: make\n", "    build: make\n    lint: evil\n")) == "ask"
        try:
            import yaml  # noqa: F401
            assert pre(edit("profile.yaml", "      pytest", "      evil")) == "ask"  # chuỗi nhiều dòng
        except ImportError:
            pass
        assert pre(edit("profile.yaml", "project: a", "project: b")) is None
        for n in ("memory/patterns.md", "packs/python.md", "flows/security.yaml"):
            assert pre(edit(n, "a", "b")) is None, n
        assert pre({**im, "tool_name": "Bash", "tool_input": {"command": "echo x > .sdlc/packs-old.md"}}) is None
        custom = lambda f: {**im, "tool_name": "Write", "tool_input": {"file_path": os.path.join(root, f), "content": "x"}}  # noqa: E731
        assert pre(custom("tools/packs/a.md")) is None
        open(sd("config.yaml"), "w").write(cfg + "packs:\n  dir: ./tools/packs/\n")  # packs.dir đổi chỗ
        assert pre(custom("tools/packs/a.md")) == "deny" and pre(custom("tools/a.md")) is None
        open(sd("config.yaml"), "w").write(cfg)
        assert pre({"tool_name": "Bash", "tool_input": {"command": "echo x >> .sdlc/memory/patterns.md"}}) is None
        os.remove(sd("profile.yaml"))  # chưa init → hook không chạy, init tạo mới bình thường
        assert pre({"tool_name": "Write", "tool_input": {"file_path": sd("profile.yaml"), "content": prof}}) is None
        open(sd("profile.yaml"), "w").write(prof)
        # tắt hook
        open(sd("config.yaml"), "w").write(cfg + "hooks:\n  control_guard: false\n")
        assert pre(edit("state.yaml", "status: in-review", "status: approved", **dz)) is None
    finally:
        shutil.rmtree(root)


def test_pack_resolve():
    import pack
    pack._selfcheck()


def test_code_index():
    import code_index
    code_index._selfcheck()


def test_grep_context():
    import grep_context
    grep_context._selfcheck()


def test_source_tree():
    import source_tree
    source_tree._selfcheck()


def test_id_prefixes():
    """Mỗi loại ID trong profile mẫu một tiền tố riêng (inventory từng trùng INV- với bất biến → truy vết báo sai)."""
    text = open(os.path.join(HERE, "..", "skills", "init", "profile.template.yaml"), encoding="utf-8").read()
    pre = re.findall(r"(?m)^ +\w+: ([A-Z]+-)\{", text)
    assert "LEG-" in pre and "INV-" in pre and len(pre) == len(set(pre)), pre


def test_ui_packs():
    """design ui gọi các mục này của pack ui-<tool> theo đúng tên."""
    for p in ("ui-figma", "ui-penpot"):
        text = open(os.path.join(HERE, "..", "skills", "sdlc-core", "packs", p + ".md"), encoding="utf-8").read()
        for s in ("Kết nối", "Đọc thiết kế", "Token", "Ghi vào công cụ", "Check", "Link", "Pitfall"):
            assert f"\n## {s}\n" in text, (p, s)


def test_agentic():
    """security agentic đọc mục này của pack plugin và của pack dự án; điểm AIVSS khớp fixture trong đặc tả."""
    import aivss
    import pack
    aivss._selfcheck()
    root = tempfile.mkdtemp()
    try:
        assert "approval_mode" in pack.resolve("maf", root)["sections"]["Checklist agentic"]
        os.makedirs(os.path.join(root, ".sdlc/packs"))
        open(os.path.join(root, ".sdlc/packs/langgraph.md"), "w").write("# langgraph\nextends: —\n\n## Checklist agentic\n- riêng\n")
        assert pack.resolve("langgraph", root)["sections"] == {"Checklist agentic": "- riêng"}
    finally:
        shutil.rmtree(root)


def test_system_map():
    import system_map
    system_map._selfcheck()


TRACE_FIXTURE = {
    ".sdlc/profile.yaml": "methodology: waterfall\nproject_type: feature\npaths:\n  docs: docs\n  test_design: test-design\n"
                          "  source: .\n",
    ".sdlc/state.yaml": "current_phase: qa\ntasks:\n  - id: TASK-001\n    status: todo\n    links: [DD-001, UT-001]\n",
    "docs/01-requirements/srs.md": "# SRS\n| ID | Tên | Mô tả |\n|---|---|---|\n| REQ-001 | Đặt phòng | |\n"
                                   "| REQ-002 | Báo cáo | |\n\n| SCR-001 | Đặt phòng | REQ-001 |\n",
    "docs/02-basic-design/basic-design.md": "| ID | Tên | REQ | SCR |\n|---|---|---|---|\n| BD-001 | Đặt phòng | REQ-001 | SCR-001 |\n",
    "docs/03-detail-design/booking.md": (
        "# DD booking\n| BD liên quan | BD-001 |\n## 6. Chi tiết xử lý\n### DD-001: Duyệt đặt phòng\nGọi DD-099.\n"
        "<!-- ví dụ template: DD-777 -->\n## 8. Bất biến\n| ID | Bất biến | Nguồn |\n|---|---|---|\n"
        "| INV-001 | Không trùng | REQ-001, DD-001 |\n\n| Lần | INV | Đường lỗi |\n|---|---|---|\n"
        "| CE-1 | INV-001 | A, B, duyệt A, duyệt B |\n| CE-2 | INV-001 | A, huỷ, B |\n"),
    "test-design/test-cases/UT-booking.md": (
        "| Cơ sở | DD-001 |\n| ID | Kỹ thuật | Refer | Kết quả |\n|---|---|---|---|\n"
        "| UT-001 | model | DD-001 INV-001 CE-1<br>`tests/test_booking.py::test_ce1` | OK |\n"
        "| UT-002 | example | `tests/test_booking.py::test_missing` | NG |\n"),
    "tests/test_booking.py": "def test_ce1():\n    pass\n",
    "docs/questions/TUANHA.md": (
        "| ID | Ngày | Pha | Liên quan | Câu hỏi | Hỏi ai | Hạn | Trạng thái | Trả lời | Người | Ngày TL | Xử lý |\n"
        "|---|---|---|---|---|---|---|---|---|---|---|---|\n"
        "| Q-TUANHA-001 | 2026-12-01 | design-detail | DD-001 | Khóa? | KH | 2026-12-10 | open | | | | |\n"
        "| Q-TUANHA-002 | 2026-12-01 | release | — | Ngày go-live? | KH | | open | | | | |\n"),
}


def test_trace_and_gate():
    import gate_check
    import trace_check
    root = tempfile.mkdtemp(prefix="sdlc-gate-")
    try:
        for p, body in TRACE_FIXTURE.items():
            os.makedirs(os.path.join(root, os.path.dirname(p)), exist_ok=True)
            open(os.path.join(root, p), "w").write(body)
        g, _, _ = trace_check.build(root)
        assert g.kind["DD-001"] == "DD" and g.up["DD-001"] == {"BD-001"}, g.up  # BD từ phần đầu file DD
        assert g.closure("UT-001") >= {"DD-001", "INV-001", "BD-001", "REQ-001"}, g.closure("UT-001")
        found = {(x["id"], x["gap"]) for x in trace_check.gaps(g)}
        assert ("REQ-002", "no_design") in found and ("REQ-002", "no_test") in found, found
        assert ("REQ-001", "no_design") not in found and ("REQ-001", "no_test") not in found, found
        assert ("INV-001 CE-2", "ce_no_test") in found and ("INV-001 CE-1", "ce_no_test") not in found, found
        assert ("DD-099", "dangling") in found and not any(i == "DD-777" for i, _ in found), found  # comment bị bỏ
        assert ("INV-001", "inv_no_test") not in found and ("REQ-001", "no_task") not in found, found
        # [as-is] trên dòng định nghĩa: chỉ mục đó được miễn khoảng trống; nhắc trong thân thì không
        srs = next(p for p in TRACE_FIXTURE if "REQ-002" in TRACE_FIXTURE[p] and g.files["REQ-002"] == {p})
        body = TRACE_FIXTURE[srs]
        line = next(x for x in body.splitlines() if re.match(r"\s*(#+\s+|\|\s*)REQ-002\b", x))
        marked = line.rstrip().rstrip("|").rstrip() + " [as-is]" + (" |" if line.lstrip().startswith("|") else "")
        open(os.path.join(root, srs), "w").write(body.replace(line, marked))
        assert not [x for x in trace_check.gaps(trace_check.build(root)[0]) if x["id"] == "REQ-002"]
        open(os.path.join(root, srs), "w").write(body)
        meth = c.methodology(root, {"methodology": "waterfall"})
        assert "no_task" not in trace_check.phase_gaps(meth, "qa") and "no_test" in trace_check.phase_gaps(meth, "qa")
        assert "no_test" not in trace_check.phase_gaps(meth, "design-detail")
        # ma trận dựng lại giữ cột Kết quả cũ
        open(os.path.join(root, "test-design/traceability-matrix.md"), "w").write(
            "| REQ | Mô tả | BD | DD | SCR | TASK | AT | ST | IT | UT | Kết quả |\n| REQ-001 | Đặt | | | | | | | | | ✅ 1/1 |\n")
        assert trace_check.main(["rebuild", "--root", root, "--write"]) == 0
        mx = open(os.path.join(root, "test-design/traceability-matrix.md")).read()
        assert "| REQ-001 | Đặt | BD-001 | DD-001 | SCR-001 | TASK-001 |  |  |  | UT-001, UT-002 | ✅ 1/1 |" in mx, mx
        # gate qa: thiếu test-plan/, câu hỏi design-detail open, REQ-002 thiếu test, script thiếu tên test, NG không BUG
        r = gate_check.gate(root)
        st = {x["check"]: x for x in r["rows"]}
        assert not r["mechanical_ok"] and st["outputs"]["status"] == "fail", st["outputs"]
        assert st["questions"]["status"] == "fail" and "Q-TUANHA-001" in st["questions"]["detail"] \
            and "Q-TUANHA-002" not in st["questions"]["detail"], st["questions"]  # câu của pha release chưa chặn qa
        assert st["trace"]["status"] == "warn" and "REQ-002" in st["trace"]["detail"], st["trace"]  # waterfall: recommended
        assert st["scripts"]["status"] == "fail" and "test_missing" in st["scripts"]["detail"], st["scripts"]
        assert st["review"]["status"] == "pending" and any(x["check"] == "criteria" for x in r["rows"])
        assert "test-pass" not in st  # pha qa không xét test pass
        r = gate_check.gate(root, "implement")
        tp = next(x for x in r["rows"] if x["check"] == "test-pass")
        assert tp["status"] == "fail" and "UT-002" in tp["detail"], tp
    finally:
        shutil.rmtree(root)


def test_real_test_report():
    """Gate dùng kết quả JUnit XML thật: skip / fail chặn; thiếu báo cáo, code cũ → v-model chặn, còn lại cảnh báo."""
    import junit_report as t
    # nối tên: pytest, JUnit, Go, vitest, ID trong tên; lớp khác / file khác không khớp
    tc = lambda f, n, s="pass": {"file": f, "cls": f, "name": n, "status": s}  # noqa: E731
    hit = lambda ref, x: bool(t.matches("UT-001", f"| UT-001 | `{ref}` |", [x]))  # noqa: E731
    assert hit("backend/tests/test_a.py::test_x", tc("tests.test_a", "test_x[1]"))
    assert hit("tests/test_a.py::TestX::test_x", tc("tests.test_a.TestX", "test_x"))
    assert not hit("tests/test_a.py::TestX::test_x", tc("tests.test_a.TestY", "test_x"))
    assert not hit("tests/test_a.py::test_x", tc("tests.test_b", "test_x")) and not hit("tests/test_a.py::test_x", tc("tests.test_a", "test_xy"))
    assert hit("src/test/java/com/x/ATest.java::tinhTong", tc("com.x.ATest", "tinhTong()"))
    assert hit("pkg/cart/cart_test.go::TestSum", tc("github.com/a/pkg/cart", "TestSum"))
    assert hit("e2e/a.spec.ts::tính tổng", tc("a.spec.ts", "nhóm > tính tổng"))
    assert hit("e2e/a.spec.ts::x", tc("khac.spec.ts", "UT-001 mở")) and not hit("e2e/a.spec.ts::x", tc("khac.spec.ts", "UT-0010 mở"))
    assert t.script_refs("`docs/a.md::x` `src/app/a.py` `a.py::x`") == []  # không phải script test
    root = tempfile.mkdtemp(prefix="sdlc-junit-")

    def put(p, body):
        os.makedirs(os.path.dirname(os.path.join(root, p)), exist_ok=True)
        open(os.path.join(root, p), "w").write(body)

    def suite(*cases, code=0):  # lệnh test giả: chép XML vào {report}
        body = "".join(f'<testcase classname="tests.test_a" name="{n}">{x}</testcase>' for n, x in cases)
        put(".sdlc/x.xml", f"<testsuites><testsuite>{body}</testsuite></testsuites>")
        put(".sdlc/profile.yaml", "methodology: waterfall\nstack:\n  commands:\n"
            f"    test_report: \"cp .sdlc/x.xml {{report}}/x.xml; exit {code}\"\n")
        return run_main(t.main, ["run", "--root", root])

    try:
        subprocess.run(["git", "init", "-q"], cwd=root, check=True)
        put("docs/a.md", "### REQ-001: A\n### DD-001: d\nREQ-001\n")
        spec = ("| UT-001 | DD-001 `tests/test_a.py::test_1` | {} |\n| UT-002 | DD-001 `tests/test_a.py::test_2` | |\n"
                "| UT-003 | DD-001 nhìn | |\n| UT-004 | DD-001 `e2e/a.spec.ts::UT-004` | |\n")
        put("test-design/ut.md", spec.format(""))
        put("tests/test_a.py", "x = 1\n")
        put(".sdlc/profile.yaml", "methodology: waterfall\n")
        prof = c.load_project(root)[0]
        gate = lambda m="waterfall", ph="implement": t.gate(root, prof, c.methodology(root, {"methodology": m}), ph)  # noqa: E731
        assert gate()[0] == "warn" and gate("v-model")[0] == "fail" and run_main(t.main, ["run", "--root", root]) == 2
        assert suite(("test_1", ""), ("test_2", "")) == 0
        assert gate("v-model")[0] == "pass" and "1 case không có script" in gate()[1], gate()
        assert gate("v-model", "test-unit")[0] == "fail" and "UT-004" in gate("v-model", "test-unit")[1]  # e2e: đòi ở pha test
        g = __import__("trace_check").build(root)[0]
        assert t.req_result(g, "REQ-001", t.results(root, prof, g)) == "⏳ 2/4"
        # tài liệu đổi không làm báo cáo cũ; code đổi thì có
        put("docs/b.md", "x")
        assert gate("v-model")[0] == "pass"
        put("tests/test_a.py", "x = 2\n")
        assert gate()[0] == "warn" and gate("v-model")[0] == "fail" and "code cũ" in gate()[1]
        suite(("test_1", ""), ("test_2", "<skipped/>"))
        assert gate()[0] == "fail" and "UT-002: bị skip" in gate()[1]
        suite(("test_1", ""))
        assert gate()[0] == "warn" and "không có trong báo cáo: UT-002" in gate()[1]
        # fail thật: chặn dù tài liệu ghi OK; đã có BUG → cảnh báo; test ngoài case cũng chặn
        put("test-design/ut.md", spec.format("OK"))
        assert suite(("test_1", "<failure/>"), ("test_2", ""), code=1) == 1 and gate()[0] == "fail"
        assert t.req_result(g, "REQ-001", t.results(root, prof, g)) == "❌ 1/4 (UT-001)"
        put("test-design/ut.md", spec.format("NG (BUG-001)"))
        assert gate()[0] == "warn", gate()
        suite(("test_1", ""), ("test_2", ""), ("test_la", "<error/>"), code=1)
        assert gate()[0] == "fail" and "test_la" in gate()[1]
        assert suite(("test_1", ""), ("test_2", ""), code=3) == 1 and gate()[0] == "fail"
        assert suite() == 2 and gate("v-model")[0] == "fail"  # chạy lại không ra test nào → kết quả cũ hết hiệu lực
        # agent con không ghi được file kết quả
        w = {"agent_type": "sdlc-builder:tester", "tool_name": "Write",
             "tool_input": {"file_path": os.path.join(root, ".sdlc/state/test-runs/default.json"), "content": "{}"}}
        assert decision(run("pre_tool_use.py", w, root)) == "deny"
    finally:
        shutil.rmtree(root)


def test_phase_gaps_all_methodologies():
    """phase_gaps chạy được ở mọi pha của mọi methodology; v-model đòi đúng mức test ghép cặp."""
    import trace_check
    d = os.path.join(c.PLUGIN_ROOT, "methodologies")
    for name in sorted(n[:-5] for n in os.listdir(d) if n.endswith(".yaml")):
        meth = c.methodology(".", {"methodology": name})
        for p in meth["phases"]:
            assert trace_check.phase_gaps(meth, p["id"]) >= {"orphan", "dangling"}, (name, p["id"])
    meth = c.methodology(".", {"methodology": "v-model"})
    assert "no_AT" in trace_check.phase_gaps(meth, "qa-acceptance") and "no_ST" not in trace_check.phase_gaps(meth, "qa-acceptance")
    assert {"no_AT", "no_ST", "no_IT", "no_UT"} <= trace_check.phase_gaps(meth, "implement")


def test_trace_archive():
    """Task dời sang .sdlc/archive/ vẫn nối REQ ↔ TASK ↔ code; state.yaml thắng khi trùng ID; không sinh ID treo / mồ côi giả."""
    import impact
    import trace_check
    root = tempfile.mkdtemp(prefix="sdlc-arch-")

    def put(p, body):
        os.makedirs(os.path.dirname(os.path.join(root, p)), exist_ok=True)
        open(os.path.join(root, p), "w").write(body)

    def task(i, links, f):
        return f"  - id: {i}\n    status: done\n    links: [{links}]\n    files: [{f}]\n"

    try:
        put("docs/srs.md", "### REQ-001: A\n\n### REQ-002: B\n")
        put("docs/dd.md", "### DD-001: X\nREQ-001\n")
        put("test-design/ut.md", "| UT-001 | DD-001 | TASK-001 |\n")
        put(".sdlc/state.yaml", "tasks:\n" + task("TASK-003", "REQ-002", "src/c.py"))
        put(".sdlc/archive/1.0/state.yaml", "tasks:\n" + task("TASK-001", "DD-001", "src/a.py")
            + task("TASK-003", "REQ-001", "src/old.py"))
        put(".sdlc/archive/state-2026-01-01.yaml", "tasks:\n" + task("TASK-002", "REQ-099", "src/b.py"))  # REQ-099 đã bỏ
        g, _, _ = trace_check.build(root)
        assert "REQ-001" in g.closure("TASK-001") and g.up["TASK-003"] == {"REQ-002"}, g.up
        found = {(x["id"], x["gap"]) for x in trace_check.gaps(g)}
        assert not {("REQ-001", "no_task"), ("TASK-001", "dangling"), ("REQ-099", "dangling"), ("TASK-002", "orphan")} & found, found
        assert impact.linked_ids(root, ["src/a.py"]) == ["DD-001", "REQ-001", "TASK-001"]
        assert impact.linked_ids(root, ["src/old.py"]) == []
    finally:
        shutil.rmtree(root)


def test_acceptance_criteria():
    """REQ có 3 tiêu chí, 2 có test → báo đúng tiêu chí thiếu; REQ không có ID con xét như cũ; ID trùng / không tồn tại bị báo."""
    import junit_report
    import subagent_stop
    import trace_check
    root = tempfile.mkdtemp(prefix="sdlc-ac-")

    def put(p, body):
        os.makedirs(os.path.dirname(os.path.join(root, p)), exist_ok=True)
        with open(os.path.join(root, p), "w", encoding="utf-8") as f:
            f.write(body)

    def found():
        return {(x["id"], x["gap"]) for x in trace_check.gaps(trace_check.build(root)[0]) if x["gap"].startswith("ac_") or x["gap"] == "dangling"}

    srs = ("### REQ-001: Đặt\n| ID | Tiêu chí |\n|---|---|\n| REQ-001.1 | KHI a |\n| REQ-001.2 | NẾU b |\n- **REQ-001.10** KHI c\n\n"
           "### REQ-002: Hủy\n| Tiêu chí chấp nhận | Given ... |\n")
    try:
        put("docs/srs.md", srs)
        put("test-design/at.md", "| AT-001 | REQ-001.1 | x |\n| AT-002 | REQ-001.10 | x |\n| AT-003 | REQ-001, REQ-002 | x |\n")
        assert found() == {("REQ-001.2", "ac_no_test")}, found()  # REQ-001.10 ≠ .1; nhắc REQ-001 không tính
        assert "REQ-001.2" not in {x["id"] for x in trace_check.gaps(trace_check.build(root)[0], ["REQ-002"])}
        assert "REQ-001.2" in {x["id"] for x in trace_check.gaps(trace_check.build(root)[0], ["REQ-001"])}
        put("test-design/ut.md", "| UT-001 | REQ-001.2, REQ-002.7 | x |\n| UT-002 | REQ-001.9 | x |\n")
        assert found() == {("REQ-001.9", "dangling")}, found()  # REQ-002 chưa chia tiêu chí → REQ-002.7 không bị báo
        put("docs/srs.md", srs + "\n## x\n### REQ-001: Đặt\n- REQ-001.1: KHI a\n")
        assert ("REQ-001.1", "ac_dup") in found()
        put("docs/srs.md", srs.replace("REQ-001: Đặt", "REQ-001: Đặt [as-is]"))
        os.remove(os.path.join(root, "test-design/ut.md"))
        assert not found(), found()
        for name in ("waterfall", "hybrid", "v-model", "agile"):
            meth = c.methodology(root, {"methodology": name})
            first = meth["phases"][0]["id"]
            assert "ac_no_test" not in trace_check.phase_gaps(meth, first) and "ac_no_test" in trace_check.phase_gaps(meth, "implement"), name
        # heading của tiêu chí không bị coi là định nghĩa REQ trùng; tên hàm test_ut_001_ nối được với UT-001
        assert subagent_stop.DEF_HEADING.findall("#### REQ-001: a\n#### REQ-001.1: b\n") == ["REQ-001", "REQ-001.1"]
        case = lambda n: bool(junit_report.matches("UT-001", "", [{"name": n, "cls": "", "file": "", "status": "pass"}]))  # noqa: E731
        assert case("test_ut_001_book") and case("UT-001 đặt") and not case("test_ut_0012") and not case("layout_001")
    finally:
        shutil.rmtree(root)


DB_DOC = """- Cột chung: created_at, updated_at

## 4. Định nghĩa bảng

### 4.1. bookings (Đặt phòng)

| # | Cột | Tên logic | Kiểu | Độ dài | NULL | Mặc định | PK | FK | Ghi chú |
|---|---|---|---|---|---|---|---|---|---|
| 1 | id | ID | bigint | | NO | | ✓ | | |
| 2 | title | Tiêu đề | varchar | 100 | NO | | | | |
| 3 | room_id | Phòng | bigint | | NO | | | | |
| 4 | note | Ghi chú | varchar(500) | | YES | | | | |
"""
DD_DOC = """## 3. Định nghĩa hạng mục màn hình

### 3.1. SCR-001: Đặt phòng

| No | Tên hạng mục | Tên vật lý | Loại control | I/O | Kiểu dữ liệu | Độ dài / định dạng | Bắt buộc | Giá trị mặc định | Nguồn dữ liệu (hiển thị) | Đích dữ liệu (lưu) | Điều kiện hiển thị / enable | Ghi chú |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | Tiêu đề | bookTitle | text | I | string | tối đa 100 ký tự | ✓ | | | `bookings.title` | | |
| 2 | Phòng | roomId | select | I | string | | ✓ | | `rooms.name` (API-002) | `bookings.room_id` | | |
| 3 | Ghi chú | note | textarea | I | string | 500 | | | | `bookings.note` | | |

## 4. Check spec

| No | Màn hình / API | Hạng mục | Loại kiểm tra | Điều kiện lỗi | Thời điểm | Phía | Thứ tự | Message ID |
|---|---|---|---|---|---|---|---|---|
| 1 | SCR-001 | Tiêu đề | Bắt buộc | Trống | submit | client | 1 | E0001 |
| 2 | SCR-001 | Tiêu đề | Độ dài | > 100 ký tự | submit | client | 2 | E0003 |
| 3 | SCR-001 | Phòng | Bắt buộc | Chưa chọn | submit | client | 1 | E0001 |
"""
SCR_DOC = """# SCR-001: Đặt phòng

## Hạng mục
| # | Tên | Loại | Bắt buộc | Định dạng / độ dài | Giá trị mặc định | Nguồn dữ liệu | Ghi chú |
|---|---|---|---|---|---|---|---|
| 1 | Tiêu đề | Input | ✓ | 1–100 ký tự | | | |
| 2 | Ghi chú | Textarea | | ≤ 500 | | | |

## Sự kiện
| # | Hạng mục | Sự kiện | Xử lý | API | Chuyển tới |
|---|---|---|---|---|---|
| 1 | Lưu | click | | API-001 | |
"""
API_DOC = """| Base URL | /api/v1 |

## 2. Danh sách API

| ID | Method | Path | Mô tả | Quyền | BD / REQ |
|---|---|---|---|---|---|
| API-001 | POST | /bookings | | | |
| API-002 | GET | /bookings/:id | | | |

### API-001: Tạo

**Request**
| Vị trí | Tên | Kiểu | Bắt buộc | Validate | Mô tả |
|---|---|---|---|---|---|
| body | book_title | string | ✓ | max 100 | |
| body | note | string | | ≤ 500 | |
"""


def spec_project(prefix):
    root = tempfile.mkdtemp(prefix=prefix)

    def put(p, body):
        os.makedirs(os.path.dirname(os.path.join(root, p)), exist_ok=True)
        with open(os.path.join(root, p), "w", encoding="utf-8") as f:
            f.write(body)

    put(".sdlc/profile.yaml", "methodology: waterfall\nproject_type: greenfield\npaths:\n  docs: docs\n  source: be\n")
    for n, body in (("db-design", DB_DOC), ("dd-booking", DD_DOC), ("screens/SCR-001-dat-phong", SCR_DOC), ("api-spec", API_DOC)):
        put(f"docs/{n}.md", body)
    return root, put


def test_spec_fields():
    """Một trường ở 5 bảng: khớp → im lặng; đổi độ dài / bắt buộc / kiểu ở một bảng → báo đúng bảng còn lại."""
    import spec_check as s
    root, put = spec_project("sdlc-fields-")
    prof = c.load_project(root)[0]

    def err():
        found, _ = s.fields(root, prof)
        return {(x["item"].split(" ", 1)[1], x["what"], x["b"].split("(")[-1].split(":")[0]) for x in found if x["level"] == "error"}

    try:
        found, n = s.fields(root, prof)
        assert not found and n == 9, (found, n)
        put("docs/db-design.md", DB_DOC.replace("| 100 |", "| 50 |"))  # thu ngắn cột, quên 4 bảng kia
        assert err() == {("Tiêu đề", "độ dài", "docs/db-design.md")}, err()
        assert s.fields_gate(root, prof, "implement")[0] == "warn" and s.fields_gate(root, prof, "release")[0] == "fail"
        put("docs/db-design.md", DB_DOC)
        put("docs/dd-booking.md", DD_DOC.replace("tối đa 100 ký tự", "tối đa 80 ký tự"))
        assert err() == {("Tiêu đề", "độ dài", f"docs/{f}.md") for f in ("dd-booking", "screens/SCR-001-dat-phong", "api-spec")}, err()
        put("docs/dd-booking.md", DD_DOC.replace("| 500 | |", "| 500 | ✓ |"))  # Ghi chú thành bắt buộc
        assert {x[1] for x in err()} == {"bắt buộc"} and len(err()) == 2, err()  # không có check spec cho Ghi chú → chỉ SCR, API
        put("docs/dd-booking.md", DD_DOC.replace("bookings.title", "bookings.subject"))
        assert ("Tiêu đề", "cột DB", "docs/db-design.md") in err()
        put("docs/dd-booking.md", DD_DOC)
        put("docs/api-spec.md", API_DOC.replace("| body | book_title | string", "| body | book_title | integer"))
        assert err() == {("Tiêu đề", "kiểu", "docs/api-spec.md")}, err()
        put("docs/api-spec.md", API_DOC.replace("| body | book_title | string | ✓ | max 100 | |", "| body | book_title | integer | | | [khác: hệ thống cũ] |"))
        assert not err()
        assert [s.maxlen(x) for x in ("1–50 ký tự", "≥ 51 ký tự", "最大20文字", "10,2", "YYYY-MM-DD", "50")] == [50, 50, 20, None, None, 50]
    finally:
        shutil.rmtree(root)


def test_spec_code_and_files():
    """api-spec / db-design ↔ code FastAPI; code đổi không thuộc TASK nào; brief gom đủ REQ + tiêu chí + test."""
    import contextlib
    import io
    import spec_check as s
    import trace_check
    root, put = spec_project("sdlc-code-")
    api = ("from fastapi import FastAPI, APIRouter\napp = FastAPI()\nr = APIRouter()\n@r.post('/bookings')\ndef a(): pass\n"
           "@r.get('/bookings/{bid}')\ndef b(bid): pass\napp.include_router(r, prefix='/api/v1')\n")
    model = ("class Booking(Base):\n    __tablename__ = 'bookings'\n    id = Column(Integer)\n    title = Column(String)\n    room_id = Column(Integer)\n"
             "    note = Column(String)\n    created_at = Column(DateTime)\n")

    def git(*a):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=root, check=True, capture_output=True)

    def diff():
        return {x["item"] for x in s.code(root, c.load_project(root)[0])[0]}

    try:
        put("be/main.py", api), put("be/models.py", model)
        assert not diff() and s.code_gate(root, c.load_project(root)[0])[0] == "pass", diff()
        put("be/main.py", api.replace("@r.post('/bookings')", "@r.put('/bookings')") + "@app.get('/bookings/export')\ndef e(): pass\n")
        assert diff() == {"POST /bookings", "GET /bookings/export"}, diff()  # sai method; /export không được coi là /{id}
        put("be/main.py", api.replace("@r.get('/bookings/{bid}')", "@r.get('/rooms/{bid}')"))
        assert diff() == {"GET /bookings/:id", "GET /api/v1/rooms/{bid}"}, diff()
        put("be/main.py", api)
        put("be/models.py", model.replace("room_id", "place_id"))
        assert diff() == {"bookings.room_id", "bookings.place_id"}, diff()
        put("be/models.py", model + "class X(Base):\n    __tablename__ = 'logs'\n    id = Column(Integer)\n")
        assert diff() == {"logs"}
        # file ngoài TASK, TASK không ghi files
        put("docs/srs.md", "### REQ-001: Đặt\n- REQ-001.1 KHI đặt\n- REQ-001.2 NẾU trùng\n")
        put("docs/dd.md", "### DD-001: Đặt\nREQ-001\n")
        put("test-design/ut.md", "| UT-001 | REQ-001.1 | x |\n")
        put(".sdlc/state.yaml", "tasks:\n  - {id: TASK-001, status: done, links: [DD-001], files: [be/main.py]}\n"
            "  - {id: TASK-002, status: done, links: [DD-001], files: []}\n")
        git("init", "-q", "-b", "main"), git("add", "-A"), git("commit", "-qm", "x")
        res = lambda *a: s.files(root, *c.load_project(root), *a)  # noqa: E731
        assert res()[1:] == (["be/models.py"], ["TASK-002"]), res()  # main, chưa có tag, greenfield → từ đầu
        git("tag", "v1")
        assert res()[1] == []
        git("switch", "-qc", "feat/x")
        put("be/new.py", "x = 1\n"), put("be/test_new.py", "x = 1\n"), put("be/main.py", api + "\n")
        assert res()[1] == ["be/new.py"], res()
        assert s.files_gate(root, *c.load_project(root))[0] == "warn"
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            assert trace_check.main(["brief", "TASK-001", "--root", root]) == 0
        assert "KHI đặt" in out.getvalue() and "REQ-001.1: UT-001" in out.getvalue() and "REQ-001.2: CHƯA CÓ" in out.getvalue(), out.getvalue()
    finally:
        shutil.rmtree(root)


def test_rules():
    """Regex của pack plugin bắt đúng mẫu sai, bỏ mẫu đúng; pack dự án (+), sdlc-allow, monorepo @thư mục."""
    import pack
    import rules
    samples = {  # pack → [(file, nội dung, rule phải bắt | None)]
        "django": [("app/settings.py", "DEBUG = True\n", "DJ-DEBUG"), ("app/settings.py", "DEBUG = env('D')\n", None),
                   ("app/settings.py", "ALLOWED_HOSTS = ['*']\n", "DJ-HOSTS"),
                   ("app/v.py", "cursor.execute(f\"select {x}\")\n", "DJ-RAW-SQL"),
                   ("app/v.py", "cursor.execute(\"select %s\", [x])\n", None),
                   ("app/v.py", "@csrf_exempt  # sdlc-allow: DJ-CSRF webhook ký HMAC\ndef f(): pass\n", None)],
        "fastapi": [("a.py", "db.execute(text(f\"select {x}\"))\n", "FA-SQL-TEXT"),
                    ("a.py", "app.add_middleware(CORSMiddleware, allow_origins=[\"*\"],\n    allow_credentials=True)\n", "FA-CORS")],
        "odoo": [("m.py", "recs = self.sudo().search([])\n", "OD-SUDO"),
                 ("m.py", "# sdlc-allow: OD-SUDO cron hệ thống\nrecs = self.sudo().search([])\n", None),
                 ("m.py", "self.env.cr.execute(\"select * from t where id = %s\" % rid)\n", "OD-SQL"),
                 ("m.py", "self.env.cr.execute(\"select * from t where id = %s\", (rid,))\n", None),
                 ("v.xml", "<field name=\"x\" position=\"replace\"/>\n", "OD-XPATH-REPLACE"),
                 ("m.py", "@api.multi\ndef f(self): pass\n", "OD-API-MULTI")],
        "spring-boot": [("A.java", "em.createQuery(\"select u from U u where u.n = '\" + n)\n", "SB-SQL-CONCAT"),
                        ("A.java", "@Transactional\n@Override\nprivate void save() {}\n", "SB-TX-PRIVATE"),
                        ("A.java", "@Transactional\npublic void save() {}\n", None),
                        ("A.java", "@OneToMany(fetch = FetchType.EAGER)\n", "SB-EAGER"),
                        ("A.java", "try { x(); } catch (Exception e) { }\n", "SB-CATCH-EMPTY"),
                        ("A.java", "@Data\n@Entity\npublic class U {}\n", "SB-DATA-ENTITY"),
                        ("A.java", "@Data\npublic class Dto {}\n", None)],
        "maf": [("a.py", "client.function_invocation_configuration[\"disable_approval_response_binding\"] = True\n", "MAF-APPROVAL-BINDING"),
                ("a.py", "cfg = {'disable_approval_response_binding': False}\n", None),
                ("a.py", "rules=[SkillsProvider.all_tools_auto_approval_rule]\n", "MAF-AUTO-ALL"),
                ("a.py", "rules=[SkillsProvider.read_only_tools_auto_approval_rule]\n", None),
                ("a.py", "SkillsProvider(p, disable_run_skill_script_approval=True)\n", "MAF-SKILL-SCRIPT"),
                ("a.py", "configure_otel_providers(enable_sensitive_data=True)\n", "MAF-SENSITIVE"),
                ("a.py", "enable_sensitive_telemetry()\n", "MAF-SENSITIVE"),
                ("a.py", "enable_sensitive_data=False\n", None),
                ("a.py", "cfg = {\"include_detailed_errors\": True}\n", "MAF-DETAILED-ERR")],
        "vue3-ts": [("src/env.ts", "const t = import.meta.env.VITE_API_TOKEN\n", "VUE-SECRET"),
                    ("src/env.ts", "const u = import.meta.env.VITE_API_URL\n", None)],
    }
    root = tempfile.mkdtemp(prefix="sdlc-rules-")
    try:
        for name, cases in samples.items():
            _, regex = rules.parse_section(pack.resolve(name, root)["sections"]["Rule tĩnh"])
            assert not [r for r in regex if "error" in r], (name, regex)
            for f, body, want in cases:
                os.makedirs(os.path.join(root, os.path.dirname(f) or "."), exist_ok=True)
                open(os.path.join(root, f), "w").write(body)
                got = {h["rule"] for h in rules.run_regex(root, [f], regex)}
                assert (got == {want}) if want else not got, (name, f, body, got)
        # pack dự án nối rule (+); monorepo: pack chỉ áp cho thư mục của nó
        os.makedirs(os.path.join(root, ".sdlc/packs"))
        open(os.path.join(root, ".sdlc/packs/python.md"), "w").write(
            "# python\nextends: plugin:python\n\n## Rule tĩnh\n\n| ID | File | Regex | Mức | Thông báo |\n|---|---|---|---|---|\n"
            "| PRJ-PRINT | *.py | `print\\(` | major | dùng logger |\n| PRJ-TODO | *.py | `TODO` | minor | còn TODO |\n")
        open(os.path.join(root, ".sdlc/profile.yaml"), "w").write("stack:\n  packs: [python@svc]\n")
        os.makedirs(os.path.join(root, "svc"))
        open(os.path.join(root, "svc/a.py"), "w").write("# TODO\nprint(1)\nprint(2)  # sdlc-allow: PRJ-PRINT cli\n")
        open(os.path.join(root, "b.py"), "w").write("print(1)\n")  # ngoài svc/ → không áp
        r = rules.check(root, ["svc/a.py", "b.py"])
        assert [(h["rule"], h["file"], h["line"]) for h in r["hits"]] == [("PRJ-PRINT", "svc/a.py", 2), ("PRJ-TODO", "svc/a.py", 1)] \
            or sorted((h["rule"], h["line"]) for h in r["hits"]) == [("PRJ-PRINT", 2), ("PRJ-TODO", 1)], r["hits"]
        assert not r["ok"]  # major chặn; minor không
        open(os.path.join(root, "svc/a.py"), "w").write("# TODO\n")
        assert rules.check(root, ["svc/a.py"])["ok"]
    finally:
        shutil.rmtree(root)


def test_task_evidence_formal_drift_decisions():
    import decision
    import formal_sync
    import gate_check
    root = tempfile.mkdtemp(prefix="sdlc-w1-")
    try:
        files = {
            ".sdlc/profile.yaml": "methodology: waterfall\nproject_type: feature\npaths:\n  docs: docs\n  test_design: test-design\n",
            ".sdlc/state.yaml": ("current_phase: implement\ntasks:\n"
                                 "  - id: TASK-001\n    type: bugfix\n    status: done\n    links: [DD-001]\n"
                                 "    files: [src/booking.py, tests/test_booking.py]\n    proof: {repro: tests/test_booking.py::test_double, before: pass}\n"
                                 "  - id: TASK-002\n    type: perf\n    status: done\n    links: [DD-002]\n"
                                 "    proof: {baseline: 500, after: 280, target: 300, runs: 3, direction: lower}\n"
                                 "  - id: TASK-003\n    status: done\n"),  # task cũ không có type → không kiểm
            "docs/03-detail-design/booking.md": "# DD\n### DD-001: Duyệt\n",
            "docs/03-detail-design/report.md": "# DD\n### DD-002: Báo cáo\n",
            "docs/03-detail-design/models/booking.tla": "---- MODULE booking ----\n====\n",
            "src/booking.py": "def approve(): pass\n", "tests/test_booking.py": "def test_double(): pass\n",
        }
        for p, body in files.items():
            os.makedirs(os.path.join(root, os.path.dirname(p)), exist_ok=True)
            open(os.path.join(root, p), "w").write(body)
        # bằng chứng theo loại
        t = gate_check.task_problems
        assert set(t({"type": "bugfix", "proof": {"repro": "x", "before": "pass"}})) >= {"root_cause", "after ≠ pass"}
        assert any("before" in x for x in t({"type": "bugfix", "proof": {"repro": "x", "before": "pass"}}))
        assert t({"type": "bugfix", "proof": {"repro": "x", "before": "fail", "after": "pass", "root_cause": "a.py:3"}}) == []
        assert t({"type": "perf", "proof": {"baseline": 500, "after": 280, "target": 300, "runs": 3}}) == []
        assert any("target" in x for x in t({"type": "perf", "proof": {"baseline": 500, "after": 320, "target": 300, "runs": 3}}))
        hi = t({"type": "perf", "proof": {"baseline": 50, "after": 80, "target": 100, "runs": 5, "direction": "higher"}})
        assert len(hi) == 1 and "target" in hi[0], hi  # higher: tốt hơn baseline nhưng chưa đạt 100
        assert any("số" in x for x in t({"type": "perf", "proof": {"baseline": "nhanh"}}))
        assert t({"type": "feature", "proof": {"check": "pytest -k login", "result": "pass"}}) == []
        # ghi phạm vi mô hình: chỉ file code (không test), qua DD-001 → models/booking.tla
        assert formal_sync.record_task(root, "TASK-001") == ["docs/03-detail-design/models/booking.tla"]
        rec = json.load(open(os.path.join(root, ".sdlc/formal/booking.json")))
        assert rec["covers"] == ["src/booking.py"], rec
        assert formal_sync.record_task(root, "TASK-002") == []  # DD-002 không có mô hình
        assert formal_sync.drift(root) == []
        open(os.path.join(root, "src/booking.py"), "w").write("def approve(): return 1\n")
        d = formal_sync.drift(root)
        assert d and d[0]["files"] == ["src/booking.py"] and not d[0]["model_changed"], d
        rows = {x["check"]: x for x in gate_check.gate(root, "implement")["rows"]}
        assert rows["formal-drift"]["status"] == "warn" and rows["task-evidence"]["status"] == "fail", rows
        assert "TASK-001" in rows["task-evidence"]["detail"] and "TASK-002" not in rows["task-evidence"]["detail"]
        assert "TASK-003" not in rows["task-evidence"]["detail"]
        rel = {x["check"]: x for x in gate_check.gate(root, "release")["rows"]}
        assert rel["formal-drift"]["status"] == "fail", rel
        open(os.path.join(root, "src/booking.py"), "w").write("def approve(): pass\n")  # hoàn tác → hết lệch
        assert formal_sync.drift(root) == []
        open(os.path.join(root, "docs/03-detail-design/models/booking.tla"), "a").write("\\* đổi\n")
        assert formal_sync.drift(root)[0]["model_changed"]
        assert formal_sync.main(["confirm", "docs/03-detail-design/models/booking.tla", "--root", root]) == 0
        assert formal_sync.drift(root) == []
        # nhật ký quyết định: tab / xuống dòng trong giá trị không làm vỡ dòng
        decision.add(root, "implement", "chạy TASK-002 trước", "TASK-001\tbị chặn\nbởi BUG", "BUG-001")
        decision.add(root, "design-model-sync", "confirm booking", "chỉ đổi log")
        r = decision.rows(root)
        assert len(r) == 2 and r[0]["reason"] == "TASK-001 bị chặn bởi BUG" and r[1]["phase"] == "design-model-sync", r
    finally:
        shutil.rmtree(root)


def test_impact_engines():
    """tree-sitter lọc comment / chuỗi; SCIP: tham chiếu đúng symbol, index cũ hơn file → mọi định nghĩa coi là đổi."""
    import impact
    root = tempfile.mkdtemp(prefix="sdlc-eng-")
    try:
        files = {
            ".sdlc/profile.yaml": "paths:\n  source: .\n",
            "src/pricing.py": "def total(xs):\n    return sum(xs)\n\n\ndef discount(x):\n    return x\n",
            "src/cart.py": "from pricing import total\n\n\ndef checkout(xs):\n    return total(xs)\n",
            "src/order.py": "import pricing\n\n# discount() is applied upstream\n",
            "src/Cart.vue": "<script setup>\nimport { discount } from './pricing'\n</script>\n",  # ngoài index SCIP
        }
        for p, body in files.items():
            os.makedirs(os.path.join(root, os.path.dirname(p)), exist_ok=True)
            open(os.path.join(root, p), "w").write(body)
        for cmd in (["init", "-q"], ["add", "."], ["-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "x"]):
            subprocess.run(["git", *cmd], cwd=root, check=True)
        open(os.path.join(root, "src/pricing.py"), "w").write(files["src/pricing.py"].replace("return x\n", "return x * 2\n"))
        rep = impact.analyze(root, impact.changed_lines(root, "HEAD"))
        assert rep["engine"]["src/pricing.py"].startswith("grep")
        if impact.ts_parser(".py"):  # comment không phải nơi dùng discount
            assert rep["callers"]["src/order.py"] == ["pricing"], rep["callers"]
        else:
            assert "discount" in rep["callers"]["src/order.py"], rep["callers"]

        def v(n):
            out = b""
            while True:
                out += bytes([(n & 0x7F) | (0x80 if n > 0x7F else 0)])
                n >>= 7
                if not n:
                    return out

        def fld(f, x):
            return v(f << 3) + v(x) if isinstance(x, int) else v(f << 3 | 2) + v(len(x)) + x

        def occ(line, sym, role=0):  # discount: range kiểu mới (field 8, như scip-go)
            rng = fld(8, fld(1, line) + fld(2, 4)) if "discount" in sym else fld(1, v(line) + v(4) + v(9))
            return rng + fld(2, (sym if sym.startswith("local ") else "scip-python python fx 0 " + sym).encode()) + (fld(3, role) if role else b"")

        docs = {"src/pricing.py": [occ(0, "`src.pricing`/total().", 1), occ(0, "`src.pricing`/total().(xs)", 1),
                                   occ(4, "`src.pricing`/discount().", 1), occ(5, "local 0", 1)],
                "src/cart.py": [occ(0, "`src.pricing`/total()."), occ(4, "`src.pricing`/total().")],
                "src/order.py": [occ(0, "`src.pricing`/__init__:")]}
        idx = os.path.join(root, ".sdlc/index/index.scip")
        os.makedirs(os.path.dirname(idx))
        open(idx, "wb").write(b"".join(fld(2, fld(1, d.encode()) + b"".join(fld(2, o) for o in oc)) for d, oc in docs.items()))
        assert impact.read_scip(idx)["src/pricing.py"][2] == (5, 1, "scip-python python fx 0 `src.pricing`/discount().")
        rep = impact.analyze(root, impact.changed_lines(root, "HEAD"))
        assert rep["engine"] == {"src/pricing.py": "scip"}, rep["engine"]
        assert rep["symbols"]["src/pricing.py"] == ["discount"], rep["symbols"]
        assert rep["callers"] == {"src/Cart.vue": ["discount"]}, rep["callers"]  # .py trong index: không ai gọi; .vue qua grep
        os.utime(idx, (0, 0))  # index cũ hơn file → dòng có thể lệch → mọi định nghĩa
        rep = impact.analyze(root, impact.changed_lines(root, "HEAD"))
        assert rep["callers"] == {"src/cart.py": ["total"], "src/Cart.vue": ["discount"]}, rep["callers"]
        assert [impact.scip_name(x) for x in ("scip-python python a 0 `src.pricing`/__init__:", "scip-typescript npm a 1 src/`pricing.ts`/",
                                              "scip-go gomod a b `example.com/shop/pricing`/", "scip-java maven a b 1 com/x/Foo#bar().")] == \
            ["pricing", "pricing", "pricing", "bar"]
    finally:
        shutil.rmtree(root)


def test_impact_and_repro():
    import impact
    import repro
    root = tempfile.mkdtemp(prefix="sdlc-w2-")
    try:
        files = {
            ".sdlc/profile.yaml": "paths:\n  source: .\nstack:\n  commands:\n    test_changed: \"python3 -m pytest {test_files}\"\n",
            ".sdlc/state.yaml": "tasks:\n  - id: TASK-001\n    links: [DD-001]\n    files: [src/pricing.py]\n",
            "docs/dd.md": "### DD-001: Giá\nREQ-001\n",
            "src/pricing.py": "def total(xs):\n    return sum(xs)\n\n\ndef tax(x):\n    return x * 0.1\n",
            "src/cart.py": "from pricing import total\n\n\ndef checkout(xs):\n    return total(xs)\n",
            "src/report.py": "def total_label():\n    return 'total'\n",  # nhắc 'total' nhưng không import pricing
            "src/order.py": "import pricing\n\n\ndef bill(xs):\n    return pricing.tax(1)\n",
            "tests/test_cart.py": "from cart import checkout\n",
        }
        for p, body in files.items():
            os.makedirs(os.path.join(root, os.path.dirname(p)), exist_ok=True)
            open(os.path.join(root, p), "w").write(body)
        for cmd in (["init", "-q"], ["add", "."], ["-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "x"]):
            subprocess.run(["git", *cmd], cwd=root, check=True)
        open(os.path.join(root, "src/pricing.py"), "w").write(files["src/pricing.py"].replace("sum(xs)", "sum(xs) + 0"))
        rep = impact.analyze(root, impact.changed_lines(root, "HEAD"))
        if shutil.which("ctags"):
            assert rep["symbols"]["src/pricing.py"] == ["pricing", "total"], rep["symbols"]  # tax không đổi
        assert "src/report.py" not in rep["callers"], rep["callers"]  # không import pricing → không phải nơi gọi
        assert {"src/cart.py", "src/order.py"} <= set(rep["affected"]), rep["affected"]
        assert rep["tests"] == ["tests/test_cart.py"], rep["tests"]
        assert rep["untested"] == ["src/order.py", "src/pricing.py"], rep["untested"]
        assert rep["ids"] == ["DD-001", "REQ-001", "TASK-001"], rep["ids"]
        assert impact.run_tests(root, rep)["cmd"] == "python3 -m pytest tests/test_cart.py"

        # repro: critical tái hiện được / major không tái hiện / thiếu repro / n/a / khối R ghi file rồi xoá
        open(os.path.join(root, "review.md"), "w").write(
            "| # | Mức độ | Vị trí | Vấn đề | Repro | Trạng thái |\n|---|---|---|---|---|---|\n"
            "| 1 | critical | src/pricing.py:2 | sai | `python3 -c \"import sys; sys.exit(1)\"` | open |\n"
            "| 2 | major | src/cart.py:5 | ? | `true` | open |\n"
            "| 3 | major | x | thiếu |  | open |\n"
            "| 4 | major | docs/dd.md | truy vết | n/a: tài liệu | open |\n"
            "| 5 | critical | src/pricing.py | grep | `echo a \\| grep -q b` | open |\n"
            "| 6 | major | src/pricing.py | R | R1: python3 r1_check.py | open |\n"
            "| 7 | minor | x | y |  | open |\n\n"
            "## Repro\n\n#### R1 `r1_check.py`\n\n```python\nraise SystemExit(3)\n```\n")
        res = {r["no"]: r["status"] for r in repro.check(root, *repro.load(root, "review.md"))}
        assert res == {"1": "reproduced", "2": "not-reproduced", "3": "missing", "4": "n/a", "5": "reproduced",
                       "6": "reproduced"}, res
        assert not os.path.exists(os.path.join(root, "r1_check.py"))  # file repro đã xoá
        assert {r["no"]: r["status"] for r in repro.check(root, *repro.load(root, "review.md"), "pass")}["2"] == "fixed"
        # mặc định chỉ liệt kê; chạy cần đúng mã; báo cáo đổi → mã cũ hết hiệu lực
        code, items = repro.plan(*repro.load(root, "review.md"))
        assert [i["no"] for i in items] == ["1", "2", "5", "6"]
        open(os.path.join(root, "side.md"), "w").write(
            "| # | Mức độ | Vị trí | Repro |\n|---|---|---|---|\n| 1 | major | x | `touch ran` |\n")
        ran, side = os.path.join(root, "ran"), ["side.md", "--root", root]
        assert run_main(repro.main, side) == 3 and run_main(repro.main, side + ["--run", "sai"]) == 2
        assert run_main(repro.main, side + ["--run"]) == 3 and not os.path.exists(ran)
        assert run_main(repro.main, side + ["--run", repro.plan(*repro.load(root, "side.md"))[0]]) == 1 and os.path.exists(ran)
        assert run_main(repro.main, ["review.md", "--root", root, "--run", code]) == 1
        text = open(os.path.join(root, "review.md")).read()
        open(os.path.join(root, "review.md"), "w").write(text.replace("SystemExit(3)", "SystemExit(4)"))  # chỉ đổi khối R
        assert run_main(repro.main, ["review.md", "--root", root, "--run", code]) == 2
        bad = ({"repro": "R1: true", "no": "1", "severity": "major", "where": ""}, {"R1": ("../ngoai.py", "x")})
        assert repro.run(root, *bad, "fail", 5)[0] == "error" and not os.path.exists(os.path.join(root, "../ngoai.py"))
        # hook: --run → hỏi, hiện lệnh và nội dung khối R; không đọc được / nối lệnh → chặn; liệt kê → cho qua
        sh = lambda cmd: run("pre_tool_use.py", {"tool_name": "Bash", "cwd": root, "tool_input": {"command": cmd}}, root)  # noqa: E731
        out = sh(f"python3 x/repro.py review.md --run {code}")
        why = out["hookSpecificOutput"]["permissionDecisionReason"]
        assert decision(out) == "ask" and "echo a | grep -q b" in why and "SystemExit(4)" in why, out
        assert sh("python3 x/repro.py review.md --json") is None
        for cmd in ("python3 x/repro.py khong-co.md --run a", "python3 x/repro.py review.md --run a && true",
                    "python3 x/repro.py $F --run a"):
            assert decision(sh(cmd)) == "deny", cmd
    finally:
        shutil.rmtree(root, ignore_errors=True)


def run_main(fn, argv):
    import contextlib
    import io
    with contextlib.redirect_stdout(io.StringIO()):
        return fn(argv)


def test_tla_check():
    """Runner giả (không cần Java / TLC): statechart ghi report.md theo cfg; tlc in kết quả theo tên invariant."""
    import tla_check as tc
    cfg = "\\* luật\nCONSTANTS Users = {u1, u2}\nINIT Init NEXT Next\nINVARIANTS NoDoubleBooking\n  TypeOK\n"
    assert tc.cfg_invariants(cfg) == ["NoDoubleBooking", "TypeOK"]
    assert tc.cfg_only(cfg, "TypeOK") == "CONSTANTS Users = {u1, u2} INIT Init NEXT Next INVARIANT TypeOK\n"
    root = tempfile.mkdtemp(prefix="sdlc-tla-")
    try:
        models = os.path.join(root, "docs/03-detail-design/models")
        os.makedirs(models)
        for n, body in (("booking.tla", "---- MODULE booking ----\n===="), ("booking.cfg", cfg),
                        ("booking.reach.cfg", "INIT Init NEXT Next\nINVARIANT Reach_Approved Reach_Cancelled\n")):
            open(os.path.join(models, n), "w").write(body)
        fake = os.path.join(root, "statechart")
        open(fake, "w").write(
            "#!/bin/sh\n# statechart giả: $1 spec, $3 cfg, $5 out\nmkdir -p \"$5\"\n"
            "case \"$3\" in *reach.cfg) printf '# booking\\n\\n## Reach_Approved breaks\\n\\n## Rules that hold\\n"
            "Reach_Cancelled\\n' > \"$5/report.md\";;\n"
            "*) printf '# booking\\n\\n## NoDoubleBooking breaks\\n1. A dat\\n2. B dat\\n\\n## Rules that hold\\nTypeOK\\n'"
            " > \"$5/report.md\"; echo 'stateDiagram-v2' > \"$5/chart.mmd\";;\nesac\nexit 1\n")
        os.chmod(fake, 0o755)
        os.makedirs(os.path.join(root, ".sdlc"))
        open(os.path.join(root, ".sdlc/config.yaml"), "w").write(
            f"formal:\n  tla:\n    runner: statechart\n    statechart: {fake}\n")
        assert tc.main([models, "--root", root]) == 1
        r = json.load(open(os.path.join(models, "booking.result.json")))
        assert r["runner"] == "statechart" and r["broken"] == ["NoDoubleBooking"] and r["holds"] == ["TypeOK"], r
        assert r["unreachable"] == ["Reach_Cancelled"] and not r["ok"] and len(r["sha256"]) == 64, r
        assert os.path.isfile(os.path.join(models, "booking.chart.mmd"))
        # runner tlc: `tlc` giả trong PATH — invariant tên No* / Reach_* bị vi phạm
        bin_dir = os.path.join(root, "bin")
        os.makedirs(bin_dir)
        open(os.path.join(bin_dir, "tlc"), "w").write(
            "#!/bin/sh\ncfg=\"$2\"\ninv=$(sed 's/.*INVARIANT //' \"$cfg\")\n"
            "case \"$inv\" in No*|Reach_*) echo \"Error: Invariant $inv is violated.\"; echo 'State 1: x = 1';"
            " echo '2 states generated'; exit 12;;\n*) echo 'Model checking completed. No error has been found.';;\nesac\n")
        os.chmod(os.path.join(bin_dir, "tlc"), 0o755)
        open(os.path.join(root, ".sdlc/config.yaml"), "w").write("formal:\n  tla:\n    runner: tlc\n")
        old_path = os.environ["PATH"]
        os.environ["PATH"] = bin_dir + os.pathsep + old_path
        try:
            assert tc.main([os.path.join(models, "booking.tla"), "--root", root]) == 1
        finally:
            os.environ["PATH"] = old_path
        r = json.load(open(os.path.join(models, "booking.result.json")))
        assert r["runner"] == "tlc" and r["broken"] == ["NoDoubleBooking"] and r["unreachable"] == [], r
        rep = open(os.path.join(models, "booking.report.md")).read()
        assert "## NoDoubleBooking breaks" in rep and "State 1: x = 1" in rep, rep
        # thiếu runner → exit 2
        open(os.path.join(root, ".sdlc/config.yaml"), "w").write(
            "formal:\n  tla:\n    runner: statechart\n    statechart: /khong/co\n")
        assert tc.main([models, "--root", root]) == 2
    finally:
        shutil.rmtree(root)


def test_config_guards():
    root = project()
    cfg = os.path.join(root, ".sdlc/config.yaml")
    pre = lambda inp: run("pre_tool_use.py", inp, root)  # noqa: E731
    stop = lambda name, aid: run("subagent_stop.py", {"agent_type": f"sdlc-builder:{name}", "agent_id": aid}, root)  # noqa: E731
    agent = lambda name, **kw: {"tool_name": "Agent", "tool_input": {"subagent_type": f"sdlc-builder:{name}",  # noqa: E731
                                                                      "prompt": "p", **kw}}
    model = lambda out: (out or {}).get("hookSpecificOutput", {}).get("updatedInput", {}).get("model", "-")  # noqa: E731
    try:
        open(cfg, "a").write("orchestration:\n  max_agents: 2\n  models:\n    designer: opus\n    tester: inherit\n"
                             "advisor:\n  model: fable\n  max_consults_per_task: 1\n"
                             "review:\n  adversarial:\n    enabled: true\n    models: [haiku]\n")
        # model theo config, ghi đè model command truyền; inherit → bỏ tham số model
        assert model(pre(agent("designer", model="sonnet"))) == "opus"
        out = pre(agent("tester", model="sonnet"))
        assert decision(out) == "allow" and "model" not in out["hookSpecificOutput"]["updatedInput"]
        stop("designer", "d"), stop("tester", "t")
        assert pre(agent("reviewer", model="haiku")) is None  # adversarial: giữ model trong danh sách
        stop("reviewer", "r")
        # breezing tắt → 1 implementer; max_agents = 2
        open(os.path.join(root, ".sdlc/history.log"), "a").write("t | a | gate_override | design-detail | x\nt | a | skip | qa-unit | x\n")
        assert pre(agent("implementer")) is None
        assert decision(pre(agent("implementer"))) == "deny"
        assert pre(agent("reviewer")) is None
        assert decision(pre(agent("tester"))) == "deny"  # đã đủ 2
        stop("implementer", "i1")
        assert pre(agent("implementer")) is None  # slot đã trả
        stop("implementer", "i2"), stop("reviewer", "r2")
        # advisor: model + giới hạn số lần hỏi theo TASK
        assert model(pre(agent("advisor", prompt="TASK-007 kẹt"))) == "fable"
        stop("advisor", "a1")
        assert decision(pre(agent("advisor", prompt="TASK-007 lại kẹt"))) == "deny"
        assert model(pre(agent("advisor", prompt="TASK-008"))) == "fable"
        stop("advisor", "a2")
        # git commit
        bash = lambda cmd, **kw: pre({"tool_name": "Bash", "tool_input": {"command": cmd}, **kw})  # noqa: E731
        assert decision(bash("git commit -m 'sửa lỗi'")) == "deny"  # sai conventional
        assert decision(bash('git commit -m "fix(api): lỗi"')) == "ask"  # auto_commit mặc định false
        assert decision(bash('git commit -m "fix: x"', agent_type="sdlc-builder:implementer")) == "deny"
        # git.branch_pattern {owner}/{type}/{name}: owner = AA (git user.email)
        g = lambda *a: subprocess.run(["git", *a], cwd=root, capture_output=True, check=True)  # noqa: E731
        g("init", "-q", "-b", "master"), g("config", "user.email", "aa@x"), g("config", "user.name", "A")
        assert decision(bash('git commit -m "chore: init"')) == "ask"  # chưa có commit → bỏ qua kiểm nhánh
        g("commit", "-q", "--allow-empty", "-m", "init")
        out = bash('git commit -m "feat: a"')
        assert decision(out) == "deny" and "aa/feat/TASK-001-login" in out["hookSpecificOutput"]["permissionDecisionReason"]
        assert decision(bash("git switch -c tuan/feat/x")) == "deny"
        assert decision(bash("git checkout -b AA/feature/x")) == "deny"  # type không có trong branch_types
        assert bash("git switch -c aa/fixbug/TASK-002-null") is None
        assert bash("git branch -d old") is None and bash("git branch --show-current") is None
        g("switch", "-q", "-c", "aa/feat/TASK-001-login")
        assert decision(bash('git commit -m "feat: a"')) == "ask"
        # lệnh khó hoàn tác
        assert decision(bash("rm -rf build")) == "ask"
        assert bash("rm a.txt") is None and bash("git status") is None
        # implementer sửa quá safety.max_files_per_task
        txt = open(cfg).read().replace("safety:\n", "safety:\n  max_files_per_task: 2\n")
        open(cfg, "w").write(txt)
        edit = lambda f: pre({"tool_name": "Write", "agent_type": "sdlc-builder:implementer", "agent_id": "m1",  # noqa: E731
                              "tool_input": {"file_path": os.path.join(root, f)}})
        assert edit("a.py") is None and edit("b.py") is None and edit("a.py") is None
        assert decision(edit("c.py")) == "deny"
        stop("implementer", "m1")
        assert edit("c.py") is None  # agent mới (cùng id giả lập) bắt đầu lại từ 0
        # tắt từng hook
        open(cfg, "a").write("hooks:\n  agent_guard: false\n  git_guard: false\n")
        assert pre(agent("designer", model="sonnet")) is None
        assert decision(bash("git commit -m 'x'")) is None
        # config của agent được chèn vào context
        ctx = run("context.py", {"agent_type": "sdlc-builder:qa-engineer"}, root, "subagent")
        assert "test.techniques=" in ctx["hookSpecificOutput"]["additionalContext"]
    finally:
        shutil.rmtree(root)


# Khóa config chưa có script đọc — được phép, nhưng phải khai rõ ở đây (khóa mới không ai đọc → test fail).
CONFIG_FLOW = {  # điều kiện / số lượt trong flows/*.yaml — tất định khi có engine chạy flow
    "git.commit_on_review_pass", "review.max_rounds", "implement.review_each_task", "breezing.max_retakes"}
CONFIG_PROMPT = {  # chỉ command đọc (không cưỡng chế được bằng hook)
    "version": "phiên bản định dạng file",
    "review.mode": "review: 1 reviewer hay song song theo góc nhìn",
    "office.template_dir": "export chọn template theo loại tài liệu",
    "monitor.state_drift.wip_threshold": "báo cáo của status", "monitor.state_drift.stale_hours": "status",
    "monitor.phase_stale_days": "status", "monitor.bug_stale_days": "status", "monitor.docs_drift": "status"}


def test_config_keys_have_reader():
    import glob
    cfg = c.load_yaml(os.path.join(PLUGIN, "skills", "init", "config.template.yaml"))

    def leaves(d, pre=""):
        for k, v in d.items():
            yield from leaves(v, pre + k + ".") if isinstance(v, dict) and v else [pre + k]

    src = "".join(open(p, encoding="utf-8").read() for p in glob.glob(os.path.join(HERE, "*.py"))
                  if not os.path.basename(p).startswith("test_"))
    flows = "".join(open(p, encoding="utf-8").read() for p in glob.glob(os.path.join(PLUGIN, "flows", "*.yaml")))
    missing = []
    for k in leaves(cfg):
        if k.startswith("hooks."):
            ok = f'"{k[6:]}"' in src
        elif k.startswith("orchestration.models."):
            ok = k.split(".")[-1] in c.AGENTS
        else:
            ok = f'"{k}"' in src or f"'{k}'" in src or k in CONFIG_PROMPT or (k in CONFIG_FLOW and f"config.{k}" in flows)
        if not ok:
            missing.append(k)
    assert not missing, f"khóa config không ai đọc: {missing}"
    assert set(c.AGENTS) - {"advisor"} <= {k.split(".")[-1] for k in leaves(cfg) if k.startswith("orchestration.models.")}


def test_security_scan():
    import security_scan as s
    # target: chỉ localhost / allow_hosts; các mẹo giả localhost đều bị chặn
    ok = lambda u, a=(): s.target_error(u, a) is None  # noqa: E731
    assert ok("http://localhost:3000/a?q=1") and ok("https://127.0.0.1") and ok("http://[::1]:80/")
    assert ok("https://uat.example.com/x", ["uat.example.com"])
    for u in ("https://example.com", "http://localhost@evil.com", "http://evil.com\\@localhost", "http://localhost.evil.com",
              "http://localhost\nhttp://evil.com", "file:///etc/passwd", "http://uat.example.com.evil.com",
              "localhost:3000", "http://["):
        assert not ok(u, ["uat.example.com"]), u
    # mức độ
    assert [s.severity("deps", *x) for x in (("CVE-1", "9.8", ""), ("CVE-1", "7", ""), ("CVE-1", "5", ""),
                                             ("PYSEC-1", None, "warning"), ("MAL-2024-1", None, ""))] \
        == ["critical", "major", "minor", "major", "critical"]
    assert s.severity("sast", "r", None, "error") == "major" and s.severity("sast", "r", None, "warning") == "minor"
    root = project()
    real_run = s.run
    try:
        # SARIF: đường dẫn tuyệt đối → tương đối, bản vá, trùng và suppression bị loại
        res = lambda **kw: {"ruleId": "CVE-1", "message": {"text": "Package 'dj@1' is vulnerable"}, "locations": [  # noqa: E731
            {"physicalLocation": {"artifactLocation": {"uri": "file://" + os.path.realpath(root) + "/req.txt"}}}], **kw}
        table = ("### Fixed Versions\n\n| Vulnerability ID | Package Name | Fixed Version |\n| --- | --- | --- |\n"
                 "| GHSA-a | dj | 2.0 |\n")
        sarif = {"runs": [{"tool": {"driver": {"rules": [
            {"id": "CVE-1", "properties": {"security-severity": "9.8"}, "help": {"markdown": table}}]}},
            "results": [res(), res(), res(suppressions=[{"kind": "inSource"}])]}]}
        found, sup = s.parse_sarif("deps", sarif, root)
        assert sup == 1 and len(found) == 1 and found[0]["where"] == "req.txt" and found[0]["fix"] == "2.0" \
            and found[0]["severity"] == "critical", found
        # target chết / không được phép, tool thiếu, hết giờ → không bao giờ là "ok"
        assert s.scan("dast", root, {}, ["http://127.0.0.1:1"])["status"] == "error"
        assert s.scan("dast", root, {}, ["http://example.com"])["status"] == "error"

        def missing(*_):
            raise FileNotFoundError
        s.run = missing
        assert s.scan("sast", root, {})["status"] == "missing"
        s.run = lambda *_: (None, "")
        assert s.scan("sast", root, {})["status"] == "error"
        s.run = lambda *_: (128, "")
        assert s.scan("deps", root, {})["status"] == "empty"
        # gate
        subprocess.run(["git", "init", "-q"], cwd=root, check=True)
        prof = c.load_project(root)[0]
        gate = lambda phase, cfg=None: s.gate(root, prof, cfg or {}, phase)[0]  # noqa: E731
        assert gate("implement") == "skip" and gate("release") == "fail"
        assert gate("release", {"security": {"required": []}}) == "skip"
        d = s.report_dir(root, prof)
        os.makedirs(d)

        def rep(kind, status="ok", findings=()):
            with open(os.path.join(d, kind + ".json"), "w") as f:
                json.dump({"kind": kind, "status": status, "detail": "", "date": "d", "tree": s.tree_sha(root, prof),
                           "findings": list(findings)}, f)
        rep("deps"), rep("sast")
        assert gate("release") == "pass" and gate("implement") == "pass"
        open(os.path.join(root, "docs", "x.md"), "w").write("x")
        assert gate("release") == "pass"  # tài liệu đổi không làm báo cáo cũ
        open(os.path.join(root, "a.py"), "w").write("x = 1")
        assert gate("release") == "fail" and gate("implement") == "warn"  # quét trên code cũ
        rep("deps"), rep("sast", "incomplete")
        assert gate("release") == "fail" and gate("test-system") == "warn"
        rep("sast"), rep("dast", findings=[{"rule": "x", "severity": "major"}])
        os.remove(os.path.join(d, "dast.json"))
        # nợ đã biết: đổi dòng vẫn là nợ cũ; thêm một chỗ cùng rule cùng file, package độc hại → vẫn chặn
        hit = lambda n: {"rule": "sqli", "severity": "major", "where": f"a.py:{n}"}  # noqa: E731
        mal = {"rule": "MAL-1", "severity": "critical", "where": "req.txt"}
        rep("sast", findings=[hit(3)])
        assert gate("implement") == "fail"
        assert s.main(["--accept-known", "--root", root]) == 0
        assert gate("implement") == "warn" and gate("release") == "warn"
        rep("sast", findings=[hit(9)])
        assert gate("release") == "warn"
        rep("sast", findings=[hit(9), hit(20)])
        assert gate("implement") == "fail"
        rep("sast"), rep("deps", findings=[mal])
        assert s.main(["--accept-known", "--root", root]) == 0 and gate("implement") == "fail"
        rep("deps", "incomplete")
        assert s.main(["--accept-known", "--root", root]) == 2
        # ghi danh sách này → phiên chính phải hỏi, agent con bị chặn, kể cả tạo mới
        cmd = {"tool_name": "Bash", "tool_input": {"command": "python3 x/security_scan.py --accept-known"}}
        os.remove(os.path.join(root, ".sdlc", s.KNOWN))
        new = {"tool_name": "Write", "tool_input": {"file_path": os.path.join(root, ".sdlc", s.KNOWN), "content": "{}"}}
        for inp in (cmd, new):
            assert decision(run("pre_tool_use.py", inp, root)) == "ask", inp
            assert decision(run("pre_tool_use.py", {**inp, "agent_type": "sdlc-builder:implementer"}, root)) == "deny", inp
        rep("deps"), rep("dast", findings=[{"rule": "x", "severity": "major"}])
        assert gate("implement") == "fail" and gate("implement", {"review": {"block_on": ["critical"]}}) == "pass"
    finally:
        s.run = real_run
        shutil.rmtree(root)


def test_cr_close():
    """DD đổi, có 2 test + 1 TASK, chỉ sửa 1 test → CR không đóng được, báo đúng phần còn lại; xác nhận xong thì đóng được."""
    import cr_check as cr
    root = tempfile.mkdtemp(prefix="sdlc-cr-")

    def put(p, body):
        os.makedirs(os.path.dirname(os.path.join(root, p)), exist_ok=True)
        with open(os.path.join(root, p), "w", encoding="utf-8") as f:
            f.write(body)

    def git(*a):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=root, check=True, capture_output=True)

    def left(name="CR-001"):
        return {(x["item"], x["why"]) for x in cr.analyze(root, name, cr.load(root, name))["pending"]}

    def dd(n, note=""):
        put("docs/dd.md", f"### DD-001: Đặt phòng\nREQ-001. Tên tối đa {n} ký tự.\n{note}\n### DD-002: Hủy\nREQ-002\n")

    def ut(one, two, result=""):
        put("test-design/ut.md", "| ID | Ref | Nội dung | Script | Kết quả |\n|---|---|---|---|---|\n"
            f"| UT-001 | DD-001 | {one} | `tests/test_a.py::test_one` | {result} |\n"
            f"| UT-002 | DD-001 | {two} | `tests/test_b.py::test_two` | {result} |\n"
            "| UT-003 | DD-002 | hủy | `tests/test_c.py::test_three` | |\n")

    def close():
        path = os.path.join(root, ".sdlc/state.yaml")
        inp = {"tool_name": "Edit", "session_id": "s", "tool_input": {
            "file_path": path, "old_string": "status: approved", "new_string": "status: done"}}
        return run("pre_tool_use.py", inp, root)

    def call(cmd, **kw):
        return decision(run("pre_tool_use.py", {"tool_name": "Bash", "tool_input": {"command": cmd}, **kw}, root))

    try:
        put(".sdlc/profile.yaml", PROFILE.format(test="true"))
        put(".sdlc/config.yaml", CONFIG)
        put(".sdlc/state.yaml", "current_phase: implement\ntasks:\n"
            "  - id: TASK-001\n    status: done\n    links: [DD-001]\n    files: [src/a.py]\n"
            "  - id: TASK-002\n    status: done\n    links: [DD-002]\n    files: [src/c.py]\n"
            "change_requests:\n  - { id: CR-001, target: docs/dd.md, reason: x, status: approved }\n")
        put("docs/srs.md", "### REQ-001: Đặt\n\n### REQ-002: Hủy\n")
        put("docs/db-design.md", "| Cột | Kiểu |\n|---|---|\n| room_name | varchar |\n")
        dd(50), ut("50 ký tự", "51 ký tự")
        for f in ("src/a.py", "src/c.py", "tests/test_a.py", "tests/test_b.py"):
            put(f, "room_name = 1\n" if f == "src/c.py" else "x = 1\n")
        git("init", "-q"), git("add", "-A"), git("commit", "-qm", "x")

        assert "chưa có mốc" in json.dumps(close(), ensure_ascii=False)  # chưa open → không đóng được
        dd(51)
        assert run_main(cr.main, ["open", "CR-001", "DD-001", "--root", root]) == 2  # đã sửa mà chưa commit: không có mốc
        dd(50)
        assert run_main(cr.main, ["open", "CR-001", "DD-001", "--root", root]) == 0
        assert left() == {("DD-001", "not-changed")}
        ut("50 ký tự", "51 ký tự", "OK")  # chỉ đổi cột kết quả ≠ đổi đặc tả
        assert left() == {("DD-001", "not-changed")}

        dd(100), ut("100 ký tự", "51 ký tự")
        assert left() == {("REQ-001", "review"), ("UT-001", "script"), ("UT-002", "review"), ("TASK-001", "review")}, left()
        put("tests/test_a.py", "x = 2\n")
        rest = {("REQ-001", "review"), ("UT-002", "review"), ("TASK-001", "review")}
        assert left() == rest, left()  # DD-002, UT-003, TASK-002 không liên quan
        out = close()
        assert decision(out) == "deny" and all(i in json.dumps(out) for i, _ in rest), out
        assert call("sed -i 's/CR-001.*/x/' .sdlc/state.yaml") == "deny"

        ack = ["ack", "CR-001", "REQ-001", "UT-002", "TASK-001", "--root", root]
        assert run_main(cr.main, ack) == 2  # thiếu người + lý do
        cmd = "python3 x/cr_check.py ack CR-001 UT-002 --by A --reason 'không đổi'"
        assert call(cmd) == "ask" and call(cmd, agent_type="sdlc-builder:implementer") == "deny"
        assert call("python3 x/cr_check.py check CR-001") is None
        rec = {"tool_name": "Write", "tool_input": {"file_path": os.path.join(root, ".sdlc/cr/CR-001.json"), "content": "{}"}}
        assert decision(run("pre_tool_use.py", rec, root)) == "deny"
        assert run_main(cr.main, ack + ["--by", "A", "--reason", "không ảnh hưởng"]) == 0
        assert not left() and decision(close()) != "deny" and cr.gate(root, "release")[0] == "fail"  # đủ nhưng chưa done

        dd(200)  # đổi tiếp → xác nhận cũ hết hiệu lực
        assert left() == rest, left()
        put("docs/db-design.md", "| Cột | Kiểu |\n|---|---|\n| room_title | varchar |\n")  # đổi tên cột, code còn tên cũ
        assert ("room_name@src/c.py", "old-name") in left(), left()
        assert cr.gate(root, "implement")[0] == "warn"
    finally:
        shutil.rmtree(root)


def test_phase_order():
    """Gọi implementer khi pha trước chưa duyệt → chặn; current_phase nhảy cóc → hỏi; vượt pha phải hỏi; hộp thoại duyệt kèm gate."""
    import yaml
    root = project()
    path = lambda n: os.path.join(root, ".sdlc", n)  # noqa: E731
    pre = lambda tool, **tin: run("pre_tool_use.py", {"tool_name": tool, "tool_input": tin}, root)  # noqa: E731
    why = lambda o: (o or {}).get("hookSpecificOutput", {}).get("permissionDecisionReason", "")  # noqa: E731

    def call(prompt="p"):
        out = pre("Agent", subagent_type="sdlc-builder:implementer", prompt=prompt)
        run("subagent_stop.py", {"agent_type": "sdlc-builder:implementer", "agent_id": "x"}, root)  # trả slot
        return out

    def state(d):
        with open(path("state.yaml"), "w", encoding="utf-8") as f:
            yaml.safe_dump(d, f, allow_unicode=True, sort_keys=False)

    def write(d):
        return pre("Write", file_path=path("state.yaml"), content=yaml.safe_dump(d, allow_unicode=True, sort_keys=False))

    try:
        # waterfall: implement cần qa
        prof = open(path("profile.yaml")).read()
        open(path("profile.yaml"), "w").write(prof.replace("methodology: hybrid", "methodology: waterfall"))
        ph = {"plan": {"status": "in-progress"}}
        state({"current_phase": "plan", "phases": ph})
        assert decision(call()) == "deny" and "qa" in why(call())
        out = write({"current_phase": "release", "phases": ph})
        assert decision(out) == "ask" and "plan → release" in why(out)
        assert decision(pre("Bash", command="sed -i 's/current_phase: plan/current_phase: release/' .sdlc/state.yaml")) == "deny"
        # duyệt khi gate chưa đạt: hộp thoại nói rõ (srs có REQ nhưng Q-002 còn open, chưa review)
        out = write({"current_phase": "design-basic", "phases": {"plan": {"status": "approved", "approved": {"by": "a"}}}})
        assert decision(out) == "ask" and "KHÔNG ĐẠT" in why(out) and "questions" in why(out) and "chuyển pha" not in why(out), why(out)
        state({"current_phase": "plan", "phases": {"plan": {"status": "approved"}}})
        assert write({"current_phase": "design-basic", "phases": {"plan": {"status": "approved"}}}) is None  # đúng thứ tự
        # vượt pha: phải hỏi, ghi rồi thì gọi được; sang vòng mới thì hết hiệu lực
        line = "2026-01-01T00:00 | a | gate_override | qa | gấp"
        assert decision(pre("Bash", command=f"echo '{line}' >> .sdlc/history.log")) == "ask"
        assert pre("Bash", command="echo '2026-01-01T00:00 | a | gate pass | plan | x' >> .sdlc/history.log") is None
        old = open(path("history.log")).read() if os.path.exists(path("history.log")) else ""
        assert decision(pre("Write", file_path=path("history.log"), content=old + line + "\n")) == "ask"
        open(path("history.log"), "a").write(line + "\n")
        assert call() is None
        open(path("history.log"), "a").write("t | a | iteration | 2 | x\n")
        assert decision(call()) == "deny"
        state({"current_phase": "implement", "phases": {"qa": {"status": "approved"}}})
        assert call() is None
        # hybrid: xét theo increment, kể cả depends_on
        open(path("profile.yaml"), "w").write(prof)
        inc = lambda i, dep, **p: {"id": i, "depends_on": dep, "phases": {k.replace("_", "-"): v for k, v in p.items()}}  # noqa: E731
        one = inc("INC-01", [], design_detail="approved", qa_unit="approved", implement="in-progress")
        two = inc("INC-02", ["INC-01"], design_detail="approved", qa_unit="in-review")
        state({"current_phase": "design-screen", "increments": [one, two]})
        assert call("làm INC-01") is None
        out = call()  # con trỏ local.yaml: INC-02
        assert "qa-unit (INC-02)" in why(out) and "implement (INC-01)" in why(out) and "design-detail" not in why(out), why(out)
        # mvp bỏ design / qa
        open(path("profile.yaml"), "w").write(prof.replace("greenfield", "mvp"))
        state({"current_phase": "implement"})
        assert call() is None
        # tắt hook
        open(path("profile.yaml"), "w").write(prof)
        assert decision(call()) == "deny"
        open(path("config.yaml"), "a").write("hooks:\n  phase_guard: false\n")
        assert call() is None
    finally:
        shutil.rmtree(root)


def test_locked_docs_bash():
    """Tài liệu khóa: lệnh Bash ghi → chặn trước; script sửa lén → báo sau lệnh, kể cả lệnh lỗi; đọc / git / đã mở khóa → cho qua."""
    root = project()
    srs, locks = "docs/01-requirements/srs.md", os.path.join(root, ".sdlc/locks.json")
    n = [0]

    def bash(cmd, really=False, cwd=root, event="PostToolUse"):
        n[0] += 1
        inp = {"tool_name": "Bash", "tool_use_id": f"t{n[0]}", "cwd": cwd, "tool_input": {"command": cmd}}
        out = run("pre_tool_use.py", inp, root)
        if not really:
            return decision(out)
        assert out is None, out
        subprocess.run(cmd, shell=True, cwd=cwd, capture_output=True)
        return run("post_tool_use.py", {**inp, "hook_event_name": event}, root)

    try:
        for cmd in (f"sed -i 's/A/B/' {srs}", f"echo x >> {srs}", f"cat a | tee {srs}", f"rm {srs}", "rm docs/01-requirements -r",
                    f"cp /tmp/x {srs}", f"mv {srs} docs/x.md", "cp /tmp/srs.md docs/01-requirements", "sed -i s/A/B/ docs/*/*.md",
                    "cd docs/01-requirements && sed -i 's|A|B|' srs.md", f"cat > {srs} <<'EOF'\nit's\nEOF", f"git rm {srs}",
                    f"true 2>&1; perl -pi -e s/A/B/ {root}/{srs}"):
            assert bash(cmd) == "deny", cmd
        for cmd in (f"grep REQ {srs} > /tmp/out.txt", f"cp {srs} /tmp/", f"sed 's/A/B/' {srs}", f"cat {srs} 2>&1 | head", f"git add {srs}",
                    f"git diff {srs}", "sed -i s/A/B/ docs/questions.md"):
            assert bash(cmd) is None, cmd
        assert bash(f"cat {srs}", really=True) is None
        edit = f"python3 -c \"open('{srs}','a').write('x')\""
        out = bash(edit, really=True)
        assert out["decision"] == "block" and srs in out["reason"], out
        out = bash(edit + "; exit 1", really=True, event="PostToolUseFailure")
        assert srs in out["hookSpecificOutput"]["additionalContext"]
        ctx = run("context.py", {}, root, "session")["hookSpecificOutput"]["additionalContext"]
        assert "đã duyệt bị đổi qua Bash 2 lần" in ctx, ctx
        d = json.load(open(locks))
        d["unlocked"] = [{"path": srs}]
        json.dump(d, open(locks, "w"))
        assert bash(edit, really=True) is None and bash(f"sed -i s/A/B/ {srs}") is None
        # hook lỗi: vẫn cho qua, nhưng mở phiên phải thấy
        with open(os.path.join(root, ".sdlc/config.yaml"), "a") as f:
            f.write("orchestration:\n  max_agents: abc\n")
        assert run("pre_tool_use.py", {"tool_name": "Agent", "tool_input": {"subagent_type": "sdlc-builder:tester"}}, root) is None
        ctx = run("context.py", {}, root, "session")["hookSpecificOutput"]["additionalContext"]
        assert "Hook lỗi 1 lần" in ctx and "ValueError" in ctx, ctx
    finally:
        shutil.rmtree(root)


def test_existing_test_guard():
    """implementer đổi / xoá / tắt test đã commit → hỏi; thêm case, test mới, sửa code, agent khác → cho qua."""
    root = project()
    t, body = os.path.join(root, "tests/test_a.py"), "def test_a():\n    assert f(1) == 2\n"

    def pre(tool, agent="implementer", **tin):
        return decision(run("pre_tool_use.py", {"tool_name": tool, "agent_type": f"sdlc-builder:{agent}", "agent_id": "i",
                                                "cwd": root, "tool_input": tin}, root))

    try:
        os.makedirs(os.path.dirname(t))
        open(t, "w").write(body)
        subprocess.run("git init -q && git add -A && git -c user.name=t -c user.email=t@t commit -qm x", shell=True, cwd=root, check=True)
        weak = {"file_path": t, "old_string": "assert f(1) == 2", "new_string": "assert True"}
        assert pre("Edit", **weak) == "ask" and pre("Edit", "qa-engineer", **weak) is None
        assert pre("Write", file_path=t, content="x = 1\n") == "ask"
        assert pre("Write", file_path=t, content="@pytest.mark.skip\n" + body) == "ask"
        assert pre("Write", file_path=t, content=body + "\ndef test_b():\n    assert f(2) == 3\n") is None
        assert pre("Write", file_path=os.path.join(root, "tests/test_new.py"), content="def test_n(): pass\n") is None
        assert pre("Write", file_path=os.path.join(root, "a.py"), content="x = 1\n") is None
        assert pre("Bash", command="rm tests/test_a.py") == "ask" and pre("Bash", command="sed -i s/2/3/ tests/test_a.py") == "ask"
        assert pre("Bash", command="pytest tests/test_a.py") is None
    finally:
        shutil.rmtree(root)


if __name__ == "__main__":
    tests =[v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for t in tests:
        t()
        print("ok", t.__name__)
    print(f"{len(tests)} test pass")
