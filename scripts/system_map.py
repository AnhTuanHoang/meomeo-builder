"""Bản đồ hệ thống tất định cho FastAPI + Vue 3: màn hình → API → hàm xử lý → bảng. Không cần LLM, không import / chạy app.

    python3 system_map.py [thư mục source] [--root .]      # mặc định paths.source trong profile

Ra: `.sdlc/index/system-map.json` (đầy đủ) và `system-map.md` (gọn, cho agent đọc trước khi chọn file cần mở).

- Backend (`ast`): router + prefix qua `include_router` / `mount` → endpoint; lần lời gọi theo import, `self.x`, biến / tham số
  có kiểu, `Depends` → hàm và bảng chạm tới (model ORM, SQL viết trong chuỗi, container Cosmos); job (celery...) và script `__main__`.
- Frontend (lexer nhỏ + regex): vue-router → màn hình; lời gọi HTTP / WebSocket; lần import theo từng hàm export.
- Nối hai bên: cùng method, path khớp theo đoạn cuối (base URL nằm ở env) — `match`: exact | suffix | ambiguous.

Giới hạn (thiếu ≠ không có): gọi động (getattr, DI container, registry), URL tính lúc chạy, component / composable auto-import,
route theo thư mục (Nuxt). Thứ không phân giải được được liệt kê ở `gaps`, không đoán.

Stack khác: dự án khai `stack.commands.system_map` trong profile — lệnh trích dữ liệu, in JSON ra stdout (chạy ở gốc dự án).
Khóa nào có trong JSON thì thay phần đọc sẵn của script này; nối FE ↔ BE, `gaps`, xuất file vẫn làm ở đây:
    {"screens":   [{"route", "component", "files": [file màn hình đó dùng tới], "title"?}],
     "fe_calls":  [{"method", "url", "file", "line", "screen"?: route}],  # có screen: chỉ thuộc màn hình đó, không theo file; tham số trong url viết {tên}; đoạn không rõ viết {}
     "endpoints": [{"method", "path", "handler", "file", "line", "tables"?: [], "summary"?, "depends"?: []}],  # method ANY: nhận mọi method
     "jobs":      [{"name", "kind", "file", "line", "tables"?: []}],
     "tables":    {tên: {"model"?, "file"?, "line"?, "columns"?: [], "fk"?: []}},
     "notes"?:    [điều script của dự án không phân giải được]}
Đường dẫn tính từ gốc dự án. Hướng dẫn viết: skills/adopt/extractor.md.
Exit: 0 ok · 1 lệnh của dự án lỗi / JSON sai (không ghi file) · 2 không thấy màn hình lẫn API nào.
"""
import ast
import json
import os
import re
import subprocess
import sys
import warnings

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sdlc_common import get, load_yaml, project_dir, sdlc_path  # noqa: E402
from source_tree import list_files  # noqa: E402
from test_scope import is_test  # noqa: E402

HTTP = {"get", "post", "put", "patch", "delete", "options", "head"}
JOB_DECO = re.compile(r"(^|\.)(task|shared_task|periodic_task|scheduled_job|actor)$")
_SQL = r"\s*(?:SELECT\b.*\bFROM\b|INSERT\s+INTO\b|UPDATE\b.*\bSET\b|DELETE\s+FROM\b|WITH\b.*\bAS\s*\(|MERGE\s+INTO\b)"
SQL = re.compile(f"{_SQL}|{_SQL.replace('SELECT', 'select').replace('FROM', 'from').replace('INSERT', 'insert').replace('INTO', 'into')}"
                 .replace("|UPDATE", "|(?:UPDATE|update)").replace("SET", "(?:SET|set)"), re.S)  # không nhận câu văn "Update the ..."
SQL_NOISE = re.compile(r"\bEXTRACT\s*\([^)]*\)|\bDISTINCT\s+FROM\b", re.I)
# sau FROM / JOIN mà có "(" là hàm (jsonb_array_elements(...)); sau INTO thì là danh sách cột
SQL_TABLE = re.compile(r"\b(?:INTO\s+(?=[\w\"`.]+(?!\{))|(?:FROM|JOIN|UPDATE)\s+(?![\w\"`.]+\s*[({]))([\"`]?\w[\w\"`.]*[\w\"`])(?![\w{])", re.I)
STORE_PARAM = re.compile(r"table|container|collection", re.I)
STORE_ATTR = re.compile(r"_*(?:table|container|collection)(?:_?name)?$", re.I)
SQL_CTE = re.compile(r"\b(\w+)\s+AS\s*\(", re.I)
FUNC = (ast.FunctionDef, ast.AsyncFunctionDef)


def read(root, f):
    with open(os.path.join(root, f), encoding="utf-8-sig", errors="ignore") as fh:
        return fh.read()


def last_name(node):
    return node.attr if isinstance(node, ast.Attribute) else node.id if isinstance(node, ast.Name) else ""


def kwarg(call, name):
    return next((k.value for k in call.keywords if k.arg == name), None)


def store_name(s):
    """Tên bảng / container đã giải ra → {tên}; `{TEN_BIEN}` (biến môi trường, không có mặc định) → giữ tên biến; còn lại → rỗng."""
    bare = s.strip("{}")
    return {bare} if re.fullmatch(r"[\w.-]+", bare) and (bare == s or bare.isupper()) else set()


