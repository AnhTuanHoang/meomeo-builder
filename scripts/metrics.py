"""Tổng hợp .sdlc/state/runs.log → bảng Markdown (cho /sdlc-builder:status metrics).
Dùng: python3 metrics.py [thư mục dự án] [--since YYYY-MM-DD]"""
import json
import os
import sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sdlc_common as c  # noqa: E402


def load(root, since=""):
    rows = []
    try:
        with open(c.sdlc_path(root, "state", "runs.log"), encoding="utf-8") as f:
            for line in f:
                try:
                    r = json.loads(line)
                except ValueError:
                    continue
                if isinstance(r, dict) and str(r.get("time", "")) >= since:
                    rows.append(r)
    except OSError:
        pass
    return rows


def _dur(s):
    return f"{s // 60}m{s % 60:02d}s" if s is not None else "—"


def _k(n):
    return f"{n / 1000:.1f}k" if n else "—"


def report(rows):
    agents = defaultdict(list)
    cmds = defaultdict(list)
    prompts = defaultdict(int)
    for r in rows:
        if r.get("hook") == "prompt":
            prompts[f"/{c.PLUGIN}:{r['cmd']}" if r.get("cmd") else "(prompt khác)"] += 1
        elif r.get("hook") == "agent":
            agents[r.get("agent") or "?"].append(r)
        elif r.get("cmd"):
            cmds[r["cmd"]].append(r)
    if not agents and not cmds and not prompts:
        return "Chưa có số liệu trong `.sdlc/state/runs.log`."

    out = []
    if agents:
        out += ["## Agent", "",
                "| Agent | Lần chạy | TB thời gian | Token vào / ra | Qua ngay | Qua sau tự sửa | Hết lượt |",
                "|---|---|---|---|---|---|---|"]
        tot = defaultdict(int)
        for name, rs in sorted(agents.items(), key=lambda x: -len(x[1])):
            durs = [r["duration_s"] for r in rs if isinstance(r.get("duration_s"), int)]
            tin = sum(r.get("tokens_in") or 0 for r in rs)
            tout = sum(r.get("tokens_out") or 0 for r in rs)
            checked = [r for r in rs if r.get("health")]
            first = sum(1 for r in checked if r["health"] == "pass" and not r.get("heal"))
            healed = sum(1 for r in checked if r["health"] == "pass" and r.get("heal"))
            exh = sum(1 for r in checked if r["health"] == "exhausted")
            hc = (lambda n: f"{n} ({n * 100 // len(checked)}%)") if checked else (lambda n: "—")
            out.append(f"| {name} | {len(rs)} | {_dur(sum(durs) // len(durs) if durs else None)} | "
                       f"{_k(tin)} / {_k(tout)} | {hc(first)} | {hc(healed)} | {hc(exh)} |")
            for k, v in (("runs", len(rs)), ("dur", sum(durs)), ("tin", tin), ("tout", tout),
                         ("checked", len(checked)), ("first", first)):
                tot[k] += v
        rate = f", qua health check ngay lần đầu {tot['first'] * 100 // tot['checked']}%" if tot["checked"] else ""
        out += ["", f"Tổng: {tot['runs']} lần chạy agent, {_dur(tot['dur'])}, "
                    f"token {_k(tot['tin'])} vào / {_k(tot['tout'])} ra{rate}.", ""]
    if cmds:
        out += ["## Command", "", "| Command | Lần chạy | Kết quả | Vòng tự sửa |", "|---|---|---|---|"]
        for name, rs in sorted(cmds.items(), key=lambda x: -len(x[1])):
            res = defaultdict(int)
            for r in rs:
                res[r.get("result") or "?"] += 1
            out.append(f"| {name} | {len(rs)} | " + ", ".join(f"{k} {v}" for k, v in sorted(res.items()))
                       + f" | {sum(int(r.get('heal') or 0) for r in rs)} |")
    if prompts:
        total = sum(prompts.values())
        out += ["", "## Prompt", "", "| Loại | Số lần | Tỉ lệ |", "|---|---|---|"]
        for name, n in sorted(prompts.items(), key=lambda x: -x[1]):
            out.append(f"| {name} | {n} | {n * 100 // total}% |")
    return "\n".join(out).rstrip()


def main(argv):
    since = ""
    if "--since" in argv:
        i = argv.index("--since")
        since = argv[i + 1] if i + 1 < len(argv) else ""
        argv = argv[:i] + argv[i + 2:]
    root = argv[0] if argv else c.project_dir({})
    print(report(load(root, since)))


if __name__ == "__main__":
    main(sys.argv[1:])
