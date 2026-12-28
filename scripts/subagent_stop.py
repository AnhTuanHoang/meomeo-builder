"""SubagentStop — hook 8 (health check code) và 9 (health check tài liệu) + vòng tự sửa.
Fail → chặn agent dừng, đưa log lỗi để agent sửa; tối đa health_check.max_attempts lần (mặc định 3),
hết lượt → cho dừng, ghi .sdlc/state/health-last.json để command điều phối xử lý (advisor / người dùng).
Cùng một lỗi lặp lại advisor.retry_threshold lần → cho dừng sớm với result `advise` (giữ bộ đếm):
command hỏi advisor rồi gửi tiếp cho đúng agent đó (SendMessage), số lượt còn lại vẫn tính tiếp."""
import json
import os
import re
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sdlc_common as c  # noqa: E402
import test_scope as ts  # noqa: E402

CODE_AGENTS = {"implementer"}
DOC_AGENTS = {"requirements-analyst", "designer", "qa-engineer", "release-manager"}
LOG_TAIL = 60


# ---------- code ----------

def code_commands(root, profile, config, inp):
    """[(tên, lệnh)] theo health_check.code; test/lint giới hạn theo file agent đã sửa nếu có lệnh *_changed."""
    mode = c.get(config, "health_check.test_scope", "changed")
    sc, notes = None, []
    if mode == "changed":
        changed = None
        if inp.get("agent_transcript_path"):
            changed = ts.files_from_transcript(inp["agent_transcript_path"], root)
        if changed is None:
            changed = ts.files_from_git(root)
        sc = ts.scope(root, changed, c.get(profile, "paths.source", "."))
    cmds = []
    for name in c.get(config, "health_check.code", ["build", "lint", "rules", "test"]) or []:
        full = c.get(profile, f"stack.commands.{name}", "")
        scoped = c.get(profile, f"stack.commands.{name}_changed", "") if sc is not None else ""
        if name == "rules":  # rule tĩnh của pack (scripts/rules.py) — không cần khai lệnh trong profile
            rules_py = 'python3 "' + os.path.join(c.PLUGIN_ROOT, "scripts", "rules.py") + '"'
            full = full or rules_py
            scoped = scoped or (rules_py + " {files}" if sc is not None else "")
        if scoped:
            if not sc["files"] and not sc["test_files"]:
                notes.append(f"`{name}`: agent không sửa file code — bỏ qua.")
                continue
            if name == "test" and not sc["test_files"] and "files" not in ts.needs(scoped):
                notes.append("`test`: không tìm thấy test liên quan — bỏ qua.")
                continue
            cmds.append((name, ts.render(scoped, sc, root)))
        elif full:
            cmds.append((name, full))
    if sc is not None and sc["missing"] and c.get(config, "health_check.require_tests", True):
        return cmds, notes, sc["missing"]
    return cmds, notes, []


def check_code(root, profile, config, inp=None):
    timeout = int(c.get(config, "health_check.timeout_seconds", 600))
    cmds, _, missing = code_commands(root, profile, config, inp or {})
    errors = []
    if missing:
        errors.append("Chưa có unit test cho file đã sửa (health_check.require_tests): "
                      + ", ".join(missing[:15])
                      + "\nViết test theo test case UT của task, đặt tên theo quy ước của stack "
                        "(vd. test_foo.py, FooTest.java, foo.test.ts). File đã được integration / E2E test "
                        "bao phủ → thêm comment `covers: <đường dẫn file | thư mục/ | glob>` ở đầu file test đó.")
    for name, cmd in cmds:
        try:
            p = subprocess.run(cmd, shell=True, cwd=root, capture_output=True, text=True, timeout=timeout)
        except subprocess.TimeoutExpired:
            errors.append(f"`{name}`: `{cmd}` quá {timeout}s.")
            break
        if p.returncode != 0:
            out = (p.stdout + "\n" + p.stderr).strip().splitlines()
            errors.append(f"`{name}` fail (exit {p.returncode}): `{cmd}`\n" + "\n".join(out[-LOG_TAIL:]))
            break  # build fail thì test chạy cũng vô nghĩa
    return errors


# ---------- docs ----------

