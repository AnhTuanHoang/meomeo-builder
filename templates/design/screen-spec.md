# Mẫu đặc tả màn hình

Template: templates/design/screen-spec.md — dùng bởi `/sdlc-builder:design ui spec`. Tên file: `SCR-001-<slug>.md`. Viết theo `docs_lang`.

```markdown
# SCR-001: <Tên màn hình>

| Mục | Nội dung |
|---|---|
| Mục đích | |
| Người dùng / quyền | |
| Yêu cầu liên quan | REQ-xxx |
| Thiết kế | <link tới node Figma / board Penpot> |
| Trang mẫu (template) | <trang gần nhất trong `ui.template`, vd: list-table, form, dashboard> |
| Màn hình trước / sau | SCR-xxx / SCR-xxx |

## Bố cục
<ảnh từ Figma / Penpot (`![](...)`), hoặc wireframe ASCII trong khối ``` — khung ┌─┐, nút [ Lưu ], ô nhập [____], select [ … ▼], [x], (o): cú pháp ở skills/export/map-format.md để /sdlc-builder:export vẽ lại sang Excel>

## Hạng mục
| # | Tên | Loại | Bắt buộc | Định dạng / độ dài | Giá trị mặc định | Nguồn dữ liệu | Ghi chú |
|---|---|---|---|---|---|---|---|
| 1 | | component của `ui.kit` (vd: Input, Select, Button, DataTable) | | | | API / DB | |

## Validate
| # | Hạng mục | Điều kiện | Thông báo lỗi | Thời điểm (blur / submit) |
|---|---|---|---|---|

## Sự kiện
| # | Hạng mục | Sự kiện | Xử lý | API | Chuyển tới |
|---|---|---|---|---|---|

## Trạng thái
Khởi tạo, đang tải, rỗng, lỗi, không có quyền.

## Cần bổ sung
<phần chưa xác định được — mỗi điểm cần người dùng / khách hàng trả lời là một Q-xxx trong docs/questions/>
```
