"""Tiện ích dùng chung cho hook của sdlc-builder. Chỉ dùng thư viện chuẩn (PyYAML nếu có)."""
import glob
import json
import os
import re
import sys

PLUGIN = "sdlc-builder"


def read_input():
    """Đọc JSON hook gửi qua stdin; lỗi → {} (hook không được làm hỏng phiên)."""
    try:
        data = sys.stdin.read()
        return json.loads(data.lstrip("﻿")) if data.strip() else {}
    except (ValueError, OSError):
        return {}


def project_dir(inp=None):
    return os.environ.get("CLAUDE_PROJECT_DIR") or (inp or {}).get("cwd") or os.getcwd()


def sdlc_path(root, *parts):
    return os.path.join(root, ".sdlc", *parts)


def agent_name(inp):
    """'sdlc-builder:reviewer' → 'reviewer'. Không phải subagent → ''."""
    return str(inp.get("agent_type") or "").split(":")[-1].strip().lower()


def is_plugin_agent(inp):
    t = str(inp.get("agent_type") or "")
    return t.startswith(PLUGIN + ":") or agent_name(inp) in AGENTS


AGENTS = {
    "codebase-analyst", "requirements-analyst", "designer", "qa-engineer",
    "implementer", "tester", "reviewer", "release-manager", "advisor",
}


# ---------- YAML ----------

def _scalar(v):
    v = v.strip()
    if v.startswith("[") and v.endswith("]"):
        inner = v[1:-1].strip()
        return [_scalar(x) for x in inner.split(",")] if inner else []
    if v.startswith("{") and v.endswith("}"):
        return {}
    if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
        return v[1:-1]
    low = v.lower()
    if low in ("true", "yes"):
        return True
    if low in ("false", "no"):
        return False
    if low in ("", "null", "~"):
        return None
    if re.fullmatch(r"-?\d+", v):
        return int(v)
    return v


def _strip_comment(line):
    out, quote = [], None
    for i, ch in enumerate(line):
        if quote:
            if ch == quote:
                quote = None
        elif ch in "\"'":
            quote = ch
        elif ch == "#" and (i == 0 or line[i - 1] in " \t"):
            break
        out.append(ch)
    return "".join(out).rstrip()


def _mini_yaml(text):
    """YAML tối giản cho profile/config/state do plugin sinh: map lồng nhau, scalar, list inline.
    ponytail: không hỗ trợ list dạng '- item' nhiều dòng, anchor, chuỗi nhiều dòng — dùng PyYAML nếu có."""
    root, stack = {}, [(-1, None)]
    stack[0] = (-1, root)
    for raw in text.splitlines():
        line = _strip_comment(raw)
        if not line.strip() or line.lstrip().startswith("- "):
            continue
        indent = len(line) - len(line.lstrip())
        m = re.match(r"\s*([^:]+?):(\s+(.*))?$", line)
        if not m:
            continue
        key, val = m.group(1).strip().strip("\"'"), m.group(3)
        while stack and stack[-1][0] >= indent:
            stack.pop()
        parent = stack[-1][1]
        if not isinstance(parent, dict):
            continue
        if val is None or val.strip() == "":
            parent[key] = {}
            stack.append((indent, parent[key]))
        else:
            parent[key] = _scalar(val)
    return root


def load_yaml(path):
    try:
        with open(path, encoding="utf-8") as f:
            text = f.read()
    except OSError:
        return {}
    return parse_yaml(text)


def parse_yaml(text):
    try:
        import yaml  # type: ignore
        data = yaml.safe_load(text)
        return data if isinstance(data, dict) else {}
    except ImportError:
        return _mini_yaml(text)
    except Exception:  # YAML hỏng → thử bộ đọc tối giản
        return _mini_yaml(text)


def get(d, dotted, default=None):
    cur = d
    for k in dotted.split("."):
        if not isinstance(cur, dict) or k not in cur:
            return default
        cur = cur[k]
    return default if cur is None else cur