# ---------- Backend ----------
class Backend:
    """ref: ("mod", file) | ("func", file, tên) | ("class", file, tên) | ("inst", file, tên lớp) | ("assign", file, tên)"""

    def __init__(self, root, files):
        self.mods, self.broken, self.files = {}, [], set(files)
        for f in files:
            try:
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore")  # SyntaxWarning của code dự án
                    self.mods[f] = self._load(ast.parse(read(root, f)))
            except (SyntaxError, ValueError) as e:
                self.broken.append(f"{f}: {e}")
        self._attrs, self._edges, self._locals = {}, {}, {}
        self.tables = {}
        for f, m in self.mods.items():
            for name in m["classes"]:
                self._table_of_class(f, name)
            for name, v in m["assigns"].items():
                if isinstance(v, ast.Call) and last_name(v.func) == "Table" and v.args:
                    t = self.string(f, v.args[0])
                    if t and "{" not in t and len(v.args) > 1 and "metadata" in ast.unparse(v.args[1]).lower():
                        self.tables[t] = {"model": name, "file": f, "line": v.lineno, "columns": [], "fk": self._fks(v)}

        for f, m in self.mods.items():  # không có model ORM → lấy bảng từ migration alembic (không xét drop / rename về sau)
            for n in ast.walk(m["tree"]):
                if isinstance(n, ast.Call) and ast.unparse(n.func) == "op.create_table" and n.args:
                    cols = [x.args[0].value for x in n.args if isinstance(x, ast.Call) and last_name(x.func) == "Column"
                            and x.args and isinstance(x.args[0], ast.Constant)]
                    self.tables.setdefault(self.string(f, n.args[0]), {"model": "alembic", "file": f, "line": n.lineno,
                                                                      "columns": cols, "fk": self._fks(n)})

    @staticmethod
    def _load(tree):
        m = {"tree": tree, "imports": {}, "stars": [], "funcs": {}, "classes": {}, "assigns": {}, "cls_of": {}}
        for n in ast.walk(tree):
            if isinstance(n, ast.Import):
                for a in n.names:
                    m["imports"][a.asname or a.name] = (0, a.name, None)
            elif isinstance(n, ast.ImportFrom):
                for a in n.names:
                    if a.name == "*":
                        m["stars"].append((n.level, n.module or ""))
                    else:
                        m["imports"][a.asname or a.name] = (n.level, n.module or "", a.name)

        def visit(body, prefix, cls):
            for n in body:
                if isinstance(n, FUNC):
                    if prefix + n.name in m["funcs"]:  # hai endpoint trùng tên hàm: tên trỏ tới bản sau, vẫn giữ bản trước
                        old = m["funcs"][prefix + n.name]
                        m["funcs"][f"{prefix}{n.name}@{old.lineno}"], m["cls_of"][f"{prefix}{n.name}@{old.lineno}"] = old, cls
                    m["funcs"][prefix + n.name] = n
                    m["cls_of"][prefix + n.name] = cls
                    visit(n.body, prefix + n.name + ".", cls)
                elif isinstance(n, ast.ClassDef):
                    m["classes"][prefix + n.name] = n
                    visit(n.body, prefix + n.name + ".", prefix + n.name)
                elif isinstance(n, (ast.If, ast.Try, ast.With)):
                    visit(n.body + getattr(n, "orelse", []), prefix, cls)
                if not prefix and isinstance(n, (ast.Assign, ast.AnnAssign)) and n.value is not None:
                    for t in n.targets if isinstance(n, ast.Assign) else [n.target]:
                        if isinstance(t, ast.Name):
                            m["assigns"][t.id] = n.value
        visit(tree.body, "", None)
        return m

    def module(self, frm, level, dotted):
        """Import → file. Import tuyệt đối: thử từ thư mục của file đi ngược lên gốc (repo có nhiều backend)."""
        parts, d = [x for x in dotted.split(".") if x], os.path.dirname(frm)
        if level:
            for _ in range(level - 1):
                d = os.path.dirname(d)
        while True:
            p = "/".join([d] * bool(d) + parts)
            for c in (p + ".py", p + "/__init__.py" if p else "__init__.py"):
                if c in self.files and c != frm:
                    return c
            if level or not d:
                return None
            d = os.path.dirname(d)

    def lookup(self, f, name, seen=()):
        m = self.mods.get(f)
        if not m or (f, name) in seen:
            return None
        seen = (*seen, (f, name))
        for kind, key in (("func", "funcs"), ("class", "classes"), ("assign", "assigns")):
            if name in m[key]:
                return (kind, f, name)
        if name in m["imports"]:
            level, dotted, sym = m["imports"][name]
            src = self.module(f, level, dotted)
            if sym is None:
                return ("mod", src) if src else None
            r = self.lookup(src, sym, seen) if src else None
            if r:
                return r
            sub = self.module(f, level, f"{dotted}.{sym}" if dotted else sym)
            return ("mod", sub) if sub else None
        for level, dotted in m["stars"]:
            r = self.lookup(self.module(f, level, dotted), name, seen)
            if r:
                return r
        return None

    def bases(self, ref, seen=()):
        """Lớp và các lớp cha nằm trong dự án."""
        if ref in seen:
            return []
        out = [ref]
        for b in self.mods[ref[1]]["classes"][ref[2]].bases:
            r = self.resolve(ref[1], b.value if isinstance(b, ast.Subscript) else b)
            if r and r[0] == "class":
                out += self.bases(r, (*seen, ref))
        return out

    def member(self, f, cls, name):
        for _, bf, bc in self.bases(("class", f, cls)):
            if f"{bc}.{name}" in self.mods[bf]["funcs"]:
                return ("func", bf, f"{bc}.{name}")
        return self.attrs(f, cls).get(name)

    def attrs(self, f, cls):
        """Kiểu của self.x: gán trong method (self.x = Lớp() / tham số có kiểu) hoặc khai ở thân lớp."""
        if (f, cls) in self._attrs:
            return self._attrs[(f, cls)]
        out = self._attrs[(f, cls)] = {}
        for _, bf, bc in reversed(self.bases(("class", f, cls))):
            m = self.mods[bf]
            for n in m["classes"][bc].body:
                if isinstance(n, ast.AnnAssign) and isinstance(n.target, ast.Name):
                    out[n.target.id] = self.annotation(bf, n.annotation)
                elif isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name):
                    out[n.targets[0].id] = self.resolve(bf, n.value)
            for q, fn in m["funcs"].items():
                if m["cls_of"][q] != bc:
                    continue
                for n in ast.walk(fn):
                    t = n.targets[0] if isinstance(n, ast.Assign) else n.target if isinstance(n, ast.AnnAssign) else None
                    if isinstance(t, ast.Attribute) and isinstance(t.value, ast.Name) and t.value.id == "self":
                        r = self.annotation(bf, n.annotation) if isinstance(n, ast.AnnAssign) else None
                        r = r or (self.resolve(bf, n.value, bc, self.locals(bf, q)) if n.value else None)
                        out[t.attr] = r or out.get(t.attr)
        return out

    def annotation(self, f, node, depth=0):
        """Annotation → ("inst", ...) khi là lớp của dự án; gỡ Optional / Annotated / X | None / chuỗi / alias."""
        if depth > 5 or node is None:
            return None
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            try:
                node = ast.parse(node.value, mode="eval").body
            except SyntaxError:
                return None
        if isinstance(node, ast.BinOp):
            return self.annotation(f, node.left, depth + 1) or self.annotation(f, node.right, depth + 1)
        if isinstance(node, ast.Subscript):
            if last_name(node.value) not in ("Optional", "Annotated", "Union", "AsyncGenerator", "Generator", "AsyncIterator", "Iterator"):
                return None
            return self.annotation(f, node.slice.elts[0] if isinstance(node.slice, ast.Tuple) else node.slice, depth + 1)
        r = self.resolve(f, node) if isinstance(node, (ast.Name, ast.Attribute)) else None
        if r and r[0] == "class":
            return ("inst", r[1], r[2])
        if r and r[0] == "assign":
            return self.annotation(r[1], self.mods[r[1]]["assigns"][r[2]], depth + 1)
        return None

    def resolve(self, f, node, cls=None, env=None, depth=0):
        """Biểu thức → ref, None khi không phân giải được."""
        env = env or {}
        if depth > 12:
            return None
        if isinstance(node, ast.Await):
            return self.resolve(f, node.value, cls, env, depth + 1)
        if isinstance(node, ast.Name):
            if node.id in ("self", "cls") and cls:
                return ("inst", f, cls)
            return env[node.id] if node.id in env else self.lookup(f, node.id)
        if isinstance(node, ast.Attribute):
            full = ast.unparse(node.value) if isinstance(node.value, (ast.Name, ast.Attribute)) else ""
            if full in self.mods.get(f, {"imports": {}})["imports"] and "." in full:  # import a.b.c → a.b.c.func
                base = self.lookup(f, full)
            else:
                base = self.resolve(f, node.value, cls, env, depth + 1)
            base = self.value(base, depth)
            if not base:
                return None
            if base[0] == "mod":
                r = self.lookup(base[1], node.attr)
                sub = self.module(os.path.dirname(base[1]) + "/_", 1, node.attr) if not r and base[1].endswith("__init__.py") else None
                return r or (("mod", sub) if sub else None)
            return self.member(base[1], base[2], node.attr) if base[0] in ("class", "inst") else None
        if isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name) and node.func.id == "super" and cls:
                parents = self.bases(("class", f, cls))[1:]
                return ("inst", *parents[0][1:]) if parents else None
            r = self.resolve(f, node.func, cls, env, depth + 1)
            if r and r[0] == "class":
                return ("inst", r[1], r[2])
            if r and r[0] == "func":
                return self.annotation(r[1], self.mods[r[1]]["funcs"][r[2]].returns)
        return None

    def value(self, ref, depth=0):
        """Biến mức module → giá trị của nó (vd `service = UserService()`)."""
        if ref and ref[0] == "assign":
            return self.resolve(ref[1], self.mods[ref[1]]["assigns"][ref[2]], depth=depth + 1)
        return ref

    def locals(self, f, q):
        """Kiểu của tham số / biến cục bộ; tên cục bộ không rõ kiểu → None (che tên cùng tên ở module)."""
        if (f, q) in self._locals:
            return self._locals[(f, q)]
        m = self.mods[f]
        fn, cls = m["funcs"][q], m["cls_of"][q]
        env = self._locals[(f, q)] = {}
        a = fn.args
        pos = a.posonlyargs + a.args
        defaults = dict(zip([x.arg for x in pos][len(pos) - len(a.defaults):], a.defaults))
        defaults.update({k.arg: d for k, d in zip(a.kwonlyargs, a.kw_defaults) if d})
        for p in pos + a.kwonlyargs:
            if p.arg in ("self", "cls") and cls:
                continue
            env[p.arg] = self.annotation(f, p.annotation)
            d = defaults.get(p.arg)
            if not env[p.arg] and isinstance(d, ast.Call) and last_name(d.func) == "Depends" and d.args:
                env[p.arg] = self.resolve(f, ast.Call(func=d.args[0], args=[], keywords=[]))
        binds = []
        for n in ast.walk(fn):
            if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name):
                binds.append((n.lineno, n.targets[0].id, n.value))
            elif isinstance(n, (ast.With, ast.AsyncWith)):
                binds += [(n.lineno, i.optional_vars.id, i.context_expr) for i in n.items if isinstance(i.optional_vars, ast.Name)]
        for _, name, v in sorted(binds, key=lambda x: x[0]):
            env[name] = self.value(self.resolve(f, v, cls, env)) or env.get(name)
        return env

    def string(self, f, node, depth=0, env=None):
        """Biểu thức chuỗi hằng → str, phần không biết → `{tên}`."""
        if node is None:
            return ""
        if isinstance(node, ast.Constant):
            return node.value if isinstance(node.value, str) else ""
        if isinstance(node, ast.JoinedStr):
            return "".join(self.string(f, v.value if isinstance(v, ast.FormattedValue) else v, depth + 1) for v in node.values)
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
            return self.string(f, node.left, depth + 1) + self.string(f, node.right, depth + 1)
        if isinstance(node, ast.Call) and last_name(node.func) in ("getenv", "get") and "env" in ast.unparse(node.func) and node.args:
            return (self.string(f, node.args[1], depth + 1) if len(node.args) > 1 else "") or "{" + self.string(f, node.args[0]) + "}"
        if depth < 8 and isinstance(node, ast.Name):
            r = self.lookup(f, node.id)
            v = self.mods[r[1]]["assigns"][r[2]] if r and r[0] == "assign" else None
            if not r:  # biến cục bộ gán đúng một lần (`prefix = settings.api_prefix` trong create_app)
                vals = [n.value for n in ast.walk(self.mods[f]["tree"]) if isinstance(n, ast.Assign)
                        and isinstance(n.targets[0], ast.Name) and n.targets[0].id == node.id]
                if len(vals) == 1 and isinstance(vals[0], (ast.Constant, ast.Attribute)):
                    env = {}
                    for q, fn in self.mods[f]["funcs"].items():
                        if any(n is vals[0] for n in ast.walk(fn)):
                            env = self.locals(f, q)
                    return self.string(f, vals[0], depth + 1, env)
            if isinstance(v, (ast.Constant, ast.JoinedStr, ast.BinOp, ast.Name, ast.Call)) and (not isinstance(v, ast.Call) or "env" in ast.unparse(v.func)):
                return self.string(r[1], v, depth + 1)
        if depth < 8 and isinstance(node, ast.Attribute):  # settings.API_PREFIX
            base = self.value(self.resolve(f, node.value, None, env))
            for _, bf, bc in self.bases(("class", *base[1:])) if base and base[0] in ("inst", "class") else []:
                for n in self.mods[bf]["classes"][bc].body:
                    t = n.target if isinstance(n, ast.AnnAssign) else n.targets[0] if isinstance(n, ast.Assign) else None
                    if isinstance(t, ast.Name) and t.id == node.attr and isinstance(n.value, ast.Constant):
                        return str(n.value.value)
            if base and base[0] == "mod":
                return self.string(base[1], ast.Name(id=node.attr), depth + 1)
        return "{" + (last_name(node) or "?") + "}"

    # --- bảng ---
    def _fks(self, node):
        out = set()
        for n in ast.walk(node):
            if isinstance(n, ast.Call):
                v = n.args[0] if last_name(n.func) == "ForeignKey" and n.args else kwarg(n, "foreign_key")
                if isinstance(v, ast.Constant) and isinstance(v.value, str) and "." in v.value:
                    out.add(v.value.rsplit(".", 1)[0])
        return sorted(out)

    def _table_of_class(self, f, cls):
        node = self.mods[f]["classes"][cls]
        name = next((self.string(f, n.value) for n in node.body if isinstance(n, ast.Assign)
                     and isinstance(n.targets[0], ast.Name) and n.targets[0].id == "__tablename__"), None)
        if not name and any(k.arg == "table" and getattr(k.value, "value", None) is True for k in node.keywords):
            name = cls.lower()
        if not name:
            return
        cols = []
        for n in node.body:
            t = n.target if isinstance(n, ast.AnnAssign) else n.targets[0] if isinstance(n, ast.Assign) else None
            called = last_name(n.value.func) if t is not None and isinstance(n.value, ast.Call) else None
            if isinstance(t, ast.Name) and not t.id.startswith("__") and (
                    called in ("Column", "mapped_column", "Field") or isinstance(n, ast.AnnAssign) and called is None):
                cols.append(t.id)
        self.tables[name] = {"model": cls, "file": f, "line": node.lineno, "columns": cols, "fk": self._fks(node)}
        self.mods[f].setdefault("tables", {})[cls] = name

    def touched(self, f, nodes, cls=None, env=None, params=()):
        """→ (hàm được gọi / nhắc tới, bảng) trong các node."""
        funcs, tables, env = set(), set(), env or {}
        docs = {id(x.value) for root in nodes for x in ast.walk(root) if isinstance(x, ast.Expr)}
        for n in (x for root in nodes for x in ast.walk(root)):
            if isinstance(n, ast.Call):
                r = self.resolve(f, n.func, cls, env)
                if r and r[0] == "class":
                    init = self.member(r[1], r[2], "__init__")
                    if init and init[0] == "func":
                        funcs.add(init)
                        tables |= self.named_store(f, n, init)
                if last_name(n.func) in ("get_container_client", "get_container", "create_container_if_not_exists"):
                    a = n.args[0] if n.args else kwarg(n, "container") or kwarg(n, "container_name") or kwarg(n, "id")
                    name = "" if a is None or isinstance(a, ast.Name) and a.id in params else self.string(f, a)
                    tables |= store_name(name)
            elif isinstance(n, (ast.Name, ast.Attribute)) and isinstance(n.ctx, ast.Load):
                r = self.resolve(f, n, cls, env)
                if not r:
                    continue
                if r[0] == "func":
                    funcs.add(r)
                    owner = self.mods[r[1]]["cls_of"].get(r[2])
                    # method kế thừa từ repository chung: bảng nằm ở thân lớp con (`model = User`, `BaseRepo[User]`)
                    base = self.value(self.resolve(f, n.value, cls, env)) if isinstance(n, ast.Attribute) and owner else None
                    if base and base[0] in ("inst", "class"):
                        tables |= self.class_tables(base[1], base[2])
                elif r[0] in ("class", "inst"):
                    t = self.mods[r[1]].get("tables", {}).get(r[2])
                    if t:
                        tables.add(t)
                elif r[0] == "assign":
                    tables |= {t for t, v in self.tables.items() if (v["file"], v["model"]) == (r[1], r[2])}
            elif isinstance(n, (ast.Constant, ast.JoinedStr)) and id(n) not in docs:
                s = n.value if isinstance(n, ast.Constant) else self.string(f, n)
                if isinstance(s, str) and SQL.match(s):
                    cte = {x.lower() for x in SQL_CTE.findall(s)}
                    tables |= {t for t in (x.replace('"', "").replace("`", "") for x in SQL_TABLE.findall(SQL_NOISE.sub(" ", s)))
                               if t.lower() not in cte and t.lower() not in ("select", "lateral", "set", "root")}
        return funcs, tables

    def named_store(self, f, call, init):
        """`BaseRepository("tags")` / `super().__init__("tags")`: đối số chuỗi ứng với tham số tên *table* / *container* / *collection*."""
        names = [a.arg for a in self.mods[init[1]]["funcs"][init[2]].args.args][1:]
        given = [*zip(names, call.args), *((k.arg or "", k.value) for k in call.keywords)]
        return {t for k, v in given if STORE_PARAM.search(k) for t in store_name(self.string(f, v))}

    def class_tables(self, f, cls):
        out = set()
        for _, bf, bc in self.bases(("class", f, cls)):
            if bc in self.mods[bf].get("tables", {}):
                return out
            node = self.mods[bf]["classes"][bc]
            for n in node.body:
                if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name) and STORE_ATTR.match(n.targets[0].id) \
                        and isinstance(n.value, ast.Constant) and isinstance(n.value.value, str):
                    out |= store_name(n.value.value)
            parent = self.bases(("class", bf, bc))[1:]
            init = self.member(parent[0][1], parent[0][2], "__init__") if parent else None
            own = self.mods[bf]["funcs"].get(f"{bc}.__init__")
            if own and init and init[0] == "func":
                for n in ast.walk(own):
                    if isinstance(n, ast.Call) and ast.unparse(n.func) == "super().__init__":
                        out |= self.named_store(bf, n, init)
            for n in node.bases + [x for x in node.body if isinstance(x, (ast.Assign, ast.AnnAssign))]:
                for x in ast.walk(n):
                    r = self.lookup(bf, x.id) if isinstance(x, ast.Name) else None
                    if r and r[0] == "class" and r[2] in self.mods[r[1]].get("tables", {}):
                        out.add(self.mods[r[1]]["tables"][r[2]])
        return out

    def edges(self, ref):
        if ref not in self._edges:
            _, f, q = ref
            m = self.mods[f]
            fn = m["funcs"][q]
            params = {a.arg for a in fn.args.posonlyargs + fn.args.args + fn.args.kwonlyargs}
            self._edges[ref] = self.touched(f, fn.body, m["cls_of"][q], self.locals(f, q), params)
        return self._edges[ref]

    def reach(self, funcs, tables=()):
        """Đóng bắc cầu → (danh sách hàm theo thứ tự gặp, bảng)."""
        seen, tabs, todo = {}, set(tables), sorted(funcs)
        while todo:
            nxt = []
            for r in todo:
                if r not in seen:
                    seen[r] = True
                    fs, ts = self.edges(r)
                    tabs |= ts
                    nxt += sorted(fs)
            todo = nxt
        return list(seen), sorted(tabs)

    # --- endpoint ---
    def scan(self):
        routers, includes, gaps = {}, [], []
        for f, m in self.mods.items():
            for n in ast.walk(m["tree"]):
                if isinstance(n, (ast.Assign, ast.AnnAssign)) and isinstance(n.value, ast.Call) \
                        and last_name(n.value.func) in ("FastAPI", "APIRouter"):
                    t = n.targets[0] if isinstance(n, ast.Assign) else n.target
                    if isinstance(t, ast.Name):
                        routers[(f, t.id)] = n.value

        def router(f, node):
            if isinstance(node, ast.Name) and (f, node.id) in routers:
                return (f, node.id)
            r = self.resolve(f, node)
            return (r[1], r[2]) if r and r[0] == "assign" and (r[1], r[2]) in routers else None

        def depends(f, *nodes):
            """Tên trong Depends(...) / Security(...) — bỏ session DB, thứ không nói lên phân quyền vẫn giữ để người đọc xét."""
            return [ast.unparse(n.args[0]) for x in nodes if x is not None for n in ast.walk(x)
                    if isinstance(n, ast.Call) and last_name(n.func) in ("Depends", "Security") and n.args]

        for f, m in self.mods.items():
            for n in ast.walk(m["tree"]):
                if not (isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr in ("include_router", "mount")):
                    continue
                mount = n.func.attr == "mount"
                child = kwarg(n, "app" if mount else "router") or (n.args[int(mount)] if len(n.args) > int(mount) else None)
                r = router(f, child) if child is not None else None
                if r:
                    prefix = (kwarg(n, "path") or n.args[0]) if mount else kwarg(n, "prefix")
                    includes.append((r, router(f, n.func.value), self.string(f, prefix), depends(f, kwarg(n, "dependencies")), f))
                elif not mount:
                    gaps.append(f"{f}:{n.lineno} {ast.unparse(n)[:120]}")

        def mounts(r, seen=()):
            """→ [(file tạo app, prefix, depends)] — router include nhiều nơi có nhiều path."""
            call = routers[r]
            own, dep = self.string(r[0], kwarg(call, "prefix")), depends(r[0], kwarg(call, "dependencies"))
            ups = [i for i in includes if i[0] == r]
            if not ups:
                return [(r[0], own, dep)] if last_name(call.func) == "FastAPI" else []
            out = []
            for _, parent, prefix, d, f in ups:
                # cha không rõ (tham số hàm `def register(app)`) → coi như app gốc
                for app, p, pd in ([(f, "", [])] if parent is None else mounts(parent, (*seen, r)) if parent not in seen + (r,) else []):
                    out.append((app, p + prefix + own, pd + d + dep))
            return out

        endpoints, jobs, unmounted = [], [], {}
        for f, m in self.mods.items():
            for q, fn in m["funcs"].items():
                for d in fn.decorator_list:
                    call = d if isinstance(d, ast.Call) else None
                    target = call.func if call else d
                    if JOB_DECO.search(ast.unparse(target)):
                        jobs.append(self._entry(f, q, fn, {"kind": "job", "name": q}))
                    if not call or not isinstance(target, ast.Attribute) or target.attr not in HTTP | {"websocket", "api_route"}:
                        continue
                    r = router(f, target.value)
                    if not r:
                        continue
                    path = self.string(f, call.args[0] if call.args else kwarg(call, "path"))
                    methods = ["WS"] if target.attr == "websocket" else [target.attr.upper()] if target.attr != "api_route" else \
                        [str(getattr(x, "value", "?")).upper() for x in getattr(kwarg(call, "methods"), "elts", [])] or ["GET"]
                    where = mounts(r)
                    if not where:
                        unmounted.setdefault(f"{r[0]} ({r[1]})", []).append(f"{methods[0]} {path}")
                    tags = kwarg(call, "tags") or kwarg(routers[r], "tags")
                    for app, prefix, dep in where:
                        for meth in methods:
                            endpoints.append(self._entry(f, q, fn, {
                                "method": meth, "path": (prefix + path) or "/", "app": app,
                                "tag": self.string(f, tags.elts[0]) if isinstance(tags, ast.List) and tags.elts else "",
                                "summary": self.string(f, kwarg(call, "summary")) or (ast.get_docstring(fn) or "").split("\n")[0],
                                "depends": list(dict.fromkeys(dep + depends(f, kwarg(call, "dependencies"), fn.args)))}))
            main = next((n for n in m["tree"].body if isinstance(n, ast.If) and "__name__" in ast.unparse(n.test)), None)
            if main and not any(k[0] == f and last_name(v.func) == "FastAPI" for k, v in routers.items()):
                fs, ts = self.reach(*self.touched(f, main.body))
                jobs.append({"kind": "script", "name": os.path.basename(f), "file": f, "line": main.lineno,
                             "calls": [f"{x[1]}:{x[2]}" for x in fs], "tables": ts})
        merged = {}  # cùng hàm, cùng path ở nhiều app (vd file router tự tạo FastAPI() riêng để chạy thử) → một dòng
        for e in endpoints:
            old = merged.setdefault((e["method"], e["path"], e["file"], e["handler"]), e)
            if old is not e and e["app"] not in old["app"].split(", "):
                old["app"] += ", " + e["app"]
        return list(merged.values()), jobs, unmounted, gaps

    def _entry(self, f, q, fn, head):
        fs, ts = self.reach([("func", f, q)])
        return {**head, "handler": q, "file": f, "line": fn.lineno, "calls": [f"{x[1]}:{x[2]}" for x in fs[1:]], "tables": ts}


