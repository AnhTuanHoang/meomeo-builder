"""PostToolUse — hook 8b: tool sửa file điều khiển .sdlc/ đã chạy (người dùng đã đồng ý ở hộp thoại xin phép)
→ thêm dòng `approve-confirmed` vào .sdlc/history.log: ai (git user), lúc nào, thay đổi gì. Bằng chứng cho approved_by.
Bash: so hash tài liệu đang khóa với lúc trước lệnh (pre_tool_use.py lưu) — bắt cả file bị sửa bằng script, công cụ format."""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sdlc_common as c  # noqa: E402

APPROVE_MARK = "approve-confirmed"


def check_locked(root, inp):
    import pre_tool_use as pre
    tid, name = inp.get("tool_use_id"), "locked-hashes.json"
    if not tid or inp.get("tool_name") != "Bash" or not os.path.exists(c.sdlc_path(root, "state", name)):
        return
    old = c.update_json(root, name, lambda d: d.pop(tid, None))
    if not old:
        return
    profile = c.load_project(root)[0]
    now, locks = pre.locked_hashes(root, profile), pre.load_locks(root)
    bad = sorted(p for p, h in old["files"].items() if now.get(p) != h and pre.lock_entry(root, profile, p, locks))
    if not bad:
        return
    cmd = str((inp.get("tool_input") or {}).get("command", ""))
    c.append_run(root, {"time": time.strftime("%Y-%m-%dT%H:%M:%S"), "hook": "baseline", "files": bad, "command": cmd[:200],
                        "agent": c.agent_name(inp) or "main"})
    text = (f"[sdlc-builder] Lệnh vừa chạy đã đổi tài liệu ĐÃ DUYỆT: {', '.join(bad[:10])}. Báo người dùng ngay, xem `git diff`, "
            "đề xuất khôi phục (git restore, cần người dùng đồng ý) hoặc tạo CR. Không làm tiếp dựa trên nội dung đã đổi.")
    if inp.get("hook_event_name") == "PostToolUseFailure":
        c.add_context("PostToolUseFailure", text)
    c.emit({"decision": "block", "reason": text})


def main():
    inp = c.read_input()
    root = c.project_dir(inp)
    record_approval(root, inp)
    check_locked(root, inp)


def record_approval(root, inp):
    path = c.sdlc_path(root, "state", "pending-approval.json")
    tid = inp.get("tool_use_id")
    if not tid or inp.get("hook_event_name") == "PostToolUseFailure" or not os.path.exists(path):
        return
    try:
        data = json.load(open(path, encoding="utf-8"))
    except (OSError, ValueError):
        return
    item = data.pop(tid, None)
    if not isinstance(item, dict):
        return
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    what = " ".join(str(item.get("what", "")).split()).replace("|", "/")
    line = f"{time.strftime('%Y-%m-%dT%H:%M')} | {c.tester_slug(root)} | {APPROVE_MARK} | .sdlc/{item.get('file')} | {what}\n"
    with open(c.sdlc_path(root, "history.log"), "a", encoding="utf-8") as f:
        f.write(line)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        c.log_hook_error()
        sys.exit(0)