def load_project(root):
    return (load_yaml(sdlc_path(root, "profile.yaml")),
            load_yaml(sdlc_path(root, "config.yaml")),
            load_yaml(sdlc_path(root, "state.yaml")))


def all_tasks(root, state):
    """[(task, archived)]: task trong state.yaml + task đã dời sang .sdlc/archive/**/state*.yaml; trùng ID → bản trong state.yaml.
    Chỉ để truy vết; kiểm trạng thái task thì đọc thẳng state."""
    old = sorted(glob.glob(os.path.join(glob.escape(sdlc_path(root, "archive")), "**", "state*.yaml"), recursive=True), reverse=True)
    out, seen = [], set()
    for src, archived in [(state, False)] + [(load_yaml(p), True) for p in old]:
        for t in get(src, "tasks", []) or []:
            if isinstance(t, dict) and t.get("id") and str(t["id"]) not in seen:
                seen.add(str(t["id"]))
                out.append((t, archived))
    return out


def current_increment(root, state):
    """Con trỏ cá nhân ở .sdlc/state/local.yaml; dự án cũ còn ghi trong state.yaml."""
    return get(load_yaml(sdlc_path(root, "state", "local.yaml")), "current_increment") or get(state, "current_increment")


def append_run(root, entry):
    """Thêm một dòng JSON vào nhật ký cá nhân .sdlc/state/runs.log."""
    os.makedirs(sdlc_path(root, "state"), exist_ok=True)
    with open(sdlc_path(root, "state", "runs.log"), "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def log_hook_error(inp=None):
    """Hook gặp lỗi bất ngờ → vẫn cho qua, nhưng ghi lại để SessionStart / `status` báo (không im lặng)."""
    import time
    import traceback
    try:
        root = project_dir(inp)
        if os.path.exists(sdlc_path(root, "profile.yaml")):
            append_run(root, {"time": time.strftime("%Y-%m-%dT%H:%M:%S"), "hook": "error",
                              "script": os.path.basename(sys.argv[0]),
                              "error": traceback.format_exc().strip().splitlines()[-1][:300]})
    except Exception:  # noqa: BLE001 — ghi log cũng lỗi thì thôi
        pass


def duplicate_ids(root):
    """ID định nghĩa trùng trong state.yaml (`id: X`) và memory (`## X:`) — thường do merge nhánh song song."""
    found = {}
    sources = [(sdlc_path(root, "state.yaml"), r"\bid:\s*([A-Z][A-Z0-9]*-(?:[A-Z0-9]+-)?\d+)")]
    mem = sdlc_path(root, "memory")
    if os.path.isdir(mem):
        sources += [(os.path.join(mem, n), r"(?m)^#{2,}\s+([A-Z][A-Z0-9]*-(?:[A-Z0-9]+-)?\d+):")
                    for n in sorted(os.listdir(mem)) if n.endswith(".md")]
    for path, pat in sources:
        try:
            text = open(path, encoding="utf-8").read()
        except OSError:
            continue
        for i in re.findall(pat, text):
            found[i] = found.get(i, 0) + 1
    return sorted(i for i, n in found.items() if n > 1)


def update_json(root, name, fn):
    """Đọc - sửa - ghi .sdlc/state/<name> dưới khóa file (hook của agent song song chạy cùng lúc).
    fn(data) sửa data tại chỗ; giá trị fn trả về được trả lại."""
    path = sdlc_path(root, "state", name)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".lock", "w") as lk:
        try:
            import fcntl
            fcntl.flock(lk, fcntl.LOCK_EX)
        except ImportError:  # ponytail: Windows không khóa — hook song song có thể đếm lệch
            pass
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, ValueError):
            data = {}
        data = data if isinstance(data, dict) else {}
        out = fn(data)
        with open(path + ".tmp", "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)
        os.replace(path + ".tmp", path)
        return out


def hook_enabled(config, name, default=True):
    return bool(get(config, "hooks." + name, default))


# ---------- output ----------

def emit(obj):
    sys.stdout.write(json.dumps(obj, ensure_ascii=False))
    sys.exit(0)


def deny(reason, decision="deny"):
    emit({"hookSpecificOutput": {"hookEventName": "PreToolUse",
                                 "permissionDecision": decision,
                                 "permissionDecisionReason": reason}})


def allow_with(tool_input):
    """PreToolUse: chạy tool với input đã sửa (updatedInput thay TOÀN BỘ input)."""
    emit({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "allow",
                                 "updatedInput": tool_input}})