# ---------- Frontend ----------
def lex(s):
    """→ (code, mask) cùng độ dài: code bỏ comment; mask bỏ thêm nội dung chuỗi (giữ biểu thức trong `${}`)."""
    code, mask, i, n, tpl, prev = list(s), list(s), 0, len(s), [], ""

    def blank(a, b, *bufs):
        for buf in bufs:
            for k in range(a, min(b, n)):
                if buf[k] != "\n":
                    buf[k] = " "

    def template(j):
        """Từ j đọc phần chữ của template literal → vị trí sau '`' hoặc sau '${'."""
        a = j
        while j < n and s[j] != "`" and s[j:j + 2] != "${":
            j += 2 if s[j] == "\\" else 1
        blank(a, j, mask)
        if s[j:j + 2] == "${":
            tpl.append(0)
            return j + 2
        return j + 1

    while i < n:
        ch, two = s[i], s[i:i + 2]
        if two == "//" or two == "/*":
            j = s.find("\n" if two == "//" else "*/", i + 2)
            j = n if j < 0 else j + (two == "/*") * 2
            blank(i, j, code, mask)
            i = j
            continue
        if ch in "\"'":
            j = i + 1
            while j < n and s[j] not in (ch, "\n"):
                j += 2 if s[j] == "\\" else 1
            blank(i + 1, j, mask)
            i = j + 1
        elif ch == "`":
            i = template(i + 1)
        elif ch == "/" and (not prev or prev in "(,=:[!&|?{};"):  # regex literal
            m = re.compile(r"/(?:\\.|\[(?:\\.|[^\]\\\n])*\]|[^/\\\n])+/[a-z]*").match(s, i)
            j = m.end() if m else i + 1
            blank(i, j, mask) if m else None
            i = j
        else:
            if tpl and ch == "{":
                tpl[-1] += 1
            elif tpl and ch == "}":
                if tpl[-1] == 0:
                    tpl.pop()
                    i = template(i + 1)
                    prev = "`"
                    continue
                tpl[-1] -= 1
            i += 1
        if not ch.isspace():
            prev = ch
    return "".join(code), "".join(mask)


