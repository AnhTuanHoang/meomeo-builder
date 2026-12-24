# Đặc tả API (API仕様書) — <Tên hệ thống>

<!-- Template: templates/design/api-spec.md
     Thiết kế cơ bản: điền mục 1–2. Thiết kế chi tiết: điền mục 3 cho từng API.
     Dự án đã dùng OpenAPI → tài liệu này chỉ giữ mục 1–2 và link tới file openapi.yaml. -->

| Mục | Nội dung |
|---|---|
| ID tài liệu | API-DOC-<mã dự án> |
| Phiên bản | 0.1 |
| Ngày | YYYY-MM-DD |
| Tác giả | |
| Trạng thái | draft |
| Tài liệu liên quan | basic-design.md, db-design.md |

## 1. Quy ước chung

| Mục | Nội dung |
|---|---|
| Base URL | <!-- /api/v1 --> |
| Định dạng | JSON, UTF-8 |
| Xác thực | <!-- Bearer token (JWT), session, API key --> |
| Phân trang | <!-- ?page=&size=, response có total --> |
| Định dạng ngày giờ | <!-- ISO 8601, timezone --> |

**Định dạng lỗi**
```json
{ "code": "E0001", "message": "...", "details": [] }
```

**Mã lỗi chung** <!-- Mã lỗi = Message ID trong message-list.md (mục 4). Không định nghĩa nội dung message ở đây. -->
| HTTP | Mã | Ý nghĩa |
|---|---|---|
| 400 | E0001–E0099 (theo check spec) | Dữ liệu không hợp lệ — `details` liệt kê từng hạng mục + Message ID |
| 401 | S0002 | Chưa xác thực / hết phiên |
| 403 | S0003 | Không có quyền |
| 404 | S0004 | Không tìm thấy |
| 500 | S0001 | Lỗi hệ thống |

## 2. Danh sách API

| ID | Method | Path | Mô tả | Quyền | BD / REQ |
|---|---|---|---|---|---|
| API-001 | GET | /bookings | | | BD-0xx |

## 3. Chi tiết API

### API-001: <Tên API>

| Mục | Nội dung |
|---|---|
| Method / Path | GET /bookings |
| Mô tả | |
| Quyền | |
| BD / DD | |

**Request**
| Vị trí | Tên | Kiểu | Bắt buộc | Validate | Mô tả |
|---|---|---|---|---|---|
| query | page | integer | | ≥ 1 | |

**Response 200**
| Trường | Kiểu | Mô tả |
|---|---|---|

```json
{}
```

**Lỗi riêng**
| HTTP | Mã | Điều kiện |
|---|---|---|

**Xử lý**
<!-- Tóm tắt các bước xử lý, bảng DB đọc/ghi, transaction. Chi tiết ở detail-design.md. -->

## 4. Lịch sử thay đổi

| Phiên bản | Ngày | Nội dung | Người sửa | CR |
|---|---|---|---|---|
| 0.1 | YYYY-MM-DD | Tạo mới | | — |
