# Thiết kế cơ sở dữ liệu (DB設計書 / テーブル定義書) — <Tên hệ thống>

<!-- Template: templates/design/db-design.md
     Thiết kế cơ bản: điền mục 1–3 (và mục 5 nếu yêu cầu phi chức năng đòi hỏi). Thiết kế chi tiết: điền thêm mục 4–7. -->

| Mục | Nội dung |
|---|---|
| ID tài liệu | DB-DOC-<mã dự án> |
| Phiên bản | 0.1 |
| Ngày | YYYY-MM-DD |
| Tác giả | |
| Trạng thái | draft |
| DBMS | <!-- PostgreSQL 16 / MySQL 8 / SQL Server / Oracle --> |
| Tài liệu liên quan | basic-design.md |

## 1. Quy ước

- Tên bảng: <!-- snake_case, số nhiều / số ít, tiền tố --> 
- Cột chung: <!-- id, created_at, created_by, updated_at, updated_by, deleted_at --> 
- Kiểu khóa chính: <!-- bigint identity / UUID --> 
- Xoá: <!-- logic (deleted_at) / vật lý --> 

## 2. Sơ đồ ER
```mermaid
erDiagram
  USERS ||--o{ BOOKINGS : makes
```

## 3. Danh sách bảng

| # | Tên bảng | Tên logic | Mô tả | BD / REQ | Dung lượng dự kiến |
|---|---|---|---|---|---|

## 4. Định nghĩa bảng

### 4.1. <tên_bảng> (<Tên logic>)

| # | Cột | Tên logic | Kiểu | Độ dài | NULL | Mặc định | PK | FK | Ghi chú |
|---|---|---|---|---|---|---|---|---|---|
| 1 | id | ID | bigint | | NO | | ✓ | | |

**Index**
| Tên | Cột | Unique | Mục đích |
|---|---|---|---|

**Ràng buộc**
| Tên | Loại | Nội dung |
|---|---|---|

**Thiết lập tối ưu** <!-- chỉ khi có; không có → bỏ bảng này -->
| Hạng mục | Thiết lập | Lý do |
|---|---|---|
| Partition | <!-- RANGE theo booking_date, mỗi tháng một partition --> | <!-- ~5 triệu dòng / năm, truy vấn theo tháng --> |

## 5. Thiết lập tối ưu hóa

<!-- Thiết lập ở mức DB / toàn hệ thống, ngoài index. Chỉ ghi khi có lý do (dung lượng, tải, yêu cầu phi chức năng REQ-0xx); mục không dùng → "Không áp dụng". -->

| Hạng mục | Áp dụng cho | Thiết lập | Lý do / REQ |
|---|---|---|---|
| Partition | | <!-- RANGE / LIST / HASH, khóa partition, chu kỳ tạo / xoá partition --> | |
| Materialized view / bảng tổng hợp | | <!-- định nghĩa, chu kỳ refresh --> | |
| Replica đọc / tách đọc ghi | | | |
| Sharding | | <!-- khóa shard --> | |
| Lưu trữ / xoá dữ liệu cũ (archive, retention) | | <!-- giữ bao lâu, chuyển đi đâu, batch nào --> | |
| Nén dữ liệu | | | |
| Sequence / identity cache | | | |
| Thống kê / bảo trì (ANALYZE, VACUUM, rebuild index) | | <!-- lịch chạy --> | |
| Tham số DB | | <!-- connection, memory, timeout — nếu dự án quản lý --> | |
| Cache ngoài DB | | <!-- Redis: key, TTL, cách xoá cache khi dữ liệu đổi --> | |

## 6. Dữ liệu ban đầu / master
<!-- Bảng master, dữ liệu seed, nguồn. -->

## 7. Chuyển đổi dữ liệu
<!-- Chỉ khi migration hoặc thay đổi schema có dữ liệu cũ: mapping, script, kiểm tra sau chuyển. -->

## 8. Lịch sử thay đổi

| Phiên bản | Ngày | Nội dung | Người sửa | CR |
|---|---|---|---|---|
| 0.1 | YYYY-MM-DD | Tạo mới | | — |
