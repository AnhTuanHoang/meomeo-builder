"""PreToolUse — hook 1 (khóa baseline), 2 (agent chỉ đọc), 6 (file bí mật qua Bash / Read / Edit / Write),
7 (git push lên protected branch), 8 (file điều khiển .sdlc/: agent con không được ghi,
phiên chính duyệt / khóa / mở khóa / đổi config an toàn → hộp thoại xin phép người dùng),
9 (gọi agent: model theo config, số agent song song, giới hạn hỏi advisor), 10 (git commit / tạo nhánh theo git.*),
11 (lệnh khó hoàn tác → hỏi), 12 (implementer sửa quá safety.max_files_per_task file).
Chỉ chạy trong dự án đã init (.sdlc/profile.yaml). Lỗi bất ngờ → cho qua (không làm hỏng phiên)."""
import fnmatch
import json
import time
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sdlc_common as c  # noqa: E402

EDIT_TOOLS = {"Edit", "Write", "MultiEdit", "NotebookEdit"}
READONLY_AGENTS = {"reviewer", "codebase-analyst", "advisor"}

# ponytail: heuristic theo chuỗi lệnh — không bắt được mọi cách ghi file (python -c, script tự viết).
BASH_WRITE = re.compile(
    r"(^|[\s;&|(])("
    r"rm|mv|cp|mkdir|rmdir|touch|chmod|chown|ln|truncate|dd|tee|install"
    r"|sed\s+(-[a-zA-Z]*i|--in-place)|perl\s+-[a-zA-Z]*i"
    r"|git\s+(commit|push|reset|checkout|switch|merge|rebase|restore|clean|stash|tag|apply|am|cherry-pick|revert|rm|mv)"
    r"|npm\s+(install|i|uninstall|publish|version)|pnpm\s+(add|install|remove)|yarn\s+(add|install|remove)"
    r"|pip\s+install|poetry\s+(add|install)|uv\s+(add|pip)"
    r")(\s|$)"
    r"|[^>&0-9]>{1,2}\s*[^&\s]"  # chuyển hướng ghi ra file (không tính 2>&1)
)

SECRET_PATTERNS = [".env", ".env.*", "*.pem", "*.key", "*.p12", "*.pfx", "id_rsa*", "credentials*",
                   "*secret*", "*.keystore", "*.jks"]
SECRET_TOKEN = re.compile(r"[^\s'\"`|;&<>()]+")
ENV_SAMPLES = (".env.sample", ".env.example", ".env.template")  # file mẫu kiểu cũ; mẫu chuẩn là `sample-variable`
FILE_TOOLS = {"Read", "Grep"} | EDIT_TOOLS


def load_locks(root):
    try:
        with open(c.sdlc_path(root, "locks.json"), encoding="utf-8") as f:
            data = json.load(f)
        return data.get("locked", []), data.get("unlocked", [])
    except (OSError, ValueError, AttributeError):
        return [], []


def _match(path, entry_path):
    entry_path = entry_path.rstrip("/")
    return path == entry_path or path.startswith(entry_path + "/")


# Tài liệu sống, cập nhật xuyên suốt mọi pha (PM, Q&A) — không bao giờ là baseline, kể cả khi thư mục cha bị khóa.
LIVING_DIRS = ("pm", "questions")


def check_baseline(root, profile, config, tool, tin):
    if tool not in EDIT_TOOLS or not c.get(config, "safety.lock_approved_docs", True):
        return
    target = tin.get("file_path") or tin.get("notebook_path")
    if not target:
        return
    path = c.rel(root, target)
    docs = str(c.get(profile, "paths.docs", "docs")).rstrip("/")
    if any(_match(path, f"{docs}/{d}") for d in LIVING_DIRS):
        return
    locked, unlocked = load_locks(root)
    hit = next((e for e in locked if _match(path, str(e.get("path", "")))), None)
    if not hit:
        return
    if any(_match(path, str(u.get("path", ""))) for u in unlocked):
        return
    c.deny(f"[sdlc-builder] `{path}` là tài liệu đã duyệt (baseline, pha {hit.get('phase', '?')}, "
           f"{hit.get('date', '')}). Không sửa trực tiếp: tạo change request (CR) theo sdlc-core, "
           f"chờ duyệt — CR được duyệt sẽ mở khóa trong .sdlc/locks.json.")