IMPORT = re.compile(r"^[ \t]*(?:import|export)\s+(?!type\b)([\w$*{},\s]*?)\s*from\s*['\"]([^'\"\n]+)['\"]", re.M)
DYN_IMPORT = re.compile(r"(?:([\w$]+)\s*=\s*[^=\n]*?)?\bimport\(\s*['\"]([^'\"\n]+)['\"]\s*\)")
DECL = re.compile(r"(?:export\s+)?(?:default\s+)?(?:async\s+)?(?:function\*?|const|let|var|class|enum)\s+([\w$]+)")
CALL = re.compile(r"(?<![\w$])((?:[\w$]+\.)*[\w$]+)\s*(?:<[^()]{0,300}?>)?\s*\(")
HTTP_NAME = re.compile(r"axios|request|https?$|http|api|client|ajax|fetch", re.I)
WORD = re.compile(r"(?<![\w$.])([\w$]+)(?:\s*\??\.\s*([\w$]+))?")
FE_EXT = (".ts", ".js", ".vue", ".tsx", ".jsx", ".mts", ".mjs")


class Frontend:
    def __init__(self, root, files):
        self.files, self.src, self.aliases = set(files), {}, {}
        self.template = {}
        for f in files:
            t = read(root, f)
            if f.endswith(".vue"):  # chỉ giữ <script>, thay phần còn lại bằng khoảng trắng để số dòng không lệch
                out, pos = [], 0
                for m in re.finditer(r"<script\b[^>]*>(.*?)</script>", t, re.S):
                    out += [re.sub(r"[^\n]", " ", t[pos:m.start(1)]), m.group(1)]
                    pos = m.end(1)
                self.template[f] = re.sub(r"<!--.*?-->|<(script|style)\b.*?</\1>", " ", t, flags=re.S)
                t = "".join(out) + re.sub(r"[^\n]", " ", t[pos:])
            self.src[f] = lex(t)
        self.root = root
        self.info = {f: self._module(f) for f in files}
        self.routers = {f for f in files if re.search(r"\bpath\s*:", self.src[f][1]) and re.search(r"\bcomponent\s*:", self.src[f][1])
                        and re.search(r"RouteRecordRaw|createRouter|routes\b", self.src[f][1])}
        self.calls = [c for f in files for c in self._calls(f)]

    def _alias(self, f):
        """Alias import của package chứa f: tsconfig / jsconfig `paths`, mặc định @/ → src/."""
        d = os.path.dirname(f)
        while True:
            if d in self.aliases:
                return self.aliases[d]
            here = os.path.join(self.root, d)
            if os.path.isfile(os.path.join(here, "package.json")) or not d:
                al = {"@": os.path.join(d, "src")}
                for name in ("jsconfig.json", "tsconfig.json", "tsconfig.app.json"):
                    if os.path.isfile(os.path.join(here, name)):
                        for a, t in re.findall(r'"([^"\s]+)/\*"\s*:\s*\[\s*"([^"]+)/\*"', read(self.root, os.path.join(d, name))):
                            al[a] = os.path.normpath(os.path.join(d, t))
                self.aliases[d] = al
                return al
            d = os.path.dirname(d)

    def module(self, f, spec):
        if spec.startswith("."):
            p = os.path.normpath(os.path.join(os.path.dirname(f), spec))
        else:
            head, _, rest = spec.partition("/")
            al = self._alias(f)
            if head not in al or not rest:
                return None
            p = os.path.join(al[head], rest)
        p = p.replace(os.sep, "/")
        stem = re.sub(r"\.js$", "", p)  # import "./x.js" trỏ tới x.ts
        return next((c for c in [p, stem + ".ts"] + [p + e for e in FE_EXT] + [p + "/index" + e for e in FE_EXT] if c in self.files), None)

    def _module(self, f):
        code, mask = self.src[f]
        names, reexp, stars = {}, {}, []
        for m in IMPORT.finditer(code):
            target = self.module(f, m.group(2))
            if not target:
                continue
            clause, exported = m.group(1), m.group(0).lstrip().startswith("export")
            braces = re.search(r"\{(.*?)\}", clause, re.S)
            for part in (braces.group(1).split(",") if braces else []):
                a = part.split()
                if a and a[0] != "type":
                    (reexp if exported else names)[a[-1]] = (target, a[0])
            head = re.sub(r"\{.*?\}", "", clause, flags=re.S).strip(" ,\n")
            ns = re.search(r"\*\s+as\s+([\w$]+)", head)
            if ns:
                (reexp if exported else names)[ns.group(1)] = (target, "*")
                head = re.sub(r"\*\s+as\s+[\w$]+", "", head).strip(" ,\n")
            if exported and head == "*":
                stars.append(target)
            elif re.fullmatch(r"[\w$]+", head):
                names[head] = (target, "default")
        for m in DYN_IMPORT.finditer(code):
            target = self.module(f, m.group(2))
            if target:
                names[m.group(1) or f"import:{m.group(2)}"] = (target, "default")
        chunks = {}
        if not f.endswith(".vue"):  # khai báo ở cột 0 → tới câu lệnh cột 0 kế tiếp
            starts = [m.start() for m in re.finditer(r"^[A-Za-z_$]", mask, re.M)] + [len(mask)]
            for a, b in zip(starts, starts[1:]):
                d = DECL.match(mask, a)
                e = re.match(r"export\s+default\s+([\w$]+)?", mask[a:b])
                if d:
                    chunks[d.group(1)] = (a, b)
                if e:
                    chunks["default"] = chunks.get(e.group(1), (a, b))
        return {"names": names, "reexp": reexp, "stars": stars, "chunks": chunks}

    def export(self, f, name, seen=()):
        """(file, tên export) → node (file, chunk); '*' = cả file."""
        if f in seen:
            return None
        i = self.info[f]
        if f.endswith(".vue") or name == "*":
            return (f, "*")
        if name in i["reexp"]:
            return self.export(*i["reexp"][name], (*seen, f))
        if name in i["chunks"]:
            return (f, name)
        return next((r for s in i["stars"] for r in [self.export(s, name, (*seen, f))] if r), None)

    # --- lời gọi API ---
    def _close(self, mask, i):
        """Vị trí dấu đóng của ngoặc mở tại i."""
        depth = 0
        for k in range(i, min(len(mask), i + 20000)):
            depth += (mask[k] in "([{") - (mask[k] in ")]}")
            if depth == 0:
                return k
        return len(mask)

    def _split(self, mask, a, b, sep):
        parts, depth, start = [], 0, a
        for k in range(a, b):
            depth += (mask[k] in "([{") - (mask[k] in ")]}")
            if mask[k] == sep and depth == 0:
                parts.append((start, k))
                start = k + 1
        return parts + [(start, b)]

    def url(self, f, expr, depth=0):
        """Biểu thức URL → chuỗi; phần động → `{}`, biến môi trường / base không rõ ở đầu → `{base}`."""
        expr = re.sub(r"\s+as\s+\w+$", "", expr.strip().rstrip("!"))
        if depth > 6 or not expr:
            return "{}"
        _, mask = lex(expr)
        parts = [expr[a:b].strip() for a, b in self._split(mask, 0, len(expr), "+")]
        if len(parts) > 1:
            return "".join(self.url(f, p, depth + 1) for p in parts)
        if expr[0] in "\"'" and expr[-1] == expr[0]:
            return expr[1:-1]
        if expr[0] == "`" and expr[-1] == "`":
            out, i = "", 1
            while i < len(expr) - 1:
                if expr[i:i + 2] == "${":
                    j = self._close(mask, i + 1)
                    out += self.url(f, expr[i + 2:j], depth + 1)
                    i = j + 1
                else:
                    out += expr[i]
                    i += 1
            return out
        if "import.meta.env" in expr or "process.env" in expr:
            return "{base}"
        if re.fullmatch(r"[\w$]+", expr):
            node = (f, expr) if expr in self.info[f]["chunks"] else \
                self.export(*self.info[f]["names"][expr]) if expr in self.info[f]["names"] else None
            if node and node[1] != "*":
                a, b = self.info[node[0]]["chunks"][node[1]]
                m = re.match(r"(?:export\s+)?const\s+[\w$]+\s*(?::[^=]+)?=\s*(.+?);?\s*$", self.src[node[0]][0][a:b], re.S)
                if m and "=>" not in m.group(1):
                    return self.url(node[0], m.group(1), depth + 1)
            m = re.search(rf"\bconst\s+{re.escape(expr)}\s*(?::[^=\n]+)?=\s*(.+)", self.src[f][0])  # hằng trong hàm / <script>
            if m and re.match(r"[`\"']|import\.meta", m.group(1)):
                return self.url(f, m.group(1).rstrip(" ;"), depth + 1)
            if re.search(r"base|url|host|origin|prefix", expr, re.I):
                return "{base}"
        return "{base}" if re.search(r"base_?url|baseURL|\.host|\.origin", expr, re.I) else "{}"

    def _calls(self, f):
        code, mask = self.src[f]
        out = []
        for m in CALL.finditer(mask):
            callee, verb = m.group(1), m.group(1).rsplit(".", 1)[-1]
            start = max(mask.rfind("\n", 0, m.start()) + 1, m.start() - 20)
            if re.search(r"\bfunction\s*\*?\s*$", mask[start:m.start()]):
                continue
            a = m.end()
            b = self._close(mask, a - 1)
            args = self._split(mask, a, b, ",")
            first = code[args[0][0]:args[0][1]].strip()
            if verb in ("WebSocket", "EventSource") and re.search(r"\bnew\s*$", mask[start:m.start()]):
                method, expr = ("WS" if verb == "WebSocket" else "GET"), first
            elif first.startswith("{") and HTTP_NAME.search(callee):  # request({ url, method })
                o = args[0][0] + code[args[0][0]:args[0][1]].index("{")
                props = {}
                for x, y in self._split(mask, o + 1, self._close(mask, o), ","):
                    k, _, v = code[x:y].partition(":")
                    props[k.strip()] = v.strip() or k.strip()
                if "url" not in props:
                    continue
                method, expr = props.get("method", "'GET'").strip("'\"` ").upper(), props["url"]
            elif "." in callee and verb in HTTP and not self._api_object(f, callee.split(".")[0]) and (HTTP_NAME.search(callee.rsplit(".", 1)[0]) or re.match(r"[\"'`](/|http|\$\{)", first)):
                method, expr = verb.upper(), first
            elif re.fullmatch(r"\$?fetch|use(Lazy)?Fetch|axios|request|apiFetch|http", verb) and first:
                opt = code[args[1][0]:args[1][1]] if len(args) > 1 else ""
                mm = re.search(r"\bmethod\s*:\s*[\"'](\w+)", opt)
                method, expr = (mm.group(1).upper() if mm else "GET"), first
            else:
                continue
            url = self.url(f, expr)
            chunk = next((n for n, (x, y) in self.info[f]["chunks"].items() if n != "default" and x <= m.start() < y), "*")
            out.append({"method": method, "url": url, "file": f, "line": mask.count("\n", 0, m.start()) + 1, "pos": m.start(),
                        "chunk": chunk, "member": self._member(f, chunk, m.start()), "client": callee.split(".")[0]})
        return out

    def _api_object(self, f, name):
        """`memberApi` = object / class tự viết gom các hàm gọi API → `memberApi.delete(id)` không phải lời gọi HTTP."""
        i = self.info[f]
        node = (f, name) if name in i["chunks"] else self.export(*i["names"][name]) if name in i["names"] else None
        if not node or node[1] == "*":
            return False
        a, b = self.info[node[0]]["chunks"][node[1]]
        return bool(re.match(r"(?:export\s+)?(?:default\s+)?(?:class\b|const\s+[\w$]+\s*(?::[^=]+)?=\s*\{)", self.src[node[0]][1][a:b]))

    def _member(self, f, chunk, pos):
        """Trong `const userApi = { list: () => ... }`: khóa chứa vị trí pos."""
        if chunk == "*":
            return None
        a, b = self.info[f]["chunks"][chunk]
        mask = self.src[f][1]
        m = re.match(r"(?:export\s+)?const\s+[\w$]+\s*(?::[^=]+)?=\s*\{", mask[a:b])
        if not m:
            return None
        o = a + m.end() - 1
        for x, y in self._split(mask, o + 1, self._close(mask, o), ","):
            if x <= pos < y:
                k = re.match(r"\s*(?:async\s+)?([\w$]+)", mask[x:y])
                return k.group(1) if k else None
        return None

    def refs(self, node, member=None):
        """Node → (lời gọi API ngay trong nó, node khác được nhắc tới)."""
        f, chunk = node
        i = self.info[f]
        a, b = i["chunks"][chunk] if chunk in i["chunks"] else (0, len(self.src[f][1]))
        calls = [c for c in self.calls if c["file"] == f and a <= c["pos"] < b and (not member or c["member"] in (None, member))]
        # không lần vào HTTP client (interceptor gọi refresh-token... không phải nghiệp vụ của màn hình)
        clients, out = {c["client"] for c in self.calls if c["file"] == f}, set()
        text = IMPORT.sub("", self.src[f][1][a:b])
        if chunk == "*" and f in self.template:  # component / hàm chỉ dùng trong template
            text += " " + re.sub(r"</?([\w-]+)", lambda m: " " + "".join(x[:1].upper() + x[1:] for x in m.group(1).split("-")) + " ",
                                 self.template[f])
        for m in WORD.finditer(text):
            w, sub = m.groups()
            if w in clients or w == chunk:
                continue
            t = self.export(*i["names"][w]) if w in i["names"] else (f, w) if chunk != "*" and w in i["chunks"] else None
            if t and t[0] not in self.routers:
                out.add((t, sub if any(c["file"] == t[0] and c["member"] == sub for c in self.calls) else None))
        if chunk == "*":
            out |= {(t, None) for k, v in i["names"].items() if k.startswith("import:") for t in [self.export(*v)] if t and t[0] not in self.routers}
        return calls, out

    def reach(self, start):
        """shortcut: store Pinia tính cả store (không tách theo action) — tách khi kết quả màn hình → API quá rộng."""
        seen, calls, todo = set(), {}, [(start, None)]
        while todo:
            key = todo.pop()
            if key in seen:
                continue
            seen.add(key)
            cs, nxt = self.refs(*key)
            calls.update({(c["file"], c["pos"]): c for c in cs})
            todo += nxt
        return list(calls.values()), sorted({k[0][0] for k in seen})

    # --- màn hình ---
    def screens(self):
        out = []
        for f in sorted(self.routers):
            code, mask = self.src[f]
            stack, objs = [], []
            for k, ch in enumerate(mask):
                if ch == "{":
                    stack.append(k)
                elif ch == "}" and stack:
                    objs.append((stack.pop(), k))
            routes = {}
            for a, b in objs:
                p = {}
                for x, y in self._split(mask, a + 1, b, ","):
                    k, _, v = code[x:y].partition(":")
                    p[k.strip()] = v.strip()
                if re.match(r"[\"'`]", p.get("path", "")) and p.keys() & {"component", "components", "children", "redirect"}:
                    routes[a] = (b, p)
            for a, (b, p) in sorted(routes.items()):
                ups = [x for x in sorted(routes) if x < a and routes[x][0] > b]
                path = ""
                for x in [*ups, a]:
                    seg = self.url(f, routes[x][1]["path"])
                    path = seg if seg.startswith("/") else path.rstrip("/") + "/" + seg if seg else path
                comp = p.get("component", "")
                dyn = re.search(r"import\(\s*['\"]([^'\"]+)", comp)
                name = re.match(r"[\w$]+", comp)
                target = self.module(f, dyn.group(1)) if dyn else \
                    self.info[f]["names"].get(name.group(0), (None,))[0] if name else None
                if not comp or "children" in p:
                    continue
                title = re.search(r"\btitle\s*:\s*[\"'`]([^\"'`\n]+)", p.get("meta", ""))
                rec = {"route": path or "/", "name": p.get("name", "").strip("'\"`"), "title": title.group(1) if title else "",
                       "component": target, "router": f, "line": code.count("\n", 0, a) + 1, "_calls": []}
                if target:
                    rec["_calls"], rec["files"] = self.reach((target, "*"))
                out.append(rec)
        return out


