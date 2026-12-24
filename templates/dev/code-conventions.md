# Code conventions — <Tên dự án>

<!-- Template: templates/dev/code-conventions.md. Tạo / cập nhật bằng `/sdlc-builder:implement conventions`.
     File: docs/dev/code-conventions.md. Tài liệu sống (không khóa baseline); đổi quy tắc đã áp dụng → ghi vào Lịch sử.
     Nguồn: (1) cấu hình tool có sẵn trong repo, (2) code hiện có, (3) pack của stack (skills/sdlc-core/packs/), (4) quyết định của team.
     Mỗi quy tắc: ngắn, kiểm chứng được, có ví dụ đúng / sai khi dễ hiểu nhầm. Không chép lại điều linter đã tự bắt. -->

| Mục | Nội dung |
|---|---|
| Stack / pack | <!-- vd: fastapi (python), vue3-ts --> |
| Cập nhật | YYYY-MM-DD |
| Người duyệt | |

## 1. Công cụ bắt buộc

| Phần | Formatter | Linter | Type check | Cấu hình |
|---|---|---|---|---|
| <!-- backend --> | <!-- ruff format --> | <!-- ruff --> | <!-- mypy --> | <!-- pyproject.toml --> |

## 2. Đặt tên

| Đối tượng | Quy tắc | Ví dụ |
|---|---|---|
| File / module | | |
| Class / component | | |
| Hàm / method | | |
| Biến, hằng | | |
| Bảng / cột DB | | |
| API endpoint | | |
| Nhánh git, commit | | |

## 3. Cấu trúc và phân lớp
<!-- Lớp nào gọi được lớp nào; code mới đặt ở đâu (tham chiếu docs/dev/source-tree.md). -->

## 4. Xử lý lỗi và log
<!-- Kiểu exception, mã lỗi / message (message-list), định dạng response lỗi, mức log, không log dữ liệu nhạy cảm. -->

## 5. Truy cập dữ liệu
<!-- ORM / query, transaction, migration (cách đặt tên, không sửa migration đã merge), phân trang. -->

## 6. API / giao diện
<!-- Quy ước request/response, version, validate, phân quyền. Frontend: component, state, gọi API. -->

## 7. Test

| Mức | Framework | Vị trí / tên file | Quy tắc |
|---|---|---|---|
| Unit | | | |

## 8. Bảo mật

## 9. Khác (quy tắc riêng của dự án)

## Lịch sử

| Ngày | Thay đổi | Lý do | Người duyệt |
|---|---|---|---|