def check_readonly(inp, tool, tin):
    name = c.agent_name(inp)
    if name not in READONLY_AGENTS:
        return
    if tool in EDIT_TOOLS:
        c.deny(f"[sdlc-builder] Agent `{name}` chỉ được đọc — không dùng {tool}. Trả kết quả về cho command.")
    if tool == "Bash" and BASH_WRITE.search(tin.get("command", "")):
        c.deny(f"[sdlc-builder] Agent `{name}` chỉ được đọc — lệnh Bash này có thể ghi / thay đổi: "
               f"`{tin.get('command', '')[:120]}`. Chỉ dùng lệnh đọc (git diff/log/show, ls, grep, cat, lint/test).")


def check_secrets(config, tool, tin):
    if tool == "Bash":
        toks = SECRET_TOKEN.findall(tin.get("command", ""))
    elif tool in FILE_TOOLS:
        toks = [p for p in (tin.get("file_path") or tin.get("notebook_path") or tin.get("path"),) if p]
    else:
        return
    allow = [str(a).removeprefix("./") for a in (c.get(config, "safety.secret_allow", []) or [])]
    for tok in toks:
        base = os.path.basename(tok)
        if tok.removeprefix("./") in allow or base in allow:
            continue
        if base in ENV_SAMPLES:
            continue
        if any(fnmatch.fnmatch(base, p) for p in SECRET_PATTERNS):
            c.deny(f"[sdlc-builder] Lệnh đụng tới file có thể chứa bí mật: `{tok}`. "
                   f"Cho phép bằng cách thêm vào safety.secret_allow trong .sdlc/config.yaml.")


GIT_PUSH = re.compile(r"(?:^|[\s;&|(])git\s+push\b([^;&|]*)")


def current_branch(root):
    try:
        return subprocess.run(["git", "branch", "--show-current"], cwd=root, capture_output=True,
                              text=True, timeout=5).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


def push_targets(root, args):
    """Nhánh đích của `git push <args>`. ponytail: bỏ qua option có giá trị (-o x) — hiếm khi dùng."""
    words = args.split()
    if "--all" in words or "--mirror" in words:
        return ["*"]
    refs = [w for w in words if not w.startswith("-")][1:]  # bỏ remote
    out = []
    for r in refs or ["HEAD"]:
        dst = r.lstrip("+").split(":")[-1].removeprefix("refs/heads/")
        out.append(current_branch(root) if dst == "HEAD" else dst)
    return out


def check_push(root, config, tool, tin):
    mode = c.get(config, "safety.protected_branch_push", "ask")
    if tool != "Bash" or mode == "allow":
        return
    protected = c.get(config, "safety.protected_branches", ["main", "master", "production"]) or []
    for m in GIT_PUSH.finditer(tin.get("command", "")):
        hit = [t for t in push_targets(root, m.group(1)) if t == "*" or t in protected]
        if hit:
            c.deny(f"[sdlc-builder] Push lên protected branch ({', '.join(protected) if '*' in hit else ', '.join(hit)}). "
                   "Push lên nhánh feature rồi tạo pull request; cho phép bằng safety.protected_branch_push "
                   "trong .sdlc/config.yaml.", "deny" if mode == "deny" else "ask")


# ---------- 8. file điều khiển .sdlc/ ----------

CONTROL = ("state.yaml", "locks.json", "history.log", "config.yaml")
CONFIG_GUARDED = ("gates", "safety", "hooks", "health_check")  # đổi các mục này = nới kiểm soát
APPROVE_MARK = "approve-confirmed"  # chỉ hook post_tool_use.py ghi dòng này vào history.log
APPROVAL = re.compile(r"\bapproved\b|\bgate_override\b")
OVERRIDE = re.compile(r"\bgate_override\b")


def control_name(root, path):
    p = c.rel(root, path)
    return p.split("/", 1)[1] if p.startswith(".sdlc/") and p.split("/", 1)[1] in CONTROL else None


def read_text(root, name):
    try:
        with open(c.sdlc_path(root, name), encoding="utf-8") as f:
            return f.read()
    except OSError:
        return ""


