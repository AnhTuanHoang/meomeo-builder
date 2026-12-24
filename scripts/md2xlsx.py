"""Chuyển tài liệu Markdown của sdlc-builder sang .xlsx.

  python3 md2xlsx.py <file.md> [-o out.xlsx] [-t template.xlsx]

Cách điền (theo thứ tự):
  1. Có template + file map `<template>.map.json` → điền đúng ô theo map.
  2. Có template, không map → mỗi bảng Markdown tìm dòng header khớp trong template
     (≥ nửa số cột trùng tên ô), ghi dữ liệu ngay dưới header (bỏ qua dòng sub-header).
  3. Bảng không khớp / không có template → sheet mới theo style mặc định của framework.

Map JSON: {"tables": [{"section": "1. Project Schedule", "sheet": "2. Project Schedule",
            "start_row": 10, "columns": {"#": "A", "Task name": "E"}}],
           "cells": {"Project Name": "2. Project Schedule!I3"}}
  - section: tiêu đề mục (## / ###) chứa bảng; bỏ trống = bảng đầu tiên chưa dùng.
  - cells: nhãn ở cột 1 của bảng 2 cột (| Mục | Nội dung |) → ô nhận giá trị cột 2.
  - title / title_id / title_name, drawings, number, values: xem skills/export/map-format.md.
Cần openpyxl (`pip install openpyxl` hoặc `uv run --with openpyxl python3 md2xlsx.py ...`).
"""
import argparse
import copy
import json
import os
import re
import sys

from openpyxl import Workbook, load_workbook
from openpyxl.cell.cell import MergedCell
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import xlsx_draw  # noqa: E402

# ---------- Markdown ----------

INLINE = [
    (re.compile(r"<br\s*/?>", re.I), "\n"),
    (re.compile(r"&emsp;|&nbsp;"), "  "),
    (re.compile(r"\*\*(.+?)\*\*"), r"\1"),
    (re.compile(r"`([^`]*)`"), r"\1"),
    (re.compile(r"\[([^\]]+)\]\([^)]+\)"), r"\1"),
]


def clean(text):
    for pat, rep in INLINE:
        text = pat.sub(rep, text)
    return text.strip()


def split_row(line):
    line = line.strip()
    if line.startswith("|"):
        line = line[1:]
    if line.endswith("|") and not line.endswith("\\|"):
        line = line[:-1]
    return [clean(c.replace("\\|", "|")) for c in re.split(r"(?<!\\)\|", line)]


SEP = re.compile(r"^\s*\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)*\|?\s*$")


def parse_md(text):
    """→ (title, blocks). block có "section" và một trong: "header"+"rows" (bảng), "text",
    "code"+"lang" (khối ``` — mermaid / wireframe được vẽ), "image" (![alt](path))."""
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    lines = text.splitlines()
    title, section, blocks, i = "", "", [], 0
    while i < len(lines):
        line = lines[i]
        m = re.match(r"^(#{1,6})\s+(.*)", line)
        if m:
            if len(m.group(1)) == 1 and not title:
                title = clean(m.group(2))
            else:
                section = clean(m.group(2))
            i += 1
            continue
        if line.lstrip().startswith("|") and i + 1 < len(lines) and SEP.match(lines[i + 1]):
            header, rows, i = split_row(line), [], i + 2
            while i < len(lines) and lines[i].lstrip().startswith("|"):
                rows.append(split_row(lines[i]))
                i += 1
            blocks.append({"section": section, "header": header, "rows": rows})
            continue
        fence = re.match(r"^\s*(```+|~~~+)\s*([\w-]*)", line)
        if fence:
            j = i + 1
            while j < len(lines) and not lines[j].strip().startswith(fence.group(1)):
                j += 1
            code, lang = "\n".join(lines[i + 1:j]), fence.group(2).lower()
            if lang == "mermaid" or (lang in ("", "text", "txt", "ascii", "wireframe") and xlsx_draw.is_wireframe(code)):
                blocks.append({"section": section, "code": code, "lang": lang})
            else:
                blocks.extend({"section": section, "text": c} for c in code.splitlines() if c.strip())
            i = j + 1
            continue
        img = re.match(r"^\s*!\[[^\]]*\]\(([^)\s]+)", line)
        if img:
            blocks.append({"section": section, "image": img.group(1)})
        elif line.strip():
            blocks.append({"section": section, "text": clean(line)})
        i += 1
    return title, blocks


