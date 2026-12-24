"""Kiểm tra flows/*.yaml: python3 scripts/test_flows.py  (cần PyYAML — flow dùng cú pháp YAML đầy đủ)."""
import glob
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODES = {"required", "optional"}
THEN = {"ask", "stop", "continue"}


def headings(path):
    with open(path, encoding="utf-8") as f:
        return [re.sub(r"^#+\s*", "", l).strip() for l in f if re.match(r"^#{1,4}\s", l)]


def has_heading(path, prefix):
    return any(h.startswith(prefix) for h in headings(path))


def check_uses(u, command, where, errs):
    for item in (u if isinstance(u, list) else [u]):
        item = str(item)
        kind, _, val = item.partition(":")
        if item == "ask":
            continue
        if item.startswith("self#"):
            skill = os.path.join(ROOT, "skills", command, "SKILL.md")
            if not has_heading(skill, item[5:]):
                errs.append(f"{where}: `{item}` — không có mục '{item[5:]}' trong skills/{command}/SKILL.md")
        elif kind == "ref":
            path, _, anchor = val.partition("#")
            full = os.path.join(ROOT, "skills", path)
            if not os.path.isfile(full):
                errs.append(f"{where}: `{item}` — không có file skills/{path}")
            elif anchor and not has_heading(full, anchor):
                errs.append(f"{where}: `{item}` — không có mục '{anchor}' trong skills/{path}")
        elif kind == "agent":
            if not os.path.isfile(os.path.join(ROOT, "agents", val + ".md")):
                errs.append(f"{where}: `{item}` — không có agents/{val}.md")
        elif kind == "command":
            if not os.path.isfile(os.path.join(ROOT, "skills", val.split()[0], "SKILL.md")):
                errs.append(f"{where}: `{item}` — không có command {val.split()[0]}")
        elif kind == "template":
            if not os.path.isfile(os.path.join(ROOT, "templates", val)):
                errs.append(f"{where}: `{item}` — không có templates/{val}")
        elif kind == "script":
            if not os.path.isfile(os.path.join(ROOT, "scripts", val)):
                errs.append(f"{where}: `{item}` — không có scripts/{val}")
        elif kind == "hook":
            continue
        else:
            errs.append(f"{where}: `{item}` — loại khối không hợp lệ")


def check_handler(h, command, where, errs):
    if not isinstance(h, dict):
        errs.append(f"{where}: phải là object")
        return
    if "uses" in h:
        check_uses(h["uses"], command, where, errs)
    if h.get("then", "ask") not in THEN:
        errs.append(f"{where}.then: phải là {sorted(THEN)}")


def check_flow(path, yaml):
    errs = []
    name = os.path.basename(path)
    with open(path, encoding="utf-8") as f:
        flow = yaml.safe_load(f)
    command = flow.get("command")
    if command != name[:-5]:
        errs.append(f"{name}: command '{command}' phải trùng tên file")
    for key in ("description", "steps", "on_success"):
        if key not in flow:
            errs.append(f"{name}: thiếu `{key}`")
    ids = []
    for i, s in enumerate(flow.get("steps") or []):
        sid = s.get("id", f"#{i}")
        where = f"{name}:{sid}"
        ids.append(sid)
        if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", str(sid)):
            errs.append(f"{where}: id phải kebab-case")
        for key in ("say", "uses", "mode"):
            if key not in s:
                errs.append(f"{where}: thiếu `{key}`")
        if s.get("mode") not in MODES:
            errs.append(f"{where}: mode phải là required / optional")
        if "uses" in s:
            check_uses(s["uses"], command, where, errs)
        for h in ("on_fail", "on_error"):
            if h in s:
                check_handler(s[h], command, f"{where}.{h}", errs)
        if "parallel" in s and "loop" not in s:
            errs.append(f"{where}: `parallel` cần `loop`")
    for h in ("on_success", "on_error"):
        if "{{report}}" not in str((flow.get(h) or {}).get("message", "")):
            errs.append(f"{name}: {h}.message phải mở đầu bằng {{{{report}}}} (skills/sdlc-core/report.md)")
    dup = sorted({x for x in ids if ids.count(x) > 1})
    if dup:
        errs.append(f"{name}: id trùng {dup}")
    return errs


