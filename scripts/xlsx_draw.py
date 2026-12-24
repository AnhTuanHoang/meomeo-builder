"""Vẽ lại UI / sơ đồ từ Markdown lên sheet Excel (dùng bởi md2xlsx.py).

- Wireframe ASCII → vẽ bằng ô (方眼紙: 1 ký tự = 1 ô, chữ CJK = 2 ô):
    khung  ┌─┐ │ └─┘ (hoặc +-+ |)    → viền ô; chữ trên cạnh trên khung = tiêu đề nhóm
    ├────┤ / ─── (không thuộc khung)   → đường kẻ ngang
    [ Lưu ]        → nút (tô màu, gộp ô)        [______] / [ Nhập tên__ ] → ô nhập
    [ Chọn   ▼]    → select                      [x] [ ] → checkbox  ·  (o) ( ) → radio
    chữ còn lại    → text
- Mermaid → PNG bằng mermaid-cli (mmdc) rồi chèn ảnh; không có mmdc → ghi mã nguồn + ghi chú.
- Ảnh ![alt](path) → chèn ảnh (cần Pillow).
"""
import math
import os
import re
import shlex
import shutil
import subprocess
import tempfile
import unicodedata

from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

H = set("─━═-")
V = set("│┃║|")
TL, TR, BL, BR = set("┌┏╔╭+"), set("┐┓╗╮+"), set("└┗╚╰+"), set("┘┛╝╯+")
JOIN = set("├┤┬┴┼╠╣╦╩╬+")
LINE = H | V | TL | TR | BL | BR | JOIN

EDGE = Side(style="thin", color="595959")
BTN_FILL, BTN_EDGE = PatternFill("solid", fgColor="D9E1F2"), Side(style="thin", color="4472C4")
INPUT_FILL = PatternFill("solid", fgColor="FFFFFF")
MONO = Font(name="Consolas", size=9)
CANVAS_COL_WIDTH = 1.5  # sheet vẽ mặc định: 1 ô ≈ 1 ký tự monospace (template công ty giữ lưới riêng)

WIDGET = re.compile(
    r"(?P<check>\[[ xX✓✔]\])|(?P<radio>\([ oO●]\))"
    r"|(?P<select>\[[^\[\]]*[▼▾]\s*\])"
    r"|(?P<input>\[[^\[\]]*_{2,}[^\[\]]*\]|\[\s{3,}\])"
    r"|(?P<button>\[[^\[\]]+\])"
    r"|(?P<text>(?!\([ oO●]\))[^\s\[\]]+(?: (?!\([ oO●]\))[^\s\[\]]+)*)")  # chữ dừng trước radio


def is_wireframe(code):
    return (any(c in code for c in "┌┏╔╭└├") or bool(re.search(r"^\s*\+-{2,}", code, re.M))
            or bool(re.search(r"\[[^\]\n]+\]", code)))


def grid(text):
    """Dòng → danh sách ô theo cột hiển thị; ký tự rộng (CJK) chiếm 2 ô, ô thứ 2 = ''."""
    rows = []
    for line in text.rstrip("\n").splitlines():
        row = []
        for ch in line.expandtabs(4):
            row.append(ch)
            if unicodedata.east_asian_width(ch) in "WF":
                row.append("")
        rows.append(row)
    w = max((len(r) for r in rows), default=0)
    return [r + [" "] * (w - len(r)) for r in rows]


def _close(g, y, x, x2):
    """Tìm cạnh dưới của khung có góc trên (y,x)-(y,x2) → y2 hoặc None."""
    for y2 in range(y + 1, len(g)):
        left, right = g[y2][x], g[y2][x2]
        if left in BL and right in BR and all(g[y2][k] in LINE for k in range(x + 1, x2)):
            return y2
        if left not in V | JOIN or right not in V | JOIN:
            return None
    return None


def find_boxes(g):
    out = []
    for y, row in enumerate(g):
        for x, ch in enumerate(row):
            if ch not in TL:
                continue
            for x2 in range(x + 1, len(row)):
                if row[x2] in TR:
                    y2 = _close(g, y, x, x2)
                    if y2 is not None:
                        out.append((y, x, y2, x2))
                        break
                elif row[x2] == " " and (x2 + 1 >= len(row) or row[x2 + 1] == " ") and row[x2 - 1] in LINE:
                    break  # hết cạnh trên (khoảng trắng đôi sau nét kẻ)
    return out


