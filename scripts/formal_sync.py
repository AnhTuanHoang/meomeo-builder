"""Mô hình hình thức có còn khớp code không — ghi phạm vi code mà mô hình bao phủ, phát hiện code / mô hình đổi sau lần đồng bộ.

    python3 formal_sync.py record-task TASK-xxx [--root .]   # sau khi task xong: file code của task → covers của mô hình DD liên kết
    python3 formal_sync.py check [--root .] [--json]          # file trong covers / mô hình đổi từ lần đồng bộ cuối → lệch
    python3 formal_sync.py confirm <model.tla> [--root .]     # sau design model-sync: chụp lại trạng thái hiện tại

Mô hình của DD: `models/<tên file DD>.tla` cạnh file DD (vd docs/03-detail-design/booking.md ↔ models/booking.tla).
Bản ghi: `.sdlc/formal/<stem>.json` = {model, covers: [file], synced: {date, by, model_sha, files: {file: sha256}}}.
Dùng hash nội dung (không cần commit): sửa xong rồi hoàn tác = không lệch.
Exit: 0 không lệch / đã ghi · 1 có lệch · 2 lỗi.
"""
import datetime
import hashlib
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sdlc_common as c  # noqa: E402
import test_scope as ts  # noqa: E402
import trace_check  # noqa: E402


def sha(root, path):
    try:
        with open(os.path.join(root, path), "rb") as f:
            return hashlib.sha256(f.read()).hexdigest()
    except OSError:
        return None  # file đã bị xoá → lệch


def rec_path(root, model):
    return c.sdlc_path(root, "formal", os.path.splitext(os.path.basename(model))[0] + ".json")


def load(root, model):
    try:
        with open(rec_path(root, model), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {"model": model, "covers": [], "synced": {}}


def save(root, rec):
    os.makedirs(c.sdlc_path(root, "formal"), exist_ok=True)
    with open(rec_path(root, rec["model"]), "w", encoding="utf-8") as f:
        json.dump(rec, f, ensure_ascii=False, indent=2)


def snapshot(root, rec):
    rec["covers"] = sorted(set(rec["covers"]))
    rec["synced"] = {"date": datetime.date.today().isoformat(), "by": c.tester_slug(root),
                     "model_sha": sha(root, rec["model"]),
                     "files": {f: sha(root, f) for f in rec["covers"]}}
    save(root, rec)
    return rec


def models_of_task(root, task):
    """Mô hình của các DD mà task liên kết (trực tiếp hoặc qua test case)."""
    g, _, _ = trace_check.build(root)
    out = set()
    for i in [str(x) for x in task.get("links") or []] + sorted(g.closure(str(task.get("id")))):
        if g.kind.get(i) != "DD":
            continue
        for f in g.files.get(i, ()):
            m = os.path.join(os.path.dirname(f), "models", os.path.splitext(os.path.basename(f))[0] + ".tla")
            if os.path.isfile(os.path.join(root, m)):
                out.add(m)
    return sorted(out)


def record_task(root, task_id):
    _, _, state = c.load_project(root)
    task = next((t for t in c.get(state, "tasks", []) or [] if isinstance(t, dict) and t.get("id") == task_id), None)
    if task is None:
        raise ValueError(f"không có {task_id} trong state.tasks")
    code = [f for f in task.get("files") or [] if ts.is_code(f) and not ts.is_test(f)]
    done = []
    for m in models_of_task(root, task):
        rec = load(root, m)
        rec["covers"] += code
        done.append(snapshot(root, rec)["model"])
    return done


def drift(root):
    out = []
    d = c.sdlc_path(root, "formal")
    for n in sorted(os.listdir(d)) if os.path.isdir(d) else []:
        if not n.endswith(".json"):
            continue
        rec = json.load(open(os.path.join(d, n), encoding="utf-8"))
        syn = rec.get("synced") or {}
        files = [f for f, h in (syn.get("files") or {}).items() if sha(root, f) != h]
        model = sha(root, rec["model"]) != syn.get("model_sha")
        if files or model:
            out.append({"model": rec["model"], "since": syn.get("date"), "files": files, "model_changed": model})
    return out


def main(argv):
    root = argv[argv.index("--root") + 1] if "--root" in argv else "."
    args = [a for a in argv if not a.startswith("--") and a != root]
    cmd = args[0] if args else "check"
    try:
        if cmd == "record-task" and len(args) > 1:
            done = record_task(root, args[1])
            print(json.dumps({"task": args[1], "models": done}, ensure_ascii=False))
            return 0
        if cmd == "confirm" and len(args) > 1:
            rec = load(root, c.rel(root, args[1]) if os.path.isabs(args[1]) else args[1])
            print(json.dumps(snapshot(root, rec)["synced"], ensure_ascii=False))
            return 0
    except ValueError as e:
        print(f"Lỗi: {e}")
        return 2
    found = drift(root)
    if "--json" in argv:
        print(json.dumps(found, ensure_ascii=False, indent=2))
    else:
        for x in found:
            what = ", ".join(x["files"]) + (" + mô hình" if x["model_changed"] else "")
            print(f"{x['model']}: đổi từ {x['since']} — {what}")
        print("formal: khớp" if not found else "→ /sdlc-builder:design model-sync")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
