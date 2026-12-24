"""Kiểm mô hình TLA+ của thiết kế chi tiết — bước model-check của /sdlc-builder:design detail.

    python3 tla_check.py <file.tla | thư mục models/> [--root .]

Mỗi <stem>.tla cần <stem>.cfg (CONSTANTS nhỏ = phạm vi kiểm, INVARIANT = luật INV-xxx).
Tuỳ chọn <stem>.reach.cfg: INVARIANT dạng `~(trạng thái quan trọng)` — PHẢI bị vi phạm (chứng minh trạng thái
đạt được, mô hình không rỗng); invariant nào vẫn đúng → mô hình không bao giờ tới trạng thái đó.

Runner (config formal.tla.runner):
  statechart — skill statechart của pstack: mỗi luật vỡ có đường lỗi ngắn nhất riêng, report.md + chart.mmd (Mermaid)
  tlc        — tla2tools.jar: chạy TLC riêng cho từng invariant để có counterexample của mọi luật vỡ
  auto       — statechart nếu tìm thấy, không thì tlc

Ghi cạnh spec: <stem>.result.json (kết quả + sha256 của .tla/.cfg để gate biết kết quả còn khớp mô hình),
<stem>.report.md (+ <stem>.chart.mmd với statechart; <stem>.tlc.out với tlc).
Tuỳ chọn <stem>.view.ts: view của statechart (state / step / title) → sơ đồ bằng câu thường thay vì giá trị TLA+.
Exit: 0 pass · 1 có luật vỡ / reach không đạt / luật chưa kiểm · 2 lỗi (thiếu runner, thiếu .cfg, TLC lỗi).
"""
import glob
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sdlc_common as c  # noqa: E402

KEYWORDS = {"CONSTANT", "CONSTANTS", "INIT", "NEXT", "SPECIFICATION", "INVARIANT", "INVARIANTS", "PROPERTY",
            "PROPERTIES", "CONSTRAINT", "CONSTRAINTS", "ACTION_CONSTRAINT", "ACTION_CONSTRAINTS", "SYMMETRY",
            "VIEW", "CHECK_DEADLOCK", "POSTCONDITION", "ALIAS"}
STATECHART_GLOB = "~/.claude/plugins/cache/*/pstack/*/skills/statechart/scripts/statechart"


# ---------- cfg ----------

def cfg_tokens(text):
    text = re.sub(r"\(\*.*?\*\)", " ", text, flags=re.S)
    text = re.sub(r"\\\*[^\n]*", " ", text)
    return text.split()


def cfg_invariants(text):
    names, on = [], False
    for t in cfg_tokens(text):
        if t in KEYWORDS:
            on = t in ("INVARIANT", "INVARIANTS")
        elif on:
            names.append(t)
    return names


def cfg_only(text, inv):
    """cfg giữ mọi mục khác, chỉ một INVARIANT `inv` (TLC đọc cfg không phụ thuộc xuống dòng)."""
    out, on = [], False
    for t in cfg_tokens(text):
        if t in KEYWORDS:
            on = t in ("INVARIANT", "INVARIANTS")
            if on:
                continue
        if not on:
            out.append(t)
    return " ".join(out + ["INVARIANT", inv]) + "\n"


# ---------- runner ----------

def _ver(path):
    m = re.search(r"/pstack/([\d.]+)/", path)
    return tuple(int(x) for x in m.group(1).split(".") if x) if m else ()


def find_statechart(configured=""):
    if configured:
        p = os.path.expanduser(configured)
        return p if os.access(p, os.X_OK) else None
    hits = [p for p in glob.glob(os.path.expanduser(STATECHART_GLOB)) if os.access(p, os.X_OK)]
    return max(hits, key=_ver) if hits else None


def find_tlc(configured=""):
    """→ lệnh TLC dạng list, hoặc None."""
    jar = os.path.expanduser(configured or os.environ.get("TLA2TOOLS_JAR", ""))
    if jar and os.path.isfile(jar) and shutil.which("java"):
        return ["java", "-XX:+UseParallelGC", "-cp", jar, "tlc2.TLC"]
    if shutil.which("tlc"):
        return ["tlc"]
    return None


def resolve_runner(config):
    want = c.get(config, "formal.tla.runner", "auto")
    sc = find_statechart(c.get(config, "formal.tla.statechart", "")) if want in ("auto", "statechart") else None
    if sc:
        return "statechart", [sc]
    tlc = find_tlc(c.get(config, "formal.tla.tla2tools", "")) if want in ("auto", "tlc") else None
    if tlc:
        return "tlc", tlc
    return None, None


# ---------- chạy ----------

def parse_statechart_report(text):
    broken = re.findall(r"^## (\S+) breaks$", text, re.M)

    def names(head):
        m = re.search(rf"^## {head}\n(.+)$", text, re.M)
        return [x.strip() for x in m.group(1).split(",")] if m else []
    return {"broken": broken, "holds": names("Rules that hold"), "not_checked": names("Rules not checked")}


