# Source tree — <Tên dự án>

<!-- Template: templates/dev/source-tree.md. Tạo / cập nhật bằng `/sdlc-builder:implement source-tree`.
     File: docs/dev/source-tree.md. Tài liệu sống (không khóa baseline).
     Khung lấy từ `python3 scripts/source_tree.py <paths.source>` (số file, loại file, file mẫu) — không đọc cả repo;
     chỉ mở vài file đại diện mỗi thư mục để viết cột "Chứa gì". -->

| Mục | Nội dung |
|---|---|
| Thư mục gốc source | <!-- paths.source --> |
| Stack / pack | |
| Cập nhật | YYYY-MM-DD · commit `<sha ngắn>` |

## 1. Tổng quan

```
<!-- cây rút gọn tới độ sâu 2–3, mỗi dòng một chú thích ngắn -->
source-code/
  backend/        # API FastAPI
  frontend/       # Vue 3 + TS
```

## 2. Thư mục

| Thư mục | Vai trò | Chứa gì (file / loại code tiêu biểu) | Thêm code mới loại gì vào đây |
|---|---|---|---|
| <!-- `backend/app/api/v1/` --> | <!-- Router HTTP --> | <!-- users.py, orders.py — mỗi tài nguyên một router --> | <!-- endpoint mới --> |

## 3. Điểm vào và luồng chính
<!-- Entry point (main, router gốc, manifest), luồng request đi qua những thư mục nào. -->

## 4. Ghi chú
<!-- Thư mục sinh tự động (không sửa tay), thư mục cũ đang bỏ dần, quy tắc import giữa thư mục. -->
