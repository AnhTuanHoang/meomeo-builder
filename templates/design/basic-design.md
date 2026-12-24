# Thiết kế cơ bản (基本設計書) — <Tên hệ thống>

<!-- Template: templates/design/basic-design.md
     Mỗi mục thiết kế có ID BD-xxx và ghi REQ nó đáp ứng.
     Chi tiết DB → db-design.md; API → api-spec.md; màn hình → screens/SCR-xxx.md (`design ui`).
     Chỗ chưa rõ → docs/questions/, tại chỗ ghi "(chờ Q-xxx)". -->

| Mục | Nội dung |
|---|---|
| ID tài liệu | BD-DOC-<mã dự án> |
| Phiên bản | 0.1 |
| Ngày | YYYY-MM-DD |
| Tác giả | |
| Trạng thái | draft |
| Tài liệu liên quan | srs.md, db-design.md, api-spec.md, message-list.md, permission-matrix.md, screens/ |

## 1. Giới thiệu

### 1.1. Mục đích và phạm vi
### 1.2. Tài liệu tham chiếu

## 2. Kiến trúc hệ thống

### 2.1. Sơ đồ kiến trúc (BD-001)
```mermaid
flowchart LR
  Browser --> FE[Frontend] --> API[Backend API] --> DB[(Database)]
```

### 2.2. Công nghệ sử dụng
| Thành phần | Công nghệ | Phiên bản | Lý do / ADR |
|---|---|---|---|

### 2.3. Môi trường
| Môi trường | Mục đích | Cấu hình |
|---|---|---|
| Development | | |
| Staging | | |
| Production | | |

### 2.4. Quy ước chung
<!-- Xử lý lỗi, log, đa ngôn ngữ, định dạng ngày giờ, mã hóa ký tự.
     Message: message-list.md. Phân quyền: permission-matrix.md. -->

## 3. Danh sách chức năng

| ID | Chức năng | Loại | REQ | Màn hình / API / Batch |
|---|---|---|---|---|
| BD-0xx | | màn hình / API / batch | REQ-001 | SCR-001 |

## 4. Thiết kế màn hình

### 4.1. Danh sách màn hình
| ID | Tên màn hình | Vai trò | REQ | Đặc tả |
|---|---|---|---|---|
| SCR-001 | | | | screens/SCR-001-xxx.md |

### 4.2. Sơ đồ chuyển màn hình
```mermaid
flowchart LR
  SCR-001 --> SCR-002
```

## 5. Thiết kế dữ liệu
<!-- Tóm tắt: ER mức thực thể + danh sách bảng. Chi tiết ở db-design.md. -->

## 6. Thiết kế giao diện (API / hệ thống ngoài)
<!-- Danh sách API và giao diện ngoài. Chi tiết ở api-spec.md. -->

| ID | Tên | Hướng | Đối tác | REQ |
|---|---|---|---|---|

## 7. Thiết kế batch

| ID | Tên batch | Lịch chạy | Đầu vào | Đầu ra | REQ |
|---|---|---|---|---|---|

## 8. Thiết kế phi chức năng

| REQ | Yêu cầu | Phương án thiết kế |
|---|---|---|
| REQ-0xx | Hiệu năng | <!-- cache, index, phân trang --> |
| REQ-0xx | Bảo mật | <!-- xác thực, phân quyền, mã hóa, chống injection --> |

## 9. Ma trận REQ → BD

| REQ | BD | SCR | Ghi chú |
|---|---|---|---|

## 10. Lịch sử thay đổi

| Phiên bản | Ngày | Nội dung | Người sửa | CR |
|---|---|---|---|---|
| 0.1 | YYYY-MM-DD | Tạo mới | | — |
