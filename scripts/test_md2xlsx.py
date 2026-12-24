"""Test md2xlsx: uv run --with openpyxl python3 scripts/test_md2xlsx.py"""
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(__file__))
from openpyxl import Workbook, load_workbook  # noqa: E402

from md2xlsx import convert  # noqa: E402

MD = """# Doc

| Mục | Nội dung |
|---|---|
| Project Name | Demo |

## 1. Tasks

| # | Code | Task name | Effort |
|---|---|---|---|
| 1 | 1.1 | **Design** | 0.5 |
| 2 | 1.10 | Code \\| test | 2 |
"""

d = tempfile.mkdtemp()
md = os.path.join(d, "doc.md")
open(md, "w", encoding="utf-8").write(MD)

# 1. Không template → style mặc định
out = os.path.join(d, "a.xlsx")
convert(md, out)
ws = load_workbook(out)["1. Tasks"]
rows = [[c.value for c in r] for r in ws.iter_rows(min_row=3, max_row=5)]
assert rows[0] == ["#", "Code", "Task name", "Effort"], rows
assert rows[1] == [1, "1.1", "Design", 0.5], rows       # Code giữ text, Effort là số
assert rows[2] == [2, "1.10", "Code | test", 2], rows

# 2. Template tự dò header + dòng gộp dọc (1 dòng dữ liệu = 2 dòng Excel) + công thức + dòng mẫu thừa
tpl = os.path.join(d, "tpl.xlsx")
wb = Workbook()
ws = wb.active
ws.title = "S"
for col, h in zip("ABCD", ["No", "Code", "Task name", "Effort"]):
    ws[f"{col}4"] = h
ws.merge_cells("C5:C6")
for r in (5, 7, 9):
    ws[f"A{r}"] = f"=ROW()-{r}"
for r, v in ((7, "sample"), (8, "sample2"), (9, "sample3")):
    ws[f"C{r}"] = v
wb.save(tpl)
out = os.path.join(d, "b.xlsx")
convert(md, out, tpl)
ws = load_workbook(out)["S"]
assert (ws["B5"].value, ws["C5"].value, ws["D5"].value) == ("1.1", "Design", 0.5)
assert (ws["B7"].value, ws["C7"].value) == ("1.10", "Code | test")   # dòng 2 bắt đầu dưới vùng gộp C5:C6
assert ws["A5"].value == "=ROW()-5"                                  # công thức giữ nguyên
assert ws["C8"].value is None and ws["C9"].value is None             # dòng mẫu thừa đã xoá
assert ws["A9"].value == "=ROW()-9"

# 3. Map JSON: cells, number, values, gộp nhiều mục vào một bảng
MD2 = MD + """
## 2. More

| # | Code | Task name | Effort |
|---|---|---|---|
| 1 | X | Extra | 1 |
"""
open(md, "w", encoding="utf-8").write(MD2)
json.dump({"tables": [{"section": ["1.", "2."], "sheet": "S", "start_row": 20, "number": "A",
                       "columns": {"Task name": "C", "Code": "B"}, "values": {"Code": {"X": "Y"}}}],
           "cells": {"Project Name": "S!A1"}},
          open(os.path.join(d, "tpl.map.json"), "w"))
out = os.path.join(d, "c.xlsx")
convert(md, out, tpl)
wb = load_workbook(out)
ws = wb["S"]
assert ws["A1"].value == "Demo"
assert [ws[f"C{r}"].value for r in (20, 21, 22)] == ["Design", "Code | test", "Extra"]
assert [ws[f"A{r}"].value for r in (20, 21, 22)] == [1, 2, 3] and ws["B22"].value == "Y"
assert wb.sheetnames == ["S"], wb.sheetnames   # bảng đã map không sinh sheet thừa

# 4. Vẽ wireframe ASCII + handoff
MD3 = """# SCR-001: Login

## Bố cục

```
┌─ Login ──────────────┐
│ Email [ __________ ] │
│ Role  [ Staff     ▼] │
│ [x] Remember (o) VN  │
│      [ OK ]          │
└──────────────────────┘
```
"""
open(md, "w", encoding="utf-8").write(MD3)
out = os.path.join(d, "e.xlsx")
convert(md, out)
ws = load_workbook(out)["Bố cục"]
cells = {c.value: c for row in ws.iter_rows() for c in row if c.value}
assert "Login" in cells and cells["Login"].font.b                 # tiêu đề khung
assert cells["OK"].fill.fgColor.rgb.endswith("D9E1F2")            # nút tô màu
assert "☑" in cells and "◉" in cells and "Staff ▼" in cells
assert any(str(r).startswith(cells["OK"].coordinate) for r in ws.merged_cells.ranges)
top = ws.cell(cells["Login"].row, 2)                               # cạnh trên khung ở cột B (cột vẽ bắt đầu)
assert top.border.top.style == "thin" and top.border.left.style == "thin"
out = os.path.join(d, "f.xlsx")
convert(md, out, drawing="handoff")
assert "VẼ TẠI ĐÂY #1" in str(load_workbook(out)["Bố cục"]["B3"].value)
assert "┌─ Login" in open(os.path.join(d, "f.drawing.md"), encoding="utf-8").read()
print("ok")