def after_text(before, tool, tin):
    """Nội dung file sau khi tool chạy (để so trước / sau)."""
    if tool == "Write":
        return str(tin.get("content") or "")
    edits = tin.get("edits") if tool == "MultiEdit" else [tin]
    out = before
    for e in edits or []:
        old, new = str(e.get("old_string") or ""), str(e.get("new_string") or "")
        out = out.replace(old, new) if e.get("replace_all") else out.replace(old, new, 1)
    return out


def _json(text):
    try:
        d = json.loads(text or "{}")
        return d if isinstance(d, dict) else {}
    except ValueError:
        return {}


def control_change(name, before, after, auto=False):
    """Mô tả thay đổi cần người dùng xác nhận; None = thay đổi thường, cho qua.
    Tạo file mới (init) → cho qua. auto (gates.approval: auto) → duyệt / khóa cho qua; mở khóa, đổi config vẫn hỏi."""
    if not before.strip():
        return None
    if name == "locks.json":
        b, a = _json(before), _json(after)
        paths = lambda d, k: {str(e.get("path")) for e in d.get(k, []) or [] if isinstance(e, dict)}  # noqa: E731
        parts = []
        for k, verb in (("locked", "khóa"), ("unlocked", "mở khóa")):
            add, rm = paths(a, k) - paths(b, k), paths(b, k) - paths(a, k)
            if auto and k == "locked" and not rm:
                continue
            if add:
                parts.append(f"{verb}: {', '.join(sorted(add))}")
            if rm:
                parts.append(f"bỏ {verb}: {', '.join(sorted(rm))}")
        if parts:
            return "; ".join(parts)
        if paths(a, "locked") == paths(b, "locked") and paths(a, "unlocked") == paths(b, "unlocked") and a != b \
                and (b.get("locked") or b.get("unlocked")) and not auto:
            return "sửa thông tin mục baseline (ngày / người duyệt)"
        return None
    if name == "state.yaml":
        rx = OVERRIDE if auto else APPROVAL
        if len(rx.findall(after)) > len(rx.findall(before)):
            new = [ln.strip() for ln in after.splitlines() if rx.search(ln) and ln not in before.splitlines()]
            return "duyệt / vượt gate: " + " | ".join(new[:3])[:300]
        return None
    if name == "config.yaml":
        b, a = c._mini_yaml(before), c._mini_yaml(after)
        changed = [k for k in CONFIG_GUARDED if b.get(k) != a.get(k)]
        return f"đổi cấu hình kiểm soát: {', '.join(changed)}" if changed else None
    return None


def pending_path(root):
    return c.sdlc_path(root, "state", "pending-approval.json")


def remember_pending(root, inp, name, what):
    """Để post_tool_use.py ghi `approve-confirmed` khi người dùng đã đồng ý (tool thực sự chạy)."""
    tid = inp.get("tool_use_id")
    if not tid:
        return
    path = pending_path(root)
    try:
        data = json.load(open(path, encoding="utf-8"))
    except (OSError, ValueError):
        data = {}
    cutoff = time.time() - 86400
    data = {k: v for k, v in data.items() if isinstance(v, dict) and v.get("ts", 0) > cutoff}
    data[tid] = {"ts": time.time(), "file": name, "what": what}
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)