NUM = re.compile(r"-?(0|[1-9]\d*)(\.\d+)?")


# Cột mã / phiên bản: '1.1', '1.10', '1.0' phải giữ nguyên dạng text
TEXT_COL = re.compile(r"code|mã|\bid\b|ver|no\.|ref|phiên bản|版", re.I)


def numeric_cols(header, rows):
    """Cột mà mọi ô có giá trị đều là số → ghi kiểu số; trừ cột mã (TEXT_COL) hoặc có số 0 cuối phần thập phân."""
    out = set()
    for i, h in enumerate(header):
        vals = [r[i] for r in rows if i < len(r) and r[i]]
        if vals and not TEXT_COL.search(h) and all(NUM.fullmatch(v) and not re.search(r"\.\d*0$", v) for v in vals):
            out.add(i)
    return out


def value(s, numeric=False):
    """Số (chỉ khi cả cột là số) / ngày ISO → kiểu tương ứng để Excel tính được."""
    if numeric and NUM.fullmatch(s):
        return float(s) if "." in s else int(s)
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", s):
        from datetime import date
        try:
            return date.fromisoformat(s)
        except ValueError:
            pass
    return s


# ---------- Ghi ô ----------

def merged_range(ws, cell):
    for rng in ws.merged_cells.ranges:
        if cell.coordinate in rng:
            return rng
    return None


def anchor(ws, coord):
    """Ô thuộc vùng gộp → ô góc trên trái (MergedCell không ghi được)."""
    cell = ws[coord]
    if isinstance(cell, MergedCell):
        rng = merged_range(ws, cell)
        return ws.cell(rng.min_row, rng.min_col)
    return cell


def is_formula(v):
    return (isinstance(v, str) and v.startswith("=")) or type(v).__name__ in ("ArrayFormula", "DataTableFormula")


def write_rows(ws, start_row, cols, header, rows, number_col=None, values=None):
    """Ghi bảng từ start_row. cols: {tên cột md: số cột Excel}.
    - Một dòng dữ liệu chiếm cả vùng gộp dọc của template (2, 3… dòng Excel) → dòng sau bắt đầu dưới vùng đó.
    - Ô công thức của template (vd No. = ROW()-9) giữ nguyên. number_col: cột số thứ tự 1..n.
    - values: {tên cột md: {giá trị md: giá trị Excel}}.
    - Dòng mẫu còn thừa của template (dưới dòng cuối) → xoá giá trị, giữ style / công thức.
    Trả về (ô không ghi được, dòng kế tiếp)."""
    nums, skipped, values = numeric_cols(header, rows), [], values or {}
    targets = dict(cols)
    if number_col:
        targets["\0#"] = number_col
    r = start_row
    for n, row in enumerate(rows, 1):
        height = 1
        for name, col in targets.items():
            if name == "\0#":
                raw = str(n)
            elif name in header:
                idx = header.index(name)
                raw = row[idx] if idx < len(row) else ""
                raw = values.get(name, {}).get(raw, raw)
            else:
                continue
            cell = anchor(ws, f"{get_column_letter(col)}{r}")
            if cell.row != r:  # gộp dọc từ dòng trên → ghi sẽ đè dòng trước
                skipped.append(f"{get_column_letter(col)}{r}")
                continue
            rng = merged_range(ws, cell)
            height = max(height, rng.max_row - r + 1 if rng else 1)
            if is_formula(cell.value):
                continue
            if r != start_row and not cell.has_style:
                # ponytail: dòng vượt quá vùng mẫu chỉ copy style, không copy ô gộp; cần thì thêm sẵn dòng vào template
                src = ws.cell(start_row, cell.column)
                if src.has_style:
                    cell._style = copy.copy(src._style)
            if name == "\0#":
                cell.value = n
            else:
                cell.value = value(raw, header.index(name) in nums) if raw else None
            if isinstance(cell.value, str) and "\n" in cell.value:
                cell.alignment = cell.alignment.copy(wrap_text=True)
        r += height
    clear_rest(ws, r, list(targets.values()))
    return skipped, r


