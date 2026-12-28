# Kế hoạch xử lý gap — <Tên dự án>

<!-- Template: templates/dev/gap-plan.md. Tạo / cập nhật bằng `/sdlc-builder:adopt gap-plan`.
     File: docs/system-overview/gap-plan.md. Tài liệu sống (không khóa baseline), dùng tiếp sau khi adopt xong.
     Gap = chỗ hệ thống hiện tại thiếu hoặc lệch so với chuẩn. Tiến độ adopt theo module nằm ở adoption.md, không chép lại đây. -->

| Mục | Nội dung |
|---|---|
| Cập nhật | YYYY-MM-DD · commit `<sha ngắn>` |
| Nguồn | <!-- system-map.md, adoption.md, reconcile/<module>.md, test-reports/security/ đã dùng; nguồn nào chưa có → ghi rõ --> |
| Module chưa đối chiếu | <!-- chưa đối chiếu = chưa biết có gap hay không, không phải "không có gap" --> |

## 1. Tổng hợp

| Ưu tiên | Mở | Đang xử lý | Xong | Chấp nhận |
|---|---|---|---|---|
| Cao | | | | |
| Trung bình | | | | |
| Thấp | | | | |

## 2. Danh sách gap

<!-- Loại: thiếu tài liệu | thiếu test | tài liệu lệch code | FE–BE lệch | API không rõ còn dùng | bảo mật | khác.
     Bảo mật: một dòng mỗi package (dependency) hoặc mỗi rule × module (source), kèm số phát hiện và mức.
     Thiếu tài liệu / thiếu test: một dòng mỗi module mỗi loại. Các loại còn lại: một dòng mỗi chỗ lệch.
     Bằng chứng: `file:dòng`; thứ còn thiếu → thư mục / file nguồn chưa được phủ. Chưa mở code xác minh → ghi "chưa xác minh".
     Ưu tiên: Cao = nghiệp vụ quan trọng, bảo mật, dữ liệu, hoặc module sắp sửa · Trung bình = còn dùng, chưa sửa ngay · Thấp = ổn định, ít đổi.
     Trạng thái: mở | đang xử lý | xong | chấp nhận (không xử lý — bắt buộc có lý do và người đồng ý ở mục 3). -->

| ID | Module | Loại | Hiện trạng | Mong muốn | Bằng chứng | Cách xử lý | Ưu tiên | Người | Hạn | Trạng thái |
|---|---|---|---|---|---|---|---|---|---|---|
| GAP-<MÃ>-001 | | | | | | <!-- lệnh hoặc ID: `/sdlc-builder:adopt tests <module>`, Q-…, BUG-…, CR-… --> | | | | mở |

## 3. Gap chấp nhận

| ID | Lý do không xử lý | Người đồng ý | Ngày | Xem lại khi |
|---|---|---|---|---|
| | | | | |
