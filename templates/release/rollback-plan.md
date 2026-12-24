# Kế hoạch rollback (切り戻し手順書) — v<phiên bản>

<!-- Template: templates/release/rollback-plan.md. Phải thử rollback trên staging trước khi release production. -->

| Mục | Nội dung |
|---|---|
| Phiên bản release | |
| Rollback về phiên bản | |
| Người quyết định rollback | |
| Thời gian rollback dự kiến | <!-- phút --> |
| Đã thử trên staging | <!-- có / chưa — ngày --> |

## 1. Điều kiện rollback

| # | Điều kiện | Cách phát hiện |
|---|---|---|
| 1 | Chức năng chính không hoạt động sau triển khai | Smoke test |
| 2 | Lỗi dữ liệu | |
| 3 | Hiệu năng giảm quá <!-- x% --> | Giám sát |

## 2. Các bước rollback

| # | Bước | Lệnh / thao tác | Người | Kết quả mong đợi |
|---|---|---|---|---|
| 1 | Bật chế độ bảo trì | | | |
| 2 | Deploy lại phiên bản trước | | | |
| 3 | Rollback DB | <!-- migration down / restore backup --> | | |
| 4 | Khôi phục cấu hình | | | |
| 5 | Tắt chế độ bảo trì | | | |

## 3. Dữ liệu phát sinh sau triển khai
<!-- Dữ liệu người dùng tạo ra trong khoảng thời gian chạy phiên bản mới: giữ, chuyển đổi ngược, hay mất? Cách xử lý. -->

## 4. Xác nhận sau rollback

| # | Kiểm tra | Người | ✓ |
|---|---|---|---|
| 1 | Phiên bản đang chạy đúng là phiên bản trước | | ☐ |
| 2 | Smoke test | | ☐ |
| 3 | Dữ liệu toàn vẹn | | ☐ |

## 5. Liên lạc
<!-- Ai cần được thông báo khi rollback: khách hàng, người dùng, vận hành. -->
