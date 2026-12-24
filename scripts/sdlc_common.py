"""Tiện ích dùng chung cho hook của sdlc-builder. Chỉ dùng thư viện chuẩn (PyYAML nếu có)."""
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


def current_increment(root, state):
    """Con trỏ cá nhân ở .sdlc/state/local.yaml; dự án cũ còn ghi trong state.yaml."""
    return get(load_yaml(sdlc_path(root, "state", "local.yaml")), "current_increment") or get(state, "current_increment")


def append_run(root, entry):
    """Thêm một dòng JSON vào nhật ký cá nhân .sdlc/state/runs.log."""
    os.makedirs(sdlc_path(root, "state"), exist_ok=True)
    with open(sdlc_path(root, "state", "runs.log"), "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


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