def clear_rest(ws, r, cols, limit=1000):
    """Xoá dòng mẫu còn thừa: từ r tới dòng đầu tiên mà mọi cột đích đều trống / công thức."""
    for _ in range(limit):
        cells = [anchor(ws, f"{get_column_letter(c)}{r}") for c in cols]
        cells = [c for c in cells if c.row == r]
        live = [c for c in cells if c.value is not None and not is_formula(c.value)]
        if not live:
            return
        height = 1
        for c in live:
            rng = merged_range(ws, c)
            height = max(height, rng.max_row - r + 1 if rng else 1)
            c.value = None
        r += height


def skip_note(skipped):
    return f"; KHÔNG ghi được (ô gộp dọc): {', '.join(skipped[:10])}{' …' if len(skipped) > 10 else ''}" if skipped else ""


def col_index(ref):
    from openpyxl.utils import column_index_from_string
    return column_index_from_string(ref)


# ---------- Template ----------

def norm(s):
    return re.sub(r"\s+", " ", str(s or "")).strip().lower()


def find_header(wb, header, used):
    """Tìm (sheet, dòng header, {cột md: cột Excel}) có ≥ nửa tên cột khớp."""
    want = {norm(h): h for h in header if h}
    best = None
    for ws in wb.worksheets:
        for row in ws.iter_rows(max_row=min(ws.max_row, 200)):
            hits = {want[norm(c.value)]: c.column for c in row
                    if c.value is not None and norm(c.value) in want}
            key = (ws.title, row[0].row)
            if key not in used and len(hits) * 2 >= len(want) and (not best or len(hits) > len(best[2])):
                best = (ws, row[0].row, hits)
    return best


def first_data_row(ws, header_row, cols):
    """Dòng ngay dưới header (header gộp dọc → dưới vùng gộp). Sub-header nhiều tầng → dùng map."""
    end = header_row
    for c in cols.values():
        rng = merged_range(ws, ws.cell(header_row, c))
        if rng:
            end = max(end, rng.max_row)
    return end + 1


def section_match(heading, spec):
    """spec: chuỗi hoặc danh sách tiền tố tiêu đề mục; trống = mọi mục."""
    if not spec:
        return True
    return any(norm(heading).startswith(norm(p)) for p in ([spec] if isinstance(spec, str) else spec))


# ---------- Style mặc định của framework ----------

THIN = Side(style="thin", color="999999")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
HEAD_FILL = PatternFill("solid", fgColor="DDEBF7")
SHEET_BAD = re.compile(r"[\[\]:*?/\\]")


def sheet_name(wb, name):
    base = SHEET_BAD.sub(" ", name or "Sheet").strip()[:31] or "Sheet"
    n, out = 1, base
    while out in wb.sheetnames:
        n += 1
        out = f"{base[:28]}~{n}"
    return out


def drawable(b):
    return "code" in b or "image" in b


def draw_blocks(ws, blocks, row, col, base_dir, opts, report):
    """opts: {"mmdc": lệnh mermaid-cli, "handoff": list | None}.
    handoff → không vẽ: ghi ô đánh dấu, gom nguồn hình vào opts["handoff"] để Claude in Excel / Claude Desktop vẽ."""
    for b in blocks:
        if opts.get("handoff") is not None:
            coord = ws.cell(row, col).coordinate
            ws.cell(row, col, f"【VẼ TẠI ĐÂY #{len(opts['handoff']) + 1}】 xem file *.drawing.md").font = Font(bold=True, color="C00000")
            opts["handoff"].append({"sheet": ws.title, "cell": coord, "section": b["section"], **b})
            row += 2
            continue
        used, note = xlsx_draw.draw(ws, b, row, col, base_dir, opts.get("mmdc"))
        if note:
            report.append(f"{ws.title}!{ws.cell(row, col).coordinate}: {note}")
        row += used + 1
    return row