# ---------- Nối ----------
def segments(path):
    path = re.sub(r"^(?:https?|wss?)://[^/{]+", "", path.split("?")[0].split("#")[0])
    path = re.sub(r"^(?:\{base\}|\{\})+(?=/|$)", "", path)
    return [re.sub(r"\{[^}]*\}", "{}", s) for s in path.split("/") if s]


def match(call, endpoints):
    """→ (loại, [endpoint]). Path so từ cuối: phần thừa ở đầu là base URL / prefix, phải là chữ chứ không phải tham số."""
    fe, best, other = segments(call["url"]), [], []
    for e in endpoints:
        be = segments(e["path"])
        tail = fe[:len(be)] if "{" in e["path"] and ":path}" in e["path"] and len(fe) >= len(be) else fe
        n = min(len(be), len(tail))
        extra = (be[:-n] if n else be) + (tail[:-n] if n else tail)
        pairs = list(zip(be[-n:], tail[-n:])) if n else []
        if "{}" in extra or any(b != t and b != "{}" for b, t in pairs):
            continue
        lit = sum(b == t != "{}" for b, t in pairs)
        if not lit and (be or fe):
            continue
        hit = (lit, -sum(b != t for b, t in pairs), -len(extra), e)
        (best if e["method"] in (call["method"], "ANY") else other).append(hit)
    if not best:
        return ("method" if other else "none"), [h[3] for h in other]
    top = max(h[:3] for h in best)
    hits = [h[3] for h in best if h[:3] == top]
    return ("ambiguous" if len(hits) > 1 else "suffix" if top[2] else "exact"), hits


