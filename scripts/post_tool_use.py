"""PostToolUse — hook 8b: tool sửa file điều khiển .sdlc/ đã chạy (người dùng đã đồng ý ở hộp thoại xin phép)
→ thêm dòng `approve-confirmed` vào .sdlc/history.log: ai (git user), lúc nào, thay đổi gì. Bằng chứng cho approved_by."""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sdlc_common as c  # noqa: E402

APPROVE_MARK = "approve-confirmed"


def main():
    inp = c.read_input()
    root = c.project_dir(inp)
    path = c.sdlc_path(root, "state", "pending-approval.json")
    tid = inp.get("tool_use_id")
    if not tid or not os.path.exists(path):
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
        sys.exit(0)
