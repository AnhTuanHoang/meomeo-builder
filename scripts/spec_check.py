"""Đối chiếu tài liệu ↔ tài liệu và tài liệu ↔ code, không cần LLM.

    python3 spec_check.py fields [--root .] [--json]                 # một trường ghi ở nhiều bảng: kiểu, độ dài, bắt buộc có khớp không
    python3 spec_check.py code   [--root .] [--json]                 # api-spec / db-design ↔ endpoint, bảng, cột trong code
    python3 spec_check.py files  [--root .] [--json] [--base <ref>]  # code đổi không thuộc TASK nào; TASK done không ghi files

fields — nhận bảng theo tiêu đề cột (vi / en / ja) của template: định nghĩa bảng DB, hạng mục màn hình (DD mục 3), check spec (DD mục 4),
hạng mục + validate của đặc tả màn hình, request của API. Chỉ so khi hai nơi nối được với nhau rõ ràng:
  hạng mục ↔ cột DB   ghi `bảng.cột` ở cột Đích (hạng mục nhập) hoặc Nguồn (chỉ hiển thị)
  hạng mục ↔ đặc tả màn hình, check spec   cùng SCR, cùng tên hạng mục hoặc tên vật lý
  hạng mục ↔ tham số API   tên vật lý = tên tham số (roomName = room_name), API đó được nhắc ở dòng hạng mục hoặc trong đặc tả SCR
  error: kiểu khác nhóm, màn hình / API cho dài hơn cột DB, độ dài hoặc bắt buộc khác nhau giữa màn hình ↔ check spec ↔ API,
         cột NOT NULL không có mặc định mà hạng mục không bắt buộc, cột ghi ở Đích không có trong db-design
  warn:  màn hình ngắn hơn cột DB, hạng mục bắt buộc mà cột cho NULL
code — endpoint, bảng, cột đọc bằng system_map.py (FastAPI; stack khác: `stack.commands.system_map`). So ở mức tên, không so kiểu.
files — mốc: --base; không có → điểm rẽ khỏi nhánh chính (safety.protected_branches); đang ở nhánh chính → tag gần nhất; greenfield → từ đầu.
Khác nhau có chủ đích → ghi `[khác: lý do]` ngay trên dòng bảng đó, script bỏ qua dòng.
Thiếu trong kết quả ≠ khớp: bảng đổi tiêu đề cột, trường không nối được thì không được so (xem số `đã so`).
Exit: 0 không lệch · 1 có · 2 lỗi / không đủ dữ liệu.
"""
import glob
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sdlc_common as c  # noqa: E402

KEEP = re.compile(r"\[(?:khác|diff|差異)\s*[:：]", re.I)
ROLE = {k: re.compile(v, re.I) for k, v in {
    "col": r"Cột|Column( name)?|カラム名?|列名|物理名",
    "null": r"NULL|Nullable|NULL許可",
    "default": r"Mặc định|Default( value)?|デフォルト値?|初期値|既定値",
    "type": r"Kiểu( dữ liệu)?|(Data )?type|データ型|型",
    "len": r"Độ dài( ?/ ?định dạng)?|Định dạng ?/ ?độ dài|Length( ?/ ?format)?|Format ?/ ?length|桁数.*|長さ.*|Validate|Validation|バリデーション",
    "phys": r"Tên vật lý|Physical name|物理名",
    "name": r"Tên( hạng mục)?|Hạng mục|(Item )?name|Item|Parameter|項目名?|名称|名前|パラメータ名?",
    "ctrl": r"Loại( control)?|Control( type)?|コントロール.*|種別|部品",
    "io": r"I/?O|入出力",
    "req": r"Bắt buộc|Required|Mandatory|必須",
    "dest": r"Đích.*|Destination.*|(Save|Store).*|保存先.*|更新先.*",
    "src": r"Nguồn.*|(Data )?source.*|データ元.*|取得元.*",
    "check": r"Loại kiểm tra|Check type|Validation type|チェック種別|チェック種類",
    "cond": r"Điều kiện( lỗi)?|(Error )?condition|エラー条件|条件",
    "msg": r"Message ID|Thông báo lỗi|(Error )?message|メッセージ(ID)?",
    "target": r"Màn hình ?/ ?API|Screen ?/ ?API|画面 ?/ ?API",
    "loc": r"Vị trí|In|Location|位置|場所",
    "method": r"Method|メソッド",
    "path": r"Path|URL|パス"}.items()}