def draw_ascii(ws, text, top, left):
    """Vẽ wireframe tại ô (top, left). Trả về số dòng đã dùng."""
    g = grid(text)
    edges = {}  # (dòng, cột) → {cạnh}

    def edge(y, x, side):
        edges.setdefault((y, x), set()).add(side)

    used = set()
    for y1, x1, y2, x2 in find_boxes(g):
        for x in range(x1, x2 + 1):
            edge(y1, x, "top")
            edge(y2, x, "bottom")
            used.update({(y1, x), (y2, x)})
        for y in range(y1, y2 + 1):
            edge(y, x1, "left")
            edge(y, x2, "right")
            used.update({(y, x1), (y, x2)})
    # đường kẻ rời (├────┤, ───) → kẻ ngang giữa dòng: viền dưới
    for y, row in enumerate(g):
        for m in re.finditer(r"[─━═├┤┼]{3,}|-{3,}", "".join(c or "\0" for c in row)):
            for x in range(m.start(), m.end()):
                if (y, x) not in used:
                    edge(y, x, "bottom")
                    used.add((y, x))
        for x, ch in enumerate(row):
            if ch in LINE and (y, x) not in used and ch not in "-+":
                if ch in V:
                    edge(y, x, "left")
                used.add((y, x))

    def cell(y, x):
        return ws.cell(top + y, left + x)

    for y, row in enumerate(g):
        s = "".join(" " if (y, x) in used and c in LINE else (c or "\0") for x, c in enumerate(row))
        title_row = any((y, x) in used and g[y][x] in H for x in range(len(row)))
        for m in WIDGET.finditer(s):
            kind, a, b = m.lastgroup, m.start(), m.end() - 1
            body = m.group().replace("\0", "")
            if kind == "text":
                c = cell(y, a)
                c.value = body
                if title_row:
                    c.font = Font(bold=True)
            elif kind in ("check", "radio"):
                on = body[1] not in " "
                cell(y, a).value = ("☑" if on else "☐") if kind == "check" else ("◉" if on else "○")
            else:
                inner = body[1:-1].strip()
                if kind == "input":
                    inner = inner.replace("_", "").strip()
                elif kind == "select":
                    inner = inner.rstrip("▼▾ ").strip() + " ▼"
                span(ws, top + y, left + a, left + b, inner, kind)
    for (y, x), sides in edges.items():
        c = cell(y, x)
        old = c.border
        c.border = Border(**{s: (EDGE if s in sides else getattr(old, s)) for s in ("left", "right", "top", "bottom")})
    return len(g)


def span(ws, row, c1, c2, text, kind):
    """Nút / ô nhập / select: gộp ô c1..c2, viền quanh."""
    edge = BTN_EDGE if kind == "button" else EDGE
    for c in range(c1, c2 + 1):
        cell = ws.cell(row, c)
        cell.border = Border(top=edge, bottom=edge, left=edge if c == c1 else None, right=edge if c == c2 else None)
        cell.fill = BTN_FILL if kind == "button" else INPUT_FILL
    if c2 > c1:
        ws.merge_cells(start_row=row, start_column=c1, end_row=row, end_column=c2)
    first = ws.cell(row, c1)
    first.value = text or None
    if kind == "button":
        first.font, first.alignment = Font(bold=True), Alignment(horizontal="center", vertical="center")
    elif kind == "select":
        first.alignment = Alignment(horizontal="right")
    else:
        first.font = Font(color="808080")


def render_mermaid(src, mmdc=None):
    """→ đường dẫn PNG hoặc None. mmdc: lệnh mermaid-cli (vd 'npx -y @mermaid-js/mermaid-cli'); mặc định tìm 'mmdc'."""
    cmd = shlex.split(mmdc) if mmdc else ([shutil.which("mmdc")] if shutil.which("mmdc") else None)
    if not cmd:
        return None
    d = tempfile.mkdtemp(prefix="md2xlsx-")
    src_path, out = os.path.join(d, "d.mmd"), os.path.join(d, "d.png")
    with open(src_path, "w", encoding="utf-8") as f:
        f.write(src)
    try:
        subprocess.run(cmd + ["-i", src_path, "-o", out, "-b", "white", "-s", "2"],
                       capture_output=True, timeout=180, check=True)
    except (OSError, subprocess.SubprocessError):
        return None
    return out if os.path.exists(out) else None


def insert_image(ws, path, row, col, max_px=1200):
    """Chèn ảnh, thu nhỏ theo max_px. → số dòng ảnh chiếm, hoặc None nếu không chèn được."""
    try:
        from openpyxl.drawing.image import Image
        img = Image(path)
    except (ImportError, OSError, ValueError):
        return None
    if img.width > max_px:
        img.height, img.width = int(img.height * max_px / img.width), max_px
    ws.add_image(img, ws.cell(row, col).coordinate)
    return math.ceil(img.height / 20) + 1


def write_source(ws, src, row, col, note):
    ws.cell(row, col, note).font = Font(italic=True, color="C00000")
    for i, line in enumerate(src.splitlines(), 1):
        ws.cell(row + i, col, line).font = MONO
    return len(src.splitlines()) + 1


def draw(ws, block, row, col, base_dir=".", mmdc=None):
    """Vẽ một khối (image / mermaid / wireframe) tại (row, col). → (số dòng đã dùng, ghi chú hoặc '')."""
    if "image" in block:
        path = block["image"] if os.path.isabs(block["image"]) else os.path.join(base_dir, block["image"])
        n = insert_image(ws, path, row, col)
        if n:
            return n, ""
        ws.cell(row, col, f"(ảnh: {block['image']})")
        return 1, f"không chèn được ảnh {block['image']} (thiếu file hoặc Pillow)"
    src = block["code"]
    if block.get("lang") == "mermaid":
        png = render_mermaid(src, mmdc)
        n = png and insert_image(ws, png, row, col)
        if n:
            return n, ""
        return write_source(ws, src, row, col, "(Mermaid — chưa render được, mã nguồn bên dưới)"), \
            "Mermaid chưa render (cần mmdc / --mmdc và Pillow)"
    return draw_ascii(ws, src, row, col), ""
