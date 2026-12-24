"""Kiểm tra flows/*.yaml: python3 scripts/test_flows.py  (cần PyYAML — flow dùng cú pháp YAML đầy đủ).
Methodology riêng của dự án: python3 scripts/test_flows.py --project <thư mục dự án>."""
import glob
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODES = {"required", "optional"}
THEN = {"ask", "stop", "continue"}
PROJECT = None  # --project <dir>: cho phép command / flow / file: của dự án


def skill_path(command):
    """SKILL.md của command: dự án (.claude/skills/) → plugin (skills/)."""
    if PROJECT:
        p = os.path.join(PROJECT, ".claude", "skills", command, "SKILL.md")
        if os.path.isfile(p):
            return p
    return os.path.join(ROOT, "skills", command, "SKILL.md")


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
            skill = skill_path(command)
            if not os.path.isfile(skill) or not has_heading(skill, item[5:]):
                errs.append(f"{where}: `{item}` — không có mục '{item[5:]}' trong SKILL.md của `{command}`")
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
            if not os.path.isfile(skill_path(val.split()[0])):
                errs.append(f"{where}: `{item}` — không có command {val.split()[0]}")
        elif kind == "template":
            if not os.path.isfile(os.path.join(ROOT, "templates", val)):
                errs.append(f"{where}: `{item}` — không có templates/{val}")
        elif kind == "script":
            if not os.path.isfile(os.path.join(ROOT, "scripts", val)):
                errs.append(f"{where}: `{item}` — không có scripts/{val}")
        elif kind == "hook":
            continue
        elif kind == "file" and PROJECT:
            path, _, anchor = val.partition("#")
            full = os.path.join(PROJECT, path)
            if not os.path.isfile(full):
                errs.append(f"{where}: `{item}` — không có file {path} trong dự án")
            elif anchor and not has_heading(full, anchor):
                errs.append(f"{where}: `{item}` — không có mục '{anchor}' trong {path}")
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
    with open(path, encoding="utf-8") as f:
        return check_flow_data(os.path.basename(path), yaml.safe_load(f))


def check_flow_data(name, flow):
    errs = []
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


def check_phases(mname, phases, yaml):
    """Mỗi pha: command tồn tại; command có flow → tham số của pha phải có trong args của flow."""
    errs = []
    for ph in phases:
        cmd, *arg = str(ph.get("command", "")).split() or [""]
        if not cmd or not os.path.isfile(skill_path(cmd)):
            errs.append(f"{mname}:{ph.get('id')}: command `{cmd}` không tồn tại")
            continue
        flow = resolved_flow(cmd, yaml)
        if arg and flow is not None:
            if arg[0] not in str(flow.get("args", {})):
                errs.append(f"{mname}:{ph.get('id')}: `{cmd} {arg[0]}` — flow của `{cmd}` không khai báo tham số `{arg[0]}`")
    return errs


def merge_flow(patch, yaml, errs=None):
    """Flow dự án có `extends: plugin:<command>` → ghép lên flow plugin (luật: flows/README.md#flow-của-dự-án)."""
    errs = [] if errs is None else errs
    name = f"{patch.get('command')}.yaml (dự án)"
    base_name = str(patch.get("extends", ""))
    if not base_name:
        return dict(patch)
    if not base_name.startswith("plugin:") or not os.path.isfile(os.path.join(ROOT, "flows", base_name[7:] + ".yaml")):
        errs.append(f"{name}: extends `{base_name}` — phải là plugin:<command có flow>")
        return dict(patch)
    base = yaml.safe_load(open(os.path.join(ROOT, "flows", base_name[7:] + ".yaml"), encoding="utf-8"))
    flow = {**base, **{k: v for k, v in patch.items() if k not in ("extends", "remove", "steps")}}
    ids = [s.get("id") for s in base.get("steps", [])]
    for r in patch.get("remove") or []:
        if r not in ids:
            errs.append(f"{name}: remove `{r}` — flow plugin không có bước này")
    steps = [dict(s) for s in base.get("steps", []) if s.get("id") not in (patch.get("remove") or [])]
    for s in patch.get("steps") or []:
        cur = next((x for x in steps if x.get("id") == s.get("id")), None)
        if cur is not None:
            cur.update({k: v for k, v in s.items() if k != "after"})
            continue
        at = next((i for i, x in enumerate(steps) if x.get("id") == s.get("after")), None)
        if at is None:
            errs.append(f"{name}:{s.get('id')}: bước mới cần `after:` trỏ tới bước còn trong flow")
            continue
        steps.insert(at + 1, {k: v for k, v in s.items() if k != "after"})
    flow["steps"] = steps
    return flow


def resolved_flow(command, yaml):
    """Flow đang dùng của command: dự án (ghép) → plugin → None."""
    if PROJECT:
        p = os.path.join(PROJECT, ".sdlc", "flows", command + ".yaml")
        if os.path.isfile(p):
            return merge_flow(yaml.safe_load(open(p, encoding="utf-8")) or {}, yaml)
    p = os.path.join(ROOT, "flows", command + ".yaml")
    return yaml.safe_load(open(p, encoding="utf-8")) if os.path.isfile(p) else None