def check_control(root, inp, config, tool, tin):
    sub = bool(c.agent_name(inp))
    auto = c.get(config, "gates.approval", "human") == "auto"
    if tool in EDIT_TOOLS:
        name = control_name(root, tin.get("file_path") or tin.get("notebook_path") or "")
        if not name:
            return
        if sub:
            c.deny(f"[sdlc-builder] Agent không được ghi `.sdlc/{name}` — chỉ command ở phiên chính ghi. "
                   "Trả kết quả về cho command.")
        before = read_text(root, name)
        after = after_text(before, tool, tin)
        if name == "history.log":
            if after.count(APPROVE_MARK) > before.count(APPROVE_MARK):
                c.deny(f"[sdlc-builder] Dòng `{APPROVE_MARK}` chỉ do hook ghi sau khi người dùng đồng ý — không ghi tay.")
            return
        what = control_change(name, before, after, auto)
        if what:
            remember_pending(root, inp, name, what)
            c.deny(f"[sdlc-builder] Cần người dùng xác nhận — .sdlc/{name}: {what}", "ask")
    elif tool == "Bash":
        cmd = tin.get("command", "")
        hits = [n for n in CONTROL if f".sdlc/{n}" in cmd or (n != "config.yaml" and n in cmd)]
        if not hits or not BASH_WRITE.search(cmd):
            return
        if re.match(r"\s*git\s", cmd) and ">" not in cmd and ";" not in cmd and "&" not in cmd:
            return  # git add / commit file trạng thái — không đổi nội dung
        if sub:
            c.deny(f"[sdlc-builder] Agent không được ghi {', '.join('.sdlc/' + n for n in hits)} qua Bash.")
        if APPROVE_MARK in cmd:
            c.deny(f"[sdlc-builder] Dòng `{APPROVE_MARK}` chỉ do hook ghi — không ghi tay.")
        hits = [n for n in hits if n != "history.log"]  # command thêm dòng lịch sử qua Bash là bình thường
        if hits:
            remember_pending(root, inp, hits[0], f"lệnh Bash ghi {', '.join(hits)}: {cmd[:200]}")
            c.deny(f"[sdlc-builder] Cần người dùng xác nhận — lệnh Bash ghi {', '.join('.sdlc/' + n for n in hits)} "
                   "(dùng Edit để thấy rõ thay đổi).", "ask")


# ---------- 9. gọi agent ----------

AGENT_TOOLS = {"Agent", "Task"}
SLOT_TTL = 1800  # ponytail: slot không được trả (agent bị hủy giữa chừng) tự hết hạn sau 30 phút
TASK_ID = re.compile(r"\bTASK-[A-Z0-9-]*\d+\b")


def check_advisor(root, inp, config, tin):
    if not c.get(config, "advisor.enabled", True):
        c.deny("[sdlc-builder] advisor.enabled: false — không gọi advisor; hỏi người dùng.")
    limit = int(c.get(config, "advisor.max_consults_per_task", 3) or 0)
    if not limit:
        return
    m = TASK_ID.search(str(tin.get("prompt") or ""))
    key = m.group(0) if m else "session:" + str(inp.get("session_id") or "?")
    now = time.time()

    def fn(d):
        for k in [k for k, v in d.items() if not isinstance(v, dict) or v.get("ts", 0) < now - 86400]:
            del d[k]
        e = d.setdefault(key, {"n": 0})
        if e["n"] >= limit:
            return e["n"]
        e.update(n=e["n"] + 1, ts=now)

    n = c.update_json(root, "advisor-consults.json", fn)
    if n:
        c.deny(f"[sdlc-builder] Đã hỏi advisor {n} lần cho {key} (advisor.max_consults_per_task: {limit}) "
               "— dừng, hỏi người dùng.")


def acquire_slot(root, config, name):
    total = int(c.get(config, "orchestration.max_agents", 8) or 0)
    breezing = bool(c.get(config, "breezing.enabled", False))
    per = {"implementer": int(c.get(config, "breezing.default_parallel", 2)) if breezing else 1}
    now = time.time()

    def fn(d):
        slots = d["slots"] = [s for s in d.get("slots", []) if now - s.get("ts", 0) < SLOT_TTL]
        if total and len(slots) >= total:
            return f"đang có {len(slots)} agent chạy (orchestration.max_agents: {total})"
        same = sum(s.get("agent") == name for s in slots)
        if name in per and same >= per[name]:
            return (f"đang có {same} {name} chạy ("
                    + (f"breezing.default_parallel: {per[name]}" if breezing else "breezing.enabled: false → tuần tự") + ")")
        slots.append({"agent": name, "ts": now})

    why = c.update_json(root, "agents-active.json", fn)
    if why:
        c.deny(f"[sdlc-builder] Chưa gọi agent `{name}`: {why}. Chờ agent đang chạy kết thúc rồi gọi lại.")


