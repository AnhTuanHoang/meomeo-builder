"""Quét bảo mật bằng tool có sẵn, gom về một định dạng, ghi báo cáo cho gate.

    python3 security_scan.py [deps] [sast] [secret] [dast] [--target URL ...] [--root .] [--json]
    python3 security_scan.py --accept-known [--root .]

Không ghi loại → deps sast secret (dast phải gọi rõ: nó gửi request tới app đang chạy).
  deps     osv-scanner v2   lockfile / manifest → lỗ hổng đã biết, package độc hại (gửi tên + phiên bản package tới osv.dev)
  sast     semgrep          source code (tải rule từ semgrep.dev, không gửi code)
  secret   trivy            key / token trong source; file bị .gitignore thì bỏ qua
  dast     nuclei           app đang chạy; chỉ localhost hoặc host trong security.dast.allow_hosts.
                            Env SECURITY_DAST_HEADER ("Authorization: Bearer ...") → quét sau đăng nhập
Báo cáo: <paths.test_design>/test-reports/security/<loại>.json + .md. Trạng thái:
  ok           quét xong (sạch hay không: xem findings)
  empty        deps: không thấy lockfile / manifest nào → KHÔNG phải là sạch
  incomplete   hết giờ / tool lỗi giữa chừng, findings chỉ là một phần
  missing      tool chưa cài
  error        không quét được (target chết, target không được phép, tool lỗi)
Mức: CVSS ≥ 9 critical · ≥ 7 major · còn lại minor; package độc hại (MAL-) critical; deps không có điểm → major.
Chấp nhận rủi ro / báo nhầm: cơ chế của chính tool — osv-scanner.toml, `# nosemgrep: <rule>`, .trivyignore,
security.dast.exclude_ids.
--accept-known (hệ thống có sẵn, /sdlc-builder:adopt): ghi phát hiện chặn trong báo cáo deps / sast hiện có vào
.sdlc/security-known.json → gate chỉ cảnh báo chúng, vẫn chặn phát hiện mới. Không nhận package độc hại, secret, dast.
Hook hỏi người dùng trước khi ghi.
Exit: 0 không có phát hiện MỚI thuộc review.block_on · 1 có · 2 không có nhưng còn loại quét chưa trọn vẹn.
"""
import datetime
import hashlib
import ipaddress
import json
import os
import re
import signal
import ssl
import subprocess
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sdlc_common as c  # noqa: E402

KINDS = ("deps", "sast", "secret", "dast")
TOOL = {"deps": "osv-scanner", "sast": "semgrep", "secret": "trivy", "dast": "nuclei"}
LEVEL = {"error": "major", "warning": "minor", "note": "minor", "none": "minor"}
RANK = ("critical", "major", "minor")
URL = re.compile(r"https?://[\w.\-\[\]:]+(?:[/?][^\s\\]*)?")
FIXED = re.compile(r"^\|\s*[\w-]+\s*\|\s*([^|]+?)\s*\|\s*([\w.][^|]*?)\s*\|\s*$", re.M)


def run(cmd, cwd, timeout):
    """→ (exit code | None khi hết giờ, đuôi log). stdin đóng: nuclei / semgrep chờ stdin mãi nếu không phải tty."""
    with tempfile.TemporaryFile() as log:
        p = subprocess.Popen(cmd, cwd=cwd, stdin=subprocess.DEVNULL, stdout=log, stderr=log, start_new_session=True)
        try:
            code = p.wait(timeout)
        except subprocess.TimeoutExpired:
            code = None
        finally:
            if p.poll() is None:  # cả tiến trình con (semgrep-core...)
                os.killpg(p.pid, signal.SIGKILL) if hasattr(os, "killpg") else p.kill()
                p.wait()
        log.seek(0)
        return code, log.read().decode("utf-8", "replace")[-1500:].strip()


# ---------- đọc kết quả ----------

def severity(kind, rule_id, score, level):
    if rule_id.startswith("MAL-"):
        return "critical"
    try:
        s = float(score)
        return "critical" if s >= 9 else "major" if s >= 7 else "minor"
    except (TypeError, ValueError):
        return "major" if kind == "deps" else LEVEL.get(level, "minor")


