"""SessionStart (hook 4) và SubagentStart (hook 3): chèn context ngắn.
Dùng: context.py session | context.py subagent"""
import json
import os
import re
import sys
import time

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
    lines += cleanup_warnings(root, config)
    lines += hook_warnings(root)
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


# Khóa config chỉ agent làm được (nội dung, không cưỡng chế bằng hook) — hook chèn giá trị thật, không phụ thuộc
# command có chép vào prompt hay không. Khóa cưỡng chế bằng hook / gate_check không cần ở đây.
AGENT_CONFIG = {
    "implementer": ["implement.test_first", "safety.max_files_per_task", "packs.dir", "packs.use_skills"],
    "qa-engineer": ["test.strategy", "test.techniques", "test.ui_tool", "test.mutation.enabled", "test.fuzz.enabled",
                    "formal.tla.enabled", "packs.dir", "packs.use_skills"],
    "tester": ["test.result_format", "test.evidence", "test.evidence_dir", "test.personal_results",
               "test.mutation.enabled", "test.mutation.scope", "test.mutation.threshold",
               "test.fuzz.enabled", "test.fuzz.time_budget", "test.ui_tool"],
    "reviewer": ["review.block_on", "review.require_repro", "review.perspectives.plan", "review.perspectives.design",
                 "review.perspectives.qa", "review.perspectives.code", "packs.dir", "packs.use_skills"],
    "designer": ["formal.tla.enabled", "formal.tla.confirm"],
}
DEFAULTS = os.path.join(c.PLUGIN_ROOT, "skills", "init", "config.template.yaml")


def config_lines(config, agent):
    keys = AGENT_CONFIG.get(agent)
    if not keys:
        return []
    base = c.load_yaml(DEFAULTS)
    val = lambda k: c.get(config, k, c.get(base, k))  # noqa: E731 — thiếu khóa → mặc định của template
    return ["- Cấu hình bắt buộc theo (.sdlc/config.yaml): " + ", ".join(f"{k}={val(k)}" for k in keys) + "."]


CLEANUP = (("cleanup.state.max_lines", 200, ".sdlc/state.yaml", "chuyển task done cũ sang .sdlc/archive/"),
           ("cleanup.history.max_lines", 1000, ".sdlc/history.log",
            "sau khi merge vào nhánh chính, dời dòng trước `version close` gần nhất sang .sdlc/archive/<phiên bản>/history.log"),
           ("cleanup.session_log.max_lines", 500, ".sdlc/state/runs.log", "chuyển dòng cũ sang state/runs-<ngày>.log"),
           ("cleanup.claude_md.max_lines", 100, "CLAUDE.md", "rút gọn"))


def hook_warnings(root, days=7):
    """Lỗi hook và tài liệu khóa bị đổi qua Bash trong `days` ngày qua (runs.log)."""
    since, seen = time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(time.time() - days * 86400)), {"error": [], "baseline": []}
    try:
        with open(c.sdlc_path(root, "state", "runs.log"), encoding="utf-8") as f:
            for line in f:
                if '"hook": "error"' in line or '"hook": "baseline"' in line:
                    try:
                        r = json.loads(line)
                    except ValueError:
                        continue
                    if r.get("hook") in seen and str(r.get("time")) >= since:
                        seen[r["hook"]].append(r)
    except OSError:
        return []
    e, b = seen["error"], seen["baseline"]
    return ([f"⚠ Hook lỗi {len(e)} lần trong {days} ngày (kiểm tra bị bỏ qua); gần nhất: {e[-1].get('script')}: {e[-1].get('error')} "
             "→ .sdlc/state/runs.log."] if e else []) + (
        [f"⚠ Tài liệu đã duyệt bị đổi qua Bash {len(b)} lần trong {days} ngày; gần nhất: {', '.join(b[-1].get('files') or [])[:200]} "
         "→ xem git diff, khôi phục hoặc tạo CR."] if b else [])


def cleanup_warnings(root, config):
    out = []
    for key, default, path, fix in CLEANUP:
        try:
            n = sum(1 for _ in open(os.path.join(root, path), encoding="utf-8", errors="ignore"))
        except OSError:
            continue
        limit = int(c.get(config, key, default) or 0)
        if limit and n > limit:
            out.append(f"⚠ {path} {n} dòng > {key}={limit} → {fix}.")
    return out


def subagent(root, profile, config, state, agent=""):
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
    lines += config_lines(config, agent)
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
        subagent(root, profile, config, state, c.agent_name(inp))


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception:
        c.log_hook_error()
        sys.exit(0)
