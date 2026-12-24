---
name: export
description: Xuất tài liệu Markdown sang .xlsx (điền template Excel, vẽ lại wireframe / sơ đồ) hoặc slide (HTML / .pptx) để trình bày — báo cáo tuần, increment review, release note, test report, kế hoạch dự án. Dùng khi người dùng gọi /sdlc-builder:export.
disable-model-invocation: true
argument-hint: "<file.md | thư mục> [--slides [html|pptx]] [--template <tên | đường dẫn .xlsx>] [--out <đường dẫn>] [--drawing script|handoff]"
---

# /sdlc-builder:export — Markdown → xlsx / slide

**Markdown vẫn là nguồn duy nhất (SSOT)**: `.xlsx` / slide là bản xuất. Cần đổi → sửa `.md` rồi xuất lại, không coi bản Excel sửa tay là bản chính. **Không phải pha**: gọi bất kỳ lúc nào, không kiểm tra gate, không gọi agent, không đổi state; xuất được cả tài liệu đã baseline (chỉ đọc `.md`). Kết thúc: thêm một dòng `runs.log`.

Có `--slides` → làm theo [mục 6](#6-slides) (bỏ qua mục 1–5). Còn lại → xlsx: script `${CLAUDE_PLUGIN_ROOT}/scripts/md2xlsx.py`. Template, file map, cú pháp wireframe: [`map-format`](map-format.md).

## 1. Chuẩn bị

1. Đọc `.sdlc/config.yaml` → `office.template_dir`, `office.drawing`, `office.mmdc`. Tham số `--drawing` ghi đè `office.drawing`.
2. Cách chạy python (theo thứ tự): `python3 -c "import openpyxl"` được → `python3`; có `uv` → `uv run --with openpyxl --with pillow python3`; không có → hỏi người dùng cài (`pip install openpyxl pillow`), không tự cài. Thiếu Pillow chỉ ảnh hưởng chèn ảnh / Mermaid.
3. Tham số là thư mục → xuất mọi `*.md` trong đó (không đệ quy), mỗi file một `.xlsx`.

## 2. Chọn template

Xác định template md của tài liệu theo bảng ở [`doc-writing`](../sdlc-core/doc-writing.md) (vd. `docs/02-basic-design/screens/SCR-001-login.md` → `design/screen-spec.md`). Rồi tìm theo thứ tự, dừng ở chỗ đầu tiên có:

1. `--template <đường dẫn .xlsx>` → dùng luôn; `--template <tên>` → thay tên ở bước dưới.
2. Dự án — `office.template_dir` (trống → `.sdlc/templates/`): `<nhóm>/<tên>.xlsx`, hoặc `<nhóm>/*.map.json` có `"source": "<nhóm>/<tên>.md"` → file `.xlsx` cùng tên.
3. Không có → style mặc định của framework.

Báo template đã chọn (đường dẫn, hoặc style mặc định) trước khi chạy.

## 3. Chạy

```
<python> "${CLAUDE_PLUGIN_ROOT}/scripts/md2xlsx.py" <file.md> -o <out.xlsx> [-t <template.xlsx>] [--drawing script|handoff] [--mmdc "<office.mmdc>"]
```

- `--out` mặc định: cùng thư mục, cùng tên `.xlsx`. File đích đã có → hỏi trước khi ghi đè (`safety.require_confirmation`). Không bao giờ ghi vào file template.
- `--mmdc` chỉ truyền khi `office.mmdc` khác trống. Không tự cài mermaid-cli.
- In lại báo cáo của script: bảng → sheet / dòng, cột bị bỏ, ô không ghi được, hình vẽ chưa render.

## 4. Hình vẽ (wireframe màn hình, sơ đồ)

- `script`: wireframe ASCII trong mục Bố cục được vẽ lại bằng ô Excel (khung, nút, ô nhập, select, checkbox, radio); Mermaid → PNG nếu có mermaid-cli, không thì ghi mã nguồn; ảnh `![](...)` được chèn. Wireframe vẽ ra không đúng (khung lệch, nút thành chữ thường) → kiểm tra wireframe md theo cú pháp ở [`map-format`](map-format.md) rồi xuất lại.
- `handoff`: script đánh dấu ô `【VẼ TẠI ĐÂY #n】` + sinh `<out>.drawing.md`. Báo người dùng: mở `.xlsx` trong Excel, dán nội dung `.drawing.md` cho **Claude in Excel** (hoặc Claude Desktop kèm file) để vẽ bằng shape. Dùng khi khách cần sơ đồ / màn hình đẹp hơn mức lưới ô.

## 5. Sau khi xuất

- Đã dùng template mà còn bảng rơi vào "sheet mới", cột bị bỏ hoặc ô không ghi được → template chưa khớp: đề xuất tạo / sửa `<tên>.map.json` (đọc template bằng openpyxl để lấy tên sheet, dòng bắt đầu, cột), người dùng đồng ý mới ghi file map vào thư mục template của dự án.
- Không xuất được (template hỏng, sheet trong map không tồn tại) → báo lỗi, không tạo file rỗng.

## 6. Slides

`--slides` (mặc định `html`). Hợp với tài liệu để **trình bày**: `pm/reports/*.md` (báo cáo tuần), `increment-review.md`, `release-note.md`, `test-report.md`, `project-plan.md`, `review-report.md`. Tài liệu đặc tả dài (SRS, thiết kế chi tiết, test spec) → đề xuất xlsx thay vì slide.

1. **Nội dung** — đọc `.md`, dựng dàn ý trước (hiển thị cho người dùng xác nhận): 1 slide tiêu đề (tên dự án, kỳ / phiên bản, ngày) → mỗi mục chính 1–2 slide → slide kết (rủi ro / việc cần quyết định / bước tiếp). Mỗi slide một ý, ≤ 6 dòng. Bảng số liệu (tiến độ, bug theo mức, pass / fail) → biểu đồ; bảng dài → giữ top 5–10 dòng + "chi tiết: <file.md>". **Mọi chữ và số lấy từ `.md`** — không thêm nhận định, không ước đoán; ô trống → `—`. Viết theo `docs_lang`, giữ ID (REQ-xxx, BUG-xxx).
2. **Xuất**:
   - `html` → một file `.html` tự chứa (CSS inline; thư viện chỉ từ CDN có ghi version, vd Chart.js), điều hướng bằng phím ← →, in ra PDF được (`@media print`: mỗi slide một trang). Có skill `ui-ux-pro-max:slides` → làm theo skill đó (bố cục, biểu đồ, design token); không có → slide đơn giản: nền sáng, một màu nhấn, chữ ≥ 24px.
   - `pptx` → có skill xử lý `.pptx` (vd `anthropic-skills:pptx`) → dùng skill đó; template `.pptx` trong `office.template_dir` / `.sdlc/templates/` (`slides/<tên>.pptx`) nếu có. Không có skill → báo người dùng, đề xuất `html` (in ra PDF), không tự cài thư viện.
3. `--out` mặc định: cùng thư mục, `<tên>.slides.html` / `<tên>.pptx`. Đã có → hỏi trước khi ghi đè. Báo đường dẫn file + số slide + phần nội dung bị lược (bảng cắt bớt).

Ngoài phạm vi: `.docx` (`office.template_dir` đã chừa chỗ cho template, chưa có converter); đọc `.xlsx` / slide ngược về `.md`.