YES = re.compile(r"✓|✔|○|◯|●|x|y|yes|true|có|must|必須|あり", re.I)
FAMILY = [(re.compile(p, re.I), f) for p, f in (
    (r"^(tiny|small|big|medium)?int(eger)?\d*\b|^(big|small)?serial|^long\b|整数", "int"), (r"^number\b|数値", "number"),
    (r"^(decimal|numeric|float|double|real|money)", "decimal"), (r"^bool|^bit\b|真偽", "bool"),
    (r"^(timestamp|datetime)|日時", "datetime"), (r"^date\b|日付", "date"), (r"^uuid|^guid|^uniqueidentifier", "uuid"),
    (r"^json", "json"), (r"^(n?varchar|n?char|character|n?text|string|str\b|email|enum|clob)|文字", "string"))]
SAME = {frozenset(x) for x in (("string", "date"), ("string", "datetime"), ("string", "uuid"), ("string", "decimal"), ("date", "datetime"),
                               ("number", "int"), ("number", "decimal"))}  # JSON / control không có kiểu ngày, uuid, decimal
MAXLEN = [(re.compile(p, re.I), d) for p, d in (
    (r"(?:≥|>=|từ|at least|from)\s*(\d+)\s*(?:ký tự|chars?|characters?|文字)", -1), (r"(\d+)\s*文字以上", -1),
    (r"(?:max(?:imum|length)?|tối đa|≤|<=|最大|quá|vượt|over|exceeds?|more than|>)\s*[:=]?\s*(\d+)", 0),
    (r"\d+\s*(?:[-–~〜]|\.\.|đến|to)\s*(\d+)", 0), (r"(\d+)\s*(?:ký tự|chars?|characters?|文字|桁)", 0), (r"^\(?(\d+)\)?$", 0))]
REQ_KIND, LEN_KIND = re.compile(r"bắt buộc|required|mandatory|必須", re.I), re.compile(r"độ dài|length|桁数|文字数|長さ", re.I)


def norm(s):
    return re.sub(r"[\W_]+", "", re.sub(r"[`*]", "", s)).casefold()


def maxlen(text):
    if re.search(r"\d+\s*,\s*\d+", text):  # decimal(10,2)
        return None
    for rx, d in MAXLEN:
        m = rx.search(text.strip())
        if m:
            return int(m.group(1)) + d
    return None


def family(t):
    t = t.strip("`* ")
    return next((f for rx, f in FAMILY if rx.search(t)), None)


def rows(root, profile):
    """Mọi dòng bảng trong docs → (file, dòng, [heading], {vai trò: ô}, dòng gốc)."""
    docs = c.get(profile, "paths.docs", "docs")
    for p in sorted(glob.glob(os.path.join(glob.escape(root), docs, "**", "*.md"), recursive=True)):
        r = c.rel(root, p)
        if set(r.split("/")) & {"archive", "change-requests", "questions", "pm", "meeting-notes"}:
            continue
        with open(p, encoding="utf-8", errors="ignore") as f:
            text = re.sub(r"<!--.*?-->", lambda m: "\n" * m.group(0).count("\n"), f.read(), flags=re.S)
        heads, head = [], None
        for n, line in enumerate(text.splitlines(), 1):
            h = re.match(r"^(#{1,6})\s+(.*)", line)
            if h:
                heads = [x for x in heads if x[0] < len(h.group(1))] + [(len(h.group(1)), h.group(2))]
            if not line.lstrip().startswith("|"):
                head = None
                continue
            cells = [x.strip() for x in re.split(r"(?<!\\)\|", re.sub(r"\|\s*$", "", line.strip())[1:])]
            if head is None:
                head = [{k for k, rx in ROLE.items() if rx.fullmatch(x)} for x in cells]
            elif not all(re.fullmatch(r":?-+:?", x) for x in cells):
                d = {}
                for roles, x in zip(head, cells):
                    for k in roles:
                        d.setdefault(k, x)
                yield r, n, [x[1] for x in heads], d, line


def find_id(kind, profile, texts):
    key, default = {"SCR": ("screen", "SCR-"), "API": ("api", "API-")}[kind]
    prefix = str(c.get(profile, "ids." + key, default) or default).split("{")[0] or default
    rx = re.compile(rf"{re.escape(prefix)}(?:[A-Z0-9]+-)?\d+")
    return [m for t in texts for m in rx.findall(t)]