def add_context(event, text):
    emit({"hookSpecificOutput": {"hookEventName": event, "additionalContext": text}})


def tester_slug(root):
    """Người thực hiện test: slug của git user.name (fallback $USER) — 'Hoàng Anh Tuấn' → 'hoang-anh-tuan'."""
    import subprocess
    import unicodedata
    name = ""
    try:
        name = subprocess.run(["git", "config", "user.name"], cwd=root, capture_output=True,
                              text=True, timeout=5).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        pass
    name = name or os.environ.get("USER") or os.environ.get("USERNAME") or "unknown"
    name = name.replace("đ", "d").replace("Đ", "D")
    name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "unknown"


# ---------- câu hỏi: mỗi người một file docs/questions/<MÃ>.md, ID Q-<MÃ>-NNN ----------
# Dự án cũ còn docs/questions.md (ID Q-001) → vẫn được đọc, chỉ không thêm câu mới vào đó.

Q_ID = r"Q-(?:[A-Z0-9]+-)?\d+"


def owner_code(root):
    """Mã người hỏi: `owner` trong .sdlc/state/local.yaml > phần trước @ của git user.email > git user.name."""
    import subprocess
    o = get(load_yaml(sdlc_path(root, "state", "local.yaml")), "owner")
    if not o:
        try:
            o = subprocess.run(["git", "config", "user.email"], cwd=root, capture_output=True,
                               text=True, timeout=5).stdout.strip().split("@")[0]
        except (OSError, subprocess.SubprocessError):
            o = ""
    return re.sub(r"[^A-Z0-9]", "", str(o or tester_slug(root)).upper()) or "ANON"


def question_files(root, profile):
    d = os.path.join(root, get(profile, "paths.docs", "docs"))
    qd = os.path.join(d, "questions")
    names = sorted(os.listdir(qd)) if os.path.isdir(qd) else []
    files = [os.path.join(d, "questions.md")] + [os.path.join(qd, n) for n in names if n.endswith(".md")]
    return [f for f in files if os.path.isfile(f)]


def next_question_id(root, profile):
    """Chỉ đọc file của chính người này nên chạy song song không trùng; kể cả `ID cuối đã cấp` ở đầu file."""
    code = owner_code(root)
    path = os.path.join(root, get(profile, "paths.docs", "docs"), "questions", code + ".md")
    try:
        text = open(path, encoding="utf-8").read()
    except OSError:
        text = ""
    nums = [int(n) for n in re.findall(rf"Q-{code}-(\d+)", text)]
    return f"Q-{code}-{max(nums, default=0) + 1:03d}"


def rel(root, path):
    try:
        p = os.path.relpath(os.path.abspath(os.path.join(root, path)), root)
    except ValueError:
        return path
    return p.replace(os.sep, "/")


# ---------- methodology đã phân giải (luật: skills/sdlc-core/gates.md) ----------

PLUGIN_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _apply_criteria(phases, ec):
    import fnmatch
    for pat, ops in (ec or {}).items():
        for ph in phases:
            if isinstance(ops, dict) and fnmatch.fnmatch(str(ph.get("id")), pat):
                if "replace" in ops:
                    ph["exit_criteria"] = list(ops["replace"] or [])
                ph["exit_criteria"] = list(ph.get("exit_criteria") or []) + list(ops.get("add") or [])