def drawing_sheet(wb, section, blocks, base_dir, opts, report):
    """Sheet lưới ô vuông (方眼紙) cho wireframe / sơ đồ."""
    ws = wb.create_sheet(sheet_name(wb, section))
    ws.sheet_format.defaultColWidth = xlsx_draw.CANVAS_COL_WIDTH
    ws.cell(1, 1, section).font = Font(bold=True, size=13)
    draw_blocks(ws, blocks, 3, 2, base_dir, opts, report)
    for c in range(1, max(ws.max_column, 60) + 1):  # đặt rõ từng cột: LibreOffice bỏ qua defaultColWidth
        ws.column_dimensions[get_column_letter(c)].width = xlsx_draw.CANVAS_COL_WIDTH
    return ws


def default_sheet(wb, section, blocks):
    ws = wb.create_sheet(sheet_name(wb, section))
    r, widths = 1, {}
    if section:
        ws.cell(r, 1, section).font = Font(bold=True, size=13)
        r += 2
    for b in blocks:
        if "text" in b:
            ws.cell(r, 1, b["text"])
            r += 1
            continue
        for c, h in enumerate(b["header"], 1):
            cell = ws.cell(r, c, h)
            cell.font, cell.fill, cell.border = Font(bold=True), HEAD_FILL, BORDER
            cell.alignment = Alignment(wrap_text=True, vertical="center")
            widths[c] = max(widths.get(c, 0), len(h))
        if ws.freeze_panes is None and len(b["rows"]) > 10:
            ws.freeze_panes = ws.cell(r + 1, 1)
        nums = numeric_cols(b["header"], b["rows"])
        for row in b["rows"]:
            r += 1
            for c in range(1, len(b["header"]) + 1):
                raw = row[c - 1] if c <= len(row) else ""
                cell = ws.cell(r, c, value(raw, c - 1 in nums))
                cell.border = BORDER
                cell.alignment = Alignment(wrap_text=True, vertical="top")
                longest = max((len(x) for x in raw.split("\n")), default=0)
                widths[c] = max(widths.get(c, 0), longest)
        r += 2
    for c, w in widths.items():
        ws.column_dimensions[get_column_letter(c)].width = min(max(w + 2, 8), 60)
    return ws


# ---------- Chuyển đổi ----------

def ref_cell(wb, ref):
    sheet, _, coord = ref.rpartition("!")
    ws = wb[sheet.strip("'")] if sheet else wb.active
    return ws, coord