def facts(root, profile):
    db, items, screens, checks, params, api_of = {}, [], [], [], [], {}
    for f, n, heads, d, line in rows(root, profile):
        ctx = [os.path.basename(f)] + heads
        base = {"where": f"{f}:{n}", "keep": bool(KEEP.search(line))}
        scr = (find_id("SCR", profile, ctx) or [None])[-1]
        if scr:
            api_of.setdefault(scr, set()).update(find_id("API", profile, [line]))
        yes = bool(YES.fullmatch(d.get("req", "").strip("`* ")))
        if {"col", "null", "type"} <= d.keys():
            m = re.search(r"(?:^|\s)`?([A-Za-z_][\w.]*)`?\s*(?:[(（]|$)", re.sub(r"^[\d.]+\s*", "", heads[-1])) if heads else None
            col = d["col"].strip("`* ")
            if m and col:
                ln = maxlen(d.get("len", "")) or maxlen("".join(re.findall(r"char\w*\s*\(([^)]*)\)", d["type"], re.I)))
                db.setdefault(m.group(1).split(".")[-1].lower(), {})[col.lower()] = {
                    **base, "type": d["type"], "len": ln, "default": d.get("default", "").strip("`-— "),
                    "notnull": bool(re.fullmatch(r"NO|N|×|x|NOT NULL|false|không", d["null"].strip("`* "), re.I)),
                    "pk": bool(re.search(r"serial|identity|auto", line, re.I))}
        elif {"check", "cond", "name"} <= d.keys():
            checks.append({**base, "owner": find_id("SCR", profile, [d.get("target", "")] + ([] if d.get("target") else ctx))
                           + find_id("API", profile, [d.get("target", "")]), "name": norm(d["name"]), "check": d["check"], "cond": d["cond"]})
        elif "phys" in d and "name" in d and scr:
            refs = lambda k: [(t.lower(), x.lower()) for t, x in re.findall(r"\b([A-Za-z_]\w*)\.([A-Za-z_]\w*)", d.get(k, ""))]  # noqa: E731
            items.append({**base, "scr": scr, "name": d["name"], "phys": d["phys"].strip("`* "), "ctrl": d.get("ctrl", ""), "io": d.get("io", ""),
                          "type": d.get("type", ""), "len": maxlen(d.get("len", "")), "req": yes, "dest": refs("dest"), "src": refs("src"),
                          "apis": set(find_id("API", profile, [line]))})
        elif "loc" in d and "name" in d and "type" in d:
            api = (find_id("API", profile, ctx) or [None])[-1]
            if api:
                params.append({**base, "api": api, "name": d["name"].strip("`* "), "type": d["type"], "len": maxlen(d.get("len", "")), "req": yes,
                               "path": bool(re.fullmatch(r"path|パス", d["loc"], re.I))})
        elif scr and "name" in d and "req" in d and "len" in d:
            screens.append({**base, "scr": scr, "name": d["name"], "len": maxlen(d["len"]), "req": yes})
        elif scr and "name" in d and "cond" in d and "msg" in d:  # bảng Validate của đặc tả màn hình
            screens.append({**base, "scr": scr, "name": d["name"], "len": maxlen(d["cond"]) if re.search(
                r"ký tự|chars|characters|文字|độ dài|length", d["cond"], re.I) else None, "req": None})
    return db, items, screens, checks, params, api_of