def run_statechart(cmd, spec, cfg, timeout):
    """→ (kết quả, report.md, chart.mmd | None). Có <stem>.view.ts / .view.js → --view (nhãn câu thường cho sơ đồ)."""
    tmp = tempfile.mkdtemp(prefix="sdlc-tla-")
    out = os.path.join(tmp, "out")  # statechart cần --out mới / rỗng
    try:
        view = next((v for v in (os.path.splitext(spec)[0] + e for e in (".view.ts", ".view.js")) if os.path.isfile(v)), None)
        p = subprocess.run(cmd + [spec, "--config", cfg, "--out", out] + (["--view", view] if view else []),
                           capture_output=True, text=True, timeout=timeout)
        rep = os.path.join(out, "report.md")
        if p.returncode not in (0, 1) or not os.path.isfile(rep):
            raise RuntimeError(f"statechart exit {p.returncode}: {(p.stderr or p.stdout).strip()[-2000:]}")
        report = open(rep, encoding="utf-8").read()
        chart = os.path.join(out, "chart.mmd")
        return parse_statechart_report(report), report, (open(chart, encoding="utf-8").read()
                                                        if os.path.isfile(chart) else None)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def run_tlc_one(cmd, spec, cfg_text, inv, timeout):
    """TLC với đúng một invariant → (vỡ?, output)."""
    tmp = tempfile.mkdtemp(prefix="sdlc-tlc-")
    try:
        cfg = os.path.join(tmp, "one.cfg")
        with open(cfg, "w", encoding="utf-8") as f:
            f.write(cfg_only(cfg_text, inv))
        p = subprocess.run(cmd + ["-config", cfg, "-workers", "auto", "-metadir", os.path.join(tmp, "meta"),
                                  os.path.basename(spec)],
                           cwd=os.path.dirname(os.path.abspath(spec)), capture_output=True, text=True, timeout=timeout)
        out = p.stdout + p.stderr
        if re.search(rf"Invariant {re.escape(inv)} is violated", out):
            return True, out
        if "No error has been found" in out:
            return False, out
        raise RuntimeError(f"TLC ({inv}) exit {p.returncode}: {out.strip()[-2000:]}")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def run_tlc(cmd, spec, cfg, timeout):
    text = open(cfg, encoding="utf-8").read()
    res, log, report = {"broken": [], "holds": [], "not_checked": []}, [], [f"# {os.path.basename(spec)} (TLC)"]
    for inv in cfg_invariants(text):
        broken, out = run_tlc_one(cmd, spec, text, inv, timeout)
        res["broken" if broken else "holds"].append(inv)
        log.append(f"===== {inv} =====\n{out}")
        if broken:  # counterexample: phần "State 1: ... State n:" của TLC
            m = re.search(r"(Error: Invariant .*?)(?:\n\d+ states generated|\Z)", out, re.S)
            report += ["", f"## {inv} breaks", "```", (m.group(1) if m else out).strip(), "```"]
    if res["holds"]:
        report += ["", "## Rules that hold", ", ".join(res["holds"])]
    return res, "\n".join(report) + "\n", "\n".join(log)


def sha(*paths):
    h = hashlib.sha256()
    for p in paths:
        if p and os.path.isfile(p):
            h.update(open(p, "rb").read())
    return h.hexdigest()


def check(spec, config):
    stem = os.path.splitext(spec)[0]
    cfg, reach = stem + ".cfg", stem + ".reach.cfg"
    reach = reach if os.path.isfile(reach) else None
    if not os.path.isfile(cfg):
        raise RuntimeError(f"thiếu {os.path.basename(cfg)} cạnh {os.path.basename(spec)}")
    name, cmd = resolve_runner(config)
    if not name:
        raise RuntimeError("không tìm thấy runner TLA+: cài pstack (skill statechart, cần Node ≥ 22.18 + mise) "
                           "hoặc đặt formal.tla.tla2tools / env TLA2TOOLS_JAR (cần java) / `tlc` trong PATH")
    timeout = int(c.get(config, "formal.tla.timeout_seconds", 600))
    if name == "statechart":
        res, report, chart = run_statechart(cmd, spec, cfg, timeout)
        extra = {".chart.mmd": chart}
    else:
        res, report, log = run_tlc(cmd, spec, cfg, timeout)
        extra = {".tlc.out": log}
    result = {"spec": os.path.basename(spec), "runner": name, **res}
    if reach:
        rr = (run_statechart(cmd, spec, reach, timeout)[0] if name == "statechart"
              else run_tlc(cmd, spec, reach, timeout)[0])
        # invariant của reach.cfg phải VỠ; còn đúng / chưa kiểm → trạng thái đó không đạt được
        result["unreachable"] = [x for x in cfg_invariants(open(reach, encoding="utf-8").read())
                                 if x not in rr["broken"]]
    result["sha256"] = sha(spec, cfg, reach)
    result["ok"] = not (res["broken"] or res["not_checked"] or result.get("unreachable"))
    with open(stem + ".report.md", "w", encoding="utf-8") as f:
        f.write(report)
    for ext, body in extra.items():
        if body:
            with open(stem + ext, "w", encoding="utf-8") as f:
                f.write(body)
    with open(stem + ".result.json", "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    return result


def main(argv):
    args = [a for a in argv if not a.startswith("--")]
    root = argv[argv.index("--root") + 1] if "--root" in argv else "."
    if "--root" in argv:
        args.remove(root)
    if not args:
        print(__doc__)
        return 2
    config = c.load_yaml(os.path.join(root, ".sdlc", "config.yaml")) or {}
    specs = []
    for a in args:
        specs += sorted(glob.glob(os.path.join(a, "*.tla"))) if os.path.isdir(a) else [a]
    if not specs:
        print(json.dumps({"error": "không có file .tla"}, ensure_ascii=False))
        return 2
    results, code = [], 0
    for s in specs:
        try:
            r = check(s, config)
            code = max(code, 0 if r["ok"] else 1)
        except (RuntimeError, OSError, subprocess.TimeoutExpired) as e:
            r, code = {"spec": os.path.basename(s), "error": str(e)}, 2
        results.append(r)
    print(json.dumps(results, ensure_ascii=False, indent=2))
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
