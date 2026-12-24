"""Kiểm tra hook: python3 scripts/test_hooks.py  (không cần thư viện ngoài)."""
import json
import os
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


def test_source_tree():
    import source_tree
    source_tree._selfcheck()


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for t in tests:
        t()
        print("ok", t.__name__)
    print(f"{len(tests)} test pass")