def fields(root, profile):
    """→ ([{level, item, what, a, b}], số cặp đã so)."""
    db, items, screens, checks, params, api_of = facts(root, profile)
    out, pairs = [], 0

    def add(level, it, what, va, a, vb, b):
        out.append({"level": level, "item": f"{it['scr']} {it['name']}", "what": what, "a": f"{va} ({a['where']})", "b": f"{vb} ({b['where']})"})

    def same_type(it, other):
        x, y = family(it["type"]), family(other["type"])
        if x and y and x != y and frozenset((x, y)) not in SAME:
            add("error", it, "kiểu", it["type"], it, other["type"], other)

    yn = lambda b: "bắt buộc" if b else "không bắt buộc"  # noqa: E731
    for it in items:
        if it["keep"]:
            continue
        names = {norm(it["name"]), norm(it["phys"])} - {""}
        inp = "I" in it["io"].upper() or not it["io"]
        choice = re.search(r"select|radio|checkbox|combo|dropdown|選択", it["ctrl"], re.I)
        for t, col in it["dest"] if inp and it["dest"] else ([] if inp else it["src"]):
            if t not in db:
                continue
            pairs += 1
            x = db[t].get(col)
            if x is None:
                add("error", it, "cột DB", f"{t}.{col}", it, "không có trong db-design", next(iter(db[t].values())))
                continue
            if x["keep"]:
                continue
            if not choice:  # select lưu ID, hiển thị tên: kiểu / độ dài khác nhau là đúng
                same_type(it, x)
                if it["len"] and x["len"] and it["len"] != x["len"]:
                    add("error" if it["len"] > x["len"] else "warn", it, "độ dài", it["len"], it, x["len"], x)
            if inp and x["notnull"] and not it["req"] and not x["default"] and not x["pk"]:
                add("error", it, "bắt buộc", yn(False), it, "NOT NULL, không có mặc định", x)
            elif inp and it["req"] and not x["notnull"]:
                add("warn", it, "bắt buộc", yn(True), it, "cho NULL", x)
        for s in screens:
            if s["scr"] == it["scr"] and norm(s["name"]) in names and not s["keep"]:
                pairs += 1
                if s["req"] is not None and s["req"] != it["req"]:
                    add("error", it, "bắt buộc", yn(it["req"]), it, yn(s["req"]), s)
                if s["len"] and it["len"] and s["len"] != it["len"]:
                    add("error", it, "độ dài", it["len"], it, s["len"], s)
        mine = [k for k in checks if it["scr"] in k["owner"]]
        hit = [k for k in mine if k["name"] in names]
        if inp and hit and not any(k["keep"] for k in hit):
            pairs += 1
            req = [k for k in hit if REQ_KIND.search(k["check"])]
            if bool(req) != it["req"]:
                add("error", it, "bắt buộc", yn(it["req"]), it, "có kiểm tra bắt buộc" if req else "check spec không có kiểm tra bắt buộc", (req or hit)[0])
            for k in hit:
                n = maxlen(k["cond"]) if LEN_KIND.search(k["check"]) else None
                if n and it["len"] and n != it["len"]:
                    add("error", it, "độ dài", it["len"], it, n, k)
        for q in params if inp else ():
            if norm(q["name"]) == norm(it["phys"]) and q["api"] in it["apis"] | api_of.get(it["scr"], set()) and not q["keep"]:
                pairs += 1
                same_type(it, q)
                if it["len"] and q["len"] and family(q["type"]) == "string" and it["len"] != q["len"]:
                    add("error", it, "độ dài", it["len"], it, q["len"], q)
                if it["req"] != q["req"] and not q["path"]:
                    add("error", it, "bắt buộc", yn(it["req"]), it, yn(q["req"]) + f" ở {q['api']}", q)
    return out, pairs


def fields_gate(root, profile, phase):
    found, pairs = fields(root, profile)
    if not pairs:
        return "skip", ""
    err = [x for x in found if x["level"] == "error"]
    text = "; ".join(f"{x['item']} — {x['what']}: {x['a']} ≠ {x['b']}" for x in err[:10])
    if err:
        return ("fail" if phase == "release" else "warn"), f"{len(err)} chỗ lệch: {text} → spec_check.py fields"
    return ("warn" if found else "pass"), f"{pairs} cặp đã so" + (f", {len(found)} chỗ nên xem → spec_check.py fields" if found else "")


# ---------- tài liệu ↔ code ----------

def segs(path):
    import system_map
    return system_map.segments(re.sub(r"<(?:\w+:)?(\w+)>|:(\w+)", r"{\1\2}", path))