def convert(md_path, out_path, template=None, mmdc=None, drawing="script"):
    """drawing: script (vẽ bằng ô / ảnh) | handoff (đánh dấu ô + sinh <out>.drawing.md để Claude in Excel vẽ)."""
    opts = {"mmdc": mmdc, "handoff": [] if drawing == "handoff" else None}
    with open(md_path, encoding="utf-8") as f:
        title, blocks = parse_md(f.read())
    tables = [b for b in blocks if "header" in b]
    done = set()  # id(block) đã điền vào template
    report = []
    base_dir = os.path.dirname(os.path.abspath(md_path))

    if template:
        wb = load_workbook(template)
        map_path = os.path.splitext(template)[0] + ".map.json"
        mapping = json.load(open(map_path, encoding="utf-8")) if os.path.exists(map_path) else None
        if mapping:
            labels = {norm(k): v for k, v in mapping.get("cells", {}).items()}
            for b in (t for t in tables if len(t["header"]) == 2):
                for r in b["rows"]:
                    if len(r) >= 2 and norm(r[0]) in labels:
                        ws, coord = ref_cell(wb, labels[norm(r[0])])
                        anchor(ws, coord).value = value(r[1])
                        done.add(id(b))
            # title: tiêu đề H1 · title_id / title_name: phần trước / sau ":" (vd "SCR-001: Đăng nhập")
            tid, _, tname = title.partition(":")
            for key, val in (("title", title), ("title_id", tid.strip()), ("title_name", tname.strip() or title)):
                if mapping.get(key) and val:
                    ws, coord = ref_cell(wb, mapping[key])
                    anchor(ws, coord).value = val
            for spec in mapping.get("drawings", []):
                picked = [b for b in blocks if drawable(b) and id(b) not in done
                          and section_match(b["section"], spec.get("section"))]
                if not picked:
                    report.append(f"map: không thấy hình vẽ cho mục {spec.get('section')}")
                    continue
                ws, coord = ref_cell(wb, spec["cell"])
                c = ws[coord]
                draw_blocks(ws, picked, c.row, c.column, base_dir, opts, report)
                done.update(id(b) for b in picked)
                report.append(f"{spec.get('section')} → {ws.title}!{coord} ({len(picked)} hình vẽ)")
            for spec in mapping.get("tables", []):
                picked = [t for t in tables if id(t) not in done and section_match(t["section"], spec.get("section"))]
                if spec.get("section") is None:
                    picked = picked[:1]
                if not picked:
                    report.append(f"map: không thấy bảng cho mục {spec.get('section')}")
                    continue
                # nhiều bảng (vd message dùng chung + theo module) → nối liên tiếp vào cùng một bảng Excel
                header = list(dict.fromkeys(h for t in picked for h in t["header"]))
                rows = [[t["rows"][i][t["header"].index(h)] if h in t["header"] and t["header"].index(h) < len(t["rows"][i]) else ""
                         for h in header] for t in picked for i in range(len(t["rows"]))]
                ws = wb[spec["sheet"]]
                cols = {k: col_index(v) for k, v in spec["columns"].items()}
                skipped, _ = write_rows(ws, spec["start_row"], cols, header, rows,
                                        col_index(spec["number"]) if spec.get("number") else None, spec.get("values"))
                done.update(id(t) for t in picked)
                secs = ", ".join(dict.fromkeys(t["section"] or "(bảng)" for t in picked))
                report.append(f"{secs} → {ws.title}!{spec['start_row']} ({len(rows)} dòng, map{skip_note(skipped)})")
        else:
            used = set()
            for b in tables:
                hit = find_header(wb, b["header"], used)
                if not hit:
                    continue
                ws, hrow, cols = hit
                used.add((ws.title, hrow))
                start = first_data_row(ws, hrow, cols)
                skipped, _ = write_rows(ws, start, cols, b["header"], b["rows"])
                done.add(id(b))
                miss = [h for h in b["header"] if h and h not in cols]
                report.append(f"{b['section'] or '(bảng)'} → {ws.title}!{start} ({len(b['rows'])} dòng"
                              + (f", bỏ cột: {', '.join(miss)}" if miss else "") + skip_note(skipped) + ")")
    else:
        wb = Workbook()
        wb.remove(wb.active)

    # Phần còn lại → sheet mặc định, gom theo mục
    rest = [b for b in blocks if id(b) not in done and ("header" in b or drawable(b) or not template)]
    groups = {}
    for b in rest:
        groups.setdefault(b["section"] or title or "Sheet", []).append(b)
    for section, bs in groups.items():
        others = [b for b in bs if not drawable(b)]
        if any("header" in b or not template for b in others):
            ws = default_sheet(wb, section, others)
            report.append(f"{section} → sheet mới '{ws.title}' (style mặc định)")
        pics = [b for b in bs if drawable(b)]
        if pics:
            ws = drawing_sheet(wb, section + (" (図)" if others else ""), pics, base_dir, opts, report)
            report.append(f"{section} → sheet hình vẽ '{ws.title}' ({len(pics)} hình)")
    if not wb.worksheets:
        default_sheet(wb, title, [])
    wb.save(out_path)
    if opts["handoff"]:
        brief = os.path.splitext(out_path)[0] + ".drawing.md"
        with open(brief, "w", encoding="utf-8") as f:
            f.write(handoff_brief(os.path.basename(out_path), opts["handoff"]))
        report.append(f"{len(opts['handoff'])} hình chờ vẽ → {brief}")
    return report


