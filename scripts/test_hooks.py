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
        assert pre(edit("state.yaml", "current_phase: design-basic", "current_phase: design-detail")) is None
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
        res = {r["no"]: r["status"] for r in repro.check(root, "review.md")}
        assert res == {"1": "reproduced", "2": "not-reproduced", "3": "missing", "4": "n/a", "5": "reproduced",
                       "6": "reproduced"}, res
        assert not os.path.exists(os.path.join(root, "r1_check.py"))  # file repro đã xoá
        assert {r["no"]: r["status"] for r in repro.check(root, "review.md", "pass")}["2"] == "fixed"
        assert run_main(repro.main, ["review.md", "--root", root]) == 1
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


if __name__ == "__main__":
    tests =[v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for t in tests:
        t()
        print("ok", t.__name__)
    print(f"{len(tests)} test pass")