def code(root, profile):
    """→ ([{level, item, what}], mô tả đã so) — None nếu không đọc được gì từ code."""
    import system_map
    apis, tables, cols, common = [], {}, {}, set()
    docs = os.path.join(root, c.get(profile, "paths.docs", "docs"))
    for f, n, heads, d, line in rows(root, profile):
        if "method" in d and "path" in d and re.fullmatch(r"`?(GET|POST|PUT|PATCH|DELETE)`?", d["method"], re.I):
            apis.append((d["method"].strip("`").upper(), d["path"].strip("`"), f"{f}:{n}", bool(KEEP.search(line))))
    db = facts(root, profile)[0]
    for t, x in db.items():
        tables[t], cols[t] = next(iter(x.values()))["where"], x
    for p in glob.glob(os.path.join(glob.escape(docs), "**", "db-design.md"), recursive=True):
        with open(p, encoding="utf-8", errors="ignore") as f:
            for ln in f:
                if re.match(r"\s*[-*]\s*(Cột chung|Common columns?|共通カラム|共通項目)", ln, re.I):
                    common |= {w.lower() for w in re.findall(r"\w+", re.sub(r"<!--|-->", "", ln.split(":", 1)[-1]))}
    if not apis and not tables:  # đọc code tốn thời gian (~1 phút / nghìn file), không có gì để so thì thôi
        return [], ""
    ext, cmd = {}, c.get(profile, "stack.commands.system_map", "")
    if cmd:
        ext, errs = system_map.extract(root, cmd)
        if errs:
            raise ValueError("stack.commands.system_map lỗi: " + "; ".join(errs[:3]))
    m = system_map.analyze(root, os.path.relpath(os.path.join(root, str(c.get(profile, "paths.source", ".") or ".")), root), ext)
    out, did, ends = [], [], m["endpoints"]
    if apis and ends:
        did.append(f"{len(apis)} API trong tài liệu, {len(ends)} trong code")
        used = set()
        for method, path, where, keep in apis:
            want, best = segs(path), []
            for i, e in enumerate(ends):
                be = segs(e["path"])
                n = min(len(be), len(want))
                extra = be[:len(be) - n] + want[:len(want) - n]  # tiền tố (base URL) có thể chỉ ghi ở một bên
                if be[len(be) - n:] == want[len(want) - n:] and "{}" not in extra and (n or be == want):
                    best.append((e["method"] not in (method, "ANY"), len(extra), i))
            if best:
                wrong, _, i = min(best)
                used.add(i)
                if wrong and not keep:
                    out.append({"level": "error", "item": f"{method} {path}", "what": f"tài liệu ({where}) khác method trong code: {ends[i]['method']} ({ends[i]['file']}:{ends[i]['line']})"})
            elif not keep:
                out.append({"level": "error", "item": f"{method} {path}", "what": f"có trong tài liệu ({where}), không thấy trong code"})
        out += [{"level": "error", "item": f"{e['method']} {e['path']}", "what": f"có trong code ({e['file']}:{e['line']}), không có trong tài liệu"}
                for i, e in enumerate(ends) if i not in used]
    real = {t.split(".")[-1].lower(): v for t, v in m["tables"].items() if v.get("model") or t in ext.get("tables", {})}
    if tables and real:
        did.append(f"{len(tables)} bảng trong tài liệu, {len(real)} trong code")
        for t in sorted(tables.keys() | real.keys()):
            if t not in real:
                if not all(x["keep"] for x in cols[t].values()):
                    out.append({"level": "error", "item": t, "what": f"bảng có trong tài liệu ({tables[t]}), không thấy trong code"})
                continue
            v = real[t]
            if t not in tables:
                out.append({"level": "error", "item": t, "what": f"bảng có trong code ({v.get('file')}:{v.get('line')}), không có trong tài liệu"})
                continue
            have = {x.lower() for x in v.get("columns") or []}
            if not have or v.get("model") == "alembic":  # migration về sau có thể thêm / bỏ cột: không kết luận
                continue
            path = os.path.join(root, str(v.get("file")))
            text = open(path, encoding="utf-8", errors="ignore").read().lower() if os.path.isfile(path) else ""
            for x in sorted(cols[t].keys() - have - common):
                if not cols[t][x]["keep"] and not re.search(rf"\b{re.escape(x)}\b", text):  # tên cột ghi trong Column("...")
                    out.append({"level": "error", "item": f"{t}.{x}", "what": f"cột có trong tài liệu ({cols[t][x]['where']}), không thấy trong code ({v['file']})"})
            for x in sorted(have - cols[t].keys() - common):
                if not x.endswith("_"):
                    out.append({"level": "error", "item": f"{t}.{x}", "what": f"cột có trong code ({v['file']}:{v['line']}), không có trong tài liệu"})
    return out, "; ".join(did)


def code_gate(root, profile):
    """Chỉ cảnh báo: đọc code tĩnh có thể thiếu (đăng ký route động, mixin)."""
    try:
        found, did = code(root, profile)
    except (ValueError, OSError, subprocess.SubprocessError) as e:
        return "warn", f"không đối chiếu được: {e}"[:300]
    if not did:
        return "skip", ""
    return ("warn" if found else "pass"), did + (f"; {len(found)} chỗ lệch: " + "; ".join(
        f"{x['item']} {x['what']}" for x in found[:10]) + " → spec_check.py code" if found else "")


# ---------- code ↔ TASK ----------

