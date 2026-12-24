# Template xlsx + file map

Tham chiếu của [`export`](SKILL.md). Script: `scripts/md2xlsx.py` (bảng, ô) + `scripts/xlsx_draw.py` (hình vẽ).

## Nơi đặt template

Cùng cấu trúc `templates/` của plugin, đặt `.xlsx` cạnh file map `<tên>.map.json`:

| Ưu tiên | Thư mục | Ví dụ |
|---|---|---|
| 1 | `--template` khi gọi command | |
| 2 | Dự án: `office.template_dir` (trống → `.sdlc/templates/`) | `.sdlc/templates/design/screen-design.xlsx` |
| 3 | Không có → style mặc định (mỗi mục `##` một sheet; hình vẽ ở sheet lưới riêng) | |

Tên `.xlsx` trùng tên template md (`design/message-list.md` → `design/message-list.xlsx`). Tên khác → khai `"source"` trong map (`screen-design.map.json` có `"source": "design/screen-spec.md"`).

Template là mẫu **trống hoặc có dòng mẫu**: dòng mẫu còn thừa sau dòng dữ liệu cuối bị xoá giá trị (giữ style, công thức).

## Không có map

Script tìm dòng header có ≥ nửa tên cột trùng header bảng Markdown, ghi ngay dưới header (header gộp dọc → dưới vùng gộp). Header nhiều tầng / tên cột khác ngôn ngữ (template tiếng Nhật, md tiếng Việt) → cần map.

## `<tên>.map.json`

```json
{
  "source": "design/screen-spec.md",
  "title_id": "3 画面レイアウト_Screen layout!D6",
  "cells": { "Mục đích": "1 概要_Khái quát!D6" },
  "drawings": [ { "section": "Bố cục", "cell": "3 画面レイアウト_Screen layout!B10" } ],
  "tables": [
    { "section": ["2.", "3."], "sheet": "1 メッセージ一覧", "start_row": 10, "number": "B",
      "columns": { "Message ID": "D", "Loại": "I", "Nội dung (ja)": "M" },
      "values":  { "Loại": { "E": "エラー", "W": "警告" } } }
  ]
}
```

| Khóa | Ý nghĩa |
|---|---|
| `source` | Template md mà file này phục vụ (khi tên khác nhau) |
| `title` / `title_id` / `title_name` | Ô nhận tiêu đề H1 / phần trước `:` / phần sau `:` (`SCR-001: Đăng nhập`) |
| `cells` | Nhãn ở cột 1 của bảng 2 cột (`\| Mục \| Nội dung \|`) → ô nhận giá trị cột 2 |
| `drawings[]` | Hình vẽ (wireframe, Mermaid, ảnh) của các mục khớp `section` → vẽ từ ô `cell`, nhiều hình xếp dọc |
| `tables[].section` | Tiền tố tiêu đề mục (`##`/`###`); danh sách = nối nhiều bảng vào một bảng Excel; bỏ trống = bảng đầu tiên chưa dùng |
| `tables[].start_row` | Dòng dữ liệu đầu tiên |
| `tables[].columns` | Tên cột md → cột Excel; cột không liệt kê bị bỏ |
| `tables[].number` | Cột ghi số thứ tự 1..n (ô công thức của template được giữ, không ghi đè) |
| `tables[].values` | Đổi giá trị theo cột (mã → nhãn của template) |

Quy tắc ghi: một dòng dữ liệu chiếm cả vùng gộp dọc của template (dòng mẫu cao 2–6 dòng Excel) → dòng sau bắt đầu dưới vùng đó. Ô gộp ngang → ghi ô góc. Vượt quá vùng mẫu → copy style dòng đầu (không copy ô gộp). Ô công thức → giữ nguyên.

## Hình vẽ (`office.drawing`)

**`script`** (mặc định) — `xlsx_draw.py`:

| Markdown (khối ``` không ngôn ngữ / `text` / `wireframe`) | Excel |
|---|---|
| `┌─ Tiêu đề ─┐ │ └─┘` hoặc `+--+ \|` | Khung = viền ô, tiêu đề in đậm |
| `├────┤` / `───` | Đường kẻ ngang |
| `[ Lưu ]` | Nút: gộp ô, tô màu, chữ giữa |
| `[__________]`, `[ placeholder____ ]` | Ô nhập: viền, nền trắng, chữ xám |
| `[ Chọn      ▼]` | Select |
| `[x]` `[ ]` · `(o)` `( )` | ☑ ☐ · ◉ ○ |
| chữ khác | Text tại đúng ô (1 ký tự = 1 ô, CJK = 2 ô) |
| ```` ```mermaid ```` | PNG qua mermaid-cli (`office.mmdc`) + Pillow; không có → ghi mã nguồn kèm ghi chú đỏ |
| `![alt](path)` | Chèn ảnh (đường dẫn tương đối theo file md; cần Pillow) |

**`handoff`** — không vẽ: ô vẽ ghi `【VẼ TẠI ĐÂY #n】`, sinh `<file>.drawing.md` (prompt + nguồn từng hình + sheet/ô). Mở xlsx trong Excel, dán prompt cho **Claude in Excel** (hoặc Claude Desktop kèm file) để vẽ bằng shape / connector.