def methodology(root, profile):
    """→ {name, base, traceability, phases (đã bỏ pha skip, exit_criteria đã áp), skipped, skippable}.
    Thứ tự: .sdlc/methodologies/<tên>.yaml (base:) → methodologies/<tên>.yaml của plugin; rồi project-types/<loại>.yaml."""
    import copy
    name = str(get(profile, "methodology", "waterfall"))
    proj = load_yaml(sdlc_path(root, "methodologies", name + ".yaml"))
    plug = os.path.join(PLUGIN_ROOT, "methodologies", "{}.yaml")
    base = proj.get("base") or (name if os.path.isfile(plug.format(name)) else None)
    base_m = load_yaml(plug.format(base)) if base else {}
    m = proj or base_m
    phases = copy.deepcopy(m.get("phases") or base_m.get("phases") or [])
    if not isinstance(phases, list) or not all(isinstance(p, dict) for p in phases):
        raise ValueError(f"không đọc được pha của methodology `{name}` — cần PyYAML (pip install pyyaml)")
    if proj:
        _apply_criteria(phases, proj.get("exit_criteria"))
    pt = load_yaml(os.path.join(PLUGIN_ROOT, "project-types", f'{get(profile, "project_type", "")}.yaml'))
    skip = set(pt.get("skip") or [])
    _apply_criteria(phases, pt.get("exit_criteria"))
    return {"name": name, "base": base, "traceability": m.get("traceability") or base_m.get("traceability"),
            "phases": [p for p in phases if p.get("id") not in skip], "skipped": sorted(skip),
            "skippable": list(pt.get("skippable") or [])}


OVERRIDE_LINE = re.compile(r"\|\s*(?:gate_override|skip)\s*\|\s*([^|\n]*)")


def overridden(root):
    """Pha người dùng cho vượt / bỏ ('qa-unit', 'INC-02/qa-unit'), tính từ vòng (`iteration`) gần nhất trong history.log."""
    try:
        with open(sdlc_path(root, "history.log"), encoding="utf-8") as f:
            text = re.split(r"\|\s*iteration\s*\|", f.read())[-1]
    except OSError:
        return set()
    return {m.strip() for m in OVERRIDE_LINE.findall(text)}


def unmet_requires(root, profile, state, phase, inc=None):
    """Pha phải duyệt trước `phase` mà chưa duyệt → ['design-detail (INC-01)', ...]. Luật increment: gates.md."""
    phases = {p.get("id"): p for p in methodology(root, profile)["phases"]}
    ph = phases.get(phase)
    if ph is None:
        return [f"pha `{phase}` không có trong methodology"]
    incs = {str(x.get("id")): x for x in get(state, "increments", []) or [] if isinstance(x, dict)}
    over = overridden(root)

    def ok(p, i):
        if p in over or f"{i}/{p}" in over:
            return True
        if i:
            return incs[i].get("status") == "approved" or get(incs[i], f"phases.{p}") == "approved"
        d = get(state, f"phases.{p}", {})
        return isinstance(d, dict) and (d.get("status") == "approved" or bool(get(d, "approved.by")))

    loop = bool(ph.get("loop") and incs)
    if loop and inc not in incs:
        return ["chưa rõ increment (current_increment trong .sdlc/state/local.yaml, hoặc ghi INC-xx)"]
    want = []
    for r in ph.get("requires") or []:
        if r in phases:  # không có = pha bị skip → coi như approved
            want += [(r, i) for i in ([inc] if loop else incs)] if phases[r].get("loop") and incs else [(r, None)]
    if loop:
        want += [(phase, str(d)) for d in incs[inc].get("depends_on") or [] if str(d) in incs]
    return [p + (f" ({i})" if i else "") for p, i in want if not ok(p, i)]