PLACEHOLDER = re.compile(r"YYYY-MM-DD|<Tên [^>]*>|<mã dự án>|\b(REQ|BD|DD|SCR|API|UT|IT|ST|AT|TASK|BUG|CR|INV)-(?:[A-Z0-9]+-)?0xx\b")
TEMPLATE_MARK = "<!-- Template: templates/"
DEF_HEADING = re.compile(r"^#{2,4}\s+((?:REQ|BD|DD|SCR|API|UT|IT|ST|AT|TASK|BUG|CR|INC|ADR)-(?:[A-Z0-9]+-)?\d+(?:\.\d+)?)\b", re.M)
WAIT_Q = re.compile(rf"\(chờ ({c.Q_ID})\)")
MSG_REF = re.compile(r"\b([EWICS]\d{4})\b")
REQ_REF = re.compile(r"\bREQ-(?:[A-Z0-9]+-)?\d{3,}\b")
Q_STATUSES = {"open", "answered", "deferred", "closed"}


def changed_docs(root, profile):
    dirs = [c.get(profile, "paths.docs", "docs"), c.get(profile, "paths.test_design", "test-design")]
    files = set()
    try:
        out = subprocess.run(["git", "status", "--porcelain", "-uall", "--", *dirs], cwd=root,
                             capture_output=True, text=True, timeout=30)
        if out.returncode == 0:
            for line in out.stdout.splitlines():
                path = line[3:].split(" -> ")[-1].strip().strip('"')
                if path.endswith(".md") and line[:2].strip() != "D":
                    files.add(path)
            return sorted(files)
    except (OSError, subprocess.SubprocessError):
        pass
    # ponytail: không có git → lấy file .md sửa trong 3 giờ qua; chính xác hơn khi repo dùng git.
    cutoff = time.time() - 3 * 3600
    for d in dirs:
        for base, _, names in os.walk(os.path.join(root, d)):
            for n in names:
                p = os.path.join(base, n)
                if n.endswith(".md") and os.path.getmtime(p) >= cutoff:
                    files.add(c.rel(root, p))
    return sorted(files)


def read(root, path):
    try:
        with open(os.path.join(root, path), encoding="utf-8") as f:
            return f.read()
    except OSError:
        return ""


def find_first(root, base, name):
    for b, _, names in os.walk(os.path.join(root, base)):
        if name in names:
            return os.path.join(b, name)
    return None


def question_status(root, profile):
    st = {}
    for path in c.question_files(root, profile):
        for line in read(root, path).splitlines():
            cells = [x.strip() for x in line.strip().strip("|").split("|")]
            if cells and re.fullmatch(c.Q_ID, cells[0]):
                st[cells[0]] = next((x.lower() for x in cells if x.lower() in Q_STATUSES), None)
    return st


def check_docs(root, profile, only=None):
    docs_dir = c.get(profile, "paths.docs", "docs")
    files = [f for f in changed_docs(root, profile) if only is None or f in only]
    if not files:
        return []
    qstat = question_status(root, profile)
    msg_path = find_first(root, docs_dir, "message-list.md")
    msgs = set(MSG_REF.findall(read(root, c.rel(root, msg_path)))) if msg_path else None
    srs_path = find_first(root, docs_dir, "srs.md")
    reqs = set(REQ_REF.findall(read(root, c.rel(root, srs_path)))) if srs_path else None

    errors = []
    for path in files:
        text = read(root, path)
        name = os.path.basename(path)
        probs = []
        if TEMPLATE_MARK in text:
            probs.append("còn comment hướng dẫn của template (`<!-- Template: ...`) — điền xong thì xoá")
        ph = sorted({m.group(0) for m in PLACEHOLDER.finditer(text)})
        if ph:
            probs.append("còn placeholder chưa điền: " + ", ".join(ph[:8]))
        defs = DEF_HEADING.findall(text)
        dup = sorted({d for d in defs if defs.count(d) > 1})
        if dup:
            probs.append("ID định nghĩa trùng: " + ", ".join(dup))
        for q in sorted(set(WAIT_Q.findall(text))):
            if q not in qstat:
                probs.append(f"`(chờ {q})` nhưng {q} không có trong {docs_dir}/questions/ (hoặc questions.md cũ)")
            elif qstat[q] in ("answered", "closed"):
                probs.append(f"{q} đã {qstat[q]} nhưng tài liệu vẫn ghi `(chờ {q})` — cập nhật theo câu trả lời")
        if msgs is not None and name != "message-list.md":
            miss = sorted(set(MSG_REF.findall(text)) - msgs)
            if miss:
                probs.append("Message ID không có trong message-list.md: " + ", ".join(miss[:10]))
        if reqs is not None and name != "srs.md":
            miss = sorted(set(REQ_REF.findall(text)) - reqs)
            if miss:
                probs.append("REQ không có trong srs.md: " + ", ".join(miss[:10]))
        if name == "questions.md" or os.path.basename(os.path.dirname(path)) == "questions":
            for line in text.splitlines():
                cells = [x.strip() for x in line.strip().strip("|").split("|")]
                if cells and re.fullmatch(c.Q_ID, cells[0]) and not any(x.lower() in Q_STATUSES for x in cells):
                    probs.append(f"{cells[0]}: thiếu trạng thái hợp lệ (open / answered / deferred / closed)")
        if probs:
            errors.append(f"`{path}`:\n  - " + "\n  - ".join(probs))
    return errors