def parse_sarif(kind, data, root):
    """→ (findings, số phát hiện đã được bỏ qua trong code)."""
    out, suppressed, seen, base = [], 0, set(), os.path.realpath(root)
    for r in data.get("runs") or []:
        rules = {x.get("id"): x for x in r["tool"]["driver"].get("rules") or []}
        for x in r.get("results") or []:
            if x.get("suppressions"):
                suppressed += 1
                continue
            rid = str(x.get("ruleId") or "?")
            rule = rules.get(rid, {})
            loc = ((x.get("locations") or [{}])[0]).get("physicalLocation") or {}
            path = urllib.parse.unquote((loc.get("artifactLocation") or {}).get("uri") or "")
            if path.startswith("file://"):
                path = os.path.relpath(path[7:], base)
            msg = " ".join(str((x.get("message") or {}).get("text") or "").split())[:300]
            f = {"rule": rid, "where": path + (f":{loc['region']['startLine']}" if kind != "deps" and loc.get("region") else ""),
                 "severity": severity(kind, rid, (rule.get("properties") or {}).get("security-severity"),
                                      x.get("level") or (rule.get("defaultConfiguration") or {}).get("level")),
                 "msg": msg}
            if kind == "deps":
                text = (rule.get("help") or {}).get("markdown") or ""
                fixed = [(p, v) for p, v in FIXED.findall(text.partition("### Fixed Versions")[2]) if f"'{p}@" in msg]
                f["fix"] = fixed[0][1] if fixed else ""
            key = (f["rule"], f["where"], msg)
            if key not in seen:
                seen.add(key)
                out.append(f)
    return out, suppressed


def parse_nuclei(text):
    """JSONL chứ không SARIF: SARIF của nuclei không có URL. Không lưu request / response (có thể chứa token)."""
    out = {}
    for line in text.splitlines():
        try:
            x = json.loads(line)
        except ValueError:
            continue
        info = x.get("info") or {}
        name = x.get("template-id", "?") + (f":{x['matcher-name']}" if x.get("matcher-name") else "")
        sev = {"critical": "critical", "high": "major"}.get(str(info.get("severity")).lower(), "minor")
        out[(name, x.get("matched-at"))] = {"rule": name, "where": x.get("matched-at") or x.get("host") or "",
                                            "severity": sev, "msg": info.get("name") or ""}
    return list(out.values())


def drop_gitignored(root, findings):
    """.env không commit chứa secret là đúng chỗ; .env đã commit thì check-ignore không liệt kê → vẫn báo."""
    paths = {f["where"].rsplit(":", 1)[0] for f in findings}
    try:
        out = subprocess.run(["git", "check-ignore", "-z", "--stdin"], cwd=root, input="\0".join(paths).encode(),
                             capture_output=True, timeout=60).stdout.decode("utf-8", "replace")
    except (OSError, subprocess.SubprocessError):
        return findings
    ignored = set(out.split("\0"))
    return [f for f in findings if f["where"].rsplit(":", 1)[0] not in ignored]


# ---------- DAST: chỉ bắn vào nơi được phép ----------

def target_error(url, allow):
    if not URL.fullmatch(url):
        return f"{url}: URL không hợp lệ"
    try:
        host = (urllib.parse.urlsplit(url).hostname or "").lower()
    except ValueError:
        return f"{url}: URL không hợp lệ"
    try:
        local = ipaddress.ip_address(host).is_loopback
    except ValueError:
        local = host == "localhost"
    if local or host in {str(a).lower() for a in allow}:
        return None
    return f"{url}: host `{host}` không phải localhost và không có trong security.dast.allow_hosts"


def unreachable(url):
    """nuclei thoát 0, không phát hiện gì khi target chết → phải tự kiểm."""
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *a):
            return None
    op = urllib.request.build_opener(NoRedirect, urllib.request.ProxyHandler({}),
                                     urllib.request.HTTPSHandler(context=ssl._create_unverified_context()))
    try:
        op.open(url, timeout=10).close()
    except urllib.error.HTTPError:
        return None  # có trả lời
    except (OSError, ValueError) as e:
        return f"{url}: không kết nối được ({e})"
    return None


