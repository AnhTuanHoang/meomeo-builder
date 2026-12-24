# Checklist triển khai (リリース手順書) — v<phiên bản>

<!-- Template: templates/release/deploy-checklist.md. Mỗi bước có người thực hiện, cách xác nhận. Lệnh deploy do người thực hiện chạy, không do Claude. -->

| Mục | Nội dung |
|---|---|
| Phiên bản | |
| Môi trường | |
| Thời gian dự kiến | YYYY-MM-DD HH:MM–HH:MM |
| Người phụ trách | |
| Người xác nhận vận hành | |
| Tài liệu liên quan | release-note.md, rollback-plan.md |

## 1. Trước triển khai

| # | Việc | Người | Cách xác nhận | ✓ |
|---|---|---|---|---|
| 1 | Test các mức đã pass, không BUG critical/major mở | | test-report | ☐ |
| 2 | Release note được duyệt | | | ☐ |
| 3 | Sao lưu DB / dữ liệu | | <!-- vị trí file backup --> | ☐ |
| 4 | Thông báo người dùng về thời gian dừng | | | ☐ |
| 5 | Chuẩn bị cấu hình / biến môi trường mới | | | ☐ |
| 6 | Kế hoạch rollback đã sẵn sàng | | rollback-plan.md | ☐ |

## 2. Triển khai

| # | Bước | Lệnh / thao tác | Người | Thời gian | Kết quả mong đợi | ✓ |
|---|---|---|---|---|---|---|
| 1 | Bật chế độ bảo trì | | | | | ☐ |
| 2 | Migrate DB | | | | | ☐ |
| 3 | Deploy ứng dụng | | | | | ☐ |
| 4 | Tắt chế độ bảo trì | | | | | ☐ |

## 3. Sau triển khai

| # | Kiểm tra | Cách kiểm tra | Người | ✓ |
|---|---|---|---|---|
| 1 | Ứng dụng khởi động, health check OK | | | ☐ |
| 2 | Smoke test các chức năng chính | | | ☐ |
| 3 | Log không có lỗi bất thường | | | ☐ |
| 4 | Giám sát (CPU, bộ nhớ, thời gian phản hồi) bình thường | | | ☐ |

## 4. Tiêu chí rollback
<!-- Điều kiện nào thì rollback, ai quyết định, giới hạn thời gian. Thực hiện theo rollback-plan.md. -->

## 5. Kết quả

| Mục | Nội dung |
|---|---|
| Hoàn thành lúc | |
| Kết quả | <!-- thành công / rollback --> |
| Vấn đề phát sinh | |