def base_ref(root, profile, config):
    def git(*a):
        p = subprocess.run(["git", *a], cwd=root, capture_output=True, text=True, timeout=30)
        return p.stdout.strip() if p.returncode == 0 else ""

    main = [str(b) for b in c.get(config, "safety.protected_branches", ["main", "master", "production"]) or []]
    if git("branch", "--show-current") not in main:
        for b in main:
            base = git("merge-base", "HEAD", b) or git("merge-base", "HEAD", "origin/" + b)
            if base:
                return base
    tag = git("describe", "--tags", "--abbrev=0")
    if tag or c.get(profile, "project_type", "") != "greenfield":
        return tag
    return git("hash-object", "-t", "tree", os.devnull)


def files(root, profile, config, state, base=None):
    """→ (mốc, [file code không thuộc TASK nào], [TASK done không ghi files])."""
    import cr_check
    import test_scope as ts
    src = str(c.get(profile, "paths.source", ".") or ".").strip("./")
    own, empty = set(), []
    for t, archived in c.all_tasks(root, state):
        fs = [os.path.normpath(str(f)).replace(os.sep, "/") for f in t.get("files") or []]
        own |= set(fs) | ({f"{src}/{f}" for f in fs} if src else set())
        if not fs and t.get("status") == "done" and not archived:
            empty.append(str(t["id"]))
    base = base or base_ref(root, profile, config)
    if not base:
        return "", [], empty
    loose = [f for f in sorted(cr_check.changed_files(root, base)) if ts.is_code(f) and not ts.is_test(f) and not ts.NO_TEST.search(f)
             and not f.startswith(".") and os.path.isfile(os.path.join(root, f)) and not any(f == o or f.startswith(o + "/") for o in own)]
    return base, loose, empty


def files_gate(root, profile, config, state):
    if not any(True for _ in c.all_tasks(root, state)):
        return "skip", ""
    try:
        base, loose, empty = files(root, profile, config, state)
    except (ValueError, OSError, subprocess.SubprocessError) as e:
        return "warn", f"không kiểm được: {e}"[:300]
    bad = ([f"{len(loose)} file code đổi từ {base[:10]} không thuộc TASK nào: " + ", ".join(loose[:15])] if loose else []) + (
        [f"TASK done không ghi files: {', '.join(empty[:15])}"] if empty else [])
    if bad:
        return "warn", "; ".join(bad) + " → spec_check.py files"
    return ("pass", "") if base else ("warn", "không có mốc để tìm code ngoài TASK (đang ở nhánh chính, chưa có tag) → spec_check.py files --base <ref>")


def main(argv):
    val = lambda k, d=None: argv[argv.index(k) + 1] if k in argv[:-1] else d  # noqa: E731
    root, mode = os.path.abspath(val("--root", ".")), (argv or [""])[0]
    profile, config, state = c.load_project(root)
    try:
        if mode == "fields":
            found, n = fields(root, profile)
            out, note = found, f"{n} cặp đã so"
            if not n:
                note = "không nối được trường nào giữa các bảng (thiếu bảng, hoặc tiêu đề cột khác template)"
            table = ["| Mức | Hạng mục | Lệch | Một nơi | Nơi kia |", "|---|---|---|---|---|"] + [
                f"| {x['level']} | {x['item']} | {x['what']} | {x['a']} | {x['b']} |" for x in found]
            none = not n
        elif mode == "code":
            found, note = code(root, profile)
            out, none = found, not note
            note = note or "không đọc được API / bảng ở cả hai phía — stack khác FastAPI: khai stack.commands.system_map (skills/adopt/extractor.md)"
            table = ["| Mục | Lệch |", "|---|---|"] + [f"| {x['item']} | {x['what']} |" for x in found]
        elif mode == "files":
            base, loose, empty = files(root, profile, config, state, val("--base"))
            found, none = loose + empty, not base
            out, note = {"base": base, "no_task": loose, "no_files": empty}, f"mốc {base[:10]}" if base else "không có mốc — thêm --base <ref>"
            table = [f"- {f}: không thuộc TASK nào" for f in loose] + [f"- {t}: done nhưng không ghi files" for t in empty]
        else:
            print(__doc__)
            return 2
    except (ValueError, OSError, subprocess.SubprocessError) as e:
        print(f"Lỗi: {e}")
        return 2
    if "--json" in argv:
        print(json.dumps(out, ensure_ascii=False, indent=2))
    else:
        print(f"{mode}: {note}; {len(found)} chỗ lệch")
        if found:
            print("\n".join(table))
    return 1 if found else 2 if none else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