def check_project_flows(project, yaml):
    errs = []
    files = sorted(glob.glob(os.path.join(project, ".sdlc", "flows", "*.yaml")))
    for path in files:
        patch = yaml.safe_load(open(path, encoding="utf-8")) or {}
        name = os.path.basename(path)
        cmd = name[:-5]
        if not os.path.isfile(skill_path(cmd)):
            errs.append(f"{name}: không có command `{cmd}` (plugin skills/ hoặc .claude/skills/ của dự án)")
            continue
        flow = merge_flow(patch, yaml, errs)
        errs += check_flow_data(name, flow) + check_order_data(name, flow)
    return files, errs


def check_methodologies(yaml):
    return [e for m in sorted(glob.glob(os.path.join(ROOT, "methodologies", "*.yaml")))
            for e in check_phases(os.path.basename(m), yaml.safe_load(open(m, encoding="utf-8")).get("phases", []), yaml)]


def check_exit_criteria(name, ec, ids, errs):
    """exit_criteria.<khóa>: khớp ít nhất một id pha, chỉ add / replace, giá trị là danh sách chuỗi."""
    import fnmatch
    for pat, ops in (ec or {}).items():
        if not fnmatch.filter(ids, pat):
            errs.append(f"{name}: exit_criteria `{pat}` — không khớp pha nào")
        if not isinstance(ops, dict) or not ops or set(ops) - {"add", "replace"}:
            errs.append(f"{name}: exit_criteria `{pat}` — chỉ dùng add / replace")
        elif not all(isinstance(v, list) and all(isinstance(x, str) for x in v) for v in ops.values()):
            errs.append(f"{name}: exit_criteria `{pat}` — tiêu chí phải là danh sách chuỗi")


def check_project(project, yaml):
    """.sdlc/methodologies/*.yaml của dự án (luật: skills/sdlc-core/gates.md#methodology-của-dự-án)."""
    errs = []
    files = sorted(glob.glob(os.path.join(project, ".sdlc", "methodologies", "*.yaml")))
    builtin = {os.path.basename(m)[:-5] for m in glob.glob(os.path.join(ROOT, "methodologies", "*.yaml"))}
    for path in files:
        name = os.path.basename(path)
        m = yaml.safe_load(open(path, encoding="utf-8")) or {}
        base = m.get("base")
        if name[:-5] in builtin and not base:
            base = name[:-5]  # thay file plugin cùng tên
        if base not in builtin:
            errs.append(f"{name}: base `{base}` — phải là một trong {sorted(builtin)}")
            continue
        phases = m.get("phases") or yaml.safe_load(open(os.path.join(ROOT, "methodologies", base + ".yaml"), encoding="utf-8"))["phases"]
        ids = [ph.get("id") for ph in phases]
        if len(set(ids)) != len(ids) or None in ids:
            errs.append(f"{name}: id pha thiếu hoặc trùng")
        for ph in phases:
            for r in ph.get("requires") or []:
                if r not in ids:
                    errs.append(f"{name}:{ph.get('id')}: requires `{r}` — không có pha này")
        errs += check_phases(name, phases, yaml)
        check_exit_criteria(name, m.get("exit_criteria"), set(ids) - {None}, errs)
    return files, errs


def check_project_types(yaml):
    """project-types/*.yaml: pha trong skip / skippable và khóa exit_criteria phải khớp ít nhất một pha của methodology nào đó."""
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
        check_exit_criteria(name, pt.get("exit_criteria"), ids, errs)
    return errs


def check_order(path, yaml):
    return check_order_data(os.path.basename(path), yaml.safe_load(open(path, encoding="utf-8")))


def check_order_data(name, flow):
    """Bước gate (command:review) phải là bước cuối có ghi state — tránh `close` ghi đè trạng thái sau khi duyệt."""
    steps = flow.get("steps") or []
    gates = [i for i, s in enumerate(steps) if str(s.get("uses", "")).startswith("command:review")]
    closes = [i for i, s in enumerate(steps) if s.get("id") == "close"]
    if gates and closes and max(closes) > min(gates):
        return [f"{name}: bước `close` nằm sau bước review (gate) — close sẽ ghi đè trạng thái đã duyệt"]
    return []


def main():
    try:
        import yaml
    except ImportError:
        print("SKIP: cần PyYAML (pip install pyyaml)")
        return 0
    if "--project" in sys.argv:
        global PROJECT
        PROJECT = os.path.abspath(sys.argv[sys.argv.index("--project") + 1])
        mfiles, errs = check_project(PROJECT, yaml)
        ffiles, ferrs = check_project_flows(PROJECT, yaml)
        errs += ferrs
        for e in errs:
            print("FAIL", e)
        print(f"{len(mfiles)} methodology, {len(ffiles)} flow của dự án, {len(errs)} lỗi")
        return 1 if errs else 0
    files = sorted(glob.glob(os.path.join(ROOT, "flows", "*.yaml")))
    assert files, "không có flows/*.yaml"
    errs = [e for f in files for e in check_flow(f, yaml) + check_order(f, yaml)] + check_methodologies(yaml) + check_project_types(yaml)
    for e in errs:
        print("FAIL", e)
    print(f"{len(files)} flow, {len(errs)} lỗi")
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main())