# ---------- vòng tự sửa ----------

def error_signature(errors):
    """Dấu của lỗi để biết có lặp lại không: dòng đầu mỗi lỗi, bỏ số (dòng, thời gian, số lần)."""
    return "|".join(re.sub(r"\d+", "#", e.splitlines()[0]) for e in errors)[:300]


def state_file(root, name):
    d = c.sdlc_path(root, "state")
    os.makedirs(d, exist_ok=True)
    return os.path.join(d, name)


def load_json(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def save_json(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def record(root, last):
    """Kết quả health check: health-last.json cho command đọc + một dòng nhật ký cá nhân runs.log."""
    save_json(state_file(root, "health-last.json"), last)
    c.append_run(root, {"time": last["time"], "hook": "health",
                        **{k: last.get(k) for k in ("agent", "kind", "result", "attempts")}})


# ---------- số liệu (observability) ----------

def _ts(s):
    try:
        return time.mktime(time.strptime(s[:19], "%Y-%m-%dT%H:%M:%S"))
    except (TypeError, ValueError):
        return None


def transcript_stats(path):
    """Thời gian chạy (giây) + token từ transcript JSONL của agent. Không có / hỏng → {}."""
    if not path:
        return {}
    first = last = None
    usage = {}  # message.id → usage (một message được ghi thành nhiều dòng, cùng usage)
    try:
        with open(path, encoding="utf-8") as f:
            for line in f:
                try:
                    obj = json.loads(line)
                except ValueError:
                    continue
                t = _ts(obj.get("timestamp"))
                if t is not None:
                    first = t if first is None else first
                    last = t
                msg = obj.get("message") if isinstance(obj.get("message"), dict) else {}
                if isinstance(msg.get("usage"), dict):
                    usage[msg.get("id") or len(usage)] = msg["usage"]
    except OSError:
        return {}
    out = {}
    if first is not None:
        out["duration_s"] = int(last - first)
    if usage:
        u = usage.values()
        out["tokens_in"] = sum(int(x.get(k) or 0) for x in u
                               for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"))
        out["tokens_out"] = sum(int(x.get("output_tokens") or 0) for x in u)
    return out


def log_agent(root, config, inp, agent, health=None, heal=0):
    """Một dòng `agent` trong runs.log khi agent kết thúc thật (không ghi khi bị chặn để tự sửa)."""
    if not c.hook_enabled(config, "metrics"):
        return
    c.append_run(root, {"time": time.strftime("%Y-%m-%dT%H:%M:%S"), "hook": "agent", "agent": agent,
                        "agent_id": inp.get("agent_id"), **transcript_stats(inp.get("agent_transcript_path")),
                        "health": health, "heal": heal})


def release(root, inp, agent):
    """Agent đã dừng hẳn → trả slot (orchestration.max_agents / breezing) và danh sách file (safety.max_files_per_task)."""
    def drop_slot(d):
        slots = d.get("slots", [])
        for i, s in enumerate(slots):
            if s.get("agent") == agent:
                del slots[i]
                break

    def drop_files(d):
        d.pop(str(inp.get("agent_id") or ""), None)

    c.update_json(root, "agents-active.json", drop_slot)
    c.update_json(root, "task-files.json", drop_files)


def main():
    inp = c.read_input()
    root = c.project_dir(inp)
    if not os.path.exists(c.sdlc_path(root, "profile.yaml")) or not c.is_plugin_agent(inp):
        return
    heal(inp, root)  # chặn dừng (block) → SystemExit, agent chạy tiếp nên giữ slot
    release(root, inp, c.agent_name(inp))


def heal(inp, root):
    profile, config, _ = c.load_project(root)
    agent = c.agent_name(inp)
    heal_on = c.hook_enabled(config, "self_heal")
    if heal_on and agent in CODE_AGENTS:
        kind, errors = "code", check_code(root, profile, config, inp)
    elif heal_on and agent in DOC_AGENTS:
        kind, errors = "docs", check_docs(root, profile)
    else:
        log_agent(root, config, inp, agent)
        return

    max_attempts = int(c.get(config, "health_check.max_attempts", 3))
    agent_id = re.sub(r"[^A-Za-z0-9_-]", "_", str(inp.get("agent_id") or agent))
    counter_path = state_file(root, f"heal-{agent_id}.json")
    counter = load_json(counter_path)
    attempt = int(counter.get("attempts", 0))
    last = {"agent": agent, "agent_id": agent_id, "kind": kind,
            "time": time.strftime("%Y-%m-%dT%H:%M:%S"), "attempts": attempt}

    if not errors:
        last["result"] = "pass"
        record(root, last)
        log_agent(root, config, inp, agent, "pass", attempt)
        if os.path.exists(counter_path):
            os.remove(counter_path)
        return

    log = "\n\n".join(errors)
    sig = error_signature(errors)
    same = int(counter.get("same", 0)) + 1 if sig == counter.get("sig") else 1
    threshold = int(c.get(config, "advisor.retry_threshold", 2))
    if attempt < max_attempts and c.get(config, "advisor.enabled", True) and same >= threshold \
            and not counter.get("advised"):
        # cùng lỗi lặp lại: tự sửa tiếp thường vô ích → trả về command để hỏi advisor
        save_json(counter_path, {"attempts": attempt, "sig": sig, "same": same, "advised": True})
        last.update(result="advise", log=log[-4000:])
        record(root, last)
        log_agent(root, config, inp, agent, "advise", attempt)
        return
    if attempt < max_attempts:
        attempt += 1
        save_json(counter_path, {**counter, "attempts": attempt, "sig": sig, "same": same})
        last.update(result="fail", attempts=attempt, log=log[-4000:])
        record(root, last)
        c.emit({"decision": "block", "reason":
                f"[sdlc-builder] Health check {kind} FAIL — lần tự sửa {attempt}/{max_attempts}.\n{log}\n\n"
                "Tìm và sửa nguyên nhân gốc (không tắt test / bỏ kiểm tra), rồi kết thúc lại để chạy kiểm tra lần nữa."
                + (" Đây là lần cuối: nếu không sửa được, kết thúc với trạng thái `blocked` và mô tả vướng mắc."
                   if attempt == max_attempts else "")})
    # hết lượt: cho dừng, để command điều phối đọc health-last.json
    last.update(result="exhausted", attempts=attempt, log=log[-4000:])
    record(root, last)
    log_agent(root, config, inp, agent, "exhausted", attempt)
    if os.path.exists(counter_path):
        os.remove(counter_path)


def main_session():
    """Stop (phiên chính): kiểm tra tài liệu mà chính phiên này đã sửa (design ui, pm... chạy ở phiên chính).
    Không chạy build / test — người dùng có thể đang làm dở code. Hết lượt → giữ bộ đếm, im lặng tới khi pass."""
    inp = c.read_input()
    root = c.project_dir(inp)
    if not os.path.exists(c.sdlc_path(root, "profile.yaml")):
        return
    profile, config, _ = c.load_project(root)
    if not (c.hook_enabled(config, "self_heal") and c.hook_enabled(config, "main_doc_check")):
        return
    edited = ts.files_from_transcript(inp["transcript_path"], root) if inp.get("transcript_path") else None
    if not edited:
        return
    errors = check_docs(root, profile, set(edited))
    sid = re.sub(r"[^A-Za-z0-9_-]", "_", str(inp.get("session_id") or "main"))
    counter_path = state_file(root, f"heal-main-{sid}.json")
    attempt = int(load_json(counter_path).get("attempts", 0))
    now = time.strftime("%Y-%m-%dT%H:%M:%S")
    if not errors:
        if os.path.exists(counter_path):
            os.remove(counter_path)
            c.append_run(root, {"time": now, "hook": "health", "agent": "main", "kind": "docs",
                                "result": "pass", "attempts": attempt})
        return
    max_attempts = int(c.get(config, "health_check.max_attempts", 3))
    if attempt >= max_attempts:
        return
    attempt += 1
    save_json(counter_path, {"attempts": attempt})
    c.append_run(root, {"time": now, "hook": "health", "agent": "main", "kind": "docs",
                        "result": "fail", "attempts": attempt})
    c.emit({"decision": "block", "reason":
            f"[sdlc-builder] Kiểm tra tài liệu vừa sửa FAIL — lần {attempt}/{max_attempts}.\n"
            + "\n\n".join(errors) + "\n\nSửa rồi dừng lại; chỗ cố ý để trống (đang chờ trả lời) → báo người dùng."})


if __name__ == "__main__":
    try:
        main_session() if sys.argv[1:] == ["main"] else main()
    except SystemExit:
        raise
    except Exception:
        c.log_hook_error()
        sys.exit(0)
