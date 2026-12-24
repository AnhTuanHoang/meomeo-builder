"""SessionStart (hook 4) và SubagentStart (hook 3): chèn context ngắn.
Dùng: context.py session | context.py subagent"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sdlc_common as c  # noqa: E402


def count_questions(root, profile):
    counts = {"open": 0, "deferred": 0}
    for path in c.question_files(root, profile):
        with open(path, encoding="utf-8") as f:
            for line in f:
                if not re.match(rf"\|\s*{c.Q_ID}\b", line):
                    continue
                cells = [x.strip().lower() for x in line.strip().strip("|").split("|")]
                for k in counts:
                    if k in cells:
                        counts[k] += 1
    return counts


def session(root, profile, config, state):
    phase = c.get(state, "current_phase", "?")
    status = c.get(state, f"phases.{phase}.status", "not-started")
    line1 = (f"[sdlc-builder] {c.get(profile, 'methodology', '?')} / {c.get(profile, 'project_type', '?')}"
             f" — pha hiện tại: {phase} ({status})")
    inc = c.current_increment(root, state)
    if inc:
        line1 += f" · increment {inc}"
    q = count_questions(root, profile)
    lines = [line1,
             f"Câu hỏi: {q['open']} open, {q['deferred']} deferred (docs/questions/).",
             "Quy trình đầy đủ: /sdlc-builder:status flow · bước tiếp: /sdlc-builder:status. "
             "Cấu hình: .sdlc/profile.yaml, .sdlc/config.yaml; trạng thái: .sdlc/state.yaml (chỉ command ghi).",
             f"Conversation language (i18n.language): {c.get(config, 'i18n.language', 'vi')} — ask questions, "
             "describe options and report in this language."]
    dup = c.duplicate_ids(root)
    if dup:
        lines.append(f"⚠ ID trùng (có thể do merge nhánh song song): {', '.join(dup)} — "
                     "đổi số mục mới hơn, sửa link (xem sdlc-core/state.md; memory: /sdlc-builder:memory merge).")
    c.add_context("SessionStart", "\n".join(lines))


PAT_HEAD = re.compile(r"^#{2,}\s+(PAT-[A-Z0-9-]*\d+):\s*(.+?)\s*$")
MAX_PATTERNS = 20  # ponytail: chỉ tiêu đề, tối đa N mục — dự án lớn hơn thì lọc theo pha / thẻ


def active_patterns(root):
    """[(ID, tiêu đề)] của mục patterns.md còn active (bỏ superseded / merged)."""
    try:
        lines = open(c.sdlc_path(root, "memory", "patterns.md"), encoding="utf-8").read().splitlines()
    except OSError:
        return []
    out, cur = [], None
    for line in lines:
        m = PAT_HEAD.match(line)
        if m:
            cur = [m.group(1), m.group(2), True]
            out.append(cur)
        elif cur and re.match(r"\s*-\s*(?:Trạng thái|Status|状態):\s*(superseded|merged)", line, re.I):
            cur[2] = False
    return [(i, t) for i, t, ok in out if ok][-MAX_PATTERNS:]


def subagent(root, profile, config, state):
    ids = c.get(profile, "ids", {}) or {}
    flat = []
    for k, v in ids.items():
        if isinstance(v, dict):
            flat += [f"{k}.{kk}={vv}" for kk, vv in v.items()]
        else:
            flat.append(f"{k}={v}")
    plugin_root = os.environ.get("CLAUDE_PLUGIN_ROOT", "")
    docs = c.get(profile, "paths.docs", "docs")
    lines = [
        "[sdlc-builder] Quy ước dự án — áp dụng khi viết tài liệu / code:",
        f"- Methodology {c.get(profile, 'methodology', '?')}, loại {c.get(profile, 'project_type', '?')}, "
        f"ngôn ngữ tài liệu: {c.get(profile, 'docs_lang', 'vi')}. Pha: {c.get(state, 'current_phase', '?')}"
        + (f", increment {c.current_increment(root, state)}" if c.current_increment(root, state) else "") + ".",
        f"- ID: {', '.join(flat) or 'xem .sdlc/profile.yaml ids'} ({{n:03}} = 3 chữ số; {{owner}} = {c.owner_code(root)}; "
        "số tiếp = lớn nhất hiện có **cùng tiền tố + owner** + 1).",
        f"- Câu hỏi chưa rõ → thêm dòng `open` cuối bảng {docs}/questions/{c.owner_code(root)}.md (file của người dùng này), "
        f"tại chỗ ghi `(chờ Q-xxx)`; ID tiếp theo: {c.next_question_id(root, profile)} (các câu sau +1); không tự giả định.",
        "- Message chỉ định nghĩa ở message-list.md, quyền chỉ ở permission-matrix.md — nơi khác tham chiếu ID.",
        "- Không ghi .sdlc/state.yaml, .sdlc/locks.json; không sửa tài liệu đã duyệt (hook sẽ chặn).",
        f"- Template: .sdlc/templates/ (ưu tiên) rồi {plugin_root}/templates/ — giữ cấu trúc mục, điền rồi xoá comment hướng dẫn.",
        f"- Kết quả Unit test ghi vào {c.get(profile, 'paths.test_design', 'test-design')}/test-results/{c.tester_slug(root)}/ "
        "(thư mục cá nhân, thêm dòng mới mỗi lần chạy) — KHÔNG điền vào test spec chung test-cases/UT-*.md.",
        "- Khi kết thúc, hook health check có thể chặn và trả log lỗi: sửa nguyên nhân gốc rồi kết thúc lại.",
    ]
    pats = active_patterns(root)
    if pats:
        lines.append("- Bài học / pattern của dự án (.sdlc/memory/patterns.md — đọc mục liên quan trước khi làm): "
                     + "; ".join(f"{i} {t}" for i, t in pats))
    c.add_context("SubagentStart", "\n".join(lines))


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "session"
    inp = c.read_input()
    root = c.project_dir(inp)
    if not os.path.exists(c.sdlc_path(root, "profile.yaml")):
        return
    profile, config, state = c.load_project(root)
    if mode == "session" and c.hook_enabled(config, "session_context"):
        session(root, profile, config, state)
    elif mode == "subagent" and c.hook_enabled(config, "subagent_context") and c.is_plugin_agent(inp):
        subagent(root, profile, config, state)


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception:
        sys.exit(0)