def scan_dast(root, config, targets, timeout, tmp):
    targets = targets or c.get(config, "security.dast.targets", []) or []
    if not targets:
        return {"status": "error", "detail": "chưa có target: --target URL hoặc security.dast.targets"}
    allow = c.get(config, "security.dast.allow_hosts", []) or []
    bad = [e for e in (target_error(t, allow) for t in targets) if e] or [e for e in map(unreachable, targets) if e]
    if bad:
        return {"status": "error", "detail": "; ".join(bad), "targets": targets}
    lst = os.path.join(tmp, "targets.txt")  # file, không -u: nuclei tách -u theo dấu phẩy
    with open(lst, "w", encoding="utf-8") as f:
        f.write("\n".join(targets) + "\n")
    base = ["nuclei", "-list", lst, "-no-interactsh", "-disable-update-check", "-disable-redirects", "-no-stdin",
            "-no-color", "-silent", "-rate-limit", str(c.get(config, "security.dast.rate_limit", 50)),
            "-exclude-tags", "intrusive,dos,brute-force"]
    if os.environ.get("SECURITY_DAST_HEADER"):
        base += ["-header", os.environ["SECURITY_DAST_HEADER"]]
    skip = c.get(config, "security.dast.exclude_ids", []) or []
    if skip:
        base += ["-exclude-id", ",".join(map(str, skip))]
    runs = [["-tags", ",".join(c.get(config, "security.dast.tags", ["misconfig", "exposure"]))]]
    if c.get(config, "security.dast.active", False):
        runs.append(["-dast"])  # chèn payload XSS / SQLi / LFI... vào tham số của URL target
    found, problems = [], []
    for i, extra in enumerate(runs):
        out = os.path.join(tmp, f"nuclei{i}.jsonl")
        code, log = run(base + extra + ["-jsonl-export", out], root, timeout)
        if os.path.isfile(out):
            found += parse_nuclei(open(out, encoding="utf-8", errors="replace").read())
        if code != 0:
            problems.append(f"{' '.join(extra)}: " + (f"quá {timeout}s" if code is None else f"exit {code}: {log[-400:]}"))
    return {"status": "incomplete" if problems else "ok", "detail": "; ".join(problems), "findings": found,
            "targets": targets, "active": len(runs) > 1}


# ---------- chạy ----------

def scan(kind, root, config, targets=()):
    timeout = int(c.get(config, "security.timeout_seconds", 900))
    with tempfile.TemporaryDirectory() as tmp:
        try:
            if kind == "dast":
                return scan_dast(root, config, list(targets), timeout, tmp)
            out = os.path.join(tmp, "out.sarif")
            if kind == "deps":
                cmd = ["osv-scanner", "scan", "source", "-r", ".", "--format", "sarif", "--output-file", out]
            elif kind == "sast":
                cmd = ["semgrep", "scan", "--metrics=off", "--disable-version-check", "--quiet", "--sarif", "--output", out]
                for r in c.get(config, "security.sast.rulesets", ["p/default"]) or ["p/default"]:
                    cmd += ["--config", str(r)]
                cmd.append(".")
            else:
                cmd = ["trivy", "fs", "--scanners", "secret", "--quiet", "--format", "sarif", "--output", out]
                for d in ("node_modules", ".venv", "venv"):
                    cmd += ["--skip-dirs", f"**/{d}"]
                cmd.append(".")
            code, log = run(cmd, root, timeout)
        except FileNotFoundError:
            return {"status": "missing", "detail": f"chưa cài `{TOOL[kind]}`"}
        if kind == "deps" and code == 128:
            return {"status": "empty", "detail": "không thấy lockfile / manifest nào osv-scanner đọc được"}
        try:
            data = json.load(open(out, encoding="utf-8"))
        except (OSError, ValueError):
            return {"status": "error", "detail": f"quá {timeout}s" if code is None else f"exit {code}: {log}"}
    found, suppressed = parse_sarif(kind, data, root)
    if kind == "secret":
        found = drop_gitignored(root, found)
    ok = code in ((0, 1) if kind == "deps" else (0,)) and all(
        i.get("executionSuccessful", True) for r in data.get("runs") or [] for i in r.get("invocations") or [])
    return {"status": "ok" if ok else "incomplete", "detail": "" if ok else f"exit {code}: {log}",
            "findings": found, "suppressed": suppressed}