def check_methodologies(yaml):
    """Mỗi pha trong methodologies/*.yaml: command tồn tại; command có flow → tham số của pha phải có trong args của flow."""
    errs = []
    for mpath in sorted(glob.glob(os.path.join(ROOT, "methodologies", "*.yaml"))):
        mname = os.path.basename(mpath)
        for ph in yaml.safe_load(open(mpath, encoding="utf-8")).get("phases", []):
            cmd, *arg = str(ph.get("command", "")).split()
            if not os.path.isfile(os.path.join(ROOT, "skills", cmd, "SKILL.md")):
                errs.append(f"{mname}:{ph.get('id')}: command `{cmd}` không tồn tại")
                continue
            fpath = os.path.join(ROOT, "flows", cmd + ".yaml")
            if arg and os.path.isfile(fpath):
                args_text = str(yaml.safe_load(open(fpath, encoding="utf-8")).get("args", {}))
                if arg[0] not in args_text:
                    errs.append(f"{mname}:{ph.get('id')}: `{cmd} {arg[0]}` — flows/{cmd}.yaml không khai báo tham số `{arg[0]}`")
    return errs


def check_project_types(yaml):
    """project-types/*.yaml: pha trong skip / skippable và khóa exit_criteria phải khớp ít nhất một pha của methodology nào đó."""
    import fnmatch
    errs = []
    ids = {ph.get("id") for m in glob.glob(os.path.join(ROOT, "methodologies", "*.yaml"))
           for ph in yaml.safe_load(open(m, encoding="utf-8")).get("phases", [])}
    for path in sorted(glob.glob(os.path.join(ROOT, "project-types", "*.yaml"))):
        name = os.path.basename(path)
        pt = yaml.safe_load(open(path, encoding="utf-8")) or {}
        for key in ("skip", "skippable"):
            for pid in pt.get(key) or []:
                if pid not in ids:
                    errs.append(f"{name}: {key} `{pid}` — không có pha này trong methodologies/")
        for pat, ops in (pt.get("exit_criteria") or {}).items():
            if not fnmatch.filter(ids, pat):
                errs.append(f"{name}: exit_criteria `{pat}` — không khớp pha nào")
            if not isinstance(ops, dict) or not ops or set(ops) - {"add", "replace"}:
                errs.append(f"{name}: exit_criteria `{pat}` — chỉ dùng add / replace")
            elif not all(isinstance(v, list) and all(isinstance(x, str) for x in v) for v in ops.values()):
                errs.append(f"{name}: exit_criteria `{pat}` — tiêu chí phải là danh sách chuỗi")
    return errs


def check_order(path, yaml):
    """Bước gate (command:review) phải là bước cuối có ghi state — tránh `close` ghi đè trạng thái sau khi duyệt."""
    flow = yaml.safe_load(open(path, encoding="utf-8"))
    steps = flow.get("steps") or []
    gates = [i for i, s in enumerate(steps) if str(s.get("uses", "")).startswith("command:review")]
    closes = [i for i, s in enumerate(steps) if s.get("id") == "close"]
    if gates and closes and max(closes) > min(gates):
        return [f"{os.path.basename(path)}: bước `close` nằm sau bước review (gate) — close sẽ ghi đè trạng thái đã duyệt"]
    return []


def main():
    try:
        import yaml
    except ImportError:
        print("SKIP: cần PyYAML (pip install pyyaml)")
        return 0
    files = sorted(glob.glob(os.path.join(ROOT, "flows", "*.yaml")))
    assert files, "không có flows/*.yaml"
    errs = [e for f in files for e in check_flow(f, yaml) + check_order(f, yaml)] + check_methodologies(yaml) + check_project_types(yaml)
    for e in errs:
        print("FAIL", e)
    print(f"{len(files)} flow, {len(errs)} lỗi")
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main())