def vendored(root, f):
    """Thư viện chép sẵn / đã minify: trong public/ hoặc có dòng quá dài."""
    return "/public/" in "/" + f or ".min." in f or (not f.endswith(".vue") and any(len(x) > 5000 for x in read(root, f).splitlines()))


EXTRACT = {"screens": ("route", "component", "files"), "fe_calls": ("method", "url", "file", "line"),
           "endpoints": ("method", "path", "handler", "file", "line"), "jobs": ("name", "kind", "file", "line"), "tables": ()}


def extract(root, cmd):
    """Chạy lệnh trích dữ liệu của dự án → (dict, [lỗi])."""
    try:
        p = subprocess.run(cmd, shell=True, cwd=root, capture_output=True, text=True, timeout=600)
    except subprocess.TimeoutExpired:
        return {}, ["quá 600 giây"]
    if p.returncode:
        return {}, [f"exit {p.returncode}: {p.stderr[-1500:]}"]
    try:
        d = json.loads(p.stdout)
    except ValueError as e:
        return {}, [f"stdout không phải JSON: {e}"]
    if not isinstance(d, dict) or not d.keys() & EXTRACT.keys():
        return {}, [f"JSON phải là object có ít nhất một khóa: {', '.join(EXTRACT)}"]
    errs = [f"khóa lạ `{k}`" for k in d.keys() - EXTRACT.keys() - {"notes"}]
    size = {}

    def loc(where, file, line):
        if file not in size:
            size[file] = len(read(root, file).splitlines()) if os.path.isfile(os.path.join(root, file)) else None
        if size[file] is None:
            errs.append(f"{where}: không có file `{file}`")
        elif line is not None and not (isinstance(line, int) and 1 <= line <= size[file]):
            errs.append(f"{where}: dòng {line} nằm ngoài `{file}` ({size[file]} dòng)")

    for k, need in EXTRACT.items():
        v = d.get(k)
        if v is None:
            continue
        if not isinstance(v, dict if k == "tables" else list) or \
                not all(isinstance(x, dict) for x in (v.values() if k == "tables" else v)):
            errs.append(f"{k}: sai kiểu")
            continue
        for i, x in enumerate(v.items() if k == "tables" else v):
            where, x = (f"tables.{x[0]}", x[1]) if k == "tables" else (f"{k}[{i}]", x)
            miss = [n for n in need if x.get(n) is None]
            if miss:
                errs.append(f"{where}: thiếu {', '.join(miss)}")
                continue
            bad = [n for n in ("files", "tables", "depends", "columns", "fk") if not isinstance(x.get(n, []), list)]
            if bad:
                errs.append(f"{where}: {', '.join(bad)} phải là danh sách")
            elif x.get("file"):
                loc(where, x["file"], x.get("line"))
            if "method" in x:
                x["method"] = str(x["method"]).upper()
    return d, errs