def tree_sha(root, profile):
    """Vân tay source (bỏ .sdlc, docs, test-design, *.md) — báo cáo quét cho code cũ thì gate biết. Không có git → None."""
    skip = tuple(str(p).strip("/") + "/" for p in (".sdlc", c.get(profile, "paths.docs", "docs"),
                                                   c.get(profile, "paths.test_design", "test-design")))
    try:
        p = subprocess.run(["git", "ls-files", "-z", "-co", "--exclude-standard"], cwd=root, capture_output=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return None
    if p.returncode != 0:
        return None
    h = hashlib.sha256()
    for f in sorted(set(p.stdout.decode("utf-8", "surrogateescape").split("\0"))):
        full = os.path.join(root, f)
        if f and not f.startswith(skip) and not f.endswith(".md") and os.path.isfile(full):
            with open(full, "rb") as fh:
                h.update(f.encode("utf-8", "surrogateescape") + b"\0" + hashlib.sha256(fh.read()).digest())
    return h.hexdigest()


def report_dir(root, profile):
    return os.path.join(root, c.get(profile, "paths.test_design", "test-design"), "test-reports", "security")


def markdown(r):
    cell = lambda s: str(s).replace("|", "\\|")  # noqa: E731
    n = {s: sum(f["severity"] == s for f in r["findings"]) for s in RANK}
    head = [f"# Quét bảo mật — {r['kind']} ({r['tool']})", "",
            f"Ngày: {r['date']} · Trạng thái: **{r['status']}** {r['detail']}".rstrip(),
            f"Phát hiện: {n['critical']} critical · {n['major']} major · {n['minor']} minor"
            f" · đã bỏ qua trong code: {r.get('suppressed', 0)}", ""]
    if r["findings"]:
        head += ["| # | Mức | Rule | Vị trí | Vấn đề | Bản vá |", "|---|---|---|---|---|---|"]
        head += [f"| {i} | {f['severity']} | {cell(f['rule'])} | {cell(f['where'])} | {cell(f['msg'])} | {cell(f.get('fix', ''))} |"
                 for i, f in enumerate(r["findings"], 1)]
    return "\n".join(head) + "\n"


def scan_all(root, kinds, targets=()):
    profile, config, _ = c.load_project(root)
    sha = tree_sha(root, profile)  # trước khi quét: code sửa trong lúc quét → báo cáo cũ
    with ThreadPoolExecutor() as ex:
        results = list(ex.map(lambda k: scan(k, root, config, targets), kinds))
    d = report_dir(root, profile)
    os.makedirs(d, exist_ok=True)
    out = []
    for k, r in zip(kinds, results):
        r = {"kind": k, "tool": TOOL[k], "date": datetime.date.today().isoformat(), "tree": sha, "detail": "", "findings": [], **r}
        r["findings"].sort(key=lambda f: (RANK.index(f["severity"]), f["where"], f["rule"]))
        with open(os.path.join(d, k + ".json"), "w", encoding="utf-8") as f:
            json.dump(r, f, ensure_ascii=False, indent=1)
        with open(os.path.join(d, k + ".md"), "w", encoding="utf-8") as f:
            f.write(markdown(r))
        out.append(r)
    return out


def blocking(config, r):
    block = c.get(config, "review.block_on", ["critical", "major"]) or []
    return [f for f in r["findings"] if f["severity"] in block]


# ---------- nợ đã biết của hệ thống có sẵn ----------

KNOWN = "security-known.json"
KNOWN_KINDS = ("deps", "sast")


def known_key(kind, f):
    """Bỏ số dòng: sửa chỗ khác trong file không biến nợ cũ thành phát hiện mới. Số lượng mỗi khóa vẫn được đếm."""
    return "|".join((kind, f["rule"], f["where"].rsplit(":", 1)[0] if kind == "sast" else f["where"]))


def new_blocking(root, config, r):
    """Phát hiện chặn chưa nằm trong danh sách nợ đã biết."""
    bad = blocking(config, r)
    if r["kind"] not in KNOWN_KINDS:
        return bad
    try:
        with open(c.sdlc_path(root, KNOWN), encoding="utf-8") as fh:
            left = dict(json.load(fh)["findings"])
    except (OSError, ValueError, KeyError, TypeError):
        return bad
    out = []
    for f in bad:
        k = known_key(r["kind"], f)
        if left.get(k, 0) > 0 and not f["rule"].startswith("MAL-"):
            left[k] -= 1
        else:
            out.append(f)
    return out


def accept_known(root, profile, config):
    counts = {}
    for k in KNOWN_KINDS:
        try:
            with open(os.path.join(report_dir(root, profile), k + ".json"), encoding="utf-8") as fh:
                r = json.load(fh)
        except (OSError, ValueError):
            print(f"{k}: chưa có báo cáo — quét trước", file=sys.stderr)
            return 2
        if r["status"] not in ("ok", "empty"):
            print(f"{k}: báo cáo {r['status']} — quét lại cho trọn vẹn trước", file=sys.stderr)
            return 2
        for f in blocking(config, r):
            if not f["rule"].startswith("MAL-"):
                counts[known_key(k, f)] = counts.get(known_key(k, f), 0) + 1
    with open(c.sdlc_path(root, KNOWN), "w", encoding="utf-8") as fh:
        json.dump({"date": datetime.date.today().isoformat(), "findings": dict(sorted(counts.items()))}, fh,
                  ensure_ascii=False, indent=1)
    print(f"Đã ghi {sum(counts.values())} phát hiện vào .sdlc/{KNOWN}")
    return 0


# ---------- gate ----------

def gate(root, profile, config, phase):
    """→ (status, detail). Phát hiện chặn trong báo cáo đã có → fail ở mọi pha.
    release: loại trong security.required phải có báo cáo trọn vẹn cho đúng code hiện tại; pha khác chỉ cảnh báo."""
    fail, warn, sha, seen = [], [], None, False
    required = c.get(config, "security.required", ["deps", "sast"]) or []
    for k in KINDS:
        strict = fail if phase == "release" and k in required else warn
        try:
            r = json.load(open(os.path.join(report_dir(root, profile), k + ".json"), encoding="utf-8"))
            bad = new_blocking(root, config, r)
            old = len(blocking(config, r)) - len(bad)
        except FileNotFoundError:
            if strict is fail:
                fail.append(f"{k}: chưa quét")
            continue
        except (OSError, ValueError, KeyError, TypeError):
            strict.append(f"{k}: báo cáo hỏng")
            continue
        sha, seen = sha or tree_sha(root, profile), True
        if bad:
            fail.append(f"{k}: {len(bad)} phát hiện chặn (" + ", ".join(f["rule"] for f in bad[:3]) + ")")
        if old:
            warn.append(f"{k}: {old} phát hiện đã biết, chưa xử lý")
        if r.get("status") == "empty":
            warn.append(f"{k}: {r.get('detail')}")
        elif r.get("status") != "ok":
            strict.append(f"{k}: {r.get('status')} — {str(r.get('detail'))[:120]}")
        if r.get("tree") != sha:
            strict.append(f"{k}: code đã đổi sau lần quét {r.get('date')}")
    tail = " → /sdlc-builder:security" if fail or warn else ""
    return "fail" if fail else "warn" if warn else "pass" if seen else "skip", "; ".join(fail + warn) + tail


def main(argv):
    root, targets, kinds, as_json, accept, it = os.getcwd(), [], [], False, False, iter(argv)
    for a in it:
        if a in ("--root", "--target"):
            v = next(it, None)
            if v is None:
                print(f"{a} thiếu giá trị", file=sys.stderr)
                return 2
            if a == "--root":
                root = os.path.abspath(v)
            else:
                targets.append(v)
        elif a == "--json":
            as_json = True
        elif a == "--accept-known":
            accept = True
        elif a in KINDS:
            kinds.append(a)
        else:
            print(__doc__)
            return 2
    profile, config, _ = c.load_project(root)
    if accept:
        return accept_known(root, profile, config)
    res = scan_all(root, list(dict.fromkeys(kinds)) or ["deps", "sast", "secret"], targets)
    if as_json:
        print(json.dumps(res, ensure_ascii=False, indent=1))
    else:
        print("\n".join(markdown(r) for r in res))
    if any(new_blocking(root, config, r) for r in res):
        return 1
    return 2 if any(r["status"] not in ("ok", "empty") for r in res) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
