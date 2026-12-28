"""UserPromptSubmit — ghi mọi prompt của người dùng vào .sdlc/state/runs.log (cá nhân, không commit).
Lệnh plugin → `cmd` + `args`; prompt khác → `cmd: null` + `text` (cắt ngắn). Không chặn, không thêm context."""
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sdlc_common as c  # noqa: E402

CMD = re.compile(rf"^\s*/{c.PLUGIN}:([\w-]+)\s*(.*)", re.S)
TEXT_MAX = 120  # ponytail: chỉ giữ đầu prompt — đủ để biết làm gì, hạn chế lưu bí mật lỡ dán vào


def main():
    inp = c.read_input()
    root = c.project_dir(inp)
    if not os.path.exists(c.sdlc_path(root, "profile.yaml")):
        return
    _, config, _ = c.load_project(root)
    if not c.hook_enabled(config, "prompt_log"):
        return
    prompt = str(inp.get("prompt") or "")
    m = CMD.match(prompt)
    entry = {"time": time.strftime("%Y-%m-%dT%H:%M:%S"), "hook": "prompt", "session": inp.get("session_id")}
    if m:
        entry.update(cmd=m.group(1), args=" ".join(m.group(2).split())[:TEXT_MAX])
    else:
        entry.update(cmd=None, text=" ".join(prompt.split())[:TEXT_MAX], chars=len(prompt))
    c.append_run(root, entry)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        c.log_hook_error()
        sys.exit(0)