def analyze(root, base=".", ext=None):
    """ext: dữ liệu của `extract` — khóa có mặt thay phần đọc sẵn."""
    ext = ext or {}
    prefix = os.path.normpath(base)
    files = [os.path.normpath(os.path.join(prefix, f)).replace(os.sep, "/") for f in list_files(os.path.join(root, base))]
    files = [f for f in files if not is_test(f) and os.path.isfile(os.path.join(root, f))]
    be = Backend(root, [f for f in files if f.endswith(".py")])
    endpoints, jobs, unmounted, dyn_routers = be.scan()
    if "endpoints" in ext:
        endpoints, unmounted, dyn_routers = [{"app": "", "summary": "", "depends": [], "tables": [], **e} for e in ext["endpoints"]], {}, []
    jobs = [{"tables": [], **j} for j in ext["jobs"]] if "jobs" in ext else jobs
    if "tables" in ext:
        be.tables = {n: {"model": None, "file": "?", "line": "?", **v} for n, v in ext["tables"].items()}
    fe = Frontend(root, [f for f in files if f.endswith(FE_EXT) and not f.endswith(".d.ts") and not vendored(root, f)])
    screens = fe.screens()
    if "fe_calls" in ext:
        fe.calls = ext["fe_calls"]
    if "screens" in ext:
        screens = [{"name": "", "title": "", **s} for s in ext["screens"]]
    if ext.keys() & {"screens", "fe_calls"}:
        for s in screens:
            s["_calls"] = [c for c in fe.calls if (c["screen"] == s["route"] if c.get("screen") else c["file"] in s.get("files", ()))]
    key = lambda e: f"{e['method']} {e['path']}"  # noqa: E731
    gaps = {"fe_dynamic_url": [], "fe_no_api": [], "fe_wrong_method": [], "fe_ambiguous": [], "api_unmounted": unmounted,
            "router_unresolved": dyn_routers, "py_syntax_error": be.broken, "extractor": [str(x) for x in ext.get("notes", [])],
            "no_backend": [], "no_frontend": []}
    if fe.calls and not endpoints:  # chưa đọc được backend: không được kết luận API thiếu
        gaps["no_backend"] = [f"{len(fe.calls)} lời gọi frontend chưa nối được — viết phần đọc backend (skills/adopt/extractor.md)"]
    if endpoints and not screens:
        gaps["no_frontend"] = ["không có frontend, hoặc stack chưa hỗ trợ — viết phần đọc frontend (skills/adopt/extractor.md)"]
    for c in fe.calls:
        where = f"{c['file']}:{c['line']} {c['method']} {c['url']}"
        # không còn đoạn chữ nào, hoặc đoạn cuối ghép dở (`${BASE}${path}`, `/auth${path}`) → hàm bọc, không đoán
        if re.search(r"[^/{}]\{\}$", c["url"]) and match({**c, "url": c["url"][:-2]}, endpoints)[0] in ("exact", "suffix"):
            c["url"] = c["url"][:-2]  # `/user-projects${query}`: phần đuôi là query string
        segs = segments(c["url"])
        if not [s for s in segs if s != "{}"] or (segs[-1] != "{}" and segs[-1].endswith("{}")):
            c["match"], c["api"] = "dynamic", []
            gaps["fe_dynamic_url"].append(where)
            continue
        if not endpoints:
            c["match"], c["api"] = "no_backend", []
            continue
        c["match"], hits = match(c, endpoints)
        c["api"] = sorted({key(e) for e in hits}) if c["match"] != "method" else []
        name = {"none": "fe_no_api", "method": "fe_wrong_method", "ambiguous": "fe_ambiguous"}.get(c["match"])
        if name:
            gaps[name].append(where + (" ↔ " + ", ".join(sorted({key(e) for e in hits})) if hits else ""))
    for s in screens:
        s["api"] = sorted({a for c in s.pop("_calls") for a in c["api"]})
    called = {a for c in fe.calls for a in c["api"]}
    for e in endpoints:
        e["screens"] = sorted({s["route"] for s in screens if key(e) in s["api"]})
    gaps["api_no_fe"] = sorted({key(e) for e in endpoints} - called) if fe.calls else []
    gaps["api_called_outside_screens"] = sorted(called - {a for s in screens for a in s["api"]})
    used = {t for x in endpoints + jobs for t in x["tables"]}
    tables = {t: be.tables.get(t, {"model": None}) for t in sorted(set(be.tables) | used)}
    gaps["table_unused"] = sorted(set(be.tables) - used)
    calls = [{k: v for k, v in c.items() if k not in ("pos", "client")} for c in fe.calls]
    return {"screens": screens, "endpoints": sorted(endpoints, key=lambda e: (e["app"], e["path"], e["method"])),
            "jobs": jobs, "tables": tables, "fe_calls": calls, "gaps": gaps}


def to_markdown(m):
    cell = lambda x: str(x).replace("|", "\\|").replace("\n", " ") or "—"  # noqa: E731
    row = lambda *xs: "| " + " | ".join(cell(x) for x in xs) + " |"  # noqa: E731
    out = ["# Bản đồ hệ thống", "", "Sinh bởi `scripts/system_map.py` — không sửa tay. Phân tích tĩnh: thiếu liên kết ≠ không có, xem mục Chưa rõ.",
           "", f"## Màn hình ({len(m['screens'])})", "", "| Route | Tiêu đề | Component | API |", "|---|---|---|---|"]
    out += [row(s["route"], s["title"] or s["name"], s["component"] or "?", ", ".join(s["api"])) for s in m["screens"]]
    out += ["", f"## API ({len(m['endpoints'])})", "", "| API | Mô tả | Hàm xử lý | Depends | Bảng | Màn hình |", "|---|---|---|---|---|---|"]
    out += [row(f"{e['method']} {e['path']}", e["summary"], f"{e['file']}:{e['line']} {e['handler']}", ", ".join(e["depends"]),
                ", ".join(e["tables"]), ", ".join(e["screens"])) for e in m["endpoints"]]
    out += ["", f"## Job / script ({len(m['jobs'])})", "", "| Tên | Loại | Vị trí | Bảng |", "|---|---|---|---|"]
    out += [row(j["name"], j["kind"], f"{j['file']}:{j['line']}", ", ".join(j["tables"])) for j in m["jobs"]]
    out += ["", f"## Bảng ({len(m['tables'])})", "", "| Bảng | Model | Cột | FK tới |", "|---|---|---|---|"]
    out += [row(t, f"{v['model']} ({v['file']}:{v['line']})" if v["model"] else "", len(v.get("columns", [])) or "",
                ", ".join(v.get("fk", []))) for t, v in m["tables"].items()]
    out += ["", "## Chưa rõ", ""]
    for k, label in GAP_LABEL.items():
        g = m["gaps"][k]
        items = [f"{r}: {', '.join(v)}" for r, v in g.items()] if isinstance(g, dict) else g
        if items:
            out += [f"### {label} ({len(items)})", "", *[f"- {x}" for x in items], ""]
    return "\n".join(out).rstrip() + "\n"


GAP_LABEL = {"fe_no_api": "Frontend gọi API không thấy ở backend", "fe_wrong_method": "Frontend gọi sai method",
             "fe_ambiguous": "Khớp nhiều API", "fe_dynamic_url": "URL tính lúc chạy, chưa nối được",
             "api_no_fe": "API không thấy frontend gọi", "api_called_outside_screens": "API được gọi nhưng không từ màn hình nào (layout, guard, code chết)",
             "api_unmounted": "Router không được include vào app", "router_unresolved": "include_router không phân giải được",
             "extractor": "Script của dự án báo chưa phân giải được", "no_backend": "Không đọc được API backend",
             "no_frontend": "Không đọc được màn hình frontend", "table_unused": "Model không thấy API / job nào dùng", "py_syntax_error": "File Python không parse được"}


