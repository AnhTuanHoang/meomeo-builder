# CR-xxx: <Tóm tắt thay đổi>

<!-- Template: templates/common/change-request.md. Dùng khi cần sửa tài liệu đã duyệt (baseline). File: docs/change-requests/CR-xxx.md -->

| Mục | Nội dung |
|---|---|
| ID | CR-xxx |
| Ngày đề xuất | YYYY-MM-DD |
| Người đề xuất | |
| Nguồn | <!-- khách hàng / review / BUG-xxx / Q-xxx / phát hiện khi implement --> |
| Trạng thái | proposed <!-- proposed / approved / rejected / done --> |
| Ưu tiên | |

## 1. Nội dung thay đổi
<!-- Hiện tại thế nào → muốn thay đổi thành thế nào. -->

## 2. Lý do

## 3. Phân tích ảnh hưởng
<!-- Điền từ `cr_check.py impact <ID | file.md>…`; bổ sung phần script không thấy (nhắc tới mà không ghi ID, file ngoài repo). -->

| Loại | Mục bị ảnh hưởng | Thay đổi cần làm |
|---|---|---|
| Yêu cầu | REQ-xxx | |
| Thiết kế | BD-xxx, DD-xxx, SCR-xxx | |
| Test | ST-xxx, ... | |
| Code / TASK | | |
| Tài liệu đã duyệt | <!-- file baseline cần mở khóa --> | |

## 4. Ước lượng

| Hạng mục | Công | Ảnh hưởng lịch |
|---|---|---|

## 5. Phương án khác đã cân nhắc

## 6. Quyết định

| Kết quả | Người duyệt | Ngày | Bằng chứng | Ghi chú |
|---|---|---|---|---|
| | | | | |
<!-- CR này là bản ghi quyết định. Chỉ ghi DEC khi CR đổi cách chạy plugin / quy trình hoặc là thay đổi cực lớn. -->

## 7. Thực hiện
<!-- Từ `cr_check.py check CR-xxx`. Trạng thái: đã sửa / không cần sửa (người xác nhận + lý do). Còn mục trống thì chưa đóng được CR. -->

| Mục | Trạng thái | Phiên bản tài liệu mới |
|---|---|---|