def handoff_brief(xlsx_name, items):
    """Prompt cho Claude in Excel / Claude Desktop: vẽ từng hình vào đúng ô đánh dấu."""
    out = [f"# Vẽ hình cho {xlsx_name}", "",
           f"Mở `{xlsx_name}` trong Excel, dán nội dung dưới đây cho Claude in Excel (hoặc Claude Desktop kèm file).", "",
           "---", "",
           "Vẽ lại các hình sau vào workbook đang mở. Mỗi hình thay ô đánh dấu 【VẼ TẠI ĐÂY #n】 (xoá chữ đánh dấu).",
           "- Wireframe: vẽ bằng ô / shape theo lưới của sheet, nhìn như màn hình thật: khung nhóm có tiêu đề, "
           "nút (tô màu, chữ giữa), ô nhập (viền, nền trắng), select (▼), checkbox ☑/☐, radio ◉/○, nhãn căn thẳng hàng.",
           "- Sơ đồ (Mermaid): vẽ bằng shape + connector, giữ đúng nút, nhãn, hướng mũi tên.",
           "- Không sửa ô / sheet khác; không vượt sang vùng bên phải nếu sheet có cột mô tả.", ""]
    for i, it in enumerate(items, 1):
        out += [f"## #{i} — sheet `{it['sheet']}`, ô {it['cell']} (mục: {it['section'] or '—'})", ""]
        if "image" in it:
            out += [f"Chèn ảnh `{it['image']}`.", ""]
        else:
            kind = "Sơ đồ Mermaid" if it.get("lang") == "mermaid" else "Wireframe"
            out += [f"{kind}:", "", "```" + (it.get("lang") or "text"), it["code"], "```", ""]
    return "\n".join(out)


def office_config(md):
    """(drawing, mmdc) từ config.office của dự án chứa file md (tìm .sdlc/config.yaml đi lên); không có → None."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import sdlc_common as c
    d = os.path.dirname(os.path.abspath(md))
    while not os.path.exists(os.path.join(d, ".sdlc", "config.yaml")):
        if os.path.dirname(d) == d:
            return None, None
        d = os.path.dirname(d)
    cfg = c.load_yaml(os.path.join(d, ".sdlc", "config.yaml"))
    return c.get(cfg, "office.drawing"), c.get(cfg, "office.mmdc")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("md")
    ap.add_argument("-o", "--out")
    ap.add_argument("-t", "--template")
    ap.add_argument("--drawing", choices=["script", "handoff"],
                    help="(mặc định: office.drawing, không có → script) script: vẽ bằng ô/ảnh · handoff: đánh dấu ô + sinh <out>.drawing.md cho Claude in Excel / Claude Desktop")
    ap.add_argument("--mmdc", help="lệnh mermaid-cli, vd 'npx -y @mermaid-js/mermaid-cli' (mặc định: office.mmdc, không có → mmdc trong PATH)")
    a = ap.parse_args()
    drawing, mmdc = office_config(a.md)
    a.drawing = a.drawing or drawing or "script"
    a.mmdc = a.mmdc or mmdc or None
    out = a.out or os.path.splitext(a.md)[0] + ".xlsx"
    if os.path.abspath(out) == os.path.abspath(a.template or ""):
        sys.exit("Không ghi đè file template")
    for line in convert(a.md, out, a.template, a.mmdc, a.drawing):
        print(line)
    print(f"→ {out}")


if __name__ == "__main__":
    main()