def main(argv):
    root, base, args = project_dir(), None, iter(argv)
    for a in args:
        if a == "--root":
            root = next(args)
        elif a.startswith("-"):
            print(__doc__)
            return 2
        else:
            base = a
    root = os.path.abspath(root)
    profile, ext = load_yaml(sdlc_path(root, "profile.yaml")), {}
    base = os.path.relpath(os.path.join(root, base or get(profile, "paths.source", ".") or "."), root)
    cmd = get(profile, "stack.commands.system_map", "")
    if cmd:
        ext, errs = extract(root, cmd)
        print(f"system_map của dự án: {cmd} → {'lỗi' if errs else ', '.join(sorted(ext))}", file=sys.stderr if errs else sys.stdout)
        if errs:
            print("\n".join(f"  {e}" for e in errs[:30]), file=sys.stderr)
            return 1
    m = analyze(root, base, ext)
    if not m["endpoints"] and not m["screens"]:
        print(f"không thấy màn hình hay API nào trong {base} (đọc sẵn: FastAPI, vue-router) — stack khác: skills/adopt/extractor.md", file=sys.stderr)
        return 2
    os.makedirs(sdlc_path(root, "index"), exist_ok=True)
    with open(sdlc_path(root, "index", "system-map.json"), "w", encoding="utf-8") as fh:
        json.dump(m, fh, ensure_ascii=False, indent=1)
    with open(sdlc_path(root, "index", "system-map.md"), "w", encoding="utf-8") as fh:
        fh.write(to_markdown(m))
    print(f"system-map: {len(m['screens'])} màn hình, {len(m['endpoints'])} API, {len(m['jobs'])} job/script, {len(m['tables'])} bảng, "
          f"{len(m['fe_calls'])} lời gọi FE → .sdlc/index/system-map.md")
    for k, label in GAP_LABEL.items():
        if m["gaps"][k]:
            print(f"  {label}: {len(m['gaps'][k])}")
    return 0


def _selfcheck():
    import shutil
    import tempfile
    src = {
        "be/main.py": "from fastapi import FastAPI\nfrom core import settings\nfrom api import users, dead\n"
                      "def create_app():\n    app = FastAPI()\n    prefix = settings.prefix\n    app.include_router(users.router, prefix=prefix)\n    return app\n",
        "be/core.py": "class Settings:\n    prefix: str = '/v1'\nsettings = Settings()\n",
        "be/models.py": "class User(Base):\n    __tablename__ = 'users'\n    id = Column(Integer)\n    org = Column(ForeignKey('orgs.id'))\n",
        "be/repo.py": "import os\nfrom models import User\nT = os.getenv('AUDIT', 'audit')\n"
                      "class Base:\n    def __init__(self, table_name): self.t = table_name\n    def add(self): pass\n"
                      "class AuditRepo(Base):\n    TABLE_NOTICE = 'note'\n    def __init__(self): super().__init__(T)\n"
                      "class UserRepo:\n    def all(self): return select(User)\n"
                      "    def log(self):\n        'Update the thing from a list and set it.'\n        return text('INSERT INTO logs (a) VALUES (1)')\n",
        "be/service.py": "from repo import UserRepo, AuditRepo\naudit = AuditRepo()\nclass Svc:\n    def __init__(self, r: UserRepo): self.r = r\n"
                         "    def list(self): return self.r.all()\n    def save(self):\n        self.r.log()\n        audit.add()\n",
        "be/api/__init__.py": "",
        "be/api/dead.py": "from fastapi import APIRouter\nrouter = APIRouter()\n@router.get('/dead')\ndef d(): pass\n",
        # hai handler trùng tên: cả hai endpoint phải còn
        "be/api/users.py": "from fastapi import APIRouter, Depends\nfrom service import Svc\nrouter = APIRouter(prefix='/users')\n"
                           "@router.get('')\nasync def h(s: Svc = Depends(get), u=Depends(auth)): return s.list()\n"
                           "@router.post('/{uid}/save')\nasync def h(uid, s: Svc = Depends(get)): return s.save()\n",
        "fe/package.json": "{}", "fe/tsconfig.json": '{"compilerOptions": {"paths": {"@/*": ["src/*"]}}}',
        "fe/src/router/index.ts": "const routes = [{ path: '/u', component: L, children: [\n  { path: 'list', meta: { title: 'Users' }, component: () => import('@/v/Users.vue') }] }]\ncreateRouter({ routes })\n",
        "fe/src/api/user.ts": "import http from './http'\nconst BASE = `${import.meta.env.VITE_URL}/users`\nexport const userApi = {\n  list: () => http.get<T[]>(BASE),\n"
                              "  save: (id: number) => http.post(`${BASE}/${id}/save`),\n  gone: () => http.delete('/nope'), // it's a comment\n}\n",
        "fe/src/api/http.ts": "export default axios.create({})\n",
        "fe/src/v/Users.vue": "<script setup lang='ts'>\nimport Row from './SaveRow.js'\nimport SaveRow from './SaveRow.vue'\nimport { userApi } from '@/api/user'\nuserApi.list()\n</script>\n<template><save-row/></template>\n",
        "fe/src/v/SaveRow.vue": "<template><a @click=\"userApi.save(1)\">don't</a></template>\n<script setup>\nimport { userApi } from '../api/user'\n</script>\n",
    }
    d = tempfile.mkdtemp()
    try:
        for f, t in src.items():
            os.makedirs(os.path.dirname(os.path.join(d, f)), exist_ok=True)
            open(os.path.join(d, f), "w").write(t)
        m = analyze(d)
        eps = {f"{e['method']} {e['path']}": e for e in m["endpoints"]}
        assert set(eps) == {"GET /v1/users", "POST /v1/users/{uid}/save"}, set(eps)
        assert eps["GET /v1/users"]["tables"] == ["users"] and eps["GET /v1/users"]["depends"] == ["get", "auth"], eps
        assert eps["POST /v1/users/{uid}/save"]["tables"] == ["audit", "logs"], eps
        assert m["tables"]["users"]["columns"] == ["id", "org"] and m["tables"]["users"]["fk"] == ["orgs"]
        assert m["gaps"]["api_unmounted"] == {"be/api/dead.py (router)": ["GET /dead"]}, m["gaps"]
        [s] = m["screens"]
        assert (s["route"], s["title"]) == ("/u/list", "Users") and s["api"] == sorted(eps), s  # save chỉ gọi trong template component con
        assert len(m["gaps"]["fe_no_api"]) == 1 and "/nope" in m["gaps"]["fe_no_api"][0], m["gaps"]
        assert main(["--root", d]) == 0 and "| /u/list | Users |" in open(sdlc_path(d, "index", "system-map.md")).read()
        # backend stack khác: script của dự án chỉ đưa phần backend, frontend vẫn đọc sẵn
        assert not analyze(d, "fe")["gaps"]["fe_no_api"] and analyze(d, "fe")["gaps"]["no_backend"]
        ep = {"method": "get", "path": "/users", "handler": "UserCtl.list", "file": "be/repo.py", "line": 1, "tables": ["users"]}
        os.makedirs(sdlc_path(d), exist_ok=True)
        open(sdlc_path(d, "profile.yaml"), "w").write("paths:\n  source: fe\nstack:\n  commands:\n    system_map: cat out.json\n")

        def run(**out):
            json.dump(out, open(os.path.join(d, "out.json"), "w"))
            return main(["--root", d])
        assert run(endpoints=[ep], tables={"users": {"columns": ["id"]}}, notes=["x"]) == 0
        m = json.load(open(sdlc_path(d, "index", "system-map.json")))
        assert m["screens"][0]["api"] == ["GET /users"] and m["endpoints"][0]["screens"] == ["/u/list"], m
        assert m["gaps"]["extractor"] == ["x"] and len(m["gaps"]["fe_no_api"]) == 2, m["gaps"]
        assert run(endpoints=[{**ep, "line": 999}]) == run(endpoints=[{**ep, "file": "no.java"}]) == run(endpoints=[{"path": "/x"}]) == run(foo=[]) == 1
        assert run(endpoints=[{**ep, "method": "ANY"}]) == 0
        assert json.load(open(sdlc_path(d, "index", "system-map.json")))["screens"][0]["api"] == ["ANY /users"]
        # frontend stack khác; lời gọi có `screen` chỉ thuộc màn hình đó dù chung file
        assert run(endpoints=[ep], screens=[{"route": r, "component": "R", "files": ["fe/src/api/user.ts"]} for r in ("/r", "/q")],
                   fe_calls=[{"method": "GET", "url": "/users", "file": "fe/src/api/user.ts", "line": 1, "screen": "/r"}]) == 0
        assert [s["api"] for s in json.load(open(sdlc_path(d, "index", "system-map.json")))["screens"]] == [["GET /users"], []]
    finally:
        shutil.rmtree(d)
    ep = lambda *ps: [{"method": "GET", "path": p} for p in ps]  # noqa: E731
    hit = lambda u, *ps: (lambda r: (r[0], [e["path"] for e in r[1]]))(match({"method": "GET", "url": u}, ep(*ps)))  # noqa: E731
    assert hit("/users/me", "/users/{id}", "/users/me") == ("exact", ["/users/me"])
    assert hit("{base}/users/{}?x=1", "/v1/users/{id}", "/v1/posts/{id}") == ("suffix", ["/v1/users/{id}"])
    assert hit("/a/ws/{}", "/x/ws/{id}")[0] == "none"
    assert match({"method": "POST", "url": "/a"}, ep("/a"))[0] == "method"


if __name__ == "__main__":
    if sys.argv[1:] == ["--selfcheck"]:
        _selfcheck()
        print("ok")
        sys.exit(0)
    sys.exit(main(sys.argv[1:]))