def check_agent(root, inp, config, tool, tin):
    if tool not in AGENT_TOOLS:
        return
    name = str(tin.get("subagent_type") or "").split(":")[-1].strip().lower()
    if name not in c.AGENTS:
        return
    if name == "advisor":
        check_advisor(root, inp, config, tin)
    acquire_slot(root, config, name)
    key = "advisor.model" if name == "advisor" else f"orchestration.models.{name}"
    want = str(c.get(config, key, "inherit")).strip().lower()
    asked = str(tin.get("model") or "").lower()
    adversarial = [str(m).lower() for m in c.get(config, "review.adversarial.models", []) or []]
    if name == "reviewer" and c.get(config, "review.adversarial.enabled", False) and asked in adversarial:
        want = asked  # reviewer adversarial: mỗi model trong review.adversarial.models một agent
    new = dict(tin)
    if want == "inherit":
        new.pop("model", None)  # frontmatter mọi agent = inherit → model của phiên chính
    else:
        new["model"] = want
    if new != tin:
        c.allow_with(new)


# ---------- 10. git commit ----------

GIT_COMMIT = re.compile(r"(?:^|[\s;&|(])git\s+(?:-c\s+\S+\s+)*commit\b")
CONVENTIONAL = re.compile(r"^(feat|fix|docs|style|refactor|perf|test|build|ci|chore|revert)(\([^)]+\))?!?: \S")
COMMIT_MSG = re.compile(r"""(?:\s-[a-zA-Z]*m|--message)[=\s]+(?:"\$\(cat\s+<<-?\s*['"]?(\w+)['"]?\s*\n(.*?)\n\s*\1"""
                        r"""|"((?:[^"\\]|\\.)*)"|'([^']*)'|(\S+))""", re.S)


def commit_subject(cmd):
    """Dòng đầu message của `git commit -m` (kể cả heredoc); None khi không đọc được (-F, editor)."""
    m = COMMIT_MSG.search(cmd)
    if not m:
        return None
    text = next((g for g in m.groups()[1:] if g is not None), "")
    return next((ln.strip() for ln in text.splitlines() if ln.strip()), None)


BRANCH_NEW = re.compile(r"(?:^|[\s;&|(])git\s+(?:switch\s+(?:-c|-C|--create)|checkout\s+-[bB]|branch)\s+([^\s;&|-][^\s;&|]*)")


BRANCH_PATTERN = "{owner}/{type}/{name}"  # mặc định = config.template.yaml (thiếu khóa → mặc định)
BRANCH_TYPES = ["feat", "fixbug", "design", "docs", "test", "refactor", "perf", "chore"]


def branch_regex(root, config):
    """git.branch_pattern → regex ({owner} = mã owner, {type} ∈ git.branch_types, {name}); pattern trống → None."""
    pat = str(c.get(config, "git.branch_pattern", BRANCH_PATTERN))
    if not pat:
        return None
    types = [str(t) for t in c.get(config, "git.branch_types", BRANCH_TYPES) or []]
    sub = {"{owner}": re.escape(c.owner_code(root)),
           "{type}": "(?:" + "|".join(map(re.escape, types)) + ")" if types else r"[A-Za-z0-9-]+",
           "{name}": r"[A-Za-z0-9][A-Za-z0-9._-]*"}
    return re.compile("".join(sub.get(p, re.escape(p)) for p in re.split(r"(\{owner\}|\{type\}|\{name\})", pat)) + r"\Z",
                      re.I)


def has_commits(root):
    try:
        return subprocess.run(["git", "rev-parse", "--verify", "-q", "HEAD"], cwd=root, capture_output=True,
                              timeout=5).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def check_branch(root, config, cmd, commit):
    """Tạo nhánh / commit trên nhánh không theo git.branch_pattern → chặn. Repo chưa có commit nào → cho qua (init)."""
    rx = branch_regex(root, config)
    if not rx:
        return
    m = BRANCH_NEW.search(cmd)
    name = m.group(1) if m else (current_branch(root) if commit and has_commits(root) else "")
    if not name or rx.match(name):
        return
    pat = c.get(config, "git.branch_pattern", BRANCH_PATTERN)
    types = c.get(config, "git.branch_types", BRANCH_TYPES) or ["feat"]
    example = (str(pat).replace("{owner}", c.owner_code(root).lower())
               .replace("{type}", str(types[0])).replace("{name}", "TASK-001-login"))
    c.deny(f"[sdlc-builder] Nhánh `{name}` không theo git.branch_pattern `{pat}` "
           f"(type: {', '.join(map(str, types))}). Ví dụ: `git switch -c {example}`"
           + (" rồi commit trên nhánh đó." if not m else "."))


