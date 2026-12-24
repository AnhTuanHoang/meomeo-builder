# Ma trận phân quyền (権限マトリクス) — <Tên hệ thống>

<!-- Template: templates/design/permission-matrix.md. File: docs/02-basic-design/permission-matrix.md
     SSOT cho quyền. Thiết kế chi tiết, API, test case tham chiếu tài liệu này, không viết lại.
     Ký hiệu: ○ được phép · × không được · △ có điều kiện (ghi điều kiện ở mục 5). -->

| Mục | Nội dung |
|---|---|
| ID tài liệu | PERM-DOC-<mã dự án> |
| Phiên bản | 0.1 |
| Ngày | YYYY-MM-DD |
| Tác giả | |
| Trạng thái | draft |
| Tài liệu liên quan | srs.md (vai trò), basic-design.md, api-spec.md |

## 1. Vai trò

| Mã vai trò | Tên vai trò | Mô tả | Cách gán | Kế thừa từ |
|---|---|---|---|---|
| ADMIN | Quản trị hệ thống | | | — |
| MANAGER | Quản lý | | | STAFF |
| STAFF | Nhân viên | | | — |
| GUEST | Chưa đăng nhập | | | — |

## 2. Quyền theo màn hình / chức năng

| ID | Màn hình / chức năng | ADMIN | MANAGER | STAFF | GUEST | REQ |
|---|---|---|---|---|---|---|
| SCR-001 | Đăng nhập | ○ | ○ | ○ | ○ | |
| SCR-002 | Danh sách đặt phòng | ○ | ○ | △1 | × | |

## 3. Quyền theo thao tác

<!-- Chi tiết hơn mục 2: trong cùng màn hình, thao tác nào được làm. -->

| Màn hình / chức năng | Thao tác | ADMIN | MANAGER | STAFF | GUEST |
|---|---|---|---|---|---|
| SCR-002 | Xem | ○ | ○ | △1 | × |
| SCR-002 | Thêm | ○ | ○ | ○ | × |
| SCR-002 | Sửa | ○ | △2 | △1 | × |
| SCR-002 | Xoá | ○ | × | × | × |
| SCR-002 | Duyệt | ○ | ○ | × | × |
| SCR-002 | Xuất file | ○ | ○ | × | × |

## 4. Quyền theo API

| API | Method / Path | ADMIN | MANAGER | STAFF | GUEST | Ghi chú |
|---|---|---|---|---|---|---|
| API-001 | GET /bookings | ○ | ○ | △1 | × | |

## 5. Điều kiện (△)

| Mã | Điều kiện | Áp dụng |
|---|---|---|
| △1 | Chỉ dữ liệu do chính người dùng tạo | STAFF — SCR-002, API-001 |
| △2 | Chỉ dữ liệu thuộc phòng ban mình quản lý, trạng thái chưa duyệt | MANAGER — SCR-002 |

## 6. Quy tắc chung

<!-- Ví dụ: không có quyền xem → ẩn menu và trả 403 nếu truy cập URL trực tiếp; không có quyền thao tác → ẩn nút hay disable;
     kiểm tra quyền luôn ở server, client chỉ để hiển thị; ghi log thao tác của vai trò ADMIN. -->

## 7. Lịch sử thay đổi

| Phiên bản | Ngày | Nội dung | Người sửa | CR |
|---|---|---|---|---|
| 0.1 | YYYY-MM-DD | Tạo mới | | — |