def check_commit(root, inp, config, tool, tin):
    cmd = tin.get("command", "") if tool == "Bash" else ""
    if not cmd:
        return
    commit = bool(GIT_COMMIT.search(cmd))
    if commit and c.agent_name(inp):
        c.deny("[sdlc-builder] Agent không commit — command ở phiên chính commit theo git.* sau khi task qua kiểm tra.")
    check_branch(root, config, cmd, commit)
    if not commit:
        return
    subj = commit_subject(cmd)
    if c.get(config, "git.commit_style", "conventional") == "conventional" and subj is not None \
            and not CONVENTIONAL.match(subj):
        c.deny(f"[sdlc-builder] Message `{subj[:80]}` không theo git.commit_style: conventional "
               "— `<feat|fix|docs|refactor|test|chore|...>(phạm vi): mô tả`.")
    if not c.get(config, "git.auto_commit", False):
        c.deny("[sdlc-builder] git.auto_commit: false — commit cần người dùng xác nhận.", "ask")


# ---------- 11. lệnh khó hoàn tác ----------

DESTRUCTIVE = [re.compile(p, re.I) for p in (
    r"(?:^|[\s;&|(])rm\s+(?:-\w+\s+)*-\w*[rRf]",
    r"\bgit\s+(?:reset\s+--hard|clean\s+-\w*f|checkout\s+--\s|restore\s+(?!--staged))",
    r"\bgit\s+push\b[^;&|]*\s(?:--force\S*|-f)(?:\s|$)",
    r"\b(?:drop\s+(?:table|database|schema)|truncate\s+table)\b",
    r"\bmigrate\b|\balembic\s+(?:upgrade|downgrade)\b",
)]


def check_confirm(config, tool, tin):
    cmd = tin.get("command", "") if tool == "Bash" else ""
    if cmd and c.get(config, "safety.require_confirmation", True) and any(r.search(cmd) for r in DESTRUCTIVE):
        c.deny(f"[sdlc-builder] Lệnh khó hoàn tác (safety.require_confirmation): `{cmd[:160]}`", "ask")


# ---------- 12. số file một task ----------

def check_max_files(root, inp, config, tool, tin):
    limit = int(c.get(config, "safety.max_files_per_task", 20) or 0)
    target = tin.get("file_path") or tin.get("notebook_path")
    aid = str(inp.get("agent_id") or "")
    if not limit or tool not in EDIT_TOOLS or not target or not aid or c.agent_name(inp) != "implementer":
        return
    path = c.rel(root, target)

    def fn(d):
        files = d.setdefault(aid, [])
        if path in files:
            return None
        if len(files) >= limit:
            return len(files)
        files.append(path)

    n = c.update_json(root, "task-files.json", fn)
    if n:
        c.deny(f"[sdlc-builder] Task đã sửa {n} file (safety.max_files_per_task: {limit}) — dừng, "
               "kết thúc với trạng thái `blocked` kèm đề xuất chia task nhỏ hơn.")


def main():
    inp = c.read_input()
    root = c.project_dir(inp)
    if not os.path.exists(c.sdlc_path(root, "profile.yaml")):
        return
    profile, config, _ = c.load_project(root)
    tool, tin = inp.get("tool_name", ""), inp.get("tool_input") or {}
    if c.hook_enabled(config, "control_guard"):
        check_control(root, inp, config, tool, tin)
    if c.hook_enabled(config, "baseline_lock"):
        check_baseline(root, profile, config, tool, tin)
    if c.hook_enabled(config, "readonly_agents"):
        check_readonly(inp, tool, tin)
    if c.hook_enabled(config, "secret_guard"):
        check_secrets(config, tool, tin)
    if c.hook_enabled(config, "branch_guard"):
        check_push(root, config, tool, tin)
    if c.hook_enabled(config, "git_guard"):
        check_commit(root, inp, config, tool, tin)
    check_confirm(config, tool, tin)
    check_max_files(root, inp, config, tool, tin)
    if c.hook_enabled(config, "agent_guard"):
        check_agent(root, inp, config, tool, tin)  # cuối cùng: có thể allow kèm input đã sửa


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception:  # hook lỗi không được chặn công việc
        sys.exit(0)
